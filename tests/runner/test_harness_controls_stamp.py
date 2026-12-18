"""The server's harness-controls decision reaches a session's launch env as a stamp."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest

from omnigent.policies.builtins.harness_controls import (
    HARNESS_CONTROLS_LABEL_KEY,
    harness_controls_stamped,
)
from omnigent.runner.app import create_runner_app
from omnigent.runner.identity import HARNESS_CONTROLS_ENV_VAR
from omnigent.runner.resource_registry import SessionResourceRegistry
from omnigent.runner.session_init_protocol import (
    SESSION_INIT_PAYLOAD_KEY,
    build_runner_session_init_payload,
)
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.server.session_provenance import with_execution_source
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore

_AGENT_ID = uuid4().hex


async def _stamped_body(conversations: SqlAlchemyConversationStore, session_id: str) -> dict:
    session = conversations.get_conversation(session_id)
    assert session is not None
    return await with_execution_source(
        build_runner_session_init_payload(session, server_version="test"),
        session,
        conversations=conversations,
    )


async def _launch_env(body: dict) -> dict[str, str]:
    registry = SessionResourceRegistry()
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _request: httpx.Response(404)),
        base_url="http://server.test",
    ) as server:
        app = create_runner_app(
            process_manager=Mock(get_client=AsyncMock()),
            server_client=server,
            resource_registry=registry,
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://runner.test"
        ) as runner:
            response = await asyncio.wait_for(runner.post("/v1/sessions", json=body), timeout=60)
            assert response.is_success, response.text
    return registry.client_surface_env(body["session_id"])


def _envelope(body: dict) -> dict:
    return body[SESSION_INIT_PAYLOAD_KEY]


async def test_flag_off_stamps_nothing(db_uri: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    conversations = SqlAlchemyConversationStore(db_uri)
    root = conversations.create_conversation(agent_id=_AGENT_ID)
    child = conversations.create_conversation(agent_id=_AGENT_ID, parent_conversation_id=root.id)
    body = await _stamped_body(conversations, child.id)
    assert "harness_controls" not in _envelope(body)
    assert HARNESS_CONTROLS_ENV_VAR not in await _launch_env(body)


async def test_legacy_server_and_unknown_init_field_leave_controls_off(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    conversations = SqlAlchemyConversationStore(db_uri)
    session = conversations.create_conversation(agent_id=_AGENT_ID)
    body = build_runner_session_init_payload(session, server_version="legacy")
    _envelope(body)["future_runner_field"] = {"unknown": True}
    assert "harness_controls" not in _envelope(body)
    assert HARNESS_CONTROLS_ENV_VAR not in await _launch_env(body)


async def test_flag_on_stamps_the_launch_env_of_root_and_child(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    conversations = SqlAlchemyConversationStore(db_uri)
    root = conversations.create_conversation(agent_id=_AGENT_ID)
    child = conversations.create_conversation(agent_id=_AGENT_ID, parent_conversation_id=root.id)
    for session in (root, child):
        body = await _stamped_body(conversations, session.id)
        assert _envelope(body)["harness_controls"] is True
        env = await _launch_env(body)
        assert env[HARNESS_CONTROLS_ENV_VAR] == "1"
        assert harness_controls_stamped(env)


async def test_opt_out_label_on_session_or_root_leaves_the_stamp_off(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    conversations = SqlAlchemyConversationStore(db_uri)
    off = {HARNESS_CONTROLS_LABEL_KEY: "off"}
    own = conversations.create_conversation(agent_id=_AGENT_ID, labels=off)
    root = conversations.create_conversation(agent_id=_AGENT_ID, labels=off)
    child = conversations.create_conversation(agent_id=_AGENT_ID, parent_conversation_id=root.id)
    for session in (own, child):
        body = await _stamped_body(conversations, session.id)
        assert "harness_controls" not in _envelope(body)
        assert HARNESS_CONTROLS_ENV_VAR not in await _launch_env(body)


async def test_a_failed_root_lookup_leaves_the_stamp_off(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    conversations = SqlAlchemyConversationStore(db_uri)
    root = conversations.create_conversation(agent_id=_AGENT_ID)
    child = conversations.create_conversation(agent_id=_AGENT_ID, parent_conversation_id=root.id)
    session = conversations.get_conversation(child.id)
    assert session is not None

    def unavailable(_session_id: str) -> None:
        raise RuntimeError("Metadata database unavailable")

    monkeypatch.setattr(conversations, "get_conversation", unavailable)
    body = await with_execution_source(
        build_runner_session_init_payload(session, server_version="test"),
        session,
        conversations=conversations,
    )
    assert "harness_controls" not in _envelope(body)


async def test_a_later_init_without_the_stamp_clears_it(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    conversations = SqlAlchemyConversationStore(db_uri)
    session = conversations.create_conversation(agent_id=_AGENT_ID)
    registry = SessionResourceRegistry()
    registry.set_harness_controls(session.id, True)
    assert registry.client_surface_env(session.id)[HARNESS_CONTROLS_ENV_VAR] == "1"
    registry.set_harness_controls(session.id, None)  # an older or flag-off server sends none
    assert HARNESS_CONTROLS_ENV_VAR not in registry.client_surface_env(session.id)


def test_the_stamp_survives_the_env_scrubbers() -> None:
    from omnigent.inner.agent_env import BASE_ALLOW_EXACT, clean_agent_env
    from omnigent.inner.os_env import _DEFAULT_ENV_PASSTHROUGH

    assert HARNESS_CONTROLS_ENV_VAR in _DEFAULT_ENV_PASSTHROUGH
    assert HARNESS_CONTROLS_ENV_VAR in BASE_ALLOW_EXACT
    assert clean_agent_env(source={HARNESS_CONTROLS_ENV_VAR: "1"})[HARNESS_CONTROLS_ENV_VAR] == "1"
