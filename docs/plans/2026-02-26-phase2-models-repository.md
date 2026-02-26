# Phase 2: Models + Repository — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create Contact Pydantic model, repository protocols (ContactReader/ContactWriter), and ContactRepository with Supabase integration.

**Architecture:** Layered — Repository is a thin Supabase wrapper returning frozen Pydantic models. Protocols define interfaces for dependency inversion (services depend on protocols, not concrete repos). TDD throughout.

**Tech Stack:** Pydantic v2 (BaseModel, ConfigDict), supabase-py AsyncClient, pytest-asyncio, Hypothesis

**Key files to read before starting:**
- `call_bot/errors.py` — ContactNotFoundError used by repository
- `call_bot/common/constants.py` — DB_SCHEMA constant
- `db/migrations/001_initial.sql` — contacts table schema (field names, types, constraints)
- `tests/conftest.py` — existing fixtures (supabase, cleanup_db, create_test_contact)
- `tests/strategies.py` — existing Hypothesis strategies

---

## Task 1: Contact Pydantic Model

**Files:**
- Create: `call_bot/models/__init__.py`
- Create: `call_bot/models/contact.py`
- Create: `tests/models/__init__.py`
- Create: `tests/models/test_contact.py`

### Step 1: Write failing tests

```python
# tests/models/__init__.py
# (empty)
```

```python
# tests/models/test_contact.py
"""Tests for Contact Pydantic model."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from call_bot.models.contact import Contact

_NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)


def _make_contact(**overrides: object) -> Contact:
    """Create a Contact with sensible defaults. Override any field."""
    defaults: dict[str, object] = {
        "id": 1,
        "phone": "+79001234567",
        "name": None,
        "city": None,
        "age": None,
        "height": None,
        "weight": None,
        "children_count": None,
        "has_cesarean": None,
        "blood_type": None,
        "source": None,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestContactCreation:
    def test_minimal_fields(self) -> None:
        """Contact requires only id, phone, created_at, updated_at."""
        contact = _make_contact()
        assert contact.id == 1
        assert contact.phone == "+79001234567"
        assert contact.created_at == _NOW
        assert contact.updated_at == _NOW

    def test_all_fields(self) -> None:
        """Contact can hold all optional fields."""
        contact = _make_contact(
            name="Ivanova Anna",
            city="Moscow",
            age=28,
            height=170,
            weight=60,
            children_count=1,
            has_cesarean=False,
            blood_type="II+",
            source="manual",
        )
        assert contact.name == "Ivanova Anna"
        assert contact.city == "Moscow"
        assert contact.age == 28
        assert contact.height == 170
        assert contact.weight == 60
        assert contact.children_count == 1
        assert contact.has_cesarean is False
        assert contact.blood_type == "II+"
        assert contact.source == "manual"

    def test_optional_fields_default_none(self) -> None:
        """All optional fields default to None."""
        contact = _make_contact()
        assert contact.name is None
        assert contact.city is None
        assert contact.age is None
        assert contact.height is None
        assert contact.weight is None
        assert contact.children_count is None
        assert contact.has_cesarean is None
        assert contact.blood_type is None
        assert contact.source is None


class TestContactFrozen:
    def test_cannot_modify_field(self) -> None:
        """Frozen model rejects field assignment."""
        contact = _make_contact()
        with pytest.raises(ValidationError):
            contact.phone = "+70000000000"  # type: ignore[misc]

    def test_cannot_modify_optional_field(self) -> None:
        """Frozen model rejects optional field assignment too."""
        contact = _make_contact(name="Test")
        with pytest.raises(ValidationError):
            contact.name = "Changed"  # type: ignore[misc]


class TestContactValidation:
    def test_missing_required_field_raises(self) -> None:
        """Missing phone raises ValidationError."""
        with pytest.raises(ValidationError):
            Contact.model_validate({"id": 1, "created_at": _NOW, "updated_at": _NOW})

    def test_wrong_type_raises(self) -> None:
        """Wrong type for id raises ValidationError."""
        with pytest.raises(ValidationError):
            _make_contact(id="not_an_int")  # type: ignore[arg-type]

    def test_parses_iso_datetime_string(self) -> None:
        """Pydantic parses ISO datetime strings from Supabase responses."""
        contact = _make_contact(
            created_at="2026-01-15T12:00:00+00:00",
            updated_at="2026-01-15T12:00:00+00:00",
        )
        assert contact.created_at == _NOW
        assert contact.updated_at == _NOW


class TestContactRoundtrip:
    def test_model_dump_roundtrip(self) -> None:
        """Contact survives dict → model → dict roundtrip."""
        contact = _make_contact(name="Anna", age=28)
        data = contact.model_dump()
        restored = Contact.model_validate(data)
        assert restored == contact

    def test_model_dump_mode_json(self) -> None:
        """model_dump(mode='json') produces JSON-serializable dict."""
        contact = _make_contact()
        data = contact.model_dump(mode="json")
        assert isinstance(data["created_at"], str)
```

### Step 2: Run tests — expect FAIL

Run: `pytest tests/models/test_contact.py -v`
Expected: `ModuleNotFoundError: No module named 'call_bot.models'`

### Step 3: Implement Contact model

```python
# call_bot/models/__init__.py
# (empty)
```

```python
# call_bot/models/contact.py
"""Contact model — represents a row in call_bot.contacts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Contact(BaseModel):
    """Frozen Pydantic model for a contact record.

    All optional fields default to None — filled when data is available.
    Timestamps are auto-managed by the database.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    phone: str
    name: str | None = None
    city: str | None = None
    age: int | None = None
    height: int | None = None
    weight: int | None = None
    children_count: int | None = None
    has_cesarean: bool | None = None
    blood_type: str | None = None
    source: str | None = None
    created_at: datetime
    updated_at: datetime
```

### Step 4: Run tests — expect PASS

Run: `pytest tests/models/test_contact.py -v`
Expected: all 10 tests PASS

### Step 5: Add Hypothesis strategies + property tests

Update `tests/strategies.py` — add Contact-related strategies:

```python
# Append to existing tests/strategies.py:
from datetime import timezone

from hypothesis import strategies as st

# Contact field strategies
phones = st.from_regex(r"\+7\d{10}", fullmatch=True)
names = st.text(min_size=1, max_size=100) | st.none()
cities = st.text(min_size=1, max_size=100) | st.none()
ages = st.integers(min_value=18, max_value=60) | st.none()
heights = st.integers(min_value=140, max_value=200) | st.none()
weights = st.integers(min_value=40, max_value=150) | st.none()
children_counts = st.integers(min_value=0, max_value=20) | st.none()
booleans_or_none = st.booleans() | st.none()
blood_types = (
    st.sampled_from(["I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-"])
    | st.none()
)
sources = (
    st.sampled_from(["manual", "facebook", "whatsapp", "recommendation"])
    | st.none()
)
aware_datetimes = st.datetimes(
    min_value=datetime(2020, 1, 1),
    max_value=datetime(2030, 1, 1),
    timezones=st.just(timezone.utc),
)
```

Create `tests/models/test_contact_hypothesis.py`:

```python
"""Hypothesis property-based tests for Contact model."""

from hypothesis import given, settings

from call_bot.models.contact import Contact
from tests import strategies as st_mod


@settings(max_examples=50)
@given(
    id=st_mod.contact_ids,
    phone=st_mod.phones,
    name=st_mod.names,
    city=st_mod.cities,
    age=st_mod.ages,
    height=st_mod.heights,
    weight=st_mod.weights,
    children_count=st_mod.children_counts,
    has_cesarean=st_mod.booleans_or_none,
    blood_type=st_mod.blood_types,
    source=st_mod.sources,
    created_at=st_mod.aware_datetimes,
    updated_at=st_mod.aware_datetimes,
)
def test_contact_roundtrip(
    id: int,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    has_cesarean: bool | None,
    blood_type: str | None,
    source: str | None,
    created_at: object,
    updated_at: object,
) -> None:
    """Contact survives model_dump → model_validate roundtrip for any valid input."""
    contact = Contact(
        id=id,
        phone=phone,
        name=name,
        city=city,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        has_cesarean=has_cesarean,
        blood_type=blood_type,
        source=source,
        created_at=created_at,  # type: ignore[arg-type]
        updated_at=updated_at,  # type: ignore[arg-type]
    )
    restored = Contact.model_validate(contact.model_dump())
    assert restored == contact


@settings(max_examples=50)
@given(phone=st_mod.phones, created_at=st_mod.aware_datetimes)
def test_contact_minimal_always_valid(
    phone: str, created_at: object
) -> None:
    """Contact with only required fields is always valid."""
    contact = Contact(
        id=1,
        phone=phone,
        created_at=created_at,  # type: ignore[arg-type]
        updated_at=created_at,  # type: ignore[arg-type]
    )
    assert contact.phone == phone
    assert contact.name is None
```

### Step 6: Run all model tests

Run: `pytest tests/models/ -v`
Expected: all 12 tests PASS

### Step 7: Commit

```bash
git add call_bot/models/ tests/models/ tests/strategies.py
git commit -m "feat: add Contact Pydantic model with unit + hypothesis tests"
```

---

## Task 2: Protocols (ContactReader, ContactWriter)

**Files:**
- Create: `call_bot/services/__init__.py`
- Create: `call_bot/services/protocols.py`

No tests — protocols are type-only interfaces. Conformance is verified in Task 3 via `isinstance` checks with `@runtime_checkable`.

### Step 1: Create protocols

```python
# call_bot/services/__init__.py
# (empty)
```

```python
# call_bot/services/protocols.py
"""Repository protocol interfaces for dependency inversion.

Services depend on these protocols, not concrete repository classes.
"""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact


@runtime_checkable
class ContactReader(Protocol):
    """Read-only access to contacts."""

    async def get_by_id(self, contact_id: int) -> Contact:
        """Get a single contact by ID.

        Raises ContactNotFoundError if not found.
        """
        ...

    async def get_batch(self, count: int) -> list[Contact]:
        """Get up to `count` contacts ordered by ID."""
        ...

    async def get_by_phone(self, phone: str) -> Contact | None:
        """Find contact by phone number. Returns None if not found."""
        ...


@runtime_checkable
class ContactWriter(Protocol):
    """Write access to contacts."""

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int:
        """Insert multiple contacts. Returns count of inserted rows."""
        ...

    async def update(self, contact_id: int, fields: dict[str, Any]) -> Contact:
        """Update contact fields by ID. Returns updated contact.

        Raises ContactNotFoundError if not found.
        """
        ...
```

### Step 2: Run mypy to verify protocols type-check

Run: `mypy call_bot/services/protocols.py`
Expected: Success

### Step 3: Commit

```bash
git add call_bot/services/
git commit -m "feat: add ContactReader/ContactWriter protocols"
```

---

## Task 3: ContactRepository + Integration Tests

**Files:**
- Create: `call_bot/repositories/__init__.py`
- Create: `call_bot/repositories/contact_repo.py`
- Create: `tests/repositories/__init__.py`
- Create: `tests/repositories/conftest.py`
- Create: `tests/repositories/test_contact_repo.py`
- Modify: `tests/conftest.py` — update `create_test_contact` to return `Contact`

### Step 1: Write integration tests

```python
# tests/repositories/__init__.py
# (empty)
```

```python
# tests/repositories/conftest.py
"""Repository test fixtures — uses real test Supabase."""

import pytest
import pytest_asyncio
from supabase import AsyncClient

from call_bot.repositories.contact_repo import ContactRepository


@pytest_asyncio.fixture
async def repo(supabase: AsyncClient) -> ContactRepository:
    """Create ContactRepository with test Supabase client."""
    return ContactRepository(supabase)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_db: None) -> None:
    """Auto-apply cleanup_db to all repo tests."""
```

```python
# tests/repositories/test_contact_repo.py
"""Integration tests for ContactRepository against real test Supabase."""

import pytest
from supabase import AsyncClient

from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.services.protocols import ContactReader, ContactWriter
from tests.conftest import create_test_contact


@pytest.mark.asyncio
class TestContactRepositoryProtocols:
    def test_implements_reader(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactReader)

    def test_implements_writer(self, repo: ContactRepository) -> None:
        assert isinstance(repo, ContactWriter)


@pytest.mark.asyncio
class TestGetById:
    async def test_returns_contact(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_contact(supabase, phone="+79001111111")
        contact = await repo.get_by_id(raw.id)
        assert isinstance(contact, Contact)
        assert contact.phone == "+79001111111"
        assert contact.id == raw.id

    async def test_not_found_raises(self, repo: ContactRepository) -> None:
        with pytest.raises(ContactNotFoundError) as exc_info:
            await repo.get_by_id(999999)
        assert exc_info.value.contact_id == 999999


@pytest.mark.asyncio
class TestGetBatch:
    async def test_returns_up_to_count(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        for i in range(3):
            await create_test_contact(supabase, phone=f"+7900200000{i}")
        batch = await repo.get_batch(2)
        assert len(batch) == 2
        assert all(isinstance(c, Contact) for c in batch)

    async def test_returns_ordered_by_id(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        for i in range(3):
            await create_test_contact(supabase, phone=f"+7900300000{i}")
        batch = await repo.get_batch(3)
        ids = [c.id for c in batch]
        assert ids == sorted(ids)

    async def test_empty_table_returns_empty_list(
        self, repo: ContactRepository
    ) -> None:
        batch = await repo.get_batch(10)
        assert batch == []


@pytest.mark.asyncio
class TestGetByPhone:
    async def test_found(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_contact(supabase, phone="+79004444444")
        contact = await repo.get_by_phone("+79004444444")
        assert contact is not None
        assert contact.id == raw.id
        assert contact.phone == "+79004444444"

    async def test_not_found_returns_none(
        self, repo: ContactRepository
    ) -> None:
        result = await repo.get_by_phone("+70000000000")
        assert result is None


@pytest.mark.asyncio
class TestBulkInsert:
    async def test_inserts_multiple_rows(
        self, repo: ContactRepository
    ) -> None:
        rows = [
            {"phone": "+79005555551", "name": "Anna"},
            {"phone": "+79005555552", "name": "Maria"},
            {"phone": "+79005555553"},
        ]
        count = await repo.bulk_insert(rows)
        assert count == 3

    async def test_returns_zero_for_empty_list(
        self, repo: ContactRepository
    ) -> None:
        count = await repo.bulk_insert([])
        assert count == 0


@pytest.mark.asyncio
class TestUpdate:
    async def test_updates_fields(
        self, repo: ContactRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_contact(supabase, phone="+79006666666", name="Old")
        updated = await repo.update(raw.id, {"name": "New", "age": 30})
        assert updated.name == "New"
        assert updated.age == 30
        assert updated.id == raw.id

    async def test_not_found_raises(self, repo: ContactRepository) -> None:
        with pytest.raises(ContactNotFoundError) as exc_info:
            await repo.update(999999, {"name": "Ghost"})
        assert exc_info.value.contact_id == 999999
```

### Step 2: Run tests — expect FAIL

Run: `pytest tests/repositories/test_contact_repo.py -v`
Expected: `ModuleNotFoundError: No module named 'call_bot.repositories'`

### Step 3: Update `tests/conftest.py` — `create_test_contact` returns `Contact`

Change return type and implementation:

```python
# In tests/conftest.py, update create_test_contact:
# - Import Contact at top (after noqa block): from call_bot.models.contact import Contact
# - Change return type from dict[str, Any] to Contact
# - Change return statement from: return dict(response.data[0])
#   to: return Contact.model_validate(response.data[0])
```

Also update `tests/test_db_smoke.py` to use `Contact` attributes instead of dict access:
- `contact["phone"]` → `contact.phone`
- `contact["name"]` → `contact.name`
- `contact["id"]` → `contact.id`

### Step 4: Implement ContactRepository

```python
# call_bot/repositories/__init__.py
# (empty)
```

```python
# call_bot/repositories/contact_repo.py
"""Contact repository — data access layer for call_bot.contacts."""

from typing import Any

from supabase import AsyncClient

from call_bot.common.constants import DB_SCHEMA
from call_bot.errors import ContactNotFoundError
from call_bot.models.contact import Contact


class ContactRepository:
    """Thin Supabase wrapper for contacts table.

    All queries use the call_bot schema. Returns Contact models.
    """

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        """Get contacts table builder with schema set."""
        return self._client.schema(DB_SCHEMA).table("contacts")

    async def get_by_id(self, contact_id: int) -> Contact:
        """Get a single contact by ID.

        Raises ContactNotFoundError if not found.
        """
        response = await self._table().select("*").eq("id", contact_id).execute()
        if not response.data:
            raise ContactNotFoundError(contact_id=contact_id)
        return Contact.model_validate(response.data[0])

    async def get_batch(self, count: int) -> list[Contact]:
        """Get up to `count` contacts ordered by ID (ascending)."""
        response = (
            await self._table().select("*").order("id").limit(count).execute()
        )
        return [Contact.model_validate(row) for row in response.data]

    async def get_by_phone(self, phone: str) -> Contact | None:
        """Find contact by phone number. Returns None if not found."""
        response = await self._table().select("*").eq("phone", phone).execute()
        if not response.data:
            return None
        return Contact.model_validate(response.data[0])

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int:
        """Insert multiple contacts. Returns count of inserted rows."""
        if not rows:
            return 0
        response = await self._table().insert(rows).execute()
        return len(response.data)

    async def update(self, contact_id: int, fields: dict[str, Any]) -> Contact:
        """Update contact fields by ID. Returns updated contact.

        Raises ContactNotFoundError if not found.
        """
        response = (
            await self._table().update(fields).eq("id", contact_id).execute()
        )
        if not response.data:
            raise ContactNotFoundError(contact_id=contact_id)
        return Contact.model_validate(response.data[0])
```

### Step 5: Run integration tests

Run: `pytest tests/repositories/test_contact_repo.py -v`
Expected: all 12 tests PASS

### Step 6: Run full test suite

Run: `pytest -v`
Expected: all tests PASS (models + repos + existing)

### Step 7: Commit

```bash
git add call_bot/repositories/ tests/repositories/ tests/conftest.py tests/test_db_smoke.py
git commit -m "feat: add ContactRepository with integration tests"
```

---

## Task 4: Post-Work Command Sequence

After all code is written and tests pass, run the mandatory sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — verify all tests pass
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
