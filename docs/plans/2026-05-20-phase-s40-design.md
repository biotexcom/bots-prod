# Phase S40 — Track B S36 compliance fixes (design)

## Goal

Fix all discrepancies between S36 design spec and current code, found during S39 manual testing + 7-agent audit.

**Source of truth:** `docs/plans/2026-05-19-phase-s36-design.md`

---

## Bug 1 — `🧪🥼🤒` button GREEN when should be BLUE

**What happens:** After all 4 Track B stages are non-ACTIVE, the main card `🧪🥼🤒` button still shows GREEN.
**Root cause:** `main_card.py:210-218` — `_is_track_b_any_stage_active(track_b)` has fallback `track_b.kind not in _INACTIVE_KINDS` reading OLD monolithic kind.
**Fix:** Migrate 4 functions to read `card.analyses.kind`, `card.treatment.kind`, `card.doctor_1st.kind`, `card.doctor_2nd.kind`:
- `_is_track_b_any_stage_active` (line 210) — remove `track_b.kind` fallback
- `compute_track_b_btn_style` (line 221) — accept `card` instead of `track_b`
- `count_active_actions` (line 174) — use migrated function
- `is_any_track_active` (line 243) — same

---

## Bug 2 — Program choice title formatting

**What happens:** Title shows `Выбери программу:` (plain text, colon).
**S36 spec (line 69):** `«<b>Выбери программу</b>»` (guillemets + bold).
**Fix:**
- `analysis_templates.py` → `ProgramChoiceTemplates.screen_title()`: return `_t(ru="«<b>Выбери программу</b>»", uz="«<b>Dasturni tanlang</b>»")`
- `program_choice.py` → verify `edit_message` uses `parse_mode="HTML"`

---

## Bug 3 — Calendar/input screens have NO track lines in header

**What happens:** All 10 Track B flows show compact header without track lines.
**Fix:** Add `track_context` to `make_flow_screen_builder()`:

| Flow file | track_context |
|---|---|
| `analyses_picker.py` | `"analyses"` |
| `analyses_reschedule_flow.py` | `"analyses"` |
| `analyses_result_reschedule_flow.py` | `"analyses"` |
| `analyses_cancel_flow.py` | `"analyses"` |
| `treatment_prolong_flow.py` | `"treatment"` |
| `treatment_cancel_flow.py` | `"treatment"` |
| `verdict_treatment_flow.py` | `"analyses"` |
| `verdict_rejected_flow.py` | `"analyses"` |
| `donor_verdict_rejected_flow.py` | `"doctor_2nd"` |
| `donor_verdict_ok.py` | `"doctor_2nd"` |

Also fix `analyses_picker.py` entry function — replace old `_title_text` ("Назначить анализы / В какой день она придёт?") with `build_flow_screen_text(card=card, track_context="analyses")` + standard date prompt.
Also fix `donor_verdict_ok.py` `enter_donor_verdict_picker` — add card header with track lines.

---

## Bug 4 — BACK/CANCEL navigate to main card instead of submenu

| File | Function | Current | Correct |
|---|---|---|---|
| `program_choice.py` | `handle_program_choice_back` | `fire_and_forget_card_render` | `fire_and_forget_sub_track_b_menu_render` |
| `analyses_picker.py` | cancel handler | `fire_and_forget_card_render` | `fire_and_forget_sub_track_b_menu_render` |

---

## Bug 5 — `set_program_type` is set-once, should be upsert

**S36 spec (line 122):** "Re-selection: program_type **overwritten**."
**Root cause:** DB function `005_set_program_type_function.sql` has `WHERE program_type IS NULL`.
**Fix — new migration:**
```sql
CREATE OR REPLACE FUNCTION call_bot.set_program_type(
  p_contact_id bigint, p_program_type text
) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
  IF p_program_type NOT IN ('surrogate', 'surrogate_donor') THEN
    RAISE EXCEPTION 'invalid program_type: %', p_program_type
      USING ERRCODE = 'check_violation';
  END IF;
  UPDATE call_bot.contacts
  SET program_type = p_program_type
  WHERE id = p_contact_id
    AND (program_type IS NULL OR program_type != p_program_type);
  RETURN FOUND;
END; $$;
```
Update docstrings: `analysis_service.py:622`, `repositories/protocols.py:121`, `services/protocols.py:396`.

---

## Bug 6 — Missing yellow circle 🟡 on analyses track line

**Investigation needed.** `build_analyses_lines` (line 23) DOES call `status_circle`. Check if `card.analyses.appointment_date` is populated correctly by `compute_analyses`.

---

## Bug 7 — "🟢 Пришла" saves immediately without calendar

**S36 spec (line 287):** `🟢 Сдала → calendar → CLOSED_SUCCESS`
**Root cause:** `analyses_submit.py:62` — `submitted_at=business_today()` hardcoded.
**Fix:** Convert to calendar picker (pattern: `coke_finish_picker.py`). Service already accepts `submitted_at: date`.

---

## Bug 8 — "❌ Не пришла" saves immediately without calendar

**S36 spec (line 289):** `❌ Не пришла → LLM → calendar → CLOSED_NEGATIVE`
**Root cause:** `analyses_cancel_flow.py:51-52` — only `waiting_input`, no `waiting_date`.
**Fix:** Convert to compound 2-stage (LLM → calendar). Service already accepts `cancel_date: date | None`.

---

## Bug 9 — Doctor 1st ACTIVE renders WRONG sub-card (crash)

**Crash:** `assert state.submitted_at is not None` in `sub_analyses_result.py:43`.
**Root cause:** `submenu_handler.py:261-268` calls `fire_and_forget_sub_analyses_result_render` for doctor_1st.
**S36 spec (lines 294-307):** Doctor_1st sub-card has 4 buttons:
```
🟢 Подходит  │ 🤒 Лечение
◀ Назад      │ ❌ Не подходит
```
**Fix:** Create NEW `render/sub_doctor_1st.py` with:
- Header: `build_subcard_header(card)` + `status_circle(card.doctor_1st.scheduled_date)` + `🥼 {date}`
- 4 buttons: `VERDICT_OK("🟢 Подходит")`, `VERDICT_TREATMENT("🤒 Лечение")`, `BACK("◀ Назад")`, `VERDICT_REJECTED("❌ Не подходит")` — all BLUE
- New templates: `SubDoctor1stTemplates` with `btn_ok() → "🟢 Подходит"`, `btn_rejected() → "❌ Не подходит"`
Update `submenu_handler.py:261` to call new render.

---

## Bug 10 — REMOVED (correct behavior — new analyses cycle resets downstream)

---

## Bug 11 — Doctor 2nd "❌ Не подходит" saves without calendar

**S36 spec (line 2853):** `❌ Не подходит → LLM → calendar → downgrade`
**Root cause:** `donor_verdict_rejected_flow.py` — only `waiting_input`, no `waiting_date`.
**Fix:** Compound 2-stage. Service already accepts `donor_expected_at: date`.

---

## Bug 12 — 🟢 Готова (treatment) triggers analyses retake instead of CLOSED_SUCCESS

**S36 spec (line 319):** `🟢 Готова → treatment CLOSED_SUCCESS → main card`
**Root cause:** `sub_treatment.py:75` maps `btn_done()` to `TrackBSubAction.TREATMENT_RETAKE`. Handler `treatment_retake_picker.py:29` calls `enter_analyses_picker(is_retake=True)` — starts NEW analyses cycle instead of closing treatment.
**Fix:** Create new handler for TREATMENT_DONE action:
1. New callback action `TREATMENT_DONE` (or reuse `TREATMENT_RETAKE` and change handler)
2. Handler: calendar picker → pick completion date → `treatment_completer.complete_treatment(completion_date=chosen.date())` → render main card
3. Need new service method or verify existing one handles `ACTION_COMPLETED(kind=treatment)`

---

## Bug 13 — GLOBAL STOP doesn't force-close other tracks

**S36 spec (lines 237-244):** Doctor_1st ❌ Не подходит must force-close ALL active tracks: Period→CANCELLED, Coke→STOPPED, Treatment→CLOSED, DIF→closed, Flight→closed, Other→closed.
**Root cause:** `analysis_service.py:563-613` — `global_stop_on_doctor_rejection` only writes 2 events: `ANALYSIS_RESULT(rejected)` + `CONTACT_REJECTED`. Does NOT close other tracks.
**Fix:** Expand `global_stop_on_doctor_rejection` to:
1. Fetch all active track states
2. Write force-close events for each active track (Period, Coke, Treatment, DIF, Flight, Other)
3. All events in ONE `append_many` call (atomic)

---

## Bug 14 — Verdict flows use wrong event chain → doctor_1st NEVER closes

**Root cause:** `verdict_ok.py:67`, `verdict_treatment_flow.py:216`, `verdict_rejected_flow.py:88` all read `card.track_b.submitted_event_id` — this is the ANALYSES SUBMISSION event ID, NOT the doctor_1st scheduling event ID.
`compute_doctor_1st.py:52` checks `prev != active_event_id` (the doctor_1st ACTION_SCHEDULED event). Since `submitted_event_id ≠ active_event_id`, the ANALYSIS_RESULT event is **silently ignored** — doctor_1st can NEVER transition from ACTIVE to CLOSED.
**Fix:**
1. Add `scheduled_event_id` field to `Doctor1stState` model (`doctor_1st_state.py`)
2. Populate in `compute_doctor_1st` from `ACTION_SCHEDULED(kind=doctor_1st)` event
3. Verdict handlers read `card.doctor_1st.scheduled_event_id` instead of `card.track_b.submitted_event_id`

---

## Bug 15 — `donor_verdict_ok` doesn't upgrade program_type

**S36 spec (line 3030):** "When doctor_2nd says 🟢 Подходит, `program_type` is set to `surrogate_donor` regardless of current value."
**Root cause:** `donor_verdict_ok.py:109-152` — `handle_donor_verdict_ok_save` only calls `recorder.record_donor_verdict(verdict="ok")`, never calls `set_program_type`.
**Fix:** After `record_donor_verdict`, call `program_type_setter.set_program_type(contact_id=..., program_type="surrogate_donor")`. Inject `ProgramTypeSetter` into handler.

---

## Bug 16 — Button labels: "Готова" vs "Подходит" for doctor sub-cards

**S36 spec (line 298):** Doctor_1st: `🟢 Подходит`. Doctor_2nd: `🟢 Подходит`.
**Code:** `SubAnalysesResultTemplates.btn_verdict_ok()` returns `🟢 Готова` (line 160). `SubDonorVerdictTemplates.btn_donor_ok()` returns `🟢 Готова` (line 672).
**Fix:** New dedicated templates in Bug 9 fix (`SubDoctor1stTemplates.btn_ok() → "🟢 Подходит"`). For doctor_2nd: update `SubDonorVerdictTemplates.btn_donor_ok()` to `"🟢 Подходит"`.

Doctor_1st `❌` emoji: keep `🔴 Не подходит` per user decision. Doctor_2nd: update to `❌ Не подходит` per S36.

---

## Bug 17 — Missing ⚠️ in overdue doctor_1st line

**S36 spec (line 303):** Overdue shows `🟠 🥼 ⚠️ N дн. назад`.
**Root cause:** `track_b_doctor_1st_line.py:35` — `format_date_with_relative("🥼", ..., warn=False)`. Should be `warn=True`.
**Fix:** Change `warn=False` → `warn=True` on line 35.

---

## Bug 18 — `treatment_reschedule_flow.py` is dead code

**S36 spec (lines 309-322):** Treatment sub-card has 4 buttons: Готова, Изменить, Назад, Не лечится. NO Перенести.
**Code:** No button fires `TREATMENT_RESCHEDULE`, but the flow + router registration exist.
**Fix:** Remove `treatment_reschedule_flow.py` and its router from `handlers/__init__.py`. Remove `TreatmentRescheduleSG` from `_TEXT_INPUT_GROUPS`.

---

## Bug 19 — ❓ Другое always passes `is_retake=True`

**Root cause:** `program_choice.py:192` — `_default_enter_picker(callback, state, int(contact_id), True)`.
**Fix:** Check `card.analyses.kind`: if EMPTY → `is_retake=False`, if CLOSED_SUCCESS/CLOSED_NEGATIVE → `is_retake=True`. Need to fetch card or pass kind from caller.

---

## Bug 20 — "Пришла" vs "Сдала" button label

**S36 spec (line 281):** `🟢 Сдала`. Code: `🟢 Пришла`.
**Fix:** `analysis_templates.py` → `SubAnalysesWaitingTemplates.btn_arrived()`: change `_t(ru="🟢 Пришла", uz="🟢 Keldi")` to `_t(ru="🟢 Сдала", uz="🟢 Topshirdi")`.

---

## Bug 21 — `donor_verdict_ok` calendar: wrong cancel label + missing header

**S36 spec (Screen 21e):** Cancel button `◀ Отмена`, calendar shows header + `🥼🥼` track line.
**Code:** `donor_verdict_ok.py:81` uses `◀ Назад`, `enter_donor_verdict_picker` shows only title without header.
**Fix:**
- Template `DonorVerdictOkTemplates.btn_cancel()` → `"◀ Отмена"`
- `enter_donor_verdict_picker` → use `build_flow_screen_text(card=card, track_context="doctor_2nd")` for header
- `make_flow_screen_builder(track_context="doctor_2nd")` in router config

---

## Files affected (summary)

| File | Bugs |
|---|---|
| `render/main_card.py` | 1 |
| `templates/analysis_templates.py` | 2, 16, 20 |
| `handlers/track_b/program_choice.py` | 2, 4, 19 |
| `handlers/track_b/analyses_picker.py` | 3, 4 |
| `handlers/track_b/analyses_reschedule_flow.py` | 3 |
| `handlers/track_b/analyses_result_reschedule_flow.py` | 3 |
| `handlers/track_b/analyses_cancel_flow.py` | 3, 8 |
| `handlers/track_b/treatment_prolong_flow.py` | 3 |
| `handlers/track_b/treatment_cancel_flow.py` | 3 |
| `handlers/track_b/verdict_treatment_flow.py` | 3, 14 |
| `handlers/track_b/verdict_rejected_flow.py` | 3, 14 |
| `handlers/track_b/verdict_ok.py` | 14 |
| `handlers/track_b/donor_verdict_rejected_flow.py` | 3, 11 |
| `handlers/track_b/donor_verdict_ok.py` | 3, 15, 21 |
| `db/migrations/potential/NNN_update_program_type_function.sql` | 5 |
| `services/analysis_service.py` | 5, 13 |
| `repositories/protocols.py` | 5 |
| `services/protocols.py` | 5 |
| `services/track_state/compute_analyses.py` | 6 (investigate) |
| `handlers/track_b/analyses_submit.py` → rewrite as picker | 7 |
| `handlers/__init__.py` | 7, 8, 9, 18 |
| `render/sub_doctor_1st.py` (NEW) | 9, 16 |
| `handlers/track_b/submenu_handler.py` | 9 |
| `models/doctor_1st_state.py` | 14 |
| `services/track_state/compute_doctor_1st.py` | 14 |
| `render/sub_donor_verdict.py` | 16, 21 |
| `render/track_b_doctor_1st_line.py:35` | 17 |
| `handlers/track_b/treatment_reschedule_flow.py` | 18 (DELETE) |
| `handlers/track_b/sub_treatment.py` | 12 |
| `handlers/track_b/treatment_retake_picker.py` | 12 (rewrite or delete) |
| Tests for each changed file | All bugs |
