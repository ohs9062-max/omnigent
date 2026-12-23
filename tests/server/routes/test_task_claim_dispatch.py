"""Dispatch contention and delivery receipts through the Sessions API."""

from pathlib import Path

import httpx
import pytest

from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.server.task_claim import DELIVERED, DISPATCH
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore
from tests.server.helpers import create_test_agent, install_recording_runner


async def test_task_contention_precedes_runner_send(
    client: httpx.AsyncClient, db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    agent = await create_test_agent(client)
    store = SqlAlchemyConversationStore(db_uri)
    root = store.create_conversation(agent_id=agent["id"])
    children = [
        store.create_conversation(
            agent_id=agent["id"],
            kind="sub_agent",
            parent_conversation_id=root.id,
            title=f"{n}:[work=compile] build",
            labels={DISPATCH: f"subagent_{n}"},
        )
        for n in range(2)
    ]
    runner = install_recording_runner(monkeypatch)

    async def send(n: int) -> httpx.Response:
        return await client.post(
            f"/v1/sessions/{children[n].id}/events",
            json={
                "type": "message",
                "data": {"role": "user", "content": [{"type": "input_text", "text": "build"}]},
            },
        )

    try:
        first = await send(0)
        assert first.is_success, first.text
        blocked = await send(1)
        assert blocked.status_code == 409, blocked.text
        assert not any(path.endswith(f"{children[1].id}/events") for _, path in runner.requests)
        receipt = await client.patch(
            f"/v1/sessions/{children[0].id}", json={"labels": {DELIVERED: "subagent_0"}}
        )
        assert receipt.is_success, receipt.text
        stale = await client.patch(
            f"/v1/sessions/{children[0].id}", json={"labels": {DELIVERED: "older"}}
        )
        assert stale.is_success
        assert store.get_labels(children[0].id, (DELIVERED,))[DELIVERED] == "subagent_0"
        next_send = await send(1)
        assert next_send.is_success, next_send.text
        assert any(path.endswith(f"{children[1].id}/events") for _, path in runner.requests)
    finally:
        await runner.client.aclose()


@pytest.mark.parametrize("late_notice", [True, False])
async def test_verification_rechecked_by_native_stop(
    client: httpx.AsyncClient,
    db_uri: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    late_notice: bool,
) -> None:
    from omnigent.entities import MessageData, NewConversationItem
    from omnigent.server.routes._sessions.orchestration import _forward_event_to_runner
    from omnigent.server.schemas import SessionEventInput
    from omnigent.server.session_journal import open_store
    from omnigent.server.subagent_activity import record_child_attempt, record_subagent_activity

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "1")
    agent = await create_test_agent(client)
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation(agent_id=agent["id"], workspace=str(tmp_path))
    sid = parent.id
    child = store.create_conversation(parent_conversation_id=sid, title="Check")
    file = tmp_path / "artifact"
    file.write_text("before")
    store.append(
        sid,
        [
            NewConversationItem(
                type="message",
                response_id="input",
                data=MessageData(role="user", content=[{"type": "input_text", "text": "make it"}]),
            )
        ],
    )
    journal = open_store(store)
    assert journal
    journal.append(
        sid,
        "plan",
        {
            "name": "task",
            "steps": [
                {"id": "build", "name": "Build"},
                {
                    "id": "check",
                    "name": "Check",
                    "depends_on": ["build"],
                    "verify_files": ["artifact"],
                },
            ],
        },
        idempotency_key="p",
    )
    journal.append(
        sid, "status", {"status": "done", "text": "built"}, step="build", idempotency_key="b"
    )
    event = SessionEventInput(
        type="message", data={"role": "user", "content": [{"type": "input_text", "text": "check"}]}
    )
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(202)), base_url="http://runner"
    ) as runner:
        key = await _forward_event_to_runner(child.id, child, event, store, runner)
    assert key
    record_child_attempt(store, child.id, key, "checked")
    if late_notice:
        file.write_text("changed during verification")
        await record_subagent_activity(child.id, "delegated", store)
    await record_subagent_activity(
        child.id, "returned", store, turn_id="checked", status="completed", dispatch_id=key
    )
    journal.append(
        sid,
        "status",
        {"status": "done", "text": "checked", "verdict": "passed", "verifier": child.id},
        step="check",
        idempotency_key="v",
    )

    async def stop() -> dict:
        response = await client.post(
            f"/v1/sessions/{sid}/policies/evaluate", json={"event": {"type": "STOP_GATE"}}
        )
        assert response.is_success, response.text
        return response.json()

    if late_notice:
        denied = await stop()
        assert denied["result"] == "POLICY_ACTION_DENY"
        assert "files changed" in denied["reason"]
        return
    assert await stop() == {"result": "POLICY_ACTION_ALLOW"}
    assert store.get_labels(sid, ("omnigent.completion",))["omnigent.completion"].startswith(
        "verified:"
    )
    file.write_text("after")
    blocked = await stop()
    assert blocked["result"] == "POLICY_ACTION_DENY"
    assert "files changed" in blocked["reason"]


async def test_named_runner_dispatch_cannot_duplicate_work(
    client: httpx.AsyncClient, db_uri: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise the runner's real title lookup, dispatch stamp and failure receipt."""
    import asyncio
    import json

    from omnigent.runner import app as runner_app
    from omnigent.runner import subagent_work
    from omnigent.runner.tool_dispatch import execute_tool
    from omnigent.spec.types import AgentSpec, ToolsConfig

    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    agent = await create_test_agent(client)
    store = SqlAlchemyConversationStore(db_uri)
    parent = store.create_conversation(agent_id=agent["id"])
    titles = ["[work=build/linux] compile", "[work=build/linux] package"]
    children = [
        store.create_conversation(
            agent_id=agent["id"],
            parent_conversation_id=parent.id,
            kind="sub_agent",
            sub_agent_name="worker",
            title=f"worker:{title}",
        )
        for title in titles
    ]
    monkeypatch.setattr(runner_app, "get_session_agent_id", lambda _: agent["id"])
    runner = install_recording_runner(monkeypatch)
    inbox: asyncio.Queue[dict] = asyncio.Queue()

    from omnigent.runner.resource_registry import SessionResourceRegistry

    spec = AgentSpec(
        spec_version=1,
        name="parent",
        tools=ToolsConfig(agents=["worker"]),
        sub_agents=[AgentSpec(spec_version=1, name="worker")],
    )
    registry = SessionResourceRegistry()
    registry.set_harness_controls(parent.id, True)

    async def send(*targets: str) -> list[dict]:
        output = await execute_tool(
            tool_name="sys_session_send_many",
            arguments=json.dumps(
                {
                    "requests": [
                        {
                            "agent": "worker",
                            "title": title,
                            "args": {"input": "build", "purpose": "implement"},
                        }
                        for title in targets
                    ]
                }
            ),
            server_client=client,
            conversation_id=parent.id,
            agent_spec=spec,
            resource_registry=registry,
            session_inbox=inbox,
            publish_event=lambda *_: None,
        )
        return json.loads(output)["results"]

    try:
        (first,) = await send(titles[0])
        assert first == {"status": "launching", "conversation_id": children[0].id}, first
        duplicate, skipped = await send(titles[1], "[work=next] later")
        assert duplicate["status"] == "unconfirmed"
        assert "409" in duplicate["detail"] and "already claimed" in duplicate["detail"], duplicate
        assert skipped == {"status": "unsent"}
        assert not any(path.endswith(f"{children[1].id}/events") for _, path in runner.requests)
        labels = store.get_labels(children[1].id, (DISPATCH, DELIVERED))
        assert labels[DISPATCH] == labels[DELIVERED]
        assert subagent_work.get_subagent_work(children[1].id) is None
    finally:
        for child in children:
            subagent_work.unregister_child_session(child.id)
            subagent_work.unregister_subagent_work(child.id)
        subagent_work._session_inboxes_ref.pop(parent.id, None)
        await runner.client.aclose()
