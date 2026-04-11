"""Call event publishing via Redis pub/sub + SSE streaming endpoint."""

import asyncio
import hmac
import json
import time
from collections.abc import AsyncGenerator

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

from libs.config import Settings

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

CHANNEL_PREFIX = "call_events"
_HEARTBEAT_INTERVAL = 30  # seconds


async def publish_call_event(
    redis: Redis,
    *,
    event: str,
    contact_id: int,
    telegram_id: int,
    state: str | None = None,
    cause: int | None = None,
) -> None:
    """Publish call event to Redis pub/sub. Fire-and-forget."""
    channel = f"{CHANNEL_PREFIX}:{telegram_id}"
    payload: dict[str, object] = {
        "event": event,
        "contact_id": contact_id,
        "telegram_id": telegram_id,
        "timestamp": time.time(),
    }
    if state is not None:
        payload["state"] = state
    if cause is not None:
        payload["cause"] = cause
    try:
        await redis.publish(channel, json.dumps(payload))
    except (ConnectionError, TimeoutError, RedisError):
        logger.warning(
            "call_event_publish_failed",
            event=event,
            telegram_id=telegram_id,
            contact_id=contact_id,
            exc_info=True,
        )


async def _event_stream(
    redis: Redis,
    telegram_id: int,
) -> AsyncGenerator[str]:
    """Subscribe to Redis pub/sub and yield SSE events."""
    pubsub = redis.pubsub()
    channel = f"{CHANNEL_PREFIX}:{telegram_id}"
    try:
        await pubsub.subscribe(channel)
        logger.info("sse_client_connected", telegram_id=telegram_id)
        while True:
            msg = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=_HEARTBEAT_INTERVAL,
            )
            if msg is not None and msg["type"] == "message":
                yield f"data: {msg['data']}\n\n"
            else:
                yield ": keepalive\n\n"
    except asyncio.CancelledError:
        logger.info("sse_client_disconnected", telegram_id=telegram_id)
        raise
    except (ConnectionError, TimeoutError, RedisError):
        logger.exception("sse_redis_error", telegram_id=telegram_id)
    finally:
        try:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()  # type: ignore[no-untyped-call]
        except (ConnectionError, TimeoutError, RedisError):
            logger.warning(
                "sse_cleanup_failed",
                telegram_id=telegram_id,
                exc_info=True,
            )
        logger.info("sse_pubsub_closed", telegram_id=telegram_id)


@router.get("/api/call-events/{telegram_id}")
async def stream_call_events(
    telegram_id: int,
    request: Request,
    redis: FromDishka[Redis],
    settings: FromDishka[Settings],
) -> StreamingResponse:
    """SSE endpoint — streams call events for a specific trainee."""
    expected = settings.call.sse_secret
    if not expected:
        raise HTTPException(status_code=403)
    secret = request.headers.get("X-SSE-Secret", "")
    if not hmac.compare_digest(secret, expected):
        raise HTTPException(status_code=403)
    return StreamingResponse(
        _event_stream(redis, telegram_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
