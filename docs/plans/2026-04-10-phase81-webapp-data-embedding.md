# Phase 81: Webapp Data Embedding — Dynamic HTML Endpoint

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate 100–300ms API round-trip by embedding form data as JSON in the HTML response. Server renders `webapp/index.html` with `<script id="__DATA__">` containing contact data — JS uses it instantly instead of fetching via separate API call.

**Architecture:** New `GET /webapp` FastAPI endpoint reads `contact_id` from query params, loads form data via `PageDataReader` protocol (no auth — URL only accessible via bot inline button), serializes to JSON, injects into cached HTML template via string replacement of `<!--__DATA__-->` marker. Falls back to plain HTML on error. Mounted before `StaticFiles("/webapp")` so the dynamic endpoint catches `/webapp` while StaticFiles serves `/webapp/css/`, `/webapp/src/`, etc.

**Tech Stack:** FastAPI, Pydantic v2 (`model_dump_json`), Dishka DI (`DishkaRoute` + `FromDishka`), structlog, pytest + TestClient

---

### File Structure

| Action | Path | Purpose |
|--------|------|---------|
| Create | `call_bot/api/routes/webapp/page.py` | `GET /webapp` endpoint — reads HTML template at module level, embeds JSON per request |
| Create | `tests/call_bot/api/webapp/test_page.py` | Tests: valid/missing/invalid contact_id, fallback, mount order, JSON safety |
| Modify | `call_bot/services/protocols.py` | Add `PageDataReader` protocol |
| Modify | `call_bot/services/contact_form_service.py` | Add `get_page_data(contact_id)` method (no auth check) |
| Modify | `call_bot/providers/contact_form.py` | Add `PageDataReader` to `AnyOf` |
| Modify | `main.py` | Import page router, include before `StaticFiles` mount |
| Modify | `.claude/rules/main.md` | Document mount order |
| Modify | `.claude/rules/project-structure.md` | Add `page.py` entry |

---

### Task 1: PageDataReader protocol + service method

**Files:**
- Modify: `call_bot/services/protocols.py:150-157`
- Modify: `call_bot/services/contact_form_service.py:57-77`
- Test: `tests/call_bot/services/test_contact_form_service.py`

- [ ] **Step 1: Write the failing test for `get_page_data`**

In `tests/call_bot/services/test_contact_form_service.py`, add a test class. The test verifies `get_page_data` returns `FormData` without requiring `telegram_id`:

```python
class TestGetPageData:
    async def test_returns_form_data_without_auth(self) -> None:
        contact_reader = AsyncMock(spec=ContactByIdReader)
        phone_reader = AsyncMock(spec=ContactPhoneReader)
        contact_reader.get_by_id.return_value = Contact(
            id=42,
            name="Тест",
            city=City.TASHKENT,
            age=25,
            height=170,
            weight=60,
            children_count=1,
            cesarean_count=0,
            blood_type=BloodType.II_PLUS,
            status="new",
            assigned_to=999,
            last_call_status=None,
            last_call_cause=None,
        )
        phone_reader.get_by_contact_id.return_value = [
            ContactPhone(
                id=1,
                contact_id=42,
                phone="+998901234567",
                country_code="UZ",
                is_primary=True,
                has_telegram=False,
                telegram_username=None,
                has_whatsapp=False,
            ),
        ]
        service = ContactFormService(
            contact_reader=contact_reader,
            field_updater=AsyncMock(),
            phone_reader=phone_reader,
            phone_writer=AsyncMock(),
        )

        result = await service.get_page_data(42)

        assert result.name == "Тест"
        assert result.city == "Ташкент"
        assert len(result.phones) == 1
        # No AccessDeniedError — no auth check
        contact_reader.get_by_id.assert_awaited_once_with(42)

    async def test_raises_contact_not_found(self) -> None:
        contact_reader = AsyncMock(spec=ContactByIdReader)
        contact_reader.get_by_id.side_effect = ContactNotFoundError(contact_id=99)
        service = ContactFormService(
            contact_reader=contact_reader,
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=AsyncMock(),
        )

        with pytest.raises(ContactNotFoundError):
            await service.get_page_data(99)
```

Add necessary imports at the top of the test file (check what's already imported, add missing ones: `Contact`, `ContactPhone`, `City`, `BloodType`, `ContactByIdReader`, `ContactPhoneReader`, `ContactFormService`, `ContactNotFoundError`, `FormData`).

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/services/test_contact_form_service.py::TestGetPageData -v`
Expected: FAIL — `AttributeError: 'ContactFormService' object has no attribute 'get_page_data'`

- [ ] **Step 3: Add `PageDataReader` protocol to `call_bot/services/protocols.py`**

After the existing `FormReader` protocol (around line 157), add:

```python
@runtime_checkable
class PageDataReader(Protocol):
    """Webapp page — read form data for embedding (no auth check)."""

    async def get_page_data(self, contact_id: int) -> FormData: ...
```

- [ ] **Step 4: Add `get_page_data` method to `ContactFormService`**

In `call_bot/services/contact_form_service.py`, add after the existing `get_form` method (around line 77):

```python
    async def get_page_data(self, contact_id: int) -> FormData:
        """Load contact + phones for page embedding. No access check."""
        contact = await self._contact_reader.get_by_id(contact_id)
        phones = await self._phone_reader.get_by_contact_id(contact_id)

        return FormData(
            name=contact.name,
            city=contact.city.value if contact.city else None,
            age=contact.age,
            height=contact.height,
            weight=contact.weight,
            children_count=contact.children_count,
            cesarean_count=contact.cesarean_count,
            blood_type=contact.blood_type.value if contact.blood_type else None,
            phones=[_phone_to_data(p) for p in phones],
        )
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/call_bot/services/test_contact_form_service.py::TestGetPageData -v`
Expected: PASS (both tests)

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/protocols.py call_bot/services/contact_form_service.py tests/call_bot/services/test_contact_form_service.py
git commit -m "feat(phase81): add PageDataReader protocol + get_page_data method"
```

---

### Task 2: Update ContactFormProvider

**Files:**
- Modify: `call_bot/providers/contact_form.py`
- Test: `tests/call_bot/providers/` (existing provider tests)

- [ ] **Step 1: Add `PageDataReader` to the `AnyOf` return type**

In `call_bot/providers/contact_form.py`, update the import and `AnyOf`:

```python
from call_bot.services.protocols import FormReader, FormWriter, PageDataReader
```

Change the return type of `form_service`:

```python
    ) -> AnyOf[ContactFormService, FormReader, FormWriter, PageDataReader]:
```

- [ ] **Step 2: Verify existing tests still pass**

Run: `pytest tests/call_bot/providers/ -v`
Expected: PASS (adding to AnyOf doesn't break existing behavior)

- [ ] **Step 3: Commit**

```bash
git add call_bot/providers/contact_form.py
git commit -m "feat(phase81): expose PageDataReader from ContactFormProvider"
```

---

### Task 3: Create page endpoint

**Files:**
- Create: `call_bot/api/routes/webapp/page.py`

- [ ] **Step 1: Create the page endpoint module**

Create `call_bot/api/routes/webapp/page.py`:

```python
"""Dynamic webapp page — embeds form data as JSON in HTML."""

from __future__ import annotations

from pathlib import Path

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from call_bot.api.routes.webapp.schemas import FormResponse
from call_bot.errors import ContactNotFoundError
from call_bot.services.protocols import PageDataReader

logger = structlog.get_logger(__name__)

_HTML_TEMPLATE = Path("webapp/index.html").read_text()
_MARKER = "<!--__DATA__-->"

if _MARKER not in _HTML_TEMPLATE:
    msg = f"Marker {_MARKER!r} not found in webapp/index.html"
    raise RuntimeError(msg)

router = APIRouter(route_class=DishkaRoute)


@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp_page(
    page_reader: FromDishka[PageDataReader],
    contact_id: int | None = None,
) -> HTMLResponse:
    """Serve webapp HTML with embedded form data.

    Falls back to plain HTML (no embedded data) when contact_id is
    missing, invalid, or the contact is not found.
    """
    if not contact_id or contact_id < 1:
        logger.debug("webapp_page_no_contact_id")
        return HTMLResponse(content=_HTML_TEMPLATE)

    try:
        form_data = await page_reader.get_page_data(contact_id)
    except ContactNotFoundError:
        logger.warning("webapp_page_contact_not_found", contact_id=contact_id)
        return HTMLResponse(content=_HTML_TEMPLATE)
    except Exception:
        # Graceful degradation: DB/service down → serve plain HTML,
        # frontend falls back to API fetch. Log for TelegramErrorHandler alert.
        logger.exception("webapp_page_data_error", contact_id=contact_id)
        return HTMLResponse(content=_HTML_TEMPLATE)

    response = FormResponse.model_validate(form_data, from_attributes=True)
    json_str = response.model_dump_json()
    # Escape </ to prevent </script> injection in HTML context
    safe_json = json_str.replace("</", r"<\/")
    script_tag = f'<script id="__DATA__" type="application/json">{safe_json}</script>'
    html = _HTML_TEMPLATE.replace(_MARKER, script_tag)

    logger.info("webapp_page_served", contact_id=contact_id)
    return HTMLResponse(content=html)
```

- [ ] **Step 2: Verify module imports cleanly**

Run: `python -c "from call_bot.api.routes.webapp.page import router; print('OK')"`
Expected: `OK` (module loads, HTML template read, marker found)

- [ ] **Step 3: Commit**

```bash
git add call_bot/api/routes/webapp/page.py
git commit -m "feat(phase81): create GET /webapp dynamic page endpoint"
```

---

### Task 4: Update main.py mount order

**Files:**
- Modify: `main.py:22-24,176-178`

- [ ] **Step 1: Add import for page router**

In `main.py`, add the import after the existing webapp router import (around line 23):

```python
from call_bot.api.routes.webapp.page import router as webapp_page_router
```

- [ ] **Step 2: Include page router before StaticFiles mount**

In `create_app()`, add the page router between `webapp_router` and the `StaticFiles` mount. Change:

```python
    app.include_router(webapp_router)
    app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")
```

To:

```python
    app.include_router(webapp_router)
    app.include_router(webapp_page_router)
    app.mount("/webapp", StaticFiles(directory="webapp", html=True), name="webapp")
```

- [ ] **Step 3: Verify app starts without errors**

Run: `python -c "from main import create_app; app = create_app(); print('OK')"`
Expected: `OK` (no import errors, route registered)

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat(phase81): mount webapp page router before StaticFiles"
```

---

### Task 5: Tests for page endpoint

**Files:**
- Create: `tests/call_bot/api/webapp/test_page.py`

- [ ] **Step 1: Create test file with test infrastructure**

Create `tests/call_bot/api/webapp/test_page.py`:

```python
"""Tests for webapp page endpoint (GET /webapp)."""

from unittest.mock import AsyncMock

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient

from call_bot.api.routes.webapp.page import router as page_router
from call_bot.api.routes.webapp.schemas import FormResponse, PhoneResponse
from call_bot.errors import ContactNotFoundError
from call_bot.models.form_data import FormData, PhoneData
from call_bot.services.protocols import PageDataReader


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
        return self._reader  # type: ignore[return-value]


def _make_app(reader: AsyncMock | None = None) -> FastAPI:
    app = FastAPI()
    app.include_router(page_router)
    container = make_async_container(
        _MockPageProvider(reader=reader or AsyncMock()),
    )
    setup_dishka(container, app)
    return app
```

- [ ] **Step 2: Write tests for valid contact_id**

Append to `test_page.py`:

```python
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
        assert '"name":"Тест"' in html or '"name": "Тест"' in html
        reader.get_page_data.assert_awaited_once_with(42)

    def test_embedded_json_is_valid(self) -> None:
        """Embedded JSON is parseable and matches FormResponse schema."""
        import json
        import re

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
```

- [ ] **Step 3: Write tests for missing/invalid contact_id**

Append to `test_page.py`:

```python
    def test_returns_plain_html_without_contact_id(self) -> None:
        reader = AsyncMock(spec=PageDataReader)
        app = _make_app(reader=reader)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/webapp")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert '<script id="__DATA__"' not in resp.text
        assert "<!--__DATA__-->" not in resp.text  # marker consumed by template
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
```

- [ ] **Step 4: Write tests for error fallback**

Append to `test_page.py`:

```python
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
```

- [ ] **Step 5: Write test for `</script>` injection safety**

Append to `test_page.py`:

```python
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
        # Raw </script> must NOT appear inside the __DATA__ script tag
        html = resp.text
        # Find the embedded script content
        start = html.index('type="application/json">') + len('type="application/json">')
        end = html.index("</script>", start)
        embedded_json = html[start:end]
        assert "</script>" not in embedded_json
        assert r"<\/" in embedded_json  # escaped
```

- [ ] **Step 6: Write mount order integration test**

Append to `test_page.py`:

```python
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
```

- [ ] **Step 7: Run all page tests**

Run: `pytest tests/call_bot/api/webapp/test_page.py -v`
Expected: All PASS

- [ ] **Step 8: Run full call_bot test suite**

Run: `pytest tests/call_bot/ tests/libs/ -v`
Expected: All existing tests PASS + new tests PASS

- [ ] **Step 9: Commit**

```bash
git add tests/call_bot/api/webapp/test_page.py
git commit -m "test(phase81): page endpoint — embed, fallback, mount order, XSS safety"
```

---

### Task 6: Update rules files

**Files:**
- Modify: `.claude/rules/main.md`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Update main.md — document mount order**

In `.claude/rules/main.md`, in the "Webhook API routes" section, add a line for the new page endpoint:

```markdown
- `call_bot/api/routes/webapp/page.py` — GET /webapp dynamic page (embedded form data)
```

Also add a note in the boot order or create_app section about mount order:

```markdown
## Mount order (CRITICAL)
- `webapp_page_router` BEFORE `StaticFiles("/webapp")` — dynamic endpoint catches `GET /webapp`, StaticFiles serves `/webapp/css/`, `/webapp/src/`, etc.
```

- [ ] **Step 2: Update project-structure.md — add page.py**

In `.claude/rules/project-structure.md`, in the `call_bot/api/routes/webapp/` section, add:

```
        page.py                # GET /webapp — dynamic HTML with embedded form JSON (no auth)
```

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/main.md .claude/rules/project-structure.md
git commit -m "docs(phase81): update rules — mount order + page.py in project structure"
```

---

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| `PageDataReader` protocol (not reusing `FormReader`) | `FormReader.get_form()` requires `telegram_id` for access check. Page endpoint has no auth — needs a protocol without auth requirement (ISP: one protocol per use-case) |
| Module-level HTML read | Read once at import, reuse for every request. Consistent with how the codebase references `webapp/` (relative to CWD = project root). Validated with marker assertion at import time |
| `FormResponse.model_dump_json()` for serialization | Guarantees embedded JSON matches the exact schema the frontend expects from `GET /api/webapp/form/{id}`. Same Pydantic model, same output |
| `</` → `<\/` escaping | Standard pattern for embedding JSON in HTML `<script>` tags. Prevents `</script>` injection. Valid JSON (JSON spec allows `\/`) |
| Broad `except Exception` with `logger.exception()` | This endpoint serves the Mini App HTML page. Returning 500 = app doesn't load at all. Graceful degradation: serve plain HTML → frontend falls back to API fetch (100-300ms penalty, but app works). `logger.exception()` → TelegramErrorHandler fires alert. Found during error-handling skill review |
| No auth on page endpoint | Design decision from spec: `contact_id` in URL is only shared via bot inline button in private Telegram chat. API fallback (`GET /api/webapp/form/{id}`) retains full auth |
| `HTMLResponse` (not `Response`) | Explicit content type. FastAPI skips JSON serialization path |
| Guard clause for invalid contact_id | `if not contact_id or contact_id < 1` — catches None, 0, negative. FastAPI handles non-numeric (422). Clean, flat code |

## Rules to update
- `.claude/rules/main.md` — mount order documentation
- `.claude/rules/project-structure.md` — new `page.py` entry

## Specs to update
- None (no business logic change — this is a transport optimization)
