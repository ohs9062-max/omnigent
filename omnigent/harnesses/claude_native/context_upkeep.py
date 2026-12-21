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
import contextlib
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the hook imports this module per event: keep httpx off its path
    import httpx

_logger = logging.getLogger(__name__)

CLAUDE_CONTEXT_STATE_FILE = "context_state.txt"
CLAUDE_COMPACT_WINDOW_FILE = "compact_window.txt"
# The state file's first line says why it was written; ``/clear`` takes only a rollover's.
STATE_REASON_PREFIX = "reason="
# Rolled over when the context at a turn's end is past the window by this factor.
ROLLOVER_FACTOR = 1.3
# At most one rollover per session in this many seconds, so a failing reset never loops.
ROLLOVER_COOLDOWN_S = 600.0


def write_compact_window(bridge_dir: Path, window: int | None) -> None:
    """Record the launch's compaction window, or remove a stale one when there is none."""
    path = bridge_dir / CLAUDE_COMPACT_WINDOW_FILE
    if window is None:
        path.unlink(missing_ok=True)
        return
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(str(window), encoding="utf-8")
    os.replace(tmp, path)


def read_compact_window(bridge_dir: Path) -> int | None:
    """The managed session's compaction window, or ``None`` when it has none."""
    try:
        value = int((bridge_dir / CLAUDE_COMPACT_WINDOW_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if value > 0 else None


def take_context_state(bridge_dir: Path, source: object) -> str:
    """
    Consume the state block for a ``SessionStart`` of *source*, or return ``""``.

    ``compact`` takes any block; ``clear`` only a rollover's, so a user's own ``/clear``
    is not handed a stale compaction block.

    :param bridge_dir: Bridge directory.
    :param source: The hook payload's ``source``, e.g. ``"compact"``.
    :returns: The block text without its reason line.
    """
    if source not in ("compact", "clear"):
        return ""
    path = bridge_dir / CLAUDE_CONTEXT_STATE_FILE
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    reason, _, block = raw.partition("\n")
    if source == "clear" and reason != f"{STATE_REASON_PREFIX}rollover":
        return ""
    with contextlib.suppress(OSError):
        path.unlink()
    return block


async def write_context_state(
    client: httpx.AsyncClient, session_id: str, bridge_dir: Path, *, reason: str
) -> bool:
    """
    Read the session's essentials from the server and leave them for the context hook.

    :param client: Server client.
    :param session_id: The Omnigent session, e.g. ``"conv_abc123"``.
    :param bridge_dir: Bridge directory.
    :param reason: ``"compaction"`` or ``"rollover"``.
    :returns: Whether a block was written.
    """
    from omnigent.native.request_context import build_context_state_block

    block = await build_context_state_block(client, session_id, reason=reason)
    if not block:
        return False
    path = bridge_dir / CLAUDE_CONTEXT_STATE_FILE
    tmp = path.with_name(f"{path.name}.tmp")
    await asyncio.to_thread(
        tmp.write_text, f"{STATE_REASON_PREFIX}{reason}\n{block}", encoding="utf-8"
    )
    await asyncio.to_thread(os.replace, tmp, path)
    return True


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
        await write_context_state(client, session_id, bridge_dir, reason="compaction")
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
    state.failed_compaction_seq = None
    state.last_rollover_at = clock
    _logger.warning(
        "context of %s is %d tokens, past its %d window after a failed compaction; rolling over",
        session_id,
        tokens,
        window,
    )
    if not await write_context_state(client, session_id, bridge_dir, reason="rollover"):
        return None  # nothing to carry over safely; leave the session as it is
    from omnigent.harnesses.claude_native.bridge import inject_slash_command

    try:
        await asyncio.to_thread(inject_slash_command, bridge_dir, command="/clear", timeout_s=1.0)
    except (RuntimeError, ValueError, OSError):
        _logger.warning("rollover /clear for %s not typed", session_id, exc_info=True)
        return None
    return "rollover"
