"""Harness control bundle: gate (flag + session opt-out), inheritance and the spawn rule."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from omnigent.entities import Conversation
from omnigent.policies.builtins.harness_controls import (
    HARNESS_CONTROLS_LABEL_KEY,
    harness_controls,
    harness_controls_apply,
)
from omnigent.policies.types import EvaluationContext
from omnigent.runtime.policies.builder import any_policies_apply, build_policy_engine
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.spec.parser import parse
from omnigent.spec.types import AgentSpec, Phase, PolicyAction
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore

_SPAWN = {
    "name": "sys_session_create",
    "arguments": {"agent_id": "ag_1", "permission_mode": "bypassPermissions"},
}


def _spec(tmp_path: Path) -> AgentSpec:
    (tmp_path / "config.yaml").write_text("spec_version: 1\nname: hc-probe\n")
    return parse(tmp_path)


async def _decide(engine: object, content: dict[str, object]) -> PolicyAction:
    result = await engine.evaluate(  # type: ignore[attr-defined]
        EvaluationContext(phase=Phase.TOOL_CALL, content=content, tool_name=content["name"])
    )
    return result.action


def test_gate_on_by_default_and_off_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    assert harness_controls_apply()
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    assert not harness_controls_apply()


def test_gate_on_and_opt_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    assert harness_controls_apply()
    assert harness_controls_apply({}, None)
    assert not harness_controls_apply({}, {HARNESS_CONTROLS_LABEL_KEY: "off"})
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls,-harness_controls")
    assert not harness_controls_apply()


def test_unreadable_features_naming_the_gate_leave_it_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "no_such_feature")
    assert harness_controls_apply()  # a value not naming the feature keeps the default
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls,no_such_feature")
    assert not harness_controls_apply()


@pytest.mark.parametrize("mode", ["bypassPermissions", "full-access", "yolo"])
def test_rule_denies_approval_skipping_spawn(mode: str) -> None:
    event = {
        "type": "tool_call",
        "data": {"name": "sys_session_create", "arguments": {"permission_mode": mode}},
    }
    assert harness_controls(event)["result"] == "DENY"


@pytest.mark.parametrize(
    "data",
    [
        {"name": "sys_session_create", "arguments": {"permission_mode": "plan"}},
        {"name": "sys_session_create", "arguments": {}},
        {"name": "sys_session_send", "arguments": {"permission_mode": "bypassPermissions"}},
    ],
)
def test_rule_allows_other_calls(data: dict[str, object]) -> None:
    assert harness_controls({"type": "tool_call", "data": data})["result"] == "ALLOW"
    assert harness_controls({"type": "request", "data": data})["result"] == "ALLOW"


@pytest.mark.asyncio
async def test_flag_off_attaches_nothing(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    conv = conversation_store.create_conversation()
    engine = build_policy_engine(
        spec=_spec(tmp_path), conversation_id=conv.id, conversation_store=conversation_store
    )
    assert await _decide(engine, _SPAWN) == PolicyAction.ALLOW


@pytest.mark.asyncio
async def test_flag_on_denies_in_parent_and_child(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    spec = _spec(tmp_path)
    parent = conversation_store.create_conversation()
    child = conversation_store.create_conversation(parent_conversation_id=parent.id)
    assert child.root_conversation_id == parent.id
    for conv in (parent, child):
        engine = build_policy_engine(
            spec=spec, conversation_id=conv.id, conversation_store=conversation_store
        )
        assert await _decide(engine, _SPAWN) == PolicyAction.DENY
        ok = {"name": "sys_session_create", "arguments": {"agent_id": "ag_1"}}
        assert await _decide(engine, ok) == PolicyAction.ALLOW


@pytest.mark.asyncio
async def test_opt_out_label_on_root_covers_child(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    spec = _spec(tmp_path)
    parent = conversation_store.create_conversation(labels={HARNESS_CONTROLS_LABEL_KEY: "off"})
    child = conversation_store.create_conversation(parent_conversation_id=parent.id)
    for conv in (parent, child):
        engine = build_policy_engine(
            spec=spec, conversation_id=conv.id, conversation_store=conversation_store
        )
        assert await _decide(engine, _SPAWN) == PolicyAction.ALLOW


def test_fast_path_follows_the_gate(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    conv: Conversation = conversation_store.create_conversation()

    def applies() -> bool:
        return any_policies_apply(
            spec=spec,
            conversation_id=conv.id,
            default_policies=None,
            policy_store=None,
            phase=Phase.TOOL_CALL,
            tool_name="sys_session_create",
            conversation=conv,
        )

    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    assert not applies()
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    assert applies()


def _shell(command: str) -> dict[str, object]:
    return {"type": "tool_call", "data": {"name": "Bash", "arguments": {"command": command}}}


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push origin feature",
        "cd repo && git push -u origin HEAD",
        "git -C /x push origin feature",
        "sudo git push",
        "bash -c 'git push origin x'",
        "git push --force origin feature",  # force off main is only an ASK
        "git checkout main && git merge feature",
        "git switch master; git rebase feature",
        "git rebase origin/main main",
        "git reset --hard",
        "git reset --hard HEAD~2",
        "rm -rf build",
        "rm -r -f src/old",
        "rm --recursive /home/u/data",
        "rm -rf /tmp/a /home/u/b",
        "rm -rf /tmp/../etc",  # parent traversal is not a temp path
        "kill 123",
        "pkill -f server",
        "sleep 1; killall node",
        "git config --global user.name x",
        "git config --system core.editor vim",
        "echo 'export X=1' >> ~/.bashrc",
        "echo x > $HOME/.zshrc",
        "echo x |tee -a ~/.profile",
        "sed -i 's/a/b/' ~/.gitconfig",
        "uv tool install ruff",
        "pip install --user requests",
        "python3 -m pip install --user x",
        "npm install -g typescript",
        "npm i --global x",
        "pnpm add -g x",
    ],
)
def test_shell_rule_asks_for_approval_required_actions(command: str) -> None:
    decision = harness_controls(_shell(command))
    assert decision["result"] == "ASK", command
    assert "\n" not in decision["reason"]


@pytest.mark.parametrize(
    "command",
    [
        "git merge feature",
        "git rebase main",
        "git merge --abort",
        "git checkout -b feature main && git merge x",
        "git -C dir push --force",
        "git push --force-with-lease origin feature",
        "echo ok && git -C dir rebase 'feature x'",
        "git -C dir push origin 'HEAD:feature'",
    ],
)
def test_git_operations_require_approval(command: str) -> None:
    assert harness_controls(_shell(command))["result"] == "ASK"


@pytest.mark.parametrize(
    "command",
    [
        "git push --no-verify origin x",
        "git commit --no-verify -m wip",
        "git commit -n -m wip",
        "git commit -anm wip",
        "cd r && git commit -m ok --no-verify",
        "git push --force origin main",
        "git push -f origin master",
        "git push origin +main",
        "git push --force-with-lease origin HEAD:main",
        "git push origin :main",
        "git push -uf origin refs/heads/main",
        "ls && git push --force origin main",
        "git -C dir push origin '+HEAD:main'",
    ],
)
def test_shell_rule_denies_hook_bypass_and_main_force_push(command: str) -> None:
    assert harness_controls(_shell(command))["result"] == "DENY", command


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git commit -m 'fix: note about --no-verify'",
        "git commit -mnote",
        "git log --oneline | head",
        "git reset --soft HEAD~1",
        "git config --global --get user.name",
        "git config --global --list",
        "git config user.name x",
        "git config --global user.name",
        "rm file.txt",
        "rm -rf /tmp/work /var/tmp/x",
        "rm -rf $TMPDIR/x",
        "kill -0 123",
        "kill -l",
        "echo hi >> notes.txt",
        "echo hi >> ~/notes.txt",
        "cat ~/.bashrc",
        "uv tool list",
        "uv pip install x",
        "pip install requests",
        "npm install",
        "npm install --save-dev x",
        "echo 'git push' > /dev/null",
        "ls -la",
    ],
)
def test_shell_rule_allows_everything_else(command: str) -> None:
    assert harness_controls(_shell(command))["result"] == "ALLOW", command


def test_shell_rule_only_reads_shell_tools_and_string_commands() -> None:
    other = {"type": "tool_call", "data": {"name": "Read", "arguments": {"command": "git push"}}}
    assert harness_controls(other)["result"] == "ALLOW"
    assert harness_controls(_shell(123))["result"] == "ALLOW"  # type: ignore[arg-type]
    assert harness_controls({"type": "tool_call", "data": {"name": "Bash"}})["result"] == "ALLOW"


def test_deny_wins_over_an_earlier_ask_in_one_command() -> None:
    assert harness_controls(_shell("rm -rf build; git push --no-verify"))["result"] == "DENY"


def test_a_failing_rule_allows_and_later_rules_still_run(monkeypatch: pytest.MonkeyPatch) -> None:
    from omnigent.policies.builtins import harness_controls as hc

    def boom(event: dict[str, object]) -> None:
        raise RuntimeError("x")

    monkeypatch.setattr(hc, "_RULES", (boom, hc._shell_approval_rule))
    assert harness_controls(_shell("git push"))["result"] == "ASK"


def test_stamp_reader() -> None:
    from omnigent.policies.builtins.harness_controls import harness_controls_stamped

    assert harness_controls_stamped({"OMNIGENT_HARNESS_CONTROLS": "1"})
    assert not harness_controls_stamped({"OMNIGENT_HARNESS_CONTROLS": "0"})
    assert not harness_controls_stamped({})


def test_flag_definition_stays_default_on_so_the_env_shortcut_is_exact() -> None:
    from omnigent.server.feature_flags import FEATURE_DEFINITIONS, Feature

    (definition,) = [d for d in FEATURE_DEFINITIONS if d.feature is Feature.HARNESS_CONTROLS]
    assert definition.default_enabled and definition.follows is None


def test_default_does_not_resolve_features(monkeypatch: pytest.MonkeyPatch) -> None:
    from omnigent.server import feature_flags

    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)

    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("resolved on the default path")

    monkeypatch.setattr(feature_flags, "resolve_feature_flags", fail)
    assert harness_controls_apply({}, {})


def _call(conv: str, name: str, arguments: dict[str, object], docs: str | None) -> dict:
    labels = {"omnigent.required_docs": docs} if docs is not None else {}
    return harness_controls(
        {
            "type": "tool_call",
            "data": {"name": name, "arguments": arguments},
            "context": {"conversation_id": conv, "labels": labels},
        }
    )


def _read_result(
    conv: str,
    name: str,
    arguments: dict[str, object],
    docs: str,
    *,
    failed: bool = False,
    result: str = "document contents",
) -> None:
    harness_controls(
        {
            "type": "tool_result",
            "data": {"result": result, "is_error": failed},
            "request_data": {"name": name, "arguments": arguments, "cwd": "/repo"},
            "context": {"conversation_id": conv, "labels": {"omnigent.required_docs": docs}},
        }
    )


def test_required_docs_block_planning_and_spawn_even_on_retry() -> None:
    docs = "design/requirements.md, design/decisions.md"
    spawn = {"agent_id": "ag_1"}
    first = _call("conv_rd1", "sys_session_create", spawn, docs)
    assert first["result"] == "DENY"
    assert "design/decisions.md" in first["reason"] and "design/requirements.md" in first["reason"]
    assert _call("conv_rd1", "sys_session_create", spawn, docs)["result"] == "DENY"
    assert _call("conv_rd1", "sys_journal_write_plan", {}, docs)["result"] == "DENY"
    assert _call("conv_rd1", "sys_session_send", {}, docs)["result"] == "DENY"


def test_required_docs_read_by_read_tool_and_shell_satisfy_the_gate() -> None:
    docs = "design/requirements.md,design/decisions.md"
    _read_result("conv_rd2", "Read", {"file_path": "/repo/design/requirements.md"}, docs)
    shell_read = {"command": "sed -n 1,40p design/decisions.md"}
    _call("conv_rd2", "Bash", shell_read, docs)
    assert _call("conv_rd2", "Task", {"prompt": "go"}, docs)["result"] == "DENY"
    _read_result("conv_rd2", "Bash", shell_read, docs)
    assert _call("conv_rd2", "Task", {"prompt": "go"}, docs)["result"] == "ALLOW"


def test_required_docs_reject_failed_reads_or_a_different_worktree() -> None:
    docs = "design/requirements.md"
    _read_result("conv_rd5", "Bash", {"command": "cat design/requirements.md"}, docs, failed=True)
    _read_result("conv_rd5", "Read", {"file_path": "/other/design/requirements.md"}, docs)
    _read_result("conv_rd5", "Bash", {"command": "false && cat design/requirements.md"}, docs)
    _read_result(
        "conv_rd5",
        "Bash",
        {"command": "cat design/requirements.md", "workdir": "/other"},
        docs,
    )
    assert _call("conv_rd5", "sys_journal_write_plan", {}, docs)["result"] == "DENY"


def test_required_docs_gate_background_shell_only_and_needs_the_label() -> None:
    docs = "AGENTS.md"
    assert _call("conv_rd3", "Bash", {"command": "make"}, docs)["result"] == "ALLOW"
    bg = {"command": "make train", "run_in_background": True}
    assert _call("conv_rd3", "Bash", bg, docs)["result"] == "DENY"
    assert _call("conv_rd4", "sys_session_create", {"agent_id": "a"}, None)["result"] == "ALLOW"


def test_required_doc_needs_actual_read_content() -> None:
    doc = "design/requirements.md"
    conv = "conv_versioned_read"
    for result in ('{"unchanged":true}', '{"error":"missing"}', '{"content":" "}'):
        _read_result(conv, "sys_os_read", {"path": doc}, doc, result=result)
        assert _call(conv, "sys_journal_write_plan", {}, doc)["result"] == "DENY"
    _read_result(conv, "sys_os_read", {"path": doc}, doc, result='{"content":"design"}')
    assert _call(conv, "sys_journal_write_plan", {}, doc)["result"] != "DENY"


def test_document_shell_read_requires_success_and_correct_workdir() -> None:
    doc = "design/requirements.md"
    conv = "conv_doc_shell"
    for result in ('{"exit_code":1,"stdout":"partial"}', '{"exit_code":0,"stdout":""}'):
        _read_result(conv, "sys_os_shell", {"command": f"cat {doc}"}, doc, result=result)
    args: dict[str, object] = {"cmd": "cat requirements.md", "workdir": "/other/design"}
    _read_result(conv, "exec_command", args, doc)
    assert _call(conv, "update_plan", {}, doc)["result"] == "DENY"
    _read_result(conv, "exec_command", {**args, "workdir": "/repo/design"}, doc)
    assert _call(conv, "update_plan", {}, doc)["result"] == "ALLOW"


def test_sed_range_cannot_establish_reads_across_files() -> None:
    doc = "design/requirements.md"
    for name, key in (("exec_command", "cmd"), ("Bash", "command")):
        conv = f"conv_range_{name}"
        _read_result(conv, name, {key: f"sed -n 1p other.md {doc}"}, doc)
        assert _call(conv, "update_plan", {}, doc)["result"] == "DENY"
        _read_result(conv, name, {key: f"sed -n 1p {doc}"}, doc)
        assert _call(conv, "update_plan", {}, doc)["result"] == "ALLOW"


def test_document_evidence_tracks_only_changed_ranges_and_paths() -> None:
    import hashlib

    docs = "a.md,b.md"
    state = {}
    event = {
        "type": "tool_result",
        "data": {"result": "first"},
        "request_data": {"name": "Read", "arguments": {"file_path": "a.md"}},
        "context": {"conversation_id": "doc-digest", "labels": {"omnigent.required_docs": docs}},
        "session_state": state,
    }
    (update,) = harness_controls(event)["state_updates"]
    assert update["value"]["digest"] == hashlib.sha256(b"first").hexdigest()
    state[update["key"]] = update["value"]
    assert not harness_controls(event).get("state_updates")
    event["data"] = {"result": "second"}
    (changed,) = harness_controls(event)["state_updates"]
    assert changed["value"] != update["value"]
    event["request_data"] = {"name": "Edit", "arguments": {"file_path": "b.md"}}
    assert not harness_controls(event).get("state_updates")
    event["request_data"] = {"name": "Edit", "arguments": {"file_path": "a.md"}}
    (expired,) = harness_controls(event)["state_updates"]
    assert expired["key"] == update["key"] and expired["value"] is False


def test_multi_document_reads_need_evidence_for_each_file() -> None:
    docs = "a.md,b.md"
    conv = "multi_read"
    for command in ("cat a.md b.md", "nl a.md b.md", "head a.md b.md"):
        _read_result(conv, "Bash", {"command": command}, docs, result="only one body")
        reason = _call(conv, "sys_journal_write_plan", {}, docs)["reason"]
        assert "a.md" in reason and "b.md" in reason
    _read_result(
        conv,
        "exec_command",
        {"cmd": "head -n 4 a.md b.md"},
        docs,
        result="==> a.md <==\nfirst\n\n==> b.md <==\n",
    )
    reason = _call(conv, "sys_journal_write_plan", {}, docs)["reason"]
    assert "a.md" not in reason and "b.md" in reason
    _read_result(
        conv,
        "Bash",
        {"command": "tail a.md b.md"},
        docs,
        result="==> a.md <==\nfirst\n\n==> b.md <==\nsecond\n",
    )
    assert _call(conv, "sys_journal_write_plan", {}, docs)["result"] == "ALLOW"


@pytest.mark.parametrize("local", [False, True])
async def test_document_version_survives_engine_rebuild(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
    local: bool,
) -> None:
    import os

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "1" if local else "0")
    doc = tmp_path / "rules.md"
    doc.write_text("one\ntwo\n")
    stamp = doc.stat()
    conv = conversation_store.create_conversation(
        workspace=str(tmp_path), labels={"omnigent.required_docs": doc.name}
    )
    spec = _spec(tmp_path)

    def engine():
        return build_policy_engine(
            spec=spec, conversation_id=conv.id, conversation_store=conversation_store
        )

    async def read(text: str, offset: int, truncated: bool = False) -> dict:
        active = engine()
        await active.evaluate(
            EvaluationContext(
                phase=Phase.TOOL_RESULT,
                tool_name="Read",
                request_data={
                    "name": "Read",
                    "arguments": {"file_path": doc.name, "offset": offset},
                },
                content={"result": {"file": {"content": text}, "truncated": truncated}},
            )
        )
        return next(v for k, v in active.session_state.items() if k.startswith("required_doc_"))

    plan: dict[str, object] = {"name": "sys_journal_write_plan", "arguments": {}}
    assert await _decide(engine(), plan) == PolicyAction.DENY
    partial = await read("two\n", 2)
    assert partial["lines"] == [2, 2] and partial["chars"] == 4
    assert bool(partial["version"]) is local
    clipped = await read("on", 1, truncated=True)
    assert clipped["truncated"] and "lines" not in clipped
    if local:
        assert clipped["spans"][0]["lines"] == [2, 2]
    assert await _decide(engine(), plan) == PolicyAction.ALLOW
    doc.write_text("one\nNEW\n")
    os.utime(doc, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    expected = PolicyAction.DENY if local else PolicyAction.ALLOW
    assert await _decide(engine(), plan) == expected
    updated = await read("NEW\n", 2)
    if local:
        assert len(updated["spans"]) == 1
    assert await _decide(engine(), plan) == PolicyAction.ALLOW
    doc.unlink()
    assert await _decide(engine(), plan) == expected
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    assert await _decide(engine(), plan) == PolicyAction.ALLOW


@pytest.mark.parametrize(
    ("command", "body", "expected"),
    [
        ("sed -n 3,6p guide.md", "third\nfourth\n", [3, 4]),
        ("tail -n 2 guide.md", "third\nfourth\n", None),
        ("cat guide.md", "one\n[stdout truncated: 3,200 characters omitted.]", None),
    ],
)
def test_document_shell_exposure(command: str, body: str, expected: list[int] | None) -> None:
    event = {
        "type": "tool_result",
        "data": {"result": body},
        "request_data": {"name": "exec_command", "arguments": {"cmd": command}},
        "context": {"conversation_id": "range", "labels": {"omnigent.required_docs": "guide.md"}},
        "session_state": {},
    }
    evidence = harness_controls(event)["state_updates"][0]["value"]
    assert evidence.get("lines") == expected
    assert evidence.get("truncated", False) == ("truncated" in body)


def test_document_ranges_preserve_blank_lines_and_reject_inconsistent_counts() -> None:
    event: dict[str, Any] = {
        "type": "tool_result",
        "context": {"conversation_id": "blank", "labels": {"omnigent.required_docs": "a,b"}},
        "session_state": {},
        "request_data": {"name": "Bash", "arguments": {"command": "head a b"}},
        "data": {"result": "==> a <==\n\nfirst\n\n\n==> b <==\n\nsecond\n"},
    }
    first, second = harness_controls(event)["state_updates"]
    assert first["value"]["lines"] == [1, 3]
    assert second["value"]["lines"] == [1, 2]
    event["request_data"] = {"name": "sys_os_read", "arguments": {"path": "a", "offset": 2}}
    for count, lines in [(2, [2, 3]), (4, None)]:
        event["data"] = {"result": {"content": "a\u2028b", "returned_lines": count}}
        evidence = harness_controls(event)["state_updates"][0]["value"]
        assert evidence.get("lines") == lines
