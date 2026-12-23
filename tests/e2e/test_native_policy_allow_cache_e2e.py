"""A policy added mid-session reaches native Claude hooks once the allow window ends.

Runs this checkout's server with a 60 s native hook allow window and the
PreToolUse command a Claude-native session installs. The command's shell check
reads the clock with ``date``, so a ``date`` shim on PATH stands in for
waiting out the window.

Run without credentials::

    uv run --no-sync pytest -o addopts='' tests/e2e/test_native_policy_allow_cache_e2e.py -v
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import httpx
import pytest
import yaml

from omnigent.harnesses.claude_native.bridge import (
    build_hook_settings,
    prepare_bridge_dir,
    write_active_session_id,
)
from tests._helpers.live_server import isolated_local_server
from tests._helpers.session import bundle_files, post_session_bundle

_AGENT = {
    "spec_version": 1,
    "name": "allow-cache-e2e",
    "prompt": "Reply briefly.",
    "executor": {"type": "omnigent", "config": {"harness": "claude-native"}},
}

_PRE_TOOL_USE = json.dumps(
    {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "true"}},
    separators=(",", ":"),
)


def _run_policy_hook(command: str, *, path: str, payload: str = _PRE_TOOL_USE) -> str:
    """Run the installed hook command through /bin/sh and return its stdout."""
    result = subprocess.run(
        ["/bin/sh", "-c", command],
        input=payload,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "PATH": path},
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("managed", [True, False])
def test_policy_added_mid_session_respects_native_allow_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, managed: bool
) -> None:
    """A managed hook checks immediately. A policy-free hook caches for at most 60 s."""
    monkeypatch.setattr("omnigent.harnesses.claude_native.bridge._TRUSTED_PARENT", tmp_path)
    monkeypatch.setattr("omnigent.harnesses.claude_native.bridge._BRIDGE_ROOT", tmp_path / "root")
    config = tmp_path / "server.yaml"
    config.write_text(yaml.safe_dump({"native_hook_allow_cache_seconds": 60}), encoding="utf-8")
    with (
        isolated_local_server(
            tmp_path / "server",
            env={"OMNIGENT_FEATURES": "harness_controls" if managed else "-harness_controls"},
            extra_args=["--config", str(config)],
        ) as url,
        httpx.Client(base_url=url, trust_env=False, timeout=30) as client,
    ):
        bundle = bundle_files({"config.yaml": yaml.safe_dump(_AGENT).encode()})
        created = post_session_bundle(client.post, "/v1/sessions", bundle)
        created.raise_for_status()
        session_id = created.json()["session_id"]
        bridge_dir = prepare_bridge_dir(
            session_id, bridge_id="bridge_allow_e2e", workspace=tmp_path
        )
        write_active_session_id(bridge_dir, session_id)
        settings = build_hook_settings(bridge_dir, ap_server_url=url)
        command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        path = os.environ["PATH"]

        # No policies yet: the server allows the call and opens a ~60 s window.
        assert _run_policy_hook(command, path=path) == ""
        expiry = int((bridge_dir / "policy_allow_until").read_text().split()[0])
        window_after_result = None
        if managed:
            assert expiry == 0
            # A result can be policy-free while the next tool call needs review.
            hooks = settings["hooks"]
            assert isinstance(hooks, dict)
            post = hooks["PostToolUse"][-1]["hooks"][0]["command"]
            assert post == command
            payload = json.dumps(
                {
                    "hook_event_name": "PostToolUse",
                    "tool_name": "Bash",
                    "tool_input": {"command": "true"},
                    "tool_response": {"stdout": "ok"},
                },
                separators=(",", ":"),
            )
            assert _run_policy_hook(post, path=path, payload=payload) == ""
            window_after_result = int((bridge_dir / "policy_allow_until").read_text().split()[0])
        else:
            assert 50 < expiry - time.time() <= 60

        # A policy added from outside the agent (web UI or API) denies every tool call.
        added = client.post(
            f"/v1/sessions/{session_id}/policies",
            json={
                "name": "deny_all_tools",
                "type": "python",
                "handler": "omnigent.policies.builtins.safety.max_tool_calls_per_session",
                "factory_params": {"limit": 0},
            },
        )
        added.raise_for_status()

        if managed:
            output = _run_policy_hook(command, path=path)
            assert output, f"next hook skipped after PostToolUse, expiry={window_after_result}"
            assert window_after_result == 0
            denied_now = json.loads(output)
            assert denied_now["hookSpecificOutput"]["permissionDecision"] == "deny"
            assert (
                "Exceeded 0 tool calls"
                in denied_now["hookSpecificOutput"]["permissionDecisionReason"]
            )
            return

        # Inside the window the hook still answers in the shell.
        assert _run_policy_hook(command, path=path) == ""

        # One second after the window: the hook asks the server, which denies.
        clock = tmp_path / "clock"
        clock.mkdir()
        (clock / "date").write_text(f"#!/bin/sh\necho {expiry + 1}\n", encoding="utf-8")
        (clock / "date").chmod(0o755)
        # The hook command pins the PATH it was built with, so the date shim
        # reaches the command only by being on the PATH at build time.
        with monkeypatch.context() as shim:
            shim.setenv("PATH", f"{clock}{os.pathsep}{os.environ['PATH']}")
            after_window = build_hook_settings(bridge_dir, ap_server_url=url)
        command_after = after_window["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        denied = json.loads(_run_policy_hook(command_after, path=path))
        assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"
        assert "Exceeded 0 tool calls" in denied["hookSpecificOutput"]["permissionDecisionReason"]

        # The deny closed the window, so the next hook asks the server at once.
        denied_again = json.loads(_run_policy_hook(command, path=path))
        assert denied_again["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("harness", ["claude-native", "codex-native"])
def test_nested_document_evidence_reaches_the_next_native_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, harness: str
) -> None:
    """Invoke the registered commands, including the session-wide shell cache guard."""
    from omnigent.harnesses.codex_native import bridge as codex
    from omnigent.harnesses.codex_native.app_server import _codex_policy_hooks_settings

    root = tmp_path / "project"
    nested = root / "experiments" / "run"
    nested.mkdir(parents=True)
    guide = root / "guide.md"
    guide.write_text("project guide")
    (nested / guide.name).write_text("wrong guide")
    spec = {
        **_AGENT,
        "executor": {"type": "omnigent", "config": {"harness": harness}},
        "guardrails": {"labels": {"omnigent.required_docs": {"initial": guide.name}}},
    }
    with (
        isolated_local_server(
            tmp_path / "server", env={"OMNIGENT_FEATURES": "harness_controls"}
        ) as url,
        httpx.Client(base_url=url, trust_env=False, timeout=30) as client,
    ):
        created = post_session_bundle(
            client.post,
            "/v1/sessions",
            bundle_files({"config.yaml": yaml.safe_dump(spec).encode()}),
            metadata={"workspace": str(root)},
        )
        assert created.is_success, created.text
        session_id = created.json()["session_id"]
        if harness == "claude-native":
            monkeypatch.setattr(
                "omnigent.harnesses.claude_native.bridge._TRUSTED_PARENT", tmp_path
            )
            monkeypatch.setattr(
                "omnigent.harnesses.claude_native.bridge._BRIDGE_ROOT", tmp_path / "root"
            )
            bridge = prepare_bridge_dir(session_id, bridge_id="bridge_docs", workspace=root)
            write_active_session_id(bridge, session_id)
            settings = build_hook_settings(bridge, ap_server_url=url)
            plan = "EnterPlanMode"
        else:
            monkeypatch.setattr(codex, "_BRIDGE_ROOT", tmp_path / "codex-native")
            bridge = codex.prepare_bridge_dir("bridge_docs")
            codex.write_bridge_state(
                bridge,
                codex.CodexNativeBridgeState(
                    session_id=session_id,
                    socket_path=str(bridge / "app-server.sock"),
                    thread_id="thread_docs",
                    codex_home=str(bridge / "codex-home"),
                ),
            )
            codex.write_policy_hook_config(bridge, ap_server_url=url, ap_auth_headers={})
            settings = _codex_policy_hooks_settings(bridge, None)
            plan = "update_plan"

        def invoke(event: str, name: str, **fields: object) -> str:
            hooks = settings["hooks"]
            assert isinstance(hooks, dict)
            (command,) = (
                hook["command"]
                for group in hooks[event]
                for hook in group["hooks"]
                if "policy_allow_until" in hook["command"]
            )
            payload = {"hook_event_name": event, "tool_name": name, "cwd": str(nested), **fields}
            return _run_policy_hook(command, path=os.environ["PATH"], payload=json.dumps(payload))

        def read(path: str) -> None:
            body = (nested / path).read_text()
            if harness == "claude-native":
                output = invoke(
                    "PostToolUse",
                    "Read",
                    tool_input={"file_path": path},
                    tool_response={"file": {"content": body}},
                )
            else:
                output = invoke(
                    "PostToolUse",
                    "exec_command",
                    tool_input={"cmd": f"cat {path}"},
                    tool_response={"output": body},
                )
            assert output == ""

        def denied() -> None:
            decision = json.loads(invoke("PreToolUse", plan))["hookSpecificOutput"]
            assert decision["permissionDecision"] == "deny"
            assert guide.name in decision["permissionDecisionReason"]

        read(guide.name)
        denied()
        read("../../guide.md")
        assert invoke("PreToolUse", plan) == ""
        guide.write_text("new project guide")
        denied()
