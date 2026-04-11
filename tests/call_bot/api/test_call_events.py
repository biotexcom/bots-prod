"""Tests for SSE call events endpoint — auth verification."""

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis.asyncio import Redis

from call_bot.api.routes.call_events import router
from libs.config import CallBotConfig, Settings

SSE_SECRET = "test-sse-secret"


class _SSEProvider(Provider):
    """Minimal Dishka provider for SSE endpoint tests."""

    def __init__(self, settings: Settings, fake_redis: FakeRedis) -> None:
        super().__init__()
        self._settings = settings
        self._redis = fake_redis

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return self._redis


def _make_app(sse_secret: str = SSE_SECRET) -> FastAPI:
    settings = Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        database_url="postgresql://localhost/test",
        debug=True,
        call=CallBotConfig(sse_secret=sse_secret),
    )
    app = FastAPI()
    app.include_router(router)
    fake_redis = FakeRedis(decode_responses=True)
    container = make_async_container(_SSEProvider(settings, fake_redis))
    setup_dishka(container, app)
    return app


class TestSSEAuth:
    """Auth tests — these return 403 immediately, no streaming."""

    def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/call-events/111222")
        assert resp.status_code == 403

    def test_rejects_wrong_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get(
                "/api/call-events/111222",
                headers={"X-SSE-Secret": "wrong-token"},
            )
        assert resp.status_code == 403

    def test_rejects_empty_secret_when_configured(self) -> None:
        """Empty header doesn't match configured secret."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get(
                "/api/call-events/111222",
                headers={"X-SSE-Secret": ""},
            )
        assert resp.status_code == 403

    def test_rejects_when_sse_secret_unconfigured(self) -> None:
        """Endpoint returns 403 when sse_secret is empty (not configured)."""
        app = _make_app(sse_secret="")
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/call-events/111222")
        assert resp.status_code == 403
