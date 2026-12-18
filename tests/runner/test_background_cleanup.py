"""Shell background processes end only at session close, and only when stamped (P0-9)."""

from __future__ import annotations

import asyncio
import os
import signal
import sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from omnigent.inner._proc import process_alive
from omnigent.inner.datamodel import OSEnvSandboxSpec, OSEnvSpec
from omnigent.inner.os_env import create_os_environment
from omnigent.runner.resource_registry import SessionResourceRegistry

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell and signals")

_STAMP = "OMNIGENT_HARNESS_CONTROLS"


def _run_background_command(tmp_path: Path) -> tuple[object, int]:
    env = create_os_environment(
        OSEnvSpec(type="caller_process", sandbox=OSEnvSandboxSpec(type="none")),
        disposable_shell=True,
    )
    assert env is not None
    pid_file = tmp_path / "bg.pid"
    command = f"sleep 60 > /dev/null 2>&1 & echo $! > {pid_file}"
    result = asyncio.run(env.shell(command, timeout=10))
    assert result["exit_code"] == 0, result
    return env, int(pid_file.read_text())


def _kill(pid: int) -> None:
    if process_alive(pid):
        os.kill(pid, signal.SIGKILL)


def test_stamped_background_survives_session_and_ends_at_close(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(_STAMP, "1")
    env, pid = _run_background_command(tmp_path)
    try:
        registry = SessionResourceRegistry()
        registry.note_background("s1", env.take_background())
        assert process_alive(pid)  # still running while the session lives
        asyncio.run(registry.cleanup_session("s1"))
        assert not process_alive(pid)
    finally:
        env.close()
        _kill(pid)


def test_unstamped_session_records_and_kills_nothing(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv(_STAMP, raising=False)
    env, pid = _run_background_command(tmp_path)
    try:
        assert env.take_background() == {}
        assert process_alive(pid)
    finally:
        env.close()
        _kill(pid)


def test_keep_background_label_exempts_the_session(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(_STAMP, "1")
    env, pid = _run_background_command(tmp_path)
    try:
        registry = SessionResourceRegistry()
        registry.set_keep_background("s1", True)
        registry.note_background("s1", env.take_background())
        asyncio.run(registry.cleanup_session("s1"))
        assert process_alive(pid)
    finally:
        env.close()
        _kill(pid)


@pytest.mark.parametrize(
    ("stamped", "tool_name", "expected"),
    [
        (True, "sys_os_shell", True),
        (False, "sys_os_shell", False),
        (True, "sys_os_read", False),
        (False, "sys_os_read", False),
    ],
)
def test_dispatch_tracks_only_stamped_shell(monkeypatch, stamped, tool_name, expected) -> None:
    from omnigent.runner.tool_dispatch import _execute_os_env_tool

    environment = Mock()
    environment.shell = AsyncMock(return_value={"exit_code": 0})
    environment.read = AsyncMock(return_value={"content": "file"})
    environment.take_background.return_value = {123: 1.0}
    monkeypatch.setattr(
        "omnigent.inner.os_env.create_os_environment", Mock(return_value=environment)
    )
    registry = SessionResourceRegistry()
    registry.set_harness_controls("s1", stamped)
    registry.lease_tool_environment = AsyncMock(return_value=None)
    registry.note_background = Mock()
    args = {"command": "true"} if tool_name == "sys_os_shell" else {"path": "file"}
    result = asyncio.run(
        _execute_os_env_tool(tool_name, args, conversation_id="s1", resource_registry=registry)
    )
    assert "error" not in result
    if expected:
        environment.take_background.assert_called_once_with()
        registry.note_background.assert_called_once_with("s1", {123: 1.0})
    else:
        environment.take_background.assert_not_called()
        registry.note_background.assert_not_called()
