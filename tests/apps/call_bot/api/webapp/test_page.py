"""Tests for webapp page endpoint (GET /webapp)."""

import json
import re
from unittest.mock import AsyncMock

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient

from apps.call_bot.api.routes.webapp.page import router as page_router
from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.models.form_data import FormData, PhoneData
from apps.call_bot.services.protocols import PageDataReader

FORM_DATA = FormData(
    name="Тест",
    city="Ташкент",
    age=25,
    height=170,
    weight=60,
    children_count=1,
    cesarean_count=0,
    blood_type="II+",
    phones=[
        PhoneData(
            id=1,
            phone="+998901234567",
            country_code="UZ",
            is_primary=True,
            has_telegram=False,
            telegram_username=None,
            has_whatsapp=False,
        ),
    ],
)


class _MockPageProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, reader: AsyncMock) -> None:
        super().__init__()
        self._reader = reader

    @provide
    def page_reader(self) -> PageDataReader:
        return self._reader


def _make_app(reader: AsyncMock | None = None) -> FastAPI:
    app = FastAPI()
    app.include_router(page_router)
    container = make_async_container(
        _MockPageProvider(reader=reader or AsyncMock()),
    )
    setup_dishka(container, app)
    return app


class TestGetWebappPage:
    def test_embeds_json_with_valid_contact_id(self) -> None:
        reader = AsyncMock(spec=PageDataReader)
        reader.get_page_data.return_value = FORM_DATA
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=42")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "text/html; charset=utf-8"
        html = resp.text
        assert '<script id="__DATA__" type="application/json">' in html
        reader.get_page_data.assert_awaited_once_with(42)

    def test_embedded_json_is_valid(self) -> None:
        """Embedded JSON is parseable and matches FormResponse schema."""
        reader = AsyncMock(spec=PageDataReader)
        reader.get_page_data.return_value = FORM_DATA
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=42")
        html = resp.text
        match = re.search(
            r'<script id="__DATA__" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        assert match is not None
        data = json.loads(match.group(1))
        assert data["name"] == "Тест"
        assert data["city"] == "Ташкент"
        assert len(data["phones"]) == 1
        assert data["phones"][0]["phone"] == "+998901234567"

    def test_returns_plain_html_without_contact_id(self) -> None:
        reader = AsyncMock(spec=PageDataReader)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert '<script id="__DATA__"' not in resp.text
        reader.get_page_data.assert_not_awaited()

    def test_returns_plain_html_with_zero_contact_id(self) -> None:
        reader = AsyncMock(spec=PageDataReader)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=0")
        assert resp.status_code == 200
        assert '<script id="__DATA__"' not in resp.text
        reader.get_page_data.assert_not_awaited()

    def test_returns_plain_html_with_negative_contact_id(self) -> None:
        reader = AsyncMock(spec=PageDataReader)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=-1")
        assert resp.status_code == 200
        assert '<script id="__DATA__"' not in resp.text
        reader.get_page_data.assert_not_awaited()

    def test_422_with_non_numeric_contact_id(self) -> None:
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=abc")
        assert resp.status_code == 422

    def test_fallback_html_on_contact_not_found(self) -> None:
        reader = AsyncMock(spec=PageDataReader)
        reader.get_page_data.side_effect = ContactNotFoundError(contact_id=999)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=999")
        assert resp.status_code == 200
        assert '<script id="__DATA__"' not in resp.text

    def test_fallback_html_on_unexpected_error(self) -> None:
        """DB/service down → graceful degradation, not 500."""
        reader = AsyncMock(spec=PageDataReader)
        reader.get_page_data.side_effect = RuntimeError("connection lost")
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=42")
        assert resp.status_code == 200
        assert '<script id="__DATA__"' not in resp.text

    def test_script_tag_escaped_in_json(self) -> None:
        """If form data contains </script>, it must be escaped."""
        data_with_script = FormData(
            name="Test</script><script>alert(1)",
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            phones=[
                PhoneData(
                    id=1,
                    phone="+998901234567",
                    country_code="UZ",
                    is_primary=True,
                    has_telegram=False,
                    telegram_username=None,
                    has_whatsapp=False,
                ),
            ],
        )
        reader = AsyncMock(spec=PageDataReader)
        reader.get_page_data.return_value = data_with_script
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=42")
        assert resp.status_code == 200
        html = resp.text
        # Find the embedded script content
        start = html.index('type="application/json">') + len('type="application/json">')
        end = html.index("</script>", start)
        embedded_json = html[start:end]
        assert "</script>" not in embedded_json
        assert r"<\/" in embedded_json


class TestMountOrder:
    def test_static_files_still_served(self) -> None:
        """Static files at /webapp/css/ etc. still served after page router."""
        reader = AsyncMock(spec=PageDataReader)
        app = FastAPI()
        app.include_router(page_router)
        app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")
        container = make_async_container(_MockPageProvider(reader=reader))
        setup_dishka(container, app)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp/css/ios.css")
        assert resp.status_code == 200
        assert "text/css" in resp.headers["content-type"]

    def test_page_route_takes_precedence_over_static(self) -> None:
        """GET /webapp returns dynamic page, not static index.html."""
        reader = AsyncMock(spec=PageDataReader)
        reader.get_page_data.return_value = FORM_DATA
        app = FastAPI()
        app.include_router(page_router)
        app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")
        container = make_async_container(_MockPageProvider(reader=reader))
        setup_dishka(container, app)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp?contact_id=42")
        assert resp.status_code == 200
        assert '<script id="__DATA__"' in resp.text
