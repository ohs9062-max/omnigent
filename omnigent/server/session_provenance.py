"""Resolve automation provenance through spawned and independently created sessions."""

from __future__ import annotations

import asyncio
import logging
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Literal

from omnigent.entities import Conversation
from omnigent.runner.session_init_protocol import SESSION_INIT_PAYLOAD_KEY
from omnigent.stores import ConversationStore
from omnigent.stores.conversation_store import (
    CREATED_BY_SESSION_LABEL_KEY,
    SCHEDULED_TASK_ORIGIN_LABEL_KEY,
    SCHEDULED_TASK_RUN_LABEL_KEY,
)

MAX_PROVENANCE_LOOKUPS = 32
_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SessionProvenance:
    """An observed automation ancestor, or the completeness of interactive ancestry."""

    execution_source: Literal["interactive", "automation", "unknown"]
    automation_session: Conversation | None = None


def session_provenance(
    conversations: ConversationStore, session: Conversation
) -> SessionProvenance:
    """Follow both ancestry edges; missing ancestry is not proof of interactive use."""
    pending = [(session, False)]
    seen: set[str] = set()
    active: set[str] = set()
    missing = False
    lookups = 0
    while pending:
        current, finished = pending.pop()
        if finished:
            active.remove(current.id)
            continue
        if current.id in active:
            missing = True
            continue
        if current.id in seen:
            continue
        seen.add(current.id)
        active.add(current.id)
        if current.labels.get(SCHEDULED_TASK_ORIGIN_LABEL_KEY) or current.labels.get(
            SCHEDULED_TASK_RUN_LABEL_KEY
        ):
            return SessionProvenance("automation", current)
        pending.append((current, True))
        for ancestor_id in dict.fromkeys(
            (
                current.parent_conversation_id,
                current.labels.get(CREATED_BY_SESSION_LABEL_KEY),
            )
        ):
            if ancestor_id in active:
                missing = True
            if not ancestor_id or ancestor_id in seen:
                continue
            if lookups >= MAX_PROVENANCE_LOOKUPS:
                missing = True
                continue
            lookups += 1
            ancestor = conversations.get_conversation(ancestor_id)
            if ancestor is None:
                missing = True
            else:
                pending.append((ancestor, False))
    return SessionProvenance("unknown" if missing else "interactive")


def _store_execution_source(session: Conversation, conversations: ConversationStore | None) -> str:
    if conversations is None:
        from omnigent.server import session_live_state

        conversations = session_live_state.conversation_store()
    if conversations is None:
        return "unknown"
    try:
        return session_provenance(conversations, session).execution_source
    except Exception:  # A failed lookup must read as not interactive.
        _logger.warning("provenance lookup failed for session %s", session.id, exc_info=True)
        return "unknown"


def _harness_controls_stamp(
    session: Conversation, conversations: ConversationStore | None
) -> bool:
    """Whether harness controls apply to *session*; the flag and own label cost no read."""
    from omnigent.policies.builtins.harness_controls import harness_controls_apply

    try:
        if not harness_controls_apply(session.labels):
            return False
        if session.root_conversation_id == session.id:
            return True
        if conversations is None:
            from omnigent.server import session_live_state

            conversations = session_live_state.conversation_store()
        root = (
            conversations.get_conversation(session.root_conversation_id) if conversations else None
        )
        return harness_controls_apply(session.labels, root.labels if root is not None else None)
    except Exception:  # An unreadable root leaves the controls off for this launch.
        _logger.warning("harness controls lookup failed for session %s", session.id, exc_info=True)
        return False


async def with_execution_source(
    payload: dict[str, object],
    session: Conversation,
    *,
    conversations: ConversationStore | None = None,
    store_slots: asyncio.Semaphore | None = None,
) -> dict[str, object]:
    """Stamp the session's provenance on a session-init *payload*.

    The runner exports it to every harness launch as ``OMNIGENT_EXECUTION_SOURCE``.
    It is ``"unknown"`` whenever the store is unavailable or the lookup fails. The same
    envelope carries ``harness_controls`` (the server's per-session decision) when it applies.

    :param payload: A body from
        :func:`~omnigent.runner.session_init_protocol.build_runner_session_init_payload`.
    :param session: The session being initialized.
    :param conversations: The store to walk ancestry in; the server's own store when
        omitted.
    :param store_slots: The caller's limit on concurrent store reads, if it has one.
    :returns: A copy of *payload* whose envelope carries ``execution_source``, or
        *payload* unchanged when it has no envelope.
    """
    envelope = payload.get(SESSION_INIT_PAYLOAD_KEY)
    if not isinstance(envelope, dict):
        return payload
    async with store_slots or nullcontext():
        source = await asyncio.to_thread(_store_execution_source, session, conversations)
    stamped = {**envelope, "execution_source": source}
    from omnigent.policies.builtins.harness_controls import harness_controls_apply

    # Flag off or the session opted out: no thread hop and no store read.
    if harness_controls_apply(session.labels) and await asyncio.to_thread(
        _harness_controls_stamp, session, conversations
    ):
        stamped["harness_controls"] = True
    return {**payload, SESSION_INIT_PAYLOAD_KEY: stamped}
