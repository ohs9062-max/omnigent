"""Bounded, non-executing inspection of literal commands in local project scripts."""

from __future__ import annotations

import ast
import os
import shlex
import stat
from collections.abc import Iterator
from pathlib import Path

from omnigent.policies.builtins._shell import (
    SHELL_INTERPRETERS,
    UnsupportedShellSyntax,
    real_invocation_tokens,
    split_command_segments,
    unwrap_shell_command,
)

_MAX_FILES = 4
_MAX_BYTES = 16384
_PY_CALLS = {"run", "Popen", "call", "check_call", "check_output"}


def _python_commands(source: str) -> Iterator[str]:
    """Inspect explicit subprocess argv and shell literals without importing the script."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return
    # Follow direct calls to local functions once, skipping unused function bodies.
    functions = {
        n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    pending: list[ast.AST] = list(tree.body)
    while pending:
        node = pending.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        pending.extend(ast.iter_child_nodes(node))
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name):
            fn = functions.pop(node.func.id, None)
            if fn is not None:
                pending.extend(fn.body)

            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
            continue
        system = func.value.id == "os" and func.attr == "system"
        if not system and (func.value.id != "subprocess" or func.attr not in _PY_CALLS):
            continue
        key = "command" if system else "args"
        arg = (
            node.args[0]
            if node.args
            else next((k.value for k in node.keywords if k.arg == key), None)
        )
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            if system or any(
                k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                for k in node.keywords
            ):
                yield arg.value
        elif isinstance(arg, (ast.Tuple, ast.List)):
            words = [
                v.value
                for v in arg.elts
                if isinstance(v, ast.Constant) and isinstance(v.value, str)
            ]
            if words and len(words) == len(arg.elts):
                yield shlex.join(words)


def _project_path(root: Path, path: Path) -> Path | None:
    """Collapse internal parent references only through actual non-link directories."""
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return None
    if not parts or len(parts) > 32 or parts[-1] == "..":
        return None
    if ".." not in parts:
        return path
    # Check cancelled components too. Pure normpath would silently treat
    # link/../job.sh as a project file even if link points outside the tree.
    directory = root
    for part in parts[:-1]:
        if part == "..":
            if directory == root:
                return None
            directory = directory.parent
        else:
            directory /= part
            try:
                if not stat.S_ISDIR(directory.lstat().st_mode):
                    return None
            except (OSError, ValueError):
                return None
    return directory / parts[-1]


def _source(root: Path, path: Path) -> str | None:
    from omnigent.tools.builtins.upload_file import _open_beneath

    try:
        parts = path.relative_to(root).parts
        if not parts or ".." in parts or len(parts) > 32:
            return None
        with os.fdopen(_open_beneath(root, parts), "rb") as handle:
            info = os.fstat(handle.fileno())
            if stat.S_ISREG(info.st_mode) and info.st_size <= _MAX_BYTES:
                return handle.read(_MAX_BYTES).decode("utf-8")
    except (OSError, ValueError):
        pass
    return None


def script_commands(command: str, workspace: str, cwd: str, host_id: str | None) -> Iterator[str]:
    """Follow simple local launch chains, keeping the caller's working directory."""
    if os.name != "posix" or not os.path.isabs(workspace) or len(command) > _MAX_BYTES:
        return
    root = Path(workspace)
    sources: dict[Path, str | None] = {}
    seen: set[tuple[Path, Path, bool]] = set()
    attempts = 0
    pending = [(command, root / cwd, 0)]
    while pending:
        text, directory, depth = pending.pop()
        try:
            segments = split_command_segments(text)
        except UnsupportedShellSyntax as exc:
            segments = exc.completed_segments
        for segment in segments[:128]:
            try:
                argv = real_invocation_tokens(shlex.split(segment, comments=True))
            except ValueError:
                continue
            if not argv:
                continue
            head = os.path.basename(argv[0])
            if head == "cd" and len(argv) == 2:
                directory /= argv[1]
                continue
            if depth >= 4:
                continue
            body = unwrap_shell_command(argv)
            if body is not None:
                if len(pending) < 16:
                    pending.append((body, directory, depth + 1))
                continue
            python = head in {"python", "python3"}
            if head in SHELL_INTERPRETERS or python or head in {".", "source"}:
                args = argv[1:]
                while args and args[0] in {"--", "-e", "-x", "-u", "-eu", "-eux", "-B"}:
                    args = args[1:]
                if not args or args[0].startswith("-"):
                    continue
                path = directory / args[0]
            elif "/" in argv[0] and head.endswith((".sh", ".bash", ".py")):
                path = directory / argv[0]
                python = head.endswith(".py")
            else:
                continue
            if attempts >= 16:
                return
            if not attempts and host_id:
                from omnigent.host.identity import workspace_host_matches

                if not workspace_host_matches(host_id):
                    return
            attempts += 1
            project_path = _project_path(root, path)
            if project_path is None:
                continue
            # A single launcher can invoke different files in different workdirs.
            invocation = (project_path, directory, python)
            if invocation in seen:
                continue
            seen.add(invocation)
            if project_path not in sources:
                if len(sources) >= _MAX_FILES:
                    continue
                sources[project_path] = _source(root, project_path)
            source = sources[project_path]
            if not source:
                continue
            if python:
                source = "\n".join(_python_commands(source))
            else:
                source = "\n".join(
                    line for line in source.splitlines() if not line.lstrip().startswith("#")
                )
            if source:
                yield source
                pending.append((source, directory, depth + 1))
