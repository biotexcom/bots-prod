# Obzvon-locked-until-potential-clean Gate (F2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task IN MAIN CONTEXT (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lock a trainee's entire obzvon (all contact buttons + ➕ Добавить анкету + 🔄 Следующие 10 turn red; any tap shows a toast "fix Потенциальные first"; nothing opens) whenever **any** girl in her potential roster is **idle / overdue / fresh**, and unlock it the moment her roster is clean. The verdict reuses the existing potential track-state fold; the boolean is cached in Redis so the obzvon UI never folds on its critical path; a nightly Tashkent-midnight sweep re-renders so a roster that goes overdue at midnight turns red on its own.

**Architecture:** A `ObzvonGateService` in `potential/` folds each roster contact through the **existing** `compute_priority_group` + track-date helpers into a per-contact verdict (`idle | overdue | fresh | clean`) and returns locked = any-bad. The boolean is memoised in Redis (`call:obzvon_lock:{tid}`, 2-day safety TTL, rebuilt nightly). `call_bot` depends only on a **libs Protocol** `ObzvonGateReader` (no `call_bot → potential` import); the gate is provided via a potential Dishka provider. The obzvon render reads the cached flag O(1); recompute (the heavy fold) runs `fire_and_forget` on obzvon entry, on pipeline-entry (a girl entering the roster), and nightly — each re-renders only if the flag changed. Fail-open + cold-cache-unlocked keep a transient DB/Redis blip from dead-locking the screen.

**Tech Stack:** Python 3.13, aiogram 3.27, asyncpg, Dishka (`AnyOf` Protocol provision), Redis (cache-aside) + fakeredis, asyncio supervised loop (mirrors `_set_webhook_forever`), pytest-asyncio + MockTelegramBot.

---

## Read before executing (skill audit trail — MANDATORY)

Skills **READ** in main context for this plan:
- `python-layered-architecture` — the cross-project boundary is the crux: a **libs Protocol** consumed by `call_bot`, implemented by a `potential` service (Protocol-with-consumer rule; mirrors `ManagerRoleReader`). No `call_bot → potential` import.
- `async-python-patterns` — nightly supervised loop (`while True` + `asyncio.timeout` + re-raise `CancelledError` + strong-ref on `app.state`); `fire_and_forget` recompute with a strong-ref set + done-callback.
- `redis-patterns` — cache-aside boolean flag, `decode_responses=True`, TTL with safety net, `(ConnectionError, TimeoutError, OSError)` catch, fakeredis fixtures.
- `error-handling-patterns` — fail-open graceful degradation (keep previous flag on recompute failure), per-trainee `try/except` in the sweep, narrow excepts, no silent failure (`logger.exception` → error topic).
- `structured-logging` — new business events (`obzvon_lock_recomputed`, `obzvon_lock_blocked`, sweep start/complete + per-trainee failure); behaviour capture (button + popup) inherited; flow drift-lock needs BOTH sweep start+complete.
- `telegram-features` — `danger` style override; `callback.answer` toast (not `show_alert`); editing the obzvon main message from non-handler (nightly) context; `message is not modified` is DEBUG (skip re-render when flag unchanged).
- `python-testing-strategies` — unit (verdict, gate orchestration with patched fold), fakeredis cache tests, MockTelegramBot handler tests, sweep worker test.
- `postgres-patterns` — the roster read + batched events read are the EXISTING `get_page` + `get_batch_for_contacts` (one query + one `= ANY(array)` batch, no N+1); no new SQL/migration.

Skills **SKIPPED** with proof:
- `python-design-patterns` — one Protocol + one service following the established single-`@provide`-`AnyOf` pattern; no hierarchy/God class. (layered-architecture covers the Protocol boundary.)
- `python-performance` — perf strategy is Redis cache-aside (O(1) read; covered by redis-patterns) + the existing batched fold (covered by postgres-patterns N+1); no new hot loop / data-structure choice.
- `fastapi-patterns` — no new HTTP route/schema; the nightly loop is in the FastAPI lifespan but adds no endpoint.
- `docker-patterns` / `docker-networking-images` — no infra/compose change (single-process loop, no broker).
- `test-quality` — runs in post-work `/test-quality`.

## Open points resolved (carry from the design — decisions made while planning)

- **#5 — ➕ Добавить анкету and 🔄 Следующие 10 also blocked+red when locked:** YES. Every obzvon content button is `danger` and toast-blocked; only the tab row stays usable.
- **#6 (edge d) — open current-cycle action by a different manager:** the girl is CLEAN. The test is *current-cycle openness* (an active track with a today-or-later date), not `created_by`. `created_by` is logging-only. Verified against `compute_priority_group` (reads tracks, not author) and `compute_is_fresh_cycle` (events after the latest `ADDED_TO_PIPELINE`/`CONTACT_RETURNED_TO_QUEUE`, author-agnostic).
- **#7 — tap a contact while locked:** fully blocked. `on_contact` / `on_call` read the cached flag and toast+return — the card does NOT open.
- **#8 — nightly time = Tashkent midnight (decided).** Re-render is a no-op unless the trainee has an obzvon main message AND is on the obzvon tab AND is on the list (not a card).
- **#9 — UZ toast wording:** authored below; verify against existing потенциальные phrasing in the final spec-sync task (grep `_t` pairs).
- **#10 — single funnel for the recompute hook:** RESOLVED — the recompute is NOT scattered across every potential event-write. The cached flag is READ on every obzvon entry and REFRESHED (`fire_and_forget` recompute) at that same moment, so it self-heals exactly where it matters. Triggers: (a) obzvon entry (`/start`, tab-switch-to-obzvon, after `next_batch`), (b) `call_bot` pipeline-entry (a girl ENTERS the roster), (c) nightly sweep. A trainee fixes a girl in the Потенциальные tab → switches to Обзвон → entry recompute unlocks. No per-potential-event hook needed (the memo can't be read stale).

## Re-review of the drafted specs ("what did we miss?")

- **Verdict reuse VERIFIED in code:** `compute_priority_group(row)` (`potential/services/track_state/priority.py`) returns `PriorityGroup.NEW` ⟺ fresh (no active track + `is_fresh_cycle`), `PriorityGroup.IDLE` ⟺ idle (no active track + not fresh), else an active group. "Overdue" = any visible/active track whose days-to-event `< 0`, computed from the per-track date helpers in `sort_key.py`. So the gate adds ZERO new track logic — it composes existing functions.
- **Roster query EXISTS:** `ContactPotentialRepository.get_page(filter_=None)` already selects `assigned_to=$1 AND status IN ('hot','warm') AND pipeline_added_at IS NOT NULL` — exactly the gate roster. Batched events via `EventBulkReader.get_batch_for_contacts`. No new repo method.
- **Empty roster (edge c):** `get_page` returns `[]` → no bad contact → unlocked. Covered.
- **Composition with F1 (edge h):** the render's `locked` flag forces `danger` AFTER F1's `contact_button_style`, so red overrides status colour while locked; icons (📇 / badge) unchanged.

---

## File Map

**Gate core (potential):**
- `libs/repositories/protocols.py` — **Modify.** Add `ObzvonGateReader` Protocol (`is_obzvon_locked`, `recompute`).
- `potential/services/track_state/sort_key.py` — **Modify.** Expose `track_days_to_event(row, track, today)` (extracted from the existing `_track_*_date`); `_determining_track_date` keeps working.
- `potential/services/track_state/fold.py` — **Modify.** Add public `build_candidate_row(contact_row, events, *, now)` (extracted from `ListPageService._build_candidate_row`); `list_service` reuses it (DRY, no behaviour change).
- `potential/services/track_state/gate_verdict.py` — **Create.** `compute_gate_verdict(row, today) -> Literal["idle","overdue","fresh","clean"]` + `min_open_action_days`.
- `potential/services/obzvon_gate_service.py` — **Create.** Roster fold → locked bool; Redis cache read/write; fail-open; logging.
- `potential/repositories/redis_obzvon_lock.py` — **Create.** Tiny Redis flag store (`call:obzvon_lock:{tid}`).
- `potential/providers/obzvon_gate.py` — **Create.** `@provide AnyOf[ObzvonGateService, ObzvonGateReader]`.

**Obzvon UI + triggers (call_bot):**
- `call_bot/features/trainee/render_batch.py` — **Modify.** Thread `locked: bool` through `build_batch_content`/`build_batch_keyboard`/`render_batch_list`/`fire_and_forget_batch_render`; force `danger` when locked.
- `call_bot/features/trainee/templates/batch_list.py` — **Modify.** Add `obzvon_locked()` toast.
- `call_bot/features/trainee/gate_recompute.py` — **Create.** `fire_and_forget_recompute(gate, tid)` (strong-ref set + done-callback).
- `call_bot/features/trainee/handlers/*` — **Modify.** Obzvon entry handlers read the cached flag (render `locked=`) + fire recompute; action handlers (`on_contact`, `on_call`, `add_contact`, `on_next_batch`) toast-block when locked.
- `call_bot/services/pipeline_entry.py` — **Modify.** After writing `added_to_pipeline`, `fire_and_forget` recompute(owner).
- `main.py` — **Modify.** `_lock_sweep_forever()` supervised loop + lifespan start/cancel + per-trainee re-render.

**Docs (final task):**
- `docs/call/batch-list.md`, `docs/call/tabs.md` (+ system twins); `docs/potential/system/obzvon-gate.md` (new); events catalog; `docs/call/system/redis-keys.md`.

**Tests:**
- `tests/potential/services/track_state/test_gate_verdict.py`, `tests/potential/services/test_obzvon_gate_service.py`, `tests/potential/repositories/test_redis_obzvon_lock.py`, `tests/call_bot/features/trainee/test_render_batch_locked.py`, `tests/call_bot/features/trainee/handlers/test_obzvon_lock_block.py`, `tests/call_bot/test_lock_sweep.py`, `tests/libs/test_no_cross_project_import.py` (extend existing drift-lock), `tests/potential/services/test_obzvon_gate_logging.py`.

---

## Task 1: `ObzvonGateReader` libs Protocol

**Files:**
- Modify: `libs/repositories/protocols.py`
- Test: `tests/libs/test_obzvon_gate_protocol.py`

- [ ] **Step 1: Write the failing test** (structural — the Protocol exists with the two methods)

```python
# tests/libs/test_obzvon_gate_protocol.py
from libs.repositories.protocols import ObzvonGateReader


def test_protocol_surface():
    assert hasattr(ObzvonGateReader, "is_obzvon_locked")
    assert hasattr(ObzvonGateReader, "recompute")
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError: ObzvonGateReader`)

Run: `pytest tests/libs/test_obzvon_gate_protocol.py -v`

- [ ] **Step 3: Add the Protocol**

```python
# libs/repositories/protocols.py — append
@runtime_checkable
class ObzvonGateReader(Protocol):
    """Obzvon discipline gate — implemented in potential/, consumed by call_bot.

    is_obzvon_locked reads the Redis-cached flag (O(1), no fold) for the render
    path. recompute folds the trainee's potential roster, refreshes the cache,
    and returns the new flag (used by obzvon-entry/pipeline-entry/nightly).
    """

    async def is_obzvon_locked(self, telegram_id: int) -> bool: ...

    async def recompute(self, telegram_id: int) -> bool: ...
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/test_obzvon_gate_protocol.py -v`

- [ ] **Step 5: Commit**

```bash
git add libs/repositories/protocols.py tests/libs/test_obzvon_gate_protocol.py
git commit -m "feat(gate): add ObzvonGateReader libs Protocol (cross-project boundary)"
```

---

## Task 2: Extract `track_days_to_event` (DRY) + `build_candidate_row`

**Files:**
- Modify: `potential/services/track_state/sort_key.py`
- Modify: `potential/services/track_state/fold.py`
- Modify: `potential/services/list_service.py` (reuse `build_candidate_row`)
- Test: `tests/potential/services/track_state/test_track_days_to_event.py`

- [ ] **Step 1: Write the failing test** (parity — the new helper returns the same per-track date the filtered sort uses; reuse the existing CandidateRow factories under `tests/potential`)

```python
# tests/potential/services/track_state/test_track_days_to_event.py
# Executor: import the existing CandidateRow/track-state factories used across
# tests/potential (e.g. make_candidate_row with an active coke / active analyses /
# track_c). Build an active row, assert:
#   track_days_to_event(row, "C", today) == (row.track_c.end_date - today).days
# and that min_open_action_days returns the minimum across visible tracks.
from datetime import date, timedelta

from potential.services.track_state.gate_verdict import min_open_action_days
from potential.services.track_state.sort_key import track_days_to_event
# ... build rows via existing factories ...


def test_track_c_days_matches_end_date(make_active_track_c_row):
    today = date(2026, 6, 6)
    row = make_active_track_c_row(end_date=today + timedelta(days=3))
    assert track_days_to_event(row, "C", today) == 3
    assert min_open_action_days(row, today) == 3
```

> Executor: if no shared CandidateRow factory exists, locate the closest one in `tests/potential/.../conftest.py` and add a thin `make_active_track_c_row` fixture there.

- [ ] **Step 2: Run — expect FAIL** (`ImportError: track_days_to_event` / `min_open_action_days`)

Run: `pytest tests/potential/services/track_state/test_track_days_to_event.py -v`

- [ ] **Step 3: Expose `track_days_to_event` in `sort_key.py` reusing the existing privates**

```python
# potential/services/track_state/sort_key.py — add a public function; reuse the
# existing _track_a_date / _track_b_date / _track_d_date helpers (already present).
def track_days_to_event(row: CandidateRow, track: str, today: date) -> int:
    """Days-to-event for one ACTIVE track (negative = overdue). Reused by the
    obzvon gate and the filtered sort so the two never drift."""
    if track == "A":
        return _track_a_date(row, today)
    if track == "B":
        return _track_b_date(row, today)
    if track == "C":
        return (row.track_c.end_date - today).days if row.track_c.end_date else 0
    if track == "D":
        return _track_d_date(row, today)
    return 0
```

- [ ] **Step 4: Add public `build_candidate_row` in `fold.py`; have `list_service` reuse it**

```python
# potential/services/track_state/fold.py — add (move the body of
# ListPageService._build_candidate_row here verbatim; it already lives in this
# package's neighbourhood). Keep imports local to avoid a layer cycle.
import copy
from datetime import date

from potential.models.enums import PriorityGroup
from potential.models.candidate_event import CandidateEvent
from potential.models.list_page import CandidateRow, ContactRow
from potential.services.track_state.fresh_cycle import compute_is_fresh_cycle
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import compute_sort_key


def build_candidate_row(
    contact: ContactRow, events: list[CandidateEvent], *, now: date
) -> CandidateRow:
    f = fold_card_states(events, now=now, program_type=contact.program_type)
    is_fresh = compute_is_fresh_cycle(events)
    base = CandidateRow(
        id=contact.id, name=contact.name, pipeline_added_at=contact.pipeline_added_at,
        period=f.period, coke=f.coke, track_c=f.track_c, final=f.final,
        card_mode=f.mode, priority_group=PriorityGroup.NEW, sort_key=(0, 0, 0.0, 0),
        track_d=f.track_d, is_fresh_cycle=is_fresh, analyses=f.analyses,
        doctor_1st=f.doctor_1st, doctor_2nd=f.doctor_2nd, treatment=f.treatment,
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, now)
    return copy.replace(with_group, sort_key=sk)
```

Then in `list_service.py`, replace `_build_candidate_row`'s body with a delegation to `build_candidate_row` (keep `_safe_build_candidate_row` wrapping it):

```python
# list_service.py
from potential.services.track_state.fold import build_candidate_row
# ...
    @staticmethod
    def _build_candidate_row(contact, events, *, now):
        return build_candidate_row(contact, events, now=now)
```

- [ ] **Step 5: Run — expect PASS** for the new test AND the full potential list suite (behaviour must be unchanged).

Run: `pytest tests/potential/services/track_state/ tests/potential/services/test_list_service.py -v`

- [ ] **Step 6: Commit**

```bash
git add potential/services/track_state/sort_key.py potential/services/track_state/fold.py potential/services/list_service.py tests/potential/services/track_state/test_track_days_to_event.py
git commit -m "refactor(potential): extract track_days_to_event + build_candidate_row for reuse"
```

---

## Task 3: `compute_gate_verdict` (pure)

**Files:**
- Create: `potential/services/track_state/gate_verdict.py`
- Test: `tests/potential/services/track_state/test_gate_verdict.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/track_state/test_gate_verdict.py
from datetime import date, timedelta

from potential.services.track_state.gate_verdict import compute_gate_verdict
# Executor: reuse existing factories to build rows in each state.

TODAY = date(2026, 6, 6)


def test_fresh_row_is_fresh(make_fresh_cycle_row):
    assert compute_gate_verdict(make_fresh_cycle_row(), TODAY) == "fresh"


def test_idle_row_is_idle(make_idle_row):
    assert compute_gate_verdict(make_idle_row(), TODAY) == "idle"


def test_active_future_is_clean(make_active_track_c_row):
    row = make_active_track_c_row(end_date=TODAY + timedelta(days=2))
    assert compute_gate_verdict(row, TODAY) == "clean"


def test_active_today_is_clean(make_active_track_c_row):
    row = make_active_track_c_row(end_date=TODAY)  # due today, day not over
    assert compute_gate_verdict(row, TODAY) == "clean"


def test_active_past_is_overdue(make_active_track_c_row):
    row = make_active_track_c_row(end_date=TODAY - timedelta(days=1))
    assert compute_gate_verdict(row, TODAY) == "overdue"
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError`)

Run: `pytest tests/potential/services/track_state/test_gate_verdict.py -v`

- [ ] **Step 3: Implement the verdict (reuse priority + dates)**

```python
# potential/services/track_state/gate_verdict.py
from __future__ import annotations

from datetime import date
from typing import Literal

from potential.models.enums import PriorityGroup
from potential.models.list_page import CandidateRow
from potential.services.track_state.priority import list_visible_tracks
from potential.services.track_state.sort_key import track_days_to_event

GateVerdict = Literal["idle", "overdue", "fresh", "clean"]


def min_open_action_days(row: CandidateRow, today: date) -> int:
    """Smallest days-to-event across all ACTIVE tracks (negative = overdue)."""
    visible = list_visible_tracks(row)
    return min(track_days_to_event(row, t, today) for t in visible)


def compute_gate_verdict(row: CandidateRow, today: date) -> GateVerdict:
    """A girl is bad iff fresh / idle / overdue; clean otherwise.

    Reuses compute_priority_group (NEW⟺fresh, IDLE⟺idle) and the per-track
    date helpers (any active action with due date < today ⟹ overdue). An action
    due TODAY is still clean (the day is not over).
    """
    group = row.priority_group
    if group == PriorityGroup.NEW:
        return "fresh"
    if group == PriorityGroup.IDLE:
        return "idle"
    if min_open_action_days(row, today) < 0:
        return "overdue"
    return "clean"
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/services/track_state/test_gate_verdict.py -v`

- [ ] **Step 5: Commit**

```bash
git add potential/services/track_state/gate_verdict.py tests/potential/services/track_state/test_gate_verdict.py
git commit -m "feat(gate): compute_gate_verdict reusing priority + track dates"
```

---

## Task 4: Redis lock-flag store

**Files:**
- Create: `potential/repositories/redis_obzvon_lock.py`
- Test: `tests/potential/repositories/test_redis_obzvon_lock.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/repositories/test_redis_obzvon_lock.py
import pytest
from fakeredis.aioredis import FakeRedis

from potential.repositories.redis_obzvon_lock import RedisObzvonLock


@pytest.fixture
def store():
    return RedisObzvonLock(FakeRedis(decode_responses=True))


async def test_missing_flag_reads_unlocked(store):
    assert await store.get(123) is None  # cold cache → caller treats as unlocked


async def test_set_true_then_get_true(store):
    await store.set(123, True)
    assert await store.get(123) is True


async def test_set_false_then_get_false(store):
    await store.set(123, False)
    assert await store.get(123) is False
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError`)

Run: `pytest tests/potential/repositories/test_redis_obzvon_lock.py -v`

- [ ] **Step 3: Implement the store**

```python
# potential/repositories/redis_obzvon_lock.py
from __future__ import annotations

import stamina
from redis.asyncio import Redis

_KEY = "call:obzvon_lock:{tid}"
# Safety net only — the nightly sweep rebuilds every flag, so a 2-day TTL just
# garbage-collects flags of trainees who went inactive.
_TTL_SECONDS = 2 * 24 * 60 * 60


class RedisObzvonLock:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
    async def get(self, telegram_id: int) -> bool | None:
        """Cached flag. None = no key yet (cold cache → caller treats as unlocked)."""
        raw = await self._redis.get(_KEY.format(tid=telegram_id))
        if raw is None:
            return None
        return raw == "1"

    @stamina.retry(on=(ConnectionError, TimeoutError, OSError), attempts=3, timeout=5)
    async def set(self, telegram_id: int, locked: bool) -> None:
        await self._redis.set(
            _KEY.format(tid=telegram_id), "1" if locked else "0", ex=_TTL_SECONDS
        )
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/repositories/test_redis_obzvon_lock.py -v`

- [ ] **Step 5: Commit**

```bash
git add potential/repositories/redis_obzvon_lock.py tests/potential/repositories/test_redis_obzvon_lock.py
git commit -m "feat(gate): Redis obzvon-lock flag store (cache-aside, 2-day TTL)"
```

---

## Task 5: `ObzvonGateService` — roster fold + cache + fail-open + logging

**Files:**
- Create: `potential/services/obzvon_gate_service.py`
- Test: `tests/potential/services/test_obzvon_gate_service.py`

- [ ] **Step 1: Write the failing test** (orchestration isolated from the fold — patch the verdict so we don't hand-build events)

```python
# tests/potential/services/test_obzvon_gate_service.py
from unittest.mock import AsyncMock

import pytest
from fakeredis.aioredis import FakeRedis

from potential.models.list_page import ContactRow
from potential.repositories.redis_obzvon_lock import RedisObzvonLock
from potential.services.obzvon_gate_service import ObzvonGateService


def _contact(cid):
    from datetime import datetime, UTC
    return ContactRow(id=cid, name="x", pipeline_added_at=datetime(2026, 1, 1, tzinfo=UTC), program_type=None)


@pytest.fixture
def make_service():
    def factory(rows, verdicts):
        reader = AsyncMock()
        reader.get_page.return_value = rows
        events = AsyncMock()
        events.get_batch_for_contacts.return_value = {r.id: [] for r in rows}
        store = RedisObzvonLock(FakeRedis(decode_responses=True))
        svc = ObzvonGateService(reader=reader, events=events, lock_store=store)
        # patch the per-contact fold→verdict to canned values keyed by id
        svc._verdict_for = lambda cr, evs, now: verdicts[cr.id]  # type: ignore[method-assign]
        return svc, store
    return factory


async def test_empty_roster_unlocked(make_service):
    svc, store = make_service([], {})
    assert await svc.recompute(7) is False
    assert await store.get(7) is False


async def test_any_bad_contact_locks(make_service):
    rows = [_contact(1), _contact(2)]
    svc, store = make_service(rows, {1: "clean", 2: "overdue"})
    assert await svc.recompute(7) is True
    assert await store.get(7) is True


async def test_all_clean_unlocks(make_service):
    rows = [_contact(1), _contact(2)]
    svc, store = make_service(rows, {1: "clean", 2: "clean"})
    assert await svc.recompute(7) is False


async def test_is_obzvon_locked_reads_cache_cold_is_unlocked(make_service):
    svc, store = make_service([], {})
    assert await svc.is_obzvon_locked(7) is False  # cold cache → unlocked


async def test_recompute_failure_is_fail_open(make_service):
    svc, store = make_service([], {})
    await store.set(7, True)  # previous flag
    svc._reader.get_page.side_effect = ConnectionError("db down")  # type: ignore[attr-defined]
    # fail-open: keep previous flag, do NOT crash
    result = await svc.recompute(7)
    assert result is True
    assert await store.get(7) is True
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError`)

Run: `pytest tests/potential/services/test_obzvon_gate_service.py -v`

- [ ] **Step 3: Implement the service**

```python
# potential/services/obzvon_gate_service.py
from __future__ import annotations

from datetime import date

import structlog

from libs.common.time import business_today
from potential.models.candidate_event import CandidateEvent
from potential.models.list_page import ContactRow
from potential.repositories.protocols import ContactPotentialReader, EventBulkReader
from potential.repositories.redis_obzvon_lock import RedisObzvonLock
from potential.services.track_state.fold import build_candidate_row
from potential.services.track_state.gate_verdict import GateVerdict, compute_gate_verdict

logger = structlog.get_logger(__name__)

_BAD: frozenset[GateVerdict] = frozenset({"idle", "overdue", "fresh"})


class ObzvonGateService:
    """Implements libs ObzvonGateReader. Roster fold → locked bool, Redis-cached."""

    __slots__ = ("_events", "_lock_store", "_reader")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        lock_store: RedisObzvonLock,
    ) -> None:
        self._reader = reader
        self._events = events
        self._lock_store = lock_store

    async def is_obzvon_locked(self, telegram_id: int) -> bool:
        """O(1) cached read. Cold cache (None) → unlocked (edge j)."""
        cached = await self._lock_store.get(telegram_id)
        return bool(cached)

    async def recompute(self, telegram_id: int) -> bool:
        """Fold the roster, refresh the cache, return the new flag. Fail-open on
        INFRA errors only (a real bug propagates to the fire-and-forget done-
        callback / sweep per-trainee except — it must NOT be swallowed here)."""
        try:
            locked, reason, bad_id, roster_size = await self._compute(telegram_id)
        except (ConnectionError, TimeoutError, OSError):  # fail-open on infra blip
            # Graceful degradation (error-handling.md §5): a transient DB/Redis
            # failure keeps the PREVIOUS cached flag and logs (→ error topic) —
            # never hard-lock the obzvon screen on a blip (edge i). The render
            # reads the cache separately, so it is never blocked by this path.
            logger.exception("obzvon_lock_recompute_failed", manager_id=telegram_id)
            previous = await self._lock_store.get(telegram_id)
            return bool(previous)

        await self._lock_store.set(telegram_id, locked)
        logger.info(
            "obzvon_lock_recomputed",
            manager_id=telegram_id,
            locked=locked,
            reason=reason,
            roster_size=roster_size,
            bad_contact_id=bad_id,
        )
        return locked

    async def _compute(
        self, telegram_id: int
    ) -> tuple[bool, str, int | None, int]:
        roster = await self._reader.get_page(
            telegram_id, filter_=None, offset=0, limit=10_000
        )
        if not roster:
            return False, "clean", None, 0
        events = await self._events.get_batch_for_contacts([r.id for r in roster])
        now: date = business_today()
        for cr in roster:
            verdict = self._verdict_for(cr, events.get(cr.id, []), now)
            if verdict in _BAD:
                return True, verdict, cr.id, len(roster)
        return False, "clean", None, len(roster)

    @staticmethod
    def _verdict_for(
        contact: ContactRow, events: list[CandidateEvent], now: date
    ) -> GateVerdict:
        row = build_candidate_row(contact, events, now=now)
        return compute_gate_verdict(row, now)
```

> NOTE: the except is NARROW — `(ConnectionError, TimeoutError, OSError)` only (error-handling.md §5: never bare `except Exception` for degradation, it hides bugs). This is safe because `recompute` is never on a UI critical path: the render reads the cached flag separately (Task 9), `fire_and_forget_recompute` logs any propagated bug via its done-callback (Task 8), and the sweep wraps each call in a per-trainee try/except (Task 12). A genuine fold bug therefore surfaces in the error topic instead of being swallowed, while a transient infra blip fails open to the previous flag.

> Executor: confirm `EventBulkReader.get_batch_for_contacts` and `ContactPotentialReader.get_page` signatures (read `potential/repositories/protocols.py`); match exactly.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/services/test_obzvon_gate_service.py -v`

- [ ] **Step 5: Commit**

```bash
git add potential/services/obzvon_gate_service.py tests/potential/services/test_obzvon_gate_service.py
git commit -m "feat(gate): ObzvonGateService roster fold + Redis cache + fail-open"
```

---

## Task 6: DI provider — provide the gate as the libs Protocol

**Files:**
- Create: `potential/providers/obzvon_gate.py`
- Modify: `potential/providers/__init__.py` (register the provider if it lists explicitly)
- Test: `tests/potential/providers/test_obzvon_gate_provider.py`

- [ ] **Step 1: Write the failing test** (container resolves `ObzvonGateReader`)

```python
# tests/potential/providers/test_obzvon_gate_provider.py
# Build the full app container (or a minimal one with InfraProvider + the gate
# provider) and assert it resolves ObzvonGateReader to an ObzvonGateService.
# Executor: mirror an existing potential provider test for the container fixture.
from libs.repositories.protocols import ObzvonGateReader
from potential.services.obzvon_gate_service import ObzvonGateService


async def test_container_resolves_gate(app_container):
    gate = await app_container.get(ObzvonGateReader)
    assert isinstance(gate, ObzvonGateService)
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/potential/providers/test_obzvon_gate_provider.py -v`

- [ ] **Step 3: Implement the provider** (REQUEST scope; mirror an existing potential service provider for scope + reader injection; `AnyOf` exposes both the concrete + the libs Protocol)

```python
# potential/providers/obzvon_gate.py
from dishka import Provider, Scope, provide
from dishka.integrations.base import AnyOf
from redis.asyncio import Redis

from libs.repositories.protocols import ObzvonGateReader
from potential.repositories.protocols import ContactPotentialReader, EventBulkReader
from potential.repositories.redis_obzvon_lock import RedisObzvonLock
from potential.services.obzvon_gate_service import ObzvonGateService


class ObzvonGateProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def lock_store(self, redis: Redis) -> RedisObzvonLock:
        return RedisObzvonLock(redis)

    @provide
    def gate(
        self,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        lock_store: RedisObzvonLock,
    ) -> AnyOf[ObzvonGateService, ObzvonGateReader]:
        return ObzvonGateService(reader=reader, events=events, lock_store=lock_store)
```

> Executor: confirm `Redis` is APP-scoped and injectable (it is — `InfraProvider`). Confirm `ContactPotentialReader`/`EventBulkReader` are provided in potential providers (they are — `list_service` consumes them). Register `ObzvonGateProvider()` wherever `potential/providers/__init__.py::get_all_providers` assembles the list.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/providers/test_obzvon_gate_provider.py -v`

- [ ] **Step 5: Commit**

```bash
git add potential/providers/obzvon_gate.py potential/providers/__init__.py tests/potential/providers/test_obzvon_gate_provider.py
git commit -m "feat(gate): Dishka provider exposing the gate as libs ObzvonGateReader"
```

---

## Task 7: Render — force `danger` when locked

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py`
- Test: `tests/call_bot/features/trainee/test_render_batch_locked.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/test_render_batch_locked.py
from call_bot.features.trainee.render_batch import build_batch_content
from call_bot.models.call_state import ContactState
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID


def _btns(kb):
    return [b for row in kb.inline_keyboard for b in row]


def test_locked_forces_all_buttons_danger_keeps_icons():
    _t, kb = build_batch_content(
        [11], {11: ContactState()}, webapp_url="http://x",
        fresh_ad_ids=frozenset({11}), locked=True,
    )
    assert all(b.style == "danger" for b in _btns(kb))  # contacts + add + next_batch
    fresh = next(b for b in _btns(kb) if b.icon_custom_emoji_id)
    assert fresh.icon_custom_emoji_id == TELEGRAM_EMOJI_ID  # icon unchanged


def test_unlocked_keeps_f1_status_colour():
    _t, kb = build_batch_content([11], {11: ContactState()}, locked=False)
    contact = next(b for b in _btns(kb) if b.callback_data and "contact" in b.callback_data)
    assert contact.style == "primary"  # F1 status colour (unprocessed → blue)
```

- [ ] **Step 2: Run — expect FAIL** (`build_batch_content() got an unexpected keyword 'locked'`)

Run: `pytest tests/call_bot/features/trainee/test_render_batch_locked.py -v`

- [ ] **Step 3: Thread `locked` through the render functions** — add `locked: bool = False` to `build_batch_content`, `build_batch_keyboard`, `empty_batch_content`, `render_batch_list`, `fire_and_forget_batch_render`. In `build_batch_keyboard`, when `locked`, set every button's `style="danger"` (contacts, add-contact, next_batch); keep `icon_custom_emoji_id` and texts (📇 / badge) unchanged. Example for the contact buttons + footer:

```python
def build_batch_keyboard(batch, states, all_processed, *, webapp_url="",
                         fresh_ad_ids=frozenset(), locked=False):
    def _style(state) -> str:
        return "danger" if locked else contact_button_style(state)

    rows: list[list[InlineKeyboardButton]] = []
    if webapp_url:
        rows.append([styled_button(
            BatchListTemplates.btn_add_contact(),
            TraineeAction(action="add_contact").pack(),
            style="danger" if locked else "primary",
        )])
    buttons: list[InlineKeyboardButton] = []
    for cid in batch:
        state = states.get(cid, _DEFAULT_STATE)
        cd = TraineeAction(action="contact", contact_id=cid).pack()
        if cid in fresh_ad_ids and not _is_processed(state):
            buttons.append(InlineKeyboardButton(
                text=" ", callback_data=cd, style=_style(state),
                icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
            ))
        else:
            buttons.append(InlineKeyboardButton(
                text="\U0001f4c7", callback_data=cd, style=_style(state),
            ))
    for i in range(0, len(buttons), 5):
        rows.append(buttons[i:i + 5])
    rows.append([InlineKeyboardButton(
        text=BatchListTemplates.btn_new_batch(),
        callback_data=TraineeAction(action="next_batch").pack(),
        style="danger" if locked else "primary",
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)
```

Thread `locked` through `build_batch_content` → `build_batch_keyboard`/`empty_batch_content`, and through `render_batch_list`/`fire_and_forget_batch_render` (forward the kwarg). For `empty_batch_content`, force `danger` on the single button when locked.

- [ ] **Step 4: Run — expect PASS.** Run the trainee render suite to fix existing callers (they default `locked=False`, so no break).

Run: `pytest tests/call_bot/features/trainee -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/test_render_batch_locked.py
git commit -m "feat(gate): obzvon render forces danger on all buttons when locked"
```

---

## Task 8: Toast string + recompute helper

**Files:**
- Modify: `call_bot/features/trainee/templates/batch_list.py` (`obzvon_locked`)
- Create: `call_bot/features/trainee/gate_recompute.py`
- Test: `tests/call_bot/features/trainee/test_gate_recompute.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/test_gate_recompute.py
from unittest.mock import AsyncMock

from call_bot.features.trainee.gate_recompute import (
    drain_pending_recomputes,
    fire_and_forget_recompute,
)
from call_bot.features.trainee.templates import BatchListTemplates
from libs.i18n import _lang_var


async def test_fire_and_forget_calls_recompute():
    gate = AsyncMock()
    fire_and_forget_recompute(gate, 99)
    await drain_pending_recomputes()
    gate.recompute.assert_awaited_once_with(99)


def test_obzvon_locked_toast_bilingual():
    _lang_var.set("uz")
    assert "Potensial" in BatchListTemplates.obzvon_locked()
    _lang_var.set("ru")
    assert "Потенциальных" in BatchListTemplates.obzvon_locked()
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/call_bot/features/trainee/test_gate_recompute.py -v`

- [ ] **Step 3: Add the toast string**

```python
# templates/batch_list.py
    @staticmethod
    def obzvon_locked() -> str:
        return _t(
            ru="🔒 Сначала назначь действия в Потенциальных",
            uz="🔒 Avval Potensiallarda harakatlarni tayinlang",
        )
```

- [ ] **Step 4: Implement the fire-and-forget recompute helper** (strong-ref set + done-callback per async-python-patterns)

```python
# call_bot/features/trainee/gate_recompute.py
from __future__ import annotations

import asyncio

import structlog

from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[bool]] = set()


def _on_done(task: asyncio.Task[bool]) -> None:
    _pending.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("obzvon_lock_recompute_task_failed", exc_info=task.exception())


def fire_and_forget_recompute(gate: ObzvonGateReader, telegram_id: int) -> None:
    """Recompute the trainee's obzvon lock off the critical path (never blocks UI)."""
    task = asyncio.create_task(gate.recompute(telegram_id), name=f"gate-recompute-{telegram_id}")
    _pending.add(task)
    task.add_done_callback(_on_done)


async def drain_pending_recomputes() -> None:
    """Await all pending recompute tasks. For tests + the /start drain path."""
    if _pending:
        await asyncio.gather(*_pending, return_exceptions=True)
```

> NOTE: add `drain_pending_recomputes` to the mock-server `_drain_all_renders` set (testing.md §21) so E2E teardown awaits these tasks.

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/call_bot/features/trainee/test_gate_recompute.py -v`

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/templates/batch_list.py call_bot/features/trainee/gate_recompute.py tests/call_bot/features/trainee/test_gate_recompute.py
git commit -m "feat(gate): obzvon_locked toast + fire_and_forget recompute helper"
```

---

## Task 9: Obzvon entry reads cache + renders locked + fires recompute

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`, `tab_switch_callback.py`, `handlers/batch.py` (`handle_next_batch`, `handle_on_back`)
- Test: `tests/call_bot/features/trainee/handlers/test_obzvon_entry_locked.py`

This task injects `ObzvonGateReader` into the obzvon entry paths, reads `is_obzvon_locked` to pass `locked=` into the render, and fires `fire_and_forget_recompute` so the cache self-heals.

- [ ] **Step 1: Write the failing test** (render carries `locked=True` when the gate says locked; recompute fired)

```python
# tests/call_bot/features/trainee/handlers/test_obzvon_entry_locked.py
# Executor: drive the obzvon-list render path (e.g. handle_on_back or the
# tab-switch coordinator) with a gate stub returning is_obzvon_locked=True;
# assert the rendered keyboard buttons are all `danger` AND gate.recompute was
# scheduled. Reuse the existing batch-handler test fixtures (MockTelegramBot or
# the extracted handle_* functions called directly).
```

Concrete unit form (extend `handle_on_back` to accept the gate):

```python
from unittest.mock import AsyncMock

from call_bot.features.trainee.handlers.batch import handle_on_back


async def test_back_renders_locked_when_gate_locked(monkeypatch):
    captured = {}

    async def fake_render(*a, **k):
        captured["locked"] = k.get("locked")

    monkeypatch.setattr(
        "call_bot.features.trainee.handlers.batch.render_batch_list", fake_render
    )
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True
    session = AsyncMock()
    session.get_batch.return_value = [11]
    session.get_main_msg_id.return_value = 50
    session.get_batch_ad_fresh.return_value = set()
    call_state = AsyncMock()
    call_state.get_batch_states.return_value = {11: __import__("call_bot.models.call_state", fromlist=["ContactState"]).ContactState()}
    main_msg = AsyncMock()
    await handle_on_back(
        bot=AsyncMock(), telegram_id=1, trainee_session=session,
        call_state=call_state, main_msg=main_msg, settings=AsyncMock(),
        gate=gate,
    )
    assert captured["locked"] is True
```

> Note: `handle_on_back` currently uses `fire_and_forget_batch_render`; switch it (and any obzvon-list entry) to read `locked = await gate.is_obzvon_locked(tid)`, pass `locked=locked` to the render, then `fire_and_forget_recompute(gate, tid)`.

- [ ] **Step 2: Run — expect FAIL** (`handle_on_back` has no `gate` param)

Run: `pytest tests/call_bot/features/trainee/handlers/test_obzvon_entry_locked.py -v`

- [ ] **Step 3: Wire the gate into each obzvon-list entry** (read `start.py`, `tab_switch_callback.py`, `batch.py` and the tab-render coordinator; inject `FromDishka[ObzvonGateReader]`, read `is_obzvon_locked`, pass `locked=`, fire recompute). Pattern per entry:

```python
locked = await gate.is_obzvon_locked(telegram_id)
# ... pass locked=locked into render_batch_list / fire_and_forget_batch_render ...
fire_and_forget_recompute(gate, telegram_id)
```

Apply to: `/start` obzvon render, tab-switch-to-obzvon render, `handle_next_batch` final render, `handle_on_back` render. Each handler signature gains `gate: FromDishka[ObzvonGateReader]` (and the extracted helpers gain a `gate` parameter).

- [ ] **Step 4: Run — expect PASS.** Run the trainee handler + E2E suites.

Run: `pytest tests/call_bot/features/trainee -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/ tests/call_bot/features/trainee/handlers/test_obzvon_entry_locked.py
git commit -m "feat(gate): obzvon entry reads cached lock + renders danger + self-heals"
```

---

## Task 10: Toast-block obzvon actions when locked

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py` (`on_contact`, `on_call`), `handlers/add_contact.py`, `handlers/batch.py` (`handle_next_batch`)
- Test: `tests/call_bot/features/trainee/handlers/test_obzvon_lock_block.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/handlers/test_obzvon_lock_block.py
# When gate.is_obzvon_locked → True:
#  - on_contact: shows obzvon_locked() toast, does NOT open a card (no card render).
#  - on_call: shows toast, does NOT initiate a call.
#  - add_contact entry: shows toast, does NOT enter the add flow.
#  - handle_next_batch: shows toast, does NOT release/load.
# Executor: drive via MockTelegramBot.click_button with a TestProvider gate stub
# returning True; assert callback popup text == BatchListTemplates.obzvon_locked()
# and the downstream service mock was NOT called.
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/call_bot/features/trainee/handlers/test_obzvon_lock_block.py -v`

- [ ] **Step 3: Add an early lock-guard to each obzvon ACTION handler** (uses `@flags.callback_answer(pre=False)` + `callback_answer.text`):

```python
    if await gate.is_obzvon_locked(telegram_id):
        callback_answer.text = BatchListTemplates.obzvon_locked()
        logger.info("obzvon_lock_blocked", telegram_id=telegram_id, surface="on_contact")
        return
```

Apply the guard at the TOP of: `on_contact`, `on_call`, the add-contact entry handler, and `handle_next_batch` (before its existing dispatch). Each gains `gate: FromDishka[ObzvonGateReader]`. The tab-switch handler does NOT get the guard (the tab row must stay usable).

> For `on_call` (already `pre=False`?) confirm the decorator order `@router → @flags.callback_answer(pre=False) → @inject` (handlers.md §12). For handlers currently auto-answered (`pre=True`), add `@flags.callback_answer(pre=False)` + the `callback_answer: CallbackAnswer` param so the toast text can be set.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/call_bot/features/trainee/handlers/test_obzvon_lock_block.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/ tests/call_bot/features/trainee/handlers/test_obzvon_lock_block.py
git commit -m "feat(gate): toast-block obzvon contact/call/add/next_batch when locked"
```

---

## Task 11: Pipeline-entry fires recompute(owner)

**Files:**
- Modify: `call_bot/services/pipeline_entry.py`
- Test: `tests/call_bot/services/test_pipeline_entry_recompute.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/services/test_pipeline_entry_recompute.py
# After the pipeline-entry write (added_to_pipeline + status flip), the owner's
# obzvon lock must be recomputed (a girl ENTERING the roster can re-lock).
# Executor: read pipeline_entry.py for the exact method + how it learns the owner
# (the assigning trainee's telegram_id). Assert gate.recompute(owner) is scheduled.
from unittest.mock import AsyncMock


async def test_pipeline_entry_recomputes_owner_lock(...):
    gate = AsyncMock()
    # ... construct PipelineEntryService with gate injected, run the entry ...
    # then drain and assert gate.recompute called with the owner telegram_id.
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/call_bot/services/test_pipeline_entry_recompute.py -v`

- [ ] **Step 3: Inject the gate + fire recompute after the write** (read `pipeline_entry.py` first; the service writes `added_to_pipeline` and flips status to warm/hot — append a fire-and-forget recompute of the owner). If the service must stay framework-free, fire from the *handler* that calls it instead; pick the layer that already knows the owner telegram_id. Use `fire_and_forget_recompute(gate, owner)`.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/call_bot/services/test_pipeline_entry_recompute.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/pipeline_entry.py tests/call_bot/services/test_pipeline_entry_recompute.py
git commit -m "feat(gate): pipeline-entry recomputes the owner's obzvon lock"
```

---

## Task 12: Nightly Tashkent-midnight sweep

**Files:**
- Modify: `main.py` (`_lock_sweep_forever`, lifespan start/cancel)
- Create: `call_bot/services/lock_sweep.py` (the testable sweep body)
- Test: `tests/call_bot/test_lock_sweep.py`

- [ ] **Step 1: Write the failing test** (worker unit — mock container/bot/session; per-trainee error isolation; re-render only on changed flag)

```python
# tests/call_bot/test_lock_sweep.py
from unittest.mock import AsyncMock

from call_bot.services.lock_sweep import run_lock_sweep


async def test_sweep_recomputes_every_trainee_and_isolates_failures():
    gate = AsyncMock()
    gate.recompute.side_effect = [True, ConnectionError("x"), False]  # middle fails
    deps = AsyncMock()
    deps.list_trainee_ids.return_value = [1, 2, 3]
    summary = await run_lock_sweep(
        trainee_ids=[1, 2, 3], gate=gate, rerender=AsyncMock(),
    )
    assert gate.recompute.await_count == 3  # failure of #2 did NOT abort the sweep
    assert summary.errors == 1
    assert summary.locked_count == 1


async def test_sweep_rerenders_only_changed():
    gate = AsyncMock()
    gate.recompute.return_value = True
    rerender = AsyncMock()
    await run_lock_sweep(trainee_ids=[1], gate=gate, rerender=rerender)
    rerender.assert_awaited_once_with(1, True)
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError: run_lock_sweep`)

Run: `pytest tests/call_bot/test_lock_sweep.py -v`

- [ ] **Step 3: Implement the testable sweep body**

```python
# call_bot/services/lock_sweep.py
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import structlog

from libs.repositories.protocols import ObzvonGateReader

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SweepSummary:
    trainees: int
    locked_count: int
    errors: int


async def run_lock_sweep(
    *,
    trainee_ids: list[int],
    gate: ObzvonGateReader,
    rerender: Callable[[int, bool], Awaitable[None]],
) -> SweepSummary:
    """Recompute every trainee's lock; re-render their obzvon list. One trainee's
    failure must not abort the sweep (per-trainee try/except + logger.exception)."""
    logger.info("obzvon_lock_sweep_started", trainees=len(trainee_ids))
    locked_count = 0
    errors = 0
    for tid in trainee_ids:
        try:
            locked = await gate.recompute(tid)
            locked_count += int(locked)
            await rerender(tid, locked)
        except Exception:
            errors += 1
            logger.exception("obzvon_lock_sweep_trainee_failed", manager_id=tid)
    logger.info(
        "obzvon_lock_sweep_completed",
        trainees=len(trainee_ids),
        locked_count=locked_count,
        errors=errors,
    )
    return SweepSummary(trainees=len(trainee_ids), locked_count=locked_count, errors=errors)
```

- [ ] **Step 4: Wire the supervised loop in `main.py`** (mirror `_set_webhook_forever`): sleep until next Tashkent midnight via `now_tashkent()`, then resolve `ObzvonGateReader` + `ManagerRoleReader` + `Bot` + `RedisTraineeSession` + `RedisCallState` + `Settings` from `app.state.dishka_container`, build the trainee id list (active TRAINEE managers), and call `run_lock_sweep` with a `rerender(tid, locked)` closure that edits the obzvon list message **only if** the trainee has a `main_msg_id`, is on the obzvon tab, and is on the list (`current_contact_id is None`) — reuse `render_batch_list(..., locked=locked)`. Store `app.state.lock_sweep_task`; cancel it in shutdown (copy the `webhook_task` cancel block).

```python
# main.py — sketch
async def _lock_sweep_forever(app: FastAPI) -> None:
    while True:
        try:
            await asyncio.sleep(_seconds_until_tashkent_midnight())
            async with app.state.dishka_container() as request:
                gate = await request.get(ObzvonGateReader)
                # ... resolve managers/session/bot ...
                ids = [m.telegram_id for m in await managers.get_active_by_role(ManagerRole.TRAINEE)]
                await run_lock_sweep(trainee_ids=ids, gate=gate, rerender=_make_rerender(...))
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("obzvon_lock_sweep_loop_error")
            await asyncio.sleep(60)  # avoid a hot crash loop
```

Start it after `dp.emit_startup(...)`:
```python
        app.state.lock_sweep_task = asyncio.create_task(
            _lock_sweep_forever(app), name="obzvon-lock-sweep"
        )
        app.state.lock_sweep_task.add_done_callback(_on_sweep_task_done)
```
Cancel in shutdown (mirror the `webhook_task` block).

> Executor: `_seconds_until_tashkent_midnight()` uses `now_tashkent()` (`libs/common/timezone.py`) — compute the next midnight in Asia/Tashkent. Add a small unit test for it with `frozen_now`.

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/call_bot/test_lock_sweep.py -v`

- [ ] **Step 6: Commit**

```bash
git add main.py call_bot/services/lock_sweep.py tests/call_bot/test_lock_sweep.py
git commit -m "feat(gate): nightly Tashkent-midnight obzvon-lock sweep (supervised loop)"
```

---

## Task 13: Drift-locks — flow logging + cross-project import + behaviour capture

**Files:**
- Test: `tests/potential/services/test_obzvon_gate_logging.py`
- Test: extend `tests/libs/test_no_cross_project_import.py` (or wherever the boundary drift-lock lives)

- [ ] **Step 1: Write the failing tests**

```python
# tests/potential/services/test_obzvon_gate_logging.py
from pathlib import Path


def test_recompute_emits_business_event():
    src = Path("potential/services/obzvon_gate_service.py").read_text()
    assert "obzvon_lock_recomputed" in src
    assert "obzvon_lock_recompute_failed" in src


def test_sweep_flow_has_start_and_complete():
    src = Path("call_bot/services/lock_sweep.py").read_text()
    assert "obzvon_lock_sweep_started" in src
    assert "obzvon_lock_sweep_completed" in src
    assert "obzvon_lock_sweep_trainee_failed" in src
```

```python
# extend the existing boundary drift-lock: assert no `from potential` / `import potential`
# appears under call_bot/ (the gate is consumed ONLY via libs ObzvonGateReader).
def test_call_bot_does_not_import_potential():
    import subprocess
    out = subprocess.run(
        ["grep", "-rn", "-E", r"^\s*(from|import)\s+potential", "call_bot/"],
        capture_output=True, text=True,
    )
    assert out.stdout == "", f"call_bot must not import potential:\n{out.stdout}"
```

- [ ] **Step 2: Run — expect PASS** (events implemented in Tasks 5/12; boundary respected by the libs Protocol). If the boundary test fails, find the offending import and route it through `ObzvonGateReader`.

Run: `pytest tests/potential/services/test_obzvon_gate_logging.py tests/libs/test_no_cross_project_import.py -v`

- [ ] **Step 3: Commit**

```bash
git add tests/potential/services/test_obzvon_gate_logging.py tests/libs/test_no_cross_project_import.py
git commit -m "test(gate): drift-locks for lock flow logging + no call_bot→potential import"
```

---

## Task 14 (FINAL): Spec + skill sync + redis-keys doc + drift-locks green

**Files:**
- Modify: `docs/call/batch-list.md`, `docs/call/tabs.md` (+ `docs/call/system/batch-list.md`, `docs/call/system/tabs.md`)
- Create: `docs/potential/system/obzvon-gate.md`
- Modify: `docs/call/system/redis-keys.md` (the new `call:obzvon_lock:{tid}` key), events catalog
- Regenerate: `qa-assistant/.claude/skills/` via `setup_qa_assistant.sh`

- [ ] **Step 1: Grep `_t` pairs for the RU/UZ table** (UZ verbatim from code; drift audit)

Run: `grep -rn "_t(" call_bot/features/trainee/templates/batch_list.py | grep -i "obzvon_locked\|Потенциальн"`

- [ ] **Step 2: Update the MANAGER specs** (English prose + mock-ups; RU/UZ ONLY in the `## Все строки (RU / UZ)` table):
  - `docs/call/batch-list.md` — the locked state: every obzvon button turns red; any tap shows the 🔒 toast; nothing opens; how to clear it (go to Потенциальные, give every girl an open future-dated action). RU/UZ row: `obzvon_locked` (UZ verbatim from code).
  - `docs/call/tabs.md` — when obzvon is locked the tab row STAYS usable so the trainee can switch to Потенциальные and fix things; the lock colours the obzvon content, not the tabs.

- [ ] **Step 3: Update / create the SYSTEM specs:**
  - `docs/call/system/batch-list.md` — `locked` render flag forces `danger` (overrides F1 colour); icons unchanged.
  - `docs/call/system/tabs.md` — obzvon-locked vs tabs usable.
  - `docs/potential/system/obzvon-gate.md` (**new**) — the gate computation (roster = `assigned_to` + hot/warm + `pipeline_added_at`; verdict idle/overdue/fresh/clean reusing `compute_priority_group` + `track_days_to_event`); the libs `ObzvonGateReader` Protocol + Dishka provision; Redis cache (`call:obzvon_lock:{tid}`, 2-day TTL, fail-open, cold=unlocked); recompute triggers (obzvon entry, pipeline-entry, nightly) — explicitly noting NO per-potential-event hook and why (memo read-and-refreshed on entry); nightly Tashkent-midnight sweep + re-render conditions. Events: `obzvon_lock_recomputed`, `obzvon_lock_blocked`, `obzvon_lock_sweep_started/completed`, `obzvon_lock_sweep_trainee_failed`, `obzvon_lock_recompute_failed`.
  - `docs/call/system/redis-keys.md` — add `call:obzvon_lock:{tid}` (string "1"/"0", 2-day TTL, owned by the potential gate service).

- [ ] **Step 4: Regenerate the assistant skills + run all drift-locks + full default suite + full suite**

```bash
bash scripts/setup_qa_assistant.sh
pytest tests/libs/docs -v                                   # Cyrillic-outside-table drift-lock
pytest tests/call_bot/ tests/libs/ tests/potential/         # default scope (~15s)
pytest tests/                                               # full suite (E2E + mock-server)
```
Expected: PASS. Fix any Cyrillic-outside-RU/UZ-table failures and any E2E that needs the gate stub (default `is_obzvon_locked=False` keeps existing E2E green; for the gate's E2E happy/locked paths seed the cache).

- [ ] **Step 5: Commit**

```bash
git add docs/ qa-assistant/
git commit -m "docs(gate): spec+skill sync for obzvon-locked-until-potential-clean gate"
```

---

## Self-Review (run before handoff)

**Spec coverage** — every design §2 item maps to a task:
- 2.1 three bad states (idle/overdue/fresh) → Task 3 (`compute_gate_verdict`).
- 2.2 single compute fn + DRY reuse → Tasks 2–5 (extract + verdict + service).
- 2.2 Redis cache-aside (O(1) read, fold off UI path) → Tasks 4–5, 9.
- 2.2 cross-project libs Protocol → Tasks 1, 6; boundary drift-lock → Task 13.
- 2.3 locked UI (red buttons + toast, tabs usable, on_call defensive) → Tasks 7, 9, 10.
- 2.4 recompute/read triggers (entry + pipeline-entry + nightly) → Tasks 9, 11, 12.
- 2.5 edges: a (old cycle ignored)→Task 3 via `compute_is_fresh_cycle`; b (today=clean)→Task 3; c (empty roster)→Task 5; d (other-manager action)→Task 3 (author-agnostic); e (lock flips mid-card)→Task 9/10; f (perf)→Tasks 4/5/9; g (sweep isolation)→Task 12; h (F1 colour override)→Task 7; i (fail-open)→Task 5; j (cold cache)→Tasks 4/5; k (key namespacing/TTL)→Task 4 + Task 14 doc; l (stale window)→accepted (Task 9 self-heal); m (call_bot roster-entry write)→Task 11.
- 2.7 toast string → Task 8. Logging events → Tasks 5/10/12, drift-lock Task 13.
- 2.8 spec sync → Task 14.

**Placeholder scan** — handler-wiring Tasks 9/10/11 intentionally instruct the executor to read the exact handler files (`start.py`, `tab_switch_callback.py`, `card.py`, `add_contact.py`, `pipeline_entry.py`) for injection points; the *behaviour* asserted (locked render flag, toast text, recompute scheduled, downstream-not-called) is concrete, and the core gate/verdict/cache/render/sweep code is fully written.

**Type consistency** — `ObzvonGateReader.{is_obzvon_locked, recompute}` defined Task 1, implemented Task 5, consumed Tasks 9–12; `GateVerdict` literal + `_BAD` set consistent across Tasks 3/5; `RedisObzvonLock.{get→bool|None, set}` consistent Tasks 4/5; `run_lock_sweep(*, trainee_ids, gate, rerender)` + `SweepSummary` consistent Task 12/test; render `locked` kwarg threaded identically through Task 7's chain and consumed in Task 9.

**Sequencing note (carry to handoff):** Plan A (F1+F3) ships FIRST — this plan's Task 7 render builds on F1's `next_batch` button + 📇. If Plan A is not yet merged into this branch, Task 7 must be reconciled with the pre-F1 render (executor checks `git log` for the F1 commits before starting Task 7).

---

## Execution Handoff

Per `.claude/rules/development-plan.md`, this plan executes via **`superpowers:executing-plans` in a FRESH main-context session (subagents FORBIDDEN)**, AFTER Plan A (F1+F3) is executed/reviewed/merged. Post-work then runs in its own clean session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
