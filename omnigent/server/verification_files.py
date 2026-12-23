"""Bind verification steps to the versions visible in the parent's local workspace."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from functools import cache
from typing import Any

from omnigent.entities import Conversation
from omnigent.host.identity import workspace_host_matches
from omnigent.policies.builtins.harness_controls import workspace_file_version
from omnigent.runner.routing import file_probe_workspace
from omnigent.server.auth import local_single_user_enabled
from omnigent.stores.conversation_store import ConversationStore


def snapshot(
    parent: Conversation, steps: Sequence[dict[str, Any]], store: ConversationStore | None = None
) -> dict[str, str]:
    """Fingerprint each declared set once, with an explicit unknown for missing evidence."""
    targets = {s["id"]: s["verify_files"] for s in steps if s.get("verify_files")}
    root = None
    if targets and local_single_user_enabled():
        workspace, host = file_probe_workspace(parent, store)
        if workspace and workspace_host_matches(host):
            root = workspace
    versions = {
        path: workspace_file_version(root, path)
        for path in {p for files in targets.values() for p in files}
    }
    by_id = {s["id"]: s for s in steps}

    # Replanning preserves completed step IDs. Hash the dependency graph once.
    @cache
    def version(key: str) -> str:
        item = by_id[key]
        deps = [(dep, version(dep)) for dep in sorted(item.get("depends_on") or ())]
        pairs = [(path, versions[path]) for path in sorted(targets.get(key, ()))]
        if any(not value for _, value in pairs) or any(v == "unknown" for _, v in deps):
            return "unknown"
        scope = [key, item.get("name"), item.get("goal"), deps, pairs]
        return hashlib.sha256(json.dumps(scope).encode()).hexdigest()

    return {key: version(key) for key in by_id}
