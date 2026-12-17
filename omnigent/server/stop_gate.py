"""Stop gate: why a native session should not end its turn yet (harness control P0-4/5/6)."""

from __future__ import annotations

import hashlib
import logging
import re

from omnigent.entities import Conversation
from omnigent.errors import ErrorCode, OmnigentError
from omnigent.policies.builtins.harness_controls import harness_controls_apply
from omnigent.server.session_journal import open_store
from omnigent.stores.conversation_store import ConversationStore

_logger = logging.getLogger(__name__)
_ACTIVE_CHILD_STATUSES = ("running", "waiting")
STOP_GATE_LABEL = "omnigent.stop_gate"  # "<reason-hash>:<blocks so far>"
COMPLETION_LABEL = "omnigent.completion"  # "unresolved: <reason>" when a stop passed unresolved
_MAX_BLOCKS = 2
_PLAN_MISSING = "record a plan (with a verification step) before finishing"
_NO_VERIFY_STEP = "plan has no verification step; add one and run it before finishing"
_VERIFY_WORDS = re.compile(r"verif|검증|리뷰|\b(review|test)", re.IGNORECASE)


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
    # Delegation (a dispatch entry, written by the server) makes a plan and its check required.
    delegated = journal is not None and bool(
        journal.list_entries(conv.id, kind="dispatch", limit=1).entries
    )
    if delegated and plan is None:
        reasons.append(_PLAN_MISSING)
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
        if delegated and not any(
            _VERIFY_WORDS.search(f"{step.get('name', '')} {step.get('goal', '')}")
            for step in plan.content.get("steps", [])
        ):
            reasons.append(_NO_VERIFY_STEP)
    return reasons


def evaluate_stop_gate(conversation_store: ConversationStore, conv: Conversation) -> list[str]:
    """
    Decide a Stop: block reasons while under the cap, else ``[]`` with the outcome recorded.

    The block count lives in the ``omnigent.stop_gate`` label. A stop let through with
    unresolved reasons (cap reached, evaluation error) sets ``omnigent.completion``; a
    clean stop removes both labels. Flag off: ``[]`` before any query or write.

    :param conversation_store: The server's conversation store.
    :param conv: The session that is about to stop.
    :returns: Block reasons, empty when the stop may proceed.
    """
    if not harness_controls_apply():
        return []
    try:
        root = conv
        if conv.root_conversation_id != conv.id:
            root = conversation_store.get_conversation(conv.root_conversation_id) or conv
        if not harness_controls_apply(conv.labels, root.labels):
            return []
        reasons = stop_gate_reasons(conversation_store, conv)
        return _apply_block_cap(conversation_store, conv.id, reasons)
    except Exception:
        _logger.warning("stop gate evaluation failed; allowing the stop", exc_info=True)
        _record(conversation_store, conv.id, set_={COMPLETION_LABEL: "unresolved: gate error"})
        return []


def _record(
    store: ConversationStore,
    conversation_id: str,
    *,
    set_: dict[str, str] | None = None,
    delete: tuple[str, ...] = (),
) -> None:
    """Write or remove gate labels; a failed write never blocks or breaks the stop."""
    try:
        if set_:
            store.set_labels(conversation_id, set_)
        for key in delete:
            store.delete_label(conversation_id, key)
    except Exception:
        _logger.warning("stop gate could not record its outcome", exc_info=True)


def _apply_block_cap(
    store: ConversationStore, conversation_id: str, reasons: list[str]
) -> list[str]:
    """Count blocks per reason in the session's labels; at the cap let the stop through."""
    have = store.get_labels(conversation_id, (STOP_GATE_LABEL, COMPLETION_LABEL))
    if not reasons:
        _record(store, conversation_id, delete=tuple(have))
        return []
    text = "; ".join(reasons)
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    seen, _, count = have.get(STOP_GATE_LABEL, "").partition(":")
    blocks = int(count) if seen == digest and count.isdigit() else 0
    if blocks >= _MAX_BLOCKS:
        _record(
            store,
            conversation_id,
            set_={COMPLETION_LABEL: f"unresolved: {text}"[:200]},
            delete=(STOP_GATE_LABEL,),
        )
        return []
    _record(store, conversation_id, set_={STOP_GATE_LABEL: f"{digest}:{blocks + 1}"})
    return reasons


def refuse_duplicate_running_child(
    conversation_store: ConversationStore, parent: Conversation, agent: str, title: str | None
) -> None:
    """
    Refuse a child equal (agent and title) to a sibling that is still running (P0-10).

    :param conversation_store: The server's conversation store.
    :param parent: The session creating the child.
    :param agent: The new child's agent, e.g. its sub-agent name or agent id.
    :param title: The new child's title; empty skips the check.
    :raises OmnigentError: ``CONFLICT`` naming the running sibling.
    """
    if not title or not harness_controls_apply():
        return
    root = conversation_store.get_conversation(parent.root_conversation_id) or parent
    if not harness_controls_apply(parent.labels, root.labels):
        return
    ids = conversation_store.list_child_conversation_ids_by_parent([parent.id]).get(parent.id, [])
    for sibling in conversation_store.get_conversations(ids).values() if ids else ():
        if (
            sibling.title == title
            and (sibling.sub_agent_name or sibling.agent_id) == agent
            and sibling.live_status in _ACTIVE_CHILD_STATUSES
        ):
            raise OmnigentError(
                f"a sub-agent {agent!r} titled {title!r} is already running ({sibling.id}); "
                "wait for it or send it a message instead of starting a duplicate",
                code=ErrorCode.CONFLICT,
            )
