"""Tests for Unitalk webhook handler."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from call_bot.webhook.unitalk import create_unitalk_routes
from libs.config import CallBotConfig, Settings

VALID_PAYLOAD = {
    "event": "CALL_END",
    "call": {
        "id": 1091944,
        "state": "ANSWER",
        "meta": "42:111222",
        "from": "380505557182",
        "to": ["10000"],
        "secondsFullTime": 19,
        "secondsTalk": 9,
        "source": "API_CALL",
        "direction": "OUT",
    },
}

SECRET = "test-secret"


def _make_settings() -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
        call=CallBotConfig(topic_group_id=-100, error_topic_id=1),
    )


def _make_app(
    result_store: AsyncMock | None = None,
    bg_factory: MagicMock | None = None,
    bot: MagicMock | None = None,
) -> web.Application:
    app = web.Application()
    app["webhook_secret"] = SECRET
    app["result_store"] = result_store or AsyncMock()
    app["bg_factory"] = bg_factory or MagicMock()
    app["bot"] = bot or MagicMock()
    app["settings"] = _make_settings()
    create_unitalk_routes(app)
    return app


class TestWebhookSecretVerification:
    @pytest.mark.asyncio
    async def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post("/webhook/unitalk", json=VALID_PAYLOAD)
            assert resp.status == 403

    @pytest.mark.asyncio
    async def test_rejects_wrong_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": "wrong"},
            )
            assert resp.status == 403

    @pytest.mark.asyncio
    async def test_accepts_correct_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200


class TestCallEndProcessing:
    @pytest.mark.asyncio
    async def test_stores_result_with_unitalk_state(self) -> None:
        store = AsyncMock()
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_awaited_once_with(
                telegram_id=111222,
                contact_id=42,
                unitalk_state="ANSWER",
                seconds_talk=9,
            )

    @pytest.mark.asyncio
    async def test_stores_busy_unitalk_state(self) -> None:
        store = AsyncMock()
        app = _make_app(result_store=store)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSY"},
        }
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            assert store.store_result.call_args.kwargs["unitalk_state"] == "BUSY"

    @pytest.mark.asyncio
    async def test_stores_no_answer_unitalk_state(self) -> None:
        store = AsyncMock()
        app = _make_app(result_store=store)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            assert store.store_result.call_args.kwargs["unitalk_state"] == "NOANSWER"

    @pytest.mark.asyncio
    async def test_triggers_bg_update(self) -> None:
        bg_factory = MagicMock()
        bg_manager = AsyncMock()
        bg_factory.bg.return_value = bg_manager
        app = _make_app(bg_factory=bg_factory)
        async with TestClient(TestServer(app)) as client:
            await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            bg_factory.bg.assert_called_once()
            bg_manager.update.assert_awaited_once_with({})

    @pytest.mark.asyncio
    async def test_ignores_non_call_end_event(self) -> None:
        store = AsyncMock()
        payload = {**VALID_PAYLOAD, "event": "OTHER_EVENT"}
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_returns_400_for_malformed_json(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                data=b"not json",
                headers={
                    "X-Webhook-Secret": SECRET,
                    "Content-Type": "application/json",
                },
            )
            assert resp.status == 400

    @pytest.mark.asyncio
    async def test_returns_200_for_invalid_meta_format(self) -> None:
        store = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": "no_colon"},
        }
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_returns_200_even_if_store_result_fails(self) -> None:
        """Redis down: store_result raises -> still return 200."""
        store = AsyncMock()
        store.store_result.side_effect = ConnectionError("Redis down")
        app = _make_app(result_store=store)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_notifies_error_topic_on_store_failure(self) -> None:
        """Redis down: store_result raises -> notify_error_topic called."""
        store = AsyncMock()
        store.store_result.side_effect = ConnectionError("Redis down")
        bot = AsyncMock()
        app = _make_app(result_store=store, bot=bot)
        async with TestClient(TestServer(app)) as client:
            await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            bot.send_message.assert_called_once()
            call_kw = bot.send_message.call_args.kwargs
            assert call_kw["chat_id"] == -100
            assert call_kw["message_thread_id"] == 1
            assert "store_result failed" in call_kw["text"]

    @pytest.mark.asyncio
    async def test_stores_result_even_if_bg_update_fails(self) -> None:
        store = AsyncMock()
        bg_factory = MagicMock()
        bg_factory.bg.side_effect = RuntimeError("no dialog")
        app = _make_app(result_store=store, bg_factory=bg_factory)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            store.store_result.assert_awaited_once()
