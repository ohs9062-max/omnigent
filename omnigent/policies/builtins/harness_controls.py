"""Harness control bundle: mechanical rules the product enforces on managed sessions.

``harness_controls_apply`` is the one gate (release flag ``harness_controls`` and the
per-session opt-out label); ``harness_controls`` is the one policy callable carrying every
rule. New P0 rules are added to ``_RULES`` only; each rule receives the whole policy event.
"""

from __future__ import annotations

import logging
import os
import posixpath
from collections.abc import Callable, Mapping
from typing import Any, TypeAlias

from omnigent.native.permission_modes import APPROVAL_SKIPPING_PERMISSION_MODES
from omnigent.policies.builtins._shell import SHELL_TOOLS
from omnigent.policies.builtins.orchestration import (
    _GIT_GLOBAL_VALUE_OPTS,
    _command_index_after_shell_prefixes,
    _shell_statements,
)
from omnigent.runner.identity import HARNESS_CONTROLS_ENV_VAR

_logger = logging.getLogger(__name__)

# Per-session opt-out: a session (or its spawn-tree root) labelled "off" skips the bundle.
HARNESS_CONTROLS_LABEL_KEY = "omnigent.harness_controls"

_Json: TypeAlias = dict[str, Any]  # type: ignore[explicit-any]
_ALLOW: _Json = {"result": "ALLOW"}


def harness_controls_apply(*label_maps: Mapping[str, str] | None) -> bool:
    """
    Whether harness controls apply to a session: flag on and no label opts it out.

    Reads ``OMNIGENT_FEATURES`` of the calling process at call time. Only the server decides
    for a session; other processes read its stamp with :func:`harness_controls_stamped`.

    :param label_maps: Labels of the session and its tree root, e.g. ``conv.labels``.
    :returns: ``True`` when the bundle should be attached or enforced.
    """
    from omnigent.server.feature_flags import FEATURES_ENV_VAR, Feature, resolve_feature_flags

    # Off by default and never named in the env: skip the full resolve on every tool call.
    if Feature.HARNESS_CONTROLS.value not in os.environ.get(FEATURES_ENV_VAR, ""):
        return False
    try:
        if not resolve_feature_flags().enabled(Feature.HARNESS_CONTROLS):
            return False
    except ValueError:
        return False  # an unreadable OMNIGENT_FEATURES leaves the controls off
    return not any(
        labels is not None and labels.get(HARNESS_CONTROLS_LABEL_KEY) == "off"
        for labels in label_maps
    )


def harness_controls_stamped(environ: Mapping[str, str] | None = None) -> bool:
    """
    Whether the server stamped this process (or the given env) as under harness controls.

    :param environ: Environment to read, e.g. a hook's ``os.environ``; defaults to this process's.
    :returns: ``True`` only for the server's ``OMNIGENT_HARNESS_CONTROLS=1`` stamp.
    """
    source = os.environ if environ is None else environ
    return source.get(HARNESS_CONTROLS_ENV_VAR) == "1"


def _tool_call(event: _Json) -> tuple[str, _Json]:
    """The tool name and argument dict of a tool-call event."""
    data = event.get("data")
    data = data if isinstance(data, dict) else {}
    args = data.get("arguments")
    return str(data.get("name")), args if isinstance(args, dict) else {}


def _deny_approval_skipping_spawn(event: _Json) -> _Json | None:
    """DENY ``sys_session_create`` asking for a permission mode that skips approval."""
    name, args = _tool_call(event)
    mode = args.get("permission_mode")
    if name == "sys_session_create" and mode in APPROVAL_SKIPPING_PERMISSION_MODES:
        return {
            "result": "DENY",
            "reason": f"permission_mode {mode!r} skips approval; a created session keeps asking.",
        }
    return None


# Unlike the opt-in ``blast_radius`` policy, these gate every managed session's shell.
_MAIN_BRANCHES = frozenset({"main", "master"})
_TEMP_ROOTS = ("/tmp/", "/var/tmp/", "/dev/shm/", "$TMPDIR/", "${TMPDIR}/")
_GLOBAL_DOTFILES = (".bashrc", ".bash_profile", ".profile", ".zshrc", ".zprofile", ".zshenv")
_GLOBAL_DOTFILES += (".gitconfig", ".config/git/config")
_RISKY_HINT_TOKENS = ("git", "rm", "kill", "pip", "npm", "uv", "rc", "profile", "zshenv", "config")
# Short options of ``git commit`` / ``git push`` that consume a value (stop bundle scanning).
_VALUE_SHORT_OPTS = frozenset("mFCctSo")
_PUSH_VALUE_LONG_OPTS = frozenset({"--push-option", "--repo", "--receive-pack", "--exec"})
_READ_ONLY_CONFIG_FLAGS = frozenset(
    {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "-l", "--list", "--get-color"}
)
_WRITE_CONFIG_FLAGS = frozenset(
    {"--add", "--replace-all", "--unset", "--unset-all", "-e", "--edit", "--remove-section"}
)


def _short_flag_in(tokens: list[str], flag: str) -> bool:
    """Whether a bundled short option (``-an``) holds *flag* before any value-taking option."""
    for tok in tokens:
        if tok == "--":
            return False
        if tok.startswith("-") and not tok.startswith("--") and len(tok) > 1:
            for opt in tok[1:]:
                if opt == flag:
                    return True
                if opt in _VALUE_SHORT_OPTS:
                    break
    return False


def _push_operands(rest: list[str]) -> list[str]:
    """Non-option operands of ``git push`` (remote first), skipping option values."""
    operands: list[str] = []
    skip = False
    for tok in rest:
        if skip:
            skip = False
        elif tok in _PUSH_VALUE_LONG_OPTS or tok == "-o":
            skip = True
        elif not tok.startswith("-"):
            operands.append(tok)
    return operands


def _decision(result: str, reason: str) -> _Json:
    return {"result": result, "reason": reason}


def _push_decision(rest: list[str]) -> _Json:
    """DENY a force/delete push to main/master; ASK every other push."""
    refspecs = _push_operands(rest)[1:]
    destructive = (
        any(t.startswith("--force") or t in ("--delete", "--mirror") for t in rest)
        or _short_flag_in(rest, "f")
        or _short_flag_in(rest, "d")
        or any(spec.startswith(("+", ":")) for spec in refspecs)
    )
    targets = {
        spec.lstrip("+").rsplit(":", 1)[-1].removeprefix("refs/heads/") for spec in refspecs
    }
    if destructive and _MAIN_BRANCHES & targets:
        return _decision("DENY", "force-pushing or deleting main/master is not allowed.")
    return _decision("ASK", "git push publishes commits to a remote; needs your approval.")


def _git_decision(sub: str, rest: list[str], on_main: bool) -> _Json | None:
    """Decision for one ``git <sub> <rest>`` statement, or ``None`` when it is not gated."""
    if sub in ("commit", "push") and (
        "--no-verify" in rest or (sub == "commit" and _short_flag_in(rest, "n"))
    ):
        return _decision("DENY", "--no-verify skips the repository's hooks; run them instead.")
    if sub == "push":
        return _push_decision(rest)
    if sub in ("merge", "rebase") and not {"--abort", "--continue", "--quit", "--skip"} & set(
        rest
    ):
        operands = [t for t in rest if not t.startswith("-")]
        rebases_main = sub == "rebase" and len(operands) >= 2 and operands[-1] in _MAIN_BRANCHES
        if rebases_main or on_main:
            return _decision("ASK", f"git {sub} changes main/master; needs your approval.")
    if sub == "reset" and "--hard" in rest:
        return _decision("ASK", "git reset --hard discards work; needs your approval.")
    if sub == "config" and {"--global", "--system"} & set(rest):
        operands = [t for t in rest if not t.startswith("-")]
        writes = len(operands) >= 2 or _WRITE_CONFIG_FLAGS & set(rest)
        if writes and not _READ_ONLY_CONFIG_FLAGS & set(rest):
            return _decision("ASK", "global git config affects every repo; needs your approval.")
    return None


def _is_temp_path(path: str) -> bool:
    return path.startswith(_TEMP_ROOTS) and ".." not in path.split("/")


def _is_global_dotfile(path: str) -> bool:
    """Whether *path* names one of the user's shell/git startup files."""
    home = os.path.expanduser("~")
    for prefix in ("~/", "$HOME/", "${HOME}/"):
        if path.startswith(prefix):
            path = f"{home}/{path[len(prefix) :]}"
    return posixpath.normpath(path) in {f"{home}/{name}" for name in _GLOBAL_DOTFILES}


def _redirect_targets(tokens: list[str]) -> list[str]:
    """Paths written by ``>`` / ``>>`` redirects in one statement's tokens."""
    targets = []
    for index, tok in enumerate(tokens):
        if tok in (">", ">>") and index + 1 < len(tokens):
            targets.append(tokens[index + 1])
        elif tok.startswith(">") and len(tok.lstrip(">")) > 0:
            targets.append(tok.lstrip(">"))
    return targets


def _has_short_flag(args: list[str], letters: str) -> bool:
    return any(
        t.startswith("-") and not t.startswith("--") and set(letters) & set(t) for t in args
    )


def _other_decision(head: str, args: list[str], tokens: list[str]) -> _Json | None:
    """Decision for a non-git statement (rm, kill, global installs, startup-file writes)."""
    operands = [t for t in args if not t.startswith("-")]
    if head == "rm" and ("--recursive" in args or _has_short_flag(args, "rR")):
        if operands and not all(_is_temp_path(t) for t in operands):
            return _decision("ASK", "recursive delete outside temp dirs; needs your approval.")
    if head in ("kill", "pkill", "killall") and not {"-0", "-l", "-L"} & set(args[:1]):
        return _decision("ASK", f"{head} ends running processes; needs your approval.")
    if head == "uv" and operands[:2] == ["tool", "install"]:
        return _decision("ASK", "uv tool install changes the global toolset; needs your approval.")
    is_pip = head in ("pip", "pip3") or (head.startswith("python") and "pip" in args[:2])
    if is_pip and "install" in operands and "--user" in args:
        return _decision(
            "ASK", "pip install --user changes the global environment; needs approval."
        )
    if head in ("npm", "pnpm") and operands[:1] and operands[0] in ("install", "i", "add"):
        if "--global" in args or _has_short_flag(args, "g"):
            return _decision("ASK", f"{head} global install changes the machine; needs approval.")
    written = _redirect_targets(tokens)
    if head == "tee" or (head == "sed" and (_has_short_flag(args, "i") or "--in-place" in args)):
        written += operands
    if any(_is_global_dotfile(t) for t in written):
        return _decision(
            "ASK", "writing a shell/git startup file changes global config; needs approval."
        )
    return None


def _git_subcommand(argv: list[str], index: int) -> int | None:
    """Index of the git subcommand after global options (``git -C dir push``), if any."""
    at = index + 1
    while at < len(argv) and argv[at].startswith("-"):
        at += 2 if argv[at] in _GIT_GLOBAL_VALUE_OPTS else 1
    return at if at < len(argv) else None


def _shell_approval_rule(event: _Json) -> _Json | None:
    """
    Gate the shell commands AGENTS.md requires approval for; DENY hook bypass and main force-push.

    DENY beats ASK across the whole command, so ``cd x && git push --no-verify`` is DENY.
    A merge/rebase counts as onto main only when the same command checks main out first, or
    rebases main itself: the policy event carries no cwd, so a bare merge is not caught.
    """
    name, args = _tool_call(event)
    command = args.get("command")
    if name not in SHELL_TOOLS or not isinstance(command, str):
        return None
    if not any(hint in command for hint in _RISKY_HINT_TOKENS):
        return None
    heads: list[tuple[list[str], int, str]] = []
    on_main = False
    for argv in _shell_statements(command):
        index = _command_index_after_shell_prefixes(argv)
        if index >= len(argv):
            continue
        head = argv[index].rsplit("/", 1)[-1]
        heads.append((argv, index, head))
        sub_at = _git_subcommand(argv, index) if head == "git" else None
        if sub_at is not None and argv[sub_at] in ("checkout", "switch"):
            on_main = on_main or (
                argv[-1] in _MAIN_BRANCHES and not {"-b", "-B", "-c", "-C"} & set(argv[sub_at:])
            )
    ask: _Json | None = None
    for argv, index, head in heads:
        sub_at = _git_subcommand(argv, index) if head == "git" else None
        if head == "git":
            decision = (
                _git_decision(argv[sub_at], argv[sub_at + 1 :], on_main)
                if sub_at is not None
                else None
            )
        else:
            decision = _other_decision(head, argv[index + 1 :], argv)
        if decision is not None and decision["result"] == "DENY":
            return decision
        ask = ask or decision
    return ask


# Add later P0 tool-call rules here; the first non-None decision wins.
_RULES: tuple[Callable[[_Json], _Json | None], ...] = (
    _deny_approval_skipping_spawn,
    _shell_approval_rule,
)


def harness_controls(event: _Json) -> _Json:
    """
    Evaluate every harness control rule against a tool call.

    :param event: V0 policy event; each rule reads what it needs (tool call, labels, usage).
    :returns: The first rule's decision, else ALLOW (also when a rule raises).
    """
    if event.get("type") != "tool_call" or not isinstance(event.get("data"), dict):
        return _ALLOW
    for rule in _RULES:
        try:
            decision = rule(event)
        except Exception:
            _logger.warning("harness control rule failed; allowing", exc_info=True)
            continue
        if decision is not None:
            return decision
    return _ALLOW
