import asyncio
import json
import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from structlog.testing import capture_logs

from libs.services import claude_process_manager as cpm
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


# --- process-per-question + per-read idle-timeout (Task A) ---


class _FakeStdout:
    """readline() yields each queued line after `gap` seconds, then EOF (b'')."""

    def __init__(self, lines: list[bytes], gap: float) -> None:
        self._lines = lines
        self._gap = gap
        self._i = 0

    async def readline(self) -> bytes:
        if self._i >= len(self._lines):
            return b""
        await asyncio.sleep(self._gap)
        line = self._lines[self._i]
        self._i += 1
        return line


class _FakeStdin:
    def write(self, _data: bytes) -> None: ...

    async def drain(self) -> None: ...


class _FakeProc:
    def __init__(self, stdout: object) -> None:
        self.stdin = _FakeStdin()
        self.stdout = stdout
        self.stderr = None
        self.pid = 4321
        self.returncode: int | None = None

    def terminate(self) -> None:
        self.returncode = -15

    def kill(self) -> None:
        self.returncode = -9

    async def wait(self) -> int:
        self.returncode = self.returncode or 0
        return self.returncode


def _result_line(text: str) -> bytes:
    return (json.dumps({"type": "result", "result": text}) + "\n").encode()


async def _collect(
    mgr: ClaudeProcessManager, tid: int, prompt: str
) -> list[StreamEvent]:
    return [e async for e in mgr.send(tid, prompt)]


def _compact_boundary_line() -> bytes:
    payload = {"type": "system", "subtype": "compact_boundary"}
    return (json.dumps(payload) + "\n").encode()


@pytest.mark.asyncio
async def test_idle_window_is_per_read_not_whole_answer() -> None:
    # 3 lines, each 0.03s apart (total 0.09s > a hypothetical small whole-answer
    # cap) but each gap < the 0.05s per-read window → NO cut, end delivered.
    stdout = _FakeStdout(
        [
            _compact_boundary_line(),
            _compact_boundary_line(),
            _result_line("done"),
        ],
        gap=0.03,
    )
    proc = _FakeProc(stdout)

    mgr = ClaudeProcessManager(cwd="/tmp")
    with (
        patch.object(cpm, "_STREAM_IDLE_TIMEOUT", 0.05),
        patch("asyncio.create_subprocess_exec", return_value=proc),
    ):
        events = await _collect(mgr, 111, "hi")

    kinds = [e.kind for e in events]
    assert "end" in kinds
    assert events[-1].kind == "end"
    assert events[-1].text == "done"


@pytest.mark.asyncio
async def test_idle_timeout_fires_on_silence() -> None:
    class _HangStdout:
        async def readline(self) -> bytes:
            await asyncio.Event().wait()  # never returns
            return b""

    proc = _FakeProc(_HangStdout())
    mgr = ClaudeProcessManager(cwd="/tmp")
    with (
        patch.object(cpm, "_STREAM_IDLE_TIMEOUT", 0.02),
        patch("asyncio.create_subprocess_exec", return_value=proc),
        capture_logs() as cap,
    ):
        events = await _collect(mgr, 222, "hi")
        # Drain the fire-and-forget reap scheduled in send()'s finally.
        await asyncio.gather(*mgr._pending_stops, return_exceptions=True)

    assert events[-1].kind == "error"
    assert events[-1].text == "timeout"
    # process was reaped (terminate/kill called via finally → stop)
    assert proc.returncode is not None
    timeouts = [e for e in cap if e["event"] == "claude_process_stream_timeout"]
    assert len(timeouts) == 1
    assert timeouts[0]["idle_s"] == 0.02


@pytest.mark.asyncio
async def test_send_reaps_process_in_finally_on_normal_end() -> None:
    # Process-per-question: each send() spawns fresh and reaps on exit.
    proc = _FakeProc(_FakeStdout([_result_line("ok")], gap=0.0))
    mgr = ClaudeProcessManager(cwd="/tmp")
    with patch("asyncio.create_subprocess_exec", return_value=proc):
        events = await _collect(mgr, 333, "hi")
        await asyncio.gather(*mgr._pending_stops, return_exceptions=True)

    assert events[-1].kind == "end"
    assert proc.returncode is not None
    assert mgr.is_alive(333) is False


@pytest.mark.asyncio
async def test_cancel_mid_send_reaps_process() -> None:
    # The load-bearing /start guarantee: cancelling the runner task mid-answer
    # must reap the OS process via aclosing → send()'s finally → stop_background.
    # A `claude -p` process never exits on its own after one answer — a regression
    # here leaks a live process per /start-mid-answer.
    class _HangStdout:
        async def readline(self) -> bytes:
            await asyncio.Event().wait()  # stream never ends
            return b""

    proc = _FakeProc(_HangStdout())
    mgr = ClaudeProcessManager(cwd="/tmp")

    async def _consume() -> None:
        import contextlib as _ctx

        async with _ctx.aclosing(mgr.send(555, "hi")) as stream:
            async for _ in stream:
                pass

    with patch("asyncio.create_subprocess_exec", return_value=proc):
        task = asyncio.create_task(_consume())
        await asyncio.sleep(0.05)  # let send() write stdin and start reading
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await asyncio.gather(*mgr._pending_stops, return_exceptions=True)

    assert proc.returncode is not None  # terminate/kill reached the process
    assert mgr.is_alive(555) is False


@pytest.mark.asyncio
async def test_stop_escalates_to_kill_when_terminate_ignored() -> None:
    # A process that ignores SIGTERM must be SIGKILLed and the escalation logged.
    class _StubbornProc(_FakeProc):
        def terminate(self) -> None:
            pass  # ignores SIGTERM

        async def wait(self) -> int:
            if self.returncode is None:
                await asyncio.Event().wait()  # never exits on its own
            assert self.returncode is not None
            return self.returncode

    proc = _StubbornProc(_FakeStdout([], gap=0.0))
    mgr = ClaudeProcessManager(cwd="/tmp")
    mgr._processes[9] = proc  # type: ignore[assignment]

    with (
        patch(
            "libs.services.claude_process_manager.asyncio.wait_for",
            side_effect=TimeoutError,
        ),
        capture_logs() as cap,
    ):
        await mgr.stop(9)

    assert proc.returncode == -9  # kill() reached the process
    assert any(e["event"] == "claude_process_kill_escalated" for e in cap)


@pytest.mark.asyncio
async def test_stale_reaper_does_not_kill_fresh_process() -> None:
    # Identity-guarded reap: a cancelled send()'s late finally must not kill the
    # NEXT question's fresh process registered under the same tid.
    old_proc = _FakeProc(_FakeStdout([], gap=0.0))
    fresh_proc = _FakeProc(_FakeStdout([], gap=0.0))
    mgr = ClaudeProcessManager(cwd="/tmp")
    mgr._processes[5] = fresh_proc  # type: ignore[assignment]

    await mgr.stop(5, expected=old_proc)  # type: ignore[arg-type]

    assert fresh_proc.returncode is None  # untouched
    assert mgr.is_alive(5) is True


def test_send_emits_only_status_and_terminal_kinds() -> None:
    # Drift-lock: send()'s annotated StreamEvent type carries the full 8-kind
    # alphabet, but consumers (run_once's if/elif chain) silently DROP any kind
    # they don't handle — a refactor leaking a raw kind (text_delta/thinking…)
    # out of send() would lose data invisibly. Pin the emitted alphabet.
    import inspect

    src = inspect.getsource(ClaudeProcessManager.send)
    emitted = set(re.findall(r'yield StreamEvent\(kind="(\w+)"', src))
    assert emitted == {"retry", "compacting", "end", "error"}
