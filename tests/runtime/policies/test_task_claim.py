"""Tree-wide task exclusion at the native and non-native delegation boundary."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from omnigent.entities import Conversation
from omnigent.errors import OmnigentError
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.server.routes._sessions.helpers import _reject_server_reserved_label_seed
from omnigent.server.schemas import SessionEventInput
from omnigent.server.subagent_activity import prepare_child_request
from omnigent.server.task_claim import CLAIM_PREFIX, DISPATCH, release_delivered_task
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore

_INPUT = SessionEventInput(
    type="message", data={"content": [{"type": "input_text", "text": "start"}]}
)


def _child(store: SqlAlchemyConversationStore, parent: Conversation, title: str) -> Conversation:
    return store.create_conversation(
        kind="sub_agent",
        parent_conversation_id=parent.id,
        title=title,
        labels={DISPATCH: "subagent_one"},
    )


def test_cross_branch_claim(
    conversation_store: SqlAlchemyConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = conversation_store
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    root = store.create_conversation()
    a = _child(store, root, "A:[work=build] compile")
    b = _child(store, _child(store, root, "B:tools"), "C:[work=build] package")
    prepare_child_request(store, a, _INPUT)
    with pytest.raises(OmnigentError, match="already claimed"):
        prepare_child_request(store, b, _INPUT)
    prepare_child_request(store, _child(store, root, "C:[verify=build] independent"), _INPUT)
    prepare_child_request(
        store, _child(store, store.create_conversation(), "D:[work=build] other"), _INPUT
    )
    store.set_labels(a.id, {DISPATCH: "subagent_two"})
    a = store.get_conversation(a.id)
    assert a
    prepare_child_request(store, a, _INPUT)
    release_delivered_task(store, a, "subagent_one")
    with pytest.raises(OmnigentError, match="already claimed"):
        prepare_child_request(store, b, _INPUT)
    release_delivered_task(store, a, "subagent_two")
    prepare_child_request(store, b, _INPUT)
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    prepare_child_request(store, a, _INPUT)


def test_race_and_stale_recovery(
    conversation_store: SqlAlchemyConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = conversation_store
    root = store.create_conversation()
    children = [_child(store, root, f"{n}:[work=x] task") for n in range(2)]
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setattr("omnigent.server.task_claim.now_epoch", lambda: 100)
    ready = Barrier(2)

    def send(child: Conversation) -> bool:
        ready.wait(timeout=10)
        try:
            prepare_child_request(store, child, _INPUT)
        except OmnigentError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(send, children))
    assert sorted(result) == [False, True]
    owner, other = children[result.index(True)], children[result.index(False)]
    monkeypatch.setattr("omnigent.server.task_claim.now_epoch", lambda: 500)
    store.set_session_live_status(owner.id, "running")
    with pytest.raises(OmnigentError, match="already claimed"):
        prepare_child_request(store, other, _INPUT)
    store.set_session_live_status(owner.id, "idle")
    prepare_child_request(store, other, _INPUT)
    release_delivered_task(store, owner, "subagent_one")
    with pytest.raises(OmnigentError, match="already claimed"):
        prepare_child_request(store, owner, _INPUT)


def test_claim_labels_are_reserved() -> None:
    labels = {CLAIM_PREFIX + "x": "forged"}
    with pytest.raises(OmnigentError, match="server-owned"):
        _reject_server_reserved_label_seed(labels)
    _reject_server_reserved_label_seed(labels, at_creation=True)
    assert not labels


def test_untagged_requests_keep_best_effort_source(
    conversation_store: SqlAlchemyConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = conversation_store
    root = store.create_conversation()
    legacy = _child(store, root, "A:normal")
    explicit = _child(store, root, "B:[work=build] test")

    def unavailable(*args: object) -> None:
        raise RuntimeError("source unavailable")

    monkeypatch.setattr("omnigent.server.subagent_activity._request_source", unavailable)
    assert prepare_child_request(store, legacy, _INPUT) == (_INPUT, None)
    with pytest.raises(RuntimeError, match="source unavailable"):
        prepare_child_request(store, explicit, _INPUT)


def test_delivered_dispatch_cannot_reclaim(
    conversation_store: SqlAlchemyConversationStore,
) -> None:
    from omnigent.server.task_claim import DELIVERED

    store = conversation_store
    root = store.create_conversation()
    child = _child(store, root, "A:[work=build] first")
    store.set_labels(child.id, {DELIVERED: "subagent_one"})
    old = store.get_conversation(child.id)
    assert old
    prepare_child_request(store, old, _INPUT)
    prepare_child_request(store, _child(store, root, "B:[work=build] next"), _INPUT)


def test_delayed_owner_cannot_replace_live_or_finished_generation(
    conversation_store: SqlAlchemyConversationStore,
) -> None:
    from omnigent.server.task_claim import DELIVERED, claim_task, record_task_receipt

    store = conversation_store
    root = store.create_conversation()
    first = _child(store, root, "A:[work=build] task")
    competitor = _child(store, root, "B:[work=build] duplicate")
    claim_task(store, first)
    store.set_labels(first.id, {DISPATCH: "second"})
    second = store.get_conversation(first.id)
    assert second
    claim_task(store, second)
    with pytest.raises(OmnigentError, match="Concurrent task claim"):
        claim_task(store, first)
    record_task_receipt(store, first, "subagent_one")
    assert not store.get_labels(first.id, (DELIVERED,))
    with pytest.raises(OmnigentError, match="already claimed"):
        claim_task(store, competitor)
    record_task_receipt(store, second, "second")
    for stale in (first, second):
        with pytest.raises(OmnigentError, match="Concurrent task claim"):
            claim_task(store, stale)
    claim_task(store, competitor)
