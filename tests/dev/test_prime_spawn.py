"""Admission failures at the named worker boundary."""

import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from dev.benchmarks.prime_spawn import spawn_many
from omnigent.spec.types import AgentSpec


@pytest.fixture
def parent() -> AgentSpec:
    return AgentSpec(
        spec_version=1, name="parent", sub_agents=[AgentSpec(spec_version=1, name="worker")]
    )


def _work(key: str) -> dict[str, str]:
    return {"agent": "worker", "title": f"[work={key}] read", "args": "inspect"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad",
    [
        {"title": "[work=a] renamed"},
        {"title": "other:[work=b] read"},
        {"agent": "unknown"},
        {"args": " "},
        {"session_id": "other"},
    ],
)
async def test_preflight(parent: AgentSpec, bad: dict[str, str]) -> None:
    send = AsyncMock()
    with pytest.raises(ValueError):
        await spawn_many([_work("a"), _work("b") | bad], parent=parent, send=send)
    send.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure",
    [
        "Error: 429",
        '{"error":"quota"}',
        "broken",
        "null",
        '{"kind":"sub_agent","status":"running","conversation_id":""}',
        TimeoutError(),
    ],
)
async def test_drain_in_flight(parent: AgentSpec, failure: str | Exception) -> None:
    started = []
    release = asyncio.Event()
    specs = [_work("a"), _work("b"), _work("c")]

    async def send(request: str) -> str:
        started.append(json.loads(request))
        if len(started) == 1:
            await release.wait()
            return '{"kind":"sub_agent","status":"running","conversation_id":"one"}'
        release.set()
        if isinstance(failure, Exception):
            raise failure
        return failure

    result = await spawn_many(specs, parent=parent, send=send, max_concurrency=2)
    assert started == specs[:2]
    assert [r.status for r in result] == ["running", "unconfirmed", "unsent"]
    assert json.loads(result[0].response)["conversation_id"] == "one"


@pytest.mark.asyncio
async def test_cancel_and_validate_concurrency(parent: AgentSpec) -> None:
    send = AsyncMock(side_effect=asyncio.CancelledError)
    specs = [_work("a"), _work("b")]
    with pytest.raises(TypeError):
        await spawn_many(specs, parent=parent, send=send, max_concurrency=True)
    with pytest.raises(asyncio.CancelledError):
        await spawn_many(specs, parent=parent, send=send)
    assert send.await_count == 1


@pytest.mark.asyncio
async def test_work_and_review_freeze_inputs(parent: AgentSpec) -> None:
    specs = [_work("a"), _work("a") | {"title": "[verify=a] review"}]
    seen = []

    async def send(request: str) -> str:
        seen.append(json.loads(request)["title"])
        specs[1]["title"] = "[work=b] replaced"
        return json.dumps(
            {"kind": "sub_agent", "status": "launching", "conversation_id": str(len(seen))}
        )

    receipts = await spawn_many(specs, parent=parent, send=send)
    assert seen == ["[work=a] read", "[verify=a] review"]
    assert [json.loads(item.response)["conversation_id"] for item in receipts] == ["1", "2"]


@pytest.mark.asyncio
async def test_parent_cancel_drains_active_send(parent: AgentSpec) -> None:
    started = asyncio.Event()
    finished = []

    async def send(request: str) -> str:
        started.set()
        try:
            await asyncio.Future()
        finally:
            finished.append(json.loads(request)["title"])
        raise AssertionError("unreachable")

    batch = asyncio.create_task(spawn_many([_work("a"), _work("b")], parent=parent, send=send))
    await asyncio.wait_for(started.wait(), timeout=3)
    batch.cancel()
    with pytest.raises(asyncio.CancelledError):
        await batch
    assert finished == ["[work=a] read"]
