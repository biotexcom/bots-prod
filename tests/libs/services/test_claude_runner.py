from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest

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
