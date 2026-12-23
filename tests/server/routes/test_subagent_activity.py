"""Lifecycle notices remain named, ordered, and idempotent across native delivery races."""

from typing import Any
from unittest.mock import Mock

import pytest
from sqlalchemy import event

from omnigent.entities import MessageData, NewConversationItem
from omnigent.server.routes._sessions.orchestration import (
    _persist_external_conversation_item,
    _persist_external_conversation_items,
)
from omnigent.server.schemas import SessionEventInput
from omnigent.server.subagent_activity import (
    claude_subagent_completion_markers,
    record_subagent_activity,
)
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore


@pytest.mark.parametrize("explicit_turn", [False, True])
@pytest.mark.asyncio
async def test_lifecycle_publishes_once_per_child_turn(
    db_uri: str, monkeypatch: pytest.MonkeyPatch, explicit_turn: bool
) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(parent_conversation_id=parent.id, title="researcher:Audit")
    publish = Mock()
    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", publish)
    await record_subagent_activity(child.id, "delegated", store, parent_id="wrong-parent")
    await record_subagent_activity(child.id, "returned", store)
    assert store.list_items(parent.id).data == []
    for _ in range(2):
        await record_subagent_activity(child.id, "delegated", store)
    for turn_id in ("first", "second"):
        store.append(
            child.id,
            [
                NewConversationItem(
                    type="message",
                    response_id=turn_id,
                    data=MessageData(
                        role="assistant",
                        agent="Claude",
                        content=[{"type": "output_text", "text": "Done"}],
                    ),
                )
            ],
        )
        for _ in range(2):
            await record_subagent_activity(
                child.id, "returned", store, turn_id=turn_id if explicit_turn else None
            )
    items = store.list_items(parent.id).data
    assert [item.data.event_type for item in items] == [
        "session.subagent.delegated",
        "session.subagent.returned",
        "session.subagent.returned",
    ]
    assert publish.call_count == 3
    for call, item in zip(publish.call_args_list, items, strict=True):
        assert call.args[0] == parent.id
        assert call.args[1]["type"] == "response.output_item.done"
        assert call.args[1]["item"]["id"] == item.id
        assert item.data.resource_id == child.id
        assert item.data.resource == {"title": "Audit"}


@pytest.mark.asyncio
async def test_side_chat_child_records_no_lifecycle_notices(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(
        parent_conversation_id=parent.id,
        labels={"omnigent.codex_native.agent_nickname": "Side chat"},
    )
    publish = Mock()
    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", publish)
    await record_subagent_activity(child.id, "delegated", store)
    await record_subagent_activity(child.id, "returned", store, turn_id="t1")
    assert store.list_items(parent.id).data == []
    publish.assert_not_called()


def _message(text: str) -> dict[str, Any]:
    return {"role": "user", "is_meta": True, "content": [{"type": "input_text", "text": text}]}


@pytest.mark.parametrize(
    "text,expected",
    [
        ("", []),
        ("<task-notification>" * 10, []),
        (
            "prefix</task-notification><task-notification>\n"
            "<task-id> agent-1 </task-id>\n<status>completed</status>\n"
            "</task-notification>suffix",
            [("agent-1", {"kind": "task", "status": "completed"})],
        ),
        (
            "<task-notification><task-id>agent-1</task-id><status>completed</status>"
            "</task-notification><task-notification>"
            "<tool-use-id>tool-1</tool-use-id><status>killed</status>"
            "</task-notification><task-notification>unfinished",
            [
                ("agent-1", {"kind": "task", "status": "completed"}),
                ("tool-1", {"kind": "call", "status": "cancelled"}),
            ],
        ),
        (
            "<task-notification><task-id>agent-1</task-id><status>failed</status>"
            "<task-notification><tool-use-id>tool-1</tool-use-id>"
            "</task-notification><task-id>outside</task-id></task-notification>",
            [
                ("agent-1", {"kind": "task", "status": "failed"}),
                ("tool-1", {"kind": "call", "status": "failed"}),
            ],
        ),
        (
            "<task-notification></task-notification><task-notification>"
            "<task-id>agent-1</task-id><status>running</status></task-notification>",
            [],
        ),
        (
            "<task-notification><task-id>agent-1</task-id><status>completed</status>"
            "</task-notification><task-notification>"
            "<task-id>agent-1</task-id><status>failed</status></task-notification>",
            [("agent-1", {"kind": "task", "status": "failed"})],
        ),
        (
            "<task-notification extra><task-id>agent-1</task-id>"
            "<status>completed</status></task-notification>",
            [],
        ),
    ],
    ids=["empty", "unclosed", "multiline", "adjacent", "nested", "nonterminal", "repeat", "exact"],
)
def test_claude_completion_notification_envelopes(
    text: str, expected: list[tuple[str, dict[str, str]]]
) -> None:
    item = NewConversationItem(
        type="message", response_id="turn", data=MessageData(**_message(text))
    )
    markers = claude_subagent_completion_markers(item)
    assert [(marker.data.resource_id, marker.data.resource) for marker in markers] == expected


@pytest.mark.parametrize("opening_count", [100, 4000])
def test_unclosed_task_notifications_use_one_delimiter_search(
    opening_count: int,
) -> None:
    searches: list[tuple[str, int]] = []

    class CountedText(str):
        def find(self, sub: str, start: int = 0, end: int | None = None) -> int:
            searches.append((sub, start))
            return super().find(sub, start, len(self) if end is None else end)

    text = CountedText("<task-notification>" * opening_count)
    item = NewConversationItem(
        type="message", response_id="turn", data=MessageData(**_message(text))
    )
    assert claude_subagent_completion_markers(item) == []
    assert searches == [
        ("<task-notification>", 0),
        ("</task-notification>", len("<task-notification>")),
    ]


@pytest.mark.parametrize(
    "late,batched", [(False, False), (False, True), (True, False), (True, True)]
)
@pytest.mark.parametrize(
    "data,return_id,expected",
    [
        ({"call_id": "tool-1", "output": "Done"}, "agent-1", "completed"),
        (_message('<agent-message from="reviewer">Done</agent-message>'), "agent-1", "completed"),
        (
            _message(
                "<task-notification><task-id>agent-1</task-id><status>completed</status>"
                "</task-notification>"
            ),
            None,
            "completed",
        ),
        (
            _message(
                "<task-notification><tool-use-id>tool-1</tool-use-id><status>failed</status>"
                "</task-notification>"
            ),
            None,
            "failed",
        ),
        (
            {"call_id": "tool-1", "output": "Async agent launched successfully. agentId: agent-1"},
            None,
            None,
        ),
        ({"call_id": "tool-1", "output": '{"status":"failed","agentId":"agent-1"}'}, None, None),
        (_message('<teammate-message teammate_id="reviewer">Hi</teammate-message>'), None, None),
    ],
    ids=["tool", "handback", "notification", "failure", "launch", "unconfirmed", "chatter"],
)
@pytest.mark.asyncio
async def test_claude_completion_survives_retries_and_late_child_discovery(
    db_uri: str,
    data: dict[str, Any],
    return_id: str | None,
    expected: str | None,
    late: bool,
    batched: bool,
) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()

    async def register_child() -> str:
        child = store.create_conversation(
            parent_conversation_id=parent.id, title="Explore:agent-1"
        )
        store.set_labels(
            child.id,
            {
                "omnigent.claude_native.subagent_id": "agent-1",
                "omnigent.claude_native.tool_use_id": "tool-1",
                "omnigent.claude_native.description": "Inspect authentication",
            },
        )
        await record_subagent_activity(child.id, "delegated", store)
        return child.id

    child_id = None if late else await register_child()
    item_type = "function_call_output" if "call_id" in data else "message"
    body = SessionEventInput(
        type="external_conversation_item",
        data={
            "source_id": "result",
            "response_id": "parent-turn",
            "item_type": item_type,
            "item_data": data,
            "subagent_return_id": return_id,
        },
    )

    async def deliver() -> None:
        if batched:
            await _persist_external_conversation_items(parent.id, [body], store)
        else:
            await _persist_external_conversation_item(parent.id, parent, body, store)

    if late and expected:

        def fail_marker_write(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith("INSERT") and "session.subagent.completion-observed" in str(
                parameters
            ):
                raise RuntimeError("marker write failed")

        event.listen(store._conv_engine, "after_cursor_execute", fail_marker_write)
        try:
            with pytest.raises(RuntimeError, match="marker write failed"):
                await deliver()
        finally:
            event.remove(store._conv_engine, "after_cursor_execute", fail_marker_write)
        assert store.list_items(parent.id).data == []
    for _ in range(2):
        await deliver()
    [persisted] = store.list_items(parent.id, type=item_type).data
    assert persisted.data.subagent_return_id == return_id
    if late:
        # Reconciliation must work even when completion is outside the latest history page.
        store.append(
            parent.id,
            [
                NewConversationItem(
                    type="message",
                    response_id=f"update-{i}",
                    data=MessageData(
                        role="assistant",
                        agent="Claude",
                        content=[{"type": "output_text", "text": "Update"}],
                    ),
                )
                for i in range(101)
            ],
        )
        child_id = await register_child()
    assert child_id is not None
    await record_subagent_activity(child_id, "delegated", store)
    activity = [
        row
        for row in store.list_items(parent.id, type="resource_event").data
        if row.data.event_type != "session.subagent.completion-observed"
    ]
    assert [row.data.event_type for row in activity] == ["session.subagent.delegated"] + (
        ["session.subagent.returned"] if expected else []
    )
    assert all(row.data.resource_id == child_id for row in activity)
    assert activity[-1].data.resource == {
        "title": "Inspect authentication",
        **({"status": expected} if expected else {}),
    }


def _journal(store: SqlAlchemyConversationStore, session_id: str) -> list[Any]:
    from omnigent.server.session_journal import open_store

    journal = open_store(store)
    assert journal is not None
    return list(journal.list_entries(session_id, order="asc").entries)


@pytest.mark.asyncio
async def test_delegation_and_return_are_journaled_in_the_parent(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(
        parent_conversation_id=parent.id, title="researcher:Audit", reasoning_effort="high"
    )
    store.append(
        child.id,
        [
            NewConversationItem(
                type="message",
                response_id="r0",
                data=MessageData(role="user", content=[{"type": "input_text", "text": "x" * 120}]),
            ),
            NewConversationItem(
                type="message",
                response_id="r1",
                data=MessageData(
                    role="assistant", agent="a", content=[{"type": "output_text", "text": "ok"}]
                ),
            ),
        ],
    )
    store.set_session_usage(
        child.id,
        {"input_tokens": 5, "output_tokens": 7, "total_tokens": 12, "total_cost_usd": 0.5},
    )
    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", Mock())
    for _ in range(2):  # a retry adds no second entry
        await record_subagent_activity(child.id, "delegated", store)
        await record_subagent_activity(child.id, "returned", store, status="completed")
    entries = _journal(store, parent.id)
    assert [e.kind for e in entries] == ["dispatch", "dispatch_result"]
    assert entries[0].content["child"] == child.id
    assert entries[0].content["reasoning_effort"] == "high"
    assert entries[0].content["instruction_chars"] == 120
    assert entries[1].content["status"] == "completed"
    assert entries[1].content["duration_s"] >= 0
    assert entries[1].content["total_tokens"] == 12
    assert entries[1].content["cost_usd"] == 0.5


@pytest.mark.asyncio
async def test_journal_write_failure_does_not_block_delegation(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(parent_conversation_id=parent.id, title="r:Audit")
    publish = Mock()
    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", publish)

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("journal down")

    monkeypatch.setattr("omnigent.stores.session_journal_store.SessionJournalStore.append", boom)
    await record_subagent_activity(child.id, "delegated", store)
    assert publish.call_count == 1
    assert [i.data.event_type for i in store.list_items(parent.id).data] == [
        "session.subagent.delegated"
    ]


@pytest.mark.asyncio
async def test_native_child_return_is_journaled_once_after_runner_skip(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(parent_conversation_id=parent.id, title="r:Audit")
    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", Mock())
    monkeypatch.setattr(
        "omnigent.server.routes._sessions.orchestration._native_pane_harness",
        lambda _c: "claude-native",
    )
    store.append(
        child.id,
        [
            NewConversationItem(
                type="message",
                response_id="r1",
                data=MessageData(
                    role="assistant", agent="a", content=[{"type": "output_text", "text": "ok"}]
                ),
            )
        ],
    )
    # The runner's prompt-delivery ack is skipped; the forwarder's signal lands it.
    await record_subagent_activity(
        child.id, "returned", store, status="completed", from_runner=True
    )
    assert [e.kind for e in _journal(store, parent.id)] == []
    for _ in range(2):
        await record_subagent_activity(child.id, "returned", store, status="completed")
    assert [e.kind for e in _journal(store, parent.id)] == ["dispatch_result"]


@pytest.mark.asyncio
async def test_journal_entry_lands_on_retry_after_failed_write(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from omnigent.stores.session_journal_store import SessionJournalStore

    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(parent_conversation_id=parent.id, title="r:Audit")
    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", Mock())
    real_append = SessionJournalStore.append

    def boom(*_a: Any, **_k: Any) -> None:
        raise RuntimeError("journal down")

    monkeypatch.setattr(SessionJournalStore, "append", boom)
    await record_subagent_activity(child.id, "delegated", store)
    assert _journal(store, parent.id) == []
    monkeypatch.setattr(SessionJournalStore, "append", real_append)
    await record_subagent_activity(child.id, "delegated", store)
    await record_subagent_activity(child.id, "delegated", store)
    assert [e.kind for e in _journal(store, parent.id)] == ["dispatch"]


def _request(store: SqlAlchemyConversationStore, session_id: str, text: str) -> str:
    return store.append(
        session_id,
        [
            NewConversationItem(
                type="message",
                response_id="user-input",
                data=MessageData(role="user", content=[{"type": "input_text", "text": text}]),
            )
        ],
    )[0].id


@pytest.mark.asyncio
@pytest.mark.parametrize("replacement", [False, True])
async def test_dispatch_results_pin_requests_and_preserve_latest_generation(
    db_uri: str, monkeypatch: pytest.MonkeyPatch, replacement: bool
) -> None:
    import hashlib

    import httpx

    from omnigent.server.routes._sessions.orchestration import _forward_event_to_runner
    from omnigent.server.session_journal import open_store
    from omnigent.server.subagent_activity import _task_key, record_child_attempt
    from omnigent.util.session_lifecycle import closed_title

    monkeypatch.setenv("OMNIGENT_FEATURES", "harness_controls")
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    older = store.create_conversation(parent_conversation_id=parent.id, title="researcher:Audit")
    first_id = _request(store, parent.id, "initial request")
    initial_latest_id = _request(store, parent.id, "A" * 4500)
    sent: list[dict[str, Any]] = []

    async def accept(request: httpx.Request) -> httpx.Response:
        import json

        sent.append(json.loads(request.content))
        return httpx.Response(202)

    event = SessionEventInput(
        type="message", data={"role": "user", "content": [{"type": "input_text", "text": "Audit"}]}
    )
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(accept), base_url="http://runner"
    ) as runner:
        stale_id = await _forward_event_to_runner(older.id, older, event, store, runner)
        stale_block = sent[-1]["content"][-1]["text"]
        assert first_id in stale_block and initial_latest_id in stale_block
        assert f"sha256 {hashlib.sha256(b'A' * 4500).hexdigest()[:12]}" in stale_block
        assert "[truncated 500 chars" in stale_block
        _request(store, parent.id, "revised request")
        await record_subagent_activity(
            older.id, "returned", store, turn_id="stale", status="completed", dispatch_id=stale_id
        )
        old_id = await _forward_event_to_runner(older.id, older, event, store, runner)
        old_block = sent[-1]["content"][-1]["text"]
        current = older
        if replacement:
            store.update_conversation(
                older.id, title=closed_title(older.title or "", older.id, 240)
            )
            current = store.create_conversation(
                parent_conversation_id=parent.id, title=older.title
            )
        new_id = await _forward_event_to_runner(current.id, current, event, store, runner)
        assert "revised request" in sent[-1]["content"][-1]["text"]
    journal = open_store(store)
    assert journal is not None
    assert journal.current_dispatch_result(parent.id, _task_key(current)) is None

    # Restarting a response for the same persisted input advances the execution attempt.
    record_child_attempt(store, current.id, new_id, "interrupted")
    record_child_attempt(store, current.id, new_id, "new")
    await record_subagent_activity(
        current.id, "returned", store, turn_id="new", status="completed", dispatch_id=new_id
    )
    await record_subagent_activity(
        current.id, "returned", store, turn_id="interrupted", status="failed", dispatch_id=new_id
    )
    await record_subagent_activity(
        older.id, "returned", store, turn_id="old", status="failed", dispatch_id=old_id
    )
    await record_subagent_activity(
        current.id, "returned", store, turn_id="new", status="completed", dispatch_id=new_id
    )

    dispatches = journal.list_entries(parent.id, kind="dispatch").entries
    by_input = {row.content["dispatch_id"]: row.content for row in dispatches}
    [stale, completed, restarted, superseded] = journal.list_entries(
        parent.id, kind="dispatch_result"
    ).entries
    assert stale.content["disposition"] == "stale"
    assert stale.content["requirement_version"] == hashlib.sha256(stale_block.encode()).hexdigest()
    assert completed.content["requirement_version"] == by_input[new_id]["requirement_version"]
    assert (
        superseded.content["requirement_version"] == hashlib.sha256(old_block.encode()).hexdigest()
    )
    assert superseded.content["dispatch_id"] == old_id
    assert restarted.content["disposition"] == superseded.content["disposition"] == "superseded"
    assert journal.current_dispatch_result(parent.id, _task_key(current)) == completed


@pytest.mark.asyncio
@pytest.mark.parametrize("controls", ["", "harness_controls"])
async def test_dispatched_child_preserves_flag_off_and_root_opt_out(
    db_uri: str, monkeypatch: pytest.MonkeyPatch, controls: str
) -> None:
    import httpx

    from omnigent.server.routes._sessions.orchestration import _forward_event_to_runner

    monkeypatch.setenv("OMNIGENT_FEATURES", controls)
    store = SqlAlchemyConversationStore(db_uri)
    root = store.create_conversation(labels={"omnigent.harness_controls": "off"})
    parent = store.create_conversation(parent_conversation_id=root.id)
    child = store.create_conversation(parent_conversation_id=parent.id)
    _request(store, parent.id, "source")
    body = SessionEventInput(
        type="message", data={"role": "user", "content": [{"type": "input_text", "text": "Audit"}]}
    )
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _req: httpx.Response(202)), base_url="http://runner"
    ) as runner:
        dispatch_id = await _forward_event_to_runner(child.id, child, body, store, runner)
    saved = store.get_item(child.id, dispatch_id)
    assert saved is not None and isinstance(saved.data, MessageData)
    assert saved.data.content == body.data["content"]
    await record_subagent_activity(child.id, "delegated", store)
    await record_subagent_activity(
        child.id, "returned", store, turn_id="done", status="completed", dispatch_id=dispatch_id
    )
    assert [entry.kind for entry in _journal(store, parent.id)] == ["dispatch", "dispatch_result"]
    assert all("dispatch_id" not in row.content for row in _journal(store, parent.id))


@pytest.mark.asyncio
async def test_native_child_return_binds_the_echo_to_its_pending_dispatch(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import httpx

    from omnigent.runtime import pending_inputs
    from omnigent.server.routes._sessions.orchestration import (
        _dispatch_session_event_to_runner_impl,
    )

    monkeypatch.setenv("OMNIGENT_FEATURES", "harness_controls")
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(
        parent_conversation_id=parent.id,
        title="researcher:Audit",
        harness_override="claude-native",
    )
    request_id = _request(store, parent.id, "Inspect the original source.")
    body = SessionEventInput(
        type="message", data={"role": "user", "content": [{"type": "input_text", "text": "Audit"}]}
    )
    sent: list[dict[str, Any]] = []

    def accept(request: httpx.Request) -> httpx.Response:
        import json

        sent.append(json.loads(request.content))
        return httpx.Response(202)

    pending_inputs.reset_for_tests()
    try:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(accept), base_url="http://runner"
        ) as runner:
            result = await _dispatch_session_event_to_runner_impl(
                child.id,
                child,
                body,
                store,
                runner,
                agent_name=None,
                file_store=None,
                artifact_store=None,
                native_terminal_ready=True,
            )
        assert result.pending_id
        prompt = sent[-1]["content"]
        assert request_id in prompt[-1]["text"]
        await _persist_external_conversation_item(
            child.id,
            child,
            SessionEventInput(
                type="external_conversation_item",
                data={
                    "item_type": "message",
                    "item_data": {"role": "user", "content": prompt},
                    "response_id": "native-turn",
                    "source_id": "native-user-record",
                },
            ),
            store,
        )
        await record_subagent_activity(
            child.id, "returned", store, turn_id="native-turn", status="completed"
        )
    finally:
        pending_inputs.reset_for_tests()

    [dispatch, returned] = _journal(store, parent.id)
    assert dispatch.content["dispatch_id"] == returned.content["dispatch_id"] == result.pending_id
    assert dispatch.content["requirement_version"] == returned.content["requirement_version"]
    assert returned.content["disposition"] == "current"


@pytest.mark.asyncio
@pytest.mark.parametrize("edited_while_queued", [False, True])
async def test_managed_startup_input_is_pinned_in_its_authorized_creators_journal(
    db_uri: str, monkeypatch: pytest.MonkeyPatch, edited_while_queued: bool
) -> None:
    import httpx

    from omnigent.server.routes._sessions.orchestration import _forward_event_to_runner
    from omnigent.server.session_orchestration import orchestration_message
    from omnigent.server.subagent_activity import prepare_delegated_request
    from omnigent.stores.conversation_store import CREATED_BY_SESSION_LABEL_KEY

    monkeypatch.setenv("OMNIGENT_FEATURES", "harness_controls")
    store = SqlAlchemyConversationStore(db_uri)
    creator = store.create_conversation()
    worker = store.create_conversation(labels={CREATED_BY_SESSION_LABEL_KEY: creator.id})
    request_id = _request(store, creator.id, "Review the original input.")
    prompt, pin = prepare_delegated_request(
        store, creator, orchestration_message(creator.id, "Audit")
    )
    assert pin is not None
    assert request_id in prompt.data["content"][-1]["text"]
    if edited_while_queued:
        _request(store, creator.id, "New request while the worker starts.")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _req: httpx.Response(202)), base_url="http://runner"
    ) as runner:
        dispatch_id = await _forward_event_to_runner(worker.id, worker, prompt, store, runner)
        # An unrelated direct message gets no copy from the creator's history.
        direct_input = await _forward_event_to_runner(
            worker.id,
            worker,
            SessionEventInput(
                type="message",
                data={"role": "user", "content": [{"type": "input_text", "text": "Direct"}]},
            ),
            store,
            runner,
        )
    direct = store.get_item(worker.id, direct_input)
    assert direct is not None and isinstance(direct.data, MessageData)
    assert direct.data.content == [{"type": "input_text", "text": "Direct"}]
    await record_subagent_activity(
        worker.id, "returned", store, turn_id="result", status="completed", dispatch_id=dispatch_id
    )
    [dispatch, returned] = _journal(store, creator.id)
    assert dispatch.content["dispatch_id"] == returned.content["dispatch_id"] == dispatch_id
    assert returned.content["requirement_version"] == pin.version
    assert returned.content["disposition"] == ("stale" if edited_while_queued else "current")


def test_runner_handoff_is_not_attached_twice(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from omnigent.native.request_context import render_requests
    from omnigent.server.subagent_activity import prepare_child_request

    monkeypatch.setenv("OMNIGENT_FEATURES", "harness_controls")
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(parent_conversation_id=parent.id)
    picked = [
        (label, _request(store, parent.id, text), text)
        for label, text in (
            ("Original user request", "initial"),
            ("Earlier user request", "mandatory constraint"),
            ("Latest user request", "final instruction"),
        )
    ]
    for items in (picked, picked[1:], picked[-1:]):
        text = "task" + render_requests(parent.id, items, source="parent session")
        body = SessionEventInput(
            type="message",
            data={"role": "user", "content": [{"type": "input_text", "text": text}]},
        )
        forwarded, pin = prepare_child_request(store, child, body)
        assert forwarded == body
        assert pin is not None

    delta = render_requests(parent.id, picked[1:], source="parent session")
    for invalid in (
        delta.replace("mandatory constraint", "edited"),
        delta.replace("final instruction", "edited"),
    ):
        body = SessionEventInput(
            type="message",
            data={"role": "user", "content": [{"type": "input_text", "text": invalid}]},
        )
        forwarded, pin = prepare_child_request(store, child, body)
        assert forwarded != body
        assert pin is not None

    _request(store, parent.id, "newest")
    body = SessionEventInput(
        type="message", data={"role": "user", "content": [{"type": "input_text", "text": delta}]}
    )
    forwarded, _ = prepare_child_request(store, child, body)
    assert "newest" in forwarded.data["content"][-1]["text"]


def test_runner_and_server_share_native_wake_provenance(
    db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from omnigent.native.request_context import render_requests, select_user_requests
    from omnigent.server.subagent_activity import prepare_child_request

    monkeypatch.setenv("OMNIGENT_FEATURES", "harness_controls")
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation()
    child = store.create_conversation(parent_conversation_id=parent.id)
    wake = (
        "[System: sub-agent test/task finished (completed) — unconfirmed idle, "
        "verify output. results waiting in inbox. Call sys_read_inbox to collect.]"
    )
    messages = [
        ("first", None),
        (wake, None),
        (wake, "inbox_wake"),
        ("constraint", None),
        ("latest", None),
        ("wake", "inbox_wake"),
        (wake, "inbox_wake"),
    ]
    rows = store.append(
        parent.id,
        [
            NewConversationItem(
                type="message",
                response_id="user-input",
                data=MessageData(
                    role="user",
                    content=[{"type": "input_text", "text": text}],
                    user_authored=True,
                    origin=origin,
                ),
            )
            for text, origin in messages
        ],
    )
    picked = select_user_requests([dict(row.data.model_dump(), id=row.id) for row in rows])
    assert [text for _, _, text in picked] == [
        "first",
        wake,
        "constraint",
        "latest",
    ]
    text = "check" + render_requests(parent.id, picked, source="parent session")
    body = SessionEventInput(
        type="message", data={"role": "user", "content": [{"type": "input_text", "text": text}]}
    )
    forwarded, pin = prepare_child_request(store, child, body)
    assert forwarded == body
    assert pin is not None
