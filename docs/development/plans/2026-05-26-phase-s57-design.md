# Phase S57 — 3 bugfixes

## Overview — all 3 bugfixes

| # | Bug | Files changed | Scope |
|---|---|---|---|
| 1 | Fold guards read stale `state.kind` — derive `kind` from per-stage kinds | `analysis.py`, `priority.py` | ~25 changes, 0 reader files touched |
| 2 | LLM clarification message not deleted on cancel in archive/return flows | `text_input_cli.py`, `archive_flow.py`, `return_flow.py` | new helper + 3 lines each |
| 3 | `◀ Назад` on Level 2 filter resets sub-filter (should preserve) | `filter_menu.py` | 4 lines |

Total: **7 production files**, no model changes, no test changes expected.

**Line numbers** in this doc are from the code at time of writing (2026-05-27). If other phases land before S57, verify line numbers by searching for the BEFORE code snippet — the string content won't change, only the line offset.

Bugfix 1 is "Phase 1 of 2" for a larger refactoring: this phase makes `kind` derived from per-stage kinds; a future Phase 2 would remove `kind` from the model entirely and migrate all readers. Bugfixes 2 and 3 are independent.

---

# Bugfix 1 — Derive `kind` from per-stage kinds in Track B fold

## Context

`compute_track_b()` in `potential/services/track_state/analysis.py` is an event-sourcing fold. It processes a list of `CandidateEvent`s chronologically and returns a single `AnalysisTrackState` frozen dataclass.

Inside the fold, there are **local variables** for per-stage kinds:
- `_analyses_kind: TrackBStageKind` — tracks 🧪 Analyses stage
- `_doctor_1st_kind: TrackBStageKind` — tracks 🥼 Doctor 1st stage
- `_treatment_kind: TrackBStageKind` — tracks 🤒 Treatment stage
- `_doctor_2nd_kind: TrackBStageKind` — tracks 🥼🥼 Doctor 2nd stage

These are initialized as `EMPTY` at the top of the fold and updated as events are processed. At the end of the fold (line 525), they are injected into the returned `AnalysisTrackState` via `replace()`.

The fold also builds `state: AnalysisTrackState` objects incrementally — each event may create a new `state = AnalysisTrackState(...)` with metadata (dates, descriptions, substage). The `state.kind` field and per-stage kinds are BOTH written during the fold.

## Problem

Track B fold (`compute_track_b` in `analysis.py`) writes TWO representations of state:
1. **Old**: `state.kind: TrackStateKind` — one value for ALL of Track B
2. **New**: per-stage local variables (`_analyses_kind`, `_doctor_1st_kind`, `_treatment_kind`, `_doctor_2nd_kind`) — one `TrackBStageKind` per stage

S56 added 9 guard-ifs (`if state.kind != TREATMENT_ACTIVE`) to prevent `state.kind` from overwriting treatment metadata when other events arrive. This works but is fragile — guards read `state.kind` (the field they're protecting) to decide whether to protect it.

## Solution

Make `kind` **derived** from per-stage kinds at the end of the fold. The fold no longer writes `kind=` manually in ACTIVE constructors — per-stage kinds are the source of truth. `kind` stays on the model for readers. All 9+ reader files work unchanged.

## Approach

Two files: `analysis.py` (replace 9 guards + remove `kind=` from 7 ACTIVE constructors + derive `kind` at end) and `priority.py` (delete redundant old-path code). Every reader file stays unchanged — `kind` stays on `AnalysisTrackState`, derived value is semantically identical to what S56 guards produce.

## Dead code found during audit

`track_b_line.py` (`build_track_b_lines` / `build_track_b_line`) is NOT imported by any production file. Main card renders Track B via per-stage renderers in `track_line.py::build_all_track_lines` → `build_analyses_lines`, `build_doctor_1st_lines`, `build_treatment_lines`, `build_doctor_2nd_lines`. The file is only used by tests. Can be removed in a separate cleanup phase.

---

## File 1: `potential/services/track_state/analysis.py`

### 1.1. Line 171 — guard: analysis scheduling

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE or is_retake:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE or is_retake:
```

Safe: `_treatment_kind` was not modified by this event (only `_analyses_kind` and `_doctor_1st_kind` were). **Also remove `kind=TrackStateKind.ANALYSIS_ACTIVE` from the constructor on line 173** (inside the if-block on line 172).

### 1.2. Lines 183–197 — guard: doctor_1st scheduling (REORDER REQUIRED)

This is the ONLY guard that checks more than `TREATMENT_ACTIVE`. The old code checks `state.kind not in (ANALYSIS_ACTIVE, TREATMENT_ACTIVE, WAITING_DONOR_VERDICT)` = "rebuild only if no stage active". Problem: `_doctor_1st_kind` is set to `ACTIVE` on line 186 BEFORE the guard on line 187. If we check per-stage kinds after the update, `_doctor_1st_kind == ACTIVE` is always True → guard never fires → state never rebuilds from EMPTY.

Solution: check per-stage kinds BEFORE updating `_doctor_1st_kind`.

```python
# BEFORE:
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

# AFTER:
                if kind == "doctor_1st":
                    raw = p.get("scheduled_date")
                    _doctor_1st_date = parse_iso_date(str(raw)) if raw else None
                    _no_active_before = not (
                        _analyses_kind == TrackBStageKind.ACTIVE
                        or _doctor_1st_kind == TrackBStageKind.ACTIVE
                        or _treatment_kind == TrackBStageKind.ACTIVE
                        or _doctor_2nd_kind == TrackBStageKind.ACTIVE
                    )
                    _doctor_1st_kind = TrackBStageKind.ACTIVE
                    if _no_active_before:
                        state = AnalysisTrackState(
                            substage="doctor_1st_waiting",
                            doctor_1st_date=_doctor_1st_date,
                            prev_close_reason=state.prev_close_reason,
                        )
```

Key: `_doctor_1st_kind` is read for `_no_active_before` BEFORE being updated to `ACTIVE`. If it was already `ACTIVE` (re-scheduling), the check returns False → state not rebuilt. Identical to old behavior (`state.kind == ANALYSIS_ACTIVE` → blocked).

### 1.3. Lines 198–214 — guard: doctor_2nd scheduling

```python
# BEFORE:
                elif kind == "doctor_2nd":
                    raw_d2 = p.get("scheduled_date")
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    doctor_2nd_event_id = ev.id
                    if state.kind != TrackStateKind.TREATMENT_ACTIVE:
                        state = AnalysisTrackState(
                            kind=TrackStateKind.WAITING_DONOR_VERDICT,
                            substage="donor_2nd_waiting",
                            appointment_date=analysis_appointment_date
                            or appointment_date,
                            donor_verdict_at=parse_iso_date(str(raw_d2))
                            if raw_d2
                            else None,
                            verdict="ok",
                            submitted_at=analysis_submitted_at,
                            analysis_result_event_id=analysis_result_ok_event_id,
                        )

# AFTER:
                elif kind == "doctor_2nd":
                    raw_d2 = p.get("scheduled_date")
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    doctor_2nd_event_id = ev.id
                    if _treatment_kind != TrackBStageKind.ACTIVE:
                        state = AnalysisTrackState(
                            substage="donor_2nd_waiting",
                            appointment_date=analysis_appointment_date
                            or appointment_date,
                            donor_verdict_at=parse_iso_date(str(raw_d2))
                            if raw_d2
                            else None,
                            verdict="ok",
                            submitted_at=analysis_submitted_at,
                            analysis_result_event_id=analysis_result_ok_event_id,
                        )
```

Safe: `_treatment_kind` not modified by this event. Remove `kind=` from constructor.

### 1.4. Lines 232–245 — treatment scheduling (NO guard)

```python
# BEFORE:
                state = AnalysisTrackState(
                    kind=TrackStateKind.TREATMENT_ACTIVE,
                    appointment_date=appointment_date,
                    appointment_event_id=appointment_event_id,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=0,
                    full_ru=treatment_full_ru,
                    full_uz=treatment_full_uz,
                    substage=None,
                    prev_close_reason=treatment_prev_close,
                )

# AFTER (remove `kind=` line only, all other args unchanged):
                state = AnalysisTrackState(
                    appointment_date=appointment_date,
                    appointment_event_id=appointment_event_id,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=0,
                    full_ru=treatment_full_ru,
                    full_uz=treatment_full_uz,
                    substage=None,
                    prev_close_reason=treatment_prev_close,
                )
```

No guard here — state always rebuilt. Just remove `kind=`.

### 1.5. Line 253 — guard: analysis extension

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE:
```

Safe. **Also remove `kind=TrackStateKind.ANALYSIS_ACTIVE` from the constructor on line 255** (inside the if-block on line 254).

### 1.6. Lines 283–295 — treatment extension (NO guard)

```python
# BEFORE:
                state = AnalysisTrackState(
                    kind=TrackStateKind.TREATMENT_ACTIVE,
                    substage=None,
                    appointment_date=appointment_date,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=treatment_extension_count,
                    full_ru=treatment_full_ru,
                    full_uz=treatment_full_uz,
                    prev_close_reason=treatment_prev_close,
                )

# AFTER (remove `kind=` line only):
                state = AnalysisTrackState(
                    substage=None,
                    appointment_date=appointment_date,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=treatment_extension_count,
                    full_ru=treatment_full_ru,
                    full_uz=treatment_full_uz,
                    prev_close_reason=treatment_prev_close,
                )
```

Remove `kind=`.

### 1.7. Line 310 — guard: analysis submitted

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE:
```

Safe. **Also remove `kind=TrackStateKind.ANALYSIS_ACTIVE` from the constructor on line 312** (inside the if-block on line 311).

### 1.8. Line 338 — guard: analysis result (verdict ok, treatment active)

```python
# BEFORE:
                if state.kind == TrackStateKind.TREATMENT_ACTIVE:
                    pass
# AFTER:
                if _treatment_kind == TrackBStageKind.ACTIVE:
                    pass
```

Safe.

### 1.9. Lines 345–363 — verdict ok, CLOSED states

Keep `kind=TrackStateKind.CLOSED_SUCCESS` in BOTH constructors (lines 346, 356). These are CLOSED states — the derivation reads `state.kind` for the `else` branch.

### 1.10. Line 371 — guard: verdict rejected

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE:
```

Safe. Keep `kind=TrackStateKind.CLOSED_NEGATIVE` in constructor (line 373) — CLOSED state.

### 1.11. Line 393 — verdict treatment_needed

No change — `state = replace(state, verdict="treatment_needed")` has no `kind=`.

### 1.12. Line 403 — guard: no_show

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE:
```

Safe. Keep `kind=TrackStateKind.CLOSED_NEGATIVE` in constructor (line 405) — CLOSED state.

### 1.13. Lines 424–460 — treatment close (not_treated / completed)

Keep `kind=TrackStateKind.CLOSED_NEGATIVE` (line 425) and `kind=TrackStateKind.CLOSED_SUCCESS` (line 448) — CLOSED states.

### 1.14. Line 470 — guard: donor ok

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE:
```

Safe. Keep `kind=TrackStateKind.CLOSED_SUCCESS` in constructor (line 472) — CLOSED state.

### 1.15. Line 483 — guard: donor rejected

```python
# BEFORE:
                if state.kind != TrackStateKind.TREATMENT_ACTIVE:
# AFTER:
                if _treatment_kind != TrackBStageKind.ACTIVE:
```

Safe. Keep `kind=TrackStateKind.CLOSED_SUCCESS` in constructor (line 485) — CLOSED state.

### 1.16. Lines 508–523 — post-fold overdue

```python
# BEFORE:
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.submitted_at is not None:
            days = max(0, (now - state.submitted_at).days)
            if days != state.days_since_submit:
                state = replace(state, days_since_submit=days)
        elif state.appointment_date is not None:
            overdue = max(0, (now - state.appointment_date).days)
            if overdue != state.overdue_days:
                state = replace(state, overdue_days=overdue)
    elif (
        state.kind == TrackStateKind.TREATMENT_ACTIVE
        and state.treatment_end_date is not None
    ):
        overdue = max(0, (now - state.treatment_end_date).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)

# AFTER (TREATMENT FIRST — matches old priority where state.kind=TREATMENT_ACTIVE
# takes the elif branch; when both treatment + analyses active, old code always
# enters the treatment branch because guards keep state.kind=TREATMENT_ACTIVE):
    if (
        _treatment_kind == TrackBStageKind.ACTIVE
        and state.treatment_end_date is not None
    ):
        overdue = max(0, (now - state.treatment_end_date).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)
    elif _analyses_kind == TrackBStageKind.ACTIVE or _doctor_1st_kind == TrackBStageKind.ACTIVE:
        if state.submitted_at is not None:
            days = max(0, (now - state.submitted_at).days)
            if days != state.days_since_submit:
                state = replace(state, days_since_submit=days)
        elif state.appointment_date is not None:
            overdue = max(0, (now - state.appointment_date).days)
            if overdue != state.overdue_days:
                state = replace(state, overdue_days=overdue)
```

**CRITICAL: treatment MUST be checked FIRST.** In the old code, when both treatment and analyses are active, `state.kind = TREATMENT_ACTIVE` (guard-protected) → the `elif` branch runs → treatment overdue calculated. If we check analyses first, treatment overdue is silently skipped.

### 1.17. Lines 525–535 — final: derive `kind` and inject per-stage kinds

```python
# BEFORE:
    # S32: inject per-stage kinds into the final state.
    state = replace(
        state,
        analyses_kind=_analyses_kind,
        doctor_1st_kind=_doctor_1st_kind,
        doctor_1st_date=_doctor_1st_date,
        treatment_kind=_treatment_kind,
        doctor_2nd_kind=_doctor_2nd_kind,
    )

    return state

# AFTER:
    if _treatment_kind == TrackBStageKind.ACTIVE:
        _derived_kind = TrackStateKind.TREATMENT_ACTIVE
    elif _doctor_2nd_kind == TrackBStageKind.ACTIVE:
        _derived_kind = TrackStateKind.WAITING_DONOR_VERDICT
    elif (
        _analyses_kind == TrackBStageKind.ACTIVE
        or _doctor_1st_kind == TrackBStageKind.ACTIVE
    ):
        _derived_kind = TrackStateKind.ANALYSIS_ACTIVE
    else:
        _derived_kind = state.kind

    state = replace(
        state,
        kind=_derived_kind,
        analyses_kind=_analyses_kind,
        doctor_1st_kind=_doctor_1st_kind,
        doctor_1st_date=_doctor_1st_date,
        treatment_kind=_treatment_kind,
        doctor_2nd_kind=_doctor_2nd_kind,
    )

    return state
```

The `else: _derived_kind = state.kind` branch handles EMPTY and CLOSED states. For CLOSED, `state.kind` was set by the fold constructor (we kept `kind=` in all 8 CLOSED constructors). For EMPTY, `state.kind` defaults to `TrackStateKind.EMPTY`.

### Summary of `kind=` removals in constructors

Remove `kind=` from these 7 ACTIVE constructors:
- Line 173: `kind=TrackStateKind.ANALYSIS_ACTIVE` (analysis scheduling)
- Line 193: `kind=TrackStateKind.ANALYSIS_ACTIVE` (doctor_1st scheduling from EMPTY)
- Line 204: `kind=TrackStateKind.WAITING_DONOR_VERDICT` (doctor_2nd scheduling)
- Line 233: `kind=TrackStateKind.TREATMENT_ACTIVE` (treatment scheduling)
- Line 255: `kind=TrackStateKind.ANALYSIS_ACTIVE` (analysis extension)
- Line 284: `kind=TrackStateKind.TREATMENT_ACTIVE` (treatment extension)
- Line 312: `kind=TrackStateKind.ANALYSIS_ACTIVE` (analysis submitted)

Keep `kind=` in these 8 CLOSED constructors:
- Line 346: `kind=TrackStateKind.CLOSED_SUCCESS` (verdict ok, non-donor)
- Line 356: `kind=TrackStateKind.CLOSED_SUCCESS` (verdict ok, non-donor, no surrogate)
- Line 373: `kind=TrackStateKind.CLOSED_NEGATIVE` (verdict rejected)
- Line 405: `kind=TrackStateKind.CLOSED_NEGATIVE` (no_show)
- Line 425: `kind=TrackStateKind.CLOSED_NEGATIVE` (not_treated)
- Line 448: `kind=TrackStateKind.CLOSED_SUCCESS` (treatment_completed)
- Line 472: `kind=TrackStateKind.CLOSED_SUCCESS` (donor ok)
- Line 485: `kind=TrackStateKind.CLOSED_SUCCESS` (donor rejected — overall still success)

---

## File 2: `potential/services/track_state/priority.py`

### 2.1. Delete `ACTIVE_B` constant (lines 12–18)

```python
# DELETE:
ACTIVE_B: Final[frozenset[TrackStateKind]] = frozenset(
    {
        TrackStateKind.ANALYSIS_ACTIVE,
        TrackStateKind.TREATMENT_ACTIVE,
        TrackStateKind.WAITING_DONOR_VERDICT,
    }
)
```

Only used in this file (line 41). Per-stage checks already cover it.

### 2.2. `list_visible_tracks` — remove `b.kind in ACTIVE_B` (lines 40–46)

```python
# BEFORE:
    b = row.track_b
    if (
        b.kind in ACTIVE_B
        or b.analyses_kind == TrackBStageKind.ACTIVE
        or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        or b.treatment_kind == TrackBStageKind.ACTIVE
        or b.doctor_2nd_kind == TrackBStageKind.ACTIVE
    ):
        visible.append("B")

# AFTER:
    b = row.track_b
    if (
        b.analyses_kind == TrackBStageKind.ACTIVE
        or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        or b.treatment_kind == TrackBStageKind.ACTIVE
        or b.doctor_2nd_kind == TrackBStageKind.ACTIVE
    ):
        visible.append("B")
```

### 2.3. `group_for_track` — delete old path (lines 67–75)

```python
# BEFORE:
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

# AFTER:
    if track_letter == "B":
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

Proof that old path is redundant:
- `ANALYSIS_ACTIVE + doctor_1st_waiting` → `doctor_1st_kind == ACTIVE` → DOCTOR_1ST ✓
- `ANALYSIS_ACTIVE` (analyses only) → `analyses_kind == ACTIVE` → ANALYSES ✓
- `WAITING_DONOR_VERDICT` → `doctor_2nd_kind == ACTIVE` → DOCTOR_2ND ✓

### 2.4. Remove `Final` import (no longer needed)

```python
# BEFORE:
from typing import Final
# AFTER:
(delete line)
```

---

## Files NOT changed (verified)

| File | Why unchanged |
|---|---|
| `potential/models/track_state.py` | `kind` stays on `AnalysisTrackState` |
| `dispatcher.py` | Reads `track_b.kind` — derived kind is correct |
| `track_b_list_line.py` | Reads `state.kind` — derived kind is correct |
| `formatting.py` | `row.track_b.kind == TREATMENT_ACTIVE` — derived kind is correct |
| `idle_line.py` | `track_b.kind in _CLOSED` — CLOSED constructors keep `kind=` |
| `filter_predicates.py` | All `b.kind` reads — derived kind is correct |
| `sort_key.py` | All `b.kind` reads — derived kind is correct |
| `main_card.py` | `_is_track_bc_active` only called with `card.track_c` (Track C, not Track B) |
| `sub_donor_verdict.py` | `state.kind.value` in log — derived kind is correct |

### Why popups/buttons/behavior are unchanged

1. **Popups** — determined in handlers via `card.treatment.kind`, `card.analyses.kind` etc. (per-stage models on `PotentialCardData`). Don't depend on `track_b.kind`. Unchanged.
2. **Button colors** — `_is_track_b_any_stage_active()` checks per-stage kinds directly (`card.analyses.kind`, `card.treatment.kind`). Doesn't depend on `track_b.kind`. Unchanged.
3. **Filtering** — `filter_predicates.py` reads `b.kind`. Derived kind always correct. Result identical.
4. **Sorting** — `sort_key.py` reads `b.kind`. Derived kind correct. Result identical.
5. **Idle line** — `idle_line.py` reads `b.kind in _CLOSED`. CLOSED constructors keep `kind=`. Result identical.
6. **Dispatcher** — `dispatcher.py` reads `track_b.kind`. Derived kind correct. Result identical.
7. **Priority groups** — after deleting old path in `priority.py`, only per-stage kinds are used. Result identical (verified case-by-case above).

## Verification

After making changes, run:
```bash
pytest tests/potential/services/track_state/ tests/potential/features/potential_pipeline/ -x -v
```

**What should pass unchanged:** ALL existing tests. The derived `kind` produces identical values to the old guard-based approach. No test file needs updating because:
- `kind` stays on the model → tests creating `AnalysisTrackState(kind=...)` still work
- `ACTIVE_B` is not imported by any test
- Fold tests asserting `state.kind` after `compute_track_b()` should get the same values (derived = old behavior)

**If a test fails:** it means the derivation logic doesn't match the old behavior for that scenario. Fix the derivation, don't change the test — the test is the source of truth.

**Key scenarios to verify in fold tests** (these should already be covered by existing tests):
- Treatment active + analysis scheduling (non-retake) → `kind = TREATMENT_ACTIVE` (not ANALYSIS_ACTIVE)
- Treatment active + doctor_1st scheduling → `kind = TREATMENT_ACTIVE` (guard protects)
- Treatment active + analysis submitted → `kind = TREATMENT_ACTIVE` (guard protects)
- Treatment active + verdict ok → `kind = TREATMENT_ACTIVE` (pass branch)
- Doctor_1st scheduling from EMPTY → `kind = ANALYSIS_ACTIVE` (derived)
- Doctor_2nd scheduling → `kind = WAITING_DONOR_VERDICT` (derived)
- No-show → `kind = CLOSED_NEGATIVE` (kept in constructor)
- Treatment completed → `kind = CLOSED_SUCCESS` (kept in constructor)

## Bugfix 1 scope

- 2 production files changed (`analysis.py`, `priority.py`)
- ~25 code changes (11 guards + 7 `kind=` removals + 1 derivation block + 6 priority cleanup)
- 0 reader files changed
- 0 test files need updating (all should pass as-is)

---

# Bugfix 2 — cli_msg_ids not deleted on cancel after LLM clarification

## Problem

When the LLM asks a clarification question (message starts with ❓), pressing `◀ Отмена` re-renders the preconfirm screen but does NOT delete:
- The ❓ clarification message with the `◀ Отмена` button
- The user's text message that triggered the clarification

The user sees stale messages on screen. Only archive and return-to-queue flows have this bug — all other 19 flows delete `cli_msg_ids` correctly in their cancel handlers.

## Root cause

`archive_flow.py:on_text_cancel` and `return_flow.py:on_text_cancel` call `_rerender_preconfirm()` which edits the original card message, but skip the `cli_msg_ids` deletion step. This step exists in every other flow's cancel handler (e.g. `dif_reschedule_flow.py:135-145`).

## Fix: 3 files

### File 1: `libs/flows/text_input_cli.py`

#### Import (line 16)

```python
# BEFORE:
from aiogram.exceptions import TelegramBadRequest

# AFTER:
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
```

#### New function (after line 340, end of file)

```python
# ADD:
async def delete_cli_messages(
    bot: Bot, chat_id: int, cli_msg_ids: list[int],
) -> None:
    if cli_msg_ids:
        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_messages(chat_id, cli_msg_ids)
```

### File 2: `potential/features/potential_pipeline/handlers/archive/archive_flow.py`

#### Import (add near other `from libs.flows` imports)

```python
# ADD:
from libs.flows.text_input_cli import delete_cli_messages
```

#### `on_text_cancel` (lines 721–749)

```python
# BEFORE:
    async def on_text_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=cb.from_user.id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "archive_text_cancel_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        logger.info(
            "archive_text_cancel",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)

# AFTER:
    async def on_text_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=cb.from_user.id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "archive_text_cancel_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        await delete_cli_messages(cb.bot, cb.from_user.id, cli_msg_ids)
        logger.info(
            "archive_text_cancel",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)
```

Changes vs BEFORE:
1. Added `assert cb.bot is not None`
2. Added `cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))`
3. Added `await delete_cli_messages(cb.bot, cb.from_user.id, cli_msg_ids)` before logger.info

### File 3: `potential/features/potential_pipeline/handlers/callback/return_flow.py`

#### Import (add near other `from libs.flows` imports)

```python
# ADD:
from libs.flows.text_input_cli import delete_cli_messages
```

#### `on_text_cancel` (lines 613–641)

```python
# BEFORE:
    async def on_text_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=cb.from_user.id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "callback_text_cancel_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        logger.info(
            "callback_text_cancel",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)

# AFTER:
    async def on_text_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
        contact_missing = False
        try:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id,
                telegram_id=cb.from_user.id,
            )
        except* ContactNotFoundError:
            contact_missing = True
        if contact_missing:
            logger.warning(
                "callback_text_cancel_contact_not_found",
                telegram_id=cb.from_user.id,
                contact_id=contact_id,
            )
            return
        await delete_cli_messages(cb.bot, cb.from_user.id, cli_msg_ids)
        logger.info(
            "callback_text_cancel",
            telegram_id=cb.from_user.id,
            contact_id=contact_id,
        )
        await _rerender_preconfirm(cb, state, card)
```

Identical changes as File 2, only log event name differs (`callback_text_cancel` vs `archive_text_cancel`).

## Verification

```bash
pytest tests/potential/features/potential_pipeline/handlers/archive/ tests/potential/features/potential_pipeline/handlers/callback/ -x -v
```

Manual test: open any contact → `🗑 В архив` → `✏ Своя` → type ambiguous text → LLM shows ❓ clarification → press `◀ Отмена` → clarification message should disappear, preconfirm should re-render.

---

# Bugfix 3 — `◀ Назад` on Level 2 filter resets sub-filter

## Problem

On Level 2 sub-filter screen (e.g., `✈️💉` category with `💉` DIF selected green), pressing `◀ Назад` goes back to Level 1 (6 categories) but **resets sub_filter to None** in Redis. This causes:
1. List on Level 1 shows ALL contacts in the category (not just DIF)
2. When pressing `◀ Назад` again to Level 0, the filter button shows `🎯 ✈️💉` instead of `🎯 💉`

Expected: `◀ Назад` = navigation only, NOT filter reset. Sub-filter stays active. Only `🗑 Сбросить` clears filters.

## Root cause

`handle_pot_filter_back_from_sub` in `filter_menu.py:271-277` saves `sub_filter=None` to Redis, and `fetch_page` on line 280 does not pass `sub_filter`. All other navigation handlers (`back_to_list`, `filter_pick` re-entry) already preserve `sub_filter` correctly.

## What already works (verified)

- `handle_pot_filter_back_to_list` (Level 1 → Level 0): reads `current_sub` from session, passes to `fetch_page` and render ✓
- `list_view.py:122-125`: renders `🎯 💉` when `data.sub_filter is not None` ✓
- `fire_and_forget_filter_with_list`: accepts `sub_filter` and `sub_counts` params ✓
- `fetch_page` Protocol: accepts `sub_filter` param ✓

## Fix: 1 file, 1 function

### File: `potential/features/potential_pipeline/handlers/filter_menu.py`

`handle_pot_filter_back_from_sub` (lines 251–295):

```python
# BEFORE:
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

    if msg_id is None:
        logger.warning("pot_filter_back_from_sub_no_msg_id", telegram_id=tid)
        return
    if active is None:
        logger.warning("pot_filter_back_from_sub_no_active", telegram_id=tid)
        return

    await session.save_ui_state(
        tid,
        page=ui["page"] or 1,
        filter_key=active.value,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
        sub_filter=None,
    )
    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        counts=counts,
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

# AFTER:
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
        logger.warning("pot_filter_back_from_sub_no_msg_id", telegram_id=tid)
        return
    if active is None:
        logger.warning("pot_filter_back_from_sub_no_active", telegram_id=tid)
        return

    await session.save_ui_state(
        tid,
        page=ui["page"] or 1,
        filter_key=active.value,
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
        sub_filter=current_sub.value if current_sub else None,
    )
    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        sub_filter=current_sub,
        counts=counts,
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
    logger.info(
        "pot_filter_back_from_sub",
        telegram_id=tid,
        sub_filter=current_sub.value if current_sub else None,
    )
```

Changes vs BEFORE:
1. Added `current_sub = parse_sub_filter_or_default(ui["sub_filter"])` after `active =` line
2. Changed `sub_filter=None` → `sub_filter=current_sub.value if current_sub else None` in `save_ui_state`
3. Added `sub_filter=current_sub` to `fetch_page` call
4. Added `sub_filter=` to logger.info for observability

No new imports needed — `parse_sub_filter_or_default` already imported (line 43).

## Spec changes (already applied)

Specs updated directly during design — no spec-sync task needed in the Plan:
- `docs/potential/main-card.md` §3.2a added (LLM clarification cancel)
- `docs/potential/main-card.md` §27.6 deleted (contradicted `list.md` §3.5)

## Verification

```bash
pytest tests/potential/features/potential_pipeline/handlers/test_filter_back_s24.py tests/potential/features/potential_pipeline/render/test_filter_view_s24.py -x -v
```

Manual test: open list → `🎯 Фильтр` → `✈️💉` → `💉` (green) → `◀ Назад` → Level 1 shows `✈️💉` green, list still filtered by DIF → `◀ Назад` → Level 0 shows `🎯 💉` green.
