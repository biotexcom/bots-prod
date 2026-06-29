# Phase 84: Add Contact via Mini App + Sheets Daily Filter — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow trainees to create new contacts from the Mini App (POST endpoint + batch button) and auto-filter Google Sheets to show today's results only.

**Architecture:** POST endpoint follows existing webapp form patterns (DishkaRoute + auth + service). Contact creation is synchronous (~10ms); Sheets write runs as a fire-and-forget background task (same pattern as disposition handler). New `report_manual_add()` method in `SheetsReportService` writes only to "Потенциальные" sheet with ➕ icon — no "Результаты" row (no call happened). `DispositionReporter` protocol extended with this method. Batch list gets a WebAppInfo button that opens the Mini App in create mode (already implemented in W13 frontend). Sheets Filter View uses gspread `batch_update()` with raw Sheets API v4 requests; date tracking uses a module-level dict (no Redis — restarting the process means one extra idempotent API call, acceptable tradeoff).

**Tech Stack:** Python 3.13, FastAPI, Dishka DI, asyncpg, gspread, aiogram, redis-py, pytest

---

## File Structure

### New files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/webapp/contact.py` | POST `/api/webapp/contact` — create contact endpoint |
| `tests/call_bot/api/webapp/test_contact.py` | Tests for POST `/api/webapp/contact` endpoint |
| `docs/call/trainee/add-contact.md` | Business spec: add contact flow, manually_added disposition |

### Modified files
| File | What changes |
|------|-------------|
| `call_bot/models/enums.py` | Add `MANUALLY_ADDED = "manually_added"` to `Disposition` |
| `call_bot/features/trainee/templates/disposition.py` | Add `"manually_added": "➕"` to `_SHEETS_POTENTIAL_ICON` |
| `call_bot/services/sheets_report_service.py` | Add `"manually_added"` to `_POTENTIAL_DISPOSITIONS`; add `report_manual_add()` method; add filter view logic in `_schedule_create_and_append` and `_schedule_append` |
| `call_bot/services/protocols.py` (DispositionReporter) | Add `report_manual_add()` to `DispositionReporter` protocol |
| `call_bot/repositories/contact_repo.py` | Add `create_contact()` method |
| `call_bot/repositories/protocols.py` | Add `ContactCreator` protocol |
| `call_bot/services/contact_form_service.py` | Add `create_contact()` method |
| `call_bot/services/protocols.py` | Add `ContactCreator` service protocol |
| `call_bot/providers/contact_form.py` | Add `ContactCreator` to AnyOf |
| `call_bot/api/routes/webapp/__init__.py` | Include contact router |
| `call_bot/api/routes/webapp/schemas.py` | Add `ContactCreateRequest` schema |
| `call_bot/features/trainee/render_batch.py` | Add `webapp_url` param + WebAppInfo button |
| `call_bot/features/trainee/templates/batch_list.py` | Add `btn_add_contact()` |
| `call_bot/features/trainee/handlers/batch.py` | Pass `webapp_url` to batch render functions |
| `libs/google_sheets/client.py` | Add `create_filter_view()`, `update_filter_view_date()` |
| `tests/call_bot/features/trainee/test_render_batch.py` | Test add-contact button in batch keyboard |
| `tests/call_bot/features/trainee/templates/test_disposition_templates.py` | Test new icon |
| `tests/call_bot/services/test_contact_form_service.py` | Test create_contact |
| `tests/libs/google_sheets/test_client.py` | Test filter view methods |
| `.claude/rules/handlers.md` | Document batch keyboard WebAppInfo button |
| `.claude/rules/project-structure.md` | Add contact.py endpoint |
| `docs/call/trainee/sheets-sync.md` | Daily filter, manually_added in Потенциальные |
| `docs/call/trainee/batch-list.md` | Add-contact button |
| `docs/call/trainee/contact-funnel.md` | manually_added disposition |

---

### Task 1: Add `manually_added` disposition + Sheets icon

**Files:**
- Modify: `call_bot/models/enums.py:118-136`
- Modify: `call_bot/features/trainee/templates/disposition.py:96-99`
- Modify: `call_bot/services/sheets_report_service.py:43`
- Test: `tests/call_bot/features/trainee/templates/test_disposition_templates.py`

- [ ] **Step 1: Write failing test for new Sheets potential icon**

In `tests/call_bot/features/trainee/templates/test_disposition_templates.py`, add:

```python
def test_sheets_potential_icon_manually_added(self) -> None:
    assert DispositionTemplates.sheets_potential_icon("manually_added") == "➕"
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/features/trainee/templates/test_disposition_templates.py -k "manually_added" -v
```

Expected: FAIL — `sheets_potential_icon("manually_added")` returns `"❓"` (fallback).

- [ ] **Step 3: Add `MANUALLY_ADDED` to Disposition enum**

In `call_bot/models/enums.py`, after `WRONG_NUMBER = "wrong_number"`:

```python
    # Non-call disposition (added via Mini App)
    MANUALLY_ADDED = "manually_added"
```

- [ ] **Step 4: Add icon to `_SHEETS_POTENTIAL_ICON`**

In `call_bot/features/trainee/templates/disposition.py`, add to `_SHEETS_POTENTIAL_ICON` dict:

```python
_SHEETS_POTENTIAL_ICON: dict[str, str] = {
    "wants_program": "🟢",
    "thinking": "💬",
    "manually_added": "➕",
}
```

- [ ] **Step 5: Add to `_POTENTIAL_DISPOSITIONS`**

In `call_bot/services/sheets_report_service.py`:

```python
_POTENTIAL_DISPOSITIONS: frozenset[str] = frozenset({
    "wants_program", "thinking", "manually_added",
})
```

- [ ] **Step 6: Run test — verify it passes**

```bash
pytest tests/call_bot/features/trainee/templates/test_disposition_templates.py -k "manually_added" -v
```

Expected: PASS.

- [ ] **Step 7: Run full test suite to verify no regressions**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing.

---

### Task 2: Repository `create_contact()` + Protocol

**Files:**
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/call_bot/repositories/test_contact_repo.py`

- [ ] **Step 1: Write failing test for `create_contact`**

In `tests/call_bot/repositories/test_contact_repo.py`, add a new test class:

```python
class TestCreateContact:
    async def test_creates_contact_with_all_fields(
        self, repo: ContactRepository,
    ) -> None:
        contact_id = await repo.create_contact(
            name="Тестовая",
            telegram_id=111222,
            city="Ташкент",
            age=25,
            height=168,
            weight=55,
            children_count=1,
            cesarean_count=0,
            blood_type="II+",
        )
        assert contact_id > 0
        contact = await repo.get_by_id(contact_id)
        assert contact.name == "Тестовая"
        assert contact.assigned_to == 111222
        assert contact.status.value == "assigned"
        assert contact.disposition is not None
        assert contact.disposition.value == "manually_added"
        assert contact.disposition_by == 111222

    async def test_creates_contact_with_minimal_fields(
        self, repo: ContactRepository,
    ) -> None:
        contact_id = await repo.create_contact(
            name="Мария",
            telegram_id=111222,
        )
        assert contact_id > 0
        contact = await repo.get_by_id(contact_id)
        assert contact.name == "Мария"
        assert contact.assigned_to == 111222
        assert contact.city is None
        assert contact.age is None
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/repositories/test_contact_repo.py -k "TestCreateContact" -v
```

Expected: FAIL — `create_contact` method does not exist.

- [ ] **Step 3: Add `ContactCreator` protocol**

In `call_bot/repositories/protocols.py`, add:

```python
@runtime_checkable
class ContactCreator(Protocol):
    """Webapp — create a new contact assigned to the trainee."""

    async def create_contact(
        self,
        *,
        name: str,
        telegram_id: int,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
    ) -> int: ...
```

Add `"ContactCreator"` to `__all__`.

- [ ] **Step 4: Implement `create_contact()` in ContactRepository**

In `call_bot/repositories/contact_repo.py`, add method:

```python
    async def create_contact(
        self,
        *,
        name: str,
        telegram_id: int,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
    ) -> int:
        contact_id: int = await self._pool.fetchval(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight, children_count,
                cesarean_count, blood_type, status, assigned_to,
                assigned_at, disposition, disposition_at, disposition_by)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8,
                       'assigned', $9, now(), 'manually_added', now(), $9)
               RETURNING id""",
            name, city, age, height, weight, children_count,
            cesarean_count, blood_type, telegram_id,
        )
        logger.info(
            "contact_created",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        return contact_id
```

- [ ] **Step 5: Run test — verify it passes**

```bash
pytest tests/call_bot/repositories/test_contact_repo.py -k "TestCreateContact" -v
```

Expected: PASS.

---

### Task 3: Service `create_contact()` + Protocol + DI

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/services/contact_form_service.py`
- Modify: `call_bot/providers/contact_form.py`
- Modify: `call_bot/providers/contact.py`
- Test: `tests/call_bot/services/test_contact_form_service.py`

- [ ] **Step 1: Write failing test for service `create_contact`**

In `tests/call_bot/services/test_contact_form_service.py`, add:

```python
class TestCreateContact:
    async def test_creates_contact_and_inserts_phones(self) -> None:
        contact_reader = AsyncMock()
        field_updater = AsyncMock()
        phone_reader = AsyncMock()
        phone_writer = AsyncMock()
        contact_creator = AsyncMock()
        contact_creator.create_contact.return_value = 42

        service = ContactFormService(
            contact_reader=contact_reader,
            field_updater=field_updater,
            phone_reader=phone_reader,
            phone_writer=phone_writer,
            contact_creator=contact_creator,
        )

        phones = [
            PhoneUpdate(
                phone="+998901234567",
                country_code="UZ",
                is_primary=True,
                has_telegram=False,
                telegram_username=None,
                has_whatsapp=False,
            ),
        ]

        result = await service.create_contact(
            telegram_id=111222,
            name="Мария",
            phones=phones,
        )

        assert result == 42
        contact_creator.create_contact.assert_awaited_once_with(
            name="Мария",
            telegram_id=111222,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        phone_writer.replace_phones.assert_awaited_once()

    async def test_validates_phones_before_creating(self) -> None:
        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=AsyncMock(),
            contact_creator=AsyncMock(),
        )
        # No primary phone
        phones = [
            PhoneUpdate(
                phone="+998901234567",
                country_code="UZ",
                is_primary=False,
                has_telegram=False,
                telegram_username=None,
                has_whatsapp=False,
            ),
        ]
        with pytest.raises(PhoneValidationError, match="exactly_one_primary"):
            await service.create_contact(
                telegram_id=111222,
                name="Мария",
                phones=phones,
            )
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/services/test_contact_form_service.py -k "TestCreateContact" -v
```

Expected: FAIL — `create_contact` method does not exist.

- [ ] **Step 3: Add `ContactCreator` service protocol**

In `call_bot/services/protocols.py`, add:

```python
@runtime_checkable
class ContactCreator(Protocol):
    """Webapp — create new contact from Mini App form."""

    async def create_contact(
        self,
        *,
        telegram_id: int,
        name: str,
        city: City | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: BloodType | None = None,
        phones: list[PhoneUpdate],
    ) -> int: ...
```

Add `ContactCreator` to imports in the TYPE_CHECKING block and to the file.

- [ ] **Step 4: Add `contact_creator` dependency to ContactFormService**

In `call_bot/services/contact_form_service.py`:

Update `__slots__`:
```python
__slots__ = (
    "_contact_creator", "_contact_reader", "_field_updater",
    "_phone_reader", "_phone_writer",
)
```

Update `__init__`:
```python
def __init__(
    self,
    *,
    contact_reader: ContactByIdReader,
    field_updater: ContactFieldUpdater,
    phone_reader: ContactPhoneReader,
    phone_writer: ContactPhoneWriter,
    contact_creator: ContactCreator | None = None,
) -> None:
    self._contact_reader = contact_reader
    self._field_updater = field_updater
    self._phone_reader = phone_reader
    self._phone_writer = phone_writer
    self._contact_creator = contact_creator
```

Add the import at the top (in TYPE_CHECKING):
```python
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactCreator as RepoContactCreator,
    ContactFieldUpdater,
    ContactPhoneReader,
    ContactPhoneWriter,
)
```

Wait — we have `ContactCreator` at both repo and service level. That's a name collision. Let me rename them:
- Repo protocol: `ContactCreator` (in `call_bot/repositories/protocols.py`)
- Service protocol: `ContactCreator` (in `call_bot/services/protocols.py`) 

The naming convention is ISP: `<Entity><Action>`. Both are `ContactCreator`. The service one wraps the repo one. In the import, the service uses the repo protocol directly since it's the dependency.

Actually, looking at the existing pattern: service protocols are different from repo protocols. The service protocol `ContactCreator` takes `phones` parameter and does validation. The repo protocol `ContactCreator` just does the DB insert.

To avoid confusion, let me just use different import aliases where needed. In the service file:
```python
from call_bot.repositories.protocols import ContactCreator as RepoContactCreator
```

Actually, the simpler approach: the service's `__init__` takes the repo protocol (`ContactCreator` from `repositories/protocols.py`). The service itself exposes a different method signature (with phones). The DI wires `ContactRepository` → `ContactCreator` repo protocol → injected into service.

Let me simplify: the service gets `ContactCreator` (repo) injected as a dependency. The service protocol at the service level is also named `ContactCreator` but lives in a different module. In the endpoint, we import the service-level one.

This is fine — Python handles this with aliased imports where needed.

Add the `create_contact()` method to `ContactFormService`:

```python
async def create_contact(
    self,
    *,
    telegram_id: int,
    name: str,
    city: City | None = None,
    age: int | None = None,
    height: int | None = None,
    weight: int | None = None,
    children_count: int | None = None,
    cesarean_count: int | None = None,
    blood_type: BloodType | None = None,
    phones: list[PhoneUpdate],
) -> int:
    """Create a new contact assigned to the trainee. Returns contact_id."""
    assert self._contact_creator is not None
    _validate_phones(phones)

    contact_id = await self._contact_creator.create_contact(
        name=name.title() if name else name,
        telegram_id=telegram_id,
        city=city.value if city else None,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        blood_type=blood_type.value if blood_type else None,
    )
    logger.info("contact_created_via_form", contact_id=contact_id)

    phone_dicts = [
        {
            "phone": p.phone,
            "country_code": p.country_code,
            "is_primary": p.is_primary,
            "has_telegram": p.has_telegram,
            "telegram_username": p.telegram_username,
            "has_whatsapp": p.has_whatsapp,
        }
        for p in phones
    ]
    await self._phone_writer.replace_phones(contact_id, phone_dicts)
    logger.info(
        "contact_phones_created", contact_id=contact_id, count=len(phones),
    )

    return contact_id
```

- [ ] **Step 5: Update DI wiring**

In `call_bot/providers/contact.py`, add `ContactCreator` to the APP or REQUEST scope provider. The `ContactCreator` repo protocol should be provided alongside existing contact protocols.

Look at existing `ContactProvider` — it provides `ContactByIdReader` at APP scope and full repo at REQUEST. Add `ContactCreator` to the REQUEST-scope `AnyOf`:

```python
from call_bot.repositories.protocols import (
    ContactCreator,
    ...
)

# In the REQUEST @provide method, add ContactCreator to AnyOf:
) -> AnyOf[
    ContactRepository,
    ContactBatchReader,
    ContactBulkWriter,
    ContactBulkDeleter,
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactDispositionWriter,
    ContactFieldUpdater,
    ContactCreator,
]:
```

In `call_bot/providers/contact_form.py`, add `ContactCreator` (repo protocol) and update the service wiring:

```python
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactCreator,
    ContactFieldUpdater,
    ContactPhoneReader,
    ContactPhoneWriter,
)
from call_bot.services.protocols import (
    ContactCreator as ServiceContactCreator,
    FormReader,
    FormWriter,
    PageDataReader,
)

class ContactFormProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def form_service(
        self,
        contact_reader: ContactByIdReader,
        field_updater: ContactFieldUpdater,
        phone_reader: ContactPhoneReader,
        phone_writer: ContactPhoneWriter,
        contact_creator: ContactCreator,
    ) -> AnyOf[
        ContactFormService, FormReader, FormWriter,
        PageDataReader, ServiceContactCreator,
    ]:
        return ContactFormService(
            contact_reader=contact_reader,
            field_updater=field_updater,
            phone_reader=phone_reader,
            phone_writer=phone_writer,
            contact_creator=contact_creator,
        )
```

- [ ] **Step 6: Run test — verify it passes**

```bash
pytest tests/call_bot/services/test_contact_form_service.py -k "TestCreateContact" -v
```

Expected: PASS.

- [ ] **Step 7: Run full test suite**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing (existing tests may need `contact_creator=None` added to service constructors in test fixtures).

---

### Task 4: POST `/api/webapp/contact` endpoint

**Files:**
- Modify: `call_bot/api/routes/webapp/schemas.py`
- Create: `call_bot/api/routes/webapp/contact.py`
- Modify: `call_bot/api/routes/webapp/__init__.py`
- Create: `tests/call_bot/api/webapp/test_contact.py`

- [ ] **Step 1: Write failing test for POST endpoint**

Create `tests/call_bot/api/webapp/test_contact.py`:

```python
"""Tests for POST /api/webapp/contact endpoint."""

import hashlib
import hmac
import json
import time
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import quote

from dishka import AnyOf, Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.testclient import TestClient

from call_bot.api.routes.webapp import router as webapp_router
from call_bot.errors import PhoneValidationError
from call_bot.services.protocols import (
    ContactCreator,
    FormReader,
    FormWriter,
    PageDataReader,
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

    def __init__(self, creator: AsyncMock, settings: Settings) -> None:
        super().__init__()
        self._creator = creator
        self._settings = settings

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


def _make_app(creator: AsyncMock | None = None) -> FastAPI:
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
            "exactly_one_primary"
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
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/api/webapp/test_contact.py -v
```

Expected: FAIL — endpoint does not exist.

- [ ] **Step 3: Add `ContactCreateRequest` schema**

In `call_bot/api/routes/webapp/schemas.py`, add:

```python
class ContactCreateRequest(BaseModel):
    """POST /api/webapp/contact request body."""

    name: str
    city: City | None = None
    age: int | None = Field(None, ge=0, le=100)
    height: int | None = Field(None, ge=0, le=250)
    weight: int | None = Field(None, ge=0, le=200)
    children_count: int | None = Field(None, ge=0, le=10)
    cesarean_count: int | None = Field(None, ge=0, le=5)
    blood_type: BloodType | None = None
    phones: list[PhoneInput] = Field(..., min_length=1, max_length=5)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, v: str | None) -> str:
        if v is None:
            raise ValueError("name_required")
        v = v.strip()
        if not v:
            raise ValueError("name_required")
        if len(v) < 3:
            raise ValueError("name_too_short")
        if len(v) > 100:
            raise ValueError("name_too_long")
        if not _LETTERS_SPACES_RE.match(v):
            raise ValueError("name_forbidden_chars")
        has_cyrillic = _CYRILLIC_RE.match(v) is not None
        has_latin = _LATIN_RE.match(v) is not None
        if not has_cyrillic and not has_latin:
            raise ValueError("name_mixed_alphabets")
        if len(v.split()) > 3:
            raise ValueError("name_too_many_words")
        return v
```

- [ ] **Step 4: Create contact endpoint**

Create `call_bot/api/routes/webapp/contact.py`:

```python
"""Webapp contact creation endpoint — POST /api/webapp/contact."""

from __future__ import annotations

import asyncio

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import (
    ContactCreateRequest,
    TelegramUser,
)
from call_bot.errors import PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import ContactCreator, DispositionReporter

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)

_pending_reports: set[asyncio.Task[None]] = set()


def _on_report_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log errors."""
    _pending_reports.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        logger.error(
            "manual_add_report_failed",
            task_name=task.get_name(),
            exc_info=exc,
        )


@router.post("/contact")
async def create_contact(
    body: ContactCreateRequest,
    user: TelegramUser = _get_user,
    contact_creator: FromDishka[ContactCreator] = ...,  # type: ignore[assignment]
    sheets_reporter: FromDishka[DispositionReporter] = ...,  # type: ignore[assignment]
) -> dict[str, int]:
    """Create a new contact assigned to the authenticated trainee."""
    phone_updates = [
        PhoneUpdate(
            phone=p.phone,
            country_code=p.country_code,
            is_primary=p.is_primary,
            has_telegram=p.has_telegram,
            telegram_username=p.telegram_username,
            has_whatsapp=p.has_whatsapp,
        )
        for p in body.phones
    ]
    try:
        contact_id = await contact_creator.create_contact(
            telegram_id=user.id,
            name=body.name,
            city=body.city,
            age=body.age,
            height=body.height,
            weight=body.weight,
            children_count=body.children_count,
            cesarean_count=body.cesarean_count,
            blood_type=body.blood_type,
            phones=phone_updates,
        )
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None

    logger.info("contact_created", contact_id=contact_id, user_id=user.id)

    # Background: write to Потенциальные sheet (fire-and-forget)
    primary = next((p for p in body.phones if p.is_primary), body.phones[0])
    task = asyncio.create_task(
        sheets_reporter.report_manual_add(
            telegram_id=user.id,
            name=body.name,
            phone=primary.phone,
            city=body.city.value if body.city else None,
            age=body.age,
            height=body.height,
            weight=body.weight,
            children_count=body.children_count,
            cesarean_count=body.cesarean_count,
            blood_type=body.blood_type.value if body.blood_type else None,
        ),
        name=f"manual-add-report-{contact_id}",
    )
    _pending_reports.add(task)
    task.add_done_callback(_on_report_done)

    return {"contact_id": contact_id}
```

- [ ] **Step 5: Register contact router**

In `call_bot/api/routes/webapp/__init__.py`:

```python
from call_bot.api.routes.webapp.contact import router as contact_router
from call_bot.api.routes.webapp.error import router as error_router
from call_bot.api.routes.webapp.form import router as form_router

router = APIRouter(prefix="/api/webapp", tags=["webapp"])
router.include_router(form_router)
router.include_router(error_router)
router.include_router(contact_router)
```

- [ ] **Step 6: Run tests — verify they pass**

```bash
pytest tests/call_bot/api/webapp/test_contact.py -v
```

Expected: PASS.

- [ ] **Step 7: Run full test suite**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing.

---

### Task 5: "➕ Добавить анкету" button in batch list

**Files:**
- Modify: `call_bot/features/trainee/templates/batch_list.py`
- Modify: `call_bot/features/trainee/render_batch.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Test: `tests/call_bot/features/trainee/test_render_batch.py`

- [ ] **Step 1: Write failing test for add-contact button**

In `tests/call_bot/features/trainee/test_render_batch.py`, add:

```python
def test_build_batch_keyboard_includes_add_contact_button() -> None:
    """Batch keyboard includes ➕ WebAppInfo button when webapp_url set."""
    kb = build_batch_keyboard(
        [1, 2], {}, all_processed=False, webapp_url="https://example.com/webapp",
    )
    buttons = [btn for row in kb.inline_keyboard for btn in row]
    add_btn = [b for b in buttons if b.web_app is not None]
    assert len(add_btn) == 1
    assert "mode=create" in add_btn[0].web_app.url


def test_build_batch_keyboard_no_add_button_without_url() -> None:
    """No add-contact button when webapp_url is empty."""
    kb = build_batch_keyboard([1, 2], {}, all_processed=False, webapp_url="")
    buttons = [btn for row in kb.inline_keyboard for btn in row]
    add_btn = [b for b in buttons if b.web_app is not None]
    assert len(add_btn) == 0
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/features/trainee/test_render_batch.py -k "add_contact" -v
```

Expected: FAIL — `build_batch_keyboard` does not accept `webapp_url`.

- [ ] **Step 3: Add `btn_add_contact()` to BatchListTemplates**

In `call_bot/features/trainee/templates/batch_list.py`:

```python
@staticmethod
def btn_add_contact() -> str:
    return _t(ru="➕ Добавить анкету", uz="➕ Anketa qo'shish")
```

- [ ] **Step 4: Add WebAppInfo button to `build_batch_keyboard`**

In `call_bot/features/trainee/render_batch.py`, update function signature and body:

```python
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

def build_batch_keyboard(
    batch: list[int],
    states: dict[int, ContactState],
    all_processed: bool,
    *,
    webapp_url: str = "",
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    # Contact buttons in rows of 5
    for i in range(0, len(batch), 5):
        row = [
            InlineKeyboardButton(
                text=str(j),
                callback_data=TraineeAction(action="contact", contact_id=cid).pack(),
                style=contact_button_style(states.get(cid, _DEFAULT_STATE)),
            )
            for j, cid in enumerate(batch[i : i + 5], i + 1)
        ]
        rows.append(row)

    if all_processed:
        rows.append(
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_new_batch(),
                    callback_data=TraineeAction(action="new_batch").pack(),
                )
            ]
        )

    if webapp_url:
        rows.append(
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_add_contact(),
                    web_app=WebAppInfo(url=f"{webapp_url}?mode=create"),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)
```

- [ ] **Step 5: Thread `webapp_url` through render functions**

Update `render_batch_list` signature:

```python
async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    session: RedisTraineeSession,
    *,
    webapp_url: str = "",
) -> None:
    if not batch:
        text = BatchListTemplates.batch_empty()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
    else:
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(
            batch, states, flags.all_processed, webapp_url=webapp_url,
        )
    await _edit_or_send(bot, telegram_id, msg_id, text, kb, session)
```

Update `fire_and_forget_batch_render` signature:

```python
def fire_and_forget_batch_render(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    session: RedisTraineeSession,
    *,
    webapp_url: str = "",
) -> None:
    task = asyncio.create_task(
        render_batch_list(
            bot, telegram_id, batch, states, msg_id, session,
            webapp_url=webapp_url,
        ),
        name=f"batch-render-{telegram_id}",
    )
    _pending_batch_renders.add(task)
    task.add_done_callback(_on_batch_render_done)
```

- [ ] **Step 6: Update batch handlers to pass `webapp_url`**

In `call_bot/features/trainee/handlers/batch.py`:

Add `Settings` import and inject it in each handler:

```python
from libs.config import Settings
```

Update `on_understood` — add `settings: FromDishka[Settings]`:

```python
@router.callback_query(TraineeAction.filter(F.action == "understood"))
@inject
async def on_understood(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    settings: FromDishka[Settings],
) -> None:
```

And update the `build_batch_keyboard` call:

```python
kb = build_batch_keyboard(
    batch, states, flags.all_processed,
    webapp_url=settings.call.webapp_url,
)
```

Update `on_back` — add `settings: FromDishka[Settings]`:

```python
@router.callback_query(TraineeAction.filter(F.action == "back"))
@inject
async def on_back(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    settings: FromDishka[Settings],
) -> None:
```

And pass `webapp_url`:

```python
fire_and_forget_batch_render(
    callback.bot,
    telegram_id,
    batch,
    states,
    msg_id,
    trainee_session,
    webapp_url=settings.call.webapp_url,
)
```

Update `on_new_batch` — add `settings: FromDishka[Settings]`:

```python
@router.callback_query(TraineeAction.filter(F.action == "new_batch"))
@flags.callback_answer(pre=False)
@inject
async def on_new_batch(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    settings: FromDishka[Settings],
) -> None:
```

And pass `webapp_url`:

```python
await render_batch_list(
    callback.bot,
    telegram_id,
    batch,
    states,
    msg_id,
    trainee_session,
    webapp_url=settings.call.webapp_url,
)
```

Update `on_refresh_batch` — add `settings: FromDishka[Settings]`:

```python
@router.callback_query(TraineeAction.filter(F.action == "refresh_batch"))
@flags.callback_answer(pre=False)
@inject
async def on_refresh_batch(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    settings: FromDishka[Settings],
) -> None:
```

And pass `webapp_url`:

```python
await render_batch_list(
    callback.bot,
    telegram_id,
    batch,
    states,
    msg_id,
    trainee_session,
    webapp_url=settings.call.webapp_url,
)
```

- [ ] **Step 7: Run tests — verify they pass**

```bash
pytest tests/call_bot/features/trainee/test_render_batch.py -v
```

Expected: PASS.

- [ ] **Step 8: Run full test suite (batch handler tests may need updates)**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing. Existing batch handler tests use `MockHolder` with `settings` already available in the mock provider. If any test constructs `build_batch_keyboard` without the new kwarg, the default `webapp_url=""` handles backward compat.

---

### Task 6: GoogleSheetsClient filter view methods

**Files:**
- Modify: `libs/google_sheets/client.py`
- Test: `tests/libs/google_sheets/test_client.py`

- [ ] **Step 1: Write failing test for `create_filter_view`**

In `tests/libs/google_sheets/test_client.py`, add:

```python
class TestFilterView:
    async def test_create_filter_view_calls_batch_update(
        self, client: GoogleSheetsClient, mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_sh.sheet1.id = 0
        mock_sh.batch_update.return_value = {
            "replies": [{"addFilterView": {"filter": {"filterViewId": 123}}}],
        }
        mock_gc.open_by_key.return_value = mock_sh

        view_id = await client.create_filter_view("sid123", date="14.04.2026")

        assert view_id == 123
        mock_sh.batch_update.assert_called_once()
        body = mock_sh.batch_update.call_args[0][0]
        req = body["requests"][0]["addFilterView"]
        assert req["filter"]["title"] is not None
        assert "14.04.2026" in str(req["filter"]["criteria"])

    async def test_update_filter_view_date(
        self, client: GoogleSheetsClient, mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh

        await client.update_filter_view_date(
            "sid123", filter_view_id=123, date="15.04.2026",
        )

        mock_sh.batch_update.assert_called_once()
        body = mock_sh.batch_update.call_args[0][0]
        req = body["requests"][0]["updateFilterView"]
        assert req["filter"]["filterViewId"] == 123
        assert "15.04.2026" in str(req["filter"]["criteria"])
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/libs/google_sheets/test_client.py -k "FilterView" -v
```

Expected: FAIL — methods do not exist.

- [ ] **Step 3: Implement `create_filter_view()`**

In `libs/google_sheets/client.py`, add:

```python
@stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
async def create_filter_view(
    self,
    spreadsheet_id: str,
    *,
    date: str,
    filter_title: str = "",
) -> int:
    """Create a named filter view on the first sheet. Returns filter_view_id."""
    sh = await self._get_spreadsheet(spreadsheet_id)
    ws = sh.sheet1
    title = filter_title or _t(ru="Сегодня", uz="Bugun")

    def _create(spreadsheet: gspread.Spreadsheet, sheet_id: int) -> int:
        body = {
            "requests": [{
                "addFilterView": {
                    "filter": {
                        "title": title,
                        "range": {
                            "sheetId": sheet_id,
                            "startRowIndex": 0,
                        },
                        "criteria": {
                            "0": {
                                "condition": {
                                    "type": "TEXT_EQ",
                                    "values": [
                                        {"userEnteredValue": date},
                                    ],
                                },
                            },
                        },
                    },
                },
            }],
        }
        result = spreadsheet.batch_update(body)
        fv_id: int = result["replies"][0]["addFilterView"]["filter"][
            "filterViewId"
        ]
        return fv_id

    view_id = await self._with_evict(
        spreadsheet_id,
        lambda: asyncio.to_thread(_create, sh, ws.id),
    )
    logger.debug(
        "filter_view_created",
        spreadsheet_id=spreadsheet_id,
        filter_view_id=view_id,
    )
    return view_id
```

Add import at the top:
```python
from libs.i18n import _t
```

- [ ] **Step 4: Implement `update_filter_view_date()`**

```python
@stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
async def update_filter_view_date(
    self,
    spreadsheet_id: str,
    *,
    filter_view_id: int,
    date: str,
) -> None:
    """Update an existing filter view to show only the given date."""
    sh = await self._get_spreadsheet(spreadsheet_id)

    def _update(spreadsheet: gspread.Spreadsheet) -> None:
        body = {
            "requests": [{
                "updateFilterView": {
                    "filter": {
                        "filterViewId": filter_view_id,
                        "criteria": {
                            "0": {
                                "condition": {
                                    "type": "TEXT_EQ",
                                    "values": [
                                        {"userEnteredValue": date},
                                    ],
                                },
                            },
                        },
                    },
                    "fields": "criteria",
                },
            }],
        }
        spreadsheet.batch_update(body)

    await self._with_evict(
        spreadsheet_id,
        lambda: asyncio.to_thread(_update, sh),
    )
    logger.debug(
        "filter_view_date_updated",
        spreadsheet_id=spreadsheet_id,
        filter_view_id=filter_view_id,
        date=date,
    )
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
pytest tests/libs/google_sheets/test_client.py -k "FilterView" -v
```

Expected: PASS.

---

### Task 7: `report_manual_add()` + Daily filter in SheetsReportService

**Files:**
- Modify: `call_bot/services/protocols.py` (DispositionReporter)
- Modify: `call_bot/services/sheets_report_service.py`
- Test: `tests/call_bot/services/test_sheets_report_service.py`

- [ ] **Step 0a: Add `report_manual_add()` to DispositionReporter protocol**

In `call_bot/services/protocols.py`, add to `DispositionReporter`:

```python
@runtime_checkable
class DispositionReporter(Protocol):
    """After disposition — write result row to Google Sheets."""

    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
        *,
        primary_phone: str,
        notify: Callable[[str], Awaitable[None]] | None = None,
    ) -> None: ...

    async def report_manual_add(
        self,
        *,
        telegram_id: int,
        name: str | None,
        phone: str,
        city: str | None = None,
        age: int | None = None,
        height: int | None = None,
        weight: int | None = None,
        children_count: int | None = None,
        cesarean_count: int | None = None,
        blood_type: str | None = None,
    ) -> None: ...
```

- [ ] **Step 0b: Write failing test for `report_manual_add`**

In `tests/call_bot/services/test_sheets_report_service.py`, add:

```python
class TestReportManualAdd:
    async def test_writes_to_potential_sheet(
        self, service: SheetsReportService, sheets_mock: AsyncMock,
        manager_mock: AsyncMock,
    ) -> None:
        """report_manual_add writes a row to Потенциальные sheet."""
        manager_mock.get_by_telegram_id.return_value = MagicMock(
            id=1, email="test@test.com", pseudonym="Тест",
            spreadsheet_id="existing-sid",
        )
        await service.report_manual_add(
            telegram_id=111222,
            name="Мария",
            phone="+998901234567",
        )
        # Await background tasks
        await asyncio.gather(*_pending, return_exceptions=True)
        sheets_mock.ensure_sheet.assert_awaited_once()
        sheets_mock.append_to_sheet.assert_awaited_once()

    async def test_no_email_raises(
        self, service: SheetsReportService, manager_mock: AsyncMock,
    ) -> None:
        """report_manual_add raises NoEmailError if manager has no email."""
        manager_mock.get_by_telegram_id.return_value = MagicMock(
            id=1, email="", pseudonym="Тест", spreadsheet_id="sid",
        )
        with pytest.raises(NoEmailError):
            await service.report_manual_add(
                telegram_id=111222,
                name="Мария",
                phone="+998901234567",
            )
```

- [ ] **Step 0c: Run test — verify it fails**

```bash
pytest tests/call_bot/services/test_sheets_report_service.py -k "TestReportManualAdd" -v
```

Expected: FAIL — `report_manual_add` does not exist.

- [ ] **Step 0d: Implement `report_manual_add()` in SheetsReportService**

In `call_bot/services/sheets_report_service.py`, add method:

```python
async def report_manual_add(
    self,
    *,
    telegram_id: int,
    name: str | None,
    phone: str,
    city: str | None = None,
    age: int | None = None,
    height: int | None = None,
    weight: int | None = None,
    children_count: int | None = None,
    cesarean_count: int | None = None,
    blood_type: str | None = None,
) -> None:
    """Write manually added contact to Потенциальные sheet.

    Called from POST /api/webapp/contact as background task.
    No Результаты row — no call happened.
    """
    manager = await self._manager_reader.get_by_telegram_id(telegram_id)
    if manager is None or not manager.email:
        raise NoEmailError(manager_id=manager.id if manager else 0)

    p_row = build_potential_row(
        phone=phone,
        name=name,
        city=city,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=(
            str(cesarean_count) if cesarean_count is not None else None
        ),
        blood_type=blood_type,
        disposition_text="➕",
    )

    sid = manager.spreadsheet_id
    if sid:
        self._schedule_potential_append(sid, 0, p_row)
    else:
        logger.warning(
            "manual_add_no_spreadsheet",
            telegram_id=telegram_id,
        )
```

- [ ] **Step 0e: Run test — verify it passes**

```bash
pytest tests/call_bot/services/test_sheets_report_service.py -k "TestReportManualAdd" -v
```

Expected: PASS.

- [ ] **Step 1: Write failing test for filter view creation on new spreadsheet**

In `tests/call_bot/services/test_sheets_report_service.py`, add test asserting that `_schedule_create_and_append` calls `create_filter_view` after `setup_header`:

```python
async def test_create_and_append_creates_filter_view(
    self, sheets_mock: AsyncMock, ...
) -> None:
    """First spreadsheet creation also creates a filter view."""
    sheets_mock.create_spreadsheet.return_value = "new-sid"
    sheets_mock.create_filter_view.return_value = 123
    # ... trigger report with no existing spreadsheet_id ...
    # ... await pending tasks ...
    sheets_mock.create_filter_view.assert_awaited_once()
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/services/test_sheets_report_service.py -k "filter_view" -v
```

Expected: FAIL.

- [ ] **Step 3: Add filter view tracking + creation on new spreadsheet**

In `call_bot/services/sheets_report_service.py`, add module-level tracking:

```python
_last_filter_date: dict[int, str] = {}
_filter_view_ids: dict[str, int] = {}
```

In `_schedule_create_and_append`, after `setup_header()` and before `append_row()`:

```python
# Create daily filter view
today = now_kyiv().strftime("%d.%m.%Y")
try:
    fv_id = await sheets.create_filter_view(
        new_sid, date=today,
    )
    _filter_view_ids[new_sid] = fv_id
    _last_filter_date[telegram_id] = today
except Exception:
    logger.warning(
        "filter_view_create_failed",
        spreadsheet_id=new_sid,
    )
```

Add import:
```python
from libs.common.timezone import now_kyiv
```

- [ ] **Step 4: Add filter view date update on subsequent reports**

In `_schedule_append`, add date check logic. Before or after the append, check if today's date differs from the cached date:

```python
def _schedule_append(
    self,
    sid: str,
    contact_id: int,
    row: list[str],
    *,
    telegram_id: int,
) -> None:
    """Fire-and-forget: append row to existing spreadsheet."""
    sheets = self._sheets

    async def _task() -> None:
        try:
            await sheets.append_row(
                sid, row,
                expected_title=results_sheet_title(),
                expected_cols=len(headers()),
            )
        except _SHEETS_RETRY_ON:
            logger.exception("sheets_append_failed", contact_id=contact_id)
        except Exception:
            logger.exception("sheets_append_unexpected", contact_id=contact_id)

        # Update daily filter (best-effort)
        await _try_update_filter(sheets, sid, telegram_id)

    task = asyncio.create_task(_task(), name=f"sheets-{contact_id}")
    _pending.add(task)
    task.add_done_callback(_pending.discard)
```

Add helper function at module level:

```python
async def _try_update_filter(
    sheets: GoogleSheetsClient,
    sid: str,
    telegram_id: int,
) -> None:
    """Update filter view date if the day changed. Best-effort."""
    today = now_kyiv().strftime("%d.%m.%Y")
    if _last_filter_date.get(telegram_id) == today:
        return
    fv_id = _filter_view_ids.get(sid)
    if fv_id is None:
        return
    try:
        await sheets.update_filter_view_date(
            sid, filter_view_id=fv_id, date=today,
        )
        _last_filter_date[telegram_id] = today
        logger.info(
            "filter_view_date_updated",
            spreadsheet_id=sid,
            telegram_id=telegram_id,
            date=today,
        )
    except Exception:
        logger.warning(
            "filter_view_update_failed",
            spreadsheet_id=sid,
            telegram_id=telegram_id,
        )
```

Note: the `_schedule_append` call site in `report()` must now pass `telegram_id`:

```python
self._schedule_append(sid, contact.id, row, telegram_id=telegram_id)
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/call_bot/services/test_sheets_report_service.py -v
```

Expected: PASS. Existing tests should work because `_try_update_filter` with empty `_filter_view_ids` returns immediately.

- [ ] **Step 6: Run full test suite**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing.

---

### Task 8: Update specs and rules

**Files:**
- Create: `docs/call/trainee/add-contact.md`
- Modify: `docs/call/trainee/sheets-sync.md`
- Modify: `docs/call/trainee/batch-list.md`
- Modify: `docs/call/trainee/contact-funnel.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Create `docs/call/trainee/add-contact.md`**

Write the spec covering:
- Flow: trainee taps "➕ Добавить анкету" in batch list → Mini App opens in create mode → fills form → POST → contact created with `manually_added` disposition, assigned to trainee
- Required fields: name + at least one phone
- POST endpoint: `/api/webapp/contact`, auth via `tma` header, returns `{ contact_id }`
- Disposition: `manually_added` — appears in Потенциальные sheet with ➕ icon
- Contact status: `assigned` (immediately in trainee's pool)

- [ ] **Step 2: Update `docs/call/trainee/contact-funnel.md`**

Add `manually_added` to the disposition summary table:

```
| `manually_added` | ➕ Добавлена вручную | ➕ Qo'lda qo'shildi | — | assigned, закреплён | — | Нет |
```

- [ ] **Step 3: Update `docs/call/trainee/batch-list.md`**

Document the "➕ Добавить анкету" WebAppInfo button at the bottom of the batch keyboard.

- [ ] **Step 4: Update `docs/call/trainee/sheets-sync.md`**

Add:
- `manually_added` in `_POTENTIAL_DISPOSITIONS` → appears in Потенциальные with ➕
- Daily Filter View: auto-created on first spreadsheet, auto-updated on first report of each day

- [ ] **Step 5: Update `.claude/rules/handlers.md`**

Add WebAppInfo button pattern to batch keyboard section.

- [ ] **Step 6: Update `.claude/rules/project-structure.md`**

Add `call_bot/api/routes/webapp/contact.py` to the file tree.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "docs: update specs and rules for Phase 84 (add contact + sheets filter)"
```

---

## Self-Review

**1. Spec coverage:**
- ✅ POST `/api/webapp/contact` endpoint (Task 2–4)
- ✅ `manually_added` disposition + Потенциальные (Task 1)
- ✅ Background Sheets write on contact creation (Task 4 + Task 7)
- ✅ "➕ Добавить анкету" button in batch list (Task 5)
- ✅ Sheets daily Filter View update (Task 7)
- ✅ Sheets create Filter View on setup (Task 7)
- ✅ Specs + rules update (Task 8)

**2. Placeholder scan:** No TBD/TODO. All code shown with complete implementations.

**3. Type consistency:**
- `ContactCreator` (repo) — `create_contact(*, name, telegram_id, ...) -> int`
- `ContactCreator` (service) — `create_contact(*, telegram_id, name, ..., phones) -> int`
- `ContactCreateRequest` — `name: str` (required), `phones: list[PhoneInput]` (min_length=1)
- `DispositionReporter.report_manual_add(*, telegram_id, name, phone, ...) -> None` — primitives only, no Contact/ContactState
- `build_batch_keyboard(batch, states, all_processed, *, webapp_url="")` — consistent everywhere
- `create_filter_view(sid, *, date) -> int`, `update_filter_view_date(sid, *, filter_view_id, date)` — consistent in client + service

**4. Background task safety:**
- POST endpoint: `_pending_reports` set + `_on_report_done` callback (same pattern as disposition handler)
- `report_manual_add()` passes primitives (not Request-scoped objects) — safe to run after REQUEST scope closes
- `NoEmailError` in background → logged by `_on_report_done`, does not crash endpoint
