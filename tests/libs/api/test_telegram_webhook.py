"""Tests for Telegram webhook endpoint."""

from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from libs.api.routes.telegram import router

SECRET = "test-webhook-secret"


def _make_app(
    *,
    settings: MagicMock | None = None,
    dp: AsyncMock | None = None,
    bot: MagicMock | None = None,
) -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    app.state.settings = settings or MagicMock(telegram_webhook_secret=SECRET)
    app.state.dp = dp or AsyncMock()
    app.state.bot = bot or MagicMock()
    return app


VALID_UPDATE = {
    "update_id": 123456,
    "message": {
        "message_id": 1,
        "date": 1234567890,
        "chat": {"id": 100, "type": "private"},
        "text": "/start",
    },
}


class TestSecretValidation:
    def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/webhook/telegram", json=VALID_UPDATE)
            assert resp.status_code == 403

    def test_rejects_wrong_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            )
            assert resp.status_code == 403

    def test_accepts_correct_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 200


class TestUpdateDispatch:
    def test_feeds_update_to_dispatcher(self) -> None:
        dp = AsyncMock()
        bot = MagicMock()
        app = _make_app(dp=dp, bot=bot)
        with TestClient(app, raise_server_exceptions=False) as client:
            client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
        dp.feed_webhook_update.assert_awaited_once()
        args = dp.feed_webhook_update.call_args
        assert args[0][0] is bot  # first positional arg is bot

    def test_returns_200_even_if_dispatch_fails(self) -> None:
        dp = AsyncMock()
        dp.feed_webhook_update.side_effect = RuntimeError("handler error")
        app = _make_app(dp=dp)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 200

    def test_malformed_json_returns_200(self) -> None:
        """Malformed body must not cause 4xx/5xx that triggers Telegram retries."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                content=b"not json",
                headers={
                    "X-Telegram-Bot-Api-Secret-Token": SECRET,
                    "Content-Type": "application/json",
                },
            )
            assert resp.status_code == 200

    def test_empty_json_object_returns_200(self) -> None:
        """Empty update object — should not crash."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json={},
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 200

    def test_returns_503_before_dp_initialized(self) -> None:
        """Request arriving before lifespan sets dp/bot returns 503."""
        app = FastAPI()
        app.include_router(router)
        app.state.settings = MagicMock(telegram_webhook_secret=SECRET)
        # dp and bot NOT set — simulates request during startup
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 503

    def test_returns_503_when_only_bot_missing(self) -> None:
        """dp set but bot missing — still 503."""
        app = FastAPI()
        app.include_router(router)
        app.state.settings = MagicMock(telegram_webhook_secret=SECRET)
        app.state.dp = AsyncMock()
        # bot NOT set
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 503

    def test_returns_503_when_only_dp_missing(self) -> None:
        """bot set but dp missing — still 503."""
        app = FastAPI()
        app.include_router(router)
        app.state.settings = MagicMock(telegram_webhook_secret=SECRET)
        app.state.bot = MagicMock()
        # dp NOT set
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/telegram",
                json=VALID_UPDATE,
                headers={"X-Telegram-Bot-Api-Secret-Token": SECRET},
            )
            assert resp.status_code == 503
