# Migration Ordering Fix — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Run in the project's normal venv; tests need a local Postgres reachable via `DATABASE_TEST_URL` (`.env.test` → `postgresql:///bots_test`).

**Goal:** Make `run_migrations` succeed on a brand-new empty database (today it crashes with `UndefinedTableError` on `call_bot/005` because `candidate_events` is created later by `potential/001`).

**Architecture:** Option A from the design — break the implicit cross-folder coupling without touching the runner. (1) Guard the two `candidate_events`-touching blocks in `call_bot/005` with `to_regclass(...) IS NOT NULL` so they no-op when the table is absent. (2) Make `potential/001` the single source of truth for `candidate_events`'s final shape: create it WITHOUT the `ON DELETE CASCADE` FK and create the `idx_events_finalized` partial index there. The regression lock is a from-scratch migration test that runs against a throwaway database.

**Tech Stack:** PostgreSQL 17 + asyncpg, pytest-asyncio (auto mode, xdist `--dist loadgroup`), `db/migrate.py` namespaced runner.

---

## Background — read first

The bug and decision are documented in `docs/plans/2026-05-29-migration-ordering-fix-design.md`. One-paragraph summary: the runner applies `call_bot/*` fully (001→006) THEN `potential/*`. `call_bot/005` drops a FK on `candidate_events` and creates a partial index on it, but `candidate_events` is created by `potential/001`, which runs *after*. On an empty DB, `005` therefore touches a non-existent table → crash. Folders cannot simply be reordered because `potential/001` also depends on `call_bot.contacts` (call_bot must come first). The current production DB was migrated by hand and already has all 7 rows in `applied_migrations`; it is NOT affected and nothing will re-run there.

### Correctness gap discovered during planning (extends the design)

The design's literal Option A (guard `005` + move the index to `potential/001`) is **incomplete**. On a fresh DB the order is `call_bot 001–006` then `potential 001`. So `005`'s FK-drop runs *before* `candidate_events` exists → guard skips it → then `potential/001` creates `candidate_events` **with** `ON DELETE CASCADE`. The FK that `005` was written to drop would therefore survive on every fresh DB, and `move_to_trash` (which `DELETE`s from `contacts`) would cascade-delete the event log — the exact data-loss bug `005` exists to prevent.

Fix: `potential/001` must create `candidate_events.contact_id` **without** the cascade FK (the intended final shape per `005` decision #2 — "No replacement FK"). On prod this is a no-op (`CREATE TABLE IF NOT EXISTS`; the table already exists and the FK was already dropped). This plan adds an explicit regression test (Task 3) for the FK-survival behaviour.

### Why editing already-applied migrations is safe here (no prod drift)

`database.md` §18 forbids editing applied migrations because the edit won't re-run and prod silently diverges. There is **no divergence** here:
- `call_bot/005` — prod already ran it (table existed → FK dropped, index created). The guards are no-ops on any DB where the table exists. Prod end-state unchanged.
- `potential/001` — prod already has `candidate_events` with NO cascade FK (dropped by `005`) and WITH `idx_events_finalized` (created by `005`). The edited `potential/001` won't re-run on prod (already applied), and on a fresh DB it produces the identical end-state (no FK, index present). Both paths converge to the same schema. No drift.

This is the design's chosen approach ("NO new SQL files"); the no-drift proof above is the justification required by §18.

## File map

| File | Action | Responsibility |
|---|---|---|
| `tests/libs/test_migrate_fresh_db.py` | Create | Throwaway-DB fixture + 3 regression tests (crash, finalized index, FK-survival) |
| `db/migrations/call_bot/005_archive_preserve_id.sql` | Modify | Guard the FK-drop `DO` block and the `idx_events_finalized` index with `to_regclass` |
| `db/migrations/potential/001_init.sql` | Modify | Drop the cascade FK on `candidate_events.contact_id`; add `idx_events_finalized` |
| `docs/plans/2026-05-29-migration-ordering-fix-design.md` | Modify (Task 5) | Flip status to "implemented" |
| `.claude/rules/development-plan.md` | Modify (Task 5) | Delete the finished `migration-ordering-fix` backlog row (the ONLY permitted edit to this file) |

## Read before executing — skill audit trail (MANDATORY)

Skills **READ** in main context for this plan:
- `postgres-patterns` — phase edits SQL migrations (FK, partial index, `to_regclass` guards) and writes asyncpg DB tests; §16 partial indexes, §23 test fixtures, §13 exceptions all relevant.
- `python-testing-strategies` — phase adds a new pytest-asyncio integration test with an async fixture and a throwaway database; pyramid "Integration (repos): real DB", async-fixture rules relevant.

Skills **SKIPPED** with proof:
- `python-design-patterns` — no new classes/abstractions; only SQL + one test file.
- `python-performance` — no hot path; the partial index already existed (only relocated), no algorithmic code.
- `python-layered-architecture` — no module/layer placement decisions; test mirrors source under `tests/libs/`.
- `python-idioms` — one small, straightforward test; no idiom-heavy logic.
- `async-python-patterns` — no concurrency/task lifecycle; the test awaits a pool sequentially.
- `error-handling-patterns` — `db/migrate.py` untouched; no new `except`/`raise` paths; SQL guards are declarative.
- `fastapi-patterns` — no API routes touched.
- `docker-patterns` / `docker-networking-images` — no Docker/compose changes.
- `redis-patterns` — no Redis.
- `telegram-features` — no bot/handler/middleware code.
- `structured-logging` — no Python code path added or changed (runner untouched; SQL files don't log); the new test emits no business events.
- `test-quality` — exercised later in the post-work `/test-quality` step, not needed to author this plan.

---

### Task 1: Fresh-DB regression test — reproduce today's crash

**Files:**
- Create: `tests/libs/test_migrate_fresh_db.py`

- [ ] **Step 1: Write the failing test module (fixture + crash + index tests)**

```python
"""Fresh-database migration regression tests.

Reproduces the 2026-05-29 fresh-deploy crash: run_migrations applied call_bot
fully (001-006) before potential, but call_bot/005 touches candidate_events,
which potential/001 creates later -> UndefinedTableError on an empty DB.

These tests run against a THROWAWAY database (created + dropped per test), not
the shared bots_test schema, so a from-scratch migrate cannot disturb other
xdist workers. The runner (db/migrate.py) is hardcoded to the call_bot schema,
so a separate database — not a separate schema — is the only clean isolation.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from db.migrate import run_migrations
from libs.providers.infra import _init_connection

pytestmark = pytest.mark.xdist_group("call_bot_db")

# Worker-unique name so parallel xdist workers never collide. Identifier is a
# controlled internal constant (alnum + underscore) — safe to interpolate into
# DDL, which cannot use $1 placeholders for database names.
_FRESH_DB = f"bots_test_freshmig_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"


@pytest_asyncio.fixture
async def fresh_db_pool() -> AsyncIterator[asyncpg.Pool]:
    """Create a brand-new empty database, yield a pool to it, drop it after."""
    dsn = os.environ.get("DATABASE_TEST_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_URL not set")

    # CREATE/DROP DATABASE must run outside a transaction and from a different
    # (maintenance) database. asyncpg explicit kwargs override the DSN's dbname.
    admin = await asyncpg.connect(dsn=dsn, database="postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{_FRESH_DB}"')
    finally:
        await admin.close()

    pool = await asyncpg.create_pool(
        dsn=dsn,
        database=_FRESH_DB,
        min_size=1,
        max_size=2,
        command_timeout=30,
        init=_init_connection,
    )
    try:
        yield pool
    finally:
        await pool.close()
        admin = await asyncpg.connect(dsn=dsn, database="postgres")
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)')
        finally:
            await admin.close()


async def test_fresh_db_migrations_complete(fresh_db_pool: asyncpg.Pool) -> None:
    """run_migrations on an empty DB completes and applies every migration.

    Regression for the 2026-05-29 fresh-deploy crash (UndefinedTableError on
    call_bot/005 because candidate_events did not exist yet).
    """
    await run_migrations(fresh_db_pool)  # must not raise

    applied = await fresh_db_pool.fetchval(
        "SELECT count(*) FROM call_bot.applied_migrations"
    )
    assert applied == 7  # 6 call_bot + 1 potential

    for table in (
        "contacts",
        "contacts_trash",
        "contact_phones",
        "contact_phones_trash",
        "managers",
        "candidate_events",
    ):
        exists = await fresh_db_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'call_bot' AND table_name = $1)",
            table,
        )
        assert exists is True, f"call_bot.{table} missing after fresh migrate"


async def test_fresh_db_has_finalized_index(fresh_db_pool: asyncpg.Pool) -> None:
    """idx_events_finalized exists after a from-scratch migrate."""
    await run_migrations(fresh_db_pool)

    exists = await fresh_db_pool.fetchval(
        "SELECT EXISTS(SELECT 1 FROM pg_indexes "
        "WHERE schemaname = 'call_bot' AND indexname = 'idx_events_finalized')"
    )
    assert exists is True
```

- [ ] **Step 2: Run the tests to verify they fail (reproduce the prod crash)**

Run: `pytest tests/libs/test_migrate_fresh_db.py -v`
Expected: both tests FAIL. `run_migrations` raises `asyncpg.exceptions.UndefinedTableError: relation "call_bot.candidate_events" does not exist` while applying `call_bot/005_archive_preserve_id.sql`. This is exactly the deploy crash.

If instead it errors at the fixture with a permissions error on `CREATE DATABASE`, STOP — the local role lacks `CREATEDB`. Resolve before continuing (the dev user created `bots_dev`/`bots_test` via `createdb`, so it normally has the privilege).

- [ ] **Step 3: Commit the failing test**

```bash
git add tests/libs/test_migrate_fresh_db.py
git commit -m "test(infra): fresh-DB migration regression (reproduces deploy crash)"
```

---

### Task 2: Guard `call_bot/005` and move the index/index-owner to `potential/001`

**Files:**
- Modify: `db/migrations/call_bot/005_archive_preserve_id.sql`
- Modify: `db/migrations/potential/001_init.sql`

- [ ] **Step 1: Guard the FK-drop `DO` block in `005`**

In `db/migrations/call_bot/005_archive_preserve_id.sql`, replace the FK-drop block (the `DO $$ ... $$;` at lines ~30–47) with a version that returns early when the table is absent. `to_regclass` returns `NULL` for a missing relation (no error), whereas the existing `::regclass` cast throws — that throw is the crash.

Replace this:

```sql
DO $$
DECLARE
    v_constraint_name text;
BEGIN
    SELECT conname INTO v_constraint_name
    FROM pg_constraint
    WHERE conrelid = 'call_bot.candidate_events'::regclass
      AND contype = 'f'
      AND confrelid = 'call_bot.contacts'::regclass;

    IF v_constraint_name IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE call_bot.candidate_events DROP CONSTRAINT %I',
            v_constraint_name
        );
    END IF;
END
$$;
```

with this:

```sql
DO $$
DECLARE
    v_constraint_name text;
BEGIN
    -- Fresh-DB guard: on an empty database this migration runs BEFORE
    -- potential/001 creates candidate_events. Skip silently — potential/001
    -- now creates the table without the cascade FK, so there is nothing to
    -- drop. On any DB where the table already exists (prod, legacy dev) the
    -- drop runs as before. to_regclass() returns NULL (no error) when absent.
    IF to_regclass('call_bot.candidate_events') IS NULL THEN
        RETURN;
    END IF;

    SELECT conname INTO v_constraint_name
    FROM pg_constraint
    WHERE conrelid = 'call_bot.candidate_events'::regclass
      AND contype = 'f'
      AND confrelid = 'call_bot.contacts'::regclass;

    IF v_constraint_name IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE call_bot.candidate_events DROP CONSTRAINT %I',
            v_constraint_name
        );
    END IF;
END
$$;
```

- [ ] **Step 2: Guard the `idx_events_finalized` index in `005`**

In the same file, replace the bare index statement (lines ~185–191) with a guarded `DO` block. Keep the explanatory comment above it.

Replace this:

```sql
CREATE INDEX IF NOT EXISTS idx_events_finalized
    ON call_bot.candidate_events (contact_id)
    WHERE event_type IN (
        'contact_archived',
        'contact_joined_program',
        'contact_not_joined_program'
    );
```

with this:

```sql
-- Fresh-DB guard: on an empty database candidate_events does not exist yet
-- when this migration runs. potential/001 creates this same index on a fresh
-- DB. On any DB where the table already exists, create it here (idempotent).
DO $$
BEGIN
    IF to_regclass('call_bot.candidate_events') IS NOT NULL THEN
        EXECUTE $idx$
            CREATE INDEX IF NOT EXISTS idx_events_finalized
                ON call_bot.candidate_events (contact_id)
                WHERE event_type IN (
                    'contact_archived',
                    'contact_joined_program',
                    'contact_not_joined_program'
                )
        $idx$;
    END IF;
END
$$;
```

- [ ] **Step 3: Add `idx_events_finalized` to `potential/001` (the fresh-DB owner of the index)**

In `db/migrations/potential/001_init.sql`, in the "3. Indexes" section (after `idx_contacts_program_type`, around line 50), add the finalized-events partial index so a fresh DB gets it (since `005`'s guarded version skips on an empty DB):

```sql
-- Finalization lookup for assign_batch's NOT EXISTS (mirrors call_bot/005,
-- which skips this on a fresh DB because candidate_events does not exist yet
-- when it runs). Idempotent: no-op on any DB where 005 already created it.
CREATE INDEX IF NOT EXISTS idx_events_finalized
    ON call_bot.candidate_events (contact_id)
    WHERE event_type IN (
        'contact_archived',
        'contact_joined_program',
        'contact_not_joined_program'
    );
```

- [ ] **Step 4: Run Task 1 tests to verify they now pass**

Run: `pytest tests/libs/test_migrate_fresh_db.py -v`
Expected: `test_fresh_db_migrations_complete` PASS (7 rows, all tables incl. `candidate_events`), `test_fresh_db_has_finalized_index` PASS.

- [ ] **Step 5: Commit**

```bash
git add db/migrations/call_bot/005_archive_preserve_id.sql db/migrations/potential/001_init.sql
git commit -m "fix(infra): guard call_bot/005 candidate_events access for fresh-DB migrate"
```

---

### Task 3: FK-survival regression — deleting a contact must not wipe its events

**Files:**
- Modify: `tests/libs/test_migrate_fresh_db.py`

- [ ] **Step 1: Add the failing FK-survival test**

Append to `tests/libs/test_migrate_fresh_db.py`:

```python
async def test_fresh_db_event_survives_contact_delete(
    fresh_db_pool: asyncpg.Pool,
) -> None:
    """Deleting a contact must NOT cascade-delete its candidate_events.

    On a fresh DB potential/001 creates candidate_events; call_bot/005's
    FK-drop ran earlier (table absent) and was skipped. If potential/001 kept
    the ON DELETE CASCADE FK, move_to_trash (which DELETEs from contacts) would
    wipe the event log — the exact failure 005 exists to prevent.
    """
    await run_migrations(fresh_db_pool)

    contact_id = await fresh_db_pool.fetchval(
        "INSERT INTO call_bot.contacts (name) VALUES ('Fresh') RETURNING id"
    )
    await fresh_db_pool.execute(
        "INSERT INTO call_bot.candidate_events (contact_id, event_type) "
        "VALUES ($1, 'added_to_pipeline')",
        contact_id,
    )

    await fresh_db_pool.execute(
        "DELETE FROM call_bot.contacts WHERE id = $1", contact_id
    )

    surviving = await fresh_db_pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events WHERE contact_id = $1",
        contact_id,
    )
    assert surviving == 1
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/libs/test_migrate_fresh_db.py::test_fresh_db_event_survives_contact_delete -v`
Expected: FAIL — `assert 0 == 1`. `potential/001` still creates `candidate_events` with `ON DELETE CASCADE`, so deleting the contact cascade-deleted the event.

- [ ] **Step 3: Commit the failing test**

```bash
git add tests/libs/test_migrate_fresh_db.py
git commit -m "test(infra): event must survive contact delete on fresh DB"
```

---

### Task 4: Remove the cascade FK from `potential/001`'s `candidate_events`

**Files:**
- Modify: `db/migrations/potential/001_init.sql`

- [ ] **Step 1: Drop the cascade FK from the table definition**

In `db/migrations/potential/001_init.sql`, in the `CREATE TABLE IF NOT EXISTS call_bot.candidate_events (...)` block (around line 14), change the `contact_id` column.

Replace this line:

```sql
    contact_id bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
```

with this:

```sql
    -- No FK by design (mirrors call_bot/005 decision #2): the trash flow
    -- preserves contact ids and candidate_events is an append-only log that
    -- outlives its contact, so a cascade FK would wipe history on move_to_trash.
    -- On prod this CREATE TABLE is a no-op (table already exists, FK already
    -- dropped by 005); this only fixes the fresh-DB path.
    contact_id bigint NOT NULL,
```

- [ ] **Step 2: Run the FK-survival test to verify it passes**

Run: `pytest tests/libs/test_migrate_fresh_db.py::test_fresh_db_event_survives_contact_delete -v`
Expected: PASS — the event row survives the contact delete.

- [ ] **Step 3: Run the full fresh-DB module + the existing migration suite + repo suite**

Run: `pytest tests/libs/test_migrate_fresh_db.py tests/libs/test_migrate.py tests/call_bot/repositories/ tests/potential/ -v`
Expected: all PASS. (Confirms the edits did not break the existing shared-DB migration tests or any repo behaviour.)

- [ ] **Step 4: Commit**

```bash
git add db/migrations/potential/001_init.sql
git commit -m "fix(infra): create candidate_events without cascade FK (fresh-DB parity with prod)"
```

---

### Task 5: Closure — design status, backlog removal, full suite

**Files:**
- Modify: `docs/plans/2026-05-29-migration-ordering-fix-design.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 1: Mark the design implemented**

In `docs/plans/2026-05-29-migration-ordering-fix-design.md`, change the status line:

```markdown
**Status:** designed (not implemented)
```

to:

```markdown
**Status:** implemented (2026-05-29)
```

- [ ] **Step 2: Delete the finished backlog row**

In `.claude/rules/development-plan.md`, under `### infra`, delete the entire `migration-ordering-fix` table row (the `| migration-ordering-fix — fresh-DB deploy crashes ... | designed | ... |` line). This is the ONLY permitted edit to this file (phase-completion mandate). If the `### infra` table now has no data rows left, leave the header + column row in place.

- [ ] **Step 3: Spec-sync note (no business spec applies)**

No `docs/<project>/` edit is made. This phase changes the migration-runner behaviour on a fresh database only; it has **zero** manager/owner-facing surface (no screen, button, message, or validation changes). The business-spec rule (`CLAUDE.md` § SPEC SYNC) targets non-technical, behaviour-facing specs and explicitly forbids technical content; a migration-ordering fix is purely technical, so the design doc (`docs/plans/2026-05-29-migration-ordering-fix-design.md`) is the complete record. Confirm with the user during post-work if this judgement needs revisiting.

- [ ] **Step 4: Run the default test scope to confirm green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: all PASS (no regressions across the standard scope).

- [ ] **Step 5: Commit**

```bash
git add docs/plans/2026-05-29-migration-ordering-fix-design.md .claude/rules/development-plan.md
git commit -m "docs(infra): close migration-ordering-fix phase (status + backlog)"
```

---

## Self-review

**Spec coverage** (against the design doc):
- "Guard the FK-drop `DO` block with `to_regclass`" → Task 2 Step 1. ✓
- "Guard `CREATE INDEX idx_events_finalized`" → Task 2 Step 2. ✓
- "Move `idx_events_finalized` into `potential/001`" → Task 2 Step 3. ✓
- "`assign_batch` needs no guard (deferred body)" → confirmed in design pre-mortem; verified empirically by Task 1 (a from-scratch migrate that includes `CREATE OR REPLACE FUNCTION assign_batch` completes without error). No task needed. ✓
- "Runner untouched / no new SQL files" → no task edits `db/migrate.py`; no new `NNN_*.sql`. ✓
- "Fresh-DB regression test that would have caught today's failure" → Task 1. ✓
- "Idempotent / no prod drift" → no-drift proof in Background; `CREATE INDEX IF NOT EXISTS`, `CREATE TABLE IF NOT EXISTS`, `to_regclass` guards are all idempotent. ✓
- **Beyond the design** (gap found in planning): the cascade-FK-survival correctness issue → Tasks 3–4. ✓

**Placeholder scan:** none — every code/SQL step shows the full before/after text and exact commands.

**Type/name consistency:** `fresh_db_pool` fixture name, `_FRESH_DB` constant, `idx_events_finalized` index name, and the three test function names are used consistently across Tasks 1, 3, 4. SQL identifiers (`candidate_events`, `contact_id`, `idx_events_finalized`) match the existing migration files verbatim.
