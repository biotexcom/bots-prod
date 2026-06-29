# Phase 75a: DB Migration + API Endpoints

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create `contact_phones` table, implement Telegram initData authentication, and build GET/PUT API endpoints for editing contact form data (8 fields + phones) from the Mini App.

**Architecture:** Layered — Route → Service → Repository. Route is thin (parse + call + respond). Service handles access check, validation, title case, phone diff. Repository does Supabase CRUD. Auth via HMAC-SHA-256 validation of Telegram WebApp initData. Phone replacement is atomic via Postgres RPC. `contacts.phone` column is NOT dropped in this phase (Phase 75b handles bot migration).

**Tech Stack:** Python 3.13, FastAPI, Dishka DI, Supabase Postgres, Pydantic, phonenumbers, structlog, pytest-asyncio

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Create | `supabase/migrations/YYYYMMDD_contact_phones.sql` | contact_phones + trash tables, data migration, replace RPC, move_to_trash update |
| Create | `db/migrations/call_bot/contact_phones.sql` | Documentation copy of migration |
| Create | `call_bot/models/contact_phone.py` | ContactPhone(BaseModel, frozen) |
| Create | `call_bot/models/form_data.py` | FormData(frozen dataclass) — service return type |
| Create | `call_bot/repositories/contact_phone_repo.py` | ContactPhoneRepository — CRUD for contact_phones |
| Modify | `call_bot/repositories/contact_repo.py` | Add `update_fields()` method |
| Modify | `call_bot/repositories/protocols.py` | Add ContactFieldUpdater, ContactPhoneReader, ContactPhoneWriter protocols |
| Create | `call_bot/api/routes/webapp/__init__.py` | Webapp router assembly |
| Create | `call_bot/api/routes/webapp/auth.py` | validate_init_data() + FastAPI dependency |
| Create | `call_bot/api/routes/webapp/schemas.py` | FormResponse, FormUpdateRequest, PhoneInput, TelegramUser |
| Create | `call_bot/api/routes/webapp/form.py` | GET + PUT /api/webapp/form/{contact_id} |
| Create | `call_bot/services/contact_form_service.py` | ContactFormService — get_form + update_form |
| Modify | `call_bot/services/protocols.py` | Add FormReader, FormWriter protocols (using FormData, not API schemas) |
| Modify | `call_bot/errors.py` | Add AccessDeniedError, PhoneValidationError |
| Create | `call_bot/providers/contact_phone.py` | ContactPhoneProvider |
| Create | `call_bot/providers/contact_form.py` | ContactFormProvider |
| Modify | `call_bot/providers/contact.py` | Add ContactFieldUpdater to AnyOf |
| Modify | `api_main.py` | Add webapp router + new providers to container |
| Create | `tests/call_bot/api/webapp/__init__.py` | Package marker |
| Create | `tests/call_bot/api/webapp/test_auth.py` | initData validation tests |
| Create | `tests/call_bot/api/webapp/test_schemas.py` | Schema validation tests |
| Create | `tests/call_bot/api/webapp/test_form.py` | Endpoint integration tests |
| Create | `tests/call_bot/services/test_contact_form_service.py` | Service unit tests |
| Create | `tests/call_bot/repositories/test_contact_phone_repo.py` | Phone repo DB tests |
| Modify | `tests/conftest.py` | Add contact_phones cleanup |
| Create | `docs/call/system/contact-phones.md` | Phone table spec |
| Modify | `.claude/rules/project-structure.md` | Add new files to map |
| Modify | `.claude/rules/database.md` | Add contact_phones table |

---

### Task 1: DB migration — contact_phones table

**Files:**
- Create: `supabase/migrations/20260404_contact_phones.sql`
- Create: `db/migrations/call_bot/contact_phones.sql`

- [ ] **Step 1: Write migration SQL**

```sql
-- Phase 75a: contact_phones table for multi-phone support

-- 1. Create contact_phones table
CREATE TABLE call_bot.contact_phones (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    phone text NOT NULL,
    country_code text NOT NULL DEFAULT 'UZ',
    is_primary boolean NOT NULL DEFAULT false,
    has_telegram boolean NOT NULL DEFAULT false,
    telegram_username text,
    has_whatsapp boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 2. Index on FK column (Postgres does NOT auto-create)
CREATE INDEX idx_contact_phones_contact_id ON call_bot.contact_phones(contact_id);

-- 3. Constraint: max 5 phones per contact (enforced via trigger)
CREATE OR REPLACE FUNCTION call_bot.check_phone_limit()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF (SELECT count(*) FROM call_bot.contact_phones WHERE contact_id = NEW.contact_id) >= 5 THEN
        RAISE EXCEPTION 'Maximum 5 phones per contact';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_phone_limit
    BEFORE INSERT ON call_bot.contact_phones
    FOR EACH ROW EXECUTE FUNCTION call_bot.check_phone_limit();

-- 4. Create contact_phones_trash (same schema, FK → contacts_trash)
CREATE TABLE call_bot.contact_phones_trash (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_trash_id bigint NOT NULL REFERENCES call_bot.contacts_trash(id) ON DELETE CASCADE,
    phone text NOT NULL,
    country_code text NOT NULL DEFAULT 'UZ',
    is_primary boolean NOT NULL DEFAULT false,
    has_telegram boolean NOT NULL DEFAULT false,
    telegram_username text,
    has_whatsapp boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_contact_phones_trash_contact_id ON call_bot.contact_phones_trash(contact_trash_id);

-- 5. Migrate existing contacts.phone → contact_phones (primary, country_code=UZ)
INSERT INTO call_bot.contact_phones (contact_id, phone, country_code, is_primary)
SELECT id, phone, 'UZ', true
FROM call_bot.contacts
WHERE phone IS NOT NULL AND phone != '';

-- 6. RPC: replace_contact_phones — atomic delete + insert
-- Trigger trg_phone_limit works correctly here: DELETE zeros count,
-- then each INSERT row sees only previously-inserted rows (count < 5 for up to 5 rows).
-- App layer validates max 5 before calling this RPC.
CREATE OR REPLACE FUNCTION call_bot.replace_contact_phones(
    p_contact_id bigint,
    p_phones jsonb
) RETURNS SETOF call_bot.contact_phones
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    DELETE FROM call_bot.contact_phones WHERE contact_id = p_contact_id;

    RETURN QUERY
    INSERT INTO call_bot.contact_phones (
        contact_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp
    )
    SELECT
        p_contact_id,
        (p->>'phone')::text,
        COALESCE(p->>'country_code', 'UZ'),
        COALESCE((p->>'is_primary')::boolean, false),
        COALESCE((p->>'has_telegram')::boolean, false),
        p->>'telegram_username',
        COALESCE((p->>'has_whatsapp')::boolean, false)
    FROM jsonb_array_elements(p_phones) AS p
    RETURNING *;
END;
$$;

-- 7. Update move_to_trash — copy phones to trash before deleting contact
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
    v_trash_id bigint;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        phone, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause
    ) VALUES (
        v_contact.phone, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause
    )
    RETURNING id INTO v_trash_id;

    -- Copy phones to trash
    INSERT INTO call_bot.contact_phones_trash (
        contact_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    )
    SELECT
        v_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    FROM call_bot.contact_phones
    WHERE contact_id = p_contact_id;

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
```

Save to both `supabase/migrations/20260404_contact_phones.sql` and `db/migrations/call_bot/contact_phones.sql`.

- [ ] **Step 2: Apply migration to test DB**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

If repair needed: `supabase migration repair --status reverted <id> --linked`

- [ ] **Step 3: Re-link to prod (don't apply yet)**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
```

- [ ] **Step 4: Commit**

```bash
git add supabase/migrations/20260404_contact_phones.sql db/migrations/call_bot/contact_phones.sql
git commit -m "feat(db): add contact_phones table + trash + RPC for phone management"
```

---

### Task 2: ContactPhone model

**Files:**
- Create: `call_bot/models/contact_phone.py`
- Test: `tests/call_bot/models/test_contact_phone.py`

- [ ] **Step 1: Write failing test**

```python
"""Tests for ContactPhone model."""

from call_bot.models.contact_phone import ContactPhone


class TestContactPhone:
    def test_from_db_row(self) -> None:
        phone = ContactPhone.model_validate({
            "id": 1,
            "contact_id": 42,
            "phone": "+998901234567",
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
            "created_at": "2026-04-04T12:00:00+00:00",
        })
        assert phone.id == 1
        assert phone.contact_id == 42
        assert phone.phone == "+998901234567"
        assert phone.country_code == "UZ"
        assert phone.is_primary is True

    def test_frozen(self) -> None:
        phone = ContactPhone.model_validate({
            "id": 1,
            "contact_id": 42,
            "phone": "+998901234567",
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
            "created_at": "2026-04-04T12:00:00+00:00",
        })
        import pytest
        with pytest.raises(Exception):  # ValidationError for frozen
            phone.phone = "+7777"  # type: ignore[misc]

    def test_defaults(self) -> None:
        phone = ContactPhone.model_validate({
            "id": 1,
            "contact_id": 42,
            "phone": "+998901234567",
            "created_at": "2026-04-04T12:00:00+00:00",
        })
        assert phone.country_code == "UZ"
        assert phone.is_primary is False
        assert phone.has_telegram is False
        assert phone.has_whatsapp is False
        assert phone.telegram_username is None
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/call_bot/models/test_contact_phone.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.models.contact_phone'`

- [ ] **Step 3: Write implementation**

```python
"""ContactPhone model — represents a row in call_bot.contact_phones."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ContactPhone(BaseModel):
    """Frozen Pydantic model for a contact phone record."""

    model_config = ConfigDict(frozen=True)

    id: int
    contact_id: int
    phone: str
    country_code: str = "UZ"
    is_primary: bool = False
    has_telegram: bool = False
    telegram_username: str | None = None
    has_whatsapp: bool = False
    created_at: datetime
```

- [ ] **Step 4: Run test to verify pass**

Run: `pytest tests/call_bot/models/test_contact_phone.py -v`
Expected: PASS — all 3 tests

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/contact_phone.py tests/call_bot/models/test_contact_phone.py
git commit -m "feat: add ContactPhone model"
```

---

### Task 3: Repository protocols + ContactPhoneRepository

**Files:**
- Modify: `call_bot/repositories/protocols.py`
- Create: `call_bot/repositories/contact_phone_repo.py`
- Create: `tests/call_bot/repositories/test_contact_phone_repo.py`
- Modify: `tests/conftest.py`

- [ ] **Step 1: Add protocols to `call_bot/repositories/protocols.py`**

Add at the end of the file:

```python
from call_bot.models.contact_phone import ContactPhone


@runtime_checkable
class ContactFieldUpdater(Protocol):
    """Webapp form — update basic contact fields."""

    async def update_fields(self, contact_id: int, fields: dict[str, object]) -> None: ...


@runtime_checkable
class ContactPhoneReader(Protocol):
    """Webapp form — read phones for a contact."""

    async def get_by_contact_id(self, contact_id: int) -> list[ContactPhone]: ...


@runtime_checkable
class ContactPhoneWriter(Protocol):
    """Webapp form — replace all phones for a contact (atomic)."""

    async def replace_phones(
        self, contact_id: int, phones: list[dict[str, object]]
    ) -> list[ContactPhone]: ...
```

Update `__all__` to include `"ContactFieldUpdater"`, `"ContactPhoneReader"`, `"ContactPhoneWriter"`.

- [ ] **Step 2: Add contact_phones cleanup to `tests/conftest.py`**

In the `delete_all` function, add before the `contacts_trash` deletion:

```python
    # Delete contact_phones (FK cascade handles most, but clean orphans)
    await (
        supabase.schema(DB_SCHEMA)
        .table("contact_phones_trash")
        .delete()
        .neq("id", 0)
        .execute()
    )
    await (
        supabase.schema(DB_SCHEMA)
        .table("contact_phones")
        .delete()
        .neq("id", 0)
        .execute()
    )
```

- [ ] **Step 3: Write failing repo tests**

```python
"""Tests for ContactPhoneRepository (real Supabase)."""

import pytest
import pytest_asyncio

from call_bot.models.contact_phone import ContactPhone
from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from supabase import AsyncClient
from tests.conftest import create_test_contact

pytestmark = pytest.mark.xdist_group("db")


@pytest_asyncio.fixture
async def repo(supabase: AsyncClient) -> ContactPhoneRepository:
    return ContactPhoneRepository(supabase)


class TestGetByContactId:
    async def test_returns_empty_for_no_phones(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000001")
        # Delete auto-migrated phone
        from call_bot.common.constants import DB_SCHEMA
        await supabase.schema(DB_SCHEMA).table("contact_phones").delete().eq(
            "contact_id", contact.id
        ).execute()

        phones = await repo.get_by_contact_id(contact.id)
        assert phones == []

    async def test_returns_phones_sorted_primary_first(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000002")
        from call_bot.common.constants import DB_SCHEMA
        # Delete auto-migrated, insert manually
        await supabase.schema(DB_SCHEMA).table("contact_phones").delete().eq(
            "contact_id", contact.id
        ).execute()
        await supabase.schema(DB_SCHEMA).table("contact_phones").insert([
            {"contact_id": contact.id, "phone": "+998900000003", "country_code": "UZ", "is_primary": False},
            {"contact_id": contact.id, "phone": "+998900000002", "country_code": "UZ", "is_primary": True},
        ]).execute()

        phones = await repo.get_by_contact_id(contact.id)
        assert len(phones) == 2
        assert phones[0].is_primary is True
        assert phones[0].phone == "+998900000002"


class TestReplacePhones:
    async def test_replaces_all_phones(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000010")
        new_phones = [
            {"phone": "+998900000011", "country_code": "UZ", "is_primary": True},
            {"phone": "+79001234567", "country_code": "RU", "is_primary": False, "has_whatsapp": True},
        ]
        result = await repo.replace_phones(contact.id, new_phones)
        assert len(result) == 2

        # Verify old phone is gone
        phones = await repo.get_by_contact_id(contact.id)
        phone_numbers = {p.phone for p in phones}
        assert "+998900000010" not in phone_numbers
        assert "+998900000011" in phone_numbers
        assert "+79001234567" in phone_numbers

    async def test_replace_with_telegram_username(
        self, repo: ContactPhoneRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, phone="+998900000020")
        new_phones = [
            {
                "phone": "+998900000021",
                "country_code": "UZ",
                "is_primary": True,
                "has_telegram": True,
                "telegram_username": "testuser",
            },
        ]
        result = await repo.replace_phones(contact.id, new_phones)
        assert result[0].has_telegram is True
        assert result[0].telegram_username == "testuser"
```

- [ ] **Step 4: Run tests to verify failure**

Run: `pytest tests/call_bot/repositories/test_contact_phone_repo.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.repositories.contact_phone_repo'`

- [ ] **Step 5: Write ContactPhoneRepository**

```python
"""ContactPhone repository — data access for call_bot.contact_phones."""

from __future__ import annotations

import json

import httpx
import stamina
import structlog

from call_bot.common.constants import DB_SCHEMA
from call_bot.models.contact_phone import ContactPhone
from supabase import AsyncClient

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ContactPhoneRepository:
    """Thin Supabase wrapper for contact_phones table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self):  # noqa: ANN202
        return self._client.schema(DB_SCHEMA).table("contact_phones")

    @_RETRY
    async def get_by_contact_id(self, contact_id: int) -> list[ContactPhone]:
        """Get all phones for a contact, primary first."""
        response = (
            await self._table()
            .select("*")
            .eq("contact_id", contact_id)
            .order("is_primary", desc=True)
            .order("id")
            .execute()
        )
        logger.debug("phones_fetched", contact_id=contact_id, count=len(response.data))
        return [ContactPhone.model_validate(row) for row in response.data]

    @_RETRY
    async def replace_phones(
        self, contact_id: int, phones: list[dict[str, object]]
    ) -> list[ContactPhone]:
        """Atomically replace all phones for a contact via RPC."""
        response = (
            await self._client.schema(DB_SCHEMA)
            .rpc(
                "replace_contact_phones",
                {
                    "p_contact_id": contact_id,
                    "p_phones": json.dumps(phones),
                },
            )
            .execute()
        )
        logger.info(
            "phones_replaced",
            contact_id=contact_id,
            count=len(response.data),
        )
        return [ContactPhone.model_validate(row) for row in response.data]
```

- [ ] **Step 6: Run tests to verify pass**

Run: `pytest tests/call_bot/repositories/test_contact_phone_repo.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add call_bot/repositories/protocols.py call_bot/repositories/contact_phone_repo.py \
  tests/call_bot/repositories/test_contact_phone_repo.py tests/conftest.py
git commit -m "feat: add ContactPhoneRepository with atomic replace via RPC"
```

---

### Task 4: ContactRepository.update_fields

**Files:**
- Modify: `call_bot/repositories/contact_repo.py`
- Modify: `call_bot/providers/contact.py`
- Test: `tests/call_bot/repositories/test_contact_repo.py` (add test)

- [ ] **Step 1: Write failing test**

Add to `tests/call_bot/repositories/test_contact_repo.py`:

```python
class TestUpdateFields:
    async def test_updates_name(
        self, repo: ContactRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, name="Old Name")
        await repo.update_fields(contact.id, {"name": "New Name"})
        updated = await repo.get_by_id(contact.id)
        assert updated.name == "New Name"

    async def test_updates_multiple_fields(
        self, repo: ContactRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, name="Old", age=20)
        await repo.update_fields(contact.id, {"name": "New", "age": 30, "city": "Ташкент"})
        updated = await repo.get_by_id(contact.id)
        assert updated.name == "New"
        assert updated.age == 30
        assert updated.city == City.TASHKENT

    async def test_clears_nullable_field(
        self, repo: ContactRepository, supabase: AsyncClient, cleanup_db: None
    ) -> None:
        contact = await create_test_contact(supabase, age=25)
        await repo.update_fields(contact.id, {"age": None})
        updated = await repo.get_by_id(contact.id)
        assert updated.age is None
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/call_bot/repositories/test_contact_repo.py::TestUpdateFields -v`
Expected: FAIL — `AttributeError: 'ContactRepository' has no attribute 'update_fields'`

- [ ] **Step 3: Add `update_fields` to ContactRepository**

In `call_bot/repositories/contact_repo.py`, add method:

```python
    @_RETRY
    async def update_fields(self, contact_id: int, fields: dict[str, object]) -> None:
        """Update specific fields on a contact. Used by webapp form."""
        await self._table().update(fields).eq("id", contact_id).execute()
        logger.debug("contact_fields_updated", contact_id=contact_id, fields=list(fields.keys()))
```

- [ ] **Step 4: Add ContactFieldUpdater to ContactProvider AnyOf**

In `call_bot/providers/contact.py`, add `ContactFieldUpdater` to the REQUEST scope AnyOf import and return type:

```python
from call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactBulkDeleter,
    ContactBulkWriter,
    ContactByIdReader,
    ContactCallMarker,
    ContactDispositionWriter,
    ContactFieldUpdater,
    ContactPhoneChecker,
)

# In contact_repo method:
    ) -> AnyOf[
        ContactRepository,
        ContactBatchReader,
        ContactCallMarker,
        ContactAssignmentFetcher,
        ContactAssignmentReleaser,
        ContactPhoneChecker,
        ContactBulkWriter,
        ContactBulkDeleter,
        ContactDispositionWriter,
        ContactFieldUpdater,
    ]:
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/call_bot/repositories/test_contact_repo.py::TestUpdateFields -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/repositories/contact_repo.py call_bot/providers/contact.py \
  tests/call_bot/repositories/test_contact_repo.py
git commit -m "feat: add ContactRepository.update_fields + ContactFieldUpdater protocol"
```

---

### Task 5: initData validation + auth dependency

**Files:**
- Create: `call_bot/api/routes/webapp/__init__.py`
- Create: `call_bot/api/routes/webapp/auth.py`
- Create: `call_bot/api/routes/webapp/schemas.py` (TelegramUser only for now)
- Create: `tests/call_bot/api/webapp/__init__.py`
- Create: `tests/call_bot/api/webapp/test_auth.py`

- [ ] **Step 1: Create webapp package markers**

Create empty `call_bot/api/routes/webapp/__init__.py` and `tests/call_bot/api/webapp/__init__.py`.

- [ ] **Step 2: Write TelegramUser schema**

In `call_bot/api/routes/webapp/schemas.py`:

```python
"""API schemas for webapp endpoints."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class TelegramUser(BaseModel):
    """Telegram user from initData."""

    model_config = ConfigDict(frozen=True)

    id: int
    first_name: str = ""
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None
```

- [ ] **Step 3: Write failing auth tests**

```python
"""Tests for Telegram initData validation."""

import hashlib
import hmac
import json
import time
from urllib.parse import quote

import pytest

from call_bot.api.routes.webapp.auth import validate_init_data
from call_bot.api.routes.webapp.schemas import TelegramUser

BOT_TOKEN = "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"


def _make_init_data(bot_token: str, user: dict | None = None, **extra: str) -> str:
    """Build a valid initData string with correct HMAC hash."""
    user_obj = user or {"id": 111222, "first_name": "Test"}
    params: dict[str, str] = {
        "user": json.dumps(user_obj, separators=(",", ":")),
        "auth_date": str(int(time.time())),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        **extra,
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    hash_value = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    params["hash"] = hash_value
    return "&".join(f"{k}={quote(v)}" for k, v in params.items())


class TestValidateInitData:
    def test_valid_init_data(self) -> None:
        init_data = _make_init_data(BOT_TOKEN)
        user = validate_init_data(init_data, BOT_TOKEN)
        assert isinstance(user, TelegramUser)
        assert user.id == 111222
        assert user.first_name == "Test"

    def test_wrong_token_rejects(self) -> None:
        init_data = _make_init_data(BOT_TOKEN)
        with pytest.raises(ValueError, match="invalid_hash"):
            validate_init_data(init_data, "wrong:token")

    def test_missing_hash_rejects(self) -> None:
        params = {
            "user": json.dumps({"id": 1, "first_name": "X"}),
            "auth_date": str(int(time.time())),
        }
        init_data = "&".join(f"{k}={quote(v)}" for k, v in params.items())
        with pytest.raises(ValueError, match="missing_hash"):
            validate_init_data(init_data, BOT_TOKEN)

    def test_missing_user_rejects(self) -> None:
        params = {"auth_date": str(int(time.time())), "query_id": "abc"}
        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        hash_value = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
        params["hash"] = hash_value
        init_data = "&".join(f"{k}={quote(v)}" for k, v in params.items())
        with pytest.raises(ValueError, match="missing_user"):
            validate_init_data(init_data, BOT_TOKEN)

    def test_tampered_data_rejects(self) -> None:
        init_data = _make_init_data(BOT_TOKEN)
        # Tamper: change user id
        init_data = init_data.replace("111222", "999999")
        with pytest.raises(ValueError, match="invalid_hash"):
            validate_init_data(init_data, BOT_TOKEN)

    def test_user_with_all_fields(self) -> None:
        user_obj = {
            "id": 42,
            "first_name": "John",
            "last_name": "Doe",
            "username": "johndoe",
            "language_code": "uz",
        }
        init_data = _make_init_data(BOT_TOKEN, user=user_obj)
        user = validate_init_data(init_data, BOT_TOKEN)
        assert user.id == 42
        assert user.last_name == "Doe"
        assert user.language_code == "uz"
```

- [ ] **Step 4: Run to verify failure**

Run: `pytest tests/call_bot/api/webapp/test_auth.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.api.routes.webapp.auth'`

- [ ] **Step 5: Write auth module**

In `call_bot/api/routes/webapp/auth.py`:

```python
"""Telegram initData HMAC-SHA-256 validation."""

from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qs

import structlog
from fastapi import HTTPException, Request

from call_bot.api.routes.webapp.schemas import TelegramUser
from libs.config import Settings

logger = structlog.get_logger(__name__)


def validate_init_data(init_data: str, bot_token: str) -> TelegramUser:
    """Validate Telegram WebApp initData and return the user.

    Raises ValueError with error code on failure.
    """
    parsed = parse_qs(init_data, keep_blank_values=True)

    hash_list = parsed.pop("hash", None)
    if not hash_list:
        raise ValueError("missing_hash")

    received_hash = hash_list[0]

    # Build data-check-string: sorted key=value pairs joined by \n
    data_check_string = "\n".join(
        f"{k}={v[0]}" for k, v in sorted(parsed.items())
    )

    # Secret key = HMAC-SHA-256(key="WebAppData", msg=bot_token)
    secret_key = hmac.new(
        b"WebAppData", bot_token.encode(), hashlib.sha256
    ).digest()

    # Compute hash
    computed_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        raise ValueError("invalid_hash")

    # Extract user
    user_list = parsed.get("user")
    if not user_list:
        raise ValueError("missing_user")

    user_data = json.loads(user_list[0])
    return TelegramUser.model_validate(user_data)


async def get_telegram_user(request: Request) -> TelegramUser:
    """FastAPI dependency: validate initData from Authorization header.

    Header format: ``Authorization: tma <initData>``
    """
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("tma "):
        logger.warning("webapp_auth_missing")
        raise HTTPException(status_code=401, detail="missing_init_data")

    init_data = auth[4:]  # strip "tma " prefix

    settings: Settings = await request.state.dishka_container.get(Settings)

    try:
        user = validate_init_data(init_data, settings.bot_token)
    except ValueError as e:
        logger.warning("webapp_auth_failed", reason=str(e))
        raise HTTPException(status_code=401, detail=str(e)) from None

    logger.debug("webapp_auth_ok", user_id=user.id)
    return user
```

- [ ] **Step 6: Run tests**

Run: `pytest tests/call_bot/api/webapp/test_auth.py -v`
Expected: PASS — all 6 tests

- [ ] **Step 7: Commit**

```bash
git add call_bot/api/routes/webapp/ tests/call_bot/api/webapp/
git commit -m "feat: add Telegram initData HMAC-SHA-256 validation"
```

---

### Task 6: API schemas + validation tests

**Files:**
- Modify: `call_bot/api/routes/webapp/schemas.py`
- Create: `tests/call_bot/api/webapp/test_schemas.py`

- [ ] **Step 1: Write failing schema validation tests**

```python
"""Tests for webapp API schemas and field validation."""

import pytest
from pydantic import ValidationError

from call_bot.api.routes.webapp.schemas import FormUpdateRequest, PhoneInput


class TestPhoneInput:
    def test_valid_phone(self) -> None:
        p = PhoneInput(phone="+998901234567", country_code="UZ", is_primary=True)
        assert p.phone == "+998901234567"

    def test_defaults(self) -> None:
        p = PhoneInput(phone="+998901234567")
        assert p.country_code == "UZ"
        assert p.is_primary is False
        assert p.has_telegram is False
        assert p.has_whatsapp is False
        assert p.telegram_username is None


class TestFormUpdateRequestName:
    def test_none_name_accepted(self) -> None:
        r = FormUpdateRequest(name=None, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name is None

    def test_valid_cyrillic_name(self) -> None:
        r = FormUpdateRequest(name="Мухаббатхон Абдурахманова", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name == "Мухаббатхон Абдурахманова"

    def test_valid_latin_name(self) -> None:
        r = FormUpdateRequest(name="Muhabbatxon", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name == "Muhabbatxon"

    def test_too_short_name(self) -> None:
        with pytest.raises(ValidationError, match="name_too_short"):
            FormUpdateRequest(name="Му", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_too_long_name(self) -> None:
        with pytest.raises(ValidationError, match="name_too_long"):
            FormUpdateRequest(name="А" * 101, phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_mixed_alphabets_rejected(self) -> None:
        with pytest.raises(ValidationError, match="name_mixed_alphabets"):
            FormUpdateRequest(name="Мухаббатхон Abduraxmanova", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_forbidden_chars_rejected(self) -> None:
        with pytest.raises(ValidationError, match="name_forbidden_chars"):
            FormUpdateRequest(name="Мухаббатхон А.", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_too_many_words_rejected(self) -> None:
        with pytest.raises(ValidationError, match="name_too_many_words"):
            FormUpdateRequest(name="Один Два Три Четыре", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_empty_string_becomes_none(self) -> None:
        r = FormUpdateRequest(name="   ", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name is None

    def test_three_words_accepted(self) -> None:
        r = FormUpdateRequest(name="Мухаббатхон Абдурахманова Ботировна", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name == "Мухаббатхон Абдурахманова Ботировна"


class TestFormUpdateRequestNumericFields:
    def test_age_in_range(self) -> None:
        r = FormUpdateRequest(age=25, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.age == 25

    def test_age_out_of_range(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(age=101, phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_age_negative(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(age=-1, phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_height_boundary(self) -> None:
        r = FormUpdateRequest(height=250, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.height == 250

    def test_weight_boundary(self) -> None:
        r = FormUpdateRequest(weight=200, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.weight == 200

    def test_children_count_boundary(self) -> None:
        r = FormUpdateRequest(children_count=10, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.children_count == 10

    def test_cesarean_count_boundary(self) -> None:
        r = FormUpdateRequest(cesarean_count=5, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.cesarean_count == 5


class TestFormUpdateRequestEnums:
    def test_valid_city(self) -> None:
        r = FormUpdateRequest(city="Ташкент", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.city is not None

    def test_invalid_city_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(city="InvalidCity", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_valid_blood_type(self) -> None:
        r = FormUpdateRequest(blood_type="II+", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.blood_type is not None

    def test_unknown_blood_type(self) -> None:
        r = FormUpdateRequest(blood_type="Не знаю", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.blood_type is not None

    def test_invalid_blood_type_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(blood_type="X+", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/call_bot/api/webapp/test_schemas.py -v`
Expected: FAIL — `ImportError: cannot import name 'FormUpdateRequest'`

- [ ] **Step 3: Write full schemas module**

Expand `call_bot/api/routes/webapp/schemas.py`:

```python
"""API schemas for webapp endpoints."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from call_bot.models.enums import BloodType, City

_CYRILLIC_RE = re.compile(r"^[а-яА-ЯёЁ\s]+$")
_LATIN_RE = re.compile(r"^[a-zA-Z\s]+$")
_LETTERS_SPACES_RE = re.compile(r"^[а-яА-ЯёЁa-zA-Z\s]+$")


class TelegramUser(BaseModel):
    """Telegram user from initData."""

    model_config = ConfigDict(frozen=True)

    id: int
    first_name: str = ""
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None


class PhoneInput(BaseModel):
    """Phone data from frontend."""

    phone: str
    country_code: str = "UZ"
    is_primary: bool = False
    has_telegram: bool = False
    telegram_username: str | None = None
    has_whatsapp: bool = False


class PhoneResponse(BaseModel):
    """Phone data returned to frontend. from_attributes=True for dataclass conversion."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: int
    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


class FormResponse(BaseModel):
    """GET /api/webapp/form/{contact_id} response.

    from_attributes=True: FastAPI converts FormData (frozen dataclass) → FormResponse automatically.
    Route returns raw dataclass, response_model=FormResponse handles serialization.
    """

    model_config = ConfigDict(frozen=True, from_attributes=True)

    name: str | None
    city: str | None
    age: int | None
    height: int | None
    weight: int | None
    children_count: int | None
    cesarean_count: int | None
    blood_type: str | None
    phones: list[PhoneResponse]


class FormUpdateRequest(BaseModel):
    """PUT /api/webapp/form/{contact_id} request body."""

    name: str | None = None
    city: City | None = None
    age: int | None = Field(None, ge=0, le=100)
    height: int | None = Field(None, ge=0, le=250)
    weight: int | None = Field(None, ge=0, le=200)
    children_count: int | None = Field(None, ge=0, le=10)
    cesarean_count: int | None = Field(None, ge=0, le=5)
    blood_type: BloodType | None = None
    phones: list[PhoneInput]

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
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

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/api/webapp/test_schemas.py -v`
Expected: PASS — all tests

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/webapp/schemas.py tests/call_bot/api/webapp/test_schemas.py
git commit -m "feat: add webapp API schemas with field validation"
```

---

### Task 7: AccessDeniedError + ContactFormService

**Files:**
- Modify: `call_bot/errors.py`
- Create: `call_bot/services/contact_form_service.py`
- Modify: `call_bot/services/protocols.py`
- Create: `tests/call_bot/services/test_contact_form_service.py`

- [ ] **Step 1: Add errors to `call_bot/errors.py`**

```python
class AccessDeniedError(CallBotError):
    """Trainee tried to access a contact not assigned to them."""

    def __init__(self, *, contact_id: int) -> None:
        super().__init__(
            f"Access denied to contact {contact_id}",
            details={"contact_id": contact_id},
        )
        self.contact_id = contact_id


class PhoneValidationError(CallBotError):
    """Phone validation failed in webapp form."""
```

- [ ] **Step 1b: Create `call_bot/models/form_data.py`**

```python
"""FormData — frozen dataclass returned by ContactFormService."""

from __future__ import annotations

from dataclasses import dataclass

from call_bot.models.contact_phone import ContactPhone


@dataclass(frozen=True, slots=True)
class PhoneData:
    """Phone data for form rendering."""

    id: int
    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


@dataclass(frozen=True, slots=True)
class FormData:
    """Service return type for webapp form — immutable business result."""

    name: str | None
    city: str | None
    age: int | None
    height: int | None
    weight: int | None
    children_count: int | None
    cesarean_count: int | None
    blood_type: str | None
    phones: list[PhoneData]
```

- [ ] **Step 2: Write failing service tests**

```python
"""Tests for ContactFormService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import AccessDeniedError, ContactNotFoundError, PhoneValidationError
from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from call_bot.models.form_data import FormData
from call_bot.services.contact_form_service import ContactFormService, PhoneUpdate


def _make_contact(
    contact_id: int = 42,
    assigned_to: int = 111222,
    name: str | None = "Тест",
    city: str | None = "Ташкент",
    age: int | None = 25,
) -> Contact:
    return Contact.model_validate({
        "id": contact_id,
        "phone": "+998901234567",
        "name": name,
        "city": city,
        "age": age,
        "status": "assigned",
        "assigned_to": assigned_to,
        "created_at": "2026-01-01T00:00:00+00:00",
        "updated_at": "2026-01-01T00:00:00+00:00",
    })


def _make_phone(
    phone_id: int = 1,
    contact_id: int = 42,
    phone: str = "+998901234567",
    is_primary: bool = True,
) -> ContactPhone:
    return ContactPhone.model_validate({
        "id": phone_id,
        "contact_id": contact_id,
        "phone": phone,
        "country_code": "UZ",
        "is_primary": is_primary,
        "has_telegram": False,
        "telegram_username": None,
        "has_whatsapp": False,
        "created_at": "2026-01-01T00:00:00+00:00",
    })


def _make_service(
    contact: Contact | None = None,
    phones: list[ContactPhone] | None = None,
) -> tuple[ContactFormService, AsyncMock, AsyncMock, AsyncMock]:
    contact_reader = AsyncMock()
    if contact:
        contact_reader.get_by_id.return_value = contact
    else:
        contact_reader.get_by_id.side_effect = ContactNotFoundError(contact_id=42)

    field_updater = AsyncMock()
    phone_repo = AsyncMock()
    phone_repo.get_by_contact_id.return_value = phones or []
    phone_repo.replace_phones.return_value = phones or []

    service = ContactFormService(
        contact_reader=contact_reader,
        field_updater=field_updater,
        phone_reader=phone_repo,
        phone_writer=phone_repo,
    )
    return service, contact_reader, field_updater, phone_repo


class TestGetForm:
    async def test_returns_form_data(self) -> None:
        contact = _make_contact()
        phones = [_make_phone()]
        service, *_ = _make_service(contact, phones)

        result = await service.get_form(42, telegram_id=111222)

        assert isinstance(result, FormData)
        assert result.name == "Тест"
        assert result.city == "Ташкент"
        assert result.age == 25
        assert len(result.phones) == 1
        assert result.phones[0].phone == "+998901234567"

    async def test_access_denied_wrong_trainee(self) -> None:
        contact = _make_contact(assigned_to=999)
        service, *_ = _make_service(contact)

        with pytest.raises(AccessDeniedError):
            await service.get_form(42, telegram_id=111222)

    async def test_contact_not_found(self) -> None:
        service, *_ = _make_service(contact=None)

        with pytest.raises(ContactNotFoundError):
            await service.get_form(42, telegram_id=111222)


class TestUpdateForm:
    def _phone(self, phone: str = "+998901234567", **kw) -> PhoneUpdate:
        defaults = {"country_code": "UZ", "is_primary": True, "has_telegram": False,
                    "telegram_username": None, "has_whatsapp": False}
        return PhoneUpdate(phone=phone, **(defaults | kw))

    def _call(self, service, contact_id=42, telegram_id=111222, **kw):
        defaults = {"name": None, "city": None, "age": None, "height": None,
                    "weight": None, "children_count": None, "cesarean_count": None,
                    "blood_type": None, "phones": [self._phone()]}
        return service.update_form(contact_id, telegram_id=telegram_id, **(defaults | kw))

    async def test_updates_basic_fields(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)

        await self._call(service, name="Новое Имя", age=30)

        field_updater.update_fields.assert_awaited_once()
        fields = field_updater.update_fields.call_args.args[1]
        assert fields["name"] == "Новое Имя"
        assert fields["age"] == 30

    async def test_applies_title_case_to_name(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)

        await self._call(service, name="мухаббатхон абдурахманова")

        fields = field_updater.update_fields.call_args.args[1]
        assert fields["name"] == "Мухаббатхон Абдурахманова"

    async def test_access_denied_on_update(self) -> None:
        contact = _make_contact(assigned_to=999)
        service, *_ = _make_service(contact)

        with pytest.raises(AccessDeniedError):
            await self._call(service)

    async def test_replaces_phones(self) -> None:
        contact = _make_contact()
        service, _, _, phone_repo = _make_service(contact)
        phones = [
            self._phone("+998901234567"),
            self._phone("+79001234567", country_code="RU", is_primary=False, has_whatsapp=True),
        ]

        await self._call(service, phones=phones)

        phone_repo.replace_phones.assert_awaited_once()
        phone_dicts = phone_repo.replace_phones.call_args.args[1]
        assert len(phone_dicts) == 2

    async def test_validates_phone_numbers(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)

        with pytest.raises(PhoneValidationError):
            await self._call(service, phones=[self._phone("+000")])

    async def test_validates_exactly_one_primary(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)

        with pytest.raises(PhoneValidationError, match="exactly_one_primary"):
            await self._call(service, phones=[
                self._phone("+998901234567"),
                self._phone("+998901234568"),
            ])

    async def test_validates_max_five_phones(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)
        phones = [self._phone(f"+99890123456{i}", is_primary=(i == 0)) for i in range(6)]

        with pytest.raises(PhoneValidationError, match="too_many_phones"):
            await self._call(service, phones=phones)

    async def test_city_stored_as_enum_value(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)
        from call_bot.models.enums import City

        await self._call(service, city=City.TASHKENT)

        fields = field_updater.update_fields.call_args.args[1]
        assert fields["city"] == "Ташкент"
```

- [ ] **Step 3: Run to verify failure**

Run: `pytest tests/call_bot/services/test_contact_form_service.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 4: Write ContactFormService**

```python
"""Contact form service — business logic for webapp form endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import phonenumbers
import structlog

from call_bot.errors import AccessDeniedError, PhoneValidationError
from call_bot.models.form_data import FormData, PhoneData
from call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactFieldUpdater,
    ContactPhoneReader,
    ContactPhoneWriter,
)

if TYPE_CHECKING:
    from call_bot.models.contact_phone import ContactPhone
    from call_bot.models.enums import BloodType, City

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class PhoneUpdate:
    """Validated phone data for writing. No API schema dependency."""

    phone: str
    country_code: str
    is_primary: bool
    has_telegram: bool
    telegram_username: str | None
    has_whatsapp: bool


class ContactFormService:
    """Webapp form: read + update contact fields and phones."""

    __slots__ = ("_contact_reader", "_field_updater", "_phone_reader", "_phone_writer")

    def __init__(
        self,
        *,
        contact_reader: ContactByIdReader,
        field_updater: ContactFieldUpdater,
        phone_reader: ContactPhoneReader,
        phone_writer: ContactPhoneWriter,
    ) -> None:
        self._contact_reader = contact_reader
        self._field_updater = field_updater
        self._phone_reader = phone_reader
        self._phone_writer = phone_writer

    async def get_form(
        self, contact_id: int, *, telegram_id: int
    ) -> FormData:
        """Load contact + phones for the form. Checks access."""
        contact = await self._contact_reader.get_by_id(contact_id)
        if contact.assigned_to != telegram_id:
            raise AccessDeniedError(contact_id=contact_id)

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

    async def update_form(
        self,
        contact_id: int,
        *,
        telegram_id: int,
        name: str | None,
        city: City | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: int | None,
        blood_type: BloodType | None,
        phones: list[PhoneUpdate],
    ) -> None:
        """Validate and save form fields + phones. Checks access.

        Receives primitives — no dependency on API schemas.
        """
        contact = await self._contact_reader.get_by_id(contact_id)
        if contact.assigned_to != telegram_id:
            raise AccessDeniedError(contact_id=contact_id)

        # Validate phones
        _validate_phones(phones)

        # Build field dict — always full replace (all 8 fields)
        fields: dict[str, object] = {
            "name": name.title() if name else name,
            "city": city.value if city else None,
            "age": age,
            "height": height,
            "weight": weight,
            "children_count": children_count,
            "cesarean_count": cesarean_count,
            "blood_type": blood_type.value if blood_type else None,
        }

        await self._field_updater.update_fields(contact_id, fields)
        logger.info("form_fields_updated", contact_id=contact_id)

        # Replace phones atomically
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
        logger.info("form_phones_replaced", contact_id=contact_id, count=len(phones))


def _validate_phones(phones: list[PhoneUpdate]) -> None:
    """Validate phone list business rules."""
    if len(phones) > 5:
        raise PhoneValidationError("too_many_phones")

    primary_count = sum(1 for p in phones if p.is_primary)
    if primary_count != 1:
        raise PhoneValidationError("exactly_one_primary")

    for p in phones:
        try:
            parsed = phonenumbers.parse(p.phone)
        except phonenumbers.NumberParseException as e:
            raise PhoneValidationError(
                f"invalid_phone_format: {p.phone}"
            ) from e
        if not phonenumbers.is_valid_number(parsed):
            raise PhoneValidationError(
                f"invalid_phone: {p.phone}"
            )


def _phone_to_data(phone: ContactPhone) -> PhoneData:
    return PhoneData(
        id=phone.id,
        phone=phone.phone,
        country_code=phone.country_code,
        is_primary=phone.is_primary,
        has_telegram=phone.has_telegram,
        telegram_username=phone.telegram_username,
        has_whatsapp=phone.has_whatsapp,
    )
```

- [ ] **Step 5: Add service protocols to `call_bot/services/protocols.py`**

```python
@runtime_checkable
class FormReader(Protocol):
    """Webapp form — read form data for a contact."""

    async def get_form(
        self, contact_id: int, *, telegram_id: int
    ) -> FormData: ...


@runtime_checkable
class FormWriter(Protocol):
    """Webapp form — update form data for a contact."""

    async def update_form(
        self,
        contact_id: int,
        *,
        telegram_id: int,
        name: str | None,
        city: City | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: int | None,
        blood_type: BloodType | None,
        phones: list[PhoneUpdate],
    ) -> None: ...
```

Add imports at top (under `TYPE_CHECKING`):

```python
    from call_bot.models.enums import BloodType, City
    from call_bot.models.form_data import FormData
    from call_bot.services.contact_form_service import PhoneUpdate
```

- [ ] **Step 6: Run tests**

Run: `pytest tests/call_bot/services/test_contact_form_service.py -v`
Expected: PASS — all tests

- [ ] **Step 7: Commit**

```bash
git add call_bot/errors.py call_bot/services/contact_form_service.py \
  call_bot/services/protocols.py tests/call_bot/services/test_contact_form_service.py
git commit -m "feat: add ContactFormService with access check, validation, title case"
```

---

### Task 8: API routes (GET + PUT)

**Files:**
- Create: `call_bot/api/routes/webapp/form.py`
- Modify: `call_bot/api/routes/webapp/__init__.py`

- [ ] **Step 1: Write webapp router assembly**

In `call_bot/api/routes/webapp/__init__.py`:

```python
"""Webapp API routes — Mini App endpoints."""

from fastapi import APIRouter

from call_bot.api.routes.webapp.form import router as form_router

router = APIRouter(prefix="/api/webapp", tags=["webapp"])
router.include_router(form_router)
```

- [ ] **Step 2: Write form routes**

In `call_bot/api/routes/webapp/form.py`:

```python
"""Webapp form endpoints — GET + PUT contact form data."""

from __future__ import annotations

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import (
    FormResponse,
    FormUpdateRequest,
    TelegramUser,
)
from call_bot.errors import AccessDeniedError, ContactNotFoundError, PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import FormReader, FormWriter

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)


@router.get("/form/{contact_id}", response_model=FormResponse)
async def get_form(
    contact_id: int,
    user: TelegramUser = Depends(get_telegram_user),
    form_reader: FromDishka[FormReader] = ...,  # type: ignore[assignment]
):
    """Return contact form data for editing.

    Service returns FormData (frozen dataclass).
    FastAPI converts to FormResponse via from_attributes=True.
    """
    try:
        return await form_reader.get_form(contact_id, telegram_id=user.id)
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None


@router.put("/form/{contact_id}")
async def update_form(
    contact_id: int,
    body: FormUpdateRequest,
    user: TelegramUser = Depends(get_telegram_user),
    form_writer: FromDishka[FormWriter] = ...,  # type: ignore[assignment]
) -> dict[str, bool]:
    """Update contact form data."""
    phone_updates = [
        PhoneUpdate(
            phone=p.phone, country_code=p.country_code, is_primary=p.is_primary,
            has_telegram=p.has_telegram, telegram_username=p.telegram_username,
            has_whatsapp=p.has_whatsapp,
        )
        for p in body.phones
    ]
    try:
        await form_writer.update_form(
            contact_id,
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
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None

    logger.info("form_saved", contact_id=contact_id, user_id=user.id)
    return {"ok": True}
```

- [ ] **Step 3: Commit**

```bash
git add call_bot/api/routes/webapp/
git commit -m "feat: add GET/PUT /api/webapp/form/{contact_id} endpoints"
```

---

### Task 9: DI providers + api_main integration

**Files:**
- Create: `call_bot/providers/contact_phone.py`
- Create: `call_bot/providers/contact_form.py`
- Modify: `api_main.py`

- [ ] **Step 1: Create ContactPhoneProvider**

```python
"""Contact phone DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.protocols import ContactPhoneReader, ContactPhoneWriter
from supabase import AsyncClient


class ContactPhoneProvider(Provider):
    """ContactPhoneRepository at REQUEST scope."""

    @provide(scope=Scope.REQUEST)
    def phone_repo(
        self, client: AsyncClient
    ) -> AnyOf[ContactPhoneRepository, ContactPhoneReader, ContactPhoneWriter]:
        return ContactPhoneRepository(client)
```

- [ ] **Step 2: Create ContactFormProvider**

```python
"""Contact form DI provider — service + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import (
    ContactByIdReader,
    ContactFieldUpdater,
    ContactPhoneReader,
    ContactPhoneWriter,
)
from call_bot.services.contact_form_service import ContactFormService
from call_bot.services.protocols import FormReader, FormWriter


class ContactFormProvider(Provider):
    """ContactFormService at REQUEST scope."""

    @provide(scope=Scope.REQUEST)
    def form_service(
        self,
        contact_reader: ContactByIdReader,
        field_updater: ContactFieldUpdater,
        phone_reader: ContactPhoneReader,
        phone_writer: ContactPhoneWriter,
    ) -> AnyOf[ContactFormService, FormReader, FormWriter]:
        return ContactFormService(
            contact_reader=contact_reader,
            field_updater=field_updater,
            phone_reader=phone_reader,
            phone_writer=phone_writer,
        )
```

- [ ] **Step 3: Update api_main.py**

Add imports:

```python
from call_bot.api.routes.webapp import router as webapp_router
from call_bot.providers.contact_form import ContactFormProvider
from call_bot.providers.contact_phone import ContactPhoneProvider
```

In `create_app()`, add the webapp router:

```python
    # Webapp API routes (Mini App)
    app.include_router(webapp_router)
```

In the container, add the new providers:

```python
    container = make_async_container(
        *get_libs_providers(),
        CallStateProvider(),
        TraineeSessionProvider(),
        ContactProvider(),
        TraineeCardProvider(),
        ContactPhoneProvider(),
        ContactFormProvider(),
        FastapiProvider(),
    )
```

- [ ] **Step 4: Commit**

```bash
git add call_bot/providers/contact_phone.py call_bot/providers/contact_form.py api_main.py
git commit -m "feat: wire webapp DI providers + add webapp router to api_main"
```

---

### Task 10: API endpoint tests

**Files:**
- Create: `tests/call_bot/api/webapp/test_form.py`

- [ ] **Step 1: Write endpoint tests**

```python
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
from call_bot.errors import AccessDeniedError, ContactNotFoundError, PhoneValidationError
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

    def __init__(self, reader: AsyncMock, writer: AsyncMock, settings: Settings) -> None:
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
```

- [ ] **Step 2: Run tests**

Run: `pytest tests/call_bot/api/webapp/test_form.py -v`
Expected: PASS — all tests

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/api/webapp/test_form.py
git commit -m "test: add webapp form endpoint tests (auth, GET, PUT, errors)"
```

---

### Task 11: Spec and rules updates

**Files:**
- Create: `docs/call/system/contact-phones.md`
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/database.md`
- Modify: `.claude/rules/dependency-injection.md`

- [ ] **Step 1: Create contact-phones spec**

`docs/call/system/contact-phones.md`:

```markdown
# Contact Phones
## Table: call_bot.contact_phones
| Column | Type | Default | Description |
|--------|------|---------|-------------|
| id | bigint (identity) | auto | Primary key |
| contact_id | bigint | — | FK → contacts(id) ON DELETE CASCADE |
| phone | text | — | Full international format: +998901234567 |
| country_code | text | 'UZ' | ISO 3166 alpha-2: UZ, KZ, UA, MD, RU, TR, KG |
| is_primary | boolean | false | Primary phone used for Unitalk directCall |
| has_telegram | boolean | false | Phone has Telegram account |
| telegram_username | text | null | Without @, 5-32 chars |
| has_whatsapp | boolean | false | Phone has WhatsApp |
| created_at | timestamptz | now() | Row creation time |
## Rules
- Max 5 phones per contact (trigger enforced)
- Exactly one is_primary=true per contact (app-level validation)
- phone stored in full international format with country code prefix
- country_code is ISO 3166 alpha-2 (not phone prefix) to disambiguate +7 (RU vs KZ)
## Indexes
- `idx_contact_phones_contact_id` on contact_id (FK queries)
## Trash
`contact_phones_trash` — same schema, FK → contacts_trash. Populated by `move_to_trash` RPC.
## Migration
Phase 75a copied `contacts.phone` → primary row in `contact_phones`. `contacts.phone` NOT dropped (Phase 75b handles bot code migration).
```

- [ ] **Step 2: Update project-structure.md**

Add to the file map under `call_bot/`:

```
  models/contact_phone.py          # ContactPhone(BaseModel, frozen) — contact_phones table
  repositories/contact_phone_repo.py # ContactPhoneRepository — CRUD for contact_phones
  services/contact_form_service.py # ContactFormService — webapp form get_form + update_form
  providers/contact_phone.py       # ContactPhoneProvider (REQUEST: repo → ContactPhoneReader + ContactPhoneWriter)
  providers/contact_form.py        # ContactFormProvider (REQUEST: service → FormReader + FormWriter)
  api/
    routes/
      webapp/
        __init__.py                # Webapp router assembly — prefix /api/webapp
        auth.py                    # validate_init_data() + get_telegram_user dependency
        schemas.py                 # TelegramUser, FormResponse, FormUpdateRequest, PhoneInput, PhoneResponse
        form.py                    # GET + PUT /api/webapp/form/{contact_id}
```

Add to tests:

```
  call_bot/
    api/
      webapp/                      # Webapp endpoint tests
        test_auth.py               # initData HMAC validation tests
        test_schemas.py            # Schema validation tests
        test_form.py               # GET/PUT endpoint integration tests
    services/
      test_contact_form_service.py # Form service unit tests (mocked repos)
    repositories/
      test_contact_phone_repo.py   # Phone repo DB tests
```

- [ ] **Step 3: Update database.md**

Add to the data types section:

```
- `contact_phones` table — multi-phone support for contacts. country_code stores ISO 3166 alpha-2 (UZ, RU, KZ, etc.). Max 5 per contact (trigger). Atomic replace via `replace_contact_phones` RPC
```

- [ ] **Step 4: Update dependency-injection.md**

Add:

```
15. **ContactPhoneProvider** — REQUEST scope: `ContactPhoneRepository` → `AnyOf[ContactPhoneReader, ContactPhoneWriter]`. Supabase CRUD for contact_phones table
16. **ContactFormProvider** — REQUEST scope: `ContactFormService` → `AnyOf[FormReader, FormWriter]`. 4 deps: ContactByIdReader, ContactFieldUpdater, ContactPhoneReader, ContactPhoneWriter
```

Update api_main.py provider list to include `ContactPhoneProvider`, `ContactFormProvider`.

- [ ] **Step 5: Commit**

```bash
git add docs/call/system/contact-phones.md .claude/rules/project-structure.md \
  .claude/rules/database.md .claude/rules/dependency-injection.md
git commit -m "docs: add contact-phones spec, update rules for Phase 75a"
```

---

## Self-Review Checklist

**Spec coverage:**
- [x] DB migration (contact_phones + trash) — Task 1
- [x] ContactPhone model — Task 2
- [x] Phone repository — Task 3
- [x] initData auth (HMAC-SHA-256) — Task 5
- [x] Access check (assigned_to == telegram_id) — Task 7 service
- [x] API file structure (webapp/) — Task 5, 8
- [x] GET /api/webapp/form/{contact_id} — Task 8
- [x] PUT /api/webapp/form/{contact_id} — Task 8
- [x] Error responses (401, 403, 404, 422) — Tasks 7, 8
- [x] Tests — Tasks 2-7, 10
- [x] Name Title Case on save — Task 7
- [x] Phone validation (phonenumbers) — Task 7
- [x] contacts.phone NOT dropped (Phase 75b) — noted in architecture

**Placeholder scan:** None found.

**Type consistency:** `FormResponse`, `FormUpdateRequest`, `PhoneInput`, `PhoneResponse`, `TelegramUser`, `ContactPhone`, `ContactFormService`, `PhoneValidationError`, `AccessDeniedError` — all consistent across tasks.

**Decision: contacts.phone column:** Kept intact. Phase 75b will update bot code to use contact_phones and drop the column. During Phase 75a, bot continues reading contacts.phone. API exclusively uses contact_phones.
