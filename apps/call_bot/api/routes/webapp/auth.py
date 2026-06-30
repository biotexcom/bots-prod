"""Telegram initData HMAC-SHA-256 validation."""

from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qs

import structlog
from fastapi import HTTPException, Request

from apps.call_bot.api.routes.webapp.schemas import TelegramUser
from libs.core.config import Settings
from libs.core.i18n import _lang_var, detect_lang

logger = structlog.get_logger(__name__)


def validate_init_data(init_data: str, bot_token: str) -> TelegramUser:
    """Validate Telegram WebApp initData and return the user.

    Raises ValueError with error code on failure.
    """
    parsed = parse_qs(init_data, keep_blank_values=True)

    hash_list = parsed.pop("hash", None)
    if not hash_list:
        raise ValueError("missing_hash")

    received_hash = hash_list[0]

    # Build data-check-string: sorted key=value pairs joined by \n
    data_check_string = "\n".join(f"{k}={v[0]}" for k, v in sorted(parsed.items()))

    # Secret key = HMAC-SHA-256(key="WebAppData", msg=bot_token)
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()

    # Compute hash
    computed_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        raise ValueError("invalid_hash")

    # Extract user
    user_list = parsed.get("user")
    if not user_list:
        raise ValueError("missing_user")

    user_data = json.loads(user_list[0])
    return TelegramUser.model_validate(user_data)


async def get_telegram_user(request: Request) -> TelegramUser:
    """FastAPI dependency: validate initData from Authorization header.

    Header format: ``Authorization: tma <initData>``
    """
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("tma "):
        logger.warning("webapp_auth_missing")
        raise HTTPException(status_code=401, detail="missing_init_data")

    init_data = auth[4:]  # strip "tma " prefix

    settings: Settings = await request.state.dishka_container.get(Settings)

    try:
        user = validate_init_data(init_data, settings.bot_token)
    except ValueError as e:
        logger.warning("webapp_auth_failed", reason=str(e))
        raise HTTPException(status_code=401, detail=str(e)) from None

    _lang_var.set(detect_lang(user.language_code))  # webapp language boundary
    logger.debug("webapp_auth_ok", user_id=user.id, lang=_lang_var.get())
    return user
