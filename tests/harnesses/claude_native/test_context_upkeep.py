"""Post-compaction state block and failure-only rollover for managed Claude sessions."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from omnigent.harnesses.claude_native import context_upkeep as cu
from omnigent.native import context_upkeep as shared


def _context(bridge: Path, tokens: int) -> None:
    (bridge / "state.json").write_text(json.dumps({"last_hook_event_name": "Stop"}))
    (bridge / "context.json").write_text(
        json.dumps({"context_window_size": 1_000_000, "current_usage": {"input_tokens": tokens}})
    )


@pytest.fixture
def patched(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    typed: list[str] = []

    async def block(client, session_id, *, reason):
        return f"[state {reason}]"

    monkeypatch.setattr("omnigent.native.request_context.build_context_state_block", block)
    monkeypatch.setattr(
        "omnigent.harnesses.claude_native.bridge.inject_slash_command",
        lambda bridge_dir, *, command, timeout_s, rollover_stop: typed.append(command),
    )
    return typed


async def _run(bridge: Path, state: cu.UpkeepState, **kw) -> str | None:
    async with httpx.AsyncClient(base_url="http://s") as client:
        return await cu.upkeep(client, "conv_1", bridge, state, **kw)


@pytest.mark.asyncio
async def test_no_window_means_no_upkeep(tmp_path: Path, patched: list[str]) -> None:
    _context(tmp_path, 900_000)
    got = await _run(tmp_path, cu.UpkeepState(), pending_compaction_seq=1, last_hook_name="Stop")
    assert got is None and patched == []
    assert not (tmp_path / shared.CONTEXT_STATE_FILE).exists()


@pytest.mark.asyncio
async def test_compaction_leaves_state_once_for_the_compact_hook(
    tmp_path: Path, patched: list[str]
) -> None:
    shared.write_compact_window(tmp_path, 160_000)
    state = cu.UpkeepState()
    assert await _run(tmp_path, state, pending_compaction_seq=7, last_hook_name="PreCompact") == (
        "compaction"
    )
    assert (
        await _run(tmp_path, state, pending_compaction_seq=7, last_hook_name="PreCompact") is None
    )
    assert shared.take_context_state(tmp_path, "clear") == ""  # a user's /clear does not take it
    assert shared.take_context_state(tmp_path, "compact") == "[state compaction]"
    assert shared.take_context_state(tmp_path, "compact") == ""  # consumed once
    assert patched == []


@pytest.mark.asyncio
async def test_resume_state_is_consumed_only_by_resume(tmp_path: Path, patched: list[str]) -> None:
    async with httpx.AsyncClient(base_url="http://s") as client:
        await shared.write_context_state(client, "conv_1", tmp_path, reason="resume")
    for source in ("startup", "compact", "clear"):
        assert shared.take_context_state(tmp_path, source) == ""
    assert shared.take_context_state(tmp_path, "resume") == "[state resume]"
    assert shared.take_context_state(tmp_path, "resume") == ""


@pytest.mark.asyncio
async def test_rollover_requires_a_confirmed_failure_of_the_latest_compaction(
    tmp_path: Path, patched: list[str]
) -> None:
    shared.write_compact_window(tmp_path, 160_000)
    state = cu.UpkeepState()
    _context(tmp_path, 180_000)  # within 1.3x: compaction is doing its job
    assert await _run(tmp_path, state, pending_compaction_seq=None, last_hook_name="Stop") is None
    _context(tmp_path, 400_000)
    assert (
        await _run(
            tmp_path,
            state,
            pending_compaction_seq=None,
            latest_compaction_seq=7,
            last_hook_name="Stop",
        )
        is None
    )
    state.failed_compaction_seq = 6
    assert (
        await _run(
            tmp_path,
            state,
            pending_compaction_seq=None,
            latest_compaction_seq=7,
            last_hook_name="Stop",
        )
        is None
    )
    state.failed_compaction_seq = 7
    # Mid-turn: never type /clear.
    got = await _run(
        tmp_path,
        state,
        pending_compaction_seq=None,
        latest_compaction_seq=7,
        last_hook_name="PostToolUse",
    )
    assert got is None
    got = await _run(
        tmp_path,
        state,
        pending_compaction_seq=None,
        latest_compaction_seq=7,
        last_hook_name="Stop",
        now=1000.0,
    )
    assert got == "rollover" and patched == ["/clear"]
    assert shared.take_context_state(tmp_path, "clear") == "[state rollover]"
    assert state.failed_compaction_seq is None
    # A new failure inside the cooldown does not restart the pane again.
    state.failed_compaction_seq = 8
    got = await _run(
        tmp_path,
        state,
        pending_compaction_seq=None,
        latest_compaction_seq=8,
        last_hook_name="Stop",
        now=1100.0,
    )
    assert got is None and patched == ["/clear"]


@pytest.mark.asyncio
async def test_failed_clear_discards_snapshot_and_keeps_failure(tmp_path, patched, monkeypatch):
    shared.write_compact_window(tmp_path, 160_000)
    _context(tmp_path, 400_000)
    state = cu.UpkeepState(failed_compaction_seq=7)

    def failed(*args, **kwargs):
        raise OSError("pane unavailable")

    monkeypatch.setattr("omnigent.harnesses.claude_native.bridge.inject_slash_command", failed)
    assert (
        await _run(
            tmp_path,
            state,
            pending_compaction_seq=None,
            latest_compaction_seq=7,
            last_hook_name="Stop",
        )
        is None
    )
    assert state.failed_compaction_seq == 7
    assert shared.take_context_state(tmp_path, "clear") == ""


@pytest.mark.asyncio
@pytest.mark.parametrize("prior", ["compaction", "resume", "rollover"])
async def test_fast_compaction_waits_for_fresh_forwarder_snapshot(
    tmp_path: Path, patched: list[str], monkeypatch: pytest.MonkeyPatch, prior: str
) -> None:
    import asyncio
    import threading

    from omnigent.harnesses.claude_native import hook

    observed = threading.Event()
    monkeypatch.setattr(hook, "record_hook_event", lambda *_: observed.set())
    shared.write_compact_window(tmp_path, 1000)
    snapshot = tmp_path / shared.CONTEXT_STATE_FILE
    snapshot.write_text(f"reason={prior}\nstale")
    task = asyncio.create_task(
        asyncio.to_thread(hook.record_hook_payload, tmp_path, {"hook_event_name": "PreCompact"})
    )
    assert await asyncio.to_thread(observed.wait, 1)
    assert snapshot.exists() == (prior != "compaction")
    done, _ = await asyncio.wait([task], timeout=0.08)
    assert not done, "a stale snapshot must not release the PreCompact hook"
    await _run(tmp_path, cu.UpkeepState(), pending_compaction_seq=1, last_hook_name="PreCompact")
    await task
    assert shared.take_context_state(tmp_path, "compact") not in ("", "stale")
    assert not shared.take_context_state(tmp_path, "compact")


@pytest.mark.parametrize("new_window", [None, 120_000])
@pytest.mark.parametrize("reason", ["compaction", "resume", "rollover"])
def test_relaunch_discards_unconsumed_state(tmp_path: Path, new_window, reason) -> None:
    shared.write_compact_window(tmp_path, 120_000)
    path = tmp_path / shared.CONTEXT_STATE_FILE
    path.write_text(f"reason={reason}\nold session")
    shared.write_compact_window(tmp_path, new_window)
    assert not path.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("new_window", [None, 120_000])
@pytest.mark.parametrize("old_window", [None, 120_000])
async def test_inflight_state_does_not_overwrite_relaunched_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_window, old_window
) -> None:
    shared.write_compact_window(tmp_path, old_window)

    async def capture(client, session_id, **kwargs):
        if session_id == "new":
            return "new session"
        shared.write_compact_window(tmp_path, new_window)
        assert await shared.write_context_state(client, "new", tmp_path, reason="resume")
        return "old session"

    monkeypatch.setattr("omnigent.native.request_context.build_context_state_block", capture)
    async with httpx.AsyncClient() as client:
        assert not await shared.write_context_state(client, "old", tmp_path, reason="resume")
    assert shared.take_context_state(tmp_path, "resume") == "new session"
