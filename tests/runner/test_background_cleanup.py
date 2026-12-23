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
from omnigent.inner.os_env import OSEnvironment, create_os_environment
from omnigent.runner.resource_registry import SessionResourceRegistry

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell and signals")

_STAMP = "OMNIGENT_HARNESS_CONTROLS"


def _run_background_command(tmp_path: Path) -> tuple[OSEnvironment, int]:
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
        registry.set_harness_controls("s1", True)
        scope = registry.background_scope("s1")
        assert scope is not None
        asyncio.run(registry.note_background(scope, env.take_background()))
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
        registry.set_harness_controls("s1", True)
        scope = registry.background_scope("s1")
        assert scope is not None
        asyncio.run(registry.note_background(scope, env.take_background()))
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
    registry.note_background = AsyncMock()
    args = {"command": "true"} if tool_name == "sys_os_shell" else {"path": "file"}
    result = asyncio.run(
        _execute_os_env_tool(tool_name, args, conversation_id="s1", resource_registry=registry)
    )
    assert "error" not in result
    if expected:
        environment.take_background.assert_called_once_with()
        registry.note_background.assert_awaited_once_with(
            registry.background_scope("s1"), {123: 1.0}
        )
    else:
        environment.take_background.assert_not_called()
        registry.note_background.assert_not_called()


@pytest.mark.skipif(sys.platform != "linux", reason="Linux subreaper")
@pytest.mark.parametrize("managed", [True, False])
async def test_dispatched_script_detaches_then_spawns_after_return(tmp_path, monkeypatch, managed):
    """No runner-wide stamp, no surviving group leader, no inherited command pipes."""
    import shlex

    from omnigent.runner.tool_dispatch import _execute_os_env_tool
    from omnigent.spec.types import AgentSpec

    if managed:
        monkeypatch.delenv(_STAMP, raising=False)
    else:
        monkeypatch.setenv(_STAMP, "1")
    registry = SessionResourceRegistry()
    registry.set_harness_controls("script", managed)
    registry.lease_tool_environment = AsyncMock(return_value=None)
    folder = tmp_path / "src"
    folder.mkdir()
    script = folder / "launch.py"
    script.write_text("""
import os, subprocess, sys, time
from pathlib import Path
folder = Path(__file__).parent
if len(sys.argv) == 1:
    p = subprocess.Popen([sys.executable, __file__, "worker"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    (folder / "worker.pid").write_text(str(p.pid))
else:
    for _ in range(500):
        if (folder / "start").exists():
            break
        time.sleep(0.02)
    else:
        sys.exit(1)
    (folder / "stamp").write_text(os.environ.get("OMNIGENT_HARNESS_CONTROLS", ""))
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"],
                         start_new_session=True)
    (folder / "late.pid").write_text(str(p.pid))
    time.sleep(30)
""")
    pids = []
    try:
        result = await _execute_os_env_tool(
            "sys_os_shell",
            {"command": shlex.join([sys.executable, str(script)])},
            conversation_id="script",
            runner_workspace=tmp_path,
            resource_registry=registry,
            agent_spec=AgentSpec(
                spec_version=1,
                os_env=OSEnvSpec(type="caller_process", sandbox=OSEnvSandboxSpec(type="none")),
            ),
        )
        assert (folder / "worker.pid").exists(), result
        pids.append(int((folder / "worker.pid").read_text()))
        (folder / "start").touch()
        async with asyncio.timeout(5):
            while not (folder / "late.pid").exists() or not (folder / "late.pid").stat().st_size:
                await asyncio.sleep(0.02)
        pids.append(int((folder / "late.pid").read_text()))
        assert (folder / "stamp").read_text() == ("1" if managed else "")
        await registry.cleanup_session("other")
        assert all(process_alive(pid) for pid in pids)
        await registry.cleanup_session("script")
        assert [process_alive(pid) for pid in pids] == [not managed] * 2
    finally:
        for pid in reversed(pids):
            _kill(pid)


def test_reused_parent_does_not_adopt_unrelated_children(monkeypatch):
    from omnigent.inner import _proc

    monkeypatch.setattr(_proc, "process_create_time", lambda pid: 2.0)
    snapshot = Mock()
    monkeypatch.setattr(_proc, "_snapshot_identities", snapshot)
    assert _proc.live_owned_tree({12345: 1.0}) == {}
    snapshot.assert_not_called()


def test_cleanup_refreshes_owned_tree_after_term_grace(monkeypatch):
    from omnigent.inner import _proc
    from omnigent.runner import resource_registry

    monkeypatch.setattr(resource_registry.time, "sleep", lambda _: None)
    monkeypatch.setattr(
        _proc, "live_owned_tree", Mock(side_effect=[{11: 1.0}, {11: 1.0, 12: 2.0}])
    )
    signals = []
    monkeypatch.setattr(
        _proc, "_signal_identities", lambda ids, force: signals.append((set(ids), force))
    )
    assert resource_registry._end_background({11: 1.0}) == [11, 12]
    assert signals == [({11}, False), ({11, 12}, True)]


@pytest.mark.asyncio
@pytest.mark.parametrize("keep", [False, True])
@pytest.mark.parametrize("cancel", [False, True])
async def test_late_shell_uses_closed_session_ownership(tmp_path, monkeypatch, keep, cancel):
    from omnigent.runner.tool_dispatch import _execute_os_env_tool

    registry = SessionResourceRegistry()
    registry.set_harness_controls("s1", True)
    registry.lease_tool_environment = AsyncMock(return_value=None)
    env = create_os_environment(
        OSEnvSpec(type="caller_process", sandbox=OSEnvSandboxSpec(type="none")),
        disposable_shell=True,
        track_background=True,
    )
    assert env is not None
    pid_file = tmp_path / "late.pid"
    running = asyncio.Event()
    release = asyncio.Event()
    shell = env.shell

    async def pause_return(**kwargs):
        result = await shell(**kwargs)
        running.set()
        await release.wait()
        return result

    wrapper = Mock(wraps=env)
    wrapper.shell = pause_return
    monkeypatch.setattr("omnigent.inner.os_env.create_os_environment", lambda *a, **kw: wrapper)
    task = asyncio.create_task(
        _execute_os_env_tool(
            "sys_os_shell",
            {"command": f"sleep 60 > /dev/null 2>&1 & echo $! > {pid_file}"},
            conversation_id="s1",
            resource_registry=registry,
        )
    )
    try:
        await asyncio.wait_for(running.wait(), 10)
        pid = int(pid_file.read_text())
        registry.set_keep_background("s1", keep)
        await registry.cleanup_session("s1")
        assert process_alive(pid)
        registry.set_harness_controls("s1", True)
        registry.set_keep_background("s1", not keep)
        new_scope = registry.background_scope("s1")
        if cancel:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            release.set()
            assert "error" not in await task
        assert new_scope is not None and not new_scope.identities
        assert process_alive(pid) is keep
        await registry.cleanup_session("s1")
        assert process_alive(pid) is keep
        wrapper.close.assert_called_once()
    finally:
        release.set()
        await asyncio.gather(task, return_exceptions=True)
        if pid_file.exists():
            _kill(int(pid_file.read_text()))


@pytest.mark.skipif(sys.platform != "linux", reason="Linux standalone shell")
async def test_cancel_running_shell_after_session_reopens(tmp_path):
    from omnigent.runner.tool_dispatch import _execute_os_env_tool
    from omnigent.spec.types import AgentSpec

    registry = SessionResourceRegistry()
    registry.set_harness_controls("s1", True)
    pid_file = tmp_path / "running.pid"
    task = asyncio.create_task(
        _execute_os_env_tool(
            "sys_os_shell",
            {"command": f"sleep 60 & echo $! > {pid_file}; wait"},
            conversation_id="s1",
            runner_workspace=tmp_path,
            resource_registry=registry,
            agent_spec=AgentSpec(
                spec_version=1,
                os_env=OSEnvSpec(type="caller_process", sandbox=OSEnvSandboxSpec(type="none")),
            ),
        )
    )
    try:
        for _ in range(500):
            if task.done() or (pid_file.exists() and pid_file.read_text().strip()):
                break
            await asyncio.sleep(0.01)
        assert not task.done(), task.result()
        pid = int(pid_file.read_text())
        assert process_alive(pid)
        await registry.cleanup_session("s1")
        registry.set_harness_controls("s1", True)
        scope = registry.background_scope("s1")
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not process_alive(pid)
        assert scope is not None and not scope.identities
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await registry.cleanup_session("s1")
        if pid_file.exists() and pid_file.read_text().strip():
            _kill(int(pid_file.read_text()))
