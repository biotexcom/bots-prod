from __future__ import annotations

import json

import pytest

from qa.services.qa_process_manager import StreamEvent, parse_stream_line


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
        line = json.dumps({
            "type": "stream_event",
            "event": {
                "type": "content_block_delta",
                "index": 0,
                "delta": {"type": "thinking_delta", "thinking": "Let me think"},
            },
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "thinking_delta"
        assert result.text == "Let me think"

    def test_text_delta(self) -> None:
        line = json.dumps({
            "type": "stream_event",
            "event": {
                "type": "content_block_delta",
                "index": 1,
                "delta": {"type": "text_delta", "text": "Here is the answer"},
            },
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "text_delta"
        assert result.text == "Here is the answer"

    def test_api_retry(self) -> None:
        line = json.dumps({
            "type": "system",
            "subtype": "api_retry",
            "attempt": 3,
            "max_retries": 10,
            "retry_delay_ms": 4000,
            "error_status": 429,
            "error": "rate_limit",
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "retry"
        assert result.text == "3/10"

    def test_compact_boundary(self) -> None:
        line = json.dumps({
            "type": "system",
            "subtype": "compact_boundary",
            "trigger": "auto",
            "pre_tokens": 180000,
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "compacting"

    def test_result_success(self) -> None:
        line = json.dumps({
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": "Full answer text here",
            "duration_ms": 5200,
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "end"
        assert result.text == "Full answer text here"

    def test_result_error(self) -> None:
        line = json.dumps({
            "type": "result",
            "subtype": "error",
            "is_error": True,
            "error": "You've hit your session limit",
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "error"
        assert "session limit" in result.text

    def test_result_max_turns(self) -> None:
        line = json.dumps({
            "type": "result",
            "subtype": "max_turns",
            "is_error": False,
            "result": "Partial answer",
        })
        result = parse_stream_line(line)
        assert result is not None
        assert result.kind == "end"
        assert result.text == "Partial answer"

    def test_system_init_skipped(self) -> None:
        line = json.dumps({"type": "system", "subtype": "init", "session_id": "abc"})
        assert parse_stream_line(line) is None

    def test_assistant_message_skipped(self) -> None:
        line = json.dumps({
            "type": "assistant",
            "message": {"role": "assistant", "content": [{"type": "text", "text": "hi"}]},
        })
        assert parse_stream_line(line) is None

    def test_content_block_start_skipped(self) -> None:
        line = json.dumps({
            "type": "stream_event",
            "event": {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "thinking", "thinking": ""},
            },
        })
        assert parse_stream_line(line) is None

    def test_malformed_json_returns_none(self) -> None:
        assert parse_stream_line("not json at all") is None

    def test_empty_line_returns_none(self) -> None:
        assert parse_stream_line("") is None
