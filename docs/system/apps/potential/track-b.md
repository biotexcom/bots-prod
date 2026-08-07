# System — Track B (analyses, doctor 1st, treatment, doctor 2nd)

Technical twin of the `potential-track-b` skill. Source of truth: `potential/`
code. Cross-links: `system/events-catalog.md` (event payloads), `system/main-card.md`
(submenu colours, anketa gate), `system/card-modes.md` (the doctor-rejected mode),
`system/db-schema.md` (`candidate_events`).

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| `🧪🥼🤒` main-card dispatch (anketa gate + program branch) | `handlers/card.py` → `handlers/track_b/submenu_handler.py` (the live path is the S32 submenu only) |
| Submenu 4-stage dispatch + `◀ Назад` | `handlers/track_b/submenu_handler.py::create_analyses_menu_router` |
| 🧪 entry — buttonless producer dialog (1c; program screen + entry calendar are GONE) | `handlers/track_b/producer_dialog.py` (`enter_producer_dialog`) — full spec: `producer-dialog.md` |
| 🧪 ACTIVE stage — the same buttonless dialog (1d: the manual submit / reschedule / cancel flows are deleted; everything runs through the brain's tools) | `handlers/track_b/producer_dialog.py` |
| 🥼 / 🥼🥼 — conversations, not screens (fix-2 T22: every doctor screen, picker, verdict button and reschedule flow is deleted; the stage press enters the SAME dialog, ◀ is the only button) | `handlers/track_b/submenu_handler.py` → `producer_dialog.py::enter_producer_dialog` |
| 🤒 done / prolong (✏️) / cancel + the doctor-prescribed treatment entry | `handlers/track_b/treatment_done_picker.py`, `treatment_prolong_flow.py`, `treatment_cancel_flow.py`, `verdict_treatment_flow.py` (`enter_conveyor_treatment` — kept for 🤒, its doctor-screen entry filter is gone) |
| Sub-card renderers | `render/sub_treatment.py`, `sub_track_b_menu.py` |
| Correspondence thread under the card (`[Ответить]` / `[Прочитано]`, word-links) | `render/thread_message.py::build_thread_view` + `handlers/track_b/thread.py` — full spec: `producer-dialog.md` |
| List/card lines | `render/track_b_analyses_line.py`, `track_b_doctor_1st_line.py`, `track_b_doctor_2nd_line.py`, `track_b_treatment_line.py`; list winner line via `render/track_b_stage_view.py` (icons from `render/action_icon.py`) |
| Event-write orchestration | `services/analysis_service.py::AnalysisService` — 6 live methods (treatment complete/prolong/cancel, verdict-treatment + conveyor-treatment, `set_program_type`); the 8 manual doctor/verdict writers were DELETED 2026-07-29 on the owner's word (their legacy rows still fold — `database.md` §19) |
| Per-stage folds | `services/track_state/compute_analyses.py`, `compute_doctor_1st.py`, `compute_doctor_2nd.py`, `compute_treatment.py`, `analysis.py` (`parse_iso_date`) |
| Models | `models/analyses_state.py`, `doctor_1st_state.py`, `doctor_2nd_state.py`, `treatment_state.py` |
| Templates | `templates/track_b_menu.py`, `doctor_1st_templates.py`, `analysis_templates.py` |

## Four independent stages (per-stage kind = `TrackBStageKind`: EMPTY / ACTIVE / CLOSED_SUCCESS / CLOSED_NEGATIVE)

Each stage folds independently from the same event list (S44 per-stage independence — `ACTION_SCHEDULED(kind=analysis)` is ignored by the doctor/treatment folds, etc.). The submenu (`submenu_handler.py`) dispatches each button by `card.<stage>.kind`:

| Stage | EMPTY/CLOSED → | ACTIVE → |
|---|---|---|
| 🧪 analyses | anketa gate → `enter_producer_dialog` (EMPTY and CLOSED_* enter the SAME buttonless brain dialog — `producer-dialog.md`) | sub-card: always the waiting render (ACTIVE always implies not-submitted) |
| 🥼 doctor 1st | `enter_producer_dialog` (fix-2 change 15 — the picker and the sub-card are deleted) | the same dialog |
| 🤒 treatment | ф6 T12 (GRILL-9): a conveyor cure-first girl with a pending 🤒 plan step (`_first_pending_treatment_step(card.verdict_plan)`) opens `enter_conveyor_treatment` — the SAME `VerdictTreatmentSG` flow seeded with `conveyor_mode` + the code-resolved verdict id/step; stage 2 records ONE stamped `ACTION_SCHEDULED{verdict_event_id, plan_step}` (no legacy `ANALYSIS_RESULT` pair). No pending step → popup `popup_treatment_not_active` (blocked) as before. | `sub_treatment` |
| 🥼🥼 doctor 2nd | `enter_producer_dialog` (fix-2 change 15 — the picker, the popup-by-cause gate and the sub-card are deleted; the donor age/rejection gates live in the brain's tools, `mcp_producer_tools.py::_donor_rejected_blocked` / `_donor_age_blocked`) | the same dialog |

Anketa gate (`get_missing_anketa_fields`, dispatcher + submenu): 8 fields — name, age, city, phone, height, weight, cesarean, children (blood NOT required). Missing → `popup_validation_required(missing)`. The program is set by the BRAIN via `set_switch_program` inside the producer dialog (1c) — the old age-branched program screen and the silent `SURROGATE` default are gone.

## Event model per stage (cross-check `system/events-catalog.md`)

**Analyses** (`compute_analyses.py`): `ACTION_SCHEDULED(kind=analysis, appointment_date, is_retake)` → ACTIVE; `ACTION_EXTENDED(previous_event_id, new_appointment_date)` chained reschedule (full_ru/full_uz **overwritten**, `extension_count+1`); `ANALYSIS_SUBMITTED(submitted_at[, result_date])` → CLOSED_SUCCESS (no auto-jump to doctor); `ACTION_CANCELLED(reason_code=no_show, cancel_date)` → CLOSED_NEGATIVE. A `CONTACT_REJECTED` while ACTIVE force-closes it to CLOSED_SUCCESS.

**Doctor 1st** (`compute_doctor_1st.py`): `ACTION_SCHEDULED(kind=doctor_1st, scheduled_date)` → ACTIVE; `ACTION_EXTENDED(previous_event_id ∈ chain, new_scheduled_date, full_*)` chained reschedule via the shared `EventChain` (`track_state/analysis.py`) — `scheduled_date` updated, `extension_count+1`, ACTIVE-reason `full_*` **overwritten**, and `scheduled_event_id` MOVES to the new chain head so the 5 verdict writers chain to the newest event with no code change; closes on `ANALYSIS_RESULT` whose `previous_event_id` is ANY id in the schedule chain (so a verdict carrying a pre-reschedule stale id still closes): `verdict=rejected` → CLOSED_NEGATIVE; `verdict in {ok, treatment_needed}` → CLOSED_SUCCESS; unknown verdict → WARN + ignored. (fix-2 change 15: there is no sub-card keyboard — the stage press enters the dialog.)

**Treatment** (`compute_treatment.py`): opened by `ACTION_SCHEDULED(kind=treatment, end_date, full_*)`; `ACTION_EXTENDED(new_end_date)` overwrites text (`extension_count+1`); `ACTION_CANCELLED(reason_code=not_treated, cancel_date)` → CLOSED_NEGATIVE (`closed_at` reads payload `cancel_date`, fallback `created_at`); `ACTION_CANCELLED(reason_code=treatment_completed, completion_date)` → CLOSED_SUCCESS.

**Doctor 2nd / donor** (`compute_doctor_2nd.py`, NOT program-gated — the dead `program_type` param was removed in smart-normalizer P4, so a pure `donor` exposes 🥼🥼 exactly like a `surrogate_donor`): `ACTION_SCHEDULED(kind=doctor_2nd)` → ACTIVE; `ACTION_EXTENDED(previous_event_id ∈ chain, new_scheduled_date, full_*)` chained reschedule via the same `EventChain` mechanics as doctor-1st (head re-chaining, `extension_count+1`, ACTIVE-reason `full_*` overwritten — the rejection reason stays in `donor_full_*`, the pairs never coexist); closes on `ANALYSIS_DONOR_RESULT` whose `previous_event_id` is ANY id in the chain: `verdict=ok` → CLOSED_SUCCESS (`donor_verdict_at` set); `verdict=rejected` → CLOSED_NEGATIVE (carries `donor_full_*`). A `CONTACT_REJECTED` while ACTIVE force-closes it to CLOSED_SUCCESS (it was the 1st doctor that rejected, not the donor verdict) and resets the chain — historical rows only, nothing writes that event since fix-2. (fix-2 change 15: no sub-card keyboard; the closed card line renders `🔴 🥼🥼`, `track_b_doctor_2nd_line.py`.)

## The treatment auto-transition (the only auto-chain)

`AnalysisService.record_verdict_treatment` writes **two events atomically** via `EventBulkWriter.append_many`, order load-bearing:
1. `ANALYSIS_RESULT(verdict=treatment_needed, full_*)` — closes 🥼 as success.
2. `ACTION_SCHEDULED(kind=treatment, end_date, full_*)` — opens 🤒 ACTIVE.
The per-stage folds read events in `(created_at, id)` order, so swapping them would corrupt state. This is the sole place one click opens another action.

**Render invariant (`track_b_doctor_1st_line.py:39-44`):** while treatment is ACTIVE *and* the doctor verdict was `treatment_needed`, the closed `🟢 🥼` doctor line is suppressed (`build_doctor_1st_lines` returns `[]`) — the active `🤒` line stands in for the verdict. The `🟢 🥼` line reappears once treatment closes. A plain `ok` verdict (no treatment) keeps `🟢 🥼` visible at all times.

## Doctor-1st rejection — the GLOBAL STOP has no writer since fix-2

The manual rejection path died with its flow (change 15), and its writers were DELETED 2026-07-29 on the owner's word: `record_verdict_rejected` + `global_stop_on_doctor_rejection` (the `ANALYSIS_RESULT(verdict=rejected)` + `CONTACT_REJECTED(reason_code=doctor_reject)` pair + the conditional force-close of period/coke/treatment/Другое/DIF/flight), alongside `record_verdict_ok`, `record_donor_verdict`, `save_doctor_{1st,2nd}_appointment`, `reschedule_doctor` and `apply_donor_ok_program` — with their narrow Protocols and provider slices. A CONVEYOR rejection writes `doctor_verdict(kind=rejected)` via `adapters/doctor_sink.py`: the stage line closes `🔴` with the bold label (change 16), the verdict is supersede-able (§4.16-B5 latest-wins), and NO `CONTACT_REJECTED` cascade fires — the card still LOCKS through the computed `ConduitGates.full_stop` door (reversible: a donor try or a superseding verdict lifts it), and archiving stays the manager's own decision. `compute_card_mode` still folds historical `CONTACT_REJECTED` rows → `CardMode.REJECTED`; the legacy rejection-pair fold stays pinned by `tests/apps/potential/scenarios/analyses_seed.py::seed_analysis_verdict_rejected_pair` (cross-link `system/card-modes.md`).

**Known-drift confirmation (design item):** `doctor_reject_reused` does NOT exist as a `candidate_events` rejection path. The real rejection writes `CONTACT_REJECTED` with `reason_code=doctor_reject` (`ReasonCode.DOCTOR_REJECT`). `doctor_reject_reused` is only an **archive** `reason_code` produced by the archive flow (see `system/terminal.md`), not a Track B event.

## Program type

`ProgramTypeSetter.set_program_type` (asyncpg upsert, returns "changed?") is called from the producer's MCP tools — `set_switch_program` (brain-initiated) and `send_to_lab` review [10] (persists the dispatched program when the brain skipped the explicit set); both apply the deterministic donor gates in CODE (B10 rejection first via `is_donor_rejected`, then the `DONOR_AGE_MAX_INCLUSIVE` age check on passport DOB, else anketa age) — see `producer-dialog.md`. `program_type` has THREE values — `surrogate` / `surrogate_donor` / `donor` (`ProgramType` enum; migration `potential/002_program_type_donor.sql` widened both the CHECK and the `set_program_type` RPC). B7: the LATEST analyses-round statement wins (any direction).

**Program-choice screen — RETIRED (1c).** `program_choice.py` is deleted; the brain collects the program in the buttonless dialog. The B10 precedence (rejection first, then age) lives on in `mcp_producer_tools.py::_donor_rejected_blocked` / `_donor_age_blocked`.

**The program wall (primary-and-transition §4.3).** From the round's FIRST ACCEPTED analysis
`set_switch_program` refuses REGARDLESS of `decided_by` (`mcp_producer_tools.py::_run_set_switch_program`
→ `ProducerMsg.SWITCH_AFTER_PRIMARIES`), and `send_to_lab` refuses a program that differs from the
persisted column (`_program_locked` → `ProducerMsg.SEND_PROGRAM_LOCKED`) — without that second belt
the review-[10] auto-persist above would be a switch backdoor past the wall. See «Primaries» below.

**Effective program (B5).** The display-time helper moved render→services: `potential/services/track_state/effective_program.py::compute_effective_program(program_type, events)` (+ `latest_donor_verdict`); `render/program_line.py` is now a thin `Contact`-based shim over it (≈15 render call sites unchanged, no render-layer import cycle). A latest donor `rejected` downgrades the EFFECTIVE program to `surrogate` WITHOUT touching the stored column; a pure `donor` keeps `donor` on approval. `AnalysisService.apply_donor_ok_program` was DELETED 2026-07-29 (its caller `donor_verdict_ok.py` died in change 15); a rejected donor verdict writes NOTHING to the column — the downgrade is display-only (P3).

## Primaries — the cycle's program authority

One cycle has ONE set of PRIMARIES: the first panel the girl gives — сурмама, донор, or the two
combined. The owner's word is «первичные», and the code says PRIMARY too.

**The boundary is the round's FIRST ACCEPTED analysis** (owner 2026-08-01, «от первого принятого»),
never her arrival and never an upload. A duplicate, unreadable or foreign file fills no slot and so
never flips it — by construction, since the milestone rides the slot fill.

| Side of the boundary | Who owns the program |
|---|---|
| before the first accept | the MANAGER — define, change, combine through the brain dialog, exactly as before |
| from the first accept | her DOCTOR — the manager relays; the tools refuse |

**The one fact.** `services/track_state/primaries.py::compute_primaries(events) -> PrimariesState`
folds the mirrored milestone `analysis_accepted` (see `events-catalog.md`). `PrimariesState.started`
keys on `first_send_id`, never on `started_on` — a malformed `accepted_on` must not leave the wall
open. It is the ONLY reader of that event: a second accepted-counter anywhere reds
`tests/apps/potential/drift_locks/test_one_boundary.py`. lab-topic-dialog block E CONSUMES this
fold; it never builds a twin.

**Cycle-scoped.** The fold RESETS on `ADDED_TO_PIPELINE` (the `fresh_cycle` lifecycle precedent) —
a girl re-entering потенциальные starts with clean program authority. Standing DOCTOR blocks do NOT
reset: they live in `effective_program.py` (`is_surrogate_rejected` / `is_donor_rejected`) and are
lifted only by a newer ruling from that doctor, latest-wins.

**The lift path.** The doctor's own surface is never gated: `program_switched_by_doctor`
(`adapters/doctor_sink.py`) flips the column, and `deliver_to_doctor` carries her wish across
freely. Only then does the manager dispatch under the new program.

**The entry guard (§4.5).** `mcp_producer_tools.py::_program_gate` — shared by `send_to_lab`,
`set_switch_program` and `ask_doctor` — refuses a program the responsible doctor has already closed:
`is_surrogate_rejected` blocks `surrogate` + `surrogate_donor`
(`ProducerMsg.SURROGATE_REJECTED_FINAL`), `is_donor_rejected` blocks the donor family
(`DONOR_REJECTED_FINAL`), including a CROSS-verdict pronounced off a partial panel. Because the gate
is shared, a formal re-ask is refused too — deliberate (the f9 pre-entry precedent); free
correspondence is never gated.

**The top-up (§4.6/§4.7).** Past the boundary a new round is a ДОСДАЧА: `send_to_lab` passes
`carry_from_send_id=PrimariesState.last_accepted_send_id`, and the lab seeds the panel from that
round's final snapshot re-cut for the new program, so she is asked only for the diff — in ANY lab.
The send is stamped `ordered_duty` (`services/duty_routing.py` — by the plan step's doctor, else by
the side a doctor-authorized transition ADDED), and `services/doctor_dispatch.py` routes the
collected round to THAT doctor with the other doctor's conclusion attached, as a `round_kind`
`primary` for him. Measured panels: surrogate 35 · donor 12 · surrogate_donor 37 — a completed
surrogate girl transitioning to the combined program arrives 34/37 ticked, owing exactly `amh`,
`infection_smears`, `us_pelvis_afc`.

**The brain sees it.** `services/advisor_context.py::_render_current_state` adds
`program authority: her doctor …` to the MANAGER-scope STATE exactly when the boundary has passed,
so the producer brain can refuse in words before it ever reaches for the tool.

## Phase A changes (Bug 3 / 4 / 5 / 6 / 9b)

- **Bug 5/6 — sub-cards read their own per-stage fold.** `sub_analyses_waiting` reads `card.analyses`, `sub_treatment` reads `card.treatment`, `sub_donor_verdict` reads `card.doctor_2nd.scheduled_date` (was reading `track_b` — the cause of the silent crash / empty 2nd-doctor screen). The active circle on these comes from `active_circle(due, now)` (`render/track_line.py`) → strictly 🟡 (`due >= today`) / 🟠 (overdue), never a carried 🟢/❌. None of these renders takes a `state=` kwarg any more. **Cost:** each render gains a `None`-date graceful fallback (logs `*_no_date`, returns the header) instead of asserting — no silent fire-and-forget death.
- **Bug 9b — treatment cancel date.** `cancel_treatment_not_treated` gains `cancel_date: date`, persisted in the `ACTION_CANCELLED(not_treated)` payload (mirrors `cancel_analyses_no_show`). `compute_treatment` reads `payload.cancel_date`, falling back to `created_at` for pre-Bug-3 events. **Cost / why this way:** JSONB key add — no migration, no schema change; the `created_at` fallback is the price of backwards-read compatibility. `treatment_cancel_flow.py` is now a compound 2-stage flow (was text-only) mirroring `analyses_cancel_flow.py`; `TreatmentCancelSG` gains `waiting_date`.
- **Bug 3 — per-action prompts.** Every text step's prompt and every calendar `title_text` comes from `templates/action_prompts.py::ActionPrompts` (terse bold `<b>«…»</b>`), wired via `libs.templates.flows.static_prompt(...)` into `TextInputLLMConfig.prompt_text` / `DatePickerConfig.title_text`, and via `show_stage2_calendar(title_text=...)` for compound stage-2. The confirm card itself is still the shared CLI normalizer screen.

## Notes

- `AnalysisService` deliberately groups its methods on one domain (event-write orchestration) — documented exception to the patterns 7-method threshold; stateless pool-wrapper, no shared mutable state.
- Three writers emit `ACTION_EXTENDED`, each with its own date key in `extra=`: `prolong_treatment` → `new_end_date` (`analysis_service.py`), `reschedule_waiting` → `new_expected_date` (`period_service.py`), `reschedule_other` → `new_end_date` (`other_service.py`); the matching fold keys on the chain `previous_event_id`. (`reschedule_treatment` was deleted at fix-6 post-Execute and `reschedule_doctor` + its `DoctorRescheduler` Protocol on 2026-07-29 — both by owner order, both zero-caller; the doctor folds still READ legacy `new_scheduled_date` chains, `database.md` §19.) Since fix-5 T12 every writer builds that payload through the ONE builder `apps/potential/common/action_payload.py::extend_action_payload` (per-action date key + per-service fields ride `extra=`); a hand-built literal is an ast-grep gate error (`use-extend-action-payload`).
- **The ANALYSES track shows every reschedule reason, important or not (queue §6, T3).** `render/track_b_analyses_line.py::_active_line` passes `state.full_ru` / `state.full_uz` through UNCONDITIONALLY, so a manager never has to open История to learn why a girl was moved. The exception is ONE track wide by the owner's word: История and the DOCTOR lines keep F2-33, and `test_reason_importance.py::test_the_doctor_line_still_honours_f2_33` pins that boundary. The paragraph below describes the rule everywhere ELSE.
- **Every reschedule reason is STORED; `important` alone decides display (fix-5 F2-33 T7; author since fix-6 T5).** `full_ru`/`full_uz` are written on every `ACTION_EXTENDED`, and the render shows them only when the payload's `important` flag is true. Since fix-6 T5 the flag has an AUTHOR — the brain: a normalized reply carries `important: bool | None` (`_important_from_facts(parsed.facts)` / `reply.important` in `apps/potential/flows/text_input_cli.py`), threaded through the flows into the payload. `services/track_state/reason_flags.py::reason_is_important(payload)` is the ONE reader; a `None`/absent flag (brain silent, or any event written before fix-5) falls back to `bool(full_ru)`, so old cards render exactly as before.
- Doctor ACTIVE lines (`track_b_doctor_1st_line.py` / `track_b_doctor_2nd_line.py` / `track_b_stage_view.py` builders) carry `full_*` ONLY when `extension_count > 0` (analyses pattern) — main card AND list show the reschedule reason as the expandable quote after a reschedule.
- Models: `Doctor1stState` += `extension_count` (its existing `full_*` pair is REUSED: ACTIVE = reschedule reason, CLOSED_NEGATIVE = rejection reason — never coexist); `Doctor2ndState` += `extension_count`, `full_ru`, `full_uz` (NEW pair for the ACTIVE reschedule reason; rejection keeps `donor_full_*`).
- Doctor folds deliberately DIVERGE from analyses: they move `scheduled_event_id` to the chain head on extension (verdict writers depend on it); `compute_analyses` leaves `appointment_event_id` unset after an extension — do NOT "unify".

## ф4 conveyor blue-wait (doctor conduit)

`sent_to_doctor` (events-catalog) folds into `compute_doctor_1st/2nd` as an ACTIVE
`awaiting_conclusion` state (`apps/potential/models/doctor_{1st,2nd}_state.py`):
`sent_on` (Tashkent) + `send_id`. The card/list render the blue line
`🔵 🥼 {дата} ждём заключение [N дн.]` (`render/track_b_doctor_1st_line.py`,
`ReceiveTemplates.waiting_conclusion[_days]`). Close seatbelt:
`pending_doctor_verdict` (`services/track_state/pending_verdict.py`) blocks
`close_send` while a verdict is pending (`ProducerMsg.close_pending_verdict`, RU/UZ).
The doctor-side machinery is in `system/apps/doctor/core.md`.


## The admission question on the performer's line (change 16)

The dedicated question line is deleted (see «the question surface is gone»
below). An ADMISSION question — answered by a DECISION — paints the performer's
OWN line instead: `render/track_line.py::build_admission_question_line`, called
inside `build_doctor_1st_lines` / `build_doctor_2nd_lines`; the state still
comes from `compute_question_state` (the ONE fold). Detail:
`system/apps/doctor/questions.md`.

## «Вопрос лаборатории» (fix-5 T12)

The lab's own formal question, mirroring the doctor one a rung down. It rides
the ALREADY-EXISTING `LAB_MESSAGE` event with the doctor question's payload
shape plus `question: {"kind": "other", "performer": "lab"}` — one fold reads
both, so there is no new `EventType` member and no migration.

| Piece | File · symbol |
|---|---|
| The tool | `apps/potential/mcp_producer_tools.py::_run_ask_lab` (registered as `ask_lab`) |
| Shared delivery body | `mcp_producer_tools.py::_deliver_into_lab_topic` (also used by `deliver_to_topic`) |
| Fold | `services/track_state/question_state.py` — `QuestionPerformer.LAB` |
| Card render | none since fix-2 ledger 11 — the fold feeds the brain's STATE and the reply routing only |

Behaviour: the fold tracks the ask per performer (`host_active` still reads
`compute_analyses` — the fold that owns the stage — never re-derived); since
fix-2 ledger 11 it renders nothing on the card. The lab's reply
closes the question: the shipped reply resolution stamps `reply_to_event_id`, and
since the lab has no allow/deny to record, any reply closes it as ALLOWED with the
message text as the answer. A girl-less ask (`general=true`) rides the lab's
General topic and writes NO event, so it can never touch a card (rule C26).

The one-open-question belt survives on `ask_lab` ONLY
(`ProducerMsg.LAB_QUESTION_ALREADY_OPEN`): change 16 item 8 retired it for
`ask_doctor` — a follow-up to the doctor appends into the open question's
accordion instead of being refused.

## fix-2 — the two doctor screens became conversations (change 15)

Pressing 🥼 1-й врач or 🥼🥼 2-й врач enters the SAME buttonless brain dialog
🧪 enters (`submenu_handler.py::on_doctor_1st_stage` / `on_doctor_2nd_stage` →
`producer_dialog.py::enter_producer_dialog`) — EMPTY, CLOSED_* and ACTIVE alike.
◀ Назад is the only button anywhere on those surfaces.

Deleted with the screens: `render/sub_doctor_1st.py`, `render/sub_donor_verdict.py`,
`handlers/track_b/{verdict_ok,verdict_rejected_flow,donor_verdict_ok,
donor_verdict_rejected_flow,doctor_reschedule_flow,doctor_1st_entry_picker,
doctor_2nd_entry_picker}.py`, their routers and their state groups. Nothing
replaced them: the conveyor already writes the verdict (kind · motivation ·
reason_code · the full plan) via `adapters/doctor_sink.py` and dispatches her
automatically via `services/doctor_dispatch.py`.

`verdict_treatment_flow.py` SURVIVES with one door instead of two: its
`entry_filter` is None and `enter_conveyor_treatment` (called from
`submenu_handler.py` for the 🤒 track button) is the only entry. Deleting the
module would break 🤒 Лечение, which stays exactly as it is until conveyor 3.

**KNOWN GAP, by design — never patch it with a stub.** The 🤒 button on the
doctor screen was the only writer of `ACTION_SCHEDULED(kind="treatment")`
against a doctor's plan step, so a doctor-prescribed treatment step has no
manager-side launcher until conveyor 3 ships
(`feedback_conveyor_no_interim_stubs`). Pinned by
`test_doctor_screens_are_conversations.py::test_doctor_plan_treatment_step_stays_unlaunched`.

## fix-2 — the question surface is gone (ledger 11)

The card line «🔵 🥼 <дата> вопрос врачу», its `Вопрос:/Ответ:` expandable, the
closed-question rung of the 💤 idle line and the question rung of the LIST
ladder are all removed, together with `render/question_line.py` and the wordings
`question_to_doctor(_days)` / `question_to_lab(_days)` / `question_answer_full`.

The ladder rung is RE-MAPPED, not deleted: `build_b_winner_line` falls through
to the performer's own stage line, so a girl whose only live thing is an open
question still appears on the list (grill §5.10).

`services/track_state/question_state.py` is UNTOUCHED — the lab's «уже
спрошено» gate, the Q↔A pairing and the brain's STATE all still read it (the
doctor's gate died with change 16 item 8). Of its RENDER consumers only
change 16's admission line remains.
