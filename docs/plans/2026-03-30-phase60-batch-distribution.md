# Phase 60: Batch Distribution — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Atomic contact assignment via `FOR UPDATE SKIP LOCKED` — no more cross-trainee contact overlap.

**Architecture:** Postgres function `assign_batch(p_after_id)` atomically locks+assigns N free contacts after cursor. Status lifecycle in DB (`new` → `assigned` → `called`). Redis keeps call state (results, calling) + `last_contact_id` cursor. DB keeps distribution state (who got what). `calc_start_position()` stays for new trainees. Reconciliation on /start: check Redis for results of assigned contacts, mark called, release rest.

**Tech Stack:** Supabase (Postgres function + RPC), Pydantic, Dishka, aiogram, structlog, stamina, pytest

**Spec:** `docs/call/trainee/batch-distribution.md`

---

## File Map

### Create
| File | Purpose |
|------|---------|
| `db/migrations/call_bot/013_batch_distribution.sql` | ALTER TABLE + indexes + RPC function |

### Modify
| File | What changes |
|------|-------------|
| `call_bot/models/enums.py` | Add `ContactStatus(StrEnum)` |
| `call_bot/models/contact.py` | Add `assigned_to`, `assigned_at`, `last_call_status` |
| `call_bot/repositories/contact_repo.py` | New: `assign_batch` (RPC), `mark_called`, `get_assigned_ids`, `release_assigned`. Remove: `get_batch_after` (replaced by RPC). Keep: `count_all`, `get_id_at_offset` (for calc_start_position) |
| `call_bot/repositories/protocols.py` | New: `ContactCallMarker`, `ContactAssignmentFetcher`, `ContactAssignmentReleaser`. Update: `ContactBatchReader` — replace `get_batch_after` with `assign_batch`, keep `count_all`/`get_id_at_offset` |
| `call_bot/services/batch_service.py` | Update: `get_batch(last_contact_id)` uses `assign_batch` RPC instead of `get_batch_after`. Add: `reconcile_and_release(telegram_id)`. Keep: `calc_start_position()` |
| `call_bot/services/protocols.py` | Update `BatchFetcher`: add `reconcile_and_release`, keep `get_batch` + `calc_start_position` |
| `call_bot/providers/contact.py` | Add new protocols to `AnyOf` |
| `call_bot/providers/batch.py` | Add new deps for `BatchService` |
| `call_bot/features/trainee/handlers/start.py` | Add `reconcile_and_release()` before Redis reset |
| `call_bot/features/trainee/handlers/batch.py` | Replace `get_batch_after` call with `assign_batch` in on_understood/on_new_batch. Keep: `calc_start_position`, `manager_reader`, `last_contact_id` |
| `call_bot/features/trainee/handlers/card.py` | WRONG_PHONE → `mark_called()`. Refresh result → `mark_called()` |
| `call_bot/api/routes/unitalk.py` | After `set_result()` → `mark_called()` |
| `call_bot/features/trainee/render.py` | NOMONEY: `_is_processed()` excludes NOMONEY, `contact_button_style()` returns blue for NOMONEY |
| `tests/strategies.py` | Replace `not_reached` with `assigned` in status strategy |

### Unchanged (no edits needed)
| File | Why unchanged |
|------|---------------|
| `call_bot/repositories/redis_session.py` | `save_batch(telegram_id, batch, last_contact_id)`, `get_last_contact_id()`, `reset_keep_cursor()` — all stay. Cursor still used for sequential traversal. |

### Delete (code removal within files)
| What | Where | Why |
|------|-------|-----|
| `get_batch_after()` | `contact_repo.py` | Replaced by `assign_batch()` RPC |

---

## Task 1: SQL Migration

**Files:**
- Create: `db/migrations/call_bot/013_batch_distribution.sql`

- [ ] **Step 1: Write migration SQL**

```sql
-- 013_batch_distribution.sql
-- Atomic batch assignment via FOR UPDATE SKIP LOCKED
-- Apply: supabase db push --db-url $TEST_DB_URL
-- Apply: supabase db push --db-url $PROD_DB_URL

BEGIN;

-- 1. New columns
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS assigned_to bigint,
    ADD COLUMN IF NOT EXISTS assigned_at timestamptz,
    ADD COLUMN IF NOT EXISTS last_call_status text;

-- 2. Cleanup legacy 'not_reached' BEFORE constraint change
UPDATE call_bot.contacts SET status = 'new' WHERE status = 'not_reached';

-- 3. Update CHECK constraint — add 'assigned', remove 'not_reached'
ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_status_check;

ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_status_check
    CHECK (status IN ('new', 'assigned', 'called'));

-- 4. Index on assigned_to for release/get_assigned queries
CREATE INDEX IF NOT EXISTS idx_contacts_assigned_to
    ON call_bot.contacts (assigned_to)
    WHERE status = 'assigned';

-- 5. Composite index for assign_batch() — status equality + id range scan
-- NOTE: idx_contacts_status from 002 was dropped in 007_drop_orphaned_status_index.sql
CREATE INDEX IF NOT EXISTS idx_contacts_status_id
    ON call_bot.contacts (status, id);

-- 5. RPC function: atomically assign N free contacts
CREATE OR REPLACE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE status = 'new' AND id > p_after_id
        ORDER BY id
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    )
    UPDATE call_bot.contacts c
    SET status = 'assigned',
        assigned_to = p_telegram_id,
        assigned_at = now()
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;

COMMIT;
```

- [ ] **Step 2: Apply to test DB**

```bash
supabase db push --db-url "$TEST_DB_URL"
```

- [ ] **Step 3: Verify migration applied**

Connect to test DB and check:
```sql
SELECT column_name, data_type FROM information_schema.columns
WHERE table_schema = 'call_bot' AND table_name = 'contacts'
ORDER BY ordinal_position;
-- Should include assigned_to, assigned_at, last_call_status

SELECT call_bot.assign_batch(0, 1);
-- Should return empty set (no 'new' contacts or 1 row if data exists)
```

- [ ] **Step 4: Commit**

```bash
git add db/migrations/call_bot/013_batch_distribution.sql
git commit -m "feat(db): add batch distribution migration — columns, index, assign_batch RPC"
```

---

## Task 2: ContactStatus Enum + Contact Model

**Files:**
- Modify: `call_bot/models/enums.py`
- Modify: `call_bot/models/contact.py`
- Modify: `tests/strategies.py`
- Test: `tests/call_bot/models/test_contact.py`

- [ ] **Step 1: Write failing test for ContactStatus enum**

```python
# In tests/call_bot/models/test_enums.py (or existing enum test file)
from call_bot.models.enums import ContactStatus

def test_contact_status_values():
    assert ContactStatus.NEW == "new"
    assert ContactStatus.ASSIGNED == "assigned"
    assert ContactStatus.CALLED == "called"
    assert len(ContactStatus) == 3
```

- [ ] **Step 2: Run test — expect FAIL (ContactStatus not defined)**

```bash
pytest tests/call_bot/models/test_enums.py::test_contact_status_values -v
```

- [ ] **Step 3: Implement ContactStatus enum**

Add to `call_bot/models/enums.py`:
```python
class ContactStatus(StrEnum):
    """Contact distribution status."""
    NEW = "new"
    ASSIGNED = "assigned"
    CALLED = "called"
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Write failing test for Contact model new fields**

```python
# In tests/call_bot/models/test_contact.py
from datetime import datetime, timezone
from call_bot.models.contact import Contact

def test_contact_with_assignment_fields():
    now = datetime.now(timezone.utc)
    c = Contact(
        id=1, phone="+998901234567", status="assigned",
        assigned_to=123456789, assigned_at=now,
        last_call_status="ANSWER",
        created_at=now, updated_at=now,
    )
    assert c.assigned_to == 123456789
    assert c.assigned_at == now
    assert c.last_call_status == "ANSWER"

def test_contact_assignment_fields_default_none():
    now = datetime.now(timezone.utc)
    c = Contact(id=1, phone="+998901234567", created_at=now, updated_at=now)
    assert c.assigned_to is None
    assert c.assigned_at is None
    assert c.last_call_status is None
```

- [ ] **Step 6: Run test — expect FAIL**

- [ ] **Step 7: Add fields to Contact model**

In `call_bot/models/contact.py`:
```python
assigned_to: int | None = None
assigned_at: datetime | None = None
last_call_status: str | None = None
```

- [ ] **Step 8: Run test — expect PASS**

- [ ] **Step 9: Update test strategies**

In `tests/strategies.py`, change:
```python
statuses = st.sampled_from(["new", "assigned", "called"])
```

- [ ] **Step 10: Run all model tests**

```bash
pytest tests/call_bot/models/ -v
```

- [ ] **Step 11: Commit**

```bash
git commit -m "feat: add ContactStatus enum + assignment fields to Contact model"
```

---

## Task 3: Repository — New Methods + Remove Old

**Files:**
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/call_bot/repositories/test_contact_repo.py`

**Prerequisite:** Migration applied to test DB (Task 1).

- [ ] **Step 1: Write failing tests for new repo methods**

```python
# tests/call_bot/repositories/test_contact_repo.py
# Add to existing repo test file.
import pytest

pytestmark = pytest.mark.xdist_group("db")

async def test_assign_batch_returns_contacts(supabase, cleanup_db):
    """assign_batch should atomically assign N free contacts."""
    repo = ContactRepository(supabase)
    # Insert 3 test contacts with status='new'
    await repo.bulk_insert([
        {"phone": "+998900000001", "status": "new"},
        {"phone": "+998900000002", "status": "new"},
        {"phone": "+998900000003", "status": "new"},
    ])
    contacts = await repo.assign_batch(telegram_id=111, count=2)
    assert len(contacts) == 2
    assert all(c.status == "assigned" for c in contacts)
    assert all(c.assigned_to == 111 for c in contacts)

async def test_assign_batch_skips_assigned(supabase, cleanup_db):
    """Already-assigned contacts should not be re-assigned."""
    repo = ContactRepository(supabase)
    await repo.bulk_insert([
        {"phone": "+998900000001", "status": "new"},
        {"phone": "+998900000002", "status": "new"},
    ])
    first = await repo.assign_batch(telegram_id=111, count=2)
    assert len(first) == 2
    second = await repo.assign_batch(telegram_id=222, count=2)
    assert len(second) == 0

async def test_assign_batch_empty_table(supabase, cleanup_db):
    repo = ContactRepository(supabase)
    contacts = await repo.assign_batch(telegram_id=111, count=10)
    assert contacts == []

async def test_mark_called(supabase, cleanup_db):
    repo = ContactRepository(supabase)
    await repo.bulk_insert([{"phone": "+998900000001", "status": "assigned"}])
    # Get the contact id
    all_contacts = await repo.assign_batch(telegram_id=111, count=1)
    # Re-insert for mark test
    await repo.bulk_insert([{"phone": "+998900000099", "status": "assigned"}])
    response = await supabase.schema("call_bot").table("contacts").select("id").eq("phone", "+998900000099").execute()
    cid = response.data[0]["id"]
    await repo.mark_called(cid, "ANSWER")
    contact = await repo.get_by_id(cid)
    assert contact.status == "called"
    assert contact.last_call_status == "ANSWER"

async def test_get_assigned_ids(supabase, cleanup_db):
    repo = ContactRepository(supabase)
    await repo.bulk_insert([
        {"phone": "+998900000001", "status": "new"},
        {"phone": "+998900000002", "status": "new"},
    ])
    assigned = await repo.assign_batch(telegram_id=111, count=2)
    ids = await repo.get_assigned_ids(111)
    assert set(ids) == {c.id for c in assigned}

async def test_release_assigned(supabase, cleanup_db):
    repo = ContactRepository(supabase)
    await repo.bulk_insert([
        {"phone": "+998900000001", "status": "new"},
        {"phone": "+998900000002", "status": "new"},
    ])
    await repo.assign_batch(telegram_id=111, count=2)
    released = await repo.release_assigned(111)
    assert released == 2
    # Verify contacts are back to 'new'
    ids = await repo.get_assigned_ids(111)
    assert ids == []
```

- [ ] **Step 2: Run tests — expect FAIL (methods don't exist)**

```bash
pytest tests/call_bot/repositories/test_contact_repo.py -v -k "assign_batch or mark_called or get_assigned or release_assigned"
```

- [ ] **Step 3: Implement new repository methods**

In `call_bot/repositories/contact_repo.py`:

```python
@_RETRY
async def assign_batch(self, telegram_id: int, count: int, after_id: int = 0) -> list[Contact]:
    """Atomically assign N free contacts via RPC. FOR UPDATE SKIP LOCKED."""
    response = await self._client.schema(DB_SCHEMA).rpc(
        "assign_batch",
        {"p_telegram_id": telegram_id, "p_count": count, "p_after_id": after_id},
    ).execute()
    logger.info("batch_assigned", telegram_id=telegram_id, count=len(response.data), after_id=after_id)
    return [Contact.model_validate(row) for row in response.data]

@_RETRY
async def mark_called(self, contact_id: int, last_call_status: str) -> None:
    """Mark single contact as called. Used by webhook/card/refresh."""
    await (
        self._table()
        .update({
            "status": "called",
            "last_call_status": last_call_status,
        })
        .eq("id", contact_id)
        .execute()
    )
    logger.debug("contact_marked_called", contact_id=contact_id, status=last_call_status)

@_RETRY
async def mark_called_batch(self, updates: list[tuple[int, str]]) -> None:
    """Mark multiple contacts as called in one query. Used by reconcile_and_release."""
    if not updates:
        return
    ids = [cid for cid, _ in updates]
    # Single UPDATE for all — status is the same ("called"), last_call_status varies per contact
    # Use individual updates batched in pipeline for Supabase REST API (no batch UPDATE with CASE)
    for contact_id, status in updates:
        await (
            self._table()
            .update({"status": "called", "last_call_status": status})
            .eq("id", contact_id)
            .execute()
        )
    logger.debug("contacts_marked_called_batch", count=len(updates))

@_RETRY
async def get_assigned_ids(self, telegram_id: int) -> list[int]:
    """Get IDs of contacts currently assigned to a trainee."""
    response = (
        await self._table()
        .select("id")
        .eq("assigned_to", telegram_id)
        .eq("status", "assigned")
        .order("id")
        .execute()
    )
    return [row["id"] for row in response.data]

@_RETRY
async def release_assigned(self, telegram_id: int) -> int:
    """Release all assigned contacts back to 'new'. Returns count released."""
    response = (
        await self._table()
        .update({
            "status": "new",
            "assigned_to": None,
            "assigned_at": None,
        })
        .eq("assigned_to", telegram_id)
        .eq("status", "assigned")
        .execute()
    )
    count = len(response.data)
    logger.info("contacts_released", telegram_id=telegram_id, count=count)
    return count
```

Note on `assign_batch` RPC: if `supabase.schema(DB_SCHEMA).rpc(...)` doesn't work (Supabase Python client may not support schema-scoped RPC), use `supabase.rpc("assign_batch", ...)` and set `search_path` in the function definition: `SET search_path = call_bot, public;`. Verify with context7 `@context7-plugin:docs supabase-py`.

- [ ] **Step 4: Run tests — expect PASS**

- [ ] **Step 5: Remove old method**

Delete from `contact_repo.py`:
- `get_batch_after()` method (replaced by `assign_batch` RPC)
- Keep `count_all()` and `get_id_at_offset()` — still used by `calc_start_position()`

- [ ] **Step 6: Run full repo tests to verify nothing else broke**

```bash
pytest tests/call_bot/repositories/ -v
```

- [ ] **Step 7: Commit**

```bash
git commit -m "feat(repo): add assign_batch/mark_called/release_assigned, remove cursor methods"
```

---

## Task 4: Protocols + BatchService Rewrite

**Files:**
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/services/batch_service.py`
- Test: `tests/call_bot/services/test_batch_service.py`

- [ ] **Step 1: Rewrite repository protocols**

In `call_bot/repositories/protocols.py`, update `ContactBatchReader` and add new protocols:

```python
@runtime_checkable
class ContactBatchReader(Protocol):
    """BatchService — assign + cursor positioning."""
    async def assign_batch(self, telegram_id: int, count: int, after_id: int = 0) -> list[Contact]: ...
    async def count_all(self) -> int: ...
    async def get_id_at_offset(self, offset: int) -> int: ...

@runtime_checkable
class ContactCallMarker(Protocol):
    """Webhook/card/refresh — mark contact as called."""
    async def mark_called(self, contact_id: int, last_call_status: str) -> None: ...
    async def mark_called_batch(self, updates: list[tuple[int, str]]) -> None: ...

@runtime_checkable
class ContactAssignmentFetcher(Protocol):
    """BatchService — get assigned contact IDs for reconciliation."""
    async def get_assigned_ids(self, telegram_id: int) -> list[int]: ...

@runtime_checkable
class ContactAssignmentReleaser(Protocol):
    """BatchService — release assigned contacts back to pool."""
    async def release_assigned(self, telegram_id: int) -> int: ...
```

Update `__all__` to include new protocols. `ContactBatchReader` stays but with `assign_batch` replacing `get_batch_after`.

- [ ] **Step 2: Update service protocol**

In `call_bot/services/protocols.py`, update `BatchFetcher`:

```python
@runtime_checkable
class BatchFetcher(Protocol):
    """Batch list — fetch contact batch + reconciliation."""
    async def get_batch(self, telegram_id: int, last_contact_id: int | None) -> list[Contact]: ...
    async def calc_start_position(self, manager_index: int, manager_count: int) -> int: ...
    async def reconcile_and_release(self, telegram_id: int) -> int: ...
```

- [ ] **Step 3: Write failing tests for new BatchService**

```python
# tests/call_bot/services/test_batch_service.py
from unittest.mock import AsyncMock
import pytest
from call_bot.errors import BatchExhaustedError, CallError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.services.batch_service import BatchService

def _make_service(
    *,
    reader=None, call_marker=None, assignment_releaser=None,
    assignment_fetcher=None, call_state=None,
):
    return BatchService(
        reader=reader or AsyncMock(),
        call_marker=call_marker or AsyncMock(),
        assignment_releaser=assignment_releaser or AsyncMock(),
        assignment_fetcher=assignment_fetcher or AsyncMock(),
        call_state=call_state or AsyncMock(),
    )

async def test_get_batch_assigns_contacts():
    reader = AsyncMock()
    reader.assign_batch.return_value = [_fake_contact(1), _fake_contact(2)]
    svc = _make_service(reader=reader)
    result = await svc.get_batch(telegram_id=111, last_contact_id=50)
    assert len(result) == 2
    reader.assign_batch.assert_called_once_with(111, 10, 50)

async def test_get_batch_raises_exhausted_when_empty():
    reader = AsyncMock()
    reader.assign_batch.return_value = []
    svc = _make_service(reader=reader)
    with pytest.raises(BatchExhaustedError):
        await svc.get_batch(telegram_id=111, last_contact_id=None)

async def test_reconcile_marks_called_and_releases():
    call_marker = AsyncMock()
    assignment_releaser = AsyncMock(return_value=1)
    assignment_fetcher = AsyncMock(return_value=[10, 20, 30])
    call_state = AsyncMock()
    # Contact 10: has ANSWER result, 20: has WRONG_PHONE, 30: no result (or NOMONEY)
    call_state.get_batch_states.return_value = {
        10: ContactState(result=CallResult.ANSWER, cause=16),
        20: ContactState(before_call_error=CallError.WRONG_PHONE),
        30: ContactState(result=CallResult.NOMONEY, cause=16),  # NOMONEY → not called
    }
    svc = _make_service(
        call_marker=call_marker, assignment_releaser=assignment_releaser,
        assignment_fetcher=assignment_fetcher, call_state=call_state,
    )
    marked = await svc.reconcile_and_release(111)
    assert marked == 2
    call_marker.mark_called_batch.assert_called_once_with(
        [(10, "ANSWER"), (20, "WRONG_PHONE")],
    )
    assignment_releaser.release_assigned.assert_called_once_with(111)

async def test_reconcile_no_assigned():
    assignment_fetcher = AsyncMock(return_value=[])
    svc = _make_service(assignment_fetcher=assignment_fetcher)
    marked = await svc.reconcile_and_release(111)
    assert marked == 0
```

Helper `_fake_contact` to be added at top of test file:
```python
from datetime import datetime, timezone
from call_bot.models.contact import Contact

def _fake_contact(cid: int) -> Contact:
    now = datetime.now(timezone.utc)
    return Contact(id=cid, phone=f"+99890000000{cid}", created_at=now, updated_at=now)
```

- [ ] **Step 4: Run tests — expect FAIL**

- [ ] **Step 5: Rewrite BatchService**

```python
"""Batch service — atomic contact assignment + reconciliation."""

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError, CallError
from call_bot.models.contact import Contact
from call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactCallMarker,
)
from call_bot.repositories.redis_call_state import RedisCallState

logger = structlog.get_logger(__name__)


class BatchService:
    """Assigns contact batches and reconciles on session reset."""

    __slots__ = (
        "_reader",
        "_call_marker",
        "_assignment_releaser",
        "_assignment_fetcher",
        "_call_state",
    )

    def __init__(
        self,
        reader: ContactBatchReader,
        call_marker: ContactCallMarker,
        assignment_releaser: ContactAssignmentReleaser,
        assignment_fetcher: ContactAssignmentFetcher,
        call_state: RedisCallState,
    ) -> None:
        self._reader = reader
        self._call_marker = call_marker
        self._assignment_releaser = assignment_releaser
        self._assignment_fetcher = assignment_fetcher
        self._call_state = call_state

    async def get_batch(self, telegram_id: int, last_contact_id: int | None) -> list[Contact]:
        """Atomically assign BATCH_SIZE free contacts after cursor.

        Wraps around at end of table. Raises BatchExhaustedError if no contacts.
        """
        after_id = 0 if last_contact_id is None else last_contact_id
        contacts = await self._reader.assign_batch(telegram_id, BATCH_SIZE, after_id)
        # Wrap around: cursor reached the end → start from beginning
        if not contacts and last_contact_id:
            contacts = await self._reader.assign_batch(telegram_id, BATCH_SIZE, 0)
        if not contacts:
            logger.warning("batch_exhausted", telegram_id=telegram_id)
            raise BatchExhaustedError
        logger.info("batch_delivered", telegram_id=telegram_id, count=len(contacts), after_id=after_id)
        return contacts

    async def calc_start_position(
        self, manager_index: int, manager_count: int,
    ) -> int:
        """Calculate starting contact_id for trainee spread."""
        if manager_count == 0:
            return 0
        total = await self._reader.count_all()
        if total == 0:
            return 0
        offset = (total // manager_count) * manager_index
        start_id = await self._reader.get_id_at_offset(offset)
        logger.info(
            "start_position_calculated",
            manager_index=manager_index,
            manager_count=manager_count,
            start_id=start_id,
        )
        return start_id

    async def reconcile_and_release(self, telegram_id: int) -> int:
        """Check Redis for results of assigned contacts, mark called, release rest.

        Uses get_batch_states() for single hmget call instead of N get_state() calls.
        Returns number of contacts marked as called.
        """
        assigned_ids = await self._assignment_fetcher.get_assigned_ids(telegram_id)
        if not assigned_ids:
            return 0

        # Single hmget for all assigned contacts
        states = await self._call_state.get_batch_states(telegram_id, assigned_ids)

        # Collect contacts with real call results (not system errors)
        # NOMONEY = system error (no money on account), not a contact result → stays assigned
        updates: list[tuple[int, str]] = []
        for cid in assigned_ids:
            state = states.get(cid, ContactState())
            if state.result is not None and state.result != CallResult.NOMONEY:
                updates.append((cid, state.result.value))
            elif state.before_call_error == CallError.WRONG_PHONE:
                updates.append((cid, "WRONG_PHONE"))

        # Mark called (batch) + release remaining — independent, run in parallel
        async with asyncio.TaskGroup() as tg:
            if updates:
                tg.create_task(self._call_marker.mark_called_batch(updates))
            release_task = tg.create_task(
                self._assignment_releaser.release_assigned(telegram_id),
            )
        released = release_task.result()
        marked = len(updates)
        logger.info(
            "reconciled_and_released",
            telegram_id=telegram_id,
            marked=marked,
            released=released,
        )
        return marked
```

- [ ] **Step 6: Run tests — expect PASS**

- [ ] **Step 7: Commit**

```bash
git commit -m "feat: rewrite protocols + BatchService for atomic assignment"
```

---

## ~~Task 5: RedisTraineeSession~~ — SKIPPED (no changes needed)

RedisTraineeSession stays as-is. `save_batch(telegram_id, batch, last_contact_id)`, `get_last_contact_id()`, `reset_keep_cursor()` — all remain unchanged. Cursor-based traversal continues to work with `assign_batch(p_after_id)`.

---

## Task 6: Provider Wiring

**Files:**
- Modify: `call_bot/providers/contact.py`
- Modify: `call_bot/providers/batch.py`
- Test: `tests/call_bot/providers/`

- [ ] **Step 1: Update ContactProvider**

```python
from call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactBulkDeleter,
    ContactBulkWriter,
    ContactByIdReader,
    ContactCallMarker,
    ContactPhoneChecker,
)

class ContactProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def contact_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[
        ContactRepository,
        ContactBatchReader,
        ContactCallMarker,
        ContactAssignmentFetcher,
        ContactAssignmentReleaser,
        ContactPhoneChecker,
        ContactBulkWriter,
        ContactBulkDeleter,
    ]:
        return ContactRepository(client)

    @provide(scope=Scope.APP)
    def contact_reader_app(
        self,
        client: AsyncClient,
    ) -> AnyOf[ContactByIdReader, ContactCallMarker]:
        """APP-scope for webhook (stateless, wraps APP-scope client)."""
        return ContactRepository(client)
```

Note: `ContactCallMarker` added to APP scope too — webhook handler (FastAPI) may need it at APP scope depending on Dishka setup. If DishkaRoute provides REQUEST scope, it works from REQUEST too. Provide at both scopes for safety.

- [ ] **Step 2: Update BatchProvider**

```python
from call_bot.repositories.protocols import (
    ContactAssignmentFetcher,
    ContactAssignmentReleaser,
    ContactBatchReader,
    ContactCallMarker,
)
from call_bot.repositories.redis_call_state import RedisCallState

class BatchProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def batch_service(
        self,
        assigner: ContactBatchReader,
        call_marker: ContactCallMarker,
        assignment_releaser: ContactAssignmentReleaser,
        assignment_reader: ContactAssignmentFetcher,
        call_state: RedisCallState,
    ) -> AnyOf[BatchService, BatchFetcher]:
        return BatchService(
            assigner=assigner,
            call_marker=call_marker,
            assignment_releaser=assignment_releaser,
            assignment_reader=assignment_reader,
            call_state=call_state,
        )
```

- [ ] **Step 3: Run provider tests**

```bash
pytest tests/call_bot/providers/ -v
```

- [ ] **Step 4: Commit**

```bash
git commit -m "feat(di): wire new batch distribution protocols into providers"
```

---

## Task 7: Handler Updates — /start + Batch

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Test: `tests/call_bot/features/trainee/handlers/test_start.py`
- Test: `tests/call_bot/features/trainee/handlers/test_batch.py`

- [ ] **Step 1: Update /start handler**

```python
async def cmd_start(
    message: Message,
    session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
) -> None:
    assert message.from_user is not None
    telegram_id = message.from_user.id

    # Reconcile: mark called contacts from Redis, release rest to pool
    await batch_service.reconcile_and_release(telegram_id)

    # Partial reset — keep last_contact_id for cursor resume
    await session.reset_keep_cursor(telegram_id)
    await call_state.reset(telegram_id)

    # Message 1: instruction
    await message.answer(OnboardingTemplates.help_instruction())

    # Message 2: "Understood" button
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=OnboardingTemplates.btn_understood(),
            callback_data=TraineeAction(action="understood").pack(),
        ),
    ]])
    msg = await message.answer(OnboardingTemplates.ready_prompt(), reply_markup=kb)
    await session.save_msg_id(telegram_id, msg.message_id)
    logger.info("start_onboarding_sent", telegram_id=telegram_id)
```

- [ ] **Step 2: Update batch handlers**

`on_understood` — two changes:
1. `batch_service.get_batch(last_contact_id=last_id)` → `batch_service.get_batch(telegram_id=telegram_id, last_contact_id=last_id)` — new `telegram_id` param for RPC
2. Rest of handler logic stays the same (calc_start_position for new trainees, cursor resume for returning)

`on_new_batch` — same change: add `telegram_id` to `get_batch` call:
`batch_service.get_batch(telegram_id=telegram_id, last_contact_id=last_id)`

- [ ] **Step 3: Update handler tests**

Update MockHolder/TestProvider to provide `BatchFetcher` with `reconcile_and_release` method added. Existing tests for `on_understood`/`on_new_batch` should still pass since signatures don't change.

- [ ] **Step 4: Run tests**

```bash
pytest tests/call_bot/features/trainee/handlers/ -v
```

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(handlers): update /start + batch handlers for atomic assignment"
```

---

## Task 8: Webhook + Card + Refresh — mark_called

**Files:**
- Modify: `call_bot/api/routes/unitalk.py`
- Modify: `call_bot/features/trainee/handlers/card.py`
- Test: corresponding test files

- [ ] **Step 1: Update webhook handler**

In `call_bot/api/routes/unitalk.py`, add `ContactCallMarker` dep and call after `set_result`:

```python
from call_bot.repositories.protocols import ContactCallMarker

@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_call_end(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    call_marker: FromDishka[ContactCallMarker],  # NEW
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
) -> Response:
    # ... existing code up to set_result ...

    # After storing in Redis, mark in DB (skip NOMONEY — system error, not contact result)
    if payload.call.state != "NOMONEY":
        try:
            await call_marker.mark_called(contact_id, payload.call.state)
        except Exception:
            logger.exception(
                "webhook_mark_called_failed",
                contact_id=contact_id,
                status=payload.call.state,
            )

    # ... rest of handler (render card) ...
```

- [ ] **Step 2: Update card handler — WRONG_PHONE**

In `card.py` `on_call`, after WRONG_PHONE error detection, add `mark_called`:

```python
# Add ContactCallMarker to handler deps
call_marker: FromDishka[ContactCallMarker],

# In the error handling, after set_error for WRONG_PHONE:
if error == CallError.WRONG_PHONE:
    await call_marker.mark_called(contact_id, "WRONG_PHONE")
```

Note: only WRONG_PHONE gets mark_called. SIP_NOT_FOUND, SIP_BUSY, API_DOWN, NOMONEY do NOT — system errors, not contact results.

- [ ] **Step 3: Update card handler — on_refresh result found**

In `card.py` `on_refresh`, after `call_state.set_result(...)`, add:

```python
call_marker: FromDishka[ContactCallMarker],

# After set_result (when final result found):
await call_marker.mark_called(contact_id, final.state)
```

- [ ] **Step 4: Update tests**

- Webhook tests: add `call_marker` mock to MockHolder, assert `mark_called` called with correct args
- Card tests: assert `mark_called` called for WRONG_PHONE, NOT called for SIP errors
- Refresh tests: assert `mark_called` called when result found

- [ ] **Step 5: Run all affected tests**

```bash
pytest tests/call_bot/api/ tests/call_bot/features/trainee/handlers/test_card.py -v
```

- [ ] **Step 6: Commit**

```bash
git commit -m "feat: add mark_called to webhook/card/refresh handlers"
```

---

## Task 8b: NOMONEY — system error, not processed

**Files:**
- Modify: `call_bot/features/trainee/render.py`
- Test: `tests/call_bot/features/trainee/test_render.py`

NOMONEY means "no money on Unitalk account" — system error like SIP_NOT_FOUND. Contact not at fault, call didn't really happen. Should NOT be `called`, button stays **blue** in batch list.

- [ ] **Step 1: Write failing tests**

```python
from call_bot.models.enums import CallResult
from call_bot.features.trainee.render import _is_processed, contact_button_style

def test_nomoney_not_processed():
    state = ContactState(result=CallResult.NOMONEY, cause=16)
    assert not _is_processed(state)

def test_nomoney_button_blue():
    state = ContactState(result=CallResult.NOMONEY, cause=16)
    assert contact_button_style(state) == "primary"
```

- [ ] **Step 2: Run tests — expect FAIL (NOMONEY is currently processed + red)**

- [ ] **Step 3: Update `_is_processed()`**

```python
def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made."""
    if state.before_call_error == CallError.WRONG_PHONE:
        return True
    if state.result is None:
        return False
    # NOMONEY = system error (no money on account), not a contact result
    return state.result != CallResult.NOMONEY
```

- [ ] **Step 4: Update `contact_button_style()`**

```python
def contact_button_style(state: ContactState) -> str:
    if state.result is not None:
        if state.result == CallResult.NOMONEY:
            return "primary"  # system error, not contact's fault → blue
        return "success" if state.result == CallResult.ANSWER else "danger"
    if state.before_call_error == CallError.WRONG_PHONE:
        return "danger"
    return "primary"
```

- [ ] **Step 5: Run tests — expect PASS**

- [ ] **Step 6: Run all render tests**

```bash
pytest tests/call_bot/features/trainee/test_render.py -v
```

- [ ] **Step 7: Commit**

```bash
git commit -m "fix: NOMONEY is system error — not processed, button stays blue"
```

---

## ~~Task 9: Data Migration Script~~ — REMOVED

No migration script needed. Trainees keep their `last_contact_id` cursor in Redis — they continue from where they left off. Already-called contacts (without `called` status) will be encountered when the cursor wraps around, but by then the new system will mark them `called` via webhooks. Temporary overlap is acceptable.

---

## Task 10: Cleanup + Rules Sync

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/database.md`

- [ ] **Step 1: Update project-structure.md**

In the `contact_repo.py` line, update methods list. In `redis_session.py` line, update description. In `batch_service.py` line, update description. Add new protocols to `protocols.py` description.

- [ ] **Step 2: Update handlers.md**

Update rule about batch handler: remove mention of `calc_start_position`. Note that `/start` uses `reconcile_and_release`.

- [ ] **Step 3: Update database.md**

Add rule about `assign_batch` RPC function and `FOR UPDATE SKIP LOCKED` pattern.

- [ ] **Step 4: Run full test suite**

```bash
pytest -x -v
```

- [ ] **Step 5: Run /lint, /test-quality, /audit**

Per mandatory post-work sequence.

- [ ] **Step 6: Commit**

```bash
git commit -m "docs: update rules for batch distribution phase"
```

---

## Deployment Checklist

1. Apply SQL migration to **prod**: `supabase db push --db-url $PROD_DB_URL`
2. Deploy new code — trainees continue from their `last_contact_id` cursor, no downtime
3. Verify: check logs for `batch_assigned`, `reconciled_and_released` events
4. Monitor: no `batch_exhausted` warnings (unless DB is actually empty)

## Post-Implementation Rules Sync

| File | What to update |
|------|---------------|
| `project-structure.md` | New repo methods, removed methods, updated BatchService, new protocols |
| `handlers.md` | /start uses reconcile_and_release before reset, assign_batch RPC in batch handler |
| `database.md` | Add assign_batch RPC, FOR UPDATE SKIP LOCKED pattern |
| `CLAUDE.md` | Move Phase 60 from upcoming to completed |
