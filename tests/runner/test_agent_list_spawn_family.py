"""``sys_agent_list`` hides agents a pinned session could never spawn.

A Smart Routing session pinned to one harness routes its spawns inside its
own model family, so a built-in agent from another family is not launchable
for it — and advertising it produced exactly the reported defect: a pinned
codex session spawning a claude child that routing then declined after the
fact. The listing is filtered at the source instead.

Auto-harness sessions (the router owns their family) and plain sessions (no
routing at all) see the whole surface, unchanged. A plain session never even
reaches the server for the confinement answer: the runner already knows it
has no routing armed.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest

from omnigent.runner import tool_dispatch
from omnigent.runner.subagent_routing import (
    AUTO_HARNESS_LABEL_KEY,
    SessionRoutingClass,
    forget_session_routing_class,
    remember_session_routing_class,
)
from omnigent.runner.tool_dispatch import execute_tool

_BUILTINS = [
    {"id": "ag_claude", "name": "claude-code", "harness": "claude-native"},
    {"id": "ag_codex", "name": "codex", "harness": "codex-native"},
    {"id": "ag_pi", "name": "pi", "harness": "pi"},
    {"id": "ag_unknown", "name": "mystery", "harness": None},
]

_PINNED = SessionRoutingClass(routing_enabled=True)
_AUTO = SessionRoutingClass(routing_enabled=True, auto_harness=True)


@pytest.fixture(autouse=True)
def _clean_session_state() -> Iterator[None]:
    yield
    forget_session_routing_class("conv_parent")
    tool_dispatch.forget_spawn_family("conv_parent")


def _handler(
    session: dict[str, Any],  # type: ignore[explicit-any]
    seen: list[str],
) -> Any:  # type: ignore[explicit-any]
    """Build a MockTransport handler serving *session* as the caller's row."""

    async def _serve(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/v1/agents":
            return httpx.Response(200, json={"data": _BUILTINS})
        if request.url.path == "/v1/sessions":
            return httpx.Response(200, json={"data": []})
        if request.url.path == "/v1/sessions/conv_parent":
            return httpx.Response(200, json=session)
        return httpx.Response(404, json={"error": str(request.url)})

    return _serve


async def _run(handler: Any, seen: list[str]) -> dict[str, Any]:  # type: ignore[explicit-any]
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://server",
    ) as server_client:
        output = await execute_tool(
            tool_name="sys_agent_list",
            arguments="{}",
            server_client=server_client,
            conversation_id="conv_parent",
        )
    return json.loads(output)


async def _agent_list(session: dict[str, Any], seen: list[str]) -> dict[str, Any]:  # type: ignore[explicit-any]
    return await _run(_handler(session, seen), seen)


def _names(listing: dict[str, Any]) -> list[str]:  # type: ignore[explicit-any]
    return [row["name"] for row in listing["builtins"]]


@pytest.mark.asyncio
async def test_pinned_routed_session_sees_only_its_own_family() -> None:
    remember_session_routing_class("conv_parent", _PINNED)
    seen: list[str] = []
    listing = await _agent_list(
        {
            "id": "conv_parent",
            "harness": "codex-native",
            "subagent_routing_override": "on",
            "labels": {},
        },
        seen,
    )
    # Every other family goes — the same rule the routing decline applies,
    # where pi is its own family. An agent whose harness resolves to no
    # family stays: nothing proves it is out of family.
    assert _names(listing) == ["codex", "mystery"]


@pytest.mark.asyncio
async def test_auto_harness_session_sees_every_family() -> None:
    remember_session_routing_class("conv_parent", _AUTO)
    seen: list[str] = []
    listing = await _agent_list(
        {
            "id": "conv_parent",
            "harness": "codex-native",
            "subagent_routing_override": "on",
            "labels": {AUTO_HARNESS_LABEL_KEY: "1"},
        },
        seen,
    )
    assert _names(listing) == ["claude-code", "codex", "pi", "mystery"]
    assert "/v1/sessions/conv_parent" in seen


@pytest.mark.asyncio
async def test_plain_session_still_looks_up_host_readiness() -> None:
    seen: list[str] = []
    listing = await _agent_list(
        {
            "id": "conv_parent",
            "harness": "codex-native",
            "subagent_routing_override": "on",
            "labels": {},
        },
        seen,
    )
    assert _names(listing) == ["claude-code", "codex", "pi", "mystery"]
    assert "/v1/sessions/conv_parent" in seen


@pytest.mark.asyncio
async def test_routed_session_with_subagent_routing_off_sees_every_family() -> None:
    remember_session_routing_class("conv_parent", _PINNED)
    seen: list[str] = []
    listing = await _agent_list(
        {
            "id": "conv_parent",
            "harness": "codex-native",
            "subagent_routing_override": None,
            "labels": {},
        },
        seen,
    )
    assert _names(listing) == ["claude-code", "codex", "pi", "mystery"]


@pytest.mark.asyncio
async def test_unreadable_session_leaves_the_listing_alone() -> None:
    remember_session_routing_class("conv_parent", _PINNED)
    seen: list[str] = []

    async def _serve(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/v1/agents":
            return httpx.Response(200, json={"data": _BUILTINS})
        if request.url.path == "/v1/sessions":
            return httpx.Response(200, json={"data": []})
        return httpx.Response(500, json={"error": "boom"})

    assert _names(await _run(_serve, seen)) == ["claude-code", "codex", "pi", "mystery"]
    assert "/v1/sessions/conv_parent" in seen


@pytest.mark.asyncio
async def test_timed_out_lookup_fails_open_to_the_full_listing() -> None:
    remember_session_routing_class("conv_parent", _PINNED)
    seen: list[str] = []

    async def _serve(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/v1/agents":
            return httpx.Response(200, json={"data": _BUILTINS})
        if request.url.path == "/v1/sessions":
            return httpx.Response(200, json={"data": []})
        raise httpx.ReadTimeout("wedged server", request=request)

    assert _names(await _run(_serve, seen)) == ["claude-code", "codex", "pi", "mystery"]
    assert "/v1/sessions/conv_parent" in seen


def test_confinement_lookup_budget_stays_short() -> None:
    assert tool_dispatch._SPAWN_FAMILY_TIMEOUT_S <= 5.0


@pytest.mark.asyncio
async def test_repeat_listings_reuse_the_cached_confinement() -> None:
    remember_session_routing_class("conv_parent", _PINNED)
    seen: list[str] = []
    session = {
        "id": "conv_parent",
        "harness": "codex-native",
        "subagent_routing_override": "on",
        "labels": {},
    }
    assert _names(await _agent_list(session, seen)) == ["codex", "mystery"]
    assert _names(await _agent_list(session, seen)) == ["codex", "mystery"]
    assert seen.count("/v1/sessions/conv_parent") == 3  # One routing lookup, two readiness reads.


def _history(monkeypatch: pytest.MonkeyPatch, items: list[dict[str, Any]]) -> None:
    from omnigent.runner import app as runner_app

    monkeypatch.setitem(runner_app._session_histories_ref, "conv_parent", items)


def _user(text: str, item_id: str | None = None) -> dict[str, Any]:
    return {
        "type": "message",
        "role": "user",
        "content": [{"type": "input_text", "text": text}],
        "id": item_id,
    }


def test_original_request_block_has_first_and_latest_real_user_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(
        monkeypatch,
        [
            _user("old", "item_1"),
            _user("fix the bug", "item_2"),
            _user("[System: sub-agent a/b finished (completed)]", "item_3"),
            {"type": "function_call_output", "output": "tool result"},
            {"type": "message", "role": "assistant", "content": "ok"},
        ],
    )
    block = tool_dispatch._original_request_block("conv_parent")
    sha = hashlib.sha256(b"fix the bug").hexdigest()[:12]
    assert block == (
        "\n\n[Original user request (parent session conv_parent, item item_1, "
        f"sha256 {hashlib.sha256(b'old').hexdigest()[:12]}) — verbatim]\nold"
        "\n\n[Latest user request (parent session conv_parent, item item_2, "
        f"sha256 {sha}) — verbatim]\nfix the bug"
    )


def test_original_request_block_caps_long_text_and_points_at_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("x" * 4500)])
    block = tool_dispatch._original_request_block("conv_parent")
    assert "item history[0], sha256 " in block
    assert "x" * 4000 in block and "x" * 4001 not in block
    assert (
        "[truncated 500 chars — read with sys_session_get_history conversation_id=conv_parent"
        in block
    )


def test_original_request_block_omitted_without_user_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("[System: wake]"), {"type": "message", "role": "assistant"}])
    assert tool_dispatch._original_request_block("conv_parent") == ""
    assert tool_dispatch._original_request_block("conv_unknown") == ""


@pytest.mark.asyncio
async def test_managed_initial_input_and_config_path_first_message_carry_original_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("fix the bug", "item_2")])
    block = tool_dispatch._original_request_block("conv_parent")
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/info":
            return httpx.Response(
                200, json={"request_managed_sandbox_host_id": True, "sibling_sessions": True}
            )
        seen["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": "conv_m", "agent_id": "worker"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://server"
    ) as client:
        await tool_dispatch.execute_tool(
            tool_name="sys_session_create",
            arguments=json.dumps({"agent_id": "worker", "placement": "managed", "message": "Go"}),
            server_client=client,
            conversation_id="conv_parent",
        )
    sent = seen["body"]["initial_input"]["data"]["content"][0]["text"]
    assert sent == "Go" + block

    # config_path creates reach the same finalizer with the first message.
    captured: list[str] = []

    async def fake_send(child_id: str, text: str, **_kw: Any) -> str:
        captured.append(text)
        return json.dumps({"status": "queued"})

    monkeypatch.setattr(tool_dispatch, "_send_to_existing_session", fake_send)
    await tool_dispatch._finalize_created_session(
        {"id": "conv_c", "status": "created"},
        conversation_id="conv_parent",
        agent_id="ag_x",
        title="t",
        message="Go",
        server_client=client,
        publish_event=None,
    )
    assert captured == ["Go" + block]


def test_original_request_block_truncates_to_fit_cap_instead_of_dropping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("a" * 3000, "item_1"), _user("b" * 3000, "item_2")])
    full = tool_dispatch._original_request_block("conv_parent")
    cap = 2500
    block = tool_dispatch._original_request_block("conv_parent", cap)
    assert 0 < len(block) <= cap < len(full)
    assert "item_1" in block and "item_2" in block and "sha256 " in block
    assert block.count("sys_session_get_history conversation_id=conv_parent") == 2


def test_original_request_block_omitted_with_warning_only_when_refs_do_not_fit(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _history(monkeypatch, [_user("a" * 3000, "item_1")])
    with caplog.at_level("WARNING"):
        assert tool_dispatch._original_request_block("conv_parent", 50) == ""
    assert "omitted" in caplog.text


def test_with_original_request_keeps_message_plus_block_under_message_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("x" * 4000, "item_1")])
    cap = tool_dispatch.LEGACY_SESSION_MESSAGE_MAX_CHARS
    message = "m" * (cap - 1500)
    out = tool_dispatch._with_original_request(message, "conv_parent")
    assert out.startswith(message) and len(out) > len(message) and len(out) <= cap


def test_with_original_request_attaches_once_per_child(monkeypatch: pytest.MonkeyPatch) -> None:
    _history(monkeypatch, [_user("fix the bug", "item_1")])
    monkeypatch.setattr(tool_dispatch, "_original_request_sent", {})
    first = tool_dispatch._with_original_request("go", "conv_parent", "conv_kid")
    tool_dispatch._original_request_sent.setdefault("conv_parent", set()).add("conv_kid")
    again = tool_dispatch._with_original_request("go", "conv_parent", "conv_kid")
    other = tool_dispatch._with_original_request("go", "conv_parent", "conv_kid2")
    assert "fix the bug" in first and again == "go" and "fix the bug" in other


@pytest.mark.asyncio
async def test_send_to_existing_child_attaches_block_first_time_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("fix the bug", "item_1")])
    monkeypatch.setattr(tool_dispatch, "_original_request_sent", {})
    sent: list[str] = []

    async def fake_send(child_id: str, text: str, **_kw: Any) -> str:
        sent.append(text)
        return "{}"

    monkeypatch.setattr(tool_dispatch, "_send_to_existing_session", fake_send)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(500)), base_url="http://server"
    ) as client:
        for _ in range(2):
            out = await tool_dispatch.execute_tool(
                tool_name="sys_session_send",
                arguments=json.dumps({"session_id": "conv_kid", "args": {"input": "next"}}),
                server_client=client,
                conversation_id="conv_parent",
                session_inbox=asyncio.Queue(),
            )
    assert len(sent) == 2, out
    assert "fix the bug" in sent[0] and sent[1] == "next"


@pytest.mark.asyncio
async def test_failed_send_does_not_mark_original_request_delivered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _history(monkeypatch, [_user("original", "item_1")])
    monkeypatch.setattr(tool_dispatch, "_original_request_sent", {})
    sent: list[str] = []

    async def fake_send(child_id: str, message: str, **kwargs: Any) -> str:
        sent.append(message)
        return "Error: failed" if len(sent) == 1 else "{}"

    monkeypatch.setattr(tool_dispatch, "_send_to_existing_session", fake_send)
    for _ in range(3):
        await tool_dispatch._send_with_original_request("kid", "go", conversation_id="conv_parent")
    assert "original" in sent[0] and "original" in sent[1] and sent[2] == "go"
