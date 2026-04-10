"""Tests for background render helpers."""

import asyncio
from unittest.mock import AsyncMock, patch

from call_bot.features.trainee.render_batch import (
    _pending_batch_renders,
    fire_and_forget_batch_render,
)
from call_bot.features.trainee.render_card import (
    _pending_renders,
    fire_and_forget_render,
)


class TestFireAndForgetRender:
    """fire_and_forget_render creates tracked background task."""

    async def test_task_added_to_pending_set(self) -> None:
        """Task is tracked in _pending_renders while running."""
        render_started = asyncio.Event()
        render_proceed = asyncio.Event()

        async def slow_render(*args: object, **kwargs: object) -> None:
            render_started.set()
            await render_proceed.wait()

        with patch(
            "call_bot.features.trainee.render_card.render_card",
            side_effect=slow_render,
        ):
            fire_and_forget_render(
                bot=AsyncMock(),
                telegram_id=123,
                data=AsyncMock(),
                session=AsyncMock(),
                webapp_url="",
            )
            await render_started.wait()
            assert len(_pending_renders) == 1

            render_proceed.set()
            await asyncio.sleep(0.01)
            assert len(_pending_renders) == 0

    async def test_task_has_descriptive_name(self) -> None:
        """Background task includes telegram_id in name."""
        with patch(
            "call_bot.features.trainee.render_card.render_card",
            new_callable=AsyncMock,
        ):
            fire_and_forget_render(
                bot=AsyncMock(),
                telegram_id=42,
                data=AsyncMock(),
                session=AsyncMock(),
                webapp_url="",
            )
            task = next(iter(_pending_renders))
            assert "render-42" in task.get_name()
            await task

    async def test_exception_logged_not_raised(self) -> None:
        """Render exception is logged but doesn't crash."""
        with patch(
            "call_bot.features.trainee.render_card.render_card",
            side_effect=RuntimeError("boom"),
        ):
            fire_and_forget_render(
                bot=AsyncMock(),
                telegram_id=99,
                data=AsyncMock(),
                session=AsyncMock(),
                webapp_url="",
            )
            await asyncio.sleep(0.01)
            assert len(_pending_renders) == 0


class TestFireAndForgetBatchRender:
    """fire_and_forget_batch_render creates tracked background task."""

    async def test_task_added_to_pending_set(self) -> None:
        """Task is tracked in _pending_batch_renders while running."""
        render_started = asyncio.Event()
        render_proceed = asyncio.Event()

        async def slow_render(*args: object, **kwargs: object) -> None:
            render_started.set()
            await render_proceed.wait()

        with patch(
            "call_bot.features.trainee.render_batch.render_batch_list",
            side_effect=slow_render,
        ):
            fire_and_forget_batch_render(
                bot=AsyncMock(),
                telegram_id=123,
                batch=[1, 2, 3],
                states={},
                msg_id=999,
                session=AsyncMock(),
            )
            await render_started.wait()
            assert len(_pending_batch_renders) == 1

            render_proceed.set()
            await asyncio.sleep(0.01)
            assert len(_pending_batch_renders) == 0

    async def test_task_has_descriptive_name(self) -> None:
        """Background task includes telegram_id in name."""
        with patch(
            "call_bot.features.trainee.render_batch.render_batch_list",
            new_callable=AsyncMock,
        ):
            fire_and_forget_batch_render(
                bot=AsyncMock(),
                telegram_id=77,
                batch=[1],
                states={},
                msg_id=999,
                session=AsyncMock(),
            )
            task = next(iter(_pending_batch_renders))
            assert "batch-render-77" in task.get_name()
            await task
