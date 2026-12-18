"""Startup orphan cleanup also ends the descendants of the orphaned runners (P0-10)."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys

import pytest

from omnigent.inner._proc import process_alive
from omnigent.runtime.harnesses import process_manager

# A dummy runner that spawns a long-lived child and prints its pid.
_RUNNER = (
    "import subprocess,sys,time;"
    "c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
    "print(c.pid,flush=True);time.sleep(60)"
)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_orphan_sweep_kills_runner_descendants(tmp_path, monkeypatch) -> None:
    (tmp_path / "conv-x.sock").touch()
    runner = subprocess.Popen([sys.executable, "-c", _RUNNER], stdout=subprocess.PIPE, text=True)
    assert runner.stdout is not None
    child = int(runner.stdout.readline())

    async def holders(_path):
        return [runner.pid]

    monkeypatch.setattr(process_manager, "_pids_holding_socket", holders)
    monkeypatch.setattr(process_manager, "_ORPHAN_SIGTERM_GRACE_S", 0.2)
    try:
        asyncio.run(process_manager._kill_orphan_runners(tmp_path))
        runner.wait(timeout=5)
        assert not process_alive(child)
    finally:
        runner.kill()
        runner.wait()
        if process_alive(child):
            os.kill(child, 9)


def test_orphan_descendants_exclude_current_process_and_ancestors() -> None:
    assert (
        process_manager._orphan_descendants(os.getppid())
        .keys()
        .isdisjoint({os.getpid(), os.getppid()})
    )
