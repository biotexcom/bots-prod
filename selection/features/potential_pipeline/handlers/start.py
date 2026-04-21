"""Handler: /start inside the '⭐ Потенциальные' topic."""

from __future__ import annotations

import structlog
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from libs.telegram.protocols import PotentialTopicRefresher
from selection.features.potential_pipeline.render.empty_list import (
    render_empty_list,
)
from selection.repositories.redis_potential_session import RedisPotentialSession

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    router = Router(name="selection_pipeline_start")

    @router.message(Command("start"))
    @inject
    async def on_start(
        message: Message,
        refresher: FromDishka[PotentialTopicRefresher],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        assert message.message_thread_id is not None, (
            "selection /start must arrive inside ⭐ Потенциальные topic"
        )

        telegram_id = message.from_user.id
        thread_id = message.message_thread_id

        # Delete old placeholder if any.
        await refresher.refresh_potential_work_message(telegram_id)

        # Cache thread_id so TopicManager / edit_message can later route edits here.
        await session.save_thread_id(telegram_id, thread_id)

        # Render the empty-list placeholder (S1b — list rendering lands in S2).
        await render_empty_list(
            message.bot,
            telegram_id=telegram_id,
            thread_id=thread_id,
            session=session,
        )
        logger.info(
            "selection_start_handled",
            telegram_id=telegram_id,
            thread_id=thread_id,
        )

    return router
