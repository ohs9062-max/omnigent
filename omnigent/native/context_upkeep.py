"""Compaction window and post-reset state block shared by the native harnesses.

For a managed session the runner records its compaction window in the bridge directory.
The forwarder reads it to know the session is managed, and leaves the user's requests and
the journal state in the bridge when the context is about to be reset. The harness's
``SessionStart`` hook injects that block once. No LLM is called.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # the hooks import this module per event: keep httpx off their path
    import httpx

CONTEXT_STATE_FILE = "context_state.txt"
COMPACT_WINDOW_FILE = "compact_window.txt"
# The state file's first line says why it was written; ``clear`` takes only a rollover's.
STATE_REASON_PREFIX = "reason="
# At most one rollover per session in this many seconds, so a failing reset never loops.
ROLLOVER_COOLDOWN_S = 600.0


def write_compact_window(bridge_dir: Path, window: int | None) -> None:
    """Record the launch's compaction window, or remove a stale one when there is none."""
    path = bridge_dir / COMPACT_WINDOW_FILE
    if window is None:
        path.unlink(missing_ok=True)
        return
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(str(window), encoding="utf-8")
    os.replace(tmp, path)


def read_compact_window(bridge_dir: Path) -> int | None:
    """The managed session's compaction window, or ``None`` when it has none."""
    try:
        value = int((bridge_dir / COMPACT_WINDOW_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if value > 0 else None


def take_context_state(bridge_dir: Path, source: object) -> str:
    """
    Consume the state block for a ``SessionStart`` of *source*, or return ``""``.

    Each startup source consumes only the state prepared for that reset.

    :param bridge_dir: Bridge directory.
    :param source: The hook payload's ``source``, e.g. ``"compact"``.
    :returns: The block text without its reason line.
    """
    expected = {"compact": "compaction", "clear": "rollover", "resume": "resume"}.get(
        source if isinstance(source, str) else ""
    )
    if expected is None:
        return ""
    path = bridge_dir / CONTEXT_STATE_FILE
    if not path.exists():
        return ""
    from filelock import FileLock

    try:
        with FileLock(str(path) + ".lock", timeout=1):
            reason, _, block = path.read_text(encoding="utf-8").partition("\n")
            if reason != f"{STATE_REASON_PREFIX}{expected}":
                return ""
            path.unlink()
            return block
    except (OSError, UnicodeError):
        return ""


async def write_context_state(
    client: httpx.AsyncClient, session_id: str, bridge_dir: Path, *, reason: str
) -> bool:
    """
    Read the session's essentials from the server and leave them for the context hook.

    :param client: Server client.
    :param session_id: The Omnigent session, e.g. ``"conv_abc123"``.
    :param bridge_dir: Bridge directory.
    :param reason: ``"compaction"``, ``"rollover"``, or ``"resume"``.
    :returns: Whether a block was written.
    """
    from omnigent.native.request_context import build_context_state_block

    block = await build_context_state_block(client, session_id, reason=reason)
    if not block:
        return False
    path = bridge_dir / CONTEXT_STATE_FILE

    def publish() -> None:
        from filelock import FileLock

        with FileLock(str(path) + ".lock", timeout=1):
            tmp = path.with_name(f"{path.name}.tmp")
            tmp.write_text(f"{STATE_REASON_PREFIX}{reason}\n{block}", encoding="utf-8")
            os.replace(tmp, path)

    await asyncio.to_thread(publish)
    return True


def drop_context_state(bridge_dir: Path) -> None:
    """Remove a block no reset will consume, so a later one is not handed stale state."""
    with contextlib.suppress(OSError):
        (bridge_dir / CONTEXT_STATE_FILE).unlink(missing_ok=True)
