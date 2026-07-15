# dry symbols — lab — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 716cf91d · symbols 171 · documented 84 · undocumented 87 -->

## apply
`apply_slotting(snapshot, inp, today, operator_id, now, file_kind) -> tuple[LabSnapshot, FileVerdict]` — The whole code rulebook. Returns the NEW snapshot + the file verdict, and · `apps/lab/services/slotting.py:175`
`apply_to_snapshot(send_id, mutate) -> LabSnapshot` — Atomic read-modify-write in ONE txn: take the row's `FOR UPDATE` lock, · `apps/lab/repositories/lab_repo.py:315`

## board
`board_header() -> str` · `apps/lab/features/board/templates.py:87`
`board_topic_title() -> str` · `apps/lab/features/board/templates.py:81`

## build
`build_expected_line(empty_slot_labels, last_file_age_s) -> str` — Compose the lab ОЖИДАЕТСЯ line from the still-empty panel slots and the · `apps/lab/services/expected_line.py:19`
`build_initial_snapshot(program, passport_name) -> LabSnapshot` — One empty `Slot` per panel item — the first-intake STATE. · `apps/lab/models/snapshot.py:98`
`build_lab_batch_runner(container) -> TopicBatchRunner` — Register-per-surface runner: the conductor calls this with one topic's · `apps/lab/features/dialog/runner.py:164`

## cancel
`cancel_send(send_id, reason) -> None` · `apps/lab/adapters/lab_link.py:52`
`cancel_send(send_id, reason) -> None` — 1d №6: cancel a send (reschedule re-dispatch / reasoned close) — · `apps/lab/services/send_service.py:331`

## cancelled
`cancelled_by_manager() -> str` · `apps/lab/features/board/templates.py:44`
`cancelled_rescheduled() -> str` · `apps/lab/features/board/templates.py:39`

## card
`card_caption(send, snapshot, expanded, manager) -> str` — The ONE checklist-card caption — board and pinned topic share this render. · `apps/lab/features/board/intake_render.py:96`
`card_keyboard(send, place, expanded, collected, jump_url, has_topic) -> InlineKeyboardMarkup` — The ONE checklist-card keyboard. `place="topic"` omits the Mavzu button · `apps/lab/features/board/render.py:193`
`card_line(parts) -> str` — Join non-empty caption parts with the ` · ` separator. · `apps/lab/features/board/templates.py:182`

## claim
`claim_buffered(queue_id) -> bool` — Flush-side CAS on a drop journaled by `journal_drop`: re-arm the crash · `apps/lab/services/lab_intake_service.py:421`
`claim_due(now, limit) -> list[QueueRow]` — Due rows — both 'queued' (parked) and 'processing' (in-flight past its · `apps/lab/repositories/lab_repo.py:408`

## collected
`collected_header(m) -> str` · `apps/lab/features/board/templates.py:172`
`collected_set(send_id) -> CollectedSet` — Read + assemble the fully-collected lab set for `send_id`. · `apps/lab/adapters/collected_set.py:58`
`collected_short(n) -> str` · `apps/lab/features/board/templates.py:176`

## confirm
`confirm_came() -> str` · `apps/lab/features/board/templates.py:48`
`confirm_keyboard(sid, kind) -> InlineKeyboardMarkup` — The yes/no confirm row (blue) — needs only the send id, no DB read. · `apps/lab/features/board/render.py:142`
`confirm_not_came() -> str` · `apps/lab/features/board/templates.py:52`
`confirm_stale() -> str` — ф6 T15: the ✅ landed after new lines arrived — no ghost commit; the · `apps/lab/features/dialog/templates.py:29`

## create
`create_board_router() -> Router` · `apps/lab/features/board/handlers.py:63`
`create_lab_dialog_router() -> Router` · `apps/lab/features/dialog/handlers.py:77`
`create_send(contact_id, lab_id, program, passport_file_id, passport_name, appointment_date, note_uz) -> int` · `apps/lab/adapters/lab_link.py:31`
`create_send(lab_id, program, passport_file_id, contact_id, appointment_date, note_uz) -> int` — INSERT a send (status announced) + its `announced` event, atomically. · `apps/lab/repositories/lab_repo.py:71`
`create_send(lab_id, program, passport_file_id, passport_name, contact_id, appointment_date, note_uz) -> int` — Insert a send and post its state-1 card into the lab board topic. Seeds · `apps/lab/services/send_service.py:112`

## deliver
`deliver(lab_id, send_id, text_uz, files) -> int` · `apps/lab/adapters/lab_link.py:55`
`deliver_message(lab_id, send_id, text_uz, files) -> int` — 1d №6b: post a manager message (already name-prefixed by the · `apps/lab/services/board_service.py:63`

## drain
`drain_pending_anchor_tasks() -> None` — Await the eager-topic anchor f&f tasks (E2E teardown — testing.md §21). · `apps/lab/services/send_service.py:75`
`drain_pending_batch_intake() -> None` — Await the flush tasks (E2E teardown — testing.md §21). · `apps/lab/features/board/intake_batch.py:260`

## edit
`edit_card_caption(sender, group_id, message_id, send, snapshot, place, expanded, jump_url, manager, has_topic, log_event) -> None` — Repaint a live card's caption + keyboard in ONE edit (a markup-less caption · `apps/lab/features/board/card_ops.py:81`
`edit_card_caption_raw(sender, group_id, message_id, caption, kb, log_event) -> None` — The low-level card-caption edit shared by the send-aware helper and the · `apps/lab/features/board/card_ops.py:114`
`edit_hint() -> str` · `apps/lab/features/dialog/templates.py:13`
`edit_reply(group_id, reply_id, text) -> None` — Poller entrypoint: edit a parked file's reply ladder (dead-letter line). · `apps/lab/services/lab_intake_service.py:860`

## header
`header_caption(send, snapshot) -> str` — The `🤰 · <state> N/M` line shared by the board card and the topic header. · `apps/lab/features/board/intake_render.py:64`
`header_state(snapshot) -> str` — The aggregate header's state line (no program emoji), from the snapshot. · `apps/lab/features/board/intake_render.py:54`

## is
`is_complete(snapshot) -> bool` — Every panel slot filled — the trigger for the AI «collected» check. · `apps/lab/services/slotting.py:81`
`is_operator(telegram_id, lab_id) -> bool` · `apps/lab/repositories/lab_partners_repo.py:42`

## jump
`jump_link(group_id, thread_id) -> str` — Deep link into a private-supergroup topic (members only). · `apps/lab/features/board/render.py:46`
`jump_link(group_id, thread_id) -> str` · `apps/lab/services/board_service.py:229`
`jump_url_for(group_id, send) -> str | None` — The deep link into a send's personal topic, or None if it has none. · `apps/lab/features/board/render.py:52`

## list
`list_hide() -> str` · `apps/lab/features/board/templates.py:27`
`list_show() -> str` · `apps/lab/features/board/templates.py:23`

## mark
`mark_came(send_id, created_by) -> None` · `apps/lab/repositories/lab_repo.py:119`
`mark_came(send_id, operator_id) -> None` · `apps/lab/services/send_service.py:253`
`mark_cancelled(send_id, reason, created_by) -> None` — 1d №6: status→cancelled + the reasoned audit row, ONE txn (the · `apps/lab/repositories/lab_repo.py:135`
`mark_collected(send_id, operator_id, dialog_id) -> dict[str, Any]` — The final AI «collected» approval: verify completeness, write the · `apps/lab/services/lab_intake_service.py:294`
`mark_dead(queue_id) -> None` · `apps/lab/repositories/lab_repo.py:460`
`mark_done(queue_id) -> None` · `apps/lab/repositories/lab_repo.py:455`
`mark_no_show(send_id, created_by) -> None` · `apps/lab/repositories/lab_repo.py:127`
`mark_no_show(send_id, operator_id) -> None` · `apps/lab/services/send_service.py:300`
`mark_topic_swept(send_id) -> None` — NULL the thread + append `topic_deleted` (the sweep write-port target). · `apps/lab/repositories/lab_repo.py:214`

## not
`not_arrived_yet() -> str` · `apps/lab/features/board/templates.py:76`
`not_came() -> str` · `apps/lab/features/board/templates.py:35`

## overdue
`overdue(now) -> list[OverdueTopic]` · `apps/lab/services/topic_sweep_source.py:35`
`overdue_topics(cutoff) -> list[OverdueTopicRow]` — Sends with a live topic, not no-show, idle since before `cutoff`. · `apps/lab/repositories/lab_repo.py:194`

## panel
`panel_block(program) -> str` — Render the program's checklist as plain ⬜ lines (no marks in LAB1). · `apps/lab/features/board/panels.py:150`
`panel_items(program) -> tuple[PanelItem, ...]` — The ordered panel items for a program (the slot keys + display labels). · `apps/lab/features/board/panels.py:145`
`panel_marks(snapshot) -> str` — The checklist block: ✅/⬜ + display per slot, in panel-item order. · `apps/lab/features/board/intake_render.py:78`

## post
`post_card_photo(sender, group_id, thread_id, photo, send, snapshot, place, expanded, jump_url, manager, has_topic) -> Message` — Post the passport photo as a checklist card (caption + keyboard) — the ONE · `apps/lab/features/board/card_ops.py:48`
`post_topic_anchor(send, cfg, thread_id, snapshot, manager, restored) -> None` — Post the pinned passport card into the (already-created) personal topic · `apps/lab/services/board_service.py:190`

## refresh
`refresh_board_keyboard(send_id, force_no_topic) -> None` — Repaint the board card's keyboard from current state — the Mavzu button · `apps/lab/services/board_service.py:232`
`refresh_processing_deadline(queue_id, next_attempt_at) -> bool` — CAS: re-arm the crash deadline of a still-unclaimed attempt-0 · `apps/lab/repositories/lab_repo.py:438`

## run
`run_intake_poller_once(app) -> None` — One pass of the intake retry poller (registered in scheduled_jobs.py). · `apps/lab/services/intake_queue_poller.py:178`
`run_orphan_sweep_once(root) -> None` · `apps/lab/services/lab_orphan_sweep.py:60`

## set
`set_board_message_id(send_id, message_id) -> None` · `apps/lab/repositories/lab_repo.py:112`
`set_header_message_id(send_id, message_id) -> None` — Surgically set ONE snapshot key (jsonb_set) — never clobbers slots a · `apps/lab/repositories/lab_repo.py:294`
`set_queue_reply(queue_id, reply_message_id) -> None` — Fill the reply anchor once the placeholder message id is known. · `apps/lab/repositories/lab_repo.py:386`
`set_snapshot(send_id, snapshot) -> None` — Overwrite the typed snapshot (1-statement UPDATE — the create-time seed). · `apps/lab/repositories/lab_repo.py:286`
`set_topic_thread(send_id, thread_id, restored, created_by) -> None` · `apps/lab/repositories/lab_repo.py:155`

## status
`status_glyph(status, collected) -> str` — The topic-title glyph, keyed on arrival status AND slot completeness · `apps/lab/features/board/render.py:62`
`status_line(verdict) -> str` — The fixed code-set first line of a per-file reply (hard-UZ on screen). · `apps/lab/features/board/templates.py:105`

## toggle
`toggle_list(send_id, show) -> tuple[str, InlineKeyboardMarkup]` — Recompute the board card caption + keyboard with the panel shown/hidden. · `apps/lab/services/board_service.py:288`
`toggle_topic_card(send_id, show) -> tuple[str, InlineKeyboardMarkup]` — Recompute the pinned TOPIC card caption + keyboard (its own toggle · `apps/lab/services/board_service.py:267`

## topic
`topic() -> str` · `apps/lab/features/board/templates.py:60`
`topic_title(send, passport_name, manager, collected) -> str` — Personal-topic title: `⏳/🔵/🟢/❌ Фамилия И.О. (Manager)`, clamped to the · `apps/lab/features/board/render.py:87`

## other verbs
`active() -> list[LabPartner]` · `apps/lab/repositories/lab_partners_repo.py:31`
`arrived_waiting_results() -> str` · `apps/lab/features/board/templates.py:69`
`back_no() -> str` · `apps/lab/features/board/templates.py:56`
`base_caption(send) -> str` · `apps/lab/features/board/render.py:119`
`bump_attempt(queue_id, next_attempt_at) -> None` · `apps/lab/repositories/lab_repo.py:426`
`by_thread(thread_id) -> LabSend | None` — Reverse lookup a live send by its bound topic thread (the intake seam). · `apps/lab/repositories/lab_repo.py:279`
`came() -> str` · `apps/lab/features/board/templates.py:31`
`checking_header(n, m) -> str` · `apps/lab/features/board/templates.py:164`
`classify_freshness(form_date, today) -> Freshness` — ≤14d FRESH · else TOO_OLD (rejected). Undated forms never reach here — · `apps/lab/services/slotting.py:26`
`collecting_header(n, m) -> str` · `apps/lab/features/board/templates.py:168`
`commit_failed() -> str` · `apps/lab/features/dialog/templates.py:22`
`could_not_process() -> str` · `apps/lab/features/board/templates.py:146`
`dead_letter_line() -> str` · `apps/lab/features/board/templates.py:132`
`deviations(snap) -> list[tuple[str, Parameter]]` — Derived view: every filled slot's parameter whose flag is not normal, · `apps/lab/models/snapshot.py:109`
`donor_slice(send_id) -> CollectedSet` — ф6 §4.5-4: the DONOR-panel subset of the collected set — the doctor-2 · `apps/lab/adapters/collected_set.py:44`
`download_retrying() -> str` · `apps/lab/features/board/templates.py:125`
`enqueue(send_id, file_id, file_kind, thread_id, reply_message_id, category, next_attempt_at, status) -> int` — Insert the file's queue-journal row (fix-2 §4.11б: created FIRST OF ALL, · `apps/lab/repositories/lab_repo.py:351`
`expected_line_for_snapshot(snap, now) -> str` — Extract the composer's inputs from a send snapshot: the RU labels of the · `apps/lab/services/expected_line.py:40`
`file_reply(verdict, seen_description, duplicate_of_name) -> str` — Per-file reply = the code-set status line + the operator's UZ 'what I · `apps/lab/features/board/intake_render.py:30`
`final_check(send_id, group_id, operator_id) -> str | None` — The «collected» approval: a second operator turn that may call · `apps/lab/services/lab_intake_service.py:715`
`finding_entries(snap) -> list[dict[str, object]]` — Derived view (ф3 §4.4): one finding dict per filled slot flagged · `apps/lab/models/snapshot.py:121`
`force_uz() -> None` — The lab group surface renders in Uzbek for everyone. · `apps/lab/features/board/render.py:41`
`foreign_slotted_contact(content_hash, exclude_contact_id) -> ForeignDuplicate | None` — fix-2b §4.3 anti-fraud authority: has a byte-identical file (same · `apps/lab/repositories/lab_repo.py:244`
`get(send_id) -> LabSend | None` · `apps/lab/repositories/lab_repo.py:106`
`has_event(send_id, event_type) -> bool` · `apps/lab/repositories/lab_repo.py:175`
`intake_file(send_id, file_id, file_kind, group_id, thread_id, operator_id, mime, reply_message_id, source_message_id, attempt, queue_row_id, seq) -> bool` — Journal-first-of-all → ⏳ anchor reply → download → capture → operator run → · `apps/lab/services/lab_intake_service.py:431`
`journal_drop(send_id, file_id, file_kind, thread_id) -> int` — Journal a file AT ARRIVAL (owner 2026-07-08, restart-loss fix): the · `apps/lab/services/lab_intake_service.py:395`
`ladder_stage(stage, seq) -> str` · `apps/lab/features/board/templates.py:111`
`manager_pseudonym(send_id) -> str | None` — The pseudonym of the manager who owns this send's girl, for the topic · `apps/lab/repositories/lab_repo.py:228`
`open_topic(send_id, operator_id) -> int` — Ensure the personal topic exists (create / rebuild) and return its id. · `apps/lab/services/board_service.py:138`
`passport_files(send_id) -> list[FileRef]` — Files to re-post on rebuild (LAB1: just the passport photo). · `apps/lab/repositories/lab_repo.py:185`
`program_emoji(program) -> str` · `apps/lab/features/board/render.py:106`
`prune_orphan_files(root, now_ts, max_age_s) -> int` — Delete EVERY file under `root` older than `max_age_s` (all types — the local · `apps/lab/services/lab_orphan_sweep.py:21`
`queued_line() -> str` · `apps/lab/features/board/templates.py:141`
`read_snapshot(send_id) -> LabSnapshot` — Validate the typed snapshot off the jsonb column (DB = source of truth). · `apps/lab/repositories/lab_repo.py:305`
`record(send_id, inp, operator_id, file_kind, dialog_id, blood_type) -> dict[str, Any]` — The tool's write path (CODE authority): atomically read the snapshot · `apps/lab/services/lab_intake_service.py:160`
`redue(queue_id, next_attempt_at, category) -> None` — Re-arm the existing journal row after a failed run — flips a born- · `apps/lab/repositories/lab_repo.py:394`
`register() -> None` · `apps/lab/mcp_tools.py:294`
`registry_from_partners(rows) -> LabRegistry` — Map active `lab_partners` rows to the in-process registry · `apps/lab/config.py:34`
`repaint_from_trail(send_id, file_id, group_id, thread_id, reply_id, operator_id) -> RepaintOutcome` — #12C: a queued row whose file ALREADY has a trail is a RENDER debt, not · `apps/lab/services/lab_intake_service.py:679`
`retry_seconds(category) -> int` — The single source of truth for the re-due interval per retry category — · `apps/lab/services/intake_queue_poller.py:41`
`send_id_from_key(key) -> int` — Inverse of the `send:{id}` topic key — used by the sweep writeback. · `apps/lab/services/topic_sweep_source.py:23`
`short_name(full) -> str` — `Rahmonova Oygul Anvarovna` → `Rahmonova O.A.` (surname + initials); a · `apps/lab/features/board/render.py:77`
`submit_file(intake, sender, send_id, group_id, thread_id, file_id, file_kind, mime, source_message_id, operator_id) -> None` — Journal the drop (durable BEFORE any buffering — restart-safe), then · `apps/lab/features/board/intake_batch.py:135`
`touch_activity(send_id) -> None` · `apps/lab/repositories/lab_repo.py:170`
`waiting() -> str` · `apps/lab/features/board/templates.py:65`

## types
`BoardTemplates` · `apps/lab/features/board/templates.py:20`
`FileTrail` · `apps/lab/models/snapshot.py:63`
`FileVerdict` — The per-file outcome the code authority assigns (drives the reply line + · `apps/lab/models/enums.py:53`
`ForeignDuplicate` · `apps/lab/models/duplicate.py:11`
`Freshness` — Form age vs today (fix-1 D4): single 14-day threshold. · `apps/lab/models/enums.py:46`
`LabCardAction` · `apps/lab/features/board/callbacks.py:11`
`LabConfig` · `apps/lab/config.py:18`
`LabDialogTemplates` · `apps/lab/features/dialog/templates.py:11`
`LabEventType` — Append-only event types in lab_events (snake_case analytics keys). · `apps/lab/models/enums.py:27`
`LabPartner` · `apps/lab/repositories/lab_partners_repo.py:12`
`LabProgram` — The girl's program — selects which required-analyses panel the board · `apps/lab/models/enums.py:7`
`LabSend` · `apps/lab/models/send.py:14`
`LabSendStatus` — Lifecycle of one send (one row in lab_sends). · `apps/lab/models/enums.py:16`
`LabSnapshot` · `apps/lab/models/snapshot.py:78`
`OverdueTopicRow` — A send with a live topic that is idle past the cutoff — sweep candidate. · `apps/lab/repositories/lab_repo.py:32`
`PanelItem` · `apps/lab/features/board/panels.py:30`
`Parameter` · `apps/lab/models/snapshot.py:22`
`QueueRow` — A claimed intake-queue row the poller re-runs (Tasks 8/16). · `apps/lab/repositories/lab_repo.py:49`
`RepaintOutcome` — The result of a poller repaint (H1): whether the card was repainted from · `apps/lab/services/lab_intake_service.py:98`
`Slot` · `apps/lab/models/snapshot.py:37`
`SlotDecision` — One operator-decided slot fill (which panel item, the analysis, its rows). · `apps/lab/services/slotting.py:36`
`SlottingInput` — The operator's judgment about one file, fed to the code authority. · `apps/lab/services/slotting.py:53`

## errors

## services
`BoardService` · `apps/lab/services/board_service.py:47`
`LabGroupFilter` · `apps/lab/features/board/filters.py:13`
`LabIntakeService` · `apps/lab/services/lab_intake_service.py:107`
`LabOverdueTopicSource` · `apps/lab/services/topic_sweep_source.py:28`
`LabPartnersRepository` · `apps/lab/repositories/lab_partners_repo.py:25`
`LabRepository` · `apps/lab/repositories/lab_repo.py:65`
`SendService` · `apps/lab/services/send_service.py:81`
`SendServiceLabDispatcher` · `apps/lab/adapters/lab_link.py:17`
`SnapshotCollectedSetReader` — Builds a CollectedSet from a send's snapshot + journal + files rows. · `apps/lab/adapters/collected_set.py:34`

## constants
`AFC_SLOT_ID = 'us_pelvis_afc'` · `apps/lab/features/board/panels.py:25`
`ANKETA_SLOT_ID = 'anketa'` · `apps/lab/features/board/panels.py:26`
`BLOOD_SLOT_ID = 'blood_group_rh'` · `apps/lab/features/board/panels.py:27`
`CAPTION_BUDGET = 1024 - 50` · `apps/lab/features/board/intake_render.py:27`
`DOWNLOAD_RETRY_ATTEMPTS = 3` · `apps/lab/services/lab_intake_service.py:94`
`DOWNLOAD_RETRY_TIMEOUT_S = 10.0` · `apps/lab/services/lab_intake_service.py:95`
`MAX_AGE_DAYS = 14` · `apps/lab/services/slotting.py:23`
`MAX_ATTEMPTS = 5` · `apps/lab/services/intake_queue_poller.py:38`
`ORPHAN_AGE_S = 3600` · `apps/lab/services/lab_orphan_sweep.py:18`
`PANEL_ITEMS = {LabProgram.SURROGATE: _SURROGATE, LabProgram.SURROGATE_DONO…` · `apps/lab/features/board/panels.py:138`
`POLL_BATCH = 5` · `apps/lab/services/intake_queue_poller.py:47`
`PROCESSING_DEADLINE_S = 900` · `apps/lab/services/lab_intake_service.py:91`
`PROGRAM_TOPIC_ICON = {LabProgram.SURROGATE: '5386609083400856174', LabProgram.SUR…` · `apps/lab/features/board/render.py:34`
`RETRY_CREDIT_S = 3600` · `apps/lab/services/intake_queue_poller.py:37`
`RETRY_TRANSIENT_S = 60` · `apps/lab/services/intake_queue_poller.py:36`
`TITLE_MAX = 128` · `apps/lab/features/board/render.py:59`
