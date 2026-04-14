"""Tests for POST /api/webapp/contact endpoint."""

import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import quote

from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from call_bot.api.routes.webapp import router as webapp_router
from call_bot.errors import PhoneValidationError
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CardDataFetcher,
    ContactCreator,
    DispositionReporter,
    FormReader,
    FormWriter,
)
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


class _MockContactProvider(Provider):
    scope = Scope.REQUEST

    def __init__(
        self,
        creator: AsyncMock,
        reporter: AsyncMock,
        settings: Settings,
    ) -> None:
        super().__init__()
        self._creator = creator
        self._reporter = reporter
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide
    def contact_creator(self) -> ContactCreator:
        return self._creator  # type: ignore[return-value]

    @provide
    def disposition_reporter(self) -> DispositionReporter:
        return self._reporter  # type: ignore[return-value]

    @provide
    def form_reader(self) -> FormReader:
        return AsyncMock()  # type: ignore[return-value]

    @provide
    def form_writer(self) -> FormWriter:
        return AsyncMock()  # type: ignore[return-value]

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return MagicMock(spec=Bot)  # type: ignore[return-value]

    @provide
    def card_fetcher(self) -> CardDataFetcher:
        return AsyncMock(spec=CardDataFetcher)  # type: ignore[return-value]

    @provide(scope=Scope.APP)
    def redis_trainee_session(self) -> RedisTraineeSession:
        return MagicMock(spec=RedisTraineeSession)  # type: ignore[return-value]


def _make_app(
    creator: AsyncMock | None = None,
    reporter: AsyncMock | None = None,
) -> FastAPI:
    settings = Settings(
        bot_token=BOT_TOKEN,
        supabase_url="http://x",
        supabase_key="k",
        database_url="postgresql://localhost/test",
        debug=True,
    )
    app = FastAPI()
    app.include_router(webapp_router)
    container = make_async_container(
        _MockContactProvider(
            creator=creator or AsyncMock(),
            reporter=reporter or AsyncMock(),
            settings=settings,
        ),
    )
    setup_dishka(container, app)
    return app


class TestCreateContact:
    def test_creates_contact_returns_id(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = 42
        reporter = AsyncMock()
        app = _make_app(creator=creator, reporter=reporter)
        body = {
            "name": "Мария Тест",
            "phones": [
                {"phone": "+998901234567", "is_primary": True},
            ],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        assert resp.json() == {"contact_id": 42}
        creator.create_contact.assert_awaited_once()

    def test_401_without_auth(self) -> None:
        app = _make_app()
        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/api/webapp/contact", json=body)
        assert resp.status_code == 401

    def test_422_missing_name(self) -> None:
        app = _make_app()
        body = {
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_422_empty_phones(self) -> None:
        app = _make_app()
        body = {"name": "Мария Тест", "phones": []}
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_422_phone_validation_error(self) -> None:
        creator = AsyncMock()
        creator.create_contact.side_effect = PhoneValidationError(
            "exactly_one_primary",
        )
        app = _make_app(creator=creator)
        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_fires_background_sheets_report(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = 42
        reporter = AsyncMock()
        app = _make_app(creator=creator, reporter=reporter)
        body = {
            "name": "Мария Тест",
            "phones": [
                {"phone": "+998901234567", "is_primary": True},
            ],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        # report_manual_add was called as a background task
        reporter.report_manual_add.assert_called_once()
        call_kwargs = reporter.report_manual_add.call_args.kwargs
        assert call_kwargs["telegram_id"] == 111222
        assert call_kwargs["name"] == "Мария Тест"
        assert call_kwargs["phone"] == "+998901234567"

    def test_report_uses_primary_phone_not_first(self) -> None:
        """Background report sends the primary phone, not the first in list."""
        creator = AsyncMock()
        creator.create_contact.return_value = 42
        reporter = AsyncMock()
        app = _make_app(creator=creator, reporter=reporter)
        body = {
            "name": "Мария Тест",
            "phones": [
                {"phone": "+998901111111", "is_primary": False},
                {"phone": "+998902222222", "is_primary": True},
            ],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        call_kwargs = reporter.report_manual_add.call_args.kwargs
        assert call_kwargs["phone"] == "+998902222222"
