"""Stop gate (P0-4/5/6): server reasons and the native Stop hook's block-at-most-twice."""

from __future__ import annotations

from pathlib import Path

import pytest

from omnigent.errors import OmnigentError
from omnigent.harnesses.claude_native import hook as claude_hook
from omnigent.policies.builtins.harness_controls import HARNESS_CONTROLS_LABEL_KEY
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.server.session_journal import open_store
from omnigent.server.stop_gate import (
    COMPLETION_LABEL,
    STOP_GATE_LABEL,
    evaluate_stop_gate,
    refuse_duplicate_running_child,
)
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


@pytest.fixture()
def stamped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OMNIGENT_HARNESS_CONTROLS", "1")


def test_flag_off_never_blocks(conversation_store, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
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


def test_hook_blocks_with_server_reason_and_passes_when_none(  # type: ignore[no-untyped-def]
    tmp_path: Path, stamped, monkeypatch
) -> None:
    reasons: list[str | None] = ["plan steps not done: Verify (failed)", None]
    monkeypatch.setattr(claude_hook, "_stop_gate_reason", lambda _d: reasons.pop(0))
    assert claude_hook.stop_gate_output(tmp_path, {"hook_event_name": "Stop"}) == {
        "decision": "block",
        "reason": "Do not stop yet: plan steps not done: Verify (failed)",
    }
    assert claude_hook.stop_gate_output(tmp_path, {}) is None
    assert not list(tmp_path.iterdir())  # the count lives on the server, not in a file


def _labels(store, sid: str) -> dict[str, str]:  # type: ignore[no-untyped-def]
    return store.get_labels(sid, (STOP_GATE_LABEL, COMPLETION_LABEL))


def test_cap_then_unresolved_label_then_clean_pass_removes_it(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    _plan(conversation_store, conv.id)
    first = evaluate_stop_gate(conversation_store, conv)
    assert first and _labels(conversation_store, conv.id)[STOP_GATE_LABEL].endswith(":1")
    assert evaluate_stop_gate(conversation_store, conv) == first
    assert _labels(conversation_store, conv.id)[STOP_GATE_LABEL].endswith(":2")
    assert evaluate_stop_gate(conversation_store, conv) == []  # third stop passes
    labels = _labels(conversation_store, conv.id)
    assert labels[STOP_GATE_LABEL].endswith(":2")
    assert evaluate_stop_gate(conversation_store, conv) == []
    assert labels[COMPLETION_LABEL].startswith("unresolved: plan steps not done")
    _status(conversation_store, conv.id, "build", "done")
    _status(conversation_store, conv.id, "verify", "done")
    assert evaluate_stop_gate(conversation_store, conv) == []
    assert _labels(conversation_store, conv.id) == {}
    assert evaluate_stop_gate(conversation_store, conv) == []  # nothing to clear, no error


def test_new_reason_restarts_count(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    _plan(conversation_store, conv.id)
    evaluate_stop_gate(conversation_store, conv)
    evaluate_stop_gate(conversation_store, conv)
    _status(conversation_store, conv.id, "build", "done")  # reason text changes
    assert evaluate_stop_gate(conversation_store, conv)
    assert _labels(conversation_store, conv.id)[STOP_GATE_LABEL].endswith(":1")


def test_evaluation_error_marks_unresolved(conversation_store, on, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    monkeypatch.setattr(
        conversation_store, "list_child_conversation_ids_by_parent", lambda *_a: 1 / 0
    )
    assert evaluate_stop_gate(conversation_store, conv) == []
    assert _labels(conversation_store, conv.id)[COMPLETION_LABEL] == "unresolved: gate error"


def test_flag_off_does_no_query_and_no_label_write(conversation_store, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    for name in ("get_conversation", "get_labels", "set_labels", "delete_label"):
        monkeypatch.setattr(conversation_store, name, lambda *_a, **_k: pytest.fail("touched"))
    monkeypatch.setattr(
        "omnigent.server.stop_gate.open_store", lambda *_a: pytest.fail("journal touched")
    )
    assert evaluate_stop_gate(conversation_store, conv) == []


def _dispatch(store, parent: str, child: str, title: str = "work") -> None:  # type: ignore[no-untyped-def]
    open_store(store).append(
        parent, "dispatch", {"child": child, "agent": "w", "title": title}, idempotency_key=child
    )


def test_no_plan_blocks_only_with_dispatch(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    assert evaluate_stop_gate(conversation_store, parent) == []
    _dispatch(conversation_store, parent.id, "c1")
    assert evaluate_stop_gate(conversation_store, parent) == [
        "record a plan (with a verification step) before finishing"
    ]


def test_dispatch_with_plan_lacking_verification_blocks(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    _dispatch(conversation_store, parent.id, "c1")
    plan = {"name": "p", "steps": [{"id": "build", "name": "Build"}]}
    open_store(conversation_store).append(parent.id, "plan", plan, idempotency_key="plan")
    _status(conversation_store, parent.id, "build", "done")
    (reason,) = evaluate_stop_gate(conversation_store, parent)
    assert "no verification step" in reason


def test_dispatch_with_verification_step_passes_and_no_dispatch_not_required(  # type: ignore[no-untyped-def]
    conversation_store, on
) -> None:
    parent = conversation_store.create_conversation()
    _dispatch(conversation_store, parent.id, "c1")
    _plan(conversation_store, parent.id)  # has a "Verify" step
    _status(conversation_store, parent.id, "build", "done")
    _status(conversation_store, parent.id, "verify", "done")
    assert evaluate_stop_gate(conversation_store, parent) == []
    solo = conversation_store.create_conversation()
    open_store(conversation_store).append(
        solo.id,
        "plan",
        {"name": "p", "steps": [{"id": "build", "name": "Build"}]},
        idempotency_key="plan",
    )
    _status(conversation_store, solo.id, "build", "done")
    assert evaluate_stop_gate(conversation_store, solo) == []


def test_duplicate_running_child_refused_then_allowed_after_finish(  # type: ignore[no-untyped-def]
    conversation_store, on
) -> None:
    parent = conversation_store.create_conversation()
    child = conversation_store.create_conversation(
        parent_conversation_id=parent.id, title="job", sub_agent_name="w"
    )
    conversation_store.set_session_live_status(child.id, "running")
    with pytest.raises(OmnigentError, match="already running"):
        refuse_duplicate_running_child(conversation_store, parent, "w", "job")
    refuse_duplicate_running_child(conversation_store, parent, "w", "")  # no title: skipped
    refuse_duplicate_running_child(conversation_store, parent, "other", "job")
    refuse_duplicate_running_child(conversation_store, parent, "w", "other title")
    conversation_store.set_session_live_status(child.id, "idle")
    refuse_duplicate_running_child(conversation_store, parent, "w", "job")


def test_duplicate_check_is_off_with_flag_off_or_opt_out(conversation_store, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    child = conversation_store.create_conversation(
        parent_conversation_id=parent.id, title="job", sub_agent_name="w"
    )
    conversation_store.set_session_live_status(child.id, "running")
    monkeypatch.setenv(FEATURES_ENV_VAR, "-harness_controls")
    refuse_duplicate_running_child(conversation_store, parent, "w", "job")
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")
    conversation_store.set_labels(parent.id, {HARNESS_CONTROLS_LABEL_KEY: "off"})
    opted_out = conversation_store.get_conversation(parent.id)
    refuse_duplicate_running_child(conversation_store, opted_out, "w", "job")


def test_hook_error_and_interrupt_pass(tmp_path: Path, stamped, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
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
    """Without the server's stamp in the hook process, Stop asks the server nothing."""
    monkeypatch.setenv(FEATURES_ENV_VAR, "harness_controls")  # own flags no longer matter
    monkeypatch.delenv("OMNIGENT_HARNESS_CONTROLS", raising=False)
    calls: list[object] = []
    monkeypatch.setattr(claude_hook, "_stop_gate_reason", lambda d: calls.append(d) or "x")
    assert claude_hook.stop_gate_output(tmp_path, {"hook_event_name": "Stop"}) is None
    assert calls == []
