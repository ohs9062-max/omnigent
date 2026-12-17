"""Stop gate (P0-4/5/6): server reasons and the native Stop hook's block-at-most-twice."""

from __future__ import annotations

from pathlib import Path

import pytest

from omnigent.harnesses.claude_native import hook as claude_hook
from omnigent.policies.builtins.harness_controls import HARNESS_CONTROLS_LABEL_KEY
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.server.session_journal import open_store
from omnigent.server.stop_gate import evaluate_stop_gate
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore

_PLAN = {
    "name": "p",
    "steps": [{"id": "build", "name": "Build"}, {"id": "verify", "name": "Verify"}],
}


def _status(store: SqlAlchemyConversationStore, sid: str, step: str, status: str) -> None:
    text = None if status == "started" else "because"
    open_store(store).append(
        sid,
        "status",
        {"status": status, "text": text},
        idempotency_key=f"{step}-{status}",
        step=step,
    )


def _plan(store: SqlAlchemyConversationStore, sid: str) -> None:
    open_store(store).append(sid, "plan", _PLAN, idempotency_key="plan")


@pytest.fixture()
def on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")


def test_flag_off_never_blocks(conversation_store, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    conv = conversation_store.create_conversation()
    _plan(conversation_store, conv.id)
    assert evaluate_stop_gate(conversation_store, conv) == []


def test_no_plan_no_children_allows(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    assert evaluate_stop_gate(conversation_store, conversation_store.create_conversation()) == []


def test_running_child_blocks(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    child = conversation_store.create_conversation(parent_conversation_id=parent.id)
    conversation_store.set_session_live_status(child.id, "running")
    (reason,) = evaluate_stop_gate(conversation_store, parent)
    assert child.id in reason and "still running" in reason
    conversation_store.set_session_live_status(child.id, "idle")
    assert evaluate_stop_gate(conversation_store, parent) == []


def test_plan_steps_not_done_block_including_failed(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    _plan(conversation_store, conv.id)
    _status(conversation_store, conv.id, "build", "done")
    _status(conversation_store, conv.id, "verify", "failed")
    (reason,) = evaluate_stop_gate(conversation_store, conv)
    assert reason == "plan steps not done: Verify (failed)"
    _status(conversation_store, conv.id, "verify", "done")
    assert evaluate_stop_gate(conversation_store, conv) == []


def test_pending_step_listed(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    _plan(conversation_store, conv.id)
    (reason,) = evaluate_stop_gate(conversation_store, conv)
    assert "Build (pending)" in reason and "Verify (pending)" in reason


def test_opt_out_label_allows_and_child_inherits_root(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    root = conversation_store.create_conversation(labels={HARNESS_CONTROLS_LABEL_KEY: "off"})
    child = conversation_store.create_conversation(parent_conversation_id=root.id)
    _plan(conversation_store, root.id)
    _plan(conversation_store, child.id)
    assert evaluate_stop_gate(conversation_store, root) == []
    assert evaluate_stop_gate(conversation_store, child) == []


def test_evaluation_error_allows(conversation_store, on, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()

    def boom(*_a: object) -> None:
        raise RuntimeError("db down")

    monkeypatch.setattr(conversation_store, "list_child_conversation_ids_by_parent", boom)
    assert evaluate_stop_gate(conversation_store, conv) == []


def test_hook_blocks_twice_then_passes_and_resets(tmp_path: Path, on, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    reasons = ["plan steps not done: Verify (failed)"]
    monkeypatch.setattr(claude_hook, "_stop_gate_reason", lambda _d: reasons[0])
    blocked = claude_hook.stop_gate_output(tmp_path, {"hook_event_name": "Stop"})
    assert blocked == {
        "decision": "block",
        "reason": "Do not stop yet: plan steps not done: Verify (failed)",
    }
    assert claude_hook.stop_gate_output(tmp_path, {}) == blocked
    assert claude_hook.stop_gate_output(tmp_path, {}) is None  # third stop passes
    assert claude_hook.stop_gate_output(tmp_path, {}) == blocked  # new cycle blocks again


def test_hook_new_reason_restarts_count_and_clear_resets(tmp_path: Path, on, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    current = ["a"]
    monkeypatch.setattr(claude_hook, "_stop_gate_reason", lambda _d: current[0])
    claude_hook.stop_gate_output(tmp_path, {})
    claude_hook.stop_gate_output(tmp_path, {})
    current[0] = "b"
    assert claude_hook.stop_gate_output(tmp_path, {}) is not None
    current[0] = ""
    assert claude_hook.stop_gate_output(tmp_path, {}) is None
    assert not (tmp_path / "stop_gate_blocks.json").exists()


def test_hook_error_and_interrupt_pass(tmp_path: Path, on, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    def boom(_d: Path) -> str:
        raise RuntimeError("server down")

    monkeypatch.setattr(claude_hook, "_stop_gate_reason", boom)
    assert claude_hook.stop_gate_output(tmp_path, {}) is None
    assert "not blocking" in capsys.readouterr().err
    monkeypatch.setattr(claude_hook, "_stop_gate_reason", lambda _d: "x")
    assert claude_hook.stop_gate_output(tmp_path, {"is_interrupt": True}) is None


def test_main_stop_emits_block_only_from_gate(tmp_path: Path, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import io

    monkeypatch.setattr(claude_hook, "record_hook_payload", lambda *a, **k: None)
    monkeypatch.setattr(
        claude_hook, "stop_gate_output", lambda *_a: {"decision": "block", "reason": "r"}
    )
    monkeypatch.setattr("sys.stdin", io.StringIO('{"hook_event_name": "Stop"}'))
    assert claude_hook.main(["--bridge-dir", str(tmp_path)]) == 0
    assert '"decision": "block"' in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO('{"hook_event_name": "UserPromptSubmit"}'))
    assert claude_hook.main(["--bridge-dir", str(tmp_path)]) == 0
    assert capsys.readouterr().out == ""


def test_hook_flag_off_makes_no_server_request(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """With the flag off in the hook process, Stop asks the server nothing."""
    monkeypatch.delenv(FEATURES_ENV_VAR, raising=False)
    calls: list[object] = []
    monkeypatch.setattr(claude_hook, "_stop_gate_reason", lambda d: calls.append(d) or "x")
    assert claude_hook.stop_gate_output(tmp_path, {"hook_event_name": "Stop"}) is None
    assert calls == []
