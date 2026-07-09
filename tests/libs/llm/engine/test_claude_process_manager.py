# tests/libs/llm/engine/test_claude_process_manager.py
from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncGenerator, Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
import structlog.testing
from claude_agent_sdk.types import (
    AssistantMessage,
    MirrorErrorMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
)
from fakeredis.aioredis import FakeRedis

from libs.llm.engine.claude_process_manager import (
    MODEL_OPUS,
    ClaudeProcessManager,
    MediaAttachment,
    StreamEvent,
)
from libs.llm.engine.redis_session_store import RedisSessionStore

# ---- fakes (build REAL SDK message types — the engine matches on them) ------


def _result(
    sid: str = "sid-1",
    *,
    is_error: bool = False,
    result: str | None = "ok",
    subtype: str = "success",
) -> ResultMessage:
    return ResultMessage(
        subtype=subtype,
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=1,
        session_id=sid,
        result=result,
    )


def _fake_query(
    messages: list[Any] | Exception,
) -> tuple[Callable[..., AsyncGenerator[Any]], dict[str, Any]]:
    """Returns an async-generator factory mimicking claude_agent_sdk.query."""
    captured: dict[str, Any] = {}

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        captured["prompt"], captured["options"] = prompt, options
        captured.setdefault("calls", []).append(options)
        if isinstance(messages, Exception):
            raise messages
        for m in messages:
            yield m

    return fake, captured


def _store() -> RedisSessionStore:
    return RedisSessionStore(FakeRedis(decode_responses=True), surface="norm")


async def _collect(
    mgr: ClaudeProcessManager, tid: int = 1, q: str = "hi", **kw: Any
) -> list[StreamEvent]:
    return [e async for e in mgr.send(tid, q, **kw)]


# ---- options mapping --------------------------------------------------------


async def test_options_map_model_cwd_turns_and_tools_empty() -> None:
    fake, cap = _fake_query([_result()])
    # defaults: tools="", 3 turns
    mgr = ClaudeProcessManager(cwd="/x", model=MODEL_OPUS)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    opts = cap["options"]
    assert opts.model == "opus" and str(opts.cwd) == "/x"
    assert opts.max_turns == 3 and opts.tools == []
    assert opts.max_buffer_size == 1024 * 1024


async def test_options_map_skill_tools_and_no_turn_cap() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x", max_turns=None, tools="Skill")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].tools == ["Skill"] and cap["options"].max_turns is None


async def test_add_dirs_passthrough_to_options() -> None:
    # fix-4 §4.5а: a headless session denies Read outside its dirs — the
    # vision manager must grant the REAL file homes (probe-proven).
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd="/x", add_dirs=("/tmpdir", "/var/lib/telegram-bot-api")
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].add_dirs == ["/tmpdir", "/var/lib/telegram-bot-api"]


async def test_add_dirs_default_empty() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].add_dirs == []


async def test_send_media_none_keeps_plain_string_prompt() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, q="hello")
    assert cap["prompt"] == "hello"  # byte-identical legacy behaviour


async def test_send_media_builds_streaming_input_block() -> None:
    # fix-4 §4.5б — the exact spike-proven shape
    # (others/spike_fix4_direct_image.py, SDK 0.2.95, num_turns=1).
    import base64

    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")
    media = MediaAttachment(data=b"\x89PNG", media_type="image/png", kind="image")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, q="read", media=media)
    prompt = cap["prompt"]
    assert not isinstance(prompt, str)
    msgs = [m async for m in prompt]
    assert msgs == [
        {
            "type": "user",
            "message": {
                "role": "user",
                "content": [
                    {"type": "text", "text": "read"},
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": base64.standard_b64encode(b"\x89PNG").decode(),
                        },
                    },
                ],
            },
            "parent_tool_use_id": None,
        }
    ]


# ---- brain-source injection (T1) --------------------------------------------


async def test_brain_dir_injects_system_prompt_and_isolation(tmp_path: Path) -> None:
    (tmp_path / ".claude" / "rules").mkdir(parents=True)
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd=str(tmp_path),
        brain_dir=str(tmp_path),
        disallowed_tools=("Edit", "Write", "Bash", "NotebookEdit", "Read"),
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    opts = cap["options"]
    assert opts.system_prompt == "ROLE"
    assert opts.setting_sources == []
    assert opts.plugins == []
    assert opts.skills is None
    assert opts.disallowed_tools == ["Edit", "Write", "Bash", "NotebookEdit", "Read"]


async def test_skills_roots_set_plugins_and_skills_all(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd=str(tmp_path),
        brain_dir=str(tmp_path),
        tools="Skill",
        skills_roots=("/ai/qa/call", "/ai/qa/potential"),
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    opts = cap["options"]
    assert opts.plugins == [
        {"type": "local", "path": "/ai/qa/call"},
        {"type": "local", "path": "/ai/qa/potential"},
    ]
    assert opts.skills == "all"


async def test_no_brain_dir_keeps_legacy_options() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")  # brain_dir=None
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].system_prompt is None
    assert cap["options"].setting_sources is None


async def test_append_mode_wraps_brain_in_claude_code_preset(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd=str(tmp_path), brain_dir=str(tmp_path), system_prompt_mode="append"
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].system_prompt == {
        "type": "preset",
        "preset": "claude_code",
        "append": "ROLE",
    }


# ---- happy path / event surface ----------------------------------------------


async def test_end_event_carries_result_text() -> None:
    fake, _ = _fake_query(
        [
            AssistantMessage(content=[TextBlock(text="answer")], model="m"),
            _result(result="answer"),
        ]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="end", text="answer")


async def test_assistant_text_is_fallback_when_result_field_empty() -> None:
    fake, _ = _fake_query(
        [
            AssistantMessage(content=[TextBlock(text="from blocks")], model="m"),
            _result(result=None),
        ]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="end", text="from blocks")


async def test_result_field_wins_over_assistant_blocks() -> None:
    # When both carry text, the result frame is authoritative — the assistant
    # blocks are only the fallback for an empty result field.
    fake, _ = _fake_query(
        [
            AssistantMessage(content=[TextBlock(text="draft from blocks")], model="m"),
            _result(result="final from result"),
        ]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="end", text="final from result")


async def test_api_retry_and_compact_boundary_become_status_events() -> None:
    fake, _ = _fake_query(
        [
            SystemMessage(subtype="api_retry", data={"attempt": 2, "max_retries": 10}),
            SystemMessage(subtype="compact_boundary", data={}),
            _result(),
        ]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[0] == StreamEvent(kind="retry", text="2/10")
    assert events[1] == StreamEvent(kind="compacting", text="")


async def test_error_result_yields_error_event() -> None:
    fake, _ = _fake_query(
        [_result(is_error=True, result=None, subtype="error_during_execution")]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1].kind == "error"
    assert "error_during_execution" in events[-1].text


async def test_on_init_fires_on_init_system_message() -> None:
    fake, _ = _fake_query([SystemMessage(subtype="init", data={}), _result()])
    mgr = ClaudeProcessManager(cwd="/x")
    flag = asyncio.Event()
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, on_init=flag.set)
    assert flag.is_set()


async def test_mirror_error_logged_warning_not_yielded() -> None:
    fake, _ = _fake_query(
        [
            MirrorErrorMessage(subtype="mirror_error", data={}, error="redis blip"),
            _result(),
        ]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert [e.kind for e in events] == ["end"]
    assert any(
        log["event"] == "claude_mirror_append_failed" and log["log_level"] == "warning"
        for log in logs
    )


# ---- memory: resume / sid capture / fallback ---------------------------------


async def test_resume_passed_when_pointer_exists_and_store_wired() -> None:
    store = _store()
    await store.set_pointer(1, "sid-old")
    fake, cap = _fake_query([_result(sid="sid-new")])
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].resume == "sid-old"
    assert cap["options"].session_store is store
    assert await store.get_pointer(1) == "sid-new"  # re-captured + overwritten


async def test_fresh_session_when_no_pointer() -> None:
    fake, cap = _fake_query([_result(sid="sid-1")])
    store = _store()
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].resume is None
    assert await store.get_pointer(1) == "sid-1"


async def test_remember_false_disables_store_resume_and_pointer() -> None:
    store = _store()
    await store.set_pointer(1, "sid-old")
    fake, cap = _fake_query([_result(sid="sid-translate")])
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, remember=False)
    assert cap["options"].resume is None
    assert cap["options"].session_store is None
    assert await store.get_pointer(1) == "sid-old"  # untouched


async def test_resume_failure_retries_once_fresh_with_warning() -> None:
    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        if options.resume is not None:  # resumed attempt → CLI 400 (SDK issue #856)
            yield _result(sid="x", is_error=True, result="bad tool_use id")
            return
        yield _result(sid="sid-fresh", result="recovered")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1] == StreamEvent(kind="end", text="recovered")
    assert any(
        log["event"] == "claude_session_resume_failed" and log["log_level"] == "warning"
        for log in logs
    )
    assert await store.get_pointer(1) == "sid-fresh"


async def test_fresh_attempt_error_yields_error_no_retry() -> None:
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        yield _result(is_error=True, result="credit limit reached")

    mgr = ClaudeProcessManager(cwd="/x", session_store=_store())
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert len(calls) == 1
    assert events[-1].kind == "error"


async def test_sdk_exception_on_resumed_attempt_falls_back_fresh() -> None:
    from claude_agent_sdk import ProcessError

    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        if options.resume is not None:
            raise ProcessError("resume blew up", exit_code=1)
        yield _result(sid="sid-fresh")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1].kind == "end"


async def test_sdk_exception_on_fresh_attempt_yields_error() -> None:
    from claude_agent_sdk import CLIConnectionError

    fake, _ = _fake_query(CLIConnectionError("no CLI"))
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1].kind == "error"
    assert "no CLI" in events[-1].text


async def test_both_attempts_fail_bounded_at_two_attempts() -> None:
    # Worst-case lock: resumed attempt fails AND the fresh retry fails. The
    # cycle MUST be bounded at exactly 2 query() calls — a regression that
    # re-reads the pointer or fails to consume attempt_resume would spawn CLI
    # subprocesses forever (RAM + paid-token runaway with the semaphore held).
    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        yield _result(sid="x", is_error=True, result="boom")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1].kind == "error"
    resume_warnings = [
        log for log in logs if log["event"] == "claude_session_resume_failed"
    ]
    assert len(resume_warnings) == 1


async def test_error_result_does_not_overwrite_pointer() -> None:
    # A failed turn must NOT become the resume target: the next question would
    # resume a broken session and silently burn a second (paid) fresh attempt.
    store = _store()
    fake, _ = _fake_query([_result(sid="sid-failed", is_error=True, result="boom")])
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1].kind == "error"
    assert await store.get_pointer(1) is None  # never captured the failed sid


async def test_stream_closed_without_result_fresh_yields_partial_answer() -> None:
    # Old stdout-EOF contract: a CLI dying after printing its answer must still
    # deliver the accumulated (paid) AssistantMessage text, loudly logged.
    fake, _ = _fake_query(
        [AssistantMessage(content=[TextBlock(text="partial")], model="m")]
    )
    mgr = ClaudeProcessManager(cwd="/x")
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="end", text="partial")
    assert any(log["event"] == "claude_process_stdout_closed" for log in logs)


async def test_stream_closed_without_result_on_resumed_attempt_retries_fresh() -> None:
    # Dying WITHOUT a result frame on a resumed attempt is a resume failure
    # (corrupt hydrated transcript can crash the CLI mid-stream) — the manager
    # must get the fresh attempt's full answer, never a truncated resumed one.
    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        if options.resume is not None:
            yield AssistantMessage(content=[TextBlock(text="truncated")], model="m")
            return  # stream dies, no ResultMessage
        yield _result(sid="sid-fresh", result="full answer")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1] == StreamEvent(kind="end", text="full answer")


# ---- idle timeout -------------------------------------------------------------


async def test_idle_timeout_yields_timeout_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import libs.llm.engine.claude_process_manager as cpm

    monkeypatch.setattr(cpm, "_STREAM_IDLE_TIMEOUT", 0.05)

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        yield SystemMessage(subtype="init", data={})
        await asyncio.sleep(10)  # silence → per-read deadline fires
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x")
    with (
        patch("libs.llm.engine.claude_process_manager.query", fake),
        structlog.testing.capture_logs() as logs,
    ):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="error", text="timeout")
    assert any(log["event"] == "claude_process_stream_timeout" for log in logs)


async def test_idle_timeout_on_resumed_session_does_not_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A slow model is NOT a resume failure — no second (paid) attempt.
    import libs.llm.engine.claude_process_manager as cpm

    monkeypatch.setattr(cpm, "_STREAM_IDLE_TIMEOUT", 0.05)
    store = _store()
    await store.set_pointer(1, "sid-old")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        calls.append(options)
        await asyncio.sleep(10)
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert len(calls) == 1
    assert events[-1] == StreamEvent(kind="error", text="timeout")


# ---- stop semantics / cancellation --------------------------------------------


async def test_clear_memory_delegates_to_store() -> None:
    store = _store()
    await store.set_pointer(1, "sid-1")
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    await mgr.clear_memory(1)
    assert await store.get_pointer(1) is None


async def test_clear_memory_without_store_is_noop() -> None:
    mgr = ClaudeProcessManager(cwd="/x")
    await mgr.clear_memory(1)  # must not raise


async def test_stop_cancels_active_runner_task() -> None:
    from libs.llm.engine.claude_runner import (
        drain_pending_streams,
        fire_and_forget_stream,
    )

    started = asyncio.Event()

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        started.set()
        await asyncio.sleep(30)
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x")

    async def consume() -> None:
        async for _ in mgr.send(1, "q"):
            pass

    with patch("libs.llm.engine.claude_process_manager.query", fake):
        fire_and_forget_stream(consume(), tid=1, name="t-stop")
        await asyncio.wait_for(started.wait(), 2)
        await mgr.stop(1)
        await asyncio.sleep(0)  # let cancellation land
        await drain_pending_streams()
    # tid no longer active → second stop is a no-op
    await mgr.stop(1)


async def test_semaphore_bounds_concurrent_queries() -> None:
    from libs.llm.engine.claude_pool import DEFAULT_CONCURRENCY

    running, peak = 0, 0
    gate = asyncio.Event()

    async def fake(*, prompt: str, options: Any) -> AsyncGenerator[Any]:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await gate.wait()
        running -= 1
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        tasks = [asyncio.create_task(_collect(mgr, tid=t)) for t in (1, 2, 3)]
        await asyncio.sleep(0.05)
        assert peak <= DEFAULT_CONCURRENCY
        gate.set()
        await asyncio.gather(*tasks)
    assert peak == DEFAULT_CONCURRENCY  # the 3rd queued


def test_query_concurrency_cap_is_two() -> None:
    # Deploy-safety constant (design §9.1/§11): each CLI is a ~200-400 MB
    # process inside the api container's 2 GiB cgroup — 2 is the sized cap.
    # Raising it is a deliberate decision taken TOGETHER with the compose
    # memory limit, never a drive-by edit.
    from libs.llm.engine.claude_pool import DEFAULT_CONCURRENCY, DEFAULT_POOL

    assert DEFAULT_CONCURRENCY == 2
    assert DEFAULT_POOL._sem._value == 2


# ---- drift-lock: emitted alphabet UNCHANGED ------------------------------------


def test_send_emits_only_status_and_terminal_kinds() -> None:
    # Drift-lock (post-work 5180d1ea, design §2.2: MUST stay green through the
    # SDK rewrite): consumers' if/elif chains silently DROP unknown kinds — a
    # refactor leaking a raw kind out of send() would lose data invisibly.
    src = Path("libs/llm/engine/claude_process_manager.py").read_text()
    emitted = set(re.findall(r'yield StreamEvent\(kind="(\w+)"', src))
    assert emitted == {"retry", "compacting", "end", "error"}


def test_is_alive_deleted() -> None:
    assert not hasattr(ClaudeProcessManager, "is_alive")


# ---- per-pool concurrency (MED0 D1) --------------------------------------------


def test_manager_defaults_to_shared_default_pool() -> None:
    from libs.llm.engine.claude_pool import DEFAULT_POOL

    mgr = ClaudeProcessManager(cwd="/tmp")
    assert mgr._pool is DEFAULT_POOL  # same shared semaphore as every caller


def test_manager_accepts_an_injected_pool() -> None:
    from libs.llm.engine.claude_pool import DEFAULT_POOL, ClaudePool

    lab = ClaudePool("lab", asyncio.Semaphore(2))
    mgr = ClaudeProcessManager(cwd="/tmp", pool=lab)
    assert mgr._pool is lab
    assert mgr._pool is not DEFAULT_POOL
