# Lab — Logging Event Registry

> `module=lab`. Analytics keys — renaming any `event` breaks dashboards; add, never rename.
> Behavioural capture (`button_pressed` / `message_received` / `popup_shown`) is inherited
> from the central `BehaviourLogMiddleware` and is NOT re-emitted by lab handlers.

## Send lifecycle (`lab/services/send_service.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_send_created_started` | INFO | `lab_id`, `program`, `flow_run_id` |
| `lab_send_surface_backgrounded` | INFO | `send_id`, `flow_run_id` — (F2-29) `create_send` fired the supervised background task instead of awaiting the board-card post inline; the manager's confirm returns immediately |
| `lab_send_created_completed` | INFO | `send_id`, `flow_run_id` |
| `lab_send_surface_posted` | INFO | `send_id`, `resumed` — the send's board card was posted (`ensure_send_surface` filled the `board_message_id IS NULL` gap, fix-1 F2-27/F2-28). Post-F2-29 this fires from EITHER the background first attempt or the `LabSendWatchmanService` sweep retry — `resumed` is always `True` in practice now (nothing calls `ensure_send_surface` with `resumed=False` since `create_send`'s inline synchronous call was removed) |
| `lab_send_surface_inline_attempt_failed` | WARNING | `send_id`, `error` — (F2-29) the background first attempt hit an EXPECTED transient Telegram exception (BadRequest/Forbidden/NotFound/NetworkError/ServerError/RetryAfter); swallowed, never a page — the watchman sweep is the sole escalation path |
| `lab_send_surface_sweep_started` | INFO | — (F2-29, `LabSendWatchmanService.run_sweep_once`) |
| `lab_send_surface_sweep_completed` | INFO | `posted`, `pending` — (F2-29) one sweep pass finished; `posted` = rows whose board card landed this pass |
| `lab_send_surface_stuck` | ERROR (first) / INFO (repeat) | `send_id`, `pending_for_s` — (F2-29, F2-01 one-page-per-stuck-row) a send's board card is still missing 10 minutes after creation (owner-decided verbatim); pages ONCE, re-arms if the row recovers then sticks again |
| `lab_send_surface_sweep_item_failed` | ERROR (first) / INFO (repeat) | `send_id`, `reason` (exception class name) — (F2-29) a genuinely unexpected per-row sweep failure; isolated, the rest of the sweep continues |
| `lab_send_surface_task_failed` | ERROR | `error` — (F2-29) an UNEXPECTED exception (a bug — every routine Telegram transient is already swallowed by `_attempt_surface`) escaped the background surface task; emitted by the supervision done-callback (`lab_send_watchman._log_surface_task`) |
| `lab_came_started` | INFO | `send_id` |
| `lab_came_completed` | INFO | `send_id` |
| `lab_no_show_started` | INFO | `send_id` |
| `lab_no_show_completed` | INFO | `send_id` |

## Board service (`lab/services/board_service.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_topic_opened_started` | INFO | `send_id`, `flow_run_id` |
| `lab_topic_opened_completed` | INFO | `send_id`, `flow_run_id`, `action` (`touch` / `create` / `rebuild`) |
| `lab_topic_card_pinned` | INFO | `send_id`, `message_id`, `rebuilt` — (fix-2 §4.11B) the pinned unified checklist card was posted + pinned as the topic anchor (create or rebuild) |
| `lab_board_keyboard_repainted` | INFO | `send_id` — (fix-2 §4.10) the board card's Mavzu button was repainted 🟢↔🔵 (topic opened, or swept) |

`SendService` (`lab/services/send_service.py`) also emits `lab_topic_renamed` (INFO, `send_id`, `title`) on an arrival-status rename, `lab_topic_rename_noop` (DEBUG, `send_id`) when the rename is a no-op (§4.12), `lab_board_edit_failed` (WARNING, `error`) when a post-transition board-card / forum-topic repaint hits a stale message, and `lab_board_card_missing_id` (WARNING, `send_id`) if a send reaches a transition with no persisted `board_message_id`.

## Repository (`lab/repositories/lab_repo.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_send_row_created` | INFO | `send_id`, `lab_id` |

## Intake (LAB2 — `lab/services/lab_intake_service.py`)

Per-file flow (one `flow_run_id` per file). `lab_intake_started` / `lab_intake_completed` bracket every intake; `outcome` ∈ `accepted` / `accepted_stale` (legacy — no writer since fix-1 D4) / `rejected_*` / `duplicate` / `not_a_form` / `queued`. **lab-one §4.13 retired `no_trail_fallback`** — a clean run with no trail is now unreachable (the matcher either records or forks), so reaching it parks and pages instead of showing a fallback reply.

| Event | Level | Keys |
|---|---|---|
| `lab_intake_started` | INFO | `file_kind`, `attempt`, `flow_run_id`, `lab_send_id` |
| `lab_intake_journaled` | INFO | `queue_id` — (fix-2 §4.11б) the queue row is INSERTed FIRST OF ALL (attempt 0), BEFORE the download, born `status='processing'` with `next_attempt_at = now + PROCESSING_DEADLINE_S`=900 s; a crash anywhere later → the poller reclaims it after the deadline (`JOURNAL_GRACE_S` retired) |
| `lab_intake_capture_skipped` | INFO | `has_gs_uri` — (fix-2 §4.11а B2) a `files` row already existed for this telegram file_id, so capture was skipped (idempotent probe, not the attempt counter) |
| `lab_intake_download_failed` | WARNING | `error` — the download exhausted its stamina mini-retry and the journal row is re-dued. lab-one §4.16: SILENT toward the lab — the «retrying» notice is deleted, since a retry that will probably succeed is not an outcome; the poller's dead-letter line is the terminal notice |
| `lab_intake_completed` | INFO | `outcome`, `flow_run_id`, `lab_send_id` (lab-one dropped `final_check_failed` with the `final_check` turn) |
| `vision_montage_started` | INFO | (conduit-1a) `tid` — ffmpeg montage begins in the Claude fallback reader (`libs/vision/claude_reader.py`; moved out of intake — Gemini now reads video gs:// natively) |
| `vision_montage_completed` | INFO | (conduit-1a) `montage_bytes` (NEVER raw frames/bytes), `tid` |
| `lab_analysis_recorded` | INFO | `send_id`, `verdict`, `filled`, `total` |
| `uzbek_latin_guard_fired` | INFO | (ф1а §4.23-H item 8) `send_id`, `file_id`, `original`, `latinized` — the Uzbek line carried a Cyrillic character; `record()` transliterated it deterministically before the trail write, so zero Cyrillic is stored or rendered from `seen_description`. Fires ONLY on a real leak (pinned by `test_record_keeps_quiet_when_the_line_is_already_latin`). Its meaning CHANGED at lab-one §4.13: the line is now composed by CODE from the eye's reading, so the rate is no longer a brain leak-rate — it measures how often lab forms are PRINTED in Cyrillic |
| `uzbek_latin_guard_dropped_char` | WARNING | (ф1а Post-work) `send_id`, `file_id`, `dropped`, `original`, `latinized` — the line carried a Cyrillic codepoint outside the Uzbek+Russian map, so the guard DELETED it (its one lossy path) rather than transliterating. Loud on purpose: a dropped character mangles a word, and at INFO it would be indistinguishable from a clean transliteration |
| `lab_duplicate_foreign_detected` | INFO | (fix-2b §4.3) `send_id`, `contact_id`, `duplicate_of_contact_id`, `file_id` — the anti-fraud guard found this file's bytes already SLOTTED for ANOTHER girl → verdict `rejected_duplicate_foreign` |
| `lab_duplicate_guard_skipped` | WARNING | (fix-2b §4.3) `reason` (`no_contact` — pre-1c send · `no_files_row` — capture bug signal), `file_id` — a missing prerequisite skips the guard LOUDLY; intake is never blocked, no error-topic page (business signal, owner F4) |
| `lab_collected` | INFO | `send_id` — the AI «collected» approval landed (writes the `collected` lab_event) |
| `lab_collected_confirmed` | INFO | `send_id` — completeness confirmed and the green card rendered. lab-one §4.14: CODE confirms it (`complete_collection`); the `final_check` operator run is retired |
| `lab_intake_unexpected` | ERROR | `attempt` — an unexpected infra error/bug mid-intake; the file is parked + the traceback reaches the error topic (the operator-ended-without-recording case is now a `lab_intake_completed` `outcome=queued`) |
| `lab_intake_render_failed` | ERROR | (fix-1 #11) the reply/card render RAISED after the file was already recorded — a recorded file is NEVER re-queued, so this is logged loud (→ error topic) instead of parked |
| `lab_intake_no_trail` | WARNING | `file_id` — (fix-1 #12E) a clean operator turn recorded nothing and returned no error; the `could_not_process` fallback reply is shown, the row is `mark_done`d, no re-run |
| `lab_intake_error` | ERROR | `category`, `error` — an engine or vision-infra failure, throttled ~1/h per category before the error topic |
| `lab_intake_error_throttled` | WARNING | `category` — a Claude failure suppressed by the 1/h throttle |
| `lab_sink_write_failed` | ERROR | `send_id` — (fix-2 H2) the collected sink write failed on an INFRA error; `collected_reported` stays False so the next `mark_collected` replays it (a BUG propagates, is NOT logged here) |
| `lab_blood_type_verified` | INFO | (ф3 §4.5) `send_id`, `contact_id` — a `record()` closing the `blood_group_rh` slot with a valid `blood_type` fired the sink's `blood_type_verified` hook (overwrites `contacts.blood_type` + audit event) |
| `lab_blood_sink_failed` | ERROR | (ф3 §4.5) `send_id` — the blood-group sink hook failed on an INFRA error; best-effort, swallowed (the lab UI is never broken); a BUG propagates |
| `lab_analysis_accepted_reported` | INFO | (primary-and-transition §4.1) `send_id`, `contact_id`, `panel_item` — an ACCEPTED file that filled a slot reported the round's boundary into the girl's history; fired on EVERY accept, the sink keeps one row per send |
| `lab_accepted_sink_failed` | ERROR | (primary-and-transition §4.1) `send_id` — the boundary milestone could not be written on an INFRA error; swallowed, and the next accepted file of the same round retries it (grill G1); a BUG propagates |
| `lab_intake_outcome_posted` | INFO | `file_id`, `verdict`, `message_id` — (f8c row 24) the SINGLE outcome reply was POSTED as a native reply to the file message (the ⏳→👀→verdict edit ladder is gone; failures now stay silent in-topic + page the error topic) |
| `lab_known_file_reused` | INFO | `file_id`, `reused_from_file_id`, `verdict` — (f8c row 26) the girl re-sent byte-identical bytes she already sent; the stored outcome (🔁 duplicate, or the copied rejection line) was posted with zero vision |
| `lab_glance_forked` | INFO | `send_id`, `file_id`, `category`, `reason`, `files_row_id` — the file was routed to the girl-topic conductor as a marker line for the ONE conversational operator. lab-one §4.13 generalized it: the trigger is now the matcher's escalation (`reason`), not the glance category |
| `lab_glance_no_conductor` | WARNING | `file_id`, `reason` — the exception fork is unwired (no conductor), so the file has nowhere to be answered; it PARKS and pages rather than being marked handled (lab-one §4.13 — marking it done would drop it silently) |

### lab-one — the code-slotting events

| Event | Level | Keys |
|---|---|---|
| `lab_slot_matched` | INFO | (§4.13) `file_id`, `slots` (the panel ids the reading fills), `in_panel` — CODE routed the file with ZERO Claude turns. Its RATE against `lab_slot_escalated` is the phase's headline metric |
| `lab_slot_escalated` | INFO | (§4.13) `file_id`, `reason` (`unreadable` / `unknown_whose` / `disputed_match` / `non_analysis`), `detail` (the MACHINE reason, never a human sentence) — the matcher declined and the ONE conversational operator answers this file |
| `lab_perceive_raised` | ERROR | (§4.13) `file_id` — the read itself raised (not a returned infra error); the file parks and the poller retries |
| `lab_intake_outcome_silent` | INFO | (§4.15) `file_id`, `verdict` — the verdict is in `SILENT_VERDICTS`, so NO reply was posted. The slot card is the confirmation; this event is what still answers «what happened to this file» |
| `lab_file_too_large_for_cloud` | WARNING | (§4.18) `file_id`, `send_id` — larger than `CLOUD_FILE_SIZE_LIMIT_BYTES` on the cloud transport. A CERTAIN rejection: one honest line, `mark_done`, never parked (identical bytes would fail identically) |
| `lab_collect_summary_started` / `lab_collect_summary_completed` | INFO | (§4.14) `send_id` — the panel closed all-normal, so code asked the brain for the two summary texts and got them back. Paired, per `logging.md` §13 |

### lab-dob-cross-check — the birthdate gate and the mix-up belt

Point events, every one of them: none is a `*_started` / `*_completed` name, so the
park-wide pairing guard (`test_flow_log_events_are_paired_started_completed`) does not
apply.

| Event | Level | Keys |
|---|---|---|
| `lab_dob_mismatch` | INFO | `send_id`, `file_id`, `printed`, `passport` (both ISO) — the birthdate PRINTED on the form is not hers, so the file was refused with `rejected_wrong_dob`. Both dates are here because a visible false rejection (~1% of genuinely-hers dated forms carry a discrepancy) is answered from them, without a second read |
| `lab_sibling_belt_armed` | INFO | `send_id`, `file_id`, `sibling` — the form printed no usable birthdate AND its printed name also passes the name gate for another ARRIVED girl of the same lab, so the ONE mix-up question was asked about this pack |
| `lab_sibling_question_deduplicated` | INFO | `send_id`, `file_id` — a LATER sibling-ambiguous file of the same send joined the stash silently; one question per pack (owner 2026-08-05). The file was still READ and its queue row still marked done |
| `lab_wrong_dob_forked` | INFO | `send_id`, `file_id`, `printed` — the refusal was handed to the conductor as a `[wrong_dob: …]` marker line for the brain to word. A STATEMENT, not a question: nothing is stashed and no answer is awaited |
| `lab_wrong_dob_no_conductor` | WARNING | `send_id`, `file_id` — no conductor is wired, so the sentence is lost. The file stays RECORDED and its queue row done — deliberately unlike `lab_glance_no_conductor`, which protects an UNDECIDED file by parking it |
| `lab_mixup_answer_received` | INFO | `send_id`, `mixed_up`, `files` — the worker's own-words answer was parsed off a `[[FACTS: {"kind": "mixup_answer", …}]]` line. `mixed_up=false` re-runs those files belt-disarmed; `true` counts nothing |
| `lab_mixup_answer_unmatched` | WARNING | `send_id`, `file`, `belt_entries` — the answer names no stashed belt file, or its `mixed_up` is not a real bool. Refused, nothing cleared and nothing counted — the hallucination bound (§5.11) |
| `lab_mixup_answer_failed` | ERROR | `send_id` — the answer seam itself raised. Pages the error topic; the reply the room can already read is never un-posted |
| `lab_collect_summary_raised` | ERROR | (§4.14) `send_id` — the summary turn raised; the round does NOT close (F2-59 requires the texts), and the error reaches the topic |
| `lab_intake_completion_raised` | ERROR | (§4.14) `send_id` — the completion check itself raised AFTER the file was recorded; logged loud rather than parked (a recorded file is never re-queued, #11) |
| `claim_guard_candidates_unparsed` | WARNING | `head` (first 80 chars) — `search_identity`'s reply looked payload-shaped but did not parse: envelope DRIFT, not «nothing found»; without this line the §4.21 coverage belt would go dark silently (post-work) |
| `lab_size_preflight_bypassed` | WARNING | `file_id` — Telegram's `getFile` omitted `file_size` on a CLOUD session, so §4.18's too-large refusal could not run; the download proceeds and this line is the only trace if it then hangs (post-work) |
| `lab_transport_mode` | INFO | (§4.18) emitted at board boot — which Telegram transport this process is on (local Bot API vs cloud), so a size rejection in the log can be read against the transport that caused it |

**Two names the lab-one PLAN listed that were never emitted** (recorded so nobody hunts for them): `lab_topic_tail_deleted` and `lab_relay_duty_retry`. Both are moot now — the sweep they belonged to is retired (below) and the relay-duty belt is deleted (next paragraph).

**Retired in T42/T44 — the relay-duty belt.** `lab_relay_duty_unbacked` is GONE with `RelayDutyCheck` itself. Its premise was «the answer never leaves this room, so raise the confirm instead»; with the pair of rooms the manager READS the Russian room, and an answer leaves by being said. What survives is `SelfReportCheck`, whose `travels_out` duty is now discharged by REPLY (`relay_by_reply`) — it still emits the shared `claim_guard_retry`.

Retired in fix-2/f8c: `lab_final_check_error` (H1 now routes through `lab_intake_error`), `lab_header_post_failed` / `lab_header_anim_failed` (the text N/M header + walking-dots animator are gone — the pinned unified card replaces them, §4.11B). Retired in lab-one: `lab_intake_no_trail` and the `no_trail_fallback` outcome (unreachable by construction, §4.13), `lab_glance_evaluated` (the glance no longer routes).

`lab_events` DB types written here (append-only, `lab_events.event_type`): `analysis_slotted` (one per filled slot), `analysis_rejected` (a non-accepted verdict; fix-2b §4.3 adds `payload.duplicate_of_contact_id` when the verdict is `rejected_duplicate_foreign`), `file_queued` (Claude down → parked), `collected` (the final approval), `collected_reported` (fix-2 H2 — the sink milestone landed; drives the replay-until-True guard).

## Intake retry poller (LAB2 — `lab/services/intake_queue_poller.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_intake_poller_started` | INFO | — |
| `lab_intake_poller_completed` | INFO | — |
| `lab_intake_rescued` | INFO | `queue_id`, `overdue_s` — (fix-2 §4.11б) a `status='processing'` row past its 900 s deadline is a CRASHED in-flight attempt the poller reclaims (a live one stays invisible) |
| `lab_intake_retry` | INFO | `queue_id`, `outcome` (`done` / `bumped` / `repainted`), `attempts` — (fix-1 #12C) `repainted` = the row's file already had a trail, so the poller repainted from it WITHOUT re-reading the file (no second vision spend) |
| `lab_intake_retry_dead` | ERROR | `queue_id`, `file_id`, `attempts` — the retry cap is exhausted; reaches the error topic AND posts the resend notice (`post_notice`). This is the ONE terminal line the lab sees for a failed file (lab-one §4.16) |
| `lab_intake_retry_orphan` | WARNING | `queue_id` — the send / lab binding vanished; the row is marked dead |
| `lab_intake_retry_failed` | ERROR | `queue_id` — one row's retry raised; isolated, the batch continues |

## Intake handler (LAB2 — `lab/features/board/handlers.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_intake_file_received` | INFO | `send_id`, `file_kind`, `thread_id` — a post-arrival file routed into intake |
| `lab_intake_batch_task_failed` | ERROR | `error` — a fire-and-forget intake BATCH task died (`intake_batch._BATCH_TASKS`' done-callback). Renamed from `lab_intake_task_failed`, which no longer exists |

## Board handlers (`lab/features/board/handlers.py`)

| Event | Level | Keys |
|---|---|---|
| `lab_board_edit_failed` | WARNING | `error` — a board-card edit hit a stale/forbidden message; the action's DB write already landed, only the render was lost |
| `lab_card_copy_lost` | ERROR | `send_id`, `copy` (`topic`/`board`), `message_id` — fix-4 F2-62: a twin card could not be edited. Paged (never the old silent WARNING) and re-posted by `lab_intake_service.py::_recreate_card`, unless the TOPIC itself is gone (then `open_topic` rebuilds it lazily) |
| `lab_card_copy_recreated` | INFO | `send_id`, `copy`, `message_id` — the fresh copy landed and its id is rebound |

## Lab General thread — RETIRED events (f8c rows 29/30, dead since fix-3 T18 `ec386dc7c`)

General is board-only («General is the board and nothing else»): every human message
there — files included — is deleted by `TopicGroupGuard` with the self-deleting hint,
logged as `general_message_deleted` (§fix-3 new events below). Every event this
section used to list is RETIRED, grep-empty since fix-3 T18: the girl-less file glance
(`lab_general_file_received` / `lab_general_file_captured` /
`lab_general_file_capture_failed`, row 30), the General relay commit
(`lab_general_relay_delivered` / `lab_general_relay_failed` /
`lab_general_relay_already_committed` / `lab_general_relay_not_a_relay` /
`observer_relay_no_recipient`, row 29), and `lab_glance_evaluated`. Recorded so nobody
hunts for them; a ✅ press landing on General today logs only
`lab_confirm_general_ignored` (§Receive milestones + dialog).

## Service-message cleanup (F2-61 — `libs/telegram/service_messages.py` + `libs/middleware/feature/topic_group_guard.py`)

| Event | Level | Keys |
|---|---|---|
| `group_service_message_deleted` | INFO | `chat_id`, `message_id`, `content_type` — a DELETABLE service plaque (join/leave, owner change, title/photo, pin, timer, background, boost, topic edits, video-chat) was ACTUALLY deleted in a work group (post-work 2026-07-25: emitted by the delete task on success — `libs/telegram/service_messages.py::_delete_service_message` — never at spawn time); the creation plaques (`forum_topic_created`/`*_chat_created`) stay (undeletable) and log `group_message_ignored` |
| `group_service_delete_suppressed` | DEBUG | `chat_id`, `message_id`, `error` — an admin raced the delete / the plaque was already gone (routine) |
| `group_service_delete_task_failed` | ERROR | `task`, exc_info — the supervised fire-and-forget delete died on an exception outside its absorbed set (network/server class); pages via the done-callback (post-work 2026-07-25, error-handling.md §7) |
| `group_service_delete_forbidden` | ERROR (first) / DEBUG (repeat) | `chat_id`, `error` — `can_delete_messages` was revoked; pages ONCE per chat per process (F2-01 pattern), silent after |

## Topic sweep — RETIRED (T43, queue §9a ii)

`lab_topic_sweep_started` / `lab_topic_sweep_completed` /
`lab_topic_sweep_startup_failed` are GONE with the job that emitted them: her
topics accumulate now, because the topic IS the conversation the two rooms exist
to keep. An event name for a flow that no longer runs is a dead analytics key,
and the park-wide pairing guard would only ever see half of it. The DOCTOR's
sweep keeps its own pair.

## The two rooms (T34–T38, T40–T42)

| Event | Level | Keys |
|---|---|---|
| `room_mirror_started` | INFO | `room_id`, `twin_room_id`, `message_id`, `place` |
| `room_mirror_completed` | INFO | `room_id`, `twin_room_id`, `message_id`, `twin_message_id` |
| `room_mirror_untranslated` | ERROR | `room_id`, `twin_room_id`, `message_id` — the twin got the ORIGINAL words; a translation nobody could produce must never become a message nobody receives |
| `room_mirror_no_twin_surface` | WARNING | `twin_room_id`, `send_id`, `message_id` — her topic does not exist in the twin room yet (C14); the line is skipped rather than posted into General |
| `room_mirror_speaker_unknown` | WARNING | `room_id`, `user_id` — the roster changed mid-flight; words we would not have accepted are not copied |
| `room_edit_mirrored` | INFO | `room_id`, `twin_room_id`, `message_id`, `twin_message_id` |
| `room_edit_unknown_message` | DEBUG | `room_id`, `message_id` — a line predating the feed; nothing to revise |
| `room_edit_no_twin` | WARNING | `room_id`, `message_id` |
| `room_reaction_mirrored` | INFO | `room_id`, `twin_room_id`, `message_id`, `emoji` |
| `room_reaction_no_twin` | DEBUG | `room_id`, `message_id` |
| `room_reaction_unmirrored` | INFO | `room_id`, `message_id`, `kinds` — a custom or paid emoji a bot cannot set; every STANDARD one still lands |
| `room_reaction_echo_dropped` | DEBUG | `room_id`, `message_id` — our own reaction, or an anonymous admin's (C4) |
| `room_bot_text_no_place` | WARNING | `room_id`, `send_id` — `post_both` had nowhere to put a bot line in this room |
| `room_translate_failed` | WARNING | `source`, `target`, `contact_id`, `code`/`error` — the engine failed, or answered empty |
| `room_join_request_started` / `room_join_approved` / `room_join_declined` | INFO | `room_id`, `user_id` (+ `role`, `tag` on approve) |
| `room_deletion_mirror_started` / `_completed` | INFO | `group_id` (+ `count` / `deleted`) — the daemon's observer |
| `room_deletion_twin_failed` | ERROR | `group_id`, `message_id` — best-effort by design; the MARK stands |
| `room_deletion_unknown_room` / `_unknown_message` | DEBUG | `group_id` (+ `message_id`) |
| `observer_answer_posted_seam_failed` | ERROR | — the sink seam raised; the reply the room can already read is never un-recorded |
| `lab_dialog_line_not_addressed` | INFO | `send_id`, `thread_id`, `message_id` — T40: the line was mirrored, not sent to Claude |
| `lab_send_surfaces_transferred` | INFO | `send_id`, `from_send_id`, `rooms` — a reschedule adopted her card and topic |
| `lab_topic_anchor_no_thread` | DEBUG | `send_id`, `room_id` — this room's topic does not exist yet |
| `lab_card_copy_lost` / `_recreated` / `_recreate_failed` | ERROR / INFO / ERROR | `send_id`, `copy`, `room_id` (F2-62, per room) |
| `read_file_second_look_refused` | INFO | `telegram_id`, `surface` — T41: one fresh vision call per file |

## Orphan sweep (LAB2c — `lab/services/lab_orphan_sweep.py`, every 30 min via `scheduled_jobs.py`; skipped when no local server)

| Event | Level | Keys |
|---|---|---|
| `lab_orphan_sweep_started` | INFO | — |
| `lab_orphan_sweep_completed` | INFO | `deleted` — orphan files of ANY type pruned under the work dir |
| `lab_orphan_sweep_unlink_failed` | WARNING | `path`, `error` — one file's unexpected unlink failure (e.g. bot-api-uid ≠ app-uid permission); the sweep continues |
| `lab_orphan_sweep_unlink_failures` | ERROR | `failed` — count of unlink failures this run; one ERROR per run (not per file) so a persistent permission/mount misconfig reaches the error topic before the capped volume fills |

## Transport — local Bot API server (LAB2b — `libs/providers/infra.py`)

| Event | Level | Keys |
|---|---|---|
| `bot_local_api_server` | INFO | `base_url` — the bot session was built against the self-hosted local Bot API server (`is_local=True`); absent → today's cloud session |

## Inherited — topic engine (`libs/topics/topic_service.py`, `module=lab` in this surface)

`topic_sweep_run` / `topic_sweep_item_failed` are NOT in this table: the engine still emits them, but the lab stopped calling `TopicService.sweep` at T43, so they are unreachable on this surface. The doctor surface still emits both.

| Event | Level | Keys |
|---|---|---|
| `topic_created` | INFO | `group_id`, `key`, `thread_id` |
| `topic_deleted` | INFO | `group_id`, `thread_id`, `already_gone` |
| `topic_restored` | INFO | `group_id`, `thread_id`, `files` |
| `topic_create_race_lost` | WARNING | `group_id`, `key` — a concurrent `📂` create won the lock; this caller created after the poll window |
| `topic_restore_file_unavailable` | WARNING | `group_id`, `thread_id`, `file_kind`, `error` — a stale `file_id` on rebuild → placeholder posted |
| `topic_delete_failed` | ERROR | `group_id`, `thread_id`, `error` — kicked / lost rights; mark kept, retried next sweep |

## Inherited — group guard (`libs/middleware/feature/topic_group_guard.py`)

| Event | Level | Keys |
|---|---|---|
| `group_access_denied` | INFO | `chat_id`, `user_id`, `surface` — a non-operator pressed a board button |
| `group_text_deleted` | INFO | `chat_id`, `user_id`, `allowed` — text in the board topic (bot-cards-only) or non-operator text deleted |
| `general_hint_post_failed` | ERROR | `chat_id`, `user_id` — the self-deleting hint could not be posted (rights revoked / migration / transient); the junk message is STILL scheduled for deletion — the deletion is the guard's contract, the hint a courtesy (post-work, error-handling.md §5) |
| *(retired)* `group_delete_skipped` | — | no writer (grep empty): the guard now hands both ids to the shared `schedule_delete`, which suppresses an already-gone message itself rather than logging a skip |

## Receive milestones + dialog (Conveyor-1d)

| Event | Level | Keys |
|---|---|---|
| `lab_sink_write_failed` | ERROR | `send_id`, `milestone` — the sink raised; isolated (`_report_milestone`), lab flow continues |
| `lab_sink_event_written` / `lab_sink_skipped_duplicate` | INFO | (potential adapter `apps/potential/adapters/lab_sink.py`) `contact_id`, `send_id`, `event_type` — idempotency skip is loud |
| `lab_sink_blood_written` | INFO | (ф3 §4.5, potential adapter) `contact_id`, `value` — the `blood_type_verified` hook wrote the audit event + overwrote `contacts.blood_type` (idempotency skip reuses `lab_sink_skipped_duplicate`) |
| `lab_send_cancelled_started` / `_completed` | INFO | `send_id`, `reason` (`rescheduled` / `closed_by_manager`) |
| `lab_send_cancel_noop` | INFO | `send_id` — already cancelled/terminal (idempotent) |
| `lab_board_card_deleted_on_reschedule` | INFO | `send_id`, `message_id` — (F2-35) a `reason="rescheduled"` cancel DELETED the old board card outright (a replacement send + card follow right after) instead of tombstoning it; `closed_by_manager` keeps the existing tombstone edit |
| `lab_board_card_delete_failed` | ERROR | `send_id`, `message_id`, `error` — (F2-35) the reschedule's board-card delete hit a Telegram transient AFTER `mark_cancelled` committed; degraded (error-handling.md §5) so the caller's replacement `create_send` proceeds — a best-effort tombstone strip follows so the stale card cannot keep a live keyboard |
| `lab_topic_open_on_came_failed` | ERROR | `send_id`, `error` — (F2-32 trigger #1) the lazy topic-open on «Keldi» hit a transient (Telegram/Redis) AFTER ARRIVED committed; degraded — the board repaint + sink milestone still run, the card keeps its blue Mavzu so the next trigger re-attempts |
| `lab_deliver_started` / `_completed` | INFO | `lab_id`, `send_id` — manager message posted into the girl/general topic |
| `lab_deliver_thread_gone` | WARNING | `lab_id`, `send_id`, `thread_id` — the girl's topic was swept/hand-deleted; the deliver path aligns DB truth, drops the Redis cache, rebuilds the topic 1:1 and redelivers ONCE (fix-3 §4.6). A 2nd thread-gone propagates to the crash choke point |
| `lab_dialog_started` / `lab_dialog_turn` / `lab_dialog_confirmed` / `lab_dialog_completed` | INFO | `lab_id`, `send_id`, `flow_run_id` — (`lab_dialog_cancelled` has no writer; a ◀ writes the `cancelled` FATE row, it does not log its own event) |
| `lab_dialog_sink_failed` | ERROR | `lab_id`, `send_id` — the ✅ commit's sink write broke; pages the error topic and CLOSES the dialog (fix-2 F2-53 §8: the pressed keyboard was already stripped, the screen STAYS; recovery is a manual owner op) |
| `observer_proposal_raised` / `_superseded` / `_confirmed` / `_expired` + `observer_confirm_keyboard_stripped` / `observer_outdated_press` / `observer_superseded_keyboard_strip_failed` / `observer_fate_write_failed` | INFO/ERROR/WARNING | f7/f8a — the lab surface shares the observer vocabulary; full rows in `system/apps/doctor/logging-events.md` (§Observer proposals). f8a retired `observer_sent_stamp_edit_failed` (sent-stamps gone); fix-2 (F2-53 §5/§8) retired `observer_proposal_cancelled` + `observer_confirmation_deleted` — a passed ✅ STRIPS the pressed keyboard (`_run_lab_confirm`/`_run_general_relay`), group messages are never deleted |
| `lab_press_refused_not_operator` | INFO | `apps/lab/features/dialog/handlers.py::_confirm_gate` step 1 (f8a §4.1 R5) — a non-operator pressed ✅ (the only surviving lab button — fix-2 F2-53 §5 retired ✏️/◀); the button is the lab operator's only | `lab_id`, `manager_id` |
| `lab_confirm_general_ignored` | INFO | `apps/lab/features/dialog/handlers.py::_confirm_gate` (f8a §3 row 5) — a press landed in the General thread (`thread_id=None`), which owns no proposal; dropped, logged | `lab_id`, `manager_id` |
| `file_classify_failed` | WARNING | (`libs.vision.classifier`) `file_row_id` — classification degraded to `unclassified` |
| `gcs_reupload_started` / `_completed` / `gcs_reupload_row_failed` / `gcs_reupload_file_gone` | INFO/ERROR/WARNING | (`libs.files.reconcile`) `file_row_id`, `count` |
| `gcs_orphan_sweep_started` / `_completed` | INFO | (`libs.files.reconcile`) `env`, `listed`, `deleted` |
| `vision_infra_error` / `vision_error_throttled` / `document_read_dead_letter` | ERROR/WARNING/WARNING | (`libs.vision.escalation` / `libs.llm.engine.document_reader`) `source`, `cause`, `detail` |

## ф5а — the per-topic conductor (lab surface)

The lab dialog rides the shared conductor + engine; the conductor/engine rows
(`topic_line_enqueued` · `topic_batch_started` · `topic_batch_failed` ·
`topic_runner_missing` · `topic_queue_recovered` · `topic_turns_task_failed` ·
`brain_dialog_rebuild_streak_capped` · `brain_dialog_turn_rebuilt` ·
`brain_dialog_marker_scrubbed` · the f8a FAILED-turn retry family
`brain_dialog_claude_error_retry` · `topic_retry_armed` · `topic_retry_attempt` ·
`topic_retry_recovered` · `observer_watchman_stalled`) are catalogued with their
keys in `system/apps/doctor/logging-events.md` (shared engine — same names, both
surfaces; a lab group turn FAILS and retries the same way). Lab-flow rows:

| event | level | where |
|---|---|---|
| `topic_batch_dropped_no_case` | WARNING | `apps/lab/features/dialog/runner.py::build_lab_batch_runner` — the girl topic died between enqueue and run; the line texts ride the event |
| `lab_expected_line_skipped` | ERROR (exception) | `apps/lab/features/dialog/runner.py` (ф6 T14) — a malformed send snapshot; the ОЖИДАЕТСЯ line degrades to empty, never a dead turn (post-work: raised warning→exception so the data defect reaches the error topic) | `thread_id`, `send_id` |

## f8b — deliveries map (lab side; girl-topic reply resolution)

| event | level | where |
|---|---|---|
| `delivered_ref_record_failed` | ERROR | `libs/flows/delivered_refs.py::record_delivered_ref` — `apps/lab/services/board_service.py::deliver_message` writes one `manager_msg` ref (+ a `file` ref per file) for every delivery; a write failure only costs the reply-resolution fallback, never the delivery (C15) — but it PAGES (post-work: an outage at WARNING was invisible). General deliveries store `thread_id=NULL` (C4). |

## fix-3 (conveyor-2-fix-3) — new events

| Event | Level | Keys |
|---|---|---|
| `general_message_deleted` | INFO | `chat_id`, `user_id`, `allowed`, `content_type` — every human message on the board thread is deleted (§4.19); logger `libs.middleware.feature.topic_group_guard` |
| `lab_topic_anchor_inline_attempt_failed` | WARNING | `send_id`, `error` — the background anchor hit a transient; the sweep owns the retry (§4.16) |
| `lab_topic_anchor_sweep_item_failed` | ERROR | `send_id` — one row's anchor re-attempt raised; the rest of the sweep continues |
| `lab_topic_anchor_stuck` | ERROR (then INFO) | `send_id`, `pending_for_s` — a bound topic with no anchor past 10 min, paged ONCE |
| `lab_topic_anchor_skipped` / `lab_topic_anchor_present` | DEBUG | `send_id` — nothing to anchor / already anchored (idempotent) |
| `lab_deliver_quote_dropped` | DEBUG | `send_id`, `thread_id` — the native reply quote was dropped because the anchor had not landed |
| `lab_rebuild_program_started` / `_completed` | INFO | `send_id`, `was`, `program` — a still-EMPTY send (ANNOUNCED or ARRIVED) re-cut for a new program (primary-and-transition §4.4) |
| `lab_rebuild_program_refused` | INFO **or** ERROR | `send_id`, `status`, `reason` — the lab-side belt (primary-and-transition §4.4). `reason="status"` (INFO): a closed/cancelled send is nobody's to re-cut. `reason="filled_slots"` (ERROR, + `was`/`program`): the panel already holds a fill, so the program column and the panel have DIVERGED — a switch raced a concurrent accept (grill G2) and the topic is paged deliberately |
| `lab_rebuild_program_noop` / `_gone` / `_lab_missing` | DEBUG / WARNING | `send_id` |
| `topic_batch_dropped_general` | ERROR | `chat_id`, `lines` — a line reached the batch runner from General; it should have been deleted by the guard |
