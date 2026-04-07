"""Tests for webapp error reporting endpoint."""

import hashlib
import hmac
import json
import time
from unittest.mock import patch
from urllib.parse import quote

import pytest
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from call_bot.api.routes.webapp import router as webapp_router
from libs.config import Settings

BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"


def _make_init_data(user_id: int = 111222) -> str:
    user_obj = {"id": user_id, "first_name": "Test"}
    params: dict[str, str] = {
        "user": json.dumps(user_obj, separators=(",", ":")),
        "auth_date": str(int(time.time())),
        "query_id": "test",
    }
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    h = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    params["hash"] = h
    return "&".join(f"{k}={quote(v)}" for k, v in params.items())


def _auth_header(user_id: int = 111222) -> dict[str, str]:
    return {"Authorization": f"tma {_make_init_data(user_id)}"}


class _SettingsProvider(Provider):
    scope = Scope.APP

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide
    def settings(self) -> Settings:
        return self._settings


def _make_app() -> FastAPI:
    settings = Settings(
        bot_token=BOT_TOKEN,
        supabase_url="http://x",
        supabase_key="k",
        database_url="postgresql://localhost/test",
        debug=True,
    )
    app = FastAPI()
    app.include_router(webapp_router)
    container = make_async_container(_SettingsProvider(settings))
    setup_dishka(container, app)
    return app


_VALID_BODY = {
    "message": "TypeError: Cannot read property 'x' of null",
    "stack": "at app.js:15:3",
    "url": "https://example.com/webapp",
    "contact_id": 42,
}


class TestErrorEndpoint:
    def test_accepts_valid_payload(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}

    def test_accepts_minimal_payload(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/error",
                json={"message": "Some error"},
                headers=_auth_header(),
            )
        assert resp.status_code == 200

    def test_401_without_auth(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/api/webapp/error", json=_VALID_BODY)
        assert resp.status_code == 401

    def test_422_missing_message(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/error",
                json={"stack": "some stack"},
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_logs_webapp_error(self) -> None:
        """Verify logger.error is called with correct structured kwargs."""
        app = _make_app()
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch("call_bot.api.routes.webapp.error.logger") as mock_logger,
        ):
            client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(),
            )
        mock_logger.error.assert_called_once_with(
            "webapp_error",
            message=_VALID_BODY["message"],
            stack=_VALID_BODY["stack"],
            url=_VALID_BODY["url"],
            user_id=111222,
            contact_id=42,
        )

    def test_logs_none_optional_fields(self) -> None:
        """Verify None fields are passed to logger correctly."""
        app = _make_app()
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch("call_bot.api.routes.webapp.error.logger") as mock_logger,
        ):
            client.post(
                "/api/webapp/error",
                json={"message": "err"},
                headers=_auth_header(),
            )
        mock_logger.error.assert_called_once_with(
            "webapp_error",
            message="err",
            stack=None,
            url=None,
            user_id=111222,
            contact_id=None,
        )


class TestErrorRateLimit:
    @pytest.fixture(autouse=True)
    def _clear_rate_limit(self) -> None:
        from call_bot.api.routes.webapp.error import _rate_limit

        _rate_limit.clear()

    def test_allows_up_to_10_per_minute(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            for _ in range(10):
                resp = client.post(
                    "/api/webapp/error",
                    json=_VALID_BODY,
                    headers=_auth_header(),
                )
                assert resp.status_code == 200

            resp = client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(),
            )
            assert resp.status_code == 429

    def test_rate_limit_per_user(self) -> None:
        """Different users have independent rate limits."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            # Exhaust user 111222
            for _ in range(10):
                client.post(
                    "/api/webapp/error",
                    json=_VALID_BODY,
                    headers=_auth_header(111222),
                )

            # User 333444 should still be allowed
            resp = client.post(
                "/api/webapp/error",
                json=_VALID_BODY,
                headers=_auth_header(333444),
            )
            assert resp.status_code == 200
