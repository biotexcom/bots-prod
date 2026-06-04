# Contact Phone De-duplication Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Subagents are FORBIDDEN in Execute (run every task in main context).

**Goal:** Guarantee one phone number (keyed on its digits) appears at most once per contact, so a card never shows the same number 2–3 times.

**Architecture:** One new migration `014_contact_phones_unique.sql` ships THREE statements in one transaction — (a) clean existing duplicates by digit-group merge, (b) a digit-keyed UNIQUE index, (c) a `CREATE OR REPLACE` of the sole writer `replace_contact_phones` that de-dups its input array by digits before insert. No Python code changes; the fix is entirely in the database write path that every surface (обзвон card, Потенциальные card, new-contact form, ad-intake) already funnels through.

**Tech Stack:** PostgreSQL (plpgsql RPC + expression UNIQUE index), asyncpg, pytest-asyncio against local Postgres.

---

## Read before executing — audit trail

**Skills READ in main context (Plan step):**
- `~/.claude/skills/postgres-patterns/SKILL.md` — the whole phase is a migration: expression UNIQUE index (`(contact_id, (regexp_replace(...)))`), `CREATE OR REPLACE FUNCTION`, transaction-per-file, asyncpg `UniqueViolationError`, never-edit-applied-migration rule. CORE.
- `~/.claude/skills/python-testing-strategies/SKILL.md` — real-Postgres repo tests, `xdist_group("call_bot_db")`, session-scoped `_ensure_migrations`, `_with_clean_db`/`cleanup_pg` fixtures, temp-table technique to test cleanup SQL without fighting the live constraint.
- `~/.claude/skills/test-quality/SKILL.md` — the merge logic has several mutate-able knobs (`bool_or` on three flags, first-seen username, first-seen phone text, input-order preservation, digit-keying vs raw-text); planned tests pin each so a mutant dies.

**Skills SKIPPED (proof):**
- `python-idioms` / `python-design-patterns` / `python-layered-architecture` — File Map adds ZERO production Python (only SQL + tests + a doc); no new module, class, or abstraction.
- `python-performance` — no hot path: cleanup is one-shot; per-save dedup runs on a ≤5-element jsonb array.
- `error-handling-patterns` — the RPC de-dups its array BEFORE insert, so the new UNIQUE index is unreachable from the production write path; no new `except` and no new handler branch. (A direct duplicate INSERT only happens in the constraint *test*.)
- `async-python-patterns` — no new async/concurrency; the migration runner is untouched.
- `fastapi-patterns` — the form endpoints (`form.py`, `contact.py`) already call `replace_phones`; their code does not change.
- `redis-patterns` / `docker-*` / `telegram-features` / `structured-logging` / `middleware` / `handlers` — no surface in those layers; the RPC already logs `phones_replaced` and the migration runner already logs `migration_applied`.

## File Structure

| File | Responsibility |
|---|---|
| `db/migrations/call_bot/014_contact_phones_unique.sql` | **new** — (a) cleanup existing dups, (b) digit-keyed UNIQUE index, (c) `replace_contact_phones` with digit de-dup. One file = one transaction (runner wraps each file). |
| `tests/call_bot/repositories/test_migration_014.py` | **new** — RPC dedup (merge flags + order), mixed-format merge, UNIQUE-constraint enforcement, cleanup-SQL logic (temp table), post-migration invariant. |
| `tests/call_bot/repositories/test_phone_write_path_drift.py` | **new** — drift-lock: no non-test Python directly INSERTs into `contact_phones` (keeps the single-write-path invariant the fix relies on). |
| `docs/call/system/contact-phones.md` | **modify** — add the "Uniqueness" rule (digits), index entry, migration-history note. SYSTEM spec only; no manager-facing behaviour change → no flat manager spec pair. |

## Deferred / out of scope (confirm with user before excluding)

The design (`docs/plans/2026-06-04-contact-phone-dedup-design.md`) lists two OPTIONAL extras. This plan **excludes both** — rationale:
- **§3.2 render-level de-dup** (`libs/templates/phone_block.py`) — once the UNIQUE index lands, two same-digit rows for one contact are *physically impossible*, so a render-time de-dup can never fire. Dead defense → YAGNI. Excluded.
- **§3.3 frontend merge-on-add** (`webapp/src/phone-manager.js`) — pure UX polish (stops the manager from creating a visual second entry); the backend already merges the flags on save, so the reported bug is fully fixed without it. JS has no unit-test harness in this repo. Defer to a separate optional task.

Also out of scope (design §7): "open existing card on add" and the unassigned-duplicate gap in `find_owner_by_phone`.

---

### Task 1: Write the failing migration tests (no commit yet)

This task writes the full test module and confirms the production-driven tests are RED against the current schema. The migration file is created in Task 2 (a single SQL file cannot be built incrementally, so tests-first-then-migration is the TDD unit here).

**Files:**
- Test: `tests/call_bot/repositories/test_migration_014.py`

- [ ] **Step 1: Write the test module**

```python
"""Verify migration 014: digit-keyed phone de-dup + UNIQUE + one-time cleanup."""

from __future__ import annotations

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


@pytest_asyncio.fixture
async def phone_repo(test_pool: asyncpg.Pool) -> ContactPhoneRepository:
    return ContactPhoneRepository(test_pool)


class TestRpcDedup:
    async def test_same_number_twice_merges_to_one_row(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # Same number entered twice: row 1 is the ⭐ primary with no messengers,
        # row 2 ticks Telegram with a username. Expect ONE merged row.
        result = await phone_repo.replace_phones(
            contact.id,
            [
                {"phone": "+998975092200", "is_primary": True},
                {
                    "phone": "+998975092200",
                    "is_primary": False,
                    "has_telegram": True,
                    "telegram_username": "zaynab",
                },
            ],
        )
        assert len(result) == 1
        merged = result[0]
        assert merged.phone == "+998975092200"  # first-seen text kept
        assert merged.is_primary is True  # bool_or
        assert merged.has_telegram is True  # bool_or
        assert merged.telegram_username == "zaynab"  # first non-null username

    async def test_preserves_input_order_of_distinct_numbers(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # [A, B, A-dup] -> merged A keeps min ordinal (1) so it stays before B.
        result = await phone_repo.replace_phones(
            contact.id,
            [
                {"phone": "+998900000001", "is_primary": True},
                {"phone": "+998900000002", "is_primary": False},
                {"phone": "+998900000001", "has_whatsapp": True},
            ],
        )
        assert [p.phone for p in result] == ["+998900000001", "+998900000002"]
        assert result[0].has_whatsapp is True  # A-dup's flag merged in

    async def test_mixed_format_same_digits_merge(
        self,
        phone_repo: ContactPhoneRepository,
        test_pool: asyncpg.Pool,
        _with_clean_db: None,
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        # Form writes "+998…", ad-intake writes "998…": same digits -> one row.
        result = await phone_repo.replace_phones(
            contact.id,
            [
                {"phone": "+998975092200", "is_primary": True},
                {"phone": "998975092200", "has_telegram": True},
            ],
        )
        assert len(result) == 1
        assert result[0].has_telegram is True


class TestUniqueConstraint:
    async def test_direct_duplicate_insert_raises(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        contact = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            contact.id,
            "+998975092200",
        )
        with pytest.raises(asyncpg.UniqueViolationError):
            # Same digits, different raw text -> digit-keyed index still rejects.
            await test_pool.execute(
                "INSERT INTO call_bot.contact_phones (contact_id, phone)"
                " VALUES ($1, $2)",
                contact.id,
                "998975092200",
            )

    async def test_same_digits_allowed_on_different_contacts(
        self, test_pool: asyncpg.Pool, _with_clean_db: None
    ) -> None:
        c1 = await create_test_contact_pg(test_pool)
        c2 = await create_test_contact_pg(test_pool)
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            c1.id,
            "+998975092200",
        )
        # Index is per-contact: the same number may belong to a different card.
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            c2.id,
            "+998975092200",
        )


class TestCleanupLogic:
    """The one-time cleanup runs against the live (now-constrained) table, so it
    cannot be re-seeded there. Verify its EXACT SQL shape on a TEMP table that
    has no constraint. Kept in sync with migration 014 §(a)."""

    async def test_cleanup_collapses_groups_and_merges_flags(
        self, test_pool: asyncpg.Pool
    ) -> None:
        async with test_pool.acquire() as conn:
            async with conn.transaction():
                # INCLUDING IDENTITY gives the temp table its OWN id sequence
                # (so id auto-generates and min(id) works); INCLUDING does NOT
                # copy the unique index, so we can still seed duplicate rows.
                await conn.execute(
                    "CREATE TEMP TABLE cp_clean "
                    "(LIKE call_bot.contact_phones "
                    " INCLUDING DEFAULTS INCLUDING IDENTITY) "
                    "ON COMMIT DROP"
                )
                # contact 1: three rows, same number, flags spread across rows.
                await conn.execute(
                    "INSERT INTO cp_clean "
                    "(contact_id, phone, is_primary, has_telegram, "
                    " telegram_username, has_whatsapp) VALUES "
                    "(1, '+998975092200', true,  false, NULL,     false),"
                    "(1, '+998975092200', false, true,  'zaynab', false),"
                    "(1, '998975092200',  false, false, NULL,     true)"
                )
                # contact 2: a single distinct number — must survive untouched.
                await conn.execute(
                    "INSERT INTO cp_clean (contact_id, phone, is_primary)"
                    " VALUES (2, '+998900000009', true)"
                )
                # --- migration 014 §(a), table name swapped to cp_clean ---
                await conn.execute(
                    """
                    WITH grouped AS (
                        SELECT contact_id,
                               regexp_replace(phone, '\\D', '', 'g') AS digits,
                               min(id) AS keep_id,
                               bool_or(is_primary) AS is_primary,
                               bool_or(has_telegram) AS has_telegram,
                               bool_or(has_whatsapp) AS has_whatsapp,
                               (array_agg(telegram_username)
                                  FILTER (WHERE telegram_username IS NOT NULL))[1]
                                  AS username
                        FROM cp_clean
                        GROUP BY contact_id, regexp_replace(phone, '\\D', '', 'g')
                        HAVING count(*) > 1
                    )
                    UPDATE cp_clean cp
                    SET is_primary = g.is_primary,
                        has_telegram = g.has_telegram,
                        has_whatsapp = g.has_whatsapp,
                        telegram_username = COALESCE(cp.telegram_username, g.username)
                    FROM grouped g WHERE cp.id = g.keep_id
                    """
                )
                await conn.execute(
                    """
                    DELETE FROM cp_clean cp USING (
                        SELECT id, min(id) OVER (
                            PARTITION BY contact_id,
                                regexp_replace(phone, '\\D', '', 'g')) AS keep_id
                        FROM cp_clean
                    ) x WHERE cp.id = x.id AND x.id <> x.keep_id
                    """
                )
                rows = await conn.fetch(
                    "SELECT contact_id, phone, is_primary, has_telegram,"
                    " telegram_username, has_whatsapp FROM cp_clean"
                    " ORDER BY contact_id, id"
                )
        by_contact = {r["contact_id"]: r for r in rows}
        assert len(rows) == 2  # one row per contact after merge
        merged = by_contact[1]
        assert merged["is_primary"] is True
        assert merged["has_telegram"] is True
        assert merged["has_whatsapp"] is True
        assert merged["telegram_username"] == "zaynab"
        assert by_contact[2]["phone"] == "+998900000009"


class TestPostMigrationInvariant:
    async def test_no_duplicate_digit_groups_remain(
        self, test_pool: asyncpg.Pool
    ) -> None:
        dup = await test_pool.fetch(
            "SELECT contact_id, regexp_replace(phone, '\\D', '', 'g') AS d,"
            " count(*) FROM call_bot.contact_phones"
            " GROUP BY contact_id, regexp_replace(phone, '\\D', '', 'g')"
            " HAVING count(*) > 1"
        )
        assert dup == []
```

- [ ] **Step 2: Run the production-driven tests and confirm RED**

Run: `pytest tests/call_bot/repositories/test_migration_014.py -v`
Expected:
- `TestRpcDedup::test_same_number_twice_merges_to_one_row` → **FAIL** (`assert len(result) == 1` sees 2 — current RPC inserts the array as-is).
- `TestRpcDedup::test_preserves_input_order_of_distinct_numbers` → **FAIL** (3 rows).
- `TestRpcDedup::test_mixed_format_same_digits_merge` → **FAIL** (2 rows).
- `TestUniqueConstraint::test_direct_duplicate_insert_raises` → **FAIL** (no index yet → second INSERT succeeds → `pytest.raises` does not trigger).
- `TestCleanupLogic` and `TestPostMigrationInvariant` → **PASS** (self-contained / empty table). This is expected; they guard the cleanup SQL and the end-state, not production code under test.

Do NOT commit yet — the tree is red. Proceed to Task 2.

---

### Task 2: Create migration 014 and turn the suite green

**Files:**
- Create: `db/migrations/call_bot/014_contact_phones_unique.sql`

- [ ] **Step 1: Write the migration file**

```sql
-- 014_contact_phones_unique.sql
-- One number (keyed on its DIGITS) appears at most once per contact.
-- Storage stays MIXED-format ("+998…" from the form, "998…" from ad-intake),
-- so dedup and the unique index both key on regexp_replace(phone,'\D','','g').
-- Three statements, one transaction (the runner wraps each file):
--   (a) clean existing duplicate rows by digit-group merge (must precede (b));
--   (b) digit-keyed UNIQUE index (makes a future bad write impossible);
--   (c) CREATE OR REPLACE replace_contact_phones with digit de-dup before insert
--       (must land WITH (b), else a duplicate array would hit the constraint and
--       abort the whole card save — turning a silent dup into a hard failure).
-- Never edit applied 001 — this later CREATE OR REPLACE wins. Idempotent.
SET search_path = call_bot, public;

-- (a) Clean existing duplicates: collapse each (contact_id, digits) group to one
-- row (the lowest id), OR-ing the booleans and keeping the first non-null
-- telegram_username, then delete the rest.
WITH grouped AS (
    SELECT contact_id,
           regexp_replace(phone, '\D', '', 'g') AS digits,
           min(id)               AS keep_id,
           bool_or(is_primary)   AS is_primary,
           bool_or(has_telegram) AS has_telegram,
           bool_or(has_whatsapp) AS has_whatsapp,
           (array_agg(telegram_username)
              FILTER (WHERE telegram_username IS NOT NULL))[1] AS username
    FROM call_bot.contact_phones
    GROUP BY contact_id, regexp_replace(phone, '\D', '', 'g')
    HAVING count(*) > 1
)
UPDATE call_bot.contact_phones cp
SET is_primary = g.is_primary,
    has_telegram = g.has_telegram,
    has_whatsapp = g.has_whatsapp,
    telegram_username = COALESCE(cp.telegram_username, g.username)
FROM grouped g WHERE cp.id = g.keep_id;

DELETE FROM call_bot.contact_phones cp USING (
    SELECT id, min(id) OVER (
        PARTITION BY contact_id, regexp_replace(phone, '\D', '', 'g')) AS keep_id
    FROM call_bot.contact_phones
) x WHERE cp.id = x.id AND x.id <> x.keep_id;

-- (b) Digit-keyed UNIQUE index — one number per contact, format-agnostic.
CREATE UNIQUE INDEX IF NOT EXISTS uq_contact_phones_contact_digits
    ON call_bot.contact_phones (contact_id, (regexp_replace(phone, '\D', '', 'g')));

-- (c) Re-create the sole writer with digit de-dup before insert.
CREATE OR REPLACE FUNCTION call_bot.replace_contact_phones(
    p_contact_id bigint,
    p_phones jsonb
) RETURNS SETOF call_bot.contact_phones
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    DELETE FROM call_bot.contact_phones WHERE contact_id = p_contact_id;

    RETURN QUERY
    WITH input AS (
        SELECT (p->>'phone')::text AS phone,
               regexp_replace((p->>'phone')::text, '\D', '', 'g') AS digits,
               COALESCE(p->>'country_code', 'UZ') AS country_code,
               COALESCE((p->>'is_primary')::boolean, false) AS is_primary,
               COALESCE((p->>'has_telegram')::boolean, false) AS has_telegram,
               p->>'telegram_username' AS telegram_username,
               COALESCE((p->>'has_whatsapp')::boolean, false) AS has_whatsapp,
               ord
        FROM jsonb_array_elements(p_phones) WITH ORDINALITY AS t(p, ord)
    ), merged AS (
        SELECT (array_agg(phone ORDER BY ord))[1] AS phone,
               (array_agg(country_code ORDER BY ord))[1] AS country_code,
               bool_or(is_primary) AS is_primary,
               bool_or(has_telegram) AS has_telegram,
               (array_agg(telegram_username ORDER BY ord)
                    FILTER (WHERE telegram_username IS NOT NULL))[1]
                    AS telegram_username,
               bool_or(has_whatsapp) AS has_whatsapp,
               min(ord) AS ord
        FROM input
        GROUP BY digits
    )
    INSERT INTO call_bot.contact_phones (
        contact_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp
    )
    SELECT p_contact_id, phone, country_code, is_primary,
           has_telegram, telegram_username, has_whatsapp
    FROM merged
    ORDER BY ord
    RETURNING *;
END;
$$;
```

- [ ] **Step 2: Run the migration-014 tests and confirm GREEN**

Run: `pytest tests/call_bot/repositories/test_migration_014.py -v`
Expected: all tests **PASS** (the session-scoped `_ensure_migrations` fixture applies 014 on first run; `replace_phones` now returns one merged row, the constraint rejects the duplicate insert, and the digit-group invariant holds).

- [ ] **Step 3: Run the DB regression group to confirm no migration ordering / schema breakage**

Run: `pytest tests/call_bot/repositories/ tests/libs/test_migrate.py tests/libs/test_migrate_fresh_db.py -p no:randomly -q`
Expected: PASS (including `test_migration_012`, `test_migration_013`, `test_contact_phone_repo`, the fresh-DB migration test — 014 applies cleanly on top of 001–013 and on an empty DB).

- [ ] **Step 4: Commit (tests + migration together)**

```bash
git add db/migrations/call_bot/014_contact_phones_unique.sql tests/call_bot/repositories/test_migration_014.py
git commit -m "fix(contact-phones): de-dup phones by digits (migration 014)

One number (keyed on its digits) now appears at most once per contact:
cleanup of existing dups + digit-keyed UNIQUE index + digit de-dup inside
the sole writer replace_contact_phones. Fixes cards showing a number 2-3x.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 3: Drift-lock the single-write-path invariant

The fix relies on `replace_contact_phones` being the ONLY place production code writes phones. Lock it so a future direct `INSERT` (which would bypass the digit de-dup) is caught.

**Files:**
- Test: `tests/call_bot/repositories/test_phone_write_path_drift.py`

- [ ] **Step 1: Write the drift-lock test**

```python
"""Drift-lock: production Python never writes contact_phones directly.

Every phone write MUST funnel through the RPC call_bot.replace_contact_phones,
which de-dups by digits. A direct `INSERT INTO call_bot.contact_phones` in
non-test Python would bypass that guarantee (and the UNIQUE index would then
turn a duplicate array into a hard card-save failure). This test fails if such
a write appears outside tests.
"""

from __future__ import annotations

import re
from pathlib import Path

# live table only — *_trash inserts (move_to_trash) are a separate, allowed path
_INSERT = re.compile(r"INSERT\s+INTO\s+call_bot\.contact_phones\b(?!_trash)")
_ROOTS = ("call_bot", "potential", "libs")


def _python_sources() -> list[Path]:
    repo = Path(__file__).resolve().parents[3]
    files: list[Path] = []
    for root in _ROOTS:
        files.extend((repo / root).rglob("*.py"))
    return files


def test_no_direct_insert_into_contact_phones() -> None:
    offenders = [
        str(path)
        for path in _python_sources()
        if _INSERT.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        "Direct INSERT INTO call_bot.contact_phones found — all phone writes "
        "must go through replace_contact_phones (digit de-dup): " + ", ".join(offenders)
    )
```

- [ ] **Step 2: Run the drift-lock test**

Run: `pytest tests/call_bot/repositories/test_phone_write_path_drift.py -v`
Expected: PASS (only `db/migrations/*.sql` and `tests/` contain the literal INSERT; no `.py` under `call_bot/`, `potential/`, `libs/` does).

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/repositories/test_phone_write_path_drift.py
git commit -m "test(contact-phones): drift-lock single phone-write path

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 4: Spec sync (FINAL Execute task) + full regression

Update the SYSTEM spec to record the new uniqueness guarantee. No manager-facing behaviour changed (the number simply no longer appears twice), so there is NO flat manager spec pair to write — `system/contact-phones.md` only.

**Files:**
- Modify: `docs/call/system/contact-phones.md`

- [ ] **Step 1: Add the "Uniqueness" rule under `## Rules`**

In `docs/call/system/contact-phones.md`, after the `## Rules` bullet list (the line `- country_code is ISO 3166 alpha-2 ...`), add:

```markdown
- **Uniqueness — one number (by DIGITS) per contact.** Enforced two ways (migration `014_contact_phones_unique.sql`): a UNIQUE index `uq_contact_phones_contact_digits` on `(contact_id, (regexp_replace(phone,'\D','','g')))`, and digit de-dup inside the sole writer `replace_contact_phones` (merges array entries sharing the same digits before insert: OR the booleans `is_primary`/`has_telegram`/`has_whatsapp`, keep the first non-null `telegram_username`, keep the first-seen phone text + country, preserve input order). The key is DIGITS, not raw text, because storage is mixed-format (`+998…` from the form, `998…` from ad-intake) — so `+998…` and `998…` count as the same number. De-dup happens BEFORE insert, so the constraint is never reached on the production path; a card save never fails on a duplicate array.
```

- [ ] **Step 2: Add the index to the `## Indexes` list**

After the `idx_contact_phones_phone` bullet, add:

```markdown
- `uq_contact_phones_contact_digits` UNIQUE on `(contact_id, (regexp_replace(phone,'\D','','g')))` (migration 014) — one number per contact, digit-keyed (format-agnostic).
```

- [ ] **Step 3: Add a migration-history note**

After the migration-012 paragraph under `## Trash (append-only)` (or under `## Migration history`), add:

```markdown
Migration 014 (`014_contact_phones_unique.sql`, shipped) made "one number per contact" a guarantee: it cleaned existing duplicate rows (digit-group merge), added the digit-keyed UNIQUE index `uq_contact_phones_contact_digits`, and re-created `replace_contact_phones` to de-dup its input array by digits before insert. Fixed cards showing the same number 2–3 times (the form let a manager add the same number as a second entry to tick a messenger flag; nothing merged them). Idempotent (`CREATE UNIQUE INDEX IF NOT EXISTS` + `CREATE OR REPLACE`).
```

- [ ] **Step 4: Verify the docs drift-locks still pass**

Run: `pytest tests/libs/docs/ -v`
Expected: PASS (the edits are in `system/` — the flat-clean drift-lock exempts `system/`; no Cyrillic was added outside any RU/UZ table, and the additions are English technical prose).

- [ ] **Step 5: Run the full default test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (no regressions across обзвон, libs, and Потенциальные — the latter only renders phones and is unaffected).

- [ ] **Step 6: Commit**

```bash
git add docs/call/system/contact-phones.md
git commit -m "docs(contact-phones): system spec — digit-keyed uniqueness rule

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Self-review

**Spec coverage (design §3):**
- §3.1(a) cleanup → Task 2 migration §(a) + `TestCleanupLogic` + `TestPostMigrationInvariant`. ✓
- §3.1(b) digit-keyed UNIQUE index → Task 2 migration §(b) + `TestUniqueConstraint`. ✓
- §3.1(c) RPC digit de-dup → Task 2 migration §(c) + `TestRpcDedup` (merge, order, mixed-format). ✓
- §2.1 digits-not-raw-text key → `test_mixed_format_same_digits_merge` + `test_direct_duplicate_insert_raises` (mixed-format). ✓
- §2.2 single write path → Task 3 drift-lock. ✓
- §4 "what does NOT break" → Task 2 Step 3 (DB regression: migration 012/013, repo, fresh-DB) + Task 4 Step 5 (full scope incl. Потенциальные render). ✓ (max-5 trigger and trash inserts unaffected — no schema change to those.)
- §3.2 render dedup / §3.3 frontend → explicitly deferred (see "Deferred / out of scope"); confirm with user.
- §5 test plan (RPC unit, format-merge, constraint, cleanup, drift-lock) → all present. ✓
- §6 spec sync → Task 4. ✓

**Placeholder scan:** none — every step has the exact SQL / test code / doc text / command + expected output.

**Type/name consistency:** `replace_contact_phones`, `uq_contact_phones_contact_digits`, `regexp_replace(phone,'\D','','g')`, `_ensure_migrations`, `_with_clean_db`, `create_test_contact_pg`, `ContactPhoneRepository.replace_phones` — used identically across tasks and match the existing codebase (verified against `test_migration_013.py`, `test_contact_phone_repo.py`, `001_init.sql`).

**Note on test escaping:** in the Python test strings the regex is written `'\\D'` (Python escapes the backslash); in the `.sql` migration file it is written `'\D'` (SQL/plpgsql takes the backslash literally). Both yield the same Postgres regex `\D`. This is intentional, not a typo.
