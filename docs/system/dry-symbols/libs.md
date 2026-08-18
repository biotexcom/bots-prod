# dry symbols — libs — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 47d00fa27 · symbols 789 · documented 494 · undocumented 295 -->

## acquire
`acquire() -> asyncpg.pool.PoolAcquireContext` · `libs/ad_intake/protocols.py:54`
`acquire() -> asyncpg.pool.PoolAcquireContext` — Expose pool acquisition so the service owns the submit transaction. · `libs/ad_intake/repo.py:30`

## add
`add_sheet(spec) -> None` · `libs/reporting/workbook.py:114`
`add_to_pipeline_on_conn(conn, contact_id, disposition, created_by) -> int` · `libs/repositories/protocols.py:133`

## amend
`amend_last(kind, extra) -> None` — Merge `extra` into the last turn of `kind` (O1 `shown`); warn if none. · `libs/llm/capture/recorder.py:97`
`amend_turn_payload(dialog_id, seq, extra) -> None` — The ONE write-once exception (O1 `shown`) — small human-text row. · `libs/llm/capture/repo.py:90`

## append
`append(key, entries) -> None` · `libs/llm/engine/redis_session_store.py:52`
`append(row) -> int` — Record one line and return its feed id. · `libs/rooms/feed.py:94`
`append(tool, args) -> None` — Park one `{tool, args}` action for the coming press. · `libs/llm/mcp/registry.py:116`
`append_dialog_msgs(state, msg_ids) -> None` — Track BOT messages for the eventual collapse; the LAST bot message is · `libs/flows/brain_dialog.py:343`
`append_edit(previous, new_text) -> int` — Record a rewording as a NEW row; the previous one stays untouched. · `libs/rooms/feed.py:208`

## brain
`brain_could_not_process() -> str` — Brain-dialog generic failure banner (engine last-resort + unknown). · `libs/templates/flows.py:95`
`brain_doing() -> str` — Instant ✅ toast FALLBACK when the brain skipped its [[TOAST: …]] · `libs/templates/flows.py:120`
`brain_entry_prompt() -> str` — The ONE idle «what now» line on every action surface (fix-2 · `libs/templates/flows.py:83`
`brain_input_failed() -> str` — F2-38 item 3 — the inbound path died even after retries: never dead · `libs/templates/flows.py:103`
`brain_saved_screen_stale() -> str` — ✅ outcome IS committed but the success render (collapse / fresh · `libs/templates/flows.py:126`
`brain_send_file_or_text() -> str` — Content-rule reply for a disallowed type in a brain dialog (C8). · `libs/templates/flows.py:112`
`brain_version_at_boot(repo_root) -> str` — The git sha of the brain rules (`ai/`) at boot — stamped on every raise · `libs/flows/observer_proposals.py:937`

## build
`build_assistant_server(ctx) -> tuple[McpSdkServerConfig | None, list[str]]` — Return (server config or None, allowed tool names) for `ctx`. None when · `libs/llm/mcp/server.py:57`
`build_calendar(lang) -> StyledCalendar` — Build StyledCalendar with bilingual month/weekday names. · `libs/flows/date_picker.py:90`
`build_confirm_keyboard() -> InlineKeyboardMarkup` — F2-37: a DM confirmation offers ✅ and ◀ — nothing else. · `libs/flows/brain_dialog.py:267`
`build_date_context(cb, state, entity_id_key) -> tuple[int, int, int]` — Public helper: consumer's day-select / CANCEL handler reads context. · `libs/flows/date_picker.py:95`
`build_doctor_operator_config(brain_dir, operator_pool, common_paths) -> SurfaceConfig` — The doctor-operator surface (ф5 §4.3): RU output (the doctor group is · `libs/llm/engine/normalizer_surface.py:133`
`build_document_reader_config(brain_dir, lab_pool) -> SurfaceConfig` — The one shared vision adapter's surface (design §3/§4): the read_file · `libs/llm/engine/normalizer_surface.py:90`
`build_failed() -> str` · `libs/templates/report.py:14`
`build_ffmpeg_args(in_path, out_path, frames, max_width) -> list[str]` — The injection-safe ffmpeg arg list for ONE montage JPEG. Pure. · `libs/vision/frames.py:41`
`build_file(start, end, kind) -> ReportFile | None` · `libs/reporting/builder.py:19`
`build_gemini_client(settings) -> genai.Client` — Build a headless Vertex client (service-account ADC). Fail-fast with a · `libs/llm/gemini/client.py:35`
`build_lab_operator_config(brain_dir, operator_pool, common_paths) -> SurfaceConfig` — The lab-operator surface (design §1.2). Opus 5 text reasoning (owner · `libs/llm/engine/normalizer_surface.py:108`
`build_normalizer_config(surface, brain_dir, claude_pool, common) -> SurfaceConfig` — The manager's normalizer surface (foundation §4/§5). Sonnet 5 text · `libs/llm/engine/normalizer_surface.py:159`
`build_observer_state_lines(pending, open_relays, recent, incoming_open) -> list[str]` — Up to three English-labelled STATE lines (design §4.2). `incoming_open` · `libs/flows/observer_proposals.py:631`
`build_period_keyboard() -> InlineKeyboardMarkup` · `libs/templates/report_picker.py:53`
`build_question_keyboard() -> InlineKeyboardMarkup` — F2-37: a DM question offers ◀ only — the answer is typed, not pressed. · `libs/flows/brain_dialog.py:277`
`build_reply_fate_hook(proposals, state, surface, contact_id, topic, model, trigger_span, seams) -> OnReplyPosted` — The runner-owned `on_reply_posted` impl BOTH group runners share (f7 · `libs/flows/observer_proposals.py:727`
`build_strip_keyboard_cb(sender, chat_id) -> Callable[[int], Awaitable[None]]` — The `FateHookSeams.strip_keyboard` callback both group runners share (f8a · `libs/flows/observer_proposals.py:705`
`build_suggestion_context(cb, state, callback_data, entity_id_key) -> tuple[SaveContext, Suggestion] | None` — Public helper: consumer's PICK handler uses this to unpack suggestion. · `libs/flows/preconfirm.py:110`
`build_tab_row(active_tab, blocked_tabs, potential_badge) -> list[InlineKeyboardButton]` — Three coloured buttons: [📞] [💎] [❓]. · `libs/templates/main_keyboard.py:56`

## bump
`bump_wrong_role(pid) -> None` — Count a rights-refused ✅ press on this proposal (analytics). · `libs/flows/observer_proposals.py:478`
`bump_wrong_role(pid) -> None` — Count a rights-refused press on this proposal (analytics). · `libs/flows/observer_protocols.py:93`

## by
`by_group_id(group_id) -> RoomRow | None` — Which room an update came from, or None for a chat we do not own. · `libs/rooms/repo.py:38`
`by_id(file_id) -> FileRecord | None` — One files row by its primary key, or None (f8b §4.9: the deep-read · `libs/files/repo.py:154`
`by_message(room_id, message_id) -> FeedRow | None` — The feed row a chat message belongs to, or None if we never saw it. · `libs/rooms/feed.py:127`
`by_telegram_file_id(telegram_file_id) -> FileRecord | None` · `libs/files/repo.py:162`

## capture
`capture(local_path, file_id, source, contact_id, created_by, mime) -> FileRef` · `libs/files/capture.py:106`
`capture_and_classify(local_path, file_id, source, contact_id, created_by, mime) -> CaptureResult` — Total capture + AWAITED label (f8b §4.9, C12): the same row+GCS body · `libs/files/capture.py:137`
`capture_and_submit_bare_file(bot, capture, conductor, job, source, on_captured, captured_event, failed_event) -> None` — Download → total-capture + AWAITED classify → submit the glance marker line. · `libs/files/bare_capture.py:51`

## chain
`chain_first_payload(pid) -> dict[str, Any]` — The FIRST proposal payload of `pid`'s supersede chain (edit_diff base, · `libs/flows/observer_proposals.py:599`
`chain_first_payload(pid) -> dict[str, Any]` — The FIRST payload of `pid`'s supersede chain (edit_diff base). · `libs/flows/observer_protocols.py:96`

## classify
`classify(gs_uri, mime, contact_id) -> FileCategory` · `libs/vision/classifier.py:55`
`classify_error(error_text) -> ClassifiedError` · `libs/templates/claude_banners.py:96`

## clear
`clear(telegram_id) -> None` — Boundary cleanup (design §2.3): pointer + every transcript key of the · `libs/llm/engine/redis_session_store.py:96`
`clear_all(bot, chat_id) -> int` — Delete all tracked messages and clear the list. Returns count. · `libs/telegram/message_tracker.py:50`
`clear_memory(telegram_id) -> None` — Boundary deletion (design §2.3): transcript keys + session pointer. · `libs/llm/engine/claude_process_manager.py:346`
`clear_registry() -> None` — Test-only: reset the module-level registry between tests. · `libs/llm/mcp/registry.py:239`

## close
`close(dialog_id, outcome) -> None` — Idempotent: first terminal verdict wins (outcome IS NULL guard). · `libs/llm/capture/repo.py:81`
`close(outcome) -> None` — Enqueue the terminal close + shut the queue (idempotent per handle). · `libs/llm/capture/recorder.py:116`
`close_for(surface, dialog_key, operator_id, outcome) -> None` — Pop + close a registered handle by its Variant-A triple key; no-op when · `libs/llm/capture/recorder.py:194`
`close_meta(meta, outcome) -> None` — Close via the SAME `meta.registry_key` open() registered under (ф3 · `libs/llm/capture/recorder.py:209`

## compose
`compose_card_body(header, status, blocks) -> str` — The shared F2-60 layout: header, blank line, status, blank line, then · `libs/telegram/board_card.py:120`
`compose_relayed_speech(role, name, text) -> str` — HTML body for one relayed human message; caller sends with HTML. · `libs/telegram/speech.py:30`
`compose_thread_header(display_name, role_label) -> str` — The conversation thread's bold header: «💬 <b>Name</b> (role)». · `libs/telegram/speech.py:47`
`compose_thread_line(author, body_html) -> str` — One line of the thread: «— Ты: …» for the manager, «— Name: …» else. · `libs/telegram/speech.py:57`
`compose_topic_title(glyph, name, manager) -> str` — `{glyph} {name} (Manager)`, clamped to the 128-char createForumTopic limit. · `libs/telegram/board_card.py:60`

## confirm
`confirm_label() -> str` · `libs/templates/flows.py:56`
`confirm_question() -> str` · `libs/templates/flows.py:68`
`confirm_turn(deps, tool_context, outcome_ok, on_success, log_extra, silent_failure, on_failure) -> None` — ✅: state → committing FIRST (handlers-potential.md §33), send one `CONFIRMED` · `libs/flows/brain_dialog.py:831`

## create
`create(owner_kind, owner_id, language, group_id) -> int` — Record a freshly created room and return its id. · `libs/rooms/repo.py:46`
`create(target, conversation_key) -> str` — Mint a token for `target`, registered under its conversation. · `libs/files/link_tokens.py:57`
`create_ad_contact_on_conn(conn, name, age, source, assigned_to, has_uz_phone) -> int` · `libs/ad_intake/protocols.py:26`
`create_ad_contact_on_conn(conn, name, age, source, assigned_to, has_uz_phone) -> int` · `libs/ad_intake/repo.py:127`
`create_date_picker_router(config) -> Router` — Build the Router with the FSM entry handler ONLY. · `libs/flows/date_picker.py:115`
`create_forum_topic(chat_id, name, icon_color, icon_custom_emoji_id) -> ForumTopic` · `libs/telegram/group_sender.py:393`
`create_forum_topic(chat_id, name, icon_color, icon_custom_emoji_id) -> ForumTopic` · `libs/topics/topic_service.py:57`
`create_preconfirm_router(config) -> Router` · `libs/flows/preconfirm.py:156`
`create_scheduler() -> AsyncIOScheduler` · `libs/scheduler/scheduler.py:39`
`create_text_input_llm_router(config) -> Router` — Build the Router for one TextInputWithLLMFlow instance. · `libs/flows/text_input_llm.py:143`

## delete
`delete(key) -> None` · `libs/llm/engine/redis_session_store.py:81`
`delete_forum_topic(chat_id, message_thread_id) -> None` · `libs/telegram/group_sender.py:433`
`delete_forum_topic(chat_id, message_thread_id) -> bool | None` · `libs/topics/topic_service.py:66`
`delete_key(key, generation) -> bool` — Generation-guarded delete. False on 412 PreconditionFailed (the · `libs/storage/blob.py:24`
`delete_key(key, generation) -> bool` · `libs/storage/gcs.py:59`
`delete_messages_chunked(bot, chat_id, message_ids) -> None` · `libs/telegram/delete_messages.py:22`
`delete_named(name, bot, chat_id) -> None` — Delete a named message and clear its key. · `libs/telegram/message_tracker.py:82`
`delete_topic(group_id, thread_id) -> bool` — True = deleted (or already gone) + caller may clear the mark. · `libs/topics/topic_service.py:230`

## description
`description_ru() -> str` · `libs/templates/bot_description.py:14`
`description_uz() -> str` · `libs/templates/bot_description.py:27`

## discover
`discover_providers(package_path, package_name) -> list[Provider]` — Auto-discover Provider subclasses from all modules in a package. · `libs/core/discovery.py:87`
`discover_routers(package_path, package_name, priority, container, content_mw) -> list[Router]` — Auto-discover routers from feature subpackages. · `libs/core/discovery.py:22`

## dispatch
`dispatch_answer_posted(seams, body, facts, msg_ids) -> None` — T41: hand a posted answer to its seam, and never let that seam's failure · `libs/flows/fate_seams.py:65`
`dispatch_mixup_answer(seams, facts) -> None` — lab-dob-cross-check §4.6a: hand a `mixup_answer` FACTS line to its seam. · `libs/flows/fate_seams.py:85`

## download
`download(gs_uri, dest) -> None` — Download the object at `gs_uri` to the local `dest` path. · `libs/storage/blob.py:15`
`download(gs_uri, dest) -> None` · `libs/storage/gcs.py:73`
`download_file_bytes(bot, file_id) -> bytes` — The file's raw bytes, retried through a transient network blip. · `libs/telegram/download.py:42`
`download_file_to_path(bot, file_id, dest) -> None` — Stream the file to `dest`, retried through a transient network blip. · `libs/telegram/download.py:57`

## drain
`drain() -> None` — Await every pending write of every live handle, then stop the · `libs/llm/capture/recorder.py:217`
`drain() -> None` — Await every live prefetch — the tests' and shutdown's flush. · `libs/vision/prefetch.py:124`
`drain_pending_calendar_edits() -> None` · `libs/telegram/calendar.py:99`
`drain_pending_classifications() -> None` — Test/shutdown helper (testing.md §21 drain discipline). · `libs/files/capture.py:83`
`drain_pending_streams() -> None` · `libs/llm/engine/claude_runner.py:84`

## dump
`dump() -> dict[str, int]` — The jsonb shape (same 2 keys the runners always stored). · `libs/flows/observer_proposals.py:166`
`dump() -> dict[str, object]` — The JSON shape the FSM stash stores (the 4 str keys, plus the list). · `libs/flows/observer_proposals.py:124`
`dump() -> str` — Serialize to the JSON string stored in the Redis LIST. · `libs/flows/topic_turns.py:149`

## edit
`edit_forum_topic(chat_id, message_thread_id, name, icon_custom_emoji_id) -> None` · `libs/telegram/group_sender.py:412`
`edit_general_forum_topic(chat_id, name) -> None` · `libs/telegram/group_sender.py:450`
`edit_general_forum_topic(chat_id, name) -> bool | None` · `libs/topics/topic_service.py:72`
`edit_keyboard(bot, chat_id, message_id, reply_markup) -> None` — Edit only the keyboard without touching message text. · `libs/telegram/edit_message.py:72`
`edit_message(bot, chat_id, message_id, text, reply_markup, parse_mode) -> None` — Edit an existing bot message. Log+return on recoverable errors. · `libs/telegram/edit_message.py:24`
`edit_message_caption(chat_id, message_id, caption, parse_mode, reply_markup) -> None` · `libs/telegram/group_sender.py:337`
`edit_message_reply_markup(chat_id, message_id, reply_markup) -> None` · `libs/telegram/group_sender.py:361`
`edit_message_text(chat_id, message_id, text, parse_mode, reply_markup, rich_message) -> None` — Repaint a message's text — or, on Bot API 10.2, its BLOCK TREE. · `libs/telegram/group_sender.py:296`

## error
`error_auth() -> str` · `libs/templates/claude_banners.py:89`
`error_credit_limit() -> str` · `libs/templates/claude_banners.py:82`
`error_limit() -> str` · `libs/templates/claude_banners.py:75`
`error_server() -> str` · `libs/templates/claude_banners.py:58`
`error_timeout() -> str` · `libs/templates/claude_banners.py:68`

## expire
`expire_pending_for_topic(chat_id, thread_id) -> int` — Mark the swept topic's pending rows expired; returns the count. · `libs/flows/observer_proposals.py:617`
`expire_pending_for_topic(chat_id, thread_id) -> int` — Mark the swept topic's pending rows expired; returns the count. · `libs/flows/observer_protocols.py:137`

## fallback
`fallback_doctor_name() -> str` — Header name when the registry has none — never invent one. · `libs/templates/thread_speech.py:38`
`fallback_lab_name() -> str` — Header name when the registry has none — never invent one. · `libs/templates/thread_speech.py:33`

## file
`file_document() -> str` — Word-link label for a document (also the legacy kind-less default). · `libs/templates/thread_speech.py:53`
`file_marker_line(record_id, category) -> str` — The English glance marker for a captured bare file: `[file f{id}] · `libs/files/markers.py:18`
`file_photo() -> str` — Word-link label for a photo. · `libs/templates/thread_speech.py:43`
`file_record_from_row(row) -> FileRecord` · `libs/files/model.py:29`
`file_unavailable() -> str` · `libs/templates/topic_group.py:45`
`file_video() -> str` — Word-link label for a video — it wears its own icon. · `libs/templates/thread_speech.py:48`

## find
`find_live_contact_by_phone_on_conn(conn, phone) -> AdDedupMatch | None` · `libs/ad_intake/protocols.py:14`
`find_live_contact_by_phone_on_conn(conn, phone) -> AdDedupMatch | None` · `libs/ad_intake/repo.py:45`
`find_or_create(meta) -> tuple[int, int]` — (dialog_id, max_seq). The no-op DO UPDATE makes RETURNING yield the · `libs/llm/capture/repo.py:37`
`find_trashed_contact_by_phone_on_conn(conn, phone) -> int | None` · `libs/ad_intake/protocols.py:18`
`find_trashed_contact_by_phone_on_conn(conn, phone) -> int | None` · `libs/ad_intake/repo.py:70`

## flow
`flow_cancel_label() -> str` · `libs/templates/flows.py:45`
`flow_prompt_text_input(_telegram_id, _entity_id, _lang) -> str` — Phase S13 sub-scope E — single async prompt for all text-input flows. · `libs/templates/flows.py:137`

## format
`format_anketa_block(title, name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> str` — Title + phone block + label-per-line anketa. Used by BOTH cards. · `libs/templates/anketa_block.py:45`
`format_bmi_line(height_cm, weight_kg) -> str` — Standalone `📊 ИМТ: X` line. Suffix ⬆️/⬇️ only when out of [18, 33]. · `libs/templates/anketa_block.py:26`
`format_day_month(d, today) -> str` · `libs/core/date_format.py:79`
`format_day_month_short(d, today) -> str` · `libs/core/date_format.py:101`
`format_day_month_year(d) -> str` — Day + month name + YEAR, always: «28 июля 2026» / «28 iyul 2026». · `libs/core/date_format.py:89`
`format_phone_block(phones) -> str` — Build the card phone block, or "" when there are no phones. · `libs/templates/phone_block.py:101`
`format_phone_markers(phone, show_star) -> str` — Clickable channel markers for one phone: ⭐ (primary) 💬 (wa.me) 📣 (t.me). · `libs/templates/phone_block.py:70`

## get
`get(pid) -> ProposalRow | None` — One proposal by id, or None (the press handler's row resolve). · `libs/flows/observer_proposals.py:486`
`get(pid) -> ProposalRow | None` — One proposal by id, or None. · `libs/flows/observer_protocols.py:68`
`get(telegram_id, container) -> Manager | None` — Return the manager (or None) for ``telegram_id``; cache the result. · `libs/telegram/manager_lookup.py:30`
`get_active_by_role(role) -> list[Manager]` · `libs/repositories/protocols.py:28`
`get_ad_pool_sources(telegram_id) -> frozenset[str]` · `libs/repositories/protocols.py:39`
`get_ad_receiver_seats_on_conn(conn, pool_flag_column, recency_source) -> list[ManagerSeat]` · `libs/ad_intake/protocols.py:22`
`get_ad_receiver_seats_on_conn(conn, pool_flag_column, recency_source) -> list[ManagerSeat]` · `libs/ad_intake/repo.py:88`
`get_all() -> list[Manager]` · `libs/repositories/protocols.py:46`
`get_by_contact_id(contact_id) -> list[ContactPhone]` · `libs/repositories/protocols.py:61`
`get_by_id(contact_id) -> Contact` · `libs/repositories/protocols.py:54`
`get_by_id(manager_id) -> Manager | None` · `libs/repositories/protocols.py:47`
`get_by_telegram_id(telegram_id) -> Manager | None` · `libs/repositories/protocols.py:21`
`get_launch_phrase() -> str` — Phase-1 animation text (design §2.7): honest «starting up» until the SDK · `libs/templates/waiting_phrases.py:46`
`get_many(chat_id, message_ids) -> dict[int, DeliveredRef]` — One round-trip per batch (postgres-patterns: `= ANY($2)`). · `libs/flows/delivered_refs.py:86`
`get_named(name) -> int | None` — Get a named message ID, or None if not stored. · `libs/telegram/message_tracker.py:77`
`get_pointer(telegram_id) -> str | None` · `libs/llm/engine/redis_session_store.py:89`
`get_random_phrase() -> str` · `libs/templates/waiting_phrases.py:41`
`get_settings() -> Settings` — Cached settings singleton. Call get_settings.cache_clear() in tests. · `libs/core/config.py:154`

## girls
`girls_with_unseen(manager_id) -> int` · `libs/repositories/unseen_lab_messages.py:79`
`girls_with_unseen(manager_id) -> int` · `libs/repositories/unseen_lab_messages.py:70`

## group
`group_confirm_keyboard() -> InlineKeyboardMarkup` — The ONE blue «Подтвердить» (F2-53 §3) — no edit, no cancel; the press · `libs/flows/group_confirm.py:43`
`group_confirm_label() -> str` — The ONE blue group confirm button (F2-53 §3) — both WORDS · `libs/templates/flows.py:60`

## has
`has_newer_than(key, batch_size) -> bool` — The rebuild-before-send probe (shared by every batch runner): lines · `libs/flows/topic_turns.py:263`
`has_uz_number(phones) -> bool` — True if any phone in the list is a dialable Uzbek number. · `libs/core/phone.py:120`

## hide
`hide_general_forum_topic(chat_id) -> None` · `libs/telegram/group_sender.py:443`
`hide_general_forum_topic(chat_id) -> bool | None` · `libs/topics/topic_service.py:70`

## insert
`insert(contact_id, category, telegram_file_id, content_hash, mime, size_bytes, source, created_by, gs_uri) -> FileRecord` · `libs/files/repo.py:30`
`insert_raise(contact_id, surface, chat_id, thread_id, kind, confidence, summary, payload, trigger_span, model, designated_presser, presser_criterion, presser_rationale) -> int` — Insert-before-post (G4): the row exists before the proposal message. · `libs/flows/observer_proposals.py:361`
`insert_raise(contact_id, surface, chat_id, thread_id, kind, confidence, summary, payload, trigger_span, model, designated_presser, presser_criterion, presser_rationale) -> int` — Insert-before-post: persist the raised proposal, return its id. · `libs/flows/observer_protocols.py:33`
`insert_turn(turn) -> None` — Append one turn row (INSERT-only; unique on (dialog_id, seq)). · `libs/llm/capture/repo.py:58`

## is
`is_ad_source(source) -> bool` — True when ``source`` is one of the curated ad origins. · `libs/core/ad_sources.py:17`
`is_allowed(lab_id, telegram_id) -> bool` — Membership, in one query — this runs on every update into a room. · `libs/rooms/roster.py:94`
`is_direct_address(msg) -> bool` — A reply to the BOT or the bot's @username / name token in the text. · `libs/telegram/direct_address.py:13`
`is_obzvon_locked(telegram_id) -> bool` · `libs/repositories/protocols.py:152`
`is_pdf(mime) -> bool` — Whether this mime is a PDF — the one place the string is spelled. · `libs/files/pdf_preview.py:66`
`is_thread_gone(exc) -> bool` — Shared thread-gone matcher — TopicService internals + the lab deliver · `libs/topics/topic_service.py:142`

## latest
`latest_confirmed_relay_at(chat_id, thread_id) -> datetime | None` — The newest CONFIRMED/EDITED_CONFIRMED relay fate of this thread — · `libs/flows/observer_proposals.py:562`
`latest_confirmed_relay_at(chat_id, thread_id) -> datetime | None` — The newest confirmed relay's fate instant (lab-one §4.1: the lab's · `libs/flows/observer_protocols.py:127`
`latest_manager_msg_at(chat_id, thread_id) -> datetime | None` — The newest MANAGER_MSG delivery into this thread — the «manager is · `libs/flows/delivered_refs.py:143`
`latest_pending(chat_id, thread_id) -> ProposalRow | None` — The newest undecided proposal of the topic (press-handler fallback). · `libs/flows/observer_proposals.py:493`
`latest_pending(chat_id, thread_id) -> ProposalRow | None` — The topic's newest undecided proposal (press-handler fallback). · `libs/flows/observer_protocols.py:71`
`latest_with_origin(chat_id, thread_id) -> DeliveredRef | None` — The newest `manager_msg` ref of this thread carrying an f8c R4 `origin` · `libs/flows/delivered_refs.py:197`

## list
`list_keys(prefix) -> list[tuple[str, int]]` — (key, generation) pairs under `prefix` — one Class A page per · `libs/storage/blob.py:19`
`list_keys(prefix) -> list[tuple[str, int]]` · `libs/storage/gcs.py:45`

## load
`load(key) -> list[SessionStoreEntry] | None` · `libs/llm/engine/redis_session_store.py:67`
`load(raw) -> TopicLine` — Rebuild a line from its stored JSON string. · `libs/flows/topic_turns.py:166`

## lock
`lock_ad_assignment_on_conn(conn) -> None` · `libs/ad_intake/protocols.py:56`
`lock_ad_assignment_on_conn(conn) -> None` — Serialize the count→assign critical section across concurrent submits. · `libs/ad_intake/repo.py:34`
`lock_contact_on_conn(conn, contact_id) -> None` — Row-lock the contact so the dedup guard's check-then-write is atomic. · `libs/repositories/protocols.py:68`
`lock_contact_on_conn(conn, contact_id) -> None` — Row-lock the contact so check-then-write cannot be interleaved. · `libs/repositories/protocols.py:107`
`lock_phone_digits(conn, digits) -> None` — Take `pg_advisory_xact_lock(NS, hashtext(d))` for each digit key, sorted. · `libs/repositories/phone_guard.py:27`

## mark
`mark_archived_on_conn(conn, contact_id) -> None` · `libs/repositories/protocols.py:87`
`mark_deleted(room_id, message_id) -> FeedRow | None` — Stamp the deletion. The text is NEVER touched. · `libs/rooms/feed.py:169`
`mark_in_program_on_conn(conn, contact_id) -> None` · `libs/repositories/protocols.py:76`
`mark_superseded(old_id, new_id) -> None` — A newer raise of the same (topic, kind) replaces the pending one. · `libs/flows/observer_proposals.py:435`
`mark_superseded(old_id, new_id) -> None` — A newer raise of the same topic+kind supersedes the pending one. · `libs/flows/observer_protocols.py:55`

## merge
`merge_context(dialog_id, extra) -> None` — At most twice per dialog (TOAST discipline — design §2). · `libs/llm/capture/repo.py:72`
`merge_context_once(extra) -> None` — Merge `extra` into the dialog context exactly once (TOAST discipline). · `libs/llm/capture/recorder.py:109`

## mirror
`mirror_bot_post(origin, rooms, text, origin_message_id) -> int | None` — The same fan-out for a bot line the CALLER has already posted. · `libs/rooms/mirror.py:211`
`mirror_edit(origin, twin, msg) -> None` — Somebody reworded a line. The twin says the new words; the feed keeps · `libs/rooms/mirror.py:358`
`mirror_message(origin, twin, msg) -> None` — Record the line, then say it in the other room. · `libs/rooms/mirror.py:153`
`mirror_reaction(origin, twin, reaction) -> None` — Put the same reaction on the twin — or take it off. · `libs/rooms/mirror.py:403`

## no
`no_access() -> str` · `libs/templates/manager_access.py:12`
`no_access() -> str` · `libs/templates/topic_group.py:18`
`no_writing_here() -> str` — lab-one §4.7 (owner wording): General carries board cards only. · `libs/templates/topic_group.py:22`

## now
`now_kyiv() -> datetime` — Current time in Europe/Kyiv (UTC+2 winter / UTC+3 summer). Unitalk API only. · `libs/core/timezone.py:16`
`now_tashkent() -> datetime` — Current time in Asia/Tashkent (UTC+5, no DST). · `libs/core/timezone.py:21`

## on
`on_stop(input_data, tool_use_id, context) -> SyncHookJSONOutput` — Stop: block ONCE on a claim without its tool call; page on repeat. · `libs/llm/hooks/claim_guard.py:621`
`on_tool_use(input_data, tool_use_id, context) -> SyncHookJSONOutput` — PostToolUse: record the turn's tool calls, keyed by session. · `libs/llm/hooks/claim_guard.py:560`

## open
`open(meta, register) -> DialogHandle` — Find-or-create the dialog + start its consumer; reuse a same-flow handle. · `libs/llm/capture/recorder.py:143`
`open_relays(chat_id, thread_id) -> list[ProposalRow]` — Delivered relays still awaiting an answer (STATE `open questions`). · `libs/flows/observer_proposals.py:549`
`open_relays(chat_id, thread_id) -> list[ProposalRow]` — Delivered relays still awaiting an answer (STATE `open questions`). · `libs/flows/observer_protocols.py:117`

## parse
`parse(raw) -> PendingGlanceFile | None` — A malformed/legacy stash entry reads as None — never blocks a raise. · `libs/flows/observer_proposals.py:134`
`parse(raw) -> TriggerSpan | None` — {} (the tool-raise shape) -> None; a malformed legacy analytics row · `libs/flows/observer_proposals.py:173`
`parse_document_reply(text) -> DocumentFacts` · `libs/llm/engine/document_reader.py:118`
`parse_payload(kind, payload) -> ObserverPayload` — RELAY_OUT -> RelayOutPayload; VERDICT/REPEAT_ENTRY/PROGRAM_SWITCH -> · `libs/flows/observer_proposals.py:243`
`parse_phone_for_form(raw) -> ParsedPhone | PhoneFormError` — Parse a manager-typed phone into (country, local digits). · `libs/core/phone.py:86`
`parse_reply_markers(final_text) -> ParsedReply` — Parse whole-line markers FIRST, in ANY order (F2-16 + F2-46): strip · `libs/flows/brain_markers.py:159`
`parse_uz_phone(raw) -> str | None` — Return E.164 (``+998…``) for any *dialable* Uzbek number, else ``None``. · `libs/core/phone.py:61`

## pending
`pending_by_msg_id(chat_id, thread_id, msg_id) -> ProposalRow | None` — The pending proposal whose keyboard-carrier message is `msg_id` — the · `libs/flows/observer_proposals.py:518`
`pending_by_msg_id(chat_id, thread_id, msg_id) -> ProposalRow | None` — The pending proposal whose keyboard carrier is `msg_id`. · `libs/flows/observer_protocols.py:76`
`pending_for_topic(chat_id, thread_id) -> list[ProposalRow]` — Every undecided proposal of the topic (the STATE `pending` line). · `libs/flows/observer_proposals.py:537`
`pending_for_topic(chat_id, thread_id) -> list[ProposalRow]` — Every undecided proposal of the topic (the STATE `pending` line). · `libs/flows/observer_protocols.py:112`
`pending_of_kind(chat_id, thread_id, kind) -> ProposalRow | None` — The topic's pending proposal of one kind (the supersede subject). · `libs/flows/observer_proposals.py:505`
`pending_of_kind(chat_id, thread_id, kind) -> ProposalRow | None` — The topic's pending proposal of one kind (the supersede subject). · `libs/flows/observer_protocols.py:58`

## perception
`perception_prompt_for(mime, surface) -> str` — The perception prompt for a file's mime and the reading SURFACE. · `libs/vision/prompt.py:187`
`perception_schema_for(mime, surface) -> types.Schema` — The response schema constraining the eye's JSON (lab-one §4.23). · `libs/vision/prompt.py:312`

## post
`post_both(origin, rooms, text) -> int | None` — Say something the BOT composed, in every room, each in its words (C6). · `libs/rooms/mirror.py:188`
`post_file_albums(sender, chat_id, thread_id, files) -> list[int]` — Post the pairs directly under the current message: a single file → one · `libs/telegram/media_albums.py:63`
`post_group_confirm(bot, sender, chat_id, thread_id, body_md, files, keyboard, reply_parameters) -> list[int]` — Post one group confirm in the owner's shapes; the keyboard carrier is · `libs/flows/group_confirm.py:54`

## put
`put_file(path, key, mime) -> str` — Upload the file at `path` under `key`; return its gs:// URI. · `libs/storage/blob.py:11`
`put_file(path, key, mime) -> str` · `libs/storage/gcs.py:35`

## read
`read(ref, prompt, telegram_id, contact_id, surface, response_schema) -> DocumentFacts` · `libs/vision/claude_reader.py:90`
`read(ref, prompt, telegram_id, contact_id, surface, response_schema) -> DocumentFacts` · `libs/vision/gemini_reader.py:132`
`read(ref, prompt, telegram_id, contact_id, surface, response_schema) -> DocumentFacts` · `libs/vision/reader.py:48`
`read(telegram_id, prompt, file_id, surface, response_schema) -> DocumentFacts` · `libs/llm/engine/document_reader.py:186`

## recent
`recent_confirmed_relays(chat_id, thread_id, limit) -> list[ProposalRow]` — The last N delivered relays — the brain's dedup source (G9: STATE, · `libs/flows/observer_proposals.py:582`
`recent_confirmed_relays(chat_id, thread_id, limit) -> list[ProposalRow]` — The last N delivered relays — the brain's dedup source. · `libs/flows/observer_protocols.py:122`
`recent_manager_senders(chat_id, thread_id, limit) -> list[int]` — The thread's recent distinct `manager_msg` sender ids, newest first · `libs/flows/delivered_refs.py:110`

## record
`record(chat_id, message_id, thread_id, kind, ref) -> None` — UPSERT — a 12h-sweep rebuild re-writes the same (chat, message). · `libs/flows/delivered_refs.py:72`
`record(provider, surface, contact_id, tokens_in, tokens_out, cost_usd, purpose) -> None` · `libs/llm/usage.py:25`
`record_delivered_ref(repo, chat_id, message_id, thread_id, kind, ref, log_extra) -> None` — Degrading writer wrapper (C15): a DB failure on the ref write NEVER · `libs/flows/delivered_refs.py:234`
`record_relay_answered(pid, answer_msg_id) -> None` — Merge the answer facts into the relay jsonb (closes the open question). · `libs/flows/observer_proposals.py:454`
`record_relay_answered(pid, answer_msg_id) -> None` — Merge the answer facts into the relay jsonb. · `libs/flows/observer_protocols.py:102`
`record_relay_event_id(pid, event_id) -> None` — Stamp the produced doctor_message event id into the relay jsonb the · `libs/flows/observer_proposals.py:465`
`record_relay_event_id(pid, event_id) -> None` — Stamp the produced doctor_message event id (resume-idempotent). · `libs/flows/observer_protocols.py:105`
`record_relay_sent(pid, relay) -> None` — Stamp the delivered relay's send facts (msg ids, recipient, sent_at). · `libs/flows/observer_proposals.py:446`
`record_relay_sent(pid, relay) -> None` — Stamp the delivered relay's send facts. · `libs/flows/observer_protocols.py:99`
`record_turn(actor, kind, payload, actor_id) -> int` — Assign the next seq (synchronously) and enqueue the turn insert. · `libs/llm/capture/recorder.py:73`

## refresh
`refresh_ad_contact_on_conn(conn, contact_id, source, assigned_to) -> None` · `libs/ad_intake/protocols.py:41`
`refresh_ad_contact_on_conn(conn, contact_id, source, assigned_to) -> None` · `libs/ad_intake/repo.py:169`

## register
`register(scheduler, jobs) -> None` · `libs/scheduler/scheduler.py:45`
`register(state, rule) -> None` — Register a content rule for an FSM state. · `libs/middleware/dialog/content_filter.py:57`
`register_content_rules(content_mw) -> None` — Register the BrainDialogSG ContentRules (1d Task 15 / Gemini F4). · `libs/flows/brain_dialog.py:232`
`register_redis_hook_globally(dp, storage) -> None` — Redis flush on startup/shutdown, preserving menu and session keys. · `libs/dev/redis_hooks.py:62`
`register_runner(surface, runner) -> None` — Bind a surface's batch runner — the conductor calls it per topic. · `libs/flows/topic_turns.py:322`
`register_surface(cfg) -> None` · `libs/llm/engine/normalizer_surface.py:80`
`register_text_step(router, step, anchor, on_done, on_anchor_lost) -> None` — Register the message handler for one `TextStep` on `router`. · `libs/flows/text_step.py:68`
`register_tool(tool) -> None` · `libs/llm/mcp/registry.py:221`

## relay
`relay_no_manager() -> str` — Appended to the proposal when the girl has no assigned manager at ✅ · `libs/templates/observer.py:45`
`relay_no_recipient() -> str` — f8c row 29: the ✅ toast on a lab General relay whose recipient cannot be · `libs/templates/observer.py:55`
`relay_preview_to_lab() -> str` — The lab-bound relay preview header (RU mirror above the UZ text). · `libs/templates/observer.py:40`
`relay_preview_to_manager(name) -> str` — The relay-proposal preview header naming the manager (f8b §3.1 R2, · `libs/templates/observer.py:33`

## replace
`replace_primary_phone_on_conn(conn, contact_id, phone) -> None` · `libs/ad_intake/protocols.py:37`
`replace_primary_phone_on_conn(conn, contact_id, phone) -> None` · `libs/ad_intake/repo.py:160`

## reply
`reply_and_autodelete(message, text, delay) -> None` — Reply with `text`, then schedule deletion of BOTH the reply and the · `libs/telegram/autodelete.py:20`
`reply_line_suffix(reply_to_message_id, reply_quote, resolved) -> str | None` — The single INPUT-line reply suffix rule both group surfaces share (f8b · `libs/flows/delivered_refs.py:305`
`reply_marker_params(reply_to_id, reply_targets, log_extra, default_reply_to) -> ReplyParameters | None` — Which message this reply hangs under. · `libs/flows/group_confirm.py:207`
`reply_ref_suffix(ref) -> str | None` — The INPUT-line suffix for a resolved reply: kind FILE -> · `libs/flows/delivered_refs.py:292`

## resolve
`resolve(token) -> LinkTarget | None` — The token's target, or None when it is unknown, expired or killed. · `libs/files/link_tokens.py:79`
`resolve_confirm_files(resolver, facts, log_extra) -> list[FilePair]` — The confirm's subject files via the seam's resolver ([] = text-only · `libs/flows/group_confirm.py:239`
`resolve_delivered_refs(repo, chat_id, message_ids, log_extra) -> dict[int, DeliveredRef]` — Degrading READ twin of `record_delivered_ref` (post-work reviewer · `libs/flows/delivered_refs.py:268`
`resolve_kind(file_id, stored_kind, mime) -> FileKind` — Which send method this file_id may ride. · `libs/telegram/file_send.py:167`
`resolve_pending_row(proposals, data, chat_id, thread_id) -> ProposalRow | None` — f7 §4.5 step 1: the FSM stash first, the topic's latest pending row as · `libs/flows/observer_proposals.py:872`

## retry
`retry_message(attempt_info) -> str` · `libs/templates/claude_banners.py:117`
`retry_pending() -> None` — f8a §4.5 retry alarm (a 1/min cron drives this): wake every queued · `libs/flows/topic_turns.py:564`

## role
`role_doctor() -> str` — A doctor's role label in the thread header. · `libs/templates/thread_speech.py:28`
`role_lab() -> str` — The lab's role label in the thread header. · `libs/templates/thread_speech.py:23`
`role_of(lab_id, telegram_id) -> SpeakerRole | None` — This person's role in this lab's rooms, or None if they do not belong. · `libs/rooms/roster.py:85`

## run
`run_exclusive(key, coro_factory) -> None` — Spawn a supervised task that AWAITS the topic lock (f7 §4.5 step 4 — · `libs/flows/topic_turns.py:357`
`run_once(bot, chat_id, process_manager, prompt, remember, tool_context, capture, route) -> tuple[str, str | None]` — Run one fresh Claude process behind a placeholder + waiting animation. · `libs/llm/engine/claude_runner.py:185`
`run_topic_turn(deps, prompt, tool_context, log_extra, pending_input, failure_streak) -> TurnOutcome` — The AWAITED group-dialog seam (ф5а §4.2): the batch runner drives ONE · `libs/flows/brain_dialog.py:790`
`run_turn_with_confirm_lift(proposals, sender, chat_id, thread_id, log_extra, run) -> TurnOutcome` — F2-53 §4: the shared group-runner protocol — lift every pending confirm's · `libs/flows/group_confirm.py:291`

## send
`send(telegram_id, question, remember, on_init, tool_context, media, capture) -> AsyncGenerator[StreamEvent]` · `libs/llm/engine/claude_process_manager.py:492`
`send_album(deps, media, reply_parameters) -> list[Message]` — One album out — the paced gateway for GROUP traffic, raw `bot` on DM. · `libs/flows/brain_reply_send.py:220`
`send_and_track(bot, chat_id, text, message_thread_id, kwargs) -> int` — Send a message and track its ID. Returns message_id. · `libs/telegram/message_tracker.py:34`
`send_as_photo_or_document(api, chat_id, file_id, thread_id, mime, fetch_bytes, opts) -> Message` — Post a file that WANTS to look like a photo (a card's passport image). · `libs/telegram/file_send.py:232`
`send_document(chat_id, document, message_thread_id, caption, parse_mode) -> Message` · `libs/topics/topic_service.py:107`
`send_document(chat_id, document, message_thread_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` — Post any file as a document — the kind that accepts every id. · `libs/telegram/file_send.py:119`
`send_document(chat_id, document, message_thread_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` · `libs/telegram/group_sender.py:178`
`send_file(api, chat_id, file_id, kind, thread_id, opts) -> Message` — Post one file by its KIND — the 3-way method dispatch every surface · `libs/telegram/file_send.py:187`
`send_llm_text(bot, chat_id, text, reply_markup, message_thread_id, sender, reply_parameters) -> list[Message]` — Send `text` (LLM Markdown) as one or more HTML messages. Returns every · `libs/telegram/llm_message.py:124`
`send_media_group(chat_id, media, message_thread_id, reply_parameters) -> list[Message]` — Post an album (2–10 items) as one paced group send. Telegram album · `libs/telegram/group_sender.py:254`
`send_message(chat_id, message_thread_id, text, parse_mode, reply_markup) -> Message` · `libs/topics/topic_service.py:76`
`send_message(chat_id, message_thread_id, text, parse_mode, reply_markup, reply_parameters) -> Message` · `libs/telegram/group_sender.py:130`
`send_named_dm(bot, chat_id, text, files) -> list[int]` — Deliver `text` + `files` as a named DM per locked rule 8. Returns the · `libs/telegram/dm_files.py:34`
`send_photo(chat_id, photo, message_thread_id, caption, parse_mode, reply_markup) -> Message` · `libs/topics/topic_service.py:86`
`send_photo(chat_id, photo, message_thread_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` — Post a photo (a photo file_id, or fresh bytes). · `libs/telegram/file_send.py:91`
`send_photo(chat_id, photo, message_thread_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` · `libs/telegram/group_sender.py:153`
`send_photo(deps, photo_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` — One stored file out, dispatched by the KIND its id actually is (queue №1). · `libs/flows/brain_reply_send.py:165`
`send_reply(deps, body, keyboard, photo_ids, reply_parameters) -> list[int]` — Send the turn's reply. 0 photos → text. 1 photo → a captioned photo (the · `libs/flows/brain_reply_send.py:53`
`send_rich_message(chat_id, rich_message, message_thread_id, reply_markup, reply_parameters) -> Message` — Bot API 10.2's block-tree message, through the paced gateway. · `libs/telegram/group_sender.py:228`
`send_text() -> str` · `libs/templates/content_filter.py:24`
`send_text_formal() -> str` — Polite вы-form variant for PUBLIC text steps (ad intake). · `libs/templates/content_filter.py:31`
`send_video(chat_id, video, message_thread_id, caption, parse_mode) -> Message` · `libs/topics/topic_service.py:97`
`send_video(chat_id, video, message_thread_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` — Post a video (a video file_id, or fresh bytes). · `libs/telegram/file_send.py:105`
`send_video(chat_id, video, message_thread_id, caption, parse_mode, reply_markup, reply_parameters) -> Message` · `libs/telegram/group_sender.py:203`

## set
`set_category(file_id, category) -> None` · `libs/files/repo.py:72`
`set_fate(pid, fate, actor_id, actor_role, edit_diff, effect_event_id) -> None` — Idempotent: the first terminal fate wins (fate IS NULL guard). · `libs/flows/observer_proposals.py:411`
`set_fate(pid, fate, actor_id, actor_role, edit_diff, effect_event_id) -> None` — Write the first terminal fate (idempotent). · `libs/flows/observer_protocols.py:81`
`set_gs_uri(file_id, gs_uri) -> None` · `libs/files/repo.py:147`
`set_invite_link(room_id, link) -> None` — Store the join-request link the bot created for this room. · `libs/rooms/repo.py:68`
`set_message_reaction(chat_id, message_id, reaction) -> None` — Set (or, with an EMPTY sequence, clear) a message's reactions — T36. · `libs/telegram/group_sender.py:279`
`set_msg_id(pid, msg_id) -> None` — Back-fill the posted proposal message id after the post succeeds. · `libs/flows/observer_proposals.py:403`
`set_msg_id(pid, msg_id) -> None` — Back-fill the posted proposal message id. · `libs/flows/observer_protocols.py:52`
`set_pointer(telegram_id, session_id) -> None` · `libs/llm/engine/redis_session_store.py:93`
`set_source_on_conn(conn, contact_id, source) -> None` · `libs/ad_intake/protocols.py:50`
`set_source_on_conn(conn, contact_id, source) -> None` · `libs/ad_intake/repo.py:196`

## setup
`setup_bot_info(bot, name, description_ru, description_uz, short_description_ru, short_description_uz) -> None` — Set bot name, descriptions per language at startup; remove command menu. · `libs/telegram/bot_info.py:10`
`setup_logging(json_logs, noisy_loggers) -> None` — Configure structlog over stdlib logging. · `libs/core/logging_config.py:71`
`setup_telegram_error_handler(bot, chat_id, topic_id) -> None` — Attach TelegramErrorHandler to root logger. No-op if chat_id=0. · `libs/telegram/telegram_error_handler.py:83`

## short
`short_description_ru() -> str` · `libs/templates/bot_description.py:23`
`short_description_uz() -> str` · `libs/templates/bot_description.py:36`
`short_name(full) -> str` — `Rahmonova Oygul Anvarovna` → `Rahmonova O.A.` (surname + initials); a · `libs/telegram/board_card.py:50`

## split
`split_confirm_sentinel(text) -> tuple[str, bool]` — Strip the sentinel when the LAST non-empty line is exactly the marker. · `libs/flows/brain_markers.py:61`
`split_facts_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[FACTS: {json}]]` line; return (text, raw json). · `libs/flows/brain_markers.py:102`
`split_photo_line(text) -> tuple[str, tuple[str, ...]]` — Strip the FIRST whole `[[PHOTO: <id>[, <id>…]]]` line; return (text, ids). · `libs/flows/brain_markers.py:109`
`split_reply_line(text) -> tuple[str, int | None]` — Strip the FIRST whole `[[REPLY: …]]` line; return (text, message_id|None). · `libs/flows/brain_markers.py:128`
`split_self_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[SELF: {json}]]` line; return (text, raw json). · `libs/flows/brain_markers.py:94`
`split_silent_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[SILENT: <reason>]]` line; return (text, reason). · `libs/flows/brain_markers.py:123`
`split_toast_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[TOAST: …]]` line; return (text, toast|None). · `libs/flows/brain_markers.py:89`

## start
`start(file_id, mime, telegram_id, contact_id, surface) -> None` — Fire the read for a freshly captured file. Idempotent per file_id: · `libs/vision/prefetch.py:64`
`start_calendar(year, month, extra_rows) -> InlineKeyboardMarkup` · `libs/telegram/calendar.py:119`

## state
`state(name) -> State` · `libs/flows/date_picker.py:82`
`state(name) -> State` · `libs/flows/preconfirm.py:102`
`state(name) -> State` · `libs/flows/text_input_llm.py:121`

## stop
`stop() -> None` — Drain up to DRAIN_TIMEOUT_S, then cancel workers + leftover futures. · `libs/telegram/group_sender.py:458`
`stop(telegram_id, reason) -> None` · `libs/llm/engine/claude_process_manager.py:351`
`stop_all() -> None` · `libs/llm/engine/claude_process_manager.py:384`
`stop_background(telegram_id, reason) -> None` · `libs/llm/engine/claude_process_manager.py:374`

## submit
`submit(channel, telegram_id, name, age, phone_e164, has_ad) -> IntakeOutcome` — Create/refresh/keep/skip a contact for this phone in ONE transaction. · `libs/ad_intake/service.py:42`
`submit(key, line, urgent) -> None` — Enqueue a line and (re)arm the topic's debounce; `urgent` flushes now. · `libs/flows/topic_turns.py:326`

## surface
`surface_config(surface) -> SurfaceConfig` · `libs/llm/engine/normalizer_surface.py:86`
`surface_in(send_id, room_id) -> RoomSurface | None` — One send's surfaces in one room, or None before it has any. · `libs/rooms/mirror.py:68`

## sweep
`sweep(source, now, on_deleted) -> int` — Delete every overdue + deletable topic; clear its thread cache. A · `libs/topics/topic_service.py:295`
`sweep_orphans_once() -> int` · `libs/files/reconcile.py:112`

## tab
`tab_already_active_popup() -> str` · `libs/templates/main_keyboard.py:101`
`tab_blocked_from_card_popup() -> str` · `libs/templates/main_keyboard.py:105`

## telegram
`telegram_ids_by_hash(content_hash, limit) -> list[str]` — Every telegram_file_id ever captured for these exact bytes, newest · `libs/files/repo.py:94`
`telegram_webhook(request) -> Response` — Receive Telegram update via webhook, validate secret, feed to Dispatcher. · `libs/api/routes/telegram.py:15`

## topic
`topic_jump_button(label, jump_url, callback_data) -> InlineKeyboardButton` — The topic-jump button: 🟢 URL straight into the live topic when known, else · `libs/telegram/board_card.py:70`
`topic_key_from_queue_name(name) -> TopicKey` — Decode `queue_key_for`'s format (the pair of the encoder above). · `libs/flows/topic_turns.py:213`
`topic_opened() -> str` · `libs/templates/topic_group.py:51`

## track
`track(message_id) -> None` — Add a message ID to the bulk tracked list. · `libs/telegram/message_tracker.py:27`
`track_named(name, message_id) -> None` — Store a message ID under a name and add to bulk list. · `libs/telegram/message_tracker.py:65`

## transcribe
`transcribe(data, mime, contact_id, surface) -> str | None` — Delegate — one call, one llm_usage row, None on failure. · `libs/vision/transcribe.py:100`
`transcribe_audio(client, data, mime, model, recorder, contact_id, surface) -> str | None` — The transcript text, or None on APIError / blocked / empty (the caller · `libs/vision/transcribe.py:39`

## translate
`translate(text, source, target, contact_id) -> str | None` — Delegate — one call, one llm_usage row, None on failure. · `libs/rooms/translator.py:152`
`translate(text, source, target, contact_id) -> str | None` — The line in `target`, or None when the engine could not produce it. · `libs/rooms/translator.py:51`
`translate_line(client, text, source, target, model, recorder, contact_id) -> str | None` — One line into one language. None = the engine failed; the caller posts · `libs/rooms/translator.py:77`

## verify
`verify_mrz(mrz) -> MrzVerdict | None` — Dispatch by shape: 2×44 → TD3, 3×30 → TD1, else None (shape unknown, · `libs/core/mrz.py:83`
`verify_td1(line1, line2) -> MrzVerdict` — Verify the first two lines of a 3×30 TD1 MRZ (line 3 has no digits). · `libs/core/mrz.py:69`
`verify_td3(line2) -> MrzVerdict` — Verify the second (data) line of a 2×44 TD3 MRZ. · `libs/core/mrz.py:57`

## other verbs
`active_for(owner_kind, owner_id) -> list[RoomRow]` — Every live room of one owner, in a stable language order. · `libs/rooms/repo.py:20`
`age_from_dob(dob, today) -> int` — Full years elapsed since `dob` on the Tashkent business day. The ONE · `libs/models/age.py:16`
`all_tools() -> tuple[AssistantTool, ...]` — Immutable snapshot of registered tools (registration order). · `libs/llm/mcp/registry.py:234`
`answer_once(cb, callback_answer, text) -> None` — Show `text` on the pressed button — exactly one `answerCallbackQuery`. · `libs/flows/press_toast.py:23`
`arm_delete_timer(group_id, key, seconds) -> None` — Redis fast-path marker (design §3.4). The sweep is the DB-fallback + · `libs/topics/topic_service.py:290`
`banner_or(fallback) -> str` — The user banner: the category's shared text, or `fallback` when the · `libs/templates/claude_banners.py:43`
`bold_card_header(name, date_str) -> str` — The card's ONE header line: bold `{name} {date}` — F2-60. `name` is the · `libs/telegram/board_card.py:110`
`bootstrap_board(group_id, board_name) -> int` — Rename the built-in General topic to the board name (item 13) and return · `libs/topics/topic_service.py:165`
`bot_name() -> str` · `libs/templates/bot_description.py:10`
`business_today() -> date` — Today's date in the business timezone (Asia/Tashkent). · `libs/core/timezone.py:26`
`calendar_cancel_label() -> str` · `libs/templates/flows.py:52`
`cancel_pending(tid) -> None` — Cancel a trainee's in-flight runner task (its send() finally reaps the proc). · `libs/llm/engine/claude_runner.py:77`
`card_button_rows(toggle, topic, place) -> list[list[InlineKeyboardButton]]` — The doctor card's row assembly: the pinned topic card shows the [toggle] · `libs/telegram/board_card.py:92`
`category_by_hash(content_hash) -> FileCategory | None` — The newest NON-unclassified label of the same bytes (1d Task 18 · `libs/files/repo.py:79`
`check_digit(field) -> str` · `libs/core/mrz.py:44`
`claim(file_id) -> DocumentFacts | None` — The prefetched facts, or None when there is nothing to claim (the · `libs/vision/prefetch.py:98`
`collapse_dialog(bot, chat_id, dialog_msg_ids, last_bot_msg_id, policy) -> None` · `libs/flows/dialog_collapse.py:35`
`commit(key, n) -> None` — Drop the first `n` consumed lines (peek-then-commit durability). · `libs/flows/topic_turns.py:254`
`compacting_message() -> str` · `libs/templates/claude_banners.py:124`
`contains_cyrillic(text) -> bool` — True when any character belongs to the Cyrillic script. · `libs/core/uzbek_latin.py:94`
`current_lang() -> Lang` — The current UI language, narrowed to the supported set ``{ru, uz}``. · `libs/core/i18n.py:30`
`cut_at_own_batch(lines) -> tuple[TopicLine, ...]` — Trim a peeked batch so an `own_batch` line is answered ALONE (C22). · `libs/flows/topic_turns.py:172`
`date_picker() -> str` — Universal date-picker title — `«Выбери дату»` / `«Sanani tanlang»`. · `libs/templates/flows.py:37`
`deactivated() -> str` · `libs/templates/manager_access.py:19`
`detect_lang(code) -> Lang` — Resolve a Telegram ``language_code`` to a supported UI language. · `libs/core/i18n.py:16`
`display_age(contact, today) -> int | None` — Age from date_of_birth when present (Tashkent business day), else the · `libs/models/age.py:24`
`emit(record) -> None` · `libs/telegram/telegram_error_handler.py:25`
`ensure_personal_topic(group_id, key, name, icon_custom_emoji_id) -> int` · `libs/topics/topic_service.py:190`
`escalate(source, cause, line) -> None` · `libs/vision/escalation.py:35`
`extract_montage(in_path, frames, timeout_s) -> Path` — Run ffmpeg off the loop → ONE montage JPEG in /tmp. Raise VideoExtractError · `libs/vision/frames.py:80`
`feed_input(deps, prompt, tool_context, log_extra) -> None` — in_dialog → normalizing, then fire_and_forget_stream(_turn_task). The · `libs/flows/brain_dialog.py:390`
`fetch_bytes(file_id) -> bytes | None` — The file's raw bytes, or None when they cannot be had. · `libs/telegram/file_send.py:147`
`fire_and_forget_stream(coro, tid, name) -> None` · `libs/llm/engine/claude_runner.py:64`
`first_page_jpeg(data) -> bytes | None` — The PDF's first page as JPEG bytes, or None when it cannot be drawn. · `libs/files/pdf_preview.py:38`
`flash_press_toast(cb, callback_answer, data) -> None` — Answer a ✅ press NOW with the brain's pre-composed `[[TOAST:]]` text. · `libs/flows/press_toast.py:43`
`flood_wait(seconds) -> str` · `libs/templates/topic_group.py:56`
`flush_pending_on_startup() -> None` — Re-run every topic that still has buffered lines after a restart (D2). · `libs/flows/topic_turns.py:372`
`forget_thread(group_id, key) -> None` — Clear the Redis thread cache for a key (after a delete / sweep). · `libs/topics/topic_service.py:335`
`gs_uris_chunk(after_id, limit) -> list[tuple[int, str]]` — Keyset page of (id, gs_uri) for the orphan sweep's DB set. · `libs/files/repo.py:131`
`guard_uzbek_latin(text, log_fields) -> str` — Latinize an Uzbek line on its way to storage or to a person, and SAY so. · `libs/core/uzbek_latin.py:141`
`health() -> dict[str, str]` · `libs/api/routes/health.py:8`
`heartbeat_at() -> datetime | None` — The last committed-turn time, or None (never a turn / key aged out). · `libs/flows/topic_turns.py:235`
`hooks() -> dict[HookEvent, list[HookMatcher]]` — The value for `ClaudeProcessManager(hooks=...)`. · `libs/llm/hooks/claim_guard.py:553`
`input_media_for(kind, file_id, caption) -> MediaUnion` — One album item by its snapshot kind (photo/video/document 3-way) — one · `libs/telegram/media_albums.py:40`
`jump_link(group_id, thread_id) -> str` — Deep link into a private-supergroup topic (members only). · `libs/telegram/board_card.py:44`
`kill_conversation(conversation_key) -> None` — Kill every token of one conversation — what [Прочитано] does. · `libs/files/link_tokens.py:98`
`lang_preserved() -> AsyncIterator[None]` — Restore the ambient UI language after a cross-surface call. · `libs/core/i18n.py:102`
`latinize_uzbek(text) -> str` — Replace every Cyrillic character with its Uzbek-Latin form. · `libs/core/uzbek_latin.py:117`
`leave_claude_surface(tid, managers, operator_id, after, capture_outcome) -> None` — Unified catch-all cleanup (design §4.1/§2.3): cancel the in-flight runner · `libs/llm/engine/claude_runner.py:294`
`lift_pending_confirm_keyboards(proposals, sender, chat_id, thread_id) -> None` — F2-53 §4 first half: a new batch is being judged — lift every pending · `libs/flows/group_confirm.py:255`
`llm_processing_toast() -> str` · `libs/templates/flows.py:76`
`log_claude_error(classified, event, fields) -> None` — ONE choke point for Claude-error logging (design §2.5): always · `libs/templates/claude_banners.py:49`
`manager_msg_ids_since(chat_id, thread_id, since) -> list[int]` — The thread's MANAGER_MSG message ids newer than `since` (None = all · `libs/flows/delivered_refs.py:167`
`md_to_telegram_html(text, quote) -> str` — Escape `text`, then convert the **bold** / *italic* / `code` subset, · `libs/telegram/markdown_html.py:57`
`members(lab_id) -> list[RosterMember]` — Everyone who belongs, for `sync_group_members` to compare against. · `libs/rooms/roster.py:98`
`mime_of(file_id) -> str | None` — The mime recorded at capture time, or None when the file has no row. · `libs/telegram/file_send.py:143`
`move_to_trash_on_conn(conn, contact_id, reason, by) -> None` · `libs/repositories/protocols.py:93`
`mrz_candidate_line(fields) -> str | None` — The RAW MRZ data line a read produced, whatever length it came out at. · `libs/core/passport_dates.py:88`
`normalize_phone(raw) -> str` — Strip spaces, dashes and the leading ``+`` → digit-only storage/lookup form. · `libs/core/phone.py:42`
`only_operator_presses() -> str` — queue §12 (4)/(5): the arrival pair is the LABORANT's press alone. · `libs/templates/topic_group.py:32`
`outdated_toast() -> str` — Any press on a SUPERSEDED message (f8a §4.4) — owner's exact wording · `libs/templates/observer.py:23`
`overdue(now) -> list[OverdueTopic]` · `libs/topics/topic_service.py:139`
`owner_tab_unavailable_popup() -> str` · `libs/templates/main_keyboard.py:113`
`partition_for_albums(files) -> list[list[FilePair]]` — Split into Telegram-legal albums: photos+videos group together, · `libs/telegram/media_albums.py:50`
`party_for_surface(surface) -> str` — Default §4.20 party for an autominted dialog. A frame passes an · `libs/llm/capture/model.py:69`
`passport_date_checks(fields, today) -> PassportDateChecks | None` — Ready-made date facts for a passport read. MRZ dates win over printed · `libs/core/passport_dates.py:62`
`peek(key, limit) -> tuple[TopicLine, ...]` — The first `limit` buffered lines, oldest first — WITHOUT removing them. · `libs/flows/topic_turns.py:247`
`period_picker_title() -> str` · `libs/templates/report_picker.py:24`
`pick_least_recently_assigned(seats) -> ManagerSeat | None` — Pick the seat assigned an ad lead least recently. · `libs/ad_intake/round_robin.py:12`
`pin_chat_message(chat_id, message_id, disable_notification) -> None` · `libs/telegram/group_sender.py:380`
`press_owner_toast(name) -> str` — Wrong-presser toast on ✅/✏️/◀ (f8a §4.1 R2) — shown ONLY to registry · `libs/templates/observer.py:15`
`primary_phone(phones) -> str` · `libs/models/contact_phone.py:25`
`process_selection(query, data) -> tuple[bool, datetime | None]` · `libs/telegram/calendar.py:271`
`push(key, line) -> int` — Append a line (RPUSH), refresh the TTL, return the new queue length. · `libs/flows/topic_turns.py:240`
`qa_unavailable_popup() -> str` · `libs/templates/main_keyboard.py:109`
`queue_key_for(key) -> str` — The Redis LIST key holding a topic's buffered lines. Paired with · `libs/flows/topic_turns.py:207`
`rebuild_from_files(group_id, thread_id, files) -> None` — Re-post each file by `file_id`. A stale id → a · `libs/topics/topic_service.py:264`
`recompute(telegram_id) -> bool` · `libs/repositories/protocols.py:154`
`remove_contact_from_all_batches(redis, contact_id) -> int` — Strip `contact_id` from every trainee's persisted batch. · `libs/repositories/batch_cleanup.py:43`
`render_translated(text, source) -> Callable[[RoomLanguage], Awaitable[str]]` — A `BotText.render` for words that exist in ONE language only. · `libs/rooms/mirror.py:260`
`report_window(kind) -> tuple[date, date]` — Inclusive (start, end) for a fixed window, in Tashkent business time. · `libs/reporting/report_window.py:30`
`restore_pending_confirm_keyboards(proposals, sender, chat_id, thread_id, log_extra) -> int` — F2-53 §4 second half: the re-judged turn changed nothing (SILENT / a · `libs/flows/group_confirm.py:313`
`return_to_queue_fields_on_conn(conn, contact_id, status, available_from) -> None` · `libs/repositories/protocols.py:113`
`reupload_once(limit) -> int` · `libs/files/reconcile.py:70`
`route_vision_read(mime, category, surface) -> VisionRoute` · `libs/vision/route.py:79`
`rows_for_room(room_id, after_id, limit) -> list[FeedRow]` — One room's lines in order — keyset paged, never OFFSET. · `libs/rooms/feed.py:191`
`scan_pending() -> list[TopicKey]` — Every topic key with a non-empty queue (startup recovery). · `libs/flows/topic_turns.py:271`
`schedule_delete(bot, chat_id, message_ids, delay) -> None` — Schedule message deletion after delay. Fire-and-forget safe. · `libs/telegram/schedule_delete.py:32`
`scrub_marker_fragments(text, log_extra) -> str` — Engine-wide safety net (ф5а carried finding 1): after the well-formed · `libs/flows/brain_markers.py:181`
`serve_file(token, request, links, bot, settings) -> Response` — Serve one linked file, or 404 — expired and never-existed look alike. · `libs/api/routes/files.py:59`
`shutdown() -> None` — Cancel every timer/worker/exclusive task (queued lines survive in · `libs/flows/topic_turns.py:385`
`size(key) -> int` — How many lines are currently buffered for the topic. · `libs/flows/topic_turns.py:259`
`slot() -> asyncio.Semaphore` — The bounded semaphore to hold for one CLI call: · `libs/llm/engine/claude_pool.py:30`
`spawn_service_delete(bot, chat_id, message_id, content_type) -> None` — F2-61: delete a service plaque NOW — supervised fire-and-forget. Races are · `libs/telegram/service_messages.py:89`
`staged_args(tool) -> dict[str, Any] | None` — THIS turn's latest staged args for `tool`, or None. A seatbelt that · `libs/llm/mcp/registry.py:120`
`static_prompt(getter) -> AsyncStrGetter` — Adapt a sync no-arg bilingual template method to `AsyncStrGetter`. · `libs/templates/flows.py:152`
`strip_leading_question_icon(body, log_extra) -> str` — Drop a leading ❓ from a reply body (and say so in the log). · `libs/flows/brain_markers.py:235`
`styled_button(text, callback_data, url, style) -> InlineKeyboardButton` · `libs/telegram/colored_button.py:26`
`tag_for(role, language) -> str | None` — The word to stamp on this person in this room, or None for no tag. · `libs/rooms/tags.py:45`
`text_input() -> str` — Universal text-input prompt — `«Введите текст…»` / `«Matn kiriting…»`. · `libs/templates/flows.py:29`
`to_bytes() -> bytes` · `libs/reporting/workbook.py:199`
`touch_heartbeat() -> None` — Stamp the last-committed-turn heartbeat (Tashkent ISO) — the watchman · `libs/flows/topic_turns.py:230`
`translation_in_progress() -> str` · `libs/templates/content_filter.py:39`
`try_open(meta, register) -> DialogHandle | None` — open() that DEGRADES to None on a DB failure — the answer path must · `libs/llm/capture/recorder.py:182`
`twin_of(room_id, message_id) -> FeedRow | None` — The copy of this line in the OTHER room — both directions. · `libs/rooms/feed.py:140`
`unmapped_cyrillic(text) -> str` — The Cyrillic characters this guard would DROP rather than transliterate. · `libs/core/uzbek_latin.py:99`
`unreadable(cause, raw) -> DocumentFacts` — The ONE unreadable constructor (owner proposal #4 — was 10 · `libs/llm/engine/document_reader.py:74`
`unuploaded(older_than_minutes, limit) -> list[FileRecord]` — Rows whose GCS upload failed (gs_uri IS NULL) and are old enough · `libs/files/repo.py:112`
`upload_bytes_as_photo(bot, chat_id, data, filename) -> str | None` — Turn raw image bytes into a PHOTO file_id, leaving no trace. · `libs/telegram/file_send.py:310`
`usage_to_cost(usage, model) -> CostBreakdown` — cost = (prompt-cached)*in + cached*cache + (candidates+thoughts)*out, · `libs/llm/gemini/cost.py:27`
`use_menu_buttons() -> str` · `libs/templates/content_filter.py:17`
`validate_window(start, end) -> None` — Guard a free-text (Claude-parsed) window. Raises ValueError on a · `libs/reporting/report_window.py:52`
`vision_semaphore_for(surface) -> asyncio.Semaphore` — The read/classify crane for a surface: lab-operator reads run 10-wide, · `libs/vision/gemini_reader.py:56`
`with_dots(text, tick) -> str` — Walking-dots suffix: `.` → `..` → `...` cycling with the tick counter. · `libs/templates/waiting_phrases.py:52`
`working_hours_elapsed(since, now) -> timedelta` — The wall time between `since` and `now` that fell inside the daily · `libs/flows/topic_turns.py:67`
`write_confirmed_fate(proposals, row, presser_id, actor_role, effect_event_id) -> bool` — The shared CONFIRMED / EDITED_CONFIRMED fate write (post-work dedup — · `libs/flows/observer_proposals.py:895`
`you() -> str` — How the manager's own lines are signed — «— Ты: …». · `libs/templates/thread_speech.py:18`

## types
`AdDedupMatch` — An existing live contact found by phone at submit time. · `libs/ad_intake/models.py:19`
`AdIntakeRepo` · `libs/ad_intake/protocols.py:12`
`AdPoolSourcesReader` — BatchService — which ad sources this manager's pool flags cover (AD4). · `libs/repositories/protocols.py:31`
`AssistantTool` — A thin tool wrapper (umbrella design): name + description + JSON input · `libs/llm/mcp/registry.py:202`
`AuthorKind` — Who wrote a feed row: a person, a mirrored copy, or the bot's own line. · `libs/rooms/models.py:30`
`BareFileJob` — One inbound bare file's identity — the seam's whole input. · `libs/files/bare_capture.py:35`
`BatchInfo` — The conductor's per-batch context handed to the runner. · `libs/flows/topic_turns.py:188`
`BlobStore` · `libs/storage/blob.py:9`
`BloodType` — Blood type values stored in contacts. · `libs/models/enums.py:98`
`BotDescriptionTemplates` — Texts for set_my_description — whole bot, not domain-specific. · `libs/templates/bot_description.py:6`
`BotText` — A line the BOT wrote that every room has to be able to read (C6). · `libs/rooms/mirror.py:97`
`BrainTurnDeps` · `libs/flows/brain_dialog.py:155`
`CalendarAct` · `libs/telegram/calendar.py:32`
`CallBotConfig` — Call-bot domain settings (env prefix: CALL__). · `libs/core/config.py:18`
`CandidateCoverageCheck` — `search_identity` returned N candidates — every one must be COVERED by · `libs/llm/hooks/claim_guard.py:143`
`CaptureResult` — `capture_and_classify`'s labelled return (post-work type-design review #4) · `libs/files/capture.py:40`
`Channel` · `libs/ad_intake/channel.py:13`
`City` — Uzbekistan regions stored in contacts. DB stores Russian values. · `libs/models/enums.py:112`
`ClarifyPayload` — The CLARIFY (question) row payload (f8b §4.7). · `libs/flows/observer_proposals.py:220`
`ClaudeBannerTemplates` · `libs/templates/claude_banners.py:56`
`ClaudePool` — A named concurrency pool. `name` is a log field + DI key discriminator; · `libs/llm/engine/claude_pool.py:22`
`CollapsePolicy` — The two project-owned seams (design §4.1 seam 5): how the fresh anchor · `libs/flows/dialog_collapse.py:25`
`Contact` · `libs/models/contact.py:10`
`ContactArchiveWriter` — ArchiveService — atomic event + status='archived' + move-to-trash write. · `libs/repositories/protocols.py:83`
`ContactByIdReader` — Dialog getters — fetch single contact by ID. · `libs/repositories/protocols.py:50`
`ContactInProgramWriter` — FinaleService — atomic event + status='in_program' write. · `libs/repositories/protocols.py:64`
`ContactPhone` · `libs/models/contact_phone.py:11`
`ContactPhoneReader` — Webapp form — read phones for a contact. · `libs/repositories/protocols.py:57`
`ContactReturnToQueueWriter` — ReturnToQueueService — reset contact ownership for callback flow. · `libs/repositories/protocols.py:103`
`ContactStatus` — Contact distribution status. · `libs/models/enums.py:131`
`ContentFilterTemplates` — Texts for `libs/middleware/dialog/content_filter.py::ContentFilterMiddleware`. · `libs/templates/content_filter.py:8`
`ContentRule` — Rule for an FSM state. `allowed` is checked against `event.content_type`. · `libs/middleware/dialog/content_filter.py:24`
`CostBreakdown` · `libs/llm/gemini/cost.py:14`
`DatePickerConfig` · `libs/flows/date_picker.py:66`
`DecisionPayload` — The VERDICT / REPEAT_ENTRY / PROGRAM_SWITCH row payload (f8b §4.7). · `libs/flows/observer_proposals.py:210`
`DeliveredKind` — What the delivered message was — the reply-resolution dispatch key. · `libs/flows/delivered_refs.py:29`
`DeliveredRef` — One delivered_refs row (jsonb `ref` already decoded by the codec). · `libs/flows/delivered_refs.py:37`
`DesignatedPresser` — The single finger a proposal's buttons wait for (f8a §4.1): the case duty · `libs/flows/observer_proposals.py:252`
`DialogMeta` — Everything the recorder needs to open (find-or-create) one dialog. · `libs/llm/capture/model.py:75`
`DialogOutcome` — A dialog's terminal verdict (`abandoned` is DERIVED, never written). · `libs/llm/capture/model.py:38`
`DialogTarget` · `libs/flows/brain_dialog.py:104`
`Disposition` — Disposition after a call — trainee's assessment of the contact. · `libs/models/enums.py:144`
`DocType` — The canonical vision vocabulary — ONE home (lab-one Clarify C5). · `libs/vision/prompt.py:87`
`DoctorOperatorPool` — The doctor-operator pool (ф5). Own semaphore so a doctor's interrogation · `libs/llm/engine/claude_pool.py:54`
`DocumentFacts` · `libs/llm/engine/document_reader.py:63`
`ExcuseClaim` — A fabricated unavailability EXCUSE (F2-22): the reply blames a tool · `libs/llm/hooks/claim_guard.py:73`
`FateHookSeams` — The runner's per-raise customization of the shared fate hook (f8a/f8b): · `libs/flows/fate_seams.py:25`
`FeedKind` — What a feed row records. · `libs/rooms/models.py:21`
`FeedRow` — One line of a room's history. `id` is 0 until the row is appended. · `libs/rooms/feed.py:49`
`FileCategory` — What a captured file IS. Stored as text in call_bot.files.category. In · `libs/models/enums.py:81`
`FileRecord` · `libs/files/model.py:15`
`FileRef` · `libs/topics/topic_service.py:118`
`FileRef` — A vision handle for one captured file (NOT the DB row — that is · `libs/vision/reader.py:24`
`FileSendApi` — The bot-shaped transport subset this module drives — satisfied by · `libs/telegram/file_send.py:79`
`FileSource` — Which surface an inbound file arrived through. Stored as text in · `libs/models/enums.py:71`
`FlowPrompts` — Bilingual prompt strings for text-input + date-picker flows. · `libs/templates/flows.py:21`
`FlowStepAction` · `libs/flows/text_input_llm.py:50`
`GeminiConfig` — Review-tuned generation knobs. 3.1 Pro defaults to thinking 'low'; · `libs/llm/gemini/config.py:34`
`GroupApi` — The bot-shaped transport subset TopicService drives. Satisfied by BOTH · `libs/topics/topic_service.py:50`
`InfraErrorCause` — WHY a vision read infra-failed (1d §D-4.14). None on the facts = · `libs/vision/errors.py:21`
`IntakeOutcome` — Result of a submit: what happened + which manager to name (if any). · `libs/ad_intake/models.py:31`
`LabBindingConfig` — Lab INFRA settings (env prefix: LAB__). Lab IDENTITY (id/name/group/ · `libs/core/config.py:33`
`LabOperatorPool` — The lab-operator pool (Sonnet 5). MUST be a different semaphore than LabPool: · `libs/llm/engine/claude_pool.py:48`
`LabPool` — The read_file / document-reader spawn pool (Sonnet 5 vision). Distinct DI key · `libs/llm/engine/claude_pool.py:43`
`LinkTarget` — What a link token resolves to. · `libs/files/link_tokens.py:41`
`LlmProvider` — Which LLM vendor served a call. Stored as text in call_bot.llm_usage. · `libs/models/enums.py:50`
`LlmPurpose` — Why an LLM call was made. Stored as text in call_bot.llm_usage.purpose. · `libs/models/enums.py:57`
`Manager` — Frozen Pydantic model for a manager record. · `libs/models/manager.py:10`
`ManagerAccessTemplates` — Texts for the ManagerAccessMiddleware (libs/middleware/feature). · `libs/templates/manager_access.py:8`
`ManagerAuthChecker` — Access middleware — check if user is registered manager. · `libs/repositories/protocols.py:17`
`ManagerListReader` — Manager list read access (retained for future admin surface). · `libs/repositories/protocols.py:42`
`ManagerRole` — Manager roles — stored as text in public.managers. · `libs/models/enums.py:12`
`ManagerRoleReader` — BatchService — get active managers for position calc. · `libs/repositories/protocols.py:24`
`ManagerSeat` — A round-robin candidate: who, what name, last ad-lead assignment. · `libs/ad_intake/models.py:10`
`MediaAttachment` — One in-memory file handed DIRECTLY to the model as a streaming-input · `libs/llm/engine/claude_process_manager.py:95`
`MirrorMessage` — One human message, flattened to primitives (`handlers.md` §3). · `libs/rooms/mirror.py:73`
`MirrorReaction` — One reaction, flattened. An EMPTY `emoji` is a removal, which is exactly · `libs/rooms/mirror.py:125`
`MrzChecksPayload` — The `mrz_checks` block of the tool payload (fix-3 Post-work: a typo in · `libs/llm/mcp/tools/read_file.py:66`
`MrzVerdict` · `libs/core/mrz.py:17`
`ObserverProposalKind` — What the observer proposed — the fate table's analytics key. · `libs/flows/observer_proposals.py:59`
`ObserverSeam` — The GROUP-observer bundle (f8b design §4.7): the engine consumes · `libs/flows/brain_dialog.py:127`
`ObserverTemplates` — Observer proposal display strings (RU/UZ pairs). · `libs/templates/observer.py:11`
`ObzvonGateReader` — Obzvon discipline gate — implemented in potential/, consumed by call_bot. · `libs/repositories/protocols.py:143`
`OverdueTopic` · `libs/topics/topic_service.py:125`
`OverdueTopicSource` — The DB-fallback sweep source (design §3.4). LAB1 supplies the asyncpg · `libs/topics/topic_service.py:134`
`OwnerKind` — Which surface a room belongs to. Stored as text, read as this. · `libs/rooms/models.py:14`
`ParsedPhone` — A valid number in one of the 8 supported countries, split for the form. · `libs/core/phone.py:27`
`ParsedReply` — The turn's whole-line markers, parsed BEFORE any display concern. · `libs/flows/brain_markers.py:146`
`PassportDateChecks` · `libs/core/passport_dates.py:54`
`PendingGlanceFile` — One glance-forked file waiting on the topic FSM (f8c row 27) — the 4-key · `libs/flows/observer_proposals.py:108`
`PhotoLookSource` — What a surface must know about a stored file to give it the photo look: · `libs/telegram/file_send.py:134`
`PipelineEntryWriter` — call_bot pipeline entry — write the potential-domain · `libs/repositories/protocols.py:123`
`PipelineTrashReason` — Why Потенциальные moved a girl to trash. · `libs/models/trash_reasons.py:20`
`PreconfirmConfig` · `libs/flows/preconfirm.py:84`
`PressClass` — A relay's press class (f8a §4.1): a plain Q&A the AUTHOR confirms travels · `libs/flows/observer_proposals.py:91`
`PresserCriterion` — Why a row's designated presser was chosen — the analytics key for the · `libs/flows/observer_proposals.py:100`
`PriceRow` — USD per 1M tokens. Named fields (not a bare 3-tuple) so adding a model · `libs/llm/gemini/config.py:11`
`ProposalConfidence` — Confident raise (3 buttons) vs unsure raise (edit+cancel only). · `libs/flows/observer_proposals.py:74`
`ProposalFate` — Terminal outcomes; NULL in the DB = still pending. · `libs/flows/observer_proposals.py:81`
`ProposalPressSide` — The ✅ press path (press handlers, RelayExecutor) — ✏️/◀ retired in · `libs/flows/observer_protocols.py:64`
`ProposalRaiseSide` — The raise path (fate hook, propose_relay, the group runners). · `libs/flows/observer_protocols.py:30`
`ProposalRow` — One observer_proposals row (jsonb fields already decoded by the codec). · `libs/flows/observer_proposals.py:264`
`ProposalStateReader` — The STATE composers (dialog_service, lab runner). · `libs/flows/observer_protocols.py:109`
`ProposalSweepSide` — The scheduled_jobs sweeps. · `libs/flows/observer_protocols.py:134`
`QaSurface` · `libs/models/qa_surface.py:14`
`RelayOutPayload` — The RELAY_OUT row payload (f8b §4.7): typed at the repo boundary so an · `libs/flows/observer_proposals.py:191`
`ReplyPosted` — What one posted brain reply looked like — handed to `on_reply_posted` · `libs/flows/brain_dialog.py:113`
`ReportFile` — A built .xlsx ready to send as a Telegram document. · `libs/models/report_file.py:11`
`ReportFileBuilder` · `libs/reporting/builder.py:17`
`ReportTemplates` · `libs/templates/report.py:12`
`RoomRef` — The three facts a caller needs to speak into a room. · `libs/rooms/models.py:38`
`RoomRow` — One `call_bot.rooms` row. · `libs/rooms/models.py:47`
`RoomSurface` — Where one send lives in one room. The mirror needs only the thread. · `libs/rooms/mirror.py:52`
`RoomTranslator` — What the mirror needs to speak a line into the other room. · `libs/rooms/translator.py:48`
`RosterMember` — One person who belongs in a lab's rooms. · `libs/rooms/roster.py:69`
`RouteRule` — WHICH precedence rule fired — logged so any read is reconstructable. · `libs/vision/route.py:59`
`SaveContext` — Data passed to preconfirm SAVE handler (archive/return flows). · `libs/flows/text_input_llm.py:60`
`ScheduledJob` · `libs/scheduler/scheduler.py:24`
`SelfReportCheck` — The brain's own `[[SELF: …]]` facts vs what its reply actually did. · `libs/llm/hooks/claim_guard.py:84`
`SendOpts` — How the message carrying the file is decorated — one value the photo and · `libs/telegram/file_send.py:152`
`SendSurfaces` — The per-(send, room) surface rows — a PORT, so `libs` never imports `apps`. · `libs/rooms/mirror.py:61`
`SessionRoute` — How a `run_once` turn is placed — beyond the bare `chat_id` (ф5а). · `libs/llm/engine/claude_runner.py:124`
`SheetSpec` · `libs/reporting/workbook.py:88`
`SpeakerRole` — Who wrote a relayed/prefixed line, as brains and the speech composer read · `libs/models/enums.py:21`
`StagingStore` — Where a tool parks a VALIDATED but uncommitted action until the ✅ press · `libs/llm/mcp/registry.py:106`
`StepValue` — Validator result: parsed value when `ok`, else bilingual error text. · `libs/flows/text_step.py:36`
`StreamEvent` · `libs/llm/engine/claude_process_manager.py:89`
`Suggestion` · `libs/flows/preconfirm.py:53`
`Surface` — Which BRAIN is running. The MCP gate's second axis (design §5) and the · `libs/models/enums.py:36`
`SurfaceConfig` · `libs/llm/engine/normalizer_surface.py:37`
`TextInputLLMConfig` — Phase S12 — slimmed-down config (no confirm/manual/manual_confirm). · `libs/flows/text_input_llm.py:99`
`TextStep` — One validated text-input step. · `libs/flows/text_step.py:44`
`ThreadSpeech` — Strings the thread MESSAGE itself renders (the buttons live per-app). · `libs/templates/thread_speech.py:14`
`ToolClaim` — One 'said it did X' claim and the tool calls that prove X happened. · `libs/llm/hooks/claim_guard.py:63`
`ToolContext` — Per-request identity handed to a tool at call time. Carries everything a · `libs/llm/mcp/registry.py:127`
`ToolResult` — The MCP content dict a tool returns. `content` is the SDK text-block list; · `libs/llm/mcp/registry.py:30`
`ToolSignals` — Mutable side-channel carrying CODE-set delivery-truth signals from a tool · `libs/llm/mcp/registry.py:53`
`TopicGroupTemplates` · `libs/templates/topic_group.py:16`
`TopicKey` — A group topic: (chat, thread). The General thread has no id → slot 0. · `libs/flows/topic_turns.py:117`
`TopicLine` — One buffered human line, JSON-round-tripped through the Redis LIST. · `libs/flows/topic_turns.py:129`
`TriggerSpan` — The INPUT-line message-id span a raise was triggered by (f8b §4.7) — · `libs/flows/observer_proposals.py:158`
`TurnActor` — Who produced a turn: a human party, the brain, or code. · `libs/llm/capture/model.py:49`
`TurnKind` — What one recorded turn is (§4.20 v1 kinds; reserved kinds arrive later). · `libs/llm/capture/model.py:28`
`TurnOutcome` — What one batch turn did — the runner's verdict to the conductor. · `libs/flows/topic_turns.py:99`
`TurnRow` — One turn's insertable columns — the repo arg-bundle for insert_turn. · `libs/llm/capture/model.py:17`
`UnseenLabCounts` · `libs/repositories/unseen_lab_messages.py:68`
`VisionErrorSource` — WHICH eye/stage failed — the throttle-key namespace (`vision:err:{source}:…`). · `libs/vision/errors.py:13`
`VisionReader` — Reads one file into `DocumentFacts`. Adapters: Gemini (primary) / Claude · `libs/vision/reader.py:43`
`VisionRoute` · `libs/vision/route.py:69`
`WorkingDay` — Named hours (post-work review: the bare 2-tuple read as magic numbers). · `libs/flows/topic_turns.py:57`

## errors
`AccessDeniedError` — Caller does not have permission to access the requested contact. · `libs/core/errors.py:36`
`BaseAppError` — Base exception for all application errors. · `libs/core/errors.py:4`
`ClassifiedError` — Result of classifying a Claude-process error. Every category routes to · `libs/templates/claude_banners.py:25`
`ContactNotFoundError` — Contact not found in database. · `libs/core/errors.py:28`
`InfraError` — External service failure — handler should reply, then raise or notify. · `libs/core/errors.py:16`
`PhoneFormError` — Why a typed number was refused — maps to a distinct bilingual message. · `libs/core/phone.py:20`
`ReportBuildError` — Building a report file failed (DB read or workbook render). Generic across · `libs/core/errors.py:20`
`UserError` — User mistake — handler should reply and return. · `libs/core/errors.py:12`
`VideoExtractError` — ffmpeg failed (timeout / non-zero exit / empty output). Parked for retry. · `libs/vision/frames.py:33`

## services
`AdIntakeRepository` · `libs/ad_intake/repo.py:24`
`AudioTranscriber` — The DI bundle over `transcribe_audio` (client + model + recorder). · `libs/vision/transcribe.py:88`
`BehaviourLogMiddleware` — Central raw capture: button_pressed / message_received / popup_shown. · `libs/middleware/dispatcher/behaviour_log.py:44`
`BrainDialogsRepo` — asyncpg writes for brain_dialogs (+turns); raises — the recorder swallows. · `libs/llm/capture/repo.py:29`
`CachedManagerLookup` — Resolve a manager by telegram_id with a 60s positive+negative cache. · `libs/telegram/manager_lookup.py:22`
`ClaimGuard` — Builds the SDK hook pair enforcing claim ↔ tool-call consistency. · `libs/llm/hooks/claim_guard.py:517`
`ClaudeProcessManager` · `libs/llm/engine/claude_process_manager.py:228`
`ClaudeVisionReader` · `libs/vision/claude_reader.py:83`
`ContentFilterMiddleware` — Block message-events whose content type is not allowed for the current FSM state. · `libs/middleware/dialog/content_filter.py:38`
`DeliveredRefsRepo` — asyncpg persistence for the deliveries map; raises — callers degrade. · `libs/flows/delivered_refs.py:64`
`DialogHandle` — One open dialog: assigns seq synchronously and enqueues every DB write. · `libs/llm/capture/recorder.py:39`
`DialogRecorder` — The ONE writer of brain_dialogs: opens handles + owns the drop-on-fail policy. · `libs/llm/capture/recorder.py:131`
`DocumentReaderService` — The ONE shared vision service (unchanged external contract). Holds BOTH · `libs/llm/engine/document_reader.py:155`
`FSMMessageTracker` — FSM-backed implementation of both bulk and named message tracking. · `libs/telegram/message_tracker.py:17`
`FileCaptureService` · `libs/files/capture.py:89`
`FileClassifier` · `libs/vision/classifier.py:45`
`FilesRepository` · `libs/files/repo.py:24`
`GcsReconciler` · `libs/files/reconcile.py:54`
`GcsStore` · `libs/storage/gcs.py:28`
`GeminiTranslator` — The DI bundle over `translate_line` (client + model + recorder). · `libs/rooms/translator.py:140`
`GeminiVisionReader` · `libs/vision/gemini_reader.py:122`
`GroupSender` · `libs/telegram/group_sender.py:81`
`IntakeService` · `libs/ad_intake/service.py:31`
`LangMiddleware` — Set i18n language ContextVar from user's Telegram language_code. · `libs/middleware/dispatcher/lang.py:15`
`LinkTokenService` — Mint, resolve and mass-kill the thread's temporary file links. · `libs/files/link_tokens.py:49`
`LlmUsageRecorder` · `libs/llm/usage.py:19`
`LoggingContextMiddleware` — Bind user_id, update_type and a per-update flow_run_id on every update. · `libs/middleware/dispatcher/logging_context.py:19`
`ManagerAccessMiddleware` — Private chat access guard with one-time denial reply. · `libs/middleware/feature/manager_access.py:34`
`NotManagerFilter` — Pass ONLY for users who are NOT registered managers (public surface). · `libs/telegram/filters.py:35`
`ObserverProposalsRepo` — asyncpg persistence for proposal fates; raises — callers own degrade. · `libs/flows/observer_proposals.py:352`
`PgUnseenLabCounts` · `libs/repositories/unseen_lab_messages.py:73`
`PrivateChatFilter` — Pass events only when they originate from a 1-on-1 private chat. · `libs/telegram/filters.py:15`
`RedisSessionStore` · `libs/llm/engine/redis_session_store.py:35`
`ReportWorkbook` · `libs/reporting/workbook.py:107`
`RoomFeed` — Reads and appends room history. One table, no caching. · `libs/rooms/feed.py:86`
`RoomMirror` — Carries messages, edits and reactions from one room into its twin. · `libs/rooms/mirror.py:135`
`RoomRoster` — Who may be in a lab's rooms, and as what. · `libs/rooms/roster.py:77`
`RoomsRepository` — Reads and writes rooms. No caching: the registry is read at startup. · `libs/rooms/repo.py:12`
`Settings` — Application settings loaded from environment variables. · `libs/core/config.py:55`
`StyledCalendar` · `libs/telegram/calendar.py:108`
`TelegramErrorHandler` — Sends ERROR/CRITICAL logs to a Telegram forum topic via Bot. · `libs/telegram/telegram_error_handler.py:12`
`TelegramErrorMiddleware` — Global middleware: Telegram API errors + unhandled exception logging. · `libs/middleware/dispatcher/error_handler.py:19`
`TelegramTransientRetryMiddleware` — Session-level transient retry for idempotent Telegram calls. · `libs/telegram/transient_retry.py:81`
`ThrottleMiddleware` — Block duplicate callback_query from same user+data within TTL. · `libs/middleware/dispatcher/throttle.py:19`
`TopicGroupGuard` · `libs/middleware/feature/topic_group_guard.py:63`
`TopicService` · `libs/topics/topic_service.py:149`
`TopicTurnConductor` — Process-local debounce timers + per-topic FIFO workers over the queue. · `libs/flows/topic_turns.py:303`
`TopicTurnQueue` — Redis ops for the topic engine — the durable, restart-safe line buffer · `libs/flows/topic_turns.py:221`
`VisionEscalator` · `libs/vision/escalation.py:29`
`VisionPrefetchService` — One APP-scope registry of in-flight/finished reads, keyed by file_id. · `libs/vision/prefetch.py:55`

## constants
`AD_ASSIGN_ADVISORY_LOCK_KEY = 778866001` · `libs/core/constants.py:11`
`AD_SOURCES = frozenset({TELEGRAM_AD})` · `libs/core/ad_sources.py:14`
`ALBUM_MAX = 10` · `libs/flows/brain_reply_send.py:50`
`ALL_TAB_LABELS = OBZVON_LABELS | POTENTIAL_LABELS | QA_LABELS` · `libs/templates/main_keyboard.py:38`
`BATCH_SIZE = 10` · `libs/core/constants.py:7`
`CAPTION_MAX = 1024` · `libs/flows/brain_reply_send.py:47`
`CONFIRM_SENTINEL = '[[CONFIRM]]'` · `libs/flows/brain_markers.py:26`
`DEDUP_CACHE_MAX = 512` · `libs/telegram/group_sender.py:65`
`DEFAULT_CONCURRENCY = 2` · `libs/llm/engine/claude_pool.py:19`
`DEFAULT_POOL = ClaudePool('default', asyncio.Semaphore(DEFAULT_CONCURRENCY)…` · `libs/llm/engine/claude_pool.py:40`
`DELETABLE_SERVICE_TYPES = SERVICE_CONTENT_TYPES - UNDELETABLE_SERVICE_TYPES - KEPT_SER…` · `libs/telegram/service_messages.py:79`
`DENY_ALL_FS = (*DENY_WRITE_EXEC, 'Read')` · `libs/llm/engine/claude_process_manager.py:86`
`DENY_WRITE_EXEC = ('Edit', 'Write', 'Bash', 'NotebookEdit')` · `libs/llm/engine/claude_process_manager.py:85`
`DOWNLOAD_RETRY_ATTEMPTS = 3` · `libs/telegram/download.py:31`
`DOWNLOAD_RETRY_TIMEOUT_S = 10.0` · `libs/telegram/download.py:32`
`DOWNLOAD_TIMEOUT_LONG_S = 180` · `libs/telegram/download.py:39`
`DRAIN_TIMEOUT_S = 5.0` · `libs/telegram/group_sender.py:59`
`FACTS_PREFIX = '[[FACTS:'` · `libs/flows/brain_markers.py:42`
`FFMPEG_TIMEOUT_S = 60` · `libs/vision/frames.py:27`
`FILE_MARKER_PREFIX = '[file'` · `libs/files/markers.py:15`
`FRAME_COUNT = 6` · `libs/vision/frames.py:22`
`GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(2)` · `libs/vision/gemini_reader.py:45`
`GENERAL_THREAD_ID = 1` · `libs/topics/topic_service.py:41`
`HALVED_DRAIN_WINDOW_S = 60.0` · `libs/telegram/group_sender.py:57`
`KEPT_SERVICE_TYPES = frozenset({ContentType.FORUM_TOPIC_EDITED})` · `libs/telegram/service_messages.py:77`
`KEYBOARD_KINDS = _DECISION_HOOK_KINDS | {ObserverProposalKind.RELAY_OUT}` · `libs/flows/observer_proposals.py:673`
`KYIV = ZoneInfo('Europe/Kyiv')` · `libs/core/timezone.py:12`
`LAB_GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(30)` · `libs/vision/gemini_reader.py:53`
`LAB_PERCEPTION_PROMPT = 'You are a reading eye for a laboratory. Transcribe EXACTLY …` · `libs/vision/prompt.py:118`
`LAB_PREFETCH_CONCURRENCY = 30` · `libs/vision/prefetch.py:43`
`LARGE_RETRY_AFTER_S = 10` · `libs/telegram/group_sender.py:56`
`LOCKED_TABS = frozenset({'potential', 'qa'})` · `libs/templates/main_keyboard.py:42`
`MARKER_LINE_RE = re.compile('^\\[\\[[A-Z][A-Z0-9_]*(?::|\\]\\])')` · `libs/flows/brain_markers.py:143`
`MAX_ACTIONS_PER_MINUTE = 18` · `libs/telegram/group_sender.py:51`
`MAX_BATCH_LINES = 20` · `libs/flows/topic_turns.py:43`
`MAX_BATCH_WAIT_S = 15.0` · `libs/flows/topic_turns.py:42`
`MAX_FRAME_WIDTH = 1024` · `libs/vision/frames.py:26`
`MAX_REBUILD_STREAK = 2` · `libs/flows/topic_turns.py:44`
`MODEL_OPUS = 'opus'` · `libs/llm/engine/claude_process_manager.py:78`
`MODEL_SONNET = 'sonnet'` · `libs/llm/engine/claude_process_manager.py:77`
`NEUTRAL_VISION_PROMPT = 'You are a document-reading eye. Transcribe EXACTLY what is …` · `libs/vision/prompt.py:22`
`NO_SEAMS = FateHookSeams()` · `libs/flows/fate_seams.py:62`
`OBZVON_LABELS = frozenset({_OBZVON_RU, _OBZVON_UZ})` · `libs/templates/main_keyboard.py:35`
`PACING_WINDOW_S = 60.0` · `libs/telegram/group_sender.py:52`
`PASSPORT_FIELDS = ('surname', 'given_name', 'patronymic', 'dob', 'passport_no'…` · `libs/vision/prompt.py:40`
`PERCEPTION_PROMPT_IMAGE = 'You are a reading eye. Transcribe EXACTLY what is on the at…` · `libs/vision/prompt.py:50`
`PERCEPTION_PROMPT_VIDEO = 'You are a watching eye. Describe EXACTLY what happens in th…` · `libs/vision/prompt.py:74`
`PHONE_GUARD_LOCK_NS = 778866002` · `libs/core/constants.py:16`
`PHOTO_PREFIX = '[[PHOTO:'` · `libs/flows/brain_markers.py:43`
`POOL_FLAG_SOURCES = MappingProxyType({'receives_ad_leads': frozenset({TELEGRAM_A…` · `libs/ad_intake/pool_flags.py:17`
`POTENTIAL_LABELS = frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})` · `libs/templates/main_keyboard.py:36`
`PRICING = {'gemini-3.1-pro-preview': PriceRow(input=2.0, output=12.0, …` · `libs/llm/gemini/config.py:25`
`PROGRAM_EMOJI = {'surrogate': '🤰', 'surrogate_donor': '👑', 'donor': '👶'}` · `libs/telegram/board_card.py:37`
`PROGRAM_TOPIC_ICON = {'surrogate': '5386609083400856174', 'surrogate_donor': '535…` · `libs/telegram/board_card.py:28`
`QA_LABELS = frozenset({_QA_RU, _QA_UZ})` · `libs/templates/main_keyboard.py:37`
`QUEUE_DEPTH_WARN = 20` · `libs/telegram/group_sender.py:58`
`QUEUE_TTL_S = 604800` · `libs/flows/topic_turns.py:46`
`QUIET_WINDOW_S = 3.0` · `libs/flows/topic_turns.py:41`
`REBUILD_LINE = 'REBUILD: your previous reply was NOT delivered — new lines …` · `libs/flows/topic_turns.py:93`
`REPLY_PREFIX = '[[REPLY:'` · `libs/flows/brain_markers.py:48`
`REPO_ROOT = Path(__file__).resolve().parents[2]` · `libs/core/config.py:15`
`RETRYABLE_API_METHODS = frozenset({'editMessageText', 'editMessageCaption', 'editMes…` · `libs/telegram/transient_retry.py:49`
`RETRY_ATTEMPTS = 3` · `libs/telegram/transient_retry.py:66`
`REVIEW_SEMAPHORE = asyncio.Semaphore(2)` · `libs/llm/gemini/client.py:23`
`ROOM_BOT_ADMIN_RIGHTS = ChatAdministratorRights(is_anonymous=False, can_manage_chat=…` · `libs/telegram/room_permissions.py:50`
`ROOM_MEMBER_PERMISSIONS = ChatPermissions(can_send_messages=True, can_send_audios=True…` · `libs/telegram/room_permissions.py:24`
`ROOM_TAGS = {'uz': {SpeakerRole.LAB_OPERATOR: 'laborant', SpeakerRole.MA…` · `libs/rooms/tags.py:27`
`SAFETY_TTL_SECONDS = 7 * 24 * 3600` · `libs/files/link_tokens.py:28`
`SAME_MESSAGE_EDIT_SPACING_S = 1.1` · `libs/telegram/group_sender.py:54`
`SELF_PREFIX = '[[SELF:'` · `libs/flows/brain_markers.py:58`
`SERVICE_CONTENT_TYPES = frozenset({ContentType.FORUM_TOPIC_CREATED, ContentType.FORU…` · `libs/telegram/service_messages.py:31`
`SILENT_PREFIX = '[[SILENT:'` · `libs/flows/brain_markers.py:44`
`SPEAKER_ICONS = MappingProxyType({SpeakerRole.MANAGER: '👩\u200d💼', SpeakerRo…` · `libs/telegram/speech.py:18`
`STATE_LABEL_OPEN_QUESTIONS = 'open questions:'` · `libs/flows/observer_proposals.py:55`
`STATE_LABEL_PENDING = 'pending proposal:'` · `libs/flows/observer_proposals.py:54`
`STATE_LABEL_RECENT_RELAYS = 'recent relays:'` · `libs/flows/observer_proposals.py:56`
`SUPERGROUP_OFFSET = 10 ** 12` · `libs/telegram/board_card.py:21`
`SUPPORTED_COUNTRIES = frozenset({'UZ', 'KZ', 'UA', 'MD', 'RU', 'TR', 'KG', 'GE'})` · `libs/core/phone.py:12`
`SUPPORTED_COUNTRY_FLAGS = '🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬 🇬🇪'` · `libs/core/phone.py:17`
`SURFACES = {}` · `libs/llm/engine/normalizer_surface.py:77`
`TAG_MAX_LENGTH = 16` · `libs/rooms/tags.py:22`
`TASHKENT = ZoneInfo('Asia/Tashkent')` · `libs/core/timezone.py:13`
`TELEGRAM_AD = 'telegram_ad'` · `libs/core/ad_sources.py:12`
`TELEGRAM_ICON = '📣'` · `libs/templates/channel_icons.py:11`
`TIMEOUT_S = 10.0` · `libs/telegram/transient_retry.py:70`
`TITLE_MAX = 128` · `libs/telegram/board_card.py:22`
`TOAST_PREFIX = '[[TOAST:'` · `libs/flows/brain_markers.py:32`
`TOAST_SUFFIX = ']]'` · `libs/flows/brain_markers.py:33`
`TURN_ERROR_SUBTYPES = frozenset({'error_max_turns'})` · `libs/llm/engine/claude_process_manager.py:68`
`TURN_HEARTBEAT_KEY = 'observer:last_turn_done'` · `libs/flows/topic_turns.py:53`
`UNDELETABLE_SERVICE_TYPES = frozenset({ContentType.FORUM_TOPIC_CREATED, ContentType.GROU…` · `libs/telegram/service_messages.py:61`
`UNREADABLE = 'unreadable'` · `libs/llm/engine/document_reader.py:47`
`USE_INDEPENDENT_CHAT_PERMISSIONS = True` · `libs/telegram/room_permissions.py:22`
`VOICE_TRANSCRIPT_PREFIX = '[voice transcript]'` · `libs/vision/transcribe.py:30`
`VOICE_TRANSCRIPT_UNAVAILABLE = '[voice transcript unavailable]'` · `libs/vision/transcribe.py:31`
`WAIT_INITIAL_S = 0.5` · `libs/telegram/transient_retry.py:67`
`WAIT_JITTER_S = 0.5` · `libs/telegram/transient_retry.py:69`
`WAIT_MAX_S = 2.0` · `libs/telegram/transient_retry.py:68`
`WHATSAPP_ICON = '💬'` · `libs/templates/channel_icons.py:12`
`WINDOW_KINDS = ('today', 'yesterday', 'last_7d', 'last_14d', 'this_month', …` · `libs/reporting/report_window.py:17`
`WORKING_DAY = WorkingDay(start_hour=9, end_hour=21)` · `libs/flows/topic_turns.py:64`
