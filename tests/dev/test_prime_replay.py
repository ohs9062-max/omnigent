"""Exercise recovery at the same session-label boundary used by the offline replay."""

from collections import Counter
from typing import Any

import pytest

from dev.benchmarks.prime_replay import _STATE, _load, _Logs, _save, _scan
from omnigent.stores.conversation_store.sqlalchemy_store import SqlAlchemyConversationStore


@pytest.mark.parametrize("case", ["same", "lost", "broken", "tampered", "swapped", "dense"])
def test_restore_only_intact_entries(db_uri: str, case: str) -> None:
    store = SqlAlchemyConversationStore(db_uri)
    state: dict[str, Any] = {}
    _scan(_Logs(case), "internal", {}, Counter(), state)
    session = _save(store, state, case)
    expected = dict(state)
    if case != "same":
        del expected["log-2"]
    assert _load(store, session) == expected

    other = store.create_conversation().id
    labels = store.get_labels(session, tuple(f"{_STATE}.{path}" for path in state))
    store.set_labels(other, labels)
    assert _load(store, other) == {}
