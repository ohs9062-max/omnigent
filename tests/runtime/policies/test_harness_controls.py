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


def _hook_shell(tool: str, command: str) -> dict[str, object]:
    from omnigent.native.native_policy_hook import hook_payload_to_evaluation_request

    args = (
        {"cmd": command, "workdir": "/repo/src"}
        if tool == "exec_command"
        else {"command": command}
    )
    request = hook_payload_to_evaluation_request(
        "PreToolUse", {"tool_name": tool, "tool_input": args, "cwd": "/repo/src"}
    )
    assert request is not None
    return {"type": "tool_call", "data": request["event"]["data"]}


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
@pytest.mark.parametrize("tool", ["Bash", "exec_command"])
def test_shell_rule_asks_for_approval_required_actions(command: str, tool: str) -> None:
    decision = harness_controls(_hook_shell(tool, command))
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
@pytest.mark.parametrize("tool", ["Bash", "exec_command"])
def test_shell_rule_denies_hook_bypass_and_main_force_push(command: str, tool: str) -> None:
    assert harness_controls(_hook_shell(tool, command))["result"] == "DENY", command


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
@pytest.mark.parametrize("tool", ["Bash", "exec_command"])
def test_shell_rule_allows_everything_else(command: str, tool: str) -> None:
    assert harness_controls(_hook_shell(tool, command))["result"] == "ALLOW", command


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


def test_exec_background_requires_declared_docs_before_launch() -> None:
    args: dict[str, object] = {
        "cmd": "make train",
        "run_in_background": True,
        "workdir": "/repo/src",
    }
    assert _call("conv_nested_bg", "exec_command", args, "AGENTS.md")["result"] == "DENY"
    assert _call("conv_nested_bg", "exec_command", args, None)["result"] == "ALLOW"
    args["cmd"] = "git push origin feature"
    assert _call("conv_nested_bg", "exec_command", args, "AGENTS.md")["result"] == "DENY"
    assert _call("conv_nested_bg", "exec_command", args, None)["result"] == "ASK"


@pytest.mark.parametrize("local", [True, False])
async def test_local_script_chain_in_managed_tree(
    tmp_path, conversation_store, monkeypatch, local
):
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "1" if local else "0")
    spec = _spec(tmp_path)
    folder = tmp_path / "src"
    folder.mkdir()
    (folder / "job.sh").write_text("python3 task.py\n")
    (folder / "task.py").write_text(
        "import subprocess\nsubprocess.run(['git', 'push', '--force', 'origin', 'main'])"
    )
    parent = conversation_store.create_conversation(workspace=str(tmp_path))
    child = conversation_store.create_conversation(
        workspace=str(tmp_path), parent_conversation_id=parent.id
    )
    for conv in (parent, child):
        engine = build_policy_engine(
            spec=spec, conversation_id=conv.id, conversation_store=conversation_store
        )
        for name, arguments in (
            ("Bash", {"command": "cd src && bash job.sh"}),
            ("exec_command", {"cmd": "./job.sh", "workdir": str(folder)}),
            ("sys_os_shell", {"command": "cd src && sh job.sh"}),
        ):
            decision = await _decide(engine, {"name": name, "arguments": arguments})
            assert decision == (PolicyAction.DENY if local else PolicyAction.ALLOW)


def test_script_scope_versions_and_cycles(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    job = root / "job.sh"
    event = _shell("bash job.sh")
    config = {"workspace": str(root)}
    job.write_text("bash job.sh\n# git push\necho hello\n")
    assert harness_controls(event, config)["result"] == "ALLOW"
    job.write_text("git push origin feature\n")
    assert harness_controls(event, config)["result"] == "ASK"
    monkeypatch.setattr("omnigent.host.identity.load_host_identity_if_present", lambda: None)
    assert harness_controls(event, {**config, "script_host_id": "remote"})["result"] == "ALLOW"
    assert harness_controls(_shell("cat job.sh"), config)["result"] == "ALLOW"
    outside = tmp_path / "other.sh"
    outside.write_text("git push origin feature\n")
    (root / "link.sh").symlink_to(outside)
    for cmd in ("bash link.sh", "sh ../other.sh"):
        assert harness_controls(_shell(cmd), config)["result"] == "ALLOW"


def test_python_script_keyword_argv_and_unused_function(tmp_path):
    path = tmp_path / "job.py"
    event = _shell("python3 job.py")
    config = {"workspace": str(tmp_path)}
    source = "import subprocess\ndef publish():\n"
    source += "    subprocess.run(args=['git', 'push', 'origin', 'feature'])\n"
    path.write_text(source)
    assert harness_controls(event, config)["result"] == "ALLOW"
    path.write_text(source + "publish()\n")
    assert harness_controls(event, config)["result"] == "ASK"


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("Read", {"file_path": "../guide.md"}),
        ("Bash", {"command": "cat ../guide.md"}),
        ("exec_command", {"cmd": "head guide.md", "workdir": ".."}),
        ("sys_os_read", {"path": "../guide.md"}),
    ],
)
def test_nested_document_evidence_is_workspace_relative(
    tmp_path: Path, tool: str, args: dict[str, str]
) -> None:
    import json

    guide = tmp_path / "guide.md"
    guide.write_text("root")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / guide.name).write_text("other")
    config = {"workspace": str(tmp_path)}
    state = {}
    event = {
        "context": {"conversation_id": "nested", "labels": {"omnigent.required_docs": guide.name}},
        "session_state": state,
        "type": "tool_result",
        "request_data": {
            "name": "Read",
            "arguments": {"file_path": guide.name},
            "cwd": str(nested),
        },
        "data": {"result": "other"},
    }
    assert not harness_controls(event, config).get("state_updates")
    event["request_data"] = {"name": tool, "arguments": args, "cwd": str(nested)}
    body = json.dumps({"content": "root"}) if tool == "sys_os_read" else "root"
    event["data"] = {"result": body}
    (read,) = harness_controls(event, config)["state_updates"]
    state[read["key"]] = read["value"]
    assert read["value"]["version"]
    event["request_data"] = {
        "name": "Edit",
        "arguments": {"file_path": guide.name},
        "cwd": str(nested),
    }
    assert not harness_controls(event, config).get("state_updates")
    event["request_data"]["arguments"] = {"file_path": "../guide.md"}
    (expired,) = harness_controls(event, config)["state_updates"]
    assert expired["value"] is False


def test_remote_document_does_not_stat_local_twin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from omnigent.host.identity import HostIdentity

    monkeypatch.setattr(
        "omnigent.host.identity.load_host_identity_if_present",
        lambda: HostIdentity(host_id="a" * 32, name="local"),
    )
    (tmp_path / "guide.md").write_text("local")
    event = {
        "context": {"conversation_id": "host", "labels": {"omnigent.required_docs": "guide.md"}},
        "session_state": {},
        "type": "tool_result",
        "request_data": {"name": "Read", "arguments": {"file_path": "guide.md"}},
        "data": {"result": "remote"},
    }
    config = {"workspace": str(tmp_path), "script_host_id": "b" * 32}
    (read,) = harness_controls(event, config)["state_updates"]
    assert read["value"]["version"] is None
    config["script_host_id"] = "a" * 32
    (local,) = harness_controls(event, config)["state_updates"]
    assert local["value"]["version"]


@pytest.mark.parametrize("reader", ["cat jump/../guide.md", "head jump/../guide.md guide2.md"])
def test_symlink_parent_cannot_credit_another_document(tmp_path: Path, reader: str) -> None:
    (tmp_path / "guide.md").write_text("root")
    (tmp_path / "elsewhere/sub").mkdir(parents=True)
    (tmp_path / "elsewhere/guide.md").write_text("other")
    (tmp_path / "jump").symlink_to(tmp_path / "elsewhere/sub")
    body = (
        "other"
        if reader.startswith("cat")
        else ("==> jump/../guide.md <==\nother\n\n==> guide2.md <==\nsecond\n")
    )
    event = {
        "context": {"conversation_id": "link", "labels": {"omnigent.required_docs": "guide.md"}},
        "type": "tool_result",
        "request_data": {"name": "Bash", "arguments": {"command": reader}},
        "data": {"result": body},
    }
    assert not harness_controls(event, {"workspace": str(tmp_path)}).get("state_updates")


@pytest.mark.parametrize("child", [False, True])
async def test_spec_required_docs_on_first_result(
    conversation_store: SqlAlchemyConversationStore, child: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from omnigent.spec.types import GuardrailsSpec, LabelDef

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    guards = GuardrailsSpec(labels={"omnigent.required_docs": LabelDef(initial="guide.md")})
    spec = AgentSpec(spec_version=1, name="leaf", guardrails=guards)
    conv = conversation_store.create_conversation()
    if child:
        spec = AgentSpec(spec_version=1, name="root", sub_agents=[spec])
        conv = conversation_store.create_conversation(
            kind="sub_agent", parent_conversation_id=conv.id, sub_agent_name="leaf"
        )
    applies = any_policies_apply(
        spec=spec,
        conversation_id=conv.id,
        default_policies=None,
        policy_store=None,
        phase=Phase.TOOL_RESULT,
        tool_name="Read",
        conversation=conv,
    )
    engine = build_policy_engine(
        spec=spec, conversation_id=conv.id, conversation_store=conversation_store
    )
    await engine.evaluate(
        EvaluationContext(
            phase=Phase.TOOL_RESULT,
            tool_name="Read",
            request_data={"name": "Read", "arguments": {"file_path": "guide.md"}},
            content={"result": "guide"},
        )
    )
    assert applies and any(k.startswith("required_doc_") for k in engine.session_state)


async def test_remote_document_uses_workspace_even_without_local_stat(
    conversation_store: SqlAlchemyConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "0")
    conv = conversation_store.create_conversation(
        workspace="/repo", labels={"omnigent.required_docs": "guide.md"}
    )
    engine = build_policy_engine(
        spec=AgentSpec(spec_version=1, name="test"),
        conversation_id=conv.id,
        conversation_store=conversation_store,
    )
    for path, expected in (("guide.md", False), ("../guide.md", True)):
        await engine.evaluate(
            EvaluationContext(
                phase=Phase.TOOL_RESULT,
                tool_name="Read",
                request_data={
                    "name": "Read",
                    "arguments": {"file_path": path},
                    "cwd": "/repo/sub",
                },
                content={"result": "guide"},
            )
        )
        evidence = [v for k, v in engine.session_state.items() if k.startswith("required_doc_")]
        assert bool(evidence) == expected
        if expected:
            assert evidence[0]["version"] is None


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("Bash", {"command": "cd sub && bash ../job.sh"}),
        ("exec_command", {"cmd": "../job.sh", "workdir": "sub"}),
        ("sys_os_shell", {"command": "cd sub && python3 ../job.py"}),
    ],
)
def test_script_parent_inside_project(tmp_path: Path, tool: str, args: dict[str, str]) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "job.sh").write_text("git push origin feature")
    (tmp_path / "job.py").write_text("import os\nos.system('git push origin feature')")
    event = {"type": "tool_call", "data": {"name": tool, "arguments": args}}
    assert harness_controls(event, {"workspace": str(tmp_path)})["result"] == "ASK"


def test_script_parent_requires_real_directories_inside_root(tmp_path: Path) -> None:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "job.sh").write_text("git push origin feature")
    (root / "link").symlink_to(tmp_path, target_is_directory=True)
    for name in ("link/../", "missing/../", "job.sh/../", "../workspace/"):
        result = harness_controls(_shell(f"sh {name}job.sh"), {"workspace": str(root)})
        assert result["result"] == "ALLOW"


def test_same_launcher_in_two_subtrees_uses_each_workdir(tmp_path: Path, monkeypatch) -> None:
    from omnigent.policies.builtins import _local_scripts

    launcher = tmp_path / "launch.sh"
    launcher.write_text("sh task.sh")
    sub = tmp_path / "sub"
    sub.mkdir()
    (tmp_path / "task.sh").write_text("echo ok")
    (sub / "task.sh").write_text("git push --force origin main")
    reads = []
    original = _local_scripts._source

    def track(root, path):
        reads.append(path)
        return original(root, path)

    monkeypatch.setattr(_local_scripts, "_source", track)
    result = harness_controls(
        _shell(f"sh launch.sh && cd sub && sh {launcher}"), {"workspace": str(tmp_path)}
    )
    assert result["result"] == "DENY"
    assert reads.count(launcher) == 1


@pytest.mark.parametrize(
    ("runner", "explicit_workspace", "remote", "expected"),
    [
        ("shared", False, False, PolicyAction.ASK),
        ("shared", True, False, PolicyAction.DENY),
        ("other", False, False, PolicyAction.ALLOW),
        (None, False, False, PolicyAction.ALLOW),
        ("shared", False, True, PolicyAction.ALLOW),
        ("shared", True, True, PolicyAction.ALLOW),
    ],
)
async def test_runner_bound_child_uses_only_its_effective_workspace(
    tmp_path: Path, conversation_store, monkeypatch, runner, explicit_workspace, remote, expected
) -> None:
    from omnigent.host.identity import HostIdentity

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "1")
    monkeypatch.setattr(
        "omnigent.host.identity.load_host_identity_if_present",
        lambda: HostIdentity(host_id="a" * 32, name="local"),
    )
    other = tmp_path / "worktree"
    other.mkdir()
    (tmp_path / "job.sh").write_text("git push origin feature")
    (other / "job.sh").write_text("git push --force origin main")
    root = conversation_store.create_conversation(
        workspace=str(tmp_path), runner_id="shared", host_id=("b" if remote else "a") * 32
    )
    child = conversation_store.create_conversation(
        parent_conversation_id=root.id,
        runner_id=runner,
        workspace=str(other) if explicit_workspace else None,
    )
    engine = build_policy_engine(
        spec=_spec(tmp_path), conversation_id=child.id, conversation_store=conversation_store
    )
    assert (
        await _decide(engine, {"name": "Bash", "arguments": {"command": "bash job.sh"}})
        == expected
    )


async def test_runner_bound_worker_keeps_own_read_and_uses_root_file_version(
    tmp_path: Path, conversation_store, monkeypatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "1")
    doc = tmp_path / "rules.md"
    doc.write_text("first")
    nested = tmp_path / "nested"
    nested.mkdir()
    labels = {"omnigent.required_docs": doc.name}
    root = conversation_store.create_conversation(
        workspace=str(tmp_path), runner_id="r", labels=labels
    )
    worker = conversation_store.create_conversation(
        parent_conversation_id=root.id, runner_id="r", labels=labels
    )
    spec = _spec(tmp_path)

    def engine(cid):
        return build_policy_engine(
            spec=spec, conversation_id=cid, conversation_store=conversation_store
        )

    await engine(worker.id).evaluate(
        EvaluationContext(
            phase=Phase.TOOL_RESULT,
            tool_name="Read",
            request_data={
                "name": "Read",
                "cwd": str(nested),
                "arguments": {"file_path": "../rules.md"},
            },
            content={"result": "first"},
        )
    )
    plan: dict[str, object] = {"name": "sys_journal_write_plan", "arguments": {}}
    assert await _decide(engine(worker.id), plan) == PolicyAction.ALLOW
    assert await _decide(engine(root.id), plan) == PolicyAction.DENY
    doc.write_text("changed")
    assert await _decide(engine(worker.id), plan) == PolicyAction.DENY


@pytest.mark.parametrize("explicit", [True, False])
@pytest.mark.parametrize("remote", [True, False])
async def test_grandchild_uses_nearest_worker_host_and_worktree(
    tmp_path: Path, conversation_store, monkeypatch, explicit, remote
) -> None:
    from omnigent.host.identity import HostIdentity
    from omnigent.server.verification_files import snapshot

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "1")
    monkeypatch.setattr(
        "omnigent.host.identity.load_host_identity_if_present",
        lambda: HostIdentity(host_id="a" * 32, name="local"),
    )
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (tmp_path / "job.sh").write_text("echo root")
    (worktree / "job.sh").write_text("git push --force origin main")
    root = conversation_store.create_conversation(
        workspace=str(tmp_path), runner_id="root-runner", host_id="a" * 32
    )
    worker = conversation_store.create_conversation(
        parent_conversation_id=root.id,
        workspace=str(worktree),
        runner_id="worker",
        host_id=("b" if remote else "a") * 32,
    )
    grandchild = conversation_store.create_conversation(
        parent_conversation_id=worker.id,
        runner_id="worker",
        workspace=str(worktree) if explicit else None,
    )
    engine = build_policy_engine(
        spec=_spec(tmp_path), conversation_id=grandchild.id, conversation_store=conversation_store
    )
    action = await _decide(engine, {"name": "Bash", "arguments": {"command": "bash job.sh"}})
    assert action == (PolicyAction.ALLOW if remote else PolicyAction.DENY)
    steps = [{"id": "check", "verify_files": ["job.sh"]}]
    assert snapshot(grandchild, steps, conversation_store) == snapshot(worker, steps)
