"""Compaction tests for Codex forwarder."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from omnigent.harnesses.codex_native import forwarder as fwd
from omnigent.harnesses.codex_native.bridge import (
    CodexNativeBridgeState,
    codex_home_for_bridge_dir,
    write_bridge_state,
)
from omnigent.harnesses.codex_native.forwarder import _persist_codex_compaction_item
from tests.harnesses.codex_native.forwarder._support import (
    _RecordingClient,
)


@pytest.mark.asyncio
async def test_compaction_status_posts_and_dedupes_consecutive() -> None:
    """
    Compaction status mirrors as external_compaction_status, deduped (#1255).

    Codex may signal completion via both a ``contextCompaction`` item and a
    ``thread/compacted`` notification; consecutive identical statuses must
    not double-post (the spinner would flicker).
    """
    client = _RecordingClient()
    state = fwd._CodexForwarderState()

    await fwd._post_compaction_status(client, "conv_x", "in_progress", forwarder_state=state)
    await fwd._post_compaction_status(client, "conv_x", "completed", forwarder_state=state)
    # Duplicate completion (e.g. item then notification) is suppressed.
    await fwd._post_compaction_status(client, "conv_x", "completed", forwarder_state=state)

    assert [post[1] for post in client.posts] == [
        {"type": "external_compaction_status", "data": {"status": "in_progress"}},
        {"type": "external_compaction_status", "data": {"status": "completed"}},
    ]
    assert state.compaction_status_posted == "completed"


@pytest.mark.asyncio
async def test_completed_context_compaction_item_clears_spinner() -> None:
    """
    A completed ``contextCompaction`` item posts compaction-completed.

    It is a status edge, not transcript history, so it must clear the
    spinner without being appended as a conversation item.
    """
    client = _RecordingClient()
    state = fwd._CodexForwarderState()
    state.compaction_status_posted = "in_progress"

    await fwd._handle_completed_item(
        client,
        "conv_x",
        {
            "threadId": "thread_1",
            "turnId": "turn_1",
            "item": {"type": "contextCompaction", "id": "item_c"},
        },
        forwarder_state=state,
    )

    assert client.posts == [
        (
            "/v1/sessions/conv_x/events",
            {"type": "external_compaction_status", "data": {"status": "completed"}},
        )
    ]


# ---------------------------------------------------------------------------
# _persist_codex_compaction_item
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_persist_codex_compaction_item_posts_uuid_window_id(tmp_path: Path) -> None:
    """Codex's UUID window id is posted with the compaction checkpoint."""
    import json as _json

    codex_home = codex_home_for_bridge_dir(tmp_path)
    rollout = codex_home / "sessions" / "2026" / "09" / "05" / "rollout-thread_1.jsonl"
    rollout.parent.mkdir(parents=True)
    rollout.write_text(
        _json.dumps(
            {
                "type": "compacted",
                "payload": {
                    "replacement_history": [
                        {
                            "type": "message",
                            "role": "user",
                            "content": [{"type": "input_text", "text": "hi"}],
                        }
                    ],
                    "window_id": "01a070e2-2665-7d62-9b74-973decf239b7",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    write_bridge_state(
        tmp_path,
        CodexNativeBridgeState(
            session_id="conv_codex",
            socket_path="ws://127.0.0.1:9999",
            thread_id="thread_1",
            codex_home=str(codex_home),
            cwd="/tmp/workspace",
        ),
    )
    get_resp = MagicMock()
    get_resp.json.return_value = {"data": [{"id": "item_codex"}]}
    get_resp.raise_for_status = MagicMock()

    client = MagicMock()
    client.get = AsyncMock(return_value=get_resp)

    post_resp = MagicMock()
    post_resp.raise_for_status = MagicMock()
    client.post = AsyncMock(return_value=post_resp)

    await _persist_codex_compaction_item(
        client,
        session_id="conv_codex",
        bridge_dir=tmp_path,
    )

    client.post.assert_called_once()
    _url, kwargs = client.post.call_args
    body = kwargs["json"]
    assert body["type"] == "compaction"
    assert body["data"]["last_item_id"] == "item_codex"
    assert "Codex" in body["data"]["summary"]
    assert body["data"]["window_id"] == "01a070e2-2665-7d62-9b74-973decf239b7"
    assert body["data"]["compacted_messages"][0]["role"] == "user"


def test_compaction_persist_failure_reason_includes_server_body() -> None:
    """A rejected compaction persist must name the server's reason.

    ``raise_for_status`` reports only the status and URL, so a 400 on this POST
    left no way to tell which field the server objected to — the payload is
    assembled from Codex's rollout, so the answer is only in the response body.
    """
    request = httpx.Request("POST", "https://example.invalid/v1/sessions/conv_x/events")
    response = httpx.Response(
        400,
        request=request,
        text='{"error_code":"INVALID_PARAMETER_VALUE","message":"last_item_id not found"}',
    )
    exc = httpx.HTTPStatusError("400 Bad Request", request=request, response=response)

    reason = fwd._compaction_persist_failure_reason(exc)

    assert "400" in reason
    assert "last_item_id not found" in reason


def test_compaction_persist_failure_reason_handles_non_http_errors() -> None:
    """A non-HTTP failure still gets a one-line reason rather than an empty string."""
    assert fwd._compaction_persist_failure_reason(RuntimeError("boom")) == "RuntimeError: boom"


@pytest.mark.asyncio
async def test_persist_codex_compaction_item_empty_items_fallback() -> None:
    """When no items exist, last_item_id falls back to compact_boundary_ prefix."""
    empty_resp = MagicMock()
    empty_resp.json.return_value = {"data": []}
    empty_resp.raise_for_status = MagicMock()

    client = MagicMock()
    client.get = AsyncMock(return_value=empty_resp)

    post_resp = MagicMock()
    post_resp.raise_for_status = MagicMock()
    client.post = AsyncMock(return_value=post_resp)

    await _persist_codex_compaction_item(client, session_id="conv_codex")

    client.post.assert_called_once()
    _url, kwargs = client.post.call_args
    body = kwargs["json"]
    assert body["data"]["last_item_id"].startswith("compact_boundary_")
    assert "compacted_messages" not in body["data"]


@pytest.mark.parametrize("window_id", [2, "01a070e2-2665-7d62-9b74-973decf239b7"])
def test_read_compacted_history_extracts_replacement_history_and_window_id(
    tmp_path: Path,
    window_id: int | str,
) -> None:
    """_read_compacted_history returns replacement_history and window_id."""
    import json as _json

    rollout = tmp_path / "rollout.jsonl"
    lines = [
        _json.dumps({"type": "session_meta", "payload": {"id": "abc"}}),
        _json.dumps({"type": "response_item", "payload": {"type": "message", "role": "user"}}),
        _json.dumps(
            {
                "type": "compacted",
                "payload": {
                    "message": "summary",
                    "replacement_history": [
                        {
                            "type": "message",
                            "role": "user",
                            "content": [{"type": "input_text", "text": "hi"}],
                        },
                        {
                            "type": "compaction",
                            "encrypted_content": "gAAAA_test_token",
                        },
                    ],
                    "window_id": window_id,
                },
            }
        ),
    ]
    rollout.write_text("\n".join(lines) + "\n")

    result = fwd._read_compacted_history(rollout)

    assert result is not None
    assert result["window_id"] == window_id
    assert len(result["replacement_history"]) == 2
    assert result["replacement_history"][0]["type"] == "message"
    assert result["replacement_history"][0]["role"] == "user"
    assert result["replacement_history"][1]["type"] == "compaction"
    assert result["replacement_history"][1]["encrypted_content"] == "gAAAA_test_token"


def test_read_compacted_history_returns_none_for_no_compacted_entry(
    tmp_path: Path,
) -> None:
    """_read_compacted_history returns None when no Compacted entry exists."""
    import json as _json

    rollout = tmp_path / "rollout.jsonl"
    rollout.write_text(_json.dumps({"type": "session_meta", "payload": {"id": "abc"}}) + "\n")

    assert fwd._read_compacted_history(rollout) is None


@pytest.mark.asyncio
async def test_managed_compaction_stages_one_snapshot(tmp_path, monkeypatch):
    from omnigent.native import context_upkeep

    context_upkeep.write_compact_window(tmp_path, 120_000)
    write = AsyncMock(return_value=True)
    monkeypatch.setattr(context_upkeep, "write_context_state", write)
    state = fwd._CodexForwarderState()
    client = AsyncMock(spec=httpx.AsyncClient)
    client.post.return_value = httpx.Response(200)
    for _ in range(2):
        await fwd._handle_event(
            client,
            session_id="conv_x",
            bridge_dir=tmp_path,
            event={
                "method": "item/started",
                "params": {
                    "threadId": "thread_1",
                    "item": {"type": "contextCompaction", "id": "item_c"},
                },
            },
            usage_coalescer=MagicMock(),
            elicitation_tracker=MagicMock(),
            forwarder_state=state,
        )
    write.assert_awaited_once_with(client, "conv_x", tmp_path, reason="compaction")


@pytest.mark.asyncio
@pytest.mark.parametrize("race", [True, False])
async def test_rollover_rechecks_idle_bridge_and_preserves_new_input(tmp_path, monkeypatch, race):
    from omnigent.harnesses.codex_native.bridge import read_bridge_state, update_active_turn_id
    from omnigent.native import context_upkeep

    bridge = CodexNativeBridgeState("conv_x", "sock", "thread_old", str(tmp_path))
    write_bridge_state(tmp_path, bridge)
    context_upkeep.write_compact_window(tmp_path, 120_000)
    monkeypatch.setattr(
        "omnigent.native.request_context.build_context_state_block",
        AsyncMock(return_value="request and journal"),
    )
    state = fwd._CodexForwarderState(
        model="test", developer_instructions_known=True, collaboration_mode="default"
    )

    async def reply(method, params):
        if method == "thread/start":
            if race:
                update_active_turn_id(tmp_path, "new_input")
            return {"result": {"thread": {"id": "thread_new"}}}
        assert method == "turn/start"
        assert "request and journal" in params["input"][0]["text"]
        return {"result": {"turn": {"id": "recovery"}}}

    codex = MagicMock(request=AsyncMock(side_effect=reply))
    params: dict[str, object] = {"turn": {"error": {"codexErrorInfo": "contextWindowExceeded"}}}
    for _ in range(2):
        await fwd._recover_failed_compaction(
            AsyncMock(spec=httpx.AsyncClient), codex, "conv_x", tmp_path, bridge, state, params
        )
    current = read_bridge_state(tmp_path)
    assert current is not None
    assert current.thread_id == ("thread_old" if race else "thread_new")
    assert current.active_turn_id == ("new_input" if race else "recovery")
    assert codex.request.await_count == (1 if race else 2)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome",
    [
        "rejected",
        "interleaved",
        "late_ack",
        "timeout",
        "accepted",
        "other",
        "completed",
        "raced",
        "stalled",
    ],
)
async def test_rollover_turn_resolution_preserves_newer_input(tmp_path, monkeypatch, outcome):
    from omnigent.harnesses.codex_native.bridge import read_bridge_state, update_active_turn_id
    from omnigent.native import context_upkeep

    bridge = CodexNativeBridgeState("conv_x", "sock", "thread_old", str(tmp_path))
    write_bridge_state(tmp_path, bridge)
    context_upkeep.write_compact_window(tmp_path, 120_000)
    monkeypatch.setattr(
        "omnigent.native.request_context.build_context_state_block",
        AsyncMock(return_value="request and journal"),
    )
    state = fwd._CodexForwarderState(
        model="test", developer_instructions_known=True, collaboration_mode="default"
    )

    if outcome == "stalled":
        monkeypatch.setattr(fwd, "_ROLLOVER_START_TIMEOUT_SECONDS", 0.02)
    resume = ""
    needs_read = outcome in {"timeout", "accepted", "other", "completed", "raced", "stalled"}

    async def reply(method, params):
        nonlocal resume
        if method == "thread/start":
            return {"result": {"thread": {"id": "thread_new"}}}
        if method == "thread/read":
            assert params == {"threadId": "thread_new", "includeTurns": True}
            if outcome == "raced":
                update_active_turn_id(tmp_path, "user_turn")
            content = [{"type": "text", "text": "new input" if outcome == "other" else resume}]
            turn = {
                "id": "recovery",
                "status": "completed" if outcome == "completed" else "inProgress",
                "items": [{"type": "userMessage", "content": content}],
            }
            thread = {"id": "thread_new", "turns": [] if outcome == "timeout" else [turn]}
            return {"result": {"thread": thread}}
        assert method == "turn/start"
        if outcome in {"interleaved", "late_ack"}:
            update_active_turn_id(tmp_path, "user_turn")
        resume = params["input"][0]["text"]
        if outcome == "stalled":
            await asyncio.sleep(1)
            pytest.fail("unbounded wait for turn/start")
        if needs_read:
            raise TimeoutError
        if outcome == "late_ack":
            return {"result": {"turn": {"id": "stale"}}}
        raise fwd.CodexAppServerResponseError({"code": -32602, "message": "invalid turn"})

    codex = MagicMock(request=AsyncMock(side_effect=reply))
    await fwd._recover_failed_compaction(
        AsyncMock(spec=httpx.AsyncClient),
        codex,
        "conv_x",
        tmp_path,
        bridge,
        state,
        {"turn": {"error": {"codexErrorInfo": "contextWindowExceeded"}}},
    )
    current = read_bridge_state(tmp_path)
    assert current is not None
    assert current.thread_id == ("thread_old" if outcome == "rejected" else "thread_new")
    expected = None
    if outcome in {"interleaved", "late_ack", "raced"}:
        expected = "user_turn"
    if outcome in {"accepted", "stalled"}:
        expected = "recovery"
    assert current.active_turn_id == expected
    assert codex.request.await_count == (3 if needs_read else 2)
    assert sum(call.args[0] == "turn/start" for call in codex.request.await_args_list) == 1


@pytest.mark.asyncio
async def test_stalled_thread_start_preserves_original_bridge(tmp_path, monkeypatch):
    from omnigent.harnesses.codex_native.bridge import read_bridge_state
    from omnigent.native import context_upkeep

    bridge = CodexNativeBridgeState("conv_x", "sock", "thread_old", str(tmp_path))
    write_bridge_state(tmp_path, bridge)
    context_upkeep.write_compact_window(tmp_path, 120_000)
    monkeypatch.setattr(fwd, "_ROLLOVER_START_TIMEOUT_SECONDS", 0.02)
    monkeypatch.setattr(
        "omnigent.native.request_context.build_context_state_block",
        AsyncMock(return_value="request and journal"),
    )
    state = fwd._CodexForwarderState(
        model="test", developer_instructions_known=True, collaboration_mode="default"
    )

    async def stalled(method, params):
        assert method == "thread/start"
        await asyncio.sleep(1)
        pytest.fail("unbounded wait for thread/start")

    codex = MagicMock(request=AsyncMock(side_effect=stalled))
    await fwd._recover_failed_compaction(
        AsyncMock(spec=httpx.AsyncClient),
        codex,
        "conv_x",
        tmp_path,
        bridge,
        state,
        {"turn": {"error": {"codexErrorInfo": "contextWindowExceeded"}}},
    )
    assert read_bridge_state(tmp_path) == bridge
    codex.request.assert_awaited_once()


@pytest.mark.asyncio
async def test_new_input_during_snapshot_does_not_spend_rollover_cooldown(tmp_path, monkeypatch):
    from omnigent.harnesses.codex_native.bridge import update_active_turn_id
    from omnigent.native import context_upkeep

    bridge = CodexNativeBridgeState("conv_x", "sock", "thread_old", str(tmp_path))
    write_bridge_state(tmp_path, bridge)
    context_upkeep.write_compact_window(tmp_path, 120_000)
    snapshot = tmp_path / context_upkeep.CONTEXT_STATE_FILE
    snapshot.write_text("reason=resume\nnewer snapshot")

    async def capture(*args, **kwargs):
        update_active_turn_id(tmp_path, "user_turn")
        return "obsolete"

    monkeypatch.setattr("omnigent.native.request_context.build_context_state_block", capture)
    state = fwd._CodexForwarderState(
        model="test", developer_instructions_known=True, collaboration_mode="default"
    )
    codex = MagicMock(request=AsyncMock())
    await fwd._recover_failed_compaction(
        AsyncMock(spec=httpx.AsyncClient),
        codex,
        "conv_x",
        tmp_path,
        bridge,
        state,
        {"turn": {"error": {"codexErrorInfo": "contextWindowExceeded"}}},
    )
    codex.request.assert_not_awaited()
    assert state.last_rollover_at is None
    assert context_upkeep.take_context_state(tmp_path, "resume") == "newer snapshot"


@pytest.mark.asyncio
async def test_terminal_failure_closes_pending_compaction_as_failed(tmp_path):
    bridge = CodexNativeBridgeState(
        "conv_x", "sock", "thread_old", str(tmp_path), active_turn_id="t1"
    )
    write_bridge_state(tmp_path, bridge)
    state = fwd._CodexForwarderState(compaction_status_posted="in_progress")
    client = _RecordingClient()
    await fwd._handle_event(
        client,
        session_id="conv_x",
        bridge_dir=tmp_path,
        event={
            "method": "turn/completed",
            "params": {
                "threadId": "thread_old",
                "turn": {
                    "id": "t1",
                    "status": "failed",
                    "error": {
                        "message": "context exhausted",
                        "codexErrorInfo": "contextWindowExceeded",
                    },
                },
            },
        },
        usage_coalescer=AsyncMock(),
        elicitation_tracker=AsyncMock(),
        forwarder_state=state,
    )
    assert [
        body["data"]["status"]
        for _, body in client.posts
        if body["type"] == "external_compaction_status"
    ] == ["failed"]
