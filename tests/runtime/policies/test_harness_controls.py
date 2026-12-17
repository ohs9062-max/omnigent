"""Harness control bundle: gate (flag + session opt-out), inheritance and the spawn rule."""

from __future__ import annotations

from pathlib import Path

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


def test_gate_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    assert not harness_controls_apply()


def test_gate_on_and_opt_out(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    assert harness_controls_apply()
    assert harness_controls_apply({}, None)
    assert not harness_controls_apply({}, {HARNESS_CONTROLS_LABEL_KEY: "off"})
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls,-harness_controls")
    assert not harness_controls_apply()


def test_bad_features_env_leaves_gate_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "no_such_feature")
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
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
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

    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    assert not applies()
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    assert applies()
