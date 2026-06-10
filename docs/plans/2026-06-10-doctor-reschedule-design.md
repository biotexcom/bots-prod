# Design — doctor 1st / doctor 2nd reschedule button (potential, Track B)

Date: 2026-06-10. Status: designed, owner-approved (behaviour + layouts locked in chat with Ruslan).
Phase name: `doctor-reschedule`. Project: potential.

## 0. TL;DR for a fresh session

Track B's doctor stages (🥼 doctor 1st, 🥼🥼 doctor 2nd / donor) have NO reschedule action — if the girl asks to move her doctor appointment, the manager has no button. Add `[📅 Перенести]` to both doctor sub-cards behaving EXACTLY like every other reschedule in потенциальные (period / analyses / DIF / flight / другое): compound 2-stage flow (reason text → LLM normalize → confirm/✏️ → calendar → new date), `ACTION_EXTENDED` chained to the active schedule event, `extension_count+1`, reason overwritten on repeat, reason shown as the expandable quote on BOTH the main card line AND the потенциальные list line. All buttons stay BLUE (`styled_button` default `primary`). No migration, no schema change.

## 1. Owner-locked decisions

1. **Behaviour = exact copy of the existing reschedules** ("тут всё то же самое"). Reference implementation: `handlers/track_b/analyses_reschedule_flow.py` (compound text→LLM→confirm→calendar, stage-1 SAVE writes ZERO DB events, stage-2 writes the event — handlers.md §37).
2. **Available only while the stage is ACTIVE** (appointment scheduled, no verdict yet) — same as every other reschedule; the sub-card only exists in ACTIVE, so placement on the sub-card enforces this for free.
3. **Doctor-2nd keyboard becomes the canonical 2×2** (was 3 buttons):
```
[✅ Подходит]   [📅 Перенести]
[◀ Назад]      [❌ Не подходит]
```
4. **Doctor-1st keyboard (owner-corrected layout)** — verdicts row, then reschedule+reject row, `[◀ Назад]` LAST alone:
```
[✅ Подходит]   [🤒 Лечение]
[📅 Перенести] [❌ Не подошла]
[◀ Назад]
```
5. **All buttons BLUE** — `styled_button(...)` default `style="primary"`, identical to every existing sub-card (`sub_doctor_1st.py` docstring "all BLUE" stays true).
6. **Reason surfaces on the main card AND the list** — mirror analyses exactly: the ACTIVE doctor line (`🟡/🟠 🥼 <date>`) carries `full_ru/full_uz` ONLY when `extension_count > 0`, rendered as `<blockquote expandable>` by the shared TrackLine consumers (main card + list winner line). Before the first reschedule — no quote (matches `track_b_analyses_line.py:33-34` / `track_b_stage_view.py::build_analyses_active_line`).
7. **Button label reuses the canonical pair** `📅 Перенести` / `📅 Ko'chirish` (VERBATIM as in `period_templates.py:63` / `track_c.py:57`) — new per-feature template methods (templates are per-feature; no cross-feature import).

## 2. Current state (code map, verified 2026-06-10)

- Sub-cards: `render/sub_doctor_1st.py` (4 buttons: VERDICT_OK / VERDICT_TREATMENT / RESULT_BACK / VERDICT_REJECTED), `render/sub_donor_verdict.py` (3: DONOR_OK / DONOR_REJECTED / DONOR_BACK). No reschedule action exists (`TrackBSubAction` has none for doctors; system/track-b.md §sub-cards states it explicitly).
- Folds: `services/track_state/compute_doctor_1st.py` / `compute_doctor_2nd.py` understand ONLY `ACTION_SCHEDULED(kind=doctor_1st|doctor_2nd)` → ACTIVE and `ANALYSIS_RESULT` / `ANALYSIS_DONOR_RESULT` (chained by `previous_event_id`) → CLOSED_*. `ACTION_EXTENDED` is NOT handled (analyses' own ACTION_EXTENDED is ignored by doctor folds — S44 per-stage independence preserved via the `previous_event_id` chain).
- Models: `models/doctor_1st_state.py` / `doctor_2nd_state.py` have NO `extension_count` / ACTIVE-reason `full_ru/full_uz` fields (full_* exists only on doctor-1st rejection).
- Lines: `render/track_b_doctor_1st_line.py` / `track_b_doctor_2nd_line.py` (main card) and `render/track_b_stage_view.py::build_doctor_1st_active_line` / `build_doctor_2nd_active_line` (list winner) pass NO full_* today.
- Reference flow: `analyses_reschedule_flow.py` — `TextInputLLMConfig` + `start_cli_normalization` + `handle_confirm_callback` + `show_stage2_calendar` + service write + `repost_main_card_fresh`; stage-1/2 CANCEL re-renders the source sub-card via `state.set_state(None)` (handlers.md §33/§34/§37).
- Service: `AnalysisService` (`AnalysesRescheduler` narrow Protocol) writes `ACTION_EXTENDED(previous_event_id, new_appointment_date, full_*)`.
- Sub-menu dispatch: `submenu_handler.py` routes 🥼/🥼🥼 by `card.<stage>.kind` — ACTIVE → sub-card. Unchanged.

## 3. Target behaviour

- New `TrackBSubAction` values: `DOCTOR1_RESCHEDULE`, `DONOR_RESCHEDULE` (callback-only strings, ≤64-byte budget fine).
- Two new flows `doctor_1st_reschedule_flow.py` / `doctor_2nd_reschedule_flow.py` — structural copies of `analyses_reschedule_flow.py` with their own SG (4 states), per-action prompts (`ActionPrompts` additions, imperative RU/UZ for the text step + a question for the calendar step — handlers.md §39), `track_context` for the flow screen, and the no-active-appointment race guard (`*_reschedule_no_active_appointment` WARN + `state.clear()`, mirror `analyses_reschedule_flow.py:205-213`).
- Service: extend `AnalysisService` with `reschedule_doctor_1st` / `reschedule_doctor_2nd` (or one method + kind param — Plan decides) exposed via a narrow Protocol (DI rule 14); writes `ACTION_EXTENDED(previous_event_id=<active schedule event id>, new_scheduled_date, full_ru, full_uz)`. Payload key name: follow the per-stage convention (`new_appointment_date` analyses / `new_expected_date` period / `new_end_date` другое) → `new_scheduled_date` for doctors; record it in `system/events-catalog.md` (ACTION_EXTENDED entry) — Plan re-checks the catalog wording.
- Folds: `compute_doctor_1st` / `compute_doctor_2nd` learn `ACTION_EXTENDED` chained to the ACTIVE schedule (`previous_event_id == active_event_id`): update `scheduled_date`, re-chain `active_event_id` to the extension event id (so the verdict's `previous_event_id` chain keeps working — ANALYSIS_RESULT written AFTER a reschedule must close the stage; verify how analyses re-chains and mirror EXACTLY), `extension_count+1`, overwrite `full_ru/full_uz`. Events with non-matching `previous_event_id` stay ignored (per-stage independence).
- Models: `Doctor1stState` / `Doctor2ndState` += `extension_count: int = 0`, ACTIVE-reason `full_ru/full_uz` (default ""). NOTE `Doctor1stState` already carries rejection `full_*` for CLOSED_NEGATIVE — keep ONE pair of fields (ACTIVE = reschedule reason, CLOSED_NEGATIVE = rejection reason; they never coexist) — Plan confirms no render reads both.
- Renders: both keyboards per §1 layouts; ACTIVE lines in `track_b_doctor_1st_line.py` / `track_b_doctor_2nd_line.py` / `track_b_stage_view.py` carry full_* when `extension_count > 0` (analyses pattern verbatim).
- Verdict handlers' `previous_event_id`: verdict flows must reference the CURRENT chain head (the latest extension event id), not the original schedule id — check how verdict writers obtain it today (they read `card.doctor_1st.scheduled_event_id`?) and make the fold expose the chain head so verdicts after a reschedule still close the stage. THIS IS THE ONE REAL INTEGRATION RISK — Plan must add an explicit test: schedule → reschedule → verdict closes.

## 4. Files affected (File Map)

- `potential/features/potential_pipeline/callbacks.py` — 2 new `TrackBSubAction` values.
- `potential/features/potential_pipeline/handlers/track_b/` — `doctor_1st_reschedule_flow.py`, `doctor_2nd_reschedule_flow.py` (+ `__init__.py` wiring), entry filters on the new actions.
- `potential/features/potential_pipeline/render/sub_doctor_1st.py`, `sub_donor_verdict.py` — keyboards per §1.
- `potential/features/potential_pipeline/render/track_b_doctor_1st_line.py`, `track_b_doctor_2nd_line.py`, `track_b_stage_view.py` — full_* on ACTIVE when extended.
- `potential/features/potential_pipeline/templates/` — `doctor_1st_templates.py` (+ donor templates): `btn_reschedule` (`📅 Перенести` / `📅 Ko'chirish` VERBATIM), `ActionPrompts` additions; UZ-branch tests mandatory (templates rule 11).
- `potential/models/doctor_1st_state.py`, `doctor_2nd_state.py` — extension_count + ACTIVE full_*.
- `potential/services/track_state/compute_doctor_1st.py`, `compute_doctor_2nd.py` — ACTION_EXTENDED handling.
- `potential/services/` analysis service + `services/protocols.py` — rescheduler methods/Protocol; provider wiring if a new Protocol slice is added.
- Tests mirroring each (folds, flows via MockTelegramBot, renders, E2E happy path schedule→reschedule→verdict, race guard, drift-locks pick up new states automatically: content-filter registration for `waiting_input`, CANCEL StateFilter, flow `*_started`/`*_completed` events).
- Specs (FINAL task): `docs/potential/track-b.md` (manager) + `docs/potential/system/track-b.md` (system) + `system/events-catalog.md` ACTION_EXTENDED row. No new spec file — doctor stages already live in the track-b pair.
- NO migration, NO DB change, NO new Redis keys.

## 5. Edge cases

- **Race: verdict lands while the reschedule flow is open / stale keyboard** — stage-2 guard re-fetches the card; no ACTIVE schedule → WARN + `state.clear()` + no event (mirror analyses). Finalized card modes are already guarded by the card-mode popup dispatch.
- **Repeat reschedule** — chains off the latest extension (`previous_event_id` = chain head), `extension_count+1`, reason overwritten (analyses semantics).
- **Verdict after reschedule MUST still close the stage** — chain-head exposure (§3 last bullet); explicit test required.
- **CONTACT_REJECTED force-close while doctor ACTIVE** — `compute_doctor_*` force-close behaviour unchanged; an extension event before the force-close is harmless (state already CLOSED at fold end).
- **Doctor-1st treatment-suppression invariant** (`track_b_doctor_1st_line.py:39-44`) — only touches CLOSED lines; reschedule touches ACTIVE — no interaction.
- **Donor age-limit popup** — entry-picker concern only; untouched.
- **Cancel at any step** — re-renders the SOURCE sub-card (`fire_and_forget` render of sub_doctor_1st / sub_donor_verdict), `state.set_state(None)` preserving FSM data (handlers.md §33).
- **Двойной клик / throttle** — ThrottleMiddleware + events_isolation already cover; nothing new.

## 6. Out of scope

- Reschedule on CLOSED doctor stages (no business meaning — verdict already given).
- Any change to verdict flows' UX, treatment, analyses, track A/C/D.
- Backfill of historical events.

## 7. Drafted spec changes (finalized as Execute's FINAL task)

- **`docs/potential/track-b.md` (manager)**: doctor-1st and doctor-2nd sub-card mock-ups gain the reschedule button per §1 layouts (English mock-ups, labels via emoji+English word "📅 Reschedule"); behaviour paragraph: reschedule asks a reason, tidies it, confirms, then a calendar; the doctor line shows the reason in the expandable quote after a reschedule (card AND list); available only while the visit is waiting for a verdict. RU/UZ table rows: `📅 Перенести / 📅 Ko'chirish` + the two new prompts (UZ VERBATIM from code at finalize).
- **`docs/potential/system/track-b.md`**: update the two "no reschedule action" sentences (§doctor-1st, §doctor-2nd), keyboards (5/4 buttons), fold paragraphs (+ACTION_EXTENDED chained, chain-head re-chaining, extension_count), models, line full_* rule, new flow files in the file table.
- **`docs/potential/system/events-catalog.md`**: ACTION_EXTENDED row gains `kind=doctor_1st|doctor_2nd` context / `new_scheduled_date` key.

## 8. Logging

Per-flow `*_started`/`*_completed` (drift-locked), `flow_run_id`, business events only (BehaviourLogMiddleware captures raw). New WARN events: `doctor_1st_reschedule_no_active_appointment`, `doctor_2nd_reschedule_no_active_appointment`. Fold debug events mirror existing (`doctor_1st_rescheduled`).
