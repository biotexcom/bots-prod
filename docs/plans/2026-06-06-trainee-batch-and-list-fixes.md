# Trainee call-list fixes (F1 + F3) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task IN MAIN CONTEXT (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the trainee call-list hold **at most 10** contacts (cap ad-intake assignment + park the overflow as recyclable `new`/`NULL`), collapse the two near-identical batch buttons into one always-visible 🔄 button with three outcomes, render regular DB contacts with a 📇 icon instead of a running number, and paint every obzvon contact-card button blue (`primary`).

**Architecture:** F1 is a query + INSERT-status change in `libs/ad_intake` (no migration): the seat query reports each manager's `status='assigned'` count, the round-robin drops full seats, and a global advisory xact-lock makes count→assign atomic so the cap can never be exceeded under concurrent webhooks. Overflow leads are parked (`status='new'`, `assigned_to=NULL`) — already auto-picked by `assign_priority_batch` (migration 010). The trainee render merges two handlers into one `next_batch` action and swaps sequence numbers for 📇. F3 is a one-line-per-button `style="primary"` addition on the card.

**Tech Stack:** Python 3.13, aiogram 3.27 (Bot API 9.6 — colored buttons fully supported), asyncpg, Dishka, Redis, pytest-asyncio + MockTelegramBot + real Postgres (repo tests) + fakeredis.

---

## Read before executing (skill audit trail — MANDATORY)

Skills **READ** in main context for this plan:
- `postgres-patterns` — F1 adds a per-manager count subquery, a global advisory xact-lock (§19), and changes INSERT/UPDATE status; cap-atomicity is a concurrency concern.
- `error-handling-patterns` — ad-intake park path + narrow except discipline; no silent failure.
- `telegram-features` — colored buttons are Bot API 9.4+/aiogram 3.25+ (`style="primary"`, orthogonal to action fields incl. `web_app`); callback_data 64-byte budget for the new merged action; `callback.answer` toast vs `show_alert`.
- `python-testing-strategies` — TDD rhythm, MockTelegramBot handler tests, real-DB repo tests, AsyncMock service tests.
- `structured-logging` — new business events (`ad_lead_parked`, `next_batch_started/completed`); flow drift-lock needs BOTH start+complete; behaviour capture is inherited (no hand-logging buttons/toasts).
- `python-layered-architecture` — `BATCH_SIZE` cap must move to `libs/` (libs must not import a feature project); handler stays thin → service.

Skills **SKIPPED** with proof:
- `async-python-patterns` — F1/F3 add no new task lifecycle / cancellation / supervised loop (the existing `fire_and_forget_batch_render` is reused unchanged). (F2's plan uses it.)
- `redis-patterns` — F1/F3 touch no new Redis keys (the batch + fresh-ad set persist via existing `RedisTraineeSession` methods, unchanged).
- `python-design-patterns` — no new abstraction/hierarchy; round-robin strategy + repo Protocol already exist and are reused.
- `python-performance` — no hot loop / data-structure choice; cap count is one indexed subquery (existing `assigned_to` index covers it).
- `fastapi-patterns` — no new routes/schemas; the intake webhook already exists, only repo/service internals change.
- `docker-patterns` / `docker-networking-images` — no infra change.
- `test-quality` — runs in post-work `/test-quality`, not plan authoring.

## Re-review of the drafted specs ("what did we miss?")

Confirmed against code while planning (design §"edge-case ledger"):
- **Edge #8 (what the cap counts) — VERIFIED:** `mark_called` sets `status='called'` (`call_bot/repositories/contact_repo.py:162`) and disposition does not restore `'assigned'`. So a processed contact leaves `status='assigned'` → the cap (counting `status='assigned'`) == currently-held *unprocessed* slots. Every batch build path already caps at `BATCH_SIZE` (`build_priority_batch`, `resume_batch`), so once ad-intake can no longer assign an 11th `assigned` row, the visible list can never exceed 10. **No defensive trim** in `resume_batch` (design edge #1) is therefore safe.
- **Edge #4 (parked lead recycles) — VERIFIED:** `assign_priority_batch` (migration 010) selects ad-source rows `WHERE ... AND assigned_to IS NULL AND status='new'` newest-first → parked leads flow into the next build. No new migration needed.
- **Fresh-ad icon is a custom emoji, not `⏰`:** `render_batch.py` paints fresh ad leads with `icon_custom_emoji_id=TELEGRAM_EMOJI_ID` and `text=" "`. The design's "⏰" is shorthand; this plan keeps the custom emoji unchanged and only replaces the *numeric* text of non-fresh contacts with `📇`.
- **`BatchFetcher`** Protocol already exposes both `release_and_get_batch` and `load_batch` (both old handlers inject it), so the merged handler needs no new dependency.
- **Open point 3 (label):** keep `🔄 Новый список` / `🔄 Yangi ro'yxat` (already blue, already 🔄) for the merged button. No label change.
- **Open point 2 (`refresh.md`):** folded into `batch-list.md`; `docs/call/refresh.md` retired in the final task.
- **Open point 4 (index):** no extra index — the count subquery groups `call_bot.contacts` by `assigned_to WHERE status='assigned'`; the existing `assigned_to` index plus the small table size make this an indexed group; no new index added.

---

## File Map

**F1 — cap + park + single button + 📇:**
- `libs/common/constants.py` — **Create.** Single-source `BATCH_SIZE` (the cap) + `AD_ASSIGN_ADVISORY_LOCK_KEY`.
- `call_bot/common/constants.py` — **Modify.** Re-export `BATCH_SIZE` from libs (no duplicate literal).
- `libs/ad_intake/models.py` — **Modify.** `ManagerSeat` gains `assigned_count: int`.
- `libs/ad_intake/repo.py` — **Modify.** `_seats` selects `assigned_count`; `create_ad_contact_on_conn` / `refresh_ad_contact_on_conn` write `status='new'` when `assigned_to IS NULL`; new `lock_ad_assignment_on_conn`.
- `libs/ad_intake/protocols.py` — **Modify.** Add `lock_ad_assignment_on_conn` to `AdIntakeRepo`.
- `libs/ad_intake/service.py` — **Modify.** Advisory lock at tx start; `_pick_seat` drops full seats + returns "had any active seat"; `ad_lead_parked` log.
- `call_bot/features/trainee/callbacks.py` — **Modify.** Replace `new_batch`/`refresh_batch` with one `next_batch` action (doc comment).
- `call_bot/features/trainee/templates/batch_list.py` — **Modify.** New `must_process_all_first()` toast; remove now-unused `btn_refresh_batch` / `batch_no_free_contacts` usages (keep `btn_new_batch` as merged label).
- `call_bot/features/trainee/render_batch.py` — **Modify.** 📇 for non-fresh; single always-visible `next_batch` button in both populated + empty paths.
- `call_bot/features/trainee/handlers/batch.py` — **Modify.** Collapse `on_new_batch` + `on_refresh_batch` into one `on_next_batch`.

**F3 — card buttons primary:**
- `call_bot/features/trainee/render_card.py` — **Modify.** `style="primary"` on every button in `build_card_keyboard` + `build_disposition_keyboard`.
- `tests/mock_server/` — **Modify if needed.** Confirm a `web_app` button carrying `style` validates; add a mock-feature test + `/mock-sync`.

**Specs (final task):**
- `docs/call/batch-list.md` (+ retire `docs/call/refresh.md`), `docs/call/calling.md`, `docs/call/disposition.md` + their `docs/call/system/*` twins; events catalog.

**Tests created/modified:**
- `tests/libs/common/test_constants.py`, `tests/libs/ad_intake/test_cap_and_park.py`, `tests/libs/ad_intake/test_seats_assigned_count.py` (real DB), `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py`, `tests/call_bot/features/trainee/handlers/test_next_batch.py`, `tests/call_bot/features/trainee/test_render_card_primary.py`, `tests/mock_server/tests/test_styled_webapp_button.py`, `tests/call_bot/services/test_next_batch_logging.py`.

---

## Task 1: Move the cap constant to `libs/` (single source of truth)

**Files:**
- Create: `libs/common/constants.py`
- Modify: `call_bot/common/constants.py`
- Test: `tests/libs/common/test_constants.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/common/test_constants.py
from call_bot.common.constants import BATCH_SIZE as CALL_BATCH_SIZE
from libs.common.constants import AD_ASSIGN_ADVISORY_LOCK_KEY, BATCH_SIZE


def test_cap_is_ten_and_single_sourced():
    assert BATCH_SIZE == 10
    # call_bot re-exports the SAME object (no duplicate literal).
    assert CALL_BATCH_SIZE is BATCH_SIZE


def test_advisory_lock_key_is_a_stable_bigint():
    assert isinstance(AD_ASSIGN_ADVISORY_LOCK_KEY, int)
    assert -(2**63) <= AD_ASSIGN_ADVISORY_LOCK_KEY < 2**63
```

- [ ] **Step 2: Run — expect FAIL** (`ModuleNotFoundError: libs.common.constants`)

Run: `pytest tests/libs/common/test_constants.py -v`

- [ ] **Step 3: Create `libs/common/constants.py`**

```python
from typing import Final

# The trainee call-list hard cap. Single source of truth — call_bot re-exports
# this so libs/ad_intake can enforce the cap without importing a feature project
# (monorepo boundary). A trainee holds at most this many status='assigned'
# (unprocessed) contacts; a processed contact becomes 'called' and frees a slot.
BATCH_SIZE: Final[int] = 10

# Fixed key for pg_advisory_xact_lock — serializes the count→assign critical
# section of ad-intake so two concurrent webhooks cannot both fill the last slot.
AD_ASSIGN_ADVISORY_LOCK_KEY: Final[int] = 778_866_001
```

- [ ] **Step 4: Modify `call_bot/common/constants.py` to re-export**

```python
from typing import Final

from libs.common.constants import BATCH_SIZE  # re-export — single source

DB_SCHEMA: Final[str] = "call_bot"

__all__ = ["BATCH_SIZE", "DB_SCHEMA"]
```

- [ ] **Step 5: Run — expect PASS**, then run the call_bot batch tests to confirm the re-export didn't break imports.

Run: `pytest tests/libs/common/test_constants.py tests/call_bot/services -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add libs/common/constants.py call_bot/common/constants.py tests/libs/common/test_constants.py
git commit -m "refactor(cap): move BATCH_SIZE to libs/ as single-source cap + advisory lock key"
```

---

## Task 2: `ManagerSeat.assigned_count` + seat query reports it

**Files:**
- Modify: `libs/ad_intake/models.py`
- Modify: `libs/ad_intake/repo.py` (`_seats`)
- Test: `tests/libs/ad_intake/test_seats_assigned_count.py` (real DB)

- [ ] **Step 1: Write the failing test** (real Postgres — mirror existing ad_intake repo tests for fixtures/cleanup)

```python
# tests/libs/ad_intake/test_seats_assigned_count.py
import pytest

from libs.ad_intake.repo import AdIntakeRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def _mk_manager(conn, tid: int, *, active=True, ad=True):
    await conn.execute(
        """INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active,
               receives_ad_leads)
           VALUES ($1, $2, 'trainee', $3, $4)""",
        tid, f"m{tid}", active, ad,
    )


async def _mk_assigned(conn, tid: int, n: int) -> None:
    for _ in range(n):
        await conn.execute(
            """INSERT INTO call_bot.contacts (status, assigned_to, assigned_at, source)
               VALUES ('assigned', $1, now(), 'telegram_ad')""",
            tid,
        )


async def test_seats_report_assigned_count(test_pool, cleanup_pg):
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        await _mk_manager(conn, 5001)
        await _mk_assigned(conn, 5001, 3)
        seats = await repo.get_ad_receiver_seats_on_conn(
            conn, pool_flag_column="receives_ad_leads", recency_source="telegram_ad"
        )
    seat = next(s for s in seats if s.telegram_id == 5001)
    assert seat.assigned_count == 3


async def test_seat_with_no_assigned_counts_zero(test_pool, cleanup_pg):
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        await _mk_manager(conn, 5002)
        seats = await repo.get_active_seats_on_conn(conn, recency_source="telegram_ad")
    seat = next(s for s in seats if s.telegram_id == 5002)
    assert seat.assigned_count == 0
```

> NOTE for executor: confirm the real fixtures are `test_pool` + `cleanup_pg` by reading an existing file under `tests/libs/ad_intake/` (e.g. the W1 cap/trash tests). Match their fixture names and the `managers` insert columns exactly (role/is_active/receives_ad_leads).

- [ ] **Step 2: Run — expect FAIL** (`TypeError: ManagerSeat.__init__() ... unexpected keyword 'assigned_count'` or AttributeError)

Run: `pytest tests/libs/ad_intake/test_seats_assigned_count.py -v`

- [ ] **Step 3: Add the field to `ManagerSeat`**

```python
# libs/ad_intake/models.py — ManagerSeat
@dataclass(frozen=True, slots=True)
class ManagerSeat:
    """A round-robin candidate: who, what name, last ad-lead assignment, load."""

    telegram_id: int
    pseudonym: str
    last_assigned_at: datetime | None
    assigned_count: int  # current status='assigned' rows this manager holds
```

- [ ] **Step 4: Report it from `_seats`**

```python
# libs/ad_intake/repo.py — _seats: add the load subquery + select assigned_count
        pool_filter = f"AND m.{pool_flag_column}" if pool_flag_column else ""
        rows = await conn.fetch(
            f"""SELECT m.telegram_id, m.pseudonym, last.last_at AS last_assigned_at,
                       coalesce(load.n, 0) AS assigned_count
                FROM call_bot.managers m
                LEFT JOIN (
                    SELECT assigned_to, max(assigned_at) AS last_at
                    FROM call_bot.contacts
                    WHERE source = $1 AND assigned_to IS NOT NULL
                    GROUP BY assigned_to
                ) last ON last.assigned_to = m.telegram_id
                LEFT JOIN (
                    SELECT assigned_to, count(*) AS n
                    FROM call_bot.contacts
                    WHERE status = 'assigned' AND assigned_to IS NOT NULL
                    GROUP BY assigned_to
                ) load ON load.assigned_to = m.telegram_id
                WHERE m.is_active {pool_filter}""",
            recency_source,
        )
        return [
            ManagerSeat(
                telegram_id=r["telegram_id"],
                pseudonym=r["pseudonym"],
                last_assigned_at=r["last_assigned_at"],
                assigned_count=r["assigned_count"],
            )
            for r in rows
        ]
```

- [ ] **Step 5: Run — expect PASS.** Also run the existing ad_intake repo/service tests (every `ManagerSeat(...)` constructor in tests now needs `assigned_count` — fix those constructions; they will fail loudly).

Run: `pytest tests/libs/ad_intake -v`
Expected: some existing tests fail on the new required field → add `assigned_count=0` to their `ManagerSeat(...)` builders, re-run to green.

- [ ] **Step 6: Commit**

```bash
git add libs/ad_intake/models.py libs/ad_intake/repo.py tests/libs/ad_intake/
git commit -m "feat(ad-intake): seats report per-manager assigned_count"
```

---

## Task 3: Cap filter + parking in `_pick_seat` (round-robin unchanged otherwise)

**Files:**
- Modify: `libs/ad_intake/service.py`
- Test: `tests/libs/ad_intake/test_cap_and_park.py` (unit, mock repo)

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/ad_intake/test_cap_and_park.py
from unittest.mock import AsyncMock

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import ManagerSeat
from libs.ad_intake.service import IntakeService

_CH = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x")


def _seat(tid, count, last=None):
    return ManagerSeat(telegram_id=tid, pseudonym=f"m{tid}", last_assigned_at=last, assigned_count=count)


async def test_full_seat_excluded_under_cap_seat_chosen():
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = [_seat(1, 10), _seat(2, 9)]
    svc = IntakeService(repo)
    seat, had_active = await svc._pick_seat(object(), _CH)
    assert seat.telegram_id == 2  # the only under-cap seat
    assert had_active is True


async def test_all_full_parks_with_all_full_reason():
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = [_seat(1, 10)]
    repo.get_active_seats_on_conn.return_value = [_seat(1, 10)]
    svc = IntakeService(repo)
    seat, had_active = await svc._pick_seat(object(), _CH)
    assert seat is None
    assert had_active is True  # active seats existed but all at cap


async def test_no_active_trainee_parks_with_no_active_reason():
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = []
    repo.get_active_seats_on_conn.return_value = []
    svc = IntakeService(repo)
    seat, had_active = await svc._pick_seat(object(), _CH)
    assert seat is None
    assert had_active is False
```

- [ ] **Step 2: Run — expect FAIL** (`_pick_seat` returns a `ManagerSeat | None`, not a tuple → unpack error)

Run: `pytest tests/libs/ad_intake/test_cap_and_park.py -v`

- [ ] **Step 3: Rewrite `_pick_seat` to filter under-cap + return "had any active seat"**

```python
# libs/ad_intake/service.py
from libs.common.constants import BATCH_SIZE  # add to imports

    def _under_cap(self, seats: list[ManagerSeat]) -> list[ManagerSeat]:
        # Round-robin order is unchanged; we only drop seats already at the cap.
        return [s for s in seats if s.assigned_count < BATCH_SIZE]

    async def _pick_seat(
        self, conn: object, channel: Channel
    ) -> tuple[ManagerSeat | None, bool]:
        pool_a = await self._repo.get_ad_receiver_seats_on_conn(
            conn,
            pool_flag_column=channel.pool_flag_column,
            recency_source=channel.source,
        )
        seat = pick_least_recently_assigned(self._under_cap(pool_a))
        if seat is not None:
            return seat, True
        pool_b = await self._repo.get_active_seats_on_conn(
            conn, recency_source=channel.source
        )
        seat = pick_least_recently_assigned(self._under_cap(pool_b))
        # `had_active` distinguishes "all seats full" from "no active trainee at
        # all" for the ad_lead_parked reason (Task 5).
        return seat, bool(pool_b)
```

- [ ] **Step 4: Update the two call sites in `submit` / `_create` to unpack the tuple**

```python
# in submit(), the _OBZVON_STAGE refresh branch:
                seat, _had_active = await self._pick_seat(conn, channel)
                assigned_to = seat.telegram_id if seat else None
```

```python
# in _create():
    async def _create(self, conn, channel, name, age, dialable, phone) -> IntakeOutcome:
        seat, had_active = await self._pick_seat(conn, channel)
        assigned_to = seat.telegram_id if seat else None
        contact_id = await self._repo.create_ad_contact_on_conn(
            conn, name=name, age=age, source=channel.source,
            assigned_to=assigned_to, has_uz_phone=dialable,
        )
        await self._repo.replace_primary_phone_on_conn(conn, contact_id, phone=phone)
        if assigned_to is not None:
            logger.info("round_robin_assigned", contact_id=contact_id, manager_id=assigned_to)
        else:
            logger.info(
                "ad_lead_parked",
                contact_id=contact_id,
                source=channel.source,
                reason="all_full" if had_active else "no_active_trainee",
            )
        return IntakeOutcome(
            kind="created", contact_id=contact_id,
            manager_pseudonym=seat.pseudonym if seat else None,
        )
```

- [ ] **Step 5: Run — expect PASS** (`tests/libs/ad_intake/test_cap_and_park.py`). Run the full ad_intake suite — the refresh branch unpack change may surface service-test mocks returning a bare seat; fix any to return `(seat, True)` if they patch `_pick_seat`.

Run: `pytest tests/libs/ad_intake -v`

- [ ] **Step 6: Commit**

```bash
git add libs/ad_intake/service.py tests/libs/ad_intake/test_cap_and_park.py
git commit -m "feat(ad-intake): drop full seats from round-robin, park overflow leads"
```

---

## Task 4: Park writes `status='new'`; assigned writes `status='assigned'`

**Files:**
- Modify: `libs/ad_intake/repo.py` (`create_ad_contact_on_conn`, `refresh_ad_contact_on_conn`)
- Test: `tests/libs/ad_intake/test_cap_and_park.py` (append real-DB cases) or a new repo test file

- [ ] **Step 1: Write the failing test** (real DB)

```python
# tests/libs/ad_intake/test_park_status.py
import pytest

from libs.ad_intake.repo import AdIntakeRepository

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_create_parks_as_new_when_unassigned(test_pool, cleanup_pg):
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await repo.create_ad_contact_on_conn(
            conn, name=None, age=None, source="telegram_ad",
            assigned_to=None, has_uz_phone=True,
        )
        row = await conn.fetchrow(
            "SELECT status, assigned_to, assigned_at FROM call_bot.contacts WHERE id=$1", cid
        )
    assert row["status"] == "new"
    assert row["assigned_to"] is None
    assert row["assigned_at"] is None


async def test_create_assigns_when_seated(test_pool, cleanup_pg):
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        await conn.execute(
            """INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active)
               VALUES (7001, 'm', 'trainee', true)"""
        )
        cid = await repo.create_ad_contact_on_conn(
            conn, name=None, age=None, source="telegram_ad",
            assigned_to=7001, has_uz_phone=True,
        )
        row = await conn.fetchrow(
            "SELECT status, assigned_to FROM call_bot.contacts WHERE id=$1", cid
        )
    assert row["status"] == "assigned"
    assert row["assigned_to"] == 7001


async def test_refresh_parks_as_new_when_unassigned(test_pool, cleanup_pg):
    repo = AdIntakeRepository(test_pool)
    async with test_pool.acquire() as conn, conn.transaction():
        cid = await conn.fetchval(
            """INSERT INTO call_bot.contacts (status, source) VALUES ('called','telegram_ad')
               RETURNING id"""
        )
        await repo.refresh_ad_contact_on_conn(conn, cid, source="telegram_ad", assigned_to=None)
        row = await conn.fetchrow(
            "SELECT status, assigned_to FROM call_bot.contacts WHERE id=$1", cid
        )
    assert row["status"] == "new"
    assert row["assigned_to"] is None
```

- [ ] **Step 2: Run — expect FAIL** (status comes back `'assigned'` with NULL assigned_to → the old orphan behaviour)

Run: `pytest tests/libs/ad_intake/test_park_status.py -v`

- [ ] **Step 3: Patch `create_ad_contact_on_conn` status to a CASE**

```python
# libs/ad_intake/repo.py — create_ad_contact_on_conn INSERT
        contact_id: int = await conn.fetchval(
            """INSERT INTO call_bot.contacts
                   (name, age, status, assigned_to, assigned_at, source,
                    has_uz_phone)
               VALUES ($1, $2,
                       CASE WHEN $3::bigint IS NULL THEN 'new' ELSE 'assigned' END,
                       $3::bigint,
                       CASE WHEN $3::bigint IS NULL THEN NULL ELSE now() END, $4, $5)
               RETURNING id""",
            name, age, assigned_to, source, has_uz_phone,
        )
```

- [ ] **Step 4: Patch `refresh_ad_contact_on_conn` status to a CASE**

```python
# libs/ad_intake/repo.py — refresh_ad_contact_on_conn UPDATE
        await conn.execute(
            """UPDATE call_bot.contacts
               SET status = CASE WHEN $3::bigint IS NULL THEN 'new' ELSE 'assigned' END,
                   source = $2,
                   assigned_to = $3::bigint,
                   assigned_at = CASE WHEN $3::bigint IS NULL THEN NULL ELSE now() END,
                   ad_first_called_at = NULL,
                   disposition = NULL,
                   disposition_at = NULL,
                   disposition_by = NULL,
                   last_call_status = NULL,
                   noanswer_streak = 0
               WHERE id = $1""",
            contact_id, source, assigned_to,
        )
```

- [ ] **Step 5: Run — expect PASS.** Run the full ad_intake suite (this also fixes the latent "no active trainee → orphan assigned/NULL" bug; check no existing test asserted the old orphan status).

Run: `pytest tests/libs/ad_intake -v`

- [ ] **Step 6: Commit**

```bash
git add libs/ad_intake/repo.py tests/libs/ad_intake/test_park_status.py
git commit -m "fix(ad-intake): park unassigned leads as status=new (recyclable; fixes orphan)"
```

---

## Task 5: Atomic cap — global advisory xact-lock; parked-lead recycles end-to-end

**Files:**
- Modify: `libs/ad_intake/repo.py` (add `lock_ad_assignment_on_conn`)
- Modify: `libs/ad_intake/protocols.py` (add the method to `AdIntakeRepo`)
- Modify: `libs/ad_intake/service.py` (take the lock at transaction start)
- Test: `tests/libs/ad_intake/test_cap_concurrency.py` (real DB, two concurrent submits)

- [ ] **Step 1: Write the failing test** (concurrency + recycle)

```python
# tests/libs/ad_intake/test_cap_concurrency.py
import asyncio

import pytest

from libs.ad_intake.channel import Channel
from libs.ad_intake.repo import AdIntakeRepository
from libs.ad_intake.service import IntakeService

pytestmark = pytest.mark.xdist_group("call_bot_db")
_CH = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x")


async def _seed_trainee_at_9(pool, tid=9001):
    async with pool.acquire() as conn, conn.transaction():
        await conn.execute(
            """INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active,
                   receives_ad_leads) VALUES ($1,'m','trainee',true,true)""",
            tid,
        )
        for _ in range(9):
            await conn.execute(
                """INSERT INTO call_bot.contacts (status, assigned_to, assigned_at, source)
                   VALUES ('assigned',$1,now(),'telegram_ad')""",
                tid,
            )
    return tid


async def test_two_concurrent_submits_never_exceed_cap(test_pool, cleanup_pg):
    tid = await _seed_trainee_at_9(test_pool)
    svc = IntakeService(AdIntakeRepository(test_pool))

    async def submit(phone: str):
        return await svc.submit(
            channel=_CH, name=None, age=None, phone_e164=phone, has_ad=True
        )

    await asyncio.gather(submit("+998901112201"), submit("+998901112202"))

    async with test_pool.acquire() as conn:
        assigned = await conn.fetchval(
            "SELECT count(*) FROM call_bot.contacts WHERE assigned_to=$1 AND status='assigned'",
            tid,
        )
        parked = await conn.fetchval(
            """SELECT count(*) FROM call_bot.contacts
               WHERE status='new' AND assigned_to IS NULL AND source='telegram_ad'"""
        )
    assert assigned == 10  # exactly the cap, never 11
    assert parked == 1     # the loser was parked


async def test_parked_lead_is_picked_by_next_priority_build(test_pool, cleanup_pg):
    # A parked telegram_ad lead must be grabbed by assign_priority_batch.
    async with test_pool.acquire() as conn, conn.transaction():
        await conn.execute(
            """INSERT INTO call_bot.contacts (status, assigned_to, source)
               VALUES ('new', NULL, 'telegram_ad')"""
        )
    rows = await test_pool.fetch(
        "SELECT * FROM call_bot.assign_priority_batch($1, $2, $3)",
        9100, 10, ["telegram_ad"],
    )
    assert len(rows) == 1
    assert rows[0]["assigned_to"] == 9100
```

- [ ] **Step 2: Run — expect FAIL** (`AttributeError: ... lock_ad_assignment_on_conn`, and without the lock the concurrency test is racy/can produce 11)

Run: `pytest tests/libs/ad_intake/test_cap_concurrency.py -v`

- [ ] **Step 3: Add the lock method to the repo**

```python
# libs/ad_intake/repo.py — imports + method
from libs.common.constants import AD_ASSIGN_ADVISORY_LOCK_KEY

    async def lock_ad_assignment_on_conn(self, conn: asyncpg.Connection) -> None:
        """Serialize the count→assign critical section across concurrent submits.

        Transaction-scoped advisory lock: held until commit, so a second submit
        blocks until the first commits and then re-reads a fresh assigned-count.
        Ad intake is low-volume (webhook leads) — global serialization is cheap.
        """
        await conn.execute(
            "SELECT pg_advisory_xact_lock($1)", AD_ASSIGN_ADVISORY_LOCK_KEY
        )
```

- [ ] **Step 4: Add it to the Protocol**

```python
# libs/ad_intake/protocols.py — inside AdIntakeRepo
    async def lock_ad_assignment_on_conn(self, conn: asyncpg.Connection) -> None: ...
```

- [ ] **Step 5: Take the lock at the top of the submit transaction**

```python
# libs/ad_intake/service.py — submit(), first line inside the transaction
        async with self._repo.acquire() as conn, conn.transaction():
            await self._repo.lock_ad_assignment_on_conn(conn)
            match = await self._repo.find_live_contact_by_phone_on_conn(conn, phone)
            ...
```

- [ ] **Step 6: Run — expect PASS.** Run the whole ad_intake suite; any service test that mocks the repo now needs `lock_ad_assignment_on_conn` on the AsyncMock (AsyncMock auto-creates it, so usually fine).

Run: `pytest tests/libs/ad_intake -v`

- [ ] **Step 7: Commit**

```bash
git add libs/ad_intake/repo.py libs/ad_intake/protocols.py libs/ad_intake/service.py tests/libs/ad_intake/test_cap_concurrency.py
git commit -m "feat(ad-intake): advisory xact-lock makes count->assign atomic (cap never exceeded)"
```

---

## Task 6: `ad_lead_parked` business log assertions

**Files:**
- Test: `tests/call_bot/services/test_ad_lead_parked_log.py` (or under `tests/libs/ad_intake/`)

(The log is already emitted in Task 3; this task locks it with a test so it can't silently regress.)

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/ad_intake/test_ad_lead_parked_log.py
from unittest.mock import AsyncMock

from structlog.testing import capture_logs

from libs.ad_intake.channel import Channel
from libs.ad_intake.service import IntakeService

_CH = Channel(source="telegram_ad", pool_flag_column="receives_ad_leads", icon_emoji_id="x")


async def test_parked_lead_emits_business_event():
    repo = AsyncMock()
    repo.get_ad_receiver_seats_on_conn.return_value = []
    repo.get_active_seats_on_conn.return_value = []
    repo.create_ad_contact_on_conn.return_value = 42
    svc = IntakeService(repo)
    with capture_logs() as logs:
        await svc._create(object(), _CH, None, None, True, "998901112233")
    events = [e for e in logs if e["event"] == "ad_lead_parked"]
    assert events and events[0]["contact_id"] == 42
    assert events[0]["reason"] == "no_active_trainee"
```

- [ ] **Step 2: Run — expect PASS** (already implemented in Task 3). If it fails, reconcile the field names with Task 3.

Run: `pytest tests/libs/ad_intake/test_ad_lead_parked_log.py -v`

- [ ] **Step 3: Commit**

```bash
git add tests/libs/ad_intake/test_ad_lead_parked_log.py
git commit -m "test(ad-intake): lock ad_lead_parked business event"
```

---

## Task 7: 📇 icon for non-fresh DB contacts (colour unchanged)

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py` (`build_batch_keyboard`)
- Test: `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/test_render_batch_icon_and_button.py
from call_bot.features.trainee.render_batch import build_batch_keyboard
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult, Disposition
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID


def _texts_and_styles(kb):
    return [(b.text, getattr(b, "style", None), getattr(b, "icon_custom_emoji_id", None))
            for row in kb.inline_keyboard for b in row]


def test_non_fresh_contacts_render_card_index_icon():
    batch = [11, 12]
    states = {11: ContactState(), 12: ContactState()}
    kb = build_batch_keyboard(batch, states, all_processed=False)
    contact_btns = [b for row in kb.inline_keyboard for b in row
                    if b.callback_data and "contact" in b.callback_data]
    assert all(b.text == "\U0001f4c7" for b in contact_btns)  # 📇, no numbers


def test_fresh_ad_keeps_custom_emoji_no_index():
    batch = [11]
    states = {11: ContactState()}
    kb = build_batch_keyboard(batch, states, all_processed=False, fresh_ad_ids=frozenset({11}))
    btn = next(b for row in kb.inline_keyboard for b in row
               if b.callback_data and "contact" in b.callback_data)
    assert btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert btn.text == " "


def test_colour_precedence_unchanged():
    batch = [11]
    trash = ContactState(disposition=Disposition.WRONG_NUMBER, result=CallResult.NOANSWER)
    kb = build_batch_keyboard(batch, {11: trash}, all_processed=False)
    btn = next(b for row in kb.inline_keyboard for b in row
               if b.callback_data and "contact" in b.callback_data)
    assert btn.style == "danger"   # 📇 text, but colour still status-driven
    assert btn.text == "\U0001f4c7"
```

> Executor: verify `Disposition.WRONG_NUMBER` is a member of `TRASH_DISPOSITIONS` (read `call_bot/models/enums.py`); if not, pick any trash disposition for the colour test.

- [ ] **Step 2: Run — expect FAIL** (non-fresh buttons still show `"1"`, `"2"`)

Run: `pytest tests/call_bot/features/trainee/test_render_batch_icon_and_button.py -v`

- [ ] **Step 3: Replace the numbered branch with 📇 in `build_batch_keyboard`**

```python
# render_batch.py — inside build_batch_keyboard, the for-loop over batch:
    buttons: list[InlineKeyboardButton] = []
    for cid in batch:
        state = states.get(cid, _DEFAULT_STATE)
        cd = TraineeAction(action="contact", contact_id=cid).pack()
        if cid in fresh_ad_ids and not _is_processed(state):
            buttons.append(
                InlineKeyboardButton(
                    text=" ",  # non-empty placeholder; only the custom emoji shows
                    callback_data=cd,
                    style=contact_button_style(state),
                    icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
                )
            )
        else:
            buttons.append(
                InlineKeyboardButton(
                    text="\U0001f4c7",  # 📇 — DB contact (numbering removed)
                    callback_data=cd,
                    style=contact_button_style(state),
                )
            )
```

(Remove the `number = 0` / `number += 1` bookkeeping — it is now dead.)

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/call_bot/features/trainee/test_render_batch_icon_and_button.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/test_render_batch_icon_and_button.py
git commit -m "feat(trainee): render DB contacts with 📇 instead of sequence numbers"
```

---

## Task 8: Single always-visible `next_batch` button (render) + new toast string

**Files:**
- Modify: `call_bot/features/trainee/callbacks.py` (doc comment — action set)
- Modify: `call_bot/features/trainee/templates/batch_list.py` (`must_process_all_first`)
- Modify: `call_bot/features/trainee/render_batch.py` (`build_batch_keyboard`, `empty_batch_content`)
- Test: extend `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py`

- [ ] **Step 1: Write the failing test**

```python
# append to test_render_batch_icon_and_button.py
from call_bot.features.trainee.render_batch import build_batch_content
from call_bot.features.trainee.templates import BatchListTemplates
from libs.i18n import _lang_var


def _all_callback_data(kb):
    return [b.callback_data for row in kb.inline_keyboard for b in row if b.callback_data]


def test_single_next_batch_button_present_when_populated():
    _text, kb = build_batch_content([11], {11: ContactState()}, webapp_url="http://x")
    cds = _all_callback_data(kb)
    assert sum("new_batch" in c or "next_batch" in c for c in cds) == 1
    assert all("refresh_batch" not in c for c in cds)


def test_single_next_batch_button_present_when_empty():
    _text, kb = build_batch_content([], {})
    cds = _all_callback_data(kb)
    assert any("next_batch" in c for c in cds)
    assert all("refresh_batch" not in c for c in cds)


def test_must_process_all_first_is_bilingual():
    _lang_var.set("uz")
    assert "qayta" in BatchListTemplates.must_process_all_first().lower()
    _lang_var.set("ru")
    assert "обработ" in BatchListTemplates.must_process_all_first().lower()
```

> Executor: the merged action string is `next_batch`; `TraineeAction(action="next_batch").pack()` serializes the literal `next_batch` into callback_data, so the substring assertions hold.

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/call_bot/features/trainee/test_render_batch_icon_and_button.py -v`

- [ ] **Step 3: Add the toast string + keep merged label**

```python
# templates/batch_list.py — add
    @staticmethod
    def must_process_all_first() -> str:
        return _t(
            ru="⚠️ Сначала обработай все контакты",
            uz="⚠️ Avval barcha kontaktlarni qayta ishlang",
        )
```

(Keep `btn_new_batch` as the merged label. `btn_refresh_batch` + `batch_no_free_contacts` become unused once the renders below change — remove them in Step 6 after confirming no other reference.)

- [ ] **Step 4: Always render the single `next_batch` button (populated path)**

```python
# render_batch.py — build_batch_keyboard: replace the trailing `if all_processed` block
    # Single merged batch button — ALWAYS visible. The handler dispatches on
    # list state (unprocessed → toast, all-done → new batch, empty → load).
    rows.append(
        [
            InlineKeyboardButton(
                text=BatchListTemplates.btn_new_batch(),
                callback_data=TraineeAction(action="next_batch").pack(),
                style="primary",
            )
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=rows)
```

(The `all_processed` parameter is now unused by the keyboard; keep the signature for callers but stop branching on it — or drop it and update `build_batch_content`. Simplest: keep the param, ignore it. Executor's call: remove it if no caller relies on it.)

- [ ] **Step 5: Empty path shows the same single button**

```python
# render_batch.py — empty_batch_content
def empty_batch_content() -> tuple[str, InlineKeyboardMarkup]:
    """Empty-batch placeholder with the single 🔄 Новый список button.

    The merged next_batch handler loads a batch from this state (old refresh).
    """
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_new_batch(),
                    callback_data=TraineeAction(action="next_batch").pack(),
                    style="primary",
                ),
            ],
        ],
    )
    return BatchListTemplates.batch_empty(), kb
```

- [ ] **Step 6: Update the callbacks doc + remove dead template methods**

```python
# callbacks.py docstring: "Actions: contact, call, refresh, back, next_batch, disposition"
```
Run `grep -rn "btn_refresh_batch\|batch_no_free_contacts\|refresh_batch\|new_batch" call_bot/ tests/` — remove `btn_refresh_batch` and `batch_no_free_contacts` from `batch_list.py` only if no remaining reference; leave references that the handler task (Task 9) will clean.

- [ ] **Step 7: Run — expect PASS**

Run: `pytest tests/call_bot/features/trainee/test_render_batch_icon_and_button.py -v`

- [ ] **Step 8: Commit**

```bash
git add call_bot/features/trainee/render_batch.py call_bot/features/trainee/templates/batch_list.py call_bot/features/trainee/callbacks.py tests/call_bot/features/trainee/test_render_batch_icon_and_button.py
git commit -m "feat(trainee): single always-visible 🔄 next_batch button + toast string"
```

---

## Task 9: Merge `on_new_batch` + `on_refresh_batch` into one `on_next_batch`

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Test: `tests/call_bot/features/trainee/handlers/test_next_batch.py`

- [ ] **Step 1: Write the failing test** (MockTelegramBot handler integration — mirror the existing batch handler tests for the harness/fixtures)

```python
# tests/call_bot/features/trainee/handlers/test_next_batch.py
# Three states of the merged button: unprocessed→toast, all-done→new, empty→load(→toast).
# Drive via MockTelegramBot.click_button(callback_data of TraineeAction(action="next_batch")).
#
# Executor: copy the existing batch-handler test module's fixtures (e2e_bot or
# MockHolder+TestProvider) and assert:
#  - unprocessed batch → popup text == BatchListTemplates.must_process_all_first(),
#    batch unchanged.
#  - all processed → BatchFetcher.release_and_get_batch called, new batch rendered.
#  - empty batch + load returns contacts → rendered; empty + BatchExhaustedError →
#    popup text == BatchListTemplates.batch_empty().
```

Concrete unit-level test against the extracted handler function (preferred — fast, deterministic):

```python
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.handlers.batch import handle_next_batch
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.models.batch_result import BatchResult
from call_bot.models.call_state import ContactState


class _Ans:
    text = None


@pytest.fixture
def deps():
    return {
        "bot": AsyncMock(),
        "telegram_id": 1,
        "callback_answer": _Ans(),
        "trainee_session": AsyncMock(),
        "call_state": AsyncMock(),
        "batch_service": AsyncMock(),
        "webapp_url": "http://x",
    }


async def test_unprocessed_shows_toast_no_state_change(deps):
    deps["trainee_session"].get_batch.return_value = [11]
    deps["call_state"].get_batch_states.return_value = {11: ContactState()}  # no disposition
    await handle_next_batch(**deps)
    assert deps["callback_answer"].text == BatchListTemplates.must_process_all_first()
    deps["batch_service"].release_and_get_batch.assert_not_called()
    deps["batch_service"].load_batch.assert_not_called()


async def test_all_processed_releases_and_assigns_new(deps):
    from call_bot.models.enums import Disposition
    deps["trainee_session"].get_batch.return_value = [11]
    deps["call_state"].get_batch_states.return_value = {
        11: ContactState(disposition=Disposition.REJECTED)
    }
    deps["trainee_session"].get_last_contact_id.return_value = 5
    deps["batch_service"].release_and_get_batch.return_value = BatchResult(contacts=[], cursor=5)
    deps["trainee_session"].get_main_msg_id.return_value = None
    # persist_batch_result is a staticmethod on BatchService — patch via the service module
    with pytest.MonkeyPatch.context() as mp:
        from call_bot.services import batch_service as bsvc
        mp.setattr(bsvc.BatchService, "persist_batch_result",
                   AsyncMock(return_value=([], frozenset())))
        await handle_next_batch(**deps)
    deps["batch_service"].release_and_get_batch.assert_awaited_once()
    deps["call_state"].reset.assert_awaited_once()


async def test_empty_loads_then_toast_when_exhausted(deps):
    deps["trainee_session"].get_batch.return_value = []
    deps["trainee_session"].get_last_contact_id.return_value = None
    deps["batch_service"].load_batch.side_effect = BatchExhaustedError
    await handle_next_batch(**deps)
    assert deps["callback_answer"].text == BatchListTemplates.batch_empty()
    deps["call_state"].reset.assert_not_called()  # load path does NOT reset states
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError: handle_next_batch`)

Run: `pytest tests/call_bot/features/trainee/handlers/test_next_batch.py -v`

- [ ] **Step 3: Extract `handle_next_batch` + register one handler; delete the two old ones**

```python
# handlers/batch.py — add the extracted function (module level, for direct test)
async def handle_next_batch(
    *,
    bot: Bot,
    telegram_id: int,
    callback_answer: CallbackAnswer,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    batch_service: BatchFetcher,
    webapp_url: str,
) -> None:
    """Single merged batch button. Dispatch on list state."""
    logger.info("next_batch_started", telegram_id=telegram_id)
    batch = await trainee_session.get_batch(telegram_id)

    # State 1: some contacts still unprocessed → toast, no change.
    if batch:
        states = await call_state.get_batch_states(telegram_id, batch)
        if not all(_is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch):
            callback_answer.text = BatchListTemplates.must_process_all_first()
            logger.info("next_batch_completed", telegram_id=telegram_id, branch="blocked_unprocessed")
            return

    last_id = await trainee_session.get_last_contact_id(telegram_id)
    is_release = bool(batch)  # all-processed → release; empty → load
    try:
        if is_release:
            result = await batch_service.release_and_get_batch(
                telegram_id=telegram_id, last_contact_id=last_id
            )
        else:
            result = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        callback_answer.text = BatchListTemplates.batch_empty()
        logger.info("next_batch_completed", telegram_id=telegram_id, branch="still_empty")
        return

    if is_release:
        await call_state.reset(telegram_id)  # old batch processed → clear states
    new_batch, fresh_ids = await BatchService.persist_batch_result(
        trainee_session, telegram_id, result
    )
    main_msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if main_msg_id is not None:
        states = await call_state.get_batch_states(telegram_id, new_batch)
        await render_batch_list(
            bot, telegram_id, new_batch, states, main_msg_id,
            webapp_url=webapp_url, fresh_ad_ids=fresh_ids,
        )
    logger.info(
        "next_batch_completed",
        telegram_id=telegram_id,
        branch="released_new" if is_release else "loaded",
        batch_size=len(new_batch),
    )
```

Replace the two old `@router.callback_query(... "new_batch")` / `... "refresh_batch")` handlers with one:

```python
    @router.callback_query(TraineeAction.filter(F.action == "next_batch"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_next_batch(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        trainee_session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        assert callback.bot is not None
        await handle_next_batch(
            bot=callback.bot,
            telegram_id=callback.from_user.id,
            callback_answer=callback_answer,
            trainee_session=trainee_session,
            call_state=call_state,
            batch_service=batch_service,
            webapp_url=settings.call.webapp_url,
        )
```

Imports: add `from call_bot.services.batch_service import BatchService`.

- [ ] **Step 4: Run — expect PASS** (unit). Then run the broader trainee handler/E2E suite to catch any test still clicking `new_batch`/`refresh_batch`; update those to `next_batch`.

Run: `pytest tests/call_bot/features/trainee -v`

- [ ] **Step 5: Remove dead template methods** if now unreferenced (`btn_refresh_batch`, `batch_no_free_contacts`).

Run: `grep -rn "btn_refresh_batch\|batch_no_free_contacts\|\"new_batch\"\|'new_batch'\|refresh_batch" call_bot/ tests/`
Expected: no production references remain (tests updated).

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py call_bot/features/trainee/templates/batch_list.py tests/call_bot/features/trainee/
git commit -m "feat(trainee): merge new_batch+refresh_batch into one next_batch handler (3 states)"
```

---

## Task 10: `next_batch` flow logging drift-lock

**Files:**
- Test: `tests/call_bot/services/test_next_batch_logging.py`

- [ ] **Step 1: Write the failing test** (BOTH `next_batch_started` and `next_batch_completed` must exist — flow drift-lock per logging.md §13)

```python
# tests/call_bot/services/test_next_batch_logging.py
from pathlib import Path


def test_next_batch_flow_has_start_and_complete_events():
    src = Path("call_bot/features/trainee/handlers/batch.py").read_text()
    assert "next_batch_started" in src
    assert "next_batch_completed" in src
    # every completion carries a branch label
    assert 'branch="blocked_unprocessed"' in src
    assert 'branch="released_new"' in src or 'branch="loaded"' in src
    assert 'branch="still_empty"' in src
```

- [ ] **Step 2: Run — expect PASS** (implemented in Task 9). If FAIL, reconcile event/branch names.

Run: `pytest tests/call_bot/services/test_next_batch_logging.py -v`

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/services/test_next_batch_logging.py
git commit -m "test(trainee): drift-lock next_batch flow start/complete events"
```

---

## Task 11 (F3): All contact-card buttons `primary` (blue)

**Files:**
- Modify: `call_bot/features/trainee/render_card.py` (`build_card_keyboard`, `build_disposition_keyboard`)
- Test: `tests/call_bot/features/trainee/test_render_card_primary.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/test_render_card_primary.py
from call_bot.features.trainee.render_card import (
    build_card_keyboard,
    build_disposition_keyboard,
)
from call_bot.models.render_flags import CardFlags


def _all(kb):
    return [b for row in kb.inline_keyboard for b in row]


def test_call_and_back_buttons_are_primary():
    kb = build_card_keyboard(7, CardFlags(show_call=True, show_back=True))
    assert _all(kb), "expected buttons"
    assert all(b.style == "primary" for b in _all(kb))


def test_edit_webapp_button_is_primary():
    kb = build_card_keyboard(
        7, CardFlags(show_edit=True), webapp_url="https://example.test"
    )
    edit = next(b for b in _all(kb) if b.web_app is not None)
    assert edit.style == "primary"


def test_disposition_buttons_are_primary():
    kb = build_disposition_keyboard(7, "answer")
    assert all(b.style == "primary" for b in _all(kb))
    kb2 = build_disposition_keyboard(7, "not_reached")
    assert all(b.style == "primary" for b in _all(kb2))
```

- [ ] **Step 2: Run — expect FAIL** (`style is None`)

Run: `pytest tests/call_bot/features/trainee/test_render_card_primary.py -v`

- [ ] **Step 3: Add `style="primary"` to every `InlineKeyboardButton` in `build_card_keyboard`** (call, refresh, edit-web_app, back). Example for the call button — apply to all four:

```python
    if flags.show_call:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_call(),
                callback_data=TraineeAction(action="call", contact_id=contact_id).pack(),
                style="primary",
            )
        )
    if flags.is_calling:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_refresh(),
                callback_data=TraineeAction(action="refresh", contact_id=contact_id).pack(),
                style="primary",
            )
        )
    if flags.show_edit and webapp_url:
        row1.append(
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_edit(),
                web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
                style="primary",
            )
        )
    ...
    if flags.show_back:
        rows.append([
            InlineKeyboardButton(
                text=ContactCardTemplates.btn_back(),
                callback_data=TraineeAction(action="back").pack(),
                style="primary",
            )
        ])
```

- [ ] **Step 4: Add `style="primary"` in `build_disposition_keyboard`**

```python
    rows = [
        [
            InlineKeyboardButton(
                text=text_fn(),
                callback_data=TraineeAction(
                    action="disposition", contact_id=contact_id, value=disp,
                ).pack(),
                style="primary",
            )
        ]
        for disp, text_fn in buttons
    ]
```

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/call_bot/features/trainee/test_render_card_primary.py -v`

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/render_card.py tests/call_bot/features/trainee/test_render_card_primary.py
git commit -m "feat(trainee): paint all contact-card buttons primary (blue)"
```

---

## Task 12 (F3): Mock parity — `style` on a `web_app` button

**Files:**
- Test: `tests/mock_server/tests/test_styled_webapp_button.py`
- Modify (only if validation rejects): `tests/mock_server/validators.py`

- [ ] **Step 1: Write the failing/parity test**

```python
# tests/mock_server/tests/test_styled_webapp_button.py
# Asserts the mock accepts a web_app button carrying a Bot API 9.4 `style` and
# that assert_button_style reads it back. Mirror an existing mock-feature test
# in tests/mock_server/tests/ for the client/server fixtures.
#
# Executor: send a message with an inline keyboard containing
#   InlineKeyboardButton(text="✏️", web_app=WebAppInfo(url="https://x.test"), style="primary")
# via the mock client, then assert no 400 and the recorded button has style="primary".
```

- [ ] **Step 2: Run — expect PASS if the validator already ignores `style` on any button** (likely — production already sends styled callback buttons through the mock in E2E). If it 400s on `web_app`+`style`, widen `validators.py` to allow `style` alongside `web_app`.

Run: `pytest tests/mock_server/tests/test_styled_webapp_button.py -v`

- [ ] **Step 3: Run `/mock-sync`** to confirm the mock still matches aiogram 3.27 button surface.

- [ ] **Step 4: Commit**

```bash
git add tests/mock_server/
git commit -m "test(mock): web_app button accepts Bot API 9.4 style (mock parity)"
```

---

## Task 13 (FINAL): Spec + skill sync + drift-locks green

**Files:**
- Modify: `docs/call/batch-list.md` (manager) + `docs/call/system/batch-list.md` + `docs/call/system/batch-distribution.md`
- Modify: `docs/call/calling.md`, `docs/call/disposition.md` + `docs/call/system/calling.md`, `docs/call/system/disposition.md`
- Retire: `docs/call/refresh.md` (fold into `batch-list.md`; remove the manager file + its `system/` twin if present)
- Regenerate: `qa-assistant/.claude/skills/` via `setup_qa_assistant.sh`

- [ ] **Step 1: Grep the feature's `_t(ru=…, uz=…)` pairs to build the RU/UZ table from code** (drift audit — UZ verbatim)

Run: `grep -rn "_t(" call_bot/features/trainee/templates/batch_list.py`

- [ ] **Step 2: Update the MANAGER spec `docs/call/batch-list.md`** (English prose + mock-ups, RU/UZ ONLY in `## Все строки (RU / UZ)`):
  - the list never exceeds 10; ad leads fill first, DB tops up, otherwise shorter than 10;
  - the single 🔄 button and its three outcomes (toast "process all first" / new batch / load → "no contacts");
  - DB contacts render as 📇, fresh ad leads keep their badge; button colour = status (blue/green/red);
  - RU/UZ table rows: `btn_new_batch`, `must_process_all_first`, `batch_empty`, `batch_header` (UZ verbatim from `batch_list.py`).

- [ ] **Step 3: Update the SYSTEM specs:**
  - `docs/call/system/batch-list.md` — render: 📇 vs custom-emoji badge, single `next_batch` button always rendered, `contact_button_style` precedence (red > green > blue).
  - `docs/call/system/batch-distribution.md` — cap=10 (counts `status='assigned'`), seat `assigned_count` + under-cap filter, advisory xact-lock atomicity, park (`status='new'`/`NULL`), priority pickup of parked leads by `assign_priority_batch`. New events: `ad_lead_parked` (fields), `next_batch_started`/`next_batch_completed` (branches).
  - `docs/call/system/calling.md` + `docs/call/system/disposition.md` — card buttons are `primary` (blue).

- [ ] **Step 4: Retire `docs/call/refresh.md`** — move any still-true content into `batch-list.md`, delete the file (+ `docs/call/system/refresh.md` if it exists). Grep for inbound references and fix.

Run: `grep -rn "refresh.md" docs/ qa-assistant/ scripts/`

- [ ] **Step 5: Regenerate the assistant skills + run all drift-locks + full default suite**

```bash
bash scripts/setup_qa_assistant.sh
pytest tests/libs/docs -v                       # Cyrillic-outside-table drift-lock
pytest tests/call_bot/ tests/libs/ tests/potential/   # ~15s default scope
```
Expected: PASS. Fix any Cyrillic-outside-RU/UZ-table failures.

- [ ] **Step 6: Commit**

```bash
git add docs/ qa-assistant/
git commit -m "docs(call): spec+skill sync for cap-10/single-button/📇 + primary card buttons"
```

---

## Self-Review (run before handoff)

**Spec coverage** — every design item maps to a task:
- F1.1 cap → Tasks 1–5 (libs cap, seats count, under-cap filter, park status, advisory lock).
- F1.1 parking + orphan-fix → Task 4; recycle verified → Task 5.
- F1.2 single button (3 states) → Tasks 8–10.
- F1.3 📇 icon → Task 7.
- Logging (`ad_lead_parked`, `next_batch_*`) → Tasks 3/6/9/10.
- F3 primary buttons + mock parity → Tasks 11–12.
- Spec/skill sync + retire `refresh.md` → Task 13.
- Edge ledger #1 (legacy 11+) = **manual prod cleanup, no code** — call out in the handoff (return overflow to `new`/`NULL` in DB + clear that trainee's Redis batch).

**Placeholder scan** — the only deliberately-deferred detail is the MockTelegramBot fixture wiring in Tasks 9/12, which instructs the executor to copy the existing batch-handler test module's fixtures (named, locatable) and the unit-level `handle_next_batch` tests are fully concrete.

**Type consistency** — `next_batch` action string used identically in render (Task 8) + handler (Task 9) + logging drift-lock (Task 10); `ManagerSeat.assigned_count` defined Task 2, consumed Task 3; `_pick_seat` returns `tuple[ManagerSeat | None, bool]` from Task 3 onward (both call sites updated); `BATCH_SIZE` imported from `libs.common.constants` everywhere.

**Post-deploy manual step (carry to handoff):** legacy stuck 11+ trainees — in prod DB return the overflow to the pool (`status='new'`, `assigned_to=NULL`) AND clear that trainee's Redis batch key so `/start` rebuilds ≤10.

---

## Execution Handoff

Per `.claude/rules/development-plan.md`, this plan executes via **`superpowers:executing-plans` in a FRESH main-context session (subagents FORBIDDEN)**. After Execute, post-work runs in its own clean session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
