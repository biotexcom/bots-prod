import pytest

from libs.services.claude_process_manager import (
    ClaudeProcessManager,
    StreamEvent,
    parse_stream_line,
)


def test_parse_stream_line_text_delta():
    line = '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"hello"}}}'
    result = parse_stream_line(line)
    assert result == StreamEvent(kind="text_delta", text="hello")


def test_parse_stream_line_result_end():
    line = '{"type":"result","is_error":false,"result":"final answer"}'
    result = parse_stream_line(line)
    assert result == StreamEvent(kind="end", text="final answer")


def test_parse_stream_line_error():
    line = '{"type":"result","is_error":true,"error":"rate limited"}'
    result = parse_stream_line(line)
    assert result == StreamEvent(kind="error", text="rate limited")


def test_parse_stream_line_empty():
    assert parse_stream_line("") is None


def test_parse_stream_line_invalid_json():
    assert parse_stream_line("not json") is None


def test_is_alive_no_process():
    pm = ClaudeProcessManager(cwd="/tmp")
    assert pm.is_alive(123) is False


@pytest.mark.asyncio
async def test_stop_nonexistent():
    pm = ClaudeProcessManager(cwd="/tmp")
    await pm.stop(999)
