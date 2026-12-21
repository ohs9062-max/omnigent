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
_NOTE_CHARS = 300


def real_user_text(item: object) -> str | None:
    """
    Return an item's text when the user wrote it, else ``None``.

    :param item: A runner history item or a server session item, e.g.
        ``{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "hi"}]}``.
    :returns: The text, or ``None`` for other roles, meta items, harness notices and empty text.
    """
    if not isinstance(item, dict) or item.get("type") not in (None, "message"):
        return None
    if item.get("role") != "user" or item.get("is_meta"):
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
    if not text.strip() or text.lstrip().startswith(_NOT_USER_PREFIXES):
        return None
    return text


async def _items_page(
    client: httpx.AsyncClient, session_id: str, order: str
) -> tuple[list[_Json], bool]:
    # Short budget: this runs on the spawn and SessionStart paths, which must not stall.
    resp = await wait_out_rate_limits(
        lambda: client.get(
            f"/v1/sessions/{session_id}/items",
            params={"type": "message", "order": order, "limit": _ITEMS_SCAN},
            timeout=10.0,
        ),
        budget_s=10.0,
    )
    resp.raise_for_status()
    page = resp.json()
    data = page.get("data")
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ValueError("invalid session message page")
    return data, bool(page.get("has_more", len(data) >= _ITEMS_SCAN))


async def fetch_user_requests(
    client: httpx.AsyncClient, session_id: str, *, latest: int = 1
) -> list[tuple[str, str, str]]:
    """
    The session's first and latest user-written messages, oldest first.

    :param client: Server client whose base URL is the Omnigent server.
    :param session_id: Session to read, e.g. ``"conv_abc123"``.
    :param latest: How many of the most recent user messages to add after the first.
    :returns: ``(label, item_id, text)`` triples, e.g.
        ``[("Original user request", "msg_1", "fix it")]``; empty when there is none.
    :raises httpx.HTTPError: When the server cannot be read.
    """
    items, more = await _items_page(client, session_id, "asc")
    first = next(
        (
            (str(item.get("id")), text)
            for item in items
            if (text := real_user_text(item)) is not None
        ),
        None,
    )
    if first is None:
        return []
    recent: list[tuple[str, str]] = []
    if more:
        items, _ = await _items_page(client, session_id, "desc")
    else:
        items.reverse()
    for item in items:
        text = real_user_text(item)
        if text is None:
            continue
        if str(item.get("id")) == first[0] or len(recent) >= latest:
            break
        recent.append((str(item.get("id")), text))
    picked = [("Original user request", *first)]
    labels = ["Latest user request"] + ["Earlier user request"] * max(0, latest - 1)
    picked += [(label, *pair) for label, pair in zip(labels, recent, strict=False)][::-1]
    return picked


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
    parts = [
        (
            f"\n\n[{label} ({source} {session_id}, item {item_id}, "
            f"sha256 {hashlib.sha256(text.encode('utf-8')).hexdigest()[:12]}) — verbatim]\n",
            item_id,
            text,
        )
        for label, item_id, text in picked
    ]
    if not parts:
        return ""

    def render(takes: list[int]) -> str:
        out = []
        for (header, item_id, text), take in zip(parts, takes, strict=True):
            body = text[:take]
            if take < len(text):
                body = (
                    text[: (take + 1) // 2]
                    + (
                        f"\n[truncated {len(text) - take} chars — sys_session_get_history "
                        f"conversation_id={session_id} item_id={item_id}]\n"
                    )
                    + text[len(text) - take // 2 :]
                )
            out.append(header + body)
        return "".join(out)

    takes = [min(len(text), REQUEST_MAX_CHARS) for _, _, text in parts]
    block = render(takes)
    if max_chars is None or len(block) <= max_chars:
        return block
    floor = len(render([0] * len(parts)))
    if floor > max_chars:
        return ""
    remaining = max_chars - floor
    fitted: list[int] = []
    for idx, take in enumerate(takes):
        share = min(take, remaining // (len(takes) - idx))
        fitted.append(share)
        remaining -= share
    block = render(fitted)
    while len(block) > max_chars and any(fitted):  # digit-width slack in the markers
        pos = max(range(len(fitted)), key=fitted.__getitem__)
        fitted[pos] = max(0, fitted[pos] - (len(block) - max_chars))
        block = render(fitted)
    return block if len(block) <= max_chars else ""


async def _journal(
    client: httpx.AsyncClient, session_id: str, kind: str, limit: int
) -> list[_Json]:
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
    data = resp.json().get("data")
    return [entry for entry in data if isinstance(entry, dict)] if isinstance(data, list) else []


async def fetch_work_state(client: httpx.AsyncClient, session_id: str) -> str:
    """
    The session's current plan with each step's latest status, and its latest notes.

    :param client: Server client whose base URL is the Omnigent server.
    :param session_id: Session to read, e.g. ``"conv_abc123"``.
    :returns: Plain lines, or ``""`` when the journal holds no plan and no note.
    :raises httpx.HTTPError: When the server cannot be read.
    """
    lines: list[str] = []
    plans = await _journal(client, session_id, "plan", 1)
    plan = plans[0].get("content") if plans else None
    if isinstance(plan, dict) and isinstance(plan.get("steps"), list):
        status = plan.get("step_status")
        if not isinstance(status, dict):
            # Older servers do not attach run-scoped statuses. Ignore rows
            # from before the selected plan rather than restoring stale progress.
            status = {}
            position = plans[0].get("position")
            for entry in await _journal(client, session_id, "status", 100):
                if isinstance(position, int) and entry.get("position", -1) <= position:
                    break
                step = entry.get("step")
                content = entry.get("content")
                if isinstance(step, str) and step not in status and isinstance(content, dict):
                    status[step] = str(content.get("status") or "")
        lines.append(f"Plan: {plan.get('name') or ''}".rstrip())
        for step in plan["steps"]:
            if isinstance(step, dict):
                step_id = str(step.get("id"))
                lines.append(
                    f"- {step_id} [{status.get(step_id) or 'pending'}] {step.get('name') or ''}"
                )
    notes = await _journal(client, session_id, "note", _NOTES_KEPT)
    for entry in reversed(notes):
        content = entry.get("content")
        body = content.get("body") if isinstance(content, dict) else None
        if isinstance(body, str) and body.strip():
            lines.append(f"Note: {body.strip()[:_NOTE_CHARS]}")
    return "\n".join(lines)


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
    try:
        state = await fetch_work_state(client, session_id)
        items, more = await _items_page(client, session_id, "desc")
        if more:
            first_page, _ = await _items_page(client, session_id, "asc")
            seen = {item.get("id") for item in first_page if item.get("id")}
            more = not any(item.get("id") in seen for item in items)
            items = first_page + [item for item in reversed(items) if item.get("id") not in seen]
        else:
            items.reverse()
        requests = [
            (str(item.get("id")), text)
            for item in items
            if (text := real_user_text(item)) is not None
        ]
        picked = [("Earlier user request", key, text) for key, text in requests]
        if picked:
            picked[0] = ("Original user request", *requests[0])
        if len(picked) > 1:
            picked[-1] = ("Latest user request", *requests[-1])
    except (httpx.HTTPError, ValueError):
        _logger.warning("context state for %s not read", session_id, exc_info=True)
        return ""
    if not state and not picked:
        return ""
    head = (
        f"[Omnigent context after {reason}: the user's own words and the journal state, "
        "from the session record. User excerpts are verbatim. Retrieve a specific item "
        "with item_id or page back with older_than using "
        f"sys_session_get_history conversation_id={session_id}.]"
    )
    room = max_chars - len(head)
    if room <= 0:
        return ""
    tail = f"\n\n[Work state]\n{state}" if state else ""
    # Keep the request IDs and excerpts visible even when a journal plan is large.
    tail_room = room // 3 if picked else room
    if reason == "rollover":
        tail_room = room
    if len(tail) > tail_room:
        if reason == "rollover":
            return ""
        marker = "\n[more work state: sys_journal_read]"
        tail = tail[: tail_room - len(marker)] + marker if tail_room > len(marker) else ""
    budget = room - len(tail)
    if reason == "rollover" and (not picked or more or not state):
        return ""
    rendered = render_requests(session_id, picked, budget)
    if reason == "rollover":
        if not rendered or any(text not in rendered for _, _, text in picked):
            return ""
    elif picked and (not rendered or more):
        # Preserve the original and newest instructions when the full list cannot fit.
        marker = "\n[Earlier instructions are available in the session history. "
        marker += "Before acting, retrieve missing instructions that could govern the next action."
        priority = picked[:1] + picked[max(1, len(picked) - 2) :]
        omitted = picked[1 : max(1, len(picked) - 2)]
        refs = ", ".join(key for _, key, _ in omitted)
        if refs and len(refs) <= budget // 5:
            marker += f" Known omitted item IDs: {refs}."
        marker += "]"
        if budget <= len(marker):
            return ""
        rendered = marker + render_requests(session_id, priority, budget - len(marker))
    return head + rendered + tail
