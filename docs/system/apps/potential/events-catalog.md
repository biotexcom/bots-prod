# System — candidate_events catalog

The single source for every `candidate_events.event_type` and its payload keys.
Source of truth: `potential/models/enums.py::EventType`, the write sites
(`services/analysis_service.py`, `period_service.py`, `other_service.py`,
`dif_service.py`, `archive_service.py`, `callback_service.py`, `finale_service.py`,
`reassign_service.py`, `call_bot/services/pipeline_entry.py`), and the folds
(`services/track_state/*`). Cross-links: `system/db-schema.md` (table + indexes),
`system/logging-events.md`. Per-track twins reference this file instead of
re-listing events.

All events are append-only; fold order is `(created_at, id)`. `full_ru`/`full_uz`
are the LLM-normalized note shown in the expandable block. Read order matters for
the two-event transactions (the result/close event is written BEFORE the
follow-up).

## Lifecycle

| `event_type` | Key payload | Fold effect |
|---|---|---|
| `added_to_pipeline` | `disposition` (`wants_program`/`thinking`/`manually_added`), `previous_queue_return_event_id?`, `migrated_from_sheets?` | enters pipeline; 🆕 via `compute_is_fresh_cycle`. **No** unique index (re-entry allowed) |
| `contact_archived` | `reason_code` (`negative_event`/`auto_criteria`/`manager_custom`), `full_*`, `criteria_matched`, `original_lang`, `normalized_by_llm` | → ARCHIVED (unique) |
| `contact_returned_to_queue` | `reason_code`, `full_*`, `original_lang`, `normalized_by_llm`, `previous_event_id?` | → RETURNED_TO_QUEUE (unique) |
| `contact_joined_program` | `reason_code=joined`, `previous_coke_event_id`, `previous_analysis_event_id`, `joined_date?` | → IN_PROGRAM (unique) |
| `contact_not_joined_program` | `full_*` | legacy "did not fly" (unique); folds flight → not_flown |
| `contact_rejected` | `reason_code=doctor_reject`, `rejection_date?`, `full_*` | → REJECTED mode; force-closes active tracks |
| `contact_reassigned` | `to_manager_id`, `to_manager_name` | transfer (not a finalization) |

## Track A — period + coke

| `event_type` | Key payload | Effect |
|---|---|---|
| `action_scheduled` (kind=`period_waiting`) | `expected_date` | period WAITING |
| `action_scheduled` (kind=`coke_course`) | `start_date` | coke ACTIVE |
<!-- fix-5 F2-33 T7: `important` decides DISPLAY; the words are always stored.
     Written by the ONE builder `apps/potential/common/action_payload.py::extend_action_payload`;
     read by `services/track_state/reason_flags.py::reason_is_important`, which
     falls back to `bool(full_ru)` for every event written before the phase. -->
| `action_extended` (period chain) | `previous_event_id`, `new_expected_date`, `full_*`, `important` | reschedule period |
| `coke_extended` | `start_date?`, `full_*` | extend coke (+1; denominator 21×(1+ext)) |
| `action_completed` (`period_started`) | `period_date` | period STARTED |
| `action_completed` (`coke_course_finished`) | `end_date` | coke FINISHED |
| `action_cancelled` (`period_cancelled`) | `cancel_date`, `full_*` | period CANCELLED |
| `action_cancelled` (`stopped_coke`) | `stop_date`, `previous_event_id?`, `auto_trigger?`, `full_*` | coke STOPPED. Emitters: `period_service.stop_coke` (manual, `full_*`, no `auto_trigger`) · `dif_service.mark_dif_injected` (auto, `auto_trigger="dif_injected"` → Track A renders 🟢) · `global_stop_on_doctor_rejection` (1st-doctor reject cascade, no `auto_trigger` → ❌). **`mark_flown` (flight) NO LONGER emits this** (owner 2026-06-19). |

## Track B — analyses / doctor 1st / treatment / doctor 2nd

| `event_type` | Key payload | Effect |
|---|---|---|
| `action_scheduled` (kind=`analysis`) | `appointment_date`, `is_retake`, `previous_treatment_event_id?` | analyses ACTIVE |
| `action_extended` (analysis chain) | `previous_event_id`, `new_appointment_date` \| `new_result_date`, `full_*`, `important` | reschedule analyses / result |
| `analysis_submitted` | `previous_event_id`, `submitted_at`, `result_date?` | analyses CLOSED_SUCCESS |
| `action_cancelled` (`no_show`) | `previous_event_id`, `cancel_date`, `full_*` | analyses CLOSED_NEGATIVE |
| `action_scheduled` (kind=`doctor_1st`) | `scheduled_date` | doctor 1st ACTIVE |
| `analysis_result` (`verdict=ok`) | `previous_event_id`, `verdict_date?` | doctor 1st CLOSED_SUCCESS. LEGACY rows only since 2026-07-29 (writer deleted; the conveyor writes `doctor_verdict`); fold pinned by `analyses_seed.py::seed_analysis_verdict_ok` |
| `analysis_result` (`verdict=treatment_needed`) | `previous_event_id`, `full_*` | doctor 1st success **+** opens treatment (paired with the next row, atomic) |
| `action_scheduled` (kind=`treatment`) | `end_date`, `full_*` | treatment ACTIVE (written with the `treatment_needed` result) |
| `analysis_result` (`verdict=rejected`) | `previous_event_id`, `full_*` | doctor 1st CLOSED_NEGATIVE. LEGACY rows only — the manual writer (+ its `contact_rejected` global-stop pair) was deleted 2026-07-29; the conveyor writes `doctor_verdict` instead. Fold pinned by `analyses_seed.py::seed_analysis_verdict_rejected_pair` |
| `action_extended` (treatment chain) | `previous_event_id`, `new_end_date`, `full_*`, `important` | prolong / reschedule treatment |
| `action_cancelled` (`treatment_completed`) | `completion_date` | treatment CLOSED_SUCCESS |
| `action_cancelled` (`not_treated`) | `previous_event_id`, `full_*` | treatment CLOSED_NEGATIVE |
| `action_scheduled` (kind=`doctor_2nd`) | `scheduled_date` | donor verdict ACTIVE (surrogate_donor) |
| `action_extended` (doctor chain) | `previous_event_id`, `new_scheduled_date`, `full_*`, `important` | reschedule doctor 1st / 2nd (chain head moves; fold keys on `previous_event_id` — no stage in payload) |
| `analysis_donor_result` (`verdict=ok`) | `previous_event_id`, `donor_expected_at` | donor CLOSED_SUCCESS. LEGACY rows only since 2026-07-29 (`record_donor_verdict` deleted; the conveyor writes `doctor_verdict` on the donor duty) |
| `analysis_donor_result` (`verdict=rejected`) | `previous_event_id`, `donor_expected_at`, `full_*`/`donor_full_*` | donor CLOSED_NEGATIVE (does NOT global-stop). LEGACY rows only — same writer deletion |
| `sent_to_doctor` (ф4 conveyor) | `send_id`, `case_id`, `doctor_id`, `round_no`, `round_kind='primary'`, `duty` (`surrogate_verdict`\|`donor_verdict`), `slots[{slot_id,label_ru}]` | doctor 1st/2nd ACTIVE + `awaiting_conclusion` (blue 🥼 «ждём заключение»). Writer: `DoctorDispatchService`. Readers: folds (`compute_doctor_1st/2nd`), advisor HISTORY, detailed rows, funnel DOCTOR_1/2 |

## Track C — Другое

| `event_type` | Key payload | Effect |
|---|---|---|
| `action_scheduled` (kind=`other`) | `end_date`, `full_*` | OTHER_ACTIVE (description) |
| `action_extended` (other chain) | `previous_event_id`, `new_end_date`, `full_*`, `important` | reschedule |
| `action_completed` (`done`) | `completion_date` | CLOSED_SUCCESS |
| `action_cancelled` (`other_cancelled`) | `cancel_date`, `full_*` | CLOSED_NEGATIVE |

## Track D — DIF + flight

| `event_type` | Key payload | Effect |
|---|---|---|
| `dif_rescheduled` | `new_date`, `full_*` | DIF scheduled (also the no-prior-DIF entry) |
| `dif_injected` | `date` | DIF injected |
| `dif_skipped` | `skip_date`, `full_*` | DIF skipped |
| `flight_rescheduled` | `new_date`, `full_*` | flight scheduled (also the no-prior-flight entry) |
| `flown` | (created_at) | flew → JOINED |
| `not_flown` | `not_flown_date`, `full_*` | did not fly (not terminal) |

## Producer dialog (1c)

| `event_type` | Key payload | Effect |
|---|---|---|
| `sent_to_lab` | `send_id`, `lab_id`, `program`, `appointment_date`, `is_retake`, `passport_id`, `full_ru`/`full_uz`, `note_uz`, primary-and-transition additive `carry_from_send_id?` (the round this top-up was credited from — written only past the boundary, §4.6) + `ordered_duty?` (`surrogate_verdict`\|`donor_verdict` — which doctor ORDERED this round: the plan step's own doctor, else the side a doctor-authorized transition added; §4.7) | 🧪 ACTIVE — fold parity with `action_scheduled(kind=analysis)` (same chain anchor: `action_extended`/`analysis_submitted` chain on it); counted by the report funnel as an analyses-stage start |
| `contact_link_suspected` | `other_contact_id`, `matched_on` (list of `passport_no`/`dob`/`phone`), `confidence` (`exact` \| `partial`), `confirmed` (bool), `passport_id` | append-only identity link — NO merge, no fold effect; rendered in the advisor HISTORY |

## Receive loop (1d) — lab milestones + Q&A

Written by `apps/potential/adapters/lab_sink.py::EventCandidateLabSink` (the
lab→potential seam; send_id-anchored, idempotent per `(event_type, send_id)`)
and the manager tools in `mcp_producer_tools.py`. The fold branch is
`services/track_state/compute_analyses.py`; `_send_id_matches` ties each
milestone to the ACTIVE send.

| `event_type` | Key payload | Effect |
|---|---|---|
| `analysis_accepted` | `send_id`, `panel_item`, `accepted_on` | primary-and-transition §4.1 — written by `adapters/lab_sink.py::analysis_accepted` on the round's FIRST accepted analysis; the lab fires it on EVERY accepted file and `_write_milestone` keeps ONE row per send (idempotent, key `(contact_id, event_type, payload->>'send_id')`), so a lost first write self-heals on the next accept. Folded ONLY by `services/track_state/primaries.py::compute_primaries` — a second accepted-counter anywhere is a drift-lock failure (`tests/apps/potential/drift_locks/test_one_boundary.py`). It is the ONE boundary both this phase's program wall and lab-topic-dialog block E read |
| `lab_came` | `send_id`, `came_on` | analyses stays ACTIVE, `came_on` set → card 🔵 «сдаёт анализы» / «ждём результат N дн.» |
| `lab_no_show` | `send_id`, `on_date` | analyses CLOSED_NEGATIVE `lab_no_show` (empty `full_*`) → 🔴 flag until a manager resolves it |
| `analyses_collected` | `send_id`, `collected_on`, `deviations` (list of `{panel_item, name, value, unit, reference, flag, ref_version?, extraction_confidence?, needs_review?}` numeric entries + ф3 `{kind:"finding", panel_item, label, finding_text}` УЗИ entries) | analyses CLOSED_SUCCESS, keeps `send_id` → 🟢 + deviations accordion (finding renders `⚠️ {label}: {finding_text}`) |
| `blood_type_verified` | `value`, `file_id` | (ф3 §4.5, lab-written) audit trail behind the `contacts.blood_type` overwrite; read by nobody in the fold today (a future AI-verdict corpus consumes it); idempotent on `value` |
| `lab_message` | `send_id?`, `direction` (`lab`/`manager`/f7 `doctor` — a doctor→lab relay), `section=analyses`, `text_uz`, `text_ru`, `file_ids`, `reply_to_event_id?`; the f7 doctor-authored rows add `case_id`, `doctor_id`, `sender_name`, `topic_message_id`, `group_key`, `answers_topic_message_id?`; fix-5 T12: a MANAGER row may carry an additive `question: {kind, performer: "lab"}` key — that row IS the lab question and is an anchor `compute_question_state` folds, closed by a later `direction=lab` row whose `reply_to_event_id` names it | no fold state change; feeds the 💬 unseen counter + advisor HISTORY; a `question` row also drives the card's 🧪 question line |
| `doctor_message` | f7 (`adapters/doctor_sink.py::doctor_message`, `recipient='manager'` picks this type over `lab_message`): `direction` (`doctor`/`manager`), `section=doctor`, `case_id`, `doctor_id`, `text_ru` (+`text_uz` on lab-bound), `sender_name`, `file_ids`, `topic_message_id` (the doctor-topic quote anchor), `group_key`, `answers_topic_message_id?` (resolved from the m-anchor event) | no fold state change; feeds the 💬 badge and the correspondence thread — both from the ONE conversation fold (`services/track_state/conversation_state.py` → `render/thread_message.py`, fix-2 — the inbox items and the old `compute_unseen_*` counters are deleted) — and the doctor STATE `open questions:` fold (`adapters/doctor_history.py::_open_questions`). f9 §4.2: a manager row may carry an additive `question: {kind, program, repeat}` key — that row IS the pre-entry question and is the anchor `compute_question_state` folds |
| `repeat_entry_decision` | f7 §4.6 (`record_decision`, kind=`repeat_entry`): `answer` (`yes`/`no`/`when`), `when_date?` (ISO, iff `when`), `note?`, `case_id`, `round_no`, `clinician_id`, `clinician_kind` | registered MINIMALLY this phase: advisor HISTORY line + `_DOCTOR_EVENTS` scope; `detailed_rows`/`summary_tables` explicitly ignore it; folds no-op; f9 §4.6 added `question_event_id`, `full_ru`, `full_uz` (additive) so a ruling that ANSWERS a manager question rides the shared cascade and renders on her card |
| `pre_entry_decision` | f9 §4.6 (`record_decision`, kind=`pre_entry`): `question_event_id`, `case_id`, `program`, `answer` (`yes`/`no`), `when_date?`, `condition?`, `motivation` (REQUIRED on a deny), `note?`, `clinician_id`, `clinician_kind`, `dialog_id`, `full_ru`, `full_uz` | the doctor's ruling on a pre-entry question — read by `compute_question_state` (the ONE fold), the advisor HISTORY renderer and the `_DOCTOR_EVENTS` scope |
| `doctor_question_cancelled` | f9 §4.9: `question_event_id`, `full_ru`, `full_uz`, `dialog_id` | RETIRED by change 16 item 5 — NO writer since 2026-07-29. Pre-change rows still fold (the line returns to NONE, HISTORY keeps the reason) |
| `partner_messages_seen` | `section` (`analyses`/f7 `doctor`), `up_to_event_id` (the classic watermark — written when the read item is the OLDEST unread) OR f7 `seen_event_ids` (additive per-item list, Clarify 1) | clears 💬 for watermarked/listed message ids (never rendered); one pass in `track_state/fold.py::unread_partner_message_events` |
| `identity_check_pending` | `other_contact_id`, `matched_on` | main-card ⏳ identity-check-pending line until a newer `contact_link_suspected` OR `identity_refuted` for the same pair resolves it (fix-3) |
| `identity_refuted` | `other_contact_id`, `matched_on` | the manager's "no — a different person" answer (written by `record_identity_answer`, NOT confirm-gated). Suppression key for `identity_search` — the pair is never re-shown; clears the pending line; rendered in the advisor HISTORY (fix-3 §4.3) |
| `program_switched` | `program`, `prev_program`, `decided_by` (`manager`\|`doctor`), `full_ru`/`full_uz`, f7 additive `motivation?` (the doctor's WHY when written via `record_decision` kind=`program_switch` → `adapters/doctor_sink.py::program_switched_by_doctor`, which switches the column through `ContactPotentialRepository.set_program_type`) | the program COLUMN stays authoritative; written on an actual change by `set_switch_program` (reason required — and REFUSED from the round's FIRST ACCEPTED analysis, primary-and-transition §4.3; the refusal ignores `decided_by`, so a doctor-decided switch must ride his own `program_switched_by_doctor` surface. Arrival alone no longer closes it — between arrival and the first accept the switch is open again), the implicit `send_to_lab` switch (`decided_by=manager`, loud-but-non-fatal), or the f7 doctor decision. Fold effect: visible-reason overwrite only (fix-3 §4.12) — on a LIVE analyses stage `compute_analyses` replaces `full_ru`/`full_uz` with the switch reason and marks it important; kind, dates and send anchoring are untouched, and a reasonless switch changes nothing. A lab send whose panel is still EMPTY (ANNOUNCED or ARRIVED) is rebuilt for the new program by the mirror (primary-and-transition §4.4) |
| `sent_to_lab` (reschedule form) | + `supersedes_send_id` | closes the superseded round's chain and opens the new ACTIVE send |
| `action_cancelled` (`no_show`, after-red) | + `supersedes_send_id` | `close_send` resolution of a 🔴 `lab_no_show` → standard reasoned ❌ |

## Notes

- `EventType` values are persistent — renaming requires a data migration. The reason codes (`ReasonCode`) are likewise persisted.
- `reason_code=doctor_reject` is the real doctor-rejection code; the archive `doctor_reject_reused` reason is fictional (never written) — see `system/terminal.md`.
- The unique partial indexes on the four terminal events are listed in `system/db-schema.md`; `added_to_pipeline` deliberately has none.

## fix-2 — the conversation lane

- **`CONVERSATION_READ`** (new) — payload `{performer, up_to_event_id}`. Written
  by the thread's [Прочитано] (`handlers/track_b/thread.py`) and by the
  manager's own reply (`mcp_producer_tools.py::_mark_conversation_read` — C20,
  answering IS reading). Strictly PER PERFORMER: a lab read never closes a
  doctor thread (grill §5.1). The fold
  (`services/track_state/conversation_state.py`) takes each performer's
  watermark as the MAX of this event and the legacy pass.
- **`PARTNER_MESSAGES_SEEN`** — LEGACY. No writer emits it any more, and it
  stays READABLE forever: live girls carry it, and the conversation fold folds
  it in so already-read messages did not resurface on ship day (C13,
  `database.md` §20's graceful-fallback period).
- **`LAB_MESSAGE` / `DOCTOR_MESSAGE`** — two ADDITIVE payload keys (C14/C22):
  `performer` (`lab` / `doctor_1st` / `doctor_2nd`) stamped by every writer that
  knows the duty, and `file_kinds` (same index as `file_ids`). Legacy rows carry
  neither; the fold infers the performer (question program → `_performer_of`,
  then the lane default) and pads kinds to `document`.
