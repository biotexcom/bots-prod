from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import TelegramNetworkError

from libs.services import claude_runner
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.claude_runner import (
    cancel_pending,
    drain_pending_streams,
    fire_and_forget_stream,
    run_once,
)


class _FakeMgr:
    def __init__(self, events: list[MagicMock]) -> None:
        self._events = events

    async def send(self, _tid: int, _prompt: str) -> AsyncGenerator[MagicMock]:
        for e in self._events:
            yield e


def _as_mgr(fake: _FakeMgr) -> ClaudeProcessManager:
    return cast(ClaudeProcessManager, fake)


def _evt(kind: str, text: str = "") -> MagicMock:
    m = MagicMock()
    m.kind = kind
    m.text = text
    return m


@pytest.mark.asyncio
async def test_run_once_returns_text_no_draft_call() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=777)
    mgr = _FakeMgr([_evt("end", "Привет, это ответ")])

    text, error = await run_once(
        bot, chat_id=123, process_manager=_as_mgr(mgr), prompt="hi"
    )

    assert text == "Привет, это ответ"
    assert error is None
    # No draft API on the new surface.
    assert not bot.send_message_draft.called
    # placeholder was sent then deleted (animation surface).
    bot.send_message.assert_awaited()
    bot.delete_message.assert_awaited_with(123, 777)


@pytest.mark.asyncio
async def test_run_once_surfaces_error() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    mgr = _FakeMgr([_evt("error", "overloaded 529")])

    text, error = await run_once(
        bot, chat_id=1, process_manager=_as_mgr(mgr), prompt="hi"
    )
    assert text == ""
    assert error == "overloaded 529"


@pytest.mark.asyncio
async def test_fire_and_forget_tracks_and_clears_by_tid() -> None:
    ran = asyncio.Event()

    async def _coro() -> None:
        ran.set()

    fire_and_forget_stream(_coro(), tid=55, name="t-55")
    assert 55 in claude_runner._pending
    await drain_pending_streams()
    await asyncio.sleep(0)
    assert ran.is_set()
    assert 55 not in claude_runner._pending


@pytest.mark.asyncio
async def test_cancel_pending_cancels_the_tids_task() -> None:
    started = asyncio.Event()

    async def _never() -> None:
        started.set()
        await asyncio.Event().wait()

    fire_and_forget_stream(_never(), tid=99, name="t-99")
    await started.wait()
    task = claude_runner._pending[99]
    cancel_pending(99)
    await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled()
    assert 99 not in claude_runner._pending


@pytest.mark.asyncio
async def test_run_once_retry_event_edits_placeholder_banner() -> None:
    # api_retry → the placeholder is EDITED with the retry banner (not a new
    # message); the stream then ends normally. Kills the mutation that drops
    # the retry-edit branch in run_once.
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=5)
    mgr = _FakeMgr([_evt("retry", "2/10"), _evt("end", "готово")])

    text, error = await run_once(
        bot, chat_id=9, process_manager=_as_mgr(mgr), prompt="hi"
    )

    assert text == "готово"
    assert error is None
    edited = [c.kwargs.get("text", "") for c in bot.edit_message_text.call_args_list]
    assert any("2/10" in t for t in edited)  # retry banner reached the placeholder


@pytest.mark.asyncio
async def test_run_once_compacting_event_edits_placeholder_banner() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=5)
    mgr = _FakeMgr([_evt("compacting", ""), _evt("end", "ok")])

    text, error = await run_once(
        bot, chat_id=9, process_manager=_as_mgr(mgr), prompt="hi"
    )

    assert text == "ok"
    assert error is None
    edited = [c.kwargs.get("text", "") for c in bot.edit_message_text.call_args_list]
    assert any("🔄" in t for t in edited)  # compacting banner reached the placeholder


@pytest.mark.asyncio
async def test_leave_claude_surface_cancels_stops_and_runs_after() -> None:
    # The unified catch-all: cancel the in-flight runner task, stop every
    # manager's process, then run the surface-specific `after` cleanup.
    started = asyncio.Event()

    async def _never() -> None:
        started.set()
        await asyncio.Event().wait()

    fire_and_forget_stream(_never(), tid=77, name="t-77")
    await started.wait()
    task = claude_runner._pending[77]

    mgr_a = MagicMock()
    mgr_b = MagicMock()
    after = AsyncMock()

    await claude_runner.leave_claude_surface(77, (mgr_a, mgr_b), after=after)
    await asyncio.gather(task, return_exceptions=True)

    assert task.cancelled()
    mgr_a.stop_background.assert_called_once_with(77)
    mgr_b.stop_background.assert_called_once_with(77)
    after.assert_awaited_once()


@pytest.mark.asyncio
async def test_leave_claude_surface_is_safe_with_nothing_pending() -> None:
    # Over-call safety: no runner task, no process — still runs `after`.
    mgr = MagicMock()
    after = AsyncMock()
    await claude_runner.leave_claude_surface(404, (mgr,), after=after)
    mgr.stop_background.assert_called_once_with(404)
    after.assert_awaited_once()


@pytest.mark.asyncio
async def test_anim_edit_failure_does_not_destroy_answer() -> None:
    # A transient network blip in one of the cosmetic ~1.5 s animation edits
    # must NOT become a stored exception that re-raises at the finally's
    # `await anim`, skipping the placeholder delete and discarding a fully
    # received answer.
    import libs.services.claude_runner as cr

    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=42)
    bot.edit_message_text.side_effect = TelegramNetworkError(
        method=AsyncMock(), message="Request timeout error"
    )

    class _SlowMgr:
        async def send(self, _tid: int, _prompt: str) -> AsyncGenerator[MagicMock]:
            await asyncio.sleep(0.05)  # let the animation tick and fail
            yield _evt("end", "ответ доставлен")

    with patch.object(cr, "_ANIM_INTERVAL", 0.01):
        text, error = await run_once(
            bot,
            chat_id=7,
            process_manager=cast(ClaudeProcessManager, _SlowMgr()),
            prompt="hi",
        )

    assert text == "ответ доставлен"  # answer survives the cosmetic failure
    assert error is None
    bot.delete_message.assert_awaited_with(7, 42)  # placeholder still deleted


@pytest.mark.asyncio
async def test_run_once_error_path_still_deletes_placeholder() -> None:
    # The placeholder delete lives in the finally — an error stream must not
    # leave an orphaned waiting-phrase bubble on screen.
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=8)
    mgr = _FakeMgr([_evt("error", "overloaded 529")])

    await run_once(bot, chat_id=3, process_manager=_as_mgr(mgr), prompt="hi")

    bot.delete_message.assert_awaited_with(3, 8)
