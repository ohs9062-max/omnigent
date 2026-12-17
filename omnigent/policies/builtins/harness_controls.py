"""Harness control bundle: mechanical rules the product enforces on managed sessions.

``harness_controls_apply`` is the one gate (release flag ``harness_controls`` and the
per-session opt-out label); ``harness_controls`` is the one policy callable carrying every
rule. New P0 rules are added to ``_RULES`` only.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable, Mapping
from typing import Any, TypeAlias

from omnigent.native.permission_modes import APPROVAL_SKIPPING_PERMISSION_MODES

_logger = logging.getLogger(__name__)

# Per-session opt-out: a session (or its spawn-tree root) labelled "off" skips the bundle.
HARNESS_CONTROLS_LABEL_KEY = "omnigent.harness_controls"

_Json: TypeAlias = dict[str, Any]  # type: ignore[explicit-any]
_ALLOW: _Json = {"result": "ALLOW"}


def harness_controls_apply(*label_maps: Mapping[str, str] | None) -> bool:
    """
    Whether harness controls apply to a session: flag on and no label opts it out.

    Reads ``OMNIGENT_FEATURES`` of the calling process at call time, so server, runner
    and host share it.

    :param label_maps: Labels of the session and its tree root, e.g. ``conv.labels``.
    :returns: ``True`` when the bundle should be attached or enforced.
    """
    from omnigent.server.feature_flags import Feature, resolve_feature_flags

    try:
        if not resolve_feature_flags().enabled(Feature.HARNESS_CONTROLS):
            return False
    except ValueError:
        return False  # an unreadable OMNIGENT_FEATURES leaves the controls off
    return not any(
        labels is not None and labels.get(HARNESS_CONTROLS_LABEL_KEY) == "off"
        for labels in label_maps
    )


def harness_controls_stamped() -> bool:
    """
    Whether the server stamped harness controls onto this process's session.

    :returns: ``True`` when ``OMNIGENT_HARNESS_CONTROLS=1`` is in the process env.
    """
    return os.environ.get("OMNIGENT_HARNESS_CONTROLS") == "1"


def _deny_approval_skipping_spawn(name: str, args: _Json) -> _Json | None:
    """DENY ``sys_session_create`` asking for a permission mode that skips approval."""
    mode = args.get("permission_mode")
    if name == "sys_session_create" and mode in APPROVAL_SKIPPING_PERMISSION_MODES:
        return {
            "result": "DENY",
            "reason": f"permission_mode {mode!r} skips approval; a created session keeps asking.",
        }
    return None


# Add later P0 tool-call rules here; the first non-None decision wins.
_RULES: tuple[Callable[[str, _Json], _Json | None], ...] = (_deny_approval_skipping_spawn,)


def harness_controls(event: _Json) -> _Json:
    """
    Evaluate every harness control rule against a tool call.

    :param event: V0 policy event.
    :returns: The first rule's decision, else ALLOW (also when a rule raises).
    """
    if event.get("type") != "tool_call":
        return _ALLOW
    data = event.get("data")
    if not isinstance(data, dict):
        return _ALLOW
    args = data.get("arguments")
    for rule in _RULES:
        try:
            decision = rule(str(data.get("name")), args if isinstance(args, dict) else {})
        except Exception:
            _logger.warning("harness control rule failed; allowing", exc_info=True)
            continue
        if decision is not None:
            return decision
    return _ALLOW
