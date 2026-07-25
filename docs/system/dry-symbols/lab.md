# dry symbols — lab — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 9be85a40 · symbols 172 · documented 91 · undocumented 81 -->

## apply
`apply_slotting(snapshot, inp, today, operator_id, now, file_kind) -> tuple[LabSnapshot, FileVerdict]` — The whole code rulebook. Returns the NEW snapshot + the file verdict, and · `apps/lab/services/slotting.py:175`
`apply_to_snapshot(send_id, mutate) -> LabSnapshot` — Atomic read-modify-write in ONE txn: take the row's `FOR UPDATE` lock, · `apps/lab/repositories/lab_repo.py:362`

## board
`board_header() -> str` · `apps/lab/features/board/templates.py:75`
`board_topic_title() -> str` · `apps/lab/features/board/templates.py:69`

## build
`build_expected_line(empty_slot_labels, last_file_age_s) -> str` — Compose the lab ОЖИДАЕТСЯ line from the still-empty panel slots and the · `apps/lab/services/expected_line.py:19`
`build_initial_snapshot(program, passport_name) -> LabSnapshot` — One empty `Slot` per panel item — the first-intake STATE. · `apps/lab/models/snapshot.py:103`
`build_lab_batch_runner(container) -> TopicBatchRunner` — Register-per-surface runner: the conductor calls this with one topic's · `apps/lab/features/dialog/runner.py:315`

## cancel
`cancel_send(send_id, reason) -> None` · `apps/lab/adapters/lab_link.py:53`
`cancel_send(send_id, reason) -> None` — 1d №6 + F2-35: cancel a send (reschedule re-dispatch / reasoned · `apps/lab/services/send_service.py:263`

## card
`card_caption(send, snapshot, expanded, manager, closed_at) -> str` — The ONE checklist-card caption — board and pinned topic share this render. · `apps/lab/features/board/intake_render.py:152`
`card_keyboard(send, place, expanded, collected, jump_url) -> InlineKeyboardMarkup` — The ONE checklist-card keyboard. `place="topic"` omits the Mavzu button · `apps/lab/features/board/render.py:166`
`card_line(parts) -> str` — Join non-empty caption parts with the ` · ` separator. · `apps/lab/features/board/templates.py:158`

## claim
`claim_buffered(queue_id) -> bool` — Flush-side CAS on a drop journaled by `journal_drop`: re-arm the crash · `apps/lab/services/lab_intake_service.py:509`
`claim_due(now, limit) -> list[QueueRow]` — Due rows — both 'queued' (parked) and 'processing' (in-flight past its · `apps/lab/repositories/lab_repo.py:459`

## collected
`collected_header(m) -> str` · `apps/lab/features/board/templates.py:148`
`collected_set(send_id) -> CollectedSet` — Read + assemble the fully-collected lab set for `send_id`. · `apps/lab/adapters/collected_set.py:58`
`collected_short(n) -> str` · `apps/lab/features/board/templates.py:152`

## confirm
`confirm_came() -> str` · `apps/lab/features/board/templates.py:36`
`confirm_keyboard(sid, kind) -> InlineKeyboardMarkup` — The yes/no confirm row (blue) — needs only the send id, no DB read. · `apps/lab/features/board/render.py:119`
`confirm_not_came() -> str` · `apps/lab/features/board/templates.py:40`

## create
`create_board_router() -> Router` · `apps/lab/features/board/handlers.py:86`
`create_lab_dialog_router() -> Router` · `apps/lab/features/dialog/handlers.py:123`
`create_send(contact_id, lab_id, program, passport_file_id, passport_name, appointment_date, note_uz) -> int` · `apps/lab/adapters/lab_link.py:32`
`create_send(lab_id, program, passport_file_id, contact_id, appointment_date, note_uz) -> int` — INSERT a send (status announced) + its `announced` event, atomically. · `apps/lab/repositories/lab_repo.py:81`
`create_send(lab_id, program, passport_file_id, passport_name, contact_id, appointment_date, note_uz) -> int` — Insert a send and post its state-1 card into the lab board topic. Seeds · `apps/lab/services/send_service.py:92`

## deliver
`deliver(lab_id, send_id, text_uz, files, reply_to_message_id, sender_id, origin) -> int` · `apps/lab/adapters/lab_link.py:56`
`deliver_message(lab_id, send_id, text_uz, files, reply_to_message_id, sender_id, origin) -> int` — 1d №6b: post a manager message (already name-prefixed by the · `apps/lab/services/board_service.py:75`

## drain
`drain_pending_batch_intake() -> None` — Await the flush tasks (E2E teardown — testing.md §21). · `apps/lab/features/board/intake_batch.py:203`
`drain_pending_surface_tasks() -> None` — E2E teardown (testing.md §21). · `apps/lab/services/lab_send_watchman.py:91`

## edit
`edit_card_caption(sender, group_id, message_id, send, snapshot, place, expanded, jump_url, manager, closed_at, log_event) -> None` — Repaint a live card's caption + keyboard in ONE edit (a markup-less caption · `apps/lab/features/board/card_ops.py:83`
`edit_card_caption_raw(sender, group_id, message_id, caption, kb, log_event) -> None` — The low-level card-caption edit shared by the send-aware helper and the · `apps/lab/features/board/card_ops.py:117`

## header
`header_caption(send, snapshot) -> str` — The `🤰 · <state> N/M` line shared by the board card and the topic header. · `apps/lab/features/board/intake_render.py:75`
`header_state(snapshot) -> str` — The aggregate header's state line (no program emoji), from the snapshot. · `apps/lab/features/board/intake_render.py:65`

## intake
`intake_file(send_id, file_id, file_kind, group_id, thread_id, operator_id, mime, source_message_id, attempt, queue_row_id) -> bool` — Journal-first-of-all → download → capture → operator run → ONE posted · `apps/lab/services/lab_intake_service.py:519`
`intake_general_file(group_id, message_id, from_id, file_id, file_kind, mime, caption, ts) -> None` — Row 30: a file in the lab General thread — captured + glanced like a · `apps/lab/services/lab_intake_service.py:1038`

## is
`is_complete(snapshot) -> bool` — Every panel slot filled — the trigger for the AI «collected» check. · `apps/lab/services/slotting.py:81`
`is_operator(telegram_id, lab_id) -> bool` · `apps/lab/repositories/lab_partners_repo.py:42`

## jump
`jump_link(group_id, thread_id) -> str` · `apps/lab/services/board_service.py:298`
`jump_url_for(group_id, send) -> str | None` — The deep link into a send's personal topic, or None if it has none. · `apps/lab/features/board/render.py:50`

## list
`list_hide() -> str` · `apps/lab/features/board/templates.py:20`
`list_show() -> str` · `apps/lab/features/board/templates.py:16`

## mark
`mark_came(send_id, created_by) -> None` · `apps/lab/repositories/lab_repo.py:129`
`mark_came(send_id, operator_id) -> None` · `apps/lab/services/send_service.py:173`
`mark_cancelled(send_id, reason, created_by) -> None` — 1d №6: status→cancelled + the reasoned audit row, ONE txn (the · `apps/lab/repositories/lab_repo.py:145`
`mark_collected(send_id, operator_id, dialog_id, composed_ru, composed_uz) -> dict[str, Any]` — The final AI «collected» approval: verify completeness, write the · `apps/lab/services/lab_intake_service.py:335`
`mark_dead(queue_id) -> None` · `apps/lab/repositories/lab_repo.py:512`
`mark_done(queue_id) -> None` · `apps/lab/repositories/lab_repo.py:507`
`mark_no_show(send_id, created_by) -> None` · `apps/lab/repositories/lab_repo.py:137`
`mark_no_show(send_id, operator_id) -> None` · `apps/lab/services/send_service.py:228`
`mark_topic_swept(send_id) -> None` — NULL the thread + append `topic_deleted` (the sweep write-port target). · `apps/lab/repositories/lab_repo.py:250`

## not
`not_arrived_yet() -> str` · `apps/lab/features/board/templates.py:64`
`not_came() -> str` · `apps/lab/features/board/templates.py:28`

## overdue
`overdue(now) -> list[OverdueTopic]` · `apps/lab/services/topic_sweep_source.py:35`
`overdue_topics(cutoff) -> list[OverdueTopicRow]` — Sends with a live topic, not no-show, idle since before `cutoff`. · `apps/lab/repositories/lab_repo.py:215`

## panel
`panel_block(program) -> str` — Render the program's checklist as plain ⬜ lines (no marks in LAB1). · `apps/lab/features/board/panels.py:154`
`panel_items(program) -> tuple[PanelItem, ...]` — The ordered panel items for a program (the slot keys + display labels). · `apps/lab/features/board/panels.py:149`
`panel_marks(snapshot) -> str` — The checklist block: ✅/⬜ + display per slot, in panel-item order. · `apps/lab/features/board/intake_render.py:89`

## post
`post_card_photo(sender, group_id, thread_id, photo, send, snapshot, place, expanded, jump_url, manager, closed_at) -> Message` — Post the passport photo as a checklist card (caption + keyboard) — the ONE · `apps/lab/features/board/card_ops.py:49`
`post_notice(group_id, thread_id, source_message_id, text) -> int` — Poller entrypoint: post a one-off notice (the dead-letter line) as a fresh · `apps/lab/services/lab_intake_service.py:1268`
`post_topic_anchor(send, cfg, thread_id, snapshot, manager, restored) -> None` — Post the pinned passport card into the (already-created) personal topic · `apps/lab/services/board_service.py:259`

## refresh
`refresh_board_keyboard(send_id, force_no_topic) -> None` — Repaint the board card's keyboard from current state — the Mavzu button · `apps/lab/services/board_service.py:301`
`refresh_processing_deadline(queue_id, next_attempt_at) -> bool` — CAS: re-arm the crash deadline of a still-unclaimed attempt-0 · `apps/lab/repositories/lab_repo.py:490`

## run
`run_intake_poller_once(app) -> None` — One pass of the intake retry poller (registered in scheduled_jobs.py). · `apps/lab/services/intake_queue_poller.py:260`
`run_orphan_sweep_once(root) -> None` · `apps/lab/services/lab_orphan_sweep.py:60`
`run_sweep_once() -> int` — Re-attempt every board-card-less send past the in-flight window; · `apps/lab/services/lab_send_watchman.py:119`

## set
`set_board_expanded(send_id, expanded) -> None` — Surgically set ONE snapshot key (jsonb_set) — F2-54: the board card's · `apps/lab/repositories/lab_repo.py:341`
`set_board_message_id(send_id, message_id) -> None` · `apps/lab/repositories/lab_repo.py:122`
`set_header_message_id(send_id, message_id) -> None` — Surgically set ONE snapshot key (jsonb_set) — never clobbers slots a · `apps/lab/repositories/lab_repo.py:330`
`set_queue_reply(queue_id, reply_message_id) -> None` — Fill the reply anchor once the placeholder message id is known. · `apps/lab/repositories/lab_repo.py:437`
`set_snapshot(send_id, snapshot) -> None` — Overwrite the typed snapshot (1-statement UPDATE — the create-time seed). · `apps/lab/repositories/lab_repo.py:322`
`set_topic_thread(send_id, thread_id, restored, created_by) -> None` · `apps/lab/repositories/lab_repo.py:165`

## status
`status_glyph(status, collected) -> str` — The topic-title glyph, keyed on arrival status AND slot completeness · `apps/lab/features/board/render.py:57`
`status_line(verdict) -> str` — The fixed code-set first line of a per-file reply (hard-UZ on screen). · `apps/lab/features/board/templates.py:93`

## toggle
`toggle_list(send_id, show) -> tuple[str, InlineKeyboardMarkup]` — Recompute the board card caption + keyboard with the panel shown/hidden. · `apps/lab/services/board_service.py:353`
`toggle_topic_card(send_id, show) -> tuple[str, InlineKeyboardMarkup]` — Recompute the pinned TOPIC card caption + keyboard (its own toggle · `apps/lab/services/board_service.py:332`

## topic
`topic() -> str` · `apps/lab/features/board/templates.py:48`
`topic_title(send, passport_name, manager, collected) -> str` — Personal-topic title: `⏳/🔵/🟢/❌ Фамилия И.О. (Manager)`, clamped to the · `apps/lab/features/board/render.py:72`

## other verbs
`active() -> list[LabPartner]` · `apps/lab/repositories/lab_partners_repo.py:31`
`arrived_waiting_results() -> str` · `apps/lab/features/board/templates.py:57`
`back_no() -> str` · `apps/lab/features/board/templates.py:44`
`base_caption(send) -> str` · `apps/lab/features/board/render.py:101`
`bump_attempt(queue_id, next_attempt_at) -> None` · `apps/lab/repositories/lab_repo.py:478`
`by_thread(thread_id) -> LabSend | None` — Reverse lookup a live send by its bound topic thread (the intake seam). · `apps/lab/repositories/lab_repo.py:315`
`came() -> str` · `apps/lab/features/board/templates.py:24`
`cancelled_by_manager() -> str` · `apps/lab/features/board/templates.py:32`
`checking_header(n, m) -> str` · `apps/lab/features/board/templates.py:140`
`checklist_blocks(snapshot) -> tuple[str, ...]` — F2-60/F2-51: analyses / УЗИ (incl. video, F2-56) / anketa, blank-line · `apps/lab/features/board/intake_render.py:140`
`classify_freshness(form_date, today) -> Freshness` — ≤14d FRESH · else TOO_OLD (rejected). Undated forms never reach here — · `apps/lab/services/slotting.py:26`
`closed_at(send_id) -> datetime | None` — The terminal event's timestamp for a NO_SHOW/CANCELLED send (F2-34 · `apps/lab/repositories/lab_repo.py:195`
`collecting_header(n, m) -> str` · `apps/lab/features/board/templates.py:144`
`could_not_process() -> str` · `apps/lab/features/board/templates.py:122`
`dead_letter_line() -> str` · `apps/lab/features/board/templates.py:106`
`deviations(snap) -> list[tuple[str, Parameter]]` — Derived view: every filled slot's parameter whose flag is not normal, · `apps/lab/models/snapshot.py:114`
`donor_slice(send_id) -> CollectedSet` — ф6 §4.5-4: the DONOR-panel subset of the collected set — the doctor-2 · `apps/lab/adapters/collected_set.py:44`
`download_retrying() -> str` · `apps/lab/features/board/templates.py:99`
`enqueue(send_id, file_id, file_kind, thread_id, category, next_attempt_at, status, source_message_id) -> int` — Insert the file's queue-journal row (fix-2 §4.11б: created FIRST OF ALL, · `apps/lab/repositories/lab_repo.py:398`
`ensure_send_surface(send_id, resumed, snapshot) -> None` — fix-1 F2-27/F2-28: (re)post the send's surface half — each step · `apps/lab/services/send_service.py:134`
`expected_line_for_snapshot(snap, now) -> str` — Extract the composer's inputs from a send snapshot: the RU labels of the · `apps/lab/services/expected_line.py:40`
`file_reply(verdict, seen_description, duplicate_of_name) -> str` — Per-file reply = the code-set status line + the operator's UZ 'what I · `apps/lab/features/board/intake_render.py:39`
`final_check(send_id, group_id, operator_id) -> str | None` — The «collected» approval: a second operator turn that may call · `apps/lab/services/lab_intake_service.py:1112`
`finding_entries(snap) -> list[dict[str, object]]` — Derived view (ф3 §4.4): one finding dict per filled slot flagged · `apps/lab/models/snapshot.py:126`
`fire_lab_surface(ensure_surface, send_id) -> None` — Supervised fire-and-forget — the manager's confirm never waits on the · `apps/lab/services/lab_send_watchman.py:78`
`force_uz() -> None` — The lab group surface renders in Uzbek for everyone. · `apps/lab/features/board/render.py:45`
`foreign_slotted_contact(content_hash, exclude_contact_id) -> ForeignDuplicate | None` — fix-2b §4.3 anti-fraud authority: has a byte-identical file (same · `apps/lab/repositories/lab_repo.py:280`
`get(send_id) -> LabSend | None` · `apps/lab/repositories/lab_repo.py:116`
`has_event(send_id, event_type) -> bool` · `apps/lab/repositories/lab_repo.py:185`
`journal_drop(send_id, file_id, file_kind, thread_id, source_message_id) -> int` — Journal a file AT ARRIVAL (owner 2026-07-08, restart-loss fix): the · `apps/lab/services/lab_intake_service.py:480`
`manager_pseudonym(send_id) -> str | None` — The pseudonym of the manager who owns this send's girl, for the topic · `apps/lab/repositories/lab_repo.py:264`
`open_topic(send_id, operator_id) -> int` — Ensure the personal topic exists (create / rebuild) and return its id. · `apps/lab/services/board_service.py:207`
`passport_files(send_id) -> list[FileRef]` — Files to re-post on rebuild (LAB1: just the passport photo). · `apps/lab/repositories/lab_repo.py:206`
`pending_surface_sends(cutoff) -> list[PendingSurfaceRow]` — F2-29: sends whose board card never posted (Clarify 4 — post-F2-32 the · `apps/lab/repositories/lab_repo.py:235`
`program_emoji(program) -> str` · `apps/lab/features/board/render.py:88`
`prune_orphan_files(root, now_ts, max_age_s) -> int` — Delete EVERY file under `root` older than `max_age_s` (all types — the local · `apps/lab/services/lab_orphan_sweep.py:21`
`queued_line() -> str` · `apps/lab/features/board/templates.py:115`
`read_snapshot(send_id) -> LabSnapshot` — Validate the typed snapshot off the jsonb column (DB = source of truth). · `apps/lab/repositories/lab_repo.py:352`
`record(send_id, inp, operator_id, file_kind, dialog_id, blood_type) -> dict[str, Any]` — The tool's write path (CODE authority): atomically read the snapshot · `apps/lab/services/lab_intake_service.py:201`
`redue(queue_id, next_attempt_at, category) -> None` — Re-arm the existing journal row after a failed run — flips a born- · `apps/lab/repositories/lab_repo.py:445`
`register() -> None` · `apps/lab/mcp_tools.py:320`
`registry_from_partners(rows) -> LabRegistry` — Map active `lab_partners` rows to the in-process registry · `apps/lab/config.py:34`
`repaint_from_trail(send_id, file_id, group_id, thread_id, reply_id, operator_id) -> RepaintOutcome` — #12C: a queued row whose file ALREADY has a trail is a RENDER debt, not · `apps/lab/services/lab_intake_service.py:875`
`retry_seconds(category) -> int` — The single source of truth for the re-due interval per retry category — · `apps/lab/services/intake_queue_poller.py:43`
`send_id_from_key(key) -> int` — Inverse of the `send:{id}` topic key — used by the sweep writeback. · `apps/lab/services/topic_sweep_source.py:23`
`submit_file(intake, sender, send_id, group_id, thread_id, file_id, file_kind, mime, source_message_id, operator_id) -> None` — Journal the drop (durable BEFORE any buffering — restart-safe), then · `apps/lab/features/board/intake_batch.py:120`
`touch_activity(send_id) -> None` · `apps/lab/repositories/lab_repo.py:180`
`waiting() -> str` · `apps/lab/features/board/templates.py:53`

## types
`BoardTemplates` · `apps/lab/features/board/templates.py:13`
`FileTrail` · `apps/lab/models/snapshot.py:63`
`FileVerdict` — The per-file outcome the code authority assigns (drives the reply line + · `apps/lab/models/enums.py:53`
`ForeignDuplicate` · `apps/lab/models/duplicate.py:11`
`Freshness` — Form age vs today (fix-1 D4): single 14-day threshold. · `apps/lab/models/enums.py:46`
`LabCardAction` · `apps/lab/features/board/callbacks.py:11`
`LabConfig` · `apps/lab/config.py:18`
`LabEventType` — Append-only event types in lab_events (snake_case analytics keys). · `apps/lab/models/enums.py:27`
`LabPartner` · `apps/lab/repositories/lab_partners_repo.py:12`
`LabProgram` — The girl's program — selects which required-analyses panel the board · `apps/lab/models/enums.py:7`
`LabSend` · `apps/lab/models/send.py:14`
`LabSendStatus` — Lifecycle of one send (one row in lab_sends). · `apps/lab/models/enums.py:16`
`LabSnapshot` · `apps/lab/models/snapshot.py:78`
`OverdueTopicRow` — A send with a live topic that is idle past the cutoff — sweep candidate. · `apps/lab/repositories/lab_repo.py:32`
`PanelItem` · `apps/lab/features/board/panels.py:31`
`Parameter` · `apps/lab/models/snapshot.py:22`
`PendingSurfaceRow` — A send whose board card never posted — F2-29 watchman sweep candidate. · `apps/lab/repositories/lab_repo.py:41`
`QueueRow` — A claimed intake-queue row the poller re-runs (Tasks 8/16). · `apps/lab/repositories/lab_repo.py:58`
`RepaintOutcome` — The result of a poller repaint (H1): whether the card was repainted from · `apps/lab/services/lab_intake_service.py:113`
`Slot` · `apps/lab/models/snapshot.py:37`
`SlotDecision` — One operator-decided slot fill (which panel item, the analysis, its rows). · `apps/lab/services/slotting.py:36`
`SlottingInput` — The operator's judgment about one file, fed to the code authority. · `apps/lab/services/slotting.py:53`

## errors

## services
`BoardService` · `apps/lab/services/board_service.py:57`
`LabGroupFilter` · `apps/lab/features/board/filters.py:13`
`LabIntakeService` · `apps/lab/services/lab_intake_service.py:142`
`LabOverdueTopicSource` · `apps/lab/services/topic_sweep_source.py:28`
`LabPartnersRepository` · `apps/lab/repositories/lab_partners_repo.py:25`
`LabRepository` · `apps/lab/repositories/lab_repo.py:75`
`LabSendWatchmanService` — Re-attempts every send whose board card never landed; pages the error · `apps/lab/services/lab_send_watchman.py:97`
`SendService` · `apps/lab/services/send_service.py:57`
`SendServiceLabDispatcher` · `apps/lab/adapters/lab_link.py:18`
`SnapshotCollectedSetReader` — Builds a CollectedSet from a send's snapshot + journal + files rows. · `apps/lab/adapters/collected_set.py:34`

## constants
`AFC_SLOT_ID = 'us_pelvis_afc'` · `apps/lab/features/board/panels.py:25`
`ANKETA_SLOT_ID = 'anketa'` · `apps/lab/features/board/panels.py:26`
`BLOOD_SLOT_ID = 'blood_group_rh'` · `apps/lab/features/board/panels.py:27`
`CAPTION_BUDGET = 1024 - 50` · `apps/lab/features/board/intake_render.py:36`
`DOWNLOAD_RETRY_ATTEMPTS = 3` · `apps/lab/services/lab_intake_service.py:109`
`DOWNLOAD_RETRY_TIMEOUT_S = 10.0` · `apps/lab/services/lab_intake_service.py:110`
`MAX_AGE_DAYS = 14` · `apps/lab/services/slotting.py:23`
`MAX_ATTEMPTS = 5` · `apps/lab/services/intake_queue_poller.py:40`
`ORPHAN_AGE_S = 3600` · `apps/lab/services/lab_orphan_sweep.py:18`
`PANEL_ITEMS = {LabProgram.SURROGATE: _SURROGATE, LabProgram.SURROGATE_DONO…` · `apps/lab/features/board/panels.py:142`
`POLL_BATCH = 5` · `apps/lab/services/intake_queue_poller.py:49`
`PROCESSING_DEADLINE_S = 900` · `apps/lab/services/lab_intake_service.py:106`
`RETRY_CREDIT_S = 3600` · `apps/lab/services/intake_queue_poller.py:39`
`RETRY_TRANSIENT_S = 60` · `apps/lab/services/intake_queue_poller.py:38`
`UZI_VIDEO_SLOT_ID = 'uzi_video'` · `apps/lab/features/board/panels.py:28`
