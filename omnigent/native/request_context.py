"""The user's own requests and the session's work state, read from the server.

Two callers share this: the original-request block attached to a sub-agent's first message,
and the state block re-injected after a context compaction or rollover. Both read the
server's stored items and journal (the state of record), never the runner's in-memory
history, which holds no input typed into a native TUI. No LLM is called; text is copied
verbatim and only truncated, with a marker saying how to read the rest.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any, TypeAlias

import httpx

from omnigent.entities.session_journal import (
    BLOCKER_INLINE_MAX_CHARS,
    VERDICT_STATUS,
    native_progress_hints,
)
from omnigent.util.http_retry import wait_out_rate_limits

_logger = logging.getLogger(__name__)

_Json: TypeAlias = dict[str, Any]  # type: ignore[explicit-any]

# Per-request cap before the whole block is fitted to its budget.
REQUEST_MAX_CHARS = 4000
# Input the harness or CLI writes into the user role, not something the user typed.
_NOT_USER_PREFIXES = (
    "[System:",
    "<task-notification>",
    "[Request interrupted",
    "<system-reminder>",
    "<command-name>",
    "<command-message>",
    "<local-command",
)
_ITEMS_SCAN = 100
_NOTES_KEPT = 3
_NATIVE_HEADER = "Native tasks (unverified; check current goal before continuing):"


def real_user_text(item: object) -> str | None:
    """
    Return an item's text when the user wrote it, else ``None``.

    :param item: A runner history item or a server session item, e.g.
        ``{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "hi"}]}``.
    :returns: The text, or ``None`` for other roles, meta items, harness notices and empty text.
    """
    if not isinstance(item, dict) or item.get("type") not in (None, "message"):
        return None
    if (
        item.get("role") != "user"
        or item.get("is_meta")
        or item.get("subagent_return_id")
        or item.get("origin")
    ):
        return None
    content = item.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        text = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict)
            and part.get("type") in ("input_text", "text")
            and isinstance(part.get("text"), str)
        )
    else:
        return None
    if not text.strip() or (
        not item.get("user_authored") and text.lstrip().startswith(_NOT_USER_PREFIXES)
    ):
        return None
    return text


async def _items_page(
    client: httpx.AsyncClient, session_id: str, order: str
) -> tuple[list[_Json], bool]:
    # One overlap row distinguishes two full pages from an unknown middle.
    limit = _ITEMS_SCAN + int(order == "asc")
    # Short budget: this runs on the spawn and SessionStart paths, which must not stall.
    resp = await wait_out_rate_limits(
        lambda: client.get(
            f"/v1/sessions/{session_id}/items",
            params={"type": "message", "order": order, "limit": limit},
            timeout=10.0,
        ),
        budget_s=10.0,
    )
    resp.raise_for_status()
    page = resp.json()
    data = page.get("data") if isinstance(page, dict) else None
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ValueError("invalid session message page")
    return data, bool(page.get("has_more", len(data) >= limit))


def select_user_requests(items: list[_Json]) -> list[tuple[str, str, str]]:
    """Keep distinct user events in chronological order, including intervening constraints."""
    picked = [
        ("Earlier user request", str(item.get("id") or f"history[{pos}]"), text)
        for pos, item in enumerate(items)
        if (text := real_user_text(item)) is not None
    ]
    if picked:
        picked[0] = ("Original user request", *picked[0][1:])
    if len(picked) > 1:
        picked[-1] = ("Latest user request", *picked[-1][1:])
    return picked


async def fetch_user_requests(
    client: httpx.AsyncClient, session_id: str, *, goal_id: str | None = None
) -> tuple[list[tuple[str, str, str]], bool]:
    """Read two bounded pages at most, plus a missing active goal by ID."""
    items, more = await _items_page(client, session_id, "desc")
    items.reverse()
    if more:
        first_page, _ = await _items_page(client, session_id, "asc")
        seen = {item["id"] for item in first_page if item.get("id")}
        more = not any(item.get("id") in seen for item in items)
        if (
            more
            and goal_id
            and goal_id not in seen
            and not any(item.get("id") == goal_id for item in items)
        ):
            # The goal can be in the unscanned middle. Older servers may ignore item_id.
            try:
                response = await wait_out_rate_limits(
                    lambda: client.get(
                        f"/v1/sessions/{session_id}/items",
                        params={"item_id": goal_id, "limit": 1},
                        timeout=5.0,
                    ),
                    budget_s=5.0,
                )
                response.raise_for_status()
                page = response.json()
                rows = page.get("data") if isinstance(page, dict) else None
                if (
                    isinstance(rows, list)
                    and len(rows) == 1
                    and isinstance(rows[0], dict)
                    and rows[0].get("id") == goal_id
                ):
                    first_page = [*first_page, rows[0]]
            except (httpx.HTTPError, ValueError):
                _logger.warning("active goal unavailable for %s", session_id)
        items = first_page + [item for item in items if item.get("id") not in seen]
    picked = select_user_requests(items)
    if more:
        # The last visible user event may precede newer instructions in the gap.
        picked = [("Visible user request", key, text) for _, key, text in picked]
    return picked, more


def render_requests(
    session_id: str,
    picked: list[tuple[str, str, str]],
    max_chars: int | None = None,
    *,
    source: str = "session",
) -> str:
    """
    Frame user messages verbatim, each with its item ID and a short sha256.

    Text over :data:`REQUEST_MAX_CHARS`, or over the block budget, is cut with a marker
    naming the tool that reads the rest; it is never reworded or silently dropped.

    :param session_id: The session the messages belong to, e.g. ``"conv_abc123"``.
    :param picked: ``(label, item_id, text)`` triples from :func:`fetch_user_requests`.
    :param max_chars: Cap for the whole block; ``None`` for no cap.
    :param source: How the header names the session, e.g. ``"parent session"``.
    :returns: The block, or ``""`` when nothing is picked or even the headers do not fit.
    """
    # Coordinator restore already names the session in its preamble.
    prefix = f"{source} {session_id}, " if source != "session" else ""
    parts = [
        (
            f"\n\n[{label} ({prefix if index == 0 else ''}item {item_id}, "
            f"sha256 {hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}) — verbatim]\n",
            item_id,
            text,
        )
        for index, (label, item_id, text) in enumerate(picked)
    ]
    if not parts:
        return ""

    def marker(item_id: str, missing: int) -> str:
        return (
            f"\n[truncated {missing} chars — sys_session_get_history "
            f"conversation_id={session_id} item_id={item_id}]\n"
        )

    def render(takes: list[int]) -> str:
        out = []
        for (header, item_id, text), take in zip(parts, takes, strict=True):
            body = text[:take]
            if take < len(text):
                body = (
                    text[: (take + 1) // 2]
                    + marker(item_id, len(text) - take)
                    + text[len(text) - take // 2 :]
                )
            out.append(header + body)
        # Native clients trim the outer message, including pasted blocks.
        # Keep significant final whitespace inside the budgeted frame.
        if parts[-1][2][-1:].isspace():
            out.append("\n[End of user instructions]")
        return "".join(out)

    takes = [min(len(text), REQUEST_MAX_CHARS) for _, _, text in parts]
    block = render(takes)
    if max_chars is None or len(block) <= max_chars:
        return block
    # A short instruction costs less than its truncation marker.
    fitted = [
        take
        if take == len(text) and take <= 32 + len(marker(item_id, take - 32))
        else min(take, 32)
        for take, (_, item_id, text) in zip(takes, parts, strict=True)
    ]
    floor = len(render(fitted))
    if floor > max_chars:
        return ""
    remaining = max_chars - floor
    for idx, take in enumerate(takes):
        share = min(take - fitted[idx], remaining // (len(takes) - idx))
        fitted[idx] += share
        remaining -= share
    block = render(fitted)
    while len(block) > max_chars and any(fitted):  # digit-width slack in the markers
        pos = max(range(len(fitted)), key=fitted.__getitem__)
        fitted[pos] = max(0, fitted[pos] - (len(block) - max_chars))
        block = render(fitted)
    return block if len(block) <= max_chars else ""


async def _journal(
    client: httpx.AsyncClient, session_id: str, kind: str, limit: int
) -> tuple[list[_Json], list[str]]:
    resp = await wait_out_rate_limits(
        lambda: client.get(
            f"/v1/sessions/{session_id}/journal",
            params={
                "kind": kind,
                "order": "desc",
                "limit": limit,
                **({"include_step_status": "true"} if kind == "plan" else {}),
            },
            timeout=10.0,
        ),
        budget_s=10.0,
    )
    resp.raise_for_status()
    page = resp.json()
    data = page.get("data") if isinstance(page, dict) else None
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise ValueError("invalid journal page")
    progress = page.get("native_progress")
    return data, native_progress_hints(progress) if isinstance(progress, list) else []


async def fetch_work_state(
    client: httpx.AsyncClient, session_id: str, *, allow_native: bool = True
) -> tuple[str, str | None]:
    """
    The session's current plan with each step's latest status, and its latest notes.

    :param client: Server client whose base URL is the Omnigent server.
    :param session_id: Session to read, e.g. ``"conv_abc123"``.
    :param allow_native: Include unverified native progress hints outside rollover.
    :returns: State lines and the current goal item ID, if set.
    :raises httpx.HTTPError: When the server cannot be read.
    """
    entries, goal = await _work_entries(client, session_id, allow_native=allow_native)
    return "\n".join(entries), goal


async def _work_entries(
    client: httpx.AsyncClient, session_id: str, *, allow_native: bool
) -> tuple[list[str], str | None]:
    """Preserve entry boundaries, including multiline conditions in decisions."""
    goal_id = None
    lines: list[str] = []
    other_steps: list[str] = []
    plans, native = await _journal(client, session_id, "plan", 1)
    if allow_native and not plans and native:
        lines.append(_NATIVE_HEADER + "".join(f"\n- {task}" for task in native))
    plan = plans[0].get("content") if plans else None
    start = plan.get("run_start_position") if isinstance(plan, dict) else None
    if isinstance(plan, dict) and isinstance(plan.get("steps"), list):
        blockers = plan.get("step_blockers")
        if not isinstance(blockers, dict):
            blockers = {}
        progress = plan.get("step_progress")
        if not isinstance(progress, dict):
            progress = {}
        verdicts = plan.get("step_verdict")
        if not isinstance(verdicts, dict):
            verdicts = {}
        status = plan.get("step_status")
        if not isinstance(status, dict):
            # Older servers do not attach run-scoped statuses. Ignore rows
            # from before the selected plan rather than restoring stale progress.
            status = {}
            verdicts = {}
            position = plans[0].get("position")
            entries, _ = await _journal(client, session_id, "status", 100)
            for entry in entries:
                if isinstance(position, int) and entry.get("position", -1) <= position:
                    break
                step = entry.get("step")
                content = entry.get("content")
                if isinstance(step, str) and step not in status and isinstance(content, dict):
                    status[step] = str(content.get("status") or "")
                    verdicts[step] = content.get("verdict")
                    if status[step] in ("needs_input", "failed"):
                        blockers[step] = content.get("text")
                    elif status[step] == "started":
                        progress[step] = content.get("text")
        lines.append(f"Plan: {plan.get('name') or ''}".rstrip())
        if isinstance(goal := plan.get("goal_item_id"), str) and goal:
            goal_id = goal
            lines.append(f"Goal item: {goal}")
        for step in plan["steps"]:
            if isinstance(step, dict):
                step_id = str(step.get("id"))
                current = status.get(step_id) or "pending"
                target = lines if current in ("started", "needs_input", "failed") else other_steps
                line = f"- {step_id} [{current}] {step.get('name') or ''}"
                verdict = verdicts.get(step_id)
                if isinstance(verdict, str) and VERDICT_STATUS.get(verdict) == current:
                    line += f" (recorded verdict={verdict})"
                if current == "started":
                    detail = progress.get(step_id)
                    if isinstance(detail, str) and 0 < len(detail) <= BLOCKER_INLINE_MAX_CHARS:
                        line += f" — {detail}"
                    elif step_id in progress and detail != "":
                        line += f" — sys_journal_read kind=status step={step_id}"
                if current in ("needs_input", "failed"):
                    reason = blockers.get(step_id)
                    line += (
                        f" — {reason}"
                        if isinstance(reason, str) and 0 < len(reason) <= BLOCKER_INLINE_MAX_CHARS
                        else f" — sys_journal_read kind=status step={step_id}"
                    )
                target.append(line)
    notes, _ = await _journal(client, session_id, "note", _NOTES_KEPT)
    for entry in notes:
        if isinstance(start, int) and entry.get("position", -1) <= start:
            break
        if plans and entry.get("scheduled_task_run_id") != plans[0].get("scheduled_task_run_id"):
            continue
        content = entry.get("content")
        body = content.get("body") if isinstance(content, dict) else None
        if isinstance(body, str) and body.strip():
            lines.append(f"Note: {body.strip()}")
    return lines + other_steps, goal_id


async def build_context_state_block(
    client: httpx.AsyncClient, session_id: str, *, reason: str, max_chars: int = 2000
) -> str:
    """
    The block re-injected once after a compaction or rollover, built without an LLM.

    :param client: Server client whose base URL is the Omnigent server.
    :param session_id: Session to read, e.g. ``"conv_abc123"``.
    :param reason: What just happened, e.g. ``"compaction"`` or ``"rollover"``.
    :param max_chars: Cap for the whole block.
    :returns: The block, or ``""`` when the server cannot be read or holds nothing to keep.
    """
    warning = ""
    try:
        entries, goal_id = await _work_entries(
            client, session_id, allow_native=reason != "rollover"
        )
    except (httpx.HTTPError, ValueError):
        _logger.warning("journal for %s not read", session_id, exc_info=True)
        if reason == "rollover":
            return ""
        entries, goal_id = [], None
        warning = "\n[Work state unavailable. Check sys_journal_read before acting.]"
    try:
        picked, more = await fetch_user_requests(
            client, session_id, goal_id=None if reason == "rollover" else goal_id
        )
    except (httpx.HTTPError, ValueError):
        _logger.warning("requests for %s not read", session_id, exc_info=True)
        if not entries or reason == "rollover":
            return ""
        picked, more = [], True
    if goal_id and not any(key == goal_id for _, key, _ in picked):
        more = True
    state = "\n".join(entries)
    if not state and not picked and not more:
        return ""
    if not state and not warning and reason != "rollover":
        warning = "\n[No saved work state. Check relevant session history before resuming work.]"
    head = (
        f"[Omnigent context after {reason}. Read omitted instructions before acting: "
        f"sys_session_get_history conversation_id={session_id} with item_id or user_only=true.]"
        + warning
    )
    room = max_chars - len(head)
    if room <= 0:
        return ""
    tail = f"\n\n[Work state]\n{state}" if state else ""
    # Keep the request IDs and excerpts visible even when a journal plan is large.
    tail_room = room // 3 if picked else room
    complete = ""
    if reason == "rollover":
        tail_room = room
    elif (
        picked
        and not more
        and sum(len(text) for _, _, text in picked) <= room
        and all(len(text) <= REQUEST_MAX_CHARS for _, _, text in picked)
    ):
        # Never trade an instruction for extra journal text.
        complete = render_requests(session_id, picked)
        tail_room = max(tail_room, room - len(complete))
    if len(tail) > tail_room:
        if reason == "rollover":
            return ""
        marker = "\n[more work state: sys_journal_read]"
        # Never leave a decision prefix without the qualifying text that follows.
        tail = "\n[Work state]"
        omitted_note = False
        for entry in entries:
            is_note = entry.startswith("Note: ")
            if is_note and omitted_note:
                continue
            if len(tail) + 1 + len(entry) + len(marker) > tail_room:
                # A superseded note must not appear to be the newest decision.
                # Later step statuses are still useful without the bulky notes.
                if entry.startswith(_NATIVE_HEADER):
                    marker = "\n[native tasks: sys_journal_read kind=plan limit=1]"
                    if len(entries) > 1:
                        marker += "\n[decisions: sys_journal_read kind=note]"
                    continue
                if is_note:
                    omitted_note = True
                    continue
                break
            tail += "\n" + entry
        if tail == "\n[Work state]":
            tail = ""
        tail = tail + marker if tail_room >= len(marker) else ""
    budget = room - len(tail)
    if reason == "rollover" and (not picked or more or not state):
        return ""
    short_head = f"[Omnigent context after {reason}. Session {session_id}.]" + warning
    if complete and len(complete) <= budget:
        return short_head + complete + tail
    rendered = render_requests(session_id, picked, budget)
    if reason == "rollover":
        if (
            not rendered
            or any(len(text) > REQUEST_MAX_CHARS for _, _, text in picked)
            or rendered != render_requests(session_id, picked)
        ):
            return ""
        return short_head + rendered + tail
    if more or (picked and not rendered):
        # Preserve all visible requests when possible. A gap can hide the active goal.
        marker = "\n[Incomplete history. Retrieve missing instructions before acting.]"
        if budget <= len(marker):
            return ""
        if not picked:
            return head + marker + tail
        focus = {picked[-1][1], goal_id or picked[0][1]}
        for subset in (
            picked,
            [
                item
                for item in picked
                if item[1] in focus or item == picked[0] or item in picked[-2:]
            ],
            [item for item in picked if item[1] in focus or item == picked[0]],
            [item for item in picked if item[1] in focus],
            picked[-1:],
        ):
            kept = {key for _, key, _ in subset}
            refs = ", ".join(key for _, key, _ in picked if key not in kept)
            notice = marker
            if refs and len(refs) <= budget // 5:
                notice += f" Known omitted item IDs: {refs}."
            rendered = render_requests(session_id, subset, budget - len(notice))
            if not rendered and notice != marker:
                notice = marker
                rendered = render_requests(session_id, subset, budget - len(marker))
            if rendered:
                return head + notice + rendered + tail
        return ""
    return head + rendered + tail
