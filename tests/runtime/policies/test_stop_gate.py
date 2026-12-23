"""Stop gate (P0-4/5/6): server reasons and the native Stop hook's block-at-most-twice."""

from __future__ import annotations

from pathlib import Path

import pytest

from omnigent.entities.session_journal import VERDICT_STATUS
from omnigent.errors import OmnigentError
from omnigent.harnesses.claude_native import hook as claude_hook
from omnigent.policies.builtins.harness_controls import HARNESS_CONTROLS_LABEL_KEY
from omnigent.server.feature_flags import FEATURES_ENV_VAR
from omnigent.server.session_journal import open_store as open_journal
from omnigent.server.stop_gate import (
    COMPLETION_LABEL,
    STOP_GATE_LABEL,
    evaluate_stop_gate,
    refuse_duplicate_running_child,
)
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore
from omnigent.stores.session_journal_store import SessionJournalStore

_PLAN = {
    "name": "p",
    "steps": [{"id": "build", "name": "Build"}, {"id": "verify", "name": "Verify"}],
}


def open_store(store: object) -> SessionJournalStore:
    journal = open_journal(store)
    assert journal is not None
    return journal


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
    assert "needs_input" in reason and "if tools are permitted" in reason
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
    assert evaluate_stop_gate(conversation_store, conv) == []  # initial plus one correction
    labels = _labels(conversation_store, conv.id)
    assert labels[STOP_GATE_LABEL].endswith(":1")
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


def _returned(store, parent: str, child: str, status: str = "completed", n: int = 1) -> None:  # type: ignore[no-untyped-def]
    open_store(store).append(
        parent,
        "dispatch_result",
        {"child": child, "status": status},
        idempotency_key=f"{child}-r{n}",
    )


def _verdict(  # type: ignore[no-untyped-def]
    store, sid: str, verdict: str, verifier: str | None = None, step: str = "verify", n: int = 1
) -> None:
    content = {"status": VERDICT_STATUS[verdict], "text": "because", "verdict": verdict}
    if verifier is not None:
        content["verifier"] = verifier
    open_store(store).append(sid, "status", content, idempotency_key=f"{step}-v{n}", step=step)


_WORKER, _CHECKER = "a" * 32, "b" * 32


def _worked(store) -> str:  # type: ignore[no-untyped-def]
    """A session with a plan whose worker returned and whose build step is done."""
    sid = store.create_conversation().id
    _plan(store, sid)
    _dispatch(store, sid, _WORKER, "Build it")
    _returned(store, sid, _WORKER)
    _status(store, sid, "build", "done")
    return sid


def _checked(store) -> str:  # type: ignore[no-untyped-def]
    """Like :func:`_worked`, with a second child that finished checking the work."""
    sid = _worked(store)
    _dispatch(store, sid, _CHECKER, "Check it")
    _returned(store, sid, _CHECKER)
    return sid


def _stop(store, sid: str) -> list[str]:  # type: ignore[no-untyped-def]
    return evaluate_stop_gate(store, store.get_conversation(sid))


def test_undelegated_work_needs_no_verification(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    solo = conversation_store.create_conversation()
    plan = {"name": "p", "steps": [{"id": "build", "name": "Build"}]}
    open_store(conversation_store).append(solo.id, "plan", plan, idempotency_key="plan")
    _status(conversation_store, solo.id, "build", "done")
    assert evaluate_stop_gate(conversation_store, solo) == []
    assert _labels(conversation_store, solo.id) == {}


def test_done_verification_without_verdict_blocks_and_says_how(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = _worked(conversation_store)
    _status(conversation_store, sid, "verify", "done")
    (reason,) = _stop(conversation_store, sid)
    assert "done without a verdict" in reason and "verdict 'passed'" in reason
    assert f"{_WORKER} (Build it)" in reason


@pytest.mark.parametrize("verifier", [_CHECKER, _CHECKER[:8], "Check it"])
def test_independent_check_passes_and_is_recorded(conversation_store, on, verifier: str) -> None:  # type: ignore[no-untyped-def]
    sid = _checked(conversation_store)
    _verdict(conversation_store, sid, "passed", verifier)
    assert _stop(conversation_store, sid) == []
    assert _labels(conversation_store, sid) == {COMPLETION_LABEL: f"verified: {_CHECKER}"}


def test_unchanged_outcome_is_not_written_again(conversation_store, on, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    sid = _checked(conversation_store)
    _verdict(conversation_store, sid, "passed", _CHECKER)
    assert _stop(conversation_store, sid) == []
    monkeypatch.setattr(conversation_store, "set_labels", lambda *_a: pytest.fail("rewritten"))
    assert _stop(conversation_store, sid) == []


@pytest.mark.parametrize("verifier", ["c" * 32, _CHECKER[:7], "Check"])
def test_unknown_verifier_blocks(conversation_store, on, verifier: str) -> None:  # type: ignore[no-untyped-def]
    sid = _checked(conversation_store)
    _verdict(conversation_store, sid, "passed", verifier)
    (reason,) = _stop(conversation_store, sid)
    assert "is not a sub-agent of this session" in reason


def test_only_worker_cannot_verify_itself(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = _worked(conversation_store)
    _verdict(conversation_store, sid, "passed", _WORKER)
    (reason,) = _stop(conversation_store, sid)
    assert "started before any work was done" in reason


def test_check_of_the_coordinators_own_work_counts(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = conversation_store.create_conversation().id
    _plan(conversation_store, sid)
    _status(conversation_store, sid, "build", "done")
    _dispatch(conversation_store, sid, _CHECKER, "Check it")
    _returned(conversation_store, sid, _CHECKER)
    _verdict(conversation_store, sid, "passed", _CHECKER)
    assert _stop(conversation_store, sid) == []


def test_only_the_steps_it_depends_on_count_as_checked_work(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = conversation_store.create_conversation().id
    steps = [
        {"id": "read", "name": "Read"},
        {"id": "build", "name": "Build"},
        {"id": "verify", "name": "Verify", "depends_on": ["build"]},
    ]
    open_store(conversation_store).append(
        sid, "plan", {"name": "p", "steps": steps}, idempotency_key="plan"
    )
    _status(conversation_store, sid, "read", "done")
    _dispatch(conversation_store, sid, _CHECKER)
    _returned(conversation_store, sid, _CHECKER)
    _status(conversation_store, sid, "build", "done")
    _verdict(conversation_store, sid, "passed", _CHECKER)
    (reason,) = _stop(conversation_store, sid)
    assert "started before any work was done" in reason


@pytest.mark.parametrize("status", [None, "failed", "cancelled"])
def test_verifier_that_did_not_complete_blocks(conversation_store, on, status) -> None:  # type: ignore[no-untyped-def]
    sid = _worked(conversation_store)
    _dispatch(conversation_store, sid, _CHECKER)
    if status:
        _returned(conversation_store, sid, _CHECKER, status)
    _verdict(conversation_store, sid, "passed", _CHECKER)
    (reason,) = _stop(conversation_store, sid)
    assert f"did not complete ({status or 'no result yet'})" in reason


def test_work_after_the_check_makes_it_stale_until_checked_again(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = _checked(conversation_store)
    _verdict(conversation_store, sid, "passed", _CHECKER)
    _returned(conversation_store, sid, _WORKER, n=2)
    (reason,) = _stop(conversation_store, sid)
    assert "other work came back after" in reason
    _returned(conversation_store, sid, _CHECKER, n=2)  # the resumed verifier looked again
    assert "verify the latest" in _stop(conversation_store, sid)[0]
    _verdict(conversation_store, sid, "passed", _CHECKER, n=2)
    assert _stop(conversation_store, sid) == []


def test_waived_passes_but_is_recorded_as_waived(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = _worked(conversation_store)
    _verdict(conversation_store, sid, "waived")
    assert _stop(conversation_store, sid) == []
    assert _labels(conversation_store, sid) == {COMPLETION_LABEL: "waived: because"}


@pytest.mark.parametrize("verdict", ["failed", "unverified"])
def test_failed_and_unverified_keep_the_step_open(conversation_store, on, verdict: str) -> None:  # type: ignore[no-untyped-def]
    sid = _checked(conversation_store)
    _verdict(conversation_store, sid, verdict, _CHECKER)
    assert _stop(conversation_store, sid) == [f"plan steps not done: Verify ({verdict})"]
    assert _stop(conversation_store, sid) == []
    label = _labels(conversation_store, sid)[COMPLETION_LABEL]
    assert label == f"unresolved: plan steps not done: Verify ({verdict})"


def test_verdict_marks_a_verification_step_whatever_its_name(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    sid = conversation_store.create_conversation().id
    steps = [{"id": "build", "name": "Build"}, {"id": "audit", "name": "Audit"}]
    open_store(conversation_store).append(
        sid, "plan", {"name": "p", "steps": steps}, idempotency_key="plan"
    )
    _dispatch(conversation_store, sid, _WORKER)
    _returned(conversation_store, sid, _WORKER)
    _status(conversation_store, sid, "build", "done")
    _dispatch(conversation_store, sid, _CHECKER)
    _returned(conversation_store, sid, _CHECKER)
    _verdict(conversation_store, sid, "passed", _CHECKER, step="audit")
    assert _stop(conversation_store, sid) == []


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


def test_dispatch_is_scoped_to_run_and_survives_replanning(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    journal = open_store(conversation_store)
    _dispatch(conversation_store, parent.id, "prior")
    assert journal is not None
    plan = {"name": "new", "steps": [{"id": "build", "name": "Build"}]}
    journal.append(parent.id, "plan", plan, workflow_id="b" * 32, idempotency_key="new")
    _status(conversation_store, parent.id, "build", "done")
    assert evaluate_stop_gate(conversation_store, parent) == []
    _dispatch(conversation_store, parent.id, "current")
    journal.append(parent.id, "plan", plan, idempotency_key="replan")
    (reason,) = evaluate_stop_gate(conversation_store, parent)
    assert "no verification step" in reason


@pytest.mark.parametrize("step_id", ["verify", "verification", "unverified"])
def test_explicit_verification_id_with_localized_name(  # type: ignore[no-untyped-def]
    conversation_store, on, step_id: str
) -> None:
    parent = conversation_store.create_conversation()
    journal = open_store(conversation_store)
    plan = {"name": "W9", "steps": [{"id": step_id, "name": "결과를 코드와 대조"}]}
    journal.append(parent.id, "plan", plan, idempotency_key="plan")
    _dispatch(conversation_store, parent.id, "child")
    assert any("pending" in reason for reason in evaluate_stop_gate(conversation_store, parent))
    _status(conversation_store, parent.id, step_id, "done")
    reasons = evaluate_stop_gate(conversation_store, parent)
    if step_id == "unverified":
        assert len(reasons) == 1 and "no verification step" in reasons[0]
    else:
        assert len(reasons) == 1 and "done without a verdict" in reasons[0]


def test_completed_verification_cannot_cover_a_later_dispatch(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    _plan(conversation_store, parent.id)
    _dispatch(conversation_store, parent.id, "first")
    _status(conversation_store, parent.id, "build", "done")
    _verdict(conversation_store, parent.id, "waived")
    assert not evaluate_stop_gate(conversation_store, parent)
    _dispatch(conversation_store, parent.id, "second")
    (reason,) = evaluate_stop_gate(conversation_store, parent)
    assert "verify the latest delegation" in reason
    journal = open_store(conversation_store)
    assert journal is not None
    journal.append(
        parent.id,
        "status",
        {"status": "done", "verdict": "waived", "text": "checked the second output"},
        idempotency_key="verify-second",
        step="verify",
    )
    assert not evaluate_stop_gate(conversation_store, parent)


def test_required_input_yields_without_completing_dependent_steps(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    journal = open_store(conversation_store)
    assert journal is not None
    plan = {
        "name": "release",
        "steps": [
            {"id": "approval", "name": "Approval"},
            {"id": "release", "name": "Release", "depends_on": ["approval"]},
            {"id": "verify", "name": "Verify", "depends_on": ["release"]},
        ],
    }
    journal.append(conv.id, "plan", plan, idempotency_key="plan")
    assert evaluate_stop_gate(conversation_store, conv)
    _status(conversation_store, conv.id, "approval", "needs_input")
    assert not evaluate_stop_gate(conversation_store, conv)
    labels = _labels(conversation_store, conv.id)
    assert STOP_GATE_LABEL not in labels
    assert labels[COMPLETION_LABEL].startswith("unresolved:")
    _status(conversation_store, conv.id, "approval", "done")
    assert evaluate_stop_gate(conversation_store, conv)
    assert COMPLETION_LABEL not in _labels(conversation_store, conv.id)
    _status(conversation_store, conv.id, "release", "done")
    _status(conversation_store, conv.id, "verify", "done")
    assert not evaluate_stop_gate(conversation_store, conv)
    assert not _labels(conversation_store, conv.id)


@pytest.mark.parametrize("other", ["pending", "started", "failed"])
def test_required_input_does_not_hide_independent_work(conversation_store, on, other: str) -> None:  # type: ignore[no-untyped-def]
    conv = conversation_store.create_conversation()
    _plan(conversation_store, conv.id)
    _status(conversation_store, conv.id, "build", "needs_input")
    if other != "pending":
        _status(conversation_store, conv.id, "verify", other)
    assert evaluate_stop_gate(conversation_store, conv)


def test_new_dispatch_with_same_reason_gets_its_own_correction(conversation_store, on) -> None:  # type: ignore[no-untyped-def]
    parent = conversation_store.create_conversation()
    for child in ("first", "next"):
        _dispatch(conversation_store, parent.id, child)
        assert evaluate_stop_gate(conversation_store, parent)
        assert COMPLETION_LABEL not in _labels(conversation_store, parent.id)
        assert not evaluate_stop_gate(conversation_store, parent)
        assert _labels(conversation_store, parent.id)[COMPLETION_LABEL].startswith("unresolved:")


@pytest.mark.asyncio
async def test_late_result_requires_verification_after_delivery(
    conversation_store: SqlAlchemyConversationStore, on: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    from omnigent.server.subagent_activity import record_subagent_activity

    monkeypatch.setattr("omnigent.server.subagent_activity.session_stream.publish", Mock())
    store = conversation_store
    parent = store.create_conversation()
    _plan(store, parent.id)
    slow, fast = [
        store.create_conversation(parent_conversation_id=parent.id, title=title)
        for title in ("slow", "fast")
    ]
    for child in (slow, fast):
        await record_subagent_activity(child.id, "delegated", store)
    await record_subagent_activity(
        fast.id, "returned", store, status="completed", turn_id="result"
    )
    _status(store, parent.id, "build", "done")
    _verdict(store, parent.id, "waived")
    await record_subagent_activity(
        slow.id, "returned", store, status="completed", turn_id="result"
    )
    assert any("verify the latest" in r for r in evaluate_stop_gate(store, parent))
    journal = open_store(store)
    assert journal is not None
    journal.append(
        parent.id,
        "status",
        {"status": "done", "verdict": "waived", "text": "checked both results"},
        step="verify",
        idempotency_key="both",
    )
    await record_subagent_activity(
        slow.id, "returned", store, status="completed", turn_id="result"
    )
    assert not evaluate_stop_gate(store, parent)


@pytest.mark.parametrize(
    "change",
    [
        "same",
        "edited",
        "deleted",
        "outside",
        "remote",
        "remote_host",
        "redispatch",
        "new_goal",
        "new_dependency_goal",
        "no_files_goal",
        "late_attempt",
    ],
)
def test_bound_verifier(
    conversation_store: SqlAlchemyConversationStore,
    on: None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    from omnigent.entities import MessageData, NewConversationItem
    from omnigent.server.subagent_activity import (
        RequirementPin,
        latest_request_version,
        record_child_dispatch,
    )

    monkeypatch.setenv("OMNIGENT_LOCAL_SINGLE_USER", "0" if change == "remote" else "1")
    target = tmp_path / "out.txt"
    if change == "outside":
        target.symlink_to(Path(__file__).resolve())
    else:
        target.write_text("one")
    store = conversation_store
    if change == "remote_host":
        monkeypatch.setattr("omnigent.host.identity.load_host_identity_if_present", lambda: None)
    parent = store.create_conversation(
        workspace=str(tmp_path), host_id="a" * 32 if change == "remote_host" else None
    )
    sid = parent.id
    checker = store.create_conversation(parent_conversation_id=sid)
    journal = open_store(store)
    assert journal is not None
    plan = {
        "name": "build",
        "steps": [
            {"id": "build", "name": "Build"},
            {
                "id": "verify",
                "name": "Verify",
                "verify_files": ["out.txt"],
                "depends_on": ["build"],
            },
        ],
    }
    if change == "no_files_goal":
        plan["steps"][1].pop("verify_files")
    journal.append(sid, "plan", plan, idempotency_key="plan")
    _status(store, sid, "build", "done")

    def post(text: str) -> None:
        store.append(
            sid,
            [
                NewConversationItem(
                    type="message",
                    response_id=text,
                    data=MessageData(role="user", content=[{"type": "input_text", "text": text}]),
                )
            ],
        )

    post("build")
    request = latest_request_version(store, sid)
    assert request
    pin = RequirementPin("a" * 64, request)
    record_child_dispatch(store, checker, "first", pin)

    def returned(key: str) -> None:
        journal.append(
            sid,
            "dispatch_result",
            {"status": "completed", "child": checker.id, "dispatch_id": key},
            idempotency_key="result-" + key,
        )

    returned("first")
    _verdict(store, sid, "passed", checker.id)
    if change in ("remote", "remote_host", "outside"):
        assert "versions unavailable" in _stop(store, sid)[0]
        return
    assert _stop(store, sid) == []
    assert _labels(store, sid)[COMPLETION_LABEL].startswith("verified:")
    if change in ("new_goal", "new_dependency_goal", "no_files_goal"):
        plan["steps"][int(change != "new_dependency_goal")]["goal"] = "require a different output"
        journal.append(sid, "plan", plan, idempotency_key="changed-plan")
        _verdict(store, sid, "passed", checker.id, n=2)
        assert "scope changed" in _stop(store, sid)[0]
        return
    if change == "late_attempt":
        from omnigent.server.subagent_activity import record_child_attempt

        record_child_dispatch(store, checker, "second", pin)
        record_child_attempt(store, checker.id, "second", "current")
        journal.append(
            sid,
            "dispatch_result",
            {
                "status": "completed",
                "child": checker.id,
                "dispatch_id": "second",
                "response_id": "current",
                "disposition": "current",
            },
            idempotency_key="current-result",
        )
        _verdict(store, sid, "passed", checker.id, n=2)
        record_child_attempt(store, checker.id, "first", "late")
        journal.append(
            sid,
            "dispatch_result",
            {
                "status": "failed",
                "child": checker.id,
                "dispatch_id": "first",
                "response_id": "late",
                "disposition": "superseded",
            },
            idempotency_key="delayed-result",
        )
        assert _stop(store, sid) == []
        record_child_attempt(store, checker.id, "second", "retry")
        _verdict(store, sid, "passed", checker.id, n=3)
        assert "no current result" in _stop(store, sid)[0]
        return
    if change == "same":
        (tmp_path / "unrelated").write_text("ok")
        assert _stop(store, sid) == []
        post("rebuild")
        assert "no current result" in _stop(store, sid)[0]
        return
    if change == "deleted":
        target.unlink()
    else:
        target.write_text("two")
    (reason,) = _stop(store, sid)
    assert ("versions unavailable" if change == "deleted" else "files changed") in reason
    assert COMPLETION_LABEL not in _labels(store, sid)
    if change == "redispatch":
        record_child_dispatch(store, checker, "second", pin)
        returned("second")
        _verdict(store, sid, "passed", checker.id, n=2)
        assert _stop(store, sid) == []
        assert _labels(store, sid)[COMPLETION_LABEL].startswith("verified:")
    else:
        assert _stop(store, sid) == []
        assert _labels(store, sid)[COMPLETION_LABEL].startswith("unresolved:")


@pytest.mark.parametrize(
    "files", [["../a"], ["/a"], [], "file", ["a/./b"], [str(i) for i in range(65)]]
)
def test_invalid_verification_targets(files: object) -> None:
    from omnigent.entities.session_journal import InvalidJournalEntryError, normalize_plan

    with pytest.raises(InvalidJournalEntryError, match="verify_files"):
        normalize_plan([{"id": "verify", "name": "Verify", "verify_files": files}], name="p")


def test_previous_verification_result_cannot_cover_new_attempt(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    sid = _checked(conversation_store)
    journal = open_store(conversation_store)
    assert journal
    journal.append(sid, "dispatch", {"child": _CHECKER}, idempotency_key="retry")
    _verdict(conversation_store, sid, "passed", _CHECKER)
    assert "no current result" in _stop(conversation_store, sid)[0]


def test_invalid_verifier_cannot_hide_later_work(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    store = conversation_store
    sid = store.create_conversation().id
    journal = open_store(store)
    assert journal
    steps = [{"id": name, "name": name} for name in ("build", "verify", "audit")]
    journal.append(sid, "plan", {"name": "p", "steps": steps}, idempotency_key="plan")
    _dispatch(store, sid, _WORKER)
    _status(store, sid, "build", "done")
    _dispatch(store, sid, _CHECKER)
    _returned(store, sid, _CHECKER)
    _returned(store, sid, _WORKER)
    _verdict(store, sid, "passed", _CHECKER)
    _verdict(store, sid, "passed", _WORKER, step="audit")
    assert "started before any work" in _stop(store, sid)[0]


def test_max_plan_versions_follow_only_transitive_dependencies(
    conversation_store: SqlAlchemyConversationStore,
) -> None:
    from omnigent.entities.session_journal import PLAN_MAX_STEPS, normalize_dispatch
    from omnigent.server.verification_files import snapshot

    parent = conversation_store.create_conversation()
    steps = [
        {
            "id": f"s{i}",
            "name": f"Stage {i}",
            "depends_on": [f"s{i - 1}"] if i > 1 else [],
        }
        for i in range(PLAN_MAX_STEPS)
    ]
    versions = snapshot(parent, steps)
    assert len(versions) == PLAN_MAX_STEPS
    entry = normalize_dispatch("dispatch", {"child": "worker", "file_versions": versions})
    assert entry["file_versions"] == versions
    steps[0]["goal"] = "change an unrelated task"
    unrelated = snapshot(parent, steps[::-1])
    assert {key for key in versions if versions[key] != unrelated[key]} == {"s0"}
    steps[1]["goal"] = "change the first prerequisite"
    changed = snapshot(parent, steps)
    assert {key for key in changed if changed[key] == unrelated[key]} == {"s0"}


def test_ambiguous_verifier_title_requires_id(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    sid = _worked(conversation_store)
    _dispatch(conversation_store, sid, _CHECKER, "Build it")
    _returned(conversation_store, sid, _CHECKER)
    _verdict(conversation_store, sid, "passed", "Build it")
    assert _stop(conversation_store, sid)
    _verdict(conversation_store, sid, "passed", _CHECKER, n=2)
    assert not _stop(conversation_store, sid)
    assert _labels(conversation_store, sid) == {COMPLETION_LABEL: f"verified: {_CHECKER}"}


def test_direct_work_cannot_claim_unbacked_pass(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    sid = conversation_store.create_conversation().id
    _plan(conversation_store, sid)
    _status(conversation_store, sid, "build", "done")
    _verdict(conversation_store, sid, "passed", _CHECKER)
    assert _stop(conversation_store, sid)
    assert not _stop(conversation_store, sid)
    assert _labels(conversation_store, sid)[COMPLETION_LABEL].startswith("unresolved:")
    _verdict(conversation_store, sid, "waived", n=2)
    assert not _stop(conversation_store, sid)
    assert _labels(conversation_store, sid) == {COMPLETION_LABEL: "waived: because"}


def test_keyword_only_status_cannot_refresh_waiver(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    sid = conversation_store.create_conversation().id
    plan = {"name": "p", "steps": [*_PLAN["steps"], {"id": "tests", "name": "Test run"}]}
    open_store(conversation_store).append(sid, "plan", plan, idempotency_key="plan")
    _dispatch(conversation_store, sid, _WORKER)
    _status(conversation_store, sid, "build", "done")
    _verdict(conversation_store, sid, "waived")
    _returned(conversation_store, sid, _WORKER)
    _status(conversation_store, sid, "tests", "done")
    assert any("verify the latest" in r for r in _stop(conversation_store, sid))


def test_mixed_waiver_is_visible_in_completion(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    sid = _checked(conversation_store)
    plan = {"name": "p", "steps": [*_PLAN["steps"], {"id": "other", "name": "Other"}]}
    open_store(conversation_store).append(sid, "plan", plan, idempotency_key="extra")
    _verdict(conversation_store, sid, "passed", _CHECKER)
    _verdict(conversation_store, sid, "waived", step="other")
    assert not _stop(conversation_store, sid)
    assert "waived" in _labels(conversation_store, sid)[COMPLETION_LABEL]


def test_late_verdict_cannot_cover_new_dispatch(
    conversation_store: SqlAlchemyConversationStore, on: None
) -> None:
    sid = _checked(conversation_store)
    _dispatch(conversation_store, sid, "later", "New work")
    _verdict(conversation_store, sid, "passed", _CHECKER)
    (reason,) = _stop(conversation_store, sid)
    assert "work was delegated after" in reason


def test_new_user_request_reopens_the_stop_check(conversation_store, on) -> None:
    from omnigent.entities import MessageData, NewConversationItem

    store = conversation_store
    conv = store.create_conversation()
    _plan(store, conv.id)

    def post(text: str, *, meta: bool = False) -> None:
        store.append(
            conv.id,
            [
                NewConversationItem(
                    type="message",
                    response_id="response",
                    data=MessageData(
                        role="user", is_meta=meta, content=[{"type": "input_text", "text": text}]
                    ),
                )
            ],
        )

    post("continue")
    assert evaluate_stop_gate(store, conv)
    assert not evaluate_stop_gate(store, conv)
    post("internal wake", meta=True)
    assert not evaluate_stop_gate(store, conv)
    post("continue")  # Equal text, different durable user request.
    for _ in range(12):
        post("internal wake", meta=True)
    assert evaluate_stop_gate(store, conv)
    assert COMPLETION_LABEL not in _labels(store, conv.id)
    assert not evaluate_stop_gate(store, conv)
    for _ in range(12):
        post("internal wake", meta=True)
    assert not evaluate_stop_gate(store, conv)
