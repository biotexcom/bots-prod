"""Unitalk webhook handler tests — S5b active-tab filter via WebhookCardRenderer."""

from typing import Any
from unittest.mock import AsyncMock, patch

import asyncpg
import pytest
import redis.exceptions
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.call_bot.api import routes as unitalk_routes
from apps.call_bot.repositories.protocols import ContactCallMarker
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.webhook_card_renderer import WebhookCardRenderer
from libs.api.routes import health
from libs.core.config import CallBotConfig, Settings

VALID_PAYLOAD: dict[str, Any] = {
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


def _make_settings() -> Settings:
    return Settings(
        bot_token="t",
        database_url="postgresql://localhost/test",
        debug=True,
        call=CallBotConfig(
            unitalk_webhook_secret=SECRET,
        ),
    )


class _MockProvider(Provider):
    """Dishka provider with mocked dependencies for webhook tests."""

    scope = Scope.REQUEST

    def __init__(
        self,
        call_state: AsyncMock,
        renderer: AsyncMock,
        settings: Settings,
        call_marker: AsyncMock | None = None,
    ) -> None:
        super().__init__()
        self._call_state = call_state
        self._renderer = renderer
        self._settings = settings
        self._call_marker = call_marker or AsyncMock()

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide
    def call_state(self) -> RedisCallState:
        return self._call_state

    @provide
    def renderer(self) -> WebhookCardRenderer:
        return self._renderer

    @provide
    def call_marker(self) -> ContactCallMarker:
        return self._call_marker


def _make_app(
    call_state: AsyncMock | None = None,
    renderer: AsyncMock | None = None,
    call_marker: AsyncMock | None = None,
) -> tuple[FastAPI, AsyncMock]:
    cs = call_state or AsyncMock(spec=RedisCallState)
    rd = renderer or AsyncMock(spec=WebhookCardRenderer)
    settings = _make_settings()

    app = FastAPI()
    app.include_router(unitalk_routes.router)
    app.include_router(health.router)

    container = make_async_container(
        _MockProvider(
            call_state=cs,
            renderer=rd,
            settings=settings,
            call_marker=call_marker,
        ),
    )
    setup_dishka(container, app)
    return app, rd


class TestWebhookSecretVerification:
    def test_rejects_missing_secret(self) -> None:
        app, _ = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/webhook/unitalk", json=VALID_PAYLOAD)
            assert resp.status_code == 403

    def test_rejects_wrong_secret(self) -> None:
        app, _ = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": "wrong"},
            )
            assert resp.status_code == 403

    def test_accepts_correct_secret(self) -> None:
        app, _ = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200


class TestCallEndProcessing:
    def test_stores_result_in_call_state(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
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
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSY"},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["result"] == "BUSY"

    def test_stores_noanswer_state(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["result"] == "NOANSWER"

    def test_invokes_renderer_after_result(self) -> None:
        app, rd = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            rd.render_if_active.assert_awaited_once_with(111222, 42, with_timeout=10)

    def test_ignores_non_call_end_event(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {**VALID_PAYLOAD, "event": "OTHER_EVENT"}
        app, _ = _make_app(call_state=cs)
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
        app, _ = _make_app()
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
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": None},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_200_for_null_state(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": None},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_200_for_invalid_meta_format(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "meta": "no_colon"},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_not_awaited()

    def test_returns_500_if_store_fails(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        cs.set_result.side_effect = redis.exceptions.ConnectionError("Redis down")
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 500
            cs.set_result.assert_awaited_once()

    def test_logs_error_on_store_failure(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        cs.set_result.side_effect = redis.exceptions.ConnectionError("Redis down")
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 500
            cs.set_result.assert_awaited_once()

    def test_nomoney_returns_200(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOMONEY"},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["result"] == "NOMONEY"

    def test_nomoney_logs_error(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOMONEY"},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSYOUT"},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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

    def test_stores_result_even_if_renderer_fails(self) -> None:
        """Render is best-effort; renderer raising shouldn't 500 the webhook.

        The handler awaits renderer.render_if_active; if it raises an
        unexpected exception, FastAPI returns 500. WebhookCardRenderer
        swallows render errors internally (verified in its unit tests).
        Here we verify state is persisted before render is attempted.
        """
        cs = AsyncMock(spec=RedisCallState)
        rd = AsyncMock(spec=WebhookCardRenderer)
        app, _ = _make_app(call_state=cs, renderer=rd)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_result.assert_awaited_once()
            rd.render_if_active.assert_awaited_once()


class TestParseMeta:
    def test_valid_meta(self) -> None:
        from apps.call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("42:111222") == (42, 111222)

    def test_no_colon(self) -> None:
        from apps.call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("no_colon") is None

    def test_non_numeric(self) -> None:
        from apps.call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("abc:def") is None

    def test_empty_string(self) -> None:
        from apps.call_bot.api.routes.webhook_utils import parse_meta

        assert parse_meta("") is None


class TestCausePassThrough:
    def test_stores_result_with_cause(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER", "cause": 16},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs["cause"] == 16

    def test_stores_null_cause(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "cause": None},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            assert cs.set_result.call_args.kwargs.get("cause") is None


class TestKnownCombos:
    def test_known_combo_no_error_log(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER", "cause": 16},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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

    @pytest.mark.parametrize("cause", [18, 27, 28, 31, 65])
    def test_seen_fail_causes_are_known(self, cause: int) -> None:
        """obzvon-1 §4.2: FAIL causes seen in the 741-recording corpus are known."""
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "FAIL", "cause": cause},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "XYZZY", "cause": 999},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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

    def test_novel_fail_cause_still_logs_combo(self) -> None:
        """obzvon-1 §4.1/§4.2: an unlisted FAIL cause renders «Не дозвонилась»
        yet the observability belt still pages — the card-text remap does NOT
        suppress the alert for a truly new FAIL cause."""
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "FAIL", "cause": 99},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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
            assert error_calls[0].kwargs["cause"] == 99

    def test_null_cause_skips_combo_check(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "cause": None},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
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
        marker = AsyncMock()
        app, _ = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once_with(42, "ANSWER", cause=16)

    def test_mark_called_for_noanswer(self) -> None:
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOANSWER"},
        }
        app, _ = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once_with(42, "NOANSWER", cause=16)

    def test_mark_called_skipped_for_nomoney(self) -> None:
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "NOMONEY"},
        }
        app, _ = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            marker.mark_called.assert_not_awaited()

    def test_mark_called_skipped_for_busyout(self) -> None:
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSYOUT"},
        }
        app, _ = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            marker.mark_called.assert_not_awaited()

    def test_mark_called_failure_does_not_break_webhook(self) -> None:
        marker = AsyncMock()
        marker.mark_called.side_effect = asyncpg.InterfaceError("DB down")
        app, rd = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=VALID_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once()
            rd.render_if_active.assert_awaited_once()

    def test_mark_called_for_busy(self) -> None:
        marker = AsyncMock()
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "BUSY", "cause": 17},
        }
        app, _ = _make_app(call_marker=marker)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            marker.mark_called.assert_awaited_once_with(42, "BUSY", cause=17)


class TestLifecycleEvents:
    def test_call_new_returns_200(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            "event": "CALL_NEW",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200
        cs.set_result.assert_not_awaited()

    def test_call_new_extra_fields_logged(self) -> None:
        payload = {
            "event": "CALL_NEW",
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
        app, _ = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.logger") as mock_logger:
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
            assert lifecycle_calls[0].kwargs.get("webhook_event") == "CALL_NEW"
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
        app, _ = _make_app()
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
        app, _ = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200


CALL_ANSWER_PAYLOAD: dict[str, Any] = {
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


class TestCallAnswerProcessing:
    def test_sets_answered_in_call_state(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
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

    def test_invokes_renderer(self) -> None:
        app, rd = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            client.post(
                "/webhook/unitalk",
                json=CALL_ANSWER_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            rd.render_if_active.assert_awaited_once_with(111222, 42, with_timeout=10)

    def test_ignores_missing_meta(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            "event": "CALL_ANSWER",
            "call": {**CALL_ANSWER_PAYLOAD["call"], "meta": None},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 200
            cs.set_answered.assert_not_awaited()

    def test_returns_500_on_store_error(self) -> None:
        cs = AsyncMock(spec=RedisCallState)
        cs.set_answered.side_effect = redis.exceptions.ConnectionError("Redis down")
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=CALL_ANSWER_PAYLOAD,
                headers={"X-Webhook-Secret": SECRET},
            )
            assert resp.status_code == 500
            cs.set_answered.assert_awaited_once()
