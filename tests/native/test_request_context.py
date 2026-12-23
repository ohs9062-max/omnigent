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
_JOURNAL: dict[str, list[dict[str, object]]] = {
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
        picked, gap = await fetch_user_requests(client, "conv_1")
    assert not gap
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
    async def long_plan(
        client: httpx.AsyncClient, session_id: str, *, allow_native: bool
    ) -> tuple[list[str], None]:
        return ["- pending: work remains"] * 100, None

    monkeypatch.setattr("omnigent.native.request_context._work_entries", long_plan)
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
        assert block.count("conv_1") == 1
        assert "Read omitted instructions" not in block
        items[2] = _user("x" * 5000, "msg_2")
        assert not await build_context_state_block(client, "conv_1", reason="rollover")


@pytest.mark.asyncio
async def test_tight_restore_never_returns_omission_marker_alone() -> None:
    items = [_user("goal" + "x" * 2000, f"{i:032}") for i in range(8)]
    items.append(_user("latest constraint", "z" * 32))
    async with httpx.AsyncClient(transport=_server(items=items), base_url="http://s") as client:
        block = await build_context_state_block(client, "c" * 32, reason="resume", max_chars=1100)
        assert "latest constraint" in block and len(block) <= 1100


@pytest.mark.asyncio
async def test_active_step_and_latest_decision_precede_completed_history(monkeypatch) -> None:
    steps = [{"id": str(i), "name": "old"} for i in range(60)]
    steps.append({"id": "active", "name": "verify"})
    plan = {"steps": steps, "step_status": {"active": "started"}}
    monkeypatch.setitem(_JOURNAL, "plan", [{"content": plan}])
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="resume")
        assert "active [started] verify" in block and "결정: 루트 +100k" in block
        monkeypatch.setitem(_JOURNAL, "note", [{"content": {"body": "x" * 3000}}])
        assert not await build_context_state_block(client, "conv_1", reason="rollover")


@pytest.mark.asyncio
async def test_restore_excludes_prior_run_notes(monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"steps": [], "step_status": {}, "run_start_position": 10}
    monkeypatch.setitem(_JOURNAL, "plan", [{"content": plan, "position": 20}])
    notes = [
        {"position": 19, "content": {"body": "keep across replan"}},
        {"position": 9, "content": {"body": "stale approval"}},
    ]
    monkeypatch.setitem(_JOURNAL, "note", notes)
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="resume")
    assert "keep across replan" in block and "stale approval" not in block


def test_user_origin_distinguishes_literal_prefix_from_automation() -> None:
    literal = _user("[System: example]", "u")
    assert real_user_text(dict(literal, user_authored=True)) == "[System: example]"
    assert real_user_text(dict(_user("auto", "l"), origin="loop")) is None
    assert real_user_text(dict(_user("report", "r"), subagent_return_id="r")) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [100, 150, 200, 201, 301])
async def test_page_overlap_and_missing_instructions(count: int) -> None:
    messages: list[dict[str, object]] = [
        {"id": str(i), "role": "assistant", "content": "ok"} for i in range(count)
    ]
    messages[0] = _user("original", "first")
    messages[-1] = _user("constraint", "last")

    def page(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/journal"):
            return httpx.Response(200, json={"data": _JOURNAL[request.url.params["kind"]]})
        limit = int(request.url.params["limit"])
        ordered = messages if request.url.params["order"] == "asc" else messages[::-1]
        return httpx.Response(200, json={"data": ordered[:limit], "has_more": count > limit})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(page), base_url="http://s"
    ) as client:
        block = await build_context_state_block(client, "conv_1", reason="resume")
        assert block.count("original") == 1 and block.count("constraint") == 1
        assert ("Incomplete history" in block) == (count > 200)
        rollover = await build_context_state_block(client, "conv_1", reason="rollover")
        assert bool(rollover) == (count <= 200)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["visible", "missing", "legacy", "failure", "limited"])
async def test_restore_prioritizes_replacement_goal(mode: str) -> None:
    messages = [_user(f"instruction-{i:03}", str(i)) for i in range(301)]
    goal = "5" if mode == "visible" else "150"
    probes = []

    def serve(request: httpx.Request) -> httpx.Response:
        args = request.url.params
        if request.url.path.endswith("/journal"):
            plan = {"content": {"goal_item_id": goal, "steps": [], "step_status": {}}}
            return httpx.Response(200, json={"data": [plan] if args["kind"] == "plan" else []})
        if "item_id" in args:
            probes.append(args["item_id"])
            if mode == "limited":
                return httpx.Response(429, headers={"Retry-After": "120"})
            if mode == "failure":
                return httpx.Response(503)
            item = messages[int(goal)] if mode != "legacy" else _user("wrong", "other")
            return httpx.Response(200, json={"data": [item]})
        ordered = messages if args["order"] == "asc" else messages[::-1]
        return httpx.Response(200, json={"data": ordered[: int(args["limit"])], "has_more": True})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(serve), base_url="http://s"
    ) as client:
        block = await build_context_state_block(client, "conv", reason="compaction", max_chars=850)
        assert not await build_context_state_block(client, "conv", reason="rollover")
    assert probes == ([] if mode == "visible" else [goal])
    assert "Incomplete history" in block and "wrong" not in block
    assert block.count("instruction-300") == 1 and len(block) <= 850
    assert block.count(f"instruction-{int(goal):03}") == int(mode in {"visible", "missing"})


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["journal", "items", "malformed", "missing_goal"])
async def test_partial_recovery_never_authorizes_rollover(failure: str) -> None:
    def serve(request: httpx.Request) -> httpx.Response:
        path = request.url.path.rsplit("/", 1)[-1]
        if path == failure:
            return httpx.Response(503)
        if path == "items":
            return httpx.Response(200, json={"data": [_user("no deploy", "a")]})
        if failure == "malformed":
            return httpx.Response(200, json=[])
        plan = {"name": "check now", "steps": [], "step_status": {}, "goal_item_id": "b"}
        data = [{"content": plan}] if request.url.params["kind"] == "plan" else []
        return httpx.Response(200, json={"data": data})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(serve), base_url="http://s"
    ) as client:
        block = await build_context_state_block(client, "conv", reason="compaction")
        assert not await build_context_state_block(client, "conv", reason="rollover")
    if failure != "items":
        assert "no deploy" in block
    if failure in {"items", "missing_goal"}:
        assert "Incomplete history" in block and "check now" in block
    else:
        assert "Work state unavailable" in block


@pytest.mark.parametrize("source", ["session", "parent session"])
def test_native_trim_preserves_verbatim_request_boundary(source: str) -> None:
    from omnigent.native.request_context import render_requests

    original = "  행  A/07  \n\n"
    picked = [("goal", "item", original)]
    block = render_requests("conv", picked, source=source)
    assert "\n" + original + "\n[End of user instructions]" in block.strip()
    assert render_requests("conv", picked, len(block), source=source) == block
    assert not render_requests("conv", picked, len(block) - 1, source=source)


@pytest.mark.asyncio
async def test_recovery_keeps_current_blockers_only(monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {
        "steps": [{"id": key} for key in ("a", "b", "c", "d", "e")],
        "step_status": {
            "a": "failed",
            "b": "needs_input",
            "c": "done",
            "d": "failed",
            "e": "started",
        },
        "step_progress": {"e": None},
        "step_blockers": {
            "a": "quota exhausted",
            "b": "hold D7",
            "c": "obsolete",
            "d": "long" * 150,
        },
    }
    monkeypatch.setitem(_JOURNAL, "plan", [{"content": plan}])
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="resume")
        assert "quota exhausted" in block and "hold D7" in block
        assert "obsolete" not in block
        assert "sys_journal_read kind=status step=d" in block
        assert "sys_journal_read kind=status step=e" in block


@pytest.mark.asyncio
async def test_empty_journal_warns_on_auto_compaction_and_blocks_rollover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(_JOURNAL, "plan", [])
    monkeypatch.setitem(_JOURNAL, "note", [])
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv", reason="compaction")
        assert "No saved work state" in block and "마지막 지시: push까지" in block
        assert not await build_context_state_block(client, "conv", reason="rollover")


@pytest.mark.asyncio
async def test_restore_never_cuts_a_multiline_decision_in_half(monkeypatch) -> None:
    body = "Release candidate approved\n" + "x" * 900 + " only for staging"
    monkeypatch.setitem(_JOURNAL, "note", [{"content": {"body": body}}])
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv", reason="compaction")
        assert body in block and len(block) <= 2000
        assert "Read omitted instructions" not in block
        assert "Session conv." in block
        block = await build_context_state_block(
            client, "conv", reason="compaction", max_chars=1100
        )
        assert "Release candidate approved" not in block
        assert "[more work state: sys_journal_read]" in block
        assert "Plan:" in block
        full = await build_context_state_block(client, "conv", reason="resume", max_chars=6000)
        assert body in full


@pytest.mark.asyncio
async def test_large_latest_note_does_not_hide_completed_steps_or_revive_old_decisions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    steps = [{"id": key, "name": key} for key in ("design", "delegate", "verify")]
    plan = {"steps": steps, "step_status": {step["id"]: "done" for step in steps}}
    monkeypatch.setitem(_JOURNAL, "plan", [{"content": plan}])
    notes = [{"content": {"body": text}} for text in ("x" * 2000, "obsolete approval")]
    monkeypatch.setitem(_JOURNAL, "note", notes)
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv", reason="resume")
        assert block.count("[done]") == 3
        assert "obsolete approval" not in block and "Note: " not in block
        assert "[more work state: sys_journal_read]" in block


@pytest.mark.asyncio
@pytest.mark.parametrize("size,budget", [(1800, 1100), (4100, 6000)])
async def test_partial_instruction_retains_history_lookup(size: int, budget: int) -> None:
    transport = _server(items=[_user("x" * size, "original")])
    async with httpx.AsyncClient(transport=transport, base_url="http://s") as client:
        block = await build_context_state_block(client, "conv", reason="resume", max_chars=budget)
    assert "Read omitted instructions" in block
    assert "conversation_id=conv item_id=original" in block
    assert len(block) <= budget


@pytest.mark.parametrize("kind", ["sub-agent a/b", "background task handle_x (tool)"])
def test_wake_provenance_preserves_identical_user_text(kind: str) -> None:
    wake = (
        f"[System: {kind} finished (completed) — unconfirmed idle, verify output. "
        "results waiting in inbox. Call sys_read_inbox to collect.]"
    )
    item = dict(_user(wake, "w"), user_authored=True)
    assert real_user_text(item) == wake
    assert real_user_text(dict(item, origin="inbox_wake")) is None
    literal = wake + " 이 문구를 설명해"
    assert real_user_text(dict(_user(literal, "u"), user_authored=True)) == literal


@pytest.mark.asyncio
async def test_legacy_restore_excludes_old_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    plan = {"steps": [{"id": "check"}]}
    monkeypatch.setitem(_JOURNAL, "plan", [{"position": 10, "content": plan}])
    monkeypatch.setitem(
        _JOURNAL,
        "status",
        [
            {"position": 12, "step": "check", "content": {"status": "done", "verdict": "waived"}},
            {"position": 11, "step": "check", "content": {"status": "done", "verdict": "passed"}},
        ],
    )
    async with httpx.AsyncClient(transport=_server(), base_url="http://s") as client:
        block = await build_context_state_block(client, "conv_1", reason="resume")
    assert "recorded verdict=waived" in block and "verdict=passed" not in block
