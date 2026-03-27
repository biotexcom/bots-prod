# Phase V2: Repositories + Visa Calculator — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create all visa_bot repositories (7 tables) and the visa calculator — pure-function service that computes visa status using the 90/180 sliding window algorithm for UA/MD/UZ.

**Architecture:** Repositories follow call_bot pattern: `__slots__`, `_table()` helper, `@stamina.retry` on all methods, return frozen Pydantic models. Calculator is a stateless module with pure functions — takes model data as input, returns frozen dataclass result. No DB access in calculator.

**Tech Stack:** Python 3.13, Supabase AsyncClient, stamina, Pydantic v2, pytest-asyncio (auto mode), Hypothesis

**Spec sources:** `docs/visa/database.md` (tables + calculation rules), `docs/visa/girls/cards-ukraine.md` (9 UA flows), `docs/visa/girls/cards-moldova.md` (2 MD flows), `docs/visa/girls/cards-uzbekistan.md` (2 UZ flows)

---

## File Map

### New files

| File | Responsibility |
|------|---------------|
| `visa_bot/models/blacklist.py` | `Blacklist(BaseModel, frozen)` |
| `visa_bot/models/post_birth.py` | `PostBirthRecord` + `PostBirthPhone` (BaseModel, frozen) |
| `visa_bot/models/visa_result.py` | `VisaResult(frozen dataclass)` + `VisaStatusType(StrEnum)` |
| `visa_bot/repositories/__init__.py` | Package marker |
| `visa_bot/repositories/protocols.py` | ISP protocols for all repos |
| `visa_bot/repositories/girl_repo.py` | GirlRepository — visa_bot.girls |
| `visa_bot/repositories/passport_repo.py` | PassportRepository — visa_bot.passports |
| `visa_bot/repositories/stay_repo.py` | StayRepository — visa_bot.stays |
| `visa_bot/repositories/extension_repo.py` | ExtensionRepository — visa_bot.extensions |
| `visa_bot/repositories/program_repo.py` | ProgramRepository — visa_bot.programs |
| `visa_bot/repositories/blacklist_repo.py` | BlacklistRepository — visa_bot.blacklist |
| `visa_bot/repositories/post_birth_repo.py` | PostBirthRepository — visa_bot.post_birth_records + phones |
| `visa_bot/services/__init__.py` | Package marker |
| `visa_bot/services/visa_calculator.py` | `calculate()` — 90/180 sliding window, all statuses |
| `tests/visa_bot/models/test_blacklist.py` | Blacklist model tests |
| `tests/visa_bot/models/test_post_birth.py` | PostBirth model tests |
| `tests/visa_bot/models/test_visa_result.py` | VisaResult tests |
| `tests/visa_bot/repositories/__init__.py` | Test package marker |
| `tests/visa_bot/repositories/conftest.py` | DB fixtures, cleanup, test data helpers |
| `tests/visa_bot/repositories/test_girl_repo.py` | Girl repo integration tests |
| `tests/visa_bot/repositories/test_passport_repo.py` | Passport repo tests |
| `tests/visa_bot/repositories/test_stay_repo.py` | Stay repo tests |
| `tests/visa_bot/repositories/test_extension_repo.py` | Extension repo tests |
| `tests/visa_bot/repositories/test_program_repo.py` | Program repo tests |
| `tests/visa_bot/repositories/test_blacklist_repo.py` | Blacklist repo tests |
| `tests/visa_bot/repositories/test_post_birth_repo.py` | PostBirth repo tests |
| `tests/visa_bot/services/__init__.py` | Test package marker |
| `tests/visa_bot/services/test_visa_calculator.py` | Calculator unit tests — all flows |

### Modified files

| File | Change |
|------|--------|
| `visa_bot/errors.py` | Add `PassportNotFoundError` |
| `tests/visa_bot/conftest.py` | Add DB cleanup + test data factories |
| `db/migrations/visa_bot/001_initial.sql` | Remove `can_return`, `no_return_reason` from girls table |
| `visa_bot/models/girl.py` | Remove `can_return`, `no_return_reason` fields |
| `tests/visa_bot/models/test_girl.py` | Remove tests for removed fields |
| `docs/visa/database.md` | Remove `can_return`, `no_return_reason` from girls schema |
| `docs/visa/actions/archive.md` | Update re-add logic to read from `post_birth_records` |

---

## Task 0: Remove `can_return` + `no_return_reason` from girls

These fields are duplicated between `girls` and `post_birth_records`. The source of truth is `post_birth_records` (filled during "Родила" 7-step flow). `girls.can_return` was never actually populated by any flow — spec bug. Re-add logic (V4b) will query `post_birth_records` directly.

**Files:**
- Modify: `db/migrations/visa_bot/001_initial.sql`
- Modify: `visa_bot/models/girl.py`
- Modify: `tests/visa_bot/models/test_girl.py`
- Modify: `docs/visa/database.md`
- Modify: `docs/visa/actions/archive.md`

- [ ] **Step 1: Remove from SQL migration**

In `db/migrations/visa_bot/001_initial.sql`, remove from CREATE TABLE girls:
```diff
     available_from   date,
-    can_return       boolean,
-    no_return_reason text,
     created_at      timestamptz NOT NULL DEFAULT now()
```

- [ ] **Step 2: Remove from Girl model**

In `visa_bot/models/girl.py`, remove:
```diff
     available_from: date | None = None
-    can_return: bool | None = None
-    no_return_reason: str | None = None
     created_at: datetime
```

- [ ] **Step 3: Update Girl tests**

In `tests/visa_bot/models/test_girl.py`:
- Remove `assert girl.can_return is None` and `assert girl.no_return_reason is None` from `test_defaults_for_nullable_fields`
- Remove `can_return=True, no_return_reason=None,` from `test_all_fields`

- [ ] **Step 4: Update database.md spec**

In `docs/visa/database.md`, remove from girls schema:
```diff
 ├ available_from: date (nullable) — только для paused
-├ can_return: boolean (nullable) — null для active
-├ no_return_reason: text (nullable) — причина если can_return = false
 ├ created_at: timestamptz
```

- [ ] **Step 5: Update archive.md spec**

In `docs/visa/actions/archive.md`, replace re-add logic:
```diff
-- **completed, can_return = true** → "Да, это она" → активируем
-- **completed, can_return = false** → "⚠️ Не может вернуться: {причина}"
+- **completed** → смотрим последний `post_birth_records`:
+  - нет записи (не рожала) → активируем
+  - `can_return = true` → активируем
+  - `can_return = false` → "⚠️ Не может вернуться: {post_birth_records.no_return_reason}"
```

Remove `can_return` and `no_return_reason` from girls field list in the БД section.

- [ ] **Step 6: Run tests**

Run: `pytest tests/visa_bot/ -v`
Expected: ALL PASS

- [ ] **Step 7: Commit**

```bash
git add db/migrations/visa_bot/001_initial.sql visa_bot/models/girl.py tests/visa_bot/models/test_girl.py docs/visa/database.md docs/visa/actions/archive.md
git commit -m "refactor(visa): remove can_return + no_return_reason from girls — data lives in post_birth_records"
```

---

## Task 1: Blacklist + PostBirth models

**Files:**
- Create: `visa_bot/models/blacklist.py`
- Create: `visa_bot/models/post_birth.py`
- Create: `tests/visa_bot/models/test_blacklist.py`
- Create: `tests/visa_bot/models/test_post_birth.py`

- [ ] **Step 1: Write failing Blacklist tests**

Create `tests/visa_bot/models/test_blacklist.py`:

```python
"""Tests for Blacklist model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.blacklist import Blacklist

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_blacklist(**overrides) -> Blacklist:
    defaults = {
        "id": UUID("eeeeeeee-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "reason": "Нарушение условий",
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Blacklist.model_validate(defaults)


class TestBlacklistCreation:
    def test_minimal_fields(self) -> None:
        bl = _make_blacklist()
        assert bl.reason == "Нарушение условий"

    def test_defaults(self) -> None:
        bl = _make_blacklist()
        assert bl.removed_at is None
        assert bl.remove_reason is None

    def test_removed(self) -> None:
        bl = _make_blacklist(
            removed_at=date(2026, 3, 20),
            remove_reason="Ошибка",
        )
        assert bl.removed_at == date(2026, 3, 20)


class TestBlacklistFrozen:
    def test_immutable(self) -> None:
        bl = _make_blacklist()
        with pytest.raises(ValidationError):
            bl.reason = "Другое"
```

- [ ] **Step 2: Write failing PostBirth tests**

Create `tests/visa_bot/models/test_post_birth.py`:

```python
"""Tests for PostBirthRecord and PostBirthPhone models."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_post_birth(**overrides) -> PostBirthRecord:
    defaults = {
        "id": UUID("ffffffff-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "program_id": UUID("dddddddd-1111-2222-3333-444444444444"),
        "birth_date": date(2026, 8, 15),
        "cesarean": False,
        "can_return": True,
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return PostBirthRecord.model_validate(defaults)


class TestPostBirthRecord:
    def test_minimal_fields(self) -> None:
        pb = _make_post_birth()
        assert pb.birth_date == date(2026, 8, 15)
        assert pb.cesarean is False
        assert pb.can_return is True

    def test_defaults(self) -> None:
        pb = _make_post_birth()
        assert pb.available_from is None
        assert pb.no_return_reason is None

    def test_cannot_return(self) -> None:
        pb = _make_post_birth(
            can_return=False,
            no_return_reason="Здоровье",
        )
        assert pb.can_return is False
        assert pb.no_return_reason == "Здоровье"


class TestPostBirthPhone:
    def test_creation(self) -> None:
        phone = PostBirthPhone.model_validate({
            "id": UUID("11111111-2222-3333-4444-555555555555"),
            "post_birth_id": UUID("ffffffff-1111-2222-3333-444444444444"),
            "phone": "+380501234567",
            "created_at": _NOW,
        })
        assert phone.phone == "+380501234567"

    def test_frozen(self) -> None:
        phone = PostBirthPhone.model_validate({
            "id": UUID("11111111-2222-3333-4444-555555555555"),
            "post_birth_id": UUID("ffffffff-1111-2222-3333-444444444444"),
            "phone": "+380501234567",
            "created_at": _NOW,
        })
        with pytest.raises(ValidationError):
            phone.phone = "other"
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/visa_bot/models/test_blacklist.py tests/visa_bot/models/test_post_birth.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 4: Create Blacklist model**

Create `visa_bot/models/blacklist.py`:

```python
"""Blacklist model — represents a row in visa_bot.blacklist."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Blacklist(BaseModel):
    """Frozen Pydantic model for a blacklist record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    reason: str
    removed_at: date | None = None
    remove_reason: str | None = None
    created_at: datetime
```

- [ ] **Step 5: Create PostBirth models**

Create `visa_bot/models/post_birth.py`:

```python
"""PostBirth models — visa_bot.post_birth_records + post_birth_phones."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PostBirthRecord(BaseModel):
    """Frozen Pydantic model for a post-birth record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    program_id: UUID
    birth_date: date
    cesarean: bool
    can_return: bool
    available_from: date | None = None
    no_return_reason: str | None = None
    created_at: datetime


class PostBirthPhone(BaseModel):
    """Frozen Pydantic model for a post-birth phone number."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    post_birth_id: UUID
    phone: str
    created_at: datetime
```

- [ ] **Step 6: Run tests**

Run: `pytest tests/visa_bot/models/ -v`
Expected: ALL PASS

- [ ] **Step 7: Commit**

```bash
git add visa_bot/models/blacklist.py visa_bot/models/post_birth.py tests/visa_bot/models/test_blacklist.py tests/visa_bot/models/test_post_birth.py
git commit -m "feat(visa): add Blacklist + PostBirth models"
```

---

## Task 2: Test infrastructure — DB fixtures

**Files:**
- Modify: `tests/visa_bot/conftest.py`
- Create: `tests/visa_bot/repositories/__init__.py`
- Create: `tests/visa_bot/repositories/conftest.py`

- [ ] **Step 1: Create test data helpers in visa_bot conftest**

Update `tests/visa_bot/conftest.py`:

```python
"""visa_bot test fixtures and data factories."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

import pytest_asyncio

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.blacklist import Blacklist
from visa_bot.models.extension import Extension
from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport
from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord
from visa_bot.models.program import Program
from visa_bot.models.stay import Stay
from supabase import AsyncClient


async def delete_all_visa(supabase: AsyncClient) -> None:
    """Delete all visa_bot data. Girls CASCADE deletes everything."""
    await supabase.schema(DB_SCHEMA).table("girls").delete().neq(
        "id", "00000000-0000-0000-0000-000000000000"
    ).execute()


async def create_test_girl(
    supabase: AsyncClient,
    *,
    first_name: str = "Тест",
    last_name: str = "Тестова",
    patronymic: str | None = None,
    date_of_birth: date = date(1995, 5, 15),
    current_country: str = "ua",
    status: str = "active",
) -> Girl:
    """Create a test girl in visa_bot.girls."""
    data: dict[str, Any] = {
        "first_name": first_name,
        "last_name": last_name,
        "date_of_birth": date_of_birth.isoformat(),
        "current_country": current_country,
        "status": status,
    }
    if patronymic:
        data["patronymic"] = patronymic
    response = await supabase.schema(DB_SCHEMA).table("girls").insert(data).execute()
    return Girl.model_validate(response.data[0])


async def create_test_passport(
    supabase: AsyncClient,
    girl_id: UUID,
    *,
    passport_number: str = "FE123456",
    full_name: str = "TEST TESTOVA",
    valid_until: date = date(2030, 12, 31),
    is_current: bool = True,
) -> Passport:
    """Create a test passport in visa_bot.passports."""
    data = {
        "girl_id": str(girl_id),
        "passport_number": passport_number,
        "full_name": full_name,
        "valid_until": valid_until.isoformat(),
        "is_current": is_current,
    }
    response = await supabase.schema(DB_SCHEMA).table("passports").insert(data).execute()
    return Passport.model_validate(response.data[0])


async def create_test_stay(
    supabase: AsyncClient,
    girl_id: UUID,
    passport_id: UUID,
    *,
    country: str = "ua",
    entry_date: date = date(2026, 1, 15),
    exit_date: date | None = None,
    source: str = "manual",
) -> Stay:
    """Create a test stay in visa_bot.stays."""
    data: dict[str, Any] = {
        "girl_id": str(girl_id),
        "passport_id": str(passport_id),
        "country": country,
        "entry_date": entry_date.isoformat(),
        "source": source,
    }
    if exit_date:
        data["exit_date"] = exit_date.isoformat()
    response = await supabase.schema(DB_SCHEMA).table("stays").insert(data).execute()
    return Stay.model_validate(response.data[0])


async def create_test_extension(
    supabase: AsyncClient,
    girl_id: UUID,
    passport_id: UUID,
    *,
    country: str = "ua",
    type_: str = "dms_extension",
    end_date: date = date(2026, 6, 15),
) -> Extension:
    """Create a test extension in visa_bot.extensions."""
    data = {
        "girl_id": str(girl_id),
        "passport_id": str(passport_id),
        "country": country,
        "type": type_,
        "end_date": end_date.isoformat(),
    }
    response = await supabase.schema(DB_SCHEMA).table("extensions").insert(data).execute()
    return Extension.model_validate(response.data[0])


async def create_test_program(
    supabase: AsyncClient,
    girl_id: UUID,
    *,
    program_number: int = 1,
    status: str = "active",
) -> Program:
    """Create a test program in visa_bot.programs."""
    data = {
        "girl_id": str(girl_id),
        "program_number": program_number,
        "status": status,
    }
    response = await supabase.schema(DB_SCHEMA).table("programs").insert(data).execute()
    return Program.model_validate(response.data[0])
```

- [ ] **Step 2: Create repository test conftest**

Create `tests/visa_bot/repositories/__init__.py`: empty

Create `tests/visa_bot/repositories/conftest.py`:

```python
"""Repository test fixtures — uses real test Supabase."""

import pytest
import pytest_asyncio

from supabase import AsyncClient
from tests.visa_bot.conftest import delete_all_visa

pytestmark = pytest.mark.xdist_group("db")


@pytest_asyncio.fixture
async def cleanup_visa_db(supabase: AsyncClient) -> None:
    """Clean all visa_bot test data before and after each test."""
    await delete_all_visa(supabase)
    yield  # type: ignore[misc]
    await delete_all_visa(supabase)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_visa_db: None) -> None:
    """Auto-apply cleanup to all repo tests."""
```

- [ ] **Step 3: Verify cleanup works**

Run: `python -c "from tests.visa_bot.conftest import delete_all_visa; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add tests/visa_bot/conftest.py tests/visa_bot/repositories/
git commit -m "feat(visa): add test infrastructure — DB fixtures, cleanup, data factories"
```

---

## Task 3: Repository protocols

**Files:**
- Create: `visa_bot/repositories/__init__.py`
- Create: `visa_bot/repositories/protocols.py`
- Modify: `visa_bot/errors.py` (add PassportNotFoundError)

- [ ] **Step 1: Create protocols**

Create `visa_bot/repositories/__init__.py`: empty

Create `visa_bot/repositories/protocols.py`:

```python
"""Repository protocols — ISP-split by consumer use-case."""

from datetime import date
from typing import Any, Protocol, runtime_checkable
from uuid import UUID

from visa_bot.models.blacklist import Blacklist
from visa_bot.models.extension import Extension
from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport
from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord
from visa_bot.models.program import Program
from visa_bot.models.stay import Stay

__all__ = [
    "BlacklistReader",
    "BlacklistWriter",
    "ExtensionReader",
    "ExtensionWriter",
    "GirlByIdReader",
    "GirlListReader",
    "GirlWriter",
    "PassportByNumberReader",
    "PassportCurrentReader",
    "PassportListReader",
    "PassportWriter",
    "PostBirthReader",
    "PostBirthWriter",
    "ProgramListReader",
    "ProgramReader",
    "ProgramWriter",
    "StayListReader",
    "StayWriter",
]


# --- Girl ---


@runtime_checkable
class GirlByIdReader(Protocol):
    """Card, list handlers — fetch single girl."""

    async def get_by_id(self, girl_id: UUID) -> Girl: ...


@runtime_checkable
class GirlListReader(Protocol):
    """Girl list handler — fetch all active girls."""

    async def get_all_active(self) -> list[Girl]: ...


@runtime_checkable
class GirlWriter(Protocol):
    """Add-girl, archive, pause handlers."""

    async def create(self, **fields: Any) -> Girl: ...
    async def update(self, girl_id: UUID, **fields: Any) -> Girl: ...


# --- Passport ---


@runtime_checkable
class PassportCurrentReader(Protocol):
    """Card handler — get current passport."""

    async def get_current(self, girl_id: UUID) -> Passport | None: ...


@runtime_checkable
class PassportListReader(Protocol):
    """Passport change handler — list all passports."""

    async def get_all(self, girl_id: UUID) -> list[Passport]: ...


@runtime_checkable
class PassportWriter(Protocol):
    """Add-girl, passport change handlers."""

    async def create(self, **fields: Any) -> Passport: ...
    async def deactivate_all(self, girl_id: UUID) -> None: ...


@runtime_checkable
class PassportByNumberReader(Protocol):
    """Add-girl duplicate check — find passport by number."""

    async def find_by_number(self, passport_number: str) -> Passport | None: ...


# --- Stay ---


@runtime_checkable
class StayListReader(Protocol):
    """Calculator, card handler — all stays for a girl."""

    async def get_by_girl(self, girl_id: UUID) -> list[Stay]: ...
    async def get_recent(self, girl_id: UUID, *, limit: int = 3) -> list[Stay]: ...


@runtime_checkable
class StayWriter(Protocol):
    """Stamp upload, manual date handlers."""

    async def create(self, **fields: Any) -> Stay: ...
    async def close(self, stay_id: UUID, exit_date: date) -> Stay: ...


# --- Extension ---


@runtime_checkable
class ExtensionReader(Protocol):
    """Calculator — all extensions for a girl."""

    async def get_all(self, girl_id: UUID) -> list[Extension]: ...


@runtime_checkable
class ExtensionWriter(Protocol):
    """Manual date handler — add extension."""

    async def create(self, **fields: Any) -> Extension: ...


# --- Program ---


@runtime_checkable
class ProgramReader(Protocol):
    """Card handler — get active program."""

    async def get_active(self, girl_id: UUID) -> Program | None: ...


@runtime_checkable
class ProgramListReader(Protocol):
    """History — all programs for a girl."""

    async def get_all(self, girl_id: UUID) -> list[Program]: ...


@runtime_checkable
class ProgramWriter(Protocol):
    """Pregnancy handler — create/update program."""

    async def create(self, **fields: Any) -> Program: ...
    async def update(self, program_id: UUID, **fields: Any) -> Program: ...


# --- Blacklist ---


@runtime_checkable
class BlacklistReader(Protocol):
    """Add-girl duplicate check — is girl blacklisted?"""

    async def get_active(self, girl_id: UUID) -> Blacklist | None: ...


@runtime_checkable
class BlacklistWriter(Protocol):
    """Add-girl, archive handlers — manage blacklist."""

    async def create(self, girl_id: UUID, reason: str) -> Blacklist: ...
    async def remove(self, blacklist_id: UUID, remove_reason: str, *, removed_at: date) -> Blacklist: ...


# --- PostBirth ---


@runtime_checkable
class PostBirthReader(Protocol):
    """Card handler — get post-birth data."""

    async def get_by_program(self, program_id: UUID) -> PostBirthRecord | None: ...
    async def get_phones(self, post_birth_id: UUID) -> list[PostBirthPhone]: ...


@runtime_checkable
class PostBirthWriter(Protocol):
    """Born flow handler — create post-birth data."""

    async def create(self, **fields: Any) -> PostBirthRecord: ...
    async def add_phones(self, post_birth_id: UUID, phones: list[str]) -> list[PostBirthPhone]: ...
```

- [ ] **Step 2: Add PassportNotFoundError**

Add to `visa_bot/errors.py`:

```python
class PassportNotFoundError(VisaBotError):
    """No current passport found for girl."""

    def __init__(self, *, girl_id: UUID) -> None:
        self.girl_id = girl_id
        super().__init__(f"No current passport for girl: {girl_id}")
```

- [ ] **Step 3: Commit**

```bash
git add visa_bot/repositories/ visa_bot/errors.py
git commit -m "feat(visa): add repository protocols (ISP) + PassportNotFoundError"
```

---

## Task 4: GirlRepository

**Files:**
- Create: `visa_bot/repositories/girl_repo.py`
- Create: `tests/visa_bot/repositories/test_girl_repo.py`

- [ ] **Step 1: Write failing tests**

Create `tests/visa_bot/repositories/test_girl_repo.py`:

```python
"""Integration tests for GirlRepository against real test Supabase."""

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.errors import GirlNotFoundError
from visa_bot.models.enums import Country, GirlStatus
from visa_bot.models.girl import Girl
from visa_bot.repositories.girl_repo import GirlRepository
from visa_bot.repositories.protocols import GirlByIdReader, GirlListReader, GirlWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl


@pytest.fixture
def repo(supabase: AsyncClient) -> GirlRepository:
    return GirlRepository(supabase)


class TestProtocols:
    def test_implements_by_id_reader(self, repo: GirlRepository) -> None:
        assert isinstance(repo, GirlByIdReader)

    def test_implements_list_reader(self, repo: GirlRepository) -> None:
        assert isinstance(repo, GirlListReader)

    def test_implements_writer(self, repo: GirlRepository) -> None:
        assert isinstance(repo, GirlWriter)


class TestGetById:
    async def test_returns_girl(
        self, repo: GirlRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_girl(supabase, first_name="Анна")
        girl = await repo.get_by_id(raw.id)
        assert isinstance(girl, Girl)
        assert girl.first_name == "Анна"

    async def test_not_found_raises(self, repo: GirlRepository) -> None:
        from uuid import uuid4

        with pytest.raises(GirlNotFoundError):
            await repo.get_by_id(uuid4())


class TestGetAllActive:
    async def test_returns_active_only(
        self, repo: GirlRepository, supabase: AsyncClient
    ) -> None:
        await create_test_girl(supabase, first_name="Active")
        await create_test_girl(supabase, first_name="Archived", status="archived")
        result = await repo.get_all_active()
        assert len(result) == 1
        assert result[0].first_name == "Active"

    async def test_empty(self, repo: GirlRepository) -> None:
        result = await repo.get_all_active()
        assert result == []


class TestCreate:
    async def test_creates_girl(self, repo: GirlRepository) -> None:
        girl = await repo.create(
            first_name="Новая",
            last_name="Девушка",
            date_of_birth="1998-01-15",
            current_country="md",
        )
        assert isinstance(girl, Girl)
        assert girl.first_name == "Новая"
        assert girl.current_country == Country.MD
        assert girl.status == GirlStatus.ACTIVE


class TestUpdate:
    async def test_updates_fields(
        self, repo: GirlRepository, supabase: AsyncClient
    ) -> None:
        raw = await create_test_girl(supabase)
        updated = await repo.update(raw.id, status="paused", finish_reason="paused")
        assert updated.status == GirlStatus.PAUSED
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/repositories/test_girl_repo.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Create GirlRepository**

Create `visa_bot/repositories/girl_repo.py`:

```python
"""Girl repository — data access for visa_bot.girls."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.errors import GirlNotFoundError
from visa_bot.models.girl import Girl

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class GirlRepository:
    """Supabase wrapper for visa_bot.girls table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("girls")

    @_RETRY
    async def get_by_id(self, girl_id: UUID) -> Girl:
        """Get girl by ID. Raises GirlNotFoundError if not found."""
        response = await self._table().select("*").eq("id", str(girl_id)).execute()
        if not response.data:
            raise GirlNotFoundError(girl_id=girl_id)
        logger.debug("girl_fetched", girl_id=str(girl_id))
        return Girl.model_validate(response.data[0])

    @_RETRY
    async def get_all_active(self) -> list[Girl]:
        """Get all girls with status='active'."""
        response = (
            await self._table()
            .select("*")
            .eq("status", "active")
            .order("created_at")
            .execute()
        )
        logger.debug("girls_active_fetched", count=len(response.data))
        return [Girl.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Girl:
        """Create a new girl record."""
        response = await self._table().insert(fields).execute()
        logger.info("girl_created", girl_id=response.data[0]["id"])
        return Girl.model_validate(response.data[0])

    @_RETRY
    async def update(self, girl_id: UUID, **fields: Any) -> Girl:
        """Update girl fields. Returns updated girl."""
        response = (
            await self._table()
            .update(fields)
            .eq("id", str(girl_id))
            .execute()
        )
        if not response.data:
            raise GirlNotFoundError(girl_id=girl_id)
        logger.info("girl_updated", girl_id=str(girl_id), fields=list(fields))
        return Girl.model_validate(response.data[0])
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/visa_bot/repositories/test_girl_repo.py -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add visa_bot/repositories/girl_repo.py tests/visa_bot/repositories/test_girl_repo.py
git commit -m "feat(visa): add GirlRepository"
```

---

## Task 5: PassportRepository

**Files:**
- Create: `visa_bot/repositories/passport_repo.py`
- Create: `tests/visa_bot/repositories/test_passport_repo.py`

- [ ] **Step 1: Write failing tests**

Create `tests/visa_bot/repositories/test_passport_repo.py`:

```python
"""Integration tests for PassportRepository."""

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.models.passport import Passport
from visa_bot.repositories.passport_repo import PassportRepository
from visa_bot.repositories.protocols import PassportCurrentReader, PassportListReader, PassportWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_passport


@pytest.fixture
def repo(supabase: AsyncClient) -> PassportRepository:
    return PassportRepository(supabase)


class TestProtocols:
    def test_implements_current_reader(self, repo: PassportRepository) -> None:
        assert isinstance(repo, PassportCurrentReader)

    def test_implements_list_reader(self, repo: PassportRepository) -> None:
        assert isinstance(repo, PassportListReader)

    def test_implements_writer(self, repo: PassportRepository) -> None:
        assert isinstance(repo, PassportWriter)


class TestGetCurrent:
    async def test_returns_current_passport(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        result = await repo.get_current(girl.id)
        assert result is not None
        assert result.id == passport.id
        assert result.is_current is True

    async def test_returns_none_when_no_current(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id, is_current=False)
        result = await repo.get_current(girl.id)
        assert result is None

    async def test_returns_none_when_no_passports(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_current(girl.id)
        assert result is None


class TestGetAll:
    async def test_returns_all_passports(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id, passport_number="AA111")
        await create_test_passport(supabase, girl.id, passport_number="BB222", is_current=False)
        result = await repo.get_all(girl.id)
        assert len(result) == 2


class TestCreate:
    async def test_creates_passport(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        p = await repo.create(
            girl_id=str(girl.id),
            passport_number="NEW999",
            full_name="NEW GIRL",
            valid_until="2032-01-01",
        )
        assert isinstance(p, Passport)
        assert p.passport_number == "NEW999"


class TestDeactivateAll:
    async def test_deactivates(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id)
        await repo.deactivate_all(girl.id)
        result = await repo.get_current(girl.id)
        assert result is None


class TestFindByNumber:
    async def test_finds_passport(
        self, repo: PassportRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_passport(supabase, girl.id, passport_number="UNIQUE1")
        result = await repo.find_by_number("UNIQUE1")
        assert result is not None
        assert result.passport_number == "UNIQUE1"

    async def test_returns_none_when_not_found(
        self, repo: PassportRepository
    ) -> None:
        result = await repo.find_by_number("NONEXISTENT")
        assert result is None
```

- [ ] **Step 2: Create PassportRepository**

Create `visa_bot/repositories/passport_repo.py`:

```python
"""Passport repository — data access for visa_bot.passports."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.passport import Passport

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class PassportRepository:
    """Supabase wrapper for visa_bot.passports table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("passports")

    @_RETRY
    async def get_current(self, girl_id: UUID) -> Passport | None:
        """Get current passport (is_current=true). Returns None if no current."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .eq("is_current", True)
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Passport.model_validate(response.data[0])

    @_RETRY
    async def get_all(self, girl_id: UUID) -> list[Passport]:
        """Get all passports for a girl, ordered by created_at desc."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("created_at", desc=True)
            .execute()
        )
        return [Passport.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Passport:
        """Create a new passport record."""
        response = await self._table().insert(fields).execute()
        logger.info("passport_created", passport_id=response.data[0]["id"])
        return Passport.model_validate(response.data[0])

    @_RETRY
    async def deactivate_all(self, girl_id: UUID) -> None:
        """Set is_current=false on all passports for a girl."""
        await (
            self._table()
            .update({"is_current": False})
            .eq("girl_id", str(girl_id))
            .execute()
        )
        logger.info("passports_deactivated", girl_id=str(girl_id))

    @_RETRY
    async def find_by_number(self, passport_number: str) -> Passport | None:
        """Find passport by number. Returns None if not found."""
        response = (
            await self._table()
            .select("*")
            .eq("passport_number", passport_number)
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Passport.model_validate(response.data[0])
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/visa_bot/repositories/test_passport_repo.py -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add visa_bot/repositories/passport_repo.py tests/visa_bot/repositories/test_passport_repo.py
git commit -m "feat(visa): add PassportRepository"
```

---

## Task 6: StayRepository

**Files:**
- Create: `visa_bot/repositories/stay_repo.py`
- Create: `tests/visa_bot/repositories/test_stay_repo.py`

- [ ] **Step 1: Write failing tests**

Create `tests/visa_bot/repositories/test_stay_repo.py`:

```python
"""Integration tests for StayRepository."""

from datetime import date

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.models.enums import Country
from visa_bot.models.stay import Stay
from visa_bot.repositories.stay_repo import StayRepository
from visa_bot.repositories.protocols import StayListReader, StayWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_passport, create_test_stay


@pytest.fixture
def repo(supabase: AsyncClient) -> StayRepository:
    return StayRepository(supabase)


class TestProtocols:
    def test_implements_list_reader(self, repo: StayRepository) -> None:
        assert isinstance(repo, StayListReader)

    def test_implements_writer(self, repo: StayRepository) -> None:
        assert isinstance(repo, StayWriter)


class TestGetByGirl:
    async def test_returns_all_stays(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        await create_test_stay(supabase, girl.id, passport.id, entry_date=date(2026, 1, 1), exit_date=date(2026, 1, 10))
        await create_test_stay(supabase, girl.id, passport.id, entry_date=date(2026, 2, 1))
        result = await repo.get_by_girl(girl.id)
        assert len(result) == 2

    async def test_empty(self, repo: StayRepository, supabase: AsyncClient) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_by_girl(girl.id)
        assert result == []


class TestGetRecent:
    async def test_returns_limited(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        for i in range(5):
            await create_test_stay(
                supabase, girl.id, passport.id,
                entry_date=date(2026, 1 + i, 1),
                exit_date=date(2026, 1 + i, 10),
            )
        result = await repo.get_recent(girl.id, limit=3)
        assert len(result) == 3


class TestCreate:
    async def test_creates_stay(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        stay = await repo.create(
            girl_id=str(girl.id),
            passport_id=str(passport.id),
            country="ua",
            entry_date="2026-03-01",
        )
        assert isinstance(stay, Stay)
        assert stay.country == Country.UA


class TestClose:
    async def test_sets_exit_date(
        self, repo: StayRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        stay = await create_test_stay(supabase, girl.id, passport.id)
        closed = await repo.close(stay.id, date(2026, 3, 15))
        assert closed.exit_date == date(2026, 3, 15)
```

- [ ] **Step 2: Create StayRepository**

Create `visa_bot/repositories/stay_repo.py`:

```python
"""Stay repository — data access for visa_bot.stays."""

from datetime import date
from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.stay import Stay

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class StayRepository:
    """Supabase wrapper for visa_bot.stays table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("stays")

    @_RETRY
    async def get_by_girl(self, girl_id: UUID) -> list[Stay]:
        """Get all stays for a girl, ordered by entry_date."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("entry_date")
            .execute()
        )
        return [Stay.model_validate(row) for row in response.data]

    @_RETRY
    async def get_recent(self, girl_id: UUID, *, limit: int = 3) -> list[Stay]:
        """Get most recent stays, ordered by entry_date desc."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("entry_date", desc=True)
            .limit(limit)
            .execute()
        )
        return [Stay.model_validate(row) for row in reversed(response.data)]

    @_RETRY
    async def create(self, **fields: Any) -> Stay:
        """Create a new stay record."""
        response = await self._table().insert(fields).execute()
        logger.info("stay_created", stay_id=response.data[0]["id"])
        return Stay.model_validate(response.data[0])

    @_RETRY
    async def close(self, stay_id: UUID, exit_date: date) -> Stay:
        """Set exit_date on a stay (girl left the country)."""
        response = (
            await self._table()
            .update({"exit_date": exit_date.isoformat()})
            .eq("id", str(stay_id))
            .execute()
        )
        logger.info("stay_closed", stay_id=str(stay_id), exit_date=exit_date.isoformat())
        return Stay.model_validate(response.data[0])
```

- [ ] **Step 3: Run tests + commit**

Run: `pytest tests/visa_bot/repositories/test_stay_repo.py -v`
Commit: `git commit -m "feat(visa): add StayRepository"`

---

## Task 7: ExtensionRepository

**Files:**
- Create: `visa_bot/repositories/extension_repo.py`
- Create: `tests/visa_bot/repositories/test_extension_repo.py`

- [ ] **Step 1: Write tests + implementation**

Create `tests/visa_bot/repositories/test_extension_repo.py`:

```python
"""Integration tests for ExtensionRepository."""

from datetime import date

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.models.extension import Extension
from visa_bot.repositories.extension_repo import ExtensionRepository
from visa_bot.repositories.protocols import ExtensionReader, ExtensionWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import (
    create_test_extension,
    create_test_girl,
    create_test_passport,
)


@pytest.fixture
def repo(supabase: AsyncClient) -> ExtensionRepository:
    return ExtensionRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: ExtensionRepository) -> None:
        assert isinstance(repo, ExtensionReader)

    def test_implements_writer(self, repo: ExtensionRepository) -> None:
        assert isinstance(repo, ExtensionWriter)


class TestGetAll:
    async def test_returns_all(
        self, repo: ExtensionRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        await create_test_extension(supabase, girl.id, passport.id, type_="dms_extension")
        await create_test_extension(supabase, girl.id, passport.id, type_="deportation", end_date=date(2026, 7, 1))
        result = await repo.get_all(girl.id)
        assert len(result) == 2

    async def test_empty(self, repo: ExtensionRepository, supabase: AsyncClient) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_all(girl.id)
        assert result == []


class TestCreate:
    async def test_creates_extension(
        self, repo: ExtensionRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        passport = await create_test_passport(supabase, girl.id)
        ext = await repo.create(
            girl_id=str(girl.id),
            passport_id=str(passport.id),
            country="ua",
            type="residence_permit",
            end_date="2027-01-01",
        )
        assert isinstance(ext, Extension)
```

Create `visa_bot/repositories/extension_repo.py`:

```python
"""Extension repository — data access for visa_bot.extensions."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.extension import Extension

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ExtensionRepository:
    """Supabase wrapper for visa_bot.extensions table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("extensions")

    @_RETRY
    async def get_all(self, girl_id: UUID) -> list[Extension]:
        """Get all extensions for a girl, ordered by created_at."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("created_at")
            .execute()
        )
        return [Extension.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Extension:
        """Create a new extension record."""
        response = await self._table().insert(fields).execute()
        logger.info("extension_created", extension_id=response.data[0]["id"])
        return Extension.model_validate(response.data[0])
```

- [ ] **Step 2: Run tests + commit**

Run: `pytest tests/visa_bot/repositories/test_extension_repo.py -v`
Commit: `git commit -m "feat(visa): add ExtensionRepository"`

---

## Task 8: Program + Blacklist + PostBirth repos

**Files:**
- Create: `visa_bot/repositories/program_repo.py`
- Create: `visa_bot/repositories/blacklist_repo.py`
- Create: `visa_bot/repositories/post_birth_repo.py`
- Create: `tests/visa_bot/repositories/test_program_repo.py`
- Create: `tests/visa_bot/repositories/test_blacklist_repo.py`
- Create: `tests/visa_bot/repositories/test_post_birth_repo.py`

- [ ] **Step 1: Create ProgramRepository**

Create `visa_bot/repositories/program_repo.py`:

```python
"""Program repository — data access for visa_bot.programs."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.program import Program

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ProgramRepository:
    """Supabase wrapper for visa_bot.programs table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("programs")

    @_RETRY
    async def get_active(self, girl_id: UUID) -> Program | None:
        """Get active program for a girl. Returns None if no active program."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .eq("status", "active")
            .order("program_number", desc=True)
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Program.model_validate(response.data[0])

    @_RETRY
    async def get_all(self, girl_id: UUID) -> list[Program]:
        """Get all programs for a girl."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .order("program_number")
            .execute()
        )
        return [Program.model_validate(row) for row in response.data]

    @_RETRY
    async def create(self, **fields: Any) -> Program:
        """Create a new program record."""
        response = await self._table().insert(fields).execute()
        logger.info("program_created", program_id=response.data[0]["id"])
        return Program.model_validate(response.data[0])

    @_RETRY
    async def update(self, program_id: UUID, **fields: Any) -> Program:
        """Update program fields."""
        response = (
            await self._table()
            .update(fields)
            .eq("id", str(program_id))
            .execute()
        )
        logger.info("program_updated", program_id=str(program_id))
        return Program.model_validate(response.data[0])
```

- [ ] **Step 2: Create BlacklistRepository**

Create `visa_bot/repositories/blacklist_repo.py`:

```python
"""Blacklist repository — data access for visa_bot.blacklist."""

from datetime import date
from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.blacklist import Blacklist

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class BlacklistRepository:
    """Supabase wrapper for visa_bot.blacklist table."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _table(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("blacklist")

    @_RETRY
    async def get_active(self, girl_id: UUID) -> Blacklist | None:
        """Get active blacklist entry (removed_at is null)."""
        response = (
            await self._table()
            .select("*")
            .eq("girl_id", str(girl_id))
            .is_("removed_at", "null")
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return Blacklist.model_validate(response.data[0])

    @_RETRY
    async def create(self, girl_id: UUID, reason: str) -> Blacklist:
        """Add girl to blacklist."""
        response = (
            await self._table()
            .insert({"girl_id": str(girl_id), "reason": reason})
            .execute()
        )
        logger.info("blacklist_added", girl_id=str(girl_id))
        return Blacklist.model_validate(response.data[0])

    @_RETRY
    async def remove(
        self, blacklist_id: UUID, remove_reason: str, *, removed_at: date
    ) -> Blacklist:
        """Remove from blacklist (set removed_at + reason)."""
        response = (
            await self._table()
            .update({
                "removed_at": removed_at.isoformat(),
                "remove_reason": remove_reason,
            })
            .eq("id", str(blacklist_id))
            .execute()
        )
        logger.info("blacklist_removed", blacklist_id=str(blacklist_id))
        return Blacklist.model_validate(response.data[0])
```

- [ ] **Step 3: Create PostBirthRepository**

Create `visa_bot/repositories/post_birth_repo.py`:

```python
"""PostBirth repository — data access for visa_bot.post_birth_records + phones."""

from typing import Any
from uuid import UUID

import httpx
import stamina
import structlog
from supabase import AsyncClient

from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.post_birth import PostBirthPhone, PostBirthRecord

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class PostBirthRepository:
    """Supabase wrapper for visa_bot.post_birth_records + post_birth_phones."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    def _records(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("post_birth_records")

    def _phones(self) -> Any:
        return self._client.schema(DB_SCHEMA).table("post_birth_phones")

    @_RETRY
    async def get_by_program(self, program_id: UUID) -> PostBirthRecord | None:
        """Get post-birth record for a program."""
        response = (
            await self._records()
            .select("*")
            .eq("program_id", str(program_id))
            .limit(1)
            .execute()
        )
        if not response.data:
            return None
        return PostBirthRecord.model_validate(response.data[0])

    @_RETRY
    async def create(self, **fields: Any) -> PostBirthRecord:
        """Create a post-birth record."""
        response = await self._records().insert(fields).execute()
        logger.info("post_birth_created", post_birth_id=response.data[0]["id"])
        return PostBirthRecord.model_validate(response.data[0])

    @_RETRY
    async def get_phones(self, post_birth_id: UUID) -> list[PostBirthPhone]:
        """Get phone numbers for a post-birth record."""
        response = (
            await self._phones()
            .select("*")
            .eq("post_birth_id", str(post_birth_id))
            .execute()
        )
        return [PostBirthPhone.model_validate(row) for row in response.data]

    @_RETRY
    async def add_phones(
        self, post_birth_id: UUID, phones: list[str]
    ) -> list[PostBirthPhone]:
        """Add phone numbers to a post-birth record."""
        rows = [
            {"post_birth_id": str(post_birth_id), "phone": phone}
            for phone in phones
        ]
        response = await self._phones().insert(rows).execute()
        logger.info("post_birth_phones_added", count=len(phones))
        return [PostBirthPhone.model_validate(row) for row in response.data]
```

- [ ] **Step 4: Write tests for all three repos**

Create `tests/visa_bot/repositories/test_program_repo.py`:

```python
"""Integration tests for ProgramRepository."""

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.models.program import Program
from visa_bot.repositories.program_repo import ProgramRepository
from visa_bot.repositories.protocols import ProgramReader, ProgramWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_program


@pytest.fixture
def repo(supabase: AsyncClient) -> ProgramRepository:
    return ProgramRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: ProgramRepository) -> None:
        assert isinstance(repo, ProgramReader)

    def test_implements_writer(self, repo: ProgramRepository) -> None:
        assert isinstance(repo, ProgramWriter)


class TestGetActive:
    async def test_returns_active(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        result = await repo.get_active(girl.id)
        assert result is not None
        assert result.id == prog.id

    async def test_returns_none_when_no_active(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await create_test_program(supabase, girl.id, status="born")
        result = await repo.get_active(girl.id)
        assert result is None


class TestCreate:
    async def test_creates_program(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await repo.create(girl_id=str(girl.id))
        assert isinstance(prog, Program)
        assert prog.program_number == 1


class TestUpdate:
    async def test_updates_fields(
        self, repo: ProgramRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        updated = await repo.update(prog.id, pregnancy_days=120)
        assert updated.pregnancy_days == 120
```

Create `tests/visa_bot/repositories/test_blacklist_repo.py`:

```python
"""Integration tests for BlacklistRepository."""

from datetime import date

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.models.blacklist import Blacklist
from visa_bot.repositories.blacklist_repo import BlacklistRepository
from visa_bot.repositories.protocols import BlacklistReader, BlacklistWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl


@pytest.fixture
def repo(supabase: AsyncClient) -> BlacklistRepository:
    return BlacklistRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: BlacklistRepository) -> None:
        assert isinstance(repo, BlacklistReader)

    def test_implements_writer(self, repo: BlacklistRepository) -> None:
        assert isinstance(repo, BlacklistWriter)


class TestGetActive:
    async def test_returns_active(
        self, repo: BlacklistRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        await repo.create(girl.id, "Тестовая причина")
        result = await repo.get_active(girl.id)
        assert result is not None
        assert result.reason == "Тестовая причина"

    async def test_returns_none_when_not_blacklisted(
        self, repo: BlacklistRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        result = await repo.get_active(girl.id)
        assert result is None


class TestRemove:
    async def test_removes_from_blacklist(
        self, repo: BlacklistRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        bl = await repo.create(girl.id, "Причина")
        removed = await repo.remove(bl.id, "Ошибка", removed_at=date.today())
        assert removed.removed_at is not None
        assert removed.remove_reason == "Ошибка"
        # No longer active
        active = await repo.get_active(girl.id)
        assert active is None
```

Create `tests/visa_bot/repositories/test_post_birth_repo.py`:

```python
"""Integration tests for PostBirthRepository."""

import pytest

pytestmark = pytest.mark.xdist_group("db")

from visa_bot.repositories.post_birth_repo import PostBirthRepository
from visa_bot.repositories.protocols import PostBirthReader, PostBirthWriter
from supabase import AsyncClient
from tests.visa_bot.conftest import create_test_girl, create_test_program


@pytest.fixture
def repo(supabase: AsyncClient) -> PostBirthRepository:
    return PostBirthRepository(supabase)


class TestProtocols:
    def test_implements_reader(self, repo: PostBirthRepository) -> None:
        assert isinstance(repo, PostBirthReader)

    def test_implements_writer(self, repo: PostBirthRepository) -> None:
        assert isinstance(repo, PostBirthWriter)


class TestCreateAndRead:
    async def test_create_and_get_by_program(
        self, repo: PostBirthRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        pb = await repo.create(
            girl_id=str(girl.id),
            program_id=str(prog.id),
            birth_date="2026-08-15",
            cesarean=False,
            can_return=True,
        )
        result = await repo.get_by_program(prog.id)
        assert result is not None
        assert result.id == pb.id

    async def test_returns_none_when_no_record(
        self, repo: PostBirthRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        result = await repo.get_by_program(prog.id)
        assert result is None


class TestAddPhones:
    async def test_adds_phones(
        self, repo: PostBirthRepository, supabase: AsyncClient
    ) -> None:
        girl = await create_test_girl(supabase)
        prog = await create_test_program(supabase, girl.id)
        pb = await repo.create(
            girl_id=str(girl.id),
            program_id=str(prog.id),
            birth_date="2026-08-15",
            cesarean=False,
            can_return=True,
        )
        phones = await repo.add_phones(pb.id, ["+380501111111", "+380502222222"])
        assert len(phones) == 2
        assert phones[0].phone == "+380501111111"
```

- [ ] **Step 5: Run all repo tests**

Run: `pytest tests/visa_bot/repositories/ -v`
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add visa_bot/repositories/program_repo.py visa_bot/repositories/blacklist_repo.py visa_bot/repositories/post_birth_repo.py tests/visa_bot/repositories/test_program_repo.py tests/visa_bot/repositories/test_blacklist_repo.py tests/visa_bot/repositories/test_post_birth_repo.py
git commit -m "feat(visa): add Program, Blacklist, PostBirth repositories"
```

---

## Task 9: VisaResult + VisaStatusType

**Files:**
- Create: `visa_bot/models/visa_result.py`
- Create: `tests/visa_bot/models/test_visa_result.py`
- Create: `visa_bot/services/__init__.py`

- [ ] **Step 1: Write failing tests**

Create `tests/visa_bot/models/test_visa_result.py`:

```python
"""Tests for VisaResult and VisaStatusType."""

from datetime import date

from visa_bot.models.enums import Country
from visa_bot.models.visa_result import VisaResult, VisaStatusType


class TestVisaStatusType:
    def test_all_statuses(self) -> None:
        assert {str(s) for s in VisaStatusType} == {
            "bezvis", "dms_extension", "overstay", "deportation",
            "residence_permit", "trp_grace", "trp_overstay",
            "home", "not_in_country",
        }


class TestVisaResult:
    def test_bezvis(self) -> None:
        r = VisaResult(
            country=Country.UA,
            status=VisaStatusType.BEZVIS,
            entry_date=date(2026, 1, 1),
            stay_days=30,
            days_available=60,
            days_used_in_window=30,
            exit_deadline=date(2026, 3, 31),
        )
        assert r.country == Country.UA
        assert r.status == VisaStatusType.BEZVIS
        assert r.days_available == 60

    def test_defaults(self) -> None:
        r = VisaResult(
            country=Country.UA,
            status=VisaStatusType.NOT_IN_COUNTRY,
        )
        assert r.entry_date is None
        assert r.stay_days == 0
        assert r.overstay_days == 0
        assert r.extension_end is None
        assert r.grace_deadline is None
        assert r.first_available_day is None

    def test_frozen(self) -> None:
        r = VisaResult(country=Country.UA, status=VisaStatusType.BEZVIS)
        try:
            r.status = VisaStatusType.OVERSTAY  # type: ignore[misc]
            assert False, "Should raise"
        except AttributeError:
            pass
```

- [ ] **Step 2: Create VisaResult**

Create `visa_bot/models/visa_result.py`:

```python
"""Visa calculation result — output of visa_calculator."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from visa_bot.models.enums import Country


class VisaStatusType(StrEnum):
    """Visa status determined by the calculator."""

    BEZVIS = "bezvis"
    DMS_EXTENSION = "dms_extension"
    OVERSTAY = "overstay"
    DEPORTATION = "deportation"
    RESIDENCE_PERMIT = "residence_permit"
    TRP_GRACE = "trp_grace"
    TRP_OVERSTAY = "trp_overstay"
    HOME = "home"
    NOT_IN_COUNTRY = "not_in_country"


@dataclass(frozen=True, slots=True)
class VisaResult:
    """Visa status calculation result for one country on a given date."""

    country: Country
    status: VisaStatusType
    entry_date: date | None = None
    stay_days: int = 0
    days_available: int = 0
    days_used_in_window: int = 0
    exit_deadline: date | None = None
    expired_date: date | None = None
    overstay_days: int = 0
    extension_end: date | None = None
    grace_deadline: date | None = None
    first_available_day: date | None = None
```

Create `visa_bot/services/__init__.py`: empty

- [ ] **Step 3: Run tests + commit**

Run: `pytest tests/visa_bot/models/test_visa_result.py -v`
Commit: `git commit -m "feat(visa): add VisaResult + VisaStatusType models"`

---

## Task 10: Calculator — sliding window + bezvis

**Files:**
- Create: `visa_bot/services/visa_calculator.py`
- Create: `tests/visa_bot/services/__init__.py`
- Create: `tests/visa_bot/services/test_visa_calculator.py`

This is the core algorithm. The calculator is a module with pure functions.

- [ ] **Step 1: Write failing bezvis tests**

Create `tests/visa_bot/services/__init__.py`: empty

Create `tests/visa_bot/services/test_visa_calculator.py`:

```python
"""Tests for visa_calculator — pure logic, no DB."""

from datetime import date, datetime
from uuid import uuid4

import pytest

from visa_bot.models.enums import Country, ExtensionType, StaySource
from visa_bot.models.extension import Extension
from visa_bot.models.stay import Stay
from visa_bot.models.visa_result import VisaResult, VisaStatusType
from visa_bot.services.visa_calculator import calculate


def _stay(
    country: Country = Country.UA,
    entry: str = "2026-01-01",
    exit_: str | None = None,
) -> Stay:
    """Factory for test stays."""
    return Stay(
        id=uuid4(),
        girl_id=uuid4(),
        passport_id=uuid4(),
        country=country,
        entry_date=date.fromisoformat(entry),
        exit_date=date.fromisoformat(exit_) if exit_ else None,
        source=StaySource.MANUAL,
        created_at=datetime(2026, 1, 1),
    )


def _ext(
    type_: ExtensionType = ExtensionType.DMS_EXTENSION,
    end: str = "2026-06-15",
) -> Extension:
    """Factory for test extensions."""
    return Extension(
        id=uuid4(),
        girl_id=uuid4(),
        passport_id=uuid4(),
        country=Country.UA,
        type=type_,
        end_date=date.fromisoformat(end),
        created_at=datetime(2026, 1, 1),
    )


class TestBezvisUA:
    """UA Flow 1: visa-free, within 90/180."""

    def test_simple_bezvis(self) -> None:
        """Girl entered 2025-10-03, control 2025-12-01 → 60 days available."""
        stays = [_stay(Country.UA, "2025-10-03")]
        result = calculate(stays, [], Country.UA, date(2025, 12, 1))
        assert result.status == VisaStatusType.BEZVIS
        assert result.entry_date == date(2025, 10, 3)
        assert result.days_available == 30  # 90 - 60 used
        assert result.exit_deadline == date(2025, 12, 31)

    def test_bezvis_day_one(self) -> None:
        """Girl just entered → 89 days available (day 1 counts)."""
        stays = [_stay(Country.UA, "2026-03-01")]
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.status == VisaStatusType.BEZVIS
        assert result.days_available == 89
        assert result.stay_days == 1

    def test_bezvis_with_prior_stays(self) -> None:
        """Previous 20-day stay in window → 70 available."""
        stays = [
            _stay(Country.UA, "2026-01-01", "2026-01-20"),  # 20 days
            _stay(Country.UA, "2026-03-01"),  # current, open
        ]
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.status == VisaStatusType.BEZVIS
        assert result.days_used_in_window == 21  # 20 prior + 1 current
        assert result.days_available == 69  # 90 - 21

    def test_bezvis_prior_stays_fall_off_window(self) -> None:
        """Previous stay from 170 days ago — partially falls off as time passes."""
        stays = [
            _stay(Country.UA, "2025-07-01", "2025-07-20"),  # 20 days, ~250 days ago
            _stay(Country.UA, "2026-03-01"),  # current
        ]
        # Previous stay is outside 180-day window → doesn't count
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.days_used_in_window == 1
        assert result.days_available == 89

    def test_bezvis_exit_deadline_accounts_for_window(self) -> None:
        """Exit deadline uses sliding window simulation."""
        stays = [_stay(Country.UA, "2026-01-01")]
        result = calculate(stays, [], Country.UA, date(2026, 1, 1))
        # 90 days from Jan 1 = Mar 31 (inclusive, day 1 = Jan 1)
        assert result.exit_deadline == date(2026, 3, 31)


class TestBezvisMD:
    """MD Flow 1: visa-free, same 90/180."""

    def test_simple_bezvis_md(self) -> None:
        stays = [_stay(Country.MD, "2026-03-31")]
        result = calculate(stays, [], Country.MD, date(2026, 4, 5))
        assert result.status == VisaStatusType.BEZVIS
        assert result.days_available == 84  # 90 - 6 days used


class TestNotInCountry:
    def test_no_open_stay(self) -> None:
        """Girl has no open stay in UA → NOT_IN_COUNTRY."""
        stays = [_stay(Country.UA, "2026-01-01", "2026-01-20")]
        result = calculate(stays, [], Country.UA, date(2026, 3, 1))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY

    def test_open_stay_in_different_country(self) -> None:
        """Open stay in MD, asking about UA → NOT_IN_COUNTRY for UA."""
        stays = [_stay(Country.MD, "2026-03-01")]
        result = calculate(stays, [], Country.UA, date(2026, 3, 15))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY
```

- [ ] **Step 2: Create calculator with sliding window + bezvis**

Create `visa_bot/services/visa_calculator.py`:

```python
"""Visa calculator — pure functions for 90/180 sliding window calculation.

All functions are stateless. No DB access. Takes model data as input.
"""

from datetime import date, timedelta

import structlog

from visa_bot.models.enums import Country, ExtensionType
from visa_bot.models.extension import Extension
from visa_bot.models.stay import Stay
from visa_bot.models.visa_result import VisaResult, VisaStatusType

logger = structlog.get_logger(__name__)

_BEZVIS_LIMIT = 90
_WINDOW_DAYS = 180
_TRP_GRACE_DAYS = 7


def calculate(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    control_date: date,
) -> VisaResult:
    """Calculate visa status for a girl in a specific country.

    Args:
        stays: All stays for the girl (all countries).
        extensions: All extensions for the girl.
        country: Country to calculate for.
        control_date: Date to calculate status on (usually today).

    Returns:
        VisaResult with status, dates, and day counts.
    """
    if country == Country.UZ:
        return _calc_home(stays, control_date)

    current_stay = _find_current_stay(stays, country)
    if not current_stay:
        return _calc_not_in_country(stays, extensions, country, control_date)

    entry = current_stay.entry_date
    stay_days = (control_date - entry).days + 1

    # Check TRP (highest priority)
    trp = _find_latest_by_type(extensions, ExtensionType.RESIDENCE_PERMIT)
    if trp:
        return _calc_trp(country, entry, stay_days, trp, control_date)

    # Check deportation
    deportation = _find_latest_by_type(extensions, ExtensionType.DEPORTATION)

    # Check DMS extension
    dms = _find_latest_by_type(extensions, ExtensionType.DMS_EXTENSION)
    if dms:
        return _calc_dms(stays, extensions, country, entry, stay_days, dms, deportation, control_date)

    # Pure bezvis
    return _calc_bezvis(stays, extensions, country, entry, stay_days, deportation, control_date)


# --- Internal helpers ---


def _find_current_stay(stays: list[Stay], country: Country) -> Stay | None:
    """Find the open stay (no exit_date) in the given country."""
    for stay in stays:
        if stay.country == country and stay.exit_date is None:
            return stay
    return None


def _find_latest_by_type(
    extensions: list[Extension], ext_type: ExtensionType
) -> Extension | None:
    """Find the latest extension of a given type."""
    matches = [e for e in extensions if e.type == ext_type]
    if not matches:
        return None
    return max(matches, key=lambda e: e.end_date)


def _calc_days_in_window(
    stays: list[Stay],
    country: Country,
    control_date: date,
    extensions: list[Extension] | None = None,
) -> int:
    """Count days spent in country within the 180-day sliding window.

    Days covered by an active TRP (residence_permit) are EXCLUDED
    from the count per spec: "Дни под ВНЖ НЕ входят в 180-дневное окно".
    """
    window_start = control_date - timedelta(days=_WINDOW_DAYS - 1)
    trp_periods = _get_trp_periods(extensions or [])
    total = 0
    for stay in stays:
        if stay.country != country:
            continue
        entry = max(stay.entry_date, window_start)
        exit_ = min(stay.exit_date or control_date, control_date)
        if entry > exit_:
            continue
        days = (exit_ - entry).days + 1
        # Subtract TRP-covered days within this stay period
        for trp_start, trp_end in trp_periods:
            ov_start = max(entry, trp_start)
            ov_end = min(exit_, trp_end)
            if ov_start <= ov_end:
                days -= (ov_end - ov_start).days + 1
        total += max(0, days)
    return total


def _get_trp_periods(extensions: list[Extension]) -> list[tuple[date, date]]:
    """Extract TRP active periods from extensions.

    Uses created_at.date() as TRP start (approximation — TRP has no explicit start_date).
    """
    return [
        (ext.created_at.date(), ext.end_date)
        for ext in extensions
        if ext.type == ExtensionType.RESIDENCE_PERMIT
    ]


def _calc_bezvis_deadline(
    stays: list[Stay],
    country: Country,
    current_entry: date,
) -> date:
    """Find the last legal day for the current stay under 90/180.

    Simulates day-by-day sliding window to account for old stays
    falling off the window boundary.
    """
    closed_same = [
        s for s in stays
        if s.country == country and s.exit_date is not None
    ]
    for day_offset in range(_WINDOW_DAYS):
        test_date = current_entry + timedelta(days=day_offset)
        window_start = test_date - timedelta(days=_WINDOW_DAYS - 1)

        total = 0
        for s in closed_same:
            e = max(s.entry_date, window_start)
            x = min(s.exit_date, test_date)  # type: ignore[arg-type]
            if e <= x:
                total += (x - e).days + 1

        # Current open stay
        e = max(current_entry, window_start)
        total += (test_date - e).days + 1

        if total >= _BEZVIS_LIMIT:
            return test_date
    return current_entry + timedelta(days=_BEZVIS_LIMIT - 1)


def _calc_first_available(
    stays: list[Stay],
    country: Country,
    control_date: date,
    extensions: list[Extension] | None = None,
) -> date | None:
    """Find first future date when girl can enter (days_used < 90).

    Returns None if she can already enter today.
    """
    days_used = _calc_days_in_window(stays, country, control_date, extensions)
    if days_used < _BEZVIS_LIMIT:
        return None
    for offset in range(1, _WINDOW_DAYS + 1):
        test_date = control_date + timedelta(days=offset)
        if _calc_days_in_window(stays, country, test_date, extensions) < _BEZVIS_LIMIT:
            return test_date
    return control_date + timedelta(days=_WINDOW_DAYS)


# --- Status calculators ---


def _calc_bezvis(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    entry: date,
    stay_days: int,
    deportation: Extension | None,
    control_date: date,
) -> VisaResult:
    """Calculate bezvis status (no extension active)."""
    days_used = _calc_days_in_window(stays, country, control_date, extensions)
    days_available = _BEZVIS_LIMIT - days_used
    deadline = _calc_bezvis_deadline(stays, country, entry)

    if days_available > 0:
        return VisaResult(
            country=country,
            status=VisaStatusType.BEZVIS,
            entry_date=entry,
            stay_days=stay_days,
            days_available=days_available,
            days_used_in_window=days_used,
            exit_deadline=deadline,
        )

    # Overstay
    overstay_days = (control_date - deadline).days
    if deportation and control_date <= deportation.end_date:
        return VisaResult(
            country=country,
            status=VisaStatusType.DEPORTATION,
            entry_date=entry,
            stay_days=stay_days,
            days_available=0,
            days_used_in_window=days_used,
            expired_date=deadline,
            overstay_days=overstay_days,
            extension_end=deportation.end_date,
        )

    return VisaResult(
        country=country,
        status=VisaStatusType.OVERSTAY,
        entry_date=entry,
        stay_days=stay_days,
        days_available=0,
        days_used_in_window=days_used,
        expired_date=deadline,
        overstay_days=overstay_days,
    )


def _calc_dms(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    entry: date,
    stay_days: int,
    dms: Extension,
    deportation: Extension | None,
    control_date: date,
) -> VisaResult:
    """Calculate DMS extension status."""
    days_used = _calc_days_in_window(stays, country, control_date, extensions)

    if control_date <= dms.end_date:
        # Extension still active
        return VisaResult(
            country=country,
            status=VisaStatusType.DMS_EXTENSION,
            entry_date=entry,
            stay_days=stay_days,
            days_available=(dms.end_date - control_date).days,
            days_used_in_window=days_used,
            exit_deadline=dms.end_date,
            extension_end=dms.end_date,
        )

    # Extension expired → overstay
    overstay_days = (control_date - dms.end_date).days
    if deportation and control_date <= deportation.end_date:
        return VisaResult(
            country=country,
            status=VisaStatusType.DEPORTATION,
            entry_date=entry,
            stay_days=stay_days,
            days_available=0,
            days_used_in_window=days_used,
            expired_date=dms.end_date,
            overstay_days=overstay_days,
            extension_end=deportation.end_date,
        )

    return VisaResult(
        country=country,
        status=VisaStatusType.OVERSTAY,
        entry_date=entry,
        stay_days=stay_days,
        days_available=0,
        days_used_in_window=days_used,
        expired_date=dms.end_date,
        overstay_days=overstay_days,
    )


def _calc_trp(
    country: Country,
    entry: date,
    stay_days: int,
    trp: Extension,
    control_date: date,
) -> VisaResult:
    """Calculate TRP (residence permit) status."""
    grace = trp.end_date + timedelta(days=_TRP_GRACE_DAYS)

    if control_date <= trp.end_date:
        return VisaResult(
            country=country,
            status=VisaStatusType.RESIDENCE_PERMIT,
            entry_date=entry,
            stay_days=stay_days,
            days_available=(trp.end_date - control_date).days,
            exit_deadline=trp.end_date,
            extension_end=trp.end_date,
            grace_deadline=grace,
        )

    if control_date <= grace:
        return VisaResult(
            country=country,
            status=VisaStatusType.TRP_GRACE,
            entry_date=entry,
            stay_days=stay_days,
            days_available=(grace - control_date).days,
            exit_deadline=grace,
            expired_date=trp.end_date,
            extension_end=trp.end_date,
            grace_deadline=grace,
        )

    return VisaResult(
        country=country,
        status=VisaStatusType.TRP_OVERSTAY,
        entry_date=entry,
        stay_days=stay_days,
        days_available=0,
        expired_date=trp.end_date,
        overstay_days=(control_date - grace).days,
        extension_end=trp.end_date,
        grace_deadline=grace,
    )


def _calc_home(stays: list[Stay], control_date: date) -> VisaResult:
    """Calculate UZ home status — just counting days at home."""
    current = _find_current_stay(stays, Country.UZ)
    if not current:
        return VisaResult(
            country=Country.UZ,
            status=VisaStatusType.NOT_IN_COUNTRY,
        )
    stay_days = (control_date - current.entry_date).days + 1
    return VisaResult(
        country=Country.UZ,
        status=VisaStatusType.HOME,
        entry_date=current.entry_date,
        stay_days=stay_days,
    )


def _calc_not_in_country(
    stays: list[Stay],
    extensions: list[Extension],
    country: Country,
    control_date: date,
) -> VisaResult:
    """Girl is not currently in this country — provide planning data."""
    days_used = _calc_days_in_window(stays, country, control_date, extensions)
    days_available = max(0, _BEZVIS_LIMIT - days_used)
    first_available = _calc_first_available(stays, country, control_date, extensions)

    return VisaResult(
        country=country,
        status=VisaStatusType.NOT_IN_COUNTRY,
        days_available=days_available,
        days_used_in_window=days_used,
        first_available_day=first_available,
    )
```

- [ ] **Step 3: Run bezvis tests**

Run: `pytest tests/visa_bot/services/test_visa_calculator.py -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add visa_bot/services/ tests/visa_bot/services/
git commit -m "feat(visa): add visa calculator — sliding window + bezvis + DMS + TRP"
```

---

## Task 11: Calculator — remaining test cases

**Files:**
- Modify: `tests/visa_bot/services/test_visa_calculator.py`

Add comprehensive tests for all remaining flows.

- [ ] **Step 1: Add overstay + deportation tests**

Append to `tests/visa_bot/services/test_visa_calculator.py`:

```python
class TestOverstayUA:
    """UA Flow 3: bezvis expired → overstay."""

    def test_overstay(self) -> None:
        """Entry 2025-10-03, deadline 2025-12-31, control 2026-01-14 → 14 days overstay."""
        stays = [_stay(Country.UA, "2025-10-03")]
        result = calculate(stays, [], Country.UA, date(2026, 1, 14))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.overstay_days == 14
        assert result.expired_date == date(2025, 12, 31)

    def test_overstay_day_91(self) -> None:
        """Exactly 1 day overstay."""
        stays = [_stay(Country.UA, "2026-01-01")]
        # 90th day = Mar 31. Apr 1 = day 91 = 1 day overstay.
        result = calculate(stays, [], Country.UA, date(2026, 4, 1))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.overstay_days == 1


class TestDeportationUA:
    """UA Flow 4: overstay + deportation order."""

    def test_deportation_active(self) -> None:
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.DEPORTATION, "2026-02-13")]
        result = calculate(stays, exts, Country.UA, date(2026, 1, 14))
        assert result.status == VisaStatusType.DEPORTATION
        assert result.extension_end == date(2026, 2, 13)
        assert result.overstay_days > 0


class TestDmsExtensionUA:
    """UA Flow 2: DMS extension active."""

    def test_dms_active(self) -> None:
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.DMS_EXTENSION, "2026-03-30")]
        result = calculate(stays, exts, Country.UA, date(2026, 2, 28))
        assert result.status == VisaStatusType.DMS_EXTENSION
        assert result.extension_end == date(2026, 3, 30)
        assert result.days_available == 30  # (Mar 30 - Feb 28).days

    def test_dms_expired_overstay(self) -> None:
        """UA Flow 5: DMS expired → overstay."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.DMS_EXTENSION, "2026-03-30")]
        result = calculate(stays, exts, Country.UA, date(2026, 4, 13))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.expired_date == date(2026, 3, 30)
        assert result.overstay_days == 14

    def test_dms_expired_with_deportation(self) -> None:
        """UA Flow 6: DMS expired + deportation."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [
            _ext(ExtensionType.DMS_EXTENSION, "2026-03-30"),
            _ext(ExtensionType.DEPORTATION, "2026-04-29"),
        ]
        result = calculate(stays, exts, Country.UA, date(2026, 4, 13))
        assert result.status == VisaStatusType.DEPORTATION
        assert result.extension_end == date(2026, 4, 29)


class TestTrpUA:
    """UA Flows 7-9: Residence permit."""

    def test_trp_active(self) -> None:
        """Flow 7: TRP valid."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.RESIDENCE_PERMIT, "2026-12-30")]
        result = calculate(stays, exts, Country.UA, date(2026, 3, 25))
        assert result.status == VisaStatusType.RESIDENCE_PERMIT
        assert result.extension_end == date(2026, 12, 30)
        assert result.days_available == (date(2026, 12, 30) - date(2026, 3, 25)).days

    def test_trp_grace(self) -> None:
        """Flow 8: TRP expired, within 7-day grace."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.RESIDENCE_PERMIT, "2026-12-30")]
        result = calculate(stays, exts, Country.UA, date(2027, 1, 3))
        assert result.status == VisaStatusType.TRP_GRACE
        assert result.expired_date == date(2026, 12, 30)
        assert result.grace_deadline == date(2027, 1, 6)
        assert result.days_available == 3

    def test_trp_overstay(self) -> None:
        """Flow 9: TRP + grace both expired."""
        stays = [_stay(Country.UA, "2025-10-03")]
        exts = [_ext(ExtensionType.RESIDENCE_PERMIT, "2026-12-30")]
        result = calculate(stays, exts, Country.UA, date(2027, 1, 11))
        assert result.status == VisaStatusType.TRP_OVERSTAY
        assert result.overstay_days == 5


class TestOverstayMD:
    """MD Flow 2: overstay."""

    def test_md_overstay(self) -> None:
        stays = [_stay(Country.MD, "2026-03-31")]
        result = calculate(stays, [], Country.MD, date(2026, 7, 3))
        assert result.status == VisaStatusType.OVERSTAY
        assert result.overstay_days > 0


class TestHomeUZ:
    """UZ Flows 1-2: at home."""

    def test_home(self) -> None:
        stays = [_stay(Country.UZ, "2026-04-01")]
        result = calculate(stays, [], Country.UZ, date(2026, 5, 16))
        assert result.status == VisaStatusType.HOME
        assert result.stay_days == 46

    def test_not_in_uz(self) -> None:
        stays = [_stay(Country.UA, "2026-03-01")]
        result = calculate(stays, [], Country.UZ, date(2026, 3, 15))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY


class TestCrossCountry:
    """Cross-country availability (e.g., girl in UA, check MD availability)."""

    def test_md_available_from_ua(self) -> None:
        """Girl in UA, no MD stays → full 90 days available in MD."""
        stays = [_stay(Country.UA, "2026-01-01")]
        result = calculate(stays, [], Country.MD, date(2026, 3, 1))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY
        assert result.days_available == 90

    def test_md_exhausted(self) -> None:
        """MD days exhausted → first_available_day set."""
        stays = [
            _stay(Country.MD, "2026-01-01", "2026-03-31"),  # 90 days
        ]
        result = calculate(stays, [], Country.MD, date(2026, 4, 1))
        assert result.status == VisaStatusType.NOT_IN_COUNTRY
        assert result.days_available == 0
        assert result.first_available_day is not None
```

- [ ] **Step 2: Run all calculator tests**

Run: `pytest tests/visa_bot/services/test_visa_calculator.py -v`
Expected: ALL PASS

- [ ] **Step 3: Commit**

```bash
git add tests/visa_bot/services/test_visa_calculator.py
git commit -m "test(visa): comprehensive calculator tests — all UA/MD/UZ flows"
```

---

## Task 12: Full test suite + lint + rules update

- [ ] **Step 1: Run full test suite**

Run: `pytest tests/visa_bot/ -v`
Expected: ALL PASS

- [ ] **Step 2: Run ruff + mypy**

Run: `ruff check visa_bot/ tests/visa_bot/`
Run: `mypy visa_bot/ --strict`
Fix any issues.

- [ ] **Step 3: Run full project suite**

Run: `pytest -x --tb=short`
Expected: pass (except pre-existing smoke test failures)

- [ ] **Step 4: Update project-structure.md**

Add to visa_bot section:

```
  repositories/
    __init__.py
    protocols.py                     # ISP protocols for all repos
    girl_repo.py                     # GirlRepository — visa_bot.girls
    passport_repo.py                 # PassportRepository — visa_bot.passports
    stay_repo.py                     # StayRepository — visa_bot.stays
    extension_repo.py                # ExtensionRepository — visa_bot.extensions
    program_repo.py                  # ProgramRepository — visa_bot.programs
    blacklist_repo.py                # BlacklistRepository — visa_bot.blacklist
    post_birth_repo.py               # PostBirthRepository — post_birth_records + phones
  services/
    __init__.py
    visa_calculator.py               # calculate() — 90/180 sliding window, all statuses
```

Add to visa_bot models:

```
    blacklist.py                     # Blacklist(BaseModel, frozen) — visa_bot.blacklist
    post_birth.py                    # PostBirthRecord + PostBirthPhone (BaseModel, frozen)
    visa_result.py                   # VisaResult(frozen dataclass) + VisaStatusType
```

Add to tests/visa_bot:

```
    repositories/                    # repo integration tests (DB)
    services/                        # calculator unit tests
```

- [ ] **Step 5: Update development-plan.md**

Replace V2 description with completion note.

- [ ] **Step 6: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/development-plan.md
git commit -m "docs: update rules for Phase V2 — repos + calculator"
```

---

## Post-V2 verification checklist

- [ ] All 7 repos follow call_bot pattern: `__slots__`, `_table()`, `@stamina.retry`
- [ ] All repos return frozen Pydantic models
- [ ] All protocols are `@runtime_checkable` and repos pass `isinstance` checks
- [ ] Calculator is pure — no DB, no side effects, only takes model data
- [ ] Sliding window correctly handles old stays falling off the 180-day boundary
- [ ] TRP completely overrides 90/180 (girl is legal while TRP active)
- [ ] TRP grace = end_date + 7 days
- [ ] DMS extension deadline = extension.end_date (not bezvis + extension)
- [ ] Deportation status when overstaying AND deportation order is within deadline
- [ ] UZ = just day counting, no visa logic
- [ ] DB tests use `xdist_group("db")` marker
- [ ] `delete_all_visa` cascades via girls table

## Rules to update after V2

| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Add repos + services + new models (Task 12) |
| `.claude/rules/development-plan.md` | Mark V2 done (Task 12) |
