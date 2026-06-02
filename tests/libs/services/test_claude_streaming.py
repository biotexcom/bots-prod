"""Tests for libs.services.claude_streaming — shared streaming utilities."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.exceptions import TelegramRetryAfter

from libs.services.claude_process_manager import StreamEvent
from libs.services.claude_streaming import (
    drain_pending_streams,
    fire_and_forget_stream,
    stream_to_draft,
)


async def _aiter_from(items: list[StreamEvent]) -> AsyncIterator[StreamEvent]:
    for item in items:
        yield item


class TestFireAndForgetStream:
    async def test_task_tracked_and_completes(self) -> None:
        done = asyncio.Event()

        async def quick_coro() -> None:
            done.set()

        fire_and_forget_stream(quick_coro(), name="test-task")
        await drain_pending_streams()
        assert done.is_set()

    async def test_error_logged_not_raised(self) -> None:
        async def failing_coro() -> None:
            raise ValueError("boom")

        fire_and_forget_stream(failing_coro(), name="test-fail")
        await drain_pending_streams()


class TestStreamToDraft:
    async def test_returns_final_text_on_success(self) -> None:
        end_event = StreamEvent(kind="end", text="Final answer")
        bot = AsyncMock()
        pm = MagicMock()
        pm.send = MagicMock(return_value=_aiter_from([end_event]))

        text, error = await stream_to_draft(bot, 123, pm, "prompt")
        assert text == "Final answer"
        assert error is None

    async def test_returns_error_text_on_error(self) -> None:
        error_event = StreamEvent(kind="error", text="Claude unavailable")
        bot = AsyncMock()
        pm = MagicMock()
        pm.send = MagicMock(return_value=_aiter_from([error_event]))

        _text, error = await stream_to_draft(bot, 123, pm, "prompt")
        assert error == "Claude unavailable"

    async def test_spawn_failure_returns_error_not_raises(self) -> None:
        # The `claude` subprocess failed to spawn (missing binary / cwd / perms)
        # → FileNotFoundError from create_subprocess_exec. stream_to_draft MUST
        # convert it to an error_text so the caller renders the standard error
        # banner, never leaving the manager in silence.
        async def _raises(*_a: object, **_k: object) -> AsyncIterator[StreamEvent]:
            raise FileNotFoundError(2, "No such file or directory")
            yield  # pragma: no cover — makes this an async generator

        bot = AsyncMock()
        pm = MagicMock()
        pm.send = _raises

        text, error = await stream_to_draft(bot, 123, pm, "prompt")
        assert text == ""
        assert error is not None
        assert "No such file or directory" in error

    async def test_clears_draft_on_completion(self) -> None:
        end_event = StreamEvent(kind="end", text="Done")
        bot = AsyncMock()
        pm = MagicMock()
        pm.send = MagicMock(return_value=_aiter_from([end_event]))

        await stream_to_draft(bot, 123, pm, "prompt")
        clear_calls = [
            c
            for c in bot.send_message_draft.call_args_list
            if c.kwargs.get("text") == "​"
        ]
        assert len(clear_calls) >= 1

    async def test_finally_retries_on_telegram_retry_after(self) -> None:
        end_event = StreamEvent(kind="end", text="Done")
        bot = AsyncMock()
        bot.send_message_draft = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=MagicMock(), message="retry", retry_after=1),
                None,
            ],
        )
        pm = MagicMock()
        pm.send = MagicMock(return_value=_aiter_from([end_event]))

        with patch(
            "libs.services.claude_streaming.asyncio.sleep",
            new_callable=AsyncMock,
        ) as mock_sleep:
            text, error = await stream_to_draft(bot, 123, pm, "prompt")

        assert text == "Done"
        assert error is None
        mock_sleep.assert_awaited_once_with(1)
        assert bot.send_message_draft.call_count == 2

    async def test_drafts_use_parse_mode_none(self) -> None:
        text_event = StreamEvent(kind="text", text="a < b & c")
        end_event = StreamEvent(kind="end", text="a < b & c")
        bot = AsyncMock()
        pm = MagicMock()
        pm.send = MagicMock(return_value=_aiter_from([text_event, end_event]))

        await stream_to_draft(bot, 123, pm, "prompt")

        calls = bot.send_message_draft.call_args_list
        assert calls  # at least the clearing draft fired
        assert all(c.kwargs.get("parse_mode", "MISSING") is None for c in calls)
