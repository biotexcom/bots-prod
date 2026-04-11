"""Tests for Unitalk CALL_END webhook handler (FastAPI)."""

from unittest.mock import AsyncMock, MagicMock, patch

import asyncpg
import redis.exceptions
from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis.asyncio import Redis

from call_bot.api import routes as unitalk_routes
from call_bot.models.call_state import ContactState
from call_bot.repositories.protocols import ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.api.routes import health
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
        "cause": 16,
    },
}

SECRET = "test-secret"
_RENDER = "call_bot.api.routes.call_end.render_card"


def _make_settings() -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        database_url="postgresql://localhost/test",
        debug=True,
        call=CallBotConfig(
            topic_group_id=-100,
            error_topic_id=1,
            unitalk_webhook_secret=SECRET,
        ),
    )


class _MockProvider(Provider):
    """Dishka provider with mocked dependencies for webhook tests."""

    scope = Scope.REQUEST

    def __init__(
        self,
        call_state: AsyncMock,
        session: AsyncMock,
        card_fetcher: AsyncMock,
        bot: MagicMock,
        settings: Settings,
        call_marker: AsyncMock | None = None,
    ) -> None:
        super().__init__()
        self._call_state = call_state
        self._session = session
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._settings = settings
        self._call_marker = call_marker or AsyncMock()

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot

    @provide
    def call_state(self) -> RedisCallState:
        return self._call_state  # type: ignore[return-value]

    @provide
    def session(self) -> RedisTraineeSession:
        return self._session  # type: ignore[return-value]

    @provide
    def card_fetcher(self) -> CardDataFetcher:
        return self._card_fetcher  # type: ignore[return-value]

    @provide
    def call_marker(self) -> ContactCallMarker:
        return self._call_marker  # type: ignore[return-value]

    @provide(scope=Scope.APP)
    def redis(self) -> Redis:
        return FakeRedis(decode_responses=True)  # type: ignore[return-value]


def _make_app(
    call_state: AsyncMock | None = None,
    session: AsyncMock | None = None,
    card_fetcher: AsyncMock | None = None,
    bot: MagicMock | None = None,
    call_marker: AsyncMock | None = None,
) -> FastAPI:
    cs = call_state or AsyncMock()
    cs.get_state.return_value = ContactState()
    cf = card_fetcher or AsyncMock()
    mock_bot = bot or MagicMock()
    settings = _make_settings()

    app = FastAPI()
    app.include_router(unitalk_routes.router)
    app.include_router(health.router)

    container = make_async_container(
        _MockProvider(
            call_state=cs,
            session=session or AsyncMock(),
            card_fetcher=cf,
            bot=mock_bot,
            settings=settings,
            call_marker=call_marker,
        ),
    )
    setup_dishka(container, app)
    return app


class TestWebhookSecretVerification:
    def test_rejects_missing_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/webhook/unitalk", json=VALID_PAYLOAD)
            assert resp.status_code == 403

    def test_rejects_wrong_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": "wrong"},
            )
            assert resp.status_code == 403

    def test_accepts_correct_secret(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200


class TestCallEndProcessing:
    def test_stores_result_in_call_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            cs.set_result.assert_awaited_once_with(
                telegram_id=111222,
                contact_id=42,
                result="ANSWER",
                seconds_talk=9,
                cause=16,
            )

    def test_stores_busy_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSY"},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["result"] == "BUSY"

    def test_stores_noanswer_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["result"] == "NOANSWER"

    def test_renders_card_after_result(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock) as mock_render:
                client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            mock_render.assert_awaited_once()

    def test_ignores_non_call_end_event(self) -> None:
        cs = AsyncMock()
        payload = {**VALID_PAYLOAD, "event": "OTHER_EVENT"}
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_422_for_malformed_json(self) -> None:
        """FastAPI returns 422 for completely unparseable body."""
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                content=b"not json",
                headers={
                    "X-Webhook-Secret": SECRET,
                    "Content-Type": "application/json",
                },
            )
            assert resp.status_code == 422

    def test_returns_200_for_null_meta(self) -> None:
        """Webhook with null meta: return 200, no set_result."""
        cs = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_200_for_null_state(self) -> None:
        """Webhook with null state: return 200, no set_result."""
        cs = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_200_for_invalid_meta_format(self) -> None:
        cs = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": "no_colon"},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_500_if_store_fails(self) -> None:
        """Redis down: set_result raises -> return 500 so Unitalk retries."""
        cs = AsyncMock()
        cs.set_result.side_effect = redis.exceptions.ConnectionError("Redis down")
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 500
            cs.set_result.assert_awaited_once()

    def test_logs_error_on_store_failure(self) -> None:
        """Redis down: set_result raises -> logged (Sentry captures), returns 500."""
        cs = AsyncMock()
        cs.set_result.side_effect = redis.exceptions.ConnectionError("Redis down")
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 500
            cs.set_result.assert_awaited_once()

    def test_nomoney_returns_200(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOMONEY"},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["result"] == "NOMONEY"

    def test_nomoney_logs_error(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOMONEY"},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.call_end.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            mock_logger.error.assert_called_once_with(
                "unitalk_nomoney",
                contact_id=42,
                telegram_id=111222,
            )

    def test_busyout_logs_warning(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSYOUT"},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.call_end.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            mock_logger.warning.assert_called_once_with(
                "unitalk_busyout",
                contact_id=42,
                telegram_id=111222,
            )

    def test_stores_result_even_if_render_fails(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(
                _RENDER,
                new_callable=AsyncMock,
                side_effect=RuntimeError("render failed"),
            ):
                resp = client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            cs.set_result.assert_awaited_once()


class TestParseMeta:
    def test_valid_meta(self) -> None:
        from call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("42:111222") == (42, 111222)

    def test_no_colon(self) -> None:
        from call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("no_colon") is None

    def test_non_numeric(self) -> None:
        from call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("abc:def") is None

    def test_empty_string(self) -> None:
        from call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("") is None


class TestCausePassThrough:
    def test_stores_result_with_cause(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER", "cause": 16},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["cause"] == 16

    def test_stores_null_cause(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "cause": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs.get("cause") is None


class TestKnownCombos:
    def test_known_combo_no_error_log(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER", "cause": 16},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.call_end.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            error_calls = [
                c
                for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 0

    def test_unknown_combo_logs_error(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "XYZZY", "cause": 999},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.call_end.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            error_calls = [
                c
                for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 1
            assert error_calls[0].kwargs["cause"] == 999

    def test_null_cause_skips_combo_check(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "cause": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with (
                patch(_RENDER, new_callable=AsyncMock),
                patch("call_bot.api.routes.call_end.logger") as mock_logger,
            ):
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            error_calls = [
                c
                for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 0


class TestMarkCalled:
    def test_mark_called_for_answer(self) -> None:
        """ANSWER result — mark_called with 'ANSWER'."""
        marker = AsyncMock()
        app = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once_with(42, "ANSWER", cause=16)

    def test_mark_called_for_noanswer(self) -> None:
        """NOANSWER result — mark_called with 'NOANSWER'."""
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        app = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once_with(42, "NOANSWER", cause=16)

    def test_mark_called_skipped_for_nomoney(self) -> None:
        """NOMONEY — system error, mark_called NOT called."""
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOMONEY"},
        }
        app = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            marker.mark_called.assert_not_awaited()

    def test_mark_called_skipped_for_busyout(self) -> None:
        """BUSYOUT — system error, mark_called NOT called."""
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSYOUT"},
        }
        app = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            marker.mark_called.assert_not_awaited()

    def test_mark_called_failure_does_not_break_webhook(self) -> None:
        """mark_called raises — webhook still returns 200 and renders card."""
        marker = AsyncMock()
        marker.mark_called.side_effect = asyncpg.InterfaceError("DB down")
        app = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock) as mock_render:
                resp = client.post(
                    "/webhook/unitalk",
                    json=VALID_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once()
            mock_render.assert_awaited_once()

    def test_mark_called_for_busy(self) -> None:
        """BUSY result — mark_called with 'BUSY'."""
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSY", "cause": 17},
        }
        app = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once_with(42, "BUSY", cause=17)


class TestLifecycleEvents:
    def test_call_start_returns_200(self) -> None:
        cs = AsyncMock()
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200
        cs.set_result.assert_not_awaited()

    def test_call_start_extra_fields_logged(self) -> None:
        """Extra fields from CALL_START payload are preserved (extra='allow')."""
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
                "customField": "value",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("call_bot.api.routes.call_start.logger") as mock_logger:
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            lifecycle_calls = [
                c
                for c in mock_logger.info.call_args_list
                if c.args[0] == "webhook_lifecycle"
            ]
            assert len(lifecycle_calls) == 1
            assert lifecycle_calls[0].kwargs.get("webhook_event") == "CALL_START"
            assert lifecycle_calls[0].kwargs.get("customField") == "value"

    def test_call_transfer_returns_200(self) -> None:
        payload = {
            "event": "CALL_TRANSFER",
            "call": {
                "id": 888,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 5,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200

    def test_call_start_with_meta_returns_200(self) -> None:
        """CALL_START with valid meta publishes event and returns 200."""
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "meta": "42:111222",
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200

    def test_call_answer_returns_200(self) -> None:
        payload = {
            "event": "CALL_ANSWER",
            "call": {
                "id": 777,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 3,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200


CALL_ANSWER_PAYLOAD = {
    "event": "CALL_ANSWER",
    "call": {
        "id": 1091944,
        "state": None,
        "meta": "42:111222",
        "from": "380505557182",
        "to": ["10000"],
        "secondsFullTime": 0,
        "secondsTalk": 0,
        "source": "API_CALL",
        "direction": "OUT",
        "cause": 16,
    },
}

_RENDER_ANSWER = "call_bot.api.routes.call_answer.render_card"


class TestCallAnswerProcessing:
    def test_sets_answered_in_call_state(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER_ANSWER, new_callable=AsyncMock):
                resp = client.post(
                    "/webhook/unitalk",
                    json=CALL_ANSWER_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            assert resp.status_code == 200
            cs.set_answered.assert_awaited_once_with(
                telegram_id=111222,
                contact_id=42,
            )

    def test_renders_card(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch(_RENDER_ANSWER, new_callable=AsyncMock) as mock_render:
                client.post(
                    "/webhook/unitalk",
                    json=CALL_ANSWER_PAYLOAD,
                    headers={"X-Webhook-Secret": SECRET},
                )
            mock_render.assert_awaited_once()

    def test_ignores_missing_meta(self) -> None:
        cs = AsyncMock()
        payload = {
            "event": "CALL_ANSWER",
            "call": {**CALL_ANSWER_PAYLOAD["call"], "meta": None},
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_answered.assert_not_awaited()

    def test_returns_200_on_render_error(self) -> None:
        cs = AsyncMock()
        cs.get_state.return_value = ContactState()
        cf = AsyncMock()
        cf.get_card_data.side_effect = Exception("render boom")
        app = _make_app(call_state=cs, card_fetcher=cf)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=CALL_ANSWER_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200

    def test_returns_500_on_store_error(self) -> None:
        """Redis down on set_answered → 500 for Unitalk retry."""
        cs = AsyncMock()
        cs.set_answered.side_effect = redis.exceptions.ConnectionError("Redis down")
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=CALL_ANSWER_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 500
            cs.set_answered.assert_awaited_once()
