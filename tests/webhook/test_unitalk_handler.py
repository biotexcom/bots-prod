"""Tests for Unitalk webhook handler."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from call_bot.models.call_state import ContactState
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
_RENDER = "call_bot.webhook.unitalk.render_card"


def _make_settings() -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        debug=True,
        call=CallBotConfig(topic_group_id=-100, error_topic_id=1),
    )


def _make_app(
    call_state: AsyncMock | None = None,
    session: AsyncMock | None = None,
    reader: AsyncMock | None = None,
    bot: MagicMock | None = None,
) -> web.Application:
    app = web.Application()
    app["webhook_secret"] = SECRET
    cs = call_state or AsyncMock()
    cs.get_state.return_value = ContactState()
    app["call_state"] = cs
    app["session"] = session or AsyncMock()
    app["reader"] = reader or AsyncMock()
    app["bot"] = bot or MagicMock()
    app["settings"] = _make_settings()
    create_unitalk_routes(app)
    return app


class TestWebhookSecretVerification:
    @pytest.mark.asyncio
    async def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk", json=VALID_PAYLOAD,
            )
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
            with patch(_RENDER, new_callable=AsyncMock):
                resp = await client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status == 200


class TestCallEndProcessing:
    @pytest.mark.asyncio
    async def test_stores_result_in_call_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        async with TestClient(TestServer(app)) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = await client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status == 200
            cs.set_result.assert_awaited_once_with(
                telegram_id=111222,
                contact_id=42,
                result="ANSWER",
                seconds_talk=9,
            )

    @pytest.mark.asyncio
    async def test_stores_busy_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSY"},
        }
        async with TestClient(TestServer(app)) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = await client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status == 200
            assert cs.set_result.call_args.kwargs["result"] == "BUSY"

    @pytest.mark.asyncio
    async def test_stores_noanswer_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        async with TestClient(TestServer(app)) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = await client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status == 200
            assert cs.set_result.call_args.kwargs["result"] == "NOANSWER"

    @pytest.mark.asyncio
    async def test_renders_card_after_result(self) -> None:
        app = _make_app()
        async with TestClient(TestServer(app)) as client:
            with patch(_RENDER, new_callable=AsyncMock) as mock_render:
                await client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            mock_render.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_ignores_non_call_end_event(self) -> None:
        cs = AsyncMock()
        payload = {**VALID_PAYLOAD, "event": "OTHER_EVENT"}
        app = _make_app(call_state=cs)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            cs.set_result.assert_not_awaited()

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
        cs = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": "no_colon"},
        }
        app = _make_app(call_state=cs)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            cs.set_result.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_returns_200_even_if_store_fails(self) -> None:
        """Redis down: set_result raises -> still return 200."""
        cs = AsyncMock()
        cs.set_result.side_effect = ConnectionError("Redis down")
        app = _make_app(call_state=cs)
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status == 200
            cs.set_result.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_notifies_error_topic_on_store_failure(self) -> None:
        """Redis down: set_result raises -> notify_error_topic called."""
        cs = AsyncMock()
        cs.set_result.side_effect = ConnectionError("Redis down")
        bot = AsyncMock()
        app = _make_app(call_state=cs, bot=bot)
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
    async def test_stores_result_even_if_render_fails(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        async with TestClient(TestServer(app)) as client:
            with patch(
                _RENDER,
                new_callable=AsyncMock,
                side_effect=RuntimeError("render failed"),
            ):
                resp = await client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status == 200
            cs.set_result.assert_awaited_once()
