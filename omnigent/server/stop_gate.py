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
_MAX_EVALUATIONS = 2  # Initial stop plus one correction for the same issue.
_WAITING_INPUT = "plan waiting for required human input"
_PLAN_MISSING = "record a plan (with a verification step) before finishing"
_NO_VERIFY_STEP = "plan has no verification step; add one and run it before finishing"
_VERIFY_WORDS = re.compile(r"verif|검증|리뷰|\b(review|test)", re.IGNORECASE)


def _stop_gate_state(
    conversation_store: ConversationStore, conv: Conversation
) -> tuple[list[str], tuple[int | None, int | None]]:
    """
    List the mechanical reasons a stop should be blocked, empty when it may proceed.

    :param conversation_store: Source of child sessions and the journal's database.
    :param conv: The session that is about to stop.
    :returns: Unresolved reasons and the run and latest delegation event positions.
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
    dispatches = (
        journal.list_entries(conv.id, kind="dispatch", order="desc", limit=1).entries
        if journal is not None
        else []
    )
    start = None
    event_position = dispatches[0].position if dispatches else None
    if dispatches and plan is None:
        reasons.append(_PLAN_MISSING)
    if journal is not None and plan is not None:
        ((start, statuses),) = journal.plan_run_states([plan])
        delegated = bool(dispatches) and (start is None or dispatches[0].position > start)
        open_steps = []
        waiting = False
        actionable = False
        ready_pending = False
        done = {key for key, entry in statuses.items() if entry.content.get("status") == "done"}
        for step in plan.content.get("steps", []):
            latest = statuses.get(step["id"])
            state = latest.content.get("status", "pending") if latest is not None else "pending"
            if state == "done":
                continue
            open_steps.append(f"{step.get('name') or step['id']} ({state})")
            if state == "needs_input":
                waiting = True
            elif state != "pending" or done.issuperset(step.get("depends_on", [])):
                actionable = True
                ready_pending |= state == "pending"
        # Dependencies form a validated DAG. If no pending step is ready,
        # each remaining chain ends at a human gate.
        if waiting and not actionable:
            reasons.append(_WAITING_INPUT)
        elif open_steps:
            reason = f"plan steps not done: {', '.join(open_steps)}"
            if ready_pending:
                reason += (
                    ". Respect explicit user holds. For a ready step awaiting user input, "
                    "record needs_input if tools are permitted."
                )
            reasons.append(reason)
        if delegated:
            checks = [
                statuses.get(step["id"])
                for step in plan.content.get("steps", [])
                if step["id"].casefold() in {"verify", "verification"}
                or _VERIFY_WORDS.search(f"{step.get('name', '')} {step.get('goal', '')}")
            ]
            if not checks:
                reasons.append(_NO_VERIFY_STEP)
            elif not open_steps and event_position is not None:
                # A slow child can return after a faster sibling has been checked.
                results = journal.list_entries(
                    conv.id, kind="dispatch_result", order="desc", limit=1
                ).entries
                if results:
                    event_position = max(event_position, results[0].position)
                if not any(check and check.position > event_position for check in checks):
                    reasons.append(
                        "verify the latest delegation and record its outcome before finishing"
                    )
    return reasons, (start, event_position)


def stop_gate_reasons(conversation_store: ConversationStore, conv: Conversation) -> list[str]:
    """Return unresolved reasons without updating the session's stop counter."""
    return _stop_gate_state(conversation_store, conv)[0]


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
        reasons, scope = _stop_gate_state(conversation_store, conv)
        return _apply_block_cap(conversation_store, conv.id, reasons, scope)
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
    store: ConversationStore,
    conversation_id: str,
    reasons: list[str],
    scope: tuple[int | None, int | None],
) -> list[str]:
    """Count blocks per reason in the session's labels; at the cap let the stop through."""
    have = store.get_labels(conversation_id, (STOP_GATE_LABEL, COMPLETION_LABEL))
    if not reasons:
        _record(store, conversation_id, delete=tuple(have))
        return []
    if reasons == [_WAITING_INPUT]:
        outcome = f"unresolved: {_WAITING_INPUT}"
        if have.get(COMPLETION_LABEL) != outcome or STOP_GATE_LABEL in have:
            _record(
                store,
                conversation_id,
                set_={COMPLETION_LABEL: outcome},
                delete=(STOP_GATE_LABEL,) if STOP_GATE_LABEL in have else (),
            )
        return []
    text = "; ".join(reasons)
    identity = text if scope == (None, None) else f"{scope}:{text}"
    digest = hashlib.sha1(identity.encode("utf-8")).hexdigest()[:8]
    seen, _, count = have.get(STOP_GATE_LABEL, "").partition(":")
    blocks = int(count) if seen == digest and count.isdigit() else 0
    if blocks + 1 >= _MAX_EVALUATIONS:
        outcome = f"unresolved: {text}"[:200]
        if have.get(COMPLETION_LABEL) != outcome:
            _record(store, conversation_id, set_={COMPLETION_LABEL: outcome})
        return []
    _record(
        store,
        conversation_id,
        set_={STOP_GATE_LABEL: f"{digest}:{blocks + 1}"},
        delete=(COMPLETION_LABEL,) if COMPLETION_LABEL in have else (),
    )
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
