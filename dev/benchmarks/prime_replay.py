"""Offline same-task comparison of read, batch and history reuse across layer 1.

Run with python -m dev.benchmarks.prime_replay. Only synthetic data enters
the tool. Only a temporary SQLite session store is used, with no model or live workspace.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

import tiktoken

from omnigent.db.db_models import LABEL_VALUE_MAX_LEN
from omnigent.entities import ConversationItem, FunctionCallData, FunctionCallOutputData
from omnigent.inner.os_env import OSEnvironment, _read_impl
from omnigent.runtime.compaction import _TOOL_RESULT_CLEARED, compact
from omnigent.runtime.prompt import history_to_input_items
from omnigent.spec.types import CompactionConfig
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore
from omnigent.tools.base import ToolContext
from omnigent.tools.builtins.os_env import SysOsReadTool

_PATHS = tuple(f"log-{i}" for i in range(4))
_CTX = ToolContext(task_id="replay", agent_id="offline")


class _Logs:
    """Synthetic inputs via memory or the file reader on a fixed temporary fixture."""

    def __init__(self, scenario: str, folder: Path | None = None) -> None:
        self.folder = folder
        self.expected: dict[str, list[int] | str] = {}
        self.files: dict[str, str] = {}
        for i, path in enumerate(_PATHS):
            hits = [1 + i, 128 - i] if i else []
            if path == "log-2" and scenario == "dense":
                hits = list(range(1, 129))
            if path == "log-2" and scenario == "changed":
                hits = [2, 87]
            if path == "log-3" and scenario == "missing":
                self.expected[path] = "missing"
                continue
            self.expected[path] = hits
            self.files[path] = "".join(
                f"{'ERROR' if n in hits else 'INFO'} task={i} event={n} 오류 점검\n"
                for n in range(1, 129)
            )

    async def read(self, path: str, offset: int, limit: int) -> dict[str, Any]:
        if self.folder is not None:
            if path not in _PATHS:
                raise ValueError("Unknown fixture")
            try:
                result = dict(_read_impl(self.folder / path, offset, limit))
            except FileNotFoundError:
                return {"error": "missing"}
            # Stabilize the logical path across temporary test directories.
            result["path"] = path
            return result
        if path not in self.files:
            return {"error": "missing"}
        return {
            "path": path,
            "offset": offset,
            "limit": limit,
            "encoding": "utf-8",
            "content": "".join(self.files[path].splitlines(True)[offset - 1 :][:limit]),
        }


def _scan(
    logs: _Logs,
    mode: str,
    previous: dict[str, Any],
    metrics: Counter[str],
    state: dict[str, Any] | None = None,
) -> list[str]:
    """Return the exact output bodies for one pass, counting all inner reads."""
    tool = SysOsReadTool(cast(OSEnvironment, logs))
    outputs = []
    evidence = {}
    for path in _PATHS:
        prior = previous.get(path, {})
        args: dict[str, Any] = {"path": path, "limit": 128}
        if mode in ("reuse", "internal"):
            args["fingerprint"] = True
            if prior:
                args["if_unchanged"] = prior["version"]
        body = tool.invoke(json.dumps(args), _CTX)
        metrics["reads"] += 1
        metrics["inner_bytes"] += len(body.encode())
        result = json.loads(body)
        if "error" in result:
            evidence[path] = {"error": result["error"]}
        elif result.get("unchanged"):
            metrics["reused"] += 1
            evidence[path] = prior
        else:
            lines = result["content"].splitlines()
            metrics["rows_scanned"] += len(lines)
            hits = [n for n, line in enumerate(lines, 1) if line.startswith("ERROR ")]
            evidence[path] = {"hits": hits}
            if mode in ("reuse", "internal"):
                evidence[path]["version"] = result["version"]
        outputs.append(body)
    if mode == "raw":
        return outputs
    if mode == "internal":
        if state is not None:
            state.update(evidence)
        evidence = {
            p: {k: v for k, v in item.items() if k != "version"} for p, item in evidence.items()
        }
    return [json.dumps(evidence, sort_keys=True)]


def _answer(outputs: list[str]) -> dict[str, Any]:
    """Decode only visible bodies, never the producer's private scan state."""
    if len(outputs) == 1:
        return {
            path: item.get("error", item.get("hits"))
            for path, item in json.loads(outputs[0]).items()
        }
    answer = {}
    for path, body in zip(_PATHS, outputs, strict=True):
        item = json.loads(body)
        answer[path] = (
            item["error"]
            if "error" in item
            else [
                n
                for n, line in enumerate(item["content"].splitlines(), 1)
                if line.split()[0] == "ERROR"
            ]
        )
    return answer


def _restore(outputs: list[str]) -> list[str]:
    """Clear every old output in the model view and recover from original history."""
    history = []
    for i, body in enumerate(outputs):
        call = str(i)
        for kind, data in (
            (
                "function_call",
                FunctionCallData(
                    agent="offline",
                    name="read" if len(outputs) > 1 else "batch",
                    arguments="{}",
                    call_id=call,
                ),
            ),
            ("function_call_output", FunctionCallOutputData(call_id=call, output=body)),
        ):
            history.append(
                ConversationItem(
                    id=f"{kind}-{i}",
                    type=kind,
                    status="completed",
                    response_id="bench",
                    created_at=1,
                    data=data,
                )
            )
    result = asyncio.run(
        compact(
            history_to_input_items(history),
            history,
            config=CompactionConfig(recent_window=0),
            context_window=128000,
            system_token_budget=0,
            model="offline",  # Only layer 1 runs. Scoring uses an explicit encoding.
            task_id="bench",
            llm_client=None,
            fail_on_summary_error=True,
        )
    )
    cleared = [m["output"] for m in result.messages if m["type"] == "function_call_output"]
    if cleared != [_TOOL_RESULT_CLEARED] * len(outputs):
        raise RuntimeError("compaction did not clear all old outputs")
    restored = [
        item.data.output for item in history if isinstance(item.data, FunctionCallOutputData)
    ]
    if restored != outputs:
        raise RuntimeError("history changed during compaction")
    return restored


_STATE = "bench.scan.error.v1.1-128"


_FAULTS = ("lost", "broken", "tampered", "swapped", "dense")


def _checksum(session: str, path: str, item: dict[str, Any]) -> str:
    """Detect accidental changes. Session labels are not an authentication boundary."""
    data = json.dumps([session, _STATE, path, item], sort_keys=True)
    return hashlib.sha256(data.encode()).hexdigest()


def _save(store: SqlAlchemyConversationStore, state: dict[str, Any], case: str) -> str:
    """Only save complete, bounded entries. Inject faults after computing checksums."""
    session = store.create_conversation().id
    labels = {}
    for path, item in state.items():
        key = f"{_STATE}.{path}"
        encoded = json.dumps({**item, "check": _checksum(session, path, item)})
        if len(encoded) <= LABEL_VALUE_MAX_LEN and "version" in item:
            labels[key] = encoded
    target = f"{_STATE}.log-2"
    if case == "lost":
        labels.pop(target)
    elif case == "broken":
        labels[target] = labels[target][:-1]
    elif case == "tampered":
        labels[target] = json.dumps({**json.loads(labels[target]), "hits": [9]})
    elif case == "swapped":
        labels[target] = labels[f"{_STATE}.log-1"]
    store.set_labels(session, labels)
    return session


def _load(store: SqlAlchemyConversationStore, session: str) -> dict[str, Any]:
    """Drop only invalid entries so their source ranges will be read again."""
    labels = store.get_labels(session, tuple(f"{_STATE}.{path}" for path in _PATHS))
    previous = {}
    for path in _PATHS:
        raw = labels.get(f"{_STATE}.{path}")
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(item, dict):
            continue
        check = item.pop("check", None)
        if check == _checksum(session, path, item) and set(item) == {"hits", "version"}:
            previous[path] = item
    return previous


def _resume(
    uri: str, session: str, logs_case: str, folder: Path | None
) -> tuple[list[str], Counter[str]]:
    """Reopen the temporary DB in another interpreter with no in-memory scan state."""
    previous = _load(SqlAlchemyConversationStore(uri), session)
    metrics = Counter(fallback=len(_PATHS) - len(previous))
    return _scan(_Logs(logs_case, folder), "internal", previous, metrics), metrics


def run(*, stress: bool = False) -> dict[str, dict[str, int]]:
    """Compare identical pairs per arm, optionally exercising disk reads and cache loss."""
    encoder = tiktoken.get_encoding("o200k_base")
    report = {}

    def score(outputs: list[str], logs: _Logs, metrics: Counter[str]) -> None:
        metrics["passes"] += 1
        metrics["failures"] += int(_answer(outputs) != logs.expected)
        metrics["bodies"] += len(outputs)
        metrics["body_tokens"] += sum(len(encoder.encode(o)) for o in outputs)

    with (
        TemporaryDirectory() as folder,
        ProcessPoolExecutor(
            max_workers=1, mp_context=multiprocessing.get_context("spawn")
        ) as worker,
    ):
        uri = f"sqlite:///{folder}/bench.db"
        store = SqlAlchemyConversationStore(uri)
        cases = ("same", "changed", "missing") + (_FAULTS if stress else ())
        fixtures: dict[str, Path] = {}
        if stress:
            for name in ("initial", "changed", "missing", "dense"):
                directory = Path(folder) / name
                directory.mkdir()
                for path, text in _Logs(name).files.items():
                    (directory / path).write_text(text, encoding="utf-8")
                fixtures[name] = directory
        for mode in ("raw", "batch", "reuse", "internal"):
            metrics = Counter(failures=0, reused=0)
            for scenario in cases:
                before = "dense" if scenario == "dense" else "initial"
                after = scenario if scenario in ("changed", "missing") else before
                initial = _Logs(before, fixtures.get(before))
                next_logs = _Logs(after, fixtures.get(after))
                state: dict[str, Any] = {}
                outputs = _scan(initial, mode, {}, metrics, state)
                score(outputs, initial, metrics)
                if mode == "internal":
                    session = _save(store, state, scenario)
                    _restore(outputs)
                    follow, delta = worker.submit(
                        _resume, uri, session, after, fixtures.get(after)
                    ).result()
                    missing = int(scenario in _FAULTS)
                    changed = int(scenario in ("changed", "missing"))
                    if (
                        delta["fallback"] != missing
                        or delta["reused"] != len(_PATHS) - missing - changed
                    ):
                        raise RuntimeError(f"Unexpected recovery for {scenario}: {delta}")
                    metrics.update(delta)
                else:
                    restored = _restore(outputs)
                    previous = json.loads(restored[0]) if mode == "reuse" else {}
                    follow = _scan(next_logs, mode, previous, metrics)
                score(follow, next_logs, metrics)
            report[mode] = dict(metrics)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true", help="Test disk fixtures and state loss")
    stress = parser.parse_args().stress
    results = run(stress=stress)
    print(json.dumps(results, indent=2))
    if (
        any(row["failures"] for row in results.values())
        or results["reuse"]["reused"] != (30 if stress else 10)
        or results["internal"]["reused"] != (25 if stress else 10)
        or results["internal"]["fallback"] != (5 if stress else 0)
        or results["internal"]["body_tokens"] != results["batch"]["body_tokens"]
    ):
        raise SystemExit(1)
