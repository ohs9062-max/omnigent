"""Stop gate: why a native session should not end its turn yet (harness control P0-4/5/6)."""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Mapping, Sequence
from typing import Any

from omnigent.entities import Conversation
from omnigent.entities.session_journal import JOURNAL_PAGE_MAX, JournalEntry
from omnigent.errors import ErrorCode, OmnigentError
from omnigent.policies.builtins.harness_controls import harness_controls_apply
from omnigent.server.session_journal import open_store
from omnigent.server.verification_files import snapshot
from omnigent.stores.conversation_store import ConversationStore
from omnigent.stores.session_journal_store import SessionJournalStore

_logger = logging.getLogger(__name__)
_ACTIVE_CHILD_STATUSES = ("running", "waiting")
STOP_GATE_LABEL = "omnigent.stop_gate"  # "<reason-hash>:<blocks so far>"
COMPLETION_LABEL = "omnigent.completion"  # "unresolved: <reason>" when a stop passed unresolved
_MAX_EVALUATIONS = 2  # Initial stop plus one correction for the same issue.
_WAITING_INPUT = "plan waiting for required human input"
_PLAN_MISSING = "record a plan (with a verification step) before finishing"
_NO_VERIFY_STEP = "plan has no verification step; add one and run it before finishing"
_VERIFY_WORDS = re.compile(r"verif|검증|리뷰|\b(review|test)", re.IGNORECASE)
_VERIFY_HOW = (
    "have a separate sub-agent check the finished work against the user's request, then write "
    "the verification step done with verdict 'passed' and verifier=<its session ID or title>, "
    "or verdict 'waived' if the work is low-risk or the user approved skipping it"
)
_CHILD_PREFIX_MIN = 8  # shortest session-ID prefix accepted as a verifier
_CHILDREN_LISTED = 5


def _verifier_child(verifier: str, dispatches: Sequence[JournalEntry]) -> str | None:
    """
    Resolve a verifier to a delegated child: exact ID, unique ID prefix, or exact title.

    :param verifier: What the coordinator wrote, e.g. ``"Verify build"``.
    :param dispatches: The session's ``dispatch`` entries, newest first.
    :returns: The child's session ID, the newest one when a title repeats.
    """
    children = [d.content["child"] for d in dispatches]
    if verifier in children:
        return verifier
    if len(verifier) >= _CHILD_PREFIX_MIN:
        matches = {child for child in children if child.startswith(verifier)}
        if len(matches) == 1:
            return matches.pop()
    return next(
        (d.content["child"] for d in dispatches if d.content.get("title") == verifier), None
    )


def _current_events(
    journal: SessionJournalStore, conversation_id: str, start: int | None
) -> tuple[list[JournalEntry], list[JournalEntry]]:
    """Exclude obsolete attempts from both evidence and the final ordering check."""

    def newest(kind: str) -> list[JournalEntry]:
        entries = journal.list_entries(
            conversation_id, kind=kind, order="desc", limit=JOURNAL_PAGE_MAX
        ).entries
        return [entry for entry in entries if start is None or entry.position > start]

    dispatches, results = newest("dispatch"), newest("dispatch_result")
    originals = {
        d.content["child"]: d.content.get("dispatch_id")
        for d in reversed(dispatches)
        if d.content.get("request_fingerprint") and not d.content.get("response_id")
    }
    return (
        [
            d
            for d in dispatches
            if not (d.content.get("response_id") and d.content.get("request_fingerprint"))
            or originals.get(d.content["child"], d.content.get("dispatch_id"))
            == d.content.get("dispatch_id")
        ],
        [r for r in results if r.content.get("disposition") != "superseded"],
    )


def _judge_verification(
    dispatches: list[JournalEntry],
    results: list[JournalEntry],
    conversation_id: str,
    steps: Sequence[dict[str, Any]],
    latest: Mapping[str, JournalEntry],
    versions: Mapping[str, str],
    store: ConversationStore,
) -> tuple[str | None, str | None]:
    """
    Judge delegated work's verification from what the journal recorded.

    A ``passed`` verdict counts when the named child was started after some work was done,
    completed, and no other child returned work since. Whether the child's judgement is
    right stays with the models. Reads a fixed number of journal pages.

    :param steps: The current plan's steps.
    :param latest: Each step's newest status, by step ID.
    :returns: ``(block reason, outcome)``; both ``None`` while every verification step is
        still open, which the open-step reason already covers.
    """
    checks = [
        step
        for step in steps
        if step.get("verify_files")
        or step["id"].casefold() in {"verify", "verification"}
        or _VERIFY_WORDS.search(f"{step.get('name', '')} {step.get('goal', '')}")
        or (step["id"] in latest and latest[step["id"]].content.get("verdict"))
    ]
    if not checks:
        return _NO_VERIFY_STEP, None
    done = [
        (step, latest[step["id"]].content)
        for step in checks
        if step["id"] in latest and latest[step["id"]].content.get("status") == "done"
    ]
    for check in checks:
        if check.get("verify_files"):
            entry = latest.get(check["id"])
            if (
                entry
                and entry.content.get("status") == "done"
                and entry.content.get("verdict") not in ("passed", "waived")
            ):
                return f"{check['id']} needs a file verification verdict", None
    if not done:
        return None, None

    passed = [
        (step, content["verifier"], _verifier_child(content["verifier"], dispatches))
        for step, content in done
        if content.get("verdict") == "passed"
    ]
    verifiers = {child for _, _, child in passed}
    problems: list[str] = []
    verified = None
    latest_request = None
    if passed and any(d.content.get("request_fingerprint") for d in dispatches):
        from omnigent.server.subagent_activity import latest_request_version

        latest_request = latest_request_version(store, conversation_id)
    # A delayed response start/return from an older dispatch is not a new input.
    # Keep the latest original even if the corresponding attempt falls off the page.
    by_child = {}
    pinned = {}
    for entry in reversed(dispatches):
        child_id = entry.content["child"]
        if entry.content.get("request_fingerprint"):
            if entry.content.get("response_id"):
                continue
            pinned[child_id] = entry
        by_child[child_id] = entry
    # A lifecycle notification can arrive after the runner opens its response.
    # It cannot refresh the input, file snapshot or generation of that dispatch.
    attempts = {
        (d.content["child"], d.content.get("dispatch_id")): d
        for d in reversed(dispatches)
        if d.content.get("request_fingerprint") and d.content.get("response_id")
    }
    last_result = {entry.content["child"]: entry for entry in reversed(results)}
    for step, verifier, child in passed:
        problem = None
        if child is None:
            problem = f"{verifier!r} is not a sub-agent of this session"
        elif child not in by_child or (
            child not in pinned and any(c == child for c, _ in attempts)
        ):
            problem = f"{verifier!r} has no current result"
        else:
            started = min(d.position for d in dispatches if d.content["child"] == child)
            dispatch = pinned.get(child, by_child[child])
            attempt = attempts.get((child, dispatch.content.get("dispatch_id")), dispatch)
            own = last_result.get(child)
            request = dispatch.content.get("request_fingerprint")
            work = set(step.get("depends_on") or ())
            if own is None or own.content.get("status") != "completed":
                state = own.content.get("status") if own is not None else "no result yet"
                problem = f"{verifier!r} did not complete ({state})"
            elif (
                own.content.get("disposition", "current") != "current"
                or own.position <= max(by_child[child].position, attempt.position)
                or any(
                    attempt.content.get(k) and attempt.content[k] != own.content.get(k)
                    for k in ("dispatch_id", "response_id")
                )
                or (request and request != latest_request)
            ):
                problem = f"{verifier!r} has no current result"
            elif any(
                r.position > own.position and r.content["child"] not in verifiers for r in results
            ):
                problem = f"other work came back after {verifier!r} finished; verify it again"
            elif latest[step["id"]].position <= own.position:
                problem = "verify the latest delegation and record its outcome before finishing"
            elif work and not all(
                dep in latest
                and latest[dep].content.get("status") == "done"
                and latest[dep].position < dispatch.position
                for dep in work
            ):
                problem = f"{verifier!r} started before any work was done or dependencies changed"
            elif not any(
                r.position < started
                and other != child
                and other in by_child
                and by_child[other].position < r.position
                and r.content.get("status") == "completed"
                and r.content.get("disposition", "current") == "current"
                for other, r in last_result.items()
            ) and not any(
                s.position < started
                and s.content.get("status") == "done"
                and (s.step in work if work else s.step != step["id"])
                for s in latest.values()
            ):
                problem = f"{verifier!r} started before any work was done, so it checked nothing"
            else:
                prior = dispatch.content.get("file_versions", {}).get(step["id"])
                current = versions.get(step["id"])
                if step.get("verify_files") or dispatch.content.get("file_versions"):
                    if not prior or not current or "unknown" in (prior, current):
                        problem = f"{step['id']} file versions unavailable; dispatch again"
                    elif prior != current:
                        problem = f"{step['id']} files changed or scope changed; verify again"
        if problem is None:
            verified = f"verified: {child}"
        elif (
            problem.startswith("verify the latest")
            or step.get("verify_files")
            or (
                child
                and any(
                    d.content["child"] == child
                    and step["id"] in d.content.get("file_versions", {})
                    for d in dispatches
                )
            )
        ):
            return problem, None
        else:
            problems.append(problem)
    if verified and not problems:
        return None, verified
    waived = next((c for _, c in done if c.get("verdict") == "waived"), None)
    if waived is not None and not problems:
        return None, f"waived: {waived.get('text')}"
    why = "; ".join(problems) or "the step is done without a verdict"
    titles = {r.content["child"]: "" for r in results}
    titles.update(
        (c, t)
        for d in dispatches
        if (c := d.content["child"]) in titles and (t := d.content.get("title") or "")
    )
    listed = ", ".join(
        f"{child} ({title})" if title else child
        for child, title in list(titles.items())[:_CHILDREN_LISTED]
    )
    returned = f"; sub-agents that returned: {listed}" if listed else ""
    return f"verification has no evidence: {why}. To finish, {_VERIFY_HOW}{returned}", None


def _stop_gate_state(
    conversation_store: ConversationStore, conv: Conversation
) -> tuple[list[str], tuple[int | None, int | None], str | None]:
    """
    List the mechanical reasons a stop should be blocked, empty when it may proceed.

    :param conversation_store: Source of child sessions and the journal's database.
    :param conv: The session that is about to stop.
    :returns: Unresolved reasons and the run and latest delegation event positions.
    """
    outcome: str | None = None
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
            if latest is not None:
                state = latest.content.get("verdict") or state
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
        steps = plan.content.get("steps", [])
        if (
            not delegated
            and not waiting
            and any(
                s.get("verify_files")
                and statuses.get(s["id"])
                and statuses[s["id"]].content.get("status") == "done"
                and statuses[s["id"]].content.get("verdict") != "waived"
                for s in steps
            )
        ):
            reasons.append("File verification needs an independent dispatch")
        if delegated and not waiting:
            active, results = _current_events(journal, conv.id, start)
            problem, outcome = _judge_verification(
                active,
                results,
                conv.id,
                steps,
                statuses,
                snapshot(conv, steps),
                conversation_store,
            )
            if problem:
                reasons.append(problem)
            checks = [
                statuses.get(step["id"])
                for step in plan.content.get("steps", [])
                if (step["id"] in statuses and statuses[step["id"]].content.get("verdict"))
                or step["id"].casefold() in {"verify", "verification"}
                or _VERIFY_WORDS.search(f"{step.get('name', '')} {step.get('goal', '')}")
            ]
            if not problem and not open_steps and event_position is not None:
                # A slow child can return after a faster sibling has been checked.
                event_position = active[0].position if active else event_position
                if results:
                    event_position = max(event_position, results[0].position)
                if not any(check and check.position > event_position for check in checks):
                    reasons.append(
                        "verify the latest delegation and record its outcome before finishing"
                    )
    return reasons, (start, event_position), outcome


def stop_gate_reasons(conversation_store: ConversationStore, conv: Conversation) -> list[str]:
    """Return unresolved reasons without updating the session's stop counter."""
    return _stop_gate_state(conversation_store, conv)[0]


def evaluate_stop_gate(conversation_store: ConversationStore, conv: Conversation) -> list[str]:
    """
    Decide a Stop: block reasons while under the cap, else ``[]`` with the outcome recorded.

    The block count lives in the ``omnigent.stop_gate`` label. A stop let through with
    unresolved reasons (cap reached, evaluation error) sets ``omnigent.completion``; a
    clean stop removes both labels, or for delegated work records its verification.
    Flag off: ``[]`` before any query or write.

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
        reasons, scope, outcome = _stop_gate_state(conversation_store, conv)
        return _apply_block_cap(conversation_store, conv.id, reasons, scope, outcome)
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
    outcome: str | None,
) -> list[str]:
    """Count blocks per reason in the session's labels; at the cap let the stop through."""
    have = store.get_labels(conversation_id, (STOP_GATE_LABEL, COMPLETION_LABEL))
    if not reasons:
        label = outcome[:200] if outcome else None
        _record(
            store,
            conversation_id,
            set_={COMPLETION_LABEL: label}
            if label and have.get(COMPLETION_LABEL) != label
            else None,
            delete=tuple(key for key in have if key != COMPLETION_LABEL or not label),
        )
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
