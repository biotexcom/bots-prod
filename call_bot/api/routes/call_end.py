"""Unitalk CALL_END webhook handler — business logic."""

from __future__ import annotations

import asyncpg
import httpx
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
from call_bot.repositories.protocols import ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

_KNOWN_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("NOANSWER", 16),
        ("BUSY", 17),
        ("FAIL", 41),
        ("FAIL", 1),
        ("NOMONEY", 16),
        ("BUSYOUT", 16),
    }
)


def _check_alerts(
    state: str,
    cause: int | None,
    contact_id: int,
    telegram_id: int,
) -> None:
    """Log alerts for unusual call outcomes. Observability only."""
    if cause is not None and (state, cause) not in _KNOWN_COMBOS:
        logger.error(
            "unknown_call_combo",
            state=state,
            cause=cause,
            contact_id=contact_id,
        )

    if state == "NOMONEY":
        logger.error(
            "unitalk_nomoney",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if state == "BUSYOUT":
        logger.warning(
            "unitalk_busyout",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if cause is not None and (state, cause) in {("FAIL", 1), ("FAIL", 41)}:
        logger.warning(
            "dead_number_detected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            unitalk_state=state,
            cause=cause,
        )


async def _render_card_best_effort(
    *,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    session: RedisTraineeSession,
    telegram_id: int,
    contact_id: int,
    webapp_url: str,
) -> None:
    """Render card after webhook — best-effort, never breaks response."""
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(
            bot,
            telegram_id,
            data,
            session,
            webapp_url=webapp_url,
        )
    except* ContactNotFoundError:
        logger.warning(
            "webhook_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* Exception:
        logger.exception(
            "webhook_render_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )


async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    call_marker: ContactCallMarker,
    settings: Settings,
    redis: Redis,
) -> Response:
    """Process CALL_END event: store result, mark called, render card."""
    # 2. Guard against null meta/state (Unitalk sends null for some events)
    if not payload.call.meta or not payload.call.state:
        logger.warning(
            "webhook_incomplete",
            meta=payload.call.meta,
            state=payload.call.state,
        )
        return Response(status_code=200)

    # 3. Parse meta
    ids = parse_meta(payload.call.meta)
    if not ids:
        logger.warning("invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    cause = payload.call.cause

    logger.info(
        "webhook_call_end",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_id=payload.call.id,
        unitalk_state=payload.call.state,
        seconds_talk=payload.call.seconds_talk,
        cause=cause,
    )

    # 4. Store result in RedisCallState
    try:
        await call_state.set_result(
            telegram_id=telegram_id,
            contact_id=contact_id,
            result=payload.call.state,
            seconds_talk=payload.call.seconds_talk,
            cause=cause,
        )
    except RedisError:
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            unitalk_state=payload.call.state,
        )
        return Response(status_code=500)

    logger.info(
        "webhook_result_stored",
        contact_id=contact_id,
        unitalk_state=payload.call.state,
    )

    await publish_call_event(
        redis,
        event="CALL_END",
        contact_id=contact_id,
        telegram_id=telegram_id,
        state=payload.call.state,
        cause=cause,
    )

    # 4.1 Mark contact as called in DB (skip system errors — not contact result)
    if payload.call.state not in {"NOMONEY", "BUSYOUT"}:
        try:
            await call_marker.mark_called(contact_id, payload.call.state, cause=cause)
        except (
            asyncpg.PostgresError,
            asyncpg.InterfaceError,
            RedisError,
            httpx.ConnectError,
            httpx.TimeoutException,
        ):
            logger.exception(
                "webhook_mark_called_failed",
                contact_id=contact_id,
                status=payload.call.state,
            )

    _check_alerts(payload.call.state, cause, contact_id, telegram_id)

    await _render_card_best_effort(
        card_fetcher=card_fetcher,
        bot=bot,
        session=session,
        telegram_id=telegram_id,
        contact_id=contact_id,
        webapp_url=settings.call.webapp_url,
    )

    return Response(status_code=200)
