"""Unitalk webhook routes — single endpoint, dispatch by event."""

import hmac

import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from redis.asyncio import Redis

from call_bot.api.routes.call_answer import handle_call_answer
from call_bot.api.routes.call_end import handle_call_end
from call_bot.api.routes.call_start import handle_call_start
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.protocols import ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)


async def _verify_secret(request: Request) -> None:
    """Dependency: reject requests with wrong/missing webhook secret."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    secret = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(secret, settings.call.unitalk_webhook_secret):
        raise HTTPException(status_code=403)


@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_webhook(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    call_marker: FromDishka[ContactCallMarker],
    settings: FromDishka[Settings],
    redis: FromDishka[Redis],
) -> Response:
    """Dispatch Unitalk webhook by event type."""
    logger.info("webhook_received", webhook_event=payload.event)

    if payload.event == "CALL_ANSWER":
        return await handle_call_answer(
            payload,
            call_state=call_state,
            session=session,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
            redis=redis,
        )

    if payload.event == "CALL_END":
        return await handle_call_end(
            payload,
            call_state=call_state,
            session=session,
            card_fetcher=card_fetcher,
            bot=bot,
            call_marker=call_marker,
            settings=settings,
            redis=redis,
        )

    if payload.event in {"CALL_START", "CALL_NEW"}:
        return await handle_call_start(payload, redis=redis)

    # Other lifecycle events (CALL_TRANSFER, etc.)
    logger.info(
        "webhook_lifecycle",
        webhook_event=payload.event,
        **payload.call.model_dump(by_alias=True),
    )
    return Response(status_code=200)
