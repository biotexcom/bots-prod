# Potential — Logging Event Registry

> Analytics keys. Renaming any `event` breaks dashboards — add, never rename.

## Pipeline entry (call_bot → Потенциальные)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `pipeline_entry_started` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `telegram_id`, `source` (`disposition` \| `webapp`) |
| `pipeline_entry_added` | INFO | `call_bot.services.pipeline_entry` | `contact_id`, `disposition`, `event_id`, `source` (`disposition` \| `webapp`) |
| `pipeline_entry_failed` | ERROR | `call_bot.features.trainee.handlers.disposition` | `contact_id`, `telegram_id`, `disposition` |

## Normalizer (assistant text-input flow)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `claude_process_started` | INFO | `libs.llm.engine.claude_process_manager` | `tid`, `model` (`sonnet` \| `opus`), `resumed` (bool), `sid` (resumed session id \| None), `question` — one SDK `query()` per question; the resume decision is folded into this event (no separate `claude_session_resumed`) |
| `claude_process_stream_end` | INFO | `libs.llm.engine.claude_process_manager` | `tid`, `answer_len` |
| `claude_process_stream_error` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `error`, `subtype`, `api_error_status` (an error result/SDK exception on a FRESH attempt — the surface then classifies + logs at ERROR). `subtype` is grill G2's strong half: the turn-limit branch keys on a CLI string we do not own, so an upstream rename is visible here on its first hit |
| `claude_process_stream_timeout` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `idle_s` (per-read idle window elapsed → query closed, CLI reaped) |
| `claude_process_stdout_closed` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `answer_len` (stream ended without a result frame) |
| `claude_process_finished` | INFO | `libs.llm.engine.claude_process_manager` | `tid` (per-question exit — the SDK reaps the CLI in `query()`'s finally) |
| `claude_session_resume_failed` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `sid`, `error` — a TRUE resume failure. On a `retry_bare` surface: ONE silent fresh retry (never a banner). On a `fail_and_clear` surface it is followed by `claude_session_lost` |
| `claude_turn_limit` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `sid`, `subtype`, `max_turns` — the brain ran out of turns (vision-speed §4.10). The SESSION is healthy and is KEPT: no retry, no pointer write; the surface shows its banner and the manager's next message resumes the same session |
| `claude_session_lost` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `sid` — a TRUE resume failure on a `fail_and_clear` surface: the dead pointer + mirror are dropped so the next message rebuilds a full preamble instead of asking a bare question of a brain with no memory |
| `claude_session_cleared` | INFO | `libs.llm.engine.redis_session_store` | `surface` (`qa` \| `norm`), `tid`, `sid` — a §2.3 deletion boundary ran (confirm / cancel / entry / tab-leave) |
| `claude_transcript_appended` | DEBUG | `libs.llm.engine.redis_session_store` | `surface`, `sid`, `entries` (SDK mirror batch written to Redis) |
| `claude_transcript_loaded` | INFO | `libs.llm.engine.redis_session_store` | `surface`, `sid`, `entries` (resume hydration read) |
| `claude_mirror_append_failed` | WARNING | `libs.llm.engine.claude_process_manager` | `tid`, `error` — the SDK dropped a mirror batch after 3 retries (Redis blip): a memory hole, the turn itself is unaffected |
| `claude_surface_left` | INFO | `libs.llm.engine.claude_runner` | `tid` (catch-all cleanup ran: QA entry/leave, normalizer entry — cancels the runner, stops queries, DELETES the SDK session memory) |
| `claude_placeholder_send_failed` | ERROR | `libs.llm.engine.claude_runner` | `tid`, `error` (bot blocked before the placeholder could be sent — never silently die) |
| `claude_anim_edit_failed` | WARNING | `libs.llm.engine.claude_runner` | `tid`, `error` (cosmetic animation edit failed — animation stops, answer unaffected) |
| `claude_stream_error` | ERROR | `libs.llm.engine.claude_runner` | `task_name` (a fire-and-forget runner task crashed) |
| `normalizer_process_killed` | INFO | `libs.llm.engine.claude_process_manager` | `tid`, `model` (`sonnet` \| `opus`), `reason` (`cancel` — the only deliberate kill left; process-per-question reaps the rest) |
| `normalizer_cancel_kill` | INFO | `potential.middleware.normalizer_kill` | `tid` (a `fls:cancel` reaps any in-flight process AND clears the session memory) |
| `normalizer_claude_response` | INFO | `potential.flows.text_input_cli` | `tid`, `contact_id`, `response_text`, `is_clarification` |
| `reason_importance_judged` | INFO | `potential.flows.text_input_cli` | `tid`, `contact_id`, `important` (bool) — emitted only when the brain's FACTS carried a materiality call (fix-6 T5); silence = legacy fallback, no event |
| `normalizer_claude_error` | ERROR | `potential.flows.text_input_cli` | `tid`, `error`, `category` (#1–#6) — EVERY category → ERROR → error topic (severity routing removed, design §2.5) |
| `normalizer_translation_error` | ERROR | `potential.flows.text_input_cli` | `tid`, `contact_id`, `error`, `category` (#1–#6) — same all-errors-to-topic routing |
| `normalizer_task_failed` | ERROR | `potential.flows.text_input_cli` | `tid`, `contact_id` — last-resort guard around the normalization task: busy window left, generic recoverable banner shown |
| `normalizer_confirm_failed` | ERROR | `potential.flows.text_input_cli` | `tid`, `contact_id` — last-resort guard around the confirm/translate window: flow state restored, recoverable banner appended |
| `normalizer_confirm_memory_clear_failed` | ERROR | `potential.flows.text_input_cli` | `tid` — `clear_memory` housekeeping failed AFTER a confirmed save; the save proceeds (leftovers expire by TTL) |
| `normalizer_confirm_missing_contact` | ERROR | `potential.flows.text_input_cli` | `tid` — FSM wiped mid-flow: no save, session-expired reply sent |
| `normalizer_stale_flow_button` | INFO | `potential.flows.text_input_cli` + `potential.features.potential_pipeline.handlers.stale_flow_button` | `tid`, `step` (`edit` \| `cancel` \| `confirm`), `fsm_state` (the dead state or `None`) — a button on an EXPIRED note was pressed: keyboard stripped (best-effort), session-expired notice sent |
| `normalizer_cancel_kill_failed` | ERROR | `potential.middleware.normalizer_kill` | `tid` — stop/clear housekeeping failed on cancel; the Cancel handler STILL runs |
| `delete_cli_messages_failed` | WARNING | `potential.flows.text_input_cli` | `chat_id`, `count` — cleanup delete failed; stale LLM messages stay on screen |
| `claude_unknown_message` | DEBUG | `libs.llm.engine.claude_process_manager` | `tid`, `message_type` — future SDK message subtype dropped from the event surface (traced, never invisible) |
| `claude_process_stop_error` | ERROR | `libs.llm.engine.claude_process_manager` | a background stop task crashed (done-callback supervision) |
| `claude_stream_overwritten` | WARNING | `libs.llm.engine.claude_runner` | `tid`, `old_task` — one-runner-per-tid invariant breach made loud |
| `normalizer_input_received` | INFO | `potential.flows.text_input_cli` | `tid`, `contact_id`, `event_context` (English ACTION key), `raw_text`, `is_correction`, `ui_lang`, `prompt` (smart-normalizer Part A — the FULL untruncated prompt incl. the HISTORY block) |
| `advisor_context_failed` | ERROR | `potential.flows.text_input_cli` | `tid`, `contact_id` — the curator HISTORY/CURRENT STATE builder hit a DB blip; normalization DEGRADES to a history-less prompt (never a dead-end) |

## Track B — doctor reschedule

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `doctor_rescheduled` | INFO | `potential.services.analysis_service` | `stage` (`doctor_1st` \| `doctor_2nd`), `contact_id`, `telegram_id`, `event_id` |
| `program_choice_donor_rejected_blocked` | INFO | `potential.features.potential_pipeline.handlers.track_b.program_choice` | `telegram_id`, `contact_id` — B10: a donor button pressed while the latest 🥼🥼 verdict is a rejection (toast shown, no program write) |
| `program_choice_donor_age_blocked` | INFO | same | `telegram_id`, `contact_id`, `age` — a donor button pressed for a girl over 31 (toast shown) |
| `program_type_kept` | INFO | `potential.services.analysis_service` | `contact_id`, `telegram_id`, `program_type` — B5: a 🥼🥼 approval on a pure Донор keeps `donor` (no write) |
| `doctor_1st_reschedule_no_active_appointment` | WARNING | `potential.features.potential_pipeline.handlers.track_b.doctor_reschedule_flow` | `telegram_id`, `contact_id` — stage-2 race guard: verdict landed while the flow was open, nothing written |
| `doctor_2nd_reschedule_no_active_appointment` | WARNING | same | same |
| `doctor_1st_rescheduled` / `doctor_2nd_rescheduled` | DEBUG | `potential.services.track_state.compute_doctor_1st` / `compute_doctor_2nd` | `event_id`, `contact_id` (fold accepted an extension) |

## Потенциальные report (MCP1 — `report_potential` / 📊 button)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `report_built` | INFO | `potential.services.pipeline_report_service` | `start`, `end`, `girls_count`, `managers_count`, `size_bytes` — the .xlsx was built |
| `report_empty` | INFO | `potential.services.pipeline_report_service` | `start`, `end` — 0 girls in the window; a short text is sent, no file |
| `report_tool_file_sent` | INFO | `potential.mcp_tools` | `tid`, `start`, `end` — free-text path sent the .xlsx document |
| `report_tool_clarify` | INFO | `potential.mcp_tools` | `error` — a free-text window failed validation; the tool asks to clarify |

## Помощник (❓ QA assistant)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `qa_answer_sent` | INFO | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `answer` |
| `qa_claude_error` | ERROR | `qa.features.qa_assistant.handlers.handler` | `tid`, `question`, `error`, `category` — EVERY category → ERROR → error topic (severity routing removed, design §2.5) |
| `qa_empty_answer` | ERROR | `qa.features.qa_assistant.handlers.handler` | `tid`, `question` (empty model output — banner shown, lock freed) |
| `qa_task_failed` | ERROR | `qa.features.qa_assistant.handlers.handler` | `tid`, `question` — last-resort guard; the fallback banner is sent ONLY if no answer/banner was already delivered |
| `qa_all_processes_stopped` | INFO | `qa.features.qa_assistant.handlers.handler` | — (router shutdown) |

## Producer dialog (1c — the buttonless brain-conducted 🧪 surface)

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `brain_dialog_started` | INFO | `potential...track_b.producer_dialog` | `telegram_id`, `contact_id`, `flow_run_id` — 🧪 entry rendered, dialog open |
| `brain_dialog_turn` | INFO | `libs.flows.brain_dialog` | `flow_run_id`, `contact_id`, `prompt` (FULL), `reply` (FULL), `is_confirm` |
| `brain_dialog_claude_error` | ERROR | `libs.flows.brain_dialog` | `flow_run_id`, `error`, `category` — every category → error topic |
| `brain_dialog_turn_failed` | ERROR | `libs.flows.brain_dialog` | `flow_run_id` — last-resort guard: input reopened + generic banner |
| `brain_dialog_confirmed` | INFO | `libs.flows.brain_dialog` | `flow_run_id`, `reply`, `had_transport_error` — the C7 DB outcome IS present |
| `brain_dialog_completed` | INFO | `libs.flows.brain_dialog` | `flow_run_id` — on_success (collapse + clear) finished |
| `brain_dialog_outcome_missing` | ERROR | `libs.flows.brain_dialog` | `flow_run_id`, `reply` — ✅ ran but NO new event/program/passport (the C7 seatbelt) |
| `brain_dialog_confirm_failed` | ERROR | `libs.flows.brain_dialog` | `flow_run_id` — last-resort guard around the ✅ window |
| `brain_dialog_cancelled` | INFO | `potential...track_b.producer_dialog` | `telegram_id`, `contact_id`, `flow_run_id`, `card_gone` (True = contact vanished, submenu re-render skipped, entry message left stale) |
| `brain_dialog_success_render_failed` | ERROR | `libs.flows.brain_dialog` | `flow_run_id` — the ✅ outcome IS committed but the success render (card/collapse/Redis) broke; «Сохранено, но экран не обновился» sent, dialog ended (NOT the failure banner — it would invite a duplicating re-✅) |
| `brain_dialog_answer_discarded_stale_state` | INFO | `libs.flows.brain_dialog` | `flow_run_id`, `state` — manager left mid-answer; the computed reply dropped |
| `producer_capture_failed` | ERROR | `potential...track_b.producer_dialog` | `flow_run_id`, `contact_id` — C20 capture failed; turn NOT sent, banner shown |
| `producer_advisor_context_failed` | ERROR | `potential...track_b.producer_dialog` | `flow_run_id`, `contact_id` — HISTORY degrades to empty, dialog continues |
| `producer_tool_send_to_lab_started` / `_completed` / `_refused` | INFO | `potential.mcp_producer_tools` | `manager_id`, `contact_id`, full `args`; `_refused` carries `reason`; `_completed` carries `send_id`, `lab_id`, `is_retake` |
| `producer_tool_link_by_passport_started` / `_completed` | INFO | same | `manager_id`, `contact_id`, `passport_id`, `mrz_ok`, `linked_contact_id` |
| `producer_tool_set_switch_program_started` / `_completed` / `_refused` | INFO | same | `manager_id`, `contact_id`, `program` |
| `producer_tool_search_identity_started` / `_completed` | INFO | same | `manager_id`, `contact_id`, `found` |
| `producer_tool_send_lab_not_loaded` | ERROR | `potential.mcp_producer_tools` | `manager_id`, `contact_id`, `lab_id` — the lab passed the live-table seatbelt but is absent from the boot registry snapshot (restart pending; the DISTINCT `LabNotLoadedError`, raised before any insert); refused cleanly |
| `producer_link_passport_file_row_missing` | WARNING | `potential.mcp_producer_tools` | `manager_id`, `contact_id`, `telegram_file_id` — the C20 capture left no `files` row for this photo; passport saved without file linkage (capture bug signal) |
| `producer_tool_send_event_write_failed` | ERROR | `potential.mcp_producer_tools` | `manager_id`, `contact_id`, `send_id`, `lab_id` — the send row is committed but the SENT_TO_LAB event write failed; success returned (retry would duplicate), reconcile by hand |
| `identity_search_completed` | INFO | `potential.services.identity_search` | `passport_no`, `dob`, `phones` (the code-supplied LIST — fix-3), `found`, `truncated` (LIMIT 10 cap since queue §5 — the album bound) |
| `producer_tool_send_to_lab_completed` | INFO | `potential.mcp_producer_tools` | + `passport_id` (fix-3: the tool resolves the latest passport itself) |
| `producer_tool_set_switch_program_completed` | INFO | same | `program`, `decided_by`, `prev_program`, `updated` (fix-3 §4.5F) |
| `producer_tool_program_switched_write_failed` | ERROR | same | `manager_id`, `contact_id`, `send_id` — the implicit send-switch PROGRAM_SWITCHED write failed; send committed, success returned (fix-3) |
| `dif_blocked_by_program` | INFO | `potential...handlers.card` | `telegram_id`, `contact_id` — a 💉 DIF click on a donor / surrogate+donor program (fix-3 §4.5D) |
| `doctor_2nd_donor_blocked` | INFO | `potential...track_b.submenu_handler` | `telegram_id`, `contact_id`, `age`, `blocked_by` (`age`\|`doctor`) — fix-3 §4.5E (was `doctor_2nd_donor_age_blocked`) |
| `treatment_conveyor_entered` | INFO | `potential...track_b.verdict_treatment_flow::enter_conveyor_treatment` | `telegram_id`, `contact_id`, `plan_step` — ф6 T12: 🤒 opened the pending conveyor cure step (GRILL-9) |
| `analysis_conveyor_treatment_recorded` | INFO | `potential.services.analysis_service::record_conveyor_treatment` | `contact_id`, `telegram_id`, `scheduled_id`, `plan_step` — ф6 T12: ONE stamped ACTION_SCHEDULED (no legacy pair) |
| `facts_weekday_refused` | INFO | `potential...track_b.producer_dialog::on_confirm` | `flow_run_id`, `contact_id`, `directive`, `appointment_date` — ф6 T13 seatbelt: the FACTS date clashed with a named weekday; SEATBELT fed back, no commit |
| `passport_applied` | INFO | `potential.services.passport_service` | `contact_id`, `passport_id`, `passport_no`, `doc_type`, `name`, `dob`, `mrz_ok` |
| `dialog_collapse_started` / `_completed` | INFO | `libs.flows.dialog_collapse` | `chat_id`, `dialog_len`; `_completed`: `mode` (`edited` \| `reposted`), `deleted` |
| `analyses_sent_to_lab` | DEBUG | `potential.services.track_state.compute_analyses` | `event_id`, `contact_id` (fold accepted a SENT_TO_LAB) |

## Receive loop + badges (Conveyor-1d)

| Event | Level | Logger | Keys |
|---|---|---|---|
| `producer_tool_reschedule_send_started` / `_completed` / `_refused` | INFO | `potential.mcp_producer_tools` | `manager_id`, `contact_id`; `_completed`: `send_id`, `new_send_id` |
| `producer_tool_close_send_started` / `_completed` / `_refused` | INFO | same | `manager_id`, `contact_id`, `send_id` |
| `producer_tool_deliver_started` / `_completed` / `_refused` | INFO | same | `manager_id`, `contact_id`/`lab_id`, `send_id` |
| `producer_tool_mark_seen_completed` | INFO | same | `manager_id`, `contact_id`, `up_to_event_id` |
| `producer_tool_deliver_doctor_started` / `_completed` / `_refused` | INFO | same (f7 `deliver_to_doctor`) | `manager_id`, `contact_id`; `_completed`: `event_id`, `delivered_message_id` |
| `producer_tool_ask_doctor_started` / `_completed` / `_refused` | INFO | f9 §4.1 `ask_doctor` | `manager_id`, `contact_id`; `_completed`: `program`, `kind`, `topic_message_id`; `_refused`: `reason` |
| `pre_entry_decision_committed` | INFO | f9 §4.6 — the ruling landed | `contact_id`, `case_id`, `program`, `answer`, `question_event_id`, `event_id` |
| `inbox_item_marked_read` / `inbox_item_reply_started` | INFO | `potential...track_b.inbox` (f7 inbox items) | `manager_id`, `contact_id`, `group_key`, `section` |
| `inbox_read_no_contact` / `inbox_reply_no_contact` | WARNING | same — an item press with no opened card | `telegram_id` |
| `inbox_answered_bookkeeping_failed` | ERROR | `mcp_producer_tools.py::_close_answered_inbox_item` — the answer delivered, the seen/answered bookkeeping broke | `contact_id`, `manager_id` |
| `producer_tool_record_identity_answer_started` / `_completed` | INFO | same | `manager_id`, `contact_id`, `other_contact_id`, `answer` (`refuted`\|`pending`) — NOT confirm-gated (fix-3 §4.3) |
| `producer_tool_send_event_write_failed` (reused by reschedule) | ERROR | same | the NEW send is committed but the superseding SENT_TO_LAB write failed — success returned, reconcile by hand |
| `brain_dialog_outcome_mismatch` | ERROR | `potential...track_b.producer_dialog` | RETIRED with the ✅ model turn (fix-3 §4.6) — the FACTS cross-check that raised it is gone; kept here so an old log line is still readable |
| `identity_search_completed` | INFO | `potential.services.identity_search` | + `suppressed_refuted` (1d: refuted-pair suppression count) |
| `unseen_badge_failed` | WARNING | `call_bot.services.main_message_service` | `telegram_id` — the 💎 badge query blipped; anchor rendered without it |

Domain events written to `candidate_events`: `sent_to_lab`,
`contact_link_suspected`, the 1d receive set `lab_came` / `lab_no_show` /
`analyses_collected` / `lab_message` / `partner_messages_seen` /
`identity_check_pending` / `identity_refuted` / `program_switched` /
`sent_to_doctor` (ф4 conveyor dispatch mark), and the f7 set `doctor_message`
/ `repeat_entry_decision` (payloads in `events-catalog.md`).

ф4 conveyor dispatch (potential side): `doctor_dispatch_started` /
`doctor_dispatch_completed` / `doctor_dispatch_skipped_duplicate` (INFO) ·
`doctor_dispatch_failed` (ERROR — error topic; `reason` = `no_contact` /
`no_program` / `not_configured`) · `doctor_sweep_started` /
`doctor_sweep_completed` (INFO) · `doctor_dispatch_stuck` (ERROR — a girl
pending > 1 h) · `doctor_topic_sweep_started` / `doctor_topic_sweep_completed`
(INFO). Doctor-side events live in `system/apps/doctor/logging-events.md`.

**fix-1 F2-01 level policy (names UNCHANGED — they are analytics keys).**
`doctor_dispatch_failed`, `doctor_dispatch_stuck`, `doctor_sweep_item_failed`
and their forward twins (`doctor_forward_failed`, `doctor_forward_stuck`,
`doctor_forward_sweep_item_failed`) page at **ERROR only on the 0→1
transition or a CHANGED `reason`**; every repeat for the same row is **INFO**
(`DoctorDispatchService._page_row`). A success pops the row's memory and each
sweep prunes rows that left the pending set, so a genuinely new stall pages
afresh. Before this, 7 legacy rows × cron */5 emitted 14 ERROR lines every 5
minutes and drowned the error topic. The memory is process-local, so a restart
costs at most one extra page per stuck row.

fix-1 F2-28 passport intake (`mcp_producer_tools._reupload_document_as_photo`):
`passport_photo_normalized` (INFO, `photo_id` + `manager_id` + `contact_id`) ·
`passport_photo_normalize_failed` (WARNING, `reason` = `non_image_mime` /
`no_photo_sizes` / the Telegram error text) — a passport sent as a DOCUMENT is
re-uploaded as a PHOTO at save; a failure degrades to the original document id
and never blocks the save.

ф6 conveyor forward + entry (potential side, `services/doctor_dispatch.py`
unless noted): `doctor_forward_started` / `doctor_forward_completed` /
`doctor_forward_skipped_duplicate` (INFO, `contact_id` + `send_id`) ·
`doctor_forward_failed` (ERROR — error topic; `reason` = `no_primary_send`) ·
`doctor_forward_stuck` (ERROR — a forward pending > 1 h) ·
`doctor_forward_sweep_item_failed` (ERROR/exception) — the T8 donor-slice
forward to doctor 2. ~~`doctor_donor_try_recorded`~~ and
~~`doctor_donor_try_forward_missing_payload`~~ are RETIRED at fix-5 T14 with the
donor-try node (F2-68 case-3) — `adapters/donor_try_sink.py` is deleted. The
forward now carries ALL of the cycle's submissions, not a donor slice. ·
`producer_tool_plan_step_ignored` (INFO, `reason` = `no_verdict` / f7 `out_of_range`) —
`mcp_producer_tools.py` T11 plan-step stamp · `verdict_treatment_no_scheduled_event`
(WARNING) — `handlers/track_b/verdict_treatment_flow.py` conveyor treatment
entry (T12). Doctor-side donor-tool events live in
`system/apps/doctor/logging-events.md`.

## fix-5 (conveyor-2-fix-5) — new events

- `card_door_blocked` (INFO) — `handlers/card.py::_blocking_popup`. Fields: `action`
  (the pressed `CardAction` value) + `cause` (`pre_entry_stop` / `rejected_stop`);
  `manager_id` + `contact_id` ride the contextvars. Emitted on EVERY press of a
  red button on a full-stop card. Since F2-65 the card keeps its whole grid, so
  this is the normal path for a closed action, not a stale-keyboard edge — the
  count of these lines is how often managers try a door that is shut.
- `producer_tool_ask_lab_started` / `producer_tool_ask_lab_completed` (INFO) —
  `mcp_producer_tools.py::_run_ask_lab`, the `ask_lab` tool (T12). Started
  carries the raw `args`; completed carries `lab_id`, `send_id`,
  `topic_message_id`, `general`. The pair is required by `logging.md` §13.
- `normalizer_cancelled` (INFO) — moved, not new: T1 lifted it into the shared
  `handlers/confirm_flow.py` bodies; the two verdict-reject flows still emit it
  from their own modules.

## fix-2 (conveyor-2-fix-2) — the conversation thread, instant ✅, the bans

- `conversation_read` (INFO) — the manager pressed [Прочитано] on a thread;
  `apps/potential/features/potential_pipeline/handlers/track_b/thread.py::on_thread_read`.
  Carries `manager_id`, `contact_id`, `performer`, `up_to_event_id` — the
  watermark the `CONVERSATION_READ` event stored. This is the ONLY thing that
  marks correspondence read (the brain's `mark_messages_seen` is retired).
- `thread_reposted` (INFO) — a thread message was drawn fresh under her card;
  `thread.py::post_thread_fresh`. Carries `manager_id`, `contact_id`,
  `performer`, `lines`.
- `thread_reply_opened` (INFO) — [Ответить] entered the producer dialog bound to
  that conversation; `thread.py`. A one-shot business event, deliberately NOT
  `*_started` (it has no completion — the pairing guard is right).
- `thread_repost_failed` (ERROR) — a debounced repost task died; `thread.py`.
  Pages the error topic: her card is missing correspondence she was notified of.
- `link_token_created` / `link_tokens_killed` (INFO) —
  `libs/files/link_tokens.py`. Carry `conversation_key` and the kind/count; the
  token VALUE is never logged (§4.8 — it is the whole credential).
- `link_token_unreadable` (WARNING) — a token resolved to garbage;
  `link_tokens.py::resolve`. Carries `reason` (`not_json` / `wrong_shape`).
- `file_link_served` (INFO) / `file_link_unfetchable` (INFO) /
  `file_link_fetch_failed` (ERROR) / `file_link_no_path` (ERROR) /
  `file_link_download_empty` (ERROR) — `libs/api/routes/files.py`. The ERROR
  arms page because a manager clicked a link and got nothing.
- `lab_confirm_toast_shown` (INFO) — the lab ✅ answered with the brain's toast;
  `apps/lab/features/dialog/handlers.py`. Terminal, no pair.
- `brain_dialog_question_icon_stripped` (INFO) — a leading ❓ was removed from a
  reply before it reached a screen; `libs/flows/brain_markers.py`.
- `unfinished_confirm_insert_failed` (ERROR) — the ✅ crash-net row could not be
  opened, so the press fell back to the AWAITED flow;
  `producer_dialog.py::on_confirm`.
- `confirm_instant_redraw_failed` (ERROR) — the instant card redraw broke; the
  work still proceeded (`producer_dialog.py::_redraw_now`).
- `confirm_behind_card_failed` / `confirm_behind_card_crashed` (ERROR) — the
  confirm turn running behind the redrawn card failed; the card already shows a
  committed-looking state, so both page.
- `unfinished_confirm_sweep_started` / `unfinished_confirm_sweep_completed`
  (INFO) + `unfinished_confirm_stale` (ERROR) + `unfinished_confirm_sweep_failed`
  (ERROR) — the boot sweep, `apps/potential/services/stale_confirms.py`. A stale
  row means a process died mid-confirm and the card is lying; it pages.

## fix-3 (conveyor-2-fix-3) — new events

| Event | Level | Logger | Keys |
|---|---|---|---|
| `producer_tool_staged` | INFO | `potential.mcp_producer_tools` | `tool`, `contact_id`, `manager_id` — a write tool validated everything and PARKED on the compose turn (§4.6) |
| `producer_press_completed` | INFO | `potential...track_b.producer_dialog` | `tools`, `flow_run_id`, `contact_id` — the ✅ press executed its staged list in code |
| `producer_press_nothing_staged` | ERROR | same | a confirm was shown with NOTHING staged — a BRAIN defect; the manager is told nothing (owner) |
| `producer_press_refused` | ERROR | same | `tool`, the verbatim refusal — a seatbelt fired at press time because state moved |
| `producer_press_delivery_crashed` | ERROR | same | `tool` — the background delivery task died; the committed decision stands |
| `mirror_push_started` / `mirror_push_completed` | INFO | `potential.services.mirror` | `contact_id`, `event_type`, `screen` |
| `mirror_push_skipped` | DEBUG | same | `contact_id`, `reason` (`own_press` · `no_anchor` · `card_not_open` · `screen:<name>` · `no_list`) |
| `mirror_push_failed` | ERROR | same | `contact_id`, `event_type` — a repaint died; the write it followed is committed and safe |
| `mirror_lab_started` / `mirror_lab_completed` | INFO | same | `contact_id`, `send_id` — the identity repaint (item o) |
| `mirror_lab_rebuild_started` / `mirror_lab_rebuild_completed` | INFO | same | `contact_id`, `send_id`, `program` — the announced-send program rebuild (item n) |
| `mirror_lab_skipped` | DEBUG | same | `contact_id`, `reason` (`no_active_send` · `no_announced_send`) |
| `mirror_lab_program_unknown` | WARNING | same | `contact_id`, `program` — `contacts.program_type` holds something the port cannot express |
| `read_file_mrz_reread` | INFO | `libs.llm.mcp.tools.read_file` | the failing check members — ONE extra vision read (§4.1) |
| `file_send_dispatched` | DEBUG | `libs.telegram.file_send` | `kind`, `chat_id` |
| `file_send_photo_look_degraded` | WARNING | same | `reason` — the card falls back to a document post |
| `submenu_doctor_2nd_blocked` | INFO | `potential...track_b.submenu_handler` | `telegram_id`, `contact_id`, `blocked_by` (§4.3) |

## vision-speed — the capture-time eye + the passport expiry

| Event | Level | Emitted by | Keys |
|---|---|---|---|
| `vision_prefetch_started` | INFO | `libs.vision.prefetch` | `file_id`, `mime`, `contact_id` — the eye started reading at CAPTURE time, in parallel with the brain turn |
| `vision_prefetch_completed` | INFO | `libs.vision.prefetch` | `file_id`, `doc_type`, `parse_ok`, `elapsed_ms` — the read finished. This is the timing to watch for `GEMINI_VISION_SEMAPHORE` queueing (grill G9) |
| `vision_prefetch_claim_hit` | INFO | `libs.vision.prefetch` | `file_id`, `doc_type` — `read_file` got a read that was already running or done |
| `vision_prefetch_claim_miss` | INFO | `libs.vision.prefetch` | `file_id`, `crashed` (bool; absent when the id is simply unknown) — the tool falls back to a live read, byte-identically to the pre-prefetch path |
| `vision_prefetch_crashed` | ERROR | `libs.vision.prefetch` | `file_id` + traceback — a speculative read died. It is INVISIBLE to the manager (the tool degrades), so it PAGES; otherwise the whole prefetch could rot silently |
| `read_file_perception_prompt` | INFO | `libs.llm.mcp.tools.read_file` | `telegram_id`, `file_kind`, `model_prompt` — the manager surface reads with the CODE contract; the model's own prompt is captured, not used |
| `producer_link_expiry_unparsed` | WARNING | `potential.mcp_producer_tools` | `manager_id`, `contact_id`, `raw` — the eye returned an expiry the parser could not read. Saved as NULL, never refused: an expiry blocks nothing, and a refusal would burn a whole turn |
| `primaries_payload_malformed` | WARNING | `potential.services.track_state.primaries` | `event_id`, `contact_id` — an `analysis_accepted` payload whose `send_id` will not parse. The row is SKIPPED, never raised: one damaged payload must not blank a card, and the boundary simply stays open for it (primary-and-transition §4.2 / C16 — a local parse, deliberately not `send_id_int`, whose `doctor_event_payload_malformed` key would misattribute a lab milestone) |
| `program_switch_payload_malformed` | WARNING | `potential.services.track_state.effective_program` | `event_id`, `contact_id` — a doctor-decided `program_switched` with no `program` key. Skipped, so a top-up falls back to program-based routing instead of routing blind (§4.7) |
