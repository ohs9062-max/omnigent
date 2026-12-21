"""Worker token controls: the gate and the headless agent CLI rule."""

from __future__ import annotations

from pathlib import Path

import pytest

from omnigent.policies.builtins.worker_routing import (
    ask_on_headless_agent_cli,
    worker_token_controls_apply,
)
from omnigent.policies.types import EvaluationContext
from omnigent.runtime.policies.builder import any_policies_apply, build_policy_engine
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.spec.parser import parse
from omnigent.spec.types import AgentSpec, Phase, PolicyAction
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore


def _spec(tmp_path: Path) -> AgentSpec:
    (tmp_path / "config.yaml").write_text("spec_version: 1\nname: wr-probe\n")
    return parse(tmp_path)


def _shell(command: str, tool: str = "Bash") -> dict[str, object]:
    return {"type": "tool_call", "data": {"name": tool, "arguments": {"command": command}}}


def test_gate_on_by_default_with_a_kill_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    assert worker_token_controls_apply()
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    assert worker_token_controls_apply()
    monkeypatch.setenv(FEATURES_ENV_VAR, "-worker_token_controls")
    assert not worker_token_controls_apply()
    monkeypatch.setenv(FEATURES_ENV_VAR, "worker_token_controls,not_a_feature")
    assert not worker_token_controls_apply()  # unreadable: the behavior before the feature


def test_gate_does_not_resolve_unless_named(monkeypatch: pytest.MonkeyPatch) -> None:
    from omnigent.server import feature_flags

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")

    def fail(*_a: object, **_k: object) -> None:
        raise AssertionError("resolved on the default path")

    monkeypatch.setattr(feature_flags, "resolve_feature_flags", fail)
    assert worker_token_controls_apply()


def test_flag_definition_stays_default_on_so_the_env_shortcut_is_exact() -> None:
    from omnigent.server.feature_flags import FEATURE_DEFINITIONS, Feature

    (definition,) = [d for d in FEATURE_DEFINITIONS if d.feature is Feature.WORKER_TOKEN_CONTROLS]
    assert definition.default_enabled and definition.follows is None


@pytest.mark.parametrize(
    "command",
    [
        "codex exec 'fix the test'",
        "codex e -m gpt -s danger-full-access 'task'",
        "codex -c x=1 exec task",
        "TH_SHIM=0 CODEX_HOME=~/.codex-clean codex exec -m m 'task'",
        "cd /repo && timeout 600 codex exec task",
        "nohup /usr/local/bin/codex exec task > log 2>&1 &",
        "env -u FOO A=1 codex exec task",
        "claude -p 'say ok'",
        "claude --model haiku --print 'say ok' --output-format json",
        "cat task.md | claude -p",
    ],
)
def test_asks_before_a_headless_agent_cli(command: str) -> None:
    decision = ask_on_headless_agent_cli(_shell(command))
    assert decision["result"] == "ASK"
    assert "sys_session_create" in decision["reason"]


@pytest.mark.parametrize(
    "command",
    [
        "codex --version",
        "codex login status",
        "codex resume --last",
        "claude --version",
        "claude mcp list",
        "claude",
        "grep -rn 'codex exec' docs/",
        "echo claude -p",
        "git log --grep claude",
        "ls ~/.codex/sessions",
    ],
)
def test_allows_everything_else(command: str) -> None:
    assert ask_on_headless_agent_cli(_shell(command)) == {"result": "ALLOW"}


def test_reads_only_shell_tools_and_string_commands() -> None:
    assert ask_on_headless_agent_cli(_shell("codex exec x", tool="Read"))["result"] == "ALLOW"
    assert (
        ask_on_headless_agent_cli(_shell("codex exec x", tool="sys_os_shell"))["result"] == "ASK"
    )
    bad = {"type": "tool_call", "data": {"name": "Bash", "arguments": {"command": ["codex"]}}}
    assert ask_on_headless_agent_cli(bad)["result"] == "ALLOW"
    assert ask_on_headless_agent_cli({"type": "llm_response"})["result"] == "ALLOW"


def test_a_failing_parse_allows(monkeypatch: pytest.MonkeyPatch) -> None:
    from omnigent.policies.builtins import worker_routing

    def boom(_command: str) -> list[list[str]]:
        raise RuntimeError("parse failed")

    monkeypatch.setattr(worker_routing, "_shell_statements", boom)
    assert ask_on_headless_agent_cli(_shell("codex exec x")) == {"result": "ALLOW"}


async def _decide(engine: object, command: str) -> PolicyAction:
    content = {"name": "Bash", "arguments": {"command": command}}
    result = await engine.evaluate(  # type: ignore[attr-defined]
        EvaluationContext(phase=Phase.TOOL_CALL, content=content, tool_name="Bash")
    )
    return result.action


@pytest.mark.asyncio
async def test_engine_asks_in_parent_and_child_unless_disabled(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    parent = conversation_store.create_conversation()
    child = conversation_store.create_conversation(parent_conversation_id=parent.id)
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    for conv in (parent, child):
        engine = build_policy_engine(
            spec=spec, conversation_id=conv.id, conversation_store=conversation_store
        )
        assert await _decide(engine, "codex exec task") == PolicyAction.ASK
        assert await _decide(engine, "ls") == PolicyAction.ALLOW
    monkeypatch.setenv(FEATURES_ENV_VAR, "-worker_token_controls")
    engine = build_policy_engine(
        spec=spec, conversation_id=parent.id, conversation_store=conversation_store
    )
    assert await _decide(engine, "codex exec task") == PolicyAction.ALLOW


def test_fast_path_closes_with_the_one_gate(
    tmp_path: Path,
    conversation_store: SqlAlchemyConversationStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = _spec(tmp_path)
    conv = conversation_store.create_conversation()

    def applies(tool: str) -> bool:
        return any_policies_apply(
            spec=spec,
            conversation_id=conv.id,
            default_policies=None,
            policy_store=None,
            phase=Phase.TOOL_CALL,
            tool_name=tool,
            conversation=conv,
        )

    # One gate (OD-7): with harness controls off the routing rule is off too.
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    assert not applies("Bash")
    assert not applies("Read")
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls,-worker_token_controls")
    assert not applies("Bash")
