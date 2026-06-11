# ad4-doctor-reschedule Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in MAIN context (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking. Commit ONLY files this phase touches — the tree may carry other phases' work.

**Goal:** ONE combined phase: (AD4) ad leads are ALWAYS assigned to a pool manager at intake ignoring the 10-cap, pool-B fallback deleted, fresh ad leads gated out of the normal batch step at BOTH ends; (doctor-reschedule) `[📅 Перенести]` on the doctor-1st and doctor-2nd sub-cards, exact mirror of the analyses reschedule flow.

**Architecture:** AD4 = single-tier `_pick_seat` in `libs/ad_intake` + a Python pool-gate in `BatchService.build_priority_batch` (narrow `AdPoolSourcesReader` Protocol) + migration 016 redefining `assign_batch` with a fresh-ad exclusion (param from `AD_SOURCES`) + resume trim to `BATCH_SIZE`. Doctor part = ONE parameterized `doctor_reschedule_flow.py` factory + 2 configs; folds learn `ACTION_EXTENDED` via a shared `EventChain` helper (rule-of-three extraction into `track_state/analysis.py`); `scheduled_event_id` moves to the chain head so all 5 verdict writers need NO change. The two parts share no code — task groups A (AD4) run first, then B (doctor), then C (spec sync, FINAL).

**Tech Stack:** Python 3.13, aiogram 3.x, asyncpg + SQL migration, Dishka DI, pytest-asyncio (+ `xdist_group("call_bot_db")` for DB tests).

**Designs (both remain in force):** `docs/plans/2026-06-10-ad-leads-pool-only-design.md` (AD4) + `docs/plans/2026-06-10-doctor-reschedule-design.md`.

---

## Read before executing (skill audit trail — MANDATORY)

Skills READ in main context while writing this plan:
1. `python-design-patterns` — parameterized flow-factory config + narrow Protocol slices (DI rule 14) are this phase's core shapes.
2. `postgres-patterns` — migration 016 redefines `assign_batch`; repo `_seats` query changes; DB tests.
3. `python-layered-architecture` — new `AdPoolSourcesReader` Protocol placement (libs protocols, consumed by call_bot service), `POOL_FLAG_SOURCES` registry placement in `libs/ad_intake` (monorepo boundary).
4. `python-testing-strategies` — fold unit tests, MockTelegramBot flow tests, real-DB repo tests, factory fixtures.
5. `python-idioms` — new files (EventChain, factory, registry): truthiness on frozensets, guard clauses, comprehensions.

Skills SKIPPED with proof:
- `python-performance` — no hot paths: folds stay O(events) per card, seats query loses a join (gets cheaper), no new data structures.
- `async-python-patterns` — flows reuse the existing `fire_and_forget_*_render` helpers verbatim; no new task lifecycles/primitives.
- `error-handling-patterns` — no new exception types/retry; race guard mirrors `analyses_reschedule_flow.py:205-213`, submit error branch unchanged structurally (text only).
- `fastapi-patterns` — File Map has no API routes.
- `docker-patterns` / `docker-networking-images` — no Docker/compose change.
- `redis-patterns` — no new Redis keys (design §4 doctor part: "NO new Redis keys"); resume trim is pure list logic over the existing fetcher.
- `telegram-features` — no new Bot API surface (mock parity unaffected: only existing edit/send/delete calls); new CallbackData values verified ≤64 bytes below; keyboards/FSM mirror existing flows file-for-file.
- `structured-logging` — both designs' §8/§9 lock the events; project rules `.claude/rules/logging.md` read in full this session; no new logging infrastructure.
- `test-quality` — mutation analysis runs in post-work step 2; this plan's tests follow existing mutation-hardened patterns.
- `mock-telegram-server` — flow tests mirror `test_analyses_reschedule_flow.py` (router-structure level) — no new mock server features needed.

## Design §7 re-review — "what result did we miss?"

Findings folded into the tasks below (all are ADDITIONS to the drafted spec changes, none contradict them):
1. **Migration 016 overload trap (missed in design):** `CREATE OR REPLACE` with a new parameter creates an OVERLOAD; a 3-arg call then errors "function is not unique". Must `DROP FUNCTION` the 3-arg signature first. The 4th param gets `DEFAULT ARRAY['telegram_ad']` for image-rollback safety only (single-process deploy means new code applies the migration at its own startup).
2. **NULL-source trap (missed):** `NOT (source = ANY($4) AND ad_first_called_at IS NULL)` evaluates to NULL for ordinary contacts (`source IS NULL`) and would exclude the ENTIRE normal base. Predicate must be `NOT (coalesce(source = ANY(p_ad_sources), false) AND ad_first_called_at IS NULL)`. Regression test mandatory (Task A4).
3. **Spec sync scope widened:** `docs/ad_telegram/system/ad-intake.md` §"Round-robin — per-pool, per-source, capped at BATCH_SIZE", the park paragraph (carries an explicit "sync when AD4 ships" note), the logging line (`ad_lead_parked` reasons) and the W2-forward paragraph (pool-B mention) must all be synced — design §7 listed only the call specs. Also `docs/potential/system/logging-events.md` gains the new doctor events.
4. **Deliberate divergence from analyses fold:** doctor folds move `scheduled_event_id` to the chain head on extension (verdict writers depend on it); `compute_analyses` leaves `appointment_event_id` unset after an extension. This is per design §3 — do NOT "unify" analyses in this phase.
5. **Doctor reschedule prompts are NEW strings** (no `_t` pair exists to copy). Authored on the house pattern (`Укажите причину переноса <X>` / `<X> ko'chirish sababini yozing`); flag both UZ strings to the owner in the phase handoff.
6. **Existing E2E/DB tests assume any manager gets the priority step.** After the Task A6 gate, seeded managers in `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py` and `tests/call_bot/repositories/test_assign_priority_batch.py` must carry `receives_ad_leads=true` (or pass sources explicitly).
7. **Resume-trim cursor edge:** if >10 fresh ads are pinned, the rendered normal portion is empty → cursor 0 (wrap-around start). Sanctioned by design §2.4 ("overflow ... reshuffles on the next «Новый список»"); documented in the system spec (Task C1).

## Decisions locked by this plan (design said "Plan decides")

- **Ad-source list to SQL = parameter** (`p_ad_sources text[]`), passed from `AD_SOURCES` inside `ContactRepository.assign_batch` — Protocol signature for `assign_batch` unchanged. Rollback-safe `DEFAULT` in SQL.
- **Doctor service method = ONE** `reschedule_doctor(..., stage: Literal["doctor_1st", "doctor_2nd"])` exposed via new narrow `DoctorRescheduler` Protocol; log event `doctor_rescheduled` with a `stage` field (payload carries NO stage — folds chain by `previous_event_id`, mirroring analyses).
- **`ManagerSeat.assigned_count` and `get_active_seats_on_conn` are DELETED** (used only by the removed cap/pool-B logic — verified by grep).
- **`assign_priority_batch` Python signature gains `sources`** (`(telegram_id, count, sources: frozenset[str])`) so a flag-gated manager prioritizes only her channels; SQL function unchanged.
- **ScheduleKind StrEnum NOT introduced** (explicitly deferred — handoff order).
- **Follow-up candidates (NOT this phase):** migrate the 5 older reschedule flows onto the doctor factory; repo-wide `ScheduleKind` StrEnum.

## Test commands

- Fast loop: `pytest tests/libs/ad_intake/ tests/call_bot/services/ tests/call_bot/repositories/ tests/potential/services/track_state/ -q`
- Default gate (run before every commit): `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q` (~15s+)
- DB tests group into one xdist worker via module-level `pytestmark` (testing.md §1).

---

# PART A — AD4: ad leads pool-only assignment

### Task A1: `POOL_FLAG_SOURCES` registry in libs/ad_intake

**Files:**
- Create: `libs/ad_intake/pool_flags.py`
- Modify: `libs/ad_intake/repo.py` (whitelist derives from registry)
- Modify: `libs/ad_intake/__init__.py` (re-export if other names are re-exported there — check; `Channel` is re-exported)
- Test: `tests/libs/ad_intake/test_pool_flags.py`

- [ ] **Step 1: Write the failing test**

```python
"""POOL_FLAG_SOURCES — single flag→sources mapping both AD4 gates share."""

from __future__ import annotations

from ad_telegram.channel import TELEGRAM_CHANNEL
from libs.ad_intake.pool_flags import POOL_FLAG_SOURCES
from libs.ad_intake.repo import _POOL_FLAG_COLUMNS
from libs.common.ad_sources import AD_SOURCES, TELEGRAM_AD


def test_telegram_mapping() -> None:
    assert POOL_FLAG_SOURCES["receives_ad_leads"] == frozenset({TELEGRAM_AD})


def test_repo_whitelist_derives_from_registry() -> None:
    # One registry: repo's dynamic-SQL whitelist must be exactly its keys.
    assert _POOL_FLAG_COLUMNS == frozenset(POOL_FLAG_SOURCES)


def test_channel_consistent_with_registry() -> None:
    # Drift-lock: the Channel's knobs and the registry must agree (W2 adds
    # its channel + one registry entry; this test fails if either is forgotten).
    assert TELEGRAM_CHANNEL.source in POOL_FLAG_SOURCES[TELEGRAM_CHANNEL.pool_flag_column]


def test_every_mapped_source_is_an_ad_source() -> None:
    for sources in POOL_FLAG_SOURCES.values():
        assert sources <= AD_SOURCES
```

- [ ] **Step 2: Run** `pytest tests/libs/ad_intake/test_pool_flags.py -q` — expect FAIL (no module `pool_flags`).
- [ ] **Step 3: Implement**

`libs/ad_intake/pool_flags.py`:

```python
"""Pool-flag-column → ad-source registry — the ONE mapping both AD4 gates share.

Consumed by (a) `libs/ad_intake/repo.py::_POOL_FLAG_COLUMNS` (dynamic-SQL
whitelist) and (b) `ManagerRepository.get_ad_pool_sources` (the batch priority
gate). W2 adds WhatsApp by appending ONE entry here — intake and batch build
cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from libs.common.ad_sources import TELEGRAM_AD

POOL_FLAG_SOURCES: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {"receives_ad_leads": frozenset({TELEGRAM_AD})}
)
```

`libs/ad_intake/repo.py` — replace the `_POOL_FLAG_COLUMNS` literal (keep the comment about W2, reworded):

```python
from libs.ad_intake.pool_flags import POOL_FLAG_SOURCES

# Allowed round-robin pool-flag columns — derived from the single registry
# (security.md §5 whitelist; W2 extends pool_flags.py, never this file).
_POOL_FLAG_COLUMNS: frozenset[str] = frozenset(POOL_FLAG_SOURCES)
```

- [ ] **Step 4: Run** the test file + `pytest tests/libs/ad_intake/ -q` — expect PASS.
- [ ] **Step 5: Commit** `feat(ad_intake): POOL_FLAG_SOURCES registry — single flag→source mapping (AD4)`

### Task A2: `_pick_seat` single-tier — cap ignored, pool-B deleted, one park reason

**Files:**
- Modify: `libs/ad_intake/service.py`
- Test (rewrite): `tests/libs/ad_intake/test_cap_and_park.py` → behaviour now "no cap"; `tests/libs/ad_intake/test_park_status.py`; `tests/libs/ad_intake/test_ad_lead_parked_log.py`; `tests/libs/ad_intake/test_cap_concurrency.py`; `tests/libs/ad_intake/test_intake_service.py`

- [ ] **Step 1: Write the failing tests.** In `test_cap_and_park.py` (rename content; keep file or rename to `test_pool_only_assignment.py` — prefer rename so the name matches behaviour) the new core cases:

```python
async def test_full_pool_manager_still_receives_lead() -> None:
    # AD4 decision 1: the 10-cap stops gating intake entirely.
    repo = _repo_with_seats(pool=[_seat(tid=1, last_at=None)])
    svc = IntakeService(repo)
    outcome = await svc.submit(channel=TELEGRAM_CHANNEL, name="A", age=25,
                               phone_e164="+998901112233", has_ad=True)
    assert outcome.kind == "created"
    assert repo.create_ad_contact_on_conn.call_args.kwargs["assigned_to"] == 1


async def test_non_pool_managers_never_consulted() -> None:
    # AD4 decision 2: pool-B fallback deleted — repo has no active-seats call.
    repo = _repo_with_seats(pool=[])
    svc = IntakeService(repo)
    await svc.submit(channel=TELEGRAM_CHANNEL, name="A", age=25,
                     phone_e164="+998901112233", has_ad=True)
    assert not hasattr(repo, "get_active_seats_on_conn") or \
        repo.get_active_seats_on_conn.call_count == 0


async def test_empty_pool_parks_with_no_active_receiver_reason(caplog) -> None:
    # AD4 decision 3: park ONLY when the pool is empty; single reason.
    ...  # mirror the existing parked-log capture pattern in test_ad_lead_parked_log.py,
         # assert reason == "no_active_receiver"
```

Adapt the existing mock helpers in those files (they construct `ManagerSeat(..., assigned_count=N)` — keep `assigned_count` until Task A3 removes it, then drop the kwarg there). `test_cap_concurrency.py`: the advisory-lock serialization test STAYS (lock unchanged); delete only its at-cap assertions, keep/extend the round-robin alternation assertion (recency updates inside the same transaction).

- [ ] **Step 2: Run** `pytest tests/libs/ad_intake/ -q` — new tests FAIL (two-tier logic still live).
- [ ] **Step 3: Implement** in `libs/ad_intake/service.py`:
  - Delete `_under_cap` and the `BATCH_SIZE` import.
  - Replace `_pick_seat`:

```python
async def _pick_seat(self, conn: object, channel: Channel) -> ManagerSeat | None:
    """AD4: single-tier — the channel's pool only, cap ignored (decisions 1-3)."""
    pool = await self._repo.get_ad_receiver_seats_on_conn(
        conn,
        pool_flag_column=channel.pool_flag_column,
        recency_source=channel.source,
    )
    return pick_least_recently_assigned(pool)
```

  - Update both call sites (`seat = await self._pick_seat(conn, channel)` — drop the tuple unpack) and `_log_parked`:

```python
@staticmethod
def _log_parked(contact_id: int, channel: Channel) -> None:
    # Pool empty (no ACTIVE manager carries the channel's flag) → parked
    # (status='new', assigned_to NULL) until a pool manager's priority batch
    # build drains it. The 10-cap never gates intake (AD4).
    logger.info(
        "ad_lead_parked",
        contact_id=contact_id,
        source=channel.source,
        reason="no_active_receiver",
    )
```

- [ ] **Step 4: Run** `pytest tests/libs/ad_intake/ tests/ad_telegram/ -q` — PASS (fix any remaining fixture fallout in the same step).
- [ ] **Step 5: Commit** `feat(ad_intake): pool-only seat pick — cap ignored, pool-B deleted, park reason no_active_receiver (AD4)`

### Task A3: repo + model cleanup — drop `assigned_count`, `load` join, `get_active_seats_on_conn`

**Files:**
- Modify: `libs/ad_intake/repo.py` (drop `load` join + `assigned_count`; delete `get_active_seats_on_conn`; `_seats` loses `pool_flag_column: str | None` branching — flag becomes required)
- Modify: `libs/ad_intake/models.py` (`ManagerSeat` loses `assigned_count`)
- Modify: `libs/ad_intake/protocols.py` (drop `get_active_seats_on_conn` from `AdIntakeRepo`)
- Test: delete `tests/libs/ad_intake/test_seats_assigned_count.py`; update `tests/libs/ad_intake/test_ad_intake_repo.py`, `test_models.py`, `test_round_robin.py` (drop the kwarg from every `ManagerSeat(...)` construction — repo-wide grep `assigned_count=`)

- [ ] **Step 1: Update tests first** (constructions + deleted file), run `pytest tests/libs/ad_intake/ -q` — FAIL (model still requires the field).
- [ ] **Step 2: Implement.** `ManagerSeat` keeps `telegram_id`, `pseudonym`, `last_assigned_at`. `_seats` final query:

```python
async def _seats(
    self,
    conn: asyncpg.Connection,
    *,
    pool_flag_column: str,
    recency_source: str,
) -> list[ManagerSeat]:
    # pool_flag_column is whitelist-validated by the caller before reaching
    # the f-string; recency_source is a bound $1 parameter.
    rows = await conn.fetch(
        f"""SELECT m.telegram_id, m.pseudonym, last.last_at AS last_assigned_at
            FROM call_bot.managers m
            LEFT JOIN (
                SELECT assigned_to, max(assigned_at) AS last_at
                FROM call_bot.contacts
                WHERE source = $1 AND assigned_to IS NOT NULL
                GROUP BY assigned_to
            ) last ON last.assigned_to = m.telegram_id
            WHERE m.is_active AND m.{pool_flag_column}""",
        recency_source,
    )
    return [
        ManagerSeat(
            telegram_id=r["telegram_id"],
            pseudonym=r["pseudonym"],
            last_assigned_at=r["last_assigned_at"],
        )
        for r in rows
    ]
```

- [ ] **Step 3: Run** `pytest tests/libs/ad_intake/ tests/ad_telegram/ -q` — PASS. Run `grep -rn "assigned_count\|get_active_seats" --include="*.py" libs/ ad_telegram/ call_bot/ tests/` — zero production hits.
- [ ] **Step 4: Commit** `refactor(ad_intake): drop assigned_count + active-seats fallback query (AD4 dead code)`

### Task A4: migration 016 — `assign_batch` excludes fresh ad leads (gate b)

**Files:**
- Create: `db/migrations/call_bot/016_assign_batch_excludes_fresh_ads.sql`
- Modify: `call_bot/repositories/contact_repo.py:115-133` (`assign_batch` passes `AD_SOURCES` as `$4`)
- Test: `tests/call_bot/repositories/test_assign_batch_excludes_fresh_ads.py` (new, DB)

- [ ] **Step 1: Write the failing DB test** (pattern of `test_assign_priority_batch.py` — same `pytestmark`, `_ensure_migrations`, `_insert` helper):

```python
"""Migration 016: the NORMAL batch step never hands out a FRESH ad lead."""

import asyncpg
import pytest
import pytest_asyncio

from call_bot.repositories.contact_repo import ContactRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]

_TG = 700101


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _insert(
    pool: asyncpg.Pool, *, source: str | None = None, called: bool = False
) -> int:
    cid = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status, source, has_uz_phone) "
        "VALUES ('C', 'new', $1, true) RETURNING id",
        source,
    )
    if called:
        await pool.execute(
            "UPDATE call_bot.contacts SET ad_first_called_at = now() WHERE id = $1",
            cid,
        )
    return cid


async def test_fresh_ad_lead_excluded(test_pool: asyncpg.Pool) -> None:
    repo = ContactRepository(test_pool)
    fresh_ad = await _insert(test_pool, source="telegram_ad")
    picked = await repo.assign_batch(_TG, 50)
    assert fresh_ad not in {c.id for c in picked}


async def test_null_source_contact_still_assignable(test_pool: asyncpg.Pool) -> None:
    # Regression for the NULL trap: `NULL = ANY(...)` is NULL — without
    # coalesce the predicate would silently exclude the ENTIRE normal base.
    repo = ContactRepository(test_pool)
    plain = await _insert(test_pool, source=None)
    picked = await repo.assign_batch(_TG, 50)
    assert plain in {c.id for c in picked}


async def test_called_ad_lead_recycles_normally(test_pool: asyncpg.Pool) -> None:
    # Decision 6: once ad_first_called_at is set the lead is general-rotation.
    repo = ContactRepository(test_pool)
    called_ad = await _insert(test_pool, source="telegram_ad", called=True)
    picked = await repo.assign_batch(_TG, 50)
    assert called_ad in {c.id for c in picked}
```

- [ ] **Step 2: Run** `pytest tests/call_bot/repositories/test_assign_batch_excludes_fresh_ads.py -q` — `test_fresh_ad_lead_excluded` FAILS (013 has no exclusion).
- [ ] **Step 3: Write the migration.** Copy the FULL `assign_batch` body from `013_has_uz_phone.sql:21-75` and add ONLY the new parameter + one predicate line:

```sql
-- 016_assign_batch_excludes_fresh_ads.sql
-- AD4 gate (b): fresh (never-called) ad leads flow ONLY through
-- assign_priority_batch — the normal step must never pick a parked /
-- deactivation-released fresh ad lead into a non-pool manager's list.
-- p_ad_sources comes from Python (AD_SOURCES in libs/common/ad_sources.py —
-- single source, no drift). The DEFAULT is rollback safety only: an old image
-- calling the 3-arg signature keeps the gate on.
-- DROP+CREATE (not OR REPLACE): adding a parameter would otherwise create an
-- overload and a 3-arg call becomes ambiguous ("function is not unique").
-- Never edits applied 013 (database.md rule 18).

DROP FUNCTION IF EXISTS call_bot.assign_batch(bigint, integer, bigint);

CREATE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0,
    p_ad_sources text[] DEFAULT ARRAY['telegram_ad']
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE id > p_after_id
        AND has_uz_phone = true
        -- AD4: exclude FRESH ad leads. coalesce keeps NULL-source (ordinary)
        -- rows eligible — `NULL = ANY(...)` is NULL, and NOT(NULL) would
        -- otherwise drop the whole normal base.
        AND NOT (coalesce(source = ANY(p_ad_sources), false)
                 AND ad_first_called_at IS NULL)
        AND (
            status = 'new'
            OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                AND disposition_at < now() - interval '3 days')
            OR (disposition IN ('not_talked', 'no_audio')
                AND disposition_at < now() - interval '1 day')
            OR (status = 'blocked'
                AND disposition_at < now() - interval '30 days')
            OR (status IN ('hot', 'warm')
                AND assigned_to IS NULL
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
        ORDER BY (CASE WHEN status = 'new' THEN 0 ELSE 1 END), id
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

- [ ] **Step 4: Wire Python.** `contact_repo.assign_batch` query becomes (Protocol signature UNCHANGED):

```python
rows = await self._pool.fetch(
    "SELECT * FROM call_bot.assign_batch($1, $2, $3, $4::text[])",
    telegram_id,
    count,
    after_id,
    list(AD_SOURCES),
)
```

- [ ] **Step 5: Run** the new test file, then `pytest tests/call_bot/ -q` — PASS (existing assign_batch DB tests must stay green; if any seeded `telegram_ad` rows now drop out of normal picks, flag them `called=True` or assert via the priority path — that is the intended behaviour change).
- [ ] **Step 6: Commit** `feat(db): migration 016 — assign_batch excludes fresh ad leads (AD4 gate b)`

### Task A5: `AdPoolSourcesReader` — narrow Protocol + ManagerRepository impl

**Files:**
- Modify: `libs/repositories/protocols.py` (new Protocol)
- Modify: `call_bot/repositories/manager_repo.py` (new method)
- Modify: `call_bot/providers/manager.py` (AnyOf += `AdPoolSourcesReader`)
- Test: `tests/call_bot/repositories/test_manager_repo_ad_pool.py` (new, DB — manager seeding mirrors existing manager repo tests; if none exist, seed with a direct INSERT + cleanup)

- [ ] **Step 1: Write the failing DB test:**

```python
"""ManagerRepository.get_ad_pool_sources — AD4 priority-step gate reader."""

import asyncpg
import pytest

from call_bot.repositories.manager_repo import ManagerRepository

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _seed_manager(
    pool: asyncpg.Pool, tg: int, *, flag: bool, active: bool = True
) -> None:
    await pool.execute(
        "INSERT INTO call_bot.managers"
        " (telegram_id, pseudonym, role, is_active, receives_ad_leads)"
        " VALUES ($1, 'T', 'trainee', $2, $3)"
        " ON CONFLICT (telegram_id) DO UPDATE"
        " SET is_active = $2, receives_ad_leads = $3",
        tg, active, flag,
    )


async def test_flagged_manager_gets_telegram_source(test_pool: asyncpg.Pool) -> None:
    await _seed_manager(test_pool, 700201, flag=True)
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(700201) == frozenset({"telegram_ad"})


async def test_unflagged_manager_gets_empty(test_pool: asyncpg.Pool) -> None:
    await _seed_manager(test_pool, 700202, flag=False)
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(700202) == frozenset()


async def test_inactive_flagged_manager_gets_empty(test_pool: asyncpg.Pool) -> None:
    await _seed_manager(test_pool, 700203, flag=True, active=False)
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(700203) == frozenset()


async def test_unknown_manager_gets_empty(test_pool: asyncpg.Pool) -> None:
    repo = ManagerRepository(test_pool)
    assert await repo.get_ad_pool_sources(799999) == frozenset()
```

(Adapt the INSERT columns to the actual `managers` schema — check `001_init.sql` / `008_managers_receives_ad_leads.sql` for NOT NULL columns and the unique key; clean up seeded rows per the file's conftest conventions.)

- [ ] **Step 2: Run** — FAIL (no method).
- [ ] **Step 3: Implement.** `libs/repositories/protocols.py`:

```python
@runtime_checkable
class AdPoolSourcesReader(Protocol):
    """BatchService — which ad sources this manager's pool flags cover (AD4).

    Empty frozenset ⇒ not a pool manager (or inactive/unknown) ⇒ the priority
    batch step is skipped entirely for her.
    """

    async def get_ad_pool_sources(self, telegram_id: int) -> frozenset[str]: ...
```

`call_bot/repositories/manager_repo.py`:

```python
from libs.ad_intake.pool_flags import POOL_FLAG_SOURCES

async def get_ad_pool_sources(self, telegram_id: int) -> frozenset[str]:
    # Column names come from the constant POOL_FLAG_SOURCES registry
    # (whitelist, never user input) — database.md dynamic-SQL rule.
    cols = ", ".join(sorted(POOL_FLAG_SOURCES))
    row = await self._pool.fetchrow(
        f"SELECT {cols} FROM call_bot.managers"
        " WHERE telegram_id = $1 AND is_active",
        telegram_id,
    )
    if row is None:
        return frozenset()
    sources = frozenset().union(
        *(POOL_FLAG_SOURCES[col] for col in POOL_FLAG_SOURCES if row[col])
    )
    logger.debug(
        "ad_pool_sources_fetched", telegram_id=telegram_id, sources=sorted(sources)
    )
    return sources
```

`call_bot/providers/manager.py` — add `AdPoolSourcesReader` to the AnyOf list + import.

- [ ] **Step 4: Run** the file + `pytest tests/call_bot/ -q` — PASS.
- [ ] **Step 5: Commit** `feat(call_bot): AdPoolSourcesReader — flag→sources gate reader (AD4 gate a)`

### Task A6: priority-step gate in `BatchService.build_priority_batch`

**Files:**
- Modify: `call_bot/services/batch_service.py` (ctor dep + gate)
- Modify: `call_bot/repositories/protocols.py:58-60` (`assign_priority_batch` gains `sources`)
- Modify: `call_bot/repositories/contact_repo.py:135-151` (pass `sorted(sources)` instead of `list(AD_SOURCES)`)
- Modify: `call_bot/providers/batch.py` (inject reader)
- Test: `tests/call_bot/services/test_batch_two_step.py`, `tests/call_bot/services/test_batch_service.py` (`_make_service`), `tests/call_bot/repositories/test_assign_priority_batch.py` (new arg), `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py` (seed flag)

- [ ] **Step 1: Write the failing tests** in `test_batch_two_step.py`:

```python
async def test_non_pool_manager_skips_priority_step() -> None:
    reader = AsyncMock()
    reader.assign_batch.return_value = []
    ad_pool_reader = AsyncMock()
    ad_pool_reader.get_ad_pool_sources.return_value = frozenset()
    svc = _make_service(reader=reader, ad_pool_reader=ad_pool_reader)
    await svc.build_priority_batch(1, 0)
    reader.assign_priority_batch.assert_not_awaited()


async def test_pool_manager_priority_limited_to_her_sources() -> None:
    reader = AsyncMock()
    reader.assign_priority_batch.return_value = []
    reader.assign_batch.return_value = []
    ad_pool_reader = AsyncMock()
    ad_pool_reader.get_ad_pool_sources.return_value = frozenset({"telegram_ad"})
    svc = _make_service(reader=reader, ad_pool_reader=ad_pool_reader)
    await svc.build_priority_batch(1, 0)
    reader.assign_priority_batch.assert_awaited_once_with(
        1, BATCH_SIZE, frozenset({"telegram_ad"})
    )
```

Extend `_make_service` (in `test_batch_service.py`) with `ad_pool_reader: AsyncMock | None = None`; the default mock MUST return `frozenset({"telegram_ad"})` from `get_ad_pool_sources` so every pre-existing two-step test keeps its behaviour:

```python
ad_pool_reader = ad_pool_reader or AsyncMock()
if ad_pool_reader.get_ad_pool_sources.return_value is None or isinstance(
    ad_pool_reader.get_ad_pool_sources.return_value, AsyncMock
):
    ad_pool_reader.get_ad_pool_sources.return_value = frozenset({"telegram_ad"})
```

(Simpler equivalent is fine — e.g. build the default mock with the return_value set before the `or`.)

- [ ] **Step 2: Run** `pytest tests/call_bot/services/ -q` — FAIL.
- [ ] **Step 3: Implement.** `BatchService.__init__` gains `ad_pool_reader: AdPoolSourcesReader` (slot `_ad_pool_reader`); `build_priority_batch`:

```python
async def build_priority_batch(self, tg: int, after_id: int) -> BatchResult:
    """Two-step build: fresh ad leads first (POOL managers only), keyset-fill.

    AD4 gate (a): the priority step runs ONLY for managers carrying an
    ad-pool flag, limited to the sources their flags cover — a non-pool
    manager's build is assign_batch alone (which itself excludes fresh ad
    leads, migration 016 — gate b).
    cursor = max id of the NORMAL portion only (never a prepended ad lead).
    """
    sources = await self._ad_pool_reader.get_ad_pool_sources(tg)
    priority: list[Contact] = []
    if sources:
        priority = await self._reader.assign_priority_batch(tg, BATCH_SIZE, sources)
    remaining = BATCH_SIZE - len(priority)
    normal: list[Contact] = []
    if remaining > 0:
        normal = await self._reader.assign_batch(tg, remaining, after_id)
    cursor = max((c.id for c in normal), default=after_id)
    return BatchResult(contacts=priority + normal, cursor=cursor)
```

Protocol + repo: `assign_priority_batch(self, telegram_id: int, count: int, sources: frozenset[str]) -> list[Contact]`; repo passes `sorted(sources)` as `$3::text[]` and drops its `AD_SOURCES` use there. Provider passes `ad_pool_reader=ad_pool_reader` (`AdPoolSourcesReader` param).

- [ ] **Step 4: Fix dependents.** `test_assign_priority_batch.py` calls gain `frozenset({"telegram_ad"})`; in `test_ad_priority_badge_e2e.py` ensure the seeded trainee row sets `receives_ad_leads = true` (otherwise the badge E2E goes red — re-review finding 6).
- [ ] **Step 5: Run** `pytest tests/call_bot/ -q` — PASS.
- [ ] **Step 6: Commit** `feat(call_bot): gate priority batch step by ad-pool flag (AD4 gate a)`

### Task A7: `resume_batch` renders at most BATCH_SIZE

**Files:**
- Modify: `call_bot/services/batch_service.py::resume_batch`
- Test: `tests/call_bot/services/test_resume_batch_floats_ad.py`

- [ ] **Step 1: Write the failing tests** (use the file's existing contact-factory helpers):

```python
async def test_resume_renders_at_most_batch_size() -> None:
    # 12 assigned (2 fresh ad + 10 normal) → exactly 10 rendered, ads first,
    # overflow stays assigned but unrendered (AD4 decision 4).
    existing = [_ad(101), _ad(102)] + [_normal(i) for i in range(1, 11)]
    ...
    result = await svc.resume_batch(TG)
    assert len(result.contacts) == BATCH_SIZE
    assert [c.id for c in result.contacts[:2]] == [101, 102]


async def test_resume_trim_cursor_is_max_rendered_normal_id() -> None:
    # cursor = max id of the RENDERED normal portion (not the overflow).
    ...


async def test_resume_all_fresh_ad_cursor_zero() -> None:
    # >10 fresh ads → no normal rendered → cursor 0 (wrap-around start;
    # design §6 "resume_batch with >10 assigned").
    ...
```

- [ ] **Step 2: Run** — FAIL (no trim today).
- [ ] **Step 3: Implement** — replace the tail of `resume_batch`:

```python
        ordered = fresh_ad + rest

        need = BATCH_SIZE - len(ordered)
        added: list[Contact] = []
        if need > 0:
            last_id = max((c.id for c in rest), default=0)
            added = await self._reader.assign_batch(telegram_id, need, last_id)
            if not added and last_id:
                added = await self._reader.assign_batch(telegram_id, need, 0)

        # AD4: a no-cap pocket can hold >BATCH_SIZE assigned rows — render at
        # most BATCH_SIZE (fresh-ad first); overflow stays assigned and
        # reshuffles on the next «Новый список».
        contacts = (ordered + added)[:BATCH_SIZE]
        normal_ids = [c.id for c in contacts if not _is_fresh_ad(c)]
        cursor = max(normal_ids, default=0)
        logger.info(
            "batch_resumed",
            telegram_id=telegram_id,
            existing=len(existing),
            added=len(added),
            fresh_ad=len(fresh_ad),
            trimmed=max(0, len(ordered) - BATCH_SIZE),
        )
        return BatchResult(contacts=contacts, cursor=cursor)
```

- [ ] **Step 4: Run** `pytest tests/call_bot/services/ -q` then the default gate — PASS (pre-trim cursor semantics are identical when ≤10, so existing tests stay green).
- [ ] **Step 5: Commit** `feat(call_bot): resume_batch renders at most BATCH_SIZE (AD4 resume trim)`

### Task A8: invariant test — a non-pool manager can never hold a fresh ad lead

**Files:**
- Test: `tests/call_bot/repositories/test_ad_pool_only_invariant.py` (new, DB — full SQL-path check across BOTH gates)

- [ ] **Step 1: Write the test** (no production code — this is the design §4 invariant lock):

```python
"""AD4 invariant: fresh ad leads reach POOL managers only (both gates)."""

# pytestmark + _ensure_migrations as in test_assign_batch_excludes_fresh_ads.py

async def test_parked_fresh_ad_lead_unreachable_by_non_pool_manager(
    test_pool: asyncpg.Pool,
) -> None:
    # Parked lead (status new, assigned_to NULL). Non-pool manager builds:
    # gate (a) skips her priority step; gate (b) keeps it out of assign_batch.
    fresh_ad = await _insert(test_pool, source="telegram_ad")
    picked = await ContactRepository(test_pool).assign_batch(700301, 50)
    assert fresh_ad not in {c.id for c in picked}
    row = await test_pool.fetchrow(
        "SELECT status, assigned_to FROM call_bot.contacts WHERE id = $1", fresh_ad
    )
    assert row["status"] == "new" and row["assigned_to"] is None


async def test_pool_manager_priority_step_drains_parked_lead(
    test_pool: asyncpg.Pool,
) -> None:
    fresh_ad = await _insert(test_pool, source="telegram_ad")
    picked = await ContactRepository(test_pool).assign_priority_batch(
        700302, 10, frozenset({"telegram_ad"})
    )
    assert fresh_ad in {c.id for c in picked}
```

- [ ] **Step 2: Run** the file — PASS immediately (gates already shipped in A4/A6); if anything fails, that is a real gate hole — fix before proceeding.
- [ ] **Step 3: Commit** `test(call_bot): AD4 invariant — fresh ad leads unreachable outside the pool`

### Task A9: decision 9 — reword girl-facing `submit_failed`

**Files:**
- Modify: `ad_telegram/features/intake/templates.py::submit_failed`
- Test: `tests/ad_telegram/features/intake/test_flow.py::test_submit_failure_replies_and_logs_no_silent_failure` (asserts old RU substring)

NOTE: implement FRESH from this spec — an earlier draft was swept into 4981b4a1 by a concurrent session and reverted in 230fdca5.

- [ ] **Step 1: Update the test assertion** (line ~126): `assert last is not None and "Заявка не отправилась" in last.text`. Run — FAIL (old text).
- [ ] **Step 2: Implement:**

```python
@staticmethod
def submit_failed() -> str:
    # Names the exact button still on screen (_summary_kb is kept on error);
    # the old text promised "менеджер уведомлён" which was untrue (errors go
    # to the owner's error topic) — design decision 9, owner-approved.
    return _t(
        ru="Заявка не отправилась 😔\nНажмите «✅ Отправить» ещё раз.",
        uz="Ariza yuborilmadi 😔\n«✅ Yuborish» tugmasini yana bir marta bosing.",
    )
```

- [ ] **Step 3: Run** `pytest tests/ad_telegram/ -q` — PASS (the UZ-branch loop in `test_templates.py` covers the pair automatically).
- [ ] **Step 4: Commit** `fix(ad_telegram): submit_failed names the retry button (decision 9)`

---

# PART B — doctor 1st / 2nd reschedule (potential, Track B)

### Task B1: `EventChain` helper + `compute_analyses` refactor (rule of three)

**Files:**
- Modify: `potential/services/track_state/analysis.py` (add `EventChain`)
- Modify: `potential/services/track_state/compute_analyses.py` (use it; behaviour identical)
- Test: `tests/potential/services/track_state/test_event_chain.py` (new); existing `test_compute_analyses*` MUST stay green untouched

- [ ] **Step 1: Write the failing unit test:**

```python
"""EventChain — previous_event_id bookkeeping shared by the Track B folds."""

from potential.services.track_state.analysis import EventChain


def test_empty_chain_accepts_nothing() -> None:
    assert not EventChain().accepts(1)
    assert not EventChain().accepts(None)


def test_start_extend_accepts_any_chain_member() -> None:
    chain = EventChain()
    chain.start(10)
    chain.extend(11)
    assert chain.accepts(10)  # the ORIGINAL schedule id still closes
    assert chain.accepts(11)  # ...and so does the chain head
    assert not chain.accepts(12)


def test_start_resets_previous_chain() -> None:
    chain = EventChain()
    chain.start(10)
    chain.start(20)
    assert not chain.accepts(10)
    assert chain.accepts(20)


def test_reset_clears() -> None:
    chain = EventChain()
    chain.start(10)
    chain.reset()
    assert not chain.accepts(10)
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement** in `analysis.py` (module docstring: extend "Shared Track B helper" to mention the chain):

```python
class EventChain:
    """previous_event_id bookkeeping for one ACTION_SCHEDULED chain.

    Seeded with the schedule event id; every accepted ACTION_EXTENDED joins
    the set, so a closing event may reference ANY id in the chain — e.g. a
    verdict flow that stashed the original schedule id before a concurrent
    reschedule. Third copy of this logic (analyses + both doctor folds) —
    extracted per the rule of three.
    """

    __slots__ = ("_ids",)

    def __init__(self) -> None:
        self._ids: set[int] = set()

    def start(self, event_id: int) -> None:
        self._ids = {event_id}

    def extend(self, event_id: int) -> None:
        self._ids.add(event_id)

    def accepts(self, previous_event_id: object) -> bool:
        return previous_event_id in self._ids

    def reset(self) -> None:
        self._ids = set()
```

- [ ] **Step 4: Refactor `compute_analyses.py`** mechanically: `chain_ids: set[int] = set()` → `chain = EventChain()`; `chain_ids = {ev.id}` → `chain.start(ev.id)`; `if prev not in chain_ids: continue` → `if not chain.accepts(prev): continue`; `chain_ids.add(ev.id)` → `chain.extend(ev.id)`; `chain_ids = set()` → `chain.reset()`. NO other change (deliberately do NOT touch `appointment_event_id` handling — re-review finding 4).
- [ ] **Step 5: Run** `pytest tests/potential/services/track_state/ -q` — PASS (analyses suite untouched and green).
- [ ] **Step 6: Commit** `refactor(potential): extract EventChain — shared schedule-chain bookkeeping (rule of three)`

### Task B2: state models gain extension fields

**Files:**
- Modify: `potential/models/doctor_1st_state.py` (`extension_count: int = 0`; existing `full_ru`/`full_uz` are REUSED: ACTIVE = reschedule reason, CLOSED_NEGATIVE = rejection reason — they never coexist, verified: ACTIVE renders pass no full_* today, CLOSED reads them only on CLOSED_NEGATIVE)
- Modify: `potential/models/doctor_2nd_state.py` (`extension_count: int = 0`, `full_ru: str = ""`, `full_uz: str = ""` — NEW pair for the ACTIVE reschedule reason; rejection keeps `donor_full_*`)
- Test: defaults covered implicitly by fold tests (next tasks) — pure additive fields, no failing test step.

- [ ] **Step 1: Add the fields** with a one-line comment on each model: `# ACTIVE = reschedule reason; CLOSED_NEGATIVE = rejection reason (never coexist)` (doctor_1st) / `# reschedule reason while ACTIVE (rejection reason lives in donor_full_*)` (doctor_2nd).
- [ ] **Step 2: Run** `pytest tests/potential/ -q` — PASS. **Step 3: Commit** `feat(potential): doctor state models carry extension_count + ACTIVE reason`

### Task B3: `compute_doctor_1st` learns ACTION_EXTENDED

**Files:**
- Modify: `potential/services/track_state/compute_doctor_1st.py`
- Test: `tests/potential/services/track_state/test_compute_doctor_1st.py`

- [ ] **Step 1: Write the failing tests** (use the file's `_ev` helper):

```python
def test_reschedule_moves_date_and_head():
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_scheduled_date": "2026-06-20",
             "full_ru": "Заболела", "full_uz": "Kasal bo'ldi"}, ev_id=2),
    ]
    r = compute_doctor_1st(events, now=_NOW)
    assert r.kind == TrackBStageKind.ACTIVE
    assert r.scheduled_date == date(2026, 6, 20)
    assert r.scheduled_event_id == 2  # head moves — verdict writers read this
    assert r.extension_count == 1
    assert r.full_ru == "Заболела" and r.full_uz == "Kasal bo'ldi"


def test_repeat_reschedule_chains_off_head_and_overwrites_reason():
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_scheduled_date": "2026-06-20",
             "full_ru": "A", "full_uz": "A"}, ev_id=2),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 2, "new_scheduled_date": "2026-06-25",
             "full_ru": "B", "full_uz": "B"}, ev_id=3),
    ]
    r = compute_doctor_1st(events, now=_NOW)
    assert r.extension_count == 2
    assert r.scheduled_event_id == 3
    assert r.full_ru == "B"  # overwritten, not accumulated


def test_foreign_extension_ignored():
    # An analyses-chain ACTION_EXTENDED must not touch the doctor stage (S44).
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 99, "new_scheduled_date": "2026-06-20"}, ev_id=2),
    ]
    r = compute_doctor_1st(events, now=_NOW)
    assert r.scheduled_date == date(2026, 6, 10)
    assert r.extension_count == 0


def test_verdict_after_reschedule_closes_via_head():
    # (a) fresh verdict chained to the new head closes the stage.
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"}, ev_id=2),
        _ev(EventType.ANALYSIS_RESULT,
            {"previous_event_id": 2, "verdict": "ok"}, ev_id=3),
    ]
    assert compute_doctor_1st(events, now=_NOW).kind == TrackBStageKind.CLOSED_SUCCESS


def test_verdict_with_pre_reschedule_id_still_closes():
    # (b) verdict carrying the ORIGINAL schedule id (stale FSM stash taken
    # before a concurrent reschedule) STILL closes — the chain accepts any id.
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"}, ev_id=2),
        _ev(EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "rejected",
             "full_ru": "X", "full_uz": "X"}, ev_id=3),
    ]
    r = compute_doctor_1st(events, now=_NOW)
    assert r.kind == TrackBStageKind.CLOSED_NEGATIVE
    assert r.full_ru == "X"  # rejection reason replaces the reschedule reason


def test_extension_after_close_ignored():
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.ANALYSIS_RESULT,
            {"previous_event_id": 1, "verdict": "ok"}, ev_id=2),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"}, ev_id=3),
    ]
    assert compute_doctor_1st(events, now=_NOW).kind == TrackBStageKind.CLOSED_SUCCESS
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement** in `compute_doctor_1st.py`: replace `active_event_id: int | None = None` with `chain = EventChain()` (import from `potential.services.track_state.analysis`); scheduled branch calls `chain.start(ev.id)` (drop `active_event_id`); close branch guard becomes `if not chain.accepts(prev): continue` and on close `chain.reset()`; new branch AFTER the scheduled branch:

```python
        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            chain.extend(ev.id)
            state = Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                scheduled_date=parse_iso_date(str(p["new_scheduled_date"])),
                # Head moves so fresh verdict flows (which read
                # card.doctor_1st.scheduled_event_id) chain to the newest event.
                scheduled_event_id=ev.id,
                extension_count=state.extension_count + 1,
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
            )
            logger.debug(
                "doctor_1st_rescheduled", event_id=ev.id, contact_id=ev.contact_id
            )
```

Also update the module docstring ("Closes on ANALYSIS_RESULT **whose previous_event_id is any id in the schedule chain**; ACTION_EXTENDED reschedules on the chain").

- [ ] **Step 4: Run** `pytest tests/potential/services/track_state/ -q` — PASS. **Step 5: Commit** `feat(potential): doctor-1st fold learns ACTION_EXTENDED via EventChain`

### Task B4: `compute_doctor_2nd` learns ACTION_EXTENDED

**Files:**
- Modify: `potential/services/track_state/compute_doctor_2nd.py`
- Test: `tests/potential/services/track_state/test_compute_doctor_2nd.py`

- [ ] **Step 1: Write the failing tests** — the SAME six shapes as Task B3 adapted to `compute_doctor_2nd` / `Doctor2ndState` / `ANALYSIS_DONOR_RESULT` (close via head with `verdict=ok`; stale-id close with `verdict=rejected` asserting `donor_full_*` carries the rejection while `full_ru` is the field the extension wrote), PLUS:

```python
def test_contact_rejected_force_close_ignores_pending_extension_chain():
    # CONTACT_REJECTED while ACTIVE force-closes; a later extension on the old
    # chain stays ignored (chain reset on close).
    events = [
        _ev(EventType.ACTION_SCHEDULED,
            {"kind": "doctor_2nd", "scheduled_date": "2026-06-10"}, ev_id=1),
        _ev(EventType.CONTACT_REJECTED, {"reason_code": "doctor_reject"}, ev_id=2),
        _ev(EventType.ACTION_EXTENDED,
            {"previous_event_id": 1, "new_scheduled_date": "2026-06-20"}, ev_id=3),
    ]
    assert compute_doctor_2nd(events, now=_NOW).kind == TrackBStageKind.CLOSED_SUCCESS
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement** — mirror B3 exactly (chain replaces `active_event_id`; extension branch builds `Doctor2ndState(..., scheduled_event_id=ev.id, extension_count=state.extension_count + 1, full_ru=..., full_uz=...)`; debug event `doctor_2nd_rescheduled`; the `CONTACT_REJECTED` branch calls `chain.reset()`).
- [ ] **Step 4: Run** + **Step 5: Commit** `feat(potential): doctor-2nd fold learns ACTION_EXTENDED via EventChain`

### Task B5: `AnalysisService.reschedule_doctor` + `DoctorRescheduler` Protocol

**Files:**
- Modify: `potential/services/analysis_service.py` (one method, after `save_doctor_2nd_appointment`)
- Modify: `potential/services/protocols.py` (new Protocol next to `AnalysesRescheduler`)
- Modify: `potential/providers/analysis_service.py` (AnyOf += `DoctorRescheduler`)
- Test: `tests/potential/services/test_analysis_service.py` (or the file that tests the other reschedule methods — mirror `reschedule_analyses` tests)

- [ ] **Step 1: Write the failing test:**

```python
async def test_reschedule_doctor_writes_action_extended() -> None:
    writer = AsyncMock()
    writer.append.return_value = 42
    svc = AnalysisService(writer=writer, bulk=AsyncMock(), program_type_writer=AsyncMock())
    eid = await svc.reschedule_doctor(
        contact_id=7, telegram_id=9, previous_event_id=5,
        new_scheduled_date=date(2026, 6, 20), stage="doctor_1st",
        full_ru="Заболела", full_uz="Kasal bo'ldi",
    )
    assert eid == 42
    kwargs = writer.append.call_args.kwargs
    assert kwargs["event_type"] == EventType.ACTION_EXTENDED
    assert kwargs["payload"] == {
        "previous_event_id": 5,
        "new_scheduled_date": "2026-06-20",
        "full_ru": "Заболела",
        "full_uz": "Kasal bo'ldi",
    }
```

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement:**

```python
async def reschedule_doctor(
    self,
    *,
    contact_id: int,
    telegram_id: int,
    previous_event_id: int,
    new_scheduled_date: date,
    stage: Literal["doctor_1st", "doctor_2nd"],
    full_ru: str = "",
    full_uz: str = "",
) -> int:
    # Payload carries NO stage — the matching fold chains by
    # previous_event_id alone (same contract as reschedule_analyses).
    eid = await self._writer.append(
        contact_id=contact_id,
        event_type=EventType.ACTION_EXTENDED,
        payload={
            "previous_event_id": previous_event_id,
            "new_scheduled_date": new_scheduled_date.isoformat(),
            "full_ru": full_ru,
            "full_uz": full_uz,
        },
        created_by=telegram_id,
    )
    logger.info(
        "doctor_rescheduled",
        stage=stage,
        contact_id=contact_id,
        telegram_id=telegram_id,
        event_id=eid,
    )
    return eid
```

Protocol (in `protocols.py`, after `AnalysesRescheduler`):

```python
@runtime_checkable
class DoctorRescheduler(Protocol):
    async def reschedule_doctor(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_scheduled_date: date,
        stage: Literal["doctor_1st", "doctor_2nd"],
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...
```

Provider: import + add to the AnyOf list.

- [ ] **Step 4: Run** `pytest tests/potential/services/ -q` — PASS. **Step 5: Commit** `feat(potential): AnalysisService.reschedule_doctor + DoctorRescheduler Protocol`

### Task B6: callbacks, templates, prompts, keyboards

**Files:**
- Modify: `potential/features/potential_pipeline/callbacks.py` (`TrackBSubAction` += 2)
- Modify: `potential/features/potential_pipeline/templates/doctor_1st_templates.py` (`btn_reschedule`)
- Modify: `potential/features/potential_pipeline/templates/analysis_templates.py` (`SubDonorVerdictTemplates.btn_reschedule`)
- Modify: `potential/features/potential_pipeline/templates/action_prompts.py` (4 prompts)
- Modify: `potential/features/potential_pipeline/render/sub_doctor_1st.py` (keyboard + docstring "5 buttons")
- Modify: `potential/features/potential_pipeline/render/sub_donor_verdict.py` (keyboard 2×2)
- Test: the existing template UZ-branch tests + render/keyboard tests for both sub-cards (grep `tests/potential` for `build_sub_doctor_1st_keyboard` / `build_sub_donor_verdict_keyboard` and update button-count/layout assertions)

- [ ] **Step 1: Write/extend failing tests** — keyboard layout locks (in the existing render test files):

```python
def test_doctor_1st_keyboard_layout() -> None:
    kb = build_sub_doctor_1st_keyboard(contact_id=5).inline_keyboard
    # Owner-fixed: verdicts / reschedule+reject / back alone (design §1.4).
    assert [len(row) for row in kb] == [2, 2, 1]
    texts = [b.text for row in kb for b in row]
    assert texts == ["🟢 Подходит", "🤒 Лечение", "📅 Перенести", "🔴 Не подходит", "◀ Назад"]
    cbs = [b.callback_data for row in kb for b in row]
    assert cbs[2] == TrackBSub(
        action=TrackBSubAction.DOCTOR1_RESCHEDULE, contact_id=5
    ).pack()


def test_donor_verdict_keyboard_layout() -> None:
    kb = build_sub_donor_verdict_keyboard(contact_id=5).inline_keyboard
    # Canonical 2×2 (design §1.3).
    assert [len(row) for row in kb] == [2, 2]
    texts = [b.text for row in kb for b in row]
    assert texts == ["🟢 Подходит", "📅 Перенести", "◀ Назад", "❌ Не подходит"]
```

(Adjust assertion style to the surrounding file; UZ-branch coverage via the templates tests with `_lang_var.set("uz")` per templates rule 11.)

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement:**

`callbacks.py` — append to `TrackBSubAction` (worst case `trkb:doctor1_reschedule:9223372036854775807` = 43 bytes < 64):

```python
    # Doctor sub-cards (doctor-reschedule phase):
    DOCTOR1_RESCHEDULE = "doctor1_reschedule"  # [📅 Перенести] on 🥼 sub-card
    DONOR_RESCHEDULE = "donor_reschedule"  # [📅 Перенести] on 🥼🥼 sub-card
```

Templates — canonical pair VERBATIM (`period_templates.py:63`):

```python
    @staticmethod
    def btn_reschedule() -> str:
        return _t(ru="📅 Перенести", uz="📅 Ko'chirish")
```

(once in `SubDoctor1stTemplates`, once in `SubDonorVerdictTemplates` — templates are per-feature-class; no cross-class import).

`action_prompts.py` (Track B2 / B3 sections; NEW strings — house pattern, flag UZ to owner in handoff):

```python
    @staticmethod
    def doctor_1st_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса врача"),
            uz=_b("Shifokorni ko'chirish sababini yozing"),
        )

    @staticmethod
    def doctor_1st_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))

    @staticmethod
    def doctor_2nd_reschedule_text() -> str:
        return _t(
            ru=_b("Укажите причину переноса 2-го врача"),
            uz=_b("2-shifokorni ko'chirish sababini yozing"),
        )

    @staticmethod
    def doctor_2nd_reschedule_date() -> str:
        return _t(ru=_b("На какую дату перенести?"), uz=_b("Qaysi sanaga ko'chiramiz?"))
```

`sub_doctor_1st.py` keyboard (docstring → "5 buttons … all BLUE"):

```python
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_ok(), A.VERDICT_OK, contact_id=cid),
                _btn(t.btn_treatment(), A.VERDICT_TREATMENT, contact_id=cid),
            ],
            [
                _btn(t.btn_reschedule(), A.DOCTOR1_RESCHEDULE, contact_id=cid),
                _btn(t.btn_rejected(), A.VERDICT_REJECTED, contact_id=cid),
            ],
            [_btn(t.btn_back(), A.RESULT_BACK, contact_id=cid)],
        ],
    )
```

`sub_donor_verdict.py` keyboard:

```python
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(t.btn_donor_ok(), A.DONOR_OK, contact_id=cid),
                _btn(t.btn_reschedule(), A.DONOR_RESCHEDULE, contact_id=cid),
            ],
            [
                _btn(t.btn_back(), A.DONOR_BACK, contact_id=cid),
                _btn(t.btn_donor_rejected(), A.DONOR_REJECTED, contact_id=cid),
            ],
        ],
    )
```

- [ ] **Step 4: Run** `pytest tests/potential/ -q` — PASS. **Step 5: Commit** `feat(potential): 📅 Перенести on doctor sub-cards — callbacks, templates, keyboards`

### Task B7: ACTIVE doctor lines carry the reschedule reason

**Files:**
- Modify: `potential/features/potential_pipeline/render/track_b_doctor_1st_line.py` (ACTIVE branch)
- Modify: `potential/features/potential_pipeline/render/track_b_doctor_2nd_line.py` (ACTIVE branch)
- Modify: `potential/features/potential_pipeline/render/track_b_stage_view.py::build_doctor_1st_active_line` / `build_doctor_2nd_active_line`
- Test: the render test files for those modules (mirror the analyses pattern `track_b_analyses_line.py:33-34`)

- [ ] **Step 1: Write the failing tests:**

```python
def test_doctor_1st_active_line_quotes_reason_only_after_reschedule() -> None:
    plain = Doctor1stState(kind=TrackBStageKind.ACTIVE, scheduled_date=_D)
    extended = Doctor1stState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=_D,
        extension_count=1, full_ru="Заболела", full_uz="Kasal bo'ldi",
    )
    assert build_doctor_1st_lines(plain, _NO_TREATMENT, _TODAY)[0].full_ru == ""
    line = build_doctor_1st_lines(extended, _NO_TREATMENT, _TODAY)[0]
    assert line.full_ru == "Заболела" and line.full_uz == "Kasal bo'ldi"
```

(plus the mirrored doctor_2nd test and the two `track_b_stage_view` builder tests).

- [ ] **Step 2: Run** — FAIL. **Step 3: Implement** — ACTIVE branches gain (analyses pattern verbatim):

```python
        return [
            TrackLine(
                sort_date=state.scheduled_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru if state.extension_count > 0 else "",
                full_uz=state.full_uz if state.extension_count > 0 else "",
            )
        ]
```

and in `track_b_stage_view.py` the two builders pass the same conditional pair into `_active_line(..., full_ru=..., full_uz=...)`.

- [ ] **Step 4: Run** `pytest tests/potential/ -q` — PASS. **Step 5: Commit** `feat(potential): doctor ACTIVE lines show reschedule reason in expandable quote`

### Task B8: ONE parameterized flow factory + wiring + flow tests

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py`
- Modify: `potential/features/potential_pipeline/handlers/__init__.py` (imports; `_TEXT_INPUT_GROUPS` += 2 SGs; docstring count 20→22; include both routers after the doctor entry pickers — `create_stale_flow_button_router()` MUST stay last)
- Test: `tests/potential/features/potential_pipeline/handlers/track_b/test_doctor_reschedule_flow.py`

- [ ] **Step 1: Write the failing structure tests** (mirror `test_analyses_reschedule_flow.py`):

```python
"""doctor_reschedule compound flow — ONE factory, two configs."""

from __future__ import annotations

import pytest

from potential.features.potential_pipeline.handlers.track_b.doctor_reschedule_flow import (  # noqa: E501
    DOCTOR_1ST_RESCHEDULE_CONFIG,
    DOCTOR_2ND_RESCHEDULE_CONFIG,
    Doctor1stRescheduleSG,
    Doctor2ndRescheduleSG,
    create_doctor_reschedule_router,
)


@pytest.mark.parametrize(
    "config", [DOCTOR_1ST_RESCHEDULE_CONFIG, DOCTOR_2ND_RESCHEDULE_CONFIG]
)
def test_router_registers_handlers(config) -> None:
    """Parent: stage1_input + stage1_confirm + stage1_cancel + stage2_calendar
    + stage2_cancel — same shape as analyses_reschedule_flow."""
    router = create_doctor_reschedule_router(config)
    assert router.name == config.router_name
    assert len(router.message.handlers) == 1
    assert len(router.callback_query.handlers) == 4
    assert len(router.sub_routers) == 1


def test_sgs_are_distinct_and_complete() -> None:
    assert Doctor1stRescheduleSG is not Doctor2ndRescheduleSG
    for sg in (Doctor1stRescheduleSG, Doctor2ndRescheduleSG):
        for name in ("waiting_input", "waiting_normalizing",
                     "waiting_llm_review", "waiting_new_date"):
            assert hasattr(sg, name)


def test_configs_target_their_stage() -> None:
    assert DOCTOR_1ST_RESCHEDULE_CONFIG.stage == "doctor_1st"
    assert DOCTOR_2ND_RESCHEDULE_CONFIG.stage == "doctor_2nd"
```

- [ ] **Step 2: Run** — FAIL (no module). **Step 3: Implement the factory file** — the body is `analyses_reschedule_flow.py` with config lookups substituted; FULL file:

```python
"""[📅 Перенести] doctor 1st / 2nd compound 2-stage flow — ONE factory, 2 configs.

Mirror of analyses_reschedule_flow.py (handlers.md §37): stage 1 = reason text
→ LLM normalize → confirm/✏️ (writes ZERO DB events); stage 2 = calendar →
AnalysisService.reschedule_doctor (ACTION_EXTENDED on the schedule chain) →
repost main card. CANCEL at any step re-renders the SOURCE sub-card via
state.set_state(None) (§33/§34). Stays in potential (uses
RedisPotentialSession / repost_main_card_fresh) — NOT libs. Migrating the 5
older reschedule flows onto this factory is a follow-up candidate, not this
phase.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts, static_prompt
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    TrackContext,
    make_flow_screen_builder,
    show_stage2_calendar,
)
from potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from potential.features.potential_pipeline.render.sub_doctor_1st import (
    fire_and_forget_sub_doctor_1st_render,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from potential.features.potential_pipeline.templates.action_prompts import (
    ActionPrompts,
)
from potential.flows.text_input_cli import (
    handle_confirm_callback,
    start_cli_normalization,
)
from potential.models.card_data import PotentialCardData
from potential.providers.normalizer import NormalizerProcessManager
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, DoctorRescheduler

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


class Doctor1stRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_new_date = State()


class Doctor2ndRescheduleSG(StatesGroup):
    waiting_input = State()
    waiting_normalizing = State()
    waiting_llm_review = State()
    waiting_new_date = State()


@dataclass(frozen=True, slots=True)
class DoctorRescheduleConfig:
    stage: Literal["doctor_1st", "doctor_2nd"]
    states: type[StatesGroup]
    entry_action: TrackBSubAction
    track_context: TrackContext
    reason_prompt: Callable[[], str]
    date_title: Callable[[], str]
    event_context: str
    read_scheduled_event_id: Callable[[PotentialCardData], int | None]
    fire_source_subcard_render: Callable[..., None]
    router_name: str
    no_active_event: str


DOCTOR_1ST_RESCHEDULE_CONFIG = DoctorRescheduleConfig(
    stage="doctor_1st",
    states=Doctor1stRescheduleSG,
    entry_action=TrackBSubAction.DOCTOR1_RESCHEDULE,
    track_context="doctor_1st",
    reason_prompt=ActionPrompts.doctor_1st_reschedule_text,
    date_title=ActionPrompts.doctor_1st_reschedule_date,
    event_context="причина переноса врача",
    read_scheduled_event_id=lambda card: card.doctor_1st.scheduled_event_id,
    fire_source_subcard_render=fire_and_forget_sub_doctor_1st_render,
    router_name="doctor_1st_reschedule_flow",
    no_active_event="doctor_1st_reschedule_no_active_appointment",
)

DOCTOR_2ND_RESCHEDULE_CONFIG = DoctorRescheduleConfig(
    stage="doctor_2nd",
    states=Doctor2ndRescheduleSG,
    entry_action=TrackBSubAction.DONOR_RESCHEDULE,
    track_context="doctor_2nd",
    reason_prompt=ActionPrompts.doctor_2nd_reschedule_text,
    date_title=ActionPrompts.doctor_2nd_reschedule_date,
    event_context="причина переноса 2-го врача",
    read_scheduled_event_id=lambda card: card.doctor_2nd.scheduled_event_id,
    fire_source_subcard_render=fire_and_forget_sub_donor_verdict_render,
    router_name="doctor_2nd_reschedule_flow",
    no_active_event="doctor_2nd_reschedule_no_active_appointment",
)


def create_doctor_reschedule_router(cfg: DoctorRescheduleConfig) -> Router:
    text_cfg = TextInputLLMConfig(
        states=cfg.states,
        entry_filter=TrackBSub.filter(F.action == cfg.entry_action),
        prompt_text=static_prompt(cfg.reason_prompt),
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context=cfg.track_context),
    )
    waiting_input = text_cfg.state("waiting_input")
    waiting_llm_review = text_cfg.state("waiting_llm_review")
    waiting_new_date = text_cfg.state("waiting_new_date")

    parent = Router(name=cfg.router_name)
    parent.include_router(create_text_input_llm_router(text_cfg))

    @parent.message(waiting_input, F.text)
    @inject
    async def stage1_input(
        msg: Message,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        bot: FromDishka[Bot],
    ) -> None:
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context=cfg.event_context,
        )

    @parent.callback_query(
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
        StateFilter(waiting_llm_review),
    )
    @inject
    async def stage1_confirm(
        cb: CallbackQuery,
        state: FSMContext,
        process_manager: FromDishka[NormalizerProcessManager],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await handle_confirm_callback(cb, state, bot, process_manager)
        if ctx is None:
            return
        await state.update_data(
            reason_full_ru=ctx.full_ru,
            reason_full_uz=ctx.full_uz,
        )
        await state.set_state(waiting_new_date)
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context=cfg.track_context,
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
            title_text=cfg.date_title(),
        )
        if calendar_msg:
            await state.update_data(calendar_msg_id=calendar_msg.message_id)

    @parent.callback_query(
        StateFilter(waiting_input, waiting_llm_review),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage1_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        logger.info(
            "normalizer_cancelled",
            tid=telegram_id,
            contact_id=entity_id,
            correction_count=int(data.get("correction_count", 0)),
        )
        await state.set_state(None)
        if cli_msg_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, cli_msg_ids)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        cfg.fire_source_subcard_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(waiting_new_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        rescheduler: FromDishka[DoctorRescheduler],
        card_fetcher: FromDishka[CardFetcher],
        pot_session: FromDishka[RedisPotentialSession],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        full_ru = str(data.get("reason_full_ru", ""))
        full_uz = str(data.get("reason_full_uz", ""))

        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        prev = cfg.read_scheduled_event_id(card)
        if prev is None:
            # Race guard: a verdict landed while the flow was open — the stage
            # is no longer ACTIVE; write nothing (mirror analyses :205-213).
            logger.warning(
                cfg.no_active_event,
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await rescheduler.reschedule_doctor(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_scheduled_date=chosen.date(),
            stage=cfg.stage,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        await repost_main_card_fresh(
            bot,
            pot_session,
            telegram_id=telegram_id,
            card=card2,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=[i for i in [calendar_msg_id, *cli_msg_ids] if i],
            webapp_url=settings.call.webapp_url,
        )

    @parent.callback_query(
        StateFilter(waiting_new_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        calendar_msg_id = int(data.get("calendar_msg_id", 0))
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
        if delete_ids:
            with contextlib.suppress(*_TG_ERRORS):
                await bot.delete_messages(telegram_id, delete_ids)
        cfg.fire_source_subcard_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = [
    "DOCTOR_1ST_RESCHEDULE_CONFIG",
    "DOCTOR_2ND_RESCHEDULE_CONFIG",
    "Doctor1stRescheduleSG",
    "Doctor2ndRescheduleSG",
    "DoctorRescheduleConfig",
    "create_doctor_reschedule_router",
]
```

Note: `stage1_cancel` keeps the `normalizer_cancelled` event name (same as every other flow — it is an analytics key, do not fork it per stage; `contact_id` + the bound contextvars attribute it).

- [ ] **Step 4: Wire `handlers/__init__.py`:** import block (factory + both configs + both SGs); `_TEXT_INPUT_GROUPS` gains `Doctor1stRescheduleSG, Doctor2ndRescheduleSG` (docstring: "22 SGs * 3 states = 66 registrations"); in `register_all` after `create_doctor_2nd_entry_picker_router()`:

```python
    parent.include_router(
        create_doctor_reschedule_router(DOCTOR_1ST_RESCHEDULE_CONFIG)
    )
    parent.include_router(
        create_doctor_reschedule_router(DOCTOR_2ND_RESCHEDULE_CONFIG)
    )
```

- [ ] **Step 5: Run the drift-locks + suite:** `pytest tests/libs/middleware/test_content_filter_drift.py tests/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py tests/potential/ -q` — PASS. (The cancel lock auto-globs `*reschedule*.py`; both CANCEL handlers above carry `StateFilter` — §34. The content-filter lock walks every `StatesGroup` subclass — covered by the `_TEXT_INPUT_GROUPS` registration.)
- [ ] **Step 6: Commit** `feat(potential): doctor reschedule compound flow — ONE factory, two configs, wired`

### Task B9: flow-level integration tests — schedule→reschedule→verdict

**Files:**
- Test: extend `tests/potential/features/potential_pipeline/handlers/track_b/test_doctor_reschedule_flow.py` (or a sibling integration file matching how `verdict_ok` / `donor_verdict_ok` are integration-tested — mirror the harness those files use)

- [ ] **Step 1: Write the tests** (design §5 — MANDATORY pair, both stages):
  - `test_doctor_1st_verdict_closes_after_reschedule` — seed events `ACTION_SCHEDULED(doctor_1st)` + `ACTION_EXTENDED(chain)`; drive the verdict-OK flow (or call its service write path with `card.doctor_1st.scheduled_event_id`); assert the re-fetched card folds to CLOSED_SUCCESS.
  - `test_doctor_1st_verdict_with_stale_pre_reschedule_id_closes` — write the verdict event carrying the ORIGINAL schedule id; assert CLOSED.
  - Mirror both for doctor_2nd via `ANALYSIS_DONOR_RESULT`.
  - `test_reschedule_race_no_active_appointment_writes_nothing` — fold the card to CLOSED before stage-2; assert WARN event emitted (capture_logs) and no `ACTION_EXTENDED` written.
  These can be served by the fold + service layers wired together (real fold, mocked writer capturing payloads) if the MockTelegramBot harness for track_b flows is heavier than the house pattern — match whatever `test_analyses_reschedule_flow.py`'s neighbours (e.g. `tests/potential/.../track_b/` integration files) actually do; the FOLD-level both-id closures are already locked by B3/B4.
- [ ] **Step 2: Run** `pytest tests/potential/ -q` — PASS. **Step 3: Commit** `test(potential): schedule→reschedule→verdict closes — fresh head + stale id, both doctor stages`

---

# PART C — spec sync (FINAL task) + gate

### Task C1: spec sync — both designs' §7 + re-review additions

**Files (docs only — grep each for stale claims while editing):**
- Modify: `docs/call/system/batch-distribution.md` — replace §"Hard cap of 10 + ad-intake assignment + parking" with §"Ad-intake assignment — pool-only, no cap" per AD4 design §7 (intake assigns to ACTIVE pool manager of the channel, least-recently-assigned by source `max(assigned_at)`, ignoring load; cap applies to batch BUILDS only; empty pool → park `no_active_receiver`; parked drained newest-first ONLY by pool builds — priority step gated by flag, `assign_batch` excludes fresh ads via migration 016 `p_ad_sources` from `AD_SOURCES`; «Новый список» release→re-grab cycle; `resume_batch` renders ≤10, overflow invisible until next build, all-fresh-ads edge → cursor 0; advisory-lock note stays).
- Modify: `docs/call/system/batch-list.md` — the "Ordering — fresh ad leads first" paragraph: priority step now runs only for pool-flagged managers (`AdPoolSourcesReader` → `assign_priority_batch(tg, BATCH_SIZE, sources)`), `resume_batch` trims to `BATCH_SIZE`.
- Verify (likely no edit): `docs/call/batch-list.md` — "at most 10" + "ads first" promises stay TRUE; grep `cap|park|overflow` for stale wording.
- Modify: `docs/ad_telegram/system/ad-intake.md` — §"Round-robin — per-pool, per-source, capped at BATCH_SIZE" → retitle "Round-robin — pool-only, per-source, no cap" (single-tier, no under-cap filter, no pool B); the park paragraph (drop the "AD4 will change this" note, describe pool-empty-only parking + both gates); the logging line (`ad_lead_parked` reason `no_active_receiver` only); the W2-forward paragraph (extend: W2 adds its column to `POOL_FLAG_SOURCES` in `libs/ad_intake/pool_flags.py` — the whitelist derives from it).
- Verify (likely no edit): `docs/ad_telegram/ad-intake.md` — outcome wording is outcome-based (named reply whenever ≥1 pool manager active; generic = empty pool); confirm no cap/parking leak into manager prose.
- Modify: `docs/potential/track-b.md` (manager skill, ENGLISH + RU/UZ tables rules) — doctor-1st sub-card §: mock-up gains `[📅 Reschedule]` per owner layout (rows: OK+Treatment / Reschedule+Rejected / Back), remove "There is no Reschedule on the doctor sub-card"; donor sub-card §: 2×2 mock-up, remove the no-reschedule sentence; behaviour prose: reschedule asks a reason → tidies it → confirm → calendar; the doctor line shows the reason in the expandable quote after a reschedule (card AND list); available only while the visit awaits a verdict; reschedules unlimited, reason overwritten. "All strings" additions: `📅 Перенести / 📅 Ko'chirish` is ALREADY in the table iff the analyses/period rows carry it — ONE STRING = ONE TABLE: reference the button by emoji+English in prose, add the TWO new prompt rows (`Укажите причину переноса врача` / `Shifokorni ko'chirish sababini yozing`, `Укажите причину переноса 2-го врача` / `2-shifokorni ko'chirish sababini yozing`) with UZ VERBATIM from `action_prompts.py`. Keep ≤500 lines.
- Modify: `docs/potential/system/track-b.md` — §Doctor 1st + §Doctor 2nd fold paragraphs (+`ACTION_EXTENDED(previous_event_id ∈ chain, new_scheduled_date, full_*)` — chain via shared `EventChain`, head re-chaining, `extension_count+1`, reason overwritten; close accepts ANY chain id); keyboards (5 / 4 buttons + the new actions); models (+extension_count, doctor_2nd +full_*); ACTIVE-line full_* rule; file table gains `doctor_reschedule_flow.py` (ONE factory, two configs); line 77 payload-keys sentence gains `new_scheduled_date` (doctors).
- Modify: `docs/potential/system/events-catalog.md` — Track B table: new row `action_extended` (doctor chain) | `previous_event_id`, `new_scheduled_date`, `full_*` | reschedule doctor 1st / 2nd.
- Modify: `docs/potential/system/logging-events.md` — add `doctor_rescheduled` (stage field), `doctor_1st_reschedule_no_active_appointment`, `doctor_2nd_reschedule_no_active_appointment`; `docs/call/` / ad logging registry: `ad_lead_parked` reason set shrinks to `no_active_receiver` (update wherever the old reasons are listed — grep `all_full\|no_active_trainee` across `docs/`).

- [ ] **Step 1: Edit all files above.** Grep before each edit: `grep -rn "all_full\|no_active_trainee\|under-cap\|pool B\|pool-B" docs/` and `grep -rn "no reschedule\|There is no Reschedule" docs/potential/` — fix every hit.
- [ ] **Step 2: Run the docs drift-locks:** `pytest tests/libs/docs/ tests/libs/scripts/ -q` — PASS (English-only locks, banner, ONE-STRING-ONE-TABLE, ≤500 lines).
- [ ] **Step 3: Commit** `docs: spec sync — pool-only ad assignment + doctor reschedule (AD4 final task)`

### Task C2: full gate + handoff

- [ ] **Step 1:** `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/ad_telegram/ -q` — all green; `git status` — tree clean apart from this phase's commits (NEVER sweep stranger files).
- [ ] **Step 2:** Output the handoff message (next step = Post-work in a fresh session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`, strict order). Include the watch-outs: NOT deployed (deploy only on Ruslan's explicit order); two new UZ prompt strings authored (owner review); migration 016 applies automatically at next boot; backlog row deletion happens only at phase completion.

## Self-review (done while writing)

- Spec coverage: AD4 decisions 1-9 → A2 (1,2,3), A6/A4 (5a/5b), A7 (4), design §2.6 → A4 test `test_called_ad_lead_recycles_normally`, §2.7 → same `_pick_seat` path (A2 tests cover refresh via `_OBZVON_STAGE` branch), §2.8 out of scope, decision 9 → A9. Doctor §1.1-1.7 → B5-B8; §3 chain mechanism → B1/B3/B4; §5 edge cases → B3/B4/B8/B9; §7 specs → C1.
- No placeholders: every code step carries the actual code; tests reference real fixtures (`test_pool`, `_ev`, `_make_service`) verified against the repo this session.
- Type consistency: `get_ad_pool_sources -> frozenset[str]` used identically in A5/A6; `reschedule_doctor(stage=...)` matches B5 Protocol and B8 call; `DoctorRescheduleConfig` field names match both configs and all factory uses; `new_scheduled_date` payload key consistent across B3/B4/B5/C1.
