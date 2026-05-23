from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal

import structlog

logger = structlog.get_logger(__name__)

type _RawKind = Literal["thinking_delta", "text_delta", "retry", "compacting", "error", "end"]
type _PublicKind = Literal["thinking", "text", "retry", "compacting", "error", "end"]

_STREAM_TIMEOUT: int = 60


@dataclass(frozen=True, slots=True)
class StreamEvent:
    kind: _PublicKind | _RawKind
    text: str


def parse_stream_line(line: str) -> StreamEvent | None:
    if not line:
        return None
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None

    event_type = data.get("type")

    if event_type == "system":
        subtype = data.get("subtype")
        if subtype == "api_retry":
            attempt = data.get("attempt", "?")
            max_retries = data.get("max_retries", "?")
            return StreamEvent(kind="retry", text=f"{attempt}/{max_retries}")
        if subtype == "compact_boundary":
            return StreamEvent(kind="compacting", text="")
        return None

    if event_type == "stream_event":
        event = data.get("event", {})
        if event.get("type") == "content_block_delta":
            delta = event.get("delta", {})
            delta_type = delta.get("type")
            if delta_type == "thinking_delta":
                return StreamEvent(kind="thinking_delta", text=delta.get("thinking", ""))
            if delta_type == "text_delta":
                return StreamEvent(kind="text_delta", text=delta.get("text", ""))
        return None

    if event_type == "result":
        if data.get("is_error"):
            return StreamEvent(kind="error", text=data.get("error", "Unknown error"))
        return StreamEvent(kind="end", text=data.get("result", ""))

    return None


class ClaudeProcessManager:
    __slots__ = ("_cwd", "_processes")

    def __init__(self, cwd: str) -> None:
        self._cwd = cwd
        self._processes: dict[int, asyncio.subprocess.Process] = {}

    async def start(self, telegram_id: int) -> None:
        await self.stop(telegram_id)
        proc = await asyncio.create_subprocess_exec(
            "claude",
            "-p",
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--verbose",
            "--model", "sonnet",
            "--cwd", self._cwd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        self._processes[telegram_id] = proc
        logger.info("qa_process_started", tid=telegram_id, pid=proc.pid)

    async def stop(self, telegram_id: int) -> None:
        proc = self._processes.pop(telegram_id, None)
        if proc is None:
            return
        proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), timeout=5)
        except TimeoutError:
            proc.kill()
        logger.info("qa_process_stopped", tid=telegram_id)

    def is_alive(self, telegram_id: int) -> bool:
        proc = self._processes.get(telegram_id)
        return proc is not None and proc.returncode is None

    async def stop_all(self) -> None:
        tids = list(self._processes.keys())
        for tid in tids:
            await self.stop(tid)

    async def send(self, telegram_id: int, question: str) -> AsyncIterator[StreamEvent]:
        if not self.is_alive(telegram_id):
            await self.start(telegram_id)

        proc = self._processes[telegram_id]
        assert proc.stdin is not None
        assert proc.stdout is not None

        msg = json.dumps({"type": "user", "message": {"role": "user", "content": question}})
        proc.stdin.write((msg + "\n").encode())
        await proc.stdin.drain()

        thinking = ""
        answer = ""

        try:
            async with asyncio.timeout(_STREAM_TIMEOUT):
                async for raw_line in proc.stdout:
                    line = raw_line.decode().strip()
                    if not line:
                        continue
                    raw = parse_stream_line(line)
                    if raw is None:
                        continue
                    if raw.kind == "thinking_delta":
                        thinking += raw.text
                        yield StreamEvent(kind="thinking", text=thinking)
                    elif raw.kind == "text_delta":
                        answer += raw.text
                        yield StreamEvent(kind="text", text=answer)
                    elif raw.kind == "end":
                        yield StreamEvent(kind="end", text=raw.text or answer)
                        return
                    elif raw.kind == "error":
                        yield StreamEvent(kind="error", text=raw.text)
                        return
                    else:
                        yield StreamEvent(kind=raw.kind, text=raw.text)
        except TimeoutError:
            logger.warning("qa_stream_timeout", tid=telegram_id)
            yield StreamEvent(kind="error", text="timeout")
            return

        yield StreamEvent(kind="end", text=answer)
