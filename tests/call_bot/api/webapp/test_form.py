"""Tests for webapp form endpoints (GET + PUT)."""

import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock
from urllib.parse import quote

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from call_bot.api.routes.webapp import router as webapp_router
from call_bot.api.routes.webapp.schemas import FormResponse, PhoneResponse
from call_bot.errors import (
    AccessDeniedError,
    ContactNotFoundError,
    PhoneValidationError,
)
from call_bot.services.protocols import FormReader, FormWriter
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
        return self._reader  # type: ignore[return-value]

    @provide
    def form_writer(self) -> FormWriter:
        return self._writer  # type: ignore[return-value]


def _make_app(
    reader: AsyncMock | None = None,
    writer: AsyncMock | None = None,
) -> FastAPI:
    settings = Settings(
        bot_token=BOT_TOKEN,
        supabase_url="http://x",
        supabase_key="k",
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
    phones=[PhoneResponse(
        id=1, phone="+998901234567", country_code="UZ",
        is_primary=True, has_telegram=False,
        telegram_username=None, has_whatsapp=False,
    )],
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
        with TestClient(app, raise_server_exceptions=False) as client:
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
        with TestClient(app, raise_server_exceptions=False) as client:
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
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 422

    def test_401_without_auth(self) -> None:
        app = _make_app()
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.put("/api/webapp/form/42", json=body)
        assert resp.status_code == 401

    def test_404_contact_not_found(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = ContactNotFoundError(contact_id=42)
        app = _make_app(writer=writer)
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 404

    def test_403_access_denied(self) -> None:
        writer = AsyncMock()
        writer.update_form.side_effect = AccessDeniedError(contact_id=42)
        app = _make_app(writer=writer)
        body = {"phones": [{"phone": "+998901234567", "is_primary": True}]}
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.put(
                "/api/webapp/form/42",
                json=body,
                headers=_auth_header(),
            )
        assert resp.status_code == 403
