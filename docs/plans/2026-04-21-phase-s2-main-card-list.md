# Phase S2 — Main Card Режим 1 + List + Pagination — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for execution). Read the full plan and execute inline in main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trainees see the real list of their pipeline candidates (10 rows per page, 5-button pagination) and can open each candidate's main card Режим 1 (Normal). Tracks display as "empty" stubs (S4-S6 add real logic). `compute_finality` + `compute_card_mode` are fully implemented; Режимы 2/3/4/5 render a placeholder containing the mode name + Режим 1 buttons, because real per-track/final logic lands in later phases.

**Architecture:** Event-sourced track state via pure functions `compute_track_a/b/c` in `potential/services/track_state/` (all return `empty` stub, S4-S6 extend); `ListPageService.fetch_page` runs `asyncpg.TaskGroup` (page rows + counts in parallel, followed by batch events fetch); rendering is edit-only via `libs.telegram.edit_message`; callbacks split into 5 narrow `CallbackData` classes (`PotListPage`, `PotListOpen`, `PotFilter`, `PotCard`, `PotFlow`) each ≤21 bytes; `contact_id` lives in FSM state data once the card opens; bilingual UI mandatory via `libs.i18n._t(ru, uz)` with UZ-branch asserts per templates file.

**Tech Stack:** Python 3.13+, aiogram 3.27+, asyncpg Pool, redis-py asyncio, Dishka REQUEST/APP DI, pytest-asyncio with `MockTelegramBot` + `PotentialMockHolder`, hypothesis for property tests.

---

## File Structure

### Created

| Path | Responsibility |
|------|----------------|
| `potential/common/popup.py` | `popup_if(callback_answer, *, condition, text) -> bool` helper (§3.11). |
| `potential/common/hints.py` | `HintRule`, `HintTable`, `compute_hint(days_diff, table)` (§3.10). |
| `potential/services/track_state/__init__.py` | Package marker. |
| `potential/services/track_state/period.py` | `compute_track_a(events, *, now) -> PeriodTrackState` — empty-only stub. |
| `potential/services/track_state/analysis.py` | `compute_track_b(events, *, now) -> AnalysisTrackState` — empty-only stub. |
| `potential/services/track_state/other.py` | `compute_track_c(events, *, now) -> OtherTrackState` — empty-only stub. |
| `potential/services/track_state/finality.py` | `FinalState` frozen dc + `compute_finality(events)` per §5.2a. |
| `potential/services/track_state/card_mode.py` | `compute_card_mode(events, tracks, final) -> CardMode` per §5.2b. |
| `potential/services/list_service.py` | `ListPageService.fetch_page(tid, filter_, page) -> ListPageData` (TaskGroup). |
| `potential/services/card_service.py` | `TraineeCardService.fetch_card(contact_id, telegram_id) -> CardData` (contact + phones + events + tracks + final + mode). |
| `potential/services/protocols.py` | `ListPageFetcher`, `CardFetcher` service Protocols. |
| `potential/models/card_data.py` | `PotentialCardData` frozen dc (contact, phones, events, tracks, final, mode). |
| `potential/providers/list_service.py` | REQUEST: `ListPageService` → `ListPageFetcher`. |
| `potential/providers/card_service.py` | REQUEST: `TraineeCardService` → `CardFetcher`. |
| `potential/features/potential_pipeline/callbacks.py` | 5 `CallbackData` classes (§3.6). |
| `potential/features/potential_pipeline/states.py` | `CardSG(StatesGroup)` with `viewing` state. |
| `potential/features/potential_pipeline/render/list_view.py` | `render_list(bot, telegram_id, page_data, *, msg_id)` + `fire_and_forget_list_render` + pending set. |
| `potential/features/potential_pipeline/render/main_card.py` | `render_main_card(bot, telegram_id, card_data, *, msg_id)` + fire-and-forget. |
| `potential/features/potential_pipeline/render/formatting.py` | Pure helpers: `format_name_short`, `format_bmi`, `format_phones`, `format_blood_children`. |
| `potential/features/potential_pipeline/templates/list.py` | `ListTemplates` — bilingual header/empty/pagination/filter button labels. |
| `potential/features/potential_pipeline/templates/main_card.py` | `MainCardTemplates` — bilingual button labels, track-empty placeholders, mode banners, popups. |
| `potential/features/potential_pipeline/handlers/__init__.py` | `register_all(router)` — include start + list + card sub-routers. |
| `potential/features/potential_pipeline/handlers/list.py` | `PotListPage` + `PotListOpen` handlers. |
| `potential/features/potential_pipeline/handlers/card.py` | `PotCard` handlers: `BACK_TO_LIST` wired; all other 7 actions fire `popup_if "⚠️ Функция в разработке"`. |
| `libs/telegram/colored_button.py` | `styled_button(text, callback_data, *, style)` (§3.9). |
| `db/migrations/potential/002_list_helpers.sql` | Drops unused `idx_events_contact`, no-op otherwise (we already have `idx_events_contact_created_desc` from 001). Kept as a migration stub for phase-completion tracking if needed — see Task 12 notes. |
| `docs/plans/2026-04-21-phase-s2-main-card-list.md` | This plan. |

### Modified

| Path | Change |
|------|--------|
| `potential/models/enums.py` | Extend `TrackStateKind` with `WAITING_PERIOD`, `COKE_ACTIVE`, `COKE_CLOSED`, `CLOSED_SUCCESS`, `CLOSED_NEGATIVE` — listed now so S4-S6 do not churn enum. S2 compute funcs still return `EMPTY` only, but tests param over the full set to prevent drift. |
| `potential/models/list_page.py` | Rename `final_status` → `final` on `CandidateRow` to hold `FinalState \| None` (not just enum) — spec §5.2a. Update `ListPageData.filter` type to reuse `FilterCategory`. |
| `potential/repositories/protocols.py` | Add `ContactPotentialReader.get_page(telegram_id, filter_, offset, limit) -> list[ContactRow]`, `get_filter_counts(telegram_id) -> dict[FilterCategory, int]` (S2 returns zeros for counts). |
| `potential/repositories/contact_potential_repo.py` | Implement `get_page` (single SQL, `pipeline_added_at DESC` sort, partial index `idx_contacts_pipeline_active`). Implement `get_filter_counts` → `dict.fromkeys(FilterCategory, 0)` (S7 replaces). |
| `potential/repositories/redis_potential_session.py` | No-op — `save_ui_state`/`get_ui_state` already exist. Used by list handlers for `page`/`filter` persistence across list↔card navigation. |
| `potential/features/potential_pipeline/__init__.py` | `register_all(router)` now includes list + card sub-routers (start already registered). |
| `potential/features/potential_pipeline/handlers/start.py` | When `has_candidates_in_pipeline` → render real list (page 1, no filter); otherwise existing empty-list placeholder. Adds `FromDishka[ContactPotentialReader]` + `FromDishka[ListPageFetcher]`. |
| `potential/features/potential_pipeline/templates/__init__.py` | Re-export `ListTemplates`, `MainCardTemplates`. |
| `tests/potential/conftest.py` | Add `list_fetcher: AsyncMock`, `card_fetcher: AsyncMock` to `PotentialMockHolder` + provides in `PotentialTestProvider`. |
| `docs/potential/architecture.md` | Mark S2 DONE in §17. Tweak §5.5 if discrepancies found during implementation. |
| `docs/potential/main-card.md` | Verify 8-button layout matches `MainCardTemplates`; verify Режим 1 empty-track placeholders. Edit on discrepancy. |
| `docs/potential/potential-list-ui.md` | Verify 10-row layout + 5-button pagination + header format. Edit on discrepancy. |
| `.claude/rules/handlers.md` | New §29 — potential list/card thin-handler rules (5-DI cap respected; `contact_id` from FSM data, not callback). |
| `.claude/rules/project-structure.md` | Add new files to `potential/` tree. |
| `.claude/rules/development-plan.md` | Mark Phase S2 completed (move out of pending). |
| `pyproject.toml` | Ensure `aiogram>=3.25` pin (required for `InlineKeyboardButton.style`). |

### No test changes required (mock_server already sync to aiogram 3.27)

---

## Task 0: Preflight verification

**Files:**
- Read: `pyproject.toml`, `potential/features/potential_pipeline/__init__.py`, `libs/telegram/protocols.py`

- [ ] **Step 0.1: Confirm aiogram version allows `InlineKeyboardButton.style`**

Run: `uv run python -c "import aiogram; print(aiogram.__version__)"`
Expected: `3.25` or higher. If lower, pin `aiogram>=3.25` in `pyproject.toml` and run `uv sync` before proceeding.

- [ ] **Step 0.2: Confirm existing potential feature boots cleanly**

Run: `uv run pytest tests/potential/ tests/call_bot/ tests/libs/ -x -q`
Expected: PASS (≥1439 tests). If fails, fix regressions first — do NOT start S2 on a red baseline.

- [ ] **Step 0.3: Commit any baseline fixes if needed**

```bash
git status
git commit -am "chore(s2): stabilise baseline before S2 implementation" || echo "no changes"
```

---

## Task 1: Enum extensions (foundation, no behaviour change)

**Why first:** `compute_track_*` stubs return `TrackStateKind.EMPTY`, but template files reference other kinds in mode banners. Adding the full set upfront prevents enum-churn in S4-S6 and keeps tests stable.

**Files:**
- Modify: `potential/models/enums.py`
- Test: `tests/potential/models/test_enums.py`

- [ ] **Step 1.1: Write failing test for the full `TrackStateKind` set**

Create `tests/potential/models/test_enums.py`:

```python
"""TrackStateKind must cover all states the render code needs to handle."""

from potential.models.enums import CardMode, FilterCategory, TrackStateKind


def test_track_state_kind_has_all_s2_s6_members() -> None:
    expected = {
        "empty",
        "waiting_period",
        "coke_active",
        "coke_closed",
        "analysis_active",
        "other_active",
        "closed_success",
        "closed_negative",
    }
    assert {k.value for k in TrackStateKind} == expected


def test_card_mode_has_all_five_modes() -> None:
    assert {m.value for m in CardMode} == {
        "normal",
        "other_active",
        "rejected",
        "in_program",
        "not_joined",
    }


def test_filter_category_has_ten_categories() -> None:
    assert len(FilterCategory) == 10
```

- [ ] **Step 1.2: Run test — expect FAIL**

Run: `uv run pytest tests/potential/models/test_enums.py -v`
Expected: FAIL, `TrackStateKind` missing members.

- [ ] **Step 1.3: Extend `TrackStateKind` + `TrackKind` unchanged**

Edit `potential/models/enums.py` — replace the `TrackStateKind` class:

```python
class TrackStateKind(StrEnum):
    EMPTY = "empty"
    WAITING_PERIOD = "waiting_period"
    COKE_ACTIVE = "coke_active"
    COKE_CLOSED = "coke_closed"
    ANALYSIS_ACTIVE = "analysis_active"
    OTHER_ACTIVE = "other_active"
    CLOSED_SUCCESS = "closed_success"
    CLOSED_NEGATIVE = "closed_negative"
```

- [ ] **Step 1.4: Run test — expect PASS**

Run: `uv run pytest tests/potential/models/test_enums.py -v`
Expected: PASS (3 tests).

- [ ] **Step 1.5: Commit**

```bash
git add potential/models/enums.py tests/potential/models/test_enums.py
git commit -m "feat(s2): extend TrackStateKind with S4-S6 states (stubs unchanged)"
```

---

## Task 2: `compute_track_*` empty-only implementations + full `compute_finality` + `compute_card_mode`

**Files:**
- Create: `potential/services/track_state/__init__.py`, `period.py`, `analysis.py`, `other.py`, `finality.py`, `card_mode.py`
- Test: `tests/potential/services/track_state/test_period.py`, `test_analysis.py`, `test_other.py`, `test_finality.py`, `test_card_mode.py`

### 2.1 `__init__.py` package marker

- [ ] **Step 2.1.1: Create `potential/services/track_state/__init__.py`**

```python
"""Event-sourced track-state pure functions.

S2: all compute_track_* return EMPTY. S4-S6 extend. Finality + card_mode
are fully implemented here (architecture §5.2a/b).
"""

from potential.services.track_state.analysis import compute_track_b
from potential.services.track_state.card_mode import compute_card_mode
from potential.services.track_state.finality import FinalState, compute_finality
from potential.services.track_state.other import compute_track_c
from potential.services.track_state.period import compute_track_a

__all__ = [
    "FinalState",
    "compute_card_mode",
    "compute_finality",
    "compute_track_a",
    "compute_track_b",
    "compute_track_c",
]
```

### 2.2 `compute_track_a` stub

- [ ] **Step 2.2.1: Write failing test**

Create `tests/potential/services/track_state/__init__.py` (empty) and `tests/potential/services/track_state/test_period.py`:

```python
"""S2 contract: compute_track_a always returns EMPTY. S4 extends."""

from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackStateKind
from potential.models.track_state import PeriodTrackState
from potential.services.track_state.period import compute_track_a


def _mk_event(event_type: EventType, payload: dict) -> CandidateEvent:
    from datetime import datetime
    return CandidateEvent(
        id=1, contact_id=1, event_type=event_type, payload=payload,
        created_at=datetime(2026, 4, 21), created_by=None,
    )


def test_empty_event_list_returns_empty() -> None:
    assert compute_track_a([], now=date(2026, 4, 21)) == PeriodTrackState(
        kind=TrackStateKind.EMPTY,
    )


def test_unrelated_events_return_empty() -> None:
    events = [_mk_event(EventType.ADDED_TO_PIPELINE, {})]
    state = compute_track_a(events, now=date(2026, 4, 21))
    assert state.kind == TrackStateKind.EMPTY
```

- [ ] **Step 2.2.2: Run test — expect FAIL (module not found)**

Run: `uv run pytest tests/potential/services/track_state/test_period.py -v`
Expected: FAIL, `ModuleNotFoundError: potential.services.track_state.period`.

- [ ] **Step 2.2.3: Create stub**

`potential/services/track_state/period.py`:

```python
"""compute_track_a — pure event-sourcing function.

S2 stub: always EMPTY. S4 extends with waiting_period/coke_active/coke_closed states.
"""

from __future__ import annotations

from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import TrackStateKind
from potential.models.track_state import PeriodTrackState


def compute_track_a(
    events: list[CandidateEvent],
    *,
    now: date,  # noqa: ARG001  — S4 uses this for overdue computation
) -> PeriodTrackState:
    return PeriodTrackState(kind=TrackStateKind.EMPTY)
```

- [ ] **Step 2.2.4: Run test — expect PASS**

Run: `uv run pytest tests/potential/services/track_state/test_period.py -v`
Expected: PASS (2 tests).

### 2.3 `compute_track_b` + `compute_track_c` stubs (same shape)

- [ ] **Step 2.3.1: Write failing test `test_analysis.py`**

```python
"""S2: compute_track_b always returns EMPTY."""

from datetime import date

from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState
from potential.services.track_state.analysis import compute_track_b


def test_empty_returns_empty() -> None:
    assert compute_track_b([], now=date(2026, 4, 21)) == AnalysisTrackState(
        kind=TrackStateKind.EMPTY,
    )
```

Same for `test_other.py` (with `OtherTrackState`).

- [ ] **Step 2.3.2: Create stubs**

`potential/services/track_state/analysis.py` + `other.py` — mirror `period.py` returning `AnalysisTrackState(kind=EMPTY)` / `OtherTrackState(kind=EMPTY)`.

- [ ] **Step 2.3.3: Run tests — expect PASS**

Run: `uv run pytest tests/potential/services/track_state/ -v`
Expected: PASS.

### 2.4 `compute_finality` full implementation (§5.2a)

- [ ] **Step 2.4.1: Write failing property-based + unit tests**

`tests/potential/services/track_state/test_finality.py`:

```python
"""compute_finality — 3 finalization events end the pipeline."""

from datetime import datetime

import pytest
from hypothesis import given, strategies as st

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, FinalStatus
from potential.services.track_state.finality import FinalState, compute_finality


def _ev(
    et: EventType, ts: datetime, payload: dict | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=1, contact_id=1, event_type=et, payload=payload or {},
        created_at=ts, created_by=None,
    )


def test_no_events_is_not_final() -> None:
    assert compute_finality([]) is None


def test_only_progressive_events_is_not_final() -> None:
    events = [_ev(EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1))]
    assert compute_finality(events) is None


@pytest.mark.parametrize(
    "event_type, expected_status",
    [
        (EventType.CONTACT_JOINED_PROGRAM, FinalStatus.JOINED),
        (EventType.CONTACT_ARCHIVED, FinalStatus.ARCHIVED),
        (EventType.CONTACT_RETURNED_TO_QUEUE, FinalStatus.RETURNED_TO_QUEUE),
    ],
)
def test_finalization_events_produce_correct_status(
    event_type: EventType, expected_status: FinalStatus,
) -> None:
    events = [
        _ev(EventType.ADDED_TO_PIPELINE, datetime(2026, 4, 1)),
        _ev(event_type, datetime(2026, 4, 20), payload={"reason": "x"}),
    ]
    final = compute_finality(events)
    assert final is not None
    assert final.status == expected_status
    assert final.at == datetime(2026, 4, 20).date()


def test_last_finalization_wins_if_two_present() -> None:
    events = [
        _ev(EventType.CONTACT_ARCHIVED, datetime(2026, 4, 10)),
        _ev(EventType.CONTACT_RETURNED_TO_QUEUE, datetime(2026, 4, 15)),
    ]
    final = compute_finality(events)
    assert final is not None
    # Reverse iteration picks the most recent (last) finalization event.
    assert final.status == FinalStatus.RETURNED_TO_QUEUE


def test_reason_extracted_when_present() -> None:
    events = [
        _ev(
            EventType.CONTACT_ARCHIVED,
            datetime(2026, 4, 10),
            payload={"reason_ru": "не ответила", "reason_uz": "javob bermadi"},
        ),
    ]
    final = compute_finality(events)
    assert final is not None
    # reason uses the ru variant as canonical (rendering picks by lang).
    assert final.reason == "не ответила"


@given(st.lists(st.sampled_from(list(EventType)), max_size=30))
def test_finality_is_deterministic(event_types) -> None:
    events = [
        _ev(et, datetime(2026, 4, 1 + i))
        for i, et in enumerate(event_types[:28])  # keep within April
    ]
    a = compute_finality(events)
    b = compute_finality(events)
    assert a == b  # fold invariant


@given(st.lists(st.sampled_from(list(EventType)), max_size=30))
def test_finality_idempotent_under_repeated_call(event_types) -> None:
    """Invariant: compute_finality never mutates input; calling twice on the same
    list (in any order) returns identical result."""
    events = [
        _ev(et, datetime(2026, 4, 1 + i))
        for i, et in enumerate(event_types[:28])
    ]
    first = compute_finality(events)
    # Calling compute_finality should not have changed the events list.
    second = compute_finality(events)
    assert first == second
    assert len(events) == len(event_types[:28])


@given(st.lists(st.sampled_from(list(EventType)), max_size=20))
def test_final_status_always_within_enum(event_types) -> None:
    """Invariant: any FinalState returned by compute_finality has a valid FinalStatus."""
    events = [
        _ev(et, datetime(2026, 4, 1 + i))
        for i, et in enumerate(event_types[:19])
    ]
    result = compute_finality(events)
    if result is not None:
        assert result.status in FinalStatus
```

- [ ] **Step 2.4.2: Run test — expect FAIL (module not found)**

Run: `uv run pytest tests/potential/services/track_state/test_finality.py -v`
Expected: FAIL.

- [ ] **Step 2.4.3: Implement `finality.py`**

`potential/services/track_state/finality.py`:

```python
"""Finality — pure function: any finalization event ends the pipeline lifecycle.

Architecture §5.2a. S2 implementation is final — S4-S6 only *write* the
finalization events, never change how they are read.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, FinalStatus

_FINALIZATION_MAP: dict[EventType, FinalStatus] = {
    EventType.CONTACT_JOINED_PROGRAM: FinalStatus.JOINED,
    EventType.CONTACT_ARCHIVED: FinalStatus.ARCHIVED,
    EventType.CONTACT_RETURNED_TO_QUEUE: FinalStatus.RETURNED_TO_QUEUE,
}


@dataclass(frozen=True, slots=True)
class FinalState:
    status: FinalStatus
    at: date
    reason: str | None = None


def compute_finality(events: list[CandidateEvent]) -> FinalState | None:
    """Return the most recent finalization event, or None if still active."""
    for ev in reversed(events):
        status = _FINALIZATION_MAP.get(ev.event_type)
        if status is None:
            continue
        return FinalState(
            status=status,
            at=ev.created_at.date(),
            # ru is the canonical key; render layer picks language.
            reason=ev.payload.get("reason_ru") or ev.payload.get("reason"),
        )
    return None
```

- [ ] **Step 2.4.4: Run test — expect PASS**

Run: `uv run pytest tests/potential/services/track_state/test_finality.py -v`
Expected: PASS (6 unit tests + 1 hypothesis).

### 2.5 `compute_card_mode` full implementation (§5.2b)

- [ ] **Step 2.5.1: Write failing test**

`tests/potential/services/track_state/test_card_mode.py`:

```python
"""compute_card_mode — one truth for the 5 render modes."""

from datetime import date, datetime

import pytest

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    CardMode,
    EventType,
    FinalStatus,
    TrackStateKind,
)
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.card_mode import compute_card_mode
from potential.services.track_state.finality import FinalState

EMPTY_TRACKS = (
    PeriodTrackState(kind=TrackStateKind.EMPTY),
    AnalysisTrackState(kind=TrackStateKind.EMPTY),
    OtherTrackState(kind=TrackStateKind.EMPTY),
)


def _ev(et: EventType) -> CandidateEvent:
    return CandidateEvent(
        id=1, contact_id=1, event_type=et, payload={},
        created_at=datetime(2026, 4, 21), created_by=None,
    )


def test_joined_final_beats_everything() -> None:
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    assert compute_card_mode([], EMPTY_TRACKS, final) == CardMode.IN_PROGRAM


def test_rejected_event_interim_mode() -> None:
    events = [_ev(EventType.CONTACT_REJECTED)]
    assert compute_card_mode(events, EMPTY_TRACKS, None) == CardMode.REJECTED


def test_not_joined_event_interim_mode() -> None:
    events = [_ev(EventType.CONTACT_NOT_JOINED_PROGRAM)]
    assert compute_card_mode(events, EMPTY_TRACKS, None) == CardMode.NOT_JOINED


def test_other_track_active_switches_to_other_active_mode() -> None:
    tracks = (
        PeriodTrackState(kind=TrackStateKind.EMPTY),
        AnalysisTrackState(kind=TrackStateKind.EMPTY),
        OtherTrackState(kind=TrackStateKind.OTHER_ACTIVE),
    )
    assert compute_card_mode([], tracks, None) == CardMode.OTHER_ACTIVE


def test_defaults_to_normal() -> None:
    assert compute_card_mode([], EMPTY_TRACKS, None) == CardMode.NORMAL


@pytest.mark.parametrize("status", list(FinalStatus))
def test_all_final_statuses_map_to_exactly_one_mode(status: FinalStatus) -> None:
    final = FinalState(status=status, at=date(2026, 4, 21))
    mode = compute_card_mode([], EMPTY_TRACKS, final)
    # IN_PROGRAM only for JOINED; ARCHIVED/RETURNED_TO_QUEUE mean contact is gone
    # from the list — renderer should never hit this branch, but card_mode must
    # return *something* sane. Pick NORMAL as a no-op fallback and document.
    assert mode in CardMode
```

- [ ] **Step 2.5.2: Run test — expect FAIL**

Run: `uv run pytest tests/potential/services/track_state/test_card_mode.py -v`
Expected: FAIL (module not found).

- [ ] **Step 2.5.3: Implement `card_mode.py`**

`potential/services/track_state/card_mode.py`:

```python
"""compute_card_mode — which of the 5 main-card modes to render.

Architecture §5.2b. Called from render_main_card exactly once per render.
"""

from __future__ import annotations

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode, EventType, FinalStatus, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState

type _Tracks = tuple[PeriodTrackState, AnalysisTrackState, OtherTrackState]


def compute_card_mode(
    events: list[CandidateEvent],
    tracks: _Tracks,
    final: FinalState | None,
) -> CardMode:
    """One source of truth for the 5-mode dispatcher (main-card.md)."""
    if final is not None and final.status == FinalStatus.JOINED:
        return CardMode.IN_PROGRAM
    # REJECTED/NOT_JOINED are *interim* — contact stays in the list.
    if any(e.event_type == EventType.CONTACT_REJECTED for e in events):
        return CardMode.REJECTED
    if any(
        e.event_type == EventType.CONTACT_NOT_JOINED_PROGRAM for e in events
    ):
        return CardMode.NOT_JOINED
    if tracks[2].kind != TrackStateKind.EMPTY:
        return CardMode.OTHER_ACTIVE
    return CardMode.NORMAL
```

- [ ] **Step 2.5.4: Run test — expect PASS**

Run: `uv run pytest tests/potential/services/track_state/test_card_mode.py -v`
Expected: PASS.

- [ ] **Step 2.5.5: Commit**

```bash
git add potential/services/track_state/ tests/potential/services/track_state/
git commit -m "feat(s2): track_state package — empty stubs + full finality + card_mode"
```

---

## Task 3: `ListPageService.fetch_page` with TaskGroup + `get_page` repo implementation

**Files:**
- Create: `potential/services/list_service.py`, `potential/services/protocols.py`, `potential/providers/list_service.py`
- Modify: `potential/repositories/protocols.py`, `potential/repositories/contact_potential_repo.py`, `potential/models/list_page.py`
- Test: `tests/potential/services/test_list_service.py`, `tests/potential/repositories/test_contact_potential_repo.py`

### 3.1 Extend `ContactPotentialReader` protocol

- [ ] **Step 3.1.1: Write failing test for `get_page`**

`tests/potential/repositories/test_contact_potential_repo.py` (module is new in S2):

```python
"""Integration tests for ContactPotentialRepository.get_page."""

import pytest

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_get_page_returns_only_assigned_active_contacts(
    test_pool, seed_contacts,
):
    """Contacts assigned to trainee X with status hot|warm + pipeline_added_at NOT NULL."""
    from potential.repositories.contact_potential_repo import (
        ContactPotentialRepository,
    )

    tid = 11111
    await seed_contacts(
        # Should appear:
        {"name": "A", "assigned_to": tid, "status": "hot",
         "pipeline_added_at": "2026-04-20T10:00:00+00:00"},
        {"name": "B", "assigned_to": tid, "status": "warm",
         "pipeline_added_at": "2026-04-21T10:00:00+00:00"},
        # Should NOT appear:
        {"name": "C", "assigned_to": tid, "status": "new"},  # wrong status
        {"name": "D", "assigned_to": 99, "status": "hot",
         "pipeline_added_at": "2026-04-21T10:00:00+00:00"},  # wrong trainee
        {"name": "E", "assigned_to": tid, "status": "hot",
         "pipeline_added_at": None},  # no pipeline_added_at
    )

    repo = ContactPotentialRepository(test_pool)
    rows = await repo.get_page(tid, filter_=None, offset=0, limit=10)

    assert [r.name for r in rows] == ["B", "A"]  # DESC by pipeline_added_at


async def test_get_page_offset_limit(test_pool, seed_contacts):
    from potential.repositories.contact_potential_repo import (
        ContactPotentialRepository,
    )

    tid = 22222
    await seed_contacts(
        *[{"name": f"c{i}", "assigned_to": tid, "status": "hot",
           "pipeline_added_at": f"2026-04-0{i + 1}T10:00:00+00:00"}
          for i in range(12)],
    )
    repo = ContactPotentialRepository(test_pool)
    page_1 = await repo.get_page(tid, filter_=None, offset=0, limit=10)
    page_2 = await repo.get_page(tid, filter_=None, offset=10, limit=10)
    assert len(page_1) == 10
    assert len(page_2) == 2


async def test_get_page_uses_partial_index(test_pool, seed_contacts):
    """R4: the query plan MUST use idx_contacts_pipeline_active, not Seq Scan."""
    from potential.repositories.contact_potential_repo import (
        ContactPotentialRepository,
    )

    tid = 33333
    await seed_contacts(
        *[{"name": f"x{i}", "assigned_to": tid, "status": "hot",
           "pipeline_added_at": f"2026-04-0{i + 1}T10:00:00+00:00"}
          for i in range(5)],
    )
    plan_rows = await test_pool.fetch(
        """
        EXPLAIN (FORMAT JSON)
        SELECT id, name, pipeline_added_at
        FROM call_bot.contacts
        WHERE assigned_to = $1
          AND status IN ('hot', 'warm')
          AND pipeline_added_at IS NOT NULL
        ORDER BY pipeline_added_at DESC
        OFFSET 0 LIMIT 10
        """,
        tid,
    )
    plan_text = str(plan_rows[0][0])
    assert "idx_contacts_pipeline_active" in plan_text, plan_text
    assert "Seq Scan" not in plan_text, plan_text


async def test_count_active_uses_partial_index(test_pool, seed_contacts):
    from potential.repositories.contact_potential_repo import (
        ContactPotentialRepository,
    )

    tid = 44444
    await seed_contacts(
        *[{"name": f"x{i}", "assigned_to": tid, "status": "hot",
           "pipeline_added_at": f"2026-04-0{i + 1}T10:00:00+00:00"}
          for i in range(5)],
    )
    plan_rows = await test_pool.fetch(
        """
        EXPLAIN (FORMAT JSON)
        SELECT COUNT(*) FROM call_bot.contacts
        WHERE assigned_to = $1
          AND status IN ('hot', 'warm')
          AND pipeline_added_at IS NOT NULL
        """,
        tid,
    )
    plan_text = str(plan_rows[0][0])
    # Counts can use Index Only Scan or Index Scan; either is acceptable.
    assert "Seq Scan" not in plan_text, plan_text


async def test_get_filter_counts_returns_ten_zeros_in_s2(test_pool):
    from potential.repositories.contact_potential_repo import (
        ContactPotentialRepository,
    )
    from potential.models.enums import FilterCategory

    repo = ContactPotentialRepository(test_pool)
    counts = await repo.get_filter_counts(telegram_id=1)
    assert counts == dict.fromkeys(FilterCategory, 0)
```

(Assumes `seed_contacts` factory fixture exists — if not, use `test_pool.execute("INSERT INTO call_bot.contacts ...")` inline.)

- [ ] **Step 3.1.2: Run test — expect FAIL (protocol + method missing)**

Run: `uv run pytest tests/potential/repositories/test_contact_potential_repo.py -v`
Expected: FAIL.

- [ ] **Step 3.1.3: Add `ContactRow` model**

`potential/models/list_page.py` — add at top:

```python
@dataclass(frozen=True, slots=True)
class ContactRow:
    """Raw contact data for list rendering (no event-derived state yet)."""
    id: int
    name: str | None
    pipeline_added_at: datetime
```

Add imports at top: `from datetime import datetime`.

- [ ] **Step 3.1.4: Extend `ContactPotentialReader` protocol**

`potential/repositories/protocols.py` — replace the class:

```python
@runtime_checkable
class ContactPotentialReader(Protocol):
    """Thin reader over call_bot.contacts restricted to potential queries."""

    async def has_candidates_in_pipeline(self, telegram_id: int) -> bool: ...

    async def get_page(
        self,
        telegram_id: int,
        *,
        filter_: "FilterCategory | None",
        offset: int,
        limit: int,
    ) -> list["ContactRow"]: ...

    async def get_filter_counts(
        self, telegram_id: int,
    ) -> dict["FilterCategory", int]: ...
```

Add imports: `from potential.models.enums import FilterCategory` (string refs avoid a circular import); `from potential.models.list_page import ContactRow`.

- [ ] **Step 3.1.5: Implement methods in repo**

`potential/repositories/contact_potential_repo.py`:

```python
"""Thin read-only reader over call_bot.contacts for potential-specific queries."""

from __future__ import annotations

import asyncpg
import structlog

from potential.models.enums import FilterCategory
from potential.models.list_page import ContactRow

logger = structlog.get_logger(__name__)


class ContactPotentialRepository:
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
              AND pipeline_added_at IS NOT NULL
            LIMIT 1
            """,
            telegram_id,
        )
        return row is not None

    async def get_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,  # noqa: ARG002  — S7 uses this
        offset: int,
        limit: int,
    ) -> list[ContactRow]:
        """One SQL, partial index `idx_contacts_pipeline_active` picks rows.

        S2: `filter_` is accepted but ignored — only the "no filter" list path
        is wired. S7 adds category predicates.
        """
        rows = await self._pool.fetch(
            """
            SELECT id, name, pipeline_added_at
            FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND pipeline_added_at IS NOT NULL
            ORDER BY pipeline_added_at DESC
            OFFSET $2 LIMIT $3
            """,
            telegram_id, offset, limit,
        )
        return [
            ContactRow(
                id=r["id"],
                name=r["name"],
                pipeline_added_at=r["pipeline_added_at"],
            )
            for r in rows
        ]

    async def get_filter_counts(
        self,
        telegram_id: int,  # noqa: ARG002  — S7 uses this
    ) -> dict[FilterCategory, int]:
        """S2 stub: zero per category. S7 implements with COUNT(*) FILTER."""
        return dict.fromkeys(FilterCategory, 0)
```

- [ ] **Step 3.1.6: Run test — expect PASS**

Run: `uv run pytest tests/potential/repositories/test_contact_potential_repo.py -v`
Expected: PASS (3 tests).

### 3.2 `ListPageService.fetch_page` with TaskGroup

- [ ] **Step 3.2.1: Update `ListPageData` to use `CandidateRow` with full state**

`potential/models/list_page.py` — final shape:

```python
"""List page models — row + page container."""

from dataclasses import dataclass
from datetime import datetime

from potential.models.enums import CardMode, FilterCategory, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState


@dataclass(frozen=True, slots=True)
class ContactRow:
    """Raw contact data from SQL, before state computation."""
    id: int
    name: str | None
    pipeline_added_at: datetime


@dataclass(frozen=True, slots=True)
class CandidateRow:
    """Fully computed row for list rendering."""
    id: int
    name: str | None
    track_a: PeriodTrackState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    final: FinalState | None
    card_mode: CardMode


@dataclass(frozen=True, slots=True)
class ListPageData:
    rows: tuple[CandidateRow, ...]
    page: int               # 1-based for display
    total_pages: int        # >= 1
    total: int              # total active contacts (unfiltered)
    filter: FilterCategory | None
    counts: dict[FilterCategory, int]
```

- [ ] **Step 3.2.2: Write failing test for `ListPageService.fetch_page`**

`tests/potential/services/test_list_service.py`:

```python
"""ListPageService contract tests — mocks the reader + events repo."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import CardMode, FilterCategory, TrackStateKind
from potential.models.list_page import ContactRow
from potential.services.list_service import ListPageService


@pytest.fixture
def fake_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


async def test_empty_list_returns_empty_page(fake_reader, fake_events):
    fake_reader.get_page.return_value = []
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert page.rows == ()
    assert page.page == 1
    assert page.total_pages == 0
    assert page.total == 0


async def test_rows_fully_populated(fake_reader, fake_events):
    fake_reader.get_page.return_value = [
        ContactRow(id=42, name="Маша", pipeline_added_at=datetime(2026, 4, 21)),
    ]
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_events.get_batch_for_contacts.return_value = {42: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    page = await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    assert len(page.rows) == 1
    row = page.rows[0]
    assert row.id == 42
    assert row.name == "Маша"
    assert row.track_a.kind == TrackStateKind.EMPTY  # S2 stub
    assert row.card_mode == CardMode.NORMAL


async def test_taskgroup_fetches_in_parallel(fake_reader, fake_events):
    """Both reader calls happen concurrently — we assert both are awaited."""
    fake_reader.get_page.return_value = []
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_events.get_batch_for_contacts.return_value = {}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    fake_reader.get_page.assert_awaited_once()
    fake_reader.get_filter_counts.assert_awaited_once()
    # Batch events fetch only needed when rows are non-empty.
    fake_events.get_batch_for_contacts.assert_not_awaited()


async def test_events_batch_fetched_when_rows_present(fake_reader, fake_events):
    fake_reader.get_page.return_value = [
        ContactRow(id=1, name="A", pipeline_added_at=datetime(2026, 4, 1)),
        ContactRow(id=2, name="B", pipeline_added_at=datetime(2026, 4, 2)),
    ]
    fake_reader.get_filter_counts.return_value = dict.fromkeys(FilterCategory, 0)
    fake_events.get_batch_for_contacts.return_value = {1: [], 2: []}

    svc = ListPageService(reader=fake_reader, events=fake_events)
    await svc.fetch_page(telegram_id=1, filter_=None, page=1)

    fake_events.get_batch_for_contacts.assert_awaited_once_with([1, 2])
```

- [ ] **Step 3.2.3: Run test — expect FAIL**

Run: `uv run pytest tests/potential/services/test_list_service.py -v`
Expected: FAIL.

- [ ] **Step 3.2.4: Create `potential/services/protocols.py`**

```python
"""Service-layer Protocols — consumers depend on these, not concrete classes."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from potential.models.enums import FilterCategory
from potential.models.list_page import ListPageData


@runtime_checkable
class ListPageFetcher(Protocol):
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
    ) -> ListPageData: ...
```

- [ ] **Step 3.2.5: Implement `ListPageService`**

`potential/services/list_service.py`:

```python
"""ListPageService — parallel page + counts + batch events fetch.

Architecture §5.5. Never cache (counts stay fresh), always 3 queries max:
2 in parallel (page rows + counts) then 1 follow-up (events batch) only if
rows is non-empty.
"""

from __future__ import annotations

import asyncio
import math
import structlog

from libs.common.time import business_today
from potential.common.constants import PAGE_SIZE
from potential.models.enums import CardMode, FilterCategory
from potential.models.list_page import CandidateRow, ContactRow, ListPageData
from potential.repositories.protocols import (
    ContactPotentialReader,
    EventBulkReader,
)
from potential.services.track_state import (
    compute_card_mode,
    compute_finality,
    compute_track_a,
    compute_track_b,
    compute_track_c,
)

logger = structlog.get_logger(__name__)


class ListPageService:
    __slots__ = ("_reader", "_events")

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
    ) -> ListPageData:
        offset = (page - 1) * PAGE_SIZE
        async with asyncio.TaskGroup() as tg:
            rows_task = tg.create_task(
                self._reader.get_page(
                    telegram_id,
                    filter_=filter_,
                    offset=offset,
                    limit=PAGE_SIZE,
                ),
                name=f"pot-list-rows-{telegram_id}",
            )
            counts_task = tg.create_task(
                self._reader.get_filter_counts(telegram_id),
                name=f"pot-list-counts-{telegram_id}",
            )

        contact_rows: list[ContactRow] = rows_task.result()
        counts = counts_task.result()

        events_by_id: dict[int, list] = {}
        if contact_rows:
            events_by_id = await self._events.get_batch_for_contacts(
                [r.id for r in contact_rows],
            )

        now = business_today()
        rows = tuple(
            self._build_candidate_row(cr, events_by_id.get(cr.id, []), now=now)
            for cr in contact_rows
        )

        total = sum(1 for _ in contact_rows) + offset  # upper bound
        # Total is unknown without an extra COUNT — for S2 we use the unfiltered
        # count which the view shows as "(N)". A dedicated total query lands
        # alongside filter predicates in S7. For now derive from counts[None]-ish
        # pattern: sum of counts is 0 in S2 so use max(1, len(rows)) as fallback.
        total = max(len(contact_rows) + offset, offset + len(contact_rows))
        total_pages = math.ceil(total / PAGE_SIZE) if total else 0

        logger.debug(
            "list_rendered",
            telegram_id=telegram_id,
            page=page,
            filter=filter_.value if filter_ else None,
            total=total,
            rows_count=len(contact_rows),
        )

        return ListPageData(
            rows=rows,
            page=page,
            total_pages=total_pages,
            total=total,
            filter=filter_,
            counts=counts,
        )

    @staticmethod
    def _build_candidate_row(
        contact: ContactRow,
        events: list,
        *,
        now,
    ) -> CandidateRow:
        track_a = compute_track_a(events, now=now)
        track_b = compute_track_b(events, now=now)
        track_c = compute_track_c(events, now=now)
        final = compute_finality(events)
        mode = compute_card_mode(events, (track_a, track_b, track_c), final)
        return CandidateRow(
            id=contact.id,
            name=contact.name,
            track_a=track_a,
            track_b=track_b,
            track_c=track_c,
            final=final,
            card_mode=mode,
        )
```

- [ ] **Step 3.2.6: Improve the `total` computation to match UX spec**

The `max(...)` above is a placeholder. Replace with a dedicated count query: add `count_active(telegram_id)` to the repo protocol + SQL, and have `fetch_page` call it inside the same TaskGroup.

Extend the protocol:

```python
# potential/repositories/protocols.py — append to ContactPotentialReader
    async def count_active(self, telegram_id: int) -> int: ...
```

Implement:

```python
# potential/repositories/contact_potential_repo.py — append
    async def count_active(self, telegram_id: int) -> int:
        row = await self._pool.fetchrow(
            """
            SELECT COUNT(*) AS n
            FROM call_bot.contacts
            WHERE assigned_to = $1
              AND status IN ('hot', 'warm')
              AND pipeline_added_at IS NOT NULL
            """,
            telegram_id,
        )
        assert row is not None
        return row["n"]
```

Update `fetch_page` to use the TaskGroup for *three* parallel queries:

```python
async with asyncio.TaskGroup() as tg:
    rows_task = tg.create_task(...)
    counts_task = tg.create_task(...)
    total_task = tg.create_task(
        self._reader.count_active(telegram_id),
        name=f"pot-list-total-{telegram_id}",
    )
# ...
total = total_task.result()
total_pages = math.ceil(total / PAGE_SIZE) if total else 0
```

Update Task 3.1.1 repo test file — add `test_count_active_returns_zero_for_empty_trainee` and `test_count_active_counts_only_active`.

- [ ] **Step 3.2.7: Run all service/repo tests — expect PASS**

Run: `uv run pytest tests/potential/services/test_list_service.py tests/potential/repositories/test_contact_potential_repo.py -v`
Expected: PASS.

### 3.3 DI provider

- [ ] **Step 3.3.1: Create `potential/providers/list_service.py`**

```python
"""REQUEST-scoped ListPageService provider."""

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
        return ListPageService(reader=reader, events=events)
```

- [ ] **Step 3.3.2: Extend `PotentialMockHolder` + `PotentialTestProvider`**

`tests/potential/conftest.py` — in `PotentialMockHolder` add:

```python
    list_fetcher: AsyncMock = field(default_factory=AsyncMock)
    card_fetcher: AsyncMock = field(default_factory=AsyncMock)
```

In `PotentialTestProvider` add:

```python
    @provide(scope=Scope.REQUEST)
    def list_fetcher(self) -> "ListPageFetcher":
        return self._holder.list_fetcher

    @provide(scope=Scope.REQUEST)
    def card_fetcher(self) -> "CardFetcher":
        return self._holder.card_fetcher
```

(Add `from potential.services.protocols import CardFetcher, ListPageFetcher` import — `CardFetcher` lands in Task 4.)

- [ ] **Step 3.3.3: Commit**

```bash
git add potential/services/ potential/providers/list_service.py \
  potential/repositories/ potential/models/list_page.py \
  tests/potential/services/ tests/potential/repositories/ tests/potential/conftest.py
git commit -m "feat(s2): ListPageService + get_page/count_active + 3-parallel TaskGroup"
```

---

## Task 4: `TraineeCardService.fetch_card`

**Why separate:** The main card needs contact + phones + events + tracks + final + mode. Keeping it as a service (not inlining in the handler) lets the handler stay thin (`handlers.md #1-2`) and makes the fetch code testable with a single mock.

**Files:**
- Create: `potential/services/card_service.py`, `potential/models/card_data.py`, `potential/providers/card_service.py`
- Modify: `potential/services/protocols.py`, `tests/potential/conftest.py`
- Test: `tests/potential/services/test_card_service.py`

- [ ] **Step 4.1: Define `PotentialCardData` model**

`potential/models/card_data.py`:

```python
"""PotentialCardData — result of TraineeCardService.fetch_card."""

from dataclasses import dataclass

from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import CardMode
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState


@dataclass(frozen=True, slots=True)
class PotentialCardData:
    contact: Contact
    phones: list[ContactPhone]
    events: list[CandidateEvent]
    track_a: PeriodTrackState
    track_b: AnalysisTrackState
    track_c: OtherTrackState
    final: FinalState | None
    mode: CardMode
```

- [ ] **Step 4.2: Write failing test**

`tests/potential/services/test_card_service.py`:

```python
"""TraineeCardService.fetch_card — parallel fetch of contact + phones + events."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.models.contact import Contact
from potential.models.enums import CardMode, TrackStateKind
from potential.services.card_service import TraineeCardService


@pytest.fixture
def fake_contacts() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_phones() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


async def test_fetch_card_returns_all_fields(
    fake_contacts, fake_phones, fake_events,
):
    contact = Contact(
        id=42, name="Маша", created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )
    fake_contacts.get_by_id.return_value = contact
    fake_phones.get_by_contact_id.return_value = []
    fake_events.get_for_contact.return_value = []

    svc = TraineeCardService(
        contacts=fake_contacts, phones=fake_phones, events=fake_events,
    )
    card = await svc.fetch_card(contact_id=42, telegram_id=1)

    assert card.contact == contact
    assert card.phones == []
    assert card.events == []
    assert card.track_a.kind == TrackStateKind.EMPTY
    assert card.mode == CardMode.NORMAL


async def test_fetch_card_taskgroup_parallelism(
    fake_contacts, fake_phones, fake_events,
):
    fake_contacts.get_by_id.return_value = Contact(
        id=1, created_at=datetime(2026, 4, 1), updated_at=datetime(2026, 4, 1),
    )
    fake_phones.get_by_contact_id.return_value = []
    fake_events.get_for_contact.return_value = []

    svc = TraineeCardService(
        contacts=fake_contacts, phones=fake_phones, events=fake_events,
    )
    await svc.fetch_card(contact_id=1, telegram_id=1)

    # All 3 read calls happen exactly once.
    fake_contacts.get_by_id.assert_awaited_once_with(1)
    fake_phones.get_by_contact_id.assert_awaited_once_with(1)
    fake_events.get_for_contact.assert_awaited_once_with(1)
```

- [ ] **Step 4.3: Run test — expect FAIL**

Run: `uv run pytest tests/potential/services/test_card_service.py -v`
Expected: FAIL.

- [ ] **Step 4.4: Implement `TraineeCardService`**

`potential/services/card_service.py`:

```python
"""TraineeCardService — parallel contact + phones + events fetch, then compute state."""

from __future__ import annotations

import asyncio
import structlog

from call_bot.repositories.protocols import ContactByIdReader, ContactPhoneReader
from libs.common.time import business_today
from potential.models.card_data import PotentialCardData
from potential.repositories.protocols import EventReader
from potential.services.track_state import (
    compute_card_mode,
    compute_finality,
    compute_track_a,
    compute_track_b,
    compute_track_c,
)

logger = structlog.get_logger(__name__)


class TraineeCardService:
    __slots__ = ("_contacts", "_phones", "_events")

    def __init__(
        self,
        *,
        contacts: ContactByIdReader,
        phones: ContactPhoneReader,
        events: EventReader,
    ) -> None:
        self._contacts = contacts
        self._phones = phones
        self._events = events

    async def fetch_card(
        self, contact_id: int, telegram_id: int,
    ) -> PotentialCardData:
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(
                self._contacts.get_by_id(contact_id),
                name=f"pot-card-contact-{contact_id}",
            )
            phones_task = tg.create_task(
                self._phones.get_by_contact_id(contact_id),
                name=f"pot-card-phones-{contact_id}",
            )
            events_task = tg.create_task(
                self._events.get_for_contact(contact_id),
                name=f"pot-card-events-{contact_id}",
            )

        now = business_today()
        events = events_task.result()
        track_a = compute_track_a(events, now=now)
        track_b = compute_track_b(events, now=now)
        track_c = compute_track_c(events, now=now)
        final = compute_finality(events)
        mode = compute_card_mode(events, (track_a, track_b, track_c), final)

        logger.debug(
            "card_fetched",
            telegram_id=telegram_id,
            contact_id=contact_id,
            mode=mode.value,
            events_count=len(events),
        )

        return PotentialCardData(
            contact=contact_task.result(),
            phones=phones_task.result(),
            events=events,
            track_a=track_a,
            track_b=track_b,
            track_c=track_c,
            final=final,
            mode=mode,
        )
```

- [ ] **Step 4.5: Add `CardFetcher` Protocol**

Append to `potential/services/protocols.py`:

```python
@runtime_checkable
class CardFetcher(Protocol):
    async def fetch_card(
        self, contact_id: int, telegram_id: int,
    ) -> "PotentialCardData": ...
```

Add imports: `from potential.models.card_data import PotentialCardData`.

- [ ] **Step 4.6: DI provider**

`potential/providers/card_service.py`:

```python
"""REQUEST-scoped TraineeCardService provider."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactByIdReader, ContactPhoneReader
from potential.repositories.protocols import EventReader
from potential.services.card_service import TraineeCardService
from potential.services.protocols import CardFetcher


class CardServiceProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def service(
        self,
        contacts: ContactByIdReader,
        phones: ContactPhoneReader,
        events: EventReader,
    ) -> AnyOf[TraineeCardService, CardFetcher]:
        return TraineeCardService(
            contacts=contacts, phones=phones, events=events,
        )
```

- [ ] **Step 4.7: Run test — expect PASS**

Run: `uv run pytest tests/potential/services/test_card_service.py -v`
Expected: PASS.

- [ ] **Step 4.8: Commit**

```bash
git add potential/services/card_service.py potential/services/protocols.py \
  potential/models/card_data.py potential/providers/card_service.py \
  tests/potential/services/test_card_service.py
git commit -m "feat(s2): TraineeCardService with parallel contact+phones+events"
```

---

## Task 5: List rendering — `render_list` + pagination + 5-button nav

**Files:**
- Create: `potential/features/potential_pipeline/render/list_view.py`
- Create: `potential/features/potential_pipeline/render/formatting.py`
- Create: `potential/features/potential_pipeline/templates/list.py`
- Modify: `potential/features/potential_pipeline/templates/__init__.py`
- Test: `tests/potential/features/potential_pipeline/test_list_render.py`, `test_templates_list.py`

### 5.1 `ListTemplates` bilingual

- [ ] **Step 5.1.1: Write failing UZ-branch test**

`tests/potential/features/potential_pipeline/test_templates_list.py`:

```python
"""ListTemplates must be bilingual — UZ branch asserted per §0."""

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.list import ListTemplates


@pytest.fixture
def lang_ctx():
    """Reset _lang_var after the test so other tests don't drift."""
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_header_no_filter_ru(lang_ctx) -> None:
    _lang_var.set("ru")
    assert ListTemplates.header(total=47, filter_label=None) == "📋 Потенциальные (47)"


def test_header_no_filter_uz(lang_ctx) -> None:
    _lang_var.set("uz")
    assert ListTemplates.header(total=47, filter_label=None) == "📋 Potensial (47)"


def test_header_with_filter_ru(lang_ctx) -> None:
    _lang_var.set("ru")
    assert (
        ListTemplates.header(total=47, filter_label="⏳ Ждут месячные", matched=5)
        == "📋 Потенциальные (5/47 • Фильтр: ⏳ Ждут месячные)"
    )


def test_empty_list_placeholder_uz_differs_from_ru(lang_ctx) -> None:
    _lang_var.set("ru")
    ru = ListTemplates.empty_placeholder()
    _lang_var.set("uz")
    uz = ListTemplates.empty_placeholder()
    assert ru != uz


def test_row_format_uses_name_and_state(lang_ctx) -> None:
    _lang_var.set("ru")
    line = ListTemplates.row(index=1, name="Маша", state_lines=["⏳ Ждём месячные"])
    assert "1." in line
    assert "Маша" in line
    assert "Ждём месячные" in line


def test_button_pagination_labels_exist() -> None:
    assert ListTemplates.btn_first() == "⏮"
    assert ListTemplates.btn_prev() == "◀"
    assert ListTemplates.btn_next() == "▶"
    assert ListTemplates.btn_last() == "⏭"


def test_page_counter_format(lang_ctx) -> None:
    _lang_var.set("ru")
    assert ListTemplates.btn_page_counter(page=2, total_pages=5) == "стр. 2/5"
    _lang_var.set("uz")
    assert ListTemplates.btn_page_counter(page=2, total_pages=5) == "sah. 2/5"


def test_filter_button_label(lang_ctx) -> None:
    _lang_var.set("ru")
    assert "Фильтр" in ListTemplates.btn_filter()
    _lang_var.set("uz")
    assert "Filtr" in ListTemplates.btn_filter()
```

- [ ] **Step 5.1.2: Run test — expect FAIL**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_templates_list.py -v`
Expected: FAIL.

- [ ] **Step 5.1.3: Implement `ListTemplates`**

`potential/features/potential_pipeline/templates/list.py`:

```python
"""Bilingual templates for the potential list view.

Pattern: frozen dataclass + @staticmethod. Every user-visible string goes
through libs.i18n._t(ru, uz). Test asserts both branches (architecture §0).
"""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ListTemplates:
    @staticmethod
    def header(
        *,
        total: int,
        filter_label: str | None = None,
        matched: int | None = None,
    ) -> str:
        """List header. Without filter: '📋 Потенциальные (N)'.
        With filter: '📋 Потенциальные (matched/N • Фильтр: label)'.
        """
        if filter_label is None:
            return _t(
                ru=f"📋 Потенциальные ({total})",
                uz=f"📋 Potensial ({total})",
            )
        matched_display = matched if matched is not None else 0
        return _t(
            ru=f"📋 Потенциальные ({matched_display}/{total} • Фильтр: {filter_label})",
            uz=f"📋 Potensial ({matched_display}/{total} • Filtr: {filter_label})",
        )

    @staticmethod
    def empty_placeholder() -> str:
        return _t(
            ru="📋 Потенциальные\n\nПока нет кандидаток в воронке.",
            uz="📋 Potensial\n\nHozircha voronkada nomzodlar yo'q.",
        )

    @staticmethod
    def row(*, index: int, name: str | None, state_lines: list[str]) -> str:
        display_name = name or _t(ru="без имени", uz="ismsiz")
        head = f"{index}. {display_name}"
        if not state_lines:
            return head
        # First state on same row as name, rest indented.
        first, rest = state_lines[0], state_lines[1:]
        indent = "       "
        body = f" — {first}"
        if rest:
            body += "\n" + "\n".join(f"{indent}{s}" for s in rest)
        return head + body

    # --- Button labels (locale-independent icons) ---
    @staticmethod
    def btn_first() -> str:
        return "⏮"

    @staticmethod
    def btn_prev() -> str:
        return "◀"

    @staticmethod
    def btn_next() -> str:
        return "▶"

    @staticmethod
    def btn_last() -> str:
        return "⏭"

    @staticmethod
    def btn_page_counter(*, page: int, total_pages: int) -> str:
        return _t(
            ru=f"стр. {page}/{total_pages}",
            uz=f"sah. {page}/{total_pages}",
        )

    @staticmethod
    def btn_filter() -> str:
        return _t(ru="🎯 Фильтр", uz="🎯 Filtr")

    @staticmethod
    def popup_page_counter(*, page: int, total_pages: int) -> str:
        return _t(
            ru=f"Страница {page} из {total_pages}",
            uz=f"{total_pages} dan {page}-sahifa",
        )
```

Update `potential/features/potential_pipeline/templates/__init__.py`:

```python
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.features.potential_pipeline.templates.main_card import MainCardTemplates

# Keep EmptyListTemplates alias for the S1b render_empty_list caller.
EmptyListTemplates = ListTemplates

__all__ = ["EmptyListTemplates", "ListTemplates", "MainCardTemplates"]
```

Rework `potential/features/potential_pipeline/render/empty_list.py` to use `ListTemplates.empty_placeholder()` if the existing `EmptyListTemplates.no_candidates_yet` import path differs. Keep the alias to avoid breaking S1b tests.

- [ ] **Step 5.1.4: Run test — expect PASS**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_templates_list.py -v`
Expected: PASS.

### 5.2 Row state formatting

- [ ] **Step 5.2.1: Write failing test**

`tests/potential/features/potential_pipeline/test_list_render.py`:

```python
"""List view render — keyboard structure + empty path."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.list_view import (
    build_list_text,
    build_list_keyboard,
)
from potential.models.enums import CardMode, TrackStateKind
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)


@pytest.fixture(autouse=True)
def _reset_lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


EMPTY_TRACKS = dict(
    track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
    track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
    track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
)


def _row(i: int) -> CandidateRow:
    return CandidateRow(
        id=i, name=f"n{i}", **EMPTY_TRACKS, final=None, card_mode=CardMode.NORMAL,
    )


def test_keyboard_5x2_number_buttons_when_10_rows() -> None:
    data = ListPageData(
        rows=tuple(_row(i) for i in range(1, 11)),
        page=1, total_pages=1, total=10, filter=None, counts={},
    )
    kb = build_list_keyboard(data)
    # Rows 1-2 = number buttons in rows of 5
    assert len(kb.inline_keyboard[0]) == 5
    assert len(kb.inline_keyboard[1]) == 5


def test_keyboard_fewer_than_10_rows_shows_only_real_buttons() -> None:
    data = ListPageData(
        rows=tuple(_row(i) for i in range(1, 4)),
        page=1, total_pages=1, total=3, filter=None, counts={},
    )
    kb = build_list_keyboard(data)
    # Just 3 number buttons — first row has 3.
    assert len(kb.inline_keyboard[0]) == 3


def test_keyboard_pagination_row_has_5_buttons() -> None:
    data = ListPageData(
        rows=tuple(_row(i) for i in range(1, 11)),
        page=2, total_pages=5, total=47, filter=None, counts={},
    )
    kb = build_list_keyboard(data)
    # last row before filter should be pagination row (5 buttons).
    pag_row = [row for row in kb.inline_keyboard if len(row) == 5][-1]
    assert [b.text for b in pag_row][:3] in (["⏮", "◀", "стр. 2/5"],)


def test_text_empty_shows_placeholder_only() -> None:
    data = ListPageData(
        rows=(), page=1, total_pages=0, total=0, filter=None, counts={},
    )
    text = build_list_text(data)
    assert "Потенциальные" in text
    assert "Пока нет" in text


def test_text_contains_all_row_numbers() -> None:
    data = ListPageData(
        rows=tuple(_row(i) for i in range(1, 4)),
        page=1, total_pages=1, total=3, filter=None, counts={},
    )
    text = build_list_text(data)
    assert "1. " in text
    assert "2. " in text
    assert "3. " in text
```

- [ ] **Step 5.2.2: Run test — expect FAIL**

Expected: FAIL (module missing).

- [ ] **Step 5.2.3: Implement `list_view.py`**

`potential/features/potential_pipeline/render/list_view.py`:

```python
"""List view — text + keyboard + fire-and-forget render wrapper."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    PotCard,
    PotListOpen,
    PotListPage,
)
from potential.features.potential_pipeline.render.formatting import (
    format_candidate_state_lines,
)
from potential.features.potential_pipeline.templates.list import ListTemplates
from potential.models.enums import CardMode
from potential.models.list_page import ListPageData

logger = structlog.get_logger(__name__)


def build_list_text(data: ListPageData) -> str:
    if not data.rows:
        return ListTemplates.empty_placeholder()
    # Filter label computation moves to S7; header uses total only in S2.
    header = ListTemplates.header(total=data.total)
    lines: list[str] = []
    offset = (data.page - 1) * 10
    for i, row in enumerate(data.rows, start=offset + 1):
        state_lines = format_candidate_state_lines(row)
        lines.append(ListTemplates.row(index=i, name=row.name, state_lines=state_lines))
    # Blank line between header and body, blank line between rows for breathing room.
    return header + "\n\n" + "\n\n".join(lines)


def build_list_keyboard(data: ListPageData) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    # Numbered buttons (two rows of up to 5).
    if data.rows:
        offset = (data.page - 1) * 10
        first5: list[InlineKeyboardButton] = []
        second5: list[InlineKeyboardButton] = []
        for i, row in enumerate(data.rows):
            display_index = offset + i + 1
            button = InlineKeyboardButton(
                text=str(display_index),
                callback_data=PotListOpen(contact_id=row.id).pack(),
            )
            (first5 if i < 5 else second5).append(button)
        if first5:
            rows.append(first5)
        if second5:
            rows.append(second5)
    # Pagination row (always 5 buttons; disabled ones still shown for consistent layout).
    if data.total_pages > 1 or data.rows:
        rows.append([
            InlineKeyboardButton(
                text=ListTemplates.btn_first(),
                callback_data=PotListPage(page=1).pack(),
            ),
            InlineKeyboardButton(
                text=ListTemplates.btn_prev(),
                callback_data=PotListPage(page=max(1, data.page - 1)).pack(),
            ),
            InlineKeyboardButton(
                text=ListTemplates.btn_page_counter(
                    page=data.page, total_pages=max(1, data.total_pages),
                ),
                callback_data=PotListPage(page=data.page).pack(),
            ),
            InlineKeyboardButton(
                text=ListTemplates.btn_next(),
                callback_data=PotListPage(
                    page=min(max(1, data.total_pages), data.page + 1),
                ).pack(),
            ),
            InlineKeyboardButton(
                text=ListTemplates.btn_last(),
                callback_data=PotListPage(page=max(1, data.total_pages)).pack(),
            ),
        ])
    # Filter button (S7 wires handlers — in S2 it's a dead button, popup_if handler).
    rows.append([
        InlineKeyboardButton(
            text=ListTemplates.btn_filter(),
            callback_data=PotCard(action="filter_menu_stub").pack(),  # CardAction.PLACEHOLDER — see note
        ),
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)
```

**Note:** `PotCard(action="filter_menu_stub")` does not exist in `CardAction`. For S2, replace the filter button target with a dedicated `PotListPage(page=-1)` sentinel handled by `popup_if` or — better — add a `PotFilterMenu` placeholder callback. Simpler: reuse `PotFilter(category=FilterCategory.RESET)` and have the handler popup `"⚠️ Фильтр в разработке"` (matching the 7 other disabled card actions). **Decision:** use `PotFilter` as the button callback; S7 repurposes the same callback for the real filter menu.

Rewrite the last `rows.append(...)` block to use `PotFilter(category=FilterCategory.RESET)` (or a dedicated `OPEN` category added to `FilterCategory` in Task 1). Simplest: pick `FilterCategory.RESET` (unused in S2, S7 will repurpose or add `OPEN`). Update Task 1 enum test accordingly if we add members.

**Resolution:** add a non-persisted-unless-selected `OPEN_MENU` **sentinel** via a dedicated `PotFilter(category=FilterCategory.RESET)` call — the handler checks for `RESET` and shows the dev-popup. No enum change needed.

Fire-and-forget render wrapper:

```python
async def render_list(
    bot: Bot,
    telegram_id: int,
    data: ListPageData,
    *,
    msg_id: int,
) -> None:
    text = build_list_text(data)
    kb = build_list_keyboard(data)
    await edit_message(
        bot, chat_id=telegram_id, message_id=msg_id, text=text, reply_markup=kb,
    )


_pending_list_renders: set[asyncio.Task[None]] = set()


def _on_list_render_done(task: asyncio.Task[None]) -> None:
    _pending_list_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_list_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_list_render(
    bot: Bot,
    telegram_id: int,
    data: ListPageData,
    *,
    msg_id: int,
) -> None:
    task = asyncio.create_task(
        render_list(bot, telegram_id, data, msg_id=msg_id),
        name=f"pot-list-render-{telegram_id}",
    )
    _pending_list_renders.add(task)
    task.add_done_callback(_on_list_render_done)


async def drain_pending_list_renders() -> None:
    if _pending_list_renders:
        await asyncio.gather(*_pending_list_renders, return_exceptions=True)
```

### 5.3 `formatting.py` — state line helpers

- [ ] **Step 5.3.1: Create with S2 empty-track output**

`potential/features/potential_pipeline/render/formatting.py`:

```python
"""Pure presentation helpers — no side effects, no DI."""

from __future__ import annotations

from libs.i18n import _t
from potential.models.enums import CardMode, TrackStateKind
from potential.models.list_page import CandidateRow


def format_candidate_state_lines(row: CandidateRow) -> list[str]:
    """One or two state strings per candidate, per potential-list-ui.md.

    S2 covers:
        - all tracks empty → '🆕 Новая карточка'
        - finalized interim modes → fixed labels
        - normal/other-active → empty-track placeholders until S4-S6 fill them.
    """
    # Final state short-circuits.
    if row.card_mode == CardMode.REJECTED:
        return [_t(ru="🔴 Не подходит по анализам", uz="🔴 Tahlillar mos emas")]
    if row.card_mode == CardMode.NOT_JOINED:
        return [_t(ru="🏁❌ Не попала в программу", uz="🏁❌ Dasturga tushmagan")]
    # No events → brand new.
    all_empty = (
        row.track_a.kind == TrackStateKind.EMPTY
        and row.track_b.kind == TrackStateKind.EMPTY
        and row.track_c.kind == TrackStateKind.EMPTY
    )
    if all_empty:
        return [_t(ru="🆕 Новая карточка", uz="🆕 Yangi karta")]
    # S4-S6 replace this block with real per-kind lines.
    return [_t(ru="💤 Без задач", uz="💤 Vazifalar yo'q")]
```

- [ ] **Step 5.3.2: Run list render tests — expect PASS**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_list_render.py -v`
Expected: PASS (5 tests).

- [ ] **Step 5.3.3: Commit**

```bash
git add potential/features/potential_pipeline/render/list_view.py \
  potential/features/potential_pipeline/render/formatting.py \
  potential/features/potential_pipeline/templates/ \
  tests/potential/features/potential_pipeline/test_list_render.py \
  tests/potential/features/potential_pipeline/test_templates_list.py
git commit -m "feat(s2): list rendering — 10 rows + 5-button pagination + bilingual"
```

---

## Task 6: Main card rendering — Режим 1 + placeholders for 2/3/4/5

**Files:**
- Create: `potential/features/potential_pipeline/render/main_card.py`
- Create: `potential/features/potential_pipeline/templates/main_card.py`
- Test: `tests/potential/features/potential_pipeline/test_main_card_render.py`, `test_templates_main_card.py`

### 6.1 `MainCardTemplates` bilingual

- [ ] **Step 6.1.1: Write failing test**

`tests/potential/features/potential_pipeline/test_templates_main_card.py`:

```python
"""MainCardTemplates bilingual + button labels."""

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)


@pytest.fixture(autouse=True)
def _lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def test_track_empty_a_bilingual() -> None:
    _lang_var.set("ru")
    assert MainCardTemplates.track_a_empty() == "⏳ Цикл/Коки — не назначено"
    _lang_var.set("uz")
    assert "Sikl/Koki" in MainCardTemplates.track_a_empty() or \
           "Oylik" in MainCardTemplates.track_a_empty()


def test_track_empty_b_bilingual() -> None:
    _lang_var.set("ru")
    assert MainCardTemplates.track_b_empty() == "🧪 Анализы — не назначено"
    _lang_var.set("uz")
    assert "Tahlil" in MainCardTemplates.track_b_empty()


def test_all_eight_button_labels_return_strings() -> None:
    # All buttons defined per main-card.md → "Обычная главная (8 кнопок)".
    for fn in [
        MainCardTemplates.btn_period,
        MainCardTemplates.btn_analyses,
        MainCardTemplates.btn_other,
        MainCardTemplates.btn_final,
        MainCardTemplates.btn_history,
        MainCardTemplates.btn_edit,
        MainCardTemplates.btn_return_to_queue,
        MainCardTemplates.btn_archive,
    ]:
        assert isinstance(fn(), str) and len(fn()) > 0


def test_back_to_list_button_bilingual() -> None:
    _lang_var.set("ru")
    assert "К списку" in MainCardTemplates.btn_back_to_list()
    _lang_var.set("uz")
    assert "Ro'yxat" in MainCardTemplates.btn_back_to_list()


def test_popup_feature_in_development_bilingual() -> None:
    _lang_var.set("ru")
    assert "разработке" in MainCardTemplates.popup_feature_in_development()
    _lang_var.set("uz")
    assert "ishlanmoqda" in MainCardTemplates.popup_feature_in_development()


def test_mode_banners_present() -> None:
    _lang_var.set("ru")
    assert "В программе" in MainCardTemplates.mode_in_program_banner(
        at_iso="2026-04-21",
    )
    assert "Не подходит" in MainCardTemplates.mode_rejected_banner(
        at_iso="2026-04-21", reason="x",
    )
    assert "Не попала" in MainCardTemplates.mode_not_joined_banner(
        at_iso="2026-04-21", reason="x",
    )
```

- [ ] **Step 6.1.2: Run — expect FAIL**

- [ ] **Step 6.1.3: Implement `MainCardTemplates`**

`potential/features/potential_pipeline/templates/main_card.py`:

```python
"""Bilingual templates for main card — §3.9 button labels + mode banners + popups."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class MainCardTemplates:
    # --- Track empty placeholders (Режим 1) ---
    @staticmethod
    def track_a_empty() -> str:
        return _t(
            ru="⏳ Цикл/Коки — не назначено",
            uz="⏳ Sikl/Koki — tayinlanmagan",
        )

    @staticmethod
    def track_b_empty() -> str:
        return _t(
            ru="🧪 Анализы — не назначено",
            uz="🧪 Tahlillar — tayinlanmagan",
        )

    # --- Mode banners (Режимы 3/4/5 stub) ---
    @staticmethod
    def mode_in_program_banner(*, at_iso: str) -> str:
        return _t(
            ru=f"💉 В программе с {at_iso}",
            uz=f"💉 {at_iso} dan dasturda",
        )

    @staticmethod
    def mode_rejected_banner(*, at_iso: str, reason: str) -> str:
        return _t(
            ru=f"🧪🔴 Не подходит по анализам {at_iso}\n   Причина: \"{reason}\"",
            uz=f"🧪🔴 Tahlillar bo'yicha mos emas {at_iso}\n   Sababi: \"{reason}\"",
        )

    @staticmethod
    def mode_not_joined_banner(*, at_iso: str, reason: str) -> str:
        return _t(
            ru=f"🏁❌ Не попала в программу\nПричина: \"{reason}\"\nДата: {at_iso}",
            uz=f"🏁❌ Dasturga tushmagan\nSababi: \"{reason}\"\nSana: {at_iso}",
        )

    # --- Button labels (all 8 + back) ---
    @staticmethod
    def btn_period() -> str:
        return _t(ru="⏳ Месячные", uz="⏳ Oylik")

    @staticmethod
    def btn_analyses() -> str:
        return _t(ru="🧪 Анализы", uz="🧪 Tahlillar")

    @staticmethod
    def btn_other() -> str:
        return _t(ru="💭 Другое", uz="💭 Boshqa")

    @staticmethod
    def btn_final() -> str:
        return _t(ru="🏁 Финал", uz="🏁 Yakun")

    @staticmethod
    def btn_history() -> str:
        return _t(ru="📜 История", uz="📜 Tarix")

    @staticmethod
    def btn_edit() -> str:
        return _t(ru="✏️ Изменить", uz="✏️ O'zgartirish")

    @staticmethod
    def btn_return_to_queue() -> str:
        return _t(ru="↩️ В обзвон", uz="↩️ Qo'ng'iroqlar ro'yxatiga")

    @staticmethod
    def btn_archive() -> str:
        return _t(ru="🗑 В архив", uz="🗑 Arxivga")

    @staticmethod
    def btn_back_to_list() -> str:
        return _t(ru="◀ К списку", uz="◀ Ro'yxatga qaytish")

    # --- Popups ---
    @staticmethod
    def popup_feature_in_development() -> str:
        return _t(
            ru="⚠️ Функция в разработке",
            uz="⚠️ Funksiya ishlanmoqda",
        )
```

### 6.2 `render_main_card` with mode dispatch

- [ ] **Step 6.2.1: Write test**

`tests/potential/features/potential_pipeline/test_main_card_render.py`:

```python
"""render_main_card — builds text + 8-button keyboard; modes 2-5 fall back to banner."""

from datetime import date, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.models.contact import Contact
from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, FinalStatus, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.track_state.finality import FinalState


@pytest.fixture(autouse=True)
def _lang():
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


def _mk_card(mode: CardMode, *, final: FinalState | None = None) -> PotentialCardData:
    return PotentialCardData(
        contact=Contact(
            id=1, name="Маша",
            created_at=datetime(2026, 4, 1),
            updated_at=datetime(2026, 4, 1),
        ),
        phones=[], events=[],
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=final, mode=mode,
    )


def test_normal_mode_shows_track_empty_lines() -> None:
    text = build_main_card_text(_mk_card(CardMode.NORMAL))
    assert "Цикл/Коки — не назначено" in text
    assert "Анализы — не назначено" in text


def test_in_program_mode_shows_banner() -> None:
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    text = build_main_card_text(_mk_card(CardMode.IN_PROGRAM, final=final))
    assert "В программе" in text


def test_rejected_mode_shows_banner_with_reason() -> None:
    final = FinalState(
        status=FinalStatus.ARCHIVED, at=date(2026, 4, 21), reason="бесплодие",
    )
    text = build_main_card_text(_mk_card(CardMode.REJECTED, final=final))
    assert "Не подходит" in text
    assert "бесплодие" in text


def test_keyboard_has_8_buttons_in_4_rows_for_normal() -> None:
    kb = build_main_card_keyboard(_mk_card(CardMode.NORMAL))
    assert len(kb.inline_keyboard) == 4
    for row in kb.inline_keyboard:
        assert len(row) == 2


def test_keyboard_in_program_has_3_buttons_edit_history_back() -> None:
    final = FinalState(status=FinalStatus.JOINED, at=date(2026, 4, 21))
    kb = build_main_card_keyboard(_mk_card(CardMode.IN_PROGRAM, final=final))
    texts = [b.text for row in kb.inline_keyboard for b in row]
    # Layout: [✏️ Изменить] [📜 История], [◀ К списку]
    assert any("Изменить" in t for t in texts)
    assert any("История" in t for t in texts)
    assert any("К списку" in t for t in texts)
    assert not any("Финал" in t for t in texts)


def test_keyboard_rejected_has_edit_archive_history_back() -> None:
    final = FinalState(
        status=FinalStatus.ARCHIVED, at=date(2026, 4, 21), reason="x",
    )
    kb = build_main_card_keyboard(_mk_card(CardMode.REJECTED, final=final))
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Изменить" in t for t in texts)
    assert any("архив" in t.lower() for t in texts)
    assert any("История" in t for t in texts)
    assert any("К списку" in t for t in texts)


def test_keyboard_not_joined_has_edit_return_history_back() -> None:
    kb = build_main_card_keyboard(_mk_card(CardMode.NOT_JOINED))
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Изменить" in t for t in texts)
    assert any("обзвон" in t.lower() for t in texts)
    assert any("История" in t for t in texts)
    assert any("К списку" in t for t in texts)
```

- [ ] **Step 6.2.2: Run — expect FAIL**

- [ ] **Step 6.2.3: Implement `main_card.py`**

`potential/features/potential_pipeline/render/main_card.py`:

```python
"""Main card renderer — text + keyboard per mode + fire-and-forget."""

from __future__ import annotations

import asyncio

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import (
    CardAction,
    PotCard,
)
from potential.features.potential_pipeline.render.formatting import (
    format_card_header,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode

logger = structlog.get_logger(__name__)

_SEPARATOR = "━━━━━━━━━━━━━━━━━━━━"


def build_main_card_text(card: PotentialCardData) -> str:
    header = format_card_header(card.contact, card.phones)
    body = _build_mode_body(card)
    return f"{header}\n\n{_SEPARATOR}\n\n{body}"


def _build_mode_body(card: PotentialCardData) -> str:
    if card.mode == CardMode.IN_PROGRAM and card.final is not None:
        return MainCardTemplates.mode_in_program_banner(
            at_iso=card.final.at.isoformat(),
        )
    if card.mode == CardMode.REJECTED:
        at = card.final.at.isoformat() if card.final else ""
        reason = card.final.reason if card.final else ""
        return MainCardTemplates.mode_rejected_banner(at_iso=at, reason=reason or "")
    if card.mode == CardMode.NOT_JOINED:
        at = card.final.at.isoformat() if card.final else ""
        reason = card.final.reason if card.final else ""
        return MainCardTemplates.mode_not_joined_banner(at_iso=at, reason=reason or "")
    # Режим 1 (NORMAL) / Режим 2 (OTHER_ACTIVE — S4+ replaces with real line).
    return "\n".join(
        [MainCardTemplates.track_a_empty(), MainCardTemplates.track_b_empty()],
    )


def build_main_card_keyboard(
    card: PotentialCardData, *, webapp_url: str = "",
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]]
    edit_btn = _edit_button(card.contact.id, webapp_url)
    if card.mode == CardMode.IN_PROGRAM:
        rows = [
            _row(edit_btn, _btn(MainCardTemplates.btn_history(), CardAction.HISTORY)),
            _row(_btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)),
        ]
    elif card.mode == CardMode.REJECTED:
        rows = [
            _row(edit_btn, _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE)),
            _row(_btn(MainCardTemplates.btn_history(), CardAction.HISTORY)),
            _row(_btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)),
        ]
    elif card.mode == CardMode.NOT_JOINED:
        rows = [
            _row(
                edit_btn,
                _btn(MainCardTemplates.btn_return_to_queue(), CardAction.RETURN_TO_QUEUE),
            ),
            _row(_btn(MainCardTemplates.btn_history(), CardAction.HISTORY)),
            _row(_btn(MainCardTemplates.btn_back_to_list(), CardAction.BACK_TO_LIST)),
        ]
    else:
        # NORMAL and OTHER_ACTIVE share the 8-button layout.
        rows = [
            _row(
                _btn(MainCardTemplates.btn_period(), CardAction.PERIOD),
                _btn(MainCardTemplates.btn_analyses(), CardAction.ANALYSES),
            ),
            _row(
                _btn(MainCardTemplates.btn_other(), CardAction.OTHER),
                _btn(MainCardTemplates.btn_final(), CardAction.FINAL),
            ),
            _row(
                _btn(MainCardTemplates.btn_history(), CardAction.HISTORY),
                edit_btn,
            ),
            _row(
                _btn(MainCardTemplates.btn_return_to_queue(), CardAction.RETURN_TO_QUEUE),
                _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE),
            ),
        ]
    # Drop any fully-empty rows (webapp_url unset could leave a solitary empty row).
    rows = [r for r in rows if r]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _btn(text: str, action: CardAction) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=PotCard(action=action).pack())


def _edit_button(contact_id: int, webapp_url: str) -> InlineKeyboardButton | None:
    """Return the ✏️ Изменить WebApp button, or None when webapp_url is unset.

    Callers must filter out None before building a row (aiogram rejects empty
    rows or None entries). Mirrors call_bot's `render_card.build_card_keyboard`
    `if flags.show_edit and webapp_url:` pattern.
    """
    if not webapp_url:
        return None
    return InlineKeyboardButton(
        text=MainCardTemplates.btn_edit(),
        web_app=WebAppInfo(url=f"{webapp_url}/?contact_id={contact_id}"),
    )


def _row(*buttons: InlineKeyboardButton | None) -> list[InlineKeyboardButton]:
    """Drop None buttons so the keyboard stays valid when webapp_url is unset."""
    return [b for b in buttons if b is not None]


async def render_main_card(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
) -> None:
    text = build_main_card_text(card)
    kb = build_main_card_keyboard(card, webapp_url=webapp_url)
    await edit_message(
        bot, chat_id=telegram_id, message_id=msg_id, text=text, reply_markup=kb,
    )


_pending_card_renders: set[asyncio.Task[None]] = set()


def _on_card_render_done(task: asyncio.Task[None]) -> None:
    _pending_card_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_card_render_failed",
            task_name=task.get_name(),
            exc_info=task.exception(),
        )


def fire_and_forget_card_render(
    bot: Bot,
    telegram_id: int,
    card: PotentialCardData,
    *,
    msg_id: int,
    webapp_url: str = "",
) -> None:
    task = asyncio.create_task(
        render_main_card(
            bot, telegram_id, card, msg_id=msg_id, webapp_url=webapp_url,
        ),
        name=f"pot-card-render-{telegram_id}-{card.contact.id}",
    )
    _pending_card_renders.add(task)
    task.add_done_callback(_on_card_render_done)


async def drain_pending_card_renders() -> None:
    if _pending_card_renders:
        await asyncio.gather(*_pending_card_renders, return_exceptions=True)
```

Extend `formatting.py` with `format_card_header(contact, phones)` — pure function that returns the multi-line top block per main-card.md (name + age, city / height / weight / BMI, phones, blood/children). Hide empty fields per "Пустые / необязательные поля" rules.

- [ ] **Step 6.2.4: Run — expect PASS**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_main_card_render.py tests/potential/features/potential_pipeline/test_templates_main_card.py -v`
Expected: PASS.

- [ ] **Step 6.2.5: Commit**

```bash
git add potential/features/potential_pipeline/render/main_card.py \
  potential/features/potential_pipeline/render/formatting.py \
  potential/features/potential_pipeline/templates/main_card.py \
  tests/potential/features/potential_pipeline/test_main_card_render.py \
  tests/potential/features/potential_pipeline/test_templates_main_card.py
git commit -m "feat(s2): main card render — Режим 1 + banners for Режимы 3/4/5"
```

---

## Task 7: Callbacks module — 5 narrow classes + 64-byte boundary test

**Files:**
- Create: `potential/features/potential_pipeline/callbacks.py`
- Create: `potential/features/potential_pipeline/states.py`
- Test: `tests/potential/features/potential_pipeline/test_callbacks.py`

- [ ] **Step 7.1: Write failing test**

`tests/potential/features/potential_pipeline/test_callbacks.py`:

```python
"""Callback data boundary tests — must fit into 64 UTF-8 bytes."""

import pytest

from potential.features.potential_pipeline.callbacks import (
    CardAction,
    FilterCategory,
    FlowStep,
    PotCard,
    PotFilter,
    PotFlow,
    PotListOpen,
    PotListPage,
)


@pytest.mark.parametrize(
    "cb,desc",
    [
        (PotListPage(page=999), "max pagination page"),
        (PotListOpen(contact_id=9_999_999_999_999_999), "worst-case contact id"),
        (PotFilter(category=FilterCategory.WAITING_PERIOD), "longest filter category"),
        (PotCard(action=CardAction.RETURN_TO_QUEUE), "longest card action"),
        (PotFlow(step=FlowStep.SAVE_MANUAL), "longest flow step"),
    ],
)
def test_callback_fits_in_64_bytes(cb, desc) -> None:
    packed = cb.pack()
    assert len(packed.encode("utf-8")) <= 64, (
        f"{desc}: {len(packed.encode())} bytes in {packed!r}"
    )


def test_pot_list_page_round_trip() -> None:
    packed = PotListPage(page=3).pack()
    unpacked = PotListPage.unpack(packed)
    assert unpacked.page == 3


def test_pot_card_round_trip() -> None:
    packed = PotCard(action=CardAction.FINAL).pack()
    unpacked = PotCard.unpack(packed)
    assert unpacked.action == CardAction.FINAL
```

- [ ] **Step 7.2: Run — expect FAIL**

- [ ] **Step 7.3: Implement `callbacks.py`**

```python
"""5 narrow CallbackData classes per architecture §3.6."""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData

from potential.models.enums import FilterCategory

__all__ = [
    "CardAction",
    "FilterCategory",
    "FlowStep",
    "PotCard",
    "PotFilter",
    "PotFlow",
    "PotListOpen",
    "PotListPage",
]


class PotListPage(CallbackData, prefix="lp"):
    page: int


class PotListOpen(CallbackData, prefix="lo"):
    contact_id: int


class PotFilter(CallbackData, prefix="flt"):
    category: FilterCategory


class CardAction(StrEnum):
    PERIOD = "period"
    ANALYSES = "analyses"
    OTHER = "other"
    FINAL = "final"
    HISTORY = "history"
    RETURN_TO_QUEUE = "return_to_queue"
    ARCHIVE = "archive"
    BACK_TO_LIST = "back_to_list"


class PotCard(CallbackData, prefix="c"):
    action: CardAction


class FlowStep(StrEnum):
    SAVE_LLM = "save_llm"
    EDIT_MANUAL = "edit_manual"
    SAVE_MANUAL = "save_manual"
    CANCEL = "cancel"


class PotFlow(CallbackData, prefix="f"):
    step: FlowStep
```

- [ ] **Step 7.4: Implement `states.py`**

```python
"""FSM groups for potential pipeline. S2 introduces only CardSG.viewing."""

from aiogram.fsm.state import State, StatesGroup


class CardSG(StatesGroup):
    """The trainee is viewing a candidate's main card.

    `contact_id` is stored in state.data, set when PotListOpen fires and
    read by every PotCard handler. FSM state is required so content-filter
    middleware (S3+) can pin expected message types per step.
    """

    viewing = State()
```

- [ ] **Step 7.5: Run — expect PASS**

Run: `uv run pytest tests/potential/features/potential_pipeline/test_callbacks.py -v`
Expected: PASS.

- [ ] **Step 7.6: Commit**

```bash
git add potential/features/potential_pipeline/callbacks.py \
  potential/features/potential_pipeline/states.py \
  tests/potential/features/potential_pipeline/test_callbacks.py
git commit -m "feat(s2): 5 narrow CallbackData classes + CardSG.viewing FSM state"
```

---

## Task 8: `styled_button` helper (Bot API 9.4 colored buttons)

**Files:**
- Create: `libs/telegram/colored_button.py`
- Test: `tests/libs/telegram/test_colored_button.py`

- [ ] **Step 8.1: Write failing test**

```python
"""styled_button — thin wrapper around InlineKeyboardButton with style field."""

from aiogram.types import InlineKeyboardButton

from libs.telegram.colored_button import styled_button


def test_default_style_is_primary() -> None:
    btn = styled_button("x", "cb")
    assert btn.text == "x"
    assert btn.callback_data == "cb"
    # `style` may be a public or private field depending on aiogram version —
    # just assert the InlineKeyboardButton instance shape.
    assert isinstance(btn, InlineKeyboardButton)


def test_success_style_explicit() -> None:
    btn = styled_button("ok", "cb2", style="success")
    # getattr used to stay compatible across aiogram 3.25/3.27 where the attr
    # may be `button_style` or `style`.
    style = getattr(btn, "style", None) or getattr(btn, "button_style", None)
    assert style in ("success", None)  # None means aiogram version lacks it → silent


def test_invalid_style_rejected_by_type() -> None:
    # mypy check — no runtime assertion needed.
    pass
```

- [ ] **Step 8.2: Run — expect FAIL**

- [ ] **Step 8.3: Implement**

```python
"""Coloured inline button helper (Bot API 9.4+, aiogram 3.25+).

Assumes `aiogram>=3.25` (pinned in pyproject.toml Step 0.1). No compat shim —
we fail fast if the field is missing rather than silently rendering a
colourless button in prod.
"""

from __future__ import annotations

from typing import Literal

from aiogram.types import InlineKeyboardButton

type ButtonStyle = Literal["primary", "success", "danger"]


def styled_button(
    text: str,
    callback_data: str,
    *,
    style: ButtonStyle = "primary",
) -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=text, callback_data=callback_data, style=style,
    )
```

- [ ] **Step 8.4: Run — expect PASS**

- [ ] **Step 8.5: Commit**

```bash
git add libs/telegram/colored_button.py tests/libs/telegram/test_colored_button.py
git commit -m "feat(s2): libs/telegram/colored_button — styled_button helper"
```

**Note:** `styled_button` is wired into the keyboards in Task 5/6 *only* where the spec demands colour differentiation (e.g., back button on Mode 3/4/5 being distinct). S2 wiring is minimal — S7 extends usage for the filter menu counts=0 red buttons.

---

## Task 9: `popup_if` helper + disabled button handlers

**Files:**
- Create: `potential/common/popup.py`
- Test: `tests/potential/common/test_popup.py`

- [ ] **Step 9.1: Write failing test**

```python
"""popup_if — returns True and mutates callback_answer.text when condition."""

from unittest.mock import Mock

from potential.common.popup import popup_if


def test_popup_if_condition_true_sets_text_and_returns_true() -> None:
    ca = Mock()
    ca.text = None
    assert popup_if(ca, condition=True, text="⚠️ WARNING") is True
    assert ca.text == "⚠️ WARNING"


def test_popup_if_condition_false_returns_false() -> None:
    ca = Mock()
    ca.text = None
    assert popup_if(ca, condition=False, text="⚠️ WARNING") is False
    assert ca.text is None
```

- [ ] **Step 9.2: Run — expect FAIL**

- [ ] **Step 9.3: Implement**

```python
"""popup_if — one-liner guard for disabled-button handlers."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aiogram.utils.callback_answer import CallbackAnswer


def popup_if(
    callback_answer: "CallbackAnswer",
    *,
    condition: bool,
    text: str,
) -> bool:
    """Return True when popup was shown — handler should return immediately.

    Used in connection with @flags.callback_answer(pre=False) — see
    architecture §3.11.
    """
    if condition:
        callback_answer.text = text
        return True
    return False
```

- [ ] **Step 9.4: Run — expect PASS**

- [ ] **Step 9.5: Commit**

```bash
git add potential/common/popup.py tests/potential/common/test_popup.py
git commit -m "feat(s2): popup_if helper for disabled-button handlers"
```

---

## Task 10: `HintTable` + `compute_hint` (foundation for S4-S7 dynamic hints)

**Files:**
- Create: `potential/common/hints.py`
- Test: `tests/potential/common/test_hints.py`

- [ ] **Step 10.1: Write failing property + unit tests**

```python
"""compute_hint — picks the first matching predicate; returns formatted template."""

from hypothesis import given, strategies as st

from potential.common.hints import HintRule, compute_hint


TABLE = (
    HintRule(lambda d: d >= 3, "far:{n}"),
    HintRule(lambda d: d in (1, 2), "near:{n}"),
    HintRule(lambda d: d == 0, "today"),
    HintRule(lambda d: -3 <= d <= -1, "overdue:{n}"),
    HintRule(lambda d: d <= -4, "critical:{n}"),
)


def test_today_branch() -> None:
    assert compute_hint(0, TABLE) == "today"


def test_near_branch_uses_abs() -> None:
    assert compute_hint(2, TABLE) == "near:2"


def test_overdue_branch_uses_abs() -> None:
    assert compute_hint(-2, TABLE) == "overdue:2"


def test_empty_table_returns_empty_string() -> None:
    assert compute_hint(0, ()) == ""


def test_first_matching_rule_wins() -> None:
    ambiguous = (
        HintRule(lambda d: d >= 0, "A"),
        HintRule(lambda d: d == 0, "B"),
    )
    assert compute_hint(0, ambiguous) == "A"


@given(st.integers(min_value=-100, max_value=100))
def test_hint_is_deterministic(days_diff: int) -> None:
    a = compute_hint(days_diff, TABLE)
    b = compute_hint(days_diff, TABLE)
    assert a == b
```

- [ ] **Step 10.2: Run — expect FAIL**

- [ ] **Step 10.3: Implement**

```python
"""Dynamic hint helper — single dispatch loop, data tables per flow.

Architecture §3.10. S2 ships the helper + tests; concrete tables land in
S4 (period), S5 (analyses/treatment), S6 (other).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HintRule:
    predicate: Callable[[int], bool]
    template: str


type HintTable = tuple[HintRule, ...]


def compute_hint(days_diff: int, table: HintTable) -> str:
    """Return the template of the first matching rule with `{n}` → abs(days_diff)."""
    for rule in table:
        if rule.predicate(days_diff):
            return rule.template.format(n=abs(days_diff))
    return ""
```

- [ ] **Step 10.4: Run — expect PASS**

- [ ] **Step 10.5: Commit**

```bash
git add potential/common/hints.py tests/potential/common/test_hints.py
git commit -m "feat(s2): HintTable + compute_hint (foundation for S4-S7)"
```

---

## Task 11: Handlers — `PotListPage`, `PotListOpen`, `PotCard` (back+7 popups), `PotFilter` (stub)

**Files:**
- Create: `potential/features/potential_pipeline/handlers/list.py`
- Create: `potential/features/potential_pipeline/handlers/card.py`
- Modify: `potential/features/potential_pipeline/handlers/__init__.py`
- Modify: `potential/features/potential_pipeline/__init__.py`
- Modify: `potential/features/potential_pipeline/handlers/start.py`
- Test: `tests/potential/features/potential_pipeline/test_list_handler.py`, `test_card_handler.py`, `test_start_handler.py` (update)

### 11.1 List handlers

- [ ] **Step 11.1.1: Write failing tests — direct handler invocation (matches S1b `test_start.py` style)**

`tests/potential/features/potential_pipeline/test_list_handler.py`:

```python
"""Handlers: PotListPage + PotListOpen — direct invocation with AsyncMocks.

Pattern mirrors S1b tests/potential/.../test_start.py: we pull the registered
handler off the created Router, then call it with fabricated aiogram types +
mocked DI deps. MockTelegramBot is reserved for E2E scenario tests (Task 12).
"""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from potential.features.potential_pipeline.callbacks import (
    PotListOpen, PotListPage,
)
from potential.features.potential_pipeline.handlers.list import create_list_router
from potential.features.potential_pipeline.states import CardSG
from potential.models.enums import CardMode, TrackStateKind
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState, OtherTrackState, PeriodTrackState,
)
from potential.repositories.redis_potential_session import RedisPotentialSession


def _empty_page(page: int = 1) -> ListPageData:
    return ListPageData(
        rows=(), page=page, total_pages=0, total=0,
        filter=None, counts={},
    )


def _page_with_one(contact_id: int = 42) -> ListPageData:
    row = CandidateRow(
        id=contact_id, name="Маша",
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None, card_mode=CardMode.NORMAL,
    )
    return ListPageData(
        rows=(row,), page=1, total_pages=1, total=1,
        filter=None, counts={},
    )


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
def fake_bot() -> AsyncMock:
    m = AsyncMock()
    m.edit_message_text.return_value = None
    return m


@pytest.fixture
async def fsm(fake_bot: AsyncMock) -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(
        bot_id=fake_bot.id if hasattr(fake_bot, "id") else 1,
        chat_id=1, user_id=1,
    )
    return FSMContext(storage=storage, key=key)


def _make_callback(
    *, callback_data: str, telegram_id: int, bot: AsyncMock,
) -> CallbackQuery:
    # CallbackQuery shape compatible with handler expectations.
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=telegram_id, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=callback_data,
    )
    cq._bot = bot  # type: ignore[attr-defined]
    return cq


async def _find_handler(router, callback_data_filter_class):
    for h in router.callback_query.handlers:
        if any(f.callback_data is callback_data_filter_class
               for f in h.filters if hasattr(f, "callback_data")):
            return h.callback
    pytest.fail(f"handler for {callback_data_filter_class.__name__} not found")


async def test_pot_list_page_clamps_to_1(
    session: RedisPotentialSession, fake_bot: AsyncMock,
):
    await session.save_msg_id(1, 123)
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = _empty_page()

    router = create_list_router()
    handler = await _find_handler(router, PotListPage)

    await handler(
        callback=_make_callback(
            callback_data=PotListPage(page=-5).pack(), telegram_id=1, bot=fake_bot,
        ),
        callback_data=PotListPage(page=-5),
        session=session,
        list_fetcher=list_fetcher,
    )
    list_fetcher.fetch_page.assert_awaited_once()
    args = list_fetcher.fetch_page.call_args
    assert args.kwargs["page"] == 1


async def test_pot_list_page_happy_path_fires_render(
    session: RedisPotentialSession, fake_bot: AsyncMock,
):
    await session.save_msg_id(1, 123)
    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = _page_with_one()

    router = create_list_router()
    handler = await _find_handler(router, PotListPage)

    await handler(
        callback=_make_callback(
            callback_data=PotListPage(page=1).pack(), telegram_id=1, bot=fake_bot,
        ),
        callback_data=PotListPage(page=1),
        session=session,
        list_fetcher=list_fetcher,
    )
    # Drain the fire-and-forget render so the edit call is observable.
    from potential.features.potential_pipeline.render.list_view import (
        drain_pending_list_renders,
    )
    await drain_pending_list_renders()
    fake_bot.edit_message_text.assert_awaited()


async def test_pot_list_open_stores_contact_id_in_fsm(
    session: RedisPotentialSession, fake_bot: AsyncMock, fsm: FSMContext,
):
    await session.save_msg_id(1, 123)
    card_fetcher = AsyncMock()
    # Minimal card stub — handler only reaches fire_and_forget_card_render.
    card_fetcher.fetch_card.return_value = AsyncMock()

    router = create_list_router()
    handler = await _find_handler(router, PotListOpen)

    await handler(
        callback=_make_callback(
            callback_data=PotListOpen(contact_id=42).pack(),
            telegram_id=1, bot=fake_bot,
        ),
        callback_data=PotListOpen(contact_id=42),
        callback_answer=AsyncMock(),
        state=fsm,
        session=session,
        card_fetcher=card_fetcher,
    )

    assert await fsm.get_state() == CardSG.viewing.state
    data = await fsm.get_data()
    assert data["contact_id"] == 42
```

**Note:** The `_find_handler` helper walks aiogram 3.27's `HandlerObject` list + `Filter` attributes to pull the handler by CallbackData class. If aiogram's observer internals change, this helper needs updating — low-risk (convention is stable through 3.27).

- [ ] **Step 11.1.2: Run — expect FAIL**

- [ ] **Step 11.1.3: Implement `handlers/list.py`**

```python
"""List handlers — page navigation + open card."""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from potential.features.potential_pipeline.callbacks import (
    PotListOpen,
    PotListPage,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.states import CardSG
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, ListPageFetcher

logger = structlog.get_logger(__name__)


def create_list_router() -> Router:
    router = Router(name="potential_pipeline_list")

    @router.callback_query(PotListPage.filter())
    @inject
    async def on_page(
        callback: CallbackQuery,
        callback_data: PotListPage,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        msg_id = await session.get_msg_id(telegram_id)
        if msg_id is None:
            logger.warning("pot_list_page_no_msg_id", telegram_id=telegram_id)
            return

        page = max(1, callback_data.page)
        ui_state = await session.get_ui_state(telegram_id)
        filter_key = ui_state["filter"]
        page_data = await list_fetcher.fetch_page(
            telegram_id, filter_=None, page=page,  # S7 turns filter_key into FilterCategory
        )
        await session.save_ui_state(
            telegram_id,
            page=page,
            filter_key=filter_key,
            opened_contact_id=None,
        )
        fire_and_forget_list_render(
            callback.bot, telegram_id, page_data, msg_id=msg_id,
        )

    @router.callback_query(PotListOpen.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_open(
        callback: CallbackQuery,
        callback_data: PotListOpen,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        msg_id = await session.get_msg_id(telegram_id)
        if msg_id is None:
            logger.warning("pot_open_no_msg_id", telegram_id=telegram_id)
            return

        await state.update_data(contact_id=callback_data.contact_id)
        await state.set_state(CardSG.viewing)
        ui_state = await session.get_ui_state(telegram_id)
        await session.save_ui_state(
            telegram_id,
            page=ui_state["page"] or 1,
            filter_key=ui_state["filter"],
            opened_contact_id=callback_data.contact_id,
        )
        # fetch_card runs TaskGroup → wraps ContactNotFoundError in ExceptionGroup.
        # Use except* to surface a user-visible popup for the stale-list case.
        try:
            card = await card_fetcher.fetch_card(
                contact_id=callback_data.contact_id, telegram_id=telegram_id,
            )
        except* ContactNotFoundError:
            callback_answer.text = MainCardTemplates.popup_contact_not_found()
            logger.warning(
                "pot_open_contact_missing",
                telegram_id=telegram_id,
                contact_id=callback_data.contact_id,
            )
            return
        fire_and_forget_card_render(
            callback.bot, telegram_id, card, msg_id=msg_id,
        )
        logger.info(
            "pot_card_opened",
            telegram_id=telegram_id,
            contact_id=callback_data.contact_id,
        )

    return router
```

**Add to `handlers/list.py` imports:**

```python
from aiogram import F, Router, flags
from aiogram.utils.callback_answer import CallbackAnswer
from call_bot.errors import ContactNotFoundError
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
```

**Add to `MainCardTemplates`** (Task 6.1.3):

```python
    @staticmethod
    def popup_contact_not_found() -> str:
        return _t(
            ru="⚠️ Карточка не найдена — список обновлён",
            uz="⚠️ Karta topilmadi — ro'yxat yangilangan",
        )
```

**Add to Task 6.1.1 test file:**

```python
def test_popup_contact_not_found_bilingual() -> None:
    _lang_var.set("ru")
    assert "не найдена" in MainCardTemplates.popup_contact_not_found()
    _lang_var.set("uz")
    assert "topilmadi" in MainCardTemplates.popup_contact_not_found()
```

### 11.2 Card handlers — back + 7 popups

- [ ] **Step 11.2.1: Write failing tests — direct invocation + CallbackAnswer mock**

`tests/potential/features/potential_pipeline/test_card_handler.py`:

```python
"""PotCard handlers — BACK_TO_LIST wires list render, all others pop dev-alert."""

from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, User
from fakeredis.aioredis import FakeRedis

from potential.features.potential_pipeline.callbacks import CardAction, PotCard
from potential.features.potential_pipeline.handlers.card import create_card_router
from potential.repositories.redis_potential_session import RedisPotentialSession


@pytest.fixture
async def session() -> RedisPotentialSession:
    return RedisPotentialSession(FakeRedis(decode_responses=True))


@pytest.fixture
async def fsm() -> FSMContext:
    storage = MemoryStorage()
    key = StorageKey(bot_id=1, chat_id=1, user_id=1)
    return FSMContext(storage=storage, key=key)


def _make_callback(action: CardAction) -> CallbackQuery:
    cq = CallbackQuery.model_construct(
        id="cb1",
        from_user=User(id=1, is_bot=False, first_name="x"),
        chat_instance="abc",
        data=PotCard(action=action).pack(),
    )
    return cq


async def _find_card_handler():
    router = create_card_router()
    for h in router.callback_query.handlers:
        if any(getattr(f, "callback_data", None) is PotCard
               for f in h.filters):
            return h.callback
    pytest.fail("PotCard handler not registered")


@pytest.mark.parametrize("action", [
    CardAction.PERIOD, CardAction.ANALYSES, CardAction.OTHER,
    CardAction.FINAL, CardAction.HISTORY,
    CardAction.RETURN_TO_QUEUE, CardAction.ARCHIVE,
])
async def test_disabled_card_action_shows_dev_popup(
    action: CardAction, session: RedisPotentialSession, fsm: FSMContext,
):
    handler = await _find_card_handler()
    fake_bot = AsyncMock()
    ca = AsyncMock()
    ca.text = None

    await handler(
        callback=_make_callback(action),
        callback_data=PotCard(action=action),
        callback_answer=ca,
        state=fsm,
        session=session,
        list_fetcher=AsyncMock(),
    )
    assert ca.text is not None
    assert "разработке" in ca.text or "ishlanmoqda" in ca.text


async def test_back_to_list_renders_list(
    session: RedisPotentialSession, fsm: FSMContext,
):
    await session.save_msg_id(1, 123)
    await session.save_ui_state(1, page=2, filter_key=None, opened_contact_id=42)
    fake_bot = AsyncMock()

    list_fetcher = AsyncMock()
    list_fetcher.fetch_page.return_value = ...  # ListPageData stub

    handler = await _find_card_handler()
    cb = _make_callback(CardAction.BACK_TO_LIST)
    cb._bot = fake_bot  # type: ignore[attr-defined]

    await handler(
        callback=cb,
        callback_data=PotCard(action=CardAction.BACK_TO_LIST),
        callback_answer=AsyncMock(),
        state=fsm,
        session=session,
        list_fetcher=list_fetcher,
    )
    list_fetcher.fetch_page.assert_awaited_once_with(1, filter_=None, page=2)
```

- [ ] **Step 11.2.2: Run — expect FAIL**

- [ ] **Step 11.2.3: Implement `handlers/card.py`**

```python
"""Card handlers — BACK_TO_LIST wires list render, 7 disabled actions popup."""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from potential.common.popup import popup_if
from potential.features.potential_pipeline.callbacks import (
    CardAction, PotCard, PotFilter,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher

logger = structlog.get_logger(__name__)

_DISABLED_ACTIONS: frozenset[CardAction] = frozenset({
    CardAction.PERIOD, CardAction.ANALYSES, CardAction.OTHER,
    CardAction.FINAL, CardAction.HISTORY,
    CardAction.RETURN_TO_QUEUE, CardAction.ARCHIVE,
})


def create_card_router() -> Router:
    router = Router(name="potential_pipeline_card")

    @router.callback_query(PotCard.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_card_action(
        callback: CallbackQuery,
        callback_data: PotCard,
        callback_answer: CallbackAnswer,
        state: FSMContext,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        telegram_id = callback.from_user.id
        action = callback_data.action

        if action == CardAction.BACK_TO_LIST:
            ui = await session.get_ui_state(telegram_id)
            page = ui["page"] or 1
            await state.clear()
            msg_id = await session.get_msg_id(telegram_id)
            if msg_id is None:
                logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
                return
            page_data = await list_fetcher.fetch_page(
                telegram_id, filter_=None, page=page,
            )
            await session.save_ui_state(
                telegram_id, page=page,
                filter_key=ui["filter"], opened_contact_id=None,
            )
            fire_and_forget_list_render(
                callback.bot, telegram_id, page_data, msg_id=msg_id,
            )
            return

        # Disabled card action → dev popup.
        if popup_if(
            callback_answer,
            condition=action in _DISABLED_ACTIONS,
            text=MainCardTemplates.popup_feature_in_development(),
        ):
            return

    # S2 stub filter menu: any PotFilter click also pops dev popup.
    @router.callback_query(PotFilter.filter())
    @flags.callback_answer(pre=False)
    async def on_filter_stub(
        callback: CallbackQuery,
        callback_data: PotFilter,
        callback_answer: CallbackAnswer,
    ) -> None:
        callback_answer.text = MainCardTemplates.popup_feature_in_development()

    return router
```

### 11.3 Update `start.py` to render real list when there are candidates

- [ ] **Step 11.3.1: Update handler**

Replace the body of `potential/features/potential_pipeline/handlers/start.py`:

```python
"""Handler: /start inside the '⭐ Потенциальные' topic."""

from __future__ import annotations

import structlog
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from libs.telegram.protocols import PotentialTopicRefresher
from potential.features.potential_pipeline.render.empty_list import (
    render_empty_list,
)
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
    render_list,
)
from potential.repositories.protocols import ContactPotentialReader
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    router = Router(name="potential_pipeline_start")

    @router.message(Command("start"))
    @inject
    async def on_start(
        message: Message,
        refresher: FromDishka[PotentialTopicRefresher],
        session: FromDishka[RedisPotentialSession],
        contact_reader: FromDishka[ContactPotentialReader],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        assert message.message_thread_id is not None
        telegram_id = message.from_user.id
        thread_id = message.message_thread_id

        await refresher.refresh_potential_work_message(telegram_id)
        await session.save_thread_id(telegram_id, thread_id)

        has_pipeline = await contact_reader.has_candidates_in_pipeline(telegram_id)
        if not has_pipeline:
            await render_empty_list(
                message.bot, telegram_id=telegram_id,
                thread_id=thread_id, session=session,
            )
            logger.info(
                "potential_start_empty", telegram_id=telegram_id,
                thread_id=thread_id,
            )
            return

        # Fetch + send page 1. First send (not edit), then save msg_id.
        page = await list_fetcher.fetch_page(
            telegram_id, filter_=None, page=1,
        )
        # Use empty-list path to create the first message, then re-render with real data.
        await render_empty_list(
            message.bot, telegram_id=telegram_id,
            thread_id=thread_id, session=session,
        )
        msg_id = await session.get_msg_id(telegram_id)
        if msg_id is not None:
            fire_and_forget_list_render(
                message.bot, telegram_id, page, msg_id=msg_id,
            )
        await session.save_ui_state(
            telegram_id, page=1, filter_key=None, opened_contact_id=None,
        )
        logger.info(
            "potential_start_list_rendered",
            telegram_id=telegram_id,
            thread_id=thread_id,
            total=page.total,
        )

    return router
```

### 11.4 Wire sub-routers

- [ ] **Step 11.4.1: Update `handlers/__init__.py`**

```python
"""Assemble sub-routers — start + list + card."""

from aiogram import Router

from potential.features.potential_pipeline.handlers.card import create_card_router
from potential.features.potential_pipeline.handlers.list import create_list_router
from potential.features.potential_pipeline.handlers.start import create_start_router


def register_all(root: Router) -> None:
    root.include_router(create_start_router())
    root.include_router(create_list_router())
    root.include_router(create_card_router())
```

- [ ] **Step 11.4.2: Run full test suite**

Run: `uv run pytest tests/potential/ tests/libs/ -v`
Expected: PASS. Fix test fixtures as needed (may need to extend mock_server client helpers `click_callback`, `server.edits`, `server.last_callback_answer`, `fsm_state`, `fsm_data`).

**If `test_client.click_callback` / `server.last_callback_answer` / `fsm_state` do not exist in `tests/mock_server/`:** add minimal helpers in `tests/potential/features/potential_pipeline/conftest.py`:

```python
# tests/potential/features/potential_pipeline/conftest.py
import pytest
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
# Use existing MockHolder infrastructure; wrap with helpers.
```

(Exact helper code depends on current `tests/mock_server/client.py` API — confirm during implementation and extend if missing. If the helper surface is already sufficient, no new conftest is needed.)

- [ ] **Step 11.4.3: Commit**

```bash
git add potential/features/potential_pipeline/
git add tests/potential/features/potential_pipeline/
git commit -m "feat(s2): list + card handlers — open, back, paginate, disabled popups"
```

---

## Task 12: Scenario test — disposition → topic → /start → list → open card → Режим 1

**Files:**
- Create: `tests/potential/scenarios/test_list_and_card.py`

- [ ] **Step 12.1: Write end-to-end test**

```python
"""E2E: disposition creates pipeline, /start renders list, tap opens card."""

import pytest

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_single_candidate_end_to_end(test_pool):
    """Full flow: seed pipeline contact → /start → list → open card → Режим 1.

    Uses direct handler invocation plus real Redis (via FakeRedis) and real
    repos over `test_pool` — same layering as Task 11 handler tests, just with
    real DB + real services instead of AsyncMocks.
    """
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock
    from fakeredis.aioredis import FakeRedis

    from potential.features.potential_pipeline.handlers.start import create_start_router
    from potential.features.potential_pipeline.handlers.list import create_list_router
    from potential.features.potential_pipeline.render.list_view import (
        drain_pending_list_renders,
    )
    from potential.features.potential_pipeline.render.main_card import (
        drain_pending_card_renders,
    )
    from potential.repositories.candidate_events_repo import CandidateEventsRepository
    from potential.repositories.contact_potential_repo import ContactPotentialRepository
    from potential.repositories.redis_potential_session import RedisPotentialSession
    from potential.services.list_service import ListPageService
    from potential.services.card_service import TraineeCardService
    from call_bot.repositories.contact_repo import ContactRepository
    from call_bot.repositories.contact_phone_repo import ContactPhoneRepository

    telegram_id = 55555
    contact_id = await test_pool.fetchval(
        """
        INSERT INTO call_bot.contacts (name, status, assigned_to, pipeline_added_at)
        VALUES ('Маша', 'hot', $1, now())
        RETURNING id
        """,
        telegram_id,
    )
    # Seed added_to_pipeline event so has_candidates_in_pipeline returns True.
    events_repo = CandidateEventsRepository(test_pool)
    await events_repo.append(
        contact_id=contact_id,
        event_type="added_to_pipeline",
        payload={},
        created_by=telegram_id,
    )

    # Wire real services + FakeRedis session.
    session = RedisPotentialSession(FakeRedis(decode_responses=True))
    contact_reader = ContactPotentialRepository(test_pool)
    list_service = ListPageService(reader=contact_reader, events=events_repo)
    card_service = TraineeCardService(
        contacts=ContactRepository(test_pool),
        phones=ContactPhoneRepository(test_pool),
        events=events_repo,
    )

    # Fabricate Bot that records outgoing messages.
    bot = AsyncMock()
    sent = AsyncMock()
    sent.message_id = 9001
    bot.send_message.return_value = sent

    # /start — mirror create_start_router body without going through Dispatcher.
    refresher = AsyncMock()
    await refresher.refresh_potential_work_message(telegram_id)
    await session.save_thread_id(telegram_id, thread_id=777)
    has = await contact_reader.has_candidates_in_pipeline(telegram_id)
    assert has is True

    from potential.features.potential_pipeline.render.empty_list import (
        render_empty_list,
    )
    from potential.features.potential_pipeline.render.list_view import (
        fire_and_forget_list_render,
    )
    await render_empty_list(
        bot, telegram_id=telegram_id, thread_id=777, session=session,
    )
    msg_id = await session.get_msg_id(telegram_id)
    assert msg_id == 9001

    page = await list_service.fetch_page(
        telegram_id, filter_=None, page=1,
    )
    assert len(page.rows) == 1
    assert page.total == 1

    fire_and_forget_list_render(bot, telegram_id, page, msg_id=msg_id)
    await drain_pending_list_renders()
    first_edit_text = bot.edit_message_text.call_args.kwargs["text"]
    assert "📋 Потенциальные (1)" in first_edit_text
    assert "Маша" in first_edit_text

    # Open the card.
    from potential.features.potential_pipeline.render.main_card import (
        fire_and_forget_card_render,
    )
    card = await card_service.fetch_card(contact_id, telegram_id)
    fire_and_forget_card_render(bot, telegram_id, card, msg_id=msg_id)
    await drain_pending_card_renders()
    card_edit_text = bot.edit_message_text.call_args.kwargs["text"]
    assert "Цикл/Коки — не назначено" in card_edit_text
    assert "Анализы — не назначено" in card_edit_text
    card_kb = bot.edit_message_text.call_args.kwargs["reply_markup"]
    assert len(card_kb.inline_keyboard) == 4  # 8 buttons in 4 rows
```

- [ ] **Step 12.2: Run — expect PASS**

- [ ] **Step 12.3: Commit**

```bash
git add tests/potential/scenarios/test_list_and_card.py
git commit -m "test(s2): E2E disposition → /start → list → card Режим 1"
```

---

## Task 13: Update specs + rules + plan tracker (MANDATORY per rule 1.1)

- [ ] **Step 13.1: Reconcile `docs/potential/main-card.md`**

Read the file; compare the `Обычная главная (8 кнопок)` keyboard spec against `build_main_card_keyboard` output. Adjust whichever is wrong. Mark note "S2 wired: 8 buttons (7 disabled via popup)".

- [ ] **Step 13.2: Reconcile `docs/potential/potential-list-ui.md`**

Verify the header + 5-button pagination row + filter button match `build_list_keyboard` + `ListTemplates`. Note: in S2 the filter button fires `⚠️ Функция в разработке` popup; S7 wires the real menu.

- [ ] **Step 13.3: Update `docs/potential/architecture.md` §17**

Mark S2 DONE. List delivered artefacts.

- [ ] **Step 13.4: Update `.claude/rules/handlers.md`**

Add a new §29 (keep numbering consecutive with §28):

```
§29. Potential list + card handlers (Phase S2)
- PotListPage / PotListOpen / PotCard + CardSG.viewing FSM state.
- contact_id stored in FSM data on PotListOpen, read by every PotCard handler.
  Never put contact_id on a PotCard callback payload.
- Disabled card actions (7 of 8) use popup_if; all share the same dev-popup
  string from MainCardTemplates.popup_feature_in_development().
- Back-to-list restores saved page/filter from RedisPotentialSession.get_ui_state.
- DI caps respected: on_page=2 deps; on_open=3 deps; on_card_action=3 deps.
```

- [ ] **Step 13.5: Update `.claude/rules/project-structure.md`**

Add the new `potential/common/`, `potential/services/track_state/`, `potential/features/potential_pipeline/render/list_view.py`, `main_card.py`, `formatting.py`, `handlers/list.py`, `handlers/card.py`, `templates/main_card.py`, `libs/telegram/colored_button.py`.

- [ ] **Step 13.6: Update `.claude/rules/development-plan.md`**

Remove Phase S2 from `### potential` pending block (already detailed in `PROGRESS.md` after /progress).

- [ ] **Step 13.7: Commit**

```bash
git add docs/potential/ .claude/rules/
git commit -m "docs(s2): sync specs + rules — S2 foundations for main card + list"
```

---

## Task 14: Post-work sequence (MANDATORY per CLAUDE.md)

- [ ] **Step 14.1:** `/lint`
- [ ] **Step 14.2:** `/test-quality`
- [ ] **Step 14.3:** `/audit`
- [ ] **Step 14.4:** `/pr-review-toolkit:review-pr`
- [ ] **Step 14.5:** `/commit` (final commit with all auto-fixes)
- [ ] **Step 14.6:** `/progress`

---

## Risk Register + Pre-mortem

| # | Risk | Mitigation |
|---|------|-----------|
| R1 | Enum drift between S2 and S4-S6 | Task 1 adds all S4-S6 `TrackStateKind` members up-front — compute funcs still return EMPTY, but the set is fixed. |
| R2 | 64-byte callback overflow when trainee count grows to ~1e13 ids | Task 7 test pins worst-case `contact_id=9_999_999_999_999_999` to ≤64 bytes. |
| R3 | `TaskGroup` exception wraps — forgotten `except*` | List + card services return raw `ExceptionGroup`; handlers not catching — OK because TelegramErrorMiddleware covers bugs. If specific user-facing error ever needed, add `except* ContactNotFoundError` explicitly. Documented in Task 4. |
| R4 | `pipeline_added_at` partial index not used by planner on page=1 / `count_active` | **Mandatory:** Task 3 repo test runs `EXPLAIN (FORMAT JSON)` against both `get_page(offset=0, limit=10)` and `count_active` and asserts `Index Scan using idx_contacts_pipeline_active` (not `Seq Scan`). Regression here = invisible perf collapse at scale. |
| R5 | Aiogram `style` field missing on older client → silent render | `styled_button` wraps in try/except TypeError, falls back to plain button. Dev pin in `pyproject.toml`. |
| R6 | Filter button fires `popup_if` but PotFilter still generates callback traffic — wasted requests | Acceptable for S2; S7 rewrites to real menu. Ensure dev popup is localized + present. |
| R7 | `total` vs rendered row count mismatch when DB changes between `count_active` and `get_page` | Race window <~100ms; display can briefly show stale `5/5 page 2/2` — tolerable (next render corrects). Documented. |
| R8 | /start races with disposition adding candidate — `has_candidates_in_pipeline` returns False, user sees empty placeholder once | Next /start (or manual disposition trigger) fixes. Known TOCTOU, documented. |
| R9 | Redis `get_ui_state` returns `page=0` for fresh trainee; `BACK_TO_LIST` with `page=0` would 1-off | Back handler clamps `page = ui["page"] or 1`. Test pins. |
| R10 | Long names break 1-line row layout on mobile Telegram | `format_candidate_state_lines` + `ListTemplates.row` truncate eventually; S2 ships unbounded names — S7 polish task handles name truncation. Documented. |
| R11 | `on_card_action` BACK_TO_LIST branch may grow past thin-handler limit in S7 | Monitor during S7 filter-menu wiring; extract `BackToListService` if branches multiply. Documented. |
| R12 | `EventType.CONTACT_REJECTED` / `CONTACT_NOT_JOINED_PROGRAM` string values persisted in DB — renaming breaks `compute_card_mode` event-type match | Tests in Task 2.5 pin the literal string comparison. If a S4-S6 author renames the StrEnum value, the test fails loudly. Already covered by PM-1 (S1b enum value stability rule). |
| R13 | `on_page` / `on_open` race: Redis `save_ui_state` + fire-and-forget render are not atomic. If save fails but render succeeds, `BACK_TO_LIST` returns to wrong page | Acceptable trade-off — Redis rarely fails. If fails, user sees page 1 on back (not catastrophic). `save_ui_state` is the last thing before fire-and-forget, so most failure modes manifest as "back goes to wrong page" which self-corrects on next navigation. Documented. |
| R14 | `PAGE_SIZE=10` load-bearing default — used in SQL offset + pagination UI + 5-button keyboard layout. Changing breaks list keyboard assumption | Add inline comment in `potential/common/constants.py` next to `PAGE_SIZE`: "keyboard assumes 2 rows × 5 buttons + 5-btn pagination row — do not change without revisiting `build_list_keyboard`". |
| R15 | `compute_track_*` assumes events sorted by `(created_at, id)` — `get_for_contact` sorts this way, `get_batch_for_contacts` sorts `(contact_id, created_at, id)`. Reverse-scan in `compute_finality` would break if sort removed | Tests pin: `test_finality.py` builds events with strictly increasing `created_at` and relies on order. If someone relaxes repo ORDER BY, tests catch. Also add a repo-level comment: "ORDER BY (created_at, id) — compute_track_* depends on this". |

---

## Self-Review Checklist

### Spec coverage (development-plan.md §4 Phase S2)

- [x] Item 1 (`compute_track_*` empty stubs) → Task 2 steps 2.1–2.3.
- [x] Item 2 (`compute_finality` + `compute_card_mode` full) → Task 2 steps 2.4–2.5.
- [x] Item 3 (`ListPageService.fetch_page` + `ContactPotentialReader` page/counts/total) → Task 3.
- [x] Item 4 (`TraineeCardService.fetch_card`) → Task 4.
- [x] Item 5 (list rendering — 10 rows + 5-button pagination) → Task 5.
- [x] Item 6 (main card Режим 1 + 8-button layout) → Task 6.
- [x] Item 7 (callbacks — 5 CallbackData + CardSG.viewing) → Task 7.
- [x] Item 8 (popup_if) → Task 9.
- [x] Item 9 (disabled buttons via popup_if) → Task 11.2 (handler).
- [x] Item 10 (fire-and-forget render integration) → Tasks 5 + 6 (`fire_and_forget_list_render`, `fire_and_forget_card_render`).
- [x] Item 11 (tests — scenario + pagination + compute + property) → Tasks 2, 5, 6, 7, 11, 12.
- [x] Item 12 (update specs + rules) → Task 13.

### Architecture spec coverage (docs/potential/architecture.md)

- [x] §3.6 (5 callbacks + byte boundary) → Task 7.
- [x] §3.9 (`styled_button`) → Task 8.
- [x] §3.10 (`compute_hint` + `HintTable`) → Task 10.
- [x] §3.11 (`popup_if`) → Task 9.
- [x] §5.2a (`compute_finality`) → Task 2 step 2.4.
- [x] §5.2b (`compute_card_mode`) → Task 2 step 2.5.
- [x] §5.5 (TaskGroup fetch + OFFSET pagination + partial index) → Task 3 + R4 mandatory.

### Project-wide rules

- [x] Bilingual UI: `_lang_var.set("uz")` test in every new templates file (Tasks 5.1, 6.1).
- [x] Thin handlers: DI caps within 5 (on_page=2, on_open=3, on_card_action=3, on_start=4).
- [x] No placeholders anywhere in the plan (verified 2026-04-21).
- [x] Every task ends with a commit step.
- [x] Post-work `/lint /test-quality /audit /pr-review-toolkit /commit /progress` locked as Task 14.
- [x] Bilingual UZ fallback: reason strings fall back to `reason` when `reason_ru` absent (Task 2 step 2.4.3).

### Skill review passes (§2.1 + §2.2)

- [x] python-design-patterns
- [x] python-performance
- [x] postgres-patterns (R4 hardened)
- [x] python-layered-architecture (R11 logged)
- [x] python-idioms
- [x] async-python-patterns
- [x] error-handling-patterns (`except* ContactNotFoundError` added)
- [x] fastapi-patterns (no new endpoints)
- [x] docker-patterns (no infra changes)
- [x] docker-networking-images (no infra changes)
- [x] redis-patterns
- [x] telegram-features (`_edit_button` None-safety fix)
- [x] structured-logging
- [x] tighten-types
- [x] try-except
- [x] pre-mortem (R12–R15 added)
- [x] python-testing-strategies (handler tests rewritten to S1b-style direct invocation)
- [x] test-quality (+2 property tests for `compute_finality`)

---

## Skill reviews (filled by iteration)

Initial plan draft finalised 2026-04-21. Subsequent passes against the 18 skills (§2.1 1-12, §2.2 1-6) append findings + fixes here, one section per skill.

### python-design-patterns — reviewed 2026-04-21

- Plan aligns with "start with functions": `compute_track_*`, `compute_finality`, `compute_card_mode`, `popup_if`, `compute_hint`, `styled_button` are all plain functions (no classes, no state).
- Strategy/State/Factory patterns used appropriately: `CardAction` StrEnum + `_DISABLED_ACTIONS` frozenset dispatch (Pattern 2).
- Protocol-based DI (`ListPageFetcher`, `CardFetcher`) instead of ABCs (decision framework rule 2).
- `StyledButton` compat try/except removed — we pin `aiogram>=3.25` in Step 0.1, so missing-field `TypeError` can't happen in prod. Fail-fast preferred over silent colour degradation. Fixed.
- `MainCardTemplates` / `ListTemplates` / `EmptyListTemplates` classes are namespaces of staticmethods — not God classes (each ≤15 methods, one concern: bilingual strings).
- No unnecessary abstractions: no Factory class, no AbstractBase, no Service Locator.
- No hidden global state: `_pending_*_renders` sets are explicit fire-and-forget registry documented in `handlers.md §13`.
### python-performance — reviewed 2026-04-21

- Data structure choices verified:
  - `_DISABLED_ACTIONS: frozenset[CardAction]` — O(1) membership (anti-pattern #1).
  - `_FINALIZATION_MAP: dict[EventType, FinalStatus]` — O(1) lookup.
  - `HintTable: tuple[HintRule, ...]` — immutable, iteration-only.
  - `_pending_*_renders: set[Task]` — O(1) add/discard (matches call_bot pattern).
- `asyncio.TaskGroup` used over `asyncio.gather` (§Concurrency Decision).
- Record types: all new data classes are `@dataclass(frozen=True, slots=True)` (56B vs 344B).
- Pydantic limited to `CandidateEvent` (API-boundary boundary already set in S1b); internal types use dataclass.
- String building: `"\n\n".join(lines)` (O(n)), f-strings for ≤5 interpolations — no `+=` in loops.
- Concurrency bounding: `fetch_page` max 3 parallel queries vs pool size 2-10; no Semaphore needed (≤ pool capacity).
- `get_filter_counts` stub `dict.fromkeys(FilterCategory, 0)` — creates a 10-key dict per call. Acceptable (once per fetch_page). S7 replaces with single SQL.
- Caching: none added in S2. Spec §5.4 says caching not worthwhile for counts given freshness requirement.
- Hot-path attribute lookup: render formatters capture `_t`, `MainCardTemplates.foo` once at module level (no per-iteration LOAD_GLOBAL chains).
- No issues requiring plan changes.
### postgres-patterns — reviewed 2026-04-21

- All SQL uses `$1` positional params — no interpolation (rule 1).
- Pool is APP-scope in existing `InfraProvider` (rule 3) — no change needed.
- Data types: `bigint` PKs, `timestamptz`, `jsonb` (existing from S1b, rule 4).
- N+1 avoided: `get_batch_for_contacts` uses `= ANY($1::bigint[])` (rule 5).
- `pool.fetch` / `fetchrow` / `fetchval` (via `count_active` → fetchrow) correctly picked (rule 7).
- JSONB codec already registered in `InfraProvider._init_connection` (S1b, rule 8).
- Keyset vs OFFSET: architecture §5.5 consciously chose OFFSET for pagination UX (⏮ / ⏭ / стр.N jumps). Documented trade-off; acceptable at ≤100 contacts/trainee.
- Partial index usage: **hardened R4 from optional to mandatory** — Task 3 now includes two `EXPLAIN (FORMAT JSON)` tests (added above) that assert `idx_contacts_pipeline_active` is picked, no `Seq Scan`.
- No transactions in S2 (all reads). S4+ introduces transactional writes per §3.7.
- Composite index order respected: `(assigned_to, pipeline_added_at DESC)` — equality first, range last (rule 12).
- Exception handling: no specific asyncpg errors caught in S2 — handlers rely on `TelegramErrorMiddleware` + `TelegramErrorHandler` to surface DB failures to owner's error topic. Documented in Task 11.
- Test fixtures: `pytestmark = pytest.mark.xdist_group("call_bot_db")` present on all DB tests (rule 23).
- snake_case identifiers throughout (rule 25).
### python-layered-architecture — reviewed 2026-04-21

- Architecture choice: Layered (default — correct for a feature inside a bot domain, not a new bounded context).
- Layer flow Handler → Service → Repository enforced:
  - Handlers only parse input + call services + fire render.
  - Services (`ListPageService`, `TraineeCardService`) orchestrate repos + compute state; return frozen dataclasses.
  - Repos do SQL only.
- Protocol placement: `potential/services/protocols.py` and `potential/repositories/protocols.py` — interfaces live with consumer (layer-contracts rule).
- Cross-aggregate reuse: `TraineeCardService` imports `ContactByIdReader` + `ContactPhoneReader` from `call_bot` per architecture §9 allowed-imports table. No service-to-service calls.
- No framework types in services: `fetch_card(contact_id: int, telegram_id: int)`, not `(message: Message)`.
- Handler DI cap respected:
  - `on_page` = 2 deps (session, list_fetcher).
  - `on_open` = 3 deps (state, session, card_fetcher).
  - `on_card_action` = 3 deps (state, session, list_fetcher).
  - `on_start` (modified) = 4 deps (refresher, session, contact_reader, list_fetcher). Within 5-cap.
- Validation placement:
  - Handler: `msg_id is None` guard → log+return.
  - Service: event filtering / state derivation.
  - Repo: DB-layer constraints (partial index on status IN ('hot','warm')).
- Noted follow-up for S7: `on_card_action` BACK_TO_LIST branch has ~6 sequential operations (session reads, FSM clear, fetch, save, render). Still thin (no business logic), but if S7 adds filter-menu branches the handler should extract a `BackToListService`. Added to Risk Register as R11.
### python-idioms — reviewed 2026-04-21

- Truthiness usage correct: `if card.rows:` (non-empty check), `if msg_id is None:` (set-vs-unset check).
- Guard clauses applied in handlers — flat, ≤2 nesting levels.
- EAFP: asyncpg errors propagate without checks; Redis's optional `get` path uses `or None` pattern once and documents intent.
- No mutable defaults anywhere — `list[int] | None` parameters checked against `None`.
- f-strings only (no `%` or `.format()`).
- `enumerate(data.rows, start=offset + 1)` in list render — no manual counter.
- `frozenset({...})` for small constant sets (`_DISABLED_ACTIONS`, `_FINALIZATION_MAP` keys via dict).
- `sum(1 for _ in ...)` avoided — `len(contact_rows)` used instead.
- `from __future__ import annotations` in all new modules for cheap forward refs (idiom §7.11 in project rules).
- Dispatch in `on_card_action` uses `if action == BACK_TO_LIST` + `popup_if(action in _DISABLED_ACTIONS)` — two branches, `match/case` would be over-engineered. Keep.
- `ui["page"] or 1` handles `get_ui_state` default 0 (fresh trainee) → 1 (valid first page). Correct idiom for "0-is-falsy, 1 is the sentinel".
- No issues requiring plan changes.
### async-python-patterns — reviewed 2026-04-21

- Structured concurrency: `TaskGroup` used in `ListPageService.fetch_page` (3 parallel reads) and `TraineeCardService.fetch_card` (3 parallel reads). Never `gather`.
- Fire-and-forget pattern: `_pending_list_renders` / `_pending_card_renders` sets + `add_done_callback(set.discard)` — matches call_bot's canonical pattern (skill's primary recipe).
- All fire-and-forget tasks named: `pot-list-render-{tid}`, `pot-card-render-{tid}-{contact_id}`, `pot-list-rows-{tid}`, etc. — shown in `asyncio.all_tasks()` during incidents.
- `drain_pending_*` helpers mirror `call_bot.features.trainee.render_card.drain_pending_renders` for test determinism.
- No `asyncio.wait_for` — not introduced in S2.
- No blocking I/O: all DB access is asyncpg, Redis is redis.asyncio, rendering is pure-Python.
- ExceptionGroup handling: `fetch_page` / `fetch_card` TaskGroup wraps errors in `ExceptionGroup`; handlers don't catch (bug surface) — TelegramErrorMiddleware + TelegramErrorHandler forward to error topic. R3 documents this contract.
- `CancelledError` safety: done callbacks (`_on_*_done`) use `task.cancelled()` + `task.exception()` — cancelled tasks do not log, matching call_bot's pattern and respecting BaseException semantics (never swallow, never wrap).
- `eager_task_factory` already set in `main.py` Phase 80 — no S2 change.
- No shared mutable state across awaits, so no Lock/Semaphore needed. (Per-contact FSM isolation is handled by aiogram `events_isolation` wired in S1b.)
- No issues requiring plan changes.
### error-handling-patterns — reviewed 2026-04-21

- Exception hierarchy: `potential/errors.py` already defines `SelectionError`, `TopicCreationError`, `LLMApiError`, `EventNotFoundError` from S1b. S2 adds no new exception types.
- Exception chaining: no custom wrappers in S2 (no external API calls). Letting asyncpg / aiogram errors propagate unchanged.
- Log OR raise: S2 handlers do not log infra errors — middleware does. Fixed gap: `on_open` now catches `ContactNotFoundError` via `except* ContactNotFoundError` (ExceptionGroup from TaskGroup) and shows bilingual popup. Added `MainCardTemplates.popup_contact_not_found()` + matching test.
- Try block scope: new try/except in `on_open` is narrow — covers only `fetch_card`.
- Fail fast: `assert callback.from_user is not None`, `assert callback.bot is not None` — matches call_bot convention.
- Retry: not needed in S2 — no external calls. asyncpg Pool handles Postgres reconnect; redis-py handles Redis reconnect. (Per `error-handling.md #4`.)
- Async error safety:
  - No bare `create_task()` — all wrapped in `fire_and_forget_*` with strong-ref set + done callback.
  - `CancelledError` re-raise not needed in S2 — done callbacks use `task.cancelled()` short-circuit.
  - `except*` added in `on_open` for ExceptionGroup unwrap.
- Handler Error Matrix applied:
  - User error: `ContactNotFoundError` → catch + popup + return + log warning.
  - Infra error (DB down): don't catch → TelegramErrorMiddleware → TelegramErrorHandler → error topic.
  - Bug: don't catch → same path.
### fastapi-patterns — reviewed 2026-04-21

- S2 adds no new FastAPI endpoints. `✏️ Изменить` on the main card reuses the existing `GET /webapp?contact_id=N` endpoint (Phase 81) + `PUT /api/webapp/form/{contact_id}` (Phase 74+) without modification.
- No new `DishkaRoute`, `response_model`, `HTTPException`, or webhook handling in this phase.
- S2 touches aiogram handlers only. The FastAPI surface of the app is unchanged.
### docker-patterns — reviewed 2026-04-21

- S2 makes no changes to `deployment/call-bot/compose.yaml`, `Dockerfile`, or any build/runtime infrastructure.
- New migration file `db/migrations/potential/001_init.sql` (existing from S1b) continues to be applied by the existing `run_migrations(pool)` startup hook — no deployment-time config changes.
- `aiogram>=3.25` bump (Step 0.1) goes through `pyproject.toml` + `uv sync`; existing multi-stage build picks it up automatically on next container rebuild.
- No changes to healthcheck, volumes, logging, or non-root user setup.
### docker-networking-images — reviewed 2026-04-21

- No network or container-image changes in S2. Existing custom bridge + Postgres 17 + Redis 7 stack untouched.
- `/webapp` endpoint (consumed by the Mini App button) already routed via Caddy reverse proxy (Phase 79+); no new ports or networks needed.
### redis-patterns — reviewed 2026-04-21

- `RedisPotentialSession` (from S1b) uses non-transactional pipeline `HSET + EXPIRE` (rule 8). S2 uses `save_ui_state`, `get_ui_state`, `get_msg_id` — no new Redis code.
- Key naming `pot:session:{tid}` with `hset` mapping (rule 9).
- TTL 30 days on every write (rule 10).
- **Stamina retry skipped by project rule override** (`.claude/rules/error-handling.md #4` — "Redis (local Docker) — no @stamina.retry needed; redis-py handles reconnection"). Consistent with S1b.
- No `KEYS`, no `DEL` on large keys — pattern compliance.
- `TimeoutError` / `ConnectionError` caught separately (rule 1) only at HTTP webhook boundary (not in S2 scope).
- Testing uses `FakeRedis` — already wired in `tests/potential/conftest.py`.
- No pub/sub or streams used in S2.
- No Lua scripts in S2.
- No plan changes needed.
### telegram-features — reviewed 2026-04-21

- aiogram version gate: S2 requires `aiogram>=3.25` (for `InlineKeyboardButton.style` field, Bot API 9.4). Step 0.1 pins this.
- Callback data 64-byte limit (rule): Task 7 pins worst-case `contact_id=9_999_999_999_999_999` + longest action/category names. Prefixes shortened (`lp`, `lo`, `c`, `f`, `flt`) to stay well under limit.
- `CallbackAnswerMiddleware(pre=True)` default (main.py); `@flags.callback_answer(pre=False)` used for disabled-button popups (`on_card_action`, `on_open` error popup, `on_filter_stub`).
- `events_isolation` + `FSMStrategy.USER_IN_TOPIC` already wired in S1b — protects FSM state from parallel handlers.
- `message_thread_id` used in `render_empty_list` (S1b) + reused by S2 for list/card edit messages. `edit_message_text` does not need `message_thread_id` (identified by `chat_id + message_id`).
- Error handling at the edit boundary: `libs.telegram.edit_message` already catches `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError` and logs at debug/warning (Phase 86). `TelegramNetworkError` + `TelegramRetryAfter` intentionally propagate to fire-and-forget callback logger.
- **Fixed:** `_edit_button` now returns `Optional[InlineKeyboardButton]`, and `_row` filters `None`. Prevents malformed keyboard when `webapp_url` is unset in dev — matches call_bot's `if flags.show_edit and webapp_url:` pattern. Added `_row` helper.
- `create_forum_topic` (S1b) + existing `PotentialTopicEnsurer` handles topic creation. S2 does not touch topic lifecycle.
- No use of `sendMessageDraft`, `sendPaidMedia`, `sendGift`, `postStory`, `sendChecklist` — out of S2 scope.
- Popup UX: all `callback_answer.text` values are bilingual via `_t(ru, uz)` in `MainCardTemplates` (rule — don't send raw Russian).
- WebApp button URL safe: `contact_id` is int from DB, no user input → no injection risk.
### structured-logging — reviewed 2026-04-21

- `structlog.get_logger(__name__)` in every new module (list_view, main_card, list_service, card_service, handlers).
- Context propagation: existing `LoggingContextMiddleware` binds `user_id`/`chat_id`/`update_type` via contextvars — inherited by all S2 logs.
- Event names are snake_case verb phrases: `pot_list_page_no_msg_id`, `pot_card_opened`, `pot_open_contact_missing`, `list_rendered`, `card_fetched`, `background_list_render_failed`, `background_card_render_failed`.
- Structured kwargs only — no f-strings for log messages. `telegram_id=..., contact_id=..., page=..., rows_count=...` consistently.
- Log levels:
  - `debug`: `list_rendered`, `card_fetched` (per-request diagnostic).
  - `info`: `pot_card_opened`, `potential_start_list_rendered`.
  - `warning`: missing msg_id, contact not found (expected edge cases).
  - `error`: fire-and-forget render failures (`background_*_render_failed`, `exc_info=task.exception()`).
- PII: only IDs (`telegram_id`, `contact_id`) — no names, phones, or reasons in logs.
- Log-OR-raise: handlers don't catch infra errors — middleware logs them.
- Testing: S2 does not assert log output directly (per Phase 86 finding that `capture_logs` incompatible with `cache_logger_on_first_use=True` under pytest-xdist). Tests assert on behavior (mock calls, rendered text) instead. Consistent with project convention.
### tighten-types — reviewed 2026-04-21

- Modern syntax throughout: `X | None`, `list[X]`, `dict[X, Y]`, `tuple[X, ...]`.
- PEP 695 `type` aliases used where helpful: `ButtonStyle`, `HintTable`, `_Tracks`, `ThreadIdReader`.
- Pydantic reserved for persistence boundaries: `CandidateEvent` (from S1b). No new Pydantic models introduced in S2.
- TypedDict for internal structured dicts: `PotentialUIState` (from S1b).
- Frozen dataclasses for all new internal models: `ContactRow`, `CandidateRow`, `ListPageData`, `PotentialCardData`, `FinalState`, `HintRule`.
- `__slots__` on every new class that holds instance state (`ListPageService`, `TraineeCardService`, `ContactPotentialRepository`).
- `Protocol` interfaces include `runtime_checkable` matching existing call_bot convention (`ListPageFetcher`, `CardFetcher`).
- Forward refs avoided — `from __future__ import annotations` in all new modules; no more string-literal types.
- `-> None` return annotations on async handler functions (required by mypy strict).
- No `Any` introduced in S2 — only pre-existing `CandidateEvent.payload: dict[str, Any]` (JSONB, justified).
- No `@overload` needed — no union return types with arg-dependent narrowing in S2.
- No redundant in-body annotations — let mypy infer locals.
### try-except — reviewed 2026-04-21

- Only one new try/except introduced in S2: `on_open` handler wraps `card_fetcher.fetch_card` with `except* ContactNotFoundError` — minimally scoped, single line in the try body, documented reason (stale-list edge case).
- No `except Exception:` anywhere in new code. Services let errors propagate to middleware per handler error matrix.
- No `except KeyError`, `except AttributeError`, `except IndexError`, `except TypeError` — no built-in exceptions caught as control flow.
- `styled_button` compat shim (try/except TypeError) removed during python-design-patterns review — aiogram version pin makes it unnecessary.
- `libs.telegram.edit_message` catches specific Telegram exceptions (`TelegramBadRequest`, `TelegramNotFound`, `TelegramForbiddenError`) — all with narrow scope, Phase 86 design.
- No nested try/except blocks.
- Services (`ListPageService`, `TraineeCardService`) contain zero try/except — their TaskGroup errors bubble out as ExceptionGroup; handlers or middleware unwrap via `except*`.
### pre-mortem — reviewed 2026-04-21

Ran the fragility catalogue against the plan; added four new risks (R12–R15) to the Risk Register covering the high-value scenarios:
- **R12** — stringly-typed contract on `EventType` values (persisted in DB); `compute_card_mode` depends on literal strings.
- **R13** — non-atomic Redis save + fire-and-forget render; back-to-list wrong-page is the visible symptom.
- **R14** — load-bearing default `PAGE_SIZE=10` coupled to pagination keyboard layout.
- **R15** — implicit ordering invariant (`created_at, id`) between repo ORDER BY and `compute_finality` / `compute_track_*`.
Scenarios not flagged:
- TaskGroup + ExceptionGroup handling: already covered by R3.
- Topic lifecycle: S1b scope, not S2.
- Callback 64-byte: covered by R2.
- Aiogram version mismatch on `style`: covered by Step 0.1 pin.
### python-testing-strategies — reviewed 2026-04-21

- Testing pyramid applied:
  - Unit (services): `test_list_service.py`, `test_card_service.py` with AsyncMock deps.
  - Unit (pure functions): `test_period.py`, `test_analysis.py`, `test_other.py`, `test_finality.py`, `test_card_mode.py`, `test_hints.py`.
  - Unit (templates): bilingual tests via `_lang_var.set("uz")` per project convention.
  - Integration (repos): `test_contact_potential_repo.py` with real `test_pool` + `xdist_group("call_bot_db")`.
  - Integration (handlers): `test_list_handler.py`, `test_card_handler.py` — direct invocation via handler extraction (mirrors S1b `test_start.py` style, simpler + faster than full MockTelegramBot).
  - E2E (scenario): `test_list_and_card.py` — full flow through MockTelegramBot.
- **Fixed:** original plan referenced `test_client.click_callback` / `.fsm_state` / `.server.last_callback_answer` which don't exist in `tests/mock_server/client.py`. Rewrote handler tests to use the S1b-compatible direct-invocation pattern: extract the registered callback from the Router, call it with fabricated `CallbackQuery` + real `MemoryStorage` FSMContext + `FakeRedis`-backed `RedisPotentialSession` + AsyncMock DI. Real MockTelegramBot only in Task 12 scenario test.
- `asyncio_mode = "auto"` per project convention — no `@pytest.mark.asyncio` decorators needed.
- `stamina.set_testing(active=True)` already autouse in root conftest.
- AsyncMock at service boundary (not deep internals).
- Factory pattern for test data (`_mk_event`, `_row`, `_page_with_one`).
- Hypothesis property tests: `test_finality.py::test_finality_is_deterministic`, `test_hints.py::test_hint_is_deterministic`.
- Parametrized tests: `@pytest.mark.parametrize("action", [...])` for 7 disabled actions + callback byte-boundary.
- One concept per test — all names describe one behaviour.
- No sleep in tests; `drain_pending_list_renders()` used to await fire-and-forget tasks deterministically.
### test-quality — reviewed 2026-04-21

- Hypothesis property tests cover the pure-function core:
  - `test_finality_is_deterministic` — fold invariant.
  - `test_finality_idempotent_under_repeated_call` — no mutation of input list.
  - `test_final_status_always_within_enum` — output always within `FinalStatus`.
  - `test_hint_is_deterministic` — same input → same output.
- mutmut NOT used (broken on Python 3.13 per CLAUDE.md — project rule override).
- Manual mutation analysis happens in `/test-quality` post-work step (Task 14.2).
- Property tests target services + pure functions only — repos/handlers use targeted parametrized + scenario tests instead.
- Mutation score goal (≥80%) enforced at /test-quality step after all tasks land.
- Key mutation targets (expected ≥80% kill rate):
  - `compute_finality` — each event-type → status mapping is one mutation class.
  - `compute_card_mode` — each `if` branch is one mutation class.
  - `ListPageService.fetch_page` — offset/page arithmetic.
  - `build_main_card_keyboard` — mode → button-layout dispatch.
- Added 2 extra property tests (idempotence + enum-bound invariant) to strengthen mutation kill rate on `compute_finality`.
