"""Unitalk CALL_START webhook handler — call initiated."""

from __future__ import annotations

import structlog
from fastapi import Response
from redis.asyncio import Redis

from call_bot.api.routes.call_events import publish_call_event
from call_bot.api.routes.webhook_utils import parse_meta
from call_bot.models.unitalk import CallEndPayload

logger = structlog.get_logger(__name__)


async def handle_call_start(
    payload: CallEndPayload,
    *,
    redis: Redis,
) -> Response:
    """Process CALL_START event: log lifecycle, publish for recorder."""
    logger.info(
        "webhook_lifecycle",
        webhook_event=payload.event,
        **payload.call.model_dump(by_alias=True),
    )

    if payload.call.meta:
        ids = parse_meta(payload.call.meta)
        if ids:
            contact_id, telegram_id = ids
            await publish_call_event(
                redis,
                event="CALL_START",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )

    return Response(status_code=200)
