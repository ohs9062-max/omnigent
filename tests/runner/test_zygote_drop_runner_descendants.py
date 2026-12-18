"""A dropped runner's harness descendants end only for a harness stamped with harness controls."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time

import pytest

from omnigent.inner._proc import process_alive
from omnigent.runner._zygote import _ZygoteServer

_STAMP = "OMNIGENT_HARNESS_CONTROLS"
# A stand-in harness that spawns a long-lived child and prints its pid.
_HARNESS = (
    "import subprocess,sys,time;"
    "c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
    "print(c.pid,flush=True);time.sleep(60)"
)


def _drop_with_harness(monkeypatch: pytest.MonkeyPatch, stamp: str):
    # The zygote's own env must not decide: only the target harness's stamp counts.
    monkeypatch.setenv(_STAMP, "1")
    env = {k: v for k, v in os.environ.items() if k != _STAMP}
    if stamp is not None:
        env[_STAMP] = stamp
    daemon, daemon_peer = socket.socketpair()
    runner, runner_peer = socket.socketpair()
    server = _ZygoteServer(daemon)
    harness = subprocess.Popen(
        [sys.executable, "-c", _HARNESS], stdout=subprocess.PIPE, text=True, env=env
    )
    assert harness.stdout is not None
    child_pid = int(harness.stdout.readline())
    server._live.add(harness.pid)
    server._runner_harness_pids[runner.fileno()] = {harness.pid}
    try:
        server._drop_runner(runner)
        deadline = time.monotonic() + 5
        while process_alive(child_pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        return child_pid
    finally:
        harness.kill()
        harness.wait()
        for sock in (daemon, daemon_peer, runner_peer):
            sock.close()


def test_descendants_of_a_dropped_harness_are_terminated_when_gate_applies(monkeypatch) -> None:
    child_pid = _drop_with_harness(monkeypatch, "1")
    try:
        assert not process_alive(child_pid)
    finally:
        if process_alive(child_pid):
            os.kill(child_pid, 9)


def test_descendants_survive_when_harness_is_not_stamped(monkeypatch) -> None:
    child_pid = _drop_with_harness(monkeypatch, "0")
    try:
        assert process_alive(child_pid)
    finally:
        if process_alive(child_pid):
            os.kill(child_pid, 9)


def test_unreadable_target_env_counts_as_unstamped(monkeypatch) -> None:
    import psutil

    def denied(self):
        raise psutil.AccessDenied(self.pid)

    monkeypatch.setattr(psutil.Process, "environ", denied)
    child_pid = _drop_with_harness(monkeypatch, "1")
    try:
        assert process_alive(child_pid)
    finally:
        if process_alive(child_pid):
            os.kill(child_pid, 9)


def test_runner_socket_eof_does_not_prove_runner_exit(monkeypatch) -> None:
    daemon, daemon_peer = socket.socketpair()
    runner, runner_peer = socket.socketpair()
    server = _ZygoteServer(daemon)
    calls = []
    monkeypatch.setattr(server, "_drop_runner", lambda conn, **kwargs: calls.append(kwargs))
    try:
        runner_peer.close()
        assert server._on_readable(runner, "runner")
        assert calls == [{"terminate_descendants": False}]
    finally:
        runner.close()
        daemon.close()
        daemon_peer.close()
