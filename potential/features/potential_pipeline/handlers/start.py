"""Handler: /start inside the '⭐ Потенциальные' topic."""

from __future__ import annotations

import structlog
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from libs.telegram.protocols import PotentialTopicRefresher
from potential.features.potential_pipeline.render.empty_list import (
    render_empty_list,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.repositories.protocols import ContactPotentialReader
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    router = Router(name="potential_pipeline_start")

    @router.message(Command("start"))
    @inject
    async def on_start(
        message: Message,
        refresher: FromDishka[PotentialTopicRefresher],
        session: FromDishka[RedisPotentialSession],
        contact_reader: FromDishka[ContactPotentialReader],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        assert message.message_thread_id is not None, (
            "potential /start must arrive inside ⭐ Потенциальные topic"
        )

        telegram_id = message.from_user.id
        thread_id = message.message_thread_id

        # Delete old placeholder if any.
        await refresher.refresh_potential_work_message(telegram_id)

        # Cache thread_id so TopicManager / edit_message can later route edits here.
        await session.save_thread_id(telegram_id, thread_id)

        has_pipeline = await contact_reader.has_candidates_in_pipeline(telegram_id)
        if not has_pipeline:
            await render_empty_list(
                message.bot,
                telegram_id=telegram_id,
                thread_id=thread_id,
                session=session,
            )
            logger.info(
                "potential_start_empty",
                telegram_id=telegram_id,
                thread_id=thread_id,
            )
            return

        # Send empty placeholder first to create a message+msg_id, then edit-render.
        await render_empty_list(
            message.bot,
            telegram_id=telegram_id,
            thread_id=thread_id,
            session=session,
        )
        msg_id = await session.get_msg_id(telegram_id)
        page = await list_fetcher.fetch_page(
            telegram_id,
            filter_=None,
            page=1,
        )
        if msg_id is not None:
            fire_and_forget_list_render(
                message.bot,
                telegram_id,
                page,
                msg_id=msg_id,
            )
        await session.save_ui_state(
            telegram_id,
            page=1,
            filter_key=None,
            opened_contact_id=None,
        )
        logger.info(
            "potential_start_list_rendered",
            telegram_id=telegram_id,
            thread_id=thread_id,
            total=page.total,
        )

    return router
