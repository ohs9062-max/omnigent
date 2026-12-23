"""Serialize explicitly keyed child work across a managed session tree."""

from __future__ import annotations

import hashlib
import re

from omnigent.db.utils import now_epoch
from omnigent.entities import Conversation
from omnigent.errors import ErrorCode, OmnigentError
from omnigent.policies.builtins.harness_controls import harness_controls_apply
from omnigent.stores import ConversationStore

CLAIM_PREFIX = "omnigent.task_claim."
DISPATCH = "omnigent.subagent.dispatch_id"
DELIVERED = "omnigent.subagent.delivered_id"
_TAG = re.compile(r"^(?:[^:]+:)?\[(work|verify)=([\w./-]{1,96})\](?:\s|$)")
# A missing delivery receipt must not permanently reserve a failed launch.
_IDLE_EXPIRY = 300


def _label(child: Conversation) -> str | None:
    tag = _TAG.match(child.title or "")
    if child.parent_conversation_id is None or not tag:
        return None
    role, key = tag.groups()
    return CLAIM_PREFIX + role + "." + hashlib.sha256(key.encode()).hexdigest()


def has_task_claim(child: Conversation) -> bool:
    """Only named dispatches carrying a work identity opt into tree-wide exclusion."""
    return bool(
        child.labels.get(DISPATCH)
        and child.labels.get(DISPATCH) != child.labels.get(DELIVERED)
        and _label(child)
    )


def claim_task(store: ConversationStore, child: Conversation) -> None:
    """Claim before forwarding; existing owners can continue their own work."""
    key = _label(child)
    dispatch = child.labels.get(DISPATCH)
    if (
        not key
        or not dispatch
        or dispatch == child.labels.get(DELIVERED)
        or not harness_controls_apply(child.labels)
    ):
        return
    root = child.root_conversation_id
    if not re.fullmatch(r"[\w-]{1,96}", dispatch):
        raise OmnigentError("Invalid task dispatch ID", code=ErrorCode.INVALID_INPUT)
    current = store.get_labels(root, (key,)).get(key)
    now = now_epoch()
    if current:
        owner, _, since = current.split(":", 2)
        if owner != child.id:
            other = store.get_conversation(owner)
            if other and (other.live_status != "idle" or now - int(since) < _IDLE_EXPIRY):
                raise OmnigentError(
                    f"Task already claimed by session {owner}", code=ErrorCode.CONFLICT
                )
    if not store.replace_label_if(
        root,
        key,
        expected=current,
        value=f"{child.id}:{dispatch}:{now}",
        guard=(child.id, {DISPATCH: dispatch, DELIVERED: child.labels.get(DELIVERED)}),
    ):
        raise OmnigentError("Concurrent task claim changed", code=ErrorCode.CONFLICT)


def release_delivered_task(store: ConversationStore, child: Conversation, receipt: str) -> None:
    """Remove only the claim matching this child and this delivery receipt."""
    key = _label(child)
    if not key or not harness_controls_apply(child.labels):
        return
    root = child.root_conversation_id
    current = store.get_labels(root, (key,)).get(key)
    if current and current.split(":")[:2] == [child.id, receipt]:
        store.replace_label_if(root, key, expected=current, value=None)


def record_task_receipt(store: ConversationStore, child: Conversation, receipt: str) -> None:
    """Ignore delayed delivery notifications without overwriting a newer receipt."""
    labels = child.labels
    for _ in range(2):
        if labels.get(DISPATCH) != receipt:
            return
        prior = labels.get(DELIVERED)
        if prior == receipt or store.replace_label_if(
            child.id,
            DELIVERED,
            expected=prior,
            value=receipt,
            guard=(child.id, {DISPATCH: receipt}),
        ):
            release_delivered_task(store, child, receipt)
            return
        labels = store.get_labels(child.id, (DISPATCH, DELIVERED))
    raise OmnigentError("Concurrent delivery changed", code=ErrorCode.CONFLICT)
