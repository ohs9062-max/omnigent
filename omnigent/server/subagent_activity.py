"""Durable parent-chat links for subagent delegation and returned results."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from omnigent.entities import (
    Conversation,
    ConversationItem,
    FunctionCallOutputData,
    MessageData,
    NewConversationItem,
    ResourceEventData,
    SlashCommandData,
)
from omnigent.harness_aliases import is_native_harness
from omnigent.harnesses.codex_native.side_chat import is_side_chat_child
from omnigent.native.request_context import real_user_text, render_requests
from omnigent.policies.builtins.harness_controls import harness_controls_apply
from omnigent.runtime import session_stream
from omnigent.server.schemas import OutputItemDoneEvent, SessionEventInput
from omnigent.stores import ConversationStore
from omnigent.stores.conversation_store import CREATED_BY_SESSION_LABEL_KEY
from omnigent.tools.builtins.session_message import LEGACY_SESSION_MESSAGE_MAX_CHARS
from omnigent.util.session_lifecycle import title_without_closed_marker

_logger = logging.getLogger(__name__)
_TASK_NOTIFICATION_OPEN = "<task-notification>"
_TASK_NOTIFICATION_CLOSE = "</task-notification>"
_TERMINAL_TASK_STATUS_RE = re.compile(
    r"<status>\s*(completed|failed|cancelled|killed)\s*</status>"
)
_TASK_ID_RE = re.compile(r"<(task-id|tool-use-id)>\s*([^<]+?)\s*</\1>")
_COMPLETION_EVENT_TYPE = "session.subagent.completion-observed"
_COMPLETION_RESOURCE_TYPE = "subagent_completion"
_TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})


def native_subagent_terminal_status(
    status: str,
    *,
    harness: str | None,
    turn_outcome: object = None,
    turn_completed: object = None,
) -> str | None:
    """A Claude or unresolved-harness idle needs an explicit completion signal."""
    if status not in {"idle", "failed"}:
        return None
    if isinstance(turn_outcome, str) and turn_outcome in {"completed", "failed", "cancelled"}:
        return turn_outcome
    if status == "failed":
        return "failed"
    if harness in {None, "auto", "any", "claude-native"} and turn_completed is not True:
        return None
    return "completed"


def _title(child: Conversation) -> str:
    named = (
        child.task_summary
        or child.labels.get("omnigent.claude_native.description")
        or child.labels.get("omnigent.codex_native.agent_nickname")
        or child.labels.get("omnigent.codex_native.agent_role")
    )
    if named:
        return named
    title = child.title or ""
    if child.labels.get("omnigent.wrapper", "").endswith("-subagent"):
        if child.sub_agent_name:
            return child.sub_agent_name.rpartition(":")[2]
        prefix = title.partition(":")[0]
        if prefix.endswith("-native-ui-subagent"):
            return "Sub-agent"
        return prefix or child.sub_agent_name or "Sub-agent"
    if title.startswith("ui:"):
        return title.split(":", 2)[-1]
    return title.partition(":")[2] or title or child.sub_agent_name or "Sub-agent"


def _completion_marker_id(kind: str, native_id: str) -> str:
    key = f"claude-subagent-completion:{kind}:{native_id}"
    return hashlib.sha256(key.encode()).hexdigest()[:32]


def _completion_marker(kind: str, native_id: str, status: str) -> NewConversationItem:
    stable_id = _completion_marker_id(kind, native_id)
    return NewConversationItem(
        type="resource_event",
        stable_id=stable_id,
        response_id="subagent_" + stable_id,
        data=ResourceEventData(
            event_type=_COMPLETION_EVENT_TYPE,
            resource_id=native_id,
            resource_type=_COMPLETION_RESOURCE_TYPE,
            resource={"kind": kind, "status": status},
        ),
    )


def _completion_status(
    parent_id: str,
    kind: str,
    native_id: str,
    store: ConversationStore,
) -> str | None:
    marker = store.get_item(parent_id, _completion_marker_id(kind, native_id))
    if marker is None or not isinstance(marker.data, ResourceEventData):
        return None
    resource = marker.data.resource
    status = resource.get("status") if isinstance(resource, dict) else None
    if (
        marker.data.event_type != _COMPLETION_EVENT_TYPE
        or marker.data.resource_id != native_id
        or marker.data.resource_type != _COMPLETION_RESOURCE_TYPE
        or not isinstance(resource, dict)
        or resource.get("kind") != kind
        or not isinstance(status, str)
        or status not in _TERMINAL_STATUSES
    ):
        return None
    return status


async def _recorded_completion_status(
    parent_id: str,
    child: Conversation,
    store: ConversationStore,
) -> str | None:
    for kind, label in (
        ("task", "omnigent.claude_native.subagent_id"),
        ("call", "omnigent.claude_native.tool_use_id"),
    ):
        native_id = child.labels.get(label)
        if native_id:
            status = await asyncio.to_thread(_completion_status, parent_id, kind, native_id, store)
            if status:
                return status
    return None


def _native_request_id(
    child_id: str, turn_id: str, store: ConversationStore, *, exact: bool = False
) -> str | None:
    """Find the request preceding this response, skipping native context turns."""
    after: str | None = None
    found_response = False
    while True:
        page = store.list_items(child_id, order="desc", limit=100, after=after)
        for row in page.data:
            found_response = found_response or row.response_id == turn_id
            if (row.response_id == turn_id if exact else found_response) and (
                isinstance(row.data, SlashCommandData)
                or (
                    isinstance(row.data, MessageData)
                    and row.data.role == "user"
                    and not row.data.is_meta
                )
            ):
                return row.id
        if not page.has_more or page.last_id is None:
            return None
        after = page.last_id


def delegation_source_id(child: Conversation) -> str | None:
    """Identify a direct parent or the server-authorized independent worker's creator."""
    return child.parent_conversation_id or child.labels.get(CREATED_BY_SESSION_LABEL_KEY)


@dataclass(frozen=True)
class RequirementPin:
    version: str
    request_fingerprint: str


def _pin(block: str, request: tuple[str, str]) -> RequirementPin:
    return RequirementPin(
        hashlib.sha256(block.encode()).hexdigest(), _requirement_version(request)
    )


def _request_source(store: ConversationStore, child: Conversation) -> Conversation | None:
    """Resolve the parent only when server controls apply to both sessions."""
    parent_id = delegation_source_id(child)
    if (
        parent_id is None
        or is_side_chat_child(child.labels)
        or not harness_controls_apply(child.labels)
    ):
        return None
    parent = store.get_conversation(parent_id)
    if parent is None or not harness_controls_apply(parent.labels):
        return None
    root_ids = {child.root_conversation_id, parent.root_conversation_id} - {
        None,
        child.id,
        parent.id,
    }
    for root_id in root_ids:
        assert root_id is not None
        root = store.get_conversation(root_id)
        if root is None or not harness_controls_apply(root.labels):
            return None
    return parent


def _request_text(row: ConversationItem | None) -> tuple[str, str] | None:
    if row is None:
        return None
    data = row.data
    if not isinstance(data, MessageData) or data.role != "user":
        return None
    # Preserve provenance exactly as the runner and journal do. A different
    # selection here invalidates a valid runner block and appends it twice.
    text = real_user_text(data.model_dump())
    return (row.id, text) if text else None


def render_original_request(
    source_id: str,
    requests: list[tuple[str, str]],
    budget: int | None = None,
    *,
    incremental: bool = False,
) -> str:
    """Use the same durable references and truncation as the runner."""
    return render_requests(
        source_id,
        [
            (
                "Original user request"
                if not i and not incremental
                else "Latest user request"
                if i == len(requests) - 1
                else "Earlier user request",
                ref,
                text,
            )
            for i, (ref, text) in enumerate(requests)
        ],
        budget,
        source="parent session",
    )


def _user_request(
    store: ConversationStore, session_id: str, *, order: Literal["asc", "desc"]
) -> tuple[str, str] | None:
    after = None
    while True:
        page = store.list_items(session_id, order=order, type="message", limit=100, after=after)
        for row in page.data:
            if (request := _request_text(row)) is not None:
                return request
        if not page.has_more or page.last_id is None:
            return None
        after = page.last_id


def _requirement_version(request: tuple[str, str]) -> str:
    # Hash the untruncated request identity so budgeting doesn't change its version.
    ref, text = request
    return hashlib.sha256(f"{ref}\0{text}".encode()).hexdigest()


def latest_request_version(store: ConversationStore, session_id: str) -> str | None:
    """Check the newest page only. Missing evidence cannot refresh an older verdict."""
    page = store.list_items(session_id, order="desc", type="message", limit=100)
    for row in page.data:
        if (request := _request_text(row)) is not None:
            return _requirement_version(request)
    return None


def prepare_child_request(
    store: ConversationStore, child: Conversation, body: SessionEventInput
) -> tuple[SessionEventInput, RequirementPin | None]:
    """Attach the durable parent request to a user input before its delivery."""
    if body.type != "message" or body.data.get("role", "user") != "user":
        return body, None
    content = body.data.get("content")
    if not isinstance(content, list) or body.data.get("is_meta"):
        return body, None
    from omnigent.server.task_claim import claim_task, has_task_claim

    try:
        parent = _request_source(store, child)
    except Exception:
        # For explicit claims we cannot safely forward without resolving the tree.
        if has_task_claim(child):
            raise
        _logger.warning("Could not resolve original request for %s", child.id, exc_info=True)
        return body, None
    if parent is None:
        return body, None
    claim_task(store, child)
    try:
        return prepare_delegated_request(
            store, parent, body, attach=child.parent_conversation_id is not None, recipient=child
        )
    except Exception:
        _logger.warning("Could not attach original request to %s", child.id, exc_info=True)
        return body, None


def prepare_delegated_request[Event: SessionEventInput](
    store: ConversationStore,
    source: Conversation,
    body: Event,
    *,
    attach: bool = True,
    recipient: Conversation | None = None,
) -> tuple[Event, RequirementPin | None]:
    """Attach the source request for an authorized parent or orchestration source."""
    content = body.data.get("content")
    if not isinstance(content, list) or not harness_controls_apply(source.labels):
        return body, None
    try:
        root_id = source.root_conversation_id
        if root_id and root_id != source.id:
            root = store.get_conversation(root_id)
            if root is None or not harness_controls_apply(root.labels):
                return body, None
        latest = _user_request(store, source.id, order="desc")
        if latest is None:
            return body, None
        if recipient is not None and attach:
            from omnigent.server.session_journal import open_store

            journal = open_store(store)
            result = (
                journal.current_dispatch_result(
                    source.id,
                    _task_key(recipient),
                    request_fingerprint=_requirement_version(latest),
                )
                if journal
                else None
            )
            if (
                result
                and result.content.get("child") == recipient.id
                and result.content.get("status") == "completed"
                and result.content.get("requirement_version")
            ):
                return body, RequirementPin(
                    result.content["requirement_version"], _requirement_version(latest)
                )
        first = _user_request(store, source.id, order="asc")
        if first is None:
            return body, None
        requests = list(dict.fromkeys((first, latest)))
        block = render_original_request(source.id, requests)
        marker = f"\n\n[Original user request (parent session {source.id}, item "
        for part in content:
            text = part.get("text") if isinstance(part, dict) else None
            if not isinstance(text, str):
                continue
            for label in ("Latest user request", "Earlier user request"):
                suffix = render_requests(source.id, [(label, *latest)], source="parent session")
                if text.endswith(suffix):
                    return body, _pin(suffix, latest)
            if text == block:
                return body, _pin(block, latest)
            offset = text.find(marker)
            if offset < 0:
                # After an earlier dispatch, the runner sends only new instructions.
                offset = text.find(f"\n\n[Earlier user request (parent session {source.id}, item ")
            if offset < 0:
                continue
            previous = text[offset:]
            source_label = f"[Message from session {source.id}]\n"
            instruction_length = (
                offset - len(source_label) if text.startswith(source_label) else offset
            )
            if previous in (
                block,
                render_original_request(
                    source.id, requests, LEGACY_SESSION_MESSAGE_MAX_CHARS - instruction_length
                ),
            ):
                return body, _pin(previous, latest)
            pinned = _queued_request_pin(store, source.id, previous)
            if pinned is not None and (
                not attach or pinned.request_fingerprint == _requirement_version(latest)
            ):
                return body, pinned
        if not attach:
            return body, None
        return body.model_copy(
            update={
                "data": {
                    **body.data,
                    "content": [*content, {"type": "input_text", "text": block}],
                }
            }
        ), _pin(block, latest)
    except Exception:
        _logger.warning("Could not attach original request from %s", source.id, exc_info=True)
        return body, None


def _queued_request_pin(
    store: ConversationStore, source_id: str, block: str
) -> RequirementPin | None:
    """Verify an already-saved block when its source has since received another request."""
    headers = re.compile(
        r"\n\n\[(Original|Earlier|Latest) user request \((?:parent session "
        + re.escape(source_id)
        + r", )?item ([0-9a-f]{32}), sha256 [0-9a-f]{12}\) — verbatim\]\n"
    )
    refs = headers.findall(block)
    if not refs or len(refs) > 100 or refs[0][0] not in ("Original", "Earlier"):
        return None
    requests = []
    for _, ref in refs:
        request = _request_text(store.get_item(source_id, ref))
        if request is None:
            return None
        requests.append(request)
    if render_original_request(source_id, requests, incremental=refs[0][0] == "Earlier") != block:
        return None
    return _pin(block, requests[-1])


def _task_key(child: Conversation) -> str:
    title = title_without_closed_marker(child.title)
    return hashlib.sha256((title or child.id).encode()).hexdigest()[:32]


def record_child_dispatch(
    store: ConversationStore, child: Conversation, dispatch_id: str, version: RequirementPin
) -> None:
    """Journal the input under its delivery identity before forwarding it."""
    _write_dispatch_journal(
        store,
        child,
        "delegated",
        None,
        f"dispatch:{_task_key(child)}:{dispatch_id}",
        dispatch_id=dispatch_id,
        pin=version,
    )


def record_child_attempt(
    store: ConversationStore, child_id: str, dispatch_id: str, response_id: str
) -> None:
    """Bind an opened runner response to an existing dispatch."""
    from omnigent.server.session_journal import open_store

    try:
        child = store.get_conversation(child_id)
        if child is None:
            return
        source = _request_source(store, child)
        if source is None:
            return
        journal = open_store(store)
        if journal is not None:
            journal.record_dispatch_attempt(source.id, _task_key(child), dispatch_id, response_id)
    except Exception:
        _logger.warning("Could not journal response generation for %s", child_id, exc_info=True)


def _native_dispatch_alias_id(item_id: str) -> str:
    return hashlib.sha256(f"subagent-native-dispatch:{item_id}".encode()).hexdigest()[:32]


def native_dispatch_alias(
    store: ConversationStore,
    child: Conversation,
    item: NewConversationItem,
    pending_id: str,
) -> list[NewConversationItem]:
    """Associate the durable transcript echo with its queued dispatch in the same append."""
    if item.stable_id is None or not harness_controls_apply(child.labels):
        return []
    try:
        if _request_source(store, child) is None:
            return []
        return [
            NewConversationItem(
                type="resource_event",
                stable_id=_native_dispatch_alias_id(item.stable_id),
                response_id=item.response_id,
                data=ResourceEventData(
                    event_type="session.subagent.dispatch-echo",
                    resource_id=pending_id,
                    resource_type="subagent_dispatch",
                ),
            )
        ]
    except Exception:
        _logger.warning("Could not bind native dispatch for %s", child.id, exc_info=True)
        return []


def _write_dispatch_journal(
    store: ConversationStore,
    child: Conversation,
    phase: str,
    status: str | None,
    key: str,
    *,
    dispatch_id: str | None = None,
    pin: RequirementPin | None = None,
    response_id: str | None = None,
    native_response_id: str | None = None,
    controlled_only: bool = False,
) -> None:
    """Add one journal entry to the parent for a delegation or its return; never raises."""
    try:
        from omnigent.db.utils import now_epoch
        from omnigent.server.session_journal import open_store

        journal = open_store(store)
        parent_id = (
            delegation_source_id(child)
            if pin is not None or (phase == "returned" and harness_controls_apply(child.labels))
            else child.parent_conversation_id
        )
        if journal is None or parent_id is None:
            return
        current_version = None
        task_key = None
        if phase == "delegated":
            first = next(
                (
                    row.data
                    for row in store.list_items(child.id, limit=5).data
                    if isinstance(row.data, MessageData)
                    and row.data.role == "user"
                    and not row.data.is_meta
                ),
                None,
            )
            chars = (
                sum(len(b.get("text") or "") for b in first.content if isinstance(b, dict))
                if first is not None
                else None
            )
            versions = {}
            if harness_controls_apply(child.labels):
                from omnigent.server.verification_files import snapshot

                plan = journal.current_plan(parent_id)
                if plan:
                    parent = _request_source(store, child)
                    if parent:
                        versions = snapshot(parent, plan.content["steps"], store)
            kind, content = (
                "dispatch",
                {
                    "child": child.id,
                    "agent": child.sub_agent_name or child.agent_id,
                    "title": _title(child),
                    "model": child.model_override or child.reported_model,
                    "reasoning_effort": child.reasoning_effort,
                    "instruction_chars": chars,
                    **({"file_versions": versions} if versions else {}),
                    "dispatch_id": dispatch_id,
                    "requirement_version": pin.version if pin else None,
                    "request_fingerprint": pin.request_fingerprint if pin else None,
                },
            )
        else:
            try:
                source = _request_source(store, child)
                if source is not None:
                    task_key = _task_key(child)
                    if native_response_id is not None and dispatch_id is None:
                        request = _native_request_id(
                            child.id, native_response_id, store, exact=True
                        )
                        if request is not None:
                            alias = store.get_item(child.id, _native_dispatch_alias_id(request))
                            if (
                                alias is not None
                                and isinstance(alias.data, ResourceEventData)
                                and alias.data.event_type == "session.subagent.dispatch-echo"
                            ):
                                dispatch_id = alias.data.resource_id
                    latest = _user_request(store, source.id, order="desc")
                    current_version = _requirement_version(latest) if latest is not None else None
            except Exception:
                _logger.warning("Could not verify requirement for %s", child.id, exc_info=True)
            usage = child.session_usage or {}
            kind, content = (
                "dispatch_result",
                {
                    "child": child.id,
                    "status": status,
                    "dispatch_id": dispatch_id if task_key is not None else None,
                    "response_id": response_id if task_key is not None else None,
                    "duration_s": max(0, now_epoch() - child.created_at),
                    "input_tokens": usage.get("input_tokens"),
                    "output_tokens": usage.get("output_tokens"),
                    "total_tokens": usage.get("total_tokens"),
                    "cost_usd": usage.get("total_cost_usd"),
                },
            )
        if (controlled_only and task_key is None) or (
            child.parent_conversation_id is None and pin is None and task_key is None
        ):
            return
        journal.append(
            parent_id,
            kind,
            content,
            idempotency_key=key,
            dispatch_task_key=task_key,
            current_requirement_version=current_version,
        )
    except Exception:  # a journal failure must not block delegation or delivery
        _logger.warning("Could not journal %s of %s", phase, child.id, exc_info=True)


async def record_subagent_activity(
    child_id: str,
    phase: Literal["delegated", "returned"],
    store: ConversationStore,
    *,
    parent_id: str | None = None,
    turn_id: str | None = None,
    status: str | None = None,
    from_runner: bool = False,
    dispatch_id: str | None = None,
    journal_only: bool = False,
) -> None:
    """Persist and publish a child lifecycle edge once, including across retries."""
    try:
        child = await asyncio.to_thread(store.get_conversation, child_id)
        if (
            child is None
            or is_side_chat_child(child.labels)
            or (
                child.parent_conversation_id is None
                and (
                    phase != "returned"
                    or not delegation_source_id(child)
                    or not harness_controls_apply(child.labels)
                )
            )
        ):
            # A side chat lives in its own rail tab; it is not delegated work.
            return
        source_id = delegation_source_id(child)
        if source_id is None or (parent_id is not None and source_id != parent_id):
            return
        parent_id = source_id
        native_completion = False
        if phase == "returned" and status == "completed":
            from omnigent.server.routes._sessions.orchestration import _native_pane_harness

            # Native runner completion acknowledges prompt delivery; the
            # forwarder confirms when the child actually finishes.
            harness = await asyncio.to_thread(_native_pane_harness, child)
            native_completion = is_native_harness(harness)
            if native_completion and from_runner:
                return
        if (
            phase == "delegated"
            and child.labels.get("omnigent.wrapper") == "codex-native-ui-subagent"
            and not child.labels.get("omnigent.codex_native.agent_nickname")
            and not child.labels.get("omnigent.codex_native.agent_role")
        ):
            # Codex registers the child before thread/resume supplies its name.
            return
        if phase == "returned" and turn_id is None:
            latest = await asyncio.to_thread(store.list_items, child.id, limit=20, order="desc")
            turn_id = next(
                (
                    row.response_id
                    for row in latest.data
                    if (
                        isinstance(row.data, MessageData)
                        and (row.data.role == "assistant" or status == "failed")
                        and not row.data.is_meta
                    )
                    or row.type in {"function_call", "function_call_output"}
                ),
                None,
            )
            if turn_id is None:
                if status != "failed":
                    return
                # A runner can die before producing any transcript for its first turn.
                turn_id = child.id
        request_id = None
        response_id = turn_id
        if native_completion and turn_id is not None:
            # Native notifications can finish new responses for the same request.
            request_id = await asyncio.to_thread(_native_request_id, child.id, turn_id, store)
            if request_id is not None:
                turn_id = request_id
        key = f"{child.id}:{phase}:{turn_id or ''}"
        stable_id = hashlib.sha256(key.encode()).hexdigest()[:32]
        if journal_only or child.parent_conversation_id is None:
            await asyncio.to_thread(
                _write_dispatch_journal,
                store,
                child,
                phase,
                status,
                f"subagent:{stable_id}",
                dispatch_id=dispatch_id,
                response_id=response_id,
                native_response_id=response_id if not from_runner else None,
                controlled_only=True,
            )
            return
        item = NewConversationItem(
            type="resource_event",
            stable_id=stable_id,
            response_id="subagent_" + stable_id,
            data=ResourceEventData(
                event_type=f"session.subagent.{phase}",
                resource_id=child.id,
                resource_type="session",
                resource={"title": _title(child), **({"status": status} if status else {})},
            ),
        )
        persisted = (await asyncio.to_thread(store.append, parent_id, [item]))[0]
        if not persisted.deduplicated:
            event = OutputItemDoneEvent(
                type="response.output_item.done", item=persisted.to_api_dict()
            )
            session_stream.publish(parent_id, event.model_dump())
        # Retried every call: the idempotency key dedups, and a retry after a
        # failed journal write (item already persisted) must still land it.
        await asyncio.to_thread(
            _write_dispatch_journal,
            store,
            child,
            phase,
            status,
            f"subagent:{stable_id}",
            dispatch_id=dispatch_id,
            response_id=response_id,
            native_response_id=response_id if not from_runner else None,
        )
        if phase == "delegated" and any(
            child.labels.get(label)
            for label in (
                "omnigent.claude_native.subagent_id",
                "omnigent.claude_native.tool_use_id",
            )
        ):
            # A quick result may reach the parent before child discovery runs.
            completion_status = await _recorded_completion_status(parent_id, child, store)
            if completion_status:
                await record_subagent_activity(
                    child.id,
                    "returned",
                    store,
                    parent_id=parent_id,
                    turn_id=child.labels.get("omnigent.claude_native.tool_use_id") or child.id,
                    status=completion_status,
                )
    except Exception:  # display metadata must not interrupt child delivery
        _logger.warning("Could not record subagent activity for %s", child_id, exc_info=True)


async def record_claude_subagent_return(
    parent_id: str,
    item: NewConversationItem | ConversationItem,
    store: ConversationStore,
) -> None:
    """Match an actual Claude result to its child; launch handles are not results."""
    try:
        await _record_claude_subagent_return(parent_id, item, store)
    except Exception:  # optional correlation must not interrupt transcript delivery
        _logger.warning("Could not match Claude subagent result in %s", parent_id, exc_info=True)


def _task_notification_bodies(text: str) -> Iterator[str]:
    """Scan non-overlapping envelopes without retrying every unclosed opening tag."""
    position = 0
    while (start := text.find(_TASK_NOTIFICATION_OPEN, position)) >= 0:
        start += len(_TASK_NOTIFICATION_OPEN)
        end = text.find(_TASK_NOTIFICATION_CLOSE, start)
        if end < 0:
            return
        yield text[start:end]
        position = end + len(_TASK_NOTIFICATION_CLOSE)


def _claude_completion_ids(
    item: NewConversationItem | ConversationItem,
) -> tuple[dict[str, str], dict[str, str]]:
    task_ids: dict[str, str] = {}
    call_ids: dict[str, str] = {}
    if isinstance(item.data, FunctionCallOutputData) or (
        isinstance(item.data, MessageData) and item.data.is_meta
    ):
        if item.data.subagent_return_id:
            task_ids[item.data.subagent_return_id] = "completed"
    if isinstance(item.data, MessageData) and item.data.is_meta:
        for block in item.data.content:
            text = block.get("text")
            if not isinstance(text, str):
                continue
            for body in _task_notification_bodies(text):
                status_match = _TERMINAL_TASK_STATUS_RE.search(body)
                if status_match is None:
                    continue
                status = status_match.group(1)
                if status == "killed":
                    status = "cancelled"
                for key, value in _TASK_ID_RE.findall(body):
                    (task_ids if key == "task-id" else call_ids)[value] = status
    return task_ids, call_ids


def claude_subagent_completion_markers(
    item: NewConversationItem | ConversationItem,
) -> list[NewConversationItem]:
    """Build stable markers to commit in the same transaction as the result."""
    task_ids, call_ids = _claude_completion_ids(item)
    return [
        _completion_marker(kind, native_id, status)
        for kind, completions in (("task", task_ids), ("call", call_ids))
        for native_id, status in completions.items()
    ]


async def _record_claude_subagent_return(
    parent_id: str,
    item: NewConversationItem | ConversationItem,
    store: ConversationStore,
) -> None:
    task_ids, call_ids = _claude_completion_ids(item)
    if not task_ids and not call_ids:
        return
    after: str | None = None
    while True:
        page = await asyncio.to_thread(
            store.find_sub_agent_children_by_label_page,
            parent_id,
            {
                "omnigent.claude_native.subagent_id": list(task_ids),
                "omnigent.claude_native.tool_use_id": list(call_ids),
            },
            after=after,
        )
        for child in page.data:
            status = task_ids.get(
                child.labels.get("omnigent.claude_native.subagent_id", "")
            ) or call_ids.get(child.labels.get("omnigent.claude_native.tool_use_id", ""))
            if status:
                await record_subagent_activity(
                    child.id,
                    "returned",
                    store,
                    parent_id=parent_id,
                    turn_id=child.labels.get("omnigent.claude_native.tool_use_id") or child.id,
                    status=status,
                )
        if not page.has_more or page.last_id is None:
            return
        after = page.last_id
