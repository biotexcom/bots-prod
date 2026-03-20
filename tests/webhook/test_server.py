"""Tests for webhook aiohttp server factory."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp.test_utils import TestClient, TestServer

from call_bot.webhook.server import create_webhook_app
from libs.config import CallBotConfig, Settings


def _make_settings() -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
        call=CallBotConfig(),
    )


class TestCreateWebhookApp:
    @pytest.mark.asyncio
    async def test_app_has_webhook_route(self) -> None:
        app = create_webhook_app(
            webhook_secret="secret",
            call_state=AsyncMock(),
            session=AsyncMock(),
            reader=AsyncMock(),
            bot=MagicMock(),
            settings=_make_settings(),
        )
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json={"event": "OTHER"},
                headers={"X-Webhook-Secret": "secret"},
            )
            assert resp.status == 200

    @pytest.mark.asyncio
    async def test_health_endpoint(self) -> None:
        app = create_webhook_app(
            webhook_secret="secret",
            call_state=AsyncMock(),
            session=AsyncMock(),
            reader=AsyncMock(),
            bot=MagicMock(),
            settings=_make_settings(),
        )
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/health")
            assert resp.status == 200
