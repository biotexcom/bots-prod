# Phase 39: Models + Repos Extraction — Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract `Manager`, `ManagerRole`, `ManagerRepository`, and Manager-related protocols from `call_bot/` to `libs/` so both `call_bot/` and future `visa_bot/` share the same manager infrastructure.

**Architecture:** Move shared models (`Manager`, `ManagerRole`) to `libs/models/`, Manager-related protocols to `libs/repositories/protocols.py`, and `ManagerRepository` to `libs/repositories/manager_repo.py`. Domain-specific enums (`BloodType`, `City`, `CesareanCount`) and Contact-related protocols stay in `call_bot/`. Old import paths get re-exports for a clean transition.

**Tech Stack:** Python 3.13+, Pydantic BaseModel, Protocol (runtime_checkable), structlog, stamina, httpx, Supabase AsyncClient, pytest-asyncio, pytest-xdist

**Source spec:** `docs/plans/2026-03-13-monorepo-libs-extraction.md` — Пункты 8 (models) и 9 (repositories).

**Rules to update after implementation:** `architecture.md`, `project-structure.md`

---

## File Structure

### New files to create

| File | Responsibility |
|------|----------------|
| `libs/models/__init__.py` | Package init, re-exports `Manager`, `ManagerRole` |
| `libs/models/enums.py` | `ManagerRole(StrEnum)` — shared roles for all bots |
| `libs/models/manager.py` | `Manager(BaseModel, frozen)` — shared manager model |
| `libs/repositories/__init__.py` | Package init |
| `libs/repositories/protocols.py` | Manager-related ISP protocols (6 protocols) |
| `libs/repositories/manager_repo.py` | `ManagerRepository` — Supabase wrapper for `public.managers` |

### Files to modify (production)

| File | What changes |
|------|-------------|
| `call_bot/models/enums.py` | Remove `ManagerRole`, keep `BloodType`, `City`, `CesareanCount` |
| `call_bot/models/manager.py` | Replace with re-export from `libs.models.manager` |
| `call_bot/repositories/protocols.py` | Remove 6 Manager protocols, keep 5 Contact protocols. Remove `Manager`/`ManagerRole` imports |
| `call_bot/repositories/manager_repo.py` | Replace with re-export from `libs.repositories.manager_repo` |
| `call_bot/providers/manager.py` | Update imports to `libs.repositories` |
| `call_bot/providers/dev_load.py` | Update `ManagerRepository` import to `libs.repositories` |

### Files to modify (tests)

| File | What changes |
|------|-------------|
| `tests/strategies.py` | Update `ManagerRole` import |
| `tests/conftest.py` | Update `Manager` import |
| `tests/models/test_manager.py` | Update imports |
| `tests/models/test_manager_hypothesis.py` | Update imports |
| `tests/models/test_enums.py` | Update imports, split Manager vs domain enum tests |
| `tests/models/test_protocols.py` | Update protocol imports |
| `tests/repositories/test_manager_repo.py` | Update imports |
| `tests/providers/test_providers.py` | Update imports |
| `tests/providers/test_manager_provider.py` | Update imports |
| `tests/features/test_onboarding.py` | Update imports |
| `tests/features/test_batch_list.py` | Update imports |
| `tests/features/test_start.py` | Update imports |
| `tests/features/manager/test_access_middleware.py` | Update imports |
| `tests/features/topic/test_handlers.py` | Update imports |
| `tests/features/topic/handlers/test_managers.py` | Update imports |
| `tests/features/topic/test_topic_access.py` | Update imports |
| `tests/scenarios/test_topic_flow.py` | Update imports |
| `tests/scenarios/test_manager_flow.py` | Update imports |
| `tests/test_integration_smoke.py` | Update imports |

### Files that stay untouched (import via re-export)

These files import `Manager`/`ManagerRole`/protocols from `call_bot.*` paths. They continue to work via re-exports in `call_bot/models/manager.py`, `call_bot/models/enums.py`, `call_bot/repositories/protocols.py`. We update their imports anyway for consistency (libs is the canonical source).

---

## Chunk 1: Models Extraction

### Task 1: Create `libs/models/enums.py` — ManagerRole

**Files:**
- Create: `libs/models/__init__.py`
- Create: `libs/models/enums.py`

- [ ] **Step 1: Create `libs/models/__init__.py`**

```python
"""Shared models for the monorepo."""
```

- [ ] **Step 2: Create `libs/models/enums.py` with ManagerRole**

```python
"""Shared enums for access control across all bots."""

from enum import StrEnum


class ManagerRole(StrEnum):
    """Manager roles — stored as text in public.managers."""

    OWNER = "owner"
    MANAGER = "manager"
    TRAINEE = "trainee"
    ACCOUNTANT = "accountant"
```

Exact copy of `ManagerRole` from `call_bot/models/enums.py`. Source spec showed OPERATOR added and MANAGER/ACCOUNTANT removed — deferred to visa-bot phase to avoid DB migration and breaking existing data.

- [ ] **Step 3: Verify import works**

Run: `python -c "from libs.models.enums import ManagerRole; print(list(ManagerRole))"`
Expected: `['owner', 'manager', 'trainee', 'accountant']`

---

### Task 2: Create `libs/models/manager.py` — Manager model

**Files:**
- Create: `libs/models/manager.py`

- [ ] **Step 1: Create `libs/models/manager.py`**

```python
"""Manager model -- represents a row in public.managers."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from libs.models.enums import ManagerRole


class Manager(BaseModel):
    """Frozen Pydantic model for a manager record.

    Stored in public schema (shared between bots).
    """

    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    name: str
    real_name: str | None = None
    email: str | None = None
    password: str | None = None
    role: ManagerRole
    is_active: bool
    created_at: datetime
```

Exact copy from `call_bot/models/manager.py`, only import path changed: `call_bot.models.enums` → `libs.models.enums`.

- [ ] **Step 2: Update `libs/models/__init__.py` with re-exports**

```python
"""Shared models for the monorepo."""

from libs.models.enums import ManagerRole
from libs.models.manager import Manager

__all__ = ["Manager", "ManagerRole"]
```

- [ ] **Step 3: Verify import works**

Run: `python -c "from libs.models import Manager, ManagerRole; print(Manager.__name__, list(ManagerRole))"`
Expected: `Manager ['owner', 'manager', 'trainee', 'accountant']`

---

### Task 3: Update `call_bot/models/enums.py` — remove ManagerRole, add re-export

**Files:**
- Modify: `call_bot/models/enums.py`

- [ ] **Step 1: Replace ManagerRole definition with re-export**

Remove the `ManagerRole` class from `call_bot/models/enums.py`. Add re-export at the top so existing `from call_bot.models.enums import ManagerRole` still works:

```python
"""Domain enums for access control and contact fields."""

from enum import StrEnum

from libs.models.enums import ManagerRole  # re-export from libs

__all__ = ["ManagerRole", "BloodType", "City", "CesareanCount"]


class BloodType(StrEnum):
    """Blood type values stored in contacts."""

    I_POS = "I+"
    I_NEG = "I-"
    II_POS = "II+"
    II_NEG = "II-"
    III_POS = "III+"
    III_NEG = "III-"
    IV_POS = "IV+"
    IV_NEG = "IV-"
    UNKNOWN = "bilmayman"  # Русский: не знаю


class City(StrEnum):
    """Uzbekistan regions stored in contacts."""

    TASHKENT = "Toshkent"
    ANDIJAN = "Andijon"
    BUKHARA = "Buxoro"
    JIZZAKH = "Jizzax"
    KASHKADARYA = "Qashqadaryo"
    NAVOI = "Navoiy"
    NAMANGAN = "Namangan"
    SAMARKAND = "Samarqand"
    SURKHANDARYA = "Surxondaryo"
    SYRDARYA = "Sirdaryo"
    TASHKENT_REGION = "Toshkent v."
    FERGANA = "Farg'ona"
    KHOREZM = "Xorazm"
    KARAKALPAKSTAN = "Qoraqalpog'iston"


class CesareanCount(StrEnum):
    """Cesarean count values stored in contacts."""

    ZERO = "0"
    ONE = "1"
    TWO = "2"
    MORE = "ko'proq"
```

- [ ] **Step 2: Verify re-export works**

Run: `python -c "from call_bot.models.enums import ManagerRole, BloodType; print(ManagerRole.OWNER, BloodType.I_POS)"`
Expected: `owner I+`

---

### Task 4: Update `call_bot/models/manager.py` — re-export from libs

**Files:**
- Modify: `call_bot/models/manager.py`

- [ ] **Step 1: Replace file contents with re-export**

```python
"""Manager model — re-exported from libs for backward compatibility."""

from libs.models.manager import Manager

__all__ = ["Manager"]
```

- [ ] **Step 2: Verify re-export works**

Run: `python -c "from call_bot.models.manager import Manager; print(Manager.model_fields.keys())"`
Expected: `dict_keys(['id', 'telegram_id', 'name', 'real_name', 'email', 'password', 'role', 'is_active', 'created_at'])`

---

### Task 5: Update production imports to use `libs.models` directly

**Files to modify** (update `from call_bot.models.enums import ManagerRole` → `from libs.models.enums import ManagerRole`, and `from call_bot.models.manager import Manager` → `from libs.models.manager import Manager`):

- [ ] **Step 1: Update `call_bot/features/topic/middleware/topic_access.py`**

Change:
```python
from call_bot.models.enums import ManagerRole
```
To:
```python
from libs.models.enums import ManagerRole
```

- [ ] **Step 3: Update `call_bot/features/topic/handlers/trainee_list.py`**

Change:
```python
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
```
To:
```python
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
```

- [ ] **Step 4: Update `call_bot/features/trainee/dialog/windows/batch_list.py`**

Change:
```python
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
```
To:
```python
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
```

- [ ] **Step 5: Update `call_bot/features/trainee/dialog/windows/onboarding.py`**

Change:
```python
from call_bot.models.manager import Manager
```
To:
```python
from libs.models.manager import Manager
```

- [ ] **Step 6: Run linting to verify no broken imports**

Run: `python -m ruff check call_bot/ libs/ --select E,F,I`
Expected: No import errors (E, F, I categories)

---

### Task 6: Update test imports to use `libs.models` directly

- [ ] **Step 1: Update `tests/strategies.py`**

Change:
```python
from call_bot.models.enums import ManagerRole
```
To:
```python
from libs.models.enums import ManagerRole
```

- [ ] **Step 2: Update `tests/conftest.py`**

Change:
```python
from call_bot.models.manager import Manager
```
To:
```python
from libs.models.manager import Manager
```

- [ ] **Step 3: Update all remaining test files**

For each file below, apply the same pattern — `call_bot.models.enums.ManagerRole` → `libs.models.enums.ManagerRole`, `call_bot.models.manager.Manager` → `libs.models.manager.Manager`:

- `tests/models/test_manager.py`
- `tests/models/test_manager_hypothesis.py`
- `tests/models/test_enums.py` (only the `ManagerRole` import; keep `BloodType`/`City`/`CesareanCount` from `call_bot.models.enums`)
- `tests/repositories/test_manager_repo.py`
- `tests/providers/test_manager_provider.py`
- `tests/features/test_onboarding.py`
- `tests/features/test_batch_list.py`
- `tests/features/test_start.py`
- `tests/features/manager/test_access_middleware.py`
- `tests/features/topic/test_handlers.py`
- `tests/features/topic/handlers/test_managers.py`
- `tests/features/topic/test_topic_access.py`
- `tests/scenarios/test_topic_flow.py`
- `tests/scenarios/test_manager_flow.py`
- `tests/test_integration_smoke.py`

- [ ] **Step 4: Run full test suite**

Run: `pytest tests/ -x -q`
Expected: All tests pass. Zero import errors.

- [ ] **Step 5: Commit models extraction**

```bash
git add libs/models/ call_bot/models/enums.py call_bot/models/manager.py tests/
git commit -m "extract Manager and ManagerRole to libs/models/ for monorepo sharing (Phase 39)"
```

---

## Chunk 2: Repositories Extraction

### Task 7: Create `libs/repositories/protocols.py` — Manager protocols

**Files:**
- Create: `libs/repositories/__init__.py`
- Create: `libs/repositories/protocols.py`

- [ ] **Step 1: Create `libs/repositories/__init__.py`**

```python
"""Shared repositories for the monorepo."""
```

- [ ] **Step 2: Create `libs/repositories/protocols.py` with 6 Manager protocols**

```python
"""Repository protocols for Manager — ISP-split by consumer use-case."""

from typing import Any, Protocol, runtime_checkable

from libs.models.enums import ManagerRole
from libs.models.manager import Manager


@runtime_checkable
class ManagerAuthChecker(Protocol):
    """Access middleware — check if user is registered manager."""

    async def get_by_telegram_id(self, telegram_id: int) -> Manager | None: ...


@runtime_checkable
class ManagerRoleReader(Protocol):
    """BatchService — get active managers for position calc."""

    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]: ...


@runtime_checkable
class ManagerListReader(Protocol):
    """Manager management — list + detail views."""

    async def get_all(self) -> list[Manager]: ...
    async def get_by_id(self, manager_id: int) -> Manager | None: ...


@runtime_checkable
class ManagerActiveWriter(Protocol):
    """Manager management — activate/deactivate."""

    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager: ...


@runtime_checkable
class ManagerBulkWriter(Protocol):
    """DevLoadService — upsert managers."""

    async def upsert(self, row: dict[str, Any]) -> None: ...


@runtime_checkable
class ManagerBulkDeleter(Protocol):
    """DevLoadService — delete managers by telegram_id."""

    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None: ...
```

- [ ] **Step 3: Verify import works**

Run: `python -c "from libs.repositories.protocols import ManagerAuthChecker; print(ManagerAuthChecker.__name__)"`
Expected: `ManagerAuthChecker`

---

### Task 8: Create `libs/repositories/manager_repo.py` — ManagerRepository

**Files:**
- Create: `libs/repositories/manager_repo.py`

- [ ] **Step 1: Create `libs/repositories/manager_repo.py`**

```python
"""Manager repository -- data access layer for public.managers."""

from typing import Any

import httpx
import stamina
import structlog

from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from supabase import AsyncClient

logger = structlog.get_logger(__name__)

_RETRY = stamina.retry(
    on=(httpx.ConnectError, httpx.TimeoutException),
    attempts=3,
    timeout=10,
)


class ManagerRepository:
    """Thin Supabase wrapper for managers table (public schema)."""

    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    @_RETRY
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
        logger.debug("manager_fetched", telegram_id=telegram_id, found=True)
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def get_active_by_role(self, role: ManagerRole) -> list[Manager]:
        """Get all active managers with the given role."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("role", role)
            .eq("is_active", True)
            .execute()
        )
        logger.debug(
            "active_managers_fetched",
            role=role.value,
            count=len(response.data),
        )
        return [Manager.model_validate(row) for row in response.data]

    @_RETRY
    async def get_all(self) -> list[Manager]:
        """All managers, ordered: active first, then by id."""
        response = (
            await self._client.table("managers")
            .select("*")
            .order("is_active", desc=True)
            .order("id")
            .execute()
        )
        logger.debug("all_managers_fetched", count=len(response.data))
        return [Manager.model_validate(row) for row in response.data]

    @_RETRY
    async def get_by_id(self, manager_id: int) -> Manager | None:
        """Get manager by DB id."""
        response = (
            await self._client.table("managers")
            .select("*")
            .eq("id", manager_id)
            .execute()
        )
        if not response.data:
            return None
        logger.debug("manager_by_id_fetched", manager_id=manager_id, found=True)
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def update_active(self, manager_id: int, *, is_active: bool) -> Manager:
        """Toggle manager active status. Returns updated Manager."""
        response = (
            await self._client.table("managers")
            .update({"is_active": is_active})
            .eq("id", manager_id)
            .execute()
        )
        logger.debug(
            "manager_active_updated",
            manager_id=manager_id,
            is_active=is_active,
        )
        return Manager.model_validate(response.data[0])

    @_RETRY
    async def upsert(self, row: dict[str, Any]) -> None:
        """Upsert a single manager by telegram_id. Idempotent."""
        await (
            self._client.table("managers")
            .upsert(row, on_conflict="telegram_id")
            .execute()
        )
        logger.debug("manager_upserted", telegram_id=row.get("telegram_id"))

    @_RETRY
    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None:
        """Delete managers by telegram_id list."""
        if not telegram_ids:
            return
        await (
            self._client.table("managers")
            .delete()
            .in_("telegram_id", telegram_ids)
            .execute()
        )
        logger.debug("managers_deleted", count=len(telegram_ids))
```

Copy from `call_bot/repositories/manager_repo.py` with import paths changed to `libs.models` and docstring fixed ("trainee" → "manager" — correct for shared lib).

- [ ] **Step 2: Verify import works**

Run: `python -c "from libs.repositories.manager_repo import ManagerRepository; print(ManagerRepository.__slots__)"`
Expected: `('_client',)`

---

### Task 9: Update `call_bot/repositories/` — re-exports and cleanup

**Files:**
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/repositories/manager_repo.py`

- [ ] **Step 1: Replace `call_bot/repositories/manager_repo.py` with re-export**

```python
"""Manager repository — re-exported from libs for backward compatibility."""

from libs.repositories.manager_repo import ManagerRepository

__all__ = ["ManagerRepository"]
```

- [ ] **Step 2: Update `call_bot/repositories/protocols.py` — remove Manager protocols, add re-exports**

Remove the 6 Manager protocol classes. Keep the 5 Contact protocol classes. Add re-exports at top:

```python
"""Repository protocols — ISP-split by consumer use-case."""

from typing import Any, Protocol, runtime_checkable

from call_bot.models.contact import Contact

# Manager protocols re-exported from libs (canonical source)
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
)

__all__ = [
    # Contact protocols (call_bot-specific)
    "ContactBatchReader",
    "ContactPhoneChecker",
    "ContactByIdReader",
    "ContactBulkWriter",
    "ContactBulkDeleter",
    # Manager protocols (re-exported from libs)
    "ManagerAuthChecker",
    "ManagerRoleReader",
    "ManagerListReader",
    "ManagerActiveWriter",
    "ManagerBulkWriter",
    "ManagerBulkDeleter",
]


@runtime_checkable
class ContactBatchReader(Protocol):
    """BatchService — circular batch fetching."""

    async def get_batch_after(self, after_id: int, count: int) -> list[Contact]: ...
    async def count_all(self) -> int: ...
    async def get_id_at_offset(self, offset: int) -> int: ...


@runtime_checkable
class ContactPhoneChecker(Protocol):
    """ImportService — check existing phones before import."""

    async def get_existing_phones(self, phones: list[str]) -> set[str]: ...


@runtime_checkable
class ContactByIdReader(Protocol):
    """Dialog getters — fetch single contact by ID."""

    async def get_by_id(self, contact_id: int) -> Contact: ...


@runtime_checkable
class ContactBulkWriter(Protocol):
    """ImportService — bulk insert new contacts."""

    async def bulk_insert(self, rows: list[dict[str, Any]]) -> int: ...


@runtime_checkable
class ContactBulkDeleter(Protocol):
    """DevLoadService — delete all contacts."""

    async def delete_all(self) -> None: ...
```

- [ ] **Step 3: Verify re-exports work**

Run: `python -c "from call_bot.repositories.protocols import ManagerAuthChecker, ContactBatchReader; print(ManagerAuthChecker.__name__, ContactBatchReader.__name__)"`
Expected: `ManagerAuthChecker ContactBatchReader`

---

### Task 10: Update production imports to use `libs.repositories` directly

- [ ] **Step 1: Update `call_bot/providers/manager.py`**

Change:
```python
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
)
```
To:
```python
from libs.repositories.manager_repo import ManagerRepository
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
)
```

- [ ] **Step 2: Update `call_bot/providers/dev_load.py`**

Change:
```python
from call_bot.repositories.manager_repo import ManagerRepository
```
To:
```python
from libs.repositories.manager_repo import ManagerRepository
```

- [ ] **Step 3: Update `call_bot/features/topic/middleware/topic_access.py`**

Change:
```python
from call_bot.repositories.protocols import ManagerAuthChecker
```
To:
```python
from libs.repositories.protocols import ManagerAuthChecker
```

- [ ] **Step 4: Update `call_bot/features/trainee/middleware/access.py`**

Change:
```python
from call_bot.repositories.protocols import ManagerAuthChecker
```
To:
```python
from libs.repositories.protocols import ManagerAuthChecker
```

- [ ] **Step 5: Update `call_bot/features/trainee/dialog/windows/batch_list.py`**

Change:
```python
from call_bot.repositories.protocols import ManagerRoleReader
```
To:
```python
from libs.repositories.protocols import ManagerRoleReader
```

- [ ] **Step 6: Update `call_bot/features/topic/handlers/trainee_list.py`**

Change:
```python
from call_bot.repositories.protocols import ManagerActiveWriter, ManagerListReader
```
To:
```python
from libs.repositories.protocols import ManagerActiveWriter, ManagerListReader
```

- [ ] **Step 7: Update `call_bot/features/topic/handlers/add_trainee/get_password.py`**

Change:
```python
from call_bot.repositories.protocols import ManagerBulkWriter
```
To:
```python
from libs.repositories.protocols import ManagerBulkWriter
```

- [ ] **Step 8: Run linting**

Run: `python -m ruff check call_bot/ libs/ --select E,F,I`
Expected: No import errors

---

### Task 11: Update test imports to use `libs.repositories` directly

- [ ] **Step 1: Update all test files with Manager protocol/repo imports**

For each file below, change `call_bot.repositories.manager_repo.ManagerRepository` → `libs.repositories.manager_repo.ManagerRepository` and `call_bot.repositories.protocols.Manager*` → `libs.repositories.protocols.Manager*`:

- `tests/repositories/test_manager_repo.py`
- `tests/providers/test_providers.py`
- `tests/providers/test_manager_provider.py`
- `tests/models/test_protocols.py`
- `tests/features/topic/test_handlers.py`
- `tests/features/topic/handlers/test_managers.py`
- `tests/features/test_start.py`
- `tests/services/test_dev_load.py`
- `tests/scenarios/test_topic_flow.py`
- `tests/scenarios/test_manager_flow.py`
- `tests/test_integration_smoke.py`

Note: Contact protocol imports (`ContactBatchReader`, `ContactPhoneChecker`, etc.) stay as `call_bot.repositories.protocols` — they are call_bot-specific.

- [ ] **Step 2: Run full test suite**

Run: `pytest tests/ -x -q`
Expected: All tests pass

- [ ] **Step 3: Commit repositories extraction**

```bash
git add libs/repositories/ call_bot/repositories/ call_bot/providers/ call_bot/features/ tests/
git commit -m "extract ManagerRepository and Manager protocols to libs/repositories/ (Phase 39)"
```

---

## Chunk 3: Verification and Rules Update

### Task 12: Full validation

- [ ] **Step 1: Verify no `libs → call_bot` dependency violations**

Run: `grep -r "from call_bot" libs/ --include="*.py" | grep -v __pycache__`
Expected: Zero results. `libs/` must not import from `call_bot/`.

- [ ] **Step 2: Verify all re-exports work (backward compat)**

Run:
```bash
python -c "
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.repositories.protocols import ManagerAuthChecker, ManagerRoleReader
from call_bot.repositories.protocols import ManagerListReader, ManagerActiveWriter
from call_bot.repositories.protocols import ManagerBulkWriter, ManagerBulkDeleter
print('All re-exports OK')
"
```
Expected: `All re-exports OK`

- [ ] **Step 3: Run ruff + mypy**

Run: `ruff check call_bot/ libs/ tests/ && python -m mypy call_bot/ libs/`
Expected: No errors

- [ ] **Step 4: Run full test suite with verbose output**

Run: `pytest tests/ -v --tb=short`
Expected: All tests pass

---

### Task 13: Update rules files

- [ ] **Step 1: Update `.claude/rules/project-structure.md`**

Add to the `libs/` section:

```
  models/
    __init__.py                    # Re-exports Manager, ManagerRole
    enums.py                       # ManagerRole(StrEnum) — shared roles
    manager.py                     # Manager(BaseModel, frozen) — shared model
  repositories/
    __init__.py
    protocols.py                   # ManagerAuthChecker, ManagerRoleReader, ManagerListReader, ManagerActiveWriter, ManagerBulkWriter, ManagerBulkDeleter
    manager_repo.py                # ManagerRepository(AsyncClient) — public.managers
```

Update `call_bot/models/` section — note `manager.py` and `enums.py` are now re-exports:

```
  models/contact.py              # Contact(BaseModel, frozen)
  models/enums.py                # BloodType, City, CesareanCount + re-export ManagerRole from libs
  models/manager.py              # Re-export Manager from libs
```

Update `call_bot/repositories/` section:

```
  repositories/
    protocols.py                 # Contact protocols (5) + re-exports Manager protocols (6) from libs
    contact_repo.py              # ContactRepository(AsyncClient) — call_bot.contacts
    manager_repo.py              # Re-export ManagerRepository from libs
```

- [ ] **Step 2: Update `.claude/rules/architecture.md` if needed**

Add note that Manager model/repo/protocols are canonical in `libs/`, re-exported in `call_bot/` for backward compat.

- [ ] **Step 3: Run `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`**

Follow the full post-work command sequence per CLAUDE.md.

---

## Design Decisions

### Why re-exports instead of just updating all imports?

Re-exports (`call_bot/models/manager.py` → `from libs.models.manager import Manager`) ensure:
1. Any import path we missed keeps working — no silent runtime breakage
2. Third-party code or dynamic imports won't break
3. Future phases can remove re-exports once all consumers are migrated

### Why not move Contact to libs too?

Contact is call_bot-specific (stored in `call_bot` schema, uses `CesareanCount`/`BloodType` enums). `visa_bot` will have its own domain models. Only Manager is shared (one `public.managers` table).

### Why update imports eagerly (not rely only on re-exports)?

Re-exports are a safety net, not the goal. Having canonical imports (`libs.models`) everywhere makes dependency direction visible — `grep "from call_bot" libs/` should be zero.

### Performance considerations

- No performance impact — re-exports are just module-level name bindings, resolved once at import time
- `ManagerRepository.__slots__` preserved for memory efficiency
- `stamina.retry` decorator preserved on all repo methods
- `list[Manager]` comprehension in `get_active_by_role()` / `get_all()` — fine, small result sets (tens of managers)
