from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Literal

import structlog

logger = structlog.get_logger(__name__)

type _RawKind = Literal[
    "thinking_delta", "text_delta", "retry", "compacting", "error", "end"
]
type _PublicKind = Literal["thinking", "text", "retry", "compacting", "error", "end"]

# Per-read idle deadline (design §2.6): each stdout line resets the window;
# fires ONLY on real silence. Replaces the old whole-answer 60 s cap that cut
# long-but-healthy Opus answers. 120 s covers Opus thinking before its first token.
_STREAM_IDLE_TIMEOUT: float = 120.0

type ClaudeModel = Literal["sonnet", "opus"]
type StopReason = Literal["fresh_start", "confirm", "cancel", "error"]

MODEL_SONNET: ClaudeModel = "sonnet"
MODEL_OPUS: ClaudeModel = "opus"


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
                return StreamEvent(
                    kind="thinking_delta", text=delta.get("thinking", "")
                )
            if delta_type == "text_delta":
                return StreamEvent(kind="text_delta", text=delta.get("text", ""))
        return None

    if event_type == "assistant":
        message = data.get("message", {})
        content = message.get("content", [])
        for block in content:
            block_type = block.get("type")
            if block_type == "thinking":
                return StreamEvent(kind="thinking", text=block.get("thinking", ""))
            if block_type == "text":
                return StreamEvent(kind="text", text=block.get("text", ""))
        return None

    if event_type == "result":
        if data.get("is_error"):
            error_text = data.get("error") or data.get("subtype", "Unknown error")
            return StreamEvent(kind="error", text=error_text)
        return StreamEvent(kind="end", text=data.get("result", ""))

    return None


class ClaudeProcessManager:
    __slots__ = (
        "_cwd",
        "_max_turns",
        "_model",
        "_pending_stops",
        "_processes",
        "_tools",
    )

    def __init__(
        self,
        cwd: str,
        *,
        max_turns: int | None = 3,
        tools: str = "",
        model: ClaudeModel = MODEL_SONNET,
    ) -> None:
        # `tools`: "" disables all tools (the eager-rules normalizer needs none),
        # "default" enables all, or a name list like "Skill". `max_turns=None`
        # drops the cap (let the model decide when it is done) — required by the
        # QA assistant, whose Skills flow is specs-index → topic skill → answer
        # and so needs several tool-using turns. `model` selects the Claude model
        # alias (`sonnet` default; `opus` for the treatment normalizer). Defaults
        # preserve the legacy no-tools, 3-turn, sonnet behaviour for subclasses
        # that pass nothing.
        self._cwd = cwd
        self._max_turns = max_turns
        self._tools = tools
        self._model = model
        self._processes: dict[int, asyncio.subprocess.Process] = {}
        self._pending_stops: set[asyncio.Task[None]] = set()

    async def start(self, telegram_id: int) -> None:
        await self.stop(telegram_id)
        args = [
            "claude",
            "-p",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--include-partial-messages",
            "--verbose",
            "--model",
            self._model,
            "--tools",
            self._tools,
        ]
        if self._max_turns is not None:
            args += ["--max-turns", str(self._max_turns)]
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self._cwd,
        )
        self._processes[telegram_id] = proc
        logger.info(
            "claude_process_started",
            tid=telegram_id,
            pid=proc.pid,
            model=self._model,
        )

    async def stop(self, telegram_id: int, *, reason: StopReason | None = None) -> None:
        # `reason` (fresh_start / confirm / cancel / error) tags a deliberate
        # flow-terminal kill and emits `normalizer_process_killed`. Internal
        # callers (start/stop_all) pass nothing → only `claude_process_stopped`.
        proc = self._processes.pop(telegram_id, None)
        if proc is None:
            return
        try:
            proc.terminate()
        except ProcessLookupError:
            logger.debug("claude_process_already_dead", tid=telegram_id)
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=5)
        except TimeoutError:
            proc.kill()
        logger.info("claude_process_stopped", tid=telegram_id)
        if reason is not None:
            logger.info(
                "normalizer_process_killed",
                tid=telegram_id,
                model=self._model,
                reason=reason,
            )

    def is_alive(self, telegram_id: int) -> bool:
        proc = self._processes.get(telegram_id)
        return proc is not None and proc.returncode is None

    def _on_stop_done(self, task: asyncio.Task[None]) -> None:
        self._pending_stops.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.exception(
                "claude_process_stop_error",
                exc_info=task.exception(),
            )

    def stop_background(
        self, telegram_id: int, *, reason: StopReason | None = None
    ) -> None:
        task = asyncio.create_task(
            self.stop(telegram_id, reason=reason),
            name=f"claude-stop-{telegram_id}",
        )
        self._pending_stops.add(task)
        task.add_done_callback(self._on_stop_done)

    async def stop_all(self) -> None:
        tids = list(self._processes.keys())
        for tid in tids:
            await self.stop(tid)

    async def send(
        self, telegram_id: int, question: str
    ) -> AsyncGenerator[StreamEvent, None]:
        # Process-per-question (design §2.1): a FRESH `claude -p` for every question,
        # exactly ONE stdin message, read stdout to completion, then exit. No second
        # stdin write → the #3187 stdin-hang cannot occur; the process lifetime ==
        # the request → the busy lock is self-healing.
        await self.start(telegram_id)
        proc = self._processes[telegram_id]
        assert proc.stdin is not None
        assert proc.stdout is not None

        msg = json.dumps(
            {"type": "user", "message": {"role": "user", "content": question}}
        )
        proc.stdin.write((msg + "\n").encode())
        await proc.stdin.drain()
        logger.info("claude_process_message_sent", tid=telegram_id, question=question)

        answer = ""

        try:
            while True:
                try:
                    raw_line = await asyncio.wait_for(
                        proc.stdout.readline(), _STREAM_IDLE_TIMEOUT
                    )
                except TimeoutError:
                    logger.warning(
                        "claude_process_stream_timeout",
                        tid=telegram_id,
                        idle_s=_STREAM_IDLE_TIMEOUT,
                    )
                    yield StreamEvent(kind="error", text="timeout")
                    return
                if not raw_line:  # EOF — stdout closed
                    break
                line = raw_line.decode().strip()
                if not line:
                    continue
                logger.debug(
                    "claude_process_raw_line", tid=telegram_id, line=line[:300]
                )
                raw = parse_stream_line(line)
                if raw is None:
                    continue
                # run_once ignores per-token deltas; accumulate `answer` as the
                # empty-`result` fallback and surface only status/terminal events.
                if raw.kind == "text_delta":
                    answer += raw.text
                elif raw.kind == "text":
                    answer = raw.text or answer
                elif raw.kind in ("thinking", "thinking_delta"):
                    continue
                elif raw.kind == "retry":
                    yield StreamEvent(kind="retry", text=raw.text)
                elif raw.kind == "compacting":
                    yield StreamEvent(kind="compacting", text="")
                elif raw.kind == "end":
                    logger.info(
                        "claude_process_stream_end",
                        tid=telegram_id,
                        answer_len=len(raw.text or answer),
                    )
                    yield StreamEvent(kind="end", text=raw.text or answer)
                    return
                elif raw.kind == "error":
                    logger.warning(
                        "claude_process_stream_error",
                        tid=telegram_id,
                        error=raw.text,
                    )
                    yield StreamEvent(kind="error", text=raw.text)
                    return

            stderr_text = ""
            if proc.stderr:
                try:
                    stderr_data = await asyncio.wait_for(
                        proc.stderr.read(4096), timeout=2
                    )
                    stderr_text = stderr_data.decode(errors="replace")
                except (TimeoutError, OSError):
                    pass
            logger.warning(
                "claude_process_stdout_closed",
                tid=telegram_id,
                answer_len=len(answer),
                stderr=stderr_text[:500],
            )
            yield StreamEvent(kind="end", text=answer)
        finally:
            # Reap the short-lived process on every exit (end / error / timeout /
            # caller-cancel). stop_background is free if it already exited. With
            # aclosing() at the call site this finally runs on cancel too, so a
            # cancelled runner task (e.g. /start mid-answer) still reaps the OS proc.
            self.stop_background(telegram_id)
            logger.info("claude_process_finished", tid=telegram_id)
