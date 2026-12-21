"""Tests for UTF-8-safe ``sys_os_*`` tool result serialization."""

from __future__ import annotations

import json
import logging
from typing import cast

import pytest

from omnigent.inner.os_env import OSEnvironment
from omnigent.tools.base import ToolContext
from omnigent.tools.builtins.os_env import SysOsReadTool


class _FakeOSEnvironment:
    def __init__(
        self,
        result: dict[str, object] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._result = result or {}
        self._error = error

    async def read(self, **kwargs: object) -> dict[str, object]:
        del kwargs
        if self._error is not None:
            raise self._error
        return self._result


def test_invoke_keeps_unicode_readable_and_surrogates_transport_safe(
    tool_ctx: ToolContext,
) -> None:
    result = {"content": "Привет 世界", "path": "recording-\udcff.txt"}
    tool = SysOsReadTool(cast(OSEnvironment, _FakeOSEnvironment(result=result)))

    serialized = tool.invoke(json.dumps({"path": "recording.txt"}), tool_ctx)

    assert "Привет 世界" in serialized
    assert "\\udcff" in serialized
    serialized.encode("utf-8")
    assert json.loads(serialized) == result


def test_invoke_error_keeps_unicode_readable_and_surrogates_transport_safe(
    caplog: pytest.LogCaptureFixture,
    tool_ctx: ToolContext,
) -> None:
    error = RuntimeError("ошибка для recording-\udcff.txt")
    tool = SysOsReadTool(cast(OSEnvironment, _FakeOSEnvironment(error=error)))

    caplog.set_level(logging.CRITICAL + 1, logger="omnigent.tools.builtins.os_env")
    serialized = tool.invoke(json.dumps({"path": "recording.txt"}), tool_ctx)

    assert "ошибка" in serialized
    assert "\\udcff" in serialized
    serialized.encode("utf-8")
    assert json.loads(serialized) == {"error": str(error)}


def test_versioned_read_skips_resending_only_the_same_text_range(tool_ctx: ToolContext) -> None:
    result = {"content": "first section", "encoding": "utf-8", "path": "/doc", "offset": 1}
    tool = SysOsReadTool(cast(OSEnvironment, _FakeOSEnvironment(result=result)))

    def read(**args: object) -> dict[str, object]:
        return json.loads(tool.invoke(json.dumps({"path": "/doc", **args}), tool_ctx))

    assert read() == result
    first = read(fingerprint=True)
    repeated = read(if_unchanged=first["version"])
    assert repeated == {
        "encoding": "utf-8",
        "path": "/doc",
        "offset": 1,
        "version": first["version"],
        "unchanged": True,
    }

    result["offset"] = 2
    other_range = read(if_unchanged=first["version"])
    assert other_range["content"] == "first section" and other_range["version"] != first["version"]
    result.update(offset=1, content="revised section")
    changed = read(if_unchanged=first["version"])
    assert changed["content"] == "revised section" and changed["version"] != first["version"]
