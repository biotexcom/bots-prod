# Potential pipeline bugfixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix three independent potential-pipeline defects in one phase — (#1) the candidate card sinking in the chat, (#3) dead "Не попала в программу" finale code, (#4) slow/janky list & tab-switch rendering — then sync the business specs.

**Architecture:** Three independent parts sharing one phase/commit-set. Part A (perf) lands first because its shared-fold extraction is foundational and its changes are low-risk refactors. Part B (card re-post) is the largest/riskiest — a shared `repost_main_card_fresh` helper replaces edit-in-place at every clutter-generating flow + tab re-entry, persisting the new message id into the existing single `main_msg_id` Redis field. Part C is mechanical dead-code deletion (write-side only; enum + fold readers preserved). Part D is spec sync.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka DI, asyncpg, redis-py async, `cachetools.TTLCache` (already a dependency), pytest-asyncio + MockTelegramBot + fakeredis.

---

## Read before executing — skill audit trail (MANDATORY)

Skills **READ** in main context during planning:
- `python-performance` — Part A adds an in-memory cache + removes repeated folds; data-structure/caching guidance directly applies.
- `async-python-patterns` — Part A fire-and-forgets the tab render; Part B awaits delete→send→save ordering; both need task-lifecycle/strong-ref discipline.
- `python-design-patterns` — shared `fold_card_states` extraction (rule-of-three) and the `repost_main_card_fresh` helper; "start with a function, not a class".
- `redis-patterns` — Part B writes the new `main_msg_id` + cleanup list into the existing `call:session:{tid}` keys via `RedisPotentialSession` (no new key schema).
- `telegram-features` — `deleteMessage`/`deleteMessages` (48h window), service-message deletion limits, fire-and-forget edit error matrix.
- `python-testing-strategies` — handler-integration via `MockTelegramBot`, golden tests, drift-lock source-greps.
- `test-quality` — cache hit/miss/invalidation edge cases, golden fold equivalence, mutation gaps.
- `structured-logging` — every new path emits `*_started`/`*_completed` INFO events; cache hit/miss + re-post logged.
- `telegram-features`/mock parity — Part B's send-new + `deleteMessages` path must be served by `tests/mock_server/`.

Skills **SKIPPED** (proof):
- `postgres-patterns` / `supabase-postgres-best-practices` — no new SQL, no migrations, no schema change (cache is in-memory; Bug #2 is data-only and out of code scope this phase).
- `fastapi-patterns` — no API routes touched (webapp re-render path read-only; no new endpoint).
- `docker-patterns` / `docker-networking-images` — no Dockerfile/compose change.
- `error-handling-patterns` — reuse existing `contextlib.suppress(*_TG_ERRORS)` patterns; no new exception hierarchy.
- `python-idioms` — no idiom refactor targeted; follow surrounding style.

---

## File Structure

**New files:**
- `potential/services/track_state/fold.py` — `FoldedStates` frozen dataclass + `fold_card_states(events, *, now, program_type)`; the single shared fold used by list, counts, and card services.
- `potential/services/list_cache.py` — `ListRowCache` APP-scope holder wrapping `TTLCache[int, list[CandidateRow]]`.
- `potential/providers/list_cache.py` — Dishka provider for `ListRowCache` (APP scope).
- `potential/features/potential_pipeline/render/repost.py` — `repost_main_card_fresh(...)` shared helper (delete old+clutter → send new → persist id).
- Tests mirroring each, under `tests/potential/...`.

**Modified files (high level):**
- `potential/services/list_service.py` — fold via `fold_card_states`; read/populate `ListRowCache`.
- `potential/services/card_service.py`, `potential/services/filter_counts_service.py` — fold via `fold_card_states`.
- `potential/features/potential_pipeline/handlers/navigate_to_list.py` — invalidate cache in `fetch_list_preserving_ui`.
- `potential/features/potential_pipeline/handlers/list.py` — invalidate on `🔄 Обновить`.
- `potential/services/reassign_service.py` — invalidate affected trainee(s).
- `call_bot/services/tab_render_coordinator.py` — fire-and-forget the potential tab render + re-post fresh on potential re-entry.
- `potential/repositories/redis_potential_session.py` — add `save_main_msg_id` + `track_cleanup_msg_id` (write the call_bot-owned keys it already READS).
- ~20 clutter-generating flow handlers — swap edit-in-place for `repost_main_card_fresh` (Part B).
- Dead-code deletions (Part C).
- Spec docs (Part D).

---

# PART A — Performance (Bug #4): measure, extract shared fold, cache, fire-and-forget

> Land Part A first: the shared fold is foundational, and the cache/fire-and-forget changes are localized and low-risk.

## Task A0: Measurement instrumentation (measure before optimizing)

**Files:**
- Modify: `potential/services/list_service.py:80-196` (wrap `fetch_page` timing)
- Modify: `call_bot/services/tab_render_coordinator.py:285-296` (wrap `_render_potential` timing)

- [ ] **Step 1: Add timing logs around the fold loop and the Telegram edit**

In `list_service.py`, inside `fetch_page`, wrap the fetch+fold block (steps 1–3) and the post-fold pipeline (steps 4–5) with `time.perf_counter()` and emit one INFO log:

```python
import time
# ... at the start of fetch_page:
_t0 = time.perf_counter()
# ... after step 3 (all_rows built):
_fold_ms = (time.perf_counter() - _t0) * 1000
# ... at the end, before `return ListPageData(...)`:
logger.info(
    "list_fetch_timing",
    telegram_id=telegram_id,
    rows=total_unfiltered,
    fold_ms=round(_fold_ms, 1),
    total_ms=round((time.perf_counter() - _t0) * 1000, 1),
    filter=filter_.value if filter_ else None,
    page=clamped_page,
)
```

In `tab_render_coordinator.py::_render_potential`, wrap the body:

```python
import time
_t0 = time.perf_counter()
ui = await self._pot_session.get_ui_state(telegram_id)
page_data = await fetch_list_preserving_ui(self._pot_session, self._list_fetcher, telegram_id, ui)
result = build_list_text(page_data), build_list_keyboard(page_data)
logger.info("potential_render_timing", telegram_id=telegram_id, build_ms=round((time.perf_counter() - _t0) * 1000, 1))
return result
```

- [ ] **Step 2: Run the suite to confirm nothing broke**

Run: `pytest tests/potential/services/test_list_service*.py -q`
Expected: PASS (timing logs are additive).

- [ ] **Step 3: Commit the instrumentation**

```bash
git add potential/services/list_service.py call_bot/services/tab_render_coordinator.py
git commit -m "chore(potential): add fetch_page + potential-render timing logs (Bug #4 measure-first)"
```

- [ ] **Step 4: CHECKPOINT — the operator runs the bot and records numbers**

Run the bot locally (`ENV=test uvicorn main:create_app --factory --port 8080 --reload`), open Потенциальные, paginate/filter several times, switch обзвон↔потенциальные. Read the dev console for `list_fetch_timing` (`fold_ms`, `total_ms`) and `potential_render_timing` (`build_ms`). Record the typical numbers in the commit message of Task A4 (cache) so the win is measured, not blind. If `fold_ms` is negligible (< ~5 ms for the real row count), note it — the cache becomes a smoothness/consistency change rather than a latency fix, and Task A4 still proceeds (it also refreshes `now` and removes 2 DB round-trips per in-list click).

> The timing logs stay in the codebase (cheap INFO, useful for prod). They are NOT removed at the end of the phase.

---

## Task A1: Extract the shared fold module + golden equivalence test

**Files:**
- Create: `potential/services/track_state/fold.py`
- Test: `tests/potential/services/track_state/test_fold_golden.py`

- [ ] **Step 1: Write the failing golden test**

The test asserts the new `fold_card_states` produces byte-identical state objects to the current inline folds in `ListPageService._build_candidate_row` (for the 7 shared states) across a representative event set.

```python
"""Golden test: fold_card_states == the inline list-service fold (no behaviour change)."""

from __future__ import annotations

from datetime import date

import pytest

pytestmark = pytest.mark.xdist_group("call_bot_db")

from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)
from potential.services.track_state.fold import fold_card_states
from tests.potential.factories import make_event  # existing factory


def _legacy_fold(events, *, now, program_type):
    period = compute_period(events, now=now)
    coke = compute_coke(events, now=now)
    track_b = compute_track_b(events, now=now, program_type=program_type)
    track_c = compute_track_c(events, now=now)
    track_d = compute_track_d(events)
    final = compute_finality(events)
    mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
    return period, coke, track_b, track_c, track_d, final, mode


def test_fold_card_states_matches_legacy() -> None:
    now = date(2026, 5, 30)
    events = [
        make_event("added_to_pipeline", payload={"disposition": "wants_program"}),
        make_event("action_scheduled", payload={"action": "analyses"}),
        make_event("analysis_result", payload={"verdict": "ok"}),
    ]
    legacy = _legacy_fold(events, now=now, program_type="surrogate")
    folded = fold_card_states(events, now=now, program_type="surrogate")
    assert (
        folded.period,
        folded.coke,
        folded.track_b,
        folded.track_c,
        folded.track_d,
        folded.final,
        folded.mode,
    ) == legacy
```

> If `make_event` / factory names differ, use the project's existing event factory (search `tests/potential` for `make_event`/`make_candidate_event`). Keep the event list small but covering period+coke+track_b.

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/potential/services/track_state/test_fold_golden.py -v`
Expected: FAIL — `ModuleNotFoundError: potential.services.track_state.fold`.

- [ ] **Step 3: Create the fold module**

```python
"""Shared event fold — single source for the 7 common track states.

DRY (python-design-patterns rule-of-three): ListPageService, FilterCountsService,
and TraineeCardService all folded the same compute_* functions over the same
events. This module is that one source. The card service additionally folds the
per-stage states (analyses/treatment/doctor_1st/doctor_2nd) + finale preconditions
on top of these shared states.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import (  # types for the fields
    OtherTrackState,
)
from potential.models.enums import CardMode
from potential.models.period_enums import CokeState, PeriodState
from potential.models.track_state import AnalysisTrackState, TrackDState  # adjust to real types
from potential.services.track_state import (
    compute_card_mode,
    compute_coke,
    compute_finality,
    compute_period,
    compute_track_b,
    compute_track_c,
    compute_track_d,
)


@dataclass(frozen=True, slots=True)
class FoldedStates:
    period: object
    coke: object
    track_b: object
    track_c: object
    track_d: object
    final: object
    mode: CardMode


def fold_card_states(
    events: list[CandidateEvent],
    *,
    now: date,
    program_type: str | None,
) -> FoldedStates:
    period = compute_period(events, now=now)
    coke = compute_coke(events, now=now)
    track_b = compute_track_b(events, now=now, program_type=program_type)
    track_c = compute_track_c(events, now=now)
    track_d = compute_track_d(events)
    final = compute_finality(events)
    mode = compute_card_mode(events, (period, coke, track_b, track_c), final)
    return FoldedStates(
        period=period,
        coke=coke,
        track_b=track_b,
        track_c=track_c,
        track_d=track_d,
        final=final,
        mode=mode,
    )
```

> Replace the `object` field annotations with the real state types (read `models/track_state.py`, `models/period_enums.py`, `models/card_data.py`). The imports block above is illustrative — only import the types that actually exist; `object` is acceptable if a precise union is awkward, but prefer the real types so mypy stays strict.

- [ ] **Step 4: Run the golden test to verify it passes**

Run: `pytest tests/potential/services/track_state/test_fold_golden.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/track_state/fold.py tests/potential/services/track_state/test_fold_golden.py
git commit -m "refactor(potential): extract shared fold_card_states (DRY, golden-tested)"
```

## Task A2: Route list/counts/card services through `fold_card_states`

**Files:**
- Modify: `potential/services/list_service.py:212-248` (`_build_candidate_row`)
- Modify: `potential/services/filter_counts_service.py` (its fold block)
- Modify: `potential/services/card_service.py:66-88` (shared states only; keep per-stage computes)

- [ ] **Step 1: Run the existing list/card/counts tests as the safety net (must stay green)**

Run: `pytest tests/potential/services/test_list_service*.py tests/potential/services/test_card_service*.py tests/potential/services/test_filter_counts*.py -q`
Expected: PASS (baseline before refactor).

- [ ] **Step 2: Refactor `_build_candidate_row` to call the shared fold**

Replace the inline `compute_*` calls (keep the `priority_group` → `sort_key` ordering comment) with:

```python
from potential.services.track_state.fold import fold_card_states
# ...
@staticmethod
def _build_candidate_row(contact, events, *, now):
    f = fold_card_states(events, now=now, program_type=contact.program_type)
    is_fresh = compute_is_fresh_cycle(events)
    base = CandidateRow(
        id=contact.id,
        name=contact.name,
        pipeline_added_at=contact.pipeline_added_at,
        period=f.period,
        coke=f.coke,
        track_b=f.track_b,
        track_c=f.track_c,
        final=f.final,
        card_mode=f.mode,
        priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
        track_d=f.track_d,
        is_fresh_cycle=is_fresh,
    )
    group = compute_priority_group(base)
    with_group = copy.replace(base, priority_group=group)
    sk = compute_sort_key(with_group, now)
    return copy.replace(with_group, sort_key=sk)
```

Apply the same substitution in `filter_counts_service.py` (it builds a `CandidateRow` with a dummy sort key — fold via `fold_card_states`, keep its `_DUMMY_SORT`). In `card_service.py`, replace the 7 shared `compute_*` calls with `f = fold_card_states(events, now=now, program_type=contact.program_type)` and feed `f.period`, `f.coke`, `f.track_b`, `f.track_c`, `f.track_d`, `f.final`, `f.mode` into `PotentialCardData(...)`; **keep** `compute_analyses`, `compute_treatment`, `compute_doctor_1st`, `compute_doctor_2nd`, `compute_finale_preconditions` (card-only stages).

- [ ] **Step 3: Run the golden + service tests to verify no behaviour change**

Run: `pytest tests/potential/services/test_list_service*.py tests/potential/services/test_card_service*.py tests/potential/services/test_filter_counts*.py tests/potential/services/track_state/test_fold_golden.py -q`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add potential/services/list_service.py potential/services/filter_counts_service.py potential/services/card_service.py
git commit -m "refactor(potential): list/counts/card fold via shared fold_card_states"
```

## Task A3: Fire-and-forget the potential tab-switch render

**Files:**
- Modify: `call_bot/services/tab_render_coordinator.py:166-174,285-296`
- Test: `tests/call_bot/services/test_tab_render_coordinator_block.py` (add a case)

- [ ] **Step 1: Write the failing test — switch into potential returns before the edit lands**

Add a test asserting that `switch_tab(target="potential")` returns a `SwitchResult` without awaiting the Telegram edit, and that the edit is scheduled as a background task that completes after draining.

```python
async def test_switch_into_potential_is_fire_and_forget(tab_coordinator, mock_main_msg) -> None:
    # main_msg.render_main is an AsyncMock that records call order
    result = await tab_coordinator.switch_tab(123, target="potential")
    assert result.already_active is False
    # render_main not awaited synchronously inside switch_tab:
    mock_main_msg.render_main.assert_not_awaited()
    await drain_pending_potential_tab_renders()
    mock_main_msg.render_main.assert_awaited_once()
```

> Match the fixture names already used in this test module (`tab_coordinator`, the `MockHolder`/`TestProvider` deps). If the module builds the coordinator inline, mirror that.

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/services/test_tab_render_coordinator_block.py::test_switch_into_potential_is_fire_and_forget -v`
Expected: FAIL — `render_main` is awaited synchronously today.

- [ ] **Step 3: Implement fire-and-forget for the potential branch**

Add a module-level strong-ref task set + drain (mirror `_pending_card_renders`):

```python
_pending_potential_tab_renders: set[asyncio.Task[None]] = set()


def _on_potential_tab_render_done(task: asyncio.Task[None]) -> None:
    _pending_potential_tab_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error("potential_tab_render_failed", exc_info=task.exception())


async def drain_pending_potential_tab_renders() -> None:
    if _pending_potential_tab_renders:
        await asyncio.gather(*_pending_potential_tab_renders, return_exceptions=True)
```

In `switch_tab`, replace the `else:` (potential) branch's `await self._main_msg.render_main(...)` with a scheduled task:

```python
else:
    text, kb = await self._render_potential(telegram_id)
    task = asyncio.create_task(
        self._main_msg.render_main(
            telegram_id,
            active_tab=target,
            main_msg_id=main_msg_id,
            content_text=text,
            content_kb=kb,
        ),
        name=f"potential-tab-render-{telegram_id}",
    )
    _pending_potential_tab_renders.add(task)
    task.add_done_callback(_on_potential_tab_render_done)
```

Add `import asyncio` at the top.

- [ ] **Step 4: Register the new drain in the E2E render-drain (mock parity, testing.md §21)**

In `tests/mock_server/client.py::_drain_all_renders`, add `await drain_pending_potential_tab_renders()` (import it). This prevents `ServerDisconnectedError` from fire-and-forget renders completing after teardown.

- [ ] **Step 5: Run the test + the E2E tab tests**

Run: `pytest tests/call_bot/services/test_tab_render_coordinator_block.py -q && pytest tests/call_bot -k tab -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/tab_render_coordinator.py tests/call_bot/services/test_tab_render_coordinator_block.py tests/mock_server/client.py
git commit -m "perf(potential): fire-and-forget the потенциальные tab-switch render"
```

## Task A4: In-memory `ListRowCache` + invalidation

**Files:**
- Create: `potential/services/list_cache.py`
- Create: `potential/providers/list_cache.py`
- Modify: `potential/services/list_service.py` (read/populate cache)
- Modify: `potential/providers/list_service.py` (inject cache) — verify the real provider file name
- Test: `tests/potential/services/test_list_cache.py`

- [ ] **Step 1: Write the failing cache unit test**

```python
"""ListRowCache: hit, miss, invalidate, isolation per trainee."""

from __future__ import annotations

from potential.services.list_cache import ListRowCache


def test_set_then_get_is_a_hit() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.set(7, ["row-a", "row-b"])
    assert cache.get(7) == ["row-a", "row-b"]


def test_miss_returns_none() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    assert cache.get(7) is None


def test_invalidate_drops_entry() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.set(7, ["row"])
    cache.invalidate(7)
    assert cache.get(7) is None


def test_per_trainee_isolation() -> None:
    cache = ListRowCache(maxsize=100, ttl=15)
    cache.set(7, ["a"])
    cache.set(8, ["b"])
    cache.invalidate(7)
    assert cache.get(7) is None
    assert cache.get(8) == ["b"]
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/potential/services/test_list_cache.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement `ListRowCache`**

```python
"""In-memory per-trainee cache of folded list rows (Bug #4).

Allowed in memory by the project rule: "TTLCaches with acceptable post-restart
cache miss". Single-process/single-worker (main.md) → no cross-process coherency
concern. events_isolation serialises same-FSM-key handlers, so same-tid cache
read/write never races; different tids touch different keys. No lock needed.
"""

from __future__ import annotations

from cachetools import TTLCache

from potential.models.list_page import CandidateRow

_DEFAULT_MAXSIZE = 2_000
_DEFAULT_TTL_SECONDS = 15


class ListRowCache:
    __slots__ = ("_cache",)

    def __init__(self, *, maxsize: int = _DEFAULT_MAXSIZE, ttl: int = _DEFAULT_TTL_SECONDS) -> None:
        self._cache: TTLCache[int, list[CandidateRow]] = TTLCache(maxsize=maxsize, ttl=ttl)

    def get(self, telegram_id: int) -> list[CandidateRow] | None:
        return self._cache.get(telegram_id)

    def set(self, telegram_id: int, rows: list[CandidateRow]) -> None:
        self._cache[telegram_id] = rows

    def invalidate(self, telegram_id: int) -> None:
        self._cache.pop(telegram_id, None)
```

- [ ] **Step 4: Run the cache test to verify it passes**

Run: `pytest tests/potential/services/test_list_cache.py -v`
Expected: PASS.

- [ ] **Step 5: Provide `ListRowCache` at APP scope**

Create `potential/providers/list_cache.py`:

```python
from __future__ import annotations

from dishka import Provider, Scope, provide

from potential.services.list_cache import ListRowCache


class ListCacheProvider(Provider):
    @provide(scope=Scope.APP)
    def list_row_cache(self) -> ListRowCache:
        return ListRowCache()
```

Verify it is picked up by `get_all_providers()` (the providers dir auto-discovery). If discovery is explicit, register `ListCacheProvider` in the potential providers aggregation (read `potential/providers/__init__.py`).

- [ ] **Step 6: Write the failing cache-integration test for `ListPageService`**

```python
async def test_fetch_page_caches_folded_rows(list_service, reader_mock, events_mock, cache) -> None:
    # First call folds and populates the cache.
    await list_service.fetch_page(1, filter_=None, page=1)
    assert cache.get(1) is not None
    reader_mock.get_page.assert_awaited_once()
    # Second call (different page) is served from cache — no second DB pull.
    await list_service.fetch_page(1, filter_=None, page=2)
    reader_mock.get_page.assert_awaited_once()  # still once
```

- [ ] **Step 7: Run it to verify it fails**

Run: `pytest tests/potential/services/test_list_service_cache.py -v`
Expected: FAIL — `fetch_page` pulls DB every call today.

- [ ] **Step 8: Wire the cache into `ListPageService.fetch_page`**

Add `_cache` to `__slots__` + constructor (inject `ListRowCache`). Refactor the fetch+fold (steps 1–3) into a cached loader:

```python
async def _load_folded_rows(self, telegram_id: int) -> list[CandidateRow]:
    cached = self._cache.get(telegram_id)
    if cached is not None:
        logger.debug("list_cache_hit", telegram_id=telegram_id, rows=len(cached))
        return cached
    all_contact_rows = await self._reader.get_page(
        telegram_id, filter_=None, offset=0, limit=_UNFILTERED_LIMIT,
    )
    events_by_id = {}
    if all_contact_rows:
        events_by_id = await self._events.get_batch_for_contacts([r.id for r in all_contact_rows])
    now = business_today()
    rows = [
        self._build_candidate_row(cr, events_by_id.get(cr.id, []), now=now)
        for cr in all_contact_rows
    ]
    self._cache.set(telegram_id, rows)
    logger.debug("list_cache_miss", telegram_id=telegram_id, rows=len(rows))
    return rows
```

In `fetch_page`, replace steps 1–3 with `all_rows = list(await self._load_folded_rows(telegram_id))` and `total_unfiltered = len(all_rows)`. Keep steps 3a–5 unchanged (counts/sort/filter/paginate run on the cached rows). `all_rows.sort(...)` mutates a list — `list(...)` above copies the cached list so the cache stays in stable insertion order (do NOT sort the cached list in place).

> Update the DI provider so `ListPageService(reader=..., events=..., cache=...)`. Verify provider file (`potential/providers/list_service.py`); add `cache: ListRowCache` to its `@provide` signature (Dishka resolves the APP-scope cache automatically).

- [ ] **Step 9: Run the integration test to verify it passes**

Run: `pytest tests/potential/services/test_list_service_cache.py tests/potential/services/test_list_service*.py -q`
Expected: PASS.

- [ ] **Step 10: Invalidate on the list-return boundary (`fetch_list_preserving_ui`)**

This helper is called by exactly the boundaries where data may have changed since the cache was populated: back-to-list, archive, return-to-queue, fly, transfer, and tab re-entry. Pagination/filter/search call `fetch_page` directly (cache hits). Add the cache as a parameter and bust at the top:

In `potential/features/potential_pipeline/handlers/navigate_to_list.py`:

```python
async def fetch_list_preserving_ui(
    session, list_fetcher, telegram_id, ui, *, cache: "ListRowCache | None" = None,
) -> ListPageData:
    if cache is not None:
        cache.invalidate(telegram_id)  # force a fresh fold + refresh `now`
    page = ui["page"] or 1
    # ... unchanged ...
```

Thread `cache` from every caller (they each already have access to Dishka — inject `ListRowCache`): `navigate_to_list.py`, `card.py`, `transfer_flow.py`, `track_d/fly_ok_picker.py`, `callback/return_flow.py`, `archive/archive_flow.py`, and `call_bot/services/tab_render_coordinator.py` (the coordinator already an APP/REQUEST service — add `ListRowCache` to its deps and pass it). Each call site adds `cache=<injected ListRowCache>`.

> `call_bot` injecting a `potential` cache is allowed: the coordinator already imports potential render/list helpers (`fetch_list_preserving_ui`, `build_list_*`) — it is the integration seam, not a feature-to-feature import.

- [ ] **Step 11: Invalidate on `🔄 Обновить` and on reassignment**

In `potential/features/potential_pipeline/handlers/list.py` refresh handler: inject `ListRowCache`, call `cache.invalidate(telegram_id)` before re-fetching (refresh = explicit "give me fresh data"). In `potential/services/reassign_service.py::reassign`: inject `ListRowCache`, after the `UPDATE`, `cache.invalidate(old_trainee_id)` and `cache.invalidate(new_trainee_id)` (whichever ids the service knows; read the method to get the from/to trainee ids).

- [ ] **Step 12: Write invalidation integration tests**

```python
async def test_fetch_list_preserving_ui_busts_cache(cache, ...) -> None:
    cache.set(1, ["stale"])
    await fetch_list_preserving_ui(session, list_fetcher, 1, ui, cache=cache)
    # after bust, fetch_page repopulated with fresh rows (not the stale sentinel)
    assert cache.get(1) != ["stale"]


async def test_refresh_button_busts_cache(...) -> None: ...
async def test_reassign_busts_both_trainees(cache, reassign_service, ...) -> None: ...
```

- [ ] **Step 13: Run the full potential suite**

Run: `pytest tests/potential -q`
Expected: PASS.

- [ ] **Step 14: Commit (record the A0 measurement numbers in the message)**

```bash
git add potential/services/list_cache.py potential/providers/list_cache.py potential/services/list_service.py potential/providers/list_service.py potential/features/potential_pipeline/handlers/navigate_to_list.py potential/features/potential_pipeline/handlers/list.py potential/services/reassign_service.py call_bot/services/tab_render_coordinator.py tests/potential/services/test_list_cache.py tests/potential/services/test_list_service_cache.py
git commit -m "perf(potential): cache folded list rows; bust on list-return/refresh/reassign (Bug #4; fold_ms before≈X after≈Y)"
```

---

# PART B — Card re-post fresh (Bug #1)

> The card must always be the LAST message. After any clutter-generating flow (LLM/CLI text, calendar/compound) and on tab re-entry into потенциальные, delete the old card + clutter and post the card as a NEW bottom message, persisting its id into the single `main_msg_id` Redis field so all later navigation edits the new message. Plain in-card clicks that spawn no junk stay edit-in-place.

## Task B1: Add `save_main_msg_id` + `track_cleanup_msg_id` to `RedisPotentialSession`

**Files:**
- Modify: `potential/repositories/redis_potential_session.py`
- Test: `tests/potential/repositories/test_redis_potential_session.py`

> `RedisPotentialSession` already READS the call_bot-owned `call:session:{tid}.main_msg_id` (see `get_handler_state`). Writing it from here keeps the change inside potential's own repository — no forbidden `potential → call_bot` Python import. The keys are the single source of truth shared by both tabs.

- [ ] **Step 1: Write the failing test**

```python
async def test_save_main_msg_id_writes_trainee_key(fake_redis) -> None:
    s = RedisPotentialSession(fake_redis)
    await s.save_main_msg_id(42, 9001)
    assert await fake_redis.hget("call:session:42", "main_msg_id") == "9001"


async def test_track_cleanup_msg_id_appends(fake_redis) -> None:
    s = RedisPotentialSession(fake_redis)
    await s.track_cleanup_msg_id(42, 9001)
    await s.track_cleanup_msg_id(42, 9002)
    assert await fake_redis.lrange("call:session:42:cleanup", 0, -1) == ["9001", "9002"]
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/potential/repositories/test_redis_potential_session.py -k "main_msg_id or cleanup" -v`
Expected: FAIL — methods missing.

- [ ] **Step 3: Implement the two methods**

```python
async def save_main_msg_id(self, tid: int, msg_id: int) -> None:
    """Write THE main message id into the trainee session key shared by both tabs.

    Mirrors RedisTraineeSession.save_main_msg_id; written here (not imported) to
    keep the potential→call_bot boundary intact. The key is the same one
    get_handler_state already reads.
    """
    await self._redis.hset(f"{self._TRAINEE_PREFIX}:{tid}", "main_msg_id", str(msg_id))  # type: ignore[misc]

async def track_cleanup_msg_id(self, tid: int, msg_id: int) -> None:
    """Append a bot-sent message id to the /start batch-delete cleanup list."""
    await self._redis.rpush(f"{self._TRAINEE_PREFIX}:{tid}:cleanup", msg_id)  # type: ignore[misc]
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/potential/repositories/test_redis_potential_session.py -k "main_msg_id or cleanup" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/repositories/redis_potential_session.py tests/potential/repositories/test_redis_potential_session.py
git commit -m "feat(potential): RedisPotentialSession can write main_msg_id + cleanup list (Bug #1 prep)"
```

## Task B2: The shared `repost_main_card_fresh` helper

**Files:**
- Create: `potential/features/potential_pipeline/render/repost.py`
- Test: `tests/potential/features/potential_pipeline/render/test_repost.py`

- [ ] **Step 1: Write the failing test (delete old+clutter → send new → persist id)**

```python
"""repost_main_card_fresh: deletes old card + clutter, sends new, persists id."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from potential.features.potential_pipeline.render.repost import repost_main_card_fresh


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock()
    b.send_message.return_value = type("M", (), {"message_id": 5000})()
    return b


async def test_repost_deletes_old_and_clutter_then_sends_and_persists(bot, make_card) -> None:
    session = AsyncMock()
    card = make_card(contact_id=11)
    new_id = await repost_main_card_fresh(
        bot, session, telegram_id=42, card=card,
        old_msg_id=4000, clutter_msg_ids=[4001, 4002], webapp_url="https://x",
    )
    assert new_id == 5000
    bot.delete_messages.assert_awaited_once_with(42, [4000, 4001, 4002])
    bot.send_message.assert_awaited_once()
    session.save_main_msg_id.assert_awaited_once_with(42, 5000)
    session.track_cleanup_msg_id.assert_awaited_once_with(42, 5000)


async def test_repost_survives_delete_failure(bot, make_card) -> None:
    from aiogram.exceptions import TelegramBadRequest
    bot.delete_messages.side_effect = TelegramBadRequest(method=None, message="gone")
    session = AsyncMock()
    new_id = await repost_main_card_fresh(
        bot, session, telegram_id=42, card=make_card(contact_id=11),
        old_msg_id=4000, clutter_msg_ids=[], webapp_url="",
    )
    assert new_id == 5000  # new card still posted
    session.save_main_msg_id.assert_awaited_once_with(42, 5000)
```

> `make_card` is the existing `PotentialCardData` factory (search `tests/potential` for the card factory; reuse it).

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/render/test_repost.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement the helper**

```python
"""Re-post the main card as a fresh bottom message (Bug #1).

Used by clutter-generating flows and tab re-entry: instead of editing the card
in place (where it sinks under drafts/service messages), delete the old card +
all clutter and post the card anew at the bottom. The new id is persisted into
the single `main_msg_id` field so every later render/navigation edits it.
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.repositories.redis_potential_session import RedisPotentialSession

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


async def repost_main_card_fresh(
    bot: Bot,
    session: RedisPotentialSession,
    *,
    telegram_id: int,
    card: PotentialCardData,
    old_msg_id: int,
    clutter_msg_ids: list[int],
    webapp_url: str = "",
    error_banner: str = "",
) -> int:
    """Delete old card + clutter, send the card anew at the bottom, persist id.

    Returns the new message id (already saved as main_msg_id). Delete failures
    are non-fatal (message may already be gone) — the new card still posts.
    """
    to_delete = [old_msg_id, *clutter_msg_ids] if old_msg_id else list(clutter_msg_ids)
    if to_delete:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, to_delete)

    text = build_main_card_text(card, error_banner=error_banner)
    kb = build_main_card_keyboard(card, webapp_url=webapp_url)
    sent = await bot.send_message(
        chat_id=telegram_id, text=text, reply_markup=kb, parse_mode="HTML",
    )
    await session.save_main_msg_id(telegram_id, sent.message_id)
    await session.track_cleanup_msg_id(telegram_id, sent.message_id)
    logger.info(
        "potential_card_reposted",
        telegram_id=telegram_id,
        contact_id=card.contact.id,
        old_msg_id=old_msg_id,
        new_msg_id=sent.message_id,
        clutter_count=len(clutter_msg_ids),
    )
    return sent.message_id
```

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/potential/features/potential_pipeline/render/test_repost.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/repost.py tests/potential/features/potential_pipeline/render/test_repost.py
git commit -m "feat(potential): repost_main_card_fresh helper (Bug #1 core)"
```

## Task B3: Convert the canonical flow (coke-extend) + drift-lock

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_a/coke_extend_flow.py:147-203`
- Test: `tests/potential/features/potential_pipeline/handlers/track_a/test_coke_extend_repost.py`
- Test (drift-lock): `tests/potential/features/potential_pipeline/handlers/test_clutter_flows_repost.py`

- [ ] **Step 1: Write the failing handler test — confirm re-posts instead of editing in place**

```python
async def test_coke_extend_confirm_reposts_card(e2e_bot, ...) -> None:
    # Drive: open coke sub-card → Продлить → type reason → confirm.
    # Assert: a NEW message was sent for the card (send_message called with card text),
    # the old entry message + cli messages were deleted, and main_msg_id updated.
    ...
    assert sent_card_message  # new bottom message exists
    assert old_card_msg_id in deleted_ids
    assert await pot_session_main_msg_id(tid) == sent_card_message.message_id
```

> Use `MockTelegramBot` (`tests/mock_server`) per testing.md §9 — assert via `RequestTracker` that `sendMessage` (new card) and `deleteMessages` were called, and that the persisted `main_msg_id` changed.

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_coke_extend_repost.py -v`
Expected: FAIL — handler still edits in place via `fire_and_forget_card_render(msg_id=entry_msg_id)`.

- [ ] **Step 3: Convert `stage1_confirm` to re-post**

Add `pot_session: FromDishka[RedisPotentialSession]` to the handler signature. Replace the tail (current lines 179–203 — the `delete_messages(cli_msg_ids)` + `fetch_card` + `fire_and_forget_card_render(msg_id=entry_msg_id)`) with:

```python
        cli_msg_ids = ctx.cli_msg_ids
        entry_msg_id = ctx.entry_msg_id
        await state.clear()
        await extender.extend_coke(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            new_start_date=business_today(),
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        await repost_main_card_fresh(
            bot,
            pot_session,
            telegram_id=ctx.telegram_id,
            card=card2,
            old_msg_id=entry_msg_id,
            clutter_msg_ids=cli_msg_ids,
            webapp_url=settings.call.webapp_url,
        )
```

Import `repost_main_card_fresh` and `RedisPotentialSession`. Note the `repost` helper deletes `entry_msg_id` + `cli_msg_ids` itself, so the old explicit `bot.delete_messages(cli_msg_ids)` is removed (folded into the helper). The early-return branch at `prev is None` (line 164-178) stays edit-in-place (no event written, no clutter to clear beyond the card — leave as `fire_and_forget_card_render`).

- [ ] **Step 4: Write the drift-lock test (enforces the rollout is complete)**

```python
"""Drift-lock: every clutter-generating flow re-posts the card (Bug #1).

Source-greps each flow file's SAVE/confirm handler: it MUST call
repost_main_card_fresh and MUST NOT end a write flow with
fire_and_forget_card_render(msg_id=entry_msg_id). New clutter flows must be
added to _CLUTTER_FLOWS.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_BASE = Path("potential/features/potential_pipeline/handlers")
_CLUTTER_FLOWS = (
    "track_a/coke_extend_flow.py",
    "track_a/period_reschedule_flow.py",
    "track_a/period_cancel_flow.py",
    "track_a/coke_stop_flow.py",
    "track_b/treatment_prolong_flow.py",
    "track_b/treatment_cancel_flow.py",
    "track_b/analyses_reschedule_flow.py",
    "track_b/analyses_cancel_flow.py",
    "track_b/analyses_result_reschedule_flow.py",
    "track_b/verdict_rejected_flow.py",
    "track_b/verdict_treatment_flow.py",
    "track_b/donor_verdict_rejected_flow.py",
    "track_c/other_text_flow.py",
    "track_c/other_cancel_flow.py",
    "track_c/other_reschedule_picker.py",
    "track_d/dif_reschedule_flow.py",
    "track_d/dif_skip_flow.py",
    "track_d/flight_reschedule_flow.py",
    "track_d/not_flown_flow.py",
    "archive/archive_flow.py",
    "callback/return_flow.py",
)


@pytest.mark.parametrize("rel", _CLUTTER_FLOWS)
def test_clutter_flow_reposts(rel: str) -> None:
    src = (_BASE / rel).read_text(encoding="utf-8")
    assert "repost_main_card_fresh" in src, f"{rel} must re-post the card after its write"
```

> The list above is the candidate set derived from the grep of flows that produce `cli_msg_ids` (CLI/LLM text) or calendar intermediate messages. During Task B5, confirm each one actually generates clutter and writes an event that lands back on the card; if a flow ends on the LIST (archive/return/fly) it re-posts via the list path instead — for those, assert the list re-post (see Task B6) rather than `repost_main_card_fresh`, and move them out of `_CLUTTER_FLOWS` into a sibling `_LIST_TERMINAL_FLOWS` list with their own assertion. Adjust the tuple to the real, verified set; the drift-lock is the completion gate.

- [ ] **Step 5: Run the coke test + drift-lock (drift-lock will fail for unconverted flows — expected until B5)**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_coke_extend_repost.py -v`
Expected: PASS (coke converted).
Run: `pytest tests/potential/features/potential_pipeline/handlers/test_clutter_flows_repost.py -v`
Expected: FAIL for every not-yet-converted flow (this is the to-do list for B5).

- [ ] **Step 6: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_a/coke_extend_flow.py tests/potential/features/potential_pipeline/handlers/track_a/test_coke_extend_repost.py tests/potential/features/potential_pipeline/handlers/test_clutter_flows_repost.py
git commit -m "feat(potential): coke-extend re-posts card fresh + drift-lock for all clutter flows (Bug #1)"
```

## Task B4: Re-post fresh on tab re-entry into Потенциальные

**Files:**
- Modify: `call_bot/services/tab_render_coordinator.py` (potential branch of `switch_tab`)
- Modify: `call_bot/services/main_message_service.py` (add `repost_main`)
- Test: `tests/call_bot/services/test_tab_render_coordinator_block.py`

- [ ] **Step 1: Write the failing test — switching into потенциальные posts a new bottom message**

```python
async def test_switch_into_potential_reposts_fresh(tab_coordinator, mock_main_msg, session) -> None:
    await session.save_main_msg_id(7, 100)
    await tab_coordinator.switch_tab(7, target="potential")
    await drain_pending_potential_tab_renders()
    mock_main_msg.repost_main.assert_awaited_once()  # not render_main edit-in-place
    # new id persisted
    assert await session.get_main_msg_id(7) != 100
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/call_bot/services/test_tab_render_coordinator_block.py::test_switch_into_potential_reposts_fresh -v`
Expected: FAIL.

- [ ] **Step 3: Add `MainMessageService.repost_main`**

```python
async def repost_main(
    self,
    telegram_id: int,
    *,
    active_tab: ActiveTab,
    old_main_msg_id: int,
    content_text: str,
    content_kb: InlineKeyboardMarkup | None,
) -> int:
    """Delete the old main message and send a fresh one at the bottom, persist id.

    The anchor is NOT re-pinned (no new "X закрепил(а)" service line). Tab colours
    are flipped on the existing anchor. Returns the new main message id.
    """
    with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
        await self._bot.delete_message(chat_id=telegram_id, message_id=old_main_msg_id)
    sent = await self._bot.send_message(
        chat_id=telegram_id, text=content_text, reply_markup=content_kb,
    )
    await self._session.save_main_msg_id(telegram_id, sent.message_id)
    await self._session.track_cleanup_msg_id(telegram_id, sent.message_id)
    await self.update_anchor_tab(telegram_id, active_tab=active_tab)
    logger.info(
        "main_reposted", telegram_id=telegram_id,
        old_main_msg_id=old_main_msg_id, new_main_msg_id=sent.message_id, active_tab=active_tab,
    )
    return sent.message_id
```

Add `import contextlib` + `TelegramNotFound` import (already imported). The potential branch must pass `parse_mode` only when needed — list text uses HTML; if `render_main`/`edit_message` set HTML elsewhere, pass `parse_mode="HTML"` here too (match `build_list_text` rendering — verify it emits `<b>`; it does per list.md, so add `parse_mode="HTML"`).

- [ ] **Step 4: Use `repost_main` in the potential branch of `switch_tab`**

Replace the fire-and-forget `render_main` task (from Task A3) in the potential branch with a `repost_main` task:

```python
else:
    text, kb = await self._render_potential(telegram_id)
    task = asyncio.create_task(
        self._main_msg.repost_main(
            telegram_id,
            active_tab=target,
            old_main_msg_id=main_msg_id,
            content_text=text,
            content_kb=kb,
        ),
        name=f"potential-tab-repost-{telegram_id}",
    )
    _pending_potential_tab_renders.add(task)
    task.add_done_callback(_on_potential_tab_render_done)
```

> obzvon/qa branches stay edit-in-place (`render_main`). Only the potential re-entry re-posts.

- [ ] **Step 5: Run the tab tests + E2E**

Run: `pytest tests/call_bot/services/test_tab_render_coordinator_block.py -q && pytest tests/call_bot -k tab -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/tab_render_coordinator.py call_bot/services/main_message_service.py tests/call_bot/services/test_tab_render_coordinator_block.py
git commit -m "feat(call): re-post потенциальные as fresh bottom message on tab re-entry (Bug #1)"
```

## Task B5: Roll out re-post to the remaining clutter flows

**Files:** each flow file in the drift-lock `_CLUTTER_FLOWS` tuple (minus coke-extend, done).

> Mechanical, identical conversion. For each flow's SAVE/confirm handler:
> 1. Add `pot_session: FromDishka[RedisPotentialSession]` to the signature.
> 2. Capture `entry_msg_id` + the flow's clutter ids (`cli_msg_ids` for CLI/LLM flows; for calendar/compound flows the intermediate `cli_msg_ids`/calendar message ids it already tracks) BEFORE `state.clear()`.
> 3. After the write + `fetch_card`, replace the terminal `fire_and_forget_card_render(..., msg_id=entry_msg_id)` (and any preceding `bot.delete_messages(cli_msg_ids)`) with one `await repost_main_card_fresh(bot, pot_session, telegram_id=..., card=card2, old_msg_id=entry_msg_id, clutter_msg_ids=cli_msg_ids, webapp_url=settings.call.webapp_url)`.
> 4. CANCEL handlers and read-only sub-card navigation stay edit-in-place (no write, no re-post).

- [ ] **Step 1: Convert each flow, one commit per logical group (track_a, track_b, track_c, track_d)**

For each file: read its SAVE handler, apply the recipe, run that flow's existing handler test to confirm green, then add the `*_repost` assertion (or extend the existing test) mirroring Task B3 Step 1. Work in this order, committing per group:

- track_a: `period_reschedule_flow.py`, `period_cancel_flow.py`, `coke_stop_flow.py`
- track_b: `treatment_prolong_flow.py`, `treatment_cancel_flow.py`, `analyses_reschedule_flow.py`, `analyses_cancel_flow.py`, `analyses_result_reschedule_flow.py`, `verdict_rejected_flow.py`, `verdict_treatment_flow.py`, `donor_verdict_rejected_flow.py`
- track_c: `other_text_flow.py`, `other_cancel_flow.py`, `other_reschedule_picker.py`
- track_d: `dif_reschedule_flow.py`, `dif_skip_flow.py`, `flight_reschedule_flow.py`, `not_flown_flow.py`

- [ ] **Step 2: Handle the list-terminal flows separately**

`archive/archive_flow.py`, `callback/return_flow.py`, `track_d/fly_ok_picker.py` END on the LIST (not the card). They already render the list via `fetch_list_preserving_ui`. For these, the "card sinks" fix is moot (they leave the card). BUT they generate clutter (the CLI text in archive/return "Своя", the calendar) that must be deleted, and the list should be at the bottom. Convert them to: delete their clutter (`bot.delete_messages(cli_msg_ids)`) then re-post the LIST fresh — reuse `MainMessageService.repost_main` is call_bot-only; instead, since these are potential handlers rendering the list, add a small `repost_list_fresh(bot, pot_session, telegram_id, *, old_msg_id, clutter_msg_ids, text, kb)` in `render/repost.py` (same delete→send→persist mechanic, takes pre-built list text+kb). Move these three files into a `_LIST_TERMINAL_FLOWS` tuple in the drift-lock and assert they call `repost_list_fresh`.

```python
async def repost_list_fresh(
    bot, session, *, telegram_id, old_msg_id, clutter_msg_ids, text, kb,
) -> int:
    to_delete = [old_msg_id, *clutter_msg_ids] if old_msg_id else list(clutter_msg_ids)
    if to_delete:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, to_delete)
    sent = await bot.send_message(chat_id=telegram_id, text=text, reply_markup=kb, parse_mode="HTML")
    await session.save_main_msg_id(telegram_id, sent.message_id)
    await session.track_cleanup_msg_id(telegram_id, sent.message_id)
    return sent.message_id
```

> These three are also the ones threaded with the `ListRowCache` bust (Task A4 Step 10), so they fetch fresh rows for the re-posted list.

- [ ] **Step 3: Run the drift-lock — must now be fully green**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_clutter_flows_repost.py -v`
Expected: PASS for every flow.

- [ ] **Step 4: Run the full potential + call_bot suite**

Run: `pytest tests/potential tests/call_bot -q`
Expected: PASS.

- [ ] **Step 5: Commit (per group, as you go)**

```bash
git add potential/features/potential_pipeline/handlers/track_a/ tests/potential/...
git commit -m "feat(potential): track_a clutter flows re-post card fresh (Bug #1)"
# ... repeat per group; final commit covers list-terminal flows + repost_list_fresh
```

## Task B6: Mock parity for the send-new + deleteMessages path

**Files:**
- Modify: `tests/mock_server/` (verify `sendMessage`, `deleteMessage`, `deleteMessages` routes)
- Test: `tests/mock_server/tests/`

- [ ] **Step 1: Verify the mock already serves `deleteMessages` / `deleteMessage` / `sendMessage`**

Run: `grep -rn "deleteMessages\|deleteMessage\|sendMessage" tests/mock_server/methods/ tests/mock_server/server.py`
Expected: routes exist (the coke flow already used `delete_messages`). If `deleteMessage` (singular, used by `repost_main`) is NOT routed, add it: a method handler in `tests/mock_server/methods/` mirroring `deleteMessages`, registered in `server.py::_route_method`.

- [ ] **Step 2: Add a mock-feature test for the re-post path (only if a route was added)**

Add a `tests/mock_server/tests/` test asserting `deleteMessage` removes a tracked message and returns `True`, mirroring the existing `deleteMessages` mock test.

- [ ] **Step 3: Run `/mock-sync` and the mock tests**

Run: `pytest tests/mock_server -q`
Expected: PASS. Then run the `/mock-sync` slash command in a fresh session per testing.md §"Mock parity".

- [ ] **Step 4: Commit (if changes were needed)**

```bash
git add tests/mock_server/
git commit -m "test(mock): serve deleteMessage for card re-post path (Bug #1 mock parity)"
```

## Task B7: Bug #1 integration checklist coverage (E2E)

**Files:**
- Test: `tests/potential/features/potential_pipeline/test_card_repost_e2e.py` (xdist_group call_bot_db, loop_scope session, timeout 30)

- [ ] **Step 1: Write E2E tests for the 9-point checklist**

One test per design checklist item (combine where natural):
1. New msg-id persisted — after a clutter flow, `main_msg_id` == the new sent id; a subsequent sub-card edit targets the new id.
2. Bot restart mid-card — re-read `main_msg_id` from fakeredis (simulating restart) and assert the next action edits the persisted new id.
3. S61 WebApp save → re-render hits the new id (drive `webapp_card_rerender` and assert it edits the new `main_msg_id`).
4. In-progress compound flow survives re-post — calendar SAVE after a re-post edits the new message.
5. Anchor not spammed — assert `pin_chat_message` NOT called during re-post (only on /start).
6. Old clutter deleted — assert `deleteMessages` included old card + cli ids.
7. Return-from-card state preserved — filter/search/page restored (reuse `list.md §1.10` assertions) and unaffected by re-post.
8. Delete failures non-fatal — force `deleteMessages` to 400; assert new card still posts + error logged.
9. Mock parity — covered by Task B6.

- [ ] **Step 2: Run the E2E suite**

Run: `pytest tests/potential/features/potential_pipeline/test_card_repost_e2e.py -q`
Expected: PASS. Per testing.md §22, any deep bug found here → `@pytest.mark.xfail(strict=True, reason=...)` + log; quick fixes go in this commit.

- [ ] **Step 3: Commit**

```bash
git add tests/potential/features/potential_pipeline/test_card_repost_e2e.py
git commit -m "test(potential): E2E coverage for card re-post 9-point checklist (Bug #1)"
```

---

# PART C — Dead "Не попала в программу" finale (Bug #3)

> Delete the write-side dead symbols ONLY. Keep `EventType.CONTACT_NOT_JOINED_PROGRAM` and ALL fold readers (`dif.py`, `fresh_cycle.py`, `finale_preconditions.py`, `history_suggestion.py`, `card_mode.py`, `errors.py`, `enums.py`) — old events carry the value (backward-read, database.md §19).

## Task C1: Delete `FinaleNotJoinedTemplates` + its test

**Files:**
- Delete: `potential/features/potential_pipeline/templates/finale_not_joined.py`
- Delete: `tests/potential/features/potential_pipeline/templates/test_finale_not_joined_templates_bilingual.py`

- [ ] **Step 1: Confirm zero non-test importers**

Run: `grep -rn "FinaleNotJoinedTemplates\|finale_not_joined" --include=*.py potential/ | grep -v "/templates/finale_not_joined.py"`
Expected: only the test file (which we also delete). If a non-test importer appears, STOP and reassess.

- [ ] **Step 2: Delete both files**

```bash
git rm potential/features/potential_pipeline/templates/finale_not_joined.py tests/potential/features/potential_pipeline/templates/test_finale_not_joined_templates_bilingual.py
```

- [ ] **Step 3: Run the potential suite**

Run: `pytest tests/potential -q`
Expected: PASS (no remaining references).

- [ ] **Step 4: Commit**

```bash
git commit -m "chore(potential): delete dead FinaleNotJoinedTemplates (Bug #3)"
```

## Task C2: Delete `FinaleService.mark_not_joined_program` + its test

**Files:**
- Modify: `potential/services/finale_service.py:169-...` (remove the method; keep `mark_joined_program`)
- Delete: `tests/potential/services/test_finale_service_mark_not_joined.py`

- [ ] **Step 1: Confirm zero production callers**

Run: `grep -rn "mark_not_joined_program" --include=*.py potential/ | grep -v "/services/finale_service.py"`
Expected: empty (only the test, deleted next). Confirmed during planning: no handler wires it.

- [ ] **Step 2: Delete the method + its test file; tidy the docstring reference at finale_service.py:30**

```bash
git rm tests/potential/services/test_finale_service_mark_not_joined.py
```

Remove the `async def mark_not_joined_program(...)` block entirely. Update the module/class docstring line that says "`mark_not_joined_program` is NOT in this phase — Phase 7 adds it." to drop the stale reference.

- [ ] **Step 3: Run the suite**

Run: `pytest tests/potential -q`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add potential/services/finale_service.py
git commit -m "chore(potential): delete dead FinaleService.mark_not_joined_program (Bug #3; enum + readers kept)"
```

## Task C3: Delete `MainCardTemplates.popup_not_joined` + its test; drop dead `manual_prompt`s

**Files:**
- Modify: `potential/features/potential_pipeline/templates/main_card.py:165`
- Modify: `tests/potential/features/potential_pipeline/test_main_card_mode3.py:173-177`
- Modify: `potential/features/potential_pipeline/templates/period_templates.py` (only the dead `manual_prompt`)

- [ ] **Step 1: Confirm `popup_not_joined` has no non-test caller**

Run: `grep -rn "popup_not_joined" --include=*.py potential/ | grep -v test`
Expected: only `main_card.py:165` (definition). Delete the method + the `test_popup_not_joined_ru_uz` test.

- [ ] **Step 2: Verify which `period_templates.py` `manual_prompt` is dead before deleting**

Run: `grep -rn "\.manual_prompt(" --include=*.py potential/ | grep -v test | grep -i period`
There are two `manual_prompt` definitions (lines 181, 248). Delete ONLY the one(s) with zero production callers (the 🏁-style 🌙-cancel prompt the design flagged). If a `manual_prompt` still has a live caller, LEAVE it. Also confirm `test_unified_prompt_drift.py` does not need updating (run it after).

- [ ] **Step 3: Delete confirmed-dead symbols**

Remove `MainCardTemplates.popup_not_joined`, its test, and the confirmed-dead `period_templates.py` `manual_prompt`(s).

- [ ] **Step 4: Run the templates + drift suite**

Run: `pytest tests/potential/features/potential_pipeline/templates -q && pytest tests/potential -k "unified_prompt or main_card_mode3" -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/templates/main_card.py potential/features/potential_pipeline/templates/period_templates.py tests/potential/features/potential_pipeline/test_main_card_mode3.py
git commit -m "chore(potential): delete dead popup_not_joined + finale-style manual_prompt (Bug #3)"
```

## Task C4: Verify `filter_migration` "not_joined" mapping

**Files:**
- Inspect: `potential/services/track_state/filter_migration.py:31`

- [ ] **Step 1: Confirm the "not_joined" key is mapped to `None` and harmless**

Run: `grep -rn "\"not_joined\"\|'not_joined'" --include=*.py potential/`
The mapping is `"not_joined": None`. It is a defensive parse fallback (unknown filter key → None = no filter). LEAVE it — removing a parse-table key risks a KeyError on any persisted UI state that still carries it (backward-read). No change; record the decision in the commit body of Task C3 or skip.

- [ ] **Step 2: Run the filter-migration tests**

Run: `pytest tests/potential -k filter_migration -q`
Expected: PASS.

---

# PART D — Spec sync (FINAL task — MANDATORY)

> Per CLAUDE.md §SPEC SYNC, the phase's final task updates `docs/<project>/` ONLY. Non-technical reader; every screen/button/message/RU-UZ; STRICT-RULE banner. No code, no variable names, no DB columns.

## Task D1: Sync `docs/potential/terminal.md` §3 (flight is the finale)

**Files:** Modify `docs/potential/terminal.md:153-231`

- [ ] **Step 1: Rewrite §3 "🏁 Final"**

Replace the stale "🏁 Финал" two-button screen (`[🟢 Попала в программу]` / `[🏁❌ Не попала в программу]`) with the current reality: there is no separate finale screen — the flight (✈️ Вылет) flow IS the enrollment finale.
- `🟢 Улетела` → enrolled → contact leaves the list (in-program card: only `[✏️ Изменить]`, `[◀ К списку]`, `[🔄 Передать]`).
- `❌ Не улетела` → negative outcome → card stays with all buttons, retry possible.
Remove §3.2 (final sub-card mock), §3.4 (`[🏁❌ Не попала в программу]` screen). Keep §3.5's `contact_joined_program` description; reword `contact_not_joined_program` to: "recorded when a candidate did not fly (`❌ Не улетела`); the card stays active, not a terminal state." Update §4 back-navigation table (drop "Final sub-card" / "Final text input" rows). Keep the STRICT-RULE banner.

- [ ] **Step 2: Re-read for non-technical completeness**

Verify no code/variable/column names leaked; RU/UZ where the UI is bilingual; a manager could reconstruct the flow from the doc alone.

- [ ] **Step 3: Commit**

```bash
git add docs/potential/terminal.md
git commit -m "docs(potential): terminal.md §3 — flight is the finale; remove stale Не попала screen (Bug #3 spec sync)"
```

## Task D2: Sync `docs/potential/main-card.md` + `list.md` (card re-post + perf are invisible)

**Files:** Modify `docs/potential/main-card.md`, `docs/potential/list.md`

- [ ] **Step 1: Document the card re-post behaviour (user-visible) in main-card.md**

Add a short numbered section (e.g. §29 "Card always at the bottom"): after the trainee finishes any action that involves typing or picking a date, the card reappears as a NEW message at the bottom of the chat (the old one disappears), so she never has to scroll up to find it. Plain taps that only open a sub-menu keep the card in place. Tab buttons stay reachable via the pinned bar at the top. No technical detail.

- [ ] **Step 2: Document the tab-return behaviour in list.md**

In `list.md` §8 (Switching to Обзвон) / §1.10, add one line: switching back to 💎 Потенциальные brings the list to the bottom of the chat with fresh data, while keeping the same page/filter/search she left (only `/start` and `🔄 Обновить` reset to page 1). The perf cache itself is invisible — do NOT mention caching.

- [ ] **Step 3: Re-read + commit**

```bash
git add docs/potential/main-card.md docs/potential/list.md
git commit -m "docs(potential): card re-posts at bottom + fresh-on-tab-return (Bug #1/#4 spec sync)"
```

## Task D3: Remove the backlog row (phase completion — MANDATORY)

**Files:** Modify `.claude/rules/development-plan.md`

- [ ] **Step 1: Delete the "Potential bugfixes" row from the `### potential` backlog table**

This is the ONLY allowed touch on `.claude/rules/*.md` (CLAUDE.md §Phase rules — phase completion). Remove the single row; leave everything else untouched.

- [ ] **Step 2: Commit**

```bash
git add .claude/rules/development-plan.md
git commit -m "chore: remove completed Potential bugfixes phase from backlog"
```

---

## Self-review notes (planner)

- **Spec coverage:** Bug #1 → Part B (B1–B7) + D2; Bug #3 → Part C + D1; Bug #4 → Part A. Bug #2 is data-fixed (seed rows 653/661 backfilled), out of code scope per the design — intentionally no task.
- **Cross-project boundary:** potential never imports call_bot; it writes the shared `call:session` keys via `RedisPotentialSession` (which already reads them). The coordinator (call_bot) is the integration seam and may import potential render helpers + the `ListRowCache`.
- **Cache invalidation correctness:** bust at `fetch_list_preserving_ui` (covers back-to-list/archive/return/fly/transfer/tab-return) + refresh + reassign + 15s TTL safety net; pagination/filter/search read from cache. Re-fold preserves saved page/filter (never resets to page 1).
- **Type consistency:** `repost_main_card_fresh` (Part B) and `repost_list_fresh` (B5); `fold_card_states`→`FoldedStates` (Part A); `ListRowCache.get/set/invalidate`; `MainMessageService.repost_main`; `drain_pending_potential_tab_renders`. Names are used consistently across tasks.
- **Risk:** Part B is the largest; the drift-lock test is the completion gate for the ~20-flow rollout. Land Part A and Part C first (independent, low-risk) so a Part B regression doesn't block them.
- **Open verification during execute:** confirm the real list-service provider filename and `__init__` aggregation for `ListCacheProvider`; confirm each `_CLUTTER_FLOWS` entry truly generates clutter + writes an event (move list-terminal ones to `_LIST_TERMINAL_FLOWS`); confirm `make_event`/`make_card` factory names.
