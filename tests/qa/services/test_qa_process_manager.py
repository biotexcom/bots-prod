from __future__ import annotations

import json

import pytest

from libs.services.claude_process_manager import StreamEvent, parse_stream_line


class TestStreamEvent:
    def test_frozen(self) -> None:
        ev = StreamEvent(kind="text", text="hello")
        with pytest.raises(AttributeError):
            ev.kind = "thinking"  # type: ignore[misc]

    def test_slots(self) -> None:
        ev = StreamEvent(kind="end", text="done")
        assert not hasattr(ev, "__dict__")


class TestParseStreamLine:
    def test_thinking_delta(self) -> None:
        line = json.dumps(
            {
                "type": "stream_event",
                "event": {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "thinking_delta", "thinking": "Let me think"},
                },
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "thinking_delta"
        assert result.text == "Let me think"

    def test_text_delta(self) -> None:
        line = json.dumps(
            {
                "type": "stream_event",
                "event": {
                    "type": "content_block_delta",
                    "index": 1,
                    "delta": {"type": "text_delta", "text": "Here is the answer"},
                },
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "text_delta"
        assert result.text == "Here is the answer"

    def test_api_retry(self) -> None:
        line = json.dumps(
            {
                "type": "system",
                "subtype": "api_retry",
                "attempt": 3,
                "max_retries": 10,
                "retry_delay_ms": 4000,
                "error_status": 429,
                "error": "rate_limit",
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "retry"
        assert result.text == "3/10"

    def test_compact_boundary(self) -> None:
        line = json.dumps(
            {
                "type": "system",
                "subtype": "compact_boundary",
                "trigger": "auto",
                "pre_tokens": 180000,
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "compacting"

    def test_result_success(self) -> None:
        line = json.dumps(
            {
                "type": "result",
                "subtype": "success",
                "is_error": False,
                "result": "Full answer text here",
                "duration_ms": 5200,
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "end"
        assert result.text == "Full answer text here"

    def test_result_error(self) -> None:
        line = json.dumps(
            {
                "type": "result",
                "subtype": "error",
                "is_error": True,
                "error": "You've hit your session limit",
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "error"
        assert "session limit" in result.text

    def test_result_max_turns(self) -> None:
        line = json.dumps(
            {
                "type": "result",
                "subtype": "max_turns",
                "is_error": False,
                "result": "Partial answer",
            }
        )
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "end"
        assert result.text == "Partial answer"

    def test_system_init_skipped(self) -> None:
        line = json.dumps({"type": "system", "subtype": "init", "session_id": "abc"})
        assert parse_stream_line(line) is None

    def test_assistant_message_skipped(self) -> None:
        line = json.dumps(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "hi"}],
                },
            }
        )
        result = parse_stream_line(line)
        assert result == StreamEvent(kind="text", text="hi")

    def test_content_block_start_skipped(self) -> None:
        line = json.dumps(
            {
                "type": "stream_event",
                "event": {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {"type": "thinking", "thinking": ""},
                },
            }
        )
        assert parse_stream_line(line) is None

    def test_malformed_json_returns_none(self) -> None:
        assert parse_stream_line("not json at all") is None

    def test_empty_line_returns_none(self) -> None:
        assert parse_stream_line("") is None


from unittest.mock import AsyncMock, patch

from libs.services.claude_process_manager import ClaudeProcessManager
from tests.qa.conftest import make_mock_process


class TestClaudeProcessManagerLifecycle:
    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_start_creates_process(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process()
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)
        assert mgr.is_alive(42)
        mock_exec.assert_awaited_once()

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_stop_terminates_process(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process()
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)
        await mgr.stop(42)
        assert not mgr.is_alive(42)
        proc.terminate.assert_called_once()

    async def test_stop_nonexistent_is_noop(self) -> None:
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.stop(999)

    def test_is_alive_false_when_not_started(self) -> None:
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        assert not mgr.is_alive(42)

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_is_alive_false_after_crash(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process(returncode=1)
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)
        assert not mgr.is_alive(42)

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_stop_all(self, mock_exec: AsyncMock) -> None:
        proc1 = make_mock_process()
        proc2 = make_mock_process()
        mock_exec.side_effect = [proc1, proc2]
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(1)
        await mgr.start(2)
        await mgr.stop_all()
        assert not mgr.is_alive(1)
        assert not mgr.is_alive(2)

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_stop_background_creates_task(self, mock_exec: AsyncMock) -> None:
        import asyncio

        proc = make_mock_process()
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)
        mgr.stop_background(42)
        assert len(mgr._pending_stops) == 1
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(mgr._pending_stops) == 0
        assert not mgr.is_alive(42)


class TestClaudeProcessManagerSend:
    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_normal_answer(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process(
            [
                {"type": "system", "subtype": "init", "session_id": "s1"},
                {
                    "type": "stream_event",
                    "event": {
                        "type": "content_block_delta",
                        "index": 0,
                        "delta": {"type": "thinking_delta", "thinking": "Hmm"},
                    },
                },
                {
                    "type": "stream_event",
                    "event": {
                        "type": "content_block_delta",
                        "index": 1,
                        "delta": {"type": "text_delta", "text": "Hello "},
                    },
                },
                {
                    "type": "stream_event",
                    "event": {
                        "type": "content_block_delta",
                        "index": 1,
                        "delta": {"type": "text_delta", "text": "world"},
                    },
                },
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "Hello world",
                },
            ]
        )
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        # run_once ignores per-token deltas → send() no longer yields text/thinking;
        # only the terminal `end` (with the full result) is surfaced.
        events = [ev async for ev in mgr.send(42, "question?")]
        kinds = [e.kind for e in events]
        assert "thinking" not in kinds
        assert "text" not in kinds
        assert "end" in kinds
        end_event = next(e for e in events if e.kind == "end")
        assert end_event.text == "Hello world"

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_accumulates_text_deltas_into_end_fallback(
        self, mock_exec: AsyncMock
    ) -> None:
        # No explicit `result` line → text_deltas accumulate into the final `end`
        # event when stdout closes (the empty-result fallback). Deltas are no
        # longer yielded individually.
        proc = make_mock_process(
            [
                {
                    "type": "stream_event",
                    "event": {
                        "type": "content_block_delta",
                        "index": 1,
                        "delta": {"type": "text_delta", "text": "A"},
                    },
                },
                {
                    "type": "stream_event",
                    "event": {
                        "type": "content_block_delta",
                        "index": 1,
                        "delta": {"type": "text_delta", "text": "B"},
                    },
                },
            ]
        )
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        events = [ev async for ev in mgr.send(42, "q")]
        assert [e.kind for e in events if e.kind == "text"] == []
        assert events[-1].kind == "end"
        assert events[-1].text == "AB"

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_error_result(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process(
            [
                {
                    "type": "result",
                    "subtype": "error",
                    "is_error": True,
                    "error": "session limit",
                },
            ]
        )
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        events = [ev async for ev in mgr.send(42, "q")]
        assert events[-1].kind == "error"
        assert "session limit" in events[-1].text

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_retry_events(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process(
            [
                {
                    "type": "system",
                    "subtype": "api_retry",
                    "attempt": 1,
                    "max_retries": 10,
                },
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "ok",
                },
            ]
        )
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        events = [ev async for ev in mgr.send(42, "q")]
        retry_events = [e for e in events if e.kind == "retry"]
        assert len(retry_events) == 1
        assert retry_events[0].text == "1/10"

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_compacting_event(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process(
            [
                {
                    "type": "system",
                    "subtype": "compact_boundary",
                    "trigger": "auto",
                    "pre_tokens": 180000,
                },
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "ok",
                },
            ]
        )
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        events = [ev async for ev in mgr.send(42, "q")]
        assert any(e.kind == "compacting" for e in events)

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_spawns_fresh_process_per_question(
        self, mock_exec: AsyncMock
    ) -> None:
        # Process-per-question (design §2.1): every send() spawns a FRESH process,
        # even when a prior one is still alive — no warm reuse, no 2nd stdin write.
        first_proc = make_mock_process(returncode=None)  # alive
        answer_proc = make_mock_process(
            [
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "fresh",
                },
            ]
        )
        mock_exec.side_effect = [first_proc, answer_proc]
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        events = [ev async for ev in mgr.send(42, "q")]
        assert any(e.kind == "end" for e in events)
        # 1 manual start + 1 fresh spawn inside send() == 2 spawns.
        assert mock_exec.await_count == 2

    @patch("libs.services.claude_process_manager.asyncio.create_subprocess_exec")
    async def test_send_stdout_closes_early(self, mock_exec: AsyncMock) -> None:
        proc = make_mock_process([])
        mock_exec.return_value = proc
        mgr = ClaudeProcessManager(cwd="/tmp/qa")
        await mgr.start(42)

        events = [ev async for ev in mgr.send(42, "q")]
        assert events[-1].kind == "end"
