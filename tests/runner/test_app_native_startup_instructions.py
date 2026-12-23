"""Native startup carries author text and stable guidance, without turn metadata."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from omnigent.runner.app import (
    ResolvedSpec,
    _native_startup_instructions_from_spec,
)
from omnigent.runner.native.orchestration import _opencode_session_instructions_from_spec
from omnigent.runner.resource_registry import SessionResourceRegistry
from omnigent.runtime.prompt import (
    COORDINATOR_REPORT,
    WORKSPACE_IMAGE_INSTRUCTION,
    add_coordinator_report,
)
from omnigent.spec.types import AgentSpec, ExecutorSpec


def _spec(instructions: str | None) -> AgentSpec:
    """Build a minimal agent spec carrying *instructions*."""
    return AgentSpec(
        spec_version=1,
        name="claude_code",
        instructions=instructions,
        executor=ExecutorSpec(),
    )


@pytest.mark.parametrize(
    ("instructions", "expected"),
    [
        ("Be a concise assistant.", f"Be a concise assistant.\n\n{WORKSPACE_IMAGE_INSTRUCTION}"),
        (None, WORKSPACE_IMAGE_INSTRUCTION),
        ("   \n  ", WORKSPACE_IMAGE_INSTRUCTION),
    ],
    ids=["present", "absent", "whitespace-only"],
)
def test_native_startup_instructions_from_spec(instructions: str | None, expected: str) -> None:
    """Author text is preserved and every startup receives image guidance."""
    assert _native_startup_instructions_from_spec(_spec(instructions)) == expected


def test_native_startup_instructions_from_spec_none_spec() -> None:
    """A missing spec still receives stable image guidance."""
    assert _native_startup_instructions_from_spec(None) == WORKSPACE_IMAGE_INSTRUCTION


@pytest.mark.parametrize("has_spec", [False, True])
def test_opencode_startup_carries_image_guidance(has_spec: bool) -> None:
    """OpenCode's session snapshot carries guidance even without authored text."""
    result = _opencode_session_instructions_from_spec(_spec(None) if has_spec else None)
    assert result is not None
    assert result.count(WORKSPACE_IMAGE_INSTRUCTION) == 1


def test_native_startup_instructions_from_spec_resolved_wrapper() -> None:
    """A ResolvedSpec wrapper unwraps to the same instructions text."""
    wrapped = ResolvedSpec(spec=_spec("Be a concise assistant."), workdir=Path("/tmp"))
    assert _native_startup_instructions_from_spec(wrapped) == (
        f"Be a concise assistant.\n\n{WORKSPACE_IMAGE_INSTRUCTION}"
    )


def test_native_startup_instructions_from_spec_never_returns_stripped_form() -> None:
    """The original resolved text is preserved verbatim, not the stripped form."""
    padded = "  Keep leading/trailing whitespace exactly.  "
    assert _native_startup_instructions_from_spec(_spec(padded)) == (
        f"{padded}\n\n{WORKSPACE_IMAGE_INSTRUCTION}"
    )


# ─── Composed startup instructions (stable text, notes, memory guidance) ─


@pytest.fixture
def memory_guidance(monkeypatch: pytest.MonkeyPatch) -> list[tuple[object, ...]]:
    """Stub the memory index fetch and record each call."""
    calls: list[tuple[object, ...]] = []

    async def _guidance(*args: object, workspace: object = None) -> str:
        calls.append((*args, workspace))
        return "MEMORY GUIDANCE"

    monkeypatch.setattr("omnigent.runner.native.orchestration.memory_startup_guidance", _guidance)
    return calls


@pytest.mark.asyncio
async def test_startup_instructions_join_stable_text_notes_and_memory_in_order(
    memory_guidance: list[tuple[object, ...]],
) -> None:
    from omnigent.runner.native.orchestration import _native_startup_instructions

    spec = _spec("Be a concise assistant.")
    client = object()

    text = await _native_startup_instructions(
        spec, client, "sess", "ROUTING NOTE", None, workspace="/work/omnigent"
    )

    assert text == (
        f"Be a concise assistant.\n\n{WORKSPACE_IMAGE_INSTRUCTION}"
        "\n\nROUTING NOTE\n\nMEMORY GUIDANCE"
    )
    # The workspace reaches the guidance, which names the session's project from it.
    assert memory_guidance == [(client, "sess", spec, "/work/omnigent")]


@pytest.mark.asyncio
async def test_startup_instructions_end_with_the_session_instructions(
    memory_guidance: list[tuple[object, ...]], latest_instructions: dict[str, str]
) -> None:
    from omnigent.runner.native.orchestration import _native_startup_instructions

    spec = _spec("Be a concise assistant.")
    without = await _native_startup_instructions(spec, None, "sess", "ROUTING NOTE")
    assert without == (
        f"Be a concise assistant.\n\n{WORKSPACE_IMAGE_INSTRUCTION}"
        "\n\nROUTING NOTE\n\nMEMORY GUIDANCE"
    )

    latest_instructions["other-session"] = "Not this session's."
    assert await _native_startup_instructions(spec, None, "sess", "ROUTING NOTE") == without
    latest_instructions["sess"] = "Project guidance."
    assert await _native_startup_instructions(spec, None, "sess", "ROUTING NOTE") == (
        f"{without}\n\nProject guidance."
    )


@pytest.mark.parametrize(
    ("external_id", "write_failure", "session_instructions"),
    [
        (None, None, None),
        ("existing-cascade", None, None),
        (None, "permission", None),
        (None, "containment", None),
        (None, None, "Project guidance."),
    ],
    ids=["fresh", "resume", "rule-permission", "rule-containment", "session-instructions"],
)
async def test_antigravity_startup_rule_is_ready_before_terminal_launch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_guidance: list[tuple[object, ...]],
    external_id: str | None,
    write_failure: str | None,
    session_instructions: str | None,
    latest_instructions: dict[str, str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The real launch composer delivers authored text, image help and memory."""
    from omnigent.harnesses.antigravity_native import bridge
    from omnigent.runner.native import orchestration

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda _cls: fake_home))
    monkeypatch.setattr(bridge, "_BRIDGE_ROOT", tmp_path / "bridges")
    monkeypatch.setenv("RUNNER_SERVER_URL", "http://server.invalid")
    monkeypatch.setattr("omnigent.runner._entry._make_auth_token_factory", lambda: None)
    monkeypatch.setattr(
        "omnigent.harnesses.antigravity_native.launch.build_agy_launch",
        lambda **_kwargs: (["agy"], {}),
    )
    monkeypatch.setattr(
        "omnigent.harnesses.antigravity_native.gateway.wrap_agy_gateway_launch",
        lambda argv, _env: argv,
    )

    async def cancel_reader(_session_id: str) -> None:
        pass

    monkeypatch.setattr(orchestration, "_cancel_auto_forwarder_task", cancel_reader)
    labels = {bridge.ANTIGRAVITY_NATIVE_BRIDGE_ID_LABEL_KEY: "startup-bridge"}
    previous_rule = None
    if write_failure is not None:
        bridge_dir = bridge.bridge_dir_for_bridge_id("startup-bridge")
        bridge.write_agent_instructions(bridge_dir, "Keep previous startup guidance.")
        previous_rule = (
            bridge.agy_gemini_dir(bridge_dir) / "config/rules/omnigent_instructions.md"
        ).read_text(encoding="utf-8")
        error = (
            PermissionError("read-only rules")
            if write_failure == "permission"
            else ValueError("rules outside isolated directory")
        )

        def fail_write(*_args: object) -> None:
            raise error

        monkeypatch.setattr(bridge, "write_agent_instructions", fail_write)
    relays: list[dict[str, object]] = []

    async def relay(_session_id: str, **kwargs: object) -> None:
        relays.append(kwargs)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/sessions/sess"
        return httpx.Response(
            200,
            json={
                "workspace": str(workspace),
                "labels": labels,
                "external_session_id": external_id,
            },
        )

    class LaunchObserved(Exception):
        """Stop at the inert terminal boundary before any process can start."""

    captured: list[str] = []

    class Registry(SessionResourceRegistry):
        async def launch_required_terminal(self, **_kwargs: object) -> None:
            rule = (
                bridge.agy_gemini_dir(bridge.bridge_dir_for_bridge_id("startup-bridge"))
                / "config"
                / "rules"
                / "omnigent_instructions.md"
            )
            captured.append(rule.read_text(encoding="utf-8"))
            raise LaunchObserved

    spec = _spec("Keep the session's authored instructions.")
    if session_instructions:
        latest_instructions["sess"] = session_instructions
    async with httpx.AsyncClient(
        base_url="http://server.invalid", transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(LaunchObserved):
            await orchestration._launch_antigravity(
                orchestration.NativeLaunchContext(
                    session_id="sess",
                    resource_registry=Registry(),
                    publish_event=lambda *_args: None,
                    server_client=client,
                    ensure_comment_relay=relay,
                    agent_spec=spec,
                )
            )

    if write_failure is not None:
        assert captured == [previous_rule]
        assert "Could not write Antigravity startup instructions" in caplog.text
    else:
        assert captured == [
            "---\ntrigger: always_on\n---\n\n"
            f"Keep the session's authored instructions.\n\n{WORKSPACE_IMAGE_INSTRUCTION}"
            "\n\nMEMORY GUIDANCE"
            + (f"\n\n{session_instructions}" if session_instructions else "")
            + "\n"
        ]
    assert memory_guidance == [(client, "sess", spec, workspace)]
    assert relays[0]["session_labels"] == labels


@pytest.mark.asyncio
@pytest.mark.parametrize("resolution_failure", [None, "fetch", "policy", "unexpected"])
async def test_startup_instructions_without_a_spec_ask_the_server_nothing(
    resolution_failure: str | None, caplog: pytest.LogCaptureFixture
) -> None:
    """With no spec there are no memory tools, so the launch makes no memory request."""
    from omnigent.runner._entry import AgentSpecFetchError
    from omnigent.runner.native.orchestration import (
        _antigravity_startup_agent_spec,
        _native_startup_instructions,
    )
    from omnigent.runner.policy import AgentStartPolicyError

    error = {
        "fetch": AgentSpecFetchError("bundle unavailable"),
        "policy": AgentStartPolicyError("startup", "denied"),
        "unexpected": RuntimeError("unexpected resolver failure"),
    }.get(resolution_failure or "")

    async def resolve(session_id: str) -> None:
        assert session_id == "sess"
        if error is not None:
            raise error

    if resolution_failure in ("policy", "unexpected"):
        assert error is not None
        with pytest.raises(type(error)) as raised:
            await _antigravity_startup_agent_spec("sess", resolve)
        assert raised.value is error
        assert "preparing framework guidance" not in caplog.text
        return

    spec = await _antigravity_startup_agent_spec("sess", resolve)
    assert spec is None
    assert ("preparing framework guidance" in caplog.text) is (resolution_failure == "fetch")

    class _NoCalls:
        def __getattr__(self, name: str) -> object:
            raise AssertionError(f"unexpected server call: {name}")

    assert await _native_startup_instructions(
        spec, _NoCalls(), "sess"
    ) == _native_startup_instructions_from_spec(None)


@pytest.mark.asyncio
@pytest.mark.parametrize("instructions", ["  Keep this whitespace.  ", None])
async def test_startup_instructions_without_memory_are_unchanged(
    monkeypatch: pytest.MonkeyPatch, instructions: str | None
) -> None:
    """With memory unavailable the result is the pre-memory value, byte for byte."""
    from omnigent.runner.native.orchestration import _native_startup_instructions

    async def _no_memory(*_args: object, workspace: object = None) -> None:
        return None

    monkeypatch.setattr("omnigent.runner.native.orchestration.memory_startup_guidance", _no_memory)
    spec = _spec(instructions)

    assert await _native_startup_instructions(
        spec, None, "sess"
    ) == _native_startup_instructions_from_spec(spec)


def test_report_instructions_survive_relaunch_and_respect_automation_and_opt_out() -> None:
    from omnigent.runner.native.orchestration import _report_instructions

    registry = SessionResourceRegistry()
    assert _report_instructions(registry, "a") is None
    registry.set_harness_controls("a", True)
    registry.set_execution_source("a", "interactive")
    assert _report_instructions(registry, "a") == COORDINATOR_REPORT
    assert _report_instructions(registry, "b") is None
    registry.set_execution_source("a", "automation")
    assert _report_instructions(registry, "a") is None
    registry.set_execution_source("a", "interactive")
    registry.set_harness_controls("a", None)
    assert _report_instructions(registry, "a") is None


@pytest.mark.parametrize("harness", ["codex", "claude-sdk", "acp"])
def test_report_composed_once_for_turn_snapshot_and_prefix(harness: str) -> None:
    event = {"instructions": "Author", "content": "Task"}
    for _ in range(2):
        add_coordinator_report(event, harness)
    assert event == {"instructions": "Author\n\n" + COORDINATOR_REPORT, "content": "Task"}
    for fragment in (
        "each task",
        "verification",
        "absolute path",
        "exactly three",
        "internal handoffs",
    ):
        assert fragment in COORDINATOR_REPORT


@pytest.mark.parametrize(
    "harness",
    [
        "claude-native",
        "codex-native",
        "opencode-native",
        "pi-native",
        "antigravity-native",
        "devin-native",
    ],
)
def test_report_not_repeated_after_native_startup(harness: str) -> None:
    event = {"content": "Task"}
    add_coordinator_report(event, harness)
    assert event == {"content": "Task"}


def test_report_message_fallback_preserves_stored_input_and_commands() -> None:
    from omnigent.runner.app import _wrap_as_message_event

    body = {"input": [{"type": "input_image"}, {"type": "input_text", "text": "Task"}]}
    event = _wrap_as_message_event(dict(body))
    for _ in range(2):
        add_coordinator_report(event, "cursor-native")
    assert body["input"][1]["text"] == "Task"
    assert isinstance(event["content"], list)
    assert event["content"][0] == body["input"][0]
    assert event["content"][1]["text"] == "[Omnigent] " + COORDINATOR_REPORT + "\n\nTask"
    for content in (
        "/compact",
        [{"type": "input_text", "text": "/help"}],
        [{"type": "tool_result"}],
    ):
        other = {"content": content}
        add_coordinator_report(other, "kimi")
        assert other["content"] == content


def test_report_fallback_handles_only_latest_message_in_history() -> None:
    history = [{"role": "user", "content": "Old"}, {"role": "user", "content": "New"}]
    event = {"content": history}
    add_coordinator_report(event, "kimi")
    assert event["content"][0] == history[0]
    assert event["content"][1]["content"].endswith(COORDINATOR_REPORT + "\n\nNew")
    assert history[1]["content"] == "New"


@pytest.mark.parametrize("kind", ["input_image", "input_file", "input_audio"])
def test_report_fallback_for_attachment_only_turn(kind: str) -> None:
    blocks = [{"type": kind}]
    event = {"content": blocks}
    for _ in range(2):
        add_coordinator_report(event, "cursor-native")
    assert blocks == [{"type": kind}]
    assert event["content"] == [
        *blocks,
        {"type": "input_text", "text": "[Omnigent] " + COORDINATOR_REPORT + "\n\n"},
    ]


@pytest.mark.parametrize("source", ["interactive", "automation"])
async def test_report_in_runner_delivery(source: str) -> None:
    import asyncio
    from uuid import uuid4

    from omnigent.runner import create_runner_app
    from tests.runner.conftest import (
        _FakeProcessManager,
        _ordered_user_texts,
        _runner_client,
        _ScriptedHarnessClient,
        _sse,
    )
    from tests.runner.helpers import NullServerClient

    registry = SessionResourceRegistry()
    sid = uuid4().hex
    registry.set_harness_controls(sid, True)
    registry.set_execution_source(sid, source)
    harness = _ScriptedHarnessClient(
        [
            _sse({"type": "response.created", "response": {"id": "resp_1"}}),
            _sse({"type": "response.completed", "response": {"id": "resp_1"}}),
        ]
    )

    async def resolve(agent_id: str, session_id: str | None = None) -> AgentSpec:
        return AgentSpec(
            spec_version=1,
            name="test-agent",
            executor=ExecutorSpec(type="omnigent", config={"harness": "cursor-native"}),
        )

    app = create_runner_app(
        spec_resolver=resolve,
        process_manager=_FakeProcessManager(harness),  # type: ignore[arg-type]
        resource_registry=registry,
        server_client=NullServerClient(),  # type: ignore[arg-type]
    )
    async with _runner_client(app) as client:
        response = await client.post(
            f"/v1/sessions/{sid}/events",
            json={
                "type": "message",
                "role": "user",
                "model": "test-agent",
                "agent_id": "test-agent",
                "content": [{"type": "input_text", "text": "Task"}],
            },
        )
        assert response.status_code == 202
        async with asyncio.timeout(5):
            while not harness.posted_bodies or app.state.active_turns:
                await asyncio.sleep(0.01)
    (sent,) = _ordered_user_texts(harness.posted_bodies[0])
    assert sent.endswith("Task")
    assert sent.count(COORDINATOR_REPORT) == int(source == "interactive")
    assert sent.count("sys_journal_write_plan") == int(source == "interactive")


@pytest.mark.parametrize("harness", ["claude-sdk", "cursor-native", "pi-native"])
@pytest.mark.parametrize("worker", [None, True, False])
def test_short_record_contract_respects_role_and_delivery(harness, worker) -> None:
    event = {"instructions": "Agent", "content": "Task"}
    for _ in range(2):
        add_coordinator_report(event, harness, journal_worker=worker)
    sent = event["instructions"] + event["content"]
    per_turn = harness != "pi-native"
    assert sent.count("sys_journal_write_note") == int(per_turn and worker is True)
    assert sent.count("sys_journal_write_plan") == int(per_turn and worker is False)
    assert sent.count(COORDINATOR_REPORT) == int(per_turn)


@pytest.mark.parametrize("parts", [False, True])
def test_absolute_path_request_keeps_report_guidance(parts: bool) -> None:
    text = "/home/me/repo/README.md 파일을 수정해"
    event = {"content": [{"type": "input_text", "text": text}] if parts else text}
    add_coordinator_report(event, "kimi", journal_worker=False)
    add_coordinator_report(event, "kimi", journal_worker=False)
    value = event["content"]
    sent = value[0]["text"] if isinstance(value, list) else value
    assert isinstance(sent, str) and sent.endswith(text)
    assert sent.count(COORDINATOR_REPORT) == 1
