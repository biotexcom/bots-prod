"""Telegram webhook endpoint."""

import hmac

import structlog
from aiogram.types import Update
from fastapi import APIRouter, Request, Response
from pydantic import ValidationError

logger = structlog.get_logger(__name__)

router = APIRouter()


@router.post("/webhook/telegram")
async def telegram_webhook(request: Request) -> Response:
    """Receive Telegram update via webhook, validate secret, feed to Dispatcher.

    Always returns 200 — Telegram retries on 4xx/5xx, so any non-200 response
    from a permanent error (bad JSON, invalid update) causes infinite retries.
    """
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    expected = request.app.state.settings.telegram_webhook_secret
    if not hmac.compare_digest(secret, expected):
        logger.warning("telegram_webhook_invalid_secret")
        return Response(status_code=403)

    # Guard: dp/bot may not be set yet if request arrives during lifespan startup
    dp = getattr(request.app.state, "dp", None)
    bot = getattr(request.app.state, "bot", None)
    if dp is None or bot is None:
        logger.warning("telegram_webhook_not_ready")
        return Response(status_code=503)

    # Parse body — narrow to JSON-specific errors only
    try:
        body = await request.json()
    except (ValueError, UnicodeDecodeError):
        logger.warning("telegram_webhook_invalid_json")
        return Response(status_code=200)  # permanent error — don't retry

    # Parse Update — narrow to Pydantic validation errors only
    try:
        update = Update.model_validate(body, context={"bot": bot})
    except ValidationError:
        logger.exception("telegram_webhook_parse_failed")
        return Response(status_code=200)  # permanent error — don't retry

    try:
        await dp.feed_webhook_update(bot, update)
    except Exception:
        # Broad catch intentional at HTTP boundary — TelegramErrorMiddleware
        # handles errors inside Dispatcher, this catches anything that escapes it
        logger.exception("telegram_webhook_dispatch_failed")
    return Response(status_code=200)
