"""Tests for Telegram initData validation."""

import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import quote

import pytest

from apps.call_bot.api.routes.webapp.auth import get_telegram_user, validate_init_data
from apps.call_bot.api.routes.webapp.schemas import TelegramUser
from libs.core.i18n import _lang_var

BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"


def _make_init_data(
    bot_token: str, user: dict[str, Any] | None = None, **extra: str
) -> str:
    """Build a valid initData string with correct HMAC hash."""
    user_obj = user or {"id": 111222, "first_name": "Test"}
    params: dict[str, str] = {
        "user": json.dumps(user_obj, separators=(",", ":")),
        "auth_date": str(int(time.time())),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        **extra,
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    hash_value = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()
    params["hash"] = hash_value
    return "&".join(f"{k}={quote(v)}" for k, v in params.items())


class TestValidateInitData:
    def test_valid_init_data(self) -> None:
        init_data = _make_init_data(BOT_TOKEN)
        user = validate_init_data(init_data, BOT_TOKEN)
        assert isinstance(user, TelegramUser)
        assert user.id == 111222
        assert user.first_name == "Test"

    def test_wrong_token_rejects(self) -> None:
        init_data = _make_init_data(BOT_TOKEN)
        with pytest.raises(ValueError, match="invalid_hash"):
            validate_init_data(init_data, "wrong:token")

    def test_missing_hash_rejects(self) -> None:
        params = {
            "user": json.dumps({"id": 1, "first_name": "X"}),
            "auth_date": str(int(time.time())),
        }
        init_data = "&".join(f"{k}={quote(v)}" for k, v in params.items())
        with pytest.raises(ValueError, match="missing_hash"):
            validate_init_data(init_data, BOT_TOKEN)

    def test_missing_user_rejects(self) -> None:
        params = {"auth_date": str(int(time.time())), "query_id": "abc"}
        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
        secret_key = hmac.new(
            b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256
        ).digest()
        hash_value = hmac.new(
            secret_key, data_check_string.encode(), hashlib.sha256
        ).hexdigest()
        params["hash"] = hash_value
        init_data = "&".join(f"{k}={quote(v)}" for k, v in params.items())
        with pytest.raises(ValueError, match="missing_user"):
            validate_init_data(init_data, BOT_TOKEN)

    def test_tampered_data_rejects(self) -> None:
        init_data = _make_init_data(BOT_TOKEN)
        # Tamper: change user id
        init_data = init_data.replace("111222", "999999")
        with pytest.raises(ValueError, match="invalid_hash"):
            validate_init_data(init_data, BOT_TOKEN)

    def test_user_with_all_fields(self) -> None:
        user_obj = {
            "id": 42,
            "first_name": "John",
            "last_name": "Doe",
            "username": "johndoe",
            "language_code": "uz",
        }
        init_data = _make_init_data(BOT_TOKEN, user=user_obj)
        user = validate_init_data(init_data, BOT_TOKEN)
        assert user.id == 42
        assert user.last_name == "Doe"
        assert user.language_code == "uz"


async def _run_get_user(init_data: str) -> TelegramUser:
    request = MagicMock()
    request.headers = {"Authorization": f"tma {init_data}"}
    container = MagicMock()
    container.get = AsyncMock(return_value=SimpleNamespace(bot_token=BOT_TOKEN))
    request.state.dishka_container = container
    return await get_telegram_user(request)


class TestGetTelegramUserSetsLang:
    async def test_uz_init_data_sets_lang_uz(self) -> None:
        init_data = _make_init_data(
            BOT_TOKEN,
            user={"id": 42, "first_name": "John", "language_code": "uz"},
        )
        try:
            user = await _run_get_user(init_data)
            assert user.language_code == "uz"
            assert _lang_var.get() == "uz"
        finally:
            _lang_var.set("ru")

    async def test_ru_init_data_sets_lang_ru(self) -> None:
        init_data = _make_init_data(
            BOT_TOKEN,
            user={"id": 42, "first_name": "John", "language_code": "ru"},
        )
        try:
            await _run_get_user(init_data)
            assert _lang_var.get() == "ru"
        finally:
            _lang_var.set("ru")

    async def test_absent_language_code_defaults_to_ru(self) -> None:
        init_data = _make_init_data(BOT_TOKEN, user={"id": 42, "first_name": "John"})
        try:
            await _run_get_user(init_data)
            assert _lang_var.get() == "ru"
        finally:
            _lang_var.set("ru")
