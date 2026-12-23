"""Harness control bundle: mechanical rules the product enforces on managed sessions.

``harness_controls_apply`` is the one gate (release flag ``harness_controls`` and the
per-session opt-out label); ``harness_controls`` is the one policy callable carrying every
rule. New P0 rules are added to ``_RULES`` only; each rule receives the whole policy event.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import posixpath
import re
import shlex
import stat
from collections import OrderedDict
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeAlias

from omnigent.native.permission_modes import APPROVAL_SKIPPING_PERMISSION_MODES
from omnigent.policies.builtins._shell import SHELL_TOOLS
from omnigent.policies.builtins.orchestration import (
    _GIT_GLOBAL_VALUE_OPTS,
    _command_index_after_shell_prefixes,
    _shell_statements,
)
from omnigent.policies.builtins.safety import (
    ACP_FS_WRITE_TOOLS,
    CODEX_NATIVE_WRITE_TOOLS,
    NATIVE_WRITE_TOOLS,
    apply_patch_targets,
)
from omnigent.runner.identity import HARNESS_CONTROLS_ENV_VAR

_logger = logging.getLogger(__name__)

# Per-session opt-out: a session (or its spawn-tree root) labelled "off" skips the bundle.
HARNESS_CONTROLS_LABEL_KEY = "omnigent.harness_controls"

_Json: TypeAlias = dict[str, Any]  # type: ignore[explicit-any]
_ALLOW: _Json = {"result": "ALLOW"}


def harness_controls_apply(*label_maps: Mapping[str, str] | None) -> bool:
    """
    Whether harness controls apply to a session: flag on (the default) and no label opts it out.

    Reads ``OMNIGENT_FEATURES`` of the calling process at call time. Only the server decides
    for a session; other processes read its stamp with :func:`harness_controls_stamped`.

    :param label_maps: Labels of the session and its tree root, e.g. ``conv.labels``.
    :returns: ``True`` when the bundle should be attached or enforced.
    """
    from omnigent.server.feature_flags import FEATURES_ENV_VAR, Feature, resolve_feature_flags

    # On by default: only a value naming the feature can turn it off, so skip the resolve.
    if Feature.HARNESS_CONTROLS.value in os.environ.get(FEATURES_ENV_VAR, ""):
        try:
            if not resolve_feature_flags().enabled(Feature.HARNESS_CONTROLS):
                return False
        except ValueError:
            return False  # an unreadable value naming the feature leaves the controls off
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


def _git_decision(sub: str, rest: list[str]) -> _Json | None:
    """Decision for one ``git <sub> <rest>`` statement, or ``None`` when it is not gated."""
    if sub in ("commit", "push") and (
        "--no-verify" in rest or (sub == "commit" and _short_flag_in(rest, "n"))
    ):
        return _decision("DENY", "--no-verify skips the repository's hooks; run them instead.")
    if sub == "push":
        return _push_decision(rest)
    if sub in ("merge", "rebase"):
        return _decision("ASK", f"git {sub} changes history; needs your approval.")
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


_MANAGED_SHELLS = SHELL_TOOLS | {"exec_command"}


def _managed_command(name: str, args: _Json) -> object:
    """Use the same command field for approval, read evidence and invalidation."""
    return args.get("cmd" if name == "exec_command" else "command")


def _shell_approval_rule(event: _Json) -> _Json | None:
    """
    Gate the shell commands AGENTS.md requires approval for; DENY hook bypass and main force-push.

    DENY beats ASK across the whole command, so ``cd x && git push --no-verify`` is DENY.
    """
    name, args = _tool_call(event)
    command = _managed_command(name, args)
    if name not in _MANAGED_SHELLS or not isinstance(command, str):
        return None
    decision = _command_decision(command)
    workspace = event.get("_document_workspace")
    if not workspace or (decision and decision["result"] == "DENY"):
        return decision
    if not any(s in command for s in ("sh", "python", ".py", "source ", ". ")):
        return decision
    from omnigent.policies.builtins._local_scripts import script_commands

    cwd = event["data"].get("cwd") or workspace
    workdir = args.get("workdir")
    if isinstance(cwd, str) and isinstance(workdir, str):
        cwd = posixpath.join(cwd, workdir)
    if not isinstance(cwd, str):
        return decision
    try:
        for source in script_commands(command, workspace, cwd, event.get("_script_host_id")):
            nested = _command_decision(source)
            if nested:
                result = nested["result"]
                if result == "DENY" or decision is None:
                    decision = _decision(
                        result, "Local script contains a gated command. " + nested["reason"]
                    )
                if result == "DENY":
                    break
    except (ValueError, OSError, RuntimeError, ImportError):
        # A failed script probe must never erase the outer command's approval.
        _logger.warning("Local script inspection unavailable")
    return decision


def _command_decision(command: str) -> _Json | None:
    if not any(hint in command for hint in _RISKY_HINT_TOKENS):
        return None
    heads: list[tuple[list[str], int, str]] = []
    for argv in _shell_statements(command):
        index = _command_index_after_shell_prefixes(argv)
        if index >= len(argv):
            continue
        head = argv[index].rsplit("/", 1)[-1]
        heads.append((argv, index, head))
    ask: _Json | None = None
    for argv, index, head in heads:
        sub_at = _git_subcommand(argv, index) if head == "git" else None
        if head == "git":
            decision = (
                _git_decision(argv[sub_at], argv[sub_at + 1 :]) if sub_at is not None else None
            )
        else:
            decision = _other_decision(head, argv[index + 1 :], argv)
        if decision is not None and decision["result"] == "DENY":
            return decision
        ask = ask or decision
    return ask


# Required documents before long work (P0-4, D04). A session (or the label copied from its
# root) lists documents. Count successful reads before a plan, spawn, or background call.
REQUIRED_DOCS_LABEL_KEY = "omnigent.required_docs"
_READ_TOOLS = frozenset({"Read", "read_file", "view", "sys_os_read"})
_DOC_WRITERS = (
    NATIVE_WRITE_TOOLS
    | CODEX_NATIVE_WRITE_TOOLS
    | ACP_FS_WRITE_TOOLS
    | {"sys_os_write", "sys_os_edit"}
)
DOCUMENT_RESULT_TOOLS = _MANAGED_SHELLS | _READ_TOOLS | _DOC_WRITERS
_LONG_WORK_TOOLS = frozenset(
    {
        "sys_session_create",
        "sys_session_send",
        "sys_call_async",
        "Task",
        "Agent",
        "spawn_agent",
        "sys_journal_write_plan",
        "EnterPlanMode",
        "TodoWrite",
        "update_plan",
    }
)
_READS_KEPT_SESSIONS = 512
_session_reads: OrderedDict[str, dict[str, object]] = OrderedDict()


def required_document_paths(labels: object) -> tuple[str, ...]:
    raw = labels.get(REQUIRED_DOCS_LABEL_KEY) if isinstance(labels, Mapping) else None
    if not isinstance(raw, str):
        return ()
    return tuple(sorted({posixpath.normpath(d.strip()) for d in raw.split(",") if d.strip()}))


def _read_paths(name: str, args: _Json) -> list[str]:
    if name in _READ_TOOLS:
        path = args.get("file_path", args.get("path"))
        return [path] if isinstance(path, str) else []
    command = _managed_command(name, args)
    if name not in _MANAGED_SHELLS or not isinstance(command, str):
        return []
    # Only count plain reader invocations. Conditional commands, redirects and
    # scripts can succeed without producing any of the requested file contents.
    if re.search(r"[;&|<>()`$\r\n*?\[\]]", command):
        return []
    try:
        argv = shlex.split(command)
    except ValueError:
        return []
    if not argv:
        return []
    reader, *paths = argv
    if reader == "sed" and paths[:1] == ["-n"] and len(paths) >= 3:
        # sed numbers lines across files. One range cannot prove a read of each.
        if len(paths) != 3 or not re.fullmatch(r"\d+(?:,\d+)?p", paths[1]):
            return []
        paths = paths[2:]
    elif reader in {"head", "tail"} and paths[:1] == ["-n"] and len(paths) >= 3:
        if not paths[1].isdigit() or not paths[1].strip("0"):
            return []
        paths = paths[2:]
    elif reader not in {"cat", "head", "tail", "nl"}:
        return []
    return paths if all(not path.startswith("-") for path in paths) else []


def _read_key(conversation_id: str, doc: str) -> str:
    # A fork inherits policy state but must establish its own read evidence.
    return "required_doc_" + hashlib.sha256(f"{conversation_id}\0{doc}".encode()).hexdigest()


def _read_evidence(value: object) -> bool:
    """Accept legacy records and hashes of returned text ranges."""
    if isinstance(value, dict):
        value = value.get("digest")
        if value is True:
            return False
    return value is True or (isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value)))


def workspace_file_version(workspace: str | None, doc: str) -> str | None:
    """Stat only local workspace files, without rereading content or following escapes."""
    if not workspace or not os.path.isabs(workspace):
        return None
    try:
        root = Path(workspace).resolve(strict=True)
        path = (root / doc).resolve(strict=True)
        if not path.is_relative_to(root):
            return None
        info = path.stat()
    except (OSError, ValueError, RuntimeError):
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    stamp = (path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    return hashlib.sha256(str(stamp).encode("utf-8", "surrogatepass")).hexdigest()


def _local_document_workspace(event: _Json) -> str | None:
    """Only inspect local metadata after identifying a relevant document event."""
    workspace = event.get("_document_workspace")
    if workspace and event.get("_script_host_id"):
        from omnigent.host.identity import workspace_host_matches

        if not workspace_host_matches(event["_script_host_id"]):
            return None
    return workspace


def _current_read(value: object, workspace: str | None, doc: str) -> bool:
    """Require a fresh read when a known file disappeared or its stamp changed."""
    if not _read_evidence(value):
        return False
    prior = value.get("version") if isinstance(value, dict) else None
    return prior == workspace_file_version(workspace, doc)


def _returned_span(name: str, args: _Json, result: object, text: str) -> _Json:
    """Record only observable text. A range never implies semantic verification."""
    span: _Json = {
        "digest": hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest(),
        "chars": len(text),
    }
    details = result if isinstance(result, dict) else {}
    file = details.get("file", details)
    if not isinstance(file, dict):
        return span
    if (
        details.get("truncated")
        or file.get("truncated")
        or re.search(
            r"(?i)\b(?:output truncated|truncated:\s*[0-9]+"
            r"|truncated [0-9]+ (?:tokens|chars)|lines omitted)\b",
            text,
        )
    ):
        span["truncated"] = True
        return span
    first = file.get("startLine", file.get("offset", args.get("offset", 1)))
    if name in _MANAGED_SHELLS:
        command = _managed_command(name, args)
        if not isinstance(command, str):
            return span
        argv = shlex.split(command)
        if argv[0] == "tail":
            return span
        first = 1
        if argv[0] == "sed":
            start = argv[2].split(",")[0].rstrip("p")
            if len(start) > 12:
                return span
            first = int(start)
    elif name not in {"sys_os_read", "Read"}:
        return span
    if type(first) is int and first > 0:
        count = text.count("\n") + int(not text.endswith("\n"))
        if name == "sys_os_read":
            # The OS helper windows text with splitlines, including Unicode separators.
            count = len(text.splitlines())
            reported = file.get("returned_lines", count)
            if type(reported) is not int or reported != count:
                return span
        span["lines"] = [first, first + count - 1]
    return span


def _note_document_result(
    event: _Json, conversation_id: str, docs: tuple[str, ...]
) -> _Json | None:
    request = event.get("request_data")
    data = event["data"]
    if not isinstance(request, dict) or data.get("is_error"):
        return None
    name, args = _tool_call({"data": request})
    if name not in DOCUMENT_RESULT_TOOLS:
        return None
    workspace = event.get("_document_root") or event.get("_document_workspace")
    cwd = request.get("cwd") or workspace
    cwd = cwd if isinstance(cwd, str) and posixpath.isabs(cwd) else ""
    workdir = args.get("workdir", cwd) if name in _MANAGED_SHELLS else cwd
    if not isinstance(workdir, str) or (not cwd and workdir):
        return None
    writing = name in _DOC_WRITERS
    if name in CODEX_NATIVE_WRITE_TOOLS:
        targets = apply_patch_targets(request.get("arguments"))
    elif writing:
        path = args.get("file_path", args.get("path", args.get("notebook_path")))
        targets = [path] if isinstance(path, str) else []
    else:
        targets = _read_paths(name, args)
    originals = [posixpath.join(cwd, workdir, path) for path in targets]
    paths = {posixpath.normpath(path) for path in originals}
    # Labels are relative to the session workspace. Only tool arguments use cwd.
    root = workspace or cwd
    matched = {doc for doc in docs if posixpath.normpath(posixpath.join(root, doc)) in paths}
    if not matched:
        return None
    result = data.get("result")
    persisted = event.get("session_state") or {}
    if isinstance(result, str) and (
        data.get("result_was_structured") or name.startswith("sys_os_")
    ):
        try:
            result = json.loads(result)
        except (ValueError, RecursionError):
            return None
        if not isinstance(result, dict):
            return None
    if isinstance(result, dict) and (
        result.get("error")
        or result.get("success") is False
        or result.get("unchanged")
        or result.get("interrupted")
        or result.get("exit_code", 0) != 0
    ):
        return None
    if writing:
        seen = _session_reads.get(conversation_id, {})
        updates = [
            {"key": _read_key(conversation_id, doc), "action": "set", "value": False}
            for doc in sorted(matched)
            if _read_evidence(persisted.get(_read_key(conversation_id, doc))) or doc in seen
        ]
        for doc in matched:
            seen.pop(doc, None)
        return {"result": "ALLOW", "state_updates": updates} if updates else None
    body = result
    if isinstance(result, dict):
        if name in _READ_TOOLS:
            file = result.get("file", result)
            if not isinstance(file, dict) or file.get("encoding") == "base64":
                return None
            body = file.get("content", file.get("text", file.get("output")))
        else:
            if name == "sys_os_shell" and result.get("exit_code") != 0:
                return None
            body = result.get("stdout", result.get("output"))
    if not isinstance(body, str) or not body.strip():
        return None
    contents = dict.fromkeys(matched, body)
    if len(targets) > 1:
        # A concatenated stream cannot show which files had nonempty output.
        command = _managed_command(name, args)
        if not isinstance(command, str) or shlex.split(command)[0] not in {"head", "tail"}:
            return None
        sections = re.split(r"(?m)^==> (.*?) <==\r?\n", body)
        if sections[1::2] != targets:
            return None
        by_path = {}
        for index, (path, text) in enumerate(zip(targets, sections[2::2], strict=True)):
            # GNU head/tail insert one separator before the next header.
            # Leading blank lines and the file's own last newline are evidence.
            if index < len(targets) - 1:
                text = text.removesuffix("\n")
            if text.strip():
                by_path[posixpath.normpath(posixpath.join(cwd, workdir, path))] = text
        contents = {
            doc: by_path[path]
            for doc in matched
            if (path := posixpath.normpath(posixpath.join(root, doc))) in by_path
        }
    updates = []
    recorded: dict[str, object] = {}
    local = _local_document_workspace(event)
    for doc, text in sorted(contents.items()):
        version = workspace_file_version(local, doc)
        # A symlink followed by ".." may refer to a different physical file.
        # Only inspect paths which would otherwise earn local read credit.
        if local and any(
            ".." in path.split("/")
            and posixpath.normpath(path) == posixpath.normpath(posixpath.join(root, doc))
            and (not version or workspace_file_version(local, path) != version)
            for path in originals
        ):
            continue
        key = _read_key(conversation_id, doc)
        prior = persisted.get(key)
        span = _returned_span(name, args, result, text)
        evidence = {**span, "version": version}
        if version and isinstance(prior, dict) and prior.get("version") == version:
            previous = prior.get("spans", [])
            if not isinstance(previous, list):
                previous = []
            recent = [s for s in previous[-8:] if s != span]
            evidence["spans"] = [*recent[-7:], span]
        elif version:
            evidence["spans"] = [span]
        recorded[doc] = evidence
        if prior != evidence:
            updates.append({"key": key, "action": "set", "value": evidence})
    if "session_state" not in event:
        seen = _session_reads.setdefault(conversation_id, {})
        _session_reads.move_to_end(conversation_id)
        seen.update(recorded)
        while len(_session_reads) > _READS_KEPT_SESSIONS:
            _session_reads.popitem(last=False)
    return {"result": "ALLOW", "state_updates": updates} if updates else None


def _required_docs_before_long_work(event: _Json) -> _Json | None:
    """Record successful reads and deny known long-work calls until they are complete."""
    context = event.get("context")
    context = context if isinstance(context, dict) else {}
    conversation_id = context.get("conversation_id")
    if not isinstance(conversation_id, str):
        return None
    docs = required_document_paths(context.get("labels"))
    if not docs:
        return None
    if event["type"] == "tool_result":
        return _note_document_result(event, conversation_id, docs)
    name, args = _tool_call(event)
    long_work = name in _LONG_WORK_TOOLS or (
        name in _MANAGED_SHELLS and args.get("run_in_background") is True
    )
    if not long_work:
        return None
    persisted = event.get("session_state") or {}
    fallback: dict[str, object] = (
        {} if "session_state" in event else _session_reads.get(conversation_id, {})
    )
    local = _local_document_workspace(event)
    missing = [
        doc
        for doc in docs
        if not _current_read(
            persisted.get(_read_key(conversation_id, doc), fallback.get(doc)),
            local,
            doc,
        )
    ]
    if not missing:
        return None
    return _decision(
        "DENY",
        "Read the required documents before planning, delegating, or starting background work: "
        f"{', '.join(missing)}. Read individually or use head/tail with file headers.",
    )


# Add later P0 tool-call rules here; the first non-None decision wins.
_RULES: tuple[Callable[[_Json], _Json | None], ...] = (
    _deny_approval_skipping_spawn,
    # Missing evidence must block before a background command can ask for approval.
    _required_docs_before_long_work,
    _shell_approval_rule,
)


def harness_controls(event: _Json, config: dict[str, str] | None = None) -> _Json:
    """
    Evaluate every harness control rule against a tool call.

    :param config: Local workspace from the session record, when available.
    :param event: V0 policy event; each rule reads what it needs (tool call, labels, usage).
    :returns: The first rule's decision, else ALLOW (also when a rule raises).
    """
    if config and config.get("document_root"):
        event = {**event, "_document_root": config["document_root"]}
    elif config and config.get("workspace"):
        event = {
            **event,
            "_document_workspace": config["workspace"],
            "_script_host_id": config.get("script_host_id"),
        }
    if not isinstance(event.get("data"), dict):
        return _ALLOW
    if event.get("type") == "tool_result":
        return _required_docs_before_long_work(event) or _ALLOW
    if event.get("type") != "tool_call":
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
