# Phase S45 — 🥼🥼 donor verdict buttons broken without 🥼 verdict (design)

## Goal

Fix: 🟢 Подходит and 🔴 Не подходит on the 🥼🥼 2-й врач sub-card silently do nothing when 🥼 1-й врач hasn't given a verdict yet. After S36 (independent stages), this is a valid scenario.

---

## Bug — both 🥼🥼 verdict buttons read monolith field that requires 🥼 verdict

### Symptom

Trainee opens 🥼🥼 sub-card → clicks 🟢 Подходит → nothing happens. Log shows:
```
[warning] donor_ok_entry_no_analysis_result contact_id=29 telegram_id=7172139170
```

Same for 🔴 Не подходит — silently returns.

### Root cause

Both handlers read `card.track_b.analysis_result_event_id` — the event ID from `ANALYSIS_RESULT(verdict=ok)` created when **🥼 1-й врач** gives verdict "ok". This field is set in the monolith `compute_track_b` (analysis.py:321-332) only when doctor_1st says "ok" for a `surrogate_donor` contact.

After S36, stages are independent. Trainee CAN schedule 🥼🥼 without 🥼 having given a verdict. In this case, `analysis_result_event_id == None` → handler returns without action.

**The handlers should read from `card.doctor_2nd` (per-stage compute), not from `card.track_b` (monolith).**

### What `previous_event_id` actually means

`ANALYSIS_DONOR_RESULT` event stores `previous_event_id` in its payload. `compute_doctor_2nd` uses it to match the verdict to the scheduled event:

```python
# compute_doctor_2nd.py:56-59
elif et == EventType.ANALYSIS_DONOR_RESULT:
    prev = p.get("previous_event_id")
    if active_event_id is None or prev != active_event_id:
        continue
```

`active_event_id` is set to `ev.id` when `ACTION_SCHEDULED(kind=doctor_2nd)` fires (line 43). So `previous_event_id` must equal the **doctor_2nd SCHEDULED event ID** — not the doctor_1st verdict ID.

Currently, `Doctor2ndState` doesn't store `scheduled_event_id`. Need to add it.

### Repro scenario

1. Trainee schedules 🧪 → submits → CLOSED_SUCCESS
2. Trainee schedules 🥼 1-й врач → ACTIVE
3. Trainee schedules 🥼🥼 2-й врач → ACTIVE (independent, no 🥼 verdict yet)
4. Trainee opens 🥼🥼 sub-card → clicks 🟢 Подходит
5. Handler reads `card.track_b.analysis_result_event_id` → **None** (🥼 hasn't given verdict)
6. → `return` → nothing happens

### Fix — 4 changes

**1. Add `scheduled_event_id` to `Doctor2ndState` (`doctor_2nd_state.py`)**

```python
# BEFORE
@dataclass(frozen=True, slots=True)
class Doctor2ndState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    scheduled_date: date | None = None
    closed_at: date | None = None
    ...

# AFTER
@dataclass(frozen=True, slots=True)
class Doctor2ndState:
    kind: TrackBStageKind = TrackBStageKind.EMPTY
    scheduled_date: date | None = None
    scheduled_event_id: int | None = None
    closed_at: date | None = None
    ...
```

**2. Store `scheduled_event_id` in `compute_doctor_2nd` (`compute_doctor_2nd.py:44-49`)**

```python
# BEFORE
state = Doctor2ndState(
    kind=TrackBStageKind.ACTIVE,
    scheduled_date=parse_iso_date(
        str(p["scheduled_date"]),
    ),
)

# AFTER
state = Doctor2ndState(
    kind=TrackBStageKind.ACTIVE,
    scheduled_date=parse_iso_date(
        str(p["scheduled_date"]),
    ),
    scheduled_event_id=ev.id,
)
```

**3. Fix 🟢 Подходит handler (`sub_card_buttons.py:159`)**

```python
# BEFORE
prev = card.track_b.analysis_result_event_id

# AFTER
prev = card.doctor_2nd.scheduled_event_id
```

**4. Fix 🔴 Не подходит handler (`donor_verdict_rejected_flow.py:91`)**

```python
# BEFORE
prev = card.track_b.analysis_result_event_id

# AFTER
prev = card.doctor_2nd.scheduled_event_id
```

### Why this is correct

`compute_doctor_2nd:43` sets `active_event_id = ev.id` on `ACTION_SCHEDULED(kind=doctor_2nd)`.
`compute_doctor_2nd:58` checks `prev != active_event_id` on `ANALYSIS_DONOR_RESULT`.

After the fix, the handler writes `previous_event_id = card.doctor_2nd.scheduled_event_id` into the event payload. The compute function reads it back and matches against `active_event_id`. Both are the same `ev.id` from `ACTION_SCHEDULED(kind=doctor_2nd)`. Chain matches.

### Files affected

| File | Change |
|---|---|
| `potential/models/doctor_2nd_state.py` | Add `scheduled_event_id: int \| None = None` field |
| `potential/services/track_state/compute_doctor_2nd.py` | Store `scheduled_event_id=ev.id` in ACTIVE constructor |
| `potential/features/potential_pipeline/handlers/track_b/sub_card_buttons.py` | Read `card.doctor_2nd.scheduled_event_id` instead of `card.track_b.analysis_result_event_id` |
| `potential/features/potential_pipeline/handlers/track_b/donor_verdict_rejected_flow.py` | Same — read `card.doctor_2nd.scheduled_event_id` |

### Spec sync

Update `docs/potential/doctor-2nd-flow.md` — note that 🥼🥼 verdict buttons use `doctor_2nd.scheduled_event_id`, not monolith `analysis_result_event_id`.

---

## Bug 2 — GLOBAL STOP doesn't close 🧪 analyses and 🥼🥼 doctor_2nd

### Problem

When 🥼 1-й врач gives "🔴 Не подходит", `global_stop_on_doctor_rejection` closes all active tracks — EXCEPT 🧪 analyses and 🥼🥼 doctor_2nd. They stay ACTIVE on the card after rejection.

**After GLOBAL STOP (current — two tracks still active):**
```
❌ 🌙 22 мая              ← period closed ✓
❌ 💊 22 мая 2/21         ← coke closed ✓
🟠 🧪 21 мая ⚠️ 1 дн. назад  ← analyses STILL ACTIVE ← BUG
🟢 🤒 22 мая              ← treatment closed ✓
🔴 🥼 22 мая              ← doctor rejected ✓
  ❝ Камни в почках. ❞
🟡 🥼🥼 23 мая через 1 дн. ← doctor_2nd STILL ACTIVE ← BUG
```

**Expected (all tracks closed):**
```
❌ 🌙 22 мая              ← period closed ✓
❌ 💊 22 мая 2/21         ← coke closed ✓
🟢 🧪 22 мая              ← analyses closed (rejection date) ✓
🟢 🤒 22 мая              ← treatment closed ✓
🔴 🥼 22 мая              ← doctor rejected ✓
  ❝ Камни в почках. ❞
🟢 🥼🥼 22 мая            ← doctor_2nd closed (rejection date) ✓
```

Both 🧪 and 🥼🥼 close as `CLOSED_SUCCESS` (🟢) — normal closure, not negative.

### Root cause

`global_stop_on_doctor_rejection` (`analysis_service.py:648-715`) creates cancel events for: period, coke, treatment, other, DIF, flight. It does NOT handle analyses or doctor_2nd.

The per-stage computes ignore the `CONTACT_REJECTED` event that GLOBAL STOP already creates:
- `compute_analyses` handles: `ACTION_SCHEDULED(analysis)`, `ACTION_EXTENDED`, `ANALYSIS_SUBMITTED`, `ACTION_CANCELLED(no_show)` — no `CONTACT_REJECTED`
- `compute_doctor_2nd` handles: `ACTION_SCHEDULED(analysis/doctor_2nd)`, `ANALYSIS_DONOR_RESULT` — no `CONTACT_REJECTED`

### Fix — add `CONTACT_REJECTED` handling to 2 per-stage computes

No new events needed. `CONTACT_REJECTED` is already created by GLOBAL STOP. The compute functions just need to process it.

**`compute_analyses.py`** — add after the `ACTION_CANCELLED` block (after line 100):

```python
        elif et == EventType.CONTACT_REJECTED:
            if state.kind == TrackBStageKind.ACTIVE:
                chain_ids = set()
                appointment_event_id = None
                state = AnalysesState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    appointment_date=state.appointment_date,
                    is_retake=state.is_retake,
                    closed_at=ev.created_at.date(),
                    submitted_at=state.submitted_at,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                )
```

**`compute_doctor_2nd.py`** — add after the `ANALYSIS_DONOR_RESULT` block (after line 103):

```python
        elif et == EventType.CONTACT_REJECTED:
            if state.kind == TrackBStageKind.ACTIVE:
                active_event_id = None
                state = Doctor2ndState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    scheduled_date=state.scheduled_date,
                    closed_at=ev.created_at.date(),
                )
```

Both use `CLOSED_SUCCESS` → renders as `🟢` on the card.

The `if state.kind == TrackBStageKind.ACTIVE` guard ensures: if the track was already closed before rejection (e.g. doctor_2nd already gave verdict), the rejection doesn't overwrite the existing closed state.

### Why not add events in `global_stop_on_doctor_rejection`?

The event `CONTACT_REJECTED` already exists and carries the rejection date. Adding MORE events (ACTION_CANCELLED for analyses, ANALYSIS_DONOR_RESULT for doctor_2nd) would be redundant — two events closing the same track. Processing `CONTACT_REJECTED` directly is cleaner and consistent.

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/compute_analyses.py` | Add `CONTACT_REJECTED` → `CLOSED_SUCCESS` handler |
| `potential/services/track_state/compute_doctor_2nd.py` | Add `CONTACT_REJECTED` → `CLOSED_SUCCESS` handler |
| `tests/potential/services/track_state/test_compute_analyses.py` | Test: CONTACT_REJECTED closes ACTIVE analyses |
| `tests/potential/services/track_state/test_compute_doctor_2nd.py` | Test: CONTACT_REJECTED closes ACTIVE doctor_2nd |

### Spec sync

Update `docs/potential/doctor-1st-flow.md` §GLOBAL STOP — add: analyses and doctor_2nd are also closed by `CONTACT_REJECTED` event.

---

## Bug 3 — Treatment prolong (✏️ Изменить) stage 2 calendar missing track line + entered text

### Problem

Treatment prolong compound flow: sub-card 🤒 → ✏️ Изменить → LLM text → **calendar**. The calendar screen shows only header + «Выбери дату» without the treatment track line and entered text.

**Current:**
```
🐣 Шоира Нуриллаева
24 лет 📍 Ферганская

🐣 Сурмама + донор

«Выбери дату»
```

**Expected:**
```
🐣 Шоира Нуриллаева
24 лет 📍 Ферганская

🐣 Сурмама + донор

🟡 🤒 23 мая через 1 дн.
❝ пить эутирокс 30 дней по 1 табл 200мг ❞

«Выбери дату»
```

### Root cause

`treatment_prolong_flow.py:115-121` calls `show_stage2_calendar` WITHOUT `track_context` and `full_ru_override`/`full_uz_override`. Same pattern as S42 Bug 6 (verdict_treatment) and S44 Bug 3 (analyses_reschedule) — both were fixed, this one was missed.

### BEFORE (`treatment_prolong_flow.py:115-121`)

```python
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
        )
```

### AFTER

```python
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="treatment",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
        )
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py` | Add 3 params to `show_stage2_calendar` call |

---

## Summary — all bugs in S45

| Bug | Problem | Fix location |
|---|---|---|
| Bug 1 | 🥼🥼 verdict buttons (🟢/🔴) silently fail without 🥼 verdict | `Doctor2ndState` + `compute_doctor_2nd` + 2 handlers — use `scheduled_event_id` |
| Bug 2 | GLOBAL STOP doesn't close 🧪 and 🥼🥼 | `compute_analyses` + `compute_doctor_2nd` — handle `CONTACT_REJECTED` → CLOSED_SUCCESS |
| Bug 3 | Treatment prolong calendar missing track line + entered text | `treatment_prolong_flow.py` — add `track_context` + `full_ru/uz_override` to `show_stage2_calendar` |
