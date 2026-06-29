# Streak-5 Auto-Archive Removal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop the broken "5 misses → archive" behaviour so a woman who never answers simply stays in the обзвон rotation and keeps recycling by disposition.

**Architecture:** A single `CREATE OR REPLACE FUNCTION call_bot.apply_disposition(...)` migration (015) that drops the auto-archive arm from the `status` CASE (`status = p_status` always). The streak counter still increments (now harmless metadata). No Python, DI, or manager-spec change; only English system specs are refreshed.

**Tech Stack:** PostgreSQL (plpgsql function, append-only namespaced migrations in `db/migrations/call_bot/`), asyncpg, pytest-asyncio against real local Postgres.

---

## Read before executing — audit trail

Skills READ in main context during planning:
- `~/.claude/skills/postgres-patterns/SKILL.md` — phase ships a SQL migration (`CREATE OR REPLACE FUNCTION`) + a DB integration test; confirms append-only migration discipline, `$1` params, asyncpg test-fixture cleanup.

Skills SKIPPED (proof):
- `python-design-patterns` / `python-layered-architecture` — no new classes, abstractions, or layer boundaries; zero Python code changes.
- `python-performance` — no hot path; one-row UPDATE function body unchanged in cost.
- `python-idioms` — no Python source touched.
- `async-python-patterns` / `error-handling-patterns` — no async/error code; the `NOT FOUND` guard inside the function is unchanged.
- `fastapi-patterns` / `telegram-features` / `redis-patterns` / `docker-patterns` / `docker-networking-images` — no API route, no aiogram surface, no Redis, no container/compose change.
- `python-testing-strategies` / `test-quality` — single existing DB-integration test is flipped using the established pattern in the same file; no new test infrastructure.
- `structured-logging` — `apply_disposition` is a DB function emitting no logs; no code path added or changed.

## Context the executor needs

- **What `apply_disposition` does today** (`db/migrations/call_bot/001_init.sql:268-306`, never redefined later): atomically updates a contact's `noanswer_streak`, `status`, `disposition`, `disposition_at`, `disposition_by`; returns the new streak; raises if the contact is missing. The `status` CASE currently has a dead auto-archive arm:
  ```sql
  status = CASE
      WHEN p_increment_streak AND noanswer_streak + 1 >= 5 THEN 'archived'
      ELSE p_status
  END,
  ```
- **Why it is dead** (prod-verified 2026-06-05): `assign_batch` resets `noanswer_streak = 0` on every recycle, so it never reaches 5; and `status='archived'` is not excluded by the recall predicate anyway (it re-picks by `disposition` + 3 days, and the `NOT EXISTS(contact_archived)` guard never matches because the streak path writes no event). So the branch never fires, and even if it did the contact bounces back.
- **Decision (LOCKED by user 2026-06-05):** remove the auto-archive entirely. No pause, no new status, no timer, no change to streak/recycle. `noanswer_streak` keeps incrementing as harmless metadata (dropping the column/param is explicitly OUT of scope).
- **DO NOT TOUCH:** the потенциальные manual "вне программы" archive (`move_to_trash` + `contact_archived` event → `contacts_trash`) — a different path. `status='archived'` in the live `contacts` table was ONLY ever the streak path.
- **DO NOT TOUCH:** read surfaces that read `status='archived'` rows with no event (`render_card_trash.py`, `archive_history.py`, `contact_phone_repo.py`) — harmless; no NEW such rows appear, readers stay and simply never match.
- **CHECK constraint unchanged:** the `status` CHECK still lists `'archived'` (legacy rows in prod must stay valid; current count is 0 but the value must remain accepted). Migration 015 does NOT alter the constraint.
- **Migrations are append-only** (`.claude/rules/database.md` §18): create a NEW `015_*.sql`; never edit an applied file.
- **Latest existing migration is `014_contact_phones_unique.sql`** → next is `015`.
- **The only behavioural coupling in the suite** is `tests/call_bot/repositories/test_contact_repo_disposition.py::test_apply_disposition_auto_archives_at_5` (verified by repo-wide grep: no service/handler/scenario test asserts streak→archive; `increment_streak` Python callers stay unchanged).

### How the test DB gets migrated (IMPORTANT)

Repo tests run against the real local `bots_test` DB via the session `test_pool` fixture (`tests/conftest.py:73`). **That fixture does NOT run migrations** — the DB is pre-migrated (by previously running the bot or the e2e suite). So after adding `015_*.sql` you MUST apply it to `bots_test` before the test will see the new function. Apply it with this snippet (loads `.env.test`, calls the real runner):

```bash
python -c "
import asyncio, os
from dotenv import load_dotenv
load_dotenv('.env.test', override=True)
import asyncpg
from db.migrate import run_migrations
async def m():
    pool = await asyncpg.create_pool(dsn=os.environ['DATABASE_TEST_URL'])
    await run_migrations(pool)
    await pool.close()
asyncio.run(m())
"
```

---

## File map

| File | Change |
|---|---|
| `db/migrations/call_bot/015_remove_streak_archive.sql` | **NEW.** `CREATE OR REPLACE FUNCTION call_bot.apply_disposition(...)` — exact copy of the 001 signature + body, with the `status` CASE reduced to `status = p_status`. |
| `tests/call_bot/repositories/test_contact_repo_disposition.py` | Replace `test_apply_disposition_auto_archives_at_5` with `test_apply_disposition_does_not_archive_at_5` asserting `status` stays `p_status` and streak still reaches 5. |
| `docs/call/system/disposition.md` | FINAL task: rewrite the `>= 5 → archived` / KNOWN DISCREPANCY paragraph (line 35) to "no auto-archive (migration 015); dead metadata; stays in rotation". |
| `docs/call/system/batch-distribution.md` | FINAL task: update the `archived` status-table row (line 17), the transitions line (line 20), and the `assign_batch` selection note (line 27) — `archived` is legacy-only, no longer produced. |
| `docs/call/system/db-schema.md` | FINAL task: update the `noanswer_streak` note (line 20) and annotate `archived` in the status CHECK note (line 12) as legacy-only. |

No DB-schema/constraint change. No Python. No DI. No manager spec (`docs/call/disposition.md` already states the correct behaviour — verified, no edit; see FINAL task).

---

### Task 1: Migration 015 + flip the streak-archive test

**Files:**
- Create: `db/migrations/call_bot/015_remove_streak_archive.sql`
- Test: `tests/call_bot/repositories/test_contact_repo_disposition.py:71-99`

- [ ] **Step 1: Flip the failing test**

In `tests/call_bot/repositories/test_contact_repo_disposition.py`, replace the whole `test_apply_disposition_auto_archives_at_5` method (lines 71-99) with:

```python
    async def test_apply_disposition_does_not_archive_at_5(
        self, repo: ContactRepository, test_pool: asyncpg.Pool
    ) -> None:
        """Streak reaching 5 must NOT auto-archive (migration 015 removed it).

        The woman stays in обзвон: status keeps the disposition's own status
        (`called`), never `archived`. The streak still increments — it is now
        harmless metadata.
        """
        contact = await create_test_contact_pg(test_pool, name="Disposition 3")
        await repo.mark_called(contact.id, "NOANSWER")

        # 5 consecutive missed calls — the old code archived on the 5th.
        streak = 0
        for _ in range(5):
            streak = await repo.apply_disposition(
                contact.id,
                status="called",
                disposition="no_answer",
                disposition_by=100,
                increment_streak=True,
            )
        assert streak == 5  # counter still climbs (dead metadata)

        updated = await repo.get_by_id(contact.id)
        assert updated.status == "called"  # NOT 'archived' — stays in rotation
        assert updated.noanswer_streak == 5
```

- [ ] **Step 2: Run the test to verify it FAILS against the current (un-migrated) function**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py::TestApplyDisposition::test_apply_disposition_does_not_archive_at_5 -v`
Expected: FAIL — `assert updated.status == "called"` fails because the live 001 function still sets `status='archived'` at streak 5 (asserted value is `'archived'`).

(If it unexpectedly PASSES, the local `bots_test` already has a 015-like function applied — inspect with `psql "$DATABASE_TEST_URL" -c "\sf call_bot.apply_disposition"` before continuing.)

- [ ] **Step 3: Write migration 015**

Create `db/migrations/call_bot/015_remove_streak_archive.sql` with exactly:

```sql
-- 015_remove_streak_archive.sql
-- Remove the broken streak-5 auto-archive from apply_disposition.
--
-- The "5 misses in a row -> archive for 2 months" behaviour never worked
-- (verified prod 2026-06-05): assign_batch resets noanswer_streak to 0 on every
-- recycle so the counter never reached 5, and status='archived' was not excluded
-- by the recall predicate anyway (no status branch, no contact_archived event).
-- Decision (user, locked 2026-06-05): drop the auto-archive entirely. A woman who
-- never answers simply stays in the обзвон rotation and recycles by disposition.
--
-- ONLY the status CASE changes: it now always uses p_status. The streak still
-- increments (harmless metadata); the NOT FOUND guard and every disposition field
-- are unchanged. apply_disposition is defined only in 001 (never redefined later),
-- so this single CREATE OR REPLACE is the whole change. The status CHECK constraint
-- is NOT touched: legacy 'archived' rows must stay valid.

CREATE OR REPLACE FUNCTION call_bot.apply_disposition(
    p_contact_id bigint,
    p_status text,
    p_disposition text,
    p_disposition_by bigint,
    p_increment_streak boolean DEFAULT false,
    p_reset_streak boolean DEFAULT false
) RETURNS integer
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_new_streak integer;
BEGIN
    UPDATE call_bot.contacts
    SET
        noanswer_streak = CASE
            WHEN p_reset_streak THEN 0
            WHEN p_increment_streak THEN noanswer_streak + 1
            ELSE noanswer_streak
        END,
        status = p_status,
        disposition = p_disposition,
        disposition_at = now(),
        disposition_by = p_disposition_by
    WHERE id = p_contact_id
    RETURNING noanswer_streak INTO v_new_streak;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    RETURN v_new_streak;
END;
$$;
```

- [ ] **Step 4: Apply migration 015 to the test DB**

Run (from repo root):

```bash
python -c "
import asyncio, os
from dotenv import load_dotenv
load_dotenv('.env.test', override=True)
import asyncpg
from db.migrate import run_migrations
async def m():
    pool = await asyncpg.create_pool(dsn=os.environ['DATABASE_TEST_URL'])
    await run_migrations(pool)
    await pool.close()
asyncio.run(m())
"
```

Expected: completes without error (advisory-locked runner applies the one new file). Verify the new body if desired: `psql "$DATABASE_TEST_URL" -c "\sf call_bot.apply_disposition"` should show `status = p_status` (no `'archived'` CASE).

- [ ] **Step 5: Run the flipped test to verify it PASSES**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py::TestApplyDisposition::test_apply_disposition_does_not_archive_at_5 -v`
Expected: PASS.

- [ ] **Step 6: Run the full disposition + streak suite to confirm no regression**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py -v`
Expected: PASS — including `test_apply_disposition_increments_streak` (streak still climbs) and `test_apply_disposition_resets_streak` (reset still works); both are unaffected by removing only the archive arm.

- [ ] **Step 7: Commit**

```bash
git add db/migrations/call_bot/015_remove_streak_archive.sql tests/call_bot/repositories/test_contact_repo_disposition.py
git commit -m "fix(call): remove dead streak-5 auto-archive (migration 015)

5-misses-in-a-row -> archive never worked (assign_batch resets the
streak; archived was never excluded from recall). Drop the auto-archive
arm from apply_disposition so a non-answering woman stays in the обзвон
rotation. noanswer_streak still increments as harmless metadata.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 2 (FINAL): Spec sync — refresh the обзвон system specs

The manager spec `docs/call/disposition.md` already states the correct behaviour ("A run of missed calls does not take her out of the rotation for any longer", lines 65-67) — **verify it, do NOT edit it**. Only the three English `system/` specs flag the now-removed bug and must be updated. (No Cyrillic added → the spec drift-lock is unaffected; these are English system specs the assistant never sees.)

**Files:**
- Modify: `docs/call/system/disposition.md:35`
- Modify: `docs/call/system/batch-distribution.md:17,20,27`
- Modify: `docs/call/system/db-schema.md:12,20`

- [ ] **Step 1: Update `docs/call/system/disposition.md`**

Replace the line-35 paragraph (the `>= 5` / KNOWN DISCREPANCY block) with:

```markdown
`noanswer_streak`: +1 on `no_answer`/`busy`/`phone_off`/`unavailable`; reset to 0 on any ANSWER disposition and on every `assign_batch` recycle. It is **dead metadata** — it never triggers anything. Migration 015 removed the old `>= 5 → status='archived'` auto-archive arm from `apply_disposition` (the status is now always `p_status`), so a woman who keeps missing simply stays in the обзвон rotation and recycles by her missed-call `disposition`. No new `status='archived'` rows are produced by the calling flow. (The потенциальные manual "вне программы" archive is a separate path: `move_to_trash` + a `contact_archived` event → `contacts_trash`; unaffected.) Dropping the column / the `p_increment_streak` param is deliberately deferred. See `system/batch-distribution.md`.
```

- [ ] **Step 2: Update `docs/call/system/batch-distribution.md` — status-table row (line 17)**

Replace line 17 with:

```markdown
| `archived` | **legacy only** — no longer produced (migration 015 removed the streak-5 auto-archive). Any pre-existing rows are not excluded from recall. | yes (~3 days) |
```

- [ ] **Step 3: Update `docs/call/system/batch-distribution.md` — transitions line (line 20)**

Replace `called → warm/hot/blocked/archived` with `called → warm/hot/blocked`, and replace the trailing `archived → assigned` sentence. The line becomes:

```markdown
Transitions: `new → assigned` (`assign_batch`); `assigned → called` (webhook ANSWER/NOANSWER/BUSY/FAIL or 🔄); `called → warm/hot/blocked` (disposition); `called → DELETE→contacts_trash` (trash dispositions); `assigned` stays `assigned` on `/start` (reconcile); `assigned → new` on «Новый список» (`release_and_get_batch`); `warm/hot/blocked → assigned` via lazy timer return inside `assign_batch`. The calling flow no longer transitions to `archived` (migration 015 removed the streak path); any legacy `archived → assigned` happens only via the missed-call `disposition`+3-day branch (no status branch), not a status-based timer.
```

- [ ] **Step 4: Update `docs/call/system/batch-distribution.md` — `assign_batch` selection note (line 27)**

Replace the trailing clause `; a streak-archived contact returns through its ...+3-day disposition, since the predicate has no status check.` so the sentence reads:

```markdown
1. Selects free contacts: `has_uz_phone = true` (Phase B dialability gate, migration 013 — a foreign-only contact is never handed out) AND (`status='new'` OR matured-by-timer (lazy return): `no_answer/busy/phone_off/unavailable` + 3 days; `not_talked/no_audio` + 1 day; `blocked` + 30 days; OR `status IN ('hot','warm') AND assigned_to IS NULL AND available_from` matured). There is NO `archived` branch (the 60-day recycle was removed in migration 005, and migration 015 removed the streak path that ever set `archived`); any legacy `archived` row returns through its `no_answer/busy/...`+3-day `disposition`, since the predicate has no status check.
```

- [ ] **Step 5: Update `docs/call/system/db-schema.md`**

Replace line 20 with:

```markdown
| `noanswer_streak` | integer NOT NULL default 0 | +1 on misses, reset on assign/ANSWER; dead metadata — no longer triggers archive (migration 015) |
```

Replace line 12 with:

```markdown
| `status` | text NOT NULL default `'new'` | CHECK in `('new','assigned','called','warm','hot','archived','blocked','in_program')`; `archived` is legacy-only since migration 015 (CHECK unchanged, no new rows) |
```

- [ ] **Step 6: Verify the manager spec needs no edit**

Run: `grep -nE "архив|5 .*пром|streak" docs/call/disposition.md`
Expected: matches are only the "Была в архиве" history block (the потенциальные archive, unrelated) and the "When she keeps not answering" section that already says she stays in rotation. **No edit** — confirm there is no "5 промахов → архив" claim, then move on.

- [ ] **Step 7: Run the call_bot suite once more to confirm specs/tests are green together**

Run: `pytest tests/call_bot/ tests/libs/ -q`
Expected: PASS (no spec drift-lock failure; the disposition test green).

- [ ] **Step 8: Commit**

```bash
git add docs/call/system/disposition.md docs/call/system/batch-distribution.md docs/call/system/db-schema.md
git commit -m "docs(call): sync обзвон system specs to no-auto-archive

Migration 015 removed the streak-5 auto-archive. Update the system specs
(disposition / batch-distribution / db-schema): noanswer_streak is dead
metadata, status='archived' is legacy-only and no longer produced by the
calling flow. Manager spec already correct (no edit).

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Self-review

**Spec coverage (design § "File map" + decision):**
- "NEW migration 015 reducing the status CASE to `status = p_status`" → Task 1, Step 3 (exact SQL, signature copied verbatim from 001, only the CASE changed). ✅
- "NO Python change" → confirmed by grep; `increment_streak` callers untouched; plan touches no `.py` source. ✅
- "Test: keeps status=p_status even when streak crosses 5; remove/flip the old ≥5→archived test" → Task 1, Steps 1-2 (flip + fail-first). ✅
- "FINAL task = spec sync (disposition.md + system/disposition.md + system/batch-distribution.md)" → Task 2 covers system/disposition.md, system/batch-distribution.md, plus system/db-schema.md (also flagged the bug at line 20) and verifies the manager spec needs no edit. ✅
- "Manual «вне программы» archive — DO NOT touch" → no `move_to_trash` / `contact_archived` change anywhere in the plan. ✅
- "archived read surfaces — leave them" → not touched; called out in Context. ✅
- "migrations append-only — new 015, never edit applied" → Task 1, Step 3 creates a new file only. ✅
- "CHECK constraint keeps `archived` valid" → explicitly NOT altered (Context + db-schema note). ✅

**Placeholder scan:** no TBD/TODO/"handle edge cases"/"similar to"; every code/SQL/command step has full content. ✅

**Type/identifier consistency:** the migration signature (`p_contact_id bigint, p_status text, p_disposition text, p_disposition_by bigint, p_increment_streak boolean, p_reset_streak boolean) RETURNS integer`) matches 001 exactly, so `CREATE OR REPLACE` replaces rather than overloads. The test uses the existing `repo.apply_disposition(status=, disposition=, disposition_by=, increment_streak=)` kwargs (unchanged signature) and `get_by_id(...).status` / `.noanswer_streak` (existing model fields). ✅

## Post-plan note (for the user)

I could not add a backlog row myself — CLAUDE.md forbids me editing `.claude/rules/development-plan.md` except to remove a finished phase's row. If you want this tracked, add a row under `### call_bot`:
`| streak-archive-removal — remove dead 5-miss auto-archive (mig 015), girl stays in обзвон | planned | docs/plans/2026-06-03-webhook-ip-address-design.md (§ "remove the broken streak-5 auto-archive") | docs/plans/2026-06-05-streak-archive-removal.md |`
