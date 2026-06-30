"""Webapp error reporting endpoint."""

from __future__ import annotations

import structlog
from cachetools import TTLCache
from dishka.integrations.fastapi import DishkaRoute
from fastapi import APIRouter, Depends, HTTPException

from apps.call_bot.api.routes.webapp.auth import get_telegram_user
from apps.call_bot.api.routes.webapp.schemas import ErrorReportRequest, TelegramUser

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

# Per-user error count: user_id -> count, resets every 60s
_rate_limit: TTLCache[int, int] = TTLCache(maxsize=10_000, ttl=60)

_MAX_ERRORS_PER_MINUTE = 10

_get_user = Depends(get_telegram_user)


@router.post("/error")
async def report_error(
    body: ErrorReportRequest,
    user: TelegramUser = _get_user,
) -> dict[str, bool]:
    """Accept frontend error report, log it for TelegramErrorHandler."""
    count = _rate_limit.get(user.id, 0)
    if count >= _MAX_ERRORS_PER_MINUTE:
        raise HTTPException(status_code=429, detail="rate_limit_exceeded")

    _rate_limit[user.id] = count + 1

    logger.error(
        "webapp_error",
        message=body.message,
        stack=body.stack,
        url=body.url,
        user_id=user.id,
        contact_id=body.contact_id,
    )

    return {"ok": True}
