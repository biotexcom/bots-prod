"""Language middleware -- sets per-user language from Telegram language_code."""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from libs.core.i18n import _lang_var, detect_lang

logger = structlog.get_logger(__name__)


class LangMiddleware(BaseMiddleware):
    """Set i18n language ContextVar from user's Telegram language_code."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        code = getattr(user, "language_code", None)
        lang = detect_lang(code)
        user_id = getattr(user, "id", None)
        logger.debug(
            "lang_detected",
            user_id=user_id,
            telegram_lang=code,
            resolved_lang=lang,
        )
        token = _lang_var.set(lang)
        try:
            return await handler(event, data)
        finally:
            _lang_var.reset(token)
