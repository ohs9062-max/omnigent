"""User requests and journal state read from the server (HK-19, HD-18)."""

from __future__ import annotations

import httpx
import pytest

from omnigent.native.request_context import (
    build_context_state_block,
    fetch_user_requests,
    real_user_text,
)


def _user(text: str, item_id: str) -> dict[str, object]:
    return {
        "id": item_id,
        "type": "message",
        "role": "user",
        "content": [{"type": "input_text", "text": text}],
    }


_ITEMS = [
    _user("첫 지시: 문맥 상한을 구현하라", "msg_1"),
    _user("[System: sub-agent done]", "msg_2"),
    _user("두 번째 지시", "msg_3"),
    _user("<task-notification>x</task-notification>", "msg_4"),
    _user("마지막 지시: push까지", "msg_5"),
]
_JOURNAL = {
    "plan": [
        {
            "kind": "plan",
            "content": {
                "name": "ctx",
                "steps": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}],
            },
        }
    ],
    "status": [{"kind": "status", "step": "a", "content": {"status": "done"}}],
    "note": [{"kind": "note", "content": {"body": "결정: 루트 +100k"}}],
}


def _server(fail: bool = False, *, items=None) -> httpx.MockTransport:
    messages = _ITEMS if items is None else items

    def handler(request: httpx.Request) -> httpx.Response:
        if fail:
            return httpx.Response(503)
        if request.url.path.endswith("/items"):
            asc = request.url.params.get("order") == "asc"
            return httpx.Response(200, json={"data": messages if asc else messages[::-1]})
        if request.url.path.endswith("/journal"):
            return httpx.Response(200, json={"data": _JOURNAL[request.url.params["kind"]]})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def test_real_user_text_skips_harness_input_and_meta() -> None:
    assert real_user_text(_user("hi", "m")) == "hi"
    assert real_user_text({**_user("hi", "m"), "is_meta": True}) is None
    assert real_user_text(_user("<system-reminder>x", "m")) is None


@pytest.mark.asyncio
async def test_fetch_user_requests_first_and_latest_in_order() -> None:
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        picked = await fetch_user_requests(client, "conv_1", latest=2)
    assert [p[1] for p in picked] == ["msg_1", "msg_3", "msg_5"]
    assert picked[0][0] == "Original user request" and picked[-1][0] == "Latest user request"


@pytest.mark.asyncio
async def test_state_block_keeps_words_plan_and_decisions_verbatim() -> None:
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="compaction")
    for text in (
        "첫 지시: 문맥 상한을 구현하라",
        "마지막 지시: push까지",
        "- a [done] A",
        "- b [pending] B",
    ):
        assert text in block
    assert "결정: 루트 +100k" in block and len(block) <= 2000


@pytest.mark.asyncio
async def test_long_work_state_does_not_displace_request_refs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def long_plan(client: httpx.AsyncClient, session_id: str) -> str:
        return "- pending: work remains\n" * 100

    monkeypatch.setattr("omnigent.native.request_context.fetch_work_state", long_plan)
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="compaction")
        too_small = await build_context_state_block(
            client, "conv_1", reason="compaction", max_chars=10
        )
    assert "item msg_1" in block and "item msg_5" in block
    assert "[more work state: sys_journal_read]" in block and len(block) <= 2000
    assert too_small == ""


@pytest.mark.asyncio
async def test_state_block_empty_when_server_unreadable() -> None:
    async with httpx.AsyncClient(transport=_server(fail=True), base_url="http://s") as client:
        assert await build_context_state_block(client, "conv_1", reason="rollover") == ""


def test_request_excerpt_preserves_goal_and_final_constraint() -> None:
    from omnigent.native.request_context import render_requests

    block = render_requests("conv_a", [("first", "item_a", "goal" + "x" * 5000 + "limit")], 500)
    assert len(block) <= 500
    assert "goal" in block and "truncated" in block and block.endswith("limit")


@pytest.mark.asyncio
async def test_reset_retains_intermediate_constraints_and_refuses_lossy_clear() -> None:
    items = [_user(f"constraint {i}", f"msg_{i}") for i in range(6)]
    async with httpx.AsyncClient(transport=_server(items=items), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="rollover")
        assert all(f"constraint {i}" in block for i in range(6))
        items[2] = _user("x" * 5000, "msg_2")
        assert not await build_context_state_block(client, "conv_1", reason="rollover")
