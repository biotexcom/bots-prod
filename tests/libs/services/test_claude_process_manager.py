import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from structlog.testing import capture_logs

from libs.services.claude_process_manager import (
    MODEL_OPUS,
    MODEL_SONNET,
    ClaudeProcessManager,
    StreamEvent,
    parse_stream_line,
)


def _capture_argv(monkeypatch: pytest.MonkeyPatch) -> dict[str, tuple[str, ...]]:
    captured: dict[str, tuple[str, ...]] = {}

    async def fake_exec(*args: str, **_: object) -> MagicMock:
        captured["argv"] = args
        proc = MagicMock()
        proc.pid = 1
        return proc

    monkeypatch.setattr(
        "libs.services.claude_process_manager.asyncio.create_subprocess_exec",
        fake_exec,
    )
    return captured


def test_parse_stream_line_text_delta() -> None:
    line = (
        '{"type":"stream_event","event":{"type":"content_block_delta",'
        '"delta":{"type":"text_delta","text":"hello"}}}'
    )
    result = parse_stream_line(line)
    assert result == StreamEvent(kind="text_delta", text="hello")


def test_parse_stream_line_result_end() -> None:
    line = '{"type":"result","is_error":false,"result":"final answer"}'
    result = parse_stream_line(line)
    assert result == StreamEvent(kind="end", text="final answer")


def test_parse_stream_line_error() -> None:
    line = '{"type":"result","is_error":true,"error":"rate limited"}'
    result = parse_stream_line(line)
    assert result == StreamEvent(kind="error", text="rate limited")


def test_parse_stream_line_empty() -> None:
    assert parse_stream_line("") is None


def test_parse_stream_line_invalid_json() -> None:
    assert parse_stream_line("not json") is None


def test_is_alive_no_process() -> None:
    pm = ClaudeProcessManager(cwd="/tmp")
    assert pm.is_alive(123) is False


@pytest.mark.asyncio
async def test_stop_nonexistent() -> None:
    pm = ClaudeProcessManager(cwd="/tmp")
    await pm.stop(999)


@pytest.mark.asyncio
async def test_start_qa_argv_enables_skill_and_drops_turn_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The QA assistant ships обзвон as Claude Code Skills; it MUST be able to call
    # the Skill tool, and the specs-index → topic-skill → answer flow needs more
    # turns than a small cap. Reverting either silently breaks обзвон Q&A
    # (manifests only as error_max_turns at runtime), so lock both flags.
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp", max_turns=None, tools="Skill")
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--tools") + 1] == "Skill"
    assert "--max-turns" not in argv


@pytest.mark.asyncio
async def test_start_defaults_disable_tools_and_cap_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Defaults preserve the legacy no-tools, 3-turn behaviour so the eager-rules
    # normalizer (an empty subclass that passes nothing) is unaffected.
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp")
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--max-turns") + 1] == "3"


@pytest.mark.asyncio
async def test_start_defaults_to_sonnet_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp")
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--model") + 1] == MODEL_SONNET


@pytest.mark.asyncio
async def test_start_injects_opus_model_from_constructor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp", model=MODEL_OPUS)
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--model") + 1] == MODEL_OPUS


def _inject_live_process(pm: ClaudeProcessManager, tid: int) -> None:
    proc = MagicMock()
    proc.wait = AsyncMock(return_value=0)
    pm._processes[tid] = proc


@pytest.mark.asyncio
async def test_stop_with_reason_emits_killed_event() -> None:
    pm = ClaudeProcessManager(cwd="/tmp", model=MODEL_OPUS)
    _inject_live_process(pm, 7)
    with capture_logs() as cap:
        await pm.stop(7, reason="fresh_start")
    killed = [e for e in cap if e["event"] == "normalizer_process_killed"]
    assert len(killed) == 1
    assert killed[0]["tid"] == 7
    assert killed[0]["model"] == MODEL_OPUS
    assert killed[0]["reason"] == "fresh_start"


@pytest.mark.asyncio
async def test_stop_without_reason_emits_no_killed_event() -> None:
    pm = ClaudeProcessManager(cwd="/tmp")
    _inject_live_process(pm, 7)
    with capture_logs() as cap:
        await pm.stop(7)
    assert [e for e in cap if e["event"] == "normalizer_process_killed"] == []


@pytest.mark.asyncio
async def test_stop_background_forwards_reason() -> None:
    pm = ClaudeProcessManager(cwd="/tmp", model=MODEL_OPUS)
    _inject_live_process(pm, 7)
    with capture_logs() as cap:
        pm.stop_background(7, reason="cancel")
        await asyncio.gather(*pm._pending_stops)
    killed = [e for e in cap if e["event"] == "normalizer_process_killed"]
    assert len(killed) == 1
    assert killed[0]["reason"] == "cancel"
