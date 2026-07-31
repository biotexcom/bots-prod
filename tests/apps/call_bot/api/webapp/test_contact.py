"""Tests for POST /api/webapp/contact endpoint."""

import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, patch
from urllib.parse import quote

import asyncpg
from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient
from redis.exceptions import RedisError

from apps.call_bot.api.routes.webapp import router as webapp_router
from apps.call_bot.errors import (
    ManualAddRefusalCode,
    ManualAddRefused,
    PhoneValidationError,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.main_message_service import MainMessageService
from apps.call_bot.services.manual_add_service import CreateOutcome
from apps.call_bot.services.protocols import (
    ContactCreator,
    FormReader,
    FormWriter,
)
from libs.core.config import Settings
from libs.core.i18n import _lang_var

BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"


def _make_init_data(user_id: int = 111222, language_code: str | None = None) -> str:
    user_obj: dict[str, object] = {"id": user_id, "first_name": "Test"}
    if language_code is not None:
        user_obj["language_code"] = language_code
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


def _auth_header(
    user_id: int = 111222, language_code: str | None = None
) -> dict[str, str]:
    return {"Authorization": f"tma {_make_init_data(user_id, language_code)}"}


class _MockContactProvider(Provider):
    scope = Scope.REQUEST

    def __init__(
        self,
        creator: AsyncMock,
        settings: Settings,
        session: AsyncMock,
        main_msg: AsyncMock,
        call_state: AsyncMock,
        bot: AsyncMock,
    ) -> None:
        super().__init__()
        self._creator = creator
        self._settings = settings
        self._session = session
        self._main_msg = main_msg
        self._call_state = call_state
        self._bot = bot

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide
    def contact_creator(self) -> ContactCreator:
        return self._creator

    @provide
    def form_reader(self) -> FormReader:
        return AsyncMock()

    @provide
    def form_writer(self) -> FormWriter:
        return AsyncMock()

    @provide
    def trainee_session(self) -> RedisTraineeSession:
        return self._session

    @provide
    def main_message_service(self) -> MainMessageService:
        return self._main_msg

    @provide
    def call_state(self) -> RedisCallState:
        return self._call_state

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot


def _make_app(
    creator: AsyncMock | None = None,
    session: AsyncMock | None = None,
    main_msg: AsyncMock | None = None,
    call_state: AsyncMock | None = None,
) -> FastAPI:
    settings = Settings(
        bot_token=BOT_TOKEN,
        database_url="postgresql://localhost/test",
        debug=True,
    )
    if session is None:
        session = AsyncMock()
        session.get_batch.return_value = None  # default: skip background render
    app = FastAPI()
    app.include_router(webapp_router)
    container = make_async_container(
        _MockContactProvider(
            creator=creator or AsyncMock(),
            settings=settings,
            session=session,
            main_msg=main_msg or AsyncMock(),
            call_state=call_state or AsyncMock(),
            bot=AsyncMock(),
        ),
    )
    setup_dishka(container, app)
    return app


class TestCreateContact:
    def test_creates_contact_returns_id(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = CreateOutcome(
            contact_id=42, adopted=False, previous_holder=None
        )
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

    def test_a_refusal_is_a_409_carrying_its_code(self) -> None:
        creator = AsyncMock()
        creator.create_contact.side_effect = ManualAddRefused(
            ManualAddRefusalCode.IN_PROGRAM
        )
        app = _make_app(creator=creator)
        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/api/webapp/contact", json=body, headers=_auth_header()
            )
        assert resp.status_code == 409
        # A CODE, never prose — the webapp owns the wording.
        assert resp.json()["detail"] == "in_program"

    def test_two_cards_pages_the_error_topic_with_both_ids(self) -> None:
        creator = AsyncMock()
        creator.create_contact.side_effect = ManualAddRefused(
            ManualAddRefusalCode.TWO_CARDS, contact_ids=(3966, 24067)
        )
        app = _make_app(creator=creator)
        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            patch("apps.call_bot.api.routes.webapp.contact.logger") as log,
            TestClient(app, raise_server_exceptions=False) as client,
        ):
            resp = client.post(
                "/api/webapp/contact", json=body, headers=_auth_header()
            )
        assert resp.status_code == 409
        assert resp.json()["detail"] == "two_cards"
        assert log.error.call_args.args[0] == "manual_add_phone_conflict"
        assert log.error.call_args.kwargs["contact_ids"] == [3966, 24067]

    def test_create_clears_block_and_resets_tabs(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = CreateOutcome(
            contact_id=42, adopted=False, previous_holder=None
        )
        session = AsyncMock()
        session.get_batch.return_value = None  # no batch → skip list re-render
        main_msg = AsyncMock()
        app = _make_app(creator=creator, session=session, main_msg=main_msg)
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
        assert resp.status_code == 200
        session.save_adding_contact.assert_awaited_once_with(111222, False)
        main_msg.sync_obzvon_anchor.assert_awaited_once_with(111222)

    def test_create_rerenders_batch_list_when_batch_present(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = CreateOutcome(
            contact_id=42, adopted=False, previous_holder=None
        )
        session = AsyncMock()
        session.get_batch.return_value = [1, 2, 3]
        session.get_main_msg_id.return_value = 555
        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {}
        app = _make_app(creator=creator, session=session, call_state=call_state)
        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            patch(
                "apps.call_bot.api.routes.webapp.contact.fire_and_forget_batch_render"
            ) as render,
            TestClient(app, raise_server_exceptions=False) as client,
        ):
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        call_state.get_batch_states.assert_awaited_once_with(111222, [1, 2, 3])
        render.assert_called_once()

    def test_create_returns_200_even_if_block_close_fails(self) -> None:
        creator = AsyncMock()
        creator.create_contact.return_value = CreateOutcome(
            contact_id=42, adopted=False, previous_holder=None
        )
        session = AsyncMock()
        session.save_adding_contact.side_effect = RedisError("redis down")
        app = _make_app(creator=creator, session=session)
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
        assert resp.status_code == 200
        assert resp.json() == {"contact_id": 42}

    def test_batch_render_runs_under_webapp_boundary_language(self) -> None:
        """contact.py's add-contact main re-render has NO _lang_var override; it
        relies on get_telegram_user setting the language from initData. A uz
        manager's POST must run the background batch render under _lang_var=='uz'
        — the context the fire-and-forget task then copies."""
        creator = AsyncMock()
        creator.create_contact.return_value = CreateOutcome(
            contact_id=42, adopted=False, previous_holder=None
        )
        session = AsyncMock()
        session.get_batch.return_value = [1, 2, 3]
        session.get_main_msg_id.return_value = 555
        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {}
        app = _make_app(creator=creator, session=session, call_state=call_state)
        body = {
            "name": "Мария Тест",
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        seen: dict[str, str] = {}

        def capture(*_args: object, **_kwargs: object) -> None:
            seen["lang"] = _lang_var.get()

        with (
            patch(
                "apps.call_bot.api.routes.webapp.contact.fire_and_forget_batch_render",
                side_effect=capture,
            ),
            TestClient(app, raise_server_exceptions=False) as client,
        ):
            resp = client.post(
                "/api/webapp/contact",
                json=body,
                headers=_auth_header(language_code="uz"),
            )
        assert resp.status_code == 200
        assert seen["lang"] == "uz"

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

    def test_500_on_db_failure(self) -> None:
        # A rolled-back pipeline-entry transaction surfaces as an asyncpg error;
        # the route must return 500 so nothing is silently lost.
        creator = AsyncMock()
        creator.create_contact.side_effect = asyncpg.PostgresError("txn failed")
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
        assert resp.status_code == 500
