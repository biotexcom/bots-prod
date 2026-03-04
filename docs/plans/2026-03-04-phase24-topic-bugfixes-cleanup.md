# Phase 24: Topic Bugfixes + Cleanup + Renames

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Fix message tracking bugs, refactor DevBootstrapService to layered architecture, rename files for clarity, fix role filter.

**Architecture:** Bugfixes follow existing FSMMessageTracker pattern. DevLoadService refactored from direct AsyncClient to protocol-based DI. Renames align file/router names with domain terminology.

**Tech Stack:** aiogram, Dishka DI, Supabase, pytest-asyncio

---

## Task 1: Fix error tracking — catch ImportValidationError in handler

**Problem:** `topic_error_handler` in `errors.py` sends error replies via raw `message.answer()` — not tracked by FSMMessageTracker. "Очистить" doesn't delete these.

**Fix:** Catch `ImportValidationError` in `on_csv_received` where tracker exists. Delete `errors.py` and its registration.

**Files:**
- Modify: `call_bot/features/topic/handlers/upload.py:69-92`
- Delete: `call_bot/features/topic/errors.py`
- Modify: `call_bot/features/topic/handlers/__init__.py:5,26`

**Step 1: Modify `on_csv_received` in `upload.py`**

Add `try/except ImportValidationError` around `import_service.import_csv(content)`. On error, reply via `tracker.send_and_track()` and reset FSM state:

```python
# upload.py — inside on_csv_received, replace lines 73-92 with:
from call_bot.errors import ImportValidationError

# ... (existing code up to content = buf.read())

try:
    result = await import_service.import_csv(content)
except ImportValidationError as exc:
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        TopicTemplates.import_error(exc.message),
        message_thread_id=message.message_thread_id,
    )
    await state.set_state(None)
    return

await state.set_state(None)

logger.info(
    "topic_csv_import_completed",
    total=result.total,
    imported=result.imported,
    skipped=result.skipped,
)

await tracker.send_and_track(
    message.bot,
    message.chat.id,
    TopicTemplates.import_result(
        total=result.total,
        imported=result.imported,
        skipped=result.skipped,
    ),
    message_thread_id=message.message_thread_id,
)
```

Key changes:
- `import ImportValidationError` at top of file
- `try/except` around `import_csv`
- `state.clear()` → `state.set_state(None)` — preserves `tracked_msg_ids`

**Step 2: Delete `errors.py`**

Delete file: `call_bot/features/topic/errors.py`

**Step 3: Update `handlers/__init__.py`**

Remove import and registration:

```python
# Before:
from call_bot.features.topic.errors import topic_error_handler
# ...
router.errors.register(topic_error_handler)

# After: remove both lines entirely
```

**Step 4: Run tests**

Run: `pytest tests/features/topic/ -v`

**Step 5: Commit**

```bash
git add -A && git commit -m "fix: catch ImportValidationError in handler, track error replies via FSMMessageTracker"
```

---

## Task 2: Fix `state.clear()` in `add_manager.py`

**Problem:** `add_manager.py:73` calls `state.clear()` which wipes `tracked_msg_ids`. Same bug as upload.

**Files:**
- Modify: `call_bot/features/topic/handlers/add_manager.py:73`

**Step 1: Replace `state.clear()` with `state.set_state(None)`**

```python
# add_manager.py:73
# Before:
await state.clear()
# After:
await state.set_state(None)
```

**Step 2: Run tests**

Run: `pytest tests/features/topic/ -v`

**Step 3: Commit**

```bash
git add call_bot/features/topic/handlers/add_manager.py && git commit -m "fix: preserve tracked_msg_ids in add_manager handler"
```

---

## Task 3: Rename handler files and router names

**Renames:**
1. `handlers/managers.py` → `trainee_list.py`, router `"topic_managers"` → `"topic_trainee_list"`
2. `handlers/add_manager.py` → `add_trainee.py`, router `"topic_add_manager"` → `"topic_add_trainee"`
3. `handlers/upload.py` — router `"topic_upload"` → `"topic_upload_csv"`

**Files:**
- Rename: `call_bot/features/topic/handlers/managers.py` → `trainee_list.py`
- Rename: `call_bot/features/topic/handlers/add_manager.py` → `add_trainee.py`
- Modify: `call_bot/features/topic/handlers/upload.py:20` — router name
- Modify: `call_bot/features/topic/handlers/__init__.py` — imports

**Step 1: Rename files**

```bash
cd call_bot/features/topic/handlers
git mv managers.py trainee_list.py
git mv add_manager.py add_trainee.py
```

**Step 2: Update router names inside renamed files**

In `trainee_list.py`:
```python
# Before:
router = Router(name="topic_managers")
# After:
router = Router(name="topic_trainee_list")
```

In `add_trainee.py`:
```python
# Before:
router = Router(name="topic_add_manager")
# After:
router = Router(name="topic_add_trainee")
```

In `upload.py`:
```python
# Before:
router = Router(name="topic_upload")
# After:
router = Router(name="topic_upload_csv")
```

**Step 3: Update `handlers/__init__.py` imports**

```python
# Before:
from call_bot.features.topic.handlers.add_manager import (
    create_router as create_add_manager_router,
)
from call_bot.features.topic.handlers.managers import (
    create_router as create_managers_router,
)

# After:
from call_bot.features.topic.handlers.add_trainee import (
    create_router as create_add_trainee_router,
)
from call_bot.features.topic.handlers.trainee_list import (
    create_router as create_trainee_list_router,
)
```

And in `register_all()`:
```python
# Before:
router.include_router(create_add_manager_router())
router.include_router(create_managers_router())

# After:
router.include_router(create_add_trainee_router())
router.include_router(create_trainee_list_router())
```

**Step 4: Update test imports**

Search and update all test files importing from old paths:
- `tests/features/topic/handlers/test_managers.py` — update import path
- Any other test files referencing old module names

**Step 5: Run tests**

Run: `pytest tests/ -v`

**Step 6: Commit**

```bash
git add -A && git commit -m "refactor: rename topic handler files to match domain terminology"
```

---

## Task 4: Rename `dev_tunnel.py` → `ngrok_tunnel.py`

**Files:**
- Rename: `call_bot/dev_tunnel.py` → `call_bot/ngrok_tunnel.py`
- Modify: `main.py:29` — update import

**Step 1: Rename file**

```bash
git mv call_bot/dev_tunnel.py call_bot/ngrok_tunnel.py
```

**Step 2: Update import in `main.py`**

```python
# Before:
from call_bot.dev_tunnel import stop_tunnel, start_tunnel
# After:
from call_bot.ngrok_tunnel import start_tunnel, stop_tunnel
```

**Step 3: Run tests**

Run: `pytest tests/ -v`

**Step 4: Commit**

```bash
git add -A && git commit -m "refactor: rename dev_tunnel to ngrok_tunnel"
```

---

## Task 5: Refactor DevBootstrapService → DevLoadService (layered architecture)

**Problem:** `DevBootstrapService` uses `AsyncClient` directly — violates architecture rule 6. Need protocols + repository methods.

**Files:**
- Modify: `call_bot/repositories/protocols.py` — add `ContactBulkDeleter`, `ManagerBulkWriter`, `ManagerBulkDeleter`
- Modify: `call_bot/repositories/contact_repo.py` — add `delete_all()`
- Modify: `call_bot/repositories/manager_repo.py` — add `upsert()`, `delete_by_telegram_ids()`
- Rename+rewrite: `call_bot/services/dev_bootstrap.py` → `call_bot/services/dev_load.py`
- Modify: `call_bot/providers/contact.py` — add `ContactBulkDeleter` to AnyOf
- Modify: `call_bot/providers/manager.py` — add `ManagerBulkWriter`, `ManagerBulkDeleter` to AnyOf
- Rename+modify: `call_bot/providers/dev_bootstrap.py` → `call_bot/providers/dev_load.py`
- Modify: `main.py` — update imports

**Step 1: Add protocols to `repositories/protocols.py`**

```python
@runtime_checkable
class ContactBulkDeleter(Protocol):
    """DevLoadService — delete all contacts."""

    async def delete_all(self) -> None: ...


@runtime_checkable
class ManagerBulkWriter(Protocol):
    """DevLoadService — upsert managers."""

    async def upsert(self, row: dict[str, Any]) -> None: ...


@runtime_checkable
class ManagerBulkDeleter(Protocol):
    """DevLoadService — delete managers by telegram_id."""

    async def delete_by_telegram_ids(self, telegram_ids: list[int]) -> None: ...
```

**Step 2: Add repository methods**

In `contact_repo.py`:
```python
async def delete_all(self) -> None:
    """Delete all contacts. Used by DevLoadService on shutdown."""
    await self._table().delete().neq("id", 0).execute()
```

In `manager_repo.py`:
```python
async def upsert(self, row: dict[str, Any]) -> None:
    """Upsert a single manager by telegram_id. Idempotent."""
    await self._client.table("managers").upsert(
        row, on_conflict="telegram_id"
    ).execute()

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
```

**Step 3: Update providers — add new protocols to AnyOf**

In `providers/contact.py`:
```python
from call_bot.repositories.protocols import (
    ContactBatchReader,
    ContactBulkDeleter,
    ContactBulkWriter,
    ContactByIdReader,
    ContactPhoneChecker,
)

# In AnyOf:
) -> AnyOf[
    ContactRepository,
    ContactBatchReader,
    ContactPhoneChecker,
    ContactByIdReader,
    ContactBulkWriter,
    ContactBulkDeleter,
]:
```

In `providers/manager.py`:
```python
from call_bot.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
)

# In AnyOf:
) -> AnyOf[
    ManagerRepository,
    ManagerAuthChecker,
    ManagerRoleReader,
    ManagerListReader,
    ManagerActiveWriter,
    ManagerBulkWriter,
    ManagerBulkDeleter,
]:
```

**Step 4: Rewrite service — `dev_bootstrap.py` → `dev_load.py`**

```bash
git mv call_bot/services/dev_bootstrap.py call_bot/services/dev_load.py
```

New content for `dev_load.py`:
```python
"""Dev data loader — seeds managers on startup, cleans up on shutdown."""

from dataclasses import dataclass
from typing import Any

import structlog

from call_bot.repositories.protocols import (
    ContactBulkDeleter,
    ManagerBulkDeleter,
    ManagerBulkWriter,
)

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ManagerSeed:
    """One manager to seed into DB."""

    telegram_id: int
    name: str
    role: str
    sip_line: str | None = None


class DevLoadService:
    """Seeds managers on startup, removes managers + contacts on shutdown."""

    __slots__ = (
        "_contact_deleter",
        "_manager_deleter",
        "_manager_writer",
        "_seeded_tg_ids",
    )

    def __init__(
        self,
        *,
        manager_writer: ManagerBulkWriter,
        manager_deleter: ManagerBulkDeleter,
        contact_deleter: ContactBulkDeleter,
    ) -> None:
        self._manager_writer = manager_writer
        self._manager_deleter = manager_deleter
        self._contact_deleter = contact_deleter
        self._seeded_tg_ids: list[int] = []

    async def seed_managers(self, managers: list[ManagerSeed]) -> None:
        """Upsert managers into public.managers. Idempotent."""
        for m in managers:
            row: dict[str, Any] = {
                "telegram_id": m.telegram_id,
                "name": m.name,
                "role": m.role,
                "is_active": True,
            }
            if m.sip_line:
                row["sip_line"] = m.sip_line
            await self._manager_writer.upsert(row)
            self._seeded_tg_ids.append(m.telegram_id)
        logger.info("dev_managers_seeded", count=len(managers))

    async def cleanup(self) -> None:
        """Delete seeded managers and all contacts."""
        if self._seeded_tg_ids:
            await self._manager_deleter.delete_by_telegram_ids(self._seeded_tg_ids)
            logger.info("dev_managers_cleaned", count=len(self._seeded_tg_ids))
            self._seeded_tg_ids.clear()
        await self._contact_deleter.delete_all()
        logger.info("dev_contacts_cleaned")
```

**Step 5: Rename and rewrite provider**

```bash
git mv call_bot/providers/dev_bootstrap.py call_bot/providers/dev_load.py
```

New content for `dev_load.py`:
```python
"""Dev load DI provider — APP scope."""

from dishka import Provider, Scope, provide

from call_bot.repositories.protocols import (
    ContactBulkDeleter,
    ManagerBulkDeleter,
    ManagerBulkWriter,
)
from call_bot.services.dev_load import DevLoadService


class DevLoadProvider(Provider):
    """APP scope: DevLoadService."""

    @provide(scope=Scope.APP)
    def dev_load(
        self,
        manager_writer: ManagerBulkWriter,
        manager_deleter: ManagerBulkDeleter,
        contact_deleter: ContactBulkDeleter,
    ) -> DevLoadService:
        """DevLoadService — uses protocol-based dependencies."""
        return DevLoadService(
            manager_writer=manager_writer,
            manager_deleter=manager_deleter,
            contact_deleter=contact_deleter,
        )
```

**Step 6: Update `main.py`**

```python
# Before:
from call_bot.services.dev_bootstrap import DevBootstrapService, ManagerSeed
# After:
from call_bot.services.dev_load import DevLoadService, ManagerSeed

# Before (line 120):
bootstrap: DevBootstrapService | None = None
# After:
bootstrap: DevLoadService | None = None

# Before (line 127):
bootstrap = await container.get(DevBootstrapService)
# After:
bootstrap = await container.get(DevLoadService)

# Before (line 144):
await bootstrap.cleanup_managers()
# After:
await bootstrap.cleanup()
```

**Step 7: Update test imports**

Update all test files that import from `dev_bootstrap`:
- `tests/providers/test_providers.py` — `DevBootstrapProvider` → `DevLoadProvider`

**Step 8: Run tests**

Run: `pytest tests/ -v`

**Step 9: Commit**

```bash
git add -A && git commit -m "refactor: DevBootstrapService → DevLoadService with protocol-based DI"
```

---

## Task 6: Fix batch role filter — `ManagerRole.MANAGER` → `ManagerRole.TRAINEE`

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:42`
- Modify: `main.py:65` — dev seed role

**Step 1: Fix `batch_list.py`**

```python
# Before (line 42):
managers = await manager_reader.get_active_by_role(ManagerRole.MANAGER)
# After:
managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
```

**Step 2: Fix dev seed role in `main.py`**

```python
# Before (line 65):
role="manager",
# After:
role="trainee",
```

**Step 3: Update tests using `ManagerRole.MANAGER` for batch fixtures**

Files to check and update where `ManagerRole.MANAGER` is used for trainee/batch test fixtures:
- `tests/features/test_batch_list.py:43`
- `tests/features/test_start.py:38`
- `tests/scenarios/test_manager_flow.py:42`
- `tests/features/manager/test_access_middleware.py:23`
- `tests/features/topic/handlers/test_managers.py:64`

Change `ManagerRole.MANAGER` → `ManagerRole.TRAINEE` only where the test creates a trainee fixture that needs to appear in batch queries.

**Step 4: Run tests**

Run: `pytest tests/ -v`

**Step 5: Commit**

```bash
git add -A && git commit -m "fix: batch filter uses ManagerRole.TRAINEE, align dev seed"
```

---

## Task 7: Update rules to match new code

**Files:**
- Modify: `.claude/rules/development-plan.md` — mark Phase 24 done, remove task list
- Modify: `.claude/rules/architecture.md` — update project structure (renamed files)
- Modify: `.claude/rules/handlers.md` — update rule 29 (managers.py → trainee_list.py), update rule 12/13

**Step 1: Update `architecture.md` project structure**

Renames in the tree:
- `dev_tunnel.py` → `ngrok_tunnel.py`
- `services/dev_bootstrap.py` → `services/dev_load.py`
- `providers/dev_bootstrap.py` → `providers/dev_load.py`
- `handlers/managers.py` → `handlers/trainee_list.py`
- `handlers/add_manager.py` → `handlers/add_trainee.py`
- `DevBootstrapService` → `DevLoadService`
- `DevBootstrapProvider` → `DevLoadProvider`
- Add new protocols: `ContactBulkDeleter`, `ManagerBulkWriter`, `ManagerBulkDeleter`
- Add new repo methods: `contact_repo.delete_all()`, `manager_repo.upsert()`, `manager_repo.delete_by_telegram_ids()`

**Step 2: Update `handlers.md`**

- Rule 13: already updated (expected errors in FSM handlers)
- Rule 19: already updated (all replies via tracker)
- Rule 29: rename reference `handlers/managers.py` → `handlers/trainee_list.py`
- Remove topic_error_handler references if any

**Step 3: Update `development-plan.md`**

Mark Phase 24 done. Remove task items. Add Phase 25 placeholder if needed.

**Step 4: Commit**

```bash
git add -A && git commit -m "docs: update rules for Phase 24 changes"
```

---

## Post-phase: run full cycle

Per CLAUDE.md post-work command sequence:
1. `/lint`
2. `/test`
3. `/test-quality`
4. `/audit`
5. `/commit`
6. `/progress`
