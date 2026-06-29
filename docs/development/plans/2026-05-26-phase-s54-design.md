# Phase S54 — Idle line bugfixes

## STRICT: Do NOT modify business specs
`docs/potential/`, `docs/call/`, `docs/webapp/` — **DO NOT TOUCH.** This phase is code-only bugfixes. No spec sync needed.

## Execution order
Apply bugfixes **in order 1 → 2 → 3 → 4 → 5 → 6**. Bugfix 5 depends on bugfix 4 (`build_non_treatment_b_line`). Line numbers reference the ORIGINAL file — after each bugfix, line numbers in the same file shift.

Files touched (summary): `idle_line.py` (bugfix 1, 5, 6), `card.py` (bugfix 2), `formatting.py` (bugfix 3, 4), `track_b_list_line.py` (bugfix 4, 5), `filter_predicates.py` (bugfix 4), `priority.py` (bugfix 5), `analysis.py` (bugfix 5), `track_state.py` (bugfix 5), `period.py` (bugfix 5), `other.py` (bugfix 5), `dif.py` (bugfix 5), `archive_confirm.py` + `callback_confirm.py` (bugfix 2 comments).

## Bugfix 1: Period STARTED not shown in idle line

**Problem:** When period.kind = STARTED (менеджер нажал «✅ Пришли», месячные пришли), the idle line shows bare `💤` without any icon. The candidate falls into a limbo — STARTED is neither "active" (WAITING) nor "closed" (CANCELLED), so `build_idle_line` skips Track A entirely.

**Root cause:** `idle_line.py` lines 26-28 treat period and coke as one combined Track A slot. `ta_closed` checks only `FINISHED`, `STOPPED`, `CANCELLED` — misses `STARTED`.

**Fix:** Split period and coke into two independent candidates.

**File:** `potential/features/potential_pipeline/render/idle_line.py`

**Delete lines 26-48:**
```python
    ta_closed = (
        ck.kind in (CokeKind.FINISHED, CokeKind.STOPPED)
        or pk.kind == PeriodKind.CANCELLED
    )
    closed_at = ck.closed_at or pk.closed_at
    if ta_closed and closed_at is not None:
        icon_a = "💊" if ck.coke_total_days > 0 else "🌙"
        ta_positive = ck.kind == CokeKind.FINISHED
        ta_track_kind = (
            TrackStateKind.CLOSED_SUCCESS
            if ta_positive
            else TrackStateKind.CLOSED_NEGATIVE
        )
        reason_src = ck if ck.closed_reason_code else pk
        candidates.append(
            (
                closed_at,
                ta_track_kind,
                icon_a,
                reason_src.closed_reason_ru,
                reason_src.closed_reason_uz,
            )
        )
```

**Insert instead (FINAL version — includes bugfix 6 expandable fallback):**
```python
    if pk.kind == PeriodKind.STARTED and pk.period_date is not None:
        candidates.append((
            pk.period_date,
            TrackStateKind.CLOSED_SUCCESS,
            "🌙",
            pk.closed_reason_ru or pk.full_ru,
            pk.closed_reason_uz or pk.full_uz,
        ))
    elif pk.kind == PeriodKind.CANCELLED and pk.closed_at is not None:
        candidates.append((
            pk.closed_at,
            TrackStateKind.CLOSED_NEGATIVE,
            "🌙",
            pk.closed_reason_ru or pk.full_ru,
            pk.closed_reason_uz or pk.full_uz,
        ))
    if ck.kind == CokeKind.FINISHED and ck.closed_at is not None:
        candidates.append((
            ck.closed_at,
            TrackStateKind.CLOSED_SUCCESS,
            "💊",
            ck.closed_reason_ru or ck.full_ru,
            ck.closed_reason_uz or ck.full_uz,
        ))
    elif ck.kind == CokeKind.STOPPED and ck.closed_at is not None:
        candidates.append((
            ck.closed_at,
            TrackStateKind.CLOSED_NEGATIVE,
            "💊",
            ck.closed_reason_ru or ck.full_ru,
            ck.closed_reason_uz or ck.full_uz,
        ))
```

**No other files affected.** Lines 49-119 unchanged.

**Result after fix — all possible idle line states:**

| Строка | Когда |
|---|---|
| `💤 ✅ 🌙 дата` | Месячные пришли |
| `💤 ❌ 🌙 дата` | Ожидание месячных отменено |
| `💤 ✅ 💊 дата N/M` | КОК завершён успешно |
| `💤 ❌ 💊 дата N/M` | КОК остановлен |
| `💤 ✅ 🧪 дата` | Анализы — пришла |
| `💤 ❌ 🧪 дата` | Анализы — не пришла |
| `💤 ✅ 🥼 дата` | 1-й врач одобрил |
| `💤 🔴 🥼 дата` | 1-й врач отклонил |
| `💤 ✅ 🥼🥼 дата` | 2-й врач одобрил |
| `💤 🔴 🥼🥼 дата` | 2-й врач отклонил |
| `💤 ✅ 🤒 дата` | Лечение завершено |
| `💤 ❌ 🤒 дата` | Не лечилась |
| `💤 ✅ 🔖 дата` | «Другое» — готово |
| `💤 ❌ 🔖 дата` | «Другое» — отменено |
| `💤 ✅ 💉 дата` | ДИФ сделан |
| `💤 ❌ 💉 дата` | ДИФ пропущен |
| `💤 ❌ ✈️ дата` | Не улетела |

Bare `💤` without icon no longer possible after this fix.

## Bugfix 2: BACK_TO_LIST preserves stale filter/search instead of resetting

**Problem:** When trainee presses «◀ Назад» from card to return to list, the handler preserves the old filter, search query, and page number. Data reloads from DB (fresh), but the view stays filtered/searched. Expected: always return to a clean unfiltered list on page 1.

**Root cause:** `handle_pot_card_back_to_list` reads `ui["filter"]`, `ui["search_query"]`, `ui["page"]` from session and passes them back to `fetch_page` + `save_ui_state`.

### File 1: `potential/features/potential_pipeline/handlers/card.py`

**Delete line 45** (dead import after fix):
```python
from potential.services.track_state.filter_migration import parse_filter_or_default
```

**Replace lines 86-108:**

Delete:
```python
    msg_id, ui = await session.get_handler_state(telegram_id)
    page = ui["page"] or 1
    filter_key = ui["filter"]
    search_query = ui["search_query"]
    active_filter = parse_filter_or_default(filter_key)
    await state.clear()
    if msg_id is None:
        logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
        return
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=active_filter,
        page=page,
        search_query=search_query,
    )
    await session.save_ui_state(
        telegram_id,
        page=page_data.page,
        filter_key=filter_key,
        opened_contact_id=None,
        search_query=search_query,
        sub_filter=None,
    )
```

Insert:
```python
    msg_id, _ = await session.get_handler_state(telegram_id)
    await state.clear()
    if msg_id is None:
        logger.warning("pot_back_no_msg_id", telegram_id=telegram_id)
        return
    page_data = await list_fetcher.fetch_page(
        telegram_id,
        filter_=None,
        page=1,
    )
    await session.save_ui_state(
        telegram_id,
        page=1,
        filter_key=None,
        opened_contact_id=None,
        search_query=None,
        sub_filter=None,
    )
```

### File 2: `potential/features/potential_pipeline/render/archive_confirm.py`

Line 5: `the trainee returns straight to the saved list page/filter.` → `the trainee returns to a fresh unfiltered list.`

Lines 62-63: `BACK_TO_LIST reads RedisPotentialSession.get_ui_state for page/filter restoration` → `BACK_TO_LIST resets to page 1 with no filter`

### File 3: `potential/features/potential_pipeline/render/callback_confirm.py`

Line 5: `the trainee returns to the saved list page/filter` → `the trainee returns to a fresh unfiltered list`

Lines 103-104: `BACK_TO_LIST reads RedisPotentialSession.get_ui_state for page/filter restoration` → `BACK_TO_LIST resets to page 1 with no filter`

### Tests to update

**Delete:** `tests/potential/features/potential_pipeline/handlers/test_card_search_preserve.py` — tests old "preserve search" behavior, no longer valid.

**Update:** `tests/potential/features/potential_pipeline/test_card_handler.py` lines 227-232 — change assertion from `page=2, search_query=None` to `page=1` (no search_query kwarg).

**No change:** `test_back_to_list_pipeline.py`, `test_anchor_block_on_card.py` — unaffected.

## Bugfix 3: Hidden overdue ⚠️ missing for doctor_1st and donor_verdict

**Problem:** When a candidate has a higher-priority track shown in the list (e.g. ✈️ flight) and a lower-priority Track B action is overdue (e.g. 🥼 doctor_1st_date in the past), the ⚠️ triangle does NOT appear before the name. The overdue doctor/donor appointment is invisible in the list.

**Root cause:** `_count_overdue_tracks` in `formatting.py` only checks `track_b.overdue_days > 0` for Track B overdue. But `overdue_days` is computed (in `analysis.py` post-fold) ONLY for:
- Appointment phase (ANALYSIS_ACTIVE + submitted_at is None)
- Treatment phase (TREATMENT_ACTIVE)

When the candidate is in `doctor_1st_waiting` or `donor_2nd_waiting`, `submitted_at is not None` → post-fold updates `days_since_submit` instead of `overdue_days` → `overdue_days` stays 0. The `doctor_1st_date` and `donor_verdict_at` dates are never checked against today.

**No double-counting risk:** When `doctor_1st_kind == ACTIVE`, the post-fold sets `days_since_submit` (not `overdue_days`), so `overdue_days` is 0. The new checks and the existing check are mutually exclusive.

### File: `potential/features/potential_pipeline/render/formatting.py`

**Line 28 — add `TrackBStageKind` to import:**

Delete:
```python
from potential.models.enums import FilterCategory, PriorityGroup, TrackStateKind
```

Insert:
```python
from potential.models.enums import FilterCategory, PriorityGroup, TrackBStageKind, TrackStateKind
```

**Lines 69-70 — expand Track B overdue check:**

Delete:
```python
    if row.track_b.overdue_days > 0:
        count += 1
```

Insert:
```python
    b = row.track_b
    if b.overdue_days > 0:
        count += 1
    if (
        b.doctor_1st_kind == TrackBStageKind.ACTIVE
        and b.doctor_1st_date is not None
        and b.doctor_1st_date < today
    ):
        count += 1
    if (
        b.doctor_2nd_kind == TrackBStageKind.ACTIVE
        and b.donor_verdict_at is not None
        and b.donor_verdict_at < today
    ):
        count += 1
```

**No other files affected.** No dead code to remove.

### Tests

**Add 2 new tests** in `tests/potential/features/potential_pipeline/render/test_candidate_view_s47.py`:
- `test_doctor_1st_overdue` — row with `doctor_1st_kind=ACTIVE, doctor_1st_date=TODAY - 1 day` → `_count_overdue_tracks > 0`
- `test_donor_verdict_overdue` — row with `doctor_2nd_kind=ACTIVE, donor_verdict_at=TODAY - 1 day` → `_count_overdue_tracks > 0`

## Bugfix 4: Treatment demotion broken within Track B

**Problem:** When a candidate has TREATMENT_ACTIVE + another active Track B sub-stage (analyses, doctor_1st, doctor_2nd), the list shows 🤒 as main line and puts the candidate in TREATMENT priority/filter. The treatment demotion rule says: treatment ALWAYS yields to other active actions (except 🔖 and 💤). This works cross-track (A+B, D+B) but NOT within Track B — because the code treats Track B as one entity.

**Affected cases:**
- 🤒 + 🧪 (analyses_kind == ACTIVE) — should show 🧪 main, 🤒 expandable
- 🤒 + 🥼 (doctor_1st_kind == ACTIVE) — should show 🥼 main, 🤒 expandable
- 🤒 + 🥼🥼 (doctor_2nd_kind == ACTIVE) — should show 🥼🥼 main, 🤒 expandable

~~**priority.py changes moved to Bugfix 5** — universal per-stage fallback replaces this.~~

### File 1: `potential/features/potential_pipeline/render/track_b_list_line.py`

**Add new function at end of file (used by bugfix 5 as well):**

```python
def build_non_treatment_b_line(state: AnalysisTrackState, today: date) -> TrackLine | None:
    if state.doctor_1st_kind == TrackBStageKind.ACTIVE and state.doctor_1st_date is not None:
        return TrackLine(
            sort_date=state.doctor_1st_date,
            text=format_date_with_relative("🥼", state.doctor_1st_date, today),
        )
    if state.doctor_2nd_kind == TrackBStageKind.ACTIVE and state.donor_verdict_at is not None:
        return TrackLine(
            sort_date=state.donor_verdict_at,
            text=format_date_with_relative("🥼🥼", state.donor_verdict_at, today),
        )
    if state.analyses_kind == TrackBStageKind.ACTIVE and state.appointment_date is not None:
        return TrackLine(
            sort_date=state.appointment_date,
            text=format_date_with_relative("🧪", state.appointment_date, today),
        )
    return None
```

No new imports needed — `TrackBStageKind`, `format_date_with_relative`, `TrackLine`, `AnalysisTrackState` already imported.

### File 2: `potential/features/potential_pipeline/render/formatting.py`

**Lines 18-20 — add import:**

Delete:
```python
from potential.features.potential_pipeline.render.track_b_list_line import (
    build_track_b_list_line,
)
```

Insert:
```python
from potential.features.potential_pipeline.render.track_b_list_line import (
    build_non_treatment_b_line,
    build_track_b_list_line,
)
```

**Lines 116-121 — replace treatment demotion:**

Delete:
```python
    treatment_tl: TrackLine | None = None
    if len(track_lines) > 1:
        for i, (letter, _) in enumerate(track_lines):
            if letter == "B" and row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE:
                treatment_tl = track_lines.pop(i)[1]
                break
```

Insert:
```python
    treatment_tl: TrackLine | None = None
    if row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE:
        non_t = build_non_treatment_b_line(row.track_b, today)
        if non_t is not None:
            for i, (letter, _) in enumerate(track_lines):
                if letter == "B":
                    treatment_tl = track_lines[i][1]
                    track_lines[i] = ("B", non_t)
                    break
        elif len(track_lines) > 1:
            for i, (letter, _) in enumerate(track_lines):
                if letter == "B":
                    treatment_tl = track_lines.pop(i)[1]
                    break
```

### File 3: `potential/services/track_state/filter_predicates.py`

**Lines 69-70 — TREATMENT excludes demoted:**

Delete:
```python
    if sub == SubFilterKind.TREATMENT:
        return row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE
```

Insert:
```python
    if sub == SubFilterKind.TREATMENT:
        b = row.track_b
        if b.kind != TrackStateKind.TREATMENT_ACTIVE:
            return False
        return (
            b.doctor_1st_kind != TrackBStageKind.ACTIVE
            and b.doctor_2nd_kind != TrackBStageKind.ACTIVE
            and b.analyses_kind != TrackBStageKind.ACTIVE
        )
```

**Lines 71-77 — ANALYSES catches demoted:**

Delete:
```python
    if sub == SubFilterKind.ANALYSES:
        b = row.track_b
        return (
            b.kind == TrackStateKind.ANALYSIS_ACTIVE
            and b.substage != "doctor_1st_waiting"
            and b.doctor_1st_kind != TrackBStageKind.ACTIVE
        )
```

Insert:
```python
    if sub == SubFilterKind.ANALYSES:
        b = row.track_b
        if b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            return (
                b.substage != "doctor_1st_waiting"
                and b.doctor_1st_kind != TrackBStageKind.ACTIVE
            )
        if b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return b.analyses_kind == TrackBStageKind.ACTIVE
        return False
```

**Lines 61-68 — DOCTOR catches demoted:**

Delete:
```python
    if sub == SubFilterKind.DOCTOR:
        b = row.track_b
        if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return True
        return b.kind == TrackStateKind.ANALYSIS_ACTIVE and (
            b.substage == "doctor_1st_waiting"
            or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        )
```

Insert:
```python
    if sub == SubFilterKind.DOCTOR:
        b = row.track_b
        if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return True
        if b.kind == TrackStateKind.ANALYSIS_ACTIVE and (
            b.substage == "doctor_1st_waiting"
            or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        ):
            return True
        if b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return b.doctor_1st_kind == TrackBStageKind.ACTIVE
        return False
```

**Lines 82-83 — DONOR catches demoted:**

Delete:
```python
    if sub == SubFilterKind.DONOR:
        return row.track_b.substage in ("donor_2nd_waiting", "doctor_2nd")
```

Insert:
```python
    if sub == SubFilterKind.DONOR:
        b = row.track_b
        if b.substage in ("donor_2nd_waiting", "doctor_2nd"):
            return True
        if b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return b.doctor_2nd_kind == TrackBStageKind.ACTIVE
        return False
```

### Tests

- `format_candidate_view` with treatment + analyses → main=🧪, expandable=🤒
- `matches_sub_filter(TREATMENT)` with treatment + analyses → False
- `matches_sub_filter(ANALYSES)` with treatment + analyses → True

## Bugfix 5: TREATMENT_COMPLETED fold + per-stage visibility + idle tiebreak

**Depends on bugfix 4** — uses `build_non_treatment_b_line` created there.

**Problem A (Мадина):** `action_cancelled(treatment_completed)` doesn't change `state` in `compute_track_b` fold — `kind` stays `TREATMENT_ACTIVE` after treatment is done. Candidate shows as active 🤒 instead of 💤 IDLE.

**Problem B:** `list_visible_tracks` only checks overall `kind`, not per-stage kinds. After fold fix sets `kind=CLOSED_SUCCESS`, Track B becomes invisible even if `analyses_kind=ACTIVE`.

**Problem C:** When multiple actions closed on same date, winner is arbitrary (code order). Should be deterministic by business priority.

**Rule:** ANY active action → candidate NOT in IDLE. No exceptions.

### File 1: `potential/services/track_state/analysis.py`

**Lines 422-429 — fold fix (add `state = ...`):**

Delete:
```python
            elif (
                rc == ReasonCode.TREATMENT_COMPLETED.value
                and treatment_event_id is not None
            ):
                treatment_prev_close = ReasonCode.TREATMENT_COMPLETED.value
                _treatment_kind = TrackBStageKind.CLOSED_SUCCESS
                treatment_chain_ids = set()
                treatment_event_id = None
```

Insert:
```python
            elif (
                rc == ReasonCode.TREATMENT_COMPLETED.value
                and treatment_event_id is not None
            ):
                treatment_prev_close = ReasonCode.TREATMENT_COMPLETED.value
                _treatment_kind = TrackBStageKind.CLOSED_SUCCESS
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_SUCCESS,
                    substage="treatment_closed",
                    appointment_date=appointment_date,
                    closed_at=ev.created_at.date(),
                    treatment_end_date=treatment_end_date,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    full_ru=cancel_full_ru,
                    full_uz=cancel_full_uz,
                    closed_event_id=ev.id,
                )
                treatment_chain_ids = set()
                treatment_event_id = None
```

### File 2: `potential/services/track_state/priority.py`

**`list_visible_tracks` lines 39-40 — per-stage visibility:**

Delete:
```python
    if row.track_b.kind in ACTIVE_B:
        visible.append("B")
```

Insert:
```python
    b = row.track_b
    if (
        b.kind in ACTIVE_B
        or b.analyses_kind == TrackBStageKind.ACTIVE
        or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        or b.treatment_kind == TrackBStageKind.ACTIVE
        or b.doctor_2nd_kind == TrackBStageKind.ACTIVE
    ):
        visible.append("B")
```

**`group_for_track("B")` lines 59-71 — universal per-stage fallback (supersedes bugfix 4's priority.py changes):**

Delete:
```python
    if track_letter == "B":
        if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            if (
                row.track_b.substage == "doctor_1st_waiting"
                or row.track_b.doctor_1st_kind == TrackBStageKind.ACTIVE
            ):
                return PriorityGroup.DOCTOR_1ST
            return PriorityGroup.ANALYSES
        if row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE:
            return PriorityGroup.TREATMENT
        if row.track_b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return PriorityGroup.DOCTOR_2ND
        return PriorityGroup.IDLE
```

Insert:
```python
    if track_letter == "B":
        if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            if (
                row.track_b.substage == "doctor_1st_waiting"
                or row.track_b.doctor_1st_kind == TrackBStageKind.ACTIVE
            ):
                return PriorityGroup.DOCTOR_1ST
            return PriorityGroup.ANALYSES
        if row.track_b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return PriorityGroup.DOCTOR_2ND
        b = row.track_b
        if b.doctor_1st_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.DOCTOR_1ST
        if b.doctor_2nd_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.DOCTOR_2ND
        if b.analyses_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.ANALYSES
        if b.treatment_kind == TrackBStageKind.ACTIVE:
            return PriorityGroup.TREATMENT
        return PriorityGroup.IDLE
```

**Deleted:** `kind == TREATMENT_ACTIVE → return TREATMENT` (lines 67-68). Replaced by per-stage fallback which handles treatment demotion automatically.

### File 3: `potential/features/potential_pipeline/render/track_b_list_line.py`

**Line 54 — fallback for CLOSED_* kinds with active per-stage:**

Delete:
```python
    return None
```

Insert:
```python
    return build_non_treatment_b_line(state, today)
```

When `kind=CLOSED_SUCCESS` but `analyses_kind=ACTIVE`, this builds the 🧪 line. When all per-stage closed, returns None (same as before).

### File 4: `potential/models/track_state.py`

**Add `closed_event_id: int = 0` to 5 dataclasses (after `prev_close_reason` in each):**
- PeriodState (after line 81)
- CokeState (after line 98)
- AnalysisTrackState (after line 158)
- OtherTrackState (after line 182)

**DifTrackState — add 2 fields (after `flight_prev_close`):**
```python
    dif_event_id: int = 0
    flight_event_id: int = 0
```

### File 5: `potential/services/track_state/period.py`

**Add `closed_event_id=ev.id` to 4 constructors:**
- PeriodState STARTED (line 365)
- PeriodState CANCELLED (line 386)
- CokeState FINISHED (line 476)
- CokeState STOPPED (line 503)

### File 6: `potential/services/track_state/analysis.py`

**Add `closed_event_id=ev.id` to every `AnalysisTrackState(kind=CLOSED_*)` constructor (except TREATMENT_COMPLETED which already has it from File 1):**
- NO_SHOW (line 387)
- DOCTOR_1ST OK (line 342)
- DOCTOR_1ST REJECTED (line 357)
- NOT_TREATED (line 406)
- DONOR OK (line 439)
- DONOR REJECTED (line 450)

### File 7: `potential/services/track_state/other.py`

**Add `closed_event_id=ev.id` to 2 constructors:**
- DONE (line 137)
- CANCELLED (line 168)

### File 8: `potential/services/track_state/dif.py`

**Add local variables at top of fold (after line 43):**
```python
    dif_event_id: int = 0
    flight_event_id: int = 0
```

**Set event ID in 5 places:**
- DIF_INJECTED (line 56): `dif_event_id = ev.id`
- DIF_SKIPPED (line 62): `dif_event_id = ev.id`
- NOT_FLOWN (line 79): `flight_event_id = ev.id`
- FLOWN (line 91): `flight_event_id = ev.id`
- NOT_JOINED (line 96): `flight_event_id = ev.id`

**Add to return (line 103):**
```python
    return DifTrackState(
        ...
        dif_event_id=dif_event_id,
        flight_event_id=flight_event_id,
    )
```

### File 9: `potential/features/potential_pipeline/render/idle_line.py`

**Tiebreak by last closed event (replaces priority dict).**

**DO NOT add `_CLOSE_PRIORITY` dict.** Instead, include `closed_event_id` as 2nd element in every candidates tuple:

Each `candidates.append((date, kind, icon, ru, uz))` becomes `candidates.append((date, event_id, kind, icon, ru, uz))` where event_id is:
- 🌙: `pk.closed_event_id`
- 💊: `ck.closed_event_id`
- 🧪/🥼/🤒/🥼🥼: `tb.closed_event_id`
- 🔖: `row.track_c.closed_event_id`
- 💉: `td.dif_event_id`
- ✈️: `td.flight_event_id`

**Sort line:**
```python
    candidates.sort(key=lambda c: (c[0], c[1]), reverse=True)
```

**Unpack line:**
```python
    close_date, _eid, kind, domain_icon, full_ru, full_uz = candidates[0]
```

### Tests

- Fold: TREATMENT_COMPLETED → kind=CLOSED_SUCCESS (Мадина case)
- Visibility: kind=CLOSED_SUCCESS + analyses_kind=ACTIVE → Track B visible
- Priority: kind=CLOSED_SUCCESS + analyses_kind=ACTIVE → group=ANALYSES
- Line: kind=CLOSED_SUCCESS + analyses_kind=ACTIVE → build_track_b_list_line returns 🧪
- Tiebreak: same-date closures sorted by _CLOSE_PRIORITY
- `group_for_track("B")` with TREATMENT_ACTIVE + analyses_kind=ACTIVE → ANALYSES
- `group_for_track("B")` with TREATMENT_ACTIVE + doctor_1st_kind=ACTIVE → DOCTOR_1ST

## Bugfix 6: 🥼🥼 wrong expandable text + wrong status icon in idle

**Problem A:** 🥼🥼 rejected passes `track_b.full_ru` (empty) for expandable. Rejection text lives in `track_b.donor_full_ru` but is not used.

**Problem B:** 🥼🥼 rejected has `kind=CLOSED_SUCCESS` (from fold). Status icon shows ✅ instead of 🔴. Card correctly shows 🔴 (uses per-stage `doctor_2nd_kind=CLOSED_NEGATIVE`), but idle line reads overall `kind`.

Note: Period/coke expandable fallback (`or full_ru`) is already included in bugfix 1's FINAL insert code.

### File: `potential/features/potential_pipeline/render/idle_line.py`

**Line 14 — add import:**

Delete:
```python
from potential.models.enums import TrackStateKind
```

Insert:
```python
from potential.models.enums import TrackBStageKind, TrackStateKind
```

**Lines 58-65 — Track B candidate with 🥼🥼 text + status fix:**

Delete:
```python
        candidates.append(
            (
                row.track_b.closed_at,
                row.track_b.kind,
                icon_b,
                row.track_b.full_ru,
                row.track_b.full_uz,
            )
        )
```

Insert:
```python
        tb = row.track_b
        if icon_b == "🥼🥼":
            text_ru = tb.donor_full_ru or tb.full_ru
            text_uz = tb.donor_full_uz or tb.full_uz
            b_kind = (
                TrackStateKind.CLOSED_SUCCESS
                if tb.doctor_2nd_kind == TrackBStageKind.CLOSED_SUCCESS
                else TrackStateKind.CLOSED_NEGATIVE
            )
        else:
            text_ru = tb.full_ru
            text_uz = tb.full_uz
            b_kind = tb.kind
        candidates.append(
            (
                tb.closed_at,
                b_kind,
                icon_b,
                text_ru,
                text_uz,
            )
        )
```

No dead code. No other files affected.

**Result — complete idle line table (17 variants):**

| Строка | Когда | Expandable |
|---|---|---|
| `💤 ✅ 🌙 дата` | Месячные пришли | текст переноса (если был) |
| `💤 ❌ 🌙 дата` | Месячные отменены | причина отмены |
| `💤 ✅ 💊 дата N/M` | КОК завершён | текст продления (если было) |
| `💤 ❌ 💊 дата N/M` | КОК остановлен | причина остановки |
| `💤 ✅ 🧪 дата` | Анализы — пришла | текст переноса (если был) |
| `💤 ❌ 🧪 дата` | Анализы — не пришла | причина |
| `💤 ✅ 🥼 дата` | 1-й врач одобрил | — |
| `💤 🔴 🥼 дата` | 1-й врач отклонил | причина отклонения |
| `💤 ✅ 🤒 дата` | Лечение завершено | текст завершения |
| `💤 ❌ 🤒 дата` | Не лечилась | причина |
| `💤 ✅ 🥼🥼 дата` | 2-й врач одобрил | — |
| `💤 🔴 🥼🥼 дата` | 2-й врач отклонил | причина отклонения |
| `💤 ✅ 🔖 дата` | Другое — готово | описание задачи |
| `💤 ❌ 🔖 дата` | Другое — отменено | описание задачи |
| `💤 ✅ 💉 дата` | ДИФ сделан | контекст назначения |
| `💤 ❌ 💉 дата` | ДИФ пропущен | причина пропуска |
| `💤 ❌ ✈️ дата` | Не улетела | причина |

### Tests

- expandable fallback: period STARTED with full_ru → shows text
- expandable fallback: coke FINISHED with full_ru → shows text
- 🥼🥼 rejected: donor_full_ru → shows rejection text
- 🥼🥼 rejected: status = 🔴 (not ✅)
