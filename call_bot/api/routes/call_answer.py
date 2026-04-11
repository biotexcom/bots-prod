"""Unitalk CALL_ANSWER webhook handler — person picked up the phone."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from fastapi import Response
from redis.asyncio import Redis
from redis.exceptions import RedisError

from call_bot.api.routes.call_events import publish_call_event
from call_bot.api.routes.webhook_utils import parse_meta
from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


async def handle_call_answer(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    settings: Settings,
    redis: Redis,
) -> Response:
    """Process CALL_ANSWER event: set answered flag, render card with edit button."""
    if not payload.call.meta:
        logger.warning("call_answer_no_meta")
        return Response(status_code=200)

    ids = parse_meta(payload.call.meta)
    if not ids:
        logger.warning("call_answer_invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    logger.info(
        "webhook_call_answer",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_id=payload.call.id,
    )

    try:
        await call_state.set_answered(telegram_id=telegram_id, contact_id=contact_id)
    except RedisError:
        logger.exception(
            "call_answer_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
        return Response(status_code=500)

    await publish_call_event(
        redis,
        event="CALL_ANSWER",
        contact_id=contact_id,
        telegram_id=telegram_id,
    )

    # Re-render card with edit button (best-effort, with timeout)
    try:
        async with asyncio.timeout(10):
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            await render_card(
                bot,
                telegram_id,
                data,
                session,
                webapp_url=settings.call.webapp_url,
            )
    except* ContactNotFoundError:
        logger.warning(
            "call_answer_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* (TimeoutError, RedisError):
        logger.exception("call_answer_render_failed", telegram_id=telegram_id)
    except* Exception:
        logger.exception("call_answer_render_failed", telegram_id=telegram_id)

    return Response(status_code=200)
