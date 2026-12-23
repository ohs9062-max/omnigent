"""Entries in a session's journal, and the rules every write follows.

A session's journal is an append-only record of what its agent plans and how
the work goes. Each entry has a kind:

* ``plan``: the workflow graph the session follows. The newest one is the
  session's current plan; its version is its place among the session's plans.
* ``status``: where one plan step stands, ``started``, ``done``,
  ``needs_input`` (waiting for the user) or ``failed``. The newest status for a
  step is its current one.
* ``note``: Markdown the agent keeps for itself and for people, first line
  first.
* ``dispatch``, ``dispatch_result`` and ``plan_status``: written by Omnigent,
  not by agents.

The normalizers here check an entry's fields and return the content to store.
The journal store runs them on every append, so every write path applies them.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

JOURNAL_KINDS: tuple[str, ...] = (
    "status",
    "note",
    "dispatch",
    "dispatch_result",
    "plan",
    "plan_status",
)
# The kinds an agent writes through its tools; Omnigent writes the rest.
AGENT_KINDS: frozenset[str] = frozenset({"status", "note", "plan"})

STEP_STATUSES: tuple[str, ...] = ("started", "done", "needs_input", "failed")
# What a verification step concluded, and the status each verdict goes with: only a
# passed or waived verification lets the step be done.
VERDICT_STATUS: dict[str, str] = {
    "passed": "done",
    "waived": "done",
    "failed": "failed",
    "unverified": "failed",
}
# A step ID is short and stable, e.g. "propose"; it is stored in a column.
STEP_ID_MAX_CHARS = 64
_STEP_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
NOTE_BODY_MAX_BYTES = 4096
PLAN_MAX_STEPS = 100
PLAN_MAX_RAW_BYTES = 32 * 1024
# A plan's name says its goal in a few words, e.g. "Cut GET /orders p95 by 20%". A
# saved workflow's name, which a run's plan takes, is stored in a VARCHAR(80) column.
PLAN_NAME_MAX_CHARS = 80
# A workflow planning chat's proposal carries the description Save plan stores with it.
PLAN_DESCRIPTION_MAX_CHARS = 2000
PLAN_SOURCES: tuple[str, ...] = ("agent", "workflow")
# Names the write that appended an entry, e.g. "tool:<tool call ID>".
IDEMPOTENCY_KEY_MAX_CHARS = 128
# One page of a journal read; the agent's tool reads at most 100 entries at a time.
JOURNAL_PAGE_MAX = 1000
# Longer reasons stay in the journal and are fetched by step on demand.
BLOCKER_INLINE_MAX_CHARS = 200


def native_progress_hints(tasks: list[str]) -> list[str]:
    """Use complete native hints only. A cut suffix can reverse a constraint."""
    if len(tasks) > 3 or any(
        not isinstance(task, str) or not task.strip() or len(task) > BLOCKER_INLINE_MAX_CHARS
        for task in tasks
    ):
        return []
    return tasks


# A session's journal holds at most this many entries, run boundaries included.
JOURNAL_MAX_ENTRIES = 10_000


class InvalidJournalEntryError(ValueError):
    """An entry's fields fail validation; the message says which and why."""


class JournalEntryTooLargeError(InvalidJournalEntryError):
    """An entry is over a size limit: a kind's raw limit, or the stored-content limit.

    :param what: What is too large, e.g. ``"body"``.
    :param size: Its size, in bytes.
    :param limit: The limit, in bytes.
    """

    def __init__(self, what: str, size: int, limit: int) -> None:
        super().__init__(
            f"{what} is {size} bytes, over the {limit}-byte limit; write the detail to a "
            "file and reference it"
        )
        self.size = size
        self.limit = limit


class JournalFullError(InvalidJournalEntryError):
    """The session's journal already holds :data:`JOURNAL_MAX_ENTRIES` entries."""

    def __init__(self, limit: int) -> None:
        super().__init__(f"the session's journal holds at most {limit} entries")
        self.limit = limit


class StepNotReadyError(InvalidJournalEntryError):
    """A step can't take a status yet: steps it depends on aren't done.

    :param step: The step, e.g. ``"ls-video"``.
    :param waiting: The steps it depends on that aren't done, in plan order.
    """

    def __init__(self, step: str, waiting: list[str]) -> None:
        super().__init__(
            f"{step} waits on {', '.join(waiting)}, not done yet. Write done on each "
            "first, citing the step that covered it if another one did, or replan "
            "without it if it's no longer needed"
        )
        self.step = step
        self.waiting = waiting


@dataclass(frozen=True)
class JournalEntry:
    """One entry in a session's journal.

    :param id: Entry ID, a bare 32-character hex UUID.
    :param conversation_id: The session whose journal holds the entry.
    :param position: Its place in the journal: 0, 1, 2, …
    :param created_at: Unix epoch seconds when it was appended.
    :param kind: One of :data:`JOURNAL_KINDS`, e.g. ``"status"``.
    :param step: The plan step it is about, e.g. ``"propose"``, or ``None``.
    :param scheduled_task_run_id: The automation run the session was serving
        when it was appended, or ``None``.
    :param content: The kind's fields, e.g. ``{"status": "done", "text": "PR merged"}``.
    :param workflow_id: The saved workflow the entry was written under: set on
        the plan that starts a run of it, and on the statuses and notes written
        while that plan is current. ``None`` outside saved workflows.
    """

    id: str
    conversation_id: str
    position: int
    created_at: int
    kind: str
    step: str | None
    scheduled_task_run_id: str | None
    content: dict[str, Any]
    workflow_id: str | None = None


@dataclass(frozen=True)
class JournalAppend:
    """The result of an append.

    :param entry: The entry now in the journal.
    :param created: ``False`` when an earlier attempt of the same write had
        already appended *entry*.
    """

    entry: JournalEntry
    created: bool


@dataclass(frozen=True)
class JournalPage:
    """One page of a session's journal, in the order requested.

    :param entries: The entries on this page.
    :param has_more: Whether more entries follow in the same order.
    """

    entries: list[JournalEntry]
    has_more: bool


@dataclass(frozen=True)
class WorkflowRunPage:
    """One page of a saved workflow's runs, newest first.

    :param plans: Each run's starting plan: the plan entry that named the workflow.
    :param next_cursor: Pass it back for the next page; ``None`` on the last one.
    """

    plans: list[JournalEntry]
    next_cursor: str | None


def _text(name: str, value: object) -> str:
    """Check *value* is valid Unicode text and return it."""
    if not isinstance(value, str):
        raise InvalidJournalEntryError(f"{name} must be a string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:  # e.g. an unpaired surrogate from raw JSON
        raise InvalidJournalEntryError(f"{name} must be valid Unicode text") from exc
    return value


def _line(name: str, value: object, max_chars: int | None = None) -> str:
    """Collapse a one-line value's whitespace, and bound its length given *max_chars*."""
    collapsed = " ".join(_text(name, value).split())
    if not collapsed:
        raise InvalidJournalEntryError(f"{name} must not be empty")
    if max_chars is not None and len(collapsed) > max_chars:
        raise InvalidJournalEntryError(f"{name} must be at most {max_chars} characters")
    return collapsed


def normalize_description(description: object) -> str:
    """Check a workflow's description and return it trimmed.

    :param description: Non-empty text of at most :data:`PLAN_DESCRIPTION_MAX_CHARS`
        characters; it may span lines.
    :raises InvalidJournalEntryError: If it is empty, too long or not text.
    """
    text = _text("description", description).strip()
    if not text:
        raise InvalidJournalEntryError("description must not be empty")
    if len(text) > PLAN_DESCRIPTION_MAX_CHARS:
        raise InvalidJournalEntryError(
            f"description must be at most {PLAN_DESCRIPTION_MAX_CHARS} characters"
        )
    return text


def normalize_step_id(step: object) -> str:
    """Check a step ID and return it.

    :param step: e.g. ``"propose"``: lowercase letters, digits, ``-`` and ``_``,
        starting with a letter or digit, at most :data:`STEP_ID_MAX_CHARS`.
    :raises InvalidJournalEntryError: If it doesn't match that form.
    """
    value = _text("step", step).strip()
    if not _STEP_ID.fullmatch(value):
        raise InvalidJournalEntryError(
            f"step must be a short ID like 'propose': lowercase letters, digits, '-' and "
            f"'_', starting with a letter or digit, at most {STEP_ID_MAX_CHARS} characters"
        )
    return value


def normalize_status(
    status: object, *, text: object = None, verdict: object = None, verifier: object = None
) -> dict[str, Any]:
    """Check a step status and return its content.

    :param status: One of :data:`STEP_STATUSES`.
    :param text: Why, on one line; required except for ``started``.
    :param verdict: A verification step's conclusion, a key of :data:`VERDICT_STATUS`.
    :param verifier: The child session that checked the work, by ID or title;
        required for ``passed``.
    :returns: ``{"status": …, "text": … | None}``, plus ``verdict`` and
        ``verifier`` when given.
    :raises InvalidJournalEntryError: If a field is invalid.
    """
    if status not in STEP_STATUSES:
        raise InvalidJournalEntryError(f"status must be one of {', '.join(STEP_STATUSES)}")
    if text is None or (isinstance(text, str) and not text.strip()):
        if status != "started":
            raise InvalidJournalEntryError(f"text is required for a {status} status")
        text = None
    else:
        text = _line("text", text)
    content: dict[str, Any] = {"status": status, "text": text}
    if verdict is not None:
        if not isinstance(verdict, str) or verdict not in VERDICT_STATUS:
            raise InvalidJournalEntryError(f"verdict must be one of {', '.join(VERDICT_STATUS)}")
        if status != VERDICT_STATUS[verdict]:
            raise InvalidJournalEntryError(
                f"a {verdict} verdict goes with status {VERDICT_STATUS[verdict]}"
            )
        if verdict == "passed" and verifier is None:
            raise InvalidJournalEntryError("a passed verdict names its verifier session")
        content["verdict"] = verdict
    if verifier is not None:
        if verdict is None:
            raise InvalidJournalEntryError("verifier needs a verdict")
        content["verifier"] = _line("verifier", verifier)
    return content


def normalize_note(body: object) -> dict[str, Any]:
    """Check a note and return its content.

    :param body: Markdown whose first line is the summary, at most
        :data:`NOTE_BODY_MAX_BYTES` UTF-8 bytes.
    :returns: ``{"body": …}``, without surrounding blank space.
    :raises InvalidJournalEntryError: If it is empty or too large.
    """
    value = _text("body", body).strip()
    if not value:
        raise InvalidJournalEntryError("body must not be empty")
    size = len(value.encode("utf-8"))
    if size > NOTE_BODY_MAX_BYTES:
        raise JournalEntryTooLargeError("body", size, NOTE_BODY_MAX_BYTES)
    return {"body": value}


def _plan_step(raw: object, index: int) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        raise InvalidJournalEntryError(f"steps[{index}] must be an object")
    unknown = set(raw) - {"id", "name", "goal", "depends_on", "verify_files"}
    if unknown:
        raise InvalidJournalEntryError(
            f"steps[{index}] has unknown fields: {', '.join(sorted(map(str, unknown)))}"
        )
    step_id = normalize_step_id(raw.get("id"))
    name = _line(f"steps[{index}].name", raw.get("name"))
    goal = raw.get("goal")
    if goal is not None and not (isinstance(goal, str) and not goal.strip()):
        # A goal can take a few lines, such as a checklist, so it keeps its line breaks.
        goal = _text(f"steps[{index}].goal", goal).strip()
    else:
        goal = None
    depends_on = raw.get("depends_on", [])
    if not isinstance(depends_on, Sequence) or isinstance(depends_on, str):
        raise InvalidJournalEntryError(f"steps[{index}].depends_on must be a list of step IDs")
    dependencies = [normalize_step_id(dependency) for dependency in depends_on]
    if len(set(dependencies)) != len(dependencies):
        raise InvalidJournalEntryError(f"step {step_id!r} lists a dependency twice")
    step: dict[str, Any] = {"id": step_id, "name": name, "goal": goal, "depends_on": dependencies}
    if "verify_files" in raw:
        files = raw["verify_files"]
        if (
            not isinstance(files, list)
            or not files
            or any(
                not isinstance(path, str)
                or not path.isprintable()
                or len(path) > 512
                or "\\" in path
                or ":" in path
                or any(part in ("", ".", "..") for part in path.split("/"))
                for path in files
            )
        ):
            raise InvalidJournalEntryError("verify_files needs workspace-relative file paths")
        step["verify_files"] = sorted(set(files))
    return step


def _check_acyclic(steps: list[dict[str, Any]]) -> None:
    """Raise if the dependencies form a cycle (Kahn's algorithm)."""
    waiting = {step["id"]: len(step["depends_on"]) for step in steps}
    dependents: dict[str, list[str]] = {step["id"]: [] for step in steps}
    for step in steps:
        for dependency in step["depends_on"]:
            dependents[dependency].append(step["id"])
    ready = [step_id for step_id, count in waiting.items() if count == 0]
    done = 0
    while ready:
        step_id = ready.pop()
        done += 1
        for dependent in dependents[step_id]:
            waiting[dependent] -= 1
            if waiting[dependent] == 0:
                ready.append(dependent)
    if done != len(steps):
        cyclic = sorted(step_id for step_id, count in waiting.items() if count > 0)
        raise InvalidJournalEntryError(
            f"the plan's dependencies form a cycle among: {', '.join(cyclic)}"
        )


def normalize_plan(
    steps: object,
    *,
    name: object,
    source: str = "agent",
    description: object = None,
    goal_item_id: object = None,
) -> dict[str, Any]:
    """Check a plan's name and graph and return its content, without its version.

    :param steps: The whole graph: a list of ``{"id", "name", "goal",
        "depends_on"}`` objects with unique IDs, dependencies on steps in the
        plan, and no cycles; at most :data:`PLAN_MAX_STEPS` steps and
        :data:`PLAN_MAX_RAW_BYTES` of JSON.
    :param name: The plan's goal in a few words, e.g. ``"Cut GET /orders p95
        by 20%"``: one line of at most :data:`PLAN_NAME_MAX_CHARS`.
    :param goal_item_id: Optional session message identifying a distinct goal.
    :param source: Who drew it, one of :data:`PLAN_SOURCES`.
    :param description: A workflow planning chat's proposed workflow description,
        checked by :func:`normalize_description`; ``None`` for none.
    :returns: ``{"name", "source", "steps"}``, plus ``description`` when given;
        the store adds ``version``.
    :raises InvalidJournalEntryError: If the name, the graph, a step or the
        description is invalid.
    """
    if name is None:
        raise InvalidJournalEntryError("a plan needs a name: its goal in a few words")
    plan_name = _line("name", name, PLAN_NAME_MAX_CHARS)
    if source not in PLAN_SOURCES:
        raise InvalidJournalEntryError(f"source must be one of {', '.join(PLAN_SOURCES)}")
    if not isinstance(steps, Sequence) or isinstance(steps, str):
        raise InvalidJournalEntryError("steps must be a list")
    if not steps:
        raise InvalidJournalEntryError("a plan needs at least one step")
    if len(steps) > PLAN_MAX_STEPS:
        raise InvalidJournalEntryError(f"a plan has at most {PLAN_MAX_STEPS} steps")
    normalized = [_plan_step(raw, index) for index, raw in enumerate(steps)]
    if sum(len(step.get("verify_files", [])) for step in normalized) > 64:
        raise InvalidJournalEntryError("verify_files allows at most 64 files per plan")
    ids = [step["id"] for step in normalized]
    duplicates = sorted({step_id for step_id in ids if ids.count(step_id) > 1})
    if duplicates:
        raise InvalidJournalEntryError(f"step IDs must be unique: {', '.join(duplicates)}")
    known = set(ids)
    for step in normalized:
        missing = [dependency for dependency in step["depends_on"] if dependency not in known]
        if missing:
            raise InvalidJournalEntryError(
                f"step {step['id']!r} depends on steps not in the plan: {', '.join(missing)}"
            )
    _check_acyclic(normalized)
    content: dict[str, Any] = {"name": plan_name, "source": source, "steps": normalized}
    if goal_item_id is not None:
        if not isinstance(goal_item_id, str) or not re.fullmatch(r"[0-9a-f]{32}", goal_item_id):
            raise InvalidJournalEntryError("goal_item_id must be a user message ID")
        content["goal_item_id"] = goal_item_id
    if description is not None:
        content["description"] = normalize_description(description)
    size = len(json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    if size > PLAN_MAX_RAW_BYTES:
        raise JournalEntryTooLargeError("the plan", size, PLAN_MAX_RAW_BYTES)
    return content


# Fields Omnigent records about a delegated child; text values stay short.
_DISPATCH_FIELDS: dict[str, frozenset[str]] = {
    "dispatch": frozenset(
        {"child", "agent", "title", "model", "reasoning_effort", "permission_mode"}
        | {
            "instruction_chars",
            "dispatch_id",
            "requirement_version",
            "request_fingerprint",
            "file_versions",
            "response_id",
        }
    ),
    "dispatch_result": frozenset(
        {"child", "status", "duration_s", "input_tokens", "output_tokens", "total_tokens"}
        | {
            "cost_usd",
            "output_chars",
            "retries",
            "dispatch_id",
            "requirement_version",
            "response_id",
            "requirement_status",
            "disposition",
        }
    ),
}
DISPATCH_TEXT_MAX_CHARS = 200


def normalize_dispatch(kind: str, content: Mapping[str, Any]) -> dict[str, Any]:
    """Check a ``dispatch`` or ``dispatch_result`` entry; ``None`` values are dropped."""
    unknown = set(content) - _DISPATCH_FIELDS[kind]
    if unknown:
        raise InvalidJournalEntryError(f"unknown {kind} fields: {', '.join(sorted(unknown))}")
    fields: dict[str, Any] = {}
    for name, value in content.items():
        if value is None:
            continue
        if name == "file_versions":
            if (
                not isinstance(value, dict)
                or len(value) > PLAN_MAX_STEPS
                or any(
                    not isinstance(k, str)
                    or not _STEP_ID.fullmatch(k)
                    or not isinstance(v, str)
                    or not re.fullmatch(r"[a-f0-9]{64}|unknown", v)
                    for k, v in value.items()
                )
            ):
                raise InvalidJournalEntryError("invalid file_versions")
        elif isinstance(value, str):
            value = value[:DISPATCH_TEXT_MAX_CHARS]
        elif isinstance(value, bool) or not isinstance(value, int | float):
            raise InvalidJournalEntryError(f"{kind} field {name} must be text or a number")
        fields[name] = value
    if not isinstance(fields.get("child"), str):
        raise InvalidJournalEntryError(f"a {kind} entry names its child session")
    return fields


def normalize_content(kind: str, content: Mapping[str, Any]) -> dict[str, Any]:
    """Check an entry's content for its kind and return the content to store.

    :param kind: One of :data:`JOURNAL_KINDS`.
    :param content: The kind's fields; for a plan, without ``version``.
    :raises InvalidJournalEntryError: If the kind is unknown, has no writer yet,
        or a field is invalid.
    """
    if kind == "status":
        unknown = set(content) - {"status", "text", "verdict", "verifier"}
        if unknown:
            raise InvalidJournalEntryError(f"unknown status fields: {', '.join(sorted(unknown))}")
        return normalize_status(
            content.get("status"),
            text=content.get("text"),
            verdict=content.get("verdict"),
            verifier=content.get("verifier"),
        )
    if kind == "note":
        if set(content) != {"body"}:
            raise InvalidJournalEntryError("a note has exactly one field, body")
        return normalize_note(content["body"])
    if kind == "plan":
        unknown = set(content) - {"name", "source", "steps", "description", "goal_item_id"}
        if unknown:
            raise InvalidJournalEntryError(f"unknown plan fields: {', '.join(sorted(unknown))}")
        return normalize_plan(
            content.get("steps"),
            name=content.get("name"),
            source=content.get("source", "agent"),
            description=content.get("description"),
            goal_item_id=content.get("goal_item_id"),
        )
    if kind in _DISPATCH_FIELDS:
        return normalize_dispatch(kind, content)
    if kind in JOURNAL_KINDS:
        raise InvalidJournalEntryError(f"{kind} entries can't be written yet")
    raise InvalidJournalEntryError(f"kind must be one of {', '.join(JOURNAL_KINDS)}")
