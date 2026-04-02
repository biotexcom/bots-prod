"""Unitalk CALL_END webhook handler."""

import hmac

import httpx
import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request, Response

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

router = APIRouter(route_class=DishkaRoute)


def _parse_meta(meta: str) -> tuple[int, int] | None:
    """Parse 'contact_id:telegram_id' from Unitalk meta string."""
    parts = meta.split(":", 1)
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


async def _verify_secret(request: Request) -> None:
    """Dependency: reject requests with wrong/missing webhook secret."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    secret = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(secret, settings.call.unitalk_webhook_secret):
        raise HTTPException(status_code=403)


@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_call_end(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    call_marker: FromDishka[ContactCallMarker],
) -> Response:
    """Handle Unitalk CALL_END webhook."""
    # 1. Ignore non-CALL_END events
    logger.info("webhook_received", webhook_event=payload.event)
    if payload.event != "CALL_END":
        logger.info(
            "webhook_lifecycle",
            webhook_event=payload.event,
            **payload.call.model_dump(by_alias=True),
        )
        return Response(status_code=200)

    # 2. Guard against null meta/state (Unitalk sends null for some events)
    if not payload.call.meta or not payload.call.state:
        logger.warning(
            "webhook_incomplete",
            meta=payload.call.meta,
            state=payload.call.state,
        )
        return Response(status_code=200)

    # 3. Parse meta
    ids = _parse_meta(payload.call.meta)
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
    except (ConnectionError, TimeoutError):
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

    # 4.1 Mark contact as called in DB (skip system errors — not contact result)
    if payload.call.state not in {"NOMONEY", "BUSYOUT"}:
        try:
            await call_marker.mark_called(contact_id, payload.call.state)
        except (
            ConnectionError,
            TimeoutError,
            httpx.ConnectError,
            httpx.TimeoutException,
        ):
            logger.exception(
                "webhook_mark_called_failed",
                contact_id=contact_id,
                status=payload.call.state,
            )

    # 4.5 Alert on unknown (state, cause) combos
    if cause is not None and (payload.call.state, cause) not in _KNOWN_COMBOS:
        logger.error(
            "unknown_call_combo",
            state=payload.call.state,
            cause=cause,
            contact_id=contact_id,
        )

    # 4.6 Alert on NOMONEY — admin needs to top up balance
    if payload.call.state == "NOMONEY":
        logger.error(
            "unitalk_nomoney",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if payload.call.state == "BUSYOUT":
        logger.warning(
            "unitalk_busyout",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    # 4.7 Alert on dead numbers — bad data in DB
    if cause is not None and (payload.call.state, cause) in {("FAIL", 1), ("FAIL", 41)}:
        logger.error(
            "dead_number_detected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            unitalk_state=payload.call.state,
            cause=cause,
        )

    # 5. Render card immediately (best-effort)
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(bot, telegram_id, data, session)
    except* ContactNotFoundError:
        logger.warning(
            "webhook_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* Exception:
        logger.exception("webhook_render_failed", telegram_id=telegram_id)

    return Response(status_code=200)
