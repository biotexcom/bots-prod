# Phase S55 — Coke counter, treatment, filter, and fold bugfixes

## STRICT: Do NOT modify business specs — NO EXCEPTIONS
`docs/potential/`, `docs/call/`, `docs/webapp/` — **ABSOLUTELY DO NOT TOUCH. NOT A SINGLE FILE. NOT A SINGLE LINE.** This phase is code-only bugfixes. Business specs do NOT change. No spec sync. No "just updating to match code". No "adding a note". NOTHING. If you feel the urge to edit a spec file — STOP. The answer is NO. This rule is NON-NEGOTIABLE.

## Prerequisites
S54 must be implemented BEFORE this phase.

## Execution order
Apply bugfixes **in order 1 → 2 → 3 → 4 → 5 → 6 → 7**. Bugfix 5 depends on bugfix 4 (both modify `analysis.py` — bugfix 4 shrinks lines 250-271, shifting all subsequent line numbers by ~14 lines). Line numbers in bugfix 5 reference the **ORIGINAL** file before bugfix 4. Apply bugfix 4 first, then locate bugfix 5's targets by code pattern (not line number).

## Bugfix 1: Negative coke_total_days — fold + card + idle line

**Problem:** When `stop_date < coke_start` (coke stopped before the scheduled start date), `coke_total_days` becomes negative. The counter (`N/21` or `N/42`) disappears from the card and idle line.

**Real example (Мадина Эргашева, contact_id=67):**
- `#839 action_scheduled coke_course start_date=2026-06-05` — coke scheduled for future
- `#853 dif_injected` — DIF done May 27
- `#854 action_cancelled stopped_coke stop_date=2026-05-27` — auto-stop from DIF

Fold computes: `total_days = (May 27 - Jun 5).days + 1 = -8`. Renderer: `coke_total_days > 0` → False → counter hidden. Card shows: `❌ 💊 27 мая` instead of `❌ 💊 27 мая 0/21`.

**When this happens:**
- Doctor rejection → `global_stop_on_doctor_rejection` → coke auto-stopped with `rejection_date < coke_start`
- DIF injection → `dif_service.mark_injected` → coke auto-stopped with `dif_date < coke_start`
- Manual stop where trainee picks a date before coke start (unlikely but possible)
- Extension + any of the above

### File 1: `potential/services/track_state/period.py`

4 identical changes — wrap `total_days` in `max(0, ...)`.

**Line 204** (`compute_track_a` — FINISHED):

Delete:
```python
                total_days = (closed_at - coke_start).days + 1
```

Insert:
```python
                total_days = max(0, (closed_at - coke_start).days + 1)
```

**Line 238** (`compute_track_a` — STOPPED):

Delete:
```python
                total_days = (closed_at - coke_start).days + 1
```

Insert:
```python
                total_days = max(0, (closed_at - coke_start).days + 1)
```

**Line 475** (`compute_coke` — FINISHED):

Delete:
```python
                total_days = (closed_at - coke_start).days + 1
```

Insert:
```python
                total_days = max(0, (closed_at - coke_start).days + 1)
```

**Line 500** (`compute_coke` — STOPPED):

Delete:
```python
                total_days = (closed_at - coke_start).days + 1
```

Insert:
```python
                total_days = max(0, (closed_at - coke_start).days + 1)
```

### File 2: `potential/features/potential_pipeline/render/track_a_line.py`

**Lines 69-71** (FINISHED branch — protect `actual_days` from negative):

Delete:
```python
        actual_days = (
            (coke.closed_at - coke.coke_start).days + 1 if coke.coke_start else total
        )
```

Insert:
```python
        actual_days = (
            max(0, (coke.closed_at - coke.coke_start).days + 1) if coke.coke_start else total
        )
```

**Lines 87-89** (STOPPED branch — always show counter):

Delete:
```python
        counter_str = (
            f" {coke.coke_total_days}/{total}" if coke.coke_total_days > 0 else ""
        )
```

Insert:
```python
        counter_str = f" {coke.coke_total_days}/{total}"
```

### File 3: `potential/features/potential_pipeline/render/idle_line.py`

**Line 115** (counter condition):

Delete:
```python
    if domain_icon == "💊" and row.coke.coke_total_days > 0:
```

Insert:
```python
    if domain_icon == "💊":
```

No other changes needed — `idle_line.py:32` was already fixed by S54 bugfix 1 (prerequisite).

### Tests
- `compute_coke` STOPPED with `stop_date < coke_start` → `coke_total_days == 0`
- `compute_coke` STOPPED with `stop_date == coke_start` → `coke_total_days == 1`
- `build_coke_lines` STOPPED with `coke_total_days=0` → text contains `0/21`
- `build_coke_lines` FINISHED with `closed_at < coke_start` → text contains `0/21`
- `build_idle_line` with 💊 and `coke_total_days=0` → counter `0/21` shown

## Bugfix 2: List — hardcoded 21 ignores extension_count

**Problem:** In the candidate list, active coke after extension shows `12/21` instead of `12/42`. The list line and sort key use hardcoded `_COKE_TOTAL = 21` and `timedelta(days=20)` without accounting for `extension_count`. The card renderer (`track_a_line.py`) already handles this correctly.

### File 1: `potential/features/potential_pipeline/render/track_a_list_line.py`

**Lines 22-32** (entire ACTIVE coke block):

Delete:
```python
    if coke.kind == CokeKind.ACTIVE and coke.coke_start is not None:
        end_day = coke.coke_start + timedelta(days=20)
        date_str = format_day_month_short(end_day, today=today)
        display_day = min(coke.coke_day, _COKE_TOTAL)
        counter = f"{display_day}/{_COKE_TOTAL}"
        if coke.coke_day > _COKE_TOTAL:
            overdue = coke.coke_day - _COKE_TOTAL
            overdue_suffix = format_relative_suffix(-overdue)
            text = f"💊 {date_str} {counter} {overdue_suffix}"
        else:
            text = f"💊 {date_str} {counter}"
```

Insert:
```python
    if coke.kind == CokeKind.ACTIVE and coke.coke_start is not None:
        total = _COKE_TOTAL * (1 + coke.extension_count)
        end_day = coke.coke_start + timedelta(days=total - 1)
        date_str = format_day_month_short(end_day, today=today)
        display_day = min(coke.coke_day, total)
        counter = f"{display_day}/{total}"
        if coke.coke_day > total:
            overdue = coke.coke_day - total
            overdue_suffix = format_relative_suffix(-overdue)
            text = f"💊 {date_str} {counter} {overdue_suffix}"
        else:
            text = f"💊 {date_str} {counter}"
```

### File 2: `potential/services/track_state/sort_key.py`

**Line 45** (`_determining_track_date` — coke end date for sort):

Delete:
```python
                end = row.coke.coke_start + timedelta(days=20)
```

Insert:
```python
                _total = 21 * (1 + row.coke.extension_count)
                end = row.coke.coke_start + timedelta(days=_total - 1)
```

**Line 86** (`_track_a_date` — coke end date for filtered sort):

Delete:
```python
        return (row.coke.coke_start + timedelta(days=20) - today).days
```

Insert:
```python
        _total = 21 * (1 + row.coke.extension_count)
        return (row.coke.coke_start + timedelta(days=_total - 1) - today).days
```

### Tests
- `build_track_a_list_line` with `extension_count=1, coke_day=12` → text contains `12/42`
- `build_track_a_list_line` with `extension_count=1, coke_day=43` → text contains overdue suffix
- `_determining_track_date` with `extension_count=1` → uses 41-day offset (not 20)

## Bugfix 3: Preconfirm screen — fix coke counter in neg_event_line

**Problem:** On the archive/return-to-queue confirmation screen, stopped coke shows `❌ 💊 27 мая` without a counter. `_resolve_detail()` tries to read `coke_day`/`coke_total_days` from the event payload, but no service writes these keys. The function is dead code — condition never fires.

**Fix:** Delete `_resolve_detail()`, pass `CokeState` to `render_neg_event_line()` and compute the counter from it. All 6 call sites have `card` in scope (each uses `find_last_negative_event(card.events)` on the adjacent line).

### File 1: `potential/features/potential_pipeline/render/neg_event_line.py`

**Line 10 — add import:**

Delete:
```python
from potential.models.enums import EventType
```

Insert:
```python
from potential.models.enums import EventType
from potential.models.track_state import CokeState
```

**Lines 29-37 — add `coke` parameter, replace `_resolve_detail` call:**

Delete:
```python
def render_neg_event_line(ev: CandidateEvent, *, lang: str = "ru") -> str:
    status = _resolve_status(ev)
    icon = _resolve_icon(ev)
    date_str = format_day_month_short(ev.created_at.date())
    detail = _resolve_detail(ev)

    header = f"{status} {icon} {date_str}"
    if detail:
        header = f"{header} {detail}"
```

Insert:
```python
def render_neg_event_line(
    ev: CandidateEvent,
    *,
    lang: str = "ru",
    coke: CokeState | None = None,
) -> str:
    status = _resolve_status(ev)
    icon = _resolve_icon(ev)
    date_str = format_day_month_short(ev.created_at.date())

    header = f"{status} {icon} {date_str}"
    if coke is not None and ev.payload.get("reason_code") == "stopped_coke":
        total = 21 * (1 + coke.extension_count)
        header = f"{header} {coke.coke_total_days}/{total}"
```

**Lines 65-72 — delete `_resolve_detail()`:**

Delete:
```python
def _resolve_detail(ev: CandidateEvent) -> str:
    p = ev.payload
    if p.get("reason_code") == "stopped_coke":
        day = p.get("coke_day")
        total = p.get("coke_total_days")
        if day is not None and total is not None:
            return f"{day}/{total}"
    return ""
```

### File 2: `potential/features/potential_pipeline/handlers/archive/archive_flow.py`

3 call sites — add `coke=card.coke`:

**Line 249:**

Delete:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get()) if neg_event else ""
```

Insert:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get(), coke=card.coke) if neg_event else ""
```

**Line 401:**

Delete:
```python
            parts.append(render_neg_event_line(neg_event, lang=display_lang))
```

Insert:
```python
            parts.append(render_neg_event_line(neg_event, lang=display_lang, coke=card.coke))
```

**Line 466:**

Delete:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get()) if neg_event else ""
```

Insert:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get(), coke=card.coke) if neg_event else ""
```

### File 3: `potential/features/potential_pipeline/handlers/callback/return_flow.py`

3 call sites — add `coke=card.coke`:

**Line 211:**

Delete:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get()) if neg_event else ""
```

Insert:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get(), coke=card.coke) if neg_event else ""
```

**Line 308:**

Delete:
```python
            parts.append(render_neg_event_line(neg_event, lang=display_lang))
```

Insert:
```python
            parts.append(render_neg_event_line(neg_event, lang=display_lang, coke=card.coke))
```

**Line 366:**

Delete:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get()) if neg_event else ""
```

Insert:
```python
        render_neg_event_line(neg_event, lang=_lang_var.get(), coke=card.coke) if neg_event else ""
```

### File 4: `tests/potential/features/potential_pipeline/render/test_neg_event_line.py`

**test_stopped_coke (lines 31-47)** — remove fake payload keys, pass `coke=`, update assertion:

Delete from payload (lines 38-39):
```python
                "coke_day": 7,
                "coke_total_days": 21,
```

Change call (line 42) from:
```python
        line = render_neg_event_line(ev, lang="ru")
```

To:
```python
        coke = CokeState(kind=CokeKind.STOPPED, coke_total_days=7, extension_count=0)
        line = render_neg_event_line(ev, lang="ru", coke=coke)
```

Keep assertion `assert "7/21" in line` — now it works via CokeState instead of payload.

**test_uz_language (lines 146-158)** — remove fake payload keys, pass `coke=`:

Delete from payload (lines 153-154):
```python
                "coke_day": 7,
                "coke_total_days": 21,
```

Change call (line 157) from:
```python
        line = render_neg_event_line(ev, lang="uz")
```

To:
```python
        coke = CokeState(kind=CokeKind.STOPPED, coke_total_days=7, extension_count=0)
        line = render_neg_event_line(ev, lang="uz", coke=coke)
```

Add imports at top of test file:
```python
from potential.models.period_enums import CokeKind
from potential.models.track_state import CokeState
```

### Tests
- `render_neg_event_line` with `coke=CokeState(coke_total_days=7)` + stopped_coke → `7/21` in output
- `render_neg_event_line` with `coke=None` + stopped_coke → no counter (backward compat)
- `render_neg_event_line` with `coke=CokeState(extension_count=1, coke_total_days=30)` → `30/42`

## Bugfix 4: Treatment extension overwrites text instead of concatenating

**Problem:** When treatment is extended (`action_extended`), the list shows BOTH old and new text concatenated with `\n+`:
```
1. По данным УЗИ и анализов...
+ 1. Массаж.
2. Ванна.
```
But the card (`compute_treatment.py`) correctly shows only the latest text: `1. Массаж. 2. Ванна.`

**Real example (Гулнора Мирзаева, contact_id=41):**
- `#819 action_scheduled treatment` — `full_ru="1. По данным УЗИ и анализов..."` (original)
- `#820 action_extended` — `full_ru="1. Массаж.\n2. Ванна."` (update, replaces original)

`compute_treatment.py` line 3 explicitly states: "ACTION_EXTENDED OVERWRITES full_ru/full_uz (not accumulates)". But `compute_track_b()` in `analysis.py` concatenates via `\n+`.

### File: `potential/services/track_state/analysis.py`

**Line 126 — update comment:**

Delete:
```python
    # S13: bilingual full-text body, accumulates "\n+ ..." across extensions.
```

Insert:
```python
    # S13: bilingual full-text body, overwritten by latest extension.
```

**Lines 250-271 — replace concatenation with overwrite:**

Delete:
```python
                added_full_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
                added_full_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
                if added_full_ru:
                    treatment_description_ru = (
                        f"{treatment_description_ru}\n+ {added_full_ru}"
                    )
                if added_full_uz:
                    treatment_description_uz = (
                        f"{treatment_description_uz}\n+ {added_full_uz}"
                    )
                if added_full_ru:
                    treatment_full_ru = (
                        f"{treatment_full_ru}\n+ {added_full_ru}"
                        if treatment_full_ru
                        else added_full_ru
                    )
                if added_full_uz:
                    treatment_full_uz = (
                        f"{treatment_full_uz}\n+ {added_full_uz}"
                        if treatment_full_uz
                        else added_full_uz
                    )
```

Insert:
```python
                added_full_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
                added_full_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
                if added_full_ru:
                    treatment_description_ru = added_full_ru
                    treatment_full_ru = added_full_ru
                if added_full_uz:
                    treatment_description_uz = added_full_uz
                    treatment_full_uz = added_full_uz
```

### Tests
- Treatment scheduled + extended → `full_ru` = extension text only (not concatenated)
- Treatment scheduled + 2 extensions → `full_ru` = last extension text only

## Bugfix 5: surrogate_donor WAITING_DONOR_VERDICT without doctor_2nd event

**Problem:** For `surrogate_donor` program, when doctor_1st approves (`analysis_result verdict=ok`), the fold immediately sets `kind=WAITING_DONOR_VERDICT` — even if `action_scheduled doctor_2nd` event doesn't exist. This makes the candidate appear under 🥼🥼 in the list instead of IDLE.

**Real example (Мавлуда Рахимова, contact_id=61, program=surrogate_donor):**
- `#760 action_scheduled doctor_1st` — doctor_1st scheduled
- `#832 analysis_result verdict=ok` — doctor_1st approved → fold sets WAITING_DONOR_VERDICT
- No `action_scheduled doctor_2nd` — nobody scheduled it yet
- All actions closed. List shows 🥼🥼 instead of IDLE.

**Systemic rule:** No active event = IDLE. The fold must not infer an active state from business logic alone — only from actual events.

**Verified:** `ANALYSIS_DONOR_RESULT.previous_event_id` references `analysis_result` event (not `action_scheduled doctor_2nd`), so the chain is preserved. All 12 downstream references to `WAITING_DONOR_VERDICT` work correctly because the state is only set when doctor_2nd IS scheduled.

### File: `potential/services/track_state/analysis.py`

**Lines 326-340** (`analysis_result ok` for surrogate_donor — don't set WAITING_DONOR_VERDICT):

Delete:
```python
                if program_type == "surrogate_donor":
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    analysis_result_ok_event_id = ev.id
                    analysis_result_ok_date = closed_at
                    analysis_submitted_at = state.submitted_at
                    analysis_appointment_date = appointment_date
                    state = AnalysisTrackState(
                        kind=TrackStateKind.WAITING_DONOR_VERDICT,
                        substage="donor_2nd_waiting",
                        appointment_date=appointment_date,
                        donor_verdict_at=closed_at,
                        verdict="ok",
                        submitted_at=state.submitted_at,
                        analysis_result_event_id=analysis_result_ok_event_id,
                    )
```

Insert:
```python
                if program_type == "surrogate_donor":
                    analysis_result_ok_event_id = ev.id
                    analysis_result_ok_date = closed_at
                    analysis_submitted_at = state.submitted_at
                    analysis_appointment_date = appointment_date
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_SUCCESS,
                        substage="doctor_1st",
                        appointment_date=appointment_date,
                        closed_at=closed_at,
                        verdict="ok",
                        submitted_at=state.submitted_at,
                        analysis_result_event_id=ev.id,
                    )
```

**Lines 172-188** (`action_scheduled doctor_2nd` — add state transition):

Delete:
```python
            elif kind == "doctor_1st" or kind == "doctor_2nd":
                analysis_chain_ids.add(ev.id)
                if kind == "doctor_1st":
                    raw = p.get("scheduled_date")
                    _doctor_1st_date = parse_iso_date(str(raw)) if raw else None
                    _doctor_1st_kind = TrackBStageKind.ACTIVE
                    if state.kind not in (
                        TrackStateKind.ANALYSIS_ACTIVE,
                        TrackStateKind.TREATMENT_ACTIVE,
                        TrackStateKind.WAITING_DONOR_VERDICT,
                    ):
                        state = AnalysisTrackState(
                            kind=TrackStateKind.ANALYSIS_ACTIVE,
                            substage="doctor_1st_waiting",
                            doctor_1st_date=_doctor_1st_date,
                            prev_close_reason=state.prev_close_reason,
                        )
```

Insert:
```python
            elif kind == "doctor_1st" or kind == "doctor_2nd":
                analysis_chain_ids.add(ev.id)
                if kind == "doctor_1st":
                    raw = p.get("scheduled_date")
                    _doctor_1st_date = parse_iso_date(str(raw)) if raw else None
                    _doctor_1st_kind = TrackBStageKind.ACTIVE
                    if state.kind not in (
                        TrackStateKind.ANALYSIS_ACTIVE,
                        TrackStateKind.TREATMENT_ACTIVE,
                        TrackStateKind.WAITING_DONOR_VERDICT,
                    ):
                        state = AnalysisTrackState(
                            kind=TrackStateKind.ANALYSIS_ACTIVE,
                            substage="doctor_1st_waiting",
                            doctor_1st_date=_doctor_1st_date,
                            prev_close_reason=state.prev_close_reason,
                        )
                elif kind == "doctor_2nd":
                    raw_d2 = p.get("scheduled_date")
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    state = AnalysisTrackState(
                        kind=TrackStateKind.WAITING_DONOR_VERDICT,
                        substage="donor_2nd_waiting",
                        appointment_date=analysis_appointment_date or appointment_date,
                        donor_verdict_at=parse_iso_date(str(raw_d2)) if raw_d2 else None,
                        verdict="ok",
                        submitted_at=analysis_submitted_at,
                        analysis_result_event_id=analysis_result_ok_event_id,
                    )
```

### Tests
- surrogate_donor + analysis_result ok + NO doctor_2nd → kind=CLOSED_SUCCESS, doctor_2nd_kind=EMPTY → IDLE
- surrogate_donor + analysis_result ok + doctor_2nd scheduled → kind=WAITING_DONOR_VERDICT → 🥼🥼
- surrogate_donor + full flow (result ok + doctor_2nd + donor_result ok) → CLOSED_SUCCESS
- Non-surrogate_donor + analysis_result ok → CLOSED_SUCCESS (unchanged behavior)

## Bugfix 6: Doctor rejection force-closes treatment with 🟢 instead of ❌ + loses expandable

**Problem A:** `global_stop_on_doctor_rejection()` closes treatment with `TREATMENT_COMPLETED` reason code → fold maps to `CLOSED_SUCCESS` → shows 🟢 in card/idle. But treatment wasn't completed — it was force-closed by rejection. Should show ❌.

**Problem B:** The treatment_completed payload has no `full_ru`/`full_uz` → expandable text (treatment description) is lost in list/idle. Card preserves it (compute_treatment reads from previous state), but list/idle reads from event payload.

**Two places write TREATMENT_COMPLETED:**
- `complete_treatment()` (line 229) — normal completion by trainee → 🟢 correct. **Don't touch.**
- `global_stop_on_doctor_rejection()` (line 631) — forced closure → should be ❌. **Fix this.**

### File: `potential/services/analysis_service.py`

**Lines 626-635:**

Delete:
```python
        if card.treatment.kind == TrackBStageKind.ACTIVE:
            events.append(
                _evt(
                    EventType.ACTION_CANCELLED.value,
                    {
                        "reason_code": ReasonCode.TREATMENT_COMPLETED.value,
                        "completion_date": rd,
                    },
                )
            )
```

Insert:
```python
        if card.treatment.kind == TrackBStageKind.ACTIVE:
            events.append(
                _evt(
                    EventType.ACTION_CANCELLED.value,
                    {
                        "reason_code": ReasonCode.NOT_TREATED.value,
                        "cancel_date": rd,
                        "full_ru": card.treatment.full_ru,
                        "full_uz": card.treatment.full_uz,
                    },
                )
            )
```

### Tests
- Doctor rejection with active treatment → reason_code=not_treated, icon=❌ (not 🟢)
- Doctor rejection with active treatment → full_ru preserved in event payload
- Normal treatment completion → reason_code=treatment_completed, icon=🟢 (unchanged)

## Bugfix 7: Filter "Back" button resets filter instead of navigating

**Problem:** Pressing "Назад" on the filter overlay clears the active filter and shows an unfiltered list. Expected: "Назад" only navigates back one level, preserving all active filters. Only "Сбросить" clears filters.

**Current behavior:**
- Level 2 (sub-filter) → Back → unfiltered list ❌
- Level 1 (category) → Back → unfiltered list ❌

**Expected behavior:**
- Level 2 → Back → Level 1 (category picker, category green, list filtered by sub-filter if selected or by category if not)
- Level 1 → Back → filtered list (filter preserved, 🎯 green)

**Root cause:** Both levels use the same `BACK_TO_LIST` callback — handler can't tell which level. Fix: level 2 sends `BACK_FROM_SUB`, level 1 sends `BACK_TO_LIST`.

### File 1: `potential/models/enums.py`

**Line 96 — add `BACK_FROM_SUB`:**

Delete:
```python
    BACK_TO_LIST = "back_to_list"  # [◀ Назад] inside menu — re-renders list
```

Insert:
```python
    BACK_TO_LIST = "back_to_list"  # [◀ Назад] level 1 — back to list
    BACK_FROM_SUB = "back_sub"  # [◀ Назад] level 2 — back to level 1 categories
```

### File 2: `potential/features/potential_pipeline/render/filter_view.py`

**Lines 118-132 — different callback for each level:**

Delete:
```python
    reset_style: ButtonStyle = "danger" if active is None else "primary"
    rows.append(
        [
            styled_button(
                text=FilterMenuTemplates.btn_back(),
                callback_data=PotFilterMeta(action=PotFilterAction.BACK_TO_LIST).pack(),
                style="primary",
            ),
            styled_button(
                text=FilterMenuTemplates.btn_reset(),
                callback_data=PotFilterMeta(action=PotFilterAction.RESET).pack(),
                style=reset_style,
            ),
        ]
    )
```

Insert:
```python
    is_sub_level = subs is not None and sub_counts is not None
    back_action = PotFilterAction.BACK_FROM_SUB if is_sub_level else PotFilterAction.BACK_TO_LIST
    reset_style: ButtonStyle = "danger" if active is None else "primary"
    rows.append(
        [
            styled_button(
                text=FilterMenuTemplates.btn_back(),
                callback_data=PotFilterMeta(action=back_action).pack(),
                style="primary",
            ),
            styled_button(
                text=FilterMenuTemplates.btn_reset(),
                callback_data=PotFilterMeta(action=PotFilterAction.RESET).pack(),
                style=reset_style,
            ),
        ]
    )
```

### File 3: `potential/features/potential_pipeline/handlers/filter_menu.py`

**Lines 231-304 — simplify `handle_pot_filter_back_to_list` (now only level 1 → list):**

Delete:
```python
    if current_sub is not None:
        await session.save_ui_state(
            tid,
            page=ui["page"] or 1,
            filter_key=None,
            opened_contact_id=ui["opened_contact_id"],
            search_query=None,
            sub_filter=None,
        )
        counts = await counts_reader.compute_counts(tid)
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=None,
            page=ui["page"] or 1,
            counts=counts,
        )
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=build_list_text(page_data),
            active=None,
            counts=counts,
            data=page_data,
        )
        logger.info(
            "pot_filter_back_sub_to_main",
            telegram_id=tid,
            previous_filter=active.value if active else None,
            previous_sub=current_sub.value,
        )
        return

    if active is not None:
        await session.save_ui_state(
            tid,
            page=1,
            filter_key=None,
            opened_contact_id=ui["opened_contact_id"],
            search_query=None,
            sub_filter=None,
        )
        counts = await counts_reader.compute_counts(tid)
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=None,
            page=1,
            counts=counts,
        )
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=build_list_text(page_data),
            active=None,
            counts=counts,
            data=page_data,
        )
        logger.info("pot_filter_back_to_categories", telegram_id=tid)
        return

    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=None,
        page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    fire_and_forget_list_render(
        callback.bot,
        tid,
        page_data,
        msg_id=msg_id,
    )
    logger.info("pot_filter_back_to_list", telegram_id=tid)
```

Also update the function signature — remove unused `counts_reader`:

Delete:
```python
async def handle_pot_filter_back_to_list(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    counts_reader: FilterCountsReader,
) -> None:
```

Insert:
```python
async def handle_pot_filter_back_to_list(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
) -> None:
```

And the body becomes:
```python
    if active is not None:
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=active,
            page=ui["page"] or 1,
            sub_filter=current_sub,
        )
    else:
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=None,
            page=ui["page"] or 1,
            search_query=ui["search_query"],
        )
    fire_and_forget_list_render(callback.bot, tid, page_data, msg_id=msg_id)
    logger.info("pot_filter_back_to_list", telegram_id=tid)
```

Update handler registration (line ~490) — remove `counts_reader`:

Delete:
```python
    async def on_back(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        counts_reader: FromDishka[FilterCountsReader],
    ) -> None:
        await handle_pot_filter_back_to_list(
            callback,
            session=session,
            list_fetcher=list_fetcher,
            counts_reader=counts_reader,
        )
```

Insert:
```python
    async def on_back(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
    ) -> None:
        await handle_pot_filter_back_to_list(
            callback,
            session=session,
            list_fetcher=list_fetcher,
        )
```

**Add new function `handle_pot_filter_back_from_sub` (level 2 → level 1):**

```python
async def handle_pot_filter_back_from_sub(
    callback: CallbackQuery,
    *,
    session: RedisPotentialSession,
    list_fetcher: ListPageFetcher,
    counts_reader: FilterCountsReader,
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    tid = callback.from_user.id
    msg_id, ui = await session.get_handler_state(tid)
    active = parse_filter_or_default(ui["filter"])
    current_sub = parse_sub_filter_or_default(ui["sub_filter"])

    if msg_id is None:
        return

    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        counts=counts,
        sub_filter=current_sub,
    )
    fire_and_forget_filter_with_list(
        bot=callback.bot,
        chat_id=tid,
        message_id=msg_id,
        list_text=build_list_text(page_data),
        active=active,
        counts=counts,
        data=page_data,
    )
    logger.info("pot_filter_back_from_sub", telegram_id=tid)
```

**Register new handler (after line 501):**

```python
    @router.callback_query(
        PotFilterMeta.filter(F.action == PotFilterAction.BACK_FROM_SUB)
    )
    @inject
    async def on_back_from_sub(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        counts_reader: FromDishka[FilterCountsReader],
    ) -> None:
        await handle_pot_filter_back_from_sub(
            callback,
            session=session,
            list_fetcher=list_fetcher,
            counts_reader=counts_reader,
        )
```

### Tests
- Level 2 with sub-filter → Back (BACK_FROM_SUB) → level 1 with green category, list filtered by sub-filter
- Level 2 without sub-filter → Back (BACK_FROM_SUB) → level 1 with green category, list filtered by category
- Level 1 with filter → Back (BACK_TO_LIST) → filtered list, 🎯 green
- Level 1 without filter → Back (BACK_TO_LIST) → unfiltered list

## Full summary

| Bugfix | Files | Changes | What |
|---|---|---|---|
| 1 | `period.py`, `track_a_line.py`, `idle_line.py` | 7 | Negative `coke_total_days` → fold `max(0,...)` + remove `> 0` guards |
| 2 | `track_a_list_line.py`, `sort_key.py` | 3 | List hardcoded 21 → use `extension_count` |
| 3 | `neg_event_line.py`, `archive_flow.py`, `return_flow.py`, `test_neg_event_line.py` | 10 | Preconfirm counter → pass `CokeState`, delete dead `_resolve_detail` |
| 4 | `analysis.py` | 2 | Treatment extension overwrites text instead of concatenating |
| 5 | `analysis.py` | 2 | surrogate_donor WAITING_DONOR_VERDICT only when doctor_2nd scheduled |
| 6 | `analysis_service.py` | 1 | Doctor rejection: treatment ❌ not 🟢 + preserve expandable |
| 7 | `enums.py`, `filter_view.py`, `filter_menu.py` | 4 | Filter "Back": level 2→1 via BACK_FROM_SUB, level 1→list via BACK_TO_LIST |

**14 unique files.**
