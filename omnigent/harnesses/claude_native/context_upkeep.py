"""Keep a managed Claude session's context bounded and its essentials across a reset.

Claude compacts on its own at the window the runner sets (HD-16, HD-18). This module adds
two things around that, for sessions under harness controls only (the runner writes the
window file only for them):

* When a compaction starts, the user's own requests and the journal state are read from
  the server and left in the bridge for the ``SessionStart`` context hook, which injects
  them once after the compaction (HD-18). No LLM is called.
* After a confirmed compaction failure, an idle session still past the window can roll
  over: the same block is left for the hook and ``/clear`` is typed into the pane (HD-11).
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from omnigent.native.context_upkeep import (
    ROLLOVER_COOLDOWN_S,
    drop_context_state,
    read_compact_window,
    write_context_state,
)

if TYPE_CHECKING:  # the hook imports this module per event: keep httpx off its path
    import httpx

_logger = logging.getLogger(__name__)

# Rolled over when the context at a turn's end is past the window by this factor.
ROLLOVER_FACTOR = 1.3


@dataclass
class UpkeepState:
    """Track handled compactions, a confirmed failure, and the last rollover time."""

    handled_compaction_seqs: set[int] = field(default_factory=set)
    failed_compaction_seq: int | None = None
    last_rollover_at: float | None = None


def _current_context_tokens(bridge_dir: Path) -> int | None:
    from omnigent.harnesses.claude_native.bridge import read_claude_context_state

    state = read_claude_context_state(bridge_dir)
    usage = state.get("current_usage") if state else None
    if not isinstance(usage, dict):
        return None
    total = 0
    for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        value = usage.get(key)
        total += value if isinstance(value, int) else 0
    return total or None


async def upkeep(
    client: httpx.AsyncClient,
    session_id: str,
    bridge_dir: Path,
    state: UpkeepState,
    *,
    pending_compaction_seq: int | None,
    last_hook_name: str | None,
    latest_compaction_seq: int = 0,
    now: float | None = None,
) -> str | None:
    """
    One poll's context upkeep; does nothing for a session without a window.

    :param client: Server client.
    :param session_id: The Omnigent session.
    :param bridge_dir: Bridge directory.
    :param state: This forwarder's upkeep memory.
    :param pending_compaction_seq: Seq of a compaction Claude started and has not finished,
        or ``None``.
    :param last_hook_name: The last hook Claude fired, e.g. ``"Stop"`` when idle.
    :param latest_compaction_seq: Latest compaction sequence, including settled attempts.
    :param now: Clock override for tests.
    :returns: ``"compaction"`` or ``"rollover"`` when that was acted on, else ``None``.
    """
    window = read_compact_window(bridge_dir)
    if window is None:
        return None
    if pending_compaction_seq is not None:
        if pending_compaction_seq in state.handled_compaction_seqs:
            return None
        state.handled_compaction_seqs.add(pending_compaction_seq)
        if not await write_context_state(client, session_id, bridge_dir, reason="compaction"):
            return None
        return "compaction"
    if state.failed_compaction_seq is None or state.failed_compaction_seq != latest_compaction_seq:
        return None
    if last_hook_name != "Stop":
        return None  # mid-turn: typing /clear now would queue it behind the turn
    tokens = _current_context_tokens(bridge_dir)
    if tokens is None or tokens <= window * ROLLOVER_FACTOR:
        return None
    clock = time.monotonic() if now is None else now
    if state.last_rollover_at is not None and clock - state.last_rollover_at < ROLLOVER_COOLDOWN_S:
        return None
    state.last_rollover_at = clock
    from omnigent.harnesses.claude_native.bridge import (
        inject_slash_command,
        rollover_stop_revision,
    )

    stop = rollover_stop_revision(bridge_dir)
    if stop is None:
        return None
    if not await write_context_state(client, session_id, bridge_dir, reason="rollover"):
        return None
    if read_compact_window(bridge_dir) != window:
        drop_context_state(bridge_dir)
        return None
    try:
        await asyncio.to_thread(
            inject_slash_command, bridge_dir, command="/clear", timeout_s=1.0, rollover_stop=stop
        )
    except (RuntimeError, ValueError, OSError):
        drop_context_state(bridge_dir)
        _logger.warning("rollover /clear for %s not typed", session_id, exc_info=True)
        return None
    state.failed_compaction_seq = None
    return "rollover"
