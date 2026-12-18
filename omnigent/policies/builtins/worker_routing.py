"""Worker token controls: keep delegated work on managed worker sessions.

``worker_token_controls_apply`` is the one gate (release flag ``worker_token_controls``, on by
default). Under it the runner compacts and slims managed worker sessions, and
``ask_on_headless_agent_cli`` asks before a shell starts an agent CLI directly, since such a
run gets neither and its usage is not counted with the session's.
"""

from __future__ import annotations

import logging
import os
from typing import Any, TypeAlias

from omnigent.policies.builtins._shell import SHELL_TOOLS
from omnigent.policies.builtins.orchestration import (
    _command_index_after_shell_prefixes,
    _shell_statements,
)

_logger = logging.getLogger(__name__)

_Json: TypeAlias = dict[str, Any]  # type: ignore[explicit-any]

# Wrappers that run the next word as the command: (name, options that take a value).
_WRAPPERS: dict[str, frozenset[str]] = {
    "timeout": frozenset({"-s", "--signal", "-k", "--kill-after"}),
    "nohup": frozenset(),
    "env": frozenset({"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}),
    "nice": frozenset({"-n", "--adjustment"}),
    "stdbuf": frozenset({"-i", "-o", "-e"}),
    "setsid": frozenset(),
    "exec": frozenset(),
    "command": frozenset(),
}
_CODEX_HEADLESS = frozenset({"exec", "e"})
# Codex global options that take a value, so ``codex -c k=v exec`` still finds ``exec``.
_CODEX_VALUE_OPTS = frozenset(
    {"-c", "--config", "-m", "--model", "-p", "--profile", "-s", "--sandbox", "-a"}
    | {"--ask-for-approval", "-C", "--cd", "-i", "--image", "--enable", "--disable"}
)
_CLAUDE_HEADLESS = frozenset({"-p", "--print"})


def worker_token_controls_apply() -> bool:
    """
    Whether worker token controls are on for this process.

    Reads ``OMNIGENT_FEATURES`` at call time. On unless the deployment disables it; an
    unreadable value leaves them off, the behavior before the feature.
    """
    from omnigent.server.feature_flags import FEATURES_ENV_VAR, Feature, resolve_feature_flags

    # On by default: only a value naming the feature can turn it off, so skip the resolve.
    if Feature.WORKER_TOKEN_CONTROLS.value not in os.environ.get(FEATURES_ENV_VAR, ""):
        return True
    try:
        return resolve_feature_flags().enabled(Feature.WORKER_TOKEN_CONTROLS)
    except ValueError:
        return False


def _command_start(argv: list[str]) -> int:
    """Index of the command word after env assignments, ``sudo`` and run-next wrappers."""
    at = _command_index_after_shell_prefixes(argv)
    while at < len(argv):
        name = argv[at].rsplit("/", 1)[-1]
        if name not in _WRAPPERS:
            return at
        value_opts = _WRAPPERS[name]
        at += 1
        while at < len(argv) and argv[at].startswith("-") and argv[at] != "-":
            at += 2 if argv[at] in value_opts else 1
        if name == "timeout" and at < len(argv):
            at += 1  # the duration
        while at < len(argv) and name == "env" and "=" in argv[at]:
            at += 1
    return at


def _headless_agent(argv: list[str]) -> str | None:
    """The agent CLI run headless by one statement, e.g. ``"codex exec"``, if any."""
    at = _command_start(argv)
    if at >= len(argv):
        return None
    name = argv[at].rsplit("/", 1)[-1]
    args = argv[at + 1 :]
    if name == "codex":
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if args[i] in _CODEX_VALUE_OPTS else 1
        if i < len(args) and args[i] in _CODEX_HEADLESS:
            return "codex exec"
    if name == "claude" and any(a in _CLAUDE_HEADLESS for a in args):
        return "claude -p"
    return None


def ask_on_headless_agent_cli(event: _Json) -> _Json:
    """
    ASK before a shell command starts ``codex exec`` or ``claude -p`` itself.

    Such a worker bypasses the managed worker's compaction, slim start and usage records.
    ALLOW for every other call, and when the rule fails.

    :param event: V0 policy event.
    :returns: An ASK decision naming the CLI, else ALLOW.
    """
    allow: _Json = {"result": "ALLOW"}
    try:
        if event.get("type") != "tool_call" or not isinstance(event.get("data"), dict):
            return allow
        data = event["data"]
        args = data.get("arguments")
        command = args.get("command") if isinstance(args, dict) else None
        if data.get("name") not in SHELL_TOOLS or not isinstance(command, str):
            return allow
        if "codex" not in command and "claude" not in command:
            return allow
        for argv in _shell_statements(command):
            found = _headless_agent(argv)
            if found is not None:
                return {
                    "result": "ASK",
                    "reason": (
                        f"{found} starts a worker outside Omnigent: no compaction, slim start "
                        "or usage record. Delegate with sys_session_create instead, or approve "
                        "to run it anyway."
                    ),
                }
    except Exception:
        _logger.warning("headless agent CLI rule failed; allowing", exc_info=True)
    return allow
