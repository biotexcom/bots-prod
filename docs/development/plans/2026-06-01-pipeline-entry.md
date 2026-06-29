# Pipeline Entry Implementation Plan

> **For agentic workers:** Execute with `superpowers:executing-plans`, task-by-task in MAIN CONTEXT (subagents FORBIDDEN in the Execute step per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax.

**Goal:** Wire the three "this woman is a candidate" actions (`🟢 Хочет в программу`, `💬 Думает`, `➕ Добавить анкету`) so each one atomically puts the contact into «Потенциальные» — status + `added_to_pipeline` event + `pipeline_added_at` marker, all-or-nothing.

**Architecture:** Approach A — transaction in Python, mirroring `potential/services/callback_service.py::ReturnToQueueService`. `call_bot` owns the `contacts` table; the `potential`-domain `added_to_pipeline` event is reached through a NEW `libs` Protocol `PipelineEntryWriter` (implemented by `potential`'s `CandidateEventsRepository`, injected into a new `call_bot` `PipelineEntryService`) so `call_bot` never imports `potential`. A single `PipelineEntryService.record_on_conn` is the sole owner of the always-paired (event + marker) write; both entry points call it inside their own transaction.

**Tech Stack:** Python 3.13, asyncpg (`pool.acquire()` + `conn.transaction()`), Dishka DI (`AnyOf` + `@runtime_checkable` Protocol), aiogram 3.x, FastAPI (`DishkaRoute`), structlog, pytest-asyncio (real Postgres for repo/E2E, `MockTelegramBot` for handlers).

---

## Read before executing — Skill audit trail (MANDATORY)

Skills READ in main context during planning:
- `postgres-patterns` — phase adds conn-aware repo methods + transactions (§14 txn-via-context-manager, §13 catch specific asyncpg exceptions, §1 `$1` params).
- `python-layered-architecture` + `references/unit-of-work.md` — cross-project seam via Protocol placed with the consumer; atomic multi-repo write; no auto-commit; "Protocol lives with the consumer" rule for the new `libs` Protocol.
- `error-handling-patterns` — handler error matrix (InfraError → reply + `logger.exception` + return), "log OR raise not both", never catch `PostgresError` inside the `conn.transaction()` body (suppresses rollback), `raise X from e`.
- `async-python-patterns` — `pool.acquire()` async-CM lifecycle; no external I/O inside the txn; fire-and-forget render strong-ref set (already in place).
- `structured-logging` — snake_case event names, structured kwargs, `*_started`/`*_added` pair, no secrets (PII allowed per project `logging.md` §2).
- `fastapi-patterns` — webapp `POST /contact` is a write endpoint; DB failure → 500 + log; domain errors → HTTPException; route stays thin.
- `python-testing-strategies` — pyramid (unit service / repo integration / handler integration / E2E scenario), `AsyncMock(spec=...)`, mock at boundary, real DB for repo tests.
- `test-quality` — edge cases: first-cycle vs multi-cycle payload, rollback-on-failure, double-click, status mapping.

Skills SKIPPED with proof:
- `python-design-patterns` — no new class hierarchy/abstraction beyond one service + one Protocol that mirror an existing proven pattern (`ReturnToQueueService`).
- `python-performance` — no hot loop / data-structure choice; one extra indexed lookup per disposition.
- `python-idioms` — no new idiom surface beyond existing style.
- `docker-patterns`, `docker-networking-images` — File Map has no Dockerfile/compose change.
- `redis-patterns` — no Redis schema/data-structure change (existing best-effort render path unchanged).
- `telegram-features` — handler keeps its `TraineeAction` filter; only adds a `@flags.callback_answer(pre=False)` toast already covered by `handlers.md` §12 (re-read that rule, not the skill).

---

## Architecture facts verified against code (read these before touching anything)

1. **Cross-project seam already exists in reverse.** `libs/repositories/protocols.py` holds shared Protocols. `call_bot`'s `ContactRepository` implements `ContactReturnToQueueWriter`/`ContactArchiveWriter` (defined in `libs`), and `potential` services inject them (`potential/providers/callback_service.py`). This phase does the MIRROR: a `libs` Protocol implemented by `potential`'s repo, injected into a `call_bot` service.
2. **Single shared Dishka container** (`main.py:253` — `make_async_container(*get_libs_providers(), *get_call_providers(), *get_ad_providers(), *get_potential_providers(), *get_qa_providers(), FastapiProvider())`). So a Protocol provided by `potential`'s `CandidateEventsProvider` is resolvable in BOTH aiogram-handler scope AND FastAPI-request scope. The E2E harness (`tests/mock_server/e2e_harness.py:150`) uses the same full set.
3. **Provider auto-discovery** (`call_bot/providers/__init__.py` → `discover_providers`). A NEW file under `call_bot/providers/` with a `Provider` subclass is auto-registered — zero edits elsewhere.
4. **`apply_disposition` RPC** (`db/migrations/call_bot/001_init.sql`): sets `status = 'archived'` ONLY when `p_increment_streak AND noanswer_streak+1 >= 5`. `wants_program`/`thinking` pass `increment_streak=False` → `status = p_status` (hot/warm). The RPC does **not** touch `pipeline_added_at`. Returns the new streak (`integer`).
5. **List query** (`potential/repositories/contact_potential_repo.py:53-72`): `WHERE assigned_to = $1 AND status IN ('hot','warm') AND pipeline_added_at IS NOT NULL ORDER BY pipeline_added_at DESC, id DESC`. The NULL marker is exactly what hides the bug-affected contacts. `assign_*`/`apply_disposition` never touch `assigned_to`, so the contact stays the trainee's.
6. **`replace_contact_phones` RPC** is a plain `SELECT * FROM call_bot.replace_contact_phones($1, $2::jsonb)` — callable on any connection.
7. **`candidate_events.contact_id` has no CASCADE FK** (`call_bot/005`); a fresh `contact_id` never fails the event INSERT.
8. **`idx_unique_contact_returned_to_queue`** (partial UNIQUE) guarantees ≤1 `contact_returned_to_queue` event per contact → the `previous_queue_return_event_id` lookup yields 0 or 1.
9. **No UNIQUE index on `added_to_pipeline`** — repeated inserts are allowed by design (multi-cycle re-entry); no dedup needed.

## Two deliberate refinements of the design doc (apply these, not the literal design text)

- **R1 — marker owned solely by `record_on_conn`.** Design §4 had `create_contact_on_conn` set `pipeline_added_at = now()` in the INSERT *and* `record_on_conn` set it again. Instead: `create_contact_on_conn` does NOT set the marker; `PipelineEntryService.record_on_conn` is the single owner of the (event + marker) pair for BOTH entry points. Identical observable behaviour, one invariant location, no double-write. (Within the uncommitted txn the row is briefly hot-without-marker — fine, it is atomic.)
- **R2 — targeted conn-scoped lookup for `previous_queue_return_event_id`.** Design §4 said reuse `get_for_contact` (pool, loads ALL events). Instead, `add_to_pipeline_on_conn` runs ONE indexed query on the SAME `conn`: `SELECT id FROM call_bot.candidate_events WHERE contact_id=$1 AND event_type='contact_returned_to_queue' ORDER BY created_at DESC, id DESC LIMIT 1`. Avoids a second pool acquire mid-transaction and avoids loading the whole event history.

## File map

**Create:**
- `call_bot/services/pipeline_entry.py` — `PipelineEntryService.record_on_conn` (event + marker, single owner).
- `call_bot/providers/pipeline_entry.py` — `PipelineEntryProvider` (REQUEST scope, auto-discovered).
- `tests/call_bot/services/test_pipeline_entry_service.py` — unit.
- `tests/call_bot/repositories/test_contact_repo_pipeline.py` — repo integration (conn-aware contact writers).
- `tests/potential/repositories/test_candidate_events_pipeline.py` — repo integration (`add_to_pipeline_on_conn`).
- `tests/call_bot/scenarios/test_pipeline_entry_e2e.py` — E2E happy + failure + multi-cycle (disposition path).
- `docs/potential/logging-events.md` — event registry (new).

**Modify:**
- `libs/repositories/protocols.py` — add `PipelineEntryWriter`.
- `potential/repositories/candidate_events_repo.py` — add `add_to_pipeline_on_conn`.
- `potential/providers/candidate_events.py` — add `PipelineEntryWriter` to the `AnyOf`.
- `call_bot/repositories/contact_repo.py` — add `apply_disposition_on_conn`, `set_pipeline_added_at_on_conn`; replace `create_contact` with `create_contact_on_conn` (status `hot`, no marker).
- `call_bot/repositories/contact_phone_repo.py` — add `replace_phones_on_conn`.
- `call_bot/repositories/protocols.py` — `ContactDispositionWriter` += `apply_disposition_on_conn`; `ContactCreator` (repo) `create_contact` → `create_contact_on_conn`; `ContactPhoneWriter` += `replace_phones_on_conn`; new `ContactPipelineMarker`.
- `call_bot/providers/contact.py` — add `ContactPipelineMarker` to the `AnyOf`.
- `call_bot/services/protocols.py` — add `PipelineRecorder` service Protocol.
- `call_bot/errors.py` — add `PipelineEntryWriteError` (InfraError subclass).
- `call_bot/services/disposition_service.py` — txn branch for `wants_program`/`thinking`.
- `call_bot/providers/disposition.py` — inject `pool` + `PipelineRecorder`.
- `call_bot/features/trainee/handlers/disposition.py` — failure toast (`pre=False`).
- `call_bot/services/contact_form_service.py` — `create_contact` becomes one transaction.
- `call_bot/providers/contact_form.py` — inject `pool` + `PipelineRecorder`.
- `call_bot/api/routes/webapp/contact.py` — catch asyncpg errors → 500 + log.
- `docs/potential/list.md`, `docs/potential/db-schema.md` — spec sync (FINAL task).

**Test scope per task:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s). Repo/E2E modules carry `pytestmark = pytest.mark.xdist_group("call_bot_db")` (see existing `tests/potential/repositories/test_candidate_events_repo.py`).

---

## Task 1: `PipelineEntryWriter` libs Protocol + `add_to_pipeline_on_conn`

**Files:**
- Modify: `libs/repositories/protocols.py`
- Modify: `potential/repositories/candidate_events_repo.py:56-94` (add method after `append_on_conn`)
- Test: `tests/potential/repositories/test_candidate_events_pipeline.py` (create)

- [ ] **Step 1: Write the failing repo test**

Mirror `tests/potential/repositories/test_candidate_events_repo.py` for fixtures/cleanup (real Postgres, `cleanup_pg`, a helper that inserts a `call_bot.contacts` row). Create:

```python
"""add_to_pipeline_on_conn — event INSERT + previous-return lookup."""

from __future__ import annotations

import pytest

from libs.repositories.protocols import PipelineEntryWriter
from potential.models.enums import EventType
from potential.repositories.candidate_events_repo import CandidateEventsRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def _make_contact(pool, *, telegram_id: int = 555) -> int:
    return await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to)
           VALUES ('Pipeline Test', 'called', $1) RETURNING id""",
        telegram_id,
    )


class TestAddToPipelineOnConn:
    async def test_is_runtime_checkable_writer(self, test_pool) -> None:
        repo = CandidateEventsRepository(test_pool)
        assert isinstance(repo, PipelineEntryWriter)

    async def test_first_cycle_writes_event_without_prev_key(self, test_pool) -> None:
        repo = CandidateEventsRepository(test_pool)
        contact_id = await _make_contact(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            event_id = await repo.add_to_pipeline_on_conn(
                conn, contact_id=contact_id, disposition="wants_program", created_by=555
            )

        events = await repo.get_for_contact(contact_id)
        added = [e for e in events if e.event_type == EventType.ADDED_TO_PIPELINE]
        assert len(added) == 1
        assert added[0].id == event_id
        assert added[0].payload == {"disposition": "wants_program"}
        assert added[0].created_by == 555

    async def test_multi_cycle_links_previous_return_event(self, test_pool) -> None:
        repo = CandidateEventsRepository(test_pool)
        contact_id = await _make_contact(test_pool)
        return_id = await repo.append(
            contact_id=contact_id,
            event_type=EventType.CONTACT_RETURNED_TO_QUEUE,
            payload={"reason_code": "period_started"},
            created_by=555,
        )

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.add_to_pipeline_on_conn(
                conn, contact_id=contact_id, disposition="thinking", created_by=555
            )

        events = await repo.get_for_contact(contact_id)
        added = [e for e in events if e.event_type == EventType.ADDED_TO_PIPELINE][-1]
        assert added.payload == {
            "disposition": "thinking",
            "previous_queue_return_event_id": return_id,
        }
```

> Use whatever `test_pool` / cleanup fixture name the sibling repo test uses — copy its `pytestmark`, conftest reliance, and contact-insert helper verbatim. If the sibling inserts contacts differently, match it.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/potential/repositories/test_candidate_events_pipeline.py -v`
Expected: FAIL — `ImportError: cannot import name 'PipelineEntryWriter'` / `AttributeError: ... add_to_pipeline_on_conn`.

- [ ] **Step 3: Add the libs Protocol**

In `libs/repositories/protocols.py`, after `ContactReturnToQueueWriter`:

```python
@runtime_checkable
class PipelineEntryWriter(Protocol):
    """call_bot pipeline entry — write the potential-domain
    `added_to_pipeline` event on a caller-supplied connection.

    Hides EventType + payload shape + previous-return lookup inside the
    potential implementation. call_bot passes only primitives, so it never
    references a potential symbol (monorepo boundary).
    """

    async def add_to_pipeline_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        created_by: int,
    ) -> int: ...
```

- [ ] **Step 4: Implement `add_to_pipeline_on_conn`**

In `potential/repositories/candidate_events_repo.py`, add after `append_on_conn` (the `EventType` import already exists):

```python
    async def add_to_pipeline_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        created_by: int,
    ) -> int:
        """Write `added_to_pipeline` inside the caller's transaction.

        Owns the potential-domain specifics so call_bot stays decoupled:
        the EventType value, the payload shape, and the optional link to the
        single `contact_returned_to_queue` event (multi-cycle re-entry). The
        lookup runs on the SAME `conn` (one indexed query, no extra pool
        acquire). No dedup: `added_to_pipeline` has no UNIQUE index by design.
        """
        prev_id = await conn.fetchval(
            """
            SELECT id FROM call_bot.candidate_events
            WHERE contact_id = $1 AND event_type = $2
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            contact_id,
            EventType.CONTACT_RETURNED_TO_QUEUE.value,
        )
        payload: dict[str, Any] = {"disposition": disposition}
        if prev_id is not None:
            payload["previous_queue_return_event_id"] = prev_id

        return await self.append_on_conn(
            conn,
            contact_id=contact_id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload=payload,
            created_by=created_by,
        )
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/potential/repositories/test_candidate_events_pipeline.py -v`
Expected: PASS (3 tests).

- [ ] **Step 6: Commit**

```bash
git add libs/repositories/protocols.py potential/repositories/candidate_events_repo.py tests/potential/repositories/test_candidate_events_pipeline.py
git commit -m "feat(pipeline): PipelineEntryWriter libs protocol + add_to_pipeline_on_conn"
```

---

## Task 2: Wire `PipelineEntryWriter` into the potential provider

**Files:**
- Modify: `potential/providers/candidate_events.py`
- Test: reuse Task 1's `test_is_runtime_checkable_writer`; add a container-resolution test.

- [ ] **Step 1: Write the failing provider test**

Append to `tests/potential/repositories/test_candidate_events_pipeline.py`:

```python
class TestProviderVendsPipelineWriter:
    async def test_anyof_exposes_pipeline_entry_writer(self) -> None:
        import inspect

        from potential.providers.candidate_events import CandidateEventsProvider

        src = inspect.getsource(CandidateEventsProvider)
        assert "PipelineEntryWriter" in src
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/potential/repositories/test_candidate_events_pipeline.py::TestProviderVendsPipelineWriter -v`
Expected: FAIL — assertion (`PipelineEntryWriter` not yet in source).

- [ ] **Step 3: Add to the `AnyOf`**

In `potential/providers/candidate_events.py`:

```python
from libs.repositories.protocols import PipelineEntryWriter
```

and add `PipelineEntryWriter,` to the `AnyOf[...]` return annotation of `repo`:

```python
    ) -> AnyOf[
        CandidateEventsRepository,
        EventReader,
        EventWriter,
        EventWriterOnConn,
        EventBulkReader,
        EventBulkWriter,
        PipelineEntryWriter,
    ]:
```

- [ ] **Step 4: Run test + full container build to verify**

Run: `pytest tests/potential/repositories/test_candidate_events_pipeline.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/providers/candidate_events.py tests/potential/repositories/test_candidate_events_pipeline.py
git commit -m "feat(pipeline): vend PipelineEntryWriter from CandidateEventsProvider"
```

---

## Task 3: Conn-aware contact writers + `ContactPipelineMarker`

**Files:**
- Modify: `call_bot/repositories/contact_repo.py`
- Modify: `call_bot/repositories/contact_phone_repo.py:90-101`
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/providers/contact.py`
- Test: `tests/call_bot/repositories/test_contact_repo_pipeline.py` (create)

> First grep for other callers of the pool-based `ContactRepository.create_contact`: `grep -rn "\.create_contact(" call_bot/ tests/ | grep -v create_contact_on_conn | grep -v contact_creator.create_contact | grep -v def create_contact`. The only production caller is `ContactFormService` (Task 7). The repo `create_contact` is replaced by `create_contact_on_conn`; the service-level `ContactCreator.create_contact` (in `services/protocols.py`) is a DIFFERENT method and stays.

- [ ] **Step 1: Write the failing repo tests**

```python
"""Conn-aware contact writers for atomic pipeline entry."""

from __future__ import annotations

import pytest

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.protocols import ContactPipelineMarker

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def _make_contact(pool, *, status: str = "called", telegram_id: int = 777) -> int:
    return await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to, noanswer_streak)
           VALUES ('Conn Test', $1, $2, 0) RETURNING id""",
        status,
        telegram_id,
    )


class TestApplyDispositionOnConn:
    async def test_sets_status_and_disposition_in_txn(self, test_pool) -> None:
        repo = ContactRepository(test_pool)
        contact_id = await _make_contact(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            streak = await repo.apply_disposition_on_conn(
                conn,
                contact_id,
                status="hot",
                disposition="wants_program",
                disposition_by=777,
                reset_streak=True,
            )

        assert streak == 0
        row = await test_pool.fetchrow(
            "SELECT status, disposition FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert row["status"] == "hot"
        assert row["disposition"] == "wants_program"


class TestSetPipelineAddedAtOnConn:
    async def test_sets_marker_non_null(self, test_pool) -> None:
        repo = ContactRepository(test_pool)
        contact_id = await _make_contact(test_pool, status="hot")

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.set_pipeline_added_at_on_conn(conn, contact_id)

        marker = await test_pool.fetchval(
            "SELECT pipeline_added_at FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert marker is not None

    async def test_repo_is_runtime_checkable_marker(self, test_pool) -> None:
        assert isinstance(ContactRepository(test_pool), ContactPipelineMarker)


class TestCreateContactOnConn:
    async def test_inserts_hot_manually_added_without_marker(self, test_pool) -> None:
        repo = ContactRepository(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            contact_id = await repo.create_contact_on_conn(
                conn, name="New Lady", telegram_id=777, age=30
            )

        row = await test_pool.fetchrow(
            """SELECT status, disposition, assigned_to, pipeline_added_at, age
               FROM call_bot.contacts WHERE id = $1""",
            contact_id,
        )
        assert row["status"] == "hot"
        assert row["disposition"] == "manually_added"
        assert row["assigned_to"] == 777
        assert row["age"] == 30
        assert row["pipeline_added_at"] is None  # R1: marker owned by record_on_conn


class TestReplacePhonesOnConn:
    async def test_replaces_within_txn(self, test_pool) -> None:
        contact_repo = ContactRepository(test_pool)
        phone_repo = ContactPhoneRepository(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            contact_id = await contact_repo.create_contact_on_conn(
                conn, name="Phones", telegram_id=777
            )
            await phone_repo.replace_phones_on_conn(
                conn,
                contact_id,
                [{"phone": "+998901234567", "country_code": "UZ", "is_primary": True}],
            )

        phones = await phone_repo.get_by_contact_id(contact_id)
        assert len(phones) == 1
        assert phones[0].phone == "+998901234567"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/repositories/test_contact_repo_pipeline.py -v`
Expected: FAIL — `AttributeError` on the new methods / `ImportError` on `ContactPipelineMarker`.

- [ ] **Step 3: Add the conn-aware methods to `ContactRepository`**

In `call_bot/repositories/contact_repo.py`, add (place `apply_disposition_on_conn` next to `apply_disposition`; `set_pipeline_added_at_on_conn` next to it):

```python
    async def apply_disposition_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int:
        """`apply_disposition` RPC on a caller-supplied connection.

        Joins the status/disposition write to the pipeline-entry transaction.
        Errors propagate so the enclosing `conn.transaction()` rolls back; the
        service translates at the outer boundary (never caught here).
        """
        streak = await conn.fetchval(
            "SELECT call_bot.apply_disposition($1, $2, $3, $4, $5, $6)",
            contact_id,
            status,
            disposition,
            disposition_by,
            increment_streak,
            reset_streak,
        )
        if not isinstance(streak, int):
            logger.error(
                "apply_disposition_on_conn_unexpected_return",
                contact_id=contact_id,
                streak_type=type(streak).__name__,
            )
            return 0
        logger.debug(
            "disposition_applied_on_conn",
            contact_id=contact_id,
            status=status,
            disposition=disposition,
        )
        return streak

    async def set_pipeline_added_at_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
    ) -> None:
        """Stamp `pipeline_added_at = now()` inside the caller's transaction.

        The «Потенциальные» list filters on this marker; pairing it with the
        `added_to_pipeline` event in one txn is the whole point of the phase.
        """
        await conn.execute(
            "UPDATE call_bot.contacts SET pipeline_added_at = now() WHERE id = $1",
            contact_id,
        )
        logger.debug("pipeline_added_at_set", contact_id=contact_id)
```

Replace the existing pool-based `create_contact` (lines 436-472) with a conn-aware version — status `hot`, disposition `manually_added`, NO marker (R1):

```python
    async def create_contact_on_conn(
        self,
        conn: asyncpg.Connection,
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
        """Create a manually-added candidate inside the caller's transaction.

        Lands as `hot` / `manually_added` so it belongs to «Потенциальные»,
        not the обзвон queue. `pipeline_added_at` is left NULL here — the
        marker is owned solely by `PipelineEntryService.record_on_conn`, which
        runs in the SAME transaction (single (event + marker) owner).
        """
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
               (name, city, age, height, weight, children_count,
                cesarean_count, blood_type, status, assigned_to,
                assigned_at, disposition, disposition_at, disposition_by)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8,
                       'hot', $9, now(), 'manually_added', now(), $9)
               RETURNING id""",
            name,
            city,
            age,
            height,
            weight,
            children_count,
            cesarean_count,
            blood_type,
            telegram_id,
        )
        logger.info(
            "contact_created_on_conn", contact_id=contact_id, telegram_id=telegram_id
        )
        return contact_id
```

- [ ] **Step 4: Add `replace_phones_on_conn` to `ContactPhoneRepository`**

In `call_bot/repositories/contact_phone_repo.py`, after `replace_phones`:

```python
    async def replace_phones_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        phones: list[dict[str, object]],
    ) -> None:
        """`replace_contact_phones` RPC on a caller-supplied connection.

        Folds phones into the contact-create transaction so a manually-added
        woman appears in «Потенциальные» complete (contact + phones + pipeline)
        or not at all.
        """
        await conn.execute(
            "SELECT call_bot.replace_contact_phones($1, $2::jsonb)",
            contact_id,
            phones,
        )
        logger.info("phones_replaced_on_conn", contact_id=contact_id, count=len(phones))
```

- [ ] **Step 5: Add the Protocol surfaces**

In `call_bot/repositories/protocols.py`:

Add `apply_disposition_on_conn` to `ContactDispositionWriter` (after `apply_disposition`):

```python
    async def apply_disposition_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int: ...
```

Replace `ContactCreator.create_contact` with `create_contact_on_conn`:

```python
@runtime_checkable
class ContactCreator(Protocol):
    """Webapp — create a new contact inside a transaction."""

    async def create_contact_on_conn(
        self,
        conn: asyncpg.Connection,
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

Add `replace_phones_on_conn` to `ContactPhoneWriter` (after `replace_phones`):

```python
    async def replace_phones_on_conn(
        self,
        conn: asyncpg.Connection,
        contact_id: int,
        phones: list[dict[str, object]],
    ) -> None: ...
```

Add the new narrow Protocol and export it in `__all__`:

```python
@runtime_checkable
class ContactPipelineMarker(Protocol):
    """PipelineEntryService — stamp pipeline_added_at inside a transaction."""

    async def set_pipeline_added_at_on_conn(
        self, conn: asyncpg.Connection, contact_id: int
    ) -> None: ...
```

Add `import asyncpg` at the top of `protocols.py` (it currently imports only model types — add it), and add `"ContactPipelineMarker"` to `__all__`.

- [ ] **Step 6: Wire `ContactPipelineMarker` into the contact provider**

In `call_bot/providers/contact.py`, import `ContactPipelineMarker` and add it to the REQUEST-scope `contact_repo` `AnyOf[...]` list.

- [ ] **Step 7: Run tests to verify they pass**

Run: `pytest tests/call_bot/repositories/test_contact_repo_pipeline.py -v`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add call_bot/repositories/contact_repo.py call_bot/repositories/contact_phone_repo.py call_bot/repositories/protocols.py call_bot/providers/contact.py tests/call_bot/repositories/test_contact_repo_pipeline.py
git commit -m "feat(pipeline): conn-aware contact writers + ContactPipelineMarker"
```

---

## Task 4: `PipelineEntryService` + provider + `PipelineRecorder` protocol

**Files:**
- Create: `call_bot/services/pipeline_entry.py`
- Create: `call_bot/providers/pipeline_entry.py`
- Modify: `call_bot/services/protocols.py`
- Test: `tests/call_bot/services/test_pipeline_entry_service.py` (create)

- [ ] **Step 1: Write the failing unit test**

```python
"""PipelineEntryService — pairs event + marker on one connection."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from structlog.testing import capture_logs

from call_bot.services.pipeline_entry import PipelineEntryService


@pytest.fixture
def writer() -> AsyncMock:
    w = AsyncMock()
    w.add_to_pipeline_on_conn.return_value = 4242
    return w


@pytest.fixture
def marker() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(writer: AsyncMock, marker: AsyncMock) -> PipelineEntryService:
    return PipelineEntryService(pipeline_writer=writer, contacts=marker)


class TestRecordOnConn:
    async def test_writes_event_then_marker_and_returns_event_id(
        self, service: PipelineEntryService, writer: AsyncMock, marker: AsyncMock
    ) -> None:
        conn = AsyncMock()
        event_id = await service.record_on_conn(
            conn, contact_id=7, disposition="wants_program", telegram_id=100
        )

        assert event_id == 4242
        writer.add_to_pipeline_on_conn.assert_awaited_once_with(
            conn, contact_id=7, disposition="wants_program", created_by=100
        )
        marker.set_pipeline_added_at_on_conn.assert_awaited_once_with(conn, 7)

    async def test_emits_started_and_added_events(
        self, service: PipelineEntryService
    ) -> None:
        conn = AsyncMock()
        with capture_logs() as logs:
            await service.record_on_conn(
                conn, contact_id=7, disposition="thinking", telegram_id=100
            )
        names = {e["event"] for e in logs}
        assert "pipeline_entry_started" in names
        assert "pipeline_entry_added" in names
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/services/test_pipeline_entry_service.py -v`
Expected: FAIL — `ModuleNotFoundError: call_bot.services.pipeline_entry`.

- [ ] **Step 3: Implement the service**

`call_bot/services/pipeline_entry.py`:

```python
"""PipelineEntryService — the single owner of the (event + marker) pair.

Both pipeline entry points (call-flow disposition, Mini-App form) call
`record_on_conn` INSIDE their own transaction so the `added_to_pipeline`
event and the `contacts.pipeline_added_at` marker are always written
together — never again a `hot` status without the marker (the exact bug).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    import asyncpg

    from call_bot.repositories.protocols import ContactPipelineMarker
    from libs.repositories.protocols import PipelineEntryWriter

logger = structlog.get_logger(__name__)


class PipelineEntryService:
    __slots__ = ("_contacts", "_pipeline_writer")

    def __init__(
        self,
        *,
        pipeline_writer: PipelineEntryWriter,
        contacts: ContactPipelineMarker,
    ) -> None:
        self._pipeline_writer = pipeline_writer
        self._contacts = contacts

    async def record_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        telegram_id: int,
    ) -> int:
        """Write the pipeline event + marker on the caller's connection.

        Caller owns the transaction lifecycle. Errors propagate so the
        enclosing `conn.transaction()` rolls back BOTH writes. Returns the
        event id.
        """
        logger.info(
            "pipeline_entry_started",
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
        )
        event_id = await self._pipeline_writer.add_to_pipeline_on_conn(
            conn, contact_id=contact_id, disposition=disposition, created_by=telegram_id
        )
        await self._contacts.set_pipeline_added_at_on_conn(conn, contact_id)
        logger.info(
            "pipeline_entry_added",
            contact_id=contact_id,
            disposition=disposition,
            event_id=event_id,
        )
        return event_id
```

- [ ] **Step 4: Add `PipelineRecorder` service Protocol**

In `call_bot/services/protocols.py` (it already uses `@runtime_checkable Protocol`; add `import asyncpg` if absent, guarded under `TYPE_CHECKING` to match the file's style — check existing imports first):

```python
@runtime_checkable
class PipelineRecorder(Protocol):
    """Disposition + webapp create — write pipeline event + marker in a txn."""

    async def record_on_conn(
        self,
        conn: asyncpg.Connection,
        *,
        contact_id: int,
        disposition: str,
        telegram_id: int,
    ) -> int: ...
```

- [ ] **Step 5: Add the provider**

`call_bot/providers/pipeline_entry.py`:

```python
"""DI provider for PipelineEntryService (auto-discovered)."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactPipelineMarker
from call_bot.services.pipeline_entry import PipelineEntryService
from call_bot.services.protocols import PipelineRecorder
from libs.repositories.protocols import PipelineEntryWriter


class PipelineEntryProvider(Provider):
    """REQUEST scope: PipelineEntryService as concrete + PipelineRecorder."""

    scope = Scope.REQUEST

    @provide
    def pipeline_entry_service(
        self,
        pipeline_writer: PipelineEntryWriter,
        contacts: ContactPipelineMarker,
    ) -> AnyOf[PipelineEntryService, PipelineRecorder]:
        return PipelineEntryService(pipeline_writer=pipeline_writer, contacts=contacts)
```

- [ ] **Step 6: Run test + verify container builds**

Run: `pytest tests/call_bot/services/test_pipeline_entry_service.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add call_bot/services/pipeline_entry.py call_bot/providers/pipeline_entry.py call_bot/services/protocols.py tests/call_bot/services/test_pipeline_entry_service.py
git commit -m "feat(pipeline): PipelineEntryService + provider + PipelineRecorder protocol"
```

---

## Task 5: DispositionService transactional branch + `PipelineEntryWriteError`

**Files:**
- Modify: `call_bot/errors.py`
- Modify: `call_bot/services/disposition_service.py`
- Modify: `call_bot/providers/disposition.py`
- Test: `tests/call_bot/services/test_disposition_service.py` (extend + update existing)

> The existing `test_wants_program_sets_hot` / `test_thinking_sets_warm` assert `mock_repo.apply_disposition` — they MUST be updated to assert `apply_disposition_on_conn` + `pipeline_entry.record_on_conn`. Update them in this task.

- [ ] **Step 1: Write the new failing tests + update the fixtures**

Replace the fixtures and the wants_program/thinking tests in `tests/call_bot/services/test_disposition_service.py`. New fixtures provide a fake pool whose `acquire()` yields a conn with a working `transaction()` async-CM, plus a mocked `PipelineRecorder`:

```python
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import asyncpg
import pytest

from call_bot.errors import PipelineEntryWriteError
from call_bot.services.disposition_service import DispositionService


@pytest.fixture
def mock_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.apply_disposition.return_value = 0
    repo.apply_disposition_on_conn.return_value = 0
    return repo


@pytest.fixture
def mock_pipeline() -> AsyncMock:
    p = AsyncMock()
    p.record_on_conn.return_value = 999
    return p


@pytest.fixture
def fake_pool() -> MagicMock:
    conn = AsyncMock()

    @asynccontextmanager
    async def _txn():
        yield

    conn.transaction = MagicMock(side_effect=_txn)

    pool = MagicMock()

    @asynccontextmanager
    async def _acquire():
        yield conn

    pool.acquire = MagicMock(side_effect=_acquire)
    pool._conn = conn  # expose for assertions
    return pool


@pytest.fixture
def service(mock_repo, mock_pipeline, fake_pool) -> DispositionService:
    return DispositionService(repo=mock_repo, pool=fake_pool, pipeline_entry=mock_pipeline)


class TestPipelineDispositions:
    async def test_wants_program_opens_txn_sets_hot_records_pipeline(
        self, service, mock_repo, mock_pipeline, fake_pool
    ) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="wants_program", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=42, cause=16,
        )
        kwargs = mock_repo.apply_disposition_on_conn.call_args.kwargs
        assert kwargs["status"] == "hot"
        assert kwargs["reset_streak"] is True
        assert kwargs["increment_streak"] is False
        mock_repo.apply_disposition.assert_not_called()  # plain path NOT used
        mock_pipeline.record_on_conn.assert_awaited_once()
        prec = mock_pipeline.record_on_conn.call_args
        assert prec.kwargs["disposition"] == "wants_program"
        assert prec.kwargs["contact_id"] == 1

    async def test_thinking_sets_warm(self, service, mock_repo, mock_pipeline) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="thinking", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=10, cause=16,
        )
        assert mock_repo.apply_disposition_on_conn.call_args.kwargs["status"] == "warm"
        mock_pipeline.record_on_conn.assert_awaited_once()

    async def test_non_pipeline_disposition_uses_plain_path(
        self, service, mock_repo, mock_pipeline
    ) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="no_answer", telegram_id=100,
            unitalk_state="NOANSWER", seconds_talk=0, cause=18,
        )
        mock_repo.apply_disposition.assert_awaited_once()
        mock_repo.apply_disposition_on_conn.assert_not_called()
        mock_pipeline.record_on_conn.assert_not_called()

    async def test_trash_disposition_skips_pipeline(
        self, service, mock_repo, mock_pipeline
    ) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="rejected", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=5, cause=16,
        )
        mock_repo.move_to_trash.assert_awaited_once()
        mock_pipeline.record_on_conn.assert_not_called()

    async def test_pipeline_write_failure_raises_domain_error(
        self, service, mock_pipeline
    ) -> None:
        mock_pipeline.record_on_conn.side_effect = asyncpg.PostgresError("boom")
        with pytest.raises(PipelineEntryWriteError):
            await service.apply_disposition(
                contact_id=1, disposition="wants_program", telegram_id=100,
                unitalk_state="ANSWER", seconds_talk=42, cause=16,
            )
```

Keep the existing `test_trash_calls_move_to_trash` but update its `service` fixture usage to the new signature.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/services/test_disposition_service.py -v`
Expected: FAIL — `PipelineEntryWriteError` import error + `DispositionService.__init__` signature mismatch.

- [ ] **Step 3: Add `PipelineEntryWriteError`**

In `call_bot/errors.py`, add an `InfraError` subclass (match the existing hierarchy — check whether infra errors subclass `InfraError` from `libs.errors`):

```python
class PipelineEntryWriteError(InfraError):
    """Pipeline-entry transaction failed (status/event/marker rolled back).

    Infra error: reply to the trainee + logger.exception so the topic gets it.
    """
```

- [ ] **Step 4: Implement the txn branch in `DispositionService`**

Rewrite `call_bot/services/disposition_service.py`:

```python
"""Disposition service — business logic for contact disposition after calls."""

from __future__ import annotations

from typing import TYPE_CHECKING

import asyncpg
import structlog

from call_bot.errors import PipelineEntryWriteError
from call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    HOT_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    WARM_DISPOSITIONS,
    ContactStatus,
    Disposition,
)

if TYPE_CHECKING:
    from call_bot.repositories.protocols import ContactDispositionWriter
    from call_bot.services.protocols import PipelineRecorder

logger = structlog.get_logger(__name__)

_DISPOSITION_TO_STATUS: dict[Disposition, ContactStatus] = {
    Disposition.WANTS_PROGRAM: ContactStatus.HOT,
    Disposition.THINKING: ContactStatus.WARM,
    Disposition.BLOCKED: ContactStatus.BLOCKED,
}

_PIPELINE_DISPOSITIONS: frozenset[Disposition] = HOT_DISPOSITIONS | WARM_DISPOSITIONS


class DispositionService:
    """Applies trainee's disposition choice after a call."""

    __slots__ = ("_pipeline_entry", "_pool", "_repo")

    def __init__(
        self,
        *,
        repo: ContactDispositionWriter,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
    ) -> None:
        self._repo = repo
        self._pool = pool
        self._pipeline_entry = pipeline_entry

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None:
        """Apply disposition: trash, pipeline-entry (atomic), or plain status."""
        disp = Disposition(disposition)

        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
            unitalk_state=unitalk_state,
            unitalk_cause=cause,
            seconds_talk=seconds_talk,
        )

        if disp in TRASH_DISPOSITIONS:
            await self._repo.move_to_trash(
                contact_id, trash_reason=disposition, trashed_by=telegram_id
            )
            return

        if disp in _PIPELINE_DISPOSITIONS:
            await self._apply_pipeline_disposition(
                contact_id, disp, disposition, telegram_id
            )
            return

        status = _DISPOSITION_TO_STATUS.get(disp, ContactStatus.CALLED)
        await self._repo.apply_disposition(
            contact_id,
            status=status.value,
            disposition=disposition,
            disposition_by=telegram_id,
            increment_streak=disp in STREAK_DISPOSITIONS,
            reset_streak=disp in ANSWER_DISPOSITIONS,
        )

    async def _apply_pipeline_disposition(
        self,
        contact_id: int,
        disp: Disposition,
        disposition: str,
        telegram_id: int,
    ) -> None:
        """Status (hot/warm) + pipeline event + marker in ONE transaction.

        wants_program/thinking are ANSWER_DISPOSITIONS (reset_streak) and NOT
        STREAK_DISPOSITIONS, so the RPC never hits its archive branch — the
        resulting status is always hot/warm. We do NOT catch inside the txn
        body (would suppress rollback); we translate at the outer boundary.
        """
        status = _DISPOSITION_TO_STATUS[disp]
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                await self._repo.apply_disposition_on_conn(
                    conn,
                    contact_id,
                    status=status.value,
                    disposition=disposition,
                    disposition_by=telegram_id,
                    increment_streak=False,
                    reset_streak=True,
                )
                await self._pipeline_entry.record_on_conn(
                    conn,
                    contact_id=contact_id,
                    disposition=disposition,
                    telegram_id=telegram_id,
                )
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise PipelineEntryWriteError(
                f"pipeline disposition txn failed for contact_id={contact_id}: {e!s}"
            ) from e
```

- [ ] **Step 5: Update the provider**

`call_bot/providers/disposition.py`:

```python
import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactDispositionWriter
from call_bot.services.disposition_service import DispositionService
from call_bot.services.protocols import DispositionApplier, PipelineRecorder


class DispositionProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def disposition_service(
        self,
        repo: ContactDispositionWriter,
        pool: asyncpg.Pool,
        pipeline_entry: PipelineRecorder,
    ) -> AnyOf[DispositionService, DispositionApplier]:
        return DispositionService(repo=repo, pool=pool, pipeline_entry=pipeline_entry)
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `pytest tests/call_bot/services/test_disposition_service.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add call_bot/errors.py call_bot/services/disposition_service.py call_bot/providers/disposition.py tests/call_bot/services/test_disposition_service.py
git commit -m "feat(pipeline): atomic disposition->pipeline transaction for wants_program/thinking"
```

---

## Task 6: Disposition handler failure toast (no silent failure)

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Test: `tests/call_bot/features/trainee/test_disposition_handler.py` (extend)

> Read `handlers.md` §12 (callback-answer `pre=False` pattern) + `logging.md` §5 (no silent failure) before editing. Confirm `CallbackAnswer` is `aiogram.utils.callback_answer.CallbackAnswer`. The handler must give the trainee feedback on `PipelineEntryWriteError`, not stay silent.

- [ ] **Step 1: Write the failing handler test**

Mirror the existing `test_disposition_handler.py` DI wiring (MockHolder/TestProvider). Add:

```python
class TestDispositionFailureSurface:
    async def test_pipeline_write_error_shows_toast_and_logs(
        self, mock_bot, mock_holder
    ) -> None:
        from call_bot.errors import PipelineEntryWriteError

        mock_holder.disposition_applier.apply_disposition.side_effect = (
            PipelineEntryWriteError("boom")
        )
        # ... arrange a card with an answered call + a wants_program button ...
        from structlog.testing import capture_logs

        with capture_logs() as logs:
            await mock_bot.click_button("🟢 Хочет в программу")  # or the cb data used

        # toast surfaced (show_alert answerCallbackQuery recorded by the mock)
        assert mock_bot.last_callback_answer_text  # bilingual fallback, non-empty
        assert any(e["event"] == "pipeline_entry_failed" for e in logs)
```

> Match the exact assertion helpers the existing handler tests use for callback answers and button clicks (check `tests/call_bot/features/trainee/test_disposition_handler.py` + the mock-server client API). If the mock doesn't expose `last_callback_answer_text`, use whatever the sibling tests use to read `answerCallbackQuery` text/`show_alert`.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -v`
Expected: FAIL — handler currently lets the error propagate (no toast, no `pipeline_entry_failed` log).

- [ ] **Step 3: Add the failure surface to the handler**

In `call_bot/features/trainee/handlers/disposition.py`: add `@flags.callback_answer(pre=False)` between `@router.callback_query(...)` and `@inject`; add a `callback_answer: CallbackAnswer` parameter; wrap the `apply_disposition` call:

```python
from aiogram import F, Router, flags
from aiogram.utils.callback_answer import CallbackAnswer

from call_bot.errors import PipelineEntryWriteError
from call_bot.features.trainee.templates... import DispositionTemplates  # see note
from libs.i18n import _t
```

```python
    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        disposition_service: FromDishka[DispositionApplier],
        card_fetcher: FromDishka[CardDataFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        ...
        state = data.call_state
        try:
            await disposition_service.apply_disposition(
                contact_id=contact_id,
                disposition=disposition,
                telegram_id=telegram_id,
                unitalk_state=state.result.value if state.result else "UNKNOWN",
                seconds_talk=state.seconds_talk,
                cause=state.cause,
            )
        except PipelineEntryWriteError:
            callback_answer.text = _t(
                ru="Что-то пошло не так, попробуйте позже. Менеджер уведомлён.",
                uz="Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.",
            )
            callback_answer.show_alert = True
            logger.exception(
                "pipeline_entry_failed",
                contact_id=contact_id,
                telegram_id=telegram_id,
                disposition=disposition,
            )
            return
        ...  # existing patched-contact render unchanged
```

> The bilingual fallback string should live in a templates method, not inline, per `templates.md` §1. If `DispositionTemplates` (or a shared error-banner template) has no suitable method, add a `@staticmethod pipeline_error()` returning the `_t(...)` above, and add a UZ-branch assertion to its templates test. Do NOT hardcode the Russian in the handler.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -v`
Expected: PASS.

- [ ] **Step 5: Mock parity check**

Run: `/mock-sync` is a post-work step, but verify now that `answerCallbackQuery` with `show_alert=True` is already served by the mock (it is — used across the suite). No new Telegram method is introduced (`pre=False` still calls `answerCallbackQuery`). If a drift-lock flags it, address per `testing.md` § Mock parity.

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py call_bot/features/trainee/templates*/ tests/call_bot/features/trainee/
git commit -m "feat(pipeline): disposition failure toast — no silent bot failure"
```

---

## Task 7: ContactFormService transactional create + webapp route 500

**Files:**
- Modify: `call_bot/services/contact_form_service.py:158-209`
- Modify: `call_bot/providers/contact_form.py`
- Modify: `call_bot/api/routes/webapp/contact.py`
- Test: `tests/call_bot/services/test_contact_form_service.py` (extend) + `tests/call_bot/api/webapp/test_contact.py` (extend)

- [ ] **Step 1: Write the failing service test**

In `tests/call_bot/services/test_contact_form_service.py` add (reuse the file's existing `PhoneUpdate` helpers; add fake-pool/conn + mocked `PipelineRecorder` like Task 5's `fake_pool`):

```python
class TestCreateContactTransaction:
    async def test_create_runs_one_txn_create_phones_pipeline(
        self, fake_pool, mock_creator, mock_phone_writer, mock_pipeline
    ) -> None:
        mock_creator.create_contact_on_conn.return_value = 55
        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=mock_phone_writer,
            contact_creator=mock_creator,
            pool=fake_pool,
            pipeline_entry=mock_pipeline,
        )
        cid = await service.create_contact(
            telegram_id=100, name="lady",
            phones=[_primary_phone("+998901234567")],
        )
        assert cid == 55
        conn = fake_pool._conn
        mock_creator.create_contact_on_conn.assert_awaited_once()
        assert mock_creator.create_contact_on_conn.call_args.args[0] is conn
        mock_phone_writer.replace_phones_on_conn.assert_awaited_once()
        mock_pipeline.record_on_conn.assert_awaited_once()
        assert mock_pipeline.record_on_conn.call_args.kwargs["disposition"] == "manually_added"

    async def test_invalid_phones_fail_before_txn(
        self, fake_pool, mock_creator, mock_phone_writer, mock_pipeline
    ) -> None:
        from call_bot.errors import PhoneValidationError

        service = ContactFormService(
            contact_reader=AsyncMock(), field_updater=AsyncMock(),
            phone_reader=AsyncMock(), phone_writer=mock_phone_writer,
            contact_creator=mock_creator, pool=fake_pool, pipeline_entry=mock_pipeline,
        )
        with pytest.raises(PhoneValidationError):
            await service.create_contact(telegram_id=100, name="x", phones=[])  # 0 primary
        mock_creator.create_contact_on_conn.assert_not_called()
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/services/test_contact_form_service.py -v`
Expected: FAIL — `ContactFormService.__init__` has no `pool`/`pipeline_entry`.

- [ ] **Step 3: Rewrite `create_contact` as one transaction**

In `call_bot/services/contact_form_service.py`: add `pool` + `pipeline_entry` to `__slots__` and `__init__` (keep `contact_creator: RepoContactCreator | None = None` and the None-guard). Rewrite `create_contact`:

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
        """Create a manually-added candidate atomically: contact + phones +
        pipeline event + marker. Lands in «Потенциальные» as 🆕 or not at all."""
        if self._contact_creator is None:
            msg = "ContactCreator dependency not provided"
            raise RuntimeError(msg)
        _validate_phones(phones)  # fail fast, before the transaction

        phone_dicts: list[dict[str, object]] = [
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

        async with self._pool.acquire() as conn, conn.transaction():
            contact_id = await self._contact_creator.create_contact_on_conn(
                conn,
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
            await self._phone_writer.replace_phones_on_conn(conn, contact_id, phone_dicts)
            await self._pipeline_entry.record_on_conn(
                conn,
                contact_id=contact_id,
                disposition="manually_added",
                telegram_id=telegram_id,
            )

        logger.info(
            "contact_created_via_form", contact_id=contact_id, count=len(phones)
        )
        return contact_id
```

Add `import asyncpg` + the `pool`/`pipeline_entry` constructor params (mirror Task 4's TYPE_CHECKING import of `PipelineRecorder`).

- [ ] **Step 4: Update the provider**

`call_bot/providers/contact_form.py`: inject `pool: asyncpg.Pool` and `pipeline_entry: PipelineRecorder` and pass them to `ContactFormService(...)`.

- [ ] **Step 5: Webapp route — 500 on DB failure**

In `call_bot/api/routes/webapp/contact.py`, broaden the `try` around `contact_creator.create_contact` to also translate asyncpg failures to a logged 500:

```python
from redis.exceptions import RedisError  # already imported
import asyncpg

    try:
        contact_id = await contact_creator.create_contact(...)
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None
    except (asyncpg.PostgresError, asyncpg.InterfaceError):
        logger.exception("contact_create_db_failure", user_id=user.id)
        raise HTTPException(status_code=500, detail="db_error") from None
```

- [ ] **Step 6: Update the webapp integration test**

In `tests/call_bot/api/webapp/test_contact.py`: the success case must now assert the created contact is `status='hot'`, `pipeline_added_at IS NOT NULL`, and exactly one `added_to_pipeline` event with `payload->>'disposition' = 'manually_added'`. Update any assertion that expected `status='assigned'`. Add a 500 case (inject an asyncpg failure via a failing pipeline writer / patched pool).

- [ ] **Step 7: Run tests to verify they pass**

Run: `pytest tests/call_bot/services/test_contact_form_service.py tests/call_bot/api/webapp/test_contact.py -v`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add call_bot/services/contact_form_service.py call_bot/providers/contact_form.py call_bot/api/routes/webapp/contact.py tests/call_bot/services/test_contact_form_service.py tests/call_bot/api/webapp/test_contact.py
git commit -m "feat(pipeline): atomic webapp contact create (contact+phones+pipeline) + 500 on db failure"
```

---

## Task 8: E2E — happy, failure-rollback, multi-cycle

**Files:**
- Create: `tests/call_bot/scenarios/test_pipeline_entry_e2e.py`

> Use the `e2e_bot` harness (`tests/mock_server/e2e_harness.py`) — real services + real repos + real Postgres, only external boundaries mocked. Copy the module-level markers from an existing E2E module: `pytestmark = [pytest.mark.xdist_group("call_bot_db"), pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]`. Read `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py` + `tests/call_bot/scenarios/conftest.py` for the exact fixture names and the way a call is driven to an "answered" state so a disposition button is reachable.

- [ ] **Step 1: Write the E2E tests**

```python
"""E2E: each pipeline entry point lands the contact in «Потенциальные»."""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def _in_potential_list(pool, *, assigned_to: int, contact_id: int) -> bool:
    row = await pool.fetchrow(
        """SELECT 1 FROM call_bot.contacts
           WHERE id = $1 AND assigned_to = $2
             AND status IN ('hot','warm') AND pipeline_added_at IS NOT NULL""",
        contact_id, assigned_to,
    )
    return row is not None


class TestPipelineEntryHappyPath:
    async def test_wants_program_appears_in_potential(self, e2e_bot, test_pool) -> None:
        # ... drive: /start -> open contact -> call -> answered -> press wants_program
        # contact_id + trainee id from the harness setup
        assert await _in_potential_list(test_pool, assigned_to=TRAINEE, contact_id=CID)
        events = await test_pool.fetch(
            "SELECT event_type, payload FROM call_bot.candidate_events WHERE contact_id=$1",
            CID,
        )
        added = [e for e in events if e["event_type"] == "added_to_pipeline"]
        assert len(added) == 1
        assert added[0]["payload"]["disposition"] == "wants_program"

    async def test_thinking_appears_warm(self, e2e_bot, test_pool) -> None:
        ...  # same, disposition=thinking, assert status='warm'


class TestPipelineEntryRollback:
    async def test_pipeline_write_failure_leaves_no_hot_without_marker(
        self, e2e_bot, test_pool, monkeypatch
    ) -> None:
        # Force the event write to fail (patch CandidateEventsRepository.append_on_conn
        # to raise asyncpg.PostgresError), press wants_program, assert the WHOLE txn
        # rolled back: contact is NOT hot-without-marker.
        ...
        row = await test_pool.fetchrow(
            "SELECT status, pipeline_added_at FROM call_bot.contacts WHERE id=$1", CID
        )
        # invariant the phase exists to guarantee:
        assert not (row["status"] in ("hot", "warm") and row["pipeline_added_at"] is None)


class TestPipelineMultiCycle:
    async def test_return_then_repress_links_previous_return(
        self, e2e_bot, test_pool
    ) -> None:
        # press wants_program -> (return-to-queue via potential flow OR insert a
        # contact_returned_to_queue event) -> re-call -> press wants_program again
        events = await test_pool.fetch(
            """SELECT id, event_type, payload, created_at FROM call_bot.candidate_events
               WHERE contact_id=$1 ORDER BY created_at, id""", CID,
        )
        added = [e for e in events if e["event_type"] == "added_to_pipeline"]
        returned = [e for e in events if e["event_type"] == "contact_returned_to_queue"]
        assert len(added) == 2
        assert added[-1]["payload"]["previous_queue_return_event_id"] == returned[-1]["id"]
        marker = await test_pool.fetchval(
            "SELECT pipeline_added_at FROM call_bot.contacts WHERE id=$1", CID
        )
        assert marker is not None  # bumped to the newer press
```

> Fill `TRAINEE` / `CID` from the harness. For the rollback test, the cleanest injection is `monkeypatch.setattr(CandidateEventsRepository, "append_on_conn", raising_stub)` so the failure happens INSIDE the txn after the status write — proving the status write also rolls back. The multi-cycle test may simulate the return leg by inserting a `contact_returned_to_queue` event directly if driving the full potential return flow is too heavy for one E2E.

- [ ] **Step 2: Run to verify (red first if helper symbols undefined, then green)**

Run: `pytest tests/call_bot/scenarios/test_pipeline_entry_e2e.py -v`
Expected: PASS after the harness wiring is filled in. If a real bug surfaces, apply `testing.md` §22 hybrid policy (quick fix in same commit, else `xfail(strict=True)` + log).

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/scenarios/test_pipeline_entry_e2e.py
git commit -m "test(pipeline): E2E happy + rollback + multi-cycle for pipeline entry"
```

---

## Task 9: Logging-events registry + full-suite green

**Files:**
- Create: `docs/potential/logging-events.md`
- Test: full default suite.

> Check whether a drift-lock test enumerates flow modules for `*_started`/`*_completed` (`grep -rn "_started\|_completed\|logging.events\|logging-events" tests/`). If one exists and enumerates services, register `PipelineEntryService` so `pipeline_entry_started` + `pipeline_entry_added` satisfy it. If none exists, the registry doc below is sufficient.

- [ ] **Step 1: Write the registry doc**

`docs/potential/logging-events.md` — list at least the new events with their keys:

```markdown
# Potential — Logging Event Registry

> Analytics keys. Renaming any `event` breaks dashboards — add, never rename.

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `pipeline_entry_started` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `telegram_id` |
| `pipeline_entry_added` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `event_id` |
| `pipeline_entry_failed` | ERROR | `call_bot.features.trainee.handlers.disposition` | `contact_id`, `telegram_id`, `disposition` |
```

(Extend with the existing potential events if the drift-lock requires a complete table.)

- [ ] **Step 2: Run the full default suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: PASS (no regressions; ~15s).

- [ ] **Step 3: Commit**

```bash
git add docs/potential/logging-events.md
git commit -m "docs(pipeline): logging-event registry for pipeline entry"
```

---

## Task 10 (FINAL): Spec sync — `docs/potential/` only

**Files:**
- Modify: `docs/potential/list.md`, `docs/potential/db-schema.md`

> SPEC-SYNC rule (`CLAUDE.md`): business spec for a NON-TECHNICAL reader — every screen/button/message/validation, bilingual RU/UZ, NO code/columns/programming terms. Touch `docs/potential/` ONLY — NEVER `CLAUDE.md`/`.claude/rules/*`. There is NO backlog row for "pipeline-entry" in `.claude/rules/development-plan.md` (the `### potential` table is empty) — do not edit that file.

- [ ] **Step 1: Verify + tighten `docs/potential/list.md` §16-18**

Read §16-18. Confirm all three entry points are described as producing a 🆕 candidate that appears immediately in «Потенциальные». Make the Mini-App behaviour explicit (a manually-added woman goes straight into «Потенциальные», not into the обзвон list). Bilingual RU/UZ. No technical terms.

- [ ] **Step 2: Verify + tighten `docs/potential/db-schema.md`**

Confirm the status transitions (Хочет → «горячая», Думает → «тёплая», ➕ Добавить → «горячая») and the "appears in the list immediately and stays" behaviour are described for a non-technical reader. Remove any wording implying the entry is automatic from elsewhere — it happens on the trainee's button press.

- [ ] **Step 3: Final full-suite green + commit**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: PASS.

```bash
git add docs/potential/list.md docs/potential/db-schema.md
git commit -m "docs(potential): spec sync — three pipeline entry points wired"
```

---

## Self-review (planning)

- **Spec coverage:** Goal (3 entry points atomic) → Tasks 5 (disposition wants_program/thinking), 7 (webapp). Atomic event+marker → Task 4 single owner. Cross-project boundary → Tasks 1-2 libs Protocol. Status change assigned→hot → Task 3 `create_contact_on_conn` + Task 7. Error handling (rollback, no silent failure, 500) → Tasks 5, 6, 7. Logging → Tasks 4, 9. Tests (unit/integration/E2E happy+failure+multi-cycle) → Tasks 1,3,4,5,7,8. Spec sync → Task 10. Edge cases §10 of design: webapp atomicity incl. phones (T7), multi-cycle (T1,T8), double-click (throttle/isolation — no new code, noted), assigned_to preserved (T8 list query asserts assigned_to), never-archive (T5 increment=False), no external calls in txn (render post-commit, unchanged), FK (no CASCADE — T1 fresh id), assigned→hot side effect (T7 + spec T10). All covered.
- **Placeholder scan:** E2E `TRAINEE`/`CID` are explicitly flagged as "fill from harness" with the source files to read — acceptable for a harness-driven test where the worker must inspect the existing scenario fixtures; every other step has concrete code.
- **Type consistency:** `add_to_pipeline_on_conn(conn, *, contact_id, disposition, created_by) -> int`, `record_on_conn(conn, *, contact_id, disposition, telegram_id) -> int`, `set_pipeline_added_at_on_conn(conn, contact_id) -> None`, `apply_disposition_on_conn(conn, contact_id, *, status, disposition, disposition_by, increment_streak, reset_streak) -> int`, `create_contact_on_conn(conn, *, name, telegram_id, ...) -> int`, `replace_phones_on_conn(conn, contact_id, phones) -> None` — names/signatures identical across definition (Tasks 1,3,4) and use (Tasks 5,7). `PipelineEntryWriteError` defined T5, used T5/T6. `PipelineRecorder` defined T4, used T5/T7.
