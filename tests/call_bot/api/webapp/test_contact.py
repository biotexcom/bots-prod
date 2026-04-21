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
    FormReader,
    FormWriter,
)
from libs.config import Settings
from libs.telegram.protocols import PotentialTopicEnsurer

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
        settings: Settings,
        potential_topic: AsyncMock | None = None,
    ) -> None:
        super().__init__()
        self._creator = creator
        self._settings = settings
        self._potential_topic = potential_topic or AsyncMock(
            spec=PotentialTopicEnsurer,
        )
        self._potential_topic.ensure_potential_topic.return_value = 9999

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide
    def contact_creator(self) -> ContactCreator:
        return self._creator  # type: ignore[return-value]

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

    @provide
    def potential_topic(self) -> PotentialTopicEnsurer:
        return self._potential_topic  # type: ignore[return-value]


def _make_app(
    creator: AsyncMock | None = None,
    potential_topic: AsyncMock | None = None,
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
            settings=settings,
            potential_topic=potential_topic,
        ),
    )
    setup_dishka(container, app)
    return app


class TestCreateContact:
    def test_creates_contact_returns_id(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = 42
        app = _make_app(creator=creator)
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


class TestCreateContactEnsurePotentialTopic:
    """Phase S1b: manually_added contact schedules background topic ensure."""

    async def _drain_pending(self) -> None:
        """Wait for all pending background topic tasks to complete."""
        import asyncio

        from call_bot.api.routes.webapp.contact import _pending_topic_tasks

        pending = list(_pending_topic_tasks)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    def test_create_schedules_ensure_potential_topic(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = 42
        topic = AsyncMock(spec=PotentialTopicEnsurer)
        topic.ensure_potential_topic.return_value = 8888
        app = _make_app(creator=creator, potential_topic=topic)

        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(user_id=111222),
            )
        assert resp.status_code == 200

        import asyncio

        asyncio.run(self._drain_pending())
        topic.ensure_potential_topic.assert_awaited_once_with(111222)

