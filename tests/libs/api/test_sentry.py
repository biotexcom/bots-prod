"""Tests for Sentry alert webhook handler."""

import hashlib
import hmac as _hmac
import json
from unittest.mock import MagicMock

from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from libs.api.routes import sentry
from libs.config import CallBotConfig, Settings

SECRET = "test-sentry-secret"
GROUP_ID = -100123456789
TOPIC_ID = 42

VALID_PAYLOAD = {
    "action": "triggered",
    "data": {
        "event": {
            "title": "ZeroDivisionError: division by zero",
            "web_url": "https://sentry.io/issues/123/",
            "project_name": "call-bot",
        },
        "triggered_rule": "Alert on Error",
    },
}


def _make_settings(
    *,
    secret: str = SECRET,
    group_id: int = GROUP_ID,
    topic_id: int = TOPIC_ID,
) -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
        sentry_webhook_secret=secret,
        error_topic_group_id=group_id,
        error_topic_id=topic_id,
        call=CallBotConfig(),
    )


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, bot: MagicMock, settings: Settings) -> None:
        super().__init__()
        self._bot = bot
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot


def _make_app(
    bot: MagicMock | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    app = FastAPI()
    app.include_router(sentry.router)
    container = make_async_container(
        _MockProvider(
            bot=bot or MagicMock(),
            settings=settings or _make_settings(),
        ),
    )
    setup_dishka(container, app)
    return app


def _sign(body: bytes, secret: str = SECRET) -> str:
    return _hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _signed_post(client: TestClient, payload: dict, secret: str = SECRET) -> ...:
    """POST with valid HMAC signature."""
    body = json.dumps(payload).encode()
    sig = _sign(body, secret)
    return client.post(
        "/webhook/sentry",
        content=body,
        headers={
            "Sentry-Hook-Signature": sig,
            "Content-Type": "application/json",
        },
    )


class TestSentrySignatureVerification:
    def test_rejects_missing_signature(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/webhook/sentry", json=VALID_PAYLOAD)
            assert resp.status_code == 403

    def test_rejects_wrong_signature(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/sentry",
                json=VALID_PAYLOAD,
                headers={"Sentry-Hook-Signature": "wrong"},
            )
            assert resp.status_code == 403

    def test_accepts_valid_signature(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = _signed_post(client, VALID_PAYLOAD)
            assert resp.status_code == 200

    def test_skips_verification_if_no_secret(self) -> None:
        settings = _make_settings(secret="")
        app = _make_app(settings=settings)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/webhook/sentry", json=VALID_PAYLOAD)
            assert resp.status_code == 200


class TestSentryAlertProcessing:
    def test_ignores_non_triggered_action(self) -> None:
        bot = MagicMock()
        app = _make_app(bot=bot)
        payload = {**VALID_PAYLOAD, "action": "resolved"}
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = _signed_post(client, payload)
            assert resp.status_code == 200
            bot.send_message.assert_not_called()

    def test_sends_to_telegram_on_triggered(self) -> None:
        bot = MagicMock()
        app = _make_app(bot=bot)
        with TestClient(app, raise_server_exceptions=False) as client:
            _signed_post(client, VALID_PAYLOAD)
            bot.send_message.assert_called_once()
            call_kwargs = bot.send_message.call_args.kwargs
            assert call_kwargs["chat_id"] == GROUP_ID
            assert call_kwargs["message_thread_id"] == TOPIC_ID

    def test_returns_200_if_topic_not_configured(self) -> None:
        bot = MagicMock()
        settings = _make_settings(group_id=0, topic_id=0)
        app = _make_app(bot=bot, settings=settings)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = _signed_post(client, VALID_PAYLOAD)
            assert resp.status_code == 200
            bot.send_message.assert_not_called()

    def test_returns_200_even_if_send_fails(self) -> None:
        bot = MagicMock()
        bot.send_message.side_effect = RuntimeError("Telegram down")
        app = _make_app(bot=bot)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = _signed_post(client, VALID_PAYLOAD)
            assert resp.status_code == 200


class TestFormatAlert:
    """Unit tests for _format_alert — direct function calls, no HTTP."""

    def test_format_includes_title(self) -> None:
        from libs.api.routes.sentry import SentryAlert, _format_alert

        alert = SentryAlert(**VALID_PAYLOAD)
        text = _format_alert(alert)
        assert "<b>ZeroDivisionError: division by zero</b>" in text

    def test_format_fallback_title(self) -> None:
        from libs.api.routes.sentry import SentryAlert, _format_alert

        alert = SentryAlert(
            action="triggered", data={"event": {}, "triggered_rule": ""},
        )
        text = _format_alert(alert)
        assert "<b>Sentry Alert</b>" in text

    def test_format_includes_rule_and_project(self) -> None:
        from libs.api.routes.sentry import SentryAlert, _format_alert

        alert = SentryAlert(**VALID_PAYLOAD)
        text = _format_alert(alert)
        assert "Rule: Alert on Error" in text
        assert "Project: call-bot" in text

    def test_format_includes_sentry_url(self) -> None:
        from libs.api.routes.sentry import SentryAlert, _format_alert

        alert = SentryAlert(**VALID_PAYLOAD)
        text = _format_alert(alert)
        assert '<a href="https://sentry.io/issues/123/">Open in Sentry</a>' in text

    def test_format_minimal_fields(self) -> None:
        from libs.api.routes.sentry import SentryAlert, _format_alert

        alert = SentryAlert()
        text = _format_alert(alert)
        assert text == "<b>Sentry Alert</b>"
