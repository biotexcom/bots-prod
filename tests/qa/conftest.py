from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock


class FakeStdout:
    def __init__(self, lines: list[dict[str, Any]]) -> None:
        self._data = [json.dumps(line).encode() + b"\n" for line in lines]
        self._index = 0

    def __aiter__(self) -> FakeStdout:
        return self

    async def __anext__(self) -> bytes:
        if self._index >= len(self._data):
            raise StopAsyncIteration
        line = self._data[self._index]
        self._index += 1
        return line

    async def readline(self) -> bytes:
        # Mirror asyncio.StreamReader.readline: each queued line, then b"" at EOF
        # (process-per-question reads stdout via readline + per-read idle timeout).
        if self._index >= len(self._data):
            return b""
        line = self._data[self._index]
        self._index += 1
        return line


def make_mock_process(
    stdout_lines: list[dict[str, Any]] | None = None,
    *,
    returncode: int | None = None,
) -> AsyncMock:
    proc = AsyncMock()
    proc.returncode = returncode
    proc.stdin = MagicMock()
    proc.stdin.write = MagicMock()
    proc.stdin.drain = AsyncMock()
    proc.stdout = FakeStdout(stdout_lines or [])
    stderr_mock = AsyncMock()
    stderr_mock.read = AsyncMock(return_value=b"")
    proc.stderr = stderr_mock
    proc.terminate = MagicMock()
    proc.kill = MagicMock()
    proc.wait = AsyncMock()
    return proc
