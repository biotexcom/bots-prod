# Design — doctor 1st / doctor 2nd reschedule button (potential, Track B)

Date: 2026-06-10. Status: designed, owner-approved (behaviour + layouts locked in chat with Ruslan).
Phase name: `doctor-reschedule`. Project: potential.

> **MERGED PHASE (owner, 2026-06-10):** planned and executed TOGETHER with AD4
> (`docs/plans/2026-06-10-ad-leads-pool-only-design.md`) as ONE combined phase
> `ad4-doctor-reschedule` — one plan file
> `docs/plans/2026-06-10-ad4-doctor-reschedule.md` covers both (AD4 task groups
> FIRST, doctor-reschedule second; the two parts share no code, so task groups
> stay independent). Both design docs remain in force as written.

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
- **ONE parameterized flow factory, not two file copies (DRY, decided 2026-06-11).** A single `handlers/track_b/doctor_reschedule_flow.py` holds a small frozen config (SG class, entry `TrackBSubAction`, prompts, `track_context`, fold-field reader, service method, source sub-card render fn) + a `create_doctor_reschedule_router(config)` factory; two ~10-line configs produce the doctor-1st and doctor-2nd routers. The factory body mirrors `analyses_reschedule_flow.py` (4-state SG, per-action prompts — handlers.md §39, the no-active-appointment race guard `*_reschedule_no_active_appointment` WARN + `state.clear()`, mirror `analyses_reschedule_flow.py:205-213`). Stays in potential (uses RedisPotentialSession / repost_main_card_fresh) — NOT libs. Migrating the 5 older reschedule flows (analyses/period/DIF/flight/other) onto this factory is OUT of scope — note as a follow-up candidate in the plan.
- **Schedule-kind literals: NO new enum in this phase.** `payload.kind` values (`"doctor_1st"`, `"analysis"`, …) are persisted JSONB strings hardcoded across `analysis_service.py` + all folds today; a half-migration would mix enum and literals. The factory config carries the kind literal ONCE per stage. A repo-wide `ScheduleKind` StrEnum is a follow-up candidate, not this phase.
- Service: extend `AnalysisService` with `reschedule_doctor_1st` / `reschedule_doctor_2nd` (or one method + kind param — Plan decides) exposed via a narrow Protocol (DI rule 14); writes `ACTION_EXTENDED(previous_event_id=<active schedule event id>, new_scheduled_date, full_ru, full_uz)`. Payload key name: follow the per-stage convention (`new_appointment_date` analyses / `new_expected_date` period / `new_end_date` другое) → `new_scheduled_date` for doctors; record it in `system/events-catalog.md` (ACTION_EXTENDED entry) — Plan re-checks the catalog wording.
- Folds: `compute_doctor_1st` / `compute_doctor_2nd` learn `ACTION_EXTENDED` via the EXACT analyses mechanism (`compute_analyses.py:52-64`, verified 2026-06-10). **DRY: this becomes the 3rd copy of the chain mechanics (rule of three) — extract a tiny shared helper into `services/track_state/analysis.py`** (already the shared module: holds `parse_iso_date`) for the chain-membership/extend bookkeeping; each fold keeps building its OWN state class (no state abstraction). Mechanism: keep a `chain_ids: set[int]` seeded with the `ACTION_SCHEDULED` id; an `ACTION_EXTENDED` whose `previous_event_id ∈ chain_ids` is accepted, its OWN id added to the set, state stays ACTIVE with `scheduled_date` updated, `extension_count+1`, `full_ru/full_uz` OVERWRITTEN. The close check changes from `prev != active_event_id` to `prev ∈ chain_ids` — so a verdict referencing the ORIGINAL schedule id (e.g. stashed in a verdict flow's FSM before a concurrent reschedule) STILL closes the stage. On extension, `scheduled_event_id` in the ACTIVE state moves to the newest chain head (fresh verdict flows read `card.doctor_*.scheduled_event_id` — verified in all 5 verdict writers: `verdict_ok.py:70`, `verdict_treatment_flow.py:266`, `verdict_rejected_flow.py:122`, `donor_verdict_ok.py`, `donor_verdict_rejected_flow.py:124`). Events with non-matching `previous_event_id` stay ignored (per-stage independence).
- Models: `Doctor1stState` / `Doctor2ndState` += `extension_count: int = 0`, ACTIVE-reason `full_ru/full_uz` (default ""). NOTE `Doctor1stState` already carries rejection `full_*` for CLOSED_NEGATIVE — keep ONE pair of fields (ACTIVE = reschedule reason, CLOSED_NEGATIVE = rejection reason; they never coexist) — Plan confirms no render reads both.
- Renders: both keyboards per §1 layouts; ACTIVE lines in `track_b_doctor_1st_line.py` / `track_b_doctor_2nd_line.py` / `track_b_stage_view.py` carry full_* when `extension_count > 0` (analyses pattern verbatim).
- Verdict writers need NO code change: they keep reading `card.doctor_*.scheduled_event_id`, which the fold now moves to the chain head on every extension (previous bullet), and the close check accepts the whole `chain_ids` set anyway. THIS IS THE ONE REAL INTEGRATION RISK of the phase — the explicit schedule→reschedule→verdict tests in §5 are mandatory.

## 4. Files affected (File Map)

- `potential/features/potential_pipeline/callbacks.py` — 2 new `TrackBSubAction` values.
- `potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py` — ONE factory file + two configs (§3), both routers (+ `__init__.py` wiring: include both routers AND `content_mw.register(<SG>.waiting_input, ContentRule(text))` for BOTH new input states — the content-filter drift-lock fails otherwise), entry filters on the new actions.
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
- **Verdict after reschedule MUST still close the stage** — covered by the `chain_ids` set (§3): explicit tests required for BOTH (a) fresh verdict chained to the new head and (b) verdict carrying the pre-reschedule schedule id (stale FSM stash) — both close.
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
