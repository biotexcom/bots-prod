"""Re-render potential card after webapp form save."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import structlog
from redis.exceptions import RedisError

from apps.potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from libs.core.errors import ContactNotFoundError

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.potential.repositories.redis_potential_session import (
        RedisPotentialSession,
    )
    from apps.potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)


async def try_rerender_potential_card(
    telegram_id: int,
    contact_id: int,
    card_fetcher: CardFetcher,
    session: RedisPotentialSession,
    bot: Bot,
    webapp_url: str,
) -> None:
    try:
        async with asyncio.timeout(10):
            msg_id, ui = await session.get_handler_state(telegram_id)
            if msg_id is None or ui["opened_contact_id"] != contact_id:
                return
            card = await card_fetcher.fetch_card(contact_id, telegram_id)
            fire_and_forget_card_render(
                bot,
                telegram_id,
                card,
                msg_id=msg_id,
                webapp_url=webapp_url,
            )
            logger.info(
                "form_rerender_potential_ok",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
    except* ContactNotFoundError:
        logger.warning(
            "form_rerender_potential_contact_not_found",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* (TimeoutError, RedisError):
        logger.exception(
            "form_rerender_potential_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    except* Exception:
        logger.exception(
            "form_rerender_potential_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
