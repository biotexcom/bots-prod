"""Unitalk CALL_END webhook handler — business logic."""

from __future__ import annotations

import asyncpg
import httpx
import structlog
from fastapi import Response
from redis.exceptions import RedisError

from apps.call_bot.api.routes.webhook_utils import parse_meta
from apps.call_bot.models.unitalk import CallEndPayload
from apps.call_bot.repositories.protocols import ContactCallMarker
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer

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
        # obzvon-1 §4.2: FAIL causes seen in the 741-recording corpus —
        # ordinary not-reached, not novel. A truly new combo still logs (belt).
        ("FAIL", 18),
        ("FAIL", 27),
        ("FAIL", 28),
        ("FAIL", 31),
        ("FAIL", 65),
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


async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    call_marker: ContactCallMarker,
    renderer: WebhookCardRenderer,
) -> Response:
    """Process CALL_END event: store result, mark called, render card if active."""
    if not payload.call.meta or not payload.call.state:
        logger.warning(
            "webhook_incomplete",
            meta=payload.call.meta,
            state=payload.call.state,
        )
        return Response(status_code=200)

    ids = parse_meta(payload.call.meta)
    if not ids:
        logger.warning("invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    # 100% capture: attribute every downstream webhook event to the manager
    # (telegram_id from meta) and the girl. No clear() needed — each ASGI
    # request runs in its own task, so this bind is confined to the request and
    # cannot leak to a sibling request.
    structlog.contextvars.bind_contextvars(
        manager_id=telegram_id,
        contact_id=contact_id,
    )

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

    # Mark contact as called (skip system errors — not contact result)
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

    # Bound the best-effort render so a stalled Telegram call never holds the
    # CALL_END webhook slot open (state is already persisted; matches call_answer).
    await renderer.render_if_active(telegram_id, contact_id, with_timeout=10)

    return Response(status_code=200)
