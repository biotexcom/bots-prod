"""Tests for FastAPI webhook app factory and health endpoint."""

from unittest.mock import AsyncMock, MagicMock

from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from call_bot.api import routes as unitalk_routes
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.api.routes import health
from libs.config import CallBotConfig, Settings

SECRET = "test-secret"


class _MinimalProvider(Provider):
    """Minimal Dishka provider for app-level tests."""

    scope = Scope.REQUEST

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return Settings(
            bot_token="t",
            supabase_url="http://x",
            supabase_key="k",
            database_url="postgresql://localhost/test",
            debug=True,
            call=CallBotConfig(),
        )

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return MagicMock()

    @provide
    def call_state(self) -> RedisCallState:
        return AsyncMock()  # type: ignore[return-value]

    @provide
    def session(self) -> RedisTraineeSession:
        return AsyncMock()  # type: ignore[return-value]

    @provide
    def card_fetcher(self) -> CardDataFetcher:
        return AsyncMock()  # type: ignore[return-value]


def _make_test_app() -> FastAPI:
    app = FastAPI()
    app.include_router(unitalk_routes.router)
    app.include_router(health.router)
    container = make_async_container(_MinimalProvider())
    setup_dishka(container, app)
    return app


class TestHealthEndpoint:
    def test_returns_200(self) -> None:
        app = _make_test_app()
        with TestClient(app) as client:
            resp = client.get("/health")
            assert resp.status_code == 200
            assert resp.json() == {"status": "ok"}


class TestWebhookRouteExists:
    def test_webhook_route_not_404(self) -> None:
        app = _make_test_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json={"event": "OTHER"},
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code != 404
