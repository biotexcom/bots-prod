# Phase S1b — Selection Foundation (DB, Models, Redis, Topic, Empty List) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the `selection/` package skeleton so a trainee with `wants_program` / `thinking` / `manually_added` contacts sees an empty "⭐ Потенциальные" topic and list after `/start`. Deliver: migration namespaces runner, `candidate_events` table + denormalized `contacts.pipeline_added_at`, the topic lifecycle service + `libs/telegram/` generics, `RedisPotentialSession`, thread-aware trainee routing, data migration backfill for existing hot/warm contacts. No tracks, no LLM, no filters yet — those land in S2–S7.

**Architecture:** Layered (`Handler → Service → Repository`), Protocol-based Dishka DI, Redis as the single source of truth for UI state (`thread_id`, `msg_id`, `page`, `filter`, `opened_contact_id`). Append-only `candidate_events` event store, bigserial id, JSONB payload, timestamptz columns. Generic Bot API topic helpers live in `libs/telegram/` so visa_bot and future bots can consume them. Event isolation + `RedisStorage.state_ttl=7d` enforce the "no stale FSM" rule from `docs/selection/architecture.md` §6.10.

**Tech Stack:** Python 3.13+, asyncpg, Dishka 1.x, aiogram 3.25+ (colored buttons + forum topics), FastAPI, Redis 7 (AOF+RDB), pytest + pytest-asyncio + pytest-xdist, fakeredis.

**Scope guardrails (from `docs/selection/architecture.md` §12):** no Sheets, no bulk actions, no reminders, no owner UI. Migration failure keeps the disposition in DB — topic creation retries on the next trainee action.

---

## File Structure

### Created

**Migrations runner + SQL:**
- `db/migrate.py` — namespaced runner (modified, §Task 2)
- `db/migrations/call_bot/003_applied_migrations_namespace.sql` — adds `namespace` column + new composite PK (§Task 2)
- `db/migrations/selection/001_init.sql` — `candidate_events` table, `contacts.pipeline_added_at`, indexes, data-migration INSERT + backfill (§Task 3, §Task 18)

**Selection package (one responsibility per file):**
- `selection/__init__.py`
- `selection/errors.py` — `SelectionError`, `TopicCreationError`, `LLMApiError`
- `selection/common/__init__.py`
- `selection/common/constants.py` — `PAGE_SIZE = 10`, `TOPIC_TITLE`, `TOPIC_ICON_EMOJI`
- `selection/models/__init__.py`
- `selection/models/enums.py` — `EventType`, `TrackKind`, `TrackStateKind`, `FilterCategory`, `ReasonCode`, `FinalStatus`, `CardMode`
- `selection/models/candidate_event.py` — Pydantic `CandidateEvent` (frozen)
- `selection/models/track_state.py` — `PeriodTrackState`, `AnalysisTrackState`, `OtherTrackState` stubs
- `selection/models/list_page.py` — `ListPageData`, `CandidateRow`
- `selection/repositories/__init__.py`
- `selection/repositories/protocols.py` — `EventReader`, `EventWriter`, `EventBulkReader`, `ContactSelectionReader`, `ContactStatusWriter`
- `selection/repositories/candidate_events_repo.py` — `append`, `append_many`, `get_for_contact`, `get_batch_for_contacts`, `get_counts_by_category` (stub), `complete_and_schedule`
- `selection/repositories/redis_potential_session.py` — `RedisPotentialSession` Hash CRUD
- `selection/services/__init__.py`
- `selection/services/topic_service.py` — `PotentialTopicService.ensure_potential_topic / hide_potential_if_empty / refresh_potential_work_message`
- `selection/providers/__init__.py` — `get_all_providers()`
- `selection/providers/candidate_events.py`
- `selection/providers/contact_selection.py`
- `selection/providers/potential_session.py`
- `selection/providers/topic_service.py`
- `selection/features/__init__.py` — `auto_discover()`
- `selection/features/potential_pipeline/__init__.py` — `setup() -> Router` with `TopicFilter` + `ManagerAccessMiddleware` + `ContentFilterMiddleware`
- `selection/features/potential_pipeline/filters.py` — `PotentialTopicFilter`
- `selection/features/potential_pipeline/templates/__init__.py`
- `selection/features/potential_pipeline/templates/list.py` — `EmptyListTemplates`
- `selection/features/potential_pipeline/handlers/__init__.py` — `register_all(router)`
- `selection/features/potential_pipeline/handlers/start.py` — `/start` handler in Потенциальные topic
- `selection/features/potential_pipeline/render/__init__.py`
- `selection/features/potential_pipeline/render/empty_list.py` — renders placeholder for zero candidates

**libs shared additions:**
- `libs/telegram/__init__.py`
- `libs/telegram/topics.py` — `create_topic`, `hide_topic`, `unhide_topic`, `delete_topic`
- `libs/telegram/protocols.py` — `CallTopicEnsurer`, `PotentialTopicEnsurer`, `PotentialTopicHider`, `PotentialTopicRefresher`, `TopicApi` Protocols (ISP)
- `libs/telegram/filters.py` — generic `TopicFilter(reader)`
- `libs/telegram/edit_message.py` — extracted from `call_bot/features/trainee/render_card.py`
- `libs/common/time.py` — `BUSINESS_TZ`, `business_today()`

### Modified

- `libs/config.py` — already has `webapp_url`; no selection-specific settings this phase (topic title + icon are constants)
- `libs/providers/__init__.py` — add selection providers into `get_libs_providers()` call chain? (selection providers are in `selection/providers/`, assembled via its own `get_all_providers()`; `main.py` splats them into container — no libs change)
- `libs/providers/infra.py` — add JSONB codec confirmation comment (already done per architecture §P1); no code change
- `main.py` — import `selection.providers`, extend `make_async_container`, include `selection.features.auto_discover()` routers; add `events_isolation=storage.create_isolation()` + `state_ttl=timedelta(days=7)` on `RedisStorage`
- `call_bot/api/routes/__init__.py` — unchanged (no new webhook)
- `call_bot/repositories/redis_session.py` — add `save_call_topic_thread_id`, `get_call_topic_thread_id`
- `call_bot/features/trainee/handlers/start.py` — inject `CallTopicEnsurer` + `PotentialTopicEnsurer` + `ContactSelectionReader`, create / reuse call topic, pass `message_thread_id` to onboarding messages, recover ⭐ Потенциальные if trainee already has candidates
- `call_bot/features/trainee/__init__.py` — add `TopicFilter(reader=session.get_call_topic_thread_id)` to router
- `call_bot/features/trainee/render_card.py` — change `_edit_message` import to `libs/telegram/edit_message`
- `call_bot/features/trainee/render_batch.py` — same import change
- `call_bot/services/disposition_service.py` — after `apply_disposition`, if disposition ∈ {`wants_program`, `thinking`, `manually_added`} call `potential_topic.ensure_potential_topic(tid)` (injected `PotentialTopicEnsurer`) wrapped in `try/except TopicCreationError` → `logger.warning`
- `call_bot/api/routes/webapp/contact.py` — after contact create, schedule background `ensure_potential_topic(tid)` via `PotentialTopicEnsurer` with same fallback
- `call_bot/providers/contact.py` — nothing new here
- `.env.example` — no new keys for S1b
- `docs/selection/architecture.md` — mark S1b DONE in §17
- `docs/call/trainee/onboarding.md` — note trainee now works inside "📞 Обзвон" topic
- `docs/selection/potential-pipeline.md` — verify Russian-only empty-list copy matches implementation
- `.claude/rules/project-structure.md` — add `selection/` + `libs/telegram/` + `libs/common/time.py`
- `.claude/rules/dependency-injection.md` — add 5 new providers (`PotentialSessionProvider`, `CandidateEventsProvider`, `ContactSelectionProvider`, `TopicServiceProvider`, `CallTopicServiceProvider`) + 4 ISP Protocols + `TopicApi`
- `.claude/rules/database.md` — add `candidate_events` + `pipeline_added_at` column + indexes
- `.claude/rules/handlers.md` — add §28 Thread-aware trainee router
- `.claude/rules/middleware.md` — event_isolation requirement + TopicFilter mention
- `CLAUDE.md` — "Selection pipeline package" section

### Tests

- `tests/libs/telegram/test_topics.py` — unit tests for 4 Bot API wrappers
- `tests/libs/telegram/test_filters.py` — `TopicFilter` passes when thread_id matches / returns False otherwise / returns True when `reader` yields `None`
- `tests/libs/telegram/test_edit_message.py` — migrated from `tests/call_bot/features/trainee/test_render.py` (keep existing coverage; add no-op on TOPIC_DELETED)
- `tests/libs/common/test_time.py` — `business_today` returns `Asia/Tashkent` date around UTC midnight
- `tests/libs/test_migrate.py` — extend existing: applies `call_bot` + `selection` namespaces, backfill row for `applied_migrations.namespace`
- `tests/selection/conftest.py` — `SelectionMockHolder`, `_SelectionTestProvider`
- `tests/selection/repositories/test_candidate_events_repo.py` — `pytestmark = pytest.mark.xdist_group("db")`
- `tests/selection/repositories/test_redis_potential_session.py` — fakeredis
- `tests/selection/services/test_topic_service.py` — mock Bot, assert `@stamina.retry` + error paths
- `tests/selection/features/potential_pipeline/test_start.py` — `/start` in Потенциальные topic renders empty list
- `tests/selection/scenarios/test_s1b_disposition_creates_topic.py` — E2E: trainee saves disposition → topic created → `/start` in ⭐ Потенциальные renders empty list
- `tests/selection/test_data_migration.py` — verify backfill idempotent, correct rows generated
- `tests/call_bot/features/trainee/test_start.py` — add assertions for `ensure_call_topic` + `ensure_potential_topic` calls + `message_thread_id` passthrough

---

### Task 1: Scaffold selection package skeleton

**Files:**
- Create: `selection/__init__.py`
- Create: `selection/errors.py`
- Create: `selection/common/__init__.py`
- Create: `selection/common/constants.py`
- Create: `selection/models/__init__.py`
- Create: `selection/repositories/__init__.py`
- Create: `selection/services/__init__.py`
- Create: `selection/providers/__init__.py`
- Create: `selection/features/__init__.py`

- [ ] **Step 1: Create `selection/__init__.py`**

```python
"""Selection pipeline package — '⭐ Потенциальные' topic workflow."""
```

- [ ] **Step 2: Create `selection/errors.py`**

Exception classes inherit the `BaseAppError(message, *, details)` signature (`libs/errors.py`), matching the `call_bot` domain pattern. The class itself is the error code (error-handling-patterns §1).

```python
"""Selection domain errors."""

from libs.errors import BaseAppError, InfraError


class SelectionError(BaseAppError):
    """Root for selection domain errors."""


class TopicCreationError(InfraError):
    """createForumTopic / editForumTopic call failed after retries (3× stamina)."""


class LLMApiError(InfraError):
    """Gemini API failed after retries — raised by LLMNormalizer (lands in S3)."""


class EventNotFoundError(SelectionError):
    """CandidateEvent not found by id — lookup during flow finalization (S4+)."""
```

- [ ] **Step 3: Create `selection/common/constants.py`**

```python
"""Selection constants — page size, topic copy, filter keys."""

from typing import Final

PAGE_SIZE: Final[int] = 10

TOPIC_TITLE_RU: Final[str] = "⭐ Потенциальные"
TOPIC_TITLE_UZ: Final[str] = "⭐ Potensial"  # reserved for future per-trainee lang selection; §S1b uses RU only
TOPIC_ICON_EMOJI: Final[str] = "⭐"
```

- [ ] **Step 4: Create `selection/common/__init__.py`**

```python
"""selection.common — shared helpers + constants."""
```

- [ ] **Step 5: Stub each sub-package `__init__.py` as empty-docstring modules**

Each of `selection/models/__init__.py`, `selection/repositories/__init__.py`, `selection/services/__init__.py`, `selection/providers/__init__.py`, `selection/features/__init__.py` contains only:

```python
"""Placeholder — populated in later S1b tasks."""
```

- [ ] **Step 6: Run package import smoke test**

```bash
python -c "import selection; import selection.errors; import selection.common.constants as c; print(c.PAGE_SIZE)"
```

Expected: `10`

- [ ] **Step 7: Commit**

```bash
git add selection/
git commit -m "feat(s1b): scaffold selection package skeleton"
```

---

### Task 2: Namespace migration runner

**Files:**
- Modify: `db/migrate.py`
- Create: `db/migrations/call_bot/003_applied_migrations_namespace.sql`
- Modify: `tests/libs/test_migrate.py`

- [ ] **Step 1: Write failing test for two-namespace application**

Append to `tests/libs/test_migrate.py`:

```python
@pytest.mark.xdist_group("db")
async def test_runs_call_bot_and_selection_namespaces(test_pool, tmp_path, monkeypatch):
    call_dir = tmp_path / "call_bot"; call_dir.mkdir()
    (call_dir / "001_a.sql").write_text("CREATE TABLE call_bot.a(id int);")
    sel_dir = tmp_path / "selection"; sel_dir.mkdir()
    (sel_dir / "001_b.sql").write_text("CREATE TABLE call_bot.b(id int);")

    monkeypatch.setattr(
        "db.migrate.MIGRATION_NAMESPACES",
        {"call_bot": call_dir, "selection": sel_dir},
    )
    await run_migrations(test_pool)

    rows = await test_pool.fetch(
        "SELECT namespace, filename FROM call_bot.applied_migrations "
        "ORDER BY namespace, filename"
    )
    assert [(r["namespace"], r["filename"]) for r in rows] == [
        ("call_bot", "001_a.sql"),
        ("selection", "001_b.sql"),
    ]
```

- [ ] **Step 2: Run test — expect FAIL (`MIGRATION_NAMESPACES` missing)**

```bash
pytest tests/libs/test_migrate.py::test_runs_call_bot_and_selection_namespaces -v
```

Expected: `AttributeError: module 'db.migrate' has no attribute 'MIGRATION_NAMESPACES'`

- [ ] **Step 3: Create `db/migrations/call_bot/003_applied_migrations_namespace.sql`**

```sql
-- Namespace-aware tracking: support multiple migration directories.
-- Existing rows backfilled to namespace='call_bot'.

ALTER TABLE call_bot.applied_migrations
    ADD COLUMN IF NOT EXISTS namespace text;

UPDATE call_bot.applied_migrations
SET namespace = 'call_bot'
WHERE namespace IS NULL;

ALTER TABLE call_bot.applied_migrations
    ALTER COLUMN namespace SET NOT NULL;

ALTER TABLE call_bot.applied_migrations
    DROP CONSTRAINT IF EXISTS applied_migrations_filename_key;

ALTER TABLE call_bot.applied_migrations
    DROP CONSTRAINT IF EXISTS applied_migrations_pkey;

ALTER TABLE call_bot.applied_migrations
    ADD CONSTRAINT applied_migrations_pkey PRIMARY KEY (namespace, filename);
```

- [ ] **Step 4: Rewrite `db/migrate.py`**

```python
"""Namespaced migration runner — applies each namespace's SQL files in filename order."""

from __future__ import annotations

from pathlib import Path

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

_ROOT = Path(__file__).parent / "migrations"

MIGRATION_NAMESPACES: dict[str, Path] = {
    "call_bot": _ROOT / "call_bot",
    "selection": _ROOT / "selection",
}

_CREATE_TRACKING_TABLE = """\
CREATE TABLE IF NOT EXISTS call_bot.applied_migrations (
    id integer GENERATED ALWAYS AS IDENTITY,
    namespace text NOT NULL DEFAULT 'call_bot',
    filename text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (namespace, filename)
);
"""

_LOCK_ID = 77_000_001


async def run_migrations(pool: asyncpg.Pool) -> None:
    """Apply every unapplied migration across every namespace."""
    async with pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_ID)
        try:
            await conn.execute("CREATE SCHEMA IF NOT EXISTS call_bot")
            await conn.execute(_CREATE_TRACKING_TABLE)

            applied_rows = await conn.fetch(
                "SELECT namespace, filename FROM call_bot.applied_migrations"
            )
            applied: set[tuple[str, str]] = {
                (r["namespace"], r["filename"]) for r in applied_rows
            }

            new_count = 0
            for namespace, directory in MIGRATION_NAMESPACES.items():
                if not directory.exists():
                    logger.warning("migrations_dir_missing", namespace=namespace, path=str(directory))
                    continue
                files = sorted(
                    f for f in directory.iterdir()
                    if f.suffix == ".sql" and (namespace, f.name) not in applied
                )
                for sql_file in files:
                    sql = sql_file.read_text(encoding="utf-8")
                    try:
                        async with conn.transaction():
                            await conn.execute(sql)
                            await conn.execute(
                                "INSERT INTO call_bot.applied_migrations (namespace, filename) "
                                "VALUES ($1, $2)",
                                namespace, sql_file.name,
                            )
                    except Exception:
                        logger.exception(
                            "migration_failed", namespace=namespace, filename=sql_file.name,
                        )
                        raise
                    logger.info("migration_applied", namespace=namespace, filename=sql_file.name)
                    new_count += 1
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", _LOCK_ID)

    logger.info("migrations_complete", applied_new=new_count)
```

- [ ] **Step 5: Run test — expect PASS**

```bash
pytest tests/libs/test_migrate.py -v
```

Expected: all tests green, including the new one.

- [ ] **Step 6: Run full libs migration suite — existing tests must still pass**

```bash
pytest tests/libs/test_migrate.py tests/libs/ -v
```

Expected: green.

- [ ] **Step 7: Commit**

```bash
git add db/migrate.py db/migrations/call_bot/003_applied_migrations_namespace.sql tests/libs/test_migrate.py
git commit -m "feat(s1b): namespaced migration runner (call_bot + selection)"
```

---

### Task 3: `db/migrations/selection/001_init.sql` — candidate_events + pipeline_added_at + indexes

**Files:**
- Create: `db/migrations/selection/001_init.sql`

> Data-migration backfill (`added_to_pipeline` events + `pipeline_added_at`) is split into its own section at the bottom of the file (§Task 18 verifies it) so a developer can read the schema without scrolling past data seeds. Task 3 ships schema only; Task 18 appends the data section to the same file.

- [ ] **Step 1: Write failing integration test for table existence + columns**

Create `tests/selection/repositories/test_candidate_events_repo.py`:

```python
import pytest
from selection.repositories.candidate_events_repo import CandidateEventsRepository

pytestmark = pytest.mark.xdist_group("db")


async def test_table_has_expected_columns(test_pool):
    row = await test_pool.fetchrow(
        """
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema='call_bot' AND table_name='candidate_events'
        ORDER BY ordinal_position
        """
    )
    assert row is not None, "candidate_events table missing"

    cols = await test_pool.fetch(
        """
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema='call_bot' AND table_name='candidate_events'
        ORDER BY ordinal_position
        """
    )
    colmap = {c["column_name"]: (c["data_type"], c["is_nullable"]) for c in cols}
    assert colmap["id"] == ("bigint", "NO")
    assert colmap["contact_id"] == ("bigint", "NO")
    assert colmap["event_type"] == ("text", "NO")
    assert colmap["payload"] == ("jsonb", "NO")
    assert colmap["created_at"] == ("timestamp with time zone", "NO")
    assert colmap["created_by"] == ("bigint", "YES")


async def test_contacts_pipeline_added_at_exists(test_pool):
    row = await test_pool.fetchrow(
        """
        SELECT data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema='call_bot' AND table_name='contacts' AND column_name='pipeline_added_at'
        """
    )
    assert row is not None
    assert row["data_type"] == "timestamp with time zone"
    assert row["is_nullable"] == "YES"
```

- [ ] **Step 2: Run test — expect FAIL (table / column missing)**

```bash
pytest tests/selection/repositories/test_candidate_events_repo.py -v
```

- [ ] **Step 3: Create `db/migrations/selection/001_init.sql` (schema section)**

```sql
-- Selection pipeline — event store + contacts denormalization.
-- Schema: call_bot (single DB, same as existing call_bot tables).

-- 1. Denormalized pipeline timestamp on contacts (see architecture §5.5).
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS pipeline_added_at timestamptz;

-- 2. Append-only event store. `GENERATED ALWAYS AS IDENTITY` preferred over
--    legacy `bigserial` (postgres-patterns skill §4 — modern SQL standard,
--    avoids sequence ownership confusion on rename/drop).
CREATE TABLE IF NOT EXISTS call_bot.candidate_events (
    id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id  bigint      NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    event_type  text        NOT NULL,
    payload     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint
);

-- 3. Indexes (architecture §5.5, §10.1).
CREATE INDEX IF NOT EXISTS idx_events_contact_created_desc
    ON call_bot.candidate_events (contact_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_events_type
    ON call_bot.candidate_events (event_type);

CREATE INDEX IF NOT EXISTS idx_contacts_pipeline_active
    ON call_bot.contacts (assigned_to, pipeline_added_at DESC)
    WHERE status IN ('hot', 'warm')
      AND archived_at IS NULL
      AND in_program_at IS NULL;
```

- [ ] **Step 4: Run schema test — expect PASS**

```bash
pytest tests/selection/repositories/test_candidate_events_repo.py -v
```

Expected: both tests green.

- [ ] **Step 5: Commit**

```bash
git add db/migrations/selection/001_init.sql tests/selection/repositories/test_candidate_events_repo.py
git commit -m "feat(s1b): candidate_events table + pipeline_added_at column + indexes"
```

---

### Task 4: Models — enums + CandidateEvent + track_state stubs + ListPageData

**Files:**
- Create: `selection/models/enums.py`
- Create: `selection/models/candidate_event.py`
- Create: `selection/models/track_state.py`
- Create: `selection/models/list_page.py`
- Modify: `selection/models/__init__.py`
- Create: `tests/selection/models/__init__.py`
- Create: `tests/selection/models/test_candidate_event.py`

- [ ] **Step 1: Write failing test for `CandidateEvent` frozen + payload codec**

Create `tests/selection/models/test_candidate_event.py`:

```python
from datetime import datetime, UTC

import pytest

from selection.models.candidate_event import CandidateEvent
from selection.models.enums import EventType


def test_frozen_instance_rejects_mutation():
    ev = CandidateEvent(
        id=1,
        contact_id=42,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_at=datetime.now(UTC),
        created_by=100,
    )
    with pytest.raises(ValueError):
        ev.payload = {}  # type: ignore[misc]


def test_unknown_event_type_rejected():
    with pytest.raises(ValueError):
        CandidateEvent(
            id=1, contact_id=1, event_type="bogus",
            payload={}, created_at=datetime.now(UTC), created_by=None,
        )
```

- [ ] **Step 2: Run test — expect FAIL (module missing)**

```bash
pytest tests/selection/models/test_candidate_event.py -v
```

- [ ] **Step 3: Create `selection/models/enums.py`**

```python
"""Selection domain enums — StrEnum members, Russian-only labels live in templates."""

from enum import StrEnum


class EventType(StrEnum):
    """All event_type values that may appear in candidate_events.

    S1b only writes ADDED_TO_PIPELINE. S2–S6 add the rest.
    """
    ADDED_TO_PIPELINE = "added_to_pipeline"
    ACTION_SCHEDULED = "action_scheduled"
    ACTION_EXTENDED = "action_extended"
    ACTION_CANCELLED = "action_cancelled"
    ACTION_COMPLETED = "action_completed"
    ANALYSIS_SUBMITTED = "analysis_submitted"
    ANALYSIS_RESULT = "analysis_result"
    CONTACT_REJECTED = "contact_rejected"
    CONTACT_ARCHIVED = "contact_archived"
    CONTACT_RETURNED_TO_QUEUE = "contact_returned_to_queue"
    CONTACT_JOINED_PROGRAM = "contact_joined_program"
    CONTACT_NOT_JOINED_PROGRAM = "contact_not_joined_program"


class TrackKind(StrEnum):
    A = "A"
    B = "B"
    C = "C"


class TrackStateKind(StrEnum):
    EMPTY = "empty"
    WAITING = "waiting"
    ACTIVE = "active"
    CLOSED = "closed"


class FilterCategory(StrEnum):
    TODAY = "today"
    OVERDUE = "overdue"
    WAITING_PERIOD = "waiting_period"
    COKE = "coke"
    ANALYSES = "analyses"
    OTHER = "other"
    NEW = "new"
    IDLE = "idle"
    REJECTED = "rejected"
    NOT_JOINED = "not_joined"


class FinalStatus(StrEnum):
    JOINED = "joined"
    ARCHIVED = "archived"
    RETURNED_TO_QUEUE = "returned_to_queue"


class CardMode(StrEnum):
    NORMAL = "normal"
    OTHER_ACTIVE = "other_active"
    REJECTED = "rejected"
    IN_PROGRAM = "in_program"
    NOT_JOINED = "not_joined"


class ReasonCode(StrEnum):
    """S2+ will add entries. S1b keeps the enum empty-shaped for forward compat."""
    # Populated in S4/S5/S6.
```

- [ ] **Step 4: Create `selection/models/candidate_event.py`**

```python
"""CandidateEvent — single row in call_bot.candidate_events."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from selection.models.enums import EventType


class CandidateEvent(BaseModel):
    """Immutable projection of one event row. asyncpg Record → `model_validate(dict(row))`."""

    model_config = ConfigDict(frozen=True)

    id: int
    contact_id: int
    event_type: EventType
    payload: dict[str, Any]
    created_at: datetime
    created_by: int | None
```

- [ ] **Step 5: Create `selection/models/track_state.py` (stubs for S1b; S4/S5/S6 extend)**

```python
"""Track state frozen dataclasses. Only 'empty' variant is populated in S1b."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from selection.models.enums import TrackStateKind


@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY
    expected: date | None = None
    overdue_days: int = 0


@dataclass(frozen=True, slots=True)
class AnalysisTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY


@dataclass(frozen=True, slots=True)
class OtherTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY
```

- [ ] **Step 6: Create `selection/models/list_page.py`**

```python
"""List page models — row + page container."""

from dataclasses import dataclass

from selection.models.enums import FilterCategory, FinalStatus
from selection.models.track_state import AnalysisTrackState, OtherTrackState, PeriodTrackState


@dataclass(frozen=True, slots=True)
class CandidateRow:
    id: int
    name: str
    track_a: PeriodTrackState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    final_status: FinalStatus | None


@dataclass(frozen=True, slots=True)
class ListPageData:
    rows: tuple[CandidateRow, ...]
    page: int
    total_pages: int
    total: int
    filter: FilterCategory | None
    counts: dict[FilterCategory, int]
```

- [ ] **Step 7: Update `selection/models/__init__.py`**

```python
"""selection.models — frozen models + enums."""

from selection.models.candidate_event import CandidateEvent
from selection.models.enums import (
    CardMode,
    EventType,
    FilterCategory,
    FinalStatus,
    ReasonCode,
    TrackKind,
    TrackStateKind,
)
from selection.models.list_page import CandidateRow, ListPageData
from selection.models.track_state import AnalysisTrackState, OtherTrackState, PeriodTrackState

__all__ = [
    "AnalysisTrackState",
    "CandidateEvent",
    "CandidateRow",
    "CardMode",
    "EventType",
    "FilterCategory",
    "FinalStatus",
    "ListPageData",
    "OtherTrackState",
    "PeriodTrackState",
    "ReasonCode",
    "TrackKind",
    "TrackStateKind",
]
```

- [ ] **Step 8: Run test — expect PASS**

```bash
pytest tests/selection/models/ -v
```

- [ ] **Step 9: Commit**

```bash
git add selection/models/ tests/selection/models/
git commit -m "feat(s1b): selection models — enums, CandidateEvent, track state stubs, ListPageData"
```

---

### Task 5: `CandidateEventsRepository` — append, append_many, get_for_contact, get_batch_for_contacts, complete_and_schedule

**Files:**
- Create: `selection/repositories/protocols.py`
- Create: `selection/repositories/candidate_events_repo.py`
- Modify: `tests/selection/repositories/test_candidate_events_repo.py`

- [ ] **Step 1: Add failing test for `append` + `get_for_contact`**

Append to `tests/selection/repositories/test_candidate_events_repo.py`:

```python
from datetime import UTC, datetime
from selection.models.candidate_event import CandidateEvent
from selection.models.enums import EventType


@pytest.fixture
async def repo(test_pool):
    return CandidateEventsRepository(test_pool)


async def test_append_and_read_back(repo, test_pool, make_contact):
    contact = await make_contact(status="hot")
    event_id = await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_by=777,
    )
    assert event_id > 0

    events = await repo.get_for_contact(contact.id)
    assert len(events) == 1
    ev = events[0]
    assert ev.contact_id == contact.id
    assert ev.event_type == EventType.ADDED_TO_PIPELINE
    assert ev.payload == {"disposition": "wants_program"}
    assert ev.created_by == 777


async def test_append_many_is_atomic(repo, test_pool, make_contact):
    contact = await make_contact(status="hot")
    ids = await repo.append_many([
        {"contact_id": contact.id, "event_type": EventType.ADDED_TO_PIPELINE,
         "payload": {"d": "wants_program"}, "created_by": 1},
        {"contact_id": contact.id, "event_type": EventType.ACTION_SCHEDULED,
         "payload": {"kind": "waiting_period", "expected_date": "2026-05-01"}, "created_by": 1},
    ])
    assert len(ids) == 2

    events = await repo.get_for_contact(contact.id)
    assert len(events) == 2
    assert events[0].event_type == EventType.ADDED_TO_PIPELINE
    assert events[1].event_type == EventType.ACTION_SCHEDULED


async def test_get_batch_returns_dict_keyed_by_contact_id(repo, make_contact):
    a = await make_contact(status="hot")
    b = await make_contact(status="hot")
    await repo.append(contact_id=a.id, event_type=EventType.ADDED_TO_PIPELINE, payload={}, created_by=1)
    await repo.append(contact_id=b.id, event_type=EventType.ADDED_TO_PIPELINE, payload={}, created_by=1)
    await repo.append(contact_id=a.id, event_type=EventType.ACTION_SCHEDULED, payload={"kind": "coke"}, created_by=1)

    batch = await repo.get_batch_for_contacts([a.id, b.id])
    assert len(batch[a.id]) == 2
    assert len(batch[b.id]) == 1


async def test_complete_and_schedule_is_atomic(repo, make_contact):
    contact = await make_contact(status="hot")
    completed_id, scheduled_id = await repo.complete_and_schedule(
        contact_id=contact.id,
        completed_event_type=EventType.ACTION_COMPLETED,
        completed_payload={"kind": "period_started"},
        scheduled_event_type=EventType.ACTION_SCHEDULED,
        scheduled_payload={"kind": "coke_course", "expected_date": "2026-05-22"},
        created_by=777,
    )
    assert completed_id > 0
    assert scheduled_id > completed_id

    events = await repo.get_for_contact(contact.id)
    assert [e.event_type for e in events] == [EventType.ACTION_COMPLETED, EventType.ACTION_SCHEDULED]
```

- [ ] **Step 2: Run test — expect FAIL (repo class missing)**

```bash
pytest tests/selection/repositories/test_candidate_events_repo.py -v
```

- [ ] **Step 3: Create `selection/repositories/protocols.py`**

```python
"""ISP protocols for selection repositories. Handlers depend on protocols, not classes."""

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable

from selection.models.candidate_event import CandidateEvent
from selection.models.enums import EventType, FilterCategory


@runtime_checkable
class EventWriter(Protocol):
    """Write a single event or an atomic pair."""

    async def append(
        self, *, contact_id: int, event_type: EventType,
        payload: dict[str, Any], created_by: int | None,
    ) -> int: ...


@runtime_checkable
class EventBulkWriter(Protocol):
    """Atomic multi-event append (transactional)."""

    async def append_many(self, events: Sequence[dict[str, Any]]) -> list[int]: ...

    async def complete_and_schedule(
        self, *,
        contact_id: int,
        completed_event_type: EventType,
        completed_payload: dict[str, Any],
        scheduled_event_type: EventType,
        scheduled_payload: dict[str, Any],
        created_by: int | None,
    ) -> tuple[int, int]: ...


@runtime_checkable
class EventReader(Protocol):
    async def get_for_contact(self, contact_id: int) -> list[CandidateEvent]: ...


@runtime_checkable
class EventBulkReader(Protocol):
    async def get_batch_for_contacts(self, contact_ids: Sequence[int]) -> dict[int, list[CandidateEvent]]: ...

    async def get_counts_by_category(self, telegram_id: int) -> dict[FilterCategory, int]: ...


@runtime_checkable
class ContactSelectionReader(Protocol):
    """Thin reader over call_bot.contacts restricted to selection queries."""

    async def has_candidates_in_pipeline(self, telegram_id: int) -> bool: ...
```

- [ ] **Step 4: Create `selection/repositories/candidate_events_repo.py`**

```python
"""Append-only event store access."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import asyncpg
import structlog

from selection.models.candidate_event import CandidateEvent
from selection.models.enums import EventType, FilterCategory

logger = structlog.get_logger(__name__)


class CandidateEventsRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def append(
        self, *, contact_id: int, event_type: EventType,
        payload: dict[str, Any], created_by: int | None,
    ) -> int:
        # `asyncpg.ForeignKeyViolationError` propagates when contact_id is stale — that's a
        # programmer bug in the caller, should crash loudly (error-handling skill, "Fail fast").
        # S4+ may wrap in a typed error once handlers actually branch on it.
        row = await self._pool.fetchrow(
            """
            INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3, $4)
            RETURNING id
            """,
            contact_id, event_type.value, payload, created_by,
        )
        assert row is not None
        logger.info(
            "event_appended",
            event_type=event_type.value, event_id=row["id"],
            contact_id=contact_id, created_by=created_by,
        )
        return row["id"]

    async def append_many(self, events: Sequence[dict[str, Any]]) -> list[int]:
        """Atomic batch insert.

        Loop per row is fine at the S1b use-case scale (≤2 rows — complete_and_schedule).
        If S4+ grows this past ~10 rows per call, switch to UNNEST with `copy_records_to_table`
        (see postgres-patterns §8 batch inserts). Single round-trip today, not a bottleneck.
        """
        if not events:
            return []
        async with self._pool.acquire() as conn, conn.transaction():
            ids: list[int] = []
            for ev in events:
                row = await conn.fetchrow(
                    """
                    INSERT INTO call_bot.candidate_events
                        (contact_id, event_type, payload, created_by)
                    VALUES ($1, $2, $3, $4)
                    RETURNING id
                    """,
                    ev["contact_id"],
                    EventType(ev["event_type"]).value,
                    ev["payload"],
                    ev.get("created_by"),
                )
                assert row is not None
                ids.append(row["id"])
        return ids

    async def complete_and_schedule(
        self, *,
        contact_id: int,
        completed_event_type: EventType,
        completed_payload: dict[str, Any],
        scheduled_event_type: EventType,
        scheduled_payload: dict[str, Any],
        created_by: int | None,
    ) -> tuple[int, int]:
        async with self._pool.acquire() as conn, conn.transaction():
            completed_row = await conn.fetchrow(
                """
                INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_by)
                VALUES ($1, $2, $3, $4) RETURNING id
                """,
                contact_id, completed_event_type.value, completed_payload, created_by,
            )
            scheduled_row = await conn.fetchrow(
                """
                INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_by)
                VALUES ($1, $2, $3, $4) RETURNING id
                """,
                contact_id, scheduled_event_type.value, scheduled_payload, created_by,
            )
        assert completed_row is not None and scheduled_row is not None
        return completed_row["id"], scheduled_row["id"]

    async def get_for_contact(self, contact_id: int) -> list[CandidateEvent]:
        rows = await self._pool.fetch(
            """
            SELECT id, contact_id, event_type, payload, created_at, created_by
            FROM call_bot.candidate_events
            WHERE contact_id = $1
            ORDER BY created_at, id
            """,
            contact_id,
        )
        return [CandidateEvent.model_validate(dict(r)) for r in rows]

    async def get_batch_for_contacts(
        self, contact_ids: Sequence[int],
    ) -> dict[int, list[CandidateEvent]]:
        if not contact_ids:
            return {}
        rows = await self._pool.fetch(
            """
            SELECT id, contact_id, event_type, payload, created_at, created_by
            FROM call_bot.candidate_events
            WHERE contact_id = ANY($1::bigint[])
            ORDER BY contact_id, created_at, id
            """,
            list(contact_ids),
        )
        result: dict[int, list[CandidateEvent]] = {cid: [] for cid in contact_ids}
        for r in rows:
            result[r["contact_id"]].append(CandidateEvent.model_validate(dict(r)))
        return result

    async def get_counts_by_category(self, telegram_id: int) -> dict[FilterCategory, int]:
        """S7 wires real predicates. S1b returns all zeros so callers behave consistently."""
        return dict.fromkeys(FilterCategory, 0)
```

- [ ] **Step 5: Run tests — expect PASS**

```bash
pytest tests/selection/repositories/test_candidate_events_repo.py -v
```

- [ ] **Step 6: Commit**

```bash
git add selection/repositories/ tests/selection/repositories/test_candidate_events_repo.py
git commit -m "feat(s1b): CandidateEventsRepository with atomic append + bulk read"
```

---

### Task 6: `ContactSelectionReader` + `contact_selection_repo.py`

**Files:**
- Create: `selection/repositories/contact_selection_repo.py`
- Create: `tests/selection/repositories/test_contact_selection_reader.py`

- [ ] **Step 1: Write failing test for `has_candidates_in_pipeline`**

```python
import pytest
from selection.repositories.contact_selection_repo import ContactSelectionRepository

pytestmark = pytest.mark.xdist_group("db")


async def test_has_candidates_returns_false_without_rows(test_pool):
    repo = ContactSelectionRepository(test_pool)
    assert await repo.has_candidates_in_pipeline(12345) is False


async def test_has_candidates_true_when_hot_contact_assigned(test_pool, make_contact):
    await make_contact(status="hot", assigned_to=12345, pipeline_added_at="now")
    repo = ContactSelectionRepository(test_pool)
    assert await repo.has_candidates_in_pipeline(12345) is True


async def test_has_candidates_excludes_archived(test_pool, make_contact):
    await make_contact(status="hot", assigned_to=12345, pipeline_added_at="now", archived_at="now")
    repo = ContactSelectionRepository(test_pool)
    assert await repo.has_candidates_in_pipeline(12345) is False
```

- [ ] **Step 2: Run test — expect FAIL**

```bash
pytest tests/selection/repositories/test_contact_selection_reader.py -v
```

- [ ] **Step 3: Implement `selection/repositories/contact_selection_repo.py`**

```python
"""Thin read-only reader over call_bot.contacts for selection-specific queries."""

from __future__ import annotations

import asyncpg


class ContactSelectionRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def has_candidates_in_pipeline(self, telegram_id: int) -> bool:
        row = await self._pool.fetchrow(
            """
            SELECT 1
            FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND archived_at IS NULL
              AND in_program_at IS NULL
              AND pipeline_added_at IS NOT NULL
            LIMIT 1
            """,
            telegram_id,
        )
        return row is not None
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add selection/repositories/contact_selection_repo.py tests/selection/repositories/test_contact_selection_reader.py
git commit -m "feat(s1b): ContactSelectionRepository.has_candidates_in_pipeline"
```

---

### Task 7: `RedisPotentialSession` — Hash CRUD, TTL 30d, five fields

**Files:**
- Create: `selection/repositories/redis_potential_session.py`
- Create: `tests/selection/repositories/test_redis_potential_session.py`

- [ ] **Step 1: Write failing test using fakeredis**

```python
import pytest
from fakeredis.aioredis import FakeRedis

from selection.repositories.redis_potential_session import RedisPotentialSession

# pytest-asyncio `auto` mode (pyproject.toml) — no `pytestmark = pytest.mark.asyncio` needed.


@pytest.fixture
async def session() -> RedisPotentialSession:
    redis = FakeRedis(decode_responses=True)
    return RedisPotentialSession(redis)


async def test_thread_id_round_trip(session):
    await session.save_thread_id(42, 1001)
    assert await session.get_thread_id(42) == 1001


async def test_missing_thread_id_returns_none(session):
    assert await session.get_thread_id(99) is None


async def test_clear_thread_id(session):
    await session.save_thread_id(42, 1001)
    await session.clear_thread_id(42)
    assert await session.get_thread_id(42) is None


async def test_msg_id_round_trip(session):
    await session.save_msg_id(42, 555)
    assert await session.get_msg_id(42) == 555


async def test_page_filter_opened_contact_id(session):
    await session.save_ui_state(42, page=3, filter_key="waiting_period", opened_contact_id=None)
    state = await session.get_ui_state(42)
    assert state == {"page": 3, "filter": "waiting_period", "opened_contact_id": None}


async def test_ttl_is_30_days(session):
    await session.save_thread_id(42, 1001)
    # Inspect EXPIRE via underlying client.
    redis = session._redis  # noqa: SLF001 — test-only introspection
    ttl = await redis.ttl("pot:session:42")
    assert 29 * 86400 < ttl <= 30 * 86400


# Property-based round-trip — catches TypedDict field drift (see PM-6).
from hypothesis import given, strategies as st, settings, HealthCheck


@given(
    page=st.integers(min_value=0, max_value=10_000),
    filter_key=st.one_of(st.none(), st.sampled_from(["today", "overdue", "waiting_period"])),
    opened_contact_id=st.one_of(st.none(), st.integers(min_value=1, max_value=10**12)),
)
@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
async def test_ui_state_round_trip(session, page, filter_key, opened_contact_id):
    await session.save_ui_state(
        42, page=page, filter_key=filter_key, opened_contact_id=opened_contact_id,
    )
    state = await session.get_ui_state(42)
    assert state["page"] == page
    assert state["filter"] == filter_key
    assert state["opened_contact_id"] == opened_contact_id
```

- [ ] **Step 2: Run test — expect FAIL**

```bash
pytest tests/selection/repositories/test_redis_potential_session.py -v
```

- [ ] **Step 3: Implement `selection/repositories/redis_potential_session.py`**

```python
"""Redis Hash storage for trainee UI state in the ⭐ Потенциальные topic.

Key schema: pot:session:{tid}
Fields: thread_id, msg_id, page, filter, opened_contact_id
TTL: 30 days, refreshed on every write (architecture §6.10).

No @stamina.retry decorators — per `.claude/rules/error-handling.md #4`, local Docker Redis
uses redis-py's built-in reconnection; webhook HTTP boundary keeps `try/except (ConnectionError,
TimeoutError)` for 500 responses. Adding stamina here duplicates retry budget.
"""

from __future__ import annotations

from typing import Final, TypedDict

from redis.asyncio import Redis

_PREFIX: Final[str] = "pot:session"
_TTL_SECONDS: Final[int] = 30 * 86400


class PotentialUIState(TypedDict):
    """Tightened return shape for `get_ui_state` — no more `dict[str, int | str | None]`."""
    page: int
    filter: str | None
    opened_contact_id: int | None


def _key(tid: int) -> str:
    return f"{_PREFIX}:{tid}"


class RedisPotentialSession:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def _set_field(self, tid: int, field: str, value: str) -> None:
        """Non-transactional pipeline: HSET + EXPIRE in one round-trip.

        Per redis-patterns §8 — non-transactional pipeline is the right tool for
        "set then refresh TTL": we don't need atomicity, we need one network hop.
        """
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(_key(tid), field, value)
            pipe.expire(_key(tid), _TTL_SECONDS)
            await pipe.execute()

    async def save_thread_id(self, tid: int, thread_id: int) -> None:
        await self._set_field(tid, "thread_id", str(thread_id))

    async def get_thread_id(self, tid: int) -> int | None:
        raw = await self._redis.hget(_key(tid), "thread_id")
        return int(raw) if raw is not None else None

    async def clear_thread_id(self, tid: int) -> None:
        await self._redis.hdel(_key(tid), "thread_id", "msg_id")

    async def save_msg_id(self, tid: int, msg_id: int) -> None:
        await self._set_field(tid, "msg_id", str(msg_id))

    async def get_msg_id(self, tid: int) -> int | None:
        raw = await self._redis.hget(_key(tid), "msg_id")
        return int(raw) if raw is not None else None

    async def clear_msg_id(self, tid: int) -> None:
        await self._redis.hdel(_key(tid), "msg_id")

    async def save_ui_state(
        self, tid: int, *, page: int, filter_key: str | None, opened_contact_id: int | None,
    ) -> None:
        mapping = {
            "page": str(page),
            "filter": filter_key or "",
            "opened_contact_id": str(opened_contact_id) if opened_contact_id is not None else "",
        }
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(_key(tid), mapping=mapping)
            pipe.expire(_key(tid), _TTL_SECONDS)
            await pipe.execute()

    async def get_ui_state(self, tid: int) -> PotentialUIState:
        # Redis Hash stores strings; empty string sentinel means "unset" (see save_ui_state).
        # Uses `.get(...) or None` — idiomatic for "missing or empty string → None" (idioms §7).
        raw = await self._redis.hgetall(_key(tid))
        opened = raw.get("opened_contact_id") or None
        return PotentialUIState(
            page=int(raw.get("page") or 0),
            filter=raw.get("filter") or None,
            opened_contact_id=int(opened) if opened else None,
        )

    async def unlink(self, tid: int) -> None:
        """Full cleanup for deactivation procedure (architecture §18)."""
        await self._redis.unlink(_key(tid))
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add selection/repositories/redis_potential_session.py tests/selection/repositories/test_redis_potential_session.py
git commit -m "feat(s1b): RedisPotentialSession Hash store with 30d TTL"
```

---

### Task 8: `libs/telegram/` generics — topics, protocols, filters, edit_message

**Files:**
- Create: `libs/telegram/__init__.py`
- Create: `libs/telegram/topics.py`
- Create: `libs/telegram/protocols.py`
- Create: `libs/telegram/filters.py`
- Create: `libs/telegram/edit_message.py`
- Create: `tests/libs/telegram/__init__.py`
- Create: `tests/libs/telegram/test_topics.py`
- Create: `tests/libs/telegram/test_filters.py`
- Create: `tests/libs/telegram/test_edit_message.py`
- Modify: `call_bot/features/trainee/render_card.py` (import `_edit_message` from libs)
- Modify: `call_bot/features/trainee/render_batch.py` (import change)

- [ ] **Step 1: Write failing test for topics wrappers**

```python
from unittest.mock import AsyncMock

import pytest

from libs.telegram import topics


@pytest.fixture
def bot():
    return AsyncMock()


async def test_create_topic_calls_bot_api(bot):
    bot.create_forum_topic.return_value = type("T", (), {"message_thread_id": 123})()
    thread_id = await topics.create_topic(bot, chat_id=42, name="⭐ Потенциальные", icon_color=0xFFD67E)
    bot.create_forum_topic.assert_awaited_once_with(chat_id=42, name="⭐ Потенциальные", icon_color=0xFFD67E)
    assert thread_id == 123


async def test_hide_topic_calls_edit_with_hidden_true(bot):
    await topics.hide_topic(bot, chat_id=42, thread_id=7)
    bot.edit_forum_topic.assert_awaited_once_with(chat_id=42, message_thread_id=7, hidden=True)


async def test_unhide_topic_calls_edit_with_hidden_false(bot):
    await topics.unhide_topic(bot, chat_id=42, thread_id=7)
    bot.edit_forum_topic.assert_awaited_once_with(chat_id=42, message_thread_id=7, hidden=False)


async def test_delete_topic_calls_bot_api(bot):
    await topics.delete_topic(bot, chat_id=42, thread_id=7)
    bot.delete_forum_topic.assert_awaited_once_with(chat_id=42, message_thread_id=7)
```

- [ ] **Step 2: Run test — expect FAIL**

```bash
pytest tests/libs/telegram/test_topics.py -v
```

- [ ] **Step 3: Create `libs/telegram/topics.py`**

```python
"""Thin Bot API wrappers for Private Chat Topics (Bot API 9.4+, aiogram 3.25+).

Requirements:
- Bot owner has enabled "Threaded Mode" in @BotFather (architecture §6.0).
- `icon_color` MUST be one of the six allowed constants — any other value is rejected by Telegram.
  Allowed values (from forum-topics.md reference):
    7_322_096   blue
    16_766_590  yellow (= 0xFFD67E)
    13_338_331  purple
    9_367_192   green
    16_749_490  pink
    16_478_047  red
"""

from __future__ import annotations

from typing import Final

from aiogram import Bot

ICON_COLOR_YELLOW: Final[int] = 16_766_590  # matches architecture §6 ⭐ Потенциальные default
DEFAULT_ICON_COLOR: Final[int] = ICON_COLOR_YELLOW


async def create_topic(
    bot: Bot, *, chat_id: int, name: str, icon_color: int = DEFAULT_ICON_COLOR,
) -> int:
    """Call createForumTopic; return the new message_thread_id.

    Raises `TelegramBadRequest` if user hasn't enabled topics for this bot or
    `icon_color` is not one of the six allowed values.
    """
    topic = await bot.create_forum_topic(chat_id=chat_id, name=name, icon_color=icon_color)
    return topic.message_thread_id


async def hide_topic(bot: Bot, *, chat_id: int, thread_id: int) -> None:
    await bot.edit_forum_topic(chat_id=chat_id, message_thread_id=thread_id, hidden=True)


async def unhide_topic(bot: Bot, *, chat_id: int, thread_id: int) -> None:
    await bot.edit_forum_topic(chat_id=chat_id, message_thread_id=thread_id, hidden=False)


async def delete_topic(bot: Bot, *, chat_id: int, thread_id: int) -> None:
    await bot.delete_forum_topic(chat_id=chat_id, message_thread_id=thread_id)
```

- [ ] **Step 4: Create `libs/telegram/protocols.py` — ISP-segregated Protocols (one per use-case, no LSP traps)**

```python
"""Protocols for domain-agnostic Telegram topic management.

Split by use-case (ISP) so implementations don't have to raise NotImplementedError
for methods they don't own. Each consumer depends only on the slice it needs:
- call_bot disposition service needs PotentialTopicEnsurer.
- webapp contact endpoint needs PotentialTopicEnsurer.
- call_bot trainee /start needs CallTopicEnsurer + PotentialTopicEnsurer + ContactSelectionReader.
- selection /start needs PotentialTopicRefresher (+ PotentialTopicHider when S6 wires final flows).

Also exports `TopicApi` — a Protocol over the four Bot API wrapper coroutines in
`libs.telegram.topics`. Services depend on the Protocol (not the module) so tests can
swap in `AsyncMock()` adhering to the same contract; tight type, no `Any`.
"""

from typing import Protocol, runtime_checkable

from aiogram import Bot


@runtime_checkable
class CallTopicEnsurer(Protocol):
    async def ensure_call_topic(self, telegram_id: int) -> int: ...


@runtime_checkable
class PotentialTopicEnsurer(Protocol):
    async def ensure_potential_topic(self, telegram_id: int) -> int: ...


@runtime_checkable
class PotentialTopicHider(Protocol):
    async def hide_potential_if_empty(self, telegram_id: int) -> None: ...


@runtime_checkable
class PotentialTopicRefresher(Protocol):
    async def refresh_potential_work_message(self, telegram_id: int) -> None: ...


@runtime_checkable
class TopicApi(Protocol):
    """Interface for `libs.telegram.topics` — lets services accept any implementation."""
    async def create_topic(
        self, bot: Bot, *, chat_id: int, name: str, icon_color: int = ...,
    ) -> int: ...
    async def hide_topic(self, bot: Bot, *, chat_id: int, thread_id: int) -> None: ...
    async def unhide_topic(self, bot: Bot, *, chat_id: int, thread_id: int) -> None: ...
    async def delete_topic(self, bot: Bot, *, chat_id: int, thread_id: int) -> None: ...
```

- [ ] **Step 5: Write failing test for `TopicFilter`**

```python
from unittest.mock import AsyncMock

import pytest
from aiogram.types import CallbackQuery, Message, User

from libs.telegram.filters import TopicFilter


def _message(thread_id: int | None, user_id: int = 42):
    return Message.model_construct(
        message_id=1, date=0, chat=None,  # type: ignore[arg-type]
        from_user=User(id=user_id, is_bot=False, first_name="x"),
        message_thread_id=thread_id,
    )


async def test_passes_when_thread_id_matches():
    f = TopicFilter(reader=AsyncMock(return_value=7))
    assert await f(_message(thread_id=7)) is True


async def test_rejects_when_thread_id_differs():
    f = TopicFilter(reader=AsyncMock(return_value=7))
    assert await f(_message(thread_id=99)) is False


async def test_rejects_when_no_thread_id_but_expected():
    f = TopicFilter(reader=AsyncMock(return_value=7))
    assert await f(_message(thread_id=None)) is False


async def test_allows_pre_migration_when_reader_returns_none():
    f = TopicFilter(reader=AsyncMock(return_value=None))
    assert await f(_message(thread_id=None)) is True
```

- [ ] **Step 6: Run test — expect FAIL**

```bash
pytest tests/libs/telegram/test_filters.py -v
```

- [ ] **Step 7: Create `libs/telegram/filters.py`**

```python
"""Generic thread-id filter — one router per topic."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

type ThreadIdReader = Callable[[int], Awaitable[int | None]]


class TopicFilter(BaseFilter):
    """Pass events only when `message_thread_id == await reader(user_id)`.

    When the reader yields `None` (trainee hasn't created a topic yet) the filter
    passes everything — `/start` must still reach the handler to bootstrap the topic.
    """
    __slots__ = ("_reader",)

    def __init__(self, reader: ThreadIdReader) -> None:
        self._reader = reader

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = event.from_user
        if user is None:
            return False
        expected = await self._reader(user.id)
        if expected is None:
            return True  # pre-migration compatibility
        actual = _extract_thread_id(event)
        return actual == expected


def _extract_thread_id(event: Message | CallbackQuery) -> int | None:
    if isinstance(event, CallbackQuery):
        if event.message is None:
            return None
        return event.message.message_thread_id
    return event.message_thread_id
```

- [ ] **Step 8: Extract `_edit_message` into `libs/telegram/edit_message.py` (move + tests)**

- Copy current `call_bot/features/trainee/render_card.py::_edit_message` body into `libs/telegram/edit_message.py` as public `edit_message(bot, *, chat_id, message_id, text, reply_markup)`, preserving behaviour (Phase 86 edit-only semantics).
- In `call_bot/features/trainee/render_card.py` and `render_batch.py`, replace local `_edit_message` with `from libs.telegram.edit_message import edit_message` and adapt call sites.
- Move tests from `tests/call_bot/features/trainee/test_render.py::test_edit_*` → `tests/libs/telegram/test_edit_message.py`. Keep existing assertions.
- Add one new test: `test_topic_dead_error_clears_thread_id` — asserts that when `bot.edit_message_text` raises `TelegramBadRequest("TOPIC_DELETED")`, the optional `session` kwarg's `clear_thread_id` is awaited.

Implementation sketch:

```python
"""Edit-only message update with topic-dead recovery.

When Telegram returns TOPIC_CLOSED / TOPIC_DELETED / MESSAGE_THREAD_INVALID /
THREAD_NOT_FOUND we call `session.clear_thread_id(tid)` if a session was passed,
so the next trainee action recreates the topic.
"""

from __future__ import annotations

from typing import Protocol

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNotFound
from aiogram.types import InlineKeyboardMarkup

logger = structlog.get_logger(__name__)


class ThreadCleaner(Protocol):
    async def clear_thread_id(self, tid: int) -> None: ...


_TOPIC_DEAD_MARKERS = ("TOPIC_CLOSED", "TOPIC_DELETED", "MESSAGE_THREAD_INVALID", "THREAD_NOT_FOUND")


async def edit_message(
    bot: Bot, *,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None,
    session: ThreadCleaner | None = None,
) -> None:
    try:
        await bot.edit_message_text(
            text=text, chat_id=chat_id, message_id=message_id, reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        msg = str(e)
        if "message is not modified" in msg:
            logger.debug("edit_message_not_modified", chat_id=chat_id, message_id=message_id)
            return
        if session is not None and any(marker in msg for marker in _TOPIC_DEAD_MARKERS):
            logger.warning(
                "topic_dead", chat_id=chat_id, message_id=message_id, error=msg,
            )
            await session.clear_thread_id(chat_id)
            return
        logger.warning("edit_message_bad_request", chat_id=chat_id, message_id=message_id, error=msg)
    except TelegramNotFound as e:
        logger.warning("edit_message_not_found", chat_id=chat_id, message_id=message_id, error=str(e))
    except TelegramForbiddenError as e:
        logger.warning("edit_message_forbidden", chat_id=chat_id, message_id=message_id, error=str(e))
```

- [ ] **Step 9: Run all libs/telegram tests — expect PASS**

```bash
pytest tests/libs/telegram/ tests/call_bot/features/trainee/test_render.py -v
```

- [ ] **Step 10: Commit**

```bash
git add libs/telegram/ tests/libs/telegram/ call_bot/features/trainee/render_card.py call_bot/features/trainee/render_batch.py
git commit -m "feat(s1b): libs/telegram generics (topics, protocols, TopicFilter, edit_message)"
```

---

### Task 9: `libs/common/time.py` — `BUSINESS_TZ` + `business_today()`

**Files:**
- Create: `libs/common/time.py`
- Create: `tests/libs/common/test_time.py`

- [ ] **Step 1: Write failing test**

```python
from datetime import UTC, date, datetime
from unittest.mock import patch

from libs.common.time import BUSINESS_TZ, business_today


def test_constant_is_tashkent():
    assert BUSINESS_TZ.key == "Asia/Tashkent"


def test_business_today_around_utc_midnight():
    # 2026-04-21 23:30 UTC → 2026-04-22 04:30 Tashkent
    fake = datetime(2026, 4, 21, 23, 30, tzinfo=UTC)
    with patch("libs.common.time.datetime") as dt:
        dt.now.return_value = fake
        assert business_today() == date(2026, 4, 22)
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Implement `libs/common/time.py`**

```python
"""Business-time helper — Asia/Tashkent is the operator timezone (UTC+5, no DST)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Asia/Tashkent")


def business_today() -> date:
    """Today in BUSINESS_TZ. Use this instead of `date.today()` in selection code."""
    return datetime.now(BUSINESS_TZ).date()
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add libs/common/time.py tests/libs/common/test_time.py
git commit -m "feat(s1b): libs/common/time.py (BUSINESS_TZ + business_today)"
```

---

### Task 10: `PotentialTopicService` — ensure_topic (stamina retry), hide_if_empty, refresh_work_message

**Files:**
- Create: `selection/services/topic_service.py`
- Create: `tests/selection/services/test_topic_service.py`

- [ ] **Step 1: Write failing test (mock Bot + fakeredis session)**

```python
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNotFound

from selection.errors import TopicCreationError
from selection.repositories.redis_potential_session import RedisPotentialSession
from selection.services.topic_service import PotentialTopicService


@pytest.fixture
def session():
    # Use fakeredis-backed session per Task 7 test fixture.
    ...


@pytest.fixture
def topics():
    m = AsyncMock()
    m.create_topic.return_value = 1001
    return m


@pytest.fixture
def bot():
    return AsyncMock()


async def test_ensure_topic_creates_when_redis_empty(bot, session, topics):
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    thread_id = await svc.ensure_potential_topic(42)
    assert thread_id == 1001
    topics.create_topic.assert_awaited_once_with(bot, chat_id=42, name="⭐ Потенциальные")
    assert await session.get_thread_id(42) == 1001


async def test_ensure_topic_reuses_cached_thread_id(bot, session, topics):
    await session.save_thread_id(42, 2222)
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    thread_id = await svc.ensure_potential_topic(42)
    assert thread_id == 2222
    topics.create_topic.assert_not_called()


async def test_ensure_topic_raises_topic_creation_error_after_retries(bot, session, topics):
    topics.create_topic.side_effect = TelegramBadRequest(method=None, message="quota")
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    with pytest.raises(TopicCreationError):
        await svc.ensure_potential_topic(42)
    assert topics.create_topic.await_count == 3  # stamina default attempts


async def test_ensure_topic_retries_on_flood(bot, session, topics):
    from aiogram.exceptions import TelegramRetryAfter
    topics.create_topic.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),
        1001,  # 2nd attempt succeeds
    ]
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    assert await svc.ensure_potential_topic(42) == 1001
    assert topics.create_topic.await_count == 2


async def test_hide_if_empty_calls_bot(bot, session, topics):
    await session.save_thread_id(42, 777)
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    await svc.hide_potential_if_empty(42)
    topics.hide_topic.assert_awaited_once_with(bot, chat_id=42, thread_id=777)
    # msg_id cleared but thread_id stays.
    assert await session.get_thread_id(42) == 777
    assert await session.get_msg_id(42) is None


async def test_refresh_work_message_deletes_old(bot, session, topics):
    await session.save_msg_id(42, 555)
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    await svc.refresh_potential_work_message(42)
    bot.delete_message.assert_awaited_once_with(chat_id=42, message_id=555)
    assert await session.get_msg_id(42) is None


async def test_refresh_work_message_swallows_expected_errors(bot, session, topics):
    await session.save_msg_id(42, 555)
    bot.delete_message.side_effect = TelegramNotFound(method=None, message="gone")
    svc = PotentialTopicService(bot=bot, session=session, topics=topics)
    await svc.refresh_potential_work_message(42)  # does not raise
    assert await session.get_msg_id(42) is None
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Implement `selection/services/topic_service.py`**

```python
"""Domain orchestration over libs/telegram/topics.py + RedisPotentialSession."""

from __future__ import annotations

from contextlib import suppress

import stamina
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError,
    TelegramNotFound, TelegramRetryAfter, TelegramServerError,
)

from libs.telegram import topics as topic_api
from libs.telegram.protocols import TopicApi
from selection.common.constants import TOPIC_TITLE_RU
from selection.errors import TopicCreationError
from selection.repositories.redis_potential_session import RedisPotentialSession

logger = structlog.get_logger(__name__)

# Retryable errors for createForumTopic — per telegram-features error matrix:
#   TelegramRetryAfter  → 429 flood, wait retry_after, retry
#   TelegramServerError → 5xx, exponential backoff, retry
#   TelegramNetworkError → transient timeout / SSL, retry
#   TelegramBadRequest  → some 400s are transient (rare) — retry then give up
# NOT retryable: TelegramForbiddenError (bot blocked), TelegramUnauthorizedError (token revoked).
_RETRYABLE_CREATE_ERRORS = (
    TelegramRetryAfter, TelegramServerError, TelegramNetworkError, TelegramBadRequest,
)


class PotentialTopicService:
    _bot: Bot
    _session: RedisPotentialSession
    _topics: TopicApi
    __slots__ = ("_bot", "_session", "_topics")

    def __init__(
        self, *, bot: Bot, session: RedisPotentialSession, topics: TopicApi = topic_api,
    ) -> None:
        self._bot = bot
        self._session = session
        self._topics = topics

    async def ensure_potential_topic(self, telegram_id: int) -> int:
        existing = await self._session.get_thread_id(telegram_id)
        if existing is not None:
            return existing
        # "Log OR raise, not both" (error-handling §3) — raise with `from e`, caller logs once.
        try:
            async for attempt in stamina.retry_context(
                on=_RETRYABLE_CREATE_ERRORS, attempts=3, timeout=10, wait_initial=0.5, wait_max=4.0,
            ):
                with attempt:
                    thread_id = await self._topics.create_topic(
                        self._bot, chat_id=telegram_id, name=TOPIC_TITLE_RU,
                    )
        except _RETRYABLE_CREATE_ERRORS as e:
            raise TopicCreationError(
                "createForumTopic exhausted retries for ⭐ Потенциальные",
                details={"telegram_id": telegram_id},
            ) from e
        await self._session.save_thread_id(telegram_id, thread_id)
        logger.info("topic_created", telegram_id=telegram_id, thread_id=thread_id)
        return thread_id

    async def hide_potential_if_empty(self, telegram_id: int) -> None:
        thread_id = await self._session.get_thread_id(telegram_id)
        if thread_id is None:
            return
        with suppress(TelegramBadRequest, TelegramNotFound, TelegramForbiddenError):
            await self._topics.hide_topic(self._bot, chat_id=telegram_id, thread_id=thread_id)
        await self._session.clear_msg_id(telegram_id)
        logger.info("topic_hidden", telegram_id=telegram_id, thread_id=thread_id)

    async def refresh_potential_work_message(self, telegram_id: int) -> None:
        msg_id = await self._session.get_msg_id(telegram_id)
        if msg_id is None:
            return
        with suppress(TelegramBadRequest, TelegramNotFound, TelegramForbiddenError):
            await self._bot.delete_message(chat_id=telegram_id, message_id=msg_id)
        await self._session.clear_msg_id(telegram_id)
        logger.info("potential_work_message_refreshed", telegram_id=telegram_id, old_msg_id=msg_id)
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add selection/services/topic_service.py tests/selection/services/test_topic_service.py
git commit -m "feat(s1b): PotentialTopicService (ensure + hide + refresh)"
```

---

### Task 11: Dishka providers — PotentialSessionProvider, CandidateEventsProvider, ContactSelectionProvider, TopicServiceProvider

**Files:**
- Create: `selection/providers/potential_session.py`
- Create: `selection/providers/candidate_events.py`
- Create: `selection/providers/contact_selection.py`
- Create: `selection/providers/topic_service.py`
- Modify: `selection/providers/__init__.py`
- Create: `tests/selection/providers/__init__.py`
- Create: `tests/selection/providers/test_providers.py`

- [ ] **Step 1: Write failing test — container resolves each protocol**

```python
from dishka import make_async_container

from libs.providers import InfraProvider
from selection.providers import get_all_providers
from selection.repositories.protocols import (
    ContactSelectionReader, EventBulkReader, EventBulkWriter, EventReader, EventWriter,
)
from selection.repositories.redis_potential_session import RedisPotentialSession
from libs.telegram.protocols import (
    PotentialTopicEnsurer, PotentialTopicHider, PotentialTopicRefresher,
)


async def test_all_providers_resolve(settings):
    container = make_async_container(InfraProvider(), *get_all_providers())
    try:
        async with container(scope="REQUEST") as scope:
            assert isinstance(await scope.get(RedisPotentialSession), RedisPotentialSession)
            assert isinstance(await scope.get(EventReader), EventReader)
            assert isinstance(await scope.get(EventWriter), EventWriter)
            assert isinstance(await scope.get(EventBulkReader), EventBulkReader)
            assert isinstance(await scope.get(EventBulkWriter), EventBulkWriter)
            assert isinstance(await scope.get(ContactSelectionReader), ContactSelectionReader)
            assert isinstance(await scope.get(PotentialTopicEnsurer), PotentialTopicEnsurer)
            assert isinstance(await scope.get(PotentialTopicHider), PotentialTopicHider)
            assert isinstance(await scope.get(PotentialTopicRefresher), PotentialTopicRefresher)
    finally:
        await container.close()
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Implement providers**

```python
# selection/providers/potential_session.py
from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from selection.repositories.redis_potential_session import RedisPotentialSession


class PotentialSessionProvider(Provider):
    @provide(scope=Scope.APP)
    def session(self, redis: Redis) -> RedisPotentialSession:
        return RedisPotentialSession(redis)
```

```python
# selection/providers/candidate_events.py
import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from selection.repositories.candidate_events_repo import CandidateEventsRepository
from selection.repositories.protocols import (
    EventBulkReader, EventBulkWriter, EventReader, EventWriter,
)


class CandidateEventsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, pool: asyncpg.Pool) -> AnyOf[
        CandidateEventsRepository, EventReader, EventWriter, EventBulkReader, EventBulkWriter,
    ]:
        return CandidateEventsRepository(pool)
```

```python
# selection/providers/contact_selection.py
import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from selection.repositories.contact_selection_repo import ContactSelectionRepository
from selection.repositories.protocols import ContactSelectionReader


class ContactSelectionProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, pool: asyncpg.Pool) -> AnyOf[ContactSelectionRepository, ContactSelectionReader]:
        return ContactSelectionRepository(pool)
```

```python
# selection/providers/topic_service.py
from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from libs.telegram.protocols import (
    PotentialTopicEnsurer, PotentialTopicHider, PotentialTopicRefresher,
)
from selection.repositories.redis_potential_session import RedisPotentialSession
from selection.services.topic_service import PotentialTopicService


class TopicServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self, bot: Bot, session: RedisPotentialSession,
    ) -> AnyOf[
        PotentialTopicService,
        PotentialTopicEnsurer, PotentialTopicHider, PotentialTopicRefresher,
    ]:
        return PotentialTopicService(bot=bot, session=session)
```

```python
# selection/providers/__init__.py
from dishka import Provider

from selection.providers.candidate_events import CandidateEventsProvider
from selection.providers.contact_selection import ContactSelectionProvider
from selection.providers.potential_session import PotentialSessionProvider
from selection.providers.topic_service import TopicServiceProvider


def get_all_providers() -> tuple[Provider, ...]:
    return (
        PotentialSessionProvider(),
        CandidateEventsProvider(),
        ContactSelectionProvider(),
        TopicServiceProvider(),
    )
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add selection/providers/ tests/selection/providers/
git commit -m "feat(s1b): selection Dishka providers (session, events, contact, topic)"
```

---

### Task 12: `main.py` — event_isolation + RedisStorage TTL + selection providers + selection auto_discover

**Files:**
- Modify: `main.py`
- Create: `tests/call_bot/features/trainee/test_dispatcher_isolation.py`

- [ ] **Step 1: Write failing test — event_isolation + state_ttl configured**

```python
from datetime import timedelta

from main import create_dp


def test_dp_has_event_isolation_and_state_ttl(storage_factory):
    storage = storage_factory()
    dp = create_dp(storage)
    assert dp.fsm.events_isolation is not None, "FSM event isolation missing"
    # RedisStorage stores state_ttl as timedelta.
    assert storage.state_ttl == timedelta(days=7)
    assert storage.data_ttl == timedelta(days=7)
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Modify `main.py`**

- Update `RedisStorage.from_url(...)` call to include `state_ttl=timedelta(days=7)`, `data_ttl=timedelta(days=7)`.
- Add `events_isolation=storage.create_isolation()` to `Dispatcher(...)`.
- Add import: `from selection.providers import get_all_providers as get_selection_providers`.
- Add import: `from selection.features import auto_discover as discover_selection`.
- In `make_async_container(...)` current splat is `*get_libs_providers(), *get_call_providers(), *get_visa_providers(), FastapiProvider()`. Extend to:
  ```python
  container = make_async_container(
      *get_libs_providers(),
      *get_call_providers(),
      *get_visa_providers(),
      *get_selection_providers(),
      FastapiProvider(),
  )
  ```
- Register selection routers into the Dispatcher AFTER call_bot/visa_bot routers so `TopicFilter` gives priority to domain-specific filters (selection router only catches events in its own thread). `auto_discover()` is async — resolve via the already-created container:

  ```python
  selection_routers = await discover_selection(container)
  for r in selection_routers:
      dp.include_router(r)
  ```

  Fit into the existing `create_dp(storage)` or the startup hook that includes other domain routers — mirror the call_bot pattern.

- [ ] **Step 4: Run test + full call_bot suite**

```bash
pytest tests/call_bot/features/trainee/test_dispatcher_isolation.py -v
pytest tests/call_bot/ tests/libs/ -x
```

- [ ] **Step 5: Commit**

```bash
git add main.py tests/call_bot/features/trainee/test_dispatcher_isolation.py
git commit -m "feat(s1b): event_isolation + 7d FSM TTL + selection wiring in main.py"
```

---

### Task 13: Extend `RedisTraineeSession` with `save_call_topic_thread_id` / `get_call_topic_thread_id`

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Modify: `tests/call_bot/repositories/test_redis_session.py`

- [ ] **Step 1: Write failing test**

```python
async def test_call_topic_thread_id_round_trip(session):
    await session.save_call_topic_thread_id(42, 999)
    assert await session.get_call_topic_thread_id(42) == 999


async def test_call_topic_thread_id_missing_returns_none(session):
    assert await session.get_call_topic_thread_id(42) is None
```

- [ ] **Step 2: Add methods to `RedisTraineeSession`** (field `call_topic_thread_id` inside the existing `trainee:session:{tid}` hash).

- [ ] **Step 3: Run test — expect PASS.**

- [ ] **Step 4: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/call_bot/repositories/test_redis_session.py
git commit -m "feat(s1b): RedisTraineeSession tracks call_topic_thread_id"
```

---

### Task 14: `CallTopicService` in call_bot (implements `CallTopicEnsurer` only)

> Rationale: each topic lives in its own state store — the potential topic in `RedisPotentialSession` (selection), the call topic in `RedisTraineeSession` (call_bot). Per ISP (python-design-patterns §9 Adapter + `SOLID#ISP`) we create **two independent services** rather than one fat adapter with `NotImplementedError` branches. Consumers inject only the Protocol they need.

**Files:**
- Create: `call_bot/services/call_topic_service.py`
- Create: `call_bot/providers/call_topic_service.py`
- Modify: `call_bot/providers/__init__.py` — register new provider
- Create: `tests/call_bot/services/test_call_topic_service.py`

- [ ] **Step 1: Write failing test — service handles cached + creation paths**

```python
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest

from call_bot.services.call_topic_service import CallTopicService
from selection.errors import TopicCreationError


async def test_ensure_call_topic_reuses_cached():
    session = AsyncMock()
    session.get_call_topic_thread_id.return_value = 42
    topics = AsyncMock()
    svc = CallTopicService(bot=AsyncMock(), trainee_session=session, topics=topics)
    assert await svc.ensure_call_topic(123) == 42
    topics.create_topic.assert_not_called()


async def test_ensure_call_topic_creates_and_saves():
    session = AsyncMock()
    session.get_call_topic_thread_id.return_value = None
    topics = AsyncMock()
    topics.create_topic.return_value = 555
    svc = CallTopicService(bot=AsyncMock(), trainee_session=session, topics=topics)
    assert await svc.ensure_call_topic(123) == 555
    session.save_call_topic_thread_id.assert_awaited_once_with(123, 555)


async def test_ensure_call_topic_retries_then_raises():
    session = AsyncMock(); session.get_call_topic_thread_id.return_value = None
    topics = AsyncMock()
    topics.create_topic.side_effect = TelegramBadRequest(method=None, message="quota")
    svc = CallTopicService(bot=AsyncMock(), trainee_session=session, topics=topics)
    with pytest.raises(TopicCreationError):
        await svc.ensure_call_topic(123)
    assert topics.create_topic.await_count == 3
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Implement service + provider**

```python
# call_bot/services/call_topic_service.py
from __future__ import annotations

import stamina
import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter, TelegramServerError,
)

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.telegram import topics as topic_api
from libs.telegram.protocols import TopicApi
from selection.errors import TopicCreationError

logger = structlog.get_logger(__name__)

CALL_TOPIC_TITLE = "📞 Обзвон"

_RETRYABLE_CREATE_ERRORS = (
    TelegramRetryAfter, TelegramServerError, TelegramNetworkError, TelegramBadRequest,
)


class CallTopicService:
    """Implements CallTopicEnsurer Protocol (libs/telegram/protocols.py)."""

    _bot: Bot
    _session: RedisTraineeSession
    _topics: TopicApi
    __slots__ = ("_bot", "_session", "_topics")

    def __init__(
        self, *, bot: Bot, trainee_session: RedisTraineeSession, topics: TopicApi = topic_api,
    ) -> None:
        self._bot = bot
        self._session = trainee_session
        self._topics = topics

    async def ensure_call_topic(self, telegram_id: int) -> int:
        existing = await self._session.get_call_topic_thread_id(telegram_id)
        if existing is not None:
            return existing
        # "Log OR raise, not both" (error-handling §3) — raise with `from e`, caller logs once.
        try:
            async for attempt in stamina.retry_context(
                on=_RETRYABLE_CREATE_ERRORS, attempts=3, timeout=10, wait_initial=0.5, wait_max=4.0,
            ):
                with attempt:
                    thread_id = await self._topics.create_topic(
                        self._bot, chat_id=telegram_id, name=CALL_TOPIC_TITLE,
                    )
        except _RETRYABLE_CREATE_ERRORS as e:
            raise TopicCreationError(
                "createForumTopic exhausted retries for 📞 Обзвон",
                details={"telegram_id": telegram_id},
            ) from e
        await self._session.save_call_topic_thread_id(telegram_id, thread_id)
        logger.info("call_topic_created", telegram_id=telegram_id, thread_id=thread_id)
        return thread_id
```

```python
# call_bot/providers/call_topic_service.py
from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_topic_service import CallTopicService
from libs.telegram.protocols import CallTopicEnsurer


class CallTopicServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self, bot: Bot, trainee_session: RedisTraineeSession,
    ) -> AnyOf[CallTopicService, CallTopicEnsurer]:
        return CallTopicService(bot=bot, trainee_session=trainee_session)
```

- [ ] **Step 4: Register `CallTopicServiceProvider()` in `call_bot/providers/__init__.py::get_all_providers`.**

- [ ] **Step 5: Run tests — expect PASS.**

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/call_topic_service.py call_bot/providers/call_topic_service.py call_bot/providers/__init__.py tests/call_bot/services/test_call_topic_service.py
git commit -m "feat(s1b): CallTopicService (implements CallTopicEnsurer)"
```

---

### Task 15: Call_bot `/start` trainee handler — ensure call topic + send onboarding with `message_thread_id` + recover potential topic

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/__init__.py` — add `TopicFilter`
- Modify: `tests/call_bot/features/trainee/test_start.py`

- [ ] **Step 1: Add failing assertions in `test_start.py`**

```python
async def test_start_creates_call_topic_and_sends_onboarding_into_it(...):
    tid = 42
    topic_mgr = AsyncMock()
    topic_mgr.ensure_call_topic.return_value = 77
    topic_mgr.ensure_potential_topic.return_value = 99
    contact_reader = AsyncMock()
    contact_reader.has_candidates_in_pipeline.return_value = True

    await on_start(message=..., topic_manager=topic_mgr, contact_reader=contact_reader, ...)

    topic_mgr.ensure_call_topic.assert_awaited_once_with(tid)
    assert any(
        call.kwargs.get("message_thread_id") == 77
        for call in bot.send_message.call_args_list
    )
    topic_mgr.ensure_potential_topic.assert_awaited_once_with(tid)


async def test_start_skips_potential_if_no_candidates(...):
    contact_reader.has_candidates_in_pipeline.return_value = False
    await on_start(...)
    topic_mgr.ensure_potential_topic.assert_not_called()
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Modify `start.py`**

- Inject `call_topic: FromDishka[CallTopicEnsurer]`, `potential_topic: FromDishka[PotentialTopicEnsurer]`, `contact_reader: FromDishka[ContactSelectionReader]`.
  - Final DI dep count: 5 (`trainee_session`, `batch_service`, `call_topic`, `potential_topic`, `contact_reader`) — **exactly at** the `handlers.md §2` cap. Any further additions in later phases **must** trigger extraction of a `TraineeStartOrchestrator` service (layered-architecture.md "Extract service when handler orchestrates 5+ steps"). Do not bypass the cap.
- Call `thread_id = await call_topic.ensure_call_topic(telegram_id)` right after reconcile.
- Pass `message_thread_id=thread_id` to every `bot.send_message(...)` that delivers onboarding.
- After onboarding: `if await contact_reader.has_candidates_in_pipeline(telegram_id): await potential_topic.ensure_potential_topic(telegram_id)` wrapped in `try/except TopicCreationError → logger.warning("topic_create_deferred", telegram_id=telegram_id, error=str(exc))`.

- [ ] **Step 4: Add `TopicFilter` to `call_bot/features/trainee/__init__.py`**

```python
from libs.telegram.filters import TopicFilter

def setup() -> Router:
    ...
    router.message.filter(TopicFilter(reader=trainee_session.get_call_topic_thread_id))
    router.callback_query.filter(TopicFilter(reader=trainee_session.get_call_topic_thread_id))
    ...
```

Note: reader is a bound method on the APP-scoped `RedisTraineeSession`. Resolve in `setup()` via dishka container snapshot or pass as factory. Verify with `tests/call_bot/features/trainee/test_setup.py`.

- [ ] **Step 5: Run trainee suite**

```bash
pytest tests/call_bot/features/trainee/ -v
```

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/ tests/call_bot/features/trainee/
git commit -m "feat(s1b): /start creates call topic, onboarding in topic, recovers potential topic"
```

---

### Task 16: Call_bot disposition service — ensure_potential_topic after wants_program / thinking / manually_added

**Files:**
- Modify: `call_bot/services/disposition_service.py`
- Modify: `tests/call_bot/services/test_disposition_service.py`

- [ ] **Step 1: Add failing test**

```python
async def test_wants_program_triggers_ensure_potential_topic(...):
    topic_mgr = AsyncMock()
    svc = DispositionService(..., topic_manager=topic_mgr)
    await svc.apply_disposition(contact_id=1, telegram_id=42, value="wants_program")
    topic_mgr.ensure_potential_topic.assert_awaited_once_with(42)


async def test_no_disposition_topic_creation_failure_does_not_rollback(...):
    topic_mgr = AsyncMock()
    topic_mgr.ensure_potential_topic.side_effect = TopicCreationError("...")
    svc = DispositionService(..., topic_manager=topic_mgr)
    # Must not raise
    await svc.apply_disposition(contact_id=1, telegram_id=42, value="wants_program")
```

- [ ] **Step 2: Run — expect FAIL**

- [ ] **Step 3: Modify `disposition_service.py`**

- Add `potential_topic: PotentialTopicEnsurer` to `__init__` and `__slots__`.
- Declare a module-level frozenset (not a literal inside the hot path — perf skill §7) keyed by the existing disposition enum so renames break the enum, not this code:

```python
from call_bot.models.enums import Disposition

_PIPELINE_DISPOSITIONS: frozenset[str] = frozenset({
    Disposition.WANTS_PROGRAM.value,
    Disposition.THINKING.value,
    Disposition.MANUALLY_ADDED.value,
})
```

- After DB disposition apply:

```python
if value in _PIPELINE_DISPOSITIONS:
    try:
        await self._potential_topic.ensure_potential_topic(telegram_id)
    except TopicCreationError as exc:
        logger.warning("topic_create_deferred", telegram_id=telegram_id, error=str(exc))
```

- Update `DispositionServiceProvider` to resolve `PotentialTopicEnsurer` from container.

- [ ] **Step 4: Run — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/disposition_service.py call_bot/providers/disposition.py tests/call_bot/services/test_disposition_service.py
git commit -m "feat(s1b): disposition service triggers ensure_potential_topic for pipeline dispositions"
```

---

### Task 17: Webapp `contact` endpoint — ensure_potential_topic after insert

**Files:**
- Modify: `call_bot/api/routes/webapp/contact.py`
- Modify: `tests/call_bot/api/webapp/test_contact.py`

- [ ] **Step 1: Add failing test — background task calls ensure_potential_topic**

```python
async def test_contact_create_ensures_potential_topic(mock_holder, client):
    resp = await client.post("/api/webapp/contact", json={...})
    assert resp.status_code == 200
    # await background task set
    await drain_pending_reports()
    mock_holder.topic_manager.ensure_potential_topic.assert_awaited_once_with(TELEGRAM_ID)
```

- [ ] **Step 2: Run — expect FAIL**

- [ ] **Step 3: Modify `contact.py` endpoint**

Inject `potential_topic: FromDishka[PotentialTopicEnsurer]`. After successful contact create, schedule background call. Follows async-python-patterns §"No Fire-and-Forget Tasks": strong reference via module-level set, auto-discard in done callback, named task for debuggability.

```python
task = asyncio.create_task(
    potential_topic.ensure_potential_topic(telegram_user.id),
    name=f"ensure-potential-topic-{telegram_user.id}",
)
_pending_topic_tasks.add(task)
task.add_done_callback(_on_topic_task_done)
```

Add a module-level `_pending_topic_tasks: set[asyncio.Task[int]] = set()` (with `add_done_callback(set.discard)` inside `_on_topic_task_done` for GC safety, per async rule #1). The callback:

```python
def _on_topic_task_done(task: asyncio.Task[int]) -> None:
    _pending_topic_tasks.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is None:
        return
    if isinstance(exc, TopicCreationError):
        logger.warning("topic_create_deferred_webapp", error=str(exc))
        return
    logger.error("topic_create_background_error", exc_info=exc)
```

- [ ] **Step 4: Run — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/webapp/contact.py tests/call_bot/api/webapp/test_contact.py
git commit -m "feat(s1b): manually_added contact schedules ensure_potential_topic task"
```

---

### Task 18: Data migration (inside `db/migrations/selection/001_init.sql`)

**Files:**
- Modify: `db/migrations/selection/001_init.sql` (append data section)
- Create: `tests/selection/test_data_migration.py`

- [ ] **Step 1: Write failing test (integration)**

```python
import pytest

pytestmark = pytest.mark.xdist_group("db")


async def test_backfill_creates_added_to_pipeline_for_existing_hot_contacts(
    test_pool, make_contact,
):
    c = await make_contact(
        status="hot",
        disposition="wants_program",
        assigned_to=12345,
        called_at="2026-04-01 10:00:00+00",
    )
    # Ensure no prior event exists.
    await test_pool.execute(
        "DELETE FROM call_bot.candidate_events WHERE contact_id = $1", c.id,
    )
    # Re-run migration SQL (pure SQL, idempotent).
    sql = (Path(__file__).parents[2] / "db" / "migrations" / "selection" / "001_init.sql").read_text()
    await test_pool.execute(sql)

    rows = await test_pool.fetch(
        "SELECT event_type, payload, created_by FROM call_bot.candidate_events WHERE contact_id = $1",
        c.id,
    )
    assert len(rows) == 1
    assert rows[0]["event_type"] == "added_to_pipeline"
    assert rows[0]["payload"]["disposition"] == "wants_program"
    assert rows[0]["created_by"] == 12345

    # pipeline_added_at backfilled
    row = await test_pool.fetchrow(
        "SELECT pipeline_added_at FROM call_bot.contacts WHERE id = $1", c.id,
    )
    assert row["pipeline_added_at"] is not None


async def test_backfill_is_idempotent(test_pool, make_contact):
    c = await make_contact(status="hot", disposition="wants_program", assigned_to=12345)
    sql = (Path(__file__).parents[2] / "db" / "migrations" / "selection" / "001_init.sql").read_text()
    await test_pool.execute(sql)
    await test_pool.execute(sql)  # second run
    count = await test_pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1", c.id,
    )
    assert count == 1


async def test_backfill_skips_archived(test_pool, make_contact):
    c = await make_contact(
        status="hot", disposition="wants_program", assigned_to=1, archived_at="2026-04-01 00:00:00+00",
    )
    sql = (Path(__file__).parents[2] / "db" / "migrations" / "selection" / "001_init.sql").read_text()
    await test_pool.execute(sql)
    count = await test_pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1", c.id,
    )
    assert count == 0
```

- [ ] **Step 2: Run — expect FAIL**

- [ ] **Step 3: Append data-migration section to `db/migrations/selection/001_init.sql`**

```sql
-- 4. Data migration: existing wants_program / thinking / manually_added → added_to_pipeline.
-- Idempotent: re-running the migration file does not duplicate events.
INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_at, created_by)
SELECT
    c.id,
    'added_to_pipeline',
    jsonb_build_object('disposition', c.disposition, 'migrated_from_sheets', true),
    coalesce(c.called_at, now()),
    c.assigned_to
FROM call_bot.contacts c
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.status NOT IN ('archived')
  AND c.archived_at IS NULL
  AND c.in_program_at IS NULL
  AND NOT EXISTS (
      SELECT 1 FROM call_bot.candidate_events e
      WHERE e.contact_id = c.id AND e.event_type = 'added_to_pipeline'
  );

-- 5. Backfill contacts.pipeline_added_at for the same population.
UPDATE call_bot.contacts c
SET pipeline_added_at = coalesce(c.called_at, now())
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.archived_at IS NULL
  AND c.in_program_at IS NULL
  AND c.pipeline_added_at IS NULL;
```

- [ ] **Step 4: Run — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add db/migrations/selection/001_init.sql tests/selection/test_data_migration.py
git commit -m "feat(s1b): data-migration backfill — existing potentials get added_to_pipeline events"
```

---

### Task 19: Selection `/start` handler — refresh_work_message + empty-list render

**Files:**
- Create: `selection/features/potential_pipeline/__init__.py`
- Create: `selection/features/potential_pipeline/filters.py`
- Create: `selection/features/potential_pipeline/templates/__init__.py`
- Create: `selection/features/potential_pipeline/templates/list.py`
- Create: `selection/features/potential_pipeline/render/__init__.py`
- Create: `selection/features/potential_pipeline/render/empty_list.py`
- Create: `selection/features/potential_pipeline/handlers/__init__.py`
- Create: `selection/features/potential_pipeline/handlers/start.py`
- Create: `selection/features/__init__.py`
- Create: `tests/selection/features/potential_pipeline/conftest.py`
- Create: `tests/selection/features/potential_pipeline/test_start.py`

- [ ] **Step 1: Write failing handler test**

```python
from mock_server.client import MockBot

from selection.features.potential_pipeline.templates.list import EmptyListTemplates


async def test_start_in_potential_topic_renders_empty_list(mock_bot: MockBot, fake_redis):
    # Seed session with thread_id=77 (topic exists), no msg_id.
    await seed_potential_session(fake_redis, tid=42, thread_id=77)
    await mock_bot.feed_message(chat_id=42, text="/start", message_thread_id=77)

    # Empty-list placeholder sent into thread 77.
    sent = mock_bot.sent_messages[-1]
    assert sent.message_thread_id == 77
    assert EmptyListTemplates.no_candidates_yet() in sent.text

    # msg_id saved for future edits.
    redis_state = await fake_redis.hgetall("pot:session:42")
    assert "msg_id" in redis_state
```

- [ ] **Step 2: Run — expect FAIL**

- [ ] **Step 3: Implement `filters.py`**

```python
"""Selection topic filter — reads thread_id from RedisPotentialSession."""

from libs.telegram.filters import TopicFilter
from selection.repositories.redis_potential_session import RedisPotentialSession


def build_potential_filter(session: RedisPotentialSession) -> TopicFilter:
    return TopicFilter(reader=session.get_thread_id)
```

- [ ] **Step 4: Implement templates + render**

```python
# selection/features/potential_pipeline/templates/list.py
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EmptyListTemplates:
    @staticmethod
    def no_candidates_yet() -> str:
        return (
            "📋 Потенциальные\n\n"
            "Пока нет кандидаток.\n"
            "Закончи обзвон — они появятся здесь."
        )
```

```python
# selection/features/potential_pipeline/render/empty_list.py
from aiogram import Bot

from selection.features.potential_pipeline.templates.list import EmptyListTemplates
from selection.repositories.redis_potential_session import RedisPotentialSession


async def render_empty_list(
    bot: Bot, *, telegram_id: int, thread_id: int, session: RedisPotentialSession,
) -> None:
    msg = await bot.send_message(
        chat_id=telegram_id,
        message_thread_id=thread_id,
        text=EmptyListTemplates.no_candidates_yet(),
    )
    await session.save_msg_id(telegram_id, msg.message_id)
```

- [ ] **Step 5: Implement handler**

```python
# selection/features/potential_pipeline/handlers/start.py
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from selection.features.potential_pipeline.render.empty_list import render_empty_list
from selection.repositories.redis_potential_session import RedisPotentialSession
from selection.services.topic_service import PotentialTopicService


def create_start_router() -> Router:
    router = Router(name="selection_start")

    @router.message(CommandStart())
    @inject
    async def on_start(
        message: Message,
        refresher: FromDishka[PotentialTopicRefresher],
        session: FromDishka[RedisPotentialSession],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        tid = message.from_user.id
        await refresher.refresh_potential_work_message(tid)
        thread_id = await session.get_thread_id(tid)
        assert thread_id is not None, "TopicFilter guarantees this"
        await render_empty_list(message.bot, telegram_id=tid, thread_id=thread_id, session=session)

    return router
```

- [ ] **Step 6: Implement `setup()`**

```python
# selection/features/potential_pipeline/__init__.py
from aiogram import Router
from dishka import AsyncContainer

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.repositories.protocols import ManagerAuthChecker, ManagerRoleReader
from selection.features.potential_pipeline.filters import build_potential_filter
from selection.features.potential_pipeline.handlers.start import create_start_router
from selection.repositories.redis_potential_session import RedisPotentialSession


async def setup(container: AsyncContainer) -> Router:
    router = Router(name="selection_pipeline")
    session = await container.get(RedisPotentialSession)

    router.message.filter(build_potential_filter(session))
    router.callback_query.filter(build_potential_filter(session))

    # Access gate — reuse libs middleware.
    auth = await container.get(ManagerAuthChecker)
    roles = await container.get(ManagerRoleReader)
    from libs.models.enums import ManagerRole
    from call_bot.features.trainee.templates.access import AccessTemplates
    mw = ManagerAccessMiddleware(
        auth_checker=auth, role_reader=roles,
        no_access_text=AccessTemplates.no_access(),
        deactivated_text=AccessTemplates.deactivated(),
        allowed_roles=frozenset({ManagerRole.TRAINEE}),
        data_key="trainee",
    )
    router.message.outer_middleware(mw)
    router.callback_query.outer_middleware(mw)

    router.include_router(create_start_router())
    return router


# selection/features/__init__.py
from aiogram import Router
from dishka import AsyncContainer

from selection.features.potential_pipeline import setup as potential_setup


async def auto_discover(container: AsyncContainer) -> list[Router]:
    return [await potential_setup(container)]
```

- [ ] **Step 7: Run handler + scenario tests**

```bash
pytest tests/selection/features/ -v
```

- [ ] **Step 8: Commit**

```bash
git add selection/features/ tests/selection/features/
git commit -m "feat(s1b): /start in ⭐ Потенциальные renders empty-list placeholder"
```

---

### Task 20: Scenario test — disposition → topic created → /start → empty list

**Files:**
- Create: `tests/selection/scenarios/__init__.py`
- Create: `tests/selection/scenarios/test_s1b_disposition_creates_topic.py`
- Create: `tests/selection/conftest.py` — `SelectionMockHolder`, `_SelectionTestProvider`, `selection_scenario`

Scenario test follows the project's testing pyramid (python-testing-strategies §"E2E scenarios") — real repos + real services + `MockTelegramBot`. External APIs (Telegram) mocked via the existing `FakeTelegramServer`. Only selection-specific providers are stubbed when we need to pin behaviour (none for S1b — the scenario is end-to-end real).

- [ ] **Step 0: Create `tests/selection/conftest.py` (skeleton for S2+ scenarios)**

```python
"""Shared selection test fixtures — mirrors tests/call_bot/scenarios pattern."""

from dataclasses import dataclass, field
from unittest.mock import AsyncMock

import pytest
from dishka import Provider, Scope, provide

from selection.repositories.protocols import (
    ContactSelectionReader, EventBulkReader, EventBulkWriter, EventReader, EventWriter,
)
from selection.repositories.redis_potential_session import RedisPotentialSession
from libs.telegram.protocols import (
    PotentialTopicEnsurer, PotentialTopicHider, PotentialTopicRefresher,
)


@dataclass(slots=True)
class SelectionMockHolder:
    """Holds every AsyncMock per-protocol — test set return values before act."""
    event_writer: AsyncMock = field(default_factory=AsyncMock)
    event_reader: AsyncMock = field(default_factory=AsyncMock)
    event_bulk_reader: AsyncMock = field(default_factory=AsyncMock)
    event_bulk_writer: AsyncMock = field(default_factory=AsyncMock)
    contact_selection: AsyncMock = field(default_factory=AsyncMock)
    topic_ensurer: AsyncMock = field(default_factory=AsyncMock)
    topic_hider: AsyncMock = field(default_factory=AsyncMock)
    topic_refresher: AsyncMock = field(default_factory=AsyncMock)
    potential_session: AsyncMock = field(default_factory=AsyncMock)


class _SelectionTestProvider(Provider):
    """Dishka provider that vends the mocks held by SelectionMockHolder."""

    scope = Scope.REQUEST

    def __init__(self, holder: SelectionMockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def events_reader(self) -> EventReader: return self._holder.event_reader
    @provide
    def events_writer(self) -> EventWriter: return self._holder.event_writer
    @provide
    def events_bulk_reader(self) -> EventBulkReader: return self._holder.event_bulk_reader
    @provide
    def events_bulk_writer(self) -> EventBulkWriter: return self._holder.event_bulk_writer
    @provide
    def contact_selection(self) -> ContactSelectionReader: return self._holder.contact_selection
    @provide
    def topic_ensurer(self) -> PotentialTopicEnsurer: return self._holder.topic_ensurer
    @provide
    def topic_hider(self) -> PotentialTopicHider: return self._holder.topic_hider
    @provide
    def topic_refresher(self) -> PotentialTopicRefresher: return self._holder.topic_refresher
    @provide(scope=Scope.APP)
    def session(self) -> RedisPotentialSession: return self._holder.potential_session


@pytest.fixture
def selection_mocks() -> SelectionMockHolder:
    return SelectionMockHolder()
```

Tests choose: **mock-driven** (unit) uses `SelectionMockHolder`. **scenario** replaces providers entry-by-entry as needed.

Coverage matrix (assert during Task 21 `/test-quality`):
- Round-trip: save → get for every Redis field (Task 7).
- Retries: 3 attempts for each topic-service creation flow (Task 10, Task 14).
- Edge: `TopicFilter` with None/match/mismatch/pre-migration (Task 8).
- Idempotence: data migration re-run (Task 18).
- Happy + failure: disposition → `TopicCreationError` fallback (Task 16).
- E2E: disposition → topic → /start → empty list (Task 20).

- [ ] **Step 1: Write scenario test**

```python
# tests/selection/scenarios/test_s1b_disposition_creates_topic.py
import pytest

from tests.mock_server.client import MockBot

pytestmark = pytest.mark.xdist_group("db")


async def test_disposition_wants_program_then_start_shows_empty_list(
    mock_bot: MockBot, selection_scenario,  # fixture from tests/selection/conftest.py
):
    """Full flow: real repos, real services, real topic service (mocked Telegram via MockBot)."""
    tid = 42
    contact_id = await selection_scenario.seed_contact(assigned_to=tid, status="hot")

    # 1. Trainee saves wants_program disposition in 📞 Обзвон (real disposition service path).
    await selection_scenario.apply_disposition(
        contact_id=contact_id, telegram_id=tid, value="wants_program",
    )

    # 2. Topic was created and cached in Redis (real PotentialTopicService).
    thread_id = await selection_scenario.get_potential_thread_id(tid)
    assert thread_id is not None

    # 3. /start in ⭐ Потенциальные topic (real selection router).
    await mock_bot.feed_message(chat_id=tid, text="/start", message_thread_id=thread_id)

    # 4. Empty-list placeholder rendered into the right thread.
    sent = mock_bot.sent_messages[-1]
    assert sent.message_thread_id == thread_id
    assert "Пока нет кандидаток" in sent.text
```

The `selection_scenario` fixture is defined in `tests/selection/conftest.py` alongside `SelectionMockHolder`. It exposes three helper methods (`seed_contact`, `apply_disposition`, `get_potential_thread_id`) that internally use the real dishka container + real repos + the MockBot-backed `Bot` instance. No mocks for services/repos — only Telegram HTTP is faked via MockBot. Add the helper class in Task 20's conftest update (extend the Step 0 skeleton from Task 20 with a `SelectionScenario` factory returning real container-resolved operations).

- [ ] **Step 2: Run — expect PASS (all tasks above wired)**

```bash
pytest tests/selection/scenarios/test_s1b_disposition_creates_topic.py -v
```

- [ ] **Step 3: Commit**

```bash
git add tests/selection/scenarios/
git commit -m "test(s1b): scenario — disposition → topic → /start empty list"
```

---

### Task 21: Full suite green + docs/rules sync

**Files:**
- Modify: `docs/selection/architecture.md` — mark S1b DONE in §17
- Modify: `docs/call/trainee/onboarding.md` — mention "📞 Обзвон" topic
- Modify: `docs/selection/potential-pipeline.md` — verify empty-list copy matches `EmptyListTemplates.no_candidates_yet`
- Modify: `.claude/rules/project-structure.md` — add `selection/`, `libs/telegram/`, `libs/common/time.py`
- Modify: `.claude/rules/dependency-injection.md` — add `PotentialSessionProvider`, `CandidateEventsProvider`, `ContactSelectionProvider`, `TopicServiceProvider` (potential-topic), `CallTopicServiceProvider` (call-topic), + 4 ISP Protocols (`CallTopicEnsurer`, `PotentialTopicEnsurer`, `PotentialTopicHider`, `PotentialTopicRefresher`)
- Modify: `.claude/rules/database.md` — document `candidate_events` table, `pipeline_added_at` column, new indexes
- Modify: `.claude/rules/handlers.md` — add §28 "Thread-aware trainee router — Обзвон + Потенциальные" with `TopicFilter` pattern
- Modify: `.claude/rules/middleware.md` — note `events_isolation` requirement and TopicFilter
- Modify: `CLAUDE.md` — add "Selection pipeline package" section referencing `docs/selection/architecture.md`

- [ ] **Step 1: Run full `pytest tests/call_bot/ tests/libs/ tests/selection/`**

```bash
pytest tests/call_bot/ tests/libs/ tests/selection/ -x
```

Expected: all green. Fix any regressions.

- [ ] **Step 2: Update each doc / rules file above. Keep Markdown rules per `CLAUDE.md` (no blank lines between items).**

- [ ] **Step 3: Run `/lint` then `/test-quality` then `/audit` then `/pr-review-toolkit:review-pr` per `development-plan.md` §3.2.**

- [ ] **Step 4: Commit specs + rules updates**

```bash
git add docs/ .claude/rules/ CLAUDE.md
git commit -m "docs(s1b): specs + rules sync — S1b complete, mark architecture §17 done"
```

- [ ] **Step 5: Run `/progress` to append PROGRESS.md.**

---

### Task 22: Local smoke-test checklist (manual, pre-merge)

- [ ] **Step 1:** `ENV=test uvicorn main:create_app --factory --port 8080 --reload` — bot starts, migrations apply, Redis reachable, no Telegram error topic noise.
- [ ] **Step 2:** In the trainee private chat hit `/start`:
  - Bot creates `📞 Обзвон` topic (first time) or reuses cached thread_id.
  - Onboarding 3 messages land inside that thread, not the root DM.
  - Batch list appears in the same thread.
- [ ] **Step 3:** Save `wants_program` disposition for one contact.
  - Card re-renders, disposition persists in `call_bot.contacts`.
  - `⭐ Потенциальные` topic appears in DM within ~1s (`createForumTopic` retry budget).
  - `pot:session:{tid}` Hash in Redis has `thread_id`.
- [ ] **Step 4:** In `⭐ Потенциальные` topic send `/start`:
  - Empty-list placeholder appears: "Пока нет кандидаток. Закончи обзвон — они появятся здесь."
  - `pot:session:{tid}.msg_id` updated.
- [ ] **Step 5:** Restart the bot (`Ctrl-C`, start again). Repeat `/start` in both topics — everything still works, thread_ids preserved from Redis.
- [ ] **Step 6:** `docker compose up -d postgres redis && docker compose logs postgres | grep applied_migrations` on the dev machine confirms the two new migrations (`003_applied_migrations_namespace.sql` + `selection/001_init.sql`) land in the tracking table with the correct namespace. No Dockerfile / compose changes in S1b — healthcheck (`pg_isready`) already gates app startup per `docker-patterns` §3.

End-of-phase gate: **only after Step 6 is manually confirmed green** run `/commit` and the full post-work sequence in §3.2.

---

## Acceptance criteria

1. `pytest tests/call_bot/ tests/libs/ tests/selection/` is green (call_bot suite time ≤ 20 s, selection suite time ≤ 10 s).
2. `pytest tests/` (full, before merge to `main`) is green.
3. Migrations apply cleanly on a blank DB — `bots_dev` created fresh, `run_migrations(pool)` bootstraps both namespaces without errors.
4. `redis-cli KEYS "pot:session:*"` on a freshly-started dev instance shows Hash keys only for trainees who have acted (no eager creation).
5. Docs/rules updated per Task 21. `docs/selection/architecture.md §17` marks S1b DONE.
6. `CLAUDE.md` references the new `selection/` package.
7. Phase ships only to `master`. Deploy to `main` is a separate decision (per selection §4 gate rule).

---

## Pre-mortem considerations (fragility + hardening)

Anticipated future bugs a reasonable edit could introduce. Each task above should land with the hardening listed here so the bug can't silently ship.

### PM-1. Enum value rename breaks Redis / DB data

**Severity:** High · **Type:** Stringly-typed contracts (pre-mortem §3).

`FilterCategory` values (`"waiting_period"`, etc.) are stored in Redis `pot:session:{tid}.filter`. `EventType` values are stored in `candidate_events.event_type`. A future PR that renames a StrEnum member without backfill silently drops trainees back to the "no filter" default, or — worse for `EventType` — makes `compute_track_*` miss past events so the card loses state.

**Hardening (bake into code NOW):**
- Frozen `__test__` asserting the string values of every `EventType` / `FilterCategory` member. The test fails on accidental rename and forces the author to write a data migration.
- Add a comment block on each enum: "Values are persistent — renaming requires a data migration."

### PM-2. Router registration order swap hides selection handlers

**Severity:** Medium · **Type:** Implicit ordering dependencies (pre-mortem §1).

Task 12 registers selection routers AFTER call_bot routers. If a future refactor swaps the order, `TopicFilter(reader=session.get_thread_id)` returning `True` for "pre-migration" (reader → None) means every private-chat message reaches selection FIRST and the call_bot `/start` never fires.

**Hardening:**
- Add an assertion in Task 12's test: the selection router is appended AFTER call_bot trainee router in `dp.sub_routers`.
- Inline comment at the `dp.include_router(selection_router)` call explaining why order matters.

### PM-3. Topic created but Redis save fails → duplicate topics

**Severity:** Medium · **Type:** Non-atomic compound operations (pre-mortem §6).

`CallTopicService.ensure_call_topic` and `PotentialTopicService.ensure_potential_topic` both perform `create_topic` (Bot API) then `save_*_thread_id` (Redis). Redis is locally mounted and rarely fails, but if it does — or if a connection reset interrupts between the two awaits — the topic exists in the trainee's DM while Redis has no cache. The next `/start` recreates it, leaving orphaned topics.

**Hardening:**
- Keep Redis saves as the last step so the error surfaces loudly (current plan already does this).
- Add a `redis_save_failed_after_topic_create` log event with `thread_id` — makes the orphan discoverable in logs for manual cleanup.
- Operations runbook entry: "If trainee reports duplicate ⭐ Потенциальные topics, grep `redis_save_failed_after_topic_create` — recover thread_id manually."

### PM-4. Migration runner ignores a new namespace directory

**Severity:** High · **Type:** Invisible invariants (pre-mortem §7).

`MIGRATION_NAMESPACES` dict in `db/migrate.py` is hand-maintained. A future phase (selection S3+ adding own migrations, or a new bot) may add `db/migrations/visa_bot/` without updating the dict → migrations silently skipped, schema drifts.

**Hardening:**
- Add a startup check: for each subdirectory of `db/migrations/`, require a matching key in `MIGRATION_NAMESPACES` or fail loudly with `NamespaceNotRegisteredError`.
- Unit test `tests/libs/test_migrate.py::test_all_namespace_dirs_are_registered` iterates `db/migrations/*/` and asserts coverage.

### PM-5. `business_today()` diverges from server UTC causes off-by-one hint

**Severity:** Medium (S4+) / Low (S1b) · **Type:** Version/locale coupling (pre-mortem §10).

`BUSINESS_TZ = Asia/Tashkent` is hardcoded. In S1b only two surfaces call it (nothing in the empty-list path does — it's a foundation helper). But the `date.today()` vs `business_today()` split WILL be violated by S4+ flows unless guarded. A future PR that calls plain `date.today()` in a track-state function produces off-by-one overdue hints during the 19:00–24:00 UTC window.

**Hardening (S4 responsibility — flagged here to not forget):**
- Add a lint / ruff-plugin rule in `selection/` disallowing `date.today()` and `datetime.now()` without `tz=` kwarg; allowed only when importing `business_today()` from `libs.common.time`.
- Or: pytest import guard — a conftest-level fixture that patches `date.today` to raise in selection tests.

### PM-6. `PotentialUIState` TypedDict drift vs Redis field names

**Severity:** Low · **Type:** Invisible invariants (pre-mortem §7).

`RedisPotentialSession.save_ui_state` writes `page`, `filter`, `opened_contact_id` string values; `get_ui_state` reads them back into `PotentialUIState` TypedDict. A future refactor that adds `sort_order` to one side and forgets the other keeps tests green (TypedDict is structural) but drops data on every round-trip.

**Hardening:**
- Single source of truth: declare field names as `Final[tuple[str, ...]]` module-level constant, used by both setters and getters.
- Property-based hypothesis test round-tripping `PotentialUIState` through save → get.

---

## Rollback

If S1b introduces a regression after deploy:

1. `git revert <merge-range>` on `master`, push.
2. `pipeline_added_at` column and `candidate_events` table can stay — harmless when unused.
3. FSM TTL bump is additive — no data loss on rollback.
4. Redis state `pot:session:*` decays via TTL 30 days.
