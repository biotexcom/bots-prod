# Потенциальные: список = карточка (единый источник состояния трека B) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: this project runs Execute in a FRESH `/clear`ed
> session via `superpowers:executing-plans` (per `CLAUDE.md` cycle). **Subagents are FORBIDDEN in
> Execute** (project rule). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Потенциальные list must render each row's `↳` active-stage line and priority group from
the SAME four per-stage track-B states the card already uses (`AnalysesState`, `Doctor1stState`,
`Doctor2ndState`, `TreatmentState`) — killing the «врач2 не выигрывает строку / пустая строка /
сломанный порядок» bug — then DELETE the lossy monolith (`compute_track_b` / `AnalysisTrackState`)
entirely and route every potential render icon through one registry.

**Architecture:** Two-level unification (design §4). **Level 1 — single STATE:** list + card both read
the four per-stage boxes; the monolith is removed. **Level 2 — single VIEW:** one module owns the
«active stage → icon + date» mapping (§4.1) and one module owns the icon registry; card, list, idle,
and drift-lock tests all pull from them. Migration is **additive-then-subtractive**: per-stage fields
are added to `CandidateRow` alongside `track_b`, every list reader is switched one at a time (each
independently green), then `track_b` and the monolith are deleted, then tests migrate, then the icon
sweep, then spec sync.

**Tech Stack:** Python 3.13, frozen dataclasses, pure functions (no I/O), pytest-asyncio (auto mode),
event-sourced folds. No DB / schema / migration / async / logging changes (design §5).

---

## Read before executing — skill audit trail (MANDATORY per `.claude/rules/development-plan.md`)

Skills READ in main context during planning (Read tool, no subagents):
- `python-layered-architecture` — **read**: phase moves rendering logic between pure-function modules
  (`services/track_state/*`, `render/*`); confirmed direction stays handler→service→pure-fn, no upward
  imports, models hold no logic. New modules (`render/action_icon.py`, `render/track_b_stage_view.py`)
  are presentation-layer pure functions, correct placement.
- `python-design-patterns` — **read**: the icon registry is an `Enum` (not a class hierarchy); the
  stage→line mapping is a dict-dispatch / pure function (rule «start with functions»); `copy.replace`
  for immutable row updates already used. No new abstraction beyond what 3 concrete call-sites justify
  (rule-of-three: card + list + idle).
- `python-testing-strategies` — **read**: per-stage folds are unit-tested (pure functions, no mocks);
  list assembly is service-level (real folds, factory rows); drift-locks are source-grep tests. AAA,
  one-concept-per-test, `make_*` factory fixtures.
- `test-quality` — **read**: regression cases pinned on real dev ids (Камola/Юлдуз/Азиза/Раъно/Саида);
  drift-lock invariant (icon == group icon, no empty active row) is a property over the row set;
  substage-map equivalence is the mutation-sensitive part — pinned with parametrized boundary tests.

Skills SKIPPED with proof:
- `postgres-patterns` / `db-audit` — **skip**: design §5 + Appendix C — zero schema/SQL/migration
  changes; this is pure computation-over-events + render. No repository or query touched.
- `async-python-patterns` — **skip**: all touched functions are synchronous pure folds/renderers;
  no new tasks, gather, cancellation, or fire-and-forget (the one F&F render wrapper in `list_view.py`
  is untouched).
- `structured-logging` — **skip**: design §5 — no new user flows/handlers, no new `*_started`/
  `*_completed` events; central `BehaviourLogMiddleware` + business events untouched.
- `telegram-features` / `fastapi-patterns` / `redis-patterns` / `docker-*` / `error-handling-patterns`
  — **skip**: no handlers' Telegram surface, no API routes, no Redis keys, no containers, no new
  except/retry paths added (the 4 flow-file edits only repoint a field read; their existing
  `if prev is None` guards and error matrix are unchanged).

---

## File structure map

**New files (3):**
- `potential/features/potential_pipeline/render/action_icon.py` — `ActionIcon(Enum)`, the ONE registry
  of all 9 potential-domain action icons (Level-2 registry, design §4.4).
- `potential/features/potential_pipeline/render/track_b_stage_view.py` — track-B «active stage → icon +
  date» map (§4.1) + shared active-line builders (Level-2 view). Pulls icons from `ActionIcon`.
- `tests/potential/features/potential_pipeline/render/test_no_hardcoded_action_icons.py` — drift-lock:
  no icon literal anywhere in potential render code except `action_icon.py` (+ narrow whitelist).
- `tests/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py` —
  drift-lock: `↳` icon == canonical `priority_group` icon; no active row is empty.

**Modified — core (Level 1, the bug fix):**
- `potential/models/treatment_state.py` — add `scheduled_event_id: int | None` (snap last card↔monolith link).
- `potential/services/track_state/compute_treatment.py` — populate `scheduled_event_id`.
- `potential/services/track_state/fold.py` — `FoldedStates` carries the 4 per-stage boxes; drop `track_b`.
- `potential/services/card_service.py` — read per-stage boxes from `fold` (DRY), stop folding them itself.
- `potential/models/list_page.py` — `CandidateRow` carries 4 per-stage boxes; drop `track_b`.
- `potential/models/card_data.py` — `PotentialCardData` drops `track_b`.
- `potential/services/list_service.py` + `potential/services/filter_counts_service.py` — build the 4
  per-stage fields into `CandidateRow`; drop `track_b`.
- `potential/services/track_state/priority.py` — read per-stage kinds.
- `potential/services/track_state/sort_key.py` — read per-stage dates/sub-groups.
- `potential/services/track_state/filter_predicates.py` — per-stage; sub-filter by priority winner.
- `potential/features/potential_pipeline/render/formatting.py` — B line from the per-stage winner.
- `potential/features/potential_pipeline/render/idle_line.py` — closed candidates from per-stage boxes.
- `potential/features/potential_pipeline/render/list_view.py` — empty-line idle fallback.
- `potential/services/track_state/card_mode.py` — drop the unused `track_b` tuple slot.
- `potential/features/potential_pipeline/render/main_card.py` — drop `AnalysisTrackState` from a union type.
- 4 flow files — repoint `card.track_b.*_event_id` to per-stage fields.

**Deleted — monolith (after all readers switched):**
- `compute_track_b` function in `potential/services/track_state/analysis.py` (KEEP `parse_iso_date` +
  other helpers — they're imported by the per-stage computes).
- `AnalysisTrackState` + `AnalysisSubstage` in `potential/models/track_state.py`.
- `potential/features/potential_pipeline/render/track_b_list_line.py` (whole file).
- `potential/features/potential_pipeline/render/track_b_line.py` (whole file — dead card builder).
- `compute_track_b` export in `potential/services/track_state/__init__.py`.

**Modified — icon sweep (Level 2, ~28 render files):** every `potential/.../render/*.py` + a few
handler files holding icon literals → `ActionIcon.*.value`.

**Spec sync (FINAL task):** `docs/potential/system/list.md`, `docs/potential/list.md`.

---

## Test scope

Run after every task: `pytest tests/potential/ -q` (this phase is potential-only; ~part of the 15s suite).
Full gate before handoff: `pytest tests/call_bot/ tests/libs/ tests/potential/`.

---

## ⚠️ Three things that are easy to get wrong (read before starting)

1. **Active врач2 date = `Doctor2ndState.scheduled_date`, NOT `donor_verdict_at`** (design §4.1).
   `donor_verdict_at`/`closed_at` are CLOSED-stage dates (for the 💤 idle line). Taking
   `donor_verdict_at` for the active row reproduces the empty-row bug (it is `None` until closed).
2. **Sub-filter by the priority winner** (design §4.2 п.6): one contact = exactly ONE sub-filter, chosen
   by `group_for_track`'s winning B stage. This intentionally CHANGES sub-filter counts (Раъно leaves
   DOCTOR, Камola moves DOCTOR→DONOR — Appendix C п.6). That is the fix, not a regression.
3. **Icon sweep `🥼` ⊂ `🥼🥼`** (design §4.4): NEVER blind-`replace("🥼", …)` — it corrupts врач2.
   Replace the 2-glyph `🥼🥼` FIRST, then the remaining single `🥼`, per file, by hand. Composite button
   labels (`🌙💊`, `🧪🥼🤒`) are assembled from the registry, not treated as single icons.

---

## GROUP A — Foundation: add per-stage boxes to the row (dual-populated, nothing removed yet)

### Task A1: `TreatmentState.scheduled_event_id` (snap the last card↔monolith link)

**Files:**
- Modify: `potential/models/treatment_state.py`
- Modify: `potential/services/track_state/compute_treatment.py`
- Test: `tests/potential/services/track_state/test_compute_treatment.py` (add cases; create file if absent)

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/track_state/test_compute_treatment.py
from datetime import date, datetime, timezone

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode, TrackBStageKind
from potential.services.track_state.compute_treatment import compute_treatment


def _ev(eid, etype, payload, *, day=1):
    return CandidateEvent(
        id=eid,
        contact_id=1,
        event_type=etype,
        payload=payload,
        created_at=datetime(2026, 6, day, tzinfo=timezone.utc),
        created_by=1,
    )


def test_treatment_scheduled_event_id_set_on_schedule():
    events = [
        _ev(10, EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-20"}),
    ]
    state = compute_treatment(events, now=date(2026, 6, 5))
    assert state.kind == TrackBStageKind.ACTIVE
    assert state.scheduled_event_id == 10


def test_treatment_scheduled_event_id_survives_extension():
    events = [
        _ev(10, EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-20"}),
        _ev(11, EventType.ACTION_EXTENDED,
            {"previous_event_id": 10, "new_end_date": "2026-06-25"}, day=2),
    ]
    state = compute_treatment(events, now=date(2026, 6, 5))
    assert state.scheduled_event_id == 10  # the ORIGINAL schedule id, mirrors monolith treatment_event_id
    assert state.extension_count == 1
```

- [ ] **Step 2: Run — expect FAIL** (`AttributeError: 'TreatmentState' object has no attribute 'scheduled_event_id'`)

Run: `pytest tests/potential/services/track_state/test_compute_treatment.py -q`

- [ ] **Step 3: Add the field**

In `potential/models/treatment_state.py`, add after `extension_count`:

```python
    scheduled_event_id: int | None = None
```

- [ ] **Step 4: Populate it in `compute_treatment`**

In `potential/services/track_state/compute_treatment.py`:
- In the `ACTION_SCHEDULED`/`kind == "treatment"` branch, add `scheduled_event_id=ev.id,` to the
  `TreatmentState(...)` constructor (alongside `kind=...`, `treatment_end_date=...`).
- In the `ACTION_EXTENDED` branch, add `scheduled_event_id=state.scheduled_event_id,` to the
  `TreatmentState(...)` constructor so it survives extensions (mirrors `treatment_event_id` which is
  the original schedule id — the local `treatment_event_id` var already tracks this; the field just
  exposes it).

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/potential/services/track_state/test_compute_treatment.py -q`

- [ ] **Step 6: Repoint the 4 card flow reads (last `card.track_b.*` consumers)**

These already have siblings on per-stage fields (e.g. `card.doctor_1st.scheduled_event_id`). Change:
- `handlers/track_b/treatment_cancel_flow.py:119`: `card.track_b.treatment_event_id` → `card.treatment.scheduled_event_id`
- `handlers/track_b/treatment_prolong_flow.py:213`: `card.track_b.treatment_event_id` → `card.treatment.scheduled_event_id`
- `handlers/track_b/analyses_cancel_flow.py:118`: `card.track_b.appointment_event_id` → `card.analyses.appointment_event_id`
- `handlers/track_b/analyses_reschedule_flow.py:202`: `card.track_b.appointment_event_id` → `card.analyses.appointment_event_id`

Run the existing flow tests (they assert `previous_event_id` in the written event):
`pytest tests/potential/ -q -k "treatment_cancel or treatment_prolong or analyses_cancel or analyses_reschedule"`
Expected: PASS (the per-stage ids are identical to the monolith ids).

- [ ] **Step 7: Commit**

```bash
git add potential/models/treatment_state.py potential/services/track_state/compute_treatment.py \
        potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py \
        potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py \
        potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py \
        potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_flow.py \
        tests/potential/services/track_state/test_compute_treatment.py
git commit -m "feat(potential): add TreatmentState.scheduled_event_id; snap last card↔monolith flow reads"
```

---

### Task A2: `fold_card_states` returns the 4 per-stage boxes (card_service consumes them)

**Files:**
- Modify: `potential/services/track_state/fold.py`
- Modify: `potential/services/card_service.py`
- Test: `tests/potential/services/track_state/test_fold.py` (add cases; create if absent)

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/track_state/test_fold.py
from datetime import date, datetime, timezone

from potential.models.candidate_event import CandidateEvent
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import EventType, TrackBStageKind
from potential.services.track_state.fold import fold_card_states


def _ev(eid, etype, payload):
    return CandidateEvent(
        id=eid, contact_id=1, event_type=etype, payload=payload,
        created_at=datetime(2026, 5, 18, tzinfo=timezone.utc), created_by=1,
    )


def test_fold_exposes_per_stage_doctor_2nd():
    events = [_ev(669, EventType.ACTION_SCHEDULED,
                  {"kind": "doctor_2nd", "scheduled_date": "2026-05-18"})]
    f = fold_card_states(events, now=date(2026, 6, 5), program_type="surrogate_donor")
    assert isinstance(f.doctor_2nd, Doctor2ndState)
    assert f.doctor_2nd.kind == TrackBStageKind.ACTIVE
    assert f.doctor_2nd.scheduled_date == date(2026, 5, 18)
    # per-stage boxes are present for analyses/doctor_1st/treatment too
    assert f.analyses is not None and f.doctor_1st is not None and f.treatment is not None
```

- [ ] **Step 2: Run — expect FAIL** (`AttributeError: 'FoldedStates' object has no attribute 'doctor_2nd'`)

- [ ] **Step 3: Extend `FoldedStates` + `fold_card_states`**

In `potential/services/track_state/fold.py`:
- Add imports:
  ```python
  from potential.models.analyses_state import AnalysesState
  from potential.models.doctor_1st_state import Doctor1stState
  from potential.models.doctor_2nd_state import Doctor2ndState
  from potential.models.treatment_state import TreatmentState
  from potential.services.track_state.compute_analyses import compute_analyses
  from potential.services.track_state.compute_doctor_1st import compute_doctor_1st
  from potential.services.track_state.compute_doctor_2nd import compute_doctor_2nd
  from potential.services.track_state.compute_treatment import compute_treatment
  ```
- Add four fields to `FoldedStates` (keep `track_b` for now — additive):
  ```python
      analyses: AnalysesState
      doctor_1st: Doctor1stState
      doctor_2nd: Doctor2ndState
      treatment: TreatmentState
  ```
- In `fold_card_states`, after computing `track_b`, add:
  ```python
      analyses = compute_analyses(events, now=now)
      doctor_1st = compute_doctor_1st(events, now=now)
      doctor_2nd = compute_doctor_2nd(events, now=now, program_type=program_type)
      treatment = compute_treatment(events, now=now)
  ```
  and pass them into the returned `FoldedStates(...)`.

> Note: `compute_card_mode` still receives `(period, coke, track_b, track_c)` — leave that call
> unchanged in this task (the `track_b` slot is removed in Task D2).

- [ ] **Step 4: Card service consumes the folded per-stage boxes (DRY)**

In `potential/services/card_service.py::fetch_card`, delete the four local
`analyses = compute_analyses(...)` … `doctor_2nd = compute_doctor_2nd(...)` lines and the now-unused
imports, and build `PotentialCardData` from `f.analyses`/`f.doctor_1st`/`f.doctor_2nd`/`f.treatment`:

```python
        return PotentialCardData(
            contact=contact,
            phones=phones_task.result(),
            events=events,
            period=f.period,
            coke=f.coke,
            track_b=f.track_b,
            analyses=f.analyses,
            treatment=f.treatment,
            doctor_1st=f.doctor_1st,
            doctor_2nd=f.doctor_2nd,
            track_c=f.track_c,
            track_d=f.track_d,
            final=f.final,
            mode=f.mode,
            finale_preconditions=finale_preconditions,
        )
```

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/potential/services/ -q`
Expected: PASS (card output identical — same `compute_*` results, now folded once).

- [ ] **Step 6: Commit**

```bash
git add potential/services/track_state/fold.py potential/services/card_service.py \
        tests/potential/services/track_state/test_fold.py
git commit -m "feat(potential): fold the 4 per-stage track-B boxes once; card_service reads them (DRY)"
```

---

### Task A3: `CandidateRow` carries the 4 per-stage boxes (both build sites)

**Files:**
- Modify: `potential/models/list_page.py`
- Modify: `potential/services/list_service.py`
- Modify: `potential/services/filter_counts_service.py`
- Test: `tests/potential/services/test_list_service.py` (add case; create if absent)

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/test_list_service.py  (add to existing or create)
import pytest
from datetime import date, datetime, timezone

pytestmark = pytest.mark.xdist_group("call_bot_db")

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, TrackBStageKind
from potential.models.list_page import ContactRow
from potential.services.list_service import ListPageService


def _ev(eid, etype, payload):
    return CandidateEvent(
        id=eid, contact_id=55, event_type=etype, payload=payload,
        created_at=datetime(2026, 5, 18, tzinfo=timezone.utc), created_by=1,
    )


def test_candidate_row_carries_per_stage_doctor_2nd():
    cr = ContactRow(id=55, name="Камola",
                    pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
                    program_type="surrogate_donor")
    events = [_ev(669, EventType.ACTION_SCHEDULED,
                  {"kind": "doctor_2nd", "scheduled_date": "2026-05-18"})]
    row = ListPageService._build_candidate_row(cr, events, now=date(2026, 6, 5))
    assert row.doctor_2nd.kind == TrackBStageKind.ACTIVE
    assert row.doctor_2nd.scheduled_date == date(2026, 5, 18)
```

- [ ] **Step 2: Run — expect FAIL** (`AttributeError: 'CandidateRow' object has no attribute 'doctor_2nd'`)

- [ ] **Step 3: Add fields to `CandidateRow`**

In `potential/models/list_page.py`, add imports for the four per-stage models and add to `CandidateRow`
(keep `track_b` for now — additive; use `field(default_factory=...)` so existing test constructors that
omit them still work):

```python
    analyses: AnalysesState = field(default_factory=AnalysesState)
    doctor_1st: Doctor1stState = field(default_factory=Doctor1stState)
    doctor_2nd: Doctor2ndState = field(default_factory=Doctor2ndState)
    treatment: TreatmentState = field(default_factory=TreatmentState)
```

- [ ] **Step 4: Populate at both build sites**

In `potential/services/list_service.py::_build_candidate_row`, add to the `CandidateRow(...)` constructor:
```python
            analyses=f.analyses,
            doctor_1st=f.doctor_1st,
            doctor_2nd=f.doctor_2nd,
            treatment=f.treatment,
```
Do the identical addition in `potential/services/filter_counts_service.py::compute_counts` `CandidateRow(...)`.

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/potential/services/ -q`

- [ ] **Step 6: Commit**

```bash
git add potential/models/list_page.py potential/services/list_service.py \
        potential/services/filter_counts_service.py tests/potential/services/test_list_service.py
git commit -m "feat(potential): CandidateRow carries the 4 per-stage track-B boxes (additive)"
```

---

## GROUP B — Level-2 view modules (icon registry + stage→line map)

### Task B1: `ActionIcon` registry

**Files:**
- Create: `potential/features/potential_pipeline/render/action_icon.py`
- Test: `tests/potential/features/potential_pipeline/render/test_action_icon.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/features/potential_pipeline/render/test_action_icon.py
from potential.features.potential_pipeline.render.action_icon import ActionIcon


def test_action_icon_values():
    assert ActionIcon.PERIOD.value == "🌙"
    assert ActionIcon.COKE.value == "💊"
    assert ActionIcon.ANALYSES.value == "🧪"
    assert ActionIcon.DOCTOR_1ST.value == "🥼"
    assert ActionIcon.TREATMENT.value == "🤒"
    assert ActionIcon.DOCTOR_2ND.value == "🥼🥼"
    assert ActionIcon.OTHER.value == "🔖"
    assert ActionIcon.DIF.value == "💉"
    assert ActionIcon.FLIGHT.value == "✈️"


def test_doctor_2nd_is_two_doctor_1st_glyphs():
    # guards the icon-sweep trap: 🥼 ⊂ 🥼🥼
    assert ActionIcon.DOCTOR_2ND.value == ActionIcon.DOCTOR_1ST.value * 2
```

- [ ] **Step 2: Run — expect FAIL** (`ModuleNotFoundError`)

- [ ] **Step 3: Create the registry**

```python
# potential/features/potential_pipeline/render/action_icon.py
"""Single registry of every potential-domain action icon (design §4.4).

ONE source so the active-stage icon can never be defined twice differently.
Обзвон (call_bot) is a SEPARATE domain with its own non-overlapping icons and
is NOT part of this registry (monorepo forbids call_bot↔potential imports).
"""
from __future__ import annotations

from enum import Enum


class ActionIcon(Enum):
    PERIOD = "🌙"
    COKE = "💊"
    ANALYSES = "🧪"
    DOCTOR_1ST = "🥼"
    TREATMENT = "🤒"
    DOCTOR_2ND = "🥼🥼"
    OTHER = "🔖"
    DIF = "💉"
    FLIGHT = "✈️"
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/features/potential_pipeline/render/test_action_icon.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/action_icon.py \
        tests/potential/features/potential_pipeline/render/test_action_icon.py
git commit -m "feat(potential): add ActionIcon registry (one icon source for the domain)"
```

---

### Task B2: `track_b_stage_view` — the «active stage → icon + date» map + shared builders

This is the Level-2 «single view» source. The date map is the §4.1 table; **врач2 uses
`scheduled_date`, NOT `donor_verdict_at`**.

**Files:**
- Create: `potential/features/potential_pipeline/render/track_b_stage_view.py`
- Test: `tests/potential/features/potential_pipeline/render/test_track_b_stage_view.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/features/potential_pipeline/render/test_track_b_stage_view.py
from datetime import date

from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.track_b_stage_view import (
    build_b_winner_line,
    build_treatment_active_line,
)
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.treatment_state import TreatmentState


def _row(**boxes) -> CandidateRow:
    from datetime import datetime, timezone
    from potential.models.enums import CardMode, PriorityGroup
    from potential.models.track_state import (
        AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
    )
    base = dict(
        id=1, name="x", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.DOCTOR_2ND,
        sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    return CandidateRow(**base)


def test_active_doctor_2nd_uses_scheduled_date_not_donor_verdict_at():
    row = _row(doctor_2nd=Doctor2ndState(
        kind=TrackBStageKind.ACTIVE,
        scheduled_date=date(2026, 5, 18),
        donor_verdict_at=None,  # the trap: None until closed
    ))
    line = build_b_winner_line(row, date(2026, 6, 5))
    assert line is not None
    assert ActionIcon.DOCTOR_2ND.value in line.text
    assert line.sort_date == date(2026, 5, 18)


def test_active_analyses_uses_appointment_date():
    row = _row(priority_group=__import__("potential.models.enums", fromlist=["PriorityGroup"]).PriorityGroup.ANALYSES,
               analyses=AnalysesState(kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 6, 10)))
    line = build_b_winner_line(row, date(2026, 6, 5))
    assert line is not None and ActionIcon.ANALYSES.value in line.text


def test_treatment_active_line_uses_end_date_and_carries_full_text():
    t = TreatmentState(kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25),
                       full_ru="лечение", full_uz="davolash")
    line = build_treatment_active_line(t, date(2026, 6, 5))
    assert line is not None
    assert ActionIcon.TREATMENT.value in line.text
    assert line.full_ru == "лечение" and line.full_uz == "davolash"
```

- [ ] **Step 2: Run — expect FAIL** (`ModuleNotFoundError`)

- [ ] **Step 3: Create the module**

```python
# potential/features/potential_pipeline/render/track_b_stage_view.py
"""Single VIEW source for track-B active lines (design §4.1 / §4.4, Level 2).

«Active stage → icon + date» lives here ONCE. List + card + idle + drift-lock
all read this map so the active line can never be defined twice differently.

DATE MAP (§4.1 — DO NOT swap донор fields):
  analyses  → AnalysesState.appointment_date      🧪
  doctor_1st→ Doctor1stState.scheduled_date        🥼
  treatment → TreatmentState.treatment_end_date    🤒
  doctor_2nd→ Doctor2ndState.scheduled_date        🥼🥼   (NOT donor_verdict_at!)

The only card↔list difference is the leading status circle (card adds it; list
does not) — passed via `circle`.
"""
from __future__ import annotations

from datetime import date

from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.track_line import TrackLine
from potential.features.potential_pipeline.render.weekday import format_date_with_relative
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.treatment_state import TreatmentState


def _active_line(icon: str, when: date, today: date, *, circle: str = "",
                 warn: bool = False, full_ru: str = "", full_uz: str = "") -> TrackLine:
    body = format_date_with_relative(icon, when, today, warn=warn)
    text = f"{circle} {body}".strip()
    return TrackLine(sort_date=when, text=text, full_ru=full_ru, full_uz=full_uz)


def build_analyses_active_line(a: AnalysesState, today: date, *, circle: str = "") -> TrackLine | None:
    if a.kind == TrackBStageKind.ACTIVE and a.appointment_date is not None:
        full_ru = a.full_ru if a.extension_count > 0 else ""
        full_uz = a.full_uz if a.extension_count > 0 else ""
        return _active_line(ActionIcon.ANALYSES.value, a.appointment_date, today,
                            circle=circle, full_ru=full_ru, full_uz=full_uz)
    return None


def build_doctor_1st_active_line(d: Doctor1stState, today: date, *, circle: str = "") -> TrackLine | None:
    if d.kind == TrackBStageKind.ACTIVE and d.scheduled_date is not None:
        return _active_line(ActionIcon.DOCTOR_1ST.value, d.scheduled_date, today, circle=circle)
    return None


def build_doctor_2nd_active_line(d: Doctor2ndState, today: date, *, circle: str = "") -> TrackLine | None:
    if d.kind == TrackBStageKind.ACTIVE and d.scheduled_date is not None:
        return _active_line(ActionIcon.DOCTOR_2ND.value, d.scheduled_date, today, circle=circle)
    return None


def build_treatment_active_line(t: TreatmentState, today: date, *, circle: str = "") -> TrackLine | None:
    if t.kind == TrackBStageKind.ACTIVE and t.treatment_end_date is not None:
        return _active_line(ActionIcon.TREATMENT.value, t.treatment_end_date, today,
                            circle=circle, full_ru=t.full_ru, full_uz=t.full_uz)
    return None


def build_b_winner_line(row: CandidateRow, today: date) -> TrackLine | None:
    """The active line of the B stage selected by `group_for_track(row, "B")`.

    Imported lazily to avoid a priority↔view import cycle.
    """
    from potential.services.track_state.priority import group_for_track

    g = group_for_track(row, "B")
    if g == PriorityGroup.DOCTOR_1ST:
        return build_doctor_1st_active_line(row.doctor_1st, today)
    if g == PriorityGroup.DOCTOR_2ND:
        return build_doctor_2nd_active_line(row.doctor_2nd, today)
    if g == PriorityGroup.ANALYSES:
        return build_analyses_active_line(row.analyses, today)
    if g == PriorityGroup.TREATMENT:
        return build_treatment_active_line(row.treatment, today)
    return None
```

> `group_for_track` is migrated to read per-stage kinds in Task C1; until then this returns the same
> group it does today (it reads `row.track_b` pre-C1). The B-winner line is only WIRED into the list in
> Task C2, after C1 lands, so ordering is safe.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/features/potential_pipeline/render/test_track_b_stage_view.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/track_b_stage_view.py \
        tests/potential/features/potential_pipeline/render/test_track_b_stage_view.py
git commit -m "feat(potential): add track_b_stage_view — single active-stage icon+date source (§4.1)"
```

---

## GROUP C — Switch every list reader to per-stage (the bug fix)

### Task C1: `priority.py` reads per-stage kinds

**Files:**
- Modify: `potential/services/track_state/priority.py`
- Test: `tests/potential/services/track_state/test_priority.py` (add cases; create if absent)

- [ ] **Step 1: Write the failing test** — pin the bug: врач2-only contact → `DOCTOR_2ND`.

```python
# tests/potential/services/track_state/test_priority.py
from datetime import date, datetime, timezone

from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.priority import (
    compute_priority_group, list_visible_tracks,
)


def _row(**boxes) -> CandidateRow:
    base = dict(
        id=1, name="x", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.NEW,
        sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    return CandidateRow(**base)


def test_doctor_2nd_active_wins_group_even_with_treatment_co_active():
    # Камola/Юлдуз/Азиза shape: врач2 active + later treatment active → must be DOCTOR_2ND
    row = _row(
        doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18)),
        treatment=TreatmentState(kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25)),
    )
    assert "B" in list_visible_tracks(row)
    assert compute_priority_group(row) == PriorityGroup.DOCTOR_2ND
```

- [ ] **Step 2: Run — expect FAIL** (current code reads `row.track_b`, which is EMPTY here → not visible)

- [ ] **Step 3: Repoint `priority.py` to per-stage**

In `list_visible_tracks`, replace the `b = row.track_b` block:
```python
    if TrackBStageKind.ACTIVE in (
        row.analyses.kind,
        row.doctor_1st.kind,
        row.treatment.kind,
        row.doctor_2nd.kind,
    ):
        visible.append("B")
```
In `group_for_track`, the `track_letter == "B"` branch — keep the SAME if-order (design §4.2 п.3
«логика та же»), only swap the field source:
```python
    if track_letter == "B":
        if row.doctor_1st.kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.DOCTOR_1ST
        if row.doctor_2nd.kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.DOCTOR_2ND
        if row.analyses.kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.ANALYSES
        if row.treatment.kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.TREATMENT
        return PriorityGroup.IDLE
```
Remove the now-unused `TrackBStageKind`/`TrackStateKind` imports only if they become unused (keep
`TrackStateKind` — still used by the C-track branch).

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/services/track_state/test_priority.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/services/track_state/priority.py tests/potential/services/track_state/test_priority.py
git commit -m "fix(potential): priority reads per-stage kinds (врач2-active wins the group)"
```

---

### Task C2: `formatting.py` — B `↳` line from the per-stage winner (fixes empty/wrong row)

**Files:**
- Modify: `potential/features/potential_pipeline/render/formatting.py`
- Test: `tests/potential/features/potential_pipeline/render/test_candidate_view_unify.py`

- [ ] **Step 1: Write the failing test** — the four design regression cases.

```python
# tests/potential/features/potential_pipeline/render/test_candidate_view_unify.py
from datetime import date, datetime, timezone

from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.formatting import format_candidate_view
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.priority import compute_priority_group


def _row(**boxes) -> CandidateRow:
    base = dict(
        id=55, name="Камola", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.NEW, sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    row = CandidateRow(**base)
    from copy import replace
    return replace(row, priority_group=compute_priority_group(row))


def test_doctor_2nd_only_renders_doctor_2nd_line_not_empty():
    # Камola: врач2 active, donor_verdict_at None — was EMPTY before fix
    row = _row(doctor_2nd=Doctor2ndState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18), donor_verdict_at=None))
    view = format_candidate_view(row, date(2026, 6, 5))
    assert view is not None
    assert ActionIcon.DOCTOR_2ND.value in view.main_line


def test_doctor_2nd_wins_over_co_active_treatment():
    # Юлдуз/Азиза: врач2 + treatment → row line must be 🥼🥼, treatment becomes 🤒 expandable
    row = _row(
        doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18)),
        treatment=TreatmentState(kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25),
                                 full_ru="лечение", full_uz="davolash"),
    )
    view = format_candidate_view(row, date(2026, 6, 5))
    assert view is not None
    assert ActionIcon.DOCTOR_2ND.value in view.main_line
    assert any(e.icon == ActionIcon.TREATMENT.value for e in view.expandables)
```

- [ ] **Step 2: Run — expect FAIL** (current B builder reads `row.track_b` → EMPTY → returns None)

- [ ] **Step 3: Rewire the B builder + treatment-expandable to per-stage**

In `potential/features/potential_pipeline/render/formatting.py`:
- Add imports:
  ```python
  from potential.features.potential_pipeline.render.track_b_stage_view import (
      build_b_winner_line, build_treatment_active_line,
  )
  from potential.services.track_state.priority import group_for_track  # already imported group helpers
  ```
- In the `builders` dict, change the `"B"` entry:
  ```python
      "B": lambda: build_b_winner_line(row, today),
  ```
- Replace the whole treatment-juggling block (current lines ~136–148, the
  `treatment_tl = None; if row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE: …` block) with:
  ```python
      treatment_tl: TrackLine | None = None
      if (
          row.treatment.kind == TrackBStageKind.ACTIVE
          and group_for_track(row, "B") != PriorityGroup.TREATMENT
      ):
          treatment_tl = build_treatment_active_line(row.treatment, today)
  ```
  (When treatment is the row's sole B stage, `group_for_track(row, "B") == TREATMENT` → no expandable
  and the B winner line already IS the treatment line. When a doctor/analyses stage co-wins, the B
  winner line is that stage and treatment becomes the 🤒 expandable — identical visual behaviour to the
  monolith, now from per-stage state.)
- Remove the now-unused `build_track_b_list_line` / `build_non_treatment_b_line` import and the
  `import … TrackStateKind` if it becomes unused (check: `_count_overdue_tracks` still uses
  `TrackStateKind.OTHER_ACTIVE` → keep it).

> `_count_overdue_tracks` (lines ~76–90) still reads `b = row.track_b` for overdue counting. Repoint it
> to per-stage in this task: `b.overdue_days > 0` had no per-stage equivalent for analyses — replace
> the three `b.*` checks with per-stage:
> ```python
>     a = row.analyses
>     if a.kind == TrackBStageKind.ACTIVE and a.appointment_date is not None and a.appointment_date < today:
>         count += 1
>     d1 = row.doctor_1st
>     if d1.kind == TrackBStageKind.ACTIVE and d1.scheduled_date is not None and d1.scheduled_date < today:
>         count += 1
>     d2 = row.doctor_2nd
>     if d2.kind == TrackBStageKind.ACTIVE and d2.scheduled_date is not None and d2.scheduled_date < today:
>         count += 1
> ```
> (drops the monolith `b.doctor_1st_date`/`b.donor_verdict_at` reads; uses the §4.1 active dates).

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/features/potential_pipeline/render/test_candidate_view_unify.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/formatting.py \
        tests/potential/features/potential_pipeline/render/test_candidate_view_unify.py
git commit -m "fix(potential): list ↳ line from per-stage winner — fixes empty/wrong врач2 row"
```

---

### Task C3: `sort_key.py` reads per-stage dates (within-group order)

**Files:**
- Modify: `potential/services/track_state/sort_key.py`
- Test: `tests/potential/services/track_state/test_sort_key.py` (add cases; create if absent)

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/track_state/test_sort_key.py
from datetime import date, datetime, timezone

from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)
from potential.services.track_state.priority import compute_priority_group
from potential.services.track_state.sort_key import compute_sort_key


def _row(**boxes) -> CandidateRow:
    base = dict(
        id=1, name="x", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.NEW, sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    row = CandidateRow(**base)
    from copy import replace
    return replace(row, priority_group=compute_priority_group(row))


def test_doctor_2nd_within_key_uses_scheduled_date():
    today = date(2026, 6, 5)
    overdue = _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE,
                                             scheduled_date=date(2026, 5, 18)))  # -18 days
    soon = _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE,
                                          scheduled_date=date(2026, 6, 10)))  # +5 days
    ko, ks = compute_sort_key(overdue, today), compute_sort_key(soon, today)
    assert ko[1] < ks[1]  # overdue sorts first within the group
```

- [ ] **Step 2: Run — expect FAIL** (`_determining_track_date`'s "B" branch reads `row.track_b`, EMPTY → 0)

- [ ] **Step 3: Repoint `sort_key.py`**

In `_determining_track_date`, replace the `elif v == "B":` block with the §4.1 winner date:
```python
        elif v == "B":
            from potential.features.potential_pipeline.render.track_b_stage_view import (
                build_b_winner_line,
            )
            line = build_b_winner_line(row, today)
            if line is not None:
                return (line.sort_date - today).days
```
In `_track_b_sub_group` and `_track_b_date` (filtered sort), replace the monolith `b.kind`/`b.substage`
reads with the per-stage winner. Replace both helper bodies with a single source — derive from the
winning B group:
```python
def _track_b_sub_group(row: CandidateRow) -> int:
    from potential.services.track_state.priority import group_for_track
    g = group_for_track(row, "B")
    if g == PriorityGroup.TREATMENT:
        return 0
    if g == PriorityGroup.DOCTOR_1ST:
        return 1
    if g == PriorityGroup.DOCTOR_2ND:
        return 2
    return 3  # ANALYSES


def _track_b_date(row: CandidateRow, today: date) -> int:
    from potential.features.potential_pipeline.render.track_b_stage_view import (
        build_b_winner_line,
    )
    line = build_b_winner_line(row, today)
    return (line.sort_date - today).days if line is not None else 0
```
> Sub-group order matches the filter button icon order (treatment<doctor<donor<analyses) — verify
> against the existing `_track_b_sub_group` mapping it replaces (it does: treatment 0, doctor_1st 1,
> donor 2, analyses 3). Remove now-unused `TrackStateKind`/`TrackBStageKind` imports if dropped.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/services/track_state/test_sort_key.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/services/track_state/sort_key.py tests/potential/services/track_state/test_sort_key.py
git commit -m "fix(potential): within-group sort reads per-stage winner date (§4.1)"
```

---

### Task C4: `filter_predicates.py` — per-stage; sub-filter by priority winner (one contact = one sub)

**Files:**
- Modify: `potential/services/track_state/filter_predicates.py`
- Test: `tests/potential/services/track_state/test_filter_predicates.py` (add cases; create if absent)

- [ ] **Step 1: Write the failing test** — Appendix C п.6: врач2 contact → DONOR only, not DOCTOR.

```python
# tests/potential/services/track_state/test_filter_predicates.py
from datetime import date, datetime, timezone

from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import (
    CardMode, FilterCategory, PriorityGroup, SubFilterKind, TrackBStageKind,
)
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.filter_predicates import (
    matches_filter, matches_sub_filter,
)
from potential.services.track_state.priority import compute_priority_group


def _row(**boxes) -> CandidateRow:
    base = dict(
        id=51, name="Раъно", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.NEW, sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    row = CandidateRow(**base)
    from copy import replace
    return replace(row, priority_group=compute_priority_group(row))


def test_doctor_2nd_row_matches_donor_sub_only():
    row = _row(
        doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18)),
        treatment=TreatmentState(kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25)),
    )
    assert matches_filter(FilterCategory.TRACK_B, row)
    assert matches_sub_filter(SubFilterKind.DONOR, row) is True
    assert matches_sub_filter(SubFilterKind.DOCTOR, row) is False     # was wrongly True (monolith)
    assert matches_sub_filter(SubFilterKind.TREATMENT, row) is False  # treatment yields
    assert matches_sub_filter(SubFilterKind.ANALYSES, row) is False
```

- [ ] **Step 2: Run — expect FAIL**

- [ ] **Step 3: Rewrite `matches_sub_filter` to choose by the priority winner**

`matches_filter` already keys on `priority_group` via `_GROUP_TO_CATEGORY` — leave it unchanged (it
already gives «one contact = one category»). Replace the per-`SubFilterKind` body for the TRACK_B subs
with a single winner-based mapping so a row matches EXACTLY one B sub-filter:
```python
_B_GROUP_TO_SUB: Final[dict[PriorityGroup, SubFilterKind]] = {
    PriorityGroup.DOCTOR_2ND: SubFilterKind.DONOR,
    PriorityGroup.DOCTOR_1ST: SubFilterKind.DOCTOR,
    PriorityGroup.TREATMENT: SubFilterKind.TREATMENT,
    PriorityGroup.ANALYSES: SubFilterKind.ANALYSES,
}


def matches_sub_filter(sub: SubFilterKind, row: CandidateRow) -> bool:
    if sub == SubFilterKind.COKE:
        return row.coke.kind == CokeKind.ACTIVE
    if sub == SubFilterKind.PERIOD:
        return row.period.kind == PeriodKind.WAITING and row.coke.kind != CokeKind.ACTIVE
    if sub == SubFilterKind.FLIGHT:
        return is_d_flight(row.track_d)
    if sub == SubFilterKind.DIF:
        return is_d_active(row.track_d) and not is_d_flight(row.track_d)
    if sub in (SubFilterKind.DONOR, SubFilterKind.DOCTOR,
               SubFilterKind.TREATMENT, SubFilterKind.ANALYSES):
        return _B_GROUP_TO_SUB.get(row.priority_group) == sub
    return False
```
Remove the now-unused `TrackStateKind`/`TrackBStageKind` imports if dropped. `compute_sub_counts` is
unchanged (it just sums `matches_sub_filter`).

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/services/track_state/test_filter_predicates.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/services/track_state/filter_predicates.py \
        tests/potential/services/track_state/test_filter_predicates.py
git commit -m "fix(potential): sub-filter by priority winner — one contact = one B sub-filter (§4.2 п.6)"
```

---

### Task C5: `idle_line.py` — closed candidates from per-stage boxes

**Files:**
- Modify: `potential/features/potential_pipeline/render/idle_line.py`
- Test: `tests/potential/features/potential_pipeline/render/test_idle_line_unify.py`

- [ ] **Step 1: Write the failing test** — closed врач2 idle line uses per-stage box.

```python
# tests/potential/features/potential_pipeline/render/test_idle_line_unify.py
from datetime import date, datetime, timezone

from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.idle_line import build_idle_line
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)


def _row(**boxes) -> CandidateRow:
    base = dict(
        id=1, name="x", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.IDLE, sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    return CandidateRow(**base)


def test_idle_line_picks_closed_doctor_2nd():
    row = _row(doctor_2nd=Doctor2ndState(
        kind=TrackBStageKind.CLOSED_NEGATIVE, scheduled_date=date(2026, 5, 18),
        closed_at=date(2026, 5, 30), verdict="rejected",
        donor_full_ru="отказ", donor_full_uz="rad etildi"))
    line, _full = build_idle_line(row, date(2026, 6, 5))
    assert line.startswith("💤")
    assert ActionIcon.DOCTOR_2ND.value in line
```

- [ ] **Step 2: Run — expect FAIL** (idle reads `row.track_b` closed state, EMPTY here)

- [ ] **Step 3: Repoint `idle_line.py` track-B candidate collection to per-stage**

Replace the single `if row.track_b.kind in _CLOSED …` block (lines ~80–113) with one closed candidate
per per-stage box, each contributing its own `closed_at` + icon + text. Order does not matter — the
winner is picked by `(close_date, event_id)` desc at the end:
```python
    _CLOSED_KINDS = (TrackBStageKind.CLOSED_SUCCESS, TrackBStageKind.CLOSED_NEGATIVE)

    a = row.analyses
    if a.kind in _CLOSED_KINDS and a.closed_at is not None:
        candidates.append(_IdleCandidate(
            a.closed_at, a.appointment_event_id or 0, _bkind(a.kind),
            ActionIcon.ANALYSES.value, a.full_ru, a.full_uz))
    t = row.treatment
    if t.kind in _CLOSED_KINDS and t.closed_at is not None:
        candidates.append(_IdleCandidate(
            t.closed_at, t.scheduled_event_id or 0, _bkind(t.kind),
            ActionIcon.TREATMENT.value, t.full_ru, t.full_uz))
    d1 = row.doctor_1st
    if d1.kind in _CLOSED_KINDS and d1.closed_at is not None:
        candidates.append(_IdleCandidate(
            d1.closed_at, d1.scheduled_event_id or 0, _bkind(d1.kind),
            ActionIcon.DOCTOR_1ST.value, d1.full_ru, d1.full_uz))
    d2 = row.doctor_2nd
    if d2.kind in _CLOSED_KINDS and d2.closed_at is not None:
        candidates.append(_IdleCandidate(
            d2.closed_at, d2.scheduled_event_id or 0, _bkind(d2.kind),
            ActionIcon.DOCTOR_2ND.value, d2.donor_full_ru or "", d2.donor_full_uz or ""))
```
Add the `ActionIcon` import and a tiny helper kept local to the module:
```python
def _bkind(k: TrackBStageKind) -> TrackStateKind:
    return (TrackStateKind.CLOSED_SUCCESS
            if k == TrackBStageKind.CLOSED_SUCCESS else TrackStateKind.CLOSED_NEGATIVE)
```
The existing winner-pick, `status_icon` (🥼/🥼🥼 → 🔴), and `day_month` rendering below stay unchanged.
Keep the `coke`/`period`/`track_c`/`track_d` candidate blocks unchanged.

> Doctor-1st visibility nuance (design §4.2 п.4): the card hides a CLOSED_SUCCESS врач1 line when
> treatment is ACTIVE and verdict was `treatment_needed`. For the IDLE line this never applies (idle
> means NOTHING is active), so no special-case is needed here — the latest `closed_at` wins.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/features/potential_pipeline/render/test_idle_line_unify.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/idle_line.py \
        tests/potential/features/potential_pipeline/render/test_idle_line_unify.py
git commit -m "fix(potential): idle line collects closed candidates from per-stage boxes"
```

---

### Task C6: confirm whole-list parity (real-id regression via factory rows)

This task adds NO production code — it pins the design's Appendix A/B regression set against the
now-migrated readers, so the bug can't silently return.

**Files:**
- Test: `tests/potential/features/potential_pipeline/render/test_list_unify_regression.py`

- [ ] **Step 1: Write the regression test** — build rows mirroring the dev shapes (Appendix A/B):

```python
# tests/potential/features/potential_pipeline/render/test_list_unify_regression.py
from copy import replace
from datetime import date, datetime, timezone

import pytest

from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.formatting import format_candidate_view
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.priority import compute_priority_group

TODAY = date(2026, 6, 5)


def _row(name, **boxes):
    base = dict(
        id=1, name=name, pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.NEW, sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    r = CandidateRow(**base)
    return replace(r, priority_group=compute_priority_group(r))


@pytest.mark.parametrize("name,d2_date", [
    ("Камola", date(2026, 5, 18)),
    ("Юлдуз", date(2026, 5, 20)),
    ("Азиза", date(2026, 5, 22)),
])
def test_doctor_2nd_candidates_render_doctor_2nd_with_date(name, d2_date):
    row = _row(name,
               doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=d2_date),
               treatment=TreatmentState(kind=TrackBStageKind.ACTIVE,
                                        treatment_end_date=date(2026, 6, 25)))
    assert row.priority_group == PriorityGroup.DOCTOR_2ND
    view = format_candidate_view(row, TODAY)
    assert view is not None
    assert ActionIcon.DOCTOR_2ND.value in view.main_line


def test_raъno_still_renders_doctor_2nd():
    row = _row("Раъно", doctor_2nd=Doctor2ndState(
        kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 30)))
    view = format_candidate_view(row, TODAY)
    assert view is not None and ActionIcon.DOCTOR_2ND.value in view.main_line
```

- [ ] **Step 2: Run — expect PASS** (all readers already migrated in C1–C5)

Run: `pytest tests/potential/features/potential_pipeline/render/test_list_unify_regression.py -q`

- [ ] **Step 3: Commit**

```bash
git add tests/potential/features/potential_pipeline/render/test_list_unify_regression.py
git commit -m "test(potential): pin Камola/Юлдуз/Азиза/Раъно list regression (design Appendix A/B)"
```

---

## GROUP D — empty-line fallback + remove `track_b` from models

### Task D1: empty `↳` line never happens — idle fallback in `build_list_text`

**Files:**
- Modify: `potential/features/potential_pipeline/render/list_view.py`
- Test: `tests/potential/features/potential_pipeline/render/test_list_view_empty_fallback.py`

- [ ] **Step 1: Write the failing test** — a row whose `format_candidate_view` is None must render a 💤
      line, never name-only.

```python
# tests/potential/features/potential_pipeline/render/test_list_view_empty_fallback.py
from datetime import date, datetime, timezone

from potential.features.potential_pipeline.render.list_view import build_list_text
from potential.models.enums import CardMode, PriorityGroup
from potential.models.list_page import CandidateRow, ListPageData
from potential.models.track_state import (
    AnalysisTrackState, CokeState, DifTrackState, OtherTrackState, PeriodState,
)


def test_non_new_row_with_no_active_view_falls_back_to_idle_not_name_only():
    # Force the pathological case: priority_group not NEW/IDLE but no visible active track.
    row = CandidateRow(
        id=1, name="Гуля", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_b=AnalysisTrackState(),
        track_c=OtherTrackState(), track_d=DifTrackState(), final=None,
        card_mode=CardMode.NORMAL, priority_group=PriorityGroup.DOCTOR_2ND,
        sort_key=(0, 0, 0.0, 0),
    )
    data = ListPageData(rows=(row,), page=1, total_pages=1, total=1, filter=None, counts={})
    text = build_list_text(data, today=date(2026, 6, 5))
    assert "Гуля" in text
    assert "💤" in text  # idle fallback, NOT just the name
```

- [ ] **Step 2: Run — expect FAIL** (current `else` branch passes `view=None` → template renders name only)

- [ ] **Step 3: Add the fallback in `build_list_text`**

In `potential/features/potential_pipeline/render/list_view.py`, the final `else:` of the row loop:
```python
        else:
            view = format_candidate_view(row, today, filter_=data.filter)
            if view is None:
                idle_line, idle_full = build_idle_line(row, today)
                sl = [idle_line]
                if idle_full:
                    sl.append(idle_full)
                lines.append(ListTemplates.row(index=i, name=display_name, state_lines=sl))
            else:
                lines.append(ListTemplates.row(index=i, name=display_name, view=view))
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/potential/features/potential_pipeline/render/test_list_view_empty_fallback.py -q`

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/list_view.py \
        tests/potential/features/potential_pipeline/render/test_list_view_empty_fallback.py
git commit -m "fix(potential): build_list_text falls back to 💤 when no active view — never name-only"
```

---

### Task D2: remove `track_b` from `FoldedStates` / `CandidateRow` / `PotentialCardData`

After C1–C5 + D1, NOTHING in production reads `*.track_b`. Verify, then drop the field.

**Files:**
- Modify: `fold.py`, `list_page.py`, `card_data.py`, `card_service.py`, `list_service.py`,
  `filter_counts_service.py`, `card_mode.py`, `main_card.py`

- [ ] **Step 1: Prove no production reader remains**

Run: `grep -rn "\.track_b\b" potential --include="*.py" | grep -v "_kind\|test"`
Expected: ZERO hits (the 4 flow reads were repointed in A1; all readers migrated in C1–C5).
If any remain — STOP, migrate them first (do not proceed).

- [ ] **Step 2: Remove the field everywhere (no test yet — the suite is the test)**

- `fold.py`: drop `track_b: AnalysisTrackState` from `FoldedStates`; drop `track_b = compute_track_b(...)`
  from `fold_card_states`; change the `compute_card_mode(events, (period, coke, track_b, track_c), final)`
  call (see card_mode below) to `compute_card_mode(events, (period, coke, track_c), final)`; remove the
  `compute_track_b` / `AnalysisTrackState` imports.
- `card_mode.py`: change the tuple type to `tuple[PeriodState, CokeState, OtherTrackState]`, rename
  `_Tracks`, and update the body — `tracks[3]` (the OtherTrackState) becomes `tracks[2]`. Remove the
  `AnalysisTrackState` import.
- `list_page.py`: remove `track_b: AnalysisTrackState` from `CandidateRow`; remove the `AnalysisTrackState` import.
- `card_data.py`: remove `track_b: AnalysisTrackState` from `PotentialCardData`; remove the import.
- `card_service.py`: drop `track_b=f.track_b,` from the `PotentialCardData(...)` build.
- `list_service.py`, `filter_counts_service.py`: drop `track_b=f.track_b,` from each `CandidateRow(...)`.
- `main_card.py:154`: the union `AnalysisTrackState | OtherTrackState` — remove `AnalysisTrackState`
  (the call passes `track_c`, an `OtherTrackState`); remove the import.

- [ ] **Step 3: Run the potential suite — expect mostly PASS, with FAILS only in tests still
      constructing `CandidateRow(track_b=…)`**

Run: `pytest tests/potential/ -q`
Expected: production-path tests PASS; failures are ONLY test files that pass `track_b=` to `CandidateRow`
or `PotentialCardData` (those migrate in Task E2). Note the failing files for E2.

- [ ] **Step 4: Commit (WIP — tests migrate in E2)**

```bash
git add potential/services/track_state/fold.py potential/services/track_state/card_mode.py \
        potential/models/list_page.py potential/models/card_data.py \
        potential/services/card_service.py potential/services/list_service.py \
        potential/services/filter_counts_service.py \
        potential/features/potential_pipeline/render/main_card.py
git commit -m "refactor(potential): drop track_b from FoldedStates/CandidateRow/PotentialCardData"
```

---

## GROUP E — delete the monolith + migrate tests + drift-locks

### Task E1: delete `compute_track_b`, `AnalysisTrackState`, dead render files

**Files:**
- Modify: `potential/services/track_state/analysis.py` (delete `compute_track_b`, KEEP helpers)
- Modify: `potential/models/track_state.py` (delete `AnalysisTrackState` + `AnalysisSubstage`)
- Modify: `potential/services/track_state/__init__.py` (drop `compute_track_b` export)
- Delete: `potential/features/potential_pipeline/render/track_b_list_line.py`
- Delete: `potential/features/potential_pipeline/render/track_b_line.py`

- [ ] **Step 1: Confirm `AnalysisTrackState` / `AnalysisSubstage` have no non-test importers**

Run: `grep -rn "AnalysisTrackState\|AnalysisSubstage\|compute_track_b\|track_b_list_line\|track_b_line" potential --include="*.py"`
Expected after migration: hits only in the files being deleted/edited here. If a non-test production
file still imports them — STOP and migrate it.

- [ ] **Step 2: Delete**

- In `analysis.py`: delete the `compute_track_b` function ONLY. KEEP `parse_iso_date` and any other
  helpers (imported by `compute_doctor_1st/2nd/treatment/analyses`). If `analysis.py` ends up with only
  helpers, that's fine.
- In `track_state.py`: delete the `AnalysisTrackState` dataclass and the `AnalysisSubstage` Literal.
  KEEP `TrackStateKind` (used by `OtherTrackState`, idle_line, track_c).
- In `services/track_state/__init__.py`: remove `from …analysis import compute_track_b` and the
  `"compute_track_b"` entry in `__all__`.
- `git rm` the two dead render files.

- [ ] **Step 3: Run — expect collection errors ONLY in tests importing the deleted symbols** (fixed in E2)

Run: `pytest tests/potential/ -q`

- [ ] **Step 4: Commit (WIP)**

```bash
git rm potential/features/potential_pipeline/render/track_b_list_line.py \
       potential/features/potential_pipeline/render/track_b_line.py
git add potential/services/track_state/analysis.py potential/models/track_state.py \
        potential/services/track_state/__init__.py
git commit -m "refactor(potential): delete monolith compute_track_b + AnalysisTrackState + dead builders"
```

---

### Task E2: migrate the test suite off `AnalysisTrackState` (bulk — recipe + grep-to-zero gate)

**Scope (sized during planning):** ~94 test files construct `AnalysisTrackState(...)` and ~14 use
`compute_track_b`. This is the dominant mechanical cost of the full-deletion path. Do it in
file-batches; commit per batch; the suite is green only at the END of this task. **If this task runs
long, it can be split off into its own follow-up plan without blocking GROUP F/G — but the suite must
be green before any deploy.** (Flagged to the user in the handoff.)

**Files:**
- Modify: every `tests/potential/**` file in the FAIL/collection-error list from Tasks D2 + E1.

The mechanical transform (apply per file):
1. **Rows / card data:** replace `CandidateRow(..., track_b=AnalysisTrackState(kind=..., <fields>), ...)`
   and `PotentialCardData(..., track_b=AnalysisTrackState(...), ...)` — remove the `track_b=` kwarg and
   set the matching per-stage box(es) instead, using the §4.1 field map:
   - `ANALYSIS_ACTIVE` + `appointment_date`/`extension_count`/`is_retake` → `analyses=AnalysesState(kind=ACTIVE, appointment_date=…, …)`
   - `ANALYSIS_ACTIVE` + `doctor_1st_kind=ACTIVE`/`doctor_1st_date` → `doctor_1st=Doctor1stState(kind=ACTIVE, scheduled_date=…)`
   - `WAITING_DONOR_VERDICT` (active врач2) → `doctor_2nd=Doctor2ndState(kind=ACTIVE, scheduled_date=<the date>)`
     (the old `donor_verdict_at` value used for an ACTIVE row becomes `scheduled_date`)
   - `TREATMENT_ACTIVE` + `treatment_end_date` → `treatment=TreatmentState(kind=ACTIVE, treatment_end_date=…)`
   - `CLOSED_*` with a substage → set `closed_at`/`verdict` on the matching per-stage box.
2. **Direct monolith-behaviour tests** (tests that asserted `compute_track_b(...)` output or
   `build_track_b_lines`/`build_track_b_list_line`/`build_non_treatment_b_line` output): these tested the
   DELETED code. DELETE the test (the behaviour is now covered by the per-stage `compute_*` tests +
   `track_b_stage_view` tests + GROUP C tests). Do NOT port a dead test.
3. **`from …track_state import AnalysisTrackState`** / `compute_track_b` imports → remove.

- [ ] **Step 1: List the work**

Run: `grep -rln "AnalysisTrackState\|compute_track_b\|build_track_b_lines\|build_track_b_list_line\|build_non_treatment_b_line" tests`
Process the list in batches of ~10 files.

- [ ] **Step 2..N: per batch — transform, run, commit**

For each batch:
- Apply the transform above.
- Run: `pytest <the batch's files> -q` → green.
- Commit: `git commit -am "test(potential): migrate <area> off AnalysisTrackState (batch k)"`

- [ ] **Final step: grep-to-zero gate + full potential suite**

Run: `grep -rn "AnalysisTrackState\|compute_track_b\|build_track_b_lines\|build_track_b_list_line\|build_non_treatment_b_line" potential tests --include="*.py"`
Expected: ZERO hits.
Run: `pytest tests/potential/ -q`
Expected: PASS.

```bash
git commit -am "test(potential): complete AnalysisTrackState removal — grep-to-zero green"
```

---

### Task E3: drift-lock — `↳` icon == priority-group icon, no empty active row

**Files:**
- Test: `tests/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py`

- [ ] **Step 1: Write the drift-lock test**

```python
# tests/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py
from copy import replace
from datetime import date, datetime, timezone

import pytest

from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.features.potential_pipeline.render.formatting import format_candidate_view
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_1st_state import Doctor1stState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from potential.models.list_page import CandidateRow
from potential.models.track_state import (
    CokeState, DifTrackState, OtherTrackState, PeriodState,
)
from potential.models.treatment_state import TreatmentState
from potential.services.track_state.priority import compute_priority_group

TODAY = date(2026, 6, 5)

# Canonical group → icon map (design §4.3). Only the B groups are asserted here;
# the other groups (FINAL/DIF/COKE/...) keep their existing dedicated tests.
_GROUP_ICON = {
    PriorityGroup.DOCTOR_2ND: ActionIcon.DOCTOR_2ND.value,
    PriorityGroup.DOCTOR_1ST: ActionIcon.DOCTOR_1ST.value,
    PriorityGroup.TREATMENT: ActionIcon.TREATMENT.value,
    PriorityGroup.ANALYSES: ActionIcon.ANALYSES.value,
}


def _row(**boxes):
    base = dict(
        id=1, name="x", pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
        period=PeriodState(), coke=CokeState(), track_c=OtherTrackState(),
        track_d=DifTrackState(), final=None, card_mode=CardMode.NORMAL,
        priority_group=PriorityGroup.NEW, sort_key=(0, 0, 0.0, 0),
    )
    base.update(boxes)
    r = CandidateRow(**base)
    return replace(r, priority_group=compute_priority_group(r))


ROWS = [
    _row(doctor_2nd=Doctor2ndState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 5, 18))),
    _row(doctor_1st=Doctor1stState(kind=TrackBStageKind.ACTIVE, scheduled_date=date(2026, 6, 9))),
    _row(treatment=TreatmentState(kind=TrackBStageKind.ACTIVE, treatment_end_date=date(2026, 6, 25))),
    _row(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 6, 10))),
]


@pytest.mark.parametrize("row", ROWS)
def test_active_line_icon_matches_priority_group_and_is_not_empty(row):
    view = format_candidate_view(row, TODAY)
    assert view is not None and view.main_line.strip()  # never empty
    expected = _GROUP_ICON[row.priority_group]
    assert expected in view.main_line
```

- [ ] **Step 2: Run — expect PASS**

Run: `pytest tests/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py -q`

- [ ] **Step 3: Commit**

```bash
git add tests/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py
git commit -m "test(potential): drift-lock — ↳ icon == priority-group icon, active row never empty"
```

---

## GROUP F — icon registry sweep (Level 2, ~28 render files)

> **Independent of GROUP A–E** (design §4.2 п.13 — «можно вести параллельно ядру»). If the execute
> session is running long, this group may be deferred to a follow-up plan; the bug is already fixed
> after GROUP C/D. Keep it here unless the user splits it.

### Task F1: re-point all potential render files to `ActionIcon.*.value`

**Files:** every `potential/features/potential_pipeline/render/*.py` (and the handful of handler files)
holding icon literals `🌙 💊 🧪 🥼 🤒 🔖 💉 ✈️`. Enumerate with:
`grep -rln "🥼\|🧪\|🤒\|🌙\|💊\|🔖\|💉\|✈️" potential --include="*.py" | grep -v test`

- [ ] **Step 1: Snapshot the current card + list + idle render output (golden) BEFORE touching icons**

Add `tests/potential/features/potential_pipeline/render/test_icon_sweep_snapshots.py` that renders a
handful of representative cards/list rows (one per stage incl. `🥼🥼` and the `🌙💊`/`🧪🥼🤒` labels)
and asserts the exact strings. Run it green first (captures pre-sweep output).

- [ ] **Step 2: Per file, replace literals — LONGEST GLYPH FIRST**

For EACH file (do NOT use a global regex):
1. Replace every 2-glyph `🥼🥼` occurrence → `ActionIcon.DOCTOR_2ND.value` FIRST.
2. THEN replace remaining single `🥼` → `ActionIcon.DOCTOR_1ST.value`.
3. Replace `🧪 🤒 🌙 💊 🔖 💉 ✈️` → the matching `ActionIcon.*.value`.
4. Composite button labels — assemble from the registry:
   - `main_card.py::_track_a_label` → `return ActionIcon.PERIOD.value + ActionIcon.COKE.value`
   - `main_card.py::_track_b_label` → `return ActionIcon.ANALYSES.value + ActionIcon.DOCTOR_1ST.value + ActionIcon.TREATMENT.value`
   - any `🌙💊` / `🧪🥼🤒` in menus (`sub_track_a_menu.py`, `sub_track_b_menu.py`) → same assembly.
   Add `from …render.action_icon import ActionIcon` to each touched file.
5. Run the snapshot test after each file — output MUST be byte-identical (icons unchanged, only their
   source moved).

- [ ] **Step 3: Run the full potential suite + snapshots — expect PASS (no visual change)**

Run: `pytest tests/potential/ -q`

- [ ] **Step 4: Commit (batches allowed)**

```bash
git commit -am "refactor(potential): route render icons through ActionIcon registry (variant B)"
```

---

### Task F2: drift-lock — no hardcoded action icons outside the registry

**Files:**
- Test: `tests/potential/features/potential_pipeline/render/test_no_hardcoded_action_icons.py`

- [ ] **Step 1: Write the drift-lock**

```python
# tests/potential/features/potential_pipeline/render/test_no_hardcoded_action_icons.py
from pathlib import Path

import potential.features.potential_pipeline.render as render_pkg

_ICONS = ["🌙", "💊", "🧪", "🥼", "🤒", "🔖", "💉", "✈️"]
_RENDER_DIR = Path(render_pkg.__file__).parent
# Only the registry may hold the literals. (No whitelist needed if composite labels are assembled
# from ActionIcon — if any composite is kept inline, add its filename here with a comment.)
_ALLOWED = {"action_icon.py"}


def test_no_hardcoded_action_icons_in_render():
    offenders: dict[str, list[str]] = {}
    for path in _RENDER_DIR.glob("*.py"):
        if path.name in _ALLOWED or path.name.startswith("test_"):
            continue
        text = path.read_text(encoding="utf-8")
        hits = [ic for ic in _ICONS if ic in text]
        if hits:
            offenders[path.name] = hits
    assert not offenders, f"hardcoded action icons outside ActionIcon: {offenders}"
```

- [ ] **Step 2: Run — expect PASS** (after F1). If a file legitimately needs an inline composite,
      add it to `_ALLOWED` with a comment; otherwise fix the file.

- [ ] **Step 3: Commit**

```bash
git add tests/potential/features/potential_pipeline/render/test_no_hardcoded_action_icons.py
git commit -m "test(potential): drift-lock — action icons live only in ActionIcon registry"
```

---

## GROUP G — spec sync (FINAL task of Execute, per `CLAUDE.md` §SPEC SYNC)

### Task G1: update the manager + system spec pair for «список»

**Files:**
- Modify: `docs/potential/system/list.md` (technical twin)
- Modify: `docs/potential/list.md` (manager skill — only if a behaviour sentence needs strengthening)

- [ ] **Step 1: Re-review both specs against shipped code** — «what result did we miss?» Confirm every
      list outcome (врач2 wins, treatment yields, no empty row, idle fallback, sub-filter = one winner)
      is described.

- [ ] **Step 2: Rewrite `system/list.md` per design §6**

In `docs/potential/system/list.md`:
- «Screens ↔ files» table: the «Per-track active list lines» / «Active-row line» rows — replace
  `track_b_list_line.py` with «per-stage winner via `render/track_b_stage_view.py` (icons from
  `render/action_icon.py`)»; remove the deleted `track_b_list_line.py` / `track_b_line.py` references.
- «Row build pipeline» / «Sort & priority» / «Filter predicates»: replace the monolith description with
  the design §6 draft paragraph (single per-stage model; `compute_track_b`/`AnalysisTrackState` DELETED;
  winner-based `↳` line via the §4.1 date map; врач2 = `scheduled_date`; drift-lock invariant; one
  registry `render/action_icon.py`; one view `render/track_b_stage_view.py`; sub-filter = one winner).
- Keep all prose ENGLISH except code-literal labels (this is a `system/` twin — English per project rule).

- [ ] **Step 3: Manager `docs/potential/list.md`**

Behaviour is unchanged (we made code match the spec). Only verify §1.6/§1.8 already state «врач важнее
кока», «лечение уступает», «у каждой не-новой строки есть `↳`». If the «несколько активных шагов → самый
приоритетный (врач2 → врач1 → лечение → анализы)» wording is missing from §1.8, add ONE English sentence
there. Per the ENGLISH-SKILLS rule: prose English; any RU/UZ on-screen string must live ONLY in the
`## Все строки (RU / UZ)` table, taken VERBATIM from code — do NOT invent. This phase adds no new
on-screen strings, so the RU/UZ table needs no new rows (verify, don't pad).

- [ ] **Step 4: Drift-lock for Cyrillic-outside-tables stays green**

Run: `pytest tests/libs/docs/ -q`
Expected: PASS (no Cyrillic leaked outside RU/UZ tables in the manager spec).

- [ ] **Step 5: Full gate**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add docs/potential/system/list.md docs/potential/list.md
git commit -m "docs(potential): sync list spec pair to unified per-stage state + icon registry"
```

---

## Self-review (done during planning)

- **Spec coverage:** design §4.2 п.1–13 → Tasks A1–A3 (п.1–2), C1 (п.3), C2 (п.4), C3 (п.5),
  C4 (п.6), C5 (п.7), C3/C4/C5 (п.8 substage-map — folded into the readers as winner-based predicates),
  A1+D2 (п.9–10), D1 (п.11), D2/E1/E2 (п.12), F1/F2 (п.13). §4.3 → E3. §4.4 → B1/B2/F1/F2. §6 → G1.
  Pre-mortem #1–12 each map to a task with a pinned test.
- **Placeholder scan:** every code step shows real code or an exact grep/recipe + gate; the two bulk
  tasks (E2, F1) are explicitly recipe-driven with a grep-to-zero / snapshot gate (the honest shape for
  ~94-file and ~28-file mechanical work).
- **Type consistency:** `build_b_winner_line(row, today) -> TrackLine | None`, `build_treatment_active_line(t, today) -> TrackLine | None`,
  `ActionIcon.*.value`, `Doctor2ndState.scheduled_date`, `TreatmentState.scheduled_event_id` are used
  consistently across B2/C2/C3/C5/E3. `group_for_track(row, "B")` keeps its existing if-order.

## Pre-mortem residual risks (worker watch-outs)

- **94 test files (Task E2) is the dominant cost.** The bug is fixed after GROUP C/D; deletion + test
  migration is cleanup. If Execute runs long, GROUP E2 and/or GROUP F may be split into a follow-up
  plan — but the suite MUST be green before any `master → main` deploy (project pre-deploy gate).
- **Import cycle:** `track_b_stage_view` imports `priority` lazily (inside the function), and
  `sort_key`/`formatting` import `track_b_stage_view` lazily where needed — keep these lazy to avoid a
  module-load cycle (priority ← view ← sort_key/formatting ← priority).
- **`warn` flag drift:** the list active line uses `warn=False` (current behaviour); the card uses
  `warn=True`. The shared `_active_line` accepts `warn` per caller — do not unify it to one value.
- **`donor_verdict_at` trap:** every active-врач2 path uses `scheduled_date`. The drift-lock (E3) +
  the C2/B2 tests catch a slip immediately.

---

## Handoff (project cycle — NOT the writing-plans subagent/inline choice)

Per `CLAUDE.md`: Execute runs in a FRESH `/clear`ed session via `superpowers:executing-plans`, task by
task in MAIN context, subagents FORBIDDEN. Post-work (`/lint → /test-quality → /audit →
/pr-review-toolkit:review-pr → /commit`) is its own later clean session.

```
Phase «Потенциальные: список = карточка» — continue with Execute. Read:
- CLAUDE.md
- .claude/rules/development-plan.md
- docs/plans/2026-06-05-potential-list-unify-stage-states-design.md
- docs/plans/2026-06-05-potential-list-unify-stage-states.md  ← this plan, execute task by task

Done so far: Design + Plan written.
Next: superpowers:executing-plans → GROUP A Task A1 → … → GROUP G Task G1, in order. Commit per task.
Watch out for:
- врач2 active date = scheduled_date, NEVER donor_verdict_at (design §4.1).
- Sub-filter = priority winner → sub-filter COUNTS change on purpose (Раъно leaves DOCTOR, Камola
  DOCTOR→DONOR) — that's the fix, not a regression.
- Task E2 = ~94 test files off AnalysisTrackState (the big mechanical task). It and GROUP F (icon sweep,
  ~28 files) MAY be split into a follow-up plan if the session runs long — but the suite MUST be green
  before any master→main deploy.
- Icon sweep: replace 🥼🥼 BEFORE 🥼, per file, no global regex; composite labels assembled from ActionIcon.
- Spec sync (GROUP G) is the FINAL task; only touch docs/potential/, never CLAUDE.md/.claude/rules.
```
```
```
