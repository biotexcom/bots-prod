# Phase AD3 — top-of-batch priority + 📱 badge + archive-history block — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Run in the project venv; DB tests need local Postgres via `.env.test` (`ENV=test`). Default test scope: `pytest tests/call_bot/ tests/libs/ tests/potential/`.

**Goal:** A fresh ad lead appears at the TOP of the assigned manager's обзвон batch with a 📱 Telegram badge the first time she is shown; after her first real call she becomes an ordinary numbered contact; and the обзвон card shows an archive-history block when her phone matches archived records.

**Architecture:** call_bot-only (plus the already-shipped `libs/common/ad_sources.py`). One marker — `contacts.ad_first_called_at` (column added by AD2 migration 007) — drives both priority and badge. It is set ONCE in the single call chokepoint (`mark_called` + `mark_called_batch`) via `COALESCE`. Batch build is two-step (priority-pick fresh ad leads, then normal keyset fill); the keyset cursor is taken from the normal portion only via a new `BatchResult`. The badge uses Telegram's native `icon_custom_emoji_id` field on `InlineKeyboardButton`. The archive block is one concurrent indexed query added to the existing `TaskGroup` in `TraineeCardService.get_card_data`.

**Tech Stack:** Python 3.13, asyncpg + Postgres (`call_bot` schema), aiogram **3.27.0** (native `style` + `icon_custom_emoji_id` on `InlineKeyboardButton`, Bot API 9.4), Redis (`RedisTraineeSession` hash), Dishka DI, structlog, pytest-asyncio (xdist `--dist loadgroup`), MockTelegramBot.

---

## File map

| File | Action | Responsibility |
|---|---|---|
| `libs/models/contact.py` | Modify | Add `source` + `ad_first_called_at` fields to `Contact` |
| `db/migrations/call_bot/009_ad_first_called_at_on_mark.sql` | Create | `CREATE OR REPLACE mark_called_batch` with `ad_first_called_at = COALESCE(...)` |
| `call_bot/repositories/contact_repo.py` | Modify | `mark_called` inline UPDATE adds COALESCE + first-touch log; add `assign_priority_batch` |
| `db/migrations/call_bot/010_assign_priority_batch.sql` | Create | New `assign_priority_batch(p_telegram_id, p_count, p_sources)` SQL fn |
| `db/migrations/call_bot/011_trash_phone_index.sql` | Create | `idx_contact_phones_trash_phone` on `contact_phones_trash(phone)` |
| `call_bot/models/batch_result.py` | Create | `BatchResult(contacts, cursor)` frozen dataclass |
| `call_bot/services/batch_service.py` | Modify | Two-step build; `resume_batch` floats fresh ad leads; return `BatchResult` |
| `call_bot/repositories/protocols.py` | Modify | Add `assign_priority_batch` + archive reader signatures |
| `call_bot/features/trainee/handlers/start.py` | Modify | Read `BatchResult.cursor`; persist + pass fresh-ad set |
| `call_bot/features/trainee/handlers/batch.py` | Modify | Same for the batch handlers |
| `call_bot/repositories/redis_session.py` | Modify | `batch_ad_fresh` hash field (save/get) |
| `call_bot/features/trainee/render_batch.py` | Modify | 📱 badge + skip-number logic in `build_batch_keyboard`; thread `fresh_ad_ids` |
| `call_bot/services/tab_render_coordinator.py` | Modify | Pass `fresh_ad_ids` on tab-switch batch render |
| `call_bot/models/archive_history.py` | Create | `ArchiveHistory(reason, archived_at, count)` frozen dataclass |
| `call_bot/repositories/contact_phone_repo.py` | Modify | `get_archive_history_by_contact(contact_id)` |
| `call_bot/features/trainee/templates/archive.py` | Create/Overwrite | RU/UZ `ArchiveHistoryTemplates.archive_block` (replaces empty stub) |
| `call_bot/features/trainee/templates/call_history.py` | Delete | Untracked stray scratch stub, unrelated to AD3 |
| `call_bot/features/trainee/render_card_trash.py` | Create | `render_trash_block(archive)` — reason→label map + «архив» fallback |
| `call_bot/models/card_data.py` | Modify | Add `archive: ArchiveHistory \| None` |
| `call_bot/services/trainee_card_service.py` | Modify | 5th concurrent TaskGroup task → archive |
| `call_bot/features/trainee/render_card.py` | Modify | Append archive block in `build_card_content` |
| `tests/mock_server/tests/test_custom_emoji_button.py` | Create | Mock-feature test: `icon_custom_emoji_id` accepted |
| `tests/call_bot/...` | Create/Modify | Unit + repo + handler-integration + E2E (per task) |
| `docs/ad_telegram/ad-intake.md` | Modify | Spec-sync: manager-facing RU/UZ section (final task) |
| `.claude/rules/development-plan.md` | Modify | Delete the finished AD3 backlog row (final task; only permitted edit) |

### Verified scaffolding state (planning, 2026-05-30)
- The trainee templates are a **package** `call_bot/features/trainee/templates/` (`batch_list.py`, `contact_card.py`, `disposition.py`, `__init__.py`) — NOT a single `templates.py`.
- `templates/archive.py` and `templates/call_history.py` exist as **untracked, unreferenced, incomplete** scratch (not in `__init__.py`, no imports). `render_card_trash.py`, `render_card_history.py`, `models/archive_history.py` do **not** exist. Plan creates/overwrites `archive.py`, deletes `call_history.py`, builds the rest fresh.
- aiogram is **3.27.0**; `InlineKeyboardButton.model_fields` confirmed to contain BOTH `style` and `icon_custom_emoji_id` (native). `libs/telegram/colored_button.py::styled_button` already passes native `style=`.
- `trash_reason` is stored as the raw disposition **value** string (`disposition_service.py:57 trash_reason=disposition`) or `"dead_number"` (`call_service.py:110`). `TRASH_DISPOSITIONS = {wrong_number, not_exists, wrong_gender, rejected}` (verified). `DispositionTemplates.selected_text(value)` (templates/disposition.py:85) maps a disposition value to its short bilingual label, returning the input unchanged for unknown values. There is **no** `DispositionTemplates.trash_reason()` method.
- Trash columns are `contacts_trash.trashed_at` + `contacts_trash.trash_reason` (the design's `archived_at` name is wrong).
- The keyset cursor is computed in the handlers (`contacts[-1].id` at `start.py:150`, `batch.py:120`, `batch.py:164`), NOT in `batch_service`.

---

## Read before executing — skill audit trail (MANDATORY)

Skills **READ** in main context for this plan:
- `superpowers:writing-plans` — this step (plan authoring).
- `~/.claude/skills/postgres-patterns/SKILL.md` — migrations 009–011 (`CREATE OR REPLACE` fns, `FOR UPDATE SKIP LOCKED` priority pick, B-tree index, `COALESCE`-once idempotency), asyncpg repo queries, window-function `COUNT(*) OVER()`, `xdist_group` DB-test fixtures. Phase writes 3 migrations + repo SQL + repo DB tests.
- `~/.claude/skills/async-python-patterns/SKILL.md` — adding a 5th concurrent task to the existing `asyncio.TaskGroup` in `get_card_data` so card wall-clock stays `max(...)`, not `sum(...)`; no fire-and-forget for data the card needs synchronously.
- `~/.claude/skills/telegram-features/SKILL.md` — §"Colored button (Bot API 9.4+, aiogram 3.25.0+)" (line 307): `style` and `icon_custom_emoji_id` are native first-class fields on `InlineKeyboardButton` (installed 3.27.0, verified), orthogonal to the single action field; `text` still required (Premium-lapse fallback); requires owner Premium; invalid emoji id → whole keyboard rejected. The phase adds the 📱 badge to batch buttons.
- `.claude/rules/testing.md` (authoritative project mirror of `python-testing-strategies` + `test-quality`, loaded every session) — repo tests carry `pytestmark = pytest.mark.xdist_group("call_bot_db")`; E2E via `e2e_bot` with module-level `xdist_group`/`loop_scope`/`timeout`; MockTelegramBot drains renders; mock-parity mandate for any new Telegram button surface.
- `.claude/rules/logging.md` (authoritative project mirror of `structured-logging`, loaded every session) — stable snake_case event names at INFO, PII logged in full, consistent keys (`telegram_id`, `contact_id`).

Skills **SKIPPED** with proof:
- `python-design-patterns` — no new class hierarchies/abstractions; `BatchResult`/`ArchiveHistory` are trivial frozen dataclasses; services/repos already exist.
- `python-performance` — perf concerns are fully covered by `postgres-patterns` (new index) + `async-python-patterns` (concurrent TaskGroup task); no new in-memory data-structure or algorithm choices.
- `python-layered-architecture` — every change follows existing layer placement (migration → repo → service → handler → render); no new boundary.
- `python-idioms` — no idiom-heavy new logic; small conventional edits matching surrounding code.
- `error-handling-patterns` — no new `try/except`/`raise` paths; only addition is the «архив» value-default fallback. Governed by `.claude/rules/error-handling.md` (in context).
- `fastapi-patterns` — no API routes added or changed (AD2 owns intake; the Unitalk webhook is untouched).
- `docker-patterns` / `docker-networking-images` — no Dockerfile/compose/volume changes.
- `redis-patterns` — one hash field added via the existing `RedisTraineeSession` pattern; no new Redis data-structure, connection, or retry design.

---

### Task 1: Add `source` + `ad_first_called_at` to the Contact model

**Files:**
- Modify: `libs/models/contact.py`
- Test: `tests/libs/models/test_contact_ad_fields.py`

- [ ] **Step 1: Write the failing test**

Create `tests/libs/models/test_contact_ad_fields.py`:

```python
"""Contact gains AD3 ad-origin + first-call marker fields."""

from datetime import UTC, datetime

from libs.models.contact import Contact


def _base() -> dict[str, object]:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return {"id": 1, "created_at": now, "updated_at": now}


def test_ad_fields_default_none() -> None:
    contact = Contact.model_validate(_base())
    assert contact.source is None
    assert contact.ad_first_called_at is None


def test_ad_fields_populate_from_row() -> None:
    called = datetime(2026, 5, 30, 12, 0, tzinfo=UTC)
    contact = Contact.model_validate(
        {**_base(), "source": "telegram_ad", "ad_first_called_at": called}
    )
    assert contact.source == "telegram_ad"
    assert contact.ad_first_called_at == called
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/libs/models/test_contact_ad_fields.py -v`
Expected: FAIL — `AttributeError: 'Contact' object has no attribute 'source'`.

- [ ] **Step 3: Add the fields**

In `libs/models/contact.py`, the current last field is `program_type: str | None = None`. Replace it with:

```python
    program_type: str | None = None
    source: str | None = None
    ad_first_called_at: datetime | None = None
```

(`datetime` is already imported at the top of the file.)

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/libs/models/test_contact_ad_fields.py -v`
Expected: PASS (both tests).

- [ ] **Step 5: Commit**

```bash
git add libs/models/contact.py tests/libs/models/test_contact_ad_fields.py
git commit -m "feat(ad): Contact gains source + ad_first_called_at fields (AD3)"
```

---

### Task 2: `ad_first_called_at` lifecycle — set once in the call chokepoint

`mark_called` is a Python inline UPDATE in `contact_repo.py`; `mark_called_batch` is a SQL function in `001_init.sql`. Both must set the marker via `COALESCE` so it is written on the first real call and never overwritten. System errors (`NOMONEY`/`BUSYOUT`) are excluded upstream (`call_end.py:129`, `reconcile` via `SYSTEM_ERRORS`), so they never burn the first touch.

**Files:**
- Create: `db/migrations/call_bot/009_ad_first_called_at_on_mark.sql`
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/call_bot/repositories/test_mark_called_ad_first.py`

- [ ] **Step 1: Write the failing repo test**

Create `tests/call_bot/repositories/test_mark_called_ad_first.py`:

```python
"""ad_first_called_at is set once on the first real call, never overwritten."""

import pytest

from call_bot.repositories.contact_repo import ContactRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def _new_ad_contact(pool) -> int:
    return await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source) "
        "VALUES ('Ad', 'assigned', 'telegram_ad') RETURNING id"
    )


async def test_mark_called_sets_ad_first_called_at_once(pool) -> None:
    repo = ContactRepository(pool)
    contact_id = await _new_ad_contact(pool)

    await repo.mark_called(contact_id, "NOANSWER", cause=16)
    first = await pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert first is not None

    await repo.mark_called(contact_id, "ANSWER", cause=16)
    second = await pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert second == first  # COALESCE: not overwritten


async def test_mark_called_batch_sets_ad_first_called_at(pool) -> None:
    repo = ContactRepository(pool)
    contact_id = await _new_ad_contact(pool)

    await repo.mark_called_batch([(contact_id, "NOANSWER", 16)])
    val = await pool.fetchval(
        "SELECT ad_first_called_at FROM call_bot.contacts WHERE id = $1", contact_id
    )
    assert val is not None
```

> **Verify first:** the repo-test pool fixture name in `tests/call_bot/repositories/conftest.py` (it may be `pool` or `db_pool`). Use the real name in all repo tests below.

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/repositories/test_mark_called_ad_first.py -v`
Expected: FAIL — `assert None is not None`.

- [ ] **Step 3: Create migration 009 (mark_called_batch)**

> Before writing, open `db/migrations/call_bot/001_init.sql` lines ~237–268 and copy the CURRENT `mark_called_batch` body verbatim; add only the `ad_first_called_at = COALESCE(...)` line to each branch. The body below mirrors 001 — preserve any column 001 has that this omits.

Create `db/migrations/call_bot/009_ad_first_called_at_on_mark.sql`:

```sql
-- 009: set ad_first_called_at on the FIRST real call (AD3).
-- COALESCE => written once, never overwritten on later calls; idempotent
-- against duplicate webhooks. mark_called (the live-webhook path) is an inline
-- UPDATE in contact_repo.py and gets the same COALESCE there. System errors
-- (NOMONEY/BUSYOUT) never reach this function (excluded upstream), so they
-- never burn the first touch.
SET search_path = call_bot, public;

CREATE OR REPLACE FUNCTION call_bot.mark_called_batch(
    p_ids bigint[],
    p_statuses text[],
    p_causes integer[] DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF array_length(p_ids, 1) IS DISTINCT FROM array_length(p_statuses, 1) THEN
        RAISE EXCEPTION 'p_ids and p_statuses must have the same length';
    END IF;

    IF p_causes IS NOT NULL THEN
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status,
            last_call_cause = v.cause,
            ad_first_called_at = COALESCE(c.ad_first_called_at, now())
        FROM unnest(p_ids, p_statuses, p_causes) AS v(id, status, cause)
        WHERE c.id = v.id;
    ELSE
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status,
            ad_first_called_at = COALESCE(c.ad_first_called_at, now())
        FROM unnest(p_ids, p_statuses) AS v(id, status)
        WHERE c.id = v.id;
    END IF;
END;
$$;
```

- [ ] **Step 4: Add COALESCE + first-touch log to the inline `mark_called`**

In `call_bot/repositories/contact_repo.py`, replace the `mark_called` method body:

```python
    async def mark_called(
        self,
        contact_id: int,
        last_call_status: str,
        *,
        cause: int | None = None,
    ) -> None:
        row = await self._pool.fetchrow(
            """UPDATE call_bot.contacts AS c
               SET status = 'called',
                   last_call_status = $1,
                   last_call_cause = $2,
                   ad_first_called_at = COALESCE(c.ad_first_called_at, now())
               WHERE c.id = $3
               RETURNING (c.ad_first_called_at = now()) AS first_touch, c.source""",
            last_call_status,
            cause,
            contact_id,
        )
        if row is not None and row["first_touch"] and is_ad_source(row["source"]):
            logger.info("ad_first_call_recorded", contact_id=contact_id)
        logger.debug(
            "contact_marked_called",
            contact_id=contact_id,
            status=last_call_status,
            cause=cause,
        )
```

Add near the top of `contact_repo.py`:

```python
from libs.common.ad_sources import is_ad_source
```

> `now()` is the transaction start time; on the first call the SET writes exactly `now()`, so `c.ad_first_called_at = now()` (after the UPDATE) is `true`. On any later call COALESCE keeps the earlier value, so the comparison is `false`. Reliable first-touch detection.

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/call_bot/repositories/test_mark_called_ad_first.py -v`
Expected: PASS (both).

- [ ] **Step 6: Commit**

```bash
git add db/migrations/call_bot/009_ad_first_called_at_on_mark.sql call_bot/repositories/contact_repo.py tests/call_bot/repositories/test_mark_called_ad_first.py
git commit -m "feat(ad): set ad_first_called_at once on first real call (AD3)"
```

---

### Task 3: `assign_priority_batch` SQL function + repo wrapper

A SQL function that atomically picks + assigns fresh ad leads (`source = ANY(p_sources) AND ad_first_called_at IS NULL`), with the SAME recycle-eligibility predicate as `assign_batch`, `assigned_to IS NULL`, freshest-first (`id DESC`), `FOR UPDATE SKIP LOCKED`.

**Files:**
- Create: `db/migrations/call_bot/010_assign_priority_batch.sql`
- Modify: `call_bot/repositories/contact_repo.py`, `call_bot/repositories/protocols.py`
- Test: `tests/call_bot/repositories/test_assign_priority_batch.py`

- [ ] **Step 1: Write the failing repo test**

Create `tests/call_bot/repositories/test_assign_priority_batch.py`:

```python
"""assign_priority_batch picks fresh ad leads only, freshest-first."""

import pytest

from call_bot.repositories.contact_repo import ContactRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")

_TG = 700001


async def _insert(pool, *, source=None, called=False, status="new") -> int:
    cid = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source) "
        "VALUES ('C', $1, $2) RETURNING id",
        status,
        source,
    )
    if called:
        await pool.execute(
            "UPDATE call_bot.contacts SET ad_first_called_at = now() WHERE id = $1",
            cid,
        )
    return cid


async def test_picks_only_fresh_ad_leads(pool) -> None:
    repo = ContactRepository(pool)
    fresh = await _insert(pool, source="telegram_ad")
    plain = await _insert(pool, source=None)
    called_ad = await _insert(pool, source="telegram_ad", called=True)

    picked = await repo.assign_priority_batch(_TG, 10)
    ids = {c.id for c in picked}

    assert fresh in ids
    assert plain not in ids
    assert called_ad not in ids
    assert all(c.assigned_to == _TG for c in picked)


async def test_freshest_first(pool) -> None:
    repo = ContactRepository(pool)
    older = await _insert(pool, source="telegram_ad")
    newer = await _insert(pool, source="telegram_ad")

    picked = await repo.assign_priority_batch(_TG, 10)
    ids = [c.id for c in picked if c.id in {older, newer}]
    assert ids == [newer, older]  # freshest (highest id) first
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/repositories/test_assign_priority_batch.py -v`
Expected: FAIL — `AttributeError: ... has no attribute 'assign_priority_batch'`.

- [ ] **Step 3: Create migration 010**

Create `db/migrations/call_bot/010_assign_priority_batch.sql`:

```sql
-- 010: priority pick of FRESH ad leads for the two-step batch build (AD3).
-- Step 1 of the build calls this; step 2 (assign_batch) fills the remainder.
-- Eligibility mirrors assign_batch's recycle predicate (so a recycled ad lead
-- is still grabbed) AND requires assigned_to IS NULL (already-assigned ad leads
-- float via resume_batch instead). Newest interest first (id DESC). FOR UPDATE
-- SKIP LOCKED prevents two trainees grabbing the same lead. Finalized contacts
-- excluded (same NOT EXISTS as assign_batch). p_sources is AD_SOURCES from Python.
SET search_path = call_bot, public;

CREATE OR REPLACE FUNCTION call_bot.assign_priority_batch(
    p_telegram_id bigint,
    p_count integer,
    p_sources text[]
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE source = ANY(p_sources)
          AND ad_first_called_at IS NULL
          AND assigned_to IS NULL
          AND (
              status = 'new'
              OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                  AND disposition_at < now() - interval '3 days')
              OR (disposition IN ('not_talked', 'no_audio')
                  AND disposition_at < now() - interval '1 day')
              OR (status = 'blocked'
                  AND disposition_at < now() - interval '30 days')
              OR (status IN ('hot', 'warm')
                  AND (available_from IS NULL OR available_from <= CURRENT_DATE))
          )
          AND NOT EXISTS (
              SELECT 1 FROM call_bot.candidate_events
              WHERE contact_id = call_bot.contacts.id
                AND event_type IN (
                    'contact_archived',
                    'contact_joined_program',
                    'contact_not_joined_program'
                )
          )
        ORDER BY id DESC
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    )
    UPDATE call_bot.contacts c
    SET status = 'assigned',
        assigned_to = p_telegram_id,
        assigned_at = now(),
        disposition = NULL,
        disposition_at = NULL,
        disposition_by = NULL,
        noanswer_streak = 0,
        last_call_status = NULL,
        available_from = NULL
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;
```

- [ ] **Step 4: Add the `assign_priority_batch` repo wrapper**

In `call_bot/repositories/contact_repo.py`, after `assign_batch`, add:

```python
    async def assign_priority_batch(
        self,
        telegram_id: int,
        count: int,
    ) -> list[Contact]:
        rows = await self._pool.fetch(
            "SELECT * FROM call_bot.assign_priority_batch($1, $2, $3::text[])",
            telegram_id,
            count,
            list(AD_SOURCES),
        )
        logger.info(
            "ad_priority_picked",
            telegram_id=telegram_id,
            count=len(rows),
        )
        return [Contact.model_validate(dict(r)) for r in rows]
```

Merge the import added in Task 2 into a single line near the top of `contact_repo.py`:

```python
from libs.common.ad_sources import AD_SOURCES, is_ad_source
```

- [ ] **Step 5: Add to the `ContactBatchReader` Protocol**

In `call_bot/repositories/protocols.py`, find the Protocol that declares `assign_batch` (`ContactBatchReader`) and add:

```python
    async def assign_priority_batch(
        self, telegram_id: int, count: int
    ) -> list[Contact]: ...
```

- [ ] **Step 6: Run the test to verify it passes**

Run: `pytest tests/call_bot/repositories/test_assign_priority_batch.py -v`
Expected: PASS (both).

- [ ] **Step 7: Commit**

```bash
git add db/migrations/call_bot/010_assign_priority_batch.sql call_bot/repositories/contact_repo.py call_bot/repositories/protocols.py tests/call_bot/repositories/test_assign_priority_batch.py
git commit -m "feat(ad): assign_priority_batch picks fresh ad leads first (AD3)"
```

---

### Task 4: `BatchResult` + two-step build in `BatchService`

`BatchResult(contacts, cursor)` lets the service own the rule "cursor = max id of the normal portion only" (never a prepended high-id ad lead).

**Files:**
- Create: `call_bot/models/batch_result.py`
- Modify: `call_bot/services/batch_service.py`
- Test: `tests/call_bot/services/test_batch_two_step.py`

- [ ] **Step 1: Create the `BatchResult` model**

Create `call_bot/models/batch_result.py`:

```python
"""BatchResult — contacts plus the keyset cursor for the next batch."""

from dataclasses import dataclass

from call_bot.models.contact import Contact


@dataclass(frozen=True, slots=True)
class BatchResult:
    """A built batch and the cursor to persist.

    cursor is the max id of the NORMAL (keyset-filled) portion, NEVER a
    prepended high-id ad lead — otherwise the next batch would skip everyone
    between the old cursor and the ad lead's id.
    """

    contacts: list[Contact]
    cursor: int
```

- [ ] **Step 2: Write the failing service test**

Create `tests/call_bot/services/test_batch_two_step.py`:

```python
"""Two-step build: ad leads on top, cursor from the normal portion only."""

from datetime import UTC, datetime

import pytest

from call_bot.models.batch_result import BatchResult
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _contact(cid: int, *, ad: bool = False) -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate(
        {"id": cid, "created_at": now, "updated_at": now,
         "source": "telegram_ad" if ad else None}
    )


class _Reader:
    def __init__(self, priority, normal):
        self._priority = priority
        self._normal = normal

    async def assign_priority_batch(self, tg, count):
        return self._priority

    async def assign_batch(self, tg, count, after_id=0):
        return self._normal


@pytest.fixture
def service_factory():
    def make(priority, normal):
        svc = BatchService.__new__(BatchService)
        svc._reader = _Reader(priority, normal)  # type: ignore[attr-defined]
        return svc
    return make


async def test_ad_leads_prepended_cursor_from_normal(service_factory) -> None:
    priority = [_contact(999, ad=True)]
    normal = [_contact(10), _contact(11), _contact(12)]
    svc = service_factory(priority, normal)

    result: BatchResult = await svc.build_priority_batch(tg=1, after_id=5)

    assert [c.id for c in result.contacts] == [999, 10, 11, 12]
    assert result.cursor == 12  # normal max, NOT 999


async def test_no_ad_leads_plain_batch(service_factory) -> None:
    svc = service_factory([], [_contact(10), _contact(11)])
    result = await svc.build_priority_batch(tg=1, after_id=5)
    assert [c.id for c in result.contacts] == [10, 11]
    assert result.cursor == 11


async def test_ad_only_batch_keeps_prior_cursor(service_factory) -> None:
    svc = service_factory([_contact(999, ad=True)], [])
    result = await svc.build_priority_batch(tg=1, after_id=5)
    assert [c.id for c in result.contacts] == [999]
    assert result.cursor == 5  # prior cursor preserved
```

- [ ] **Step 3: Run it to verify it fails**

Run: `pytest tests/call_bot/services/test_batch_two_step.py -v`
Expected: FAIL — `AttributeError: 'BatchService' object has no attribute 'build_priority_batch'`.

- [ ] **Step 4: Implement the two-step build + return `BatchResult`**

In `call_bot/services/batch_service.py`, add imports at the top:

```python
from call_bot.models.batch_result import BatchResult
from libs.common.ad_sources import is_ad_source
```

Add the core builder (after `get_batch`):

```python
    async def build_priority_batch(
        self,
        tg: int,
        after_id: int,
    ) -> BatchResult:
        """Two-step build: prepend fresh ad leads, keyset-fill the rest.

        cursor = max id of the NORMAL portion only (never a prepended ad lead).
        With no normal fill, the prior cursor (after_id) is preserved.
        """
        priority = await self._reader.assign_priority_batch(tg, BATCH_SIZE)
        remaining = BATCH_SIZE - len(priority)
        normal: list[Contact] = []
        if remaining > 0:
            normal = await self._reader.assign_batch(tg, remaining, after_id)
        cursor = max((c.id for c in normal), default=after_id)
        return BatchResult(contacts=priority + normal, cursor=cursor)
```

Replace `get_batch` to delegate to the builder and return `BatchResult` (keep wrap-around + exhaustion):

```python
    async def get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult:
        """Atomically assign a batch (ad-priority first). Wraps around at end."""
        after_id = 0 if last_contact_id is None else last_contact_id
        result = await self.build_priority_batch(telegram_id, after_id)
        if not result.contacts and last_contact_id:
            result = await self.build_priority_batch(telegram_id, 0)
        if not result.contacts:
            logger.warning("batch_exhausted", telegram_id=telegram_id)
            raise BatchExhaustedError
        logger.info(
            "batch_delivered",
            telegram_id=telegram_id,
            count=len(result.contacts),
            after_id=after_id,
        )
        return result
```

Update the annotations of `load_batch` and `release_and_get_batch` to `-> BatchResult` (their bodies already return whatever `get_batch`/`resume_batch` return; `resume_batch` becomes `BatchResult | None` in Task 5):

```python
    async def load_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult:
```

```python
    async def release_and_get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult:
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `pytest tests/call_bot/services/test_batch_two_step.py -v`
Expected: PASS (all three).

- [ ] **Step 6: Commit**

```bash
git add call_bot/models/batch_result.py call_bot/services/batch_service.py tests/call_bot/services/test_batch_two_step.py
git commit -m "feat(ad): two-step priority batch build returning BatchResult (AD3)"
```

---

### Task 5: `resume_batch` floats fresh ad leads to the top

**Files:**
- Modify: `call_bot/services/batch_service.py`
- Test: `tests/call_bot/services/test_resume_batch_floats_ad.py`

- [ ] **Step 1: Write the failing test**

Create `tests/call_bot/services/test_resume_batch_floats_ad.py`:

```python
"""resume_batch floats fresh ad leads to the top; cursor from normal only."""

from datetime import UTC, datetime

import pytest

from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _c(cid: int, *, ad: bool = False) -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate(
        {"id": cid, "created_at": now, "updated_at": now,
         "source": "telegram_ad" if ad else None}
    )


class _Fetcher:
    def __init__(self, assigned): self._a = assigned
    async def get_assigned_contacts(self, tg): return self._a


class _Reader:
    async def assign_priority_batch(self, tg, count): return []
    async def assign_batch(self, tg, count, after_id=0): return []


@pytest.fixture
def svc_factory():
    def make(assigned):
        svc = BatchService.__new__(BatchService)
        svc._assignment_fetcher = _Fetcher(assigned)  # type: ignore[attr-defined]
        svc._reader = _Reader()  # type: ignore[attr-defined]
        return svc
    return make


async def test_fresh_ad_floats_to_top(svc_factory) -> None:
    svc = svc_factory([_c(10), _c(11), _c(999, ad=True)])
    result = await svc.resume_batch(1)
    assert result is not None
    assert [c.id for c in result.contacts] == [999, 10, 11]
    assert result.cursor == 11  # normal max, not the floated ad lead


async def test_none_when_no_assigned(svc_factory) -> None:
    svc = svc_factory([])
    assert await svc.resume_batch(1) is None
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/services/test_resume_batch_floats_ad.py -v`
Expected: FAIL — `resume_batch` returns a `list`/`None`; `result.contacts` raises `AttributeError`.

- [ ] **Step 3: Rewrite `resume_batch`**

In `call_bot/services/batch_service.py`, replace `resume_batch`:

```python
    async def resume_batch(self, telegram_id: int) -> BatchResult | None:
        """Resume a returning trainee's assigned batch.

        Fresh ad leads (source in AD_SOURCES, not yet called) float to the top;
        the rest keep id order. Tops up to BATCH_SIZE. cursor is the max id of
        the NORMAL portion (existing non-fresh-ad assigned + top-up), never a
        floated fresh ad lead.
        """
        existing = await self._assignment_fetcher.get_assigned_contacts(telegram_id)
        if not existing:
            return None

        def _is_fresh_ad(c: Contact) -> bool:
            return is_ad_source(c.source) and c.ad_first_called_at is None

        fresh_ad = [c for c in existing if _is_fresh_ad(c)]
        rest = [c for c in existing if not _is_fresh_ad(c)]
        ordered = fresh_ad + rest

        need = BATCH_SIZE - len(ordered)
        added: list[Contact] = []
        if need > 0:
            last_id = max((c.id for c in rest), default=0)
            added = await self._reader.assign_batch(telegram_id, need, last_id)
            if not added and last_id:
                added = await self._reader.assign_batch(telegram_id, need, 0)

        normal_ids = [c.id for c in rest] + [c.id for c in added]
        cursor = max(normal_ids, default=0)
        logger.info(
            "batch_resumed",
            telegram_id=telegram_id,
            existing=len(existing),
            added=len(added),
            fresh_ad=len(fresh_ad),
        )
        return BatchResult(contacts=ordered + added, cursor=cursor)
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/call_bot/services/test_resume_batch_floats_ad.py -v`
Expected: PASS (both).

- [ ] **Step 5: Run the batch-service suite for regressions**

Run: `pytest tests/call_bot/services/ -v -k batch`
Expected: PASS. Any pre-existing test asserting the old `list[Contact]` return from `get_batch`/`resume_batch`/`load_batch` will FAIL — update those to read `.contacts`/`.cursor` (same behaviour, new return type). Fix them here.

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/batch_service.py tests/call_bot/services/
git commit -m "feat(ad): resume_batch floats fresh ad leads to top (AD3)"
```

---

### Task 6: Persist the fresh-ad id set in the Redis session

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Test: `tests/call_bot/repositories/test_session_ad_fresh.py`

- [ ] **Step 1: Write the failing test**

Create `tests/call_bot/repositories/test_session_ad_fresh.py`:

```python
"""RedisTraineeSession stores/reads the fresh-ad id set."""

import fakeredis.aioredis

from call_bot.repositories.redis_session import RedisTraineeSession


async def test_save_and_get_batch_ad_fresh() -> None:
    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    session = RedisTraineeSession(redis)

    await session.save_batch_ad_fresh(1, [10, 999])
    assert await session.get_batch_ad_fresh(1) == {10, 999}


async def test_get_batch_ad_fresh_empty() -> None:
    redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    session = RedisTraineeSession(redis)
    assert await session.get_batch_ad_fresh(2) == set()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/repositories/test_session_ad_fresh.py -v`
Expected: FAIL — `AttributeError: ... has no attribute 'save_batch_ad_fresh'`.

- [ ] **Step 3: Add the methods**

In `call_bot/repositories/redis_session.py`, add after `get_batch` (≈ line 103):

```python
    async def save_batch_ad_fresh(
        self, telegram_id: int, fresh_ids: list[int]
    ) -> None:
        """Persist the set of fresh-ad contact ids in the current batch (AD3)."""
        await self._redis.hset(  # type: ignore[misc]
            self._key(telegram_id), "batch_ad_fresh", json.dumps(fresh_ids)
        )

    async def get_batch_ad_fresh(self, telegram_id: int) -> set[int]:
        raw: str | None = await self._redis.hget(  # type: ignore[misc]
            self._key(telegram_id), "batch_ad_fresh"
        )
        if raw is None:
            return set()
        return set(json.loads(raw))
```

(`json` is already imported.) In `clear_batch`, also drop the stale field — change its body to:

```python
        await self._redis.hdel(self._key(telegram_id), "batch", "batch_ad_fresh")  # type: ignore[misc]
```

(`reset()` already `unlink`s the whole key.)

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/call_bot/repositories/test_session_ad_fresh.py -v`
Expected: PASS (both).

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/call_bot/repositories/test_session_ad_fresh.py
git commit -m "feat(ad): persist fresh-ad id set in trainee session (AD3)"
```

---

### Task 7: 📱 badge in `build_batch_keyboard`

Fresh ad leads → custom-emoji button (no number); everyone else → number `1,2,3…` in their own sequence. Badge shows only when `id ∈ fresh set AND not yet processed this session` (reuses existing `_is_processed`).

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py`
- Test: `tests/call_bot/features/trainee/test_badge_keyboard.py`

- [ ] **Step 1: Write the failing test**

Create `tests/call_bot/features/trainee/test_badge_keyboard.py`:

```python
"""Fresh ad leads render the 📱 custom-emoji badge, no number; others numbered."""

from call_bot.features.trainee.render_batch import build_batch_keyboard
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID


def _flatten(kb):
    return [b for row in kb.inline_keyboard for b in row]


def test_fresh_ad_gets_custom_emoji_no_number() -> None:
    kb = build_batch_keyboard(
        [101, 102], {}, all_processed=False, fresh_ad_ids=frozenset({101})
    )
    contacts = [b for b in _flatten(kb) if "contact" in (b.callback_data or "")]
    ad_btn = next(b for b in contacts if "101" in b.callback_data)
    plain_btn = next(b for b in contacts if "102" in b.callback_data)

    assert ad_btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert plain_btn.text == "1"  # numbering counts non-ad only


def test_called_fresh_ad_reverts_to_number() -> None:
    states = {101: ContactState(result=CallResult.ANSWER)}
    kb = build_batch_keyboard(
        [101], states, all_processed=False, fresh_ad_ids=frozenset({101})
    )
    btn = next(b for b in _flatten(kb) if "contact" in (b.callback_data or ""))
    assert btn.icon_custom_emoji_id is None
    assert btn.text == "1"
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_badge_keyboard.py -v`
Expected: FAIL — `build_batch_keyboard()` has no `fresh_ad_ids` parameter.

- [ ] **Step 3: Implement the badge**

In `call_bot/features/trainee/render_batch.py`, add the import:

```python
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID
```

Replace `build_batch_keyboard` (add `fresh_ad_ids`, rebuild the contact-button loop):

```python
def build_batch_keyboard(
    batch: list[int],
    states: dict[int, ContactState],
    all_processed: bool,
    *,
    webapp_url: str = "",
    fresh_ad_ids: frozenset[int] = frozenset(),
) -> InlineKeyboardMarkup:
    """Build inline keyboard for batch list with colored buttons.

    Fresh ad leads (id in fresh_ad_ids AND not yet processed this session) show
    a 📱 custom-emoji icon and NO number; all others are numbered 1,2,3… in
    their own sequence. Colour is unchanged (contact_button_style).
    """
    rows: list[list[InlineKeyboardButton]] = []

    if webapp_url:
        rows.append(
            [
                styled_button(
                    BatchListTemplates.btn_add_contact(),
                    TraineeAction(action="add_contact").pack(),
                    style="primary",
                )
            ]
        )

    buttons: list[InlineKeyboardButton] = []
    number = 0
    for cid in batch:
        state = states.get(cid, _DEFAULT_STATE)
        cd = TraineeAction(action="contact", contact_id=cid).pack()
        if cid in fresh_ad_ids and not _is_processed(state):
            buttons.append(
                InlineKeyboardButton(
                    text="📱",  # required fallback shown if Premium ever lapses
                    callback_data=cd,
                    style=contact_button_style(state),
                    icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
                )
            )
        else:
            number += 1
            buttons.append(
                InlineKeyboardButton(
                    text=str(number),
                    callback_data=cd,
                    style=contact_button_style(state),
                )
            )

    for i in range(0, len(buttons), 5):
        rows.append(buttons[i : i + 5])

    if all_processed:
        rows.append(
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_new_batch(),
                    callback_data=TraineeAction(action="new_batch").pack(),
                )
            ]
        )

    return InlineKeyboardMarkup(inline_keyboard=rows)
```

Thread `fresh_ad_ids` through the wrappers in the same file:

```python
def build_batch_content(
    batch: list[int],
    states: dict[int, ContactState],
    *,
    webapp_url: str = "",
    fresh_ad_ids: frozenset[int] = frozenset(),
) -> tuple[str, InlineKeyboardMarkup]:
    """Pure: assemble (text, inline_kb) for the batch list. Reused everywhere."""
    if not batch:
        return empty_batch_content()
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch, states, flags.all_processed,
        webapp_url=webapp_url, fresh_ad_ids=fresh_ad_ids,
    )
    return text, kb


async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    *,
    webapp_url: str = "",
    fresh_ad_ids: frozenset[int] = frozenset(),
) -> None:
    """Render batch list. Requires pre-fetched data."""
    text, kb = build_batch_content(
        batch, states, webapp_url=webapp_url, fresh_ad_ids=fresh_ad_ids
    )
    await _edit_message(bot, telegram_id, msg_id, text, kb)
```

Add `fresh_ad_ids: frozenset[int] = frozenset()` to `fire_and_forget_batch_render` and pass it into its inner `render_batch_list(...)` call.

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_badge_keyboard.py -v`
Expected: PASS (both).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/test_badge_keyboard.py
git commit -m "feat(ad): 📱 custom-emoji badge for fresh ad leads in batch (AD3)"
```

---

### Task 8: Wire `BatchResult` + fresh-ad set through the handlers

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`, `call_bot/features/trainee/handlers/batch.py`, `call_bot/services/tab_render_coordinator.py`
- Behaviour validated by the E2E in Task 13.

- [ ] **Step 1: Add a fresh-set helper to `batch_service.py`**

So handlers don't duplicate ad-detection, add a static helper in `BatchService`:

```python
    @staticmethod
    def fresh_ad_ids(contacts: list[Contact]) -> list[int]:
        """ids of contacts that are fresh ad leads (ad source, not yet called)."""
        return [
            c.id for c in contacts
            if is_ad_source(c.source) and c.ad_first_called_at is None
        ]
```

- [ ] **Step 2: Update `start.py`**

In `call_bot/features/trainee/handlers/start.py`, replace the block at lines ~138–159 (from `contacts = await batch_service.load_batch(...)` through the `build_batch_keyboard(...)` call) with:

```python
    try:
        result = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        text, kb = empty_batch_content()
        await main_msg.install_main(
            telegram_id,
            content_text=text,
            content_kb=kb,
        )
        logger.info("trainee_started_empty", telegram_id=telegram_id)
        return

    contacts = result.contacts
    batch = [c.id for c in contacts]
    fresh = BatchService.fresh_ad_ids(contacts)
    await trainee_session.save_batch(telegram_id, batch, result.cursor)
    await trainee_session.save_batch_ad_fresh(telegram_id, fresh)
    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags_ = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch,
        states,
        flags_.all_processed,
        webapp_url=settings.call.webapp_url,
        fresh_ad_ids=frozenset(fresh),
    )
```

Add `from call_bot.services.batch_service import BatchService` to the imports (the handler already injects a `batch_service` instance; the static helper is called on the class).

- [ ] **Step 3: Update `batch.py` (`on_new_batch` + `on_refresh_batch`)**

In `call_bot/features/trainee/handlers/batch.py`, add `from call_bot.services.batch_service import BatchService`.

For `on_new_batch`, replace lines ~110–139:

```python
        try:
            result = await batch_service.release_and_get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            callback_answer.text = BatchListTemplates.batch_empty()
            return

        await call_state.reset(telegram_id)
        contacts = result.contacts
        batch = [c.id for c in contacts]
        fresh = BatchService.fresh_ad_ids(contacts)
        await trainee_session.save_batch(telegram_id, batch, result.cursor)
        await trainee_session.save_batch_ad_fresh(telegram_id, fresh)
        logger.info(
            "new_batch_loaded",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=result.cursor,
        )

        main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if main_msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                main_msg_id,
                webapp_url=settings.call.webapp_url,
                fresh_ad_ids=frozenset(fresh),
            )
```

For `on_refresh_batch`, replace lines ~157–177 analogously (it uses `load_batch`):

```python
        try:
            result = await batch_service.load_batch(telegram_id, last_id)
        except BatchExhaustedError:
            callback_answer.text = BatchListTemplates.batch_empty()
            return

        contacts = result.contacts
        batch = [c.id for c in contacts]
        fresh = BatchService.fresh_ad_ids(contacts)
        await trainee_session.save_batch(telegram_id, batch, result.cursor)
        await trainee_session.save_batch_ad_fresh(telegram_id, fresh)

        main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
        if main_msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot,
                telegram_id,
                batch,
                states,
                main_msg_id,
                webapp_url=settings.call.webapp_url,
                fresh_ad_ids=frozenset(fresh),
            )
```

For the existing-batch render site at the top of `batch.py` (≈ lines 46–49, which reads `trainee_session.get_batch` and renders without re-fetching), fetch the persisted set and pass it:

```python
        batch = await trainee_session.get_batch(telegram_id)
        if batch:
            states = await call_state.get_batch_states(telegram_id, batch)
            fresh = await trainee_session.get_batch_ad_fresh(telegram_id)
            # in the existing render_batch_list / build_batch_content call below,
            # add: fresh_ad_ids=frozenset(fresh),
```

Read the surrounding lines and add `fresh_ad_ids=frozenset(fresh)` to whichever render call this branch makes.

- [ ] **Step 4: Update the tab-switch coordinator**

In `call_bot/services/tab_render_coordinator.py` (≈ line 307, `batch = await self._session.get_batch(...)` then `states = ...`), fetch the persisted set and pass it to the batch render:

```python
        batch = await self._session.get_batch(telegram_id)
        states = await self._call_state.get_batch_states(telegram_id, batch)
        fresh = await self._session.get_batch_ad_fresh(telegram_id)
        # add fresh_ad_ids=frozenset(fresh) to the build_batch_content /
        # render_batch_list call that follows.
```

Read the surrounding code and add `fresh_ad_ids=frozenset(fresh)` to its render call.

- [ ] **Step 5: Run the relevant suites for regressions**

Run: `pytest tests/call_bot/ -v -k "start or batch or tab"`
Expected: PASS. Fix any test still asserting the old `list` return or missing the new kwarg.

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py call_bot/features/trainee/handlers/batch.py call_bot/services/tab_render_coordinator.py call_bot/services/batch_service.py
git commit -m "feat(ad): thread BatchResult cursor + fresh-ad badge set through handlers (AD3)"
```

---

### Task 9: Archive-history repo lookup + migration 011 index

One concurrent indexed query, keyed by `contact_id` (self-joins the contact's own live phones to trash) so it is independent inside the card TaskGroup.

**Files:**
- Create: `db/migrations/call_bot/011_trash_phone_index.sql`
- Create: `call_bot/models/archive_history.py`
- Modify: `call_bot/repositories/contact_phone_repo.py`, `call_bot/repositories/protocols.py`
- Test: `tests/call_bot/repositories/test_archive_history.py`

- [ ] **Step 1: Create the `ArchiveHistory` model**

Create `call_bot/models/archive_history.py`:

```python
"""ArchiveHistory — latest archive reason + total count for a phone (AD3)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ArchiveHistory:
    """Newest archive record matching a contact's phone(s), plus total count.

    reason is the RAW stored trash_reason (disposition value or 'dead_number');
    it is mapped to a short bilingual label at render time, NOT here.
    """

    reason: str
    archived_at: datetime
    count: int
```

- [ ] **Step 2: Write the failing repo test**

Create `tests/call_bot/repositories/test_archive_history.py`:

```python
"""get_archive_history_by_contact returns newest reason + true total count."""

import pytest

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def _live_contact_with_phone(pool, phone: str) -> int:
    cid = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('Live','new') RETURNING id"
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        cid,
        phone,
    )
    return cid


async def _trash_record(pool, phone: str, reason: str) -> None:
    tid = await pool.fetchval(
        "INSERT INTO call_bot.contacts_trash (name, trash_reason, trashed_by)"
        " VALUES ('Old', $1, 1) RETURNING id",
        reason,
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones_trash (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        tid,
        phone,
    )


async def test_returns_newest_reason_and_count(pool) -> None:
    repo = ContactPhoneRepository(pool)
    phone = "998901112233"
    cid = await _live_contact_with_phone(pool, phone)
    await _trash_record(pool, phone, "wrong_gender")
    await _trash_record(pool, phone, "rejected")  # newest

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 2
    assert history.reason == "rejected"


async def test_returns_none_when_no_trash(pool) -> None:
    repo = ContactPhoneRepository(pool)
    cid = await _live_contact_with_phone(pool, "998900000000")
    assert await repo.get_archive_history_by_contact(cid) is None
```

> If `contacts_trash` insert fails on a NOT NULL column not provided here (e.g. `trashed_at` has a default, `id` lost its IDENTITY in migration 005 → must be supplied), adjust the seed INSERT: migration 005 dropped IDENTITY on `contacts_trash.id`, so provide an explicit id, e.g. `INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by) VALUES (nextval(pg_get_serial_sequence('call_bot.contacts','id')), ...)` or a literal unique id. Confirm against `001_init.sql`/`005` before running.

- [ ] **Step 3: Run it to verify it fails**

Run: `pytest tests/call_bot/repositories/test_archive_history.py -v`
Expected: FAIL — `AttributeError: ... has no attribute 'get_archive_history_by_contact'`.

- [ ] **Step 4: Create migration 011**

Create `db/migrations/call_bot/011_trash_phone_index.sql`:

```sql
-- 011: index for the AD3 archive-history card lookup (by phone).
-- The card joins this contact's live phones to contact_phones_trash by phone;
-- without this index that join scans the trash phone table on every card open.
SET search_path = call_bot, public;

CREATE INDEX IF NOT EXISTS idx_contact_phones_trash_phone
    ON call_bot.contact_phones_trash (phone);
```

- [ ] **Step 5: Add the repo method**

In `call_bot/repositories/contact_phone_repo.py`, add the import:

```python
from call_bot.models.archive_history import ArchiveHistory
```

Add the method:

```python
    async def get_archive_history_by_contact(
        self, contact_id: int
    ) -> ArchiveHistory | None:
        """Newest archive record matching this contact's phone(s) + total count.

        Self-contained by contact_id so it runs concurrently in the card
        TaskGroup (no dependency on the separately-fetched phones). One indexed
        query: COUNT(*) OVER() gives the true total; LIMIT 1 the newest row.
        """
        row = await self._pool.fetchrow(
            """SELECT ct.trash_reason,
                      ct.trashed_at,
                      count(*) OVER () AS total
               FROM call_bot.contact_phones cp
               JOIN call_bot.contact_phones_trash cpt ON cpt.phone = cp.phone
               JOIN call_bot.contacts_trash ct ON ct.id = cpt.contact_trash_id
               WHERE cp.contact_id = $1
               ORDER BY ct.trashed_at DESC
               LIMIT 1""",
            contact_id,
        )
        if row is None:
            return None
        return ArchiveHistory(
            reason=row["trash_reason"] or "",
            archived_at=row["trashed_at"],
            count=int(row["total"]),
        )
```

- [ ] **Step 6: Add to a Protocol**

In `call_bot/repositories/protocols.py`, add `from call_bot.models.archive_history import ArchiveHistory`, then add to the `ContactPhoneReader` Protocol (the one `TraineeCardService` injects):

```python
    async def get_archive_history_by_contact(
        self, contact_id: int
    ) -> ArchiveHistory | None: ...
```

- [ ] **Step 7: Run the test to verify it passes**

Run: `pytest tests/call_bot/repositories/test_archive_history.py -v`
Expected: PASS (both).

- [ ] **Step 8: Commit**

```bash
git add db/migrations/call_bot/011_trash_phone_index.sql call_bot/models/archive_history.py call_bot/repositories/contact_phone_repo.py call_bot/repositories/protocols.py tests/call_bot/repositories/test_archive_history.py
git commit -m "feat(ad): archive-history lookup by phone + trash index (AD3)"
```

---

### Task 10: Archive-block render — template + reason→label map

**Files:**
- Create/Overwrite: `call_bot/features/trainee/templates/archive.py`
- Delete: `call_bot/features/trainee/templates/call_history.py`
- Create: `call_bot/features/trainee/render_card_trash.py`
- Test: `tests/call_bot/features/trainee/test_render_card_trash.py`

- [ ] **Step 1: Write the failing test**

Create `tests/call_bot/features/trainee/test_render_card_trash.py`:

```python
"""render_trash_block: bilingual archive block, reason label, «архив» fallback."""

from datetime import UTC, datetime

from call_bot.features.trainee.render_card_trash import render_trash_block
from call_bot.models.archive_history import ArchiveHistory
from libs.i18n import _lang_var


def _hist(reason: str, count: int = 1) -> ArchiveHistory:
    return ArchiveHistory(
        reason=reason, archived_at=datetime(2026, 5, 28, tzinfo=UTC), count=count
    )


def test_none_returns_empty() -> None:
    assert render_trash_block(None) == ""


def test_single_archive_has_date_no_count() -> None:
    block = render_trash_block(_hist("wrong_gender", count=1))
    assert "28.05.2026" in block
    assert "(" not in block  # no "(N раз)" when count == 1


def test_multiple_archives_show_count() -> None:
    block = render_trash_block(_hist("rejected", count=3))
    assert "3" in block


def test_unmapped_reason_falls_back() -> None:
    block = render_trash_block(_hist("какая-то старая причина", count=1))
    assert "архив" in block.lower()


def test_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(_hist("wrong_gender", count=1))
        assert block  # non-empty UZ rendering
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_render_card_trash.py -v`
Expected: FAIL — `ModuleNotFoundError: ... render_card_trash`.

- [ ] **Step 3: Create the `archive.py` template (real RU/UZ)**

Overwrite `call_bot/features/trainee/templates/archive.py`:

```python
"""Archive-history card block templates (AD3 §3)."""

from __future__ import annotations

from datetime import datetime

from libs.i18n import _t


class ArchiveHistoryTemplates:
    """Bilingual archive-history block at the bottom of the обзвон card."""

    @staticmethod
    def archive_block(reason: str, archived_at: datetime, count: int) -> str:
        """Header line (with count when >1) + one newest-reason line.

        reason is the already-mapped short bilingual label (caller maps it).
        """
        date_str = archived_at.strftime("%d.%m.%Y")
        if count > 1:
            header = _t(
                ru=f"🗂 Ранее была в архиве ({count} раз)",
                uz=f"🗂 Avval arxivda bo‘lgan ({count} marta)",
            )
        else:
            header = _t(
                ru="🗂 Ранее была в архиве",
                uz="🗂 Avval arxivda bo‘lgan",
            )
        return f"{header}\n▍ {date_str} — {reason}"
```

> The card already renders with `parse_mode="HTML"`. Keep the header text plain (no HTML); the reason label is HTML-escaped by the caller (Step 5).

- [ ] **Step 4: Delete the stray stub**

```bash
rm -f call_bot/features/trainee/templates/call_history.py
```

(Untracked, unreferenced, unrelated to AD3 — confirmed in planning.)

- [ ] **Step 5: Create `render_card_trash.py` with the reason→label map**

Create `call_bot/features/trainee/render_card_trash.py`:

```python
"""Archive-history card block — maps raw trash_reason to a short label (AD3)."""

from __future__ import annotations

from html import escape

from call_bot.features.trainee.templates import DispositionTemplates
from call_bot.features.trainee.templates.archive import ArchiveHistoryTemplates
from call_bot.models.archive_history import ArchiveHistory
from call_bot.models.enums import TRASH_DISPOSITIONS
from libs.i18n import _t

# trash_reason is stored as the raw disposition VALUE string
# (disposition_service: trash_reason=disposition) — one of TRASH_DISPOSITIONS
# (wrong_number, not_exists, wrong_gender, rejected) — or the literal
# "dead_number" (call_service). DispositionTemplates.selected_text(value) maps a
# disposition value to its short bilingual label (returns the input unchanged
# for unknown values), so we gate on the known set and fall back to «архив».
# Append-only: never drop a key (database.md backward-read rule).
_KNOWN_REASONS = {d.value for d in TRASH_DISPOSITIONS}


def _reason_label(raw_reason: str) -> str:
    """Map a stored trash_reason to a short bilingual label; «архив» fallback."""
    if raw_reason in _KNOWN_REASONS:
        return DispositionTemplates.selected_text(raw_reason)
    if raw_reason == "dead_number":
        return _t(ru="мёртвый номер", uz="ishlamaydigan raqam")
    return _t(ru="архив", uz="arxiv")


def render_trash_block(archive: ArchiveHistory | None) -> str:
    """Render the archive-history block, or '' when there is no archive record."""
    if archive is None:
        return ""
    label = escape(_reason_label(archive.reason))
    return ArchiveHistoryTemplates.archive_block(
        reason=label,
        archived_at=archive.archived_at,
        count=archive.count,
    )
```

> Verified: `TRASH_DISPOSITIONS` is importable from `call_bot.models.enums` (`render_card.py` already imports it) and its values are `{wrong_number, not_exists, wrong_gender, rejected}`. `DispositionTemplates` is exported from `call_bot.features.trainee.templates` `__init__.py`.

- [ ] **Step 6: Run the test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_render_card_trash.py -v`
Expected: PASS (all five).

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/templates/archive.py call_bot/features/trainee/render_card_trash.py tests/call_bot/features/trainee/test_render_card_trash.py
git rm --ignore-unmatch call_bot/features/trainee/templates/call_history.py 2>/dev/null || true
git commit -m "feat(ad): archive-history card block render + reason label map (AD3)"
```

---

### Task 11: Wire the archive block into the card pipeline (concurrent fetch)

**Files:**
- Modify: `call_bot/models/card_data.py`, `call_bot/services/trainee_card_service.py`, `call_bot/features/trainee/render_card.py`
- Test: `tests/call_bot/features/trainee/test_card_archive_block.py`, `tests/call_bot/services/test_card_data_archive.py`

- [ ] **Step 1: Add the `archive` field to `CardData`**

In `call_bot/models/card_data.py`, add the import and field:

```python
from call_bot.models.archive_history import ArchiveHistory
```

```python
    phones: list[ContactPhone] = field(default_factory=list)
    archive: ArchiveHistory | None = None
```

- [ ] **Step 2: Write the failing card-render test**

Create `tests/call_bot/features/trainee/test_card_archive_block.py`:

```python
"""build_card_content appends the archive block at the bottom when present."""

from datetime import UTC, datetime

from call_bot.features.trainee.render_card import build_card_content
from call_bot.models.archive_history import ArchiveHistory
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact


def _contact() -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate({"id": 1, "name": "A", "created_at": now, "updated_at": now})


def test_archive_block_appended() -> None:
    data = CardData(
        contact=_contact(),
        call_state=ContactState(),
        msg_id=10,
        phones=[],
        archive=ArchiveHistory(
            reason="wrong_gender", archived_at=datetime(2026, 5, 28, tzinfo=UTC), count=1
        ),
    )
    text, _kb = build_card_content(data)
    assert "архиве" in text


def test_no_archive_no_block() -> None:
    data = CardData(contact=_contact(), call_state=ContactState(), msg_id=10, phones=[])
    text, _kb = build_card_content(data)
    assert "архиве" not in text
```

- [ ] **Step 3: Run it to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_card_archive_block.py -v`
Expected: FAIL — block not rendered.

- [ ] **Step 4: Append the block in `build_card_content`**

In `call_bot/features/trainee/render_card.py`, add the import:

```python
from call_bot.features.trainee.render_card_trash import render_trash_block
```

In `build_card_content`, append the archive block last (after the `selected_disposition` append, before the return):

```python
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    archive_block = render_trash_block(data.archive)
    if archive_block:
        parts.append(archive_block)
    return (
        "\n\n".join(parts),
        build_card_keyboard(data.contact.id, flags, webapp_url=webapp_url),
    )
```

- [ ] **Step 5: Write the failing card-service (concurrency) test**

Create `tests/call_bot/services/test_card_data_archive.py`:

```python
"""get_card_data fetches archive history concurrently and puts it on CardData."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from call_bot.models.archive_history import ArchiveHistory
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from call_bot.services.trainee_card_service import TraineeCardService


def _contact() -> Contact:
    now = datetime(2026, 5, 30, tzinfo=UTC)
    return Contact.model_validate({"id": 1, "created_at": now, "updated_at": now})


async def test_archive_attached_to_card_data() -> None:
    session = AsyncMock()
    session.get_main_msg_id.return_value = 5
    call_state = AsyncMock()
    call_state.get_state.return_value = ContactState()
    reader = AsyncMock()
    reader.get_by_id.return_value = _contact()
    phone_reader = AsyncMock()
    phone_reader.get_by_contact_id.return_value = []
    archive = ArchiveHistory(
        reason="rejected", archived_at=datetime(2026, 5, 28, tzinfo=UTC), count=2
    )
    phone_reader.get_archive_history_by_contact.return_value = archive

    service = TraineeCardService(session, call_state, reader, phone_reader)
    data = await service.get_card_data(telegram_id=1, contact_id=1)

    assert data.archive == archive
    phone_reader.get_archive_history_by_contact.assert_awaited_once_with(1)
```

- [ ] **Step 6: Run it to verify it fails**

Run: `pytest tests/call_bot/services/test_card_data_archive.py -v`
Expected: FAIL — `get_archive_history_by_contact` not called / `archive` not set.

- [ ] **Step 7: Add the 5th concurrent task**

In `call_bot/services/trainee_card_service.py`, extend the TaskGroup:

```python
    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        """Fetch contact, call state, msg_id, phones, and archive in parallel."""
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(self._reader.get_by_id(contact_id))
            state_task = tg.create_task(
                self._call_state.get_state(telegram_id, contact_id),
            )
            msg_id_task = tg.create_task(self._session.get_main_msg_id(telegram_id))
            phones_task = tg.create_task(
                self._phone_reader.get_by_contact_id(contact_id),
            )
            archive_task = tg.create_task(
                self._phone_reader.get_archive_history_by_contact(contact_id),
            )
        return CardData(
            contact=contact_task.result(),
            call_state=state_task.result(),
            msg_id=msg_id_task.result(),
            phones=phones_task.result(),
            archive=archive_task.result(),
        )
```

> The `phone_reader` Protocol injected by `TraineeCardService` (`ContactPhoneReader`) must now include `get_archive_history_by_contact` — added in Task 9 Step 6. If `TraineeCardService` injects a narrower slice that excludes it, widen `ContactPhoneReader` (preferred — both are phone-repo reads) or add a 5th constructor dep + `__slots__` entry.

- [ ] **Step 8: Run both tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_card_archive_block.py tests/call_bot/services/test_card_data_archive.py -v`
Expected: PASS (all).

- [ ] **Step 9: Commit**

```bash
git add call_bot/models/card_data.py call_bot/services/trainee_card_service.py call_bot/features/trainee/render_card.py tests/call_bot/features/trainee/test_card_archive_block.py tests/call_bot/services/test_card_data_archive.py
git commit -m "feat(ad): concurrent archive-history fetch + card block wiring (AD3)"
```

---

### Task 12: Mock parity for `icon_custom_emoji_id`

**Files:**
- Create: `tests/mock_server/tests/test_custom_emoji_button.py`
- Possibly Modify: `tests/mock_server/validators.py` (only if a validator rejects unknown button fields — current validators check callback_data length only, so extra fields pass)

- [ ] **Step 1: Write the mock-feature test**

Create `tests/mock_server/tests/test_custom_emoji_button.py`:

```python
"""Mock server accepts inline buttons carrying icon_custom_emoji_id (AD3)."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID
from tests.mock_server.validators import validate_send_message  # adjust to real name


def test_custom_emoji_button_passes_validation() -> None:
    btn = InlineKeyboardButton(
        text="📱",
        callback_data="trainee:contact:1",
        icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[btn]])
    error = validate_send_message(
        {"chat_id": 1, "text": "x", "reply_markup": kb.model_dump()}
    )
    assert error is None
```

> Open `tests/mock_server/validators.py` first and use the ACTUAL validator entry point + signature (per-method validators returning `ValidationError | None`). The point: a button with `icon_custom_emoji_id` is NOT rejected.

- [ ] **Step 2: Run it to verify behaviour**

Run: `pytest tests/mock_server/tests/test_custom_emoji_button.py -v`
Expected: PASS (validators ignore unknown button fields). If it FAILS because a validator rejects unknown fields, relax that validator to ignore `icon_custom_emoji_id` (and `style`), then re-run to PASS.

- [ ] **Step 3: Run /mock-sync**

Run the `/mock-sync` slash command. Confirm no drift between production `bot.*` calls / button surfaces and the mock. Fix anything flagged.

- [ ] **Step 4: Commit**

```bash
git add tests/mock_server/
git commit -m "test(ad): mock parity for icon_custom_emoji_id buttons (AD3)"
```

---

### Task 13: E2E — priority, badge lifecycle, archive block

**Files:**
- Create: `tests/call_bot/e2e/test_ad_priority_badge_e2e.py`

- [ ] **Step 1: Write the E2E test skeleton**

Create `tests/call_bot/e2e/test_ad_priority_badge_e2e.py`:

```python
"""E2E: fresh ad lead surfaces on top with 📱, becomes a number after a call."""

import pytest

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def test_fresh_ad_lead_on_top_then_number(e2e_bot, test_pool) -> None:
    """An assigned fresh ad lead appears first with the 📱 badge; after a real
    call (mark_called sets ad_first_called_at) the next render shows a number."""
    # 1. Seed an active trainee manager + a fresh ad lead assigned to her,
    #    using the existing E2E seeding helpers (see other tests/call_bot/e2e/*).
    # 2. /start -> assert the ad lead's button carries icon_custom_emoji_id and
    #    sits in the first contact-button position.
    # 3. POST a CALL_END webhook (NOANSWER/16) for that contact (helper in e2e).
    # 4. /start again (reconcile + rebuild) -> assert the same contact now
    #    renders as a plain number (icon_custom_emoji_id is None).
    ...


async def test_archive_block_on_card(e2e_bot, test_pool) -> None:
    """A live contact whose phone matches a trashed record shows the archive
    note at the bottom of its обзвон card."""
    # 1. Seed a trashed record (contacts_trash + contact_phones_trash) with a
    #    known phone + trash_reason='wrong_gender'.
    # 2. Seed a live assigned contact sharing that phone.
    # 3. Open its card via the обзвон flow; assert the rendered card text
    #    contains «Ранее была в архиве» and the mapped reason label.
    ...
```

> Fill the bodies using the existing `e2e_bot` patterns in `tests/call_bot/e2e/` (manager/contact seeding, `UpdateBuilder`/`ChatState` for `/start`, the Unitalk webhook POST helper, `_drain_all_renders`). Assert on the rendered `InlineKeyboardButton.icon_custom_emoji_id`. Keep each test to ONE happy path. Per testing.md §22, if a body proves a >5-file/ambiguous bug, mark `@pytest.mark.xfail(strict=True, reason="...")` + log it instead of blocking.

- [ ] **Step 2: Run it**

Run: `pytest tests/call_bot/e2e/test_ad_priority_badge_e2e.py -v`
Expected: PASS (both).

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/e2e/test_ad_priority_badge_e2e.py
git commit -m "test(ad): E2E priority badge lifecycle + archive block (AD3)"
```

---

### Task 14: Logging assertion + full suite

AD3's two new INFO events are `ad_priority_picked` (in `assign_priority_batch`) and `ad_first_call_recorded` (in `mark_called`). They are point events, not a multi-step flow, so logging.md §13's `*_started`/`*_completed` pair does not apply — but assert they fire.

**Files:**
- Create: `tests/call_bot/repositories/test_ad3_logging_events.py`

- [ ] **Step 1: Write the logging assertion test**

Create `tests/call_bot/repositories/test_ad3_logging_events.py`:

```python
"""AD3 emits ad_first_call_recorded at INFO on the first ad-lead call."""

import pytest
import structlog

from call_bot.repositories.contact_repo import ContactRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_ad_first_call_recorded_logged(pool) -> None:
    cap = structlog.testing.LogCapture()
    old = structlog.get_config()["processors"]
    structlog.configure(processors=[cap])
    try:
        repo = ContactRepository(pool)
        cid = await pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status, source) "
            "VALUES ('Ad','assigned','telegram_ad') RETURNING id"
        )
        await repo.mark_called(cid, "NOANSWER", cause=16)
        assert any(e["event"] == "ad_first_call_recorded" for e in cap.entries)
    finally:
        structlog.configure(processors=old)
```

> If the project's root `conftest.py` exposes a shared `log_output`/`log_capture` fixture, prefer it over inline `structlog.configure`.

- [ ] **Step 2: Run it**

Run: `pytest tests/call_bot/repositories/test_ad3_logging_events.py -v`
Expected: PASS.

- [ ] **Step 3: Run the full default scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: all PASS.

- [ ] **Step 4: Commit**

```bash
git add tests/call_bot/repositories/test_ad3_logging_events.py
git commit -m "test(ad): assert AD3 INFO logging event (AD3)"
```

---

### Task 15: Spec-sync + backlog removal (FINAL task)

**Files:**
- Modify: `docs/ad_telegram/ad-intake.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 1: Add the manager-facing AD3 section to the spec**

In `docs/ad_telegram/ad-intake.md`, add a new numbered section (non-technical, RU/UZ, STRICT-RULE banner style — match the existing sections). It MUST describe, for a manager/owner with zero code knowledge:
- A freshly-submitted applicant from the ad appears **at the very TOP** of the обзвон list, marked with a **📱 Telegram icon instead of a number**, the FIRST time the trainee opens the list.
- After the trainee makes the first call (any real result — answered or not; system errors like "no money"/"all lines busy" do NOT count), the applicant turns into an **ordinary numbered entry** and never shows the 📱 again — even if she returns to the queue later.
- If the same person submits the ad form again while still in the обзвон stage, she goes back to the **top with 📱** once more.
- When an applicant's phone matches one or more **previously archived** records, the bottom of her обзвон card shows a small note: **«🗂 Ранее была в архиве (N раз)»** plus the date and short reason of the **most recent** archive only.
- The bot **never auto-skips** such an applicant — the trainee reads the note and decides whether to call.

Include the RU/UZ phrase table for the two surfaces and a fenced screen mock-up:

```
🗂 Ранее была в архиве (3 раза)
▍ 28.05.2026 — <короткая причина>
```

- [ ] **Step 2: Delete the finished AD3 backlog row**

In `.claude/rules/development-plan.md`, under `### ad_telegram`, delete the entire `AD3 — instant priority batch injection ...` table row. This is the ONLY permitted edit to this file (phase-completion mandate). Leave the section header + column row if the table is now empty.

- [ ] **Step 3: Run the full default scope once more**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: all PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/ad_telegram/ad-intake.md .claude/rules/development-plan.md
git commit -m "docs(ad): spec-sync AD3 (badge + archive note) + close backlog (AD3)"
```

---

## Self-review

**Spec coverage** (against `docs/plans/2026-05-29-ad3-batch-injection-design.md`):
- §"ad_first_called_at lifecycle" (COALESCE in mark_called + mark_called_batch, both paths) → Task 2. ✓
- §1 "Top-of-batch priority (two-step build)" + cursor rule (normal portion only) → Tasks 3, 4. ✓
- §1 "resume_batch floats fresh ad leads" → Task 5. ✓
- §2 "📱 badge (icon_custom_emoji_id, no number)" + colour unchanged → Task 7. ✓
- §2 "Badge data must reach EVERY render path" (persist set + live call-state) → Tasks 6, 7, 8. ✓
- §3 "Archive-history block" (single newest reason + true count, by-phone, concurrent fetch, HTML-escape, reason label + «архив» fallback) → Tasks 9, 10, 11. ✓
- §"Mock parity" (icon_custom_emoji_id + /mock-sync) → Task 12. ✓
- §"Logging" (ad_first_call_recorded, ad_priority_picked at INFO) → Tasks 2, 3, 14. ✓
- §"Tests" (unit, repo/Postgres SKIP LOCKED, integration, archive, E2E) → Tasks 1–14. ✓
- §"Spec-sync (final task)" → Task 15. ✓
- Migrations 009/010/011 (next free = 009; max existing = 008) → Tasks 2, 3, 9. ✓

**Deviations from the design (documented):**
- §3 model/render/templates were NOT pre-built; planning found two untracked, unreferenced, incomplete scratch stubs (`templates/archive.py`, `templates/call_history.py`). Plan creates/overwrites `archive.py`, deletes `call_history.py`, builds model + render + repo + wiring fresh (Tasks 9–11).
- Design said "aiogram 3.27 supports icon_custom_emoji_id / style natively" — CONFIRMED correct (installed 3.27.0; both fields verified on `InlineKeyboardButton.model_fields`; telegram-features §307). Task 7 uses the native constructor.
- Cursor lives in 3 handler sites (`contacts[-1].id`), not `batch_service`. Plan introduces `BatchResult(contacts, cursor)` so the service owns the rule (Tasks 4, 8).
- Migration 010 is a NEW `assign_priority_batch` SQL fn (the design's "companion priority fn" option) — keeps `assign_batch`'s keyset cursor untouched, per the design's cursor warning.
- Archive lookup is keyed by `contact_id` (self-joining the contact's own phones to trash), so it is genuinely independent inside the TaskGroup — satisfies the design's MANDATORY concurrency requirement.
- DB columns: design wrote `archived_at`; actual schema is `trashed_at`/`trash_reason`. Plan uses the real names.
- Reason→label: there is NO `DispositionTemplates.trash_reason()`; `trash_reason` IS the disposition value (or `"dead_number"`), mapped by `selected_text(value)`. `TRASH_DISPOSITIONS = {wrong_number, not_exists, wrong_gender, rejected}` (verified). Task 10 uses this.
- `ad_first_call_recorded` INFO is emitted on the `mark_called` (webhook) path; `mark_called_batch` is a void SQL fn and cannot cheaply emit per-id INFO. Documented in Task 2.

**Placeholder scan:** The E2E bodies (Task 13) intentionally reference existing seeding/fixture helpers with `...` because the exact helper names live in sibling E2E files the executor must open; every other task shows complete code/SQL with full before/after.

**Type/name consistency:** `BatchResult(contacts, cursor)`, `ArchiveHistory(reason, archived_at, count)`, `assign_priority_batch(telegram_id, count)`, `get_archive_history_by_contact(contact_id)`, `save_batch_ad_fresh`/`get_batch_ad_fresh`, `render_trash_block`, `fresh_ad_ids` kwarg, `BatchService.fresh_ad_ids` static helper — used consistently across tasks. The batch-build return type becomes `BatchResult` everywhere (`get_batch`/`load_batch`/`resume_batch`/`release_and_get_batch`); Task 5 Step 5 and Task 8 Step 5 catch any pre-existing test that assumed the old `list` return.

**Pre-execution verification the executor MUST do (cheap, named):**
1. Repo-test pool fixture name (`pool` vs `db_pool`) in `tests/call_bot/repositories/conftest.py` — adjust all repo tests.
2. `mark_called_batch` current body in `001_init.sql` (~237–268) — copy verbatim before adding COALESCE.
3. `contacts_trash` seed INSERT in Task 9 test — supply explicit `id` if IDENTITY was dropped (migration 005).
4. The Protocol injected by `TraineeCardService` for phones — widen or add the archive reader slice (Task 11 Step 7).
5. The exact validator entry point in `tests/mock_server/validators.py` (Task 12).
6. `e2e_bot` seeding helpers in `tests/call_bot/e2e/` (Task 13).
7. Shared structlog capture fixture in root `conftest.py` (Task 14), if present.
