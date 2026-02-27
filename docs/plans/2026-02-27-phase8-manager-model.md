# Phase 8: Manager Model + Repo + Migration — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add Manager domain layer — enum, model, repository, protocol, DI provider, and database migration.

**Architecture:** Bottom-up: migration → enum → model → repository → protocol → provider. Each layer tested before moving up. Manager table lives in `public` schema (shared between bots), not `call_bot` schema.

**Tech Stack:** Supabase (public schema), Pydantic v2 (frozen model), Dishka (DI), pytest-asyncio (strict mode), StrEnum (Python 3.13+).

---

### Task 1: Migration — `003_managers.sql`

**Files:**
- Create: `db/migrations/003_managers.sql`

**Step 1: Write the migration SQL**

```sql
-- 003_managers.sql
-- Create public.managers table for role-based access control
-- Apply to BOTH prod and test Supabase projects via SQL Editor

BEGIN;

-- ============================================================
-- 1. Managers table (public schema — shared between bots)
-- ============================================================

CREATE TABLE IF NOT EXISTS public.managers (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telegram_id bigint NOT NULL UNIQUE,
    name        text NOT NULL,
    real_name   text,
    role        text NOT NULL DEFAULT 'manager',
    is_active   boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT managers_role_check
        CHECK (role IN ('owner', 'manager', 'trainee', 'accountant')),
    CONSTRAINT managers_name_length
        CHECK (char_length(name) <= 100),
    CONSTRAINT managers_real_name_length
        CHECK (char_length(real_name) <= 100)
);

-- ============================================================
-- 2. Indexes
-- ============================================================

-- Lookup by telegram_id (ManagerAccessMiddleware, TopicAccessMiddleware)
CREATE INDEX IF NOT EXISTS idx_managers_telegram_id
    ON public.managers (telegram_id);

-- Active managers filtered by role
CREATE INDEX IF NOT EXISTS idx_managers_role_active
    ON public.managers (role) WHERE is_active = true;

-- ============================================================
-- 3. Permissions (same pattern as call_bot schema)
-- ============================================================

GRANT ALL ON public.managers TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon, authenticated, service_role;

COMMIT;
```

**Step 2: Apply migration to test Supabase**

Run migration in Supabase SQL Editor for the test project. Verify table exists:
```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'managers'
ORDER BY ordinal_position;
```

**Step 3: Commit**

```bash
git add db/migrations/003_managers.sql
git commit -m "feat: add 003_managers.sql migration for public.managers table"
```

---

### Task 2: Enum — `ManagerRole`

**Files:**
- Create: `call_bot/models/enums.py`
- Test: `tests/models/test_enums.py`

**Step 1: Write the failing test**

```python
"""Tests for ManagerRole enum."""

import pytest

from call_bot.models.enums import ManagerRole


class TestManagerRole:
    def test_values(self) -> None:
        assert ManagerRole.OWNER == "owner"
        assert ManagerRole.MANAGER == "manager"
        assert ManagerRole.TRAINEE == "trainee"
        assert ManagerRole.ACCOUNTANT == "accountant"

    def test_is_str(self) -> None:
        assert isinstance(ManagerRole.OWNER, str)

    def test_from_string(self) -> None:
        assert ManagerRole("manager") is ManagerRole.MANAGER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            ManagerRole("invalid")

    def test_has_exactly_four_members(self) -> None:
        assert len(ManagerRole) == 4
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_enums.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.models.enums'`

**Step 3: Write minimal implementation**

```python
"""Role enums for access control."""

from enum import StrEnum


class ManagerRole(StrEnum):
    """Manager roles — stored as text in public.managers."""

    OWNER = "owner"
    MANAGER = "manager"
    TRAINEE = "trainee"
    ACCOUNTANT = "accountant"
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_enums.py -v`
Expected: all 5 PASS

**Step 5: Commit**

```bash
git add call_bot/models/enums.py tests/models/test_enums.py
git commit -m "feat: add ManagerRole StrEnum"
```

---

### Task 3: Model — `Manager`

**Files:**
- Create: `call_bot/models/manager.py`
- Test: `tests/models/test_manager.py`

**Step 1: Write the failing test**

```python
"""Tests for Manager model."""

from datetime import UTC, datetime

import pytest

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


def _now() -> datetime:
    return datetime.now(UTC)


class TestManagerModel:
    def test_create_with_all_fields(self) -> None:
        now = _now()
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            real_name="Anna Ivanova",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=now,
        )
        assert m.id == 1
        assert m.telegram_id == 123456789
        assert m.name == "Anna"
        assert m.real_name == "Anna Ivanova"
        assert m.role is ManagerRole.MANAGER
        assert m.is_active is True
        assert m.created_at == now

    def test_real_name_defaults_to_none(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        assert m.real_name is None

    def test_role_coerced_from_string(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            role="owner",  # type: ignore[arg-type]
            is_active=True,
            created_at=_now(),
        )
        assert m.role is ManagerRole.OWNER

    def test_frozen(self) -> None:
        m = Manager(
            id=1,
            telegram_id=123456789,
            name="Anna",
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=_now(),
        )
        with pytest.raises(Exception):  # noqa: B017
            m.name = "Changed"  # type: ignore[misc]
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_manager.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.models.manager'`

**Step 3: Write minimal implementation**

```python
"""Manager model -- represents a row in public.managers."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from call_bot.models.enums import ManagerRole


class Manager(BaseModel):
    """Frozen Pydantic model for a manager record.

    Stored in public schema (shared between bots).
    """

    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    name: str
    real_name: str | None = None
    role: ManagerRole
    is_active: bool
    created_at: datetime
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_manager.py -v`
Expected: all 4 PASS

**Step 5: Commit**

```bash
git add call_bot/models/manager.py tests/models/test_manager.py
git commit -m "feat: add Manager frozen Pydantic model"
```

---

### Task 4: Protocol — `ManagerReader`

**Files:**
- Modify: `call_bot/services/protocols.py`
- Test: `tests/models/test_protocols.py` (or add to existing protocol tests)

**Step 1: Write the failing test**

```python
"""Tests for ManagerReader protocol compliance."""

from unittest.mock import AsyncMock

from call_bot.services.protocols import ManagerReader


class TestManagerReaderProtocol:
    def test_async_mock_satisfies_protocol(self) -> None:
        mock = AsyncMock()
        mock.get_by_telegram_id = AsyncMock(return_value=None)
        mock.get_active_by_role = AsyncMock(return_value=[])
        assert isinstance(mock, ManagerReader)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_protocols.py::TestManagerReaderProtocol -v`
Expected: FAIL — `ImportError` or `AttributeError` (ManagerReader doesn't exist yet)

**Step 3: Add `ManagerReader` to protocols.py**

Add to `call_bot/services/protocols.py` after `ContactWriter`:

```python
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager


@runtime_checkable
class ManagerReader(Protocol):
    """Read-only access to managers."""

    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None: ...

    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]: ...
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_protocols.py::TestManagerReaderProtocol -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/services/protocols.py tests/models/test_protocols.py
git commit -m "feat: add ManagerReader protocol"
```

---

### Task 5: Repository — `ManagerRepository`

**Files:**
- Create: `call_bot/repositories/manager_repo.py`
- Create: `tests/repositories/test_manager_repo.py`

**Step 1: Write the failing tests**

```python
"""Integration tests for ManagerRepository against real test Supabase."""

from typing import Any

import pytest
import pytest_asyncio

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.protocols import ManagerReader
from supabase import AsyncClient


# ── fixtures ──────────────────────────────────────────────────

async def delete_all_managers(supabase: AsyncClient) -> None:
    await supabase.table("managers").delete().neq("id", 0).execute()


@pytest_asyncio.fixture(autouse=True)
async def _clean_managers(supabase: AsyncClient):  # type: ignore[no-untyped-def]
    await delete_all_managers(supabase)
    yield
    await delete_all_managers(supabase)


@pytest_asyncio.fixture
async def repo(supabase: AsyncClient) -> ManagerRepository:
    return ManagerRepository(supabase)


async def create_test_manager(
    supabase: AsyncClient,
    *,
    telegram_id: int = 111222333,
    name: str = "Test Manager",
    real_name: str | None = None,
    role: str = "manager",
    is_active: bool = True,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "telegram_id": telegram_id,
        "name": name,
        "role": role,
        "is_active": is_active,
    }
    if real_name is not None:
        data["real_name"] = real_name
    response = await supabase.table("managers").insert(data).execute()
    return response.data[0]


# ── protocol compliance ──────────────────────────────────────

class TestManagerRepoProtocol:
    def test_implements_reader(self, repo: ManagerRepository) -> None:
        assert isinstance(repo, ManagerReader)


# ── get_by_telegram_id ───────────────────────────────────────

@pytest.mark.asyncio
class TestGetByTelegramId:
    async def test_found(
        self, repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(supabase, telegram_id=999000111)
        result = await repo.get_by_telegram_id(999000111)
        assert result is not None
        assert isinstance(result, Manager)
        assert result.telegram_id == 999000111

    async def test_not_found_returns_none(
        self, repo: ManagerRepository
    ) -> None:
        result = await repo.get_by_telegram_id(000000000)
        assert result is None

    async def test_returns_correct_role(
        self, repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase, telegram_id=999000222, role="owner"
        )
        result = await repo.get_by_telegram_id(999000222)
        assert result is not None
        assert result.role is ManagerRole.OWNER

    async def test_returns_real_name(
        self, repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase,
            telegram_id=999000333,
            name="Display",
            real_name="Real Name",
        )
        result = await repo.get_by_telegram_id(999000333)
        assert result is not None
        assert result.name == "Display"
        assert result.real_name == "Real Name"


# ── get_active_by_role ───────────────────────────────────────

@pytest.mark.asyncio
class TestGetActiveByRole:
    async def test_returns_active_managers(
        self, repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase, telegram_id=100, name="Active", role="manager"
        )
        await create_test_manager(
            supabase, telegram_id=200, name="Inactive", role="manager",
            is_active=False,
        )
        result = await repo.get_active_by_role(ManagerRole.MANAGER)
        assert len(result) == 1
        assert result[0].telegram_id == 100

    async def test_filters_by_role(
        self, repo: ManagerRepository, supabase: AsyncClient
    ) -> None:
        await create_test_manager(
            supabase, telegram_id=300, role="manager"
        )
        await create_test_manager(
            supabase, telegram_id=400, role="owner"
        )
        managers = await repo.get_active_by_role(ManagerRole.MANAGER)
        tg_ids = [m.telegram_id for m in managers]
        assert 300 in tg_ids
        assert 400 not in tg_ids

    async def test_empty_result(
        self, repo: ManagerRepository
    ) -> None:
        result = await repo.get_active_by_role(ManagerRole.ACCOUNTANT)
        assert result == []
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/repositories/test_manager_repo.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.repositories.manager_repo'`

**Step 3: Write minimal implementation**

```python
"""Manager repository -- data access layer for public.managers."""

from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from supabase import AsyncClient


class ManagerRepository:
    """Thin Supabase wrapper for managers table (public schema)."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None:
        """Get manager by Telegram ID. Returns None if not found."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("telegram_id", telegram_id)
            .execute()
        )
        if not response.data:
            return None
        return Manager.model_validate(response.data[0])

    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]:
        """Get all active managers with the given role."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("role", role)
            .eq("is_active", True)
            .execute()
        )
        return [Manager.model_validate(row) for row in response.data]
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/repositories/test_manager_repo.py -v`
Expected: all 8 PASS

**Step 5: Commit**

```bash
git add call_bot/repositories/manager_repo.py tests/repositories/test_manager_repo.py
git commit -m "feat: add ManagerRepository with get_by_telegram_id and get_active_by_role"
```

---

### Task 6: DI Provider — `ManagerProvider`

**Files:**
- Create: `call_bot/providers/manager.py`
- Test: `tests/providers/test_manager_provider.py`

**Step 1: Write the failing test**

```python
"""Tests for ManagerProvider DI wiring."""

from unittest.mock import AsyncMock

import pytest

from call_bot.providers.manager import ManagerProvider
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.protocols import ManagerReader
from dishka import Provider


class TestManagerProvider:
    def test_is_provider(self) -> None:
        assert issubclass(ManagerProvider, Provider)

    def test_manager_repo_returns_repository(self) -> None:
        provider = ManagerProvider()
        client = AsyncMock()
        result = provider.manager_repo(client)
        assert isinstance(result, ManagerRepository)

    def test_manager_repo_satisfies_reader_protocol(self) -> None:
        provider = ManagerProvider()
        client = AsyncMock()
        result = provider.manager_repo(client)
        assert isinstance(result, ManagerReader)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/providers/test_manager_provider.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

```python
"""Manager DI provider — repository + protocol alias."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.protocols import ManagerReader
from supabase import AsyncClient


class ManagerProvider(Provider):
    """REQUEST scope: ManagerRepository exposed as ManagerReader."""

    scope = Scope.REQUEST

    @provide
    def manager_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[ManagerRepository, ManagerReader]:
        """Create ManagerRepository, exposed as both concrete and protocol."""
        return ManagerRepository(client)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/providers/test_manager_provider.py -v`
Expected: all 3 PASS

**Step 5: Verify auto-discovery picks it up**

```python
# Quick check — run in pytest or as a script
from call_bot.providers import get_all_providers
providers = get_all_providers()
class_names = [type(p).__name__ for p in providers]
assert "ManagerProvider" in class_names
```

**Step 6: Commit**

```bash
git add call_bot/providers/manager.py tests/providers/test_manager_provider.py
git commit -m "feat: add ManagerProvider with auto-discovery"
```

---

### Task 7: Hypothesis strategies + cleanup

**Files:**
- Modify: `tests/strategies.py` — add manager strategies
- Modify: `tests/conftest.py` — add `delete_all_managers` to cleanup

**Step 1: Add manager strategies to `tests/strategies.py`**

```python
# Manager field strategies
from call_bot.models.enums import ManagerRole

telegram_ids = st.integers(min_value=1, max_value=2**63 - 1)
manager_names = st.text(min_size=1, max_size=100)
manager_roles = st.sampled_from(list(ManagerRole))
```

**Step 2: Add `create_test_manager` helper and cleanup to `tests/conftest.py`**

Add to `delete_all()`:
```python
async def delete_all(supabase: AsyncClient) -> None:
    """Delete all test data."""
    await supabase.schema(DB_SCHEMA).table("contacts").delete().neq("id", 0).execute()
    await supabase.table("managers").delete().neq("id", 0).execute()
```

Add helper:
```python
async def create_test_manager(
    supabase: AsyncClient,
    *,
    telegram_id: int = 111222333,
    name: str = "Test Manager",
    real_name: str | None = None,
    role: str = "manager",
    is_active: bool = True,
) -> Manager:
    """Create a test manager in public.managers."""
    data: dict[str, Any] = {
        "telegram_id": telegram_id,
        "name": name,
        "role": role,
        "is_active": is_active,
    }
    if real_name is not None:
        data["real_name"] = real_name
    response = await supabase.table("managers").insert(data).execute()
    return Manager.model_validate(response.data[0])
```

**Step 3: Update repo tests to use shared helper**

Refactor `tests/repositories/test_manager_repo.py` — replace local `create_test_manager` with import from `tests.conftest`.

**Step 4: Run full test suite**

Run: `pytest -v`
Expected: all PASS

**Step 5: Commit**

```bash
git add tests/strategies.py tests/conftest.py tests/repositories/test_manager_repo.py
git commit -m "feat: add manager test strategies and shared helpers"
```

---

### Task 8: Post-work — /lint → /test → /test-quality → /audit → /commit → /progress

Run the mandatory post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md

---

## Summary

| Task | What | Files |
|------|------|-------|
| 1 | Migration SQL | `db/migrations/003_managers.sql` |
| 2 | ManagerRole enum | `call_bot/models/enums.py` |
| 3 | Manager model | `call_bot/models/manager.py` |
| 4 | ManagerReader protocol | `call_bot/services/protocols.py` |
| 5 | ManagerRepository | `call_bot/repositories/manager_repo.py` |
| 6 | ManagerProvider (DI) | `call_bot/providers/manager.py` |
| 7 | Test strategies + cleanup | `tests/strategies.py`, `tests/conftest.py` |
| 8 | Post-work sequence | lint, test, audit, commit, progress |
