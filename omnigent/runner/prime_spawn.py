"""Bounded admission for named sys_session_send calls.

Adapted from Prime Intellect's prime-agent-runtime/src/rlm/__init__.py
(spawn_many, b386e18e8d4f3e261cdee2a0d4790a2eceaee0cd).
Copyright (c) 2025-2026 Prime Intellect Ltd. See NOTICE.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import httpx
from jsonschema import Draft202012Validator

from omnigent.runner.tool_dispatch import (
    _ASK_GATE_DELIVERY_TIMEOUT,
    _has_subagent,
    _session_url,
    _subagent_cost_budget_from_args,
    _subagent_message_from_args,
    _subagent_model_from_args,
    _subagent_reasoning_effort_from_args,
)
from omnigent.server.task_claim import _TAG
from omnigent.spec.types import AgentSpec
from omnigent.tools.builtins.spawn import SysSessionSendManyTool


@dataclass(frozen=True)
class Admission:
    """An unconfirmed send may already have reached the server. Never auto-replay it."""

    status: Literal["launching", "running", "unconfirmed", "unsent"]
    response: str = ""


def _preflight(specs: Sequence[Mapping[str, Any]], parent: AgentSpec) -> list[str]:
    """Freeze all arguments before any child can be launched."""
    if isinstance(specs, (str, bytes)) or not isinstance(specs, Sequence):
        raise TypeError("specs must be a sequence of mappings")
    sub_specs = {sa.name: sa for sa in parent.sub_agents if sa.name}
    schema = SysSessionSendManyTool(sub_specs).get_schema()["function"]["parameters"]
    validator = Draft202012Validator(schema["properties"]["requests"])
    if not validator.is_valid(list(specs)):
        raise ValueError("expected 1–8 valid sys_session_send requests")
    keys: set[tuple[str, ...]] = set()
    requests: list[str] = []
    by_id = "session_id" in specs[0]
    for index, spec in enumerate(specs):
        item = dict(spec)
        message = _subagent_message_from_args(item)
        if not message or not message.strip():
            raise ValueError(f"requests[{index}] requires non-empty input")
        if by_id:
            if item.keys() != {"session_id", "args"}:
                raise ValueError("use only direct child session_ids in this batch")
            if isinstance(item["args"], dict) and item["args"].keys() - {"input", "purpose"}:
                raise ValueError("existing children accept only input and purpose")
            key = (_session_url(item["session_id"]),)
        else:
            if item.keys() != {"agent", "title", "args"}:
                raise ValueError("use only named workers in this batch")
            agent = item["agent"]
            if ":" in agent or not _has_subagent(agent, parent):
                raise ValueError(f"requests[{index}] invalid agent")
            tag = _TAG.match(f"{agent}:{item['title']}")
            if not tag:
                raise ValueError(f"requests[{index}] missing task key")
            key = tag.groups()
            _subagent_model_from_args(item)
            _subagent_reasoning_effort_from_args(item)
            _subagent_cost_budget_from_args(item)
        if key in keys:
            raise ValueError(f"requests[{index}] duplicate target or task key")
        keys.add(key)
        requests.append(json.dumps(item, allow_nan=False))
    return requests


def _admission(raw: str) -> Admission:
    """Keep the runner's full receipt even for an unrecognized response."""
    try:
        handle = json.loads(raw)
    except ValueError:
        return Admission("unconfirmed", raw)
    if isinstance(handle, dict) and "error" not in handle and handle.get("kind") == "sub_agent":
        child = handle.get("conversation_id")
        status = handle.get("status")
        if isinstance(child, str) and child.strip() and status in ("running", "launching"):
            return Admission(status, raw)
    return Admission("unconfirmed", raw)


async def spawn_many(
    specs: Sequence[Mapping[str, Any]],
    *,
    parent: AgentSpec,
    send: Callable[[str], Awaitable[str]],
    max_concurrency: int = 1,
) -> list[Admission]:
    """Stop queued admissions on first failure, draining sends already in flight."""
    if (
        not isinstance(max_concurrency, int)
        or isinstance(max_concurrency, bool)
        or max_concurrency < 1
    ):
        raise TypeError("max_concurrency must be an int of at least 1")
    requests = _preflight(specs, parent)
    semaphore = asyncio.Semaphore(max_concurrency)
    failed = False

    async def spawn_one(request: str) -> Admission:
        nonlocal failed
        async with semaphore:
            if failed:
                return Admission("unsent")
            try:
                receipt = _admission(await send(request))
            except asyncio.CancelledError:
                failed = True
                raise
            except Exception as exc:  # noqa: BLE001
                receipt = Admission("unconfirmed", type(exc).__name__)
            if receipt.status == "unconfirmed":
                failed = True
            return receipt

    tasks = [asyncio.create_task(spawn_one(request)) for request in requests]
    try:
        return list(await asyncio.gather(*tasks))
    except BaseException:
        failed = True
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


async def dispatch_batch(
    args: dict[str, Any],
    *,
    parent: AgentSpec,
    session_id: str,
    client: httpx.AsyncClient,
    dispatch: Callable[[dict[str, Any]], Awaitable[str]],
    active: Callable[[], bool],
) -> str:
    """Apply both policy phases to each send. Do not replay ambiguous deliveries."""
    if args.keys() != {"requests"} or not (parent.tools.agents or parent.spawn):
        return "Error: sys_session_send_many requires requests and a spawn grant"
    endpoint = f"{_session_url(session_id)}/policies/evaluate"

    async def allowed(event: dict[str, Any]) -> bool:
        response = await client.post(
            endpoint,
            json={"event": event},
            timeout=_ASK_GATE_DELIVERY_TIMEOUT,
            headers={"X-Omnigent-Send-Many": "1"},
        )
        if response.status_code != 200:
            return False
        if (
            event["type"] == "PHASE_TOOL_CALL"
            and response.headers.get("X-Omnigent-Send-Many") != "1"
        ):
            return False
        result = response.json()
        return (
            isinstance(result, dict)
            and result.get("result") == "POLICY_ACTION_ALLOW"
            and result.get("data") is None
        )

    async def send(request: str) -> str:
        item = json.loads(request)
        call = {"name": "sys_session_send", "arguments": item}
        if not active() or not await allowed({"type": "PHASE_TOOL_CALL", "data": call}):
            return "Policy or server did not authorize this send. No request sent."
        if not active():
            return "Session no longer active. No request sent."
        raw = await dispatch(item)
        if not await allowed(
            {"type": "PHASE_TOOL_RESULT", "request_data": call, "data": {"result": raw}}
        ):
            return "Result withheld. Check existing children before retrying."
        return raw

    try:
        receipts = await spawn_many(args["requests"], parent=parent, send=send)
    except (TypeError, ValueError, OverflowError) as exc:
        return f"Error: sys_session_send_many preflight: {exc}"
    results = []
    for receipt in receipts:
        entry: dict[str, str] = {"status": receipt.status}
        if receipt.status in ("running", "launching"):
            entry["conversation_id"] = json.loads(receipt.response)["conversation_id"]
        elif receipt.response:
            entry["detail"] = receipt.response[:500]
        results.append(entry)
    return json.dumps({"results": results})
