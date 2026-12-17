"""Stop gate: why a native session should not end its turn yet (harness control P0-4/5/6)."""

from __future__ import annotations

import logging

from omnigent.entities import Conversation
from omnigent.policies.builtins.harness_controls import harness_controls_apply
from omnigent.server.session_journal import open_store
from omnigent.stores.conversation_store import ConversationStore

_logger = logging.getLogger(__name__)
_ACTIVE_CHILD_STATUSES = ("running", "waiting")


def stop_gate_reasons(conversation_store: ConversationStore, conv: Conversation) -> list[str]:
    """
    List the mechanical reasons a stop should be blocked, empty when it may proceed.

    :param conversation_store: Source of child sessions and the journal's database.
    :param conv: The session that is about to stop.
    :returns: Reasons, e.g. ``["plan steps not done: build (failed)"]``.
    """
    reasons: list[str] = []
    child_ids = conversation_store.list_child_conversation_ids_by_parent([conv.id]).get(
        conv.id, []
    )
    children = conversation_store.get_conversations(child_ids) if child_ids else {}
    running = sorted(c.id for c in children.values() if c.live_status in _ACTIVE_CHILD_STATUSES)
    if running:
        reasons.append(f"sub-agents still running: {', '.join(running)}")
    journal = open_store(conversation_store)
    plan = journal.current_plan(conv.id) if journal is not None else None
    if journal is not None and plan is not None:
        statuses = journal.plan_step_statuses([plan])[0]
        open_steps = []
        for step in plan.content.get("steps", []):
            latest = statuses.get(step["id"])
            state = latest.content.get("status", "pending") if latest is not None else "pending"
            if state != "done":
                open_steps.append(f"{step.get('name') or step['id']} ({state})")
        if open_steps:
            reasons.append(f"plan steps not done: {', '.join(open_steps)}")
    return reasons


def evaluate_stop_gate(conversation_store: ConversationStore, conv: Conversation) -> list[str]:
    """
    Gate :func:`stop_gate_reasons` on ``harness_controls``; an evaluation error allows the stop.

    :param conversation_store: The server's conversation store.
    :param conv: The session that is about to stop.
    :returns: Block reasons, empty when the stop may proceed.
    """
    try:
        root = conv
        if conv.root_conversation_id != conv.id:
            root = conversation_store.get_conversation(conv.root_conversation_id) or conv
        if not harness_controls_apply(conv.labels, root.labels):
            return []
        return stop_gate_reasons(conversation_store, conv)
    except Exception:
        _logger.warning("stop gate evaluation failed; allowing the stop", exc_info=True)
        return []
