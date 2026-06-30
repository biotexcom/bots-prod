"""Unitalk CALL_ANSWER webhook handler — person picked up the phone."""

from __future__ import annotations

import structlog
from fastapi import Response
from redis.exceptions import RedisError

from apps.call_bot.api.routes.webhook_utils import parse_meta
from apps.call_bot.models.unitalk import CallEndPayload
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer

logger = structlog.get_logger(__name__)


async def handle_call_answer(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    renderer: WebhookCardRenderer,
) -> Response:
    """Process CALL_ANSWER event: set answered flag, render card if active."""
    if not payload.call.meta:
        logger.warning("call_answer_no_meta")
        return Response(status_code=200)

    ids = parse_meta(payload.call.meta)
    if not ids:
        logger.warning("call_answer_invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    # 100% capture: attribute every downstream webhook event to the manager and
    # the girl. No clear() needed — each ASGI request runs in its own task, so
    # this bind is confined to the request and cannot leak to a sibling request.
    structlog.contextvars.bind_contextvars(
        manager_id=telegram_id,
        contact_id=contact_id,
    )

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

    await renderer.render_if_active(telegram_id, contact_id, with_timeout=10)

    return Response(status_code=200)
