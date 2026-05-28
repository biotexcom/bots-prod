# Phase S63 — List Performance Optimization

## Motivation

`ListPageService.fetch_page()` executes 5 SQL queries and folds all events twice per list load. The same `get_batch_for_contacts()` runs inside `compute_counts()` AND again in `fetch_page()`. `CandidateEvent` uses Pydantic BaseModel (7x slower than dataclass for creation). List handlers make 2 sequential Redis reads that could be 1 pipeline.

## Fix 1 — Remove duplicate event fetching

### Problem
When `counts is None`, `fetch_page()` launches `compute_counts()` in a TaskGroup. `compute_counts()` internally calls `get_active_ids()` + `get_batch_for_contacts()` + folds ALL events. Then `fetch_page()` calls `get_batch_for_contacts()` AGAIN and folds ALL events AGAIN. Same SQL, same fold, twice.

### Before (`list_service.py:68-140`)
```python
class ListPageService:
    __slots__ = ("_counts_reader", "_events", "_reader")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        counts_reader: FilterCountsReader,
    ) -> None:
        self._reader = reader
        self._events = events
        self._counts_reader = counts_reader

    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
        counts: dict[FilterCategory, int] | None = None,
    ) -> ListPageData:
        if sub_filter and search_query:
            raise ValueError("sub_filter and search_query are mutually exclusive")
        if counts is not None:
            all_contact_rows, total_unfiltered = await asyncio.gather(
                self._reader.get_page(
                    telegram_id, filter_=None, offset=0, limit=_UNFILTERED_LIMIT,
                ),
                self._reader.count_active(telegram_id),
            )
        else:
            async with asyncio.TaskGroup() as tg:
                rows_task = tg.create_task(
                    self._reader.get_page(
                        telegram_id, filter_=None, offset=0, limit=_UNFILTERED_LIMIT,
                    ),
                    name=f"pot-list-rows-{telegram_id}",
                )
                counts_task = tg.create_task(
                    self._counts_reader.compute_counts(telegram_id),
                    name=f"pot-list-counts-{telegram_id}",
                )
                total_task = tg.create_task(
                    self._reader.count_active(telegram_id),
                    name=f"pot-list-total-{telegram_id}",
                )
            all_contact_rows = rows_task.result()
            counts = counts_task.result()
            total_unfiltered = total_task.result()

        events_by_id: dict[int, list[CandidateEvent]] = {}
        if all_contact_rows:
            events_by_id = await self._events.get_batch_for_contacts(
                [r.id for r in all_contact_rows],
            )

        now: date = business_today()
        all_rows: list[CandidateRow] = [
            self._build_candidate_row(cr, events_by_id.get(cr.id, []), now=now)
            for cr in all_contact_rows
        ]
        # ... sort, filter, paginate (unchanged) ...
```

### After
```python
class ListPageService:
    __slots__ = ("_events", "_reader")

    def __init__(
        self,
        *,
        reader: ContactPotentialReader,
        events: EventBulkReader,
    ) -> None:
        self._reader = reader
        self._events = events

    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
        counts: dict[FilterCategory, int] | None = None,
    ) -> ListPageData:
        if sub_filter and search_query:
            raise ValueError("sub_filter and search_query are mutually exclusive")

        # 1. Single SQL: fetch all contacts.
        all_contact_rows = await self._reader.get_page(
            telegram_id, filter_=None, offset=0, limit=_UNFILTERED_LIMIT,
        )
        total_unfiltered = len(all_contact_rows)

        # 2. Single SQL: bulk-fetch events once.
        events_by_id: dict[int, list[CandidateEvent]] = {}
        if all_contact_rows:
            events_by_id = await self._events.get_batch_for_contacts(
                [r.id for r in all_contact_rows],
            )

        # 3. Fold once.
        now: date = business_today()
        all_rows: list[CandidateRow] = [
            self._build_candidate_row(cr, events_by_id.get(cr.id, []), now=now)
            for cr in all_contact_rows
        ]

        # 4. Compute counts inline (if not preloaded by caller).
        if counts is None:
            counts = dict.fromkeys(FilterCategory, 0)
            for row in all_rows:
                for cat in FilterCategory:
                    if matches_filter(cat, row):
                        counts[cat] += 1

        # ... sort, filter, paginate (unchanged) ...
```

### What stays the same
- `FilterCountsService` and its `compute_counts()` method — unchanged, still used by `filter_menu.py` (4 call sites).
- `counts` parameter on `fetch_page()` — still accepted. When caller passes preloaded `counts`, inline computation is skipped via `if counts is None`.
- All downstream code (sort, filter, paginate, `ListPageData`) — unchanged.
- `_build_candidate_row` method — unchanged.

### What changes
- Both branches (`if counts is not None` / `else`) replaced by single linear flow.
- `asyncio.gather` and `asyncio.TaskGroup` removed — no longer needed. Remove `import asyncio` (no other usages in the file).
- `_counts_reader` removed from `__slots__` and `__init__` (see also Fix 4).
- Import `from potential.services.protocols import FilterCountsReader` removed.
- Import `import copy` stays — used by `_build_candidate_row` (line 251).

---

## Fix 2 — Remove redundant `count_active()`

### Problem
`fetch_page()` calls `self._reader.count_active(telegram_id)` which runs `SELECT COUNT(*)`. But we already loaded ALL rows via `get_page(..., offset=0, limit=10_000)`, so `len(all_contact_rows)` is the same number. This fix is already shown in Fix 1's After code — listed separately for clarity.

### Before (inside both branches of `fetch_page`)
```python
# Branch 1 (counts is not None):
all_contact_rows, total_unfiltered = await asyncio.gather(
    self._reader.get_page(...),
    self._reader.count_active(telegram_id),  # ← SQL: SELECT COUNT(*)
)

# Branch 2 (counts is None):
total_task = tg.create_task(
    self._reader.count_active(telegram_id),  # ← SQL: SELECT COUNT(*)
)
total_unfiltered = total_task.result()
```

### After
```python
all_contact_rows = await self._reader.get_page(...)
total_unfiltered = len(all_contact_rows)  # ← no SQL, same result
```

### What stays the same
- `count_active()` method on `ContactPotentialRepository` — stays in the codebase (not deleted). Just no longer called from `fetch_page()`.
- `ContactPotentialReader` protocol — unchanged.

---

## Fix 3 — `CandidateEvent`: Pydantic → dataclass

### Problem
`CandidateEvent(BaseModel)` with `model_validate(dict(r))` creates ~1500 objects per list load. Pydantic is ~7x slower than dataclass for creation. No Pydantic features (serialization, validation) are used anywhere — grep confirmed zero `.model_dump()` / `.dict()` / `.json()` calls.

### Before (`potential/models/candidate_event.py` — full file)
```python
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from potential.models.enums import EventType


class CandidateEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    contact_id: int
    event_type: EventType
    payload: dict[str, Any]
    created_at: datetime
    created_by: int | None
```

### After
```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from potential.models.enums import EventType


@dataclass(frozen=True, slots=True)
class CandidateEvent:
    id: int
    contact_id: int
    event_type: EventType
    payload: dict[str, Any]
    created_at: datetime
    created_by: int | None
```

### Before (`candidate_events_repo.py:176` — `get_for_contact`)
```python
return [CandidateEvent.model_validate(dict(r)) for r in rows]
```

### After
```python
return [
    CandidateEvent(
        id=r["id"],
        contact_id=r["contact_id"],
        event_type=EventType(r["event_type"]),
        payload=r["payload"],
        created_at=r["created_at"],
        created_by=r["created_by"],
    )
    for r in rows
]
```

### Before (`candidate_events_repo.py:195-196` — inside `get_batch_for_contacts`)
```python
result[r["contact_id"]].append(
    CandidateEvent.model_validate(dict(r)),
)
```

### After
```python
result[r["contact_id"]].append(
    CandidateEvent(
        id=r["id"],
        contact_id=r["contact_id"],
        event_type=EventType(r["event_type"]),
        payload=r["payload"],
        created_at=r["created_at"],
        created_by=r["created_by"],
    ),
)
```

### What stays the same
- All field names, types, and frozen semantics — identical.
- All consumers read `.event_type`, `.payload`, `.id`, etc. — unchanged.
- `EventType(r["event_type"])` — same enum coercion Pydantic did internally.

### Blast radius — 21 test files
Tests use `CandidateEvent.model_validate({"event_type": event_type.value, ...})` — passing `event_type` as string (Pydantic auto-coerces str→EventType). With dataclass, pass `EventType` directly (no auto-coercion).

Before (test factory):
```python
CandidateEvent.model_validate({
    "id": event_id,
    "contact_id": contact_id,
    "event_type": event_type.value,  # ← string, Pydantic coerces
    "payload": payload,
    "created_at": when or datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC),
    "created_by": 100,
})
```

After:
```python
CandidateEvent(
    id=event_id,
    contact_id=contact_id,
    event_type=event_type,  # ← EventType enum directly, no .value
    payload=payload,
    created_at=when or datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC),
    created_by=100,
)
```

Key difference: `event_type=event_type` (enum), NOT `event_type=event_type.value` (string).

---

## Fix 4 — Remove `FilterCountsReader` from `ListPageService` DI

### Problem
After Fix 1, `ListPageService` no longer calls `compute_counts()`. The `counts_reader` dependency is dead weight.

### Before (`potential/providers/list_service.py` — full file)
```python
from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.list_service import ListPageService
from potential.services.protocols import FilterCountsReader, ListPageFetcher


class ListServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        reader: ContactPotentialReader,
        events: EventBulkReader,
        counts_reader: FilterCountsReader,
    ) -> AnyOf[ListPageService, ListPageFetcher]:
        return ListPageService(
            reader=reader,
            events=events,
            counts_reader=counts_reader,
        )
```

### After
```python
from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.list_service import ListPageService
from potential.services.protocols import ListPageFetcher


class ListServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        reader: ContactPotentialReader,
        events: EventBulkReader,
    ) -> AnyOf[ListPageService, ListPageFetcher]:
        return ListPageService(
            reader=reader,
            events=events,
        )
```

### What stays the same
- `FilterCountsService` — unchanged, still provided by its own `FilterCountsServiceProvider`.
- `filter_menu.py` injects `FilterCountsReader` directly via Dishka — not affected.
- `ListPageFetcher` protocol — unchanged (it exposes `fetch_page()`, not DI deps).

---

## Fix 5 — Merge two sequential Redis reads into one pipeline

### Problem
`handle_pot_list_page` and `handle_pot_refresh` make 2 sequential Redis reads (2 round-trips). `handle_pot_card_back_to_list` already uses `get_handler_state()` (1 pipeline, 1 round-trip) for the same data.

### Before (`handlers/list.py:69-101` — `handle_pot_list_page`)
```python
async def handle_pot_list_page(
    callback: CallbackQuery,
    callback_data: PotListPage,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    if callback_data.page <= 0:
        callback_answer.text = _DEAD_END_POPUP[callback_data.page]()
        return

    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if msg_id is None:
        logger.warning("pot_list_page_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    ui_state = await session.get_ui_state(telegram_id)
    active, canonical_filter_key = _resolve_active_filter(ui_state["filter"])
```

### After
```python
async def handle_pot_list_page(
    callback: CallbackQuery,
    callback_data: PotListPage,
    callback_answer: CallbackAnswer,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    if callback_data.page <= 0:
        callback_answer.text = _DEAD_END_POPUP[callback_data.page]()
        return

    msg_id, ui_state = await session.get_handler_state(telegram_id)
    if msg_id is None:
        logger.warning("pot_list_page_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    active, canonical_filter_key = _resolve_active_filter(ui_state["filter"])
```

### Before (`handlers/list.py:124-144` — `handle_pot_refresh`)
```python
async def handle_pot_refresh(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    trainee_session: RedisTraineeSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if msg_id is None:
        logger.warning("pot_refresh_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return

    ui = await session.get_ui_state(telegram_id)
```

### After
```python
async def handle_pot_refresh(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    state: FSMContext,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    msg_id, ui = await session.get_handler_state(telegram_id)
    if msg_id is None:
        logger.warning("pot_refresh_no_msg_id", telegram_id=telegram_id)
        callback_answer.text = MainCardTemplates.popup_session_expired()
        return
```

### DI wiring changes (`handlers/list.py` — `create_list_router`)

`on_page` and `on_refresh` adapters: remove `trainee_session: FromDishka[RedisTraineeSession]` from signature and from the call to `handle_pot_list_page` / `handle_pot_refresh`.

`on_open` adapter: keeps `trainee_session: FromDishka[RedisTraineeSession]` — `handle_pot_list_open` still uses it directly (not changed in this phase).

### What stays the same
- `get_handler_state()` returns `tuple[int | None, PotentialUIState]` — same types as the separate calls returned.
- Guard logic (`msg_id is None → early return`) — identical.
- `handle_pot_list_open` — unchanged, still uses `trainee_session.get_main_msg_id()` + `session.get_ui_state()` separately (future optimization, out of scope).
- `RedisTraineeSession` import stays in the file — used by `handle_pot_list_open`.

---

## Files affected

| File | Fix | Change |
|---|---|---|
| `potential/models/candidate_event.py` | 3 | Pydantic `BaseModel` → `dataclass(frozen=True, slots=True)` |
| `potential/repositories/candidate_events_repo.py` | 3 | `model_validate(dict(r))` → direct constructor (2 places: lines 176, 195-196) |
| `potential/services/list_service.py` | 1,2,4 | Replace both branches with single linear flow. `len()` for total. Remove `_counts_reader`. Inline counts. Remove `asyncio` import if unused. |
| `potential/providers/list_service.py` | 4 | Remove `FilterCountsReader` from DI wiring |
| `potential/features/potential_pipeline/handlers/list.py` | 5 | `handle_pot_list_page`: remove `trainee_session` param, use `get_handler_state`. `handle_pot_refresh`: same. `on_page`/`on_refresh` adapters: remove `trainee_session` from DI. `handle_pot_list_open` + `on_open`: unchanged. |
| ~20 test files under `tests/potential/` | 3 | `CandidateEvent.model_validate({...})` → direct constructor |
| `tests/potential/services/test_list_service*.py` | 1,2,4 | Remove `counts_reader` mock, remove `count_active` mock |

## Risk assessment

| Risk | Mitigation |
|---|---|
| `CandidateEvent` Pydantic serialization used somewhere | Grep confirmed: zero `.model_dump()` / `.dict()` / `.json()` calls |
| `compute_counts()` called outside `ListPageService` | Grep confirmed: `filter_menu.py` calls independently — kept intact |
| `count_active()` used by other callers | Grep confirmed: only `list_service.py` — safe to stop calling |
| Test factories break after dataclass migration | ~20 test files — mechanical change, no logic risk |
| `get_handler_state` reads ui_state even when msg_id=None | 0.2ms wasted on rare error path — acceptable |
| `handle_pot_list_open` still uses `trainee_session` | Not touched — stays as-is, `on_open` adapter keeps `trainee_session` in DI |

## Expected impact

```
BEFORE (~8.7ms):                          AFTER (~6.1ms):
─────────────────                         ────────────────
get_main_msg_id     0.2ms  Redis          get_handler_state  0.2ms  Redis pipeline
get_ui_state        0.2ms  Redis          fetch_page:
fetch_page:                                 get_page           1.5ms  SQL
  get_page          1.5ms ─┐                get_batch          2.5ms  SQL
  compute_counts    4.0ms ─┼─ parallel      CPU fold (1×)      1.5ms  CPU
  count_active      0.5ms ─┘                inline counts      0.05ms CPU
  bottleneck =      4.0ms                   sort + filter      0.1ms  CPU
  get_batch         2.5ms  SQL              total =            5.65ms
  CPU fold (2×)     1.5ms  CPU            save_ui_state        0.2ms  Redis
  sort + filter     0.1ms  CPU            fire_and_forget      0.0ms
  total =           8.1ms                 ─────────────────────────────
save_ui_state       0.2ms  Redis          TOTAL:              ~6.1ms
fire_and_forget     0.0ms
──────────────────────────
TOTAL:             ~8.7ms
```

**Speedup: ~30% faster (-2.6ms per list page click).**

| Metric | Before | After |
|---|---|---|
| SQL queries per list load | 5 | 2 |
| Redis round-trips in handler | 3 | 2 |
| Event folds per list load | 2× | 1× |
| CandidateEvent creation (1500 objs) | ~255µs | ~36µs |
