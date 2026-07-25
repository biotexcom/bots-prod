# apps/doctor — logging events (ф4 conveyor-2-core)

The `module` tag for every doctor logger is `doctor`
(`libs/core/logging_config.py::_module_for`). All behavioural events are INFO
(visible on prod); errors that must reach the Telegram error topic are ERROR.

## Board / topic / delivery (doctor side)

| event | level | where | keys |
|---|---|---|---|
| `doctor_topic_opened_started` / `doctor_topic_opened_completed` | INFO | `DoctorBoardService.open_case_surface` / `ensure_topic` / `open_question_surface` (f9) | `case_id`, `action` (`touch`/`rebuild`) |
| `doctor_question_surface_opened` | INFO | f9 §4.3 — a question BIRTHED her topic | `case_id`, `thread_id`, `card_mid`, `board_mid` |
| `doctor_question_born` | INFO | f9 §4.3 — the question was delivered | `case_id`, `contact_id`, `scene` (1/2), `message_id` |
| `doctor_question_cancelled_surface` | INFO | f9 §4.9 — the ❓→🚫 flip landed | `case_id`, `contact_id` |
| `question_ruling_repaint_failed` | ERROR | f9 §4.6 — a repaint degraded; the ruling is already recorded | `case_id`, `target` (`topic_card`/`board_card`/`title`), `error` |
| `doctor_topic_card_pinned` | INFO | `_post_anchor` | `case_id`, `message_id` |
| `doctor_board_card_posted` | INFO | `_post_board_card` | `case_id`, `message_id` |
| `doctor_board_keyboard_repainted` | INFO | `refresh_board_keyboard` | `case_id` |
| `doctor_topic_thread_gone` | WARNING | `post_to_topic` (F-Z4a self-heal) | `case_id`, `thread_id` |
| `doctor_delivery_video_fallback` | WARNING | `DoctorDeliveryService._resolve_video` (D6) | `file_id`, `reason` |
| `doctor_delivery_photo_fallback` | WARNING | `DoctorDeliveryService._resolve_photo` (fix-1 F2-18 — a photo that cannot be re-uploaded into a documents pack goes as a separate visual album) | `file_id`, `reason` (`no_gs`/`download_failed`) |
| `doctor_delivery_document_fallback` | WARNING | `DoctorDeliveryService._resolve_document` (fix-4 F2-55-доп-2 — a document whose bytes are unreachable ships under its raw `file_id`, i.e. un-renamed) | `file_id`, `reason` (`no_gs`/`download_failed`) |
| `doctor_delivery_missing_video` | ERROR | `delivery.py::_main_uzi_message` (fix-4 F2-56 belt — an ultrasound pack with no video; unreachable while the intake gate holds) | `slot_ids` |
| `doctor_delivery_uncategorized_slot` | WARNING | `services/analysis_categories.py::category_of` (fix-4 — a panel slot nobody mapped; it lands under «Прочее») | `slot_id` |
| `doctor_delivery_caption_overflow` | INFO | `board_service.py::_post_items` (fix-4 §2.5 — the summary exceeded the media-caption cap and follows as its own message) | `thread_id`, `chars` |
| `doctor_card_copy_lost` | ERROR | `board_service.py::_recreate_copy` (fix-4 F2-62 — a twin card could not be edited; it is re-posted and rebound) | `case_id`, `copy` (`topic`/`board`), `round_no`, `message_id` |
| `doctor_card_copy_recreated` | INFO | same — the fresh copy landed | `case_id`, `copy`, `message_id` |
| `doctor_verdict_kind_unknown` | ERROR | `board_service.py::_verdict_kind` (a stored kind outside `DoctorVerdictKind`; the card renders as waiting) | `kind` |
| `doctor_surface_resumed` | INFO | `open_case_surface` (fix-1 F2-27 — a retried dispatch skipped an already-posted step) | `case_id`, `send_id`, `step` (`anchor`/`board`) |
| `doctor_topic_rebuild_resumed` | INFO | `_rebuild_rounds` (fix-1 F2-27 — a round already re-posted into this thread was skipped) | `case_id`, `round_no` |
| `doctor_tool_call_narrated` | ERROR | `ClaimGuard` via `doctor_claim_guard` (fix-1 F2-13 — a narrated propose_relay call, still unbacked after one retry) | `surface`, `session_id`, `claim`, `tools_called`, `final_text` |
| `doctor_tool_excuse_without_attempt` | ERROR | `ClaimGuard` via `doctor_claim_guard` (fix-1 F2-22 — a tool blamed with ZERO tool calls, still on the retry) | `surface`, `session_id`, `claim`, `tools_called`, `final_text` |
| `doctor_board_bootstrapped` | INFO | `features/board/_bootstrap_boards` | `group_id` |
| `doctor_board_bootstrap_failed` | ERROR | bootstrap (isolated per group) | `group_id` |
| `doctor_board_edit_failed` | WARNING | `card_ops` (stale-card edit suppressed) | `message_id` |
| `doctor_topic_sweep_started` / `doctor_topic_sweep_completed` | INFO | `scheduled_jobs._run_doctor_topic_sweep_once` | `deleted` |

Every dispatch binds `flow_run_id` + carries `contact_id` + `send_id`
(+ `case_id` / `round_no` once known). The potential-side dispatch/sweep events
(`doctor_dispatch_*`, `doctor_sweep_*`) are catalogued in
`system/apps/potential/logging-events.md`.

## Verdict flow (ф5 — `system/apps/doctor/verdict.md`)

| event | level | where | keys |
|---|---|---|---|
| `doctor_dialog_started` | INFO | `features/dialog/handlers.py::on_doctor_dialog_text` | `case_id`, `contact_id`, `flow_run_id` |
| `doctor_dialog_turn` | INFO | same (every line, speaker-prefixed) | `input`, `case_id`, `contact_id`, `flow_run_id` |
| `doctor_dialog_speaker_unknown` | WARNING | same (guard defence in depth) | `case_id`, `manager_id` |
| `doctor_dialog_media_ignored` | INFO | `…::_handle_media` (bare caption-less media only — f8 owns the rest) | `chat_id`, `thread_id`, `content_type` |
| `doctor_dialog_confirmed` / `doctor_dialog_completed` | INFO | `…::on_doctor_confirm` (`on_success`) | `case_id`, `contact_id`, `flow_run_id` |
| `doctor_dialog_cancelled` | INFO | `…::on_doctor_cancel` | `case_id`, `flow_run_id` |
| `doctor_tool_record_response_refused` | INFO | `mcp_tools.py::_refuse` (every invariant) | `reason`, `case_id`, `manager_id` |
| `doctor_tool_record_response_committed` | INFO | `mcp_tools.py::_run_record_response` | `case_id`, `round_no`, `kind`, `clinician_kind`, `steps` |
| `doctor_tool_record_response_no_case` / `_case_gone` / `_no_duty` / `_no_header` | ERROR | same (seam/registry defects) | `case_id`, `manager_id` / `doctor_id` |
| `doctor_tool_donor_answer_committed` | INFO | `mcp_tools_donor.py::_run_donor_answer` (ф6 T7 — the §4.1-6 `record_donor_answer` tool) | `case_id`, `answer` |
| `doctor_tool_donor_answer_refused` | INFO | same (`answer` not `yes`/`no`) | `reason`, `case_id`, `manager_id` |
| `doctor_tool_donor_answer_no_case` / `_case_gone` | ERROR | same (seam defects — no ctx case / row vanished) | `manager_id` / `case_id` |
| `doctor_sink_verdict_written` | INFO | `apps/potential/adapters/doctor_sink.py` | `contact_id`, `case_id`, `round_no`, `kind` |
| `doctor_verdict_surface_committed` | INFO | `board_service.py::commit_verdict_surface` | `case_id`, `round_no`, `kind`, `message_id` |
| `doctor_verdict_record_posted` | INFO | `board_service.py::commit_verdict_surface` (owner revision 2026-07-18) — the verdict record POSTED FRESH (the pressed confirm left the group at the press; edit-in-place retired). Never pinned since fix-4 | `case_id`, `message_id` |
| ~~`doctor_verdict_pin_failed`~~ | — | **RETIRED at fix-4 (F2-59 §1)** — the verdict is never pinned, so the log site is gone (`grep` empty) | — |
| `doctor_sink_message_duplicate_skipped` | INFO | `apps/potential/adapters/doctor_sink.py::doctor_message` (f8a §4.6) — a resumed relay press found the doctor_message event already written for this `group_key`; returns the first id, writes no duplicate | `contact_id`, `group_key`, `event_id` |
| `doctor_topic_retitle_failed` | ERROR | `board_service.py::_repaint_decided` | `case_id`, `error` |
| `doctor_verdict_repaint_failed` | ERROR | `board_service.py` — the whole step-4 repaint (commit + heal) degraded | `case_id`, `error` |
| `doctor_verdict_reposted_on_rebuild` | INFO | `board_service.py::_heal_verdict` (G10 heal) | `case_id`, `round_no`, `message_id` |
| `doctor_state_file_unmatched` | WARNING | `services/verdict_context.py::_file_no_of` | `case_id`, `slot_id` |
| `doctor_brain_facts_built` | DEBUG | `apps/potential/adapters/doctor_history.py` | `contact_id`, `donor_age_gate_open`, `plan_remaining` (ф6 T14 — ОЖИДАЕТСЯ step count) |
| `doctor_1st_verdict` / `doctor_2nd_verdict` | DEBUG | the fold branches | `event_id`, `contact_id` |
| `doctor_1st_unknown_verdict_ignored` / `doctor_2nd_…` | ERROR | the fold branches (the girl's wait never closes → it must reach the error topic) | `event_id`, `contact_id`, `verdict` |

Engine-family events emitted by the shared dialog engine on this surface
(`libs/flows/brain_dialog.py` — the names are libs-wide, not doctor-specific):
`brain_dialog_silent_pass` (INFO, `reason` — the §4.18-A5 explicit silent pass) and
`brain_dialog_silent_line_ignored` (WARNING — a marker mixed with a body).

## ф5а — the per-topic conductor + the D5/B1 confirm

Conductor/engine rows (shared engine — the same names fire on the lab surface;
also catalogued in `system/apps/lab/logging-events.md`):

| event | level | where | keys |
|---|---|---|---|
| `topic_line_enqueued` | INFO | `libs/flows/topic_turns.py::TopicTurnConductor.submit` | `chat_id`, `thread_id`, `message_id`, `surface`, `urgent`, `queue_len` |
| `topic_batch_started` | INFO | `…::_worker` | `chat_id`, `thread_id`, `size`, `waited_s`, `rebuild_streak` |
| `topic_batch_failed` | ERROR (exception) | `…::_worker` — runner raised; NO commit (restart-safe retry) | `chat_id`, `thread_id` |
| `topic_runner_missing` | ERROR | `…::_worker` — wiring bug; lines preserved | `surface`, `chat_id`, `thread_id` |
| `topic_queue_recovered` | INFO | `…::flush_pending_on_startup` | `chat_id`, `thread_id`, `size` |
| `topic_turns_task_failed` | ERROR | the conductor's supervised-task done-callback | exc_info |
| `topic_queue_flush_startup_failed` | ERROR (exception) | `main.py::_post_startup_catchup` | — |
| `brain_dialog_rebuild_streak_capped` | WARNING | `…::_worker` — force_post from the next run | `chat_id`, `thread_id` |
| `brain_dialog_turn_rebuilt` | INFO | `libs/flows/brain_dialog.py::_turn_task_body` — draft discarded, nothing posted | `reply_len` + log_extra |
| `brain_dialog_marker_scrubbed` | WARNING | `…::scrub_marker_fragments` — a stray `[[…` fragment dropped | log_extra |
| `brain_dialog_claude_error_retry` | INFO | `libs/flows/brain_dialog.py::_handle_turn_error` (f8a §4.5) — a GROUP turn hit an engine error and stays SILENT for the conductor retry (no banner) | `category` + log_extra |
| `topic_retry_armed` | INFO | `…::TopicTurnConductor._arm_retry` (f8a §4.5) — a FAILED turn bumped the streak + scheduled the next retry on the escalating backoff | `chat_id`, `thread_id`, `streak`, `delay_s` |
| `topic_retry_attempt` | INFO | `…::retry_pending` — the per-minute cron woke a topic whose backoff elapsed | `chat_id`, `thread_id`, `streak` |
| `topic_retry_recovered` | INFO | `…::_on_commit` — a healthy turn committed after a failure run; the streak reset + the heartbeat touched | `chat_id`, `thread_id`, `streak` |
| `observer_watchman_stalled` | ERROR | `scheduled_jobs.py::_run_observer_watchman_once` (f8a §4.5, every 30 min) — queued work AND the heartbeat ≥2 WORKING hours old → page the error topic | `heartbeat`, `pending_topics` |

Doctor-flow rows:

| event | level | where | keys |
|---|---|---|---|
| `topic_batch_dropped_no_case` | WARNING | `features/dialog/runner.py::build_doctor_batch_runner` — the topic died between enqueue and run; the line TEXTS ride the event (auditable) | `chat_id`, `thread_id`, `lines` |
| `doctor_topic_swept_memory_cleared` | INFO | `scheduled_jobs.py::_run_doctor_topic_sweep_once` — the D6 session memory of a swept case is cleared | `case_id` |

## Observer proposals (f7 — `system/apps/doctor/observer.md`; shared vocabulary with the lab surface)

| event | level | where | keys |
|---|---|---|---|
| `observer_proposal_raised` | INFO | `libs/flows/observer_proposals.py::build_reply_fate_hook` (both group runners) + `mcp_tools_observer.py::propose_relay` | `pid`, `kind`, `confidence`/`recipient`, `surface`, `contact_id`, `chat_id`, `thread_id` |
| `observer_proposal_superseded` | INFO | the fate hook — a newer raise of the same (topic, kind) | `pid`, `superseded_by`, `kind`, `surface` |
| `observer_proposal_confirmed` | INFO | `services/relay_executor.py::execute` (relays) · `features/dialog/handlers.py::_write_decision_fate` (decisions) · `apps/lab/features/dialog/handlers.py::_run_lab_confirm` (lab, via `write_confirmed_fate`) | `pid`, `kind`, `manager_id` (+`recipient`/`edited`) |
| `observer_proposal_cancelled` | INFO | RETIRED at fix-2 (F2-53 §5: the ✏️/◀ handlers are gone; a pending confirm ends by ✅, supersede, or the expiry sweep) — kept only for old persisted rows | — |
| `observer_proposal_expired` | INFO | `scheduled_jobs.py::_run_{doctor,lab}_topic_sweep_once` — a swept topic's pending rows | `count`, `chat_id`/`group_id`, `thread_id` |
| `observer_confirm_refused_no_rights` | INFO | `features/dialog/handlers.py::_press_gate` — a stranger/manager press: the finger gate resolved no rights | `case_id`, `pid`, `kind`, `manager_id` |
| `observer_press_owner_refused` | INFO | `features/dialog/handlers.py::_press_gate` (f8a §4.1) — a CLINIC member (nurse/chief) pressed but is not the designated presser; the named toast shows | `case_id`, `pid`, `kind`, `manager_id`, `required_id` |
| `observer_outdated_press` | INFO | `features/dialog/handlers.py::_press_gate` (f8a §4.4) — the pressed keyboard's row is gone but a NEWER proposal is pending; the pressed keyboard is stripped + the «⬇️ Устарело» toast shows | `case_id`, `pid` (the newer), `manager_id`, `pressed_msg_id` |
| `observer_confirm_stale_row` | INFO | same — nothing pending behind the pressed keyboard (a silent stale strip) | `chat_id`, `thread_id`, `manager_id` |
| `observer_confirm_keyboard_stripped` | INFO | `features/dialog/handlers.py::_ack_and_strip_press` (doctor ✅) · `apps/lab/features/dialog/handlers.py::_run_lab_confirm`/`_run_general_relay` (lab) — F2-53 §8: a passed ✅ STRIPS the pressed keyboard, the message STAYS (replaces the retired `observer_confirmation_deleted`) | `kind`/`group_id` (+ doctor `log_extra`) |
| `observer_confirm_keyboard_restored` | INFO | `libs/flows/group_confirm.py::restore_pending_confirm_keyboards` — F2-53 §4: a re-judged turn changed nothing (POSTED/SILENT), so a pending confirm's button returns | `count`, `log_extra` |
| `observer_confirm_lift_skipped` / `observer_confirm_restore_noop` | DEBUG | `libs/flows/group_confirm.py` lift/restore — a routine `TelegramBadRequest` race stripping/restoring a confirm button | `chat_id`/`message_id`, `error` |
| `observer_confirm_lift_failed` | WARNING | `libs/flows/group_confirm.py::lift_pending_confirm_keyboards` — a non-BadRequest Telegram error lifting a button (post-work 2026-07-25 split: a failed lift leaves a WORKING button — benign, warn only) | `chat_id`, `message_id`, `error` |
| `observer_confirm_restore_failed` | ERROR | same — a non-BadRequest Telegram error restoring a confirm button; pages (post-work 2026-07-25: a missing button is manager-facing and self-heals only on the topic's next turn — error-handling.md §3) | `message_id`, `error`, `log_extra` |
| `observer_confirm_strip_noop` | DEBUG | `apps/doctor/features/dialog/handlers.py::_strip_pressed_keyboard` · `apps/lab/features/dialog/handlers.py::_strip_confirm_keyboard` — the press-side strip hit `TelegramBadRequest` (already stripped / message gone); the `…_stripped` INFO fires ONLY on a landed edit (post-work 2026-07-25: no false-success claim) | `message_id`/`group_id`, `error` |
| `brain_dialog_reply_rejected` | WARNING | `libs/flows/group_confirm.py::reply_marker_params` — a `[[REPLY:#id]]` cited an id the topic's INPUT never exposed (F2-12; the reply posts un-anchored) | `reply_to_id`, `log_extra` |
| `brain_dialog_confirm_files_failed` | ERROR | `libs/flows/brain_dialog.py` (`resolve_confirm_files`) — the confirm's file resolver raised; the confirm degrades to text-only (human-first) | `log_extra` |
| `observer_press_refused_no_designated_presser` | ERROR | `features/dialog/handlers.py::_press_gate` — a decision press with NO resolvable presser (registry mis-seed / roster rotation) fails CLOSED and pages (post-work reviewer finding) | `case_id`, `manager_id`, `pid`, `kind` |
| `brain_dialog_on_failure_crashed` | ERROR | `libs/flows/brain_dialog.py` — the group press's failure-cleanup callback itself raised; the primary crash is already logged | `log_extra` |
| `observer_superseded_keyboard_strip_failed` | WARNING | `libs/flows/observer_proposals.py::build_strip_keyboard_cb` (f8a §4.4, G9 tolerated) — the superseded proposal's keyboard could not be pulled | `chat_id`, `message_id`, `error` |
| `observer_fate_write_failed` | ERROR | the fate hook / press bookkeeping — the reply/commit stands, the row write broke | `chat_id`, `thread_id`, `surface` |
| `observer_relay_no_manager` | ERROR | `services/relay_executor.py::_deliver_manager` — the girl has no assigned manager | `pid`, `case_id`, `contact_id` |
| `observer_press_already_resolved` | INFO | `features/dialog/handlers.py::_pending_or_drop` — the under-lock re-check drops a press whose row another press already resolved (post-work CR) | `pid`, `case_id`, `contact_id`, `manager_id`, `flow_run_id` |
| `observer_relay_execute_failed` | ERROR | `features/dialog/handlers.py::_execute_relay` — the executor died mid-flight; buttons stay for the G7 retry | `pid`, `case_id`, `contact_id`, `manager_id`, `flow_run_id` |
| `observer_relay_resumed_after_partial_failure` | WARNING | `services/relay_executor.py::execute` — a retry press found the relay stamp and resumed the bookkeeping instead of re-sending | `pid`, `case_id`, `sent_msg_ids` |
| `observer_decision_contact_missing` | WARNING | `mcp_tools_decision.py::_commit_program_switch` — the code-supplied contact_id resolves to no row (wiring anomaly, not a business state) | `contact_id`, `tool` |
| `lab_confirm_already_committed` | INFO | `apps/lab/features/dialog/handlers.py` press body — the under-lock state re-check drops a duplicate ✅ (post-work CR) | `lab_id`, `manager_id` |
| `observer_tool_refused` | INFO | `mcp_tools_observer.py` / `mcp_tools_decision.py` — every validation refusal | `tool`, `reason`, `case_id`, `manager_id` |
| `observer_tool_no_case` / `_case_gone` / `_no_duty` | ERROR | same (seam/registry defects) | `case_id`, `manager_id` |

## Voice transcription (f7 — `libs/vision/transcribe.py`)

| event | level | where | keys |
|---|---|---|---|
| `voice_transcribed` | INFO | `transcribe_audio` | `contact_id`, `duration_s`, `chars`, `cost_usd` |
| `voice_transcribe_failed` | ERROR | same (API error / blocked / empty → the honest unavailable line) | `contact_id`, `reason` |
| `voice_transcribe_task_failed` | ERROR | `features/dialog/handlers.py::_spawn_voice_task` done-callback | exception |

## f8b — file triage, deliveries map, evidence albums (`system/apps/doctor/observer.md`)

| event | level | where | keys |
|---|---|---|---|
| `delivered_ref_record_failed` | ERROR | `libs/flows/delivered_refs.py::record_delivered_ref` — a deliveries-map write failed; the delivery stands, reply-resolution falls back to the raw quote (C15) | `chat_id`, `message_id`, `kind`, `error` + writer log_extra |
| `doctor_bare_file_captured` | INFO | `features/dialog/media.py::_capture_bare_file` — a bare doctor file was captured + classified into a glance marker | `contact_id`, `files_row_id`, `category` |
| `doctor_bare_file_capture_failed` | ERROR | same — download/capture failed; degrades to an id-less `[file] unclassified` line (thread stays observed) | `chat_id`, `thread_id`, `contact_id` |
| `observer_evidence_album_posted` / `observer_evidence_album_failed` | INFO/ERROR | RETIRED at fix-2 F2-53 §3 — the evidence files now ride IN the confirm (`post_group_confirm`), not a separate under-proposal album | — |
| `delivered_ref_resolve_failed` | ERROR | `libs/flows/delivered_refs.py::resolve_delivered_refs` — a deliveries-map READ failed; reply-resolution degrades to the raw quote instead of stalling the topic turn (post-work) | `chat_id`, `error` + caller log_extra |
| `confirm_facts_unparsable` | WARNING | `features/dialog/runner.py::resolve_evidence_pairs` — the ✅ confirm's facts stash was not valid JSON; the confirm posts with no files (post-work: distinguishes a corrupted citation from none) | `case_id` |
| `observer_confirm_no_evidence` | WARNING | `libs/flows/observer_proposals.py::_warn_if_no_evidence` — a confident decision confirm carried no `evidence_file_nos` (always-show-the-file gap; analytics — C11) | `pid` |
| `observer_evidence_file_no_unknown` | WARNING | `services/dialog_service.py::evidence_pairs` — a confirm cited a file number the snapshot does not carry; the number is skipped | `case_id`, `file_no` |
| `doctor_verdict_album_failed` | ERROR | `services/board_service.py::commit_verdict_surface` — the verdict record's evidence album failed to post; the record is already posted+pinned (evidence adjacency, degrade loud) | `case_id`, `message_id`, `error` |
