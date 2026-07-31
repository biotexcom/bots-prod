"""Tests for webapp form endpoints (GET + PUT)."""

import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import quote

from aiogram import Bot
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.call_bot.api.routes.webapp import router as webapp_router
from apps.call_bot.api.routes.webapp.schemas import FormResponse, PhoneResponse
from apps.call_bot.errors import (
    AccessDeniedError,
    ContactNotFoundError,
    ManualAddRefusalCode,
    ManualAddRefused,
    PhoneValidationError,
)
from apps.call_bot.services.protocols import CardDataFetcher, FormReader, FormWriter
from apps.potential.repositories.redis_potential_session import RedisPotentialSession
from apps.potential.services.protocols import CardFetcher as PotCardFetcher
from libs.core.config import Settings
from libs.core.i18n import _lang_var

BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"
_RERENDER = "apps.call_bot.api.routes.webapp.form._try_rerender_card"
_POT_RERENDER = "apps.call_bot.api.routes.webapp.form.try_rerender_potential_card"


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


class _MockFormProvider(Provider):
    scope = Scope.REQUEST

    def __init__(
        self, reader: AsyncMock, writer: AsyncMock, settings: Settings
    ) -> None:
        super().__init__()
        self._reader = reader
        self._writer = writer
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings

    @provide
    def form_reader(self) -> FormReader:
        return self._reader

    @provide
    def form_writer(self) -> FormWriter:
        return self._writer

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return MagicMock(spec=Bot)

    @provide
    def card_fetcher(self) -> CardDataFetcher:
        return AsyncMock(spec=CardDataFetcher)

    @provide
    def pot_card_fetcher(self) -> PotCardFetcher:
        return AsyncMock(spec=PotCardFetcher)

    @provide(scope=Scope.APP)
    def pot_session(self) -> RedisPotentialSession:
        return AsyncMock(spec=RedisPotentialSession)


def _make_app(
    reader: AsyncMock | None = None,
    writer: AsyncMock | None = None,
) -> FastAPI:
    settings = Settings(
        bot_token=BOT_TOKEN,
        database_url="postgresql://localhost/test",
        debug=True,
    )
    app = FastAPI()
    app.include_router(webapp_router)
    container = make_async_container(
        _MockFormProvider(
            reader=reader or AsyncMock(),
            writer=writer or AsyncMock(),
            settings=settings,
        ),
    )
    setup_dishka(container, app)
    return app


FORM_RESPONSE = FormResponse(
    name="Тест",
    city="Ташкент",
    age=25,
    height=170,
    weight=60,
    children_count=1,
    cesarean_count=0,
    blood_type="II+",
    phones=[
        PhoneResponse(
            id=1,
            phone="+998901234567",
            country_code="UZ",
            is_primary=True,
            has_telegram=False,
            telegram_username=None,
            has_whatsapp=False,
        )
    ],
)


class TestGetForm:
    def test_returns_form_data(self) -> None:
        reader = AsyncMock()
        reader.get_form.return_value = FORM_RESPONSE
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/webapp/form/42", headers=_auth_header())
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Тест"
        assert data["city"] == "Ташкент"
        assert len(data["phones"]) == 1

    def test_401_without_auth(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/webapp/form/42")
        assert resp.status_code == 401

    def test_404_contact_not_found(self) -> None:
        reader = AsyncMock()
        reader.get_form.side_effect = ContactNotFoundError(contact_id=42)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/webapp/form/42", headers=_auth_header())
        assert resp.status_code == 404

    def test_403_access_denied(self) -> None:
        reader = AsyncMock()
        reader.get_form.side_effect = AccessDeniedError(contact_id=42)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/webapp/form/42", headers=_auth_header())
        assert resp.status_code == 403


class TestUpdateForm:
    def test_updates_successfully(self) -> None:
        writer = AsyncMock()
        app = _make_app(writer=writer)
        body = {
            "name": "Новое Имя",
            "age": 30,
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}
        writer.update_form.assert_awaited_once()

    def test_422_validation_error(self) -> None:
        app = _make_app()
        body = {
            "name": "Му",  # too short
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_422_phone_validation_error(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = PhoneValidationError("exactly_one_primary")
        app = _make_app(writer=writer)
        body = {
            "phones": [
                {"phone": "+998901234567", "is_primary": True},
                {"phone": "+998901234568", "is_primary": True},
            ],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_409_when_a_number_lives_on_another_card(self) -> None:
        # The edit path's phone-ownership refusal must reach the client as a
        # clean 409 carrying its code — unhandled it would surface as a 500.
        writer = AsyncMock()
        writer.update_form.side_effect = ManualAddRefused(
            ManualAddRefusalCode.TWO_CARDS, contact_ids=(42, 77)
        )
        app = _make_app(writer=writer)
        body = {
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 409
        assert resp.json()["detail"] == "two_cards"

    def test_401_without_auth(self) -> None:
        app = _make_app()
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put("/api/webapp/form/42", json=body)
        assert resp.status_code == 401

    def test_404_contact_not_found(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = ContactNotFoundError(contact_id=42)
        app = _make_app(writer=writer)
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock) as mock_rerender,
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 404
        mock_rerender.assert_not_awaited()

    def test_403_access_denied(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = AccessDeniedError(contact_id=42)
        app = _make_app(writer=writer)
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock) as mock_rerender,
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 403
        mock_rerender.assert_not_awaited()


class TestFormUpdateRerender:
    def test_calls_rerender_after_save(self) -> None:
        """PUT /form calls _try_rerender_card after successful save."""
        writer = AsyncMock()
        app = _make_app(writer=writer)
        body = {
            "name": "Новое Имя",
            "age": 30,
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock) as mock_rerender,
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        mock_rerender.assert_awaited_once()
        args = mock_rerender.call_args
        assert args[0][0] == 111222  # telegram_id from _auth_header
        assert args[0][1] == 42  # contact_id from URL

    def test_rerender_error_does_not_affect_response(self) -> None:
        writer = AsyncMock()
        app = _make_app(writer=writer)
        body = {
            "name": "Новое Имя",
            "age": 30,
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        assert resp.json() == {"ok": True}

    def test_no_rerender_on_save_failure(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = ContactNotFoundError(contact_id=42)
        app = _make_app(writer=writer)
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock) as mock_rerender,
            patch(_POT_RERENDER, new_callable=AsyncMock),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 404
        mock_rerender.assert_not_awaited()


class TestFormUpdateLanguageInheritance:
    def test_rerender_hooks_run_under_webapp_boundary_language(self) -> None:
        """form.py's _try_rerender_card removed its _lang_var override; both the
        call-card and potential-card re-renders now inherit the language set by
        get_telegram_user from initData. A uz manager saving the form -> both
        hooks run under _lang_var == 'uz'."""
        writer = AsyncMock()
        app = _make_app(writer=writer)
        body = {
            "name": "Yangi Ism",
            "age": 30,
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        seen: dict[str, str] = {}

        async def capture_card(*_args: object, **_kwargs: object) -> None:
            seen["card"] = _lang_var.get()

        async def capture_pot(*_args: object, **_kwargs: object) -> None:
            seen["pot"] = _lang_var.get()

        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new=capture_card),
            patch(_POT_RERENDER, new=capture_pot),
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(language_code="uz"),
            )
        assert resp.status_code == 200
        assert seen == {"card": "uz", "pot": "uz"}


class TestFormUpdatePotentialRerender:
    def test_calls_potential_rerender_after_save(self) -> None:
        writer = AsyncMock()
        app = _make_app(writer=writer)
        body = {
            "name": "Новое Имя",
            "age": 30,
            "phones": [{"phone": "+998901234567", "is_primary": True}],
        }
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock) as mock_pot_rerender,
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 200
        mock_pot_rerender.assert_awaited_once()
        args = mock_pot_rerender.call_args
        assert args[0][0] == 111222  # telegram_id
        assert args[0][1] == 42  # contact_id

    def test_no_potential_rerender_on_save_failure(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = ContactNotFoundError(contact_id=42)
        app = _make_app(writer=writer)
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with (
            TestClient(app, raise_server_exceptions=False) as client,
            patch(_RERENDER, new_callable=AsyncMock),
            patch(_POT_RERENDER, new_callable=AsyncMock) as mock_pot_rerender,
        ):
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 404
        mock_pot_rerender.assert_not_awaited()
