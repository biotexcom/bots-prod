# dry symbols — lab — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: f0a862a28 · symbols 233 · documented 167 · undocumented 66 -->

## apply
`apply_slotting(snapshot, inp, today, operator_id, now, file_kind) -> tuple[LabSnapshot, FileVerdict]` — The whole code rulebook. Returns the NEW snapshot + the file verdict, and · `apps/lab/services/slotting.py:241`
`apply_to_snapshot(send_id, mutate) -> LabSnapshot` — Atomic read-modify-write in ONE txn: take the row's `FOR UPDATE` lock, · `apps/lab/repositories/lab_repo.py:490`

## board
`board_keyboard(send_id) -> InlineKeyboardMarkup` — The board card's CURRENT keyboard, rebuilt from the send. · `apps/lab/services/board_service.py:657`
`board_topic_title() -> str` · `apps/lab/features/board/templates.py:70`

## build
`build_expected_line(empty_slot_labels, last_file_age_s) -> str` — Compose the lab ОЖИДАЕТСЯ line from the still-empty panel slots and the · `apps/lab/services/expected_line.py:19`
`build_initial_snapshot(program, passport_name) -> LabSnapshot` — One empty `Slot` per panel item — the first-intake STATE. · `apps/lab/models/snapshot.py:118`
`build_lab_batch_runner(container) -> TopicBatchRunner` — Register-per-surface runner: the conductor calls this with one topic's · `apps/lab/features/dialog/runner.py:514`
`build_rich_card(send, snapshot, manager, dates, photo_file_id, language) -> InputRichMessage` — The whole card as blocks. PURE — no I/O, no bot. · `apps/lab/features/board/rich_card.py:81`

## came
`came() -> str` · `apps/lab/features/board/templates.py:31`
`came_at(send_id) -> datetime | None` — The CAME event's timestamp (fix-3 §4.10): from her arrival the card · `apps/lab/repositories/lab_repo.py:268`
`came_line(date_str) -> str` — She arrived on this day; the panel above is still filling. · `apps/lab/features/board/templates.py:120`

## cancel
`cancel_send(send_id, reason) -> None` · `apps/lab/adapters/lab_link.py:61`
`cancel_send(send_id, reason) -> None` — 1d №6 + F2-35: cancel a send (reschedule re-dispatch / reasoned · `apps/lab/services/send_service.py:408`

## card
`card() -> str` — The way BACK: from the pinned topic card to her board card (T32). · `apps/lab/features/board/templates.py:55`
`card_dates_for(repo, send) -> CardDates` — Resolve the header dates for ONE send — the only place that decides · `apps/lab/features/board/card_dates.py:42`
`card_keyboard(send, place, collected, jump_url, card_url) -> InlineKeyboardMarkup` — The ONE checklist-card keyboard. · `apps/lab/features/board/render.py:217`
`card_state_zone(send, snapshot, dates) -> tuple[str, str, str]` — Zone 2, split into its three renderable pieces: (bar, counter, state). · `apps/lab/features/board/intake_render.py:150`
`card_url_for(group_id, board_message_id) -> str | None` — The deep link back to a send's BOARD card, or None while it has none. · `apps/lab/features/board/render.py:75`

## claim
`claim_buffered(queue_id) -> bool` — Flush-side CAS on a drop journaled by `journal_drop`: re-arm the crash · `apps/lab/services/lab_intake_service.py:845`
`claim_due(now, limit) -> list[QueueRow]` — Due rows — both 'queued' (parked) and 'processing' (in-flight past its · `apps/lab/repositories/lab_repo.py:587`

## collected
`collected_line(date_str) -> str` — The collection finished on this day — the panel is complete. · `apps/lab/features/board/templates.py:125`
`collected_set(send_id) -> CollectedSet` — Read + assemble the fully-collected lab set for `send_id`. · `apps/lab/adapters/collected_set.py:44`

## confirm
`confirm_came() -> str` · `apps/lab/features/board/templates.py:39`
`confirm_keyboard(sid, kind) -> InlineKeyboardMarkup` — The yes/no confirm row (blue) — needs only the send id, no DB read. · `apps/lab/features/board/render.py:163`
`confirm_not_came() -> str` · `apps/lab/features/board/templates.py:43`

## create
`create_board_router() -> Router` · `apps/lab/features/board/handlers.py:243`
`create_lab_dialog_router() -> Router` · `apps/lab/features/dialog/handlers.py:82`
`create_room_mirror_router() -> Router` — The mirror router — one message handler, and it never consumes. · `apps/lab/features/rooms/handlers.py:61`
`create_rooms_router() -> Router` — The join-request router: one handler, one decision per arrival. · `apps/lab/features/rooms/join.py:22`
`create_send(contact_id, lab_id, program, passport_file_id, passport_name, appointment_date, carry_from_send_id, reschedule_of) -> int` · `apps/lab/adapters/lab_link.py:33`
`create_send(lab_id, program, passport_file_id, contact_id, appointment_date) -> int` — INSERT a send (status announced) + its `announced` event, atomically. · `apps/lab/repositories/lab_repo.py:74`
`create_send(lab_id, program, passport_file_id, passport_name, contact_id, appointment_date, carry_from_send_id, reschedule_of) -> int` — Insert a send and seed its typed snapshot (program + passport_name + · `apps/lab/services/send_service.py:148`

## deliver
`deliver(lab_id, send_id, text_uz, files, reply_to_message_id, sender_id, origin) -> int` · `apps/lab/adapters/lab_link.py:77`
`deliver_message(lab_id, send_id, text_uz, files, reply_to_message_id, sender_id, origin) -> int` — 1d №6b: post a manager message (already name-prefixed by the caller) · `apps/lab/services/board_service.py:143`

## drain
`drain_pending_anchor_tasks() -> None` — E2E teardown (testing.md §21) — await this loop's pending anchor tasks. · `apps/lab/services/lab_send_watchman.py:126`
`drain_pending_batch_intake() -> None` — Await the flush tasks (E2E teardown — testing.md §21). · `apps/lab/features/board/intake_batch.py:247`
`drain_pending_surface_tasks() -> None` — E2E teardown (testing.md §21). · `apps/lab/services/lab_send_watchman.py:91`

## edit
`edit_card_caption(sender, group_id, message_id, send, snapshot, place, jump_url, manager, dates, log_event, card_url) -> bool` — Repaint a live card in ONE edit — the block tree AND its keyboard. · `apps/lab/features/board/card_ops.py:109`
`edit_card_rich_raw(sender, group_id, message_id, rich_message, kb, log_event) -> bool` — The low-level card repaint shared by the send-aware helper and the · `apps/lab/features/board/card_ops.py:153`

## ensure
`ensure_send_surface(send_id, resumed, snapshot) -> None` — fix-1 F2-27/F2-28: (re)post the send's surface half — each step · `apps/lab/services/send_service.py:244`
`ensure_topic_anchor(send_id) -> None` — Post + pin the topic's anchor card, ONCE (fix-3 §4.16). · `apps/lab/services/board_service.py:413`

## file
`file_count(count) -> str` — The anketa row's live page counter — plain, no parentheses (owner · `apps/lab/features/board/templates.py:140`
`file_too_large_for_cloud() -> str` — The file cannot be fetched at all on this transport — send a smaller one. · `apps/lab/features/board/templates.py:95`

## fire
`fire_lab_surface(ensure_surface, send_id) -> None` — Supervised fire-and-forget — the manager's confirm never waits on the · `apps/lab/services/lab_send_watchman.py:78`
`fire_topic_anchor(ensure_anchor, send_id) -> None` — Supervised fire-and-forget — the 📂 press never waits on the anchor card · `apps/lab/services/lab_send_watchman.py:113`

## group
`group_analyses() -> str` — The rich card's analyses group heading. · `apps/lab/features/board/templates.py:79`
`group_anketa() -> str` — The rich card's anketa group heading. · `apps/lab/features/board/templates.py:89`
`group_titles() -> tuple[str, str, str]` — The three group headings, in render order — no counts (owner's rule). · `apps/lab/features/board/rich_card.py:128`
`group_ultrasound() -> str` — The rich card's ultrasound group heading. · `apps/lab/features/board/templates.py:84`

## is
`is_complete(snapshot) -> bool` — Every panel slot filled — the trigger for the AI «collected» check. · `apps/lab/services/slotting.py:140`
`is_file_slotted(send_id, file_id) -> bool` — Does the SLOTTING JOURNAL still hold this file for this send? The · `apps/lab/repositories/lab_repo.py:435`
`is_operator(telegram_id, lab_id) -> bool` · `apps/lab/repositories/lab_partners_repo.py:42`

## jump
`jump_link(group_id, thread_id) -> str` · `apps/lab/services/board_service.py:579`
`jump_url_for(group_id, send) -> str | None` — The deep link into a send's personal topic, or None if it has none. · `apps/lab/features/board/render.py:68`

## lab
`lab_and_room_for_chat(registry, chat_id) -> tuple[LabConfig, RoomRef] | None` — The lab AND the room an update arrived in — the pair every handler needs. · `apps/lab/config.py:149`
`lab_for_chat(registry, chat_id) -> LabConfig | None` — Which lab a chat belongs to. One place, so no call site re-derives it. · `apps/lab/config.py:141`

## mark
`mark_came(send_id, created_by) -> None` · `apps/lab/repositories/lab_repo.py:120`
`mark_came(send_id, operator_id) -> bool` — Mark her arrived. Returns whether the press was APPLIED — False means · `apps/lab/services/send_service.py:336`
`mark_cancelled(send_id, reason, created_by) -> None` — 1d №6: status→cancelled + the reasoned audit row, ONE txn (the · `apps/lab/repositories/lab_repo.py:136`
`mark_collected(send_id, operator_id, dialog_id, composed_ru, composed_uz) -> dict[str, Any]` — The final AI «collected» approval: verify completeness, write the · `apps/lab/services/lab_intake_service.py:617`
`mark_dead(queue_id) -> None` · `apps/lab/repositories/lab_repo.py:640`
`mark_done(queue_id) -> None` · `apps/lab/repositories/lab_repo.py:635`
`mark_no_show(send_id, created_by) -> None` · `apps/lab/repositories/lab_repo.py:128`
`mark_no_show(send_id, operator_id) -> bool` — Mark her a no-show. Returns whether the press was APPLIED — False · `apps/lab/services/send_service.py:378`
`mark_topic_swept(send_id) -> None` — NULL the thread + append `topic_deleted` — called only from the · `apps/lab/repositories/lab_repo.py:325`

## merge
`merge_decision(decisions, new) -> None` — Owner 2026-08-09 (fix 1): ONE file printing one analysis as several · `apps/lab/services/slot_matcher.py:751`
`merge_snapshot_for_program(snap, program) -> LabSnapshot` — Re-cut the panel for a NEW program (fix-3 §4.14), keeping what survives. · `apps/lab/models/snapshot.py:129`

## mirror
`mirror_arrival_keyboard(send_id, origin_group_id, confirm) -> None` — Put the same keyboard on this send's card in every OTHER room. · `apps/lab/services/board_service.py:595`
`mirror_or_degrade(msg, registry, roster, mirror, repo) -> None` — Mirror the line, and NEVER let a mirror failure eat the update. · `apps/lab/features/rooms/handlers.py:192`
`mirror_room_edit(msg, registry, roster, mirror, repo) -> None` — Carry a rewording into the twin room. Same flattening as a fresh line — · `apps/lab/features/rooms/handlers.py:234`
`mirror_room_message(msg, registry, roster, mirror, repo) -> None` — Carry one human message into the twin room. · `apps/lab/features/rooms/handlers.py:219`
`mirror_room_reaction(event, registry, mirror) -> None` — Put the same reaction on the twin, or take it off. · `apps/lab/features/rooms/handlers.py:250`

## panel
`panel_block(program) -> str` — Render the program's checklist as plain ⬜ lines (no marks in LAB1). · `apps/lab/features/board/panels.py:367`
`panel_items(program) -> tuple[PanelItem, ...]` — The ordered panel items for a program (the slot keys + display labels). · `apps/lab/features/board/panels.py:362`

## pending
`pending_anchor_sends(cutoff) -> list[PendingSurfaceRow]` — fix-3 §4.16: topics the press BOUND whose anchor card never landed. · `apps/lab/repositories/lab_repo.py:304`
`pending_surface_sends(cutoff) -> list[PendingSurfaceRow]` — F2-29: sends whose board card never posted (Clarify 4 — post-F2-32 the · `apps/lab/repositories/lab_repo.py:289`

## post
`post_card_photo(sender, group_id, thread_id, photo, send, snapshot, place, jump_url, manager, photo_source, dates, card_url) -> Message` — Post the checklist card — the ONE place a card is created (board create + · `apps/lab/features/board/card_ops.py:62`
`post_notice(group_id, thread_id, source_message_id, compose, send_id) -> int` — Poller entrypoint: post a one-off notice (the dead-letter line) as a fresh · `apps/lab/services/lab_intake_service.py:2387`
`post_topic_anchor(send, room, thread_id, snapshot, manager, restored, card_url, primary) -> None` — Post the pinned passport card into ONE room's (already-created) · `apps/lab/services/board_service.py:520`

## rebuild
`rebuild_send_program(send_id, program) -> None` — Re-cut a still-empty send's panel for her new program · `apps/lab/adapters/lab_link.py:70`
`rebuild_send_program(send_id, program) -> None` — primary-and-transition §4.4 (was fix-3 §4.14): her program changed and · `apps/lab/services/send_service.py:549`

## repaint
`repaint_from_trail(send_id, file_id, file_kind, group_id, thread_id, reply_id, operator_id) -> RepaintOutcome` — #12C: a queued row whose file ALREADY has a trail is a RENDER debt, not · `apps/lab/services/lab_intake_service.py:1406`
`repaint_identity(send_id) -> None` — Repaint the board card + topic title after a transfer / name fix. · `apps/lab/adapters/lab_link.py:65`
`repaint_identity(send_id) -> None` — fix-3 §4.8 (item o): her identity changed on the potential side — a · `apps/lab/services/send_service.py:526`

## room
`room_for_chat(chat_id) -> RoomRef | None` — Which of this lab's rooms an update came from, or None. · `apps/lab/config.py:55`
`room_language_of(registry, lab_id) -> RoomLanguage` — The language a lab's OWN room renders in; `uz` for an unknown lab. · `apps/lab/config.py:130`

## run
`run_intake_poller_once(app) -> None` — One pass of the intake retry poller (registered in scheduled_jobs.py). · `apps/lab/services/intake_queue_poller.py:274`
`run_orphan_sweep_once(root) -> None` · `apps/lab/services/lab_orphan_sweep.py:60`
`run_sweep_once() -> int` — Re-attempt every board-card-less send past the in-flight window; · `apps/lab/services/lab_send_watchman.py:197`

## send
`send_id_for_thread(room_id, thread_id) -> int | None` — Which send a girl's topic belongs to, for an update arriving in it. · `apps/lab/repositories/lab_rooms_repo.py:121`
`send_lock(send_id) -> asyncio.Lock` — The send's lock, created on first use and bounded by idle eviction. · `apps/lab/services/send_locks.py:21`

## set
`set_board_message_id(send_id, message_id) -> None` · `apps/lab/repositories/lab_repo.py:113`
`set_header_message_id(send_id, message_id) -> None` — Surgically set ONE snapshot key (jsonb_set) — never clobbers slots a · `apps/lab/repositories/lab_repo.py:469`
`set_program(send_id, program) -> None` — primary-and-transition §4.4: her program changed while the panel was · `apps/lab/repositories/lab_repo.py:171`
`set_queue_reply(queue_id, reply_message_id) -> None` — Fill the reply anchor once the placeholder message id is known. · `apps/lab/repositories/lab_repo.py:565`
`set_snapshot(send_id, snapshot) -> None` — Overwrite the typed snapshot (1-statement UPDATE — the create-time seed). · `apps/lab/repositories/lab_repo.py:461`
`set_topic_thread(send_id, thread_id, restored, created_by) -> None` · `apps/lab/repositories/lab_repo.py:156`

## submit
`submit_file(intake, sender, send_id, group_id, thread_id, file_id, file_kind, mime, source_message_id, operator_id) -> None` — Journal the drop (durable BEFORE any buffering — restart-safe), then · `apps/lab/features/board/intake_batch.py:108`
`submit_lab_dialog_line(msg, state, registry, repo, conductor, sender, roster) -> None` — Decide whether one line is Claude's to answer, and enqueue it if so. · `apps/lab/features/dialog/handlers.py:157`

## surfaces
`surfaces_for(send_id) -> list[SendSurface]` — Every room this send has surfaces in, in a stable order. · `apps/lab/repositories/lab_rooms_repo.py:35`
`surfaces_for(send_id) -> list[SendSurface]` — No room has a recorded surface. · `apps/lab/repositories/lab_rooms_repo.py:144`

## topic
`topic() -> str` · `apps/lab/features/board/templates.py:51`
`topic_title(send, passport_name, manager, collected) -> str` — Personal-topic title: `⏳/🔵/🟢/🔴/❌ Фамилия И.О. (Manager)`, clamped to · `apps/lab/features/board/render.py:122`

## upsert
`upsert_surface(send_id, room_id, ids) -> None` — Nothing to record. · `apps/lab/repositories/lab_rooms_repo.py:148`
`upsert_surface(send_id, room_id, thread_id, board_message_id, header_message_id) -> None` — Record what exists so far. A second call UPDATES, never inserts. · `apps/lab/repositories/lab_rooms_repo.py:61`

## other verbs
`active() -> list[LabPartner]` · `apps/lab/repositories/lab_partners_repo.py:31`
`adopt_surfaces(old_send_id, new_send_id) -> None` — A reschedule hands the card, the topic and the pinned header from the · `apps/lab/repositories/lab_repo.py:225`
`arrived_sibling_names(send_id) -> list[str]` — Passport names of OTHER sends of the SAME lab that are `arrived`. · `apps/lab/repositories/lab_repo.py:378`
`back_no() -> str` · `apps/lab/features/board/templates.py:47`
`bar_counter(filled, total) -> str` — The number under the progress bar — the bar shows the shape, this · `apps/lab/features/board/templates.py:146`
`bump_attempt(queue_id, next_attempt_at) -> None` · `apps/lab/repositories/lab_repo.py:606`
`by_thread(thread_id) -> LabSend | None` — Reverse lookup a live send by its bound topic thread (the intake seam). · `apps/lab/repositories/lab_repo.py:454`
`cancelled_line(date_str) -> str` — The send was cancelled on this day — the decision is the fact. · `apps/lab/features/board/templates.py:135`
`carried_forward_snapshot(previous, program, passport_name) -> LabSnapshot` — A NEW round seeded from a previous round's final snapshot (§4.6). · `apps/lab/models/snapshot.py:148`
`checklist_groups(snapshot) -> tuple[tuple[str, tuple[tuple[str, bool], ...]], ...]` — The three groups as (title, rows) — the rich card's own shape. · `apps/lab/features/board/intake_render.py:174`
`classify_freshness(form_date, today) -> Freshness` — ≤14d FRESH · else TOO_OLD (rejected). Undated forms never reach here — · `apps/lab/services/slotting.py:34`
`closed_at(send_id) -> datetime | None` — The terminal event's timestamp for a NO_SHOW/CANCELLED send (F2-34 · `apps/lab/repositories/lab_repo.py:197`
`closing_event_at(send_id) -> datetime | None` — The NEWEST closing event's created_at — COLLECTED / CANCELLED / · `apps/lab/repositories/lab_repo.py:208`
`complete_collection(send_id, group_id, operator_id) -> str | None` — Close the round when the panel is full (lab-one §4.14). · `apps/lab/services/lab_intake_service.py:1927`
`contact_dob(send_id) -> date | None` — Her passport birthdate, read FRESH at match time (design §2.1). · `apps/lab/repositories/lab_repo.py:357`
`dead_letter_line() -> str` · `apps/lab/features/board/templates.py:106`
`deviations(snap) -> list[tuple[str, Parameter]]` — Derived view: every filled slot's parameter whose flag is not normal, · `apps/lab/models/snapshot.py:172`
`enqueue(send_id, file_id, file_kind, thread_id, category, next_attempt_at, status, source_message_id) -> int` — Insert the file's queue-journal row (fix-2 §4.11б: created FIRST OF ALL, · `apps/lab/repositories/lab_repo.py:526`
`expected_line_for_snapshot(snap, now) -> str` — Extract the composer's inputs from a send snapshot: the RU labels of the · `apps/lab/services/expected_line.py:40`
`fetch_bytes(file_id) -> bytes | None` — The file's raw bytes, straight from Telegram — the same route the · `apps/lab/services/passport_photo_source.py:59`
`finding_entries(snap) -> list[dict[str, object]]` — Derived view (ф3 §4.4): one finding dict per filled slot flagged · `apps/lab/models/snapshot.py:184`
`finish_manual_place(send_id, operator_id) -> None` — After a MANUAL place (the `place_file` hand): repaint the cards and · `apps/lab/services/lab_intake_service.py:1373`
`force_lang(language) -> None` — Render in the ROOM's language — the room decides, not the surface. · `apps/lab/features/board/render.py:57`
`foreign_slotted_contact(content_hash, exclude_contact_id) -> ForeignDuplicate | None` — fix-2b §4.3 anti-fraud authority: has a byte-identical file (same · `apps/lab/repositories/lab_repo.py:400`
`get(send_id) -> LabSend | None` · `apps/lab/repositories/lab_repo.py:107`
`handle_join_request(event, registry, roster) -> None` — Decide one arrival. An unexpected failure propagates to · `apps/lab/features/rooms/join.py:38`
`has_event(send_id, event_type) -> bool` · `apps/lab/repositories/lab_repo.py:187`
`header_line(send, snapshot, dates) -> str` — Zone 1 as PLAIN text — her program glyph and short name, nothing else. · `apps/lab/features/board/intake_render.py:136`
`intake_file(send_id, file_id, file_kind, group_id, thread_id, operator_id, mime, source_message_id, attempt, queue_row_id, disarm_sibling_belt) -> bool` — Journal-first-of-all → download → capture → operator run → ONE posted · `apps/lab/services/lab_intake_service.py:902`
`journal_drop(send_id, file_id, file_kind, thread_id, source_message_id) -> int` — Journal a file AT ARRIVAL (owner 2026-07-08, restart-loss fix): the · `apps/lab/services/lab_intake_service.py:813`
`manager_pseudonym(send_id) -> str | None` — The pseudonym of the manager who owns this send's girl, for the topic · `apps/lab/repositories/lab_repo.py:341`
`match_perception(facts, snapshot, file_kind, passport_dob, arrived_sibling_names, disarm_sibling_belt) -> MatchVerdict` — The whole matcher: one reading + her panel → slots, or an escalation. · `apps/lab/services/slot_matcher.py:814`
`mime_of(file_id) -> str | None` — The mime recorded when the file was captured — None when the file has · `apps/lab/services/passport_photo_source.py:53`
`no_show_line(date_str) -> str` — She did not come on the day she was due (never the press day). · `apps/lab/features/board/templates.py:130`
`not_came() -> str` · `apps/lab/features/board/templates.py:35`
`open_topic(send_id, operator_id) -> int` — Ensure the personal topic exists (create / rebuild) and return its id. · `apps/lab/services/board_service.py:346`
`parameter_from_row(raw) -> Parameter` — One printed table row → one stored `Parameter`. · `apps/lab/services/slot_matcher.py:281`
`passport_files(send_id) -> list[FileRef]` — Files to re-post on rebuild (LAB1: just the passport photo). · `apps/lab/repositories/lab_repo.py:280`
`program_emoji(program) -> str` — The lab card's program glyph — 🤰 carrying mother · 👶 donor · 👑 both. · `apps/lab/features/board/render.py:147`
`progress_bar(filled, total) -> str` — The collection's shape in 8 cells (fix-3 §4.17): 🟩 filled, ⬜ pending. · `apps/lab/features/board/intake_render.py:48`
`prune_orphan_files(root, now_ts, max_age_s) -> int` — Delete EVERY file under `root` older than `max_age_s` (all types — the local · `apps/lab/services/lab_orphan_sweep.py:21`
`read_snapshot(send_id) -> LabSnapshot` — Validate the typed snapshot off the jsonb column (DB = source of truth). · `apps/lab/repositories/lab_repo.py:480`
`record(send_id, inp, operator_id, file_kind, dialog_id, blood_type, sibling_belt_disarmed) -> dict[str, Any]` — The tool's write path (CODE authority): atomically read the snapshot · `apps/lab/services/lab_intake_service.py:442`
`redue(queue_id, next_attempt_at, category) -> None` — Re-arm the existing journal row after a failed run — flips a born- · `apps/lab/repositories/lab_repo.py:573`
`refresh_processing_deadline(queue_id, next_attempt_at) -> bool` — CAS: re-arm the crash deadline of a still-unclaimed attempt-0 · `apps/lab/repositories/lab_repo.py:618`
`register() -> None` — Register the lab hands on import (idempotent — the registry is global). · `apps/lab/mcp_tools.py:139`
`registry_from_partners(rows, room_rows) -> LabRegistry` — Join active labs to their rooms (`LabProvider.registry` startup snapshot). · `apps/lab/config.py:90`
`resolve_mixup_answer(send_id, group_id, thread_id, facts) -> MixupOutcome` — The worker answered the ONE mix-up question (§4.6a). · `apps/lab/services/lab_intake_service.py:1848`
`resubmit_disarmed(intake, send_id, group_id, thread_id, operator_id, files) -> None` — Re-run the files a «no mix-up» answer cleared, with the sibling belt off · `apps/lab/features/board/intake_batch.py:201`
`retry_seconds(category) -> int` — The single source of truth for the re-due interval per retry category — · `apps/lab/services/intake_queue_poller.py:44`
`round_already_closed() -> str` — The arrival press hit a round that has already ended (2026-08-07). · `apps/lab/features/board/templates.py:60`
`scope_router_to_lab_rooms(router, registry, is_allowed, with_callbacks) -> None` — Filter the router to the lab's chats and guard every room on it. · `apps/lab/features/wiring.py:29`
`seen_description(facts) -> str` — What the eye saw, in one line: `doc_type · name · analyses`. · `apps/lab/services/slot_matcher.py:311`
`slots_for_words(words, snapshot) -> list[str]` — PUBLIC: the panel slots a manager's spoken words resolve to. · `apps/lab/services/slot_matcher.py:213`
`status_glyph(status, collected) -> str` — The topic-title glyph, keyed on arrival status AND slot completeness · `apps/lab/features/board/render.py:104`
`surface_in(send_id, room_id) -> SendSurface | None` — One send's surfaces in one room, or None before it has any. · `apps/lab/repositories/lab_rooms_repo.py:48`
`sync_card_copies(deps, send_id, group_id, snapshot, language) -> None` — Repaint EVERY copy of a send's checklist card from one snapshot. · `apps/lab/features/board/card_sync.py:177`
`touch_activity(send_id) -> None` · `apps/lab/repositories/lab_repo.py:182`
`transfer_surfaces(old_send_id, new_send_id) -> int` — Hand every surface to a new send, in ONE transaction (C7). · `apps/lab/repositories/lab_rooms_repo.py:97`
`waiting_line(date_str) -> str` — She is expected on this day — the card's state before she arrives. · `apps/lab/features/board/templates.py:115`
`warm_pack(send_id, files) -> None` — Fix 4 (owner 2026-08-09): start the EYE for the WHOLE pack at once. · `apps/lab/services/lab_intake_service.py:855`

## types
`BoardTemplates` · `apps/lab/features/board/templates.py:28`
`CardDates` — The header's date inputs — absent (`None`) means «not applicable or not · `apps/lab/features/board/card_dates.py:30`
`CardSyncDeps` — What repainting a card needs, bundled so either scope can build it. · `apps/lab/features/board/card_sync.py:158`
`ClosedGlyph` — How a round ENDED, in one mark (lab-one §4.2). · `apps/lab/features/board/render.py:87`
`DobMismatch` — The form printed a full birthdate and it is NOT hers (lab-dob-cross-check · `apps/lab/services/slotting.py:61`
`Escalation` — The matcher declined to decide. `detail` is the MACHINE reason the · `apps/lab/services/slot_matcher.py:92`
`EscalationReason` — Why this file needs the ONE conversational operator (§4.13). · `apps/lab/services/slot_matcher.py:83`
`FileTrail` · `apps/lab/models/snapshot.py:70`
`FileVerdict` — The per-file outcome the code authority assigns (drives the reply line + · `apps/lab/models/enums.py:53`
`ForeignDuplicate` · `apps/lab/models/duplicate.py:11`
`Freshness` — Form age vs today (fix-1 D4): single 14-day threshold. · `apps/lab/models/enums.py:46`
`LabCardAction` · `apps/lab/features/board/callbacks.py:11`
`LabConfig` — One laboratory and the rooms it speaks in. · `apps/lab/config.py:29`
`LabEventType` — Append-only event types in lab_events (snake_case analytics keys). · `apps/lab/models/enums.py:27`
`LabPartner` · `apps/lab/repositories/lab_partners_repo.py:12`
`LabProgram` — The girl's program — selects which required-analyses panel the board · `apps/lab/models/enums.py:7`
`LabSend` · `apps/lab/models/send.py:14`
`LabSendStatus` — Lifecycle of one send (one row in lab_sends). · `apps/lab/models/enums.py:16`
`LabSnapshot` · `apps/lab/models/snapshot.py:89`
`LabTransportMode` — How this process fetches lab files (lab-one §4.18). · `apps/lab/features/board/templates.py:15`
`MixupOutcome` — What the worker's answer settled (lab-dob-cross-check §4.6a). `files` is · `apps/lab/services/lab_intake_service.py:321`
`PanelItem` · `apps/lab/features/board/panels.py:47`
`Parameter` · `apps/lab/models/snapshot.py:24`
`PendingSurfaceRow` — A send whose board card never posted — F2-29 watchman sweep candidate. · `apps/lab/repositories/lab_repo.py:33`
`QueueRow` — A claimed intake-queue row the poller re-runs (Tasks 8/16). · `apps/lab/repositories/lab_repo.py:51`
`RepaintOutcome` — The result of a poller repaint (H1): whether the card was repainted from · `apps/lab/services/lab_intake_service.py:205`
`SendSurface` — Where one send's card and topic live inside ONE room. · `apps/lab/repositories/lab_rooms_repo.py:16`
`Slot` · `apps/lab/models/snapshot.py:39`
`SlotDecision` — One operator-decided slot fill (which panel item, the analysis, its rows). · `apps/lab/services/slotting.py:44`
`SlottingInput` — One file's routing facts, fed to the code authority. Built by · `apps/lab/services/slotting.py:87`
`SurfaceDeps` — The optional collaborators that put a send's cards on screen. · `apps/lab/services/send_service.py:83`
`UnresolvedRow` — One printed item the alias dictionary could not place (the funnel's · `apps/lab/services/slotting.py:72`

## errors
`FileTooLargeForCloudError` — This process cannot fetch the file at all on a cloud session (§4.18). · `apps/lab/services/lab_intake_service.py:151`

## services
`BoardService` · `apps/lab/services/board_service.py:103`
`LabGroupFilter` · `apps/lab/features/board/filters.py:13`
`LabIntakeService` · `apps/lab/services/lab_intake_service.py:350`
`LabPartnersRepository` · `apps/lab/repositories/lab_partners_repo.py:25`
`LabRepository` · `apps/lab/repositories/lab_repo.py:68`
`LabRoomsRepository` — The per-room surface ids of a lab send. · `apps/lab/repositories/lab_rooms_repo.py:27`
`LabSendWatchmanService` — Re-attempts every send whose board card never landed; pages the error · `apps/lab/services/lab_send_watchman.py:145`
`NoRoomSurfaces` — The pre-rooms stand-in: no persisted surfaces, and writes go nowhere. · `apps/lab/repositories/lab_rooms_repo.py:134`
`PassportPhotoSource` — The board card's photo-look source: a passport file's stored mime and, · `apps/lab/services/passport_photo_source.py:43`
`SendService` · `apps/lab/services/send_service.py:99`
`SendServiceLabDispatcher` · `apps/lab/adapters/lab_link.py:19`
`SnapshotCollectedSetReader` — Builds a CollectedSet from a send's snapshot + journal + files rows. · `apps/lab/adapters/collected_set.py:34`

## constants
`AFC_SLOT_ID = 'us_pelvis_afc'` · `apps/lab/features/board/panels.py:25`
`ANKETA_SLOT_ID = 'anketa'` · `apps/lab/features/board/panels.py:26`
`BLOOD_SLOT_ID = 'blood_group_rh'` · `apps/lab/features/board/panels.py:27`
`BRAIN_WORDED_VERDICTS = frozenset({FileVerdict.REJECTED_WRONG_DOB, FileVerdict.REJEC…` · `apps/lab/features/board/templates.py:183`
`CLOUD_FILE_SIZE_LIMIT_BYTES = 19 * 1024 * 1024` · `apps/lab/services/lab_intake_service.py:148`
`DOB_FIELD = 'patient_date_of_birth'` · `apps/lab/services/slot_matcher.py:65`
`MAX_AGE_DAYS = int(os.environ.get('LAB_MAX_AGE_DAYS_OVERRIDE', '14'))` · `apps/lab/services/slotting.py:31`
`MAX_ATTEMPTS = 5` · `apps/lab/services/intake_queue_poller.py:41`
`MAX_TOKEN_EDITS = 1` · `apps/lab/services/slot_matcher.py:55`
`MIME_BY_KIND = {'video': 'video/mp4', 'photo': 'image/jpeg', 'document': 'a…` · `apps/lab/services/intake_queue_poller.py:62`
`MIN_MATCHED_TOKENS = 2` · `apps/lab/services/slot_matcher.py:59`
`NO_CARD_DATES = CardDates()` · `apps/lab/features/board/card_dates.py:39`
`OPERATOR_ROOM_LANGUAGE = 'uz'` · `apps/lab/features/board/render.py:54`
`ORPHAN_AGE_S = 3600` · `apps/lab/services/lab_orphan_sweep.py:18`
`PANEL_ITEMS = {LabProgram.SURROGATE: _SURROGATE, LabProgram.SURROGATE_DONO…` · `apps/lab/features/board/panels.py:355`
`POLL_BATCH = 5` · `apps/lab/services/intake_queue_poller.py:50`
`PROCESSING_DEADLINE_S = 900` · `apps/lab/services/lab_intake_service.py:195`
`RETRY_CREDIT_S = 3600` · `apps/lab/services/intake_queue_poller.py:40`
`RETRY_TRANSIENT_S = 60` · `apps/lab/services/intake_queue_poller.py:39`
`SILENT_VERDICTS = frozenset({FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE}…` · `apps/lab/features/board/templates.py:168`
`UZI_VIDEO_SLOT_IDS = frozenset(VIDEO_TWIN_BY_US_SLOT.values())` · `apps/lab/features/board/panels.py:44`
`VIDEO_TWIN_BY_US_SLOT = {'us_pelvis': 'us_video_pelvis', AFC_SLOT_ID: 'us_video_pelv…` · `apps/lab/features/board/panels.py:36`
