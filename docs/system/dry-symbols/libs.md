# dry symbols — libs — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 222bb14b · symbols 351 · documented 174 · undocumented 177 -->

## append
`append(key, entries) -> None` · `libs/llm/engine/redis_session_store.py:52`
`append_dialog_msgs(state, msg_ids) -> None` — Track BOT messages for the eventual collapse; the LAST bot message is · `libs/flows/brain_dialog.py:213`

## build
`build_assistant_server(ctx) -> tuple[McpSdkServerConfig | None, list[str]]` — Return (server config or None, allowed tool names) for `ctx`. None when · `libs/llm/mcp/server.py:30`
`build_calendar(lang) -> StyledCalendar` — Build StyledCalendar with bilingual month/weekday names. · `libs/flows/date_picker.py:90`
`build_date_context(cb, state, entity_id_key) -> tuple[int, int, int]` — Public helper: consumer's day-select / CANCEL handler reads context. · `libs/flows/date_picker.py:95`
`build_document_reader_config(brain_dir, lab_pool) -> SurfaceConfig` — The one shared vision adapter's surface (design §3/§4): the read_file · `libs/llm/engine/normalizer_surface.py:73`
`build_ffmpeg_args(in_path, out_path, frames, max_width) -> list[str]` — The injection-safe ffmpeg arg list for ONE montage JPEG. Pure. · `libs/vision/frames.py:41`
`build_gemini_client(settings) -> genai.Client` — Build a headless Vertex client (service-account ADC). Fail-fast with a · `libs/llm/gemini/client.py:35`
`build_lab_operator_config(brain_dir, operator_pool, common_paths) -> SurfaceConfig` — The lab-operator surface (design §1.2). Sonnet 5 text-reasoning (fix-2b · `libs/llm/engine/normalizer_surface.py:91`
`build_normalizer_config(surface, brain_dir, claude_pool, common) -> SurfaceConfig` — The manager's normalizer surface (foundation §4/§5). Sonnet 5 text · `libs/llm/engine/normalizer_surface.py:114`
`build_period_keyboard() -> InlineKeyboardMarkup` · `libs/templates/report_picker.py:53`
`build_suggestion_context(cb, state, callback_data, entity_id_key) -> tuple[SaveContext, Suggestion] | None` — Public helper: consumer's PICK handler uses this to unpack suggestion. · `libs/flows/preconfirm.py:110`
`build_tab_row(active_tab, blocked_tabs, potential_badge) -> list[InlineKeyboardButton]` — Three coloured buttons: [📞] [💎] [❓]. · `libs/templates/main_keyboard.py:56`

## clear
`clear(telegram_id) -> None` — Boundary cleanup (design §2.3): pointer + every transcript key of the · `libs/llm/engine/redis_session_store.py:96`
`clear_all(bot, chat_id) -> int` — Delete all tracked messages and clear the list. Returns count. · `libs/telegram/message_tracker.py:50`
`clear_memory(telegram_id) -> None` — Boundary deletion (design §2.3): transcript keys + session pointer. · `libs/llm/engine/claude_process_manager.py:219`
`clear_registry() -> None` — Test-only: reset the module-level registry between tests. · `libs/llm/mcp/registry.py:145`

## create
`create_ad_contact_on_conn(conn, name, age, source, assigned_to, has_uz_phone) -> int` · `libs/ad_intake/repo.py:124`
`create_date_picker_router(config) -> Router` — Build the Router with the FSM entry handler ONLY. · `libs/flows/date_picker.py:115`
`create_forum_topic(chat_id, name, icon_color, icon_custom_emoji_id) -> ForumTopic` · `libs/telegram/group_sender.py:290`
`create_preconfirm_router(config) -> Router` · `libs/flows/preconfirm.py:156`
`create_scheduler() -> AsyncIOScheduler` · `libs/scheduler/scheduler.py:39`
`create_text_input_llm_router(config) -> Router` — Build the Router for one TextInputWithLLMFlow instance. · `libs/flows/text_input_llm.py:139`

## delete
`delete(key) -> None` · `libs/llm/engine/redis_session_store.py:81`
`delete_forum_topic(chat_id, message_thread_id) -> None` · `libs/telegram/group_sender.py:330`
`delete_key(key, generation) -> bool` · `libs/storage/gcs.py:59`
`delete_messages_chunked(bot, chat_id, message_ids) -> None` · `libs/telegram/delete_messages.py:22`
`delete_named(name, bot, chat_id) -> None` — Delete a named message and clear its key. · `libs/telegram/message_tracker.py:82`
`delete_topic(group_id, thread_id) -> bool` — True = deleted (or already gone) + caller may clear the mark. · `libs/topics/topic_service.py:230`

## discover
`discover_providers(package_path, package_name) -> list[Provider]` — Auto-discover Provider subclasses from all modules in a package. · `libs/core/discovery.py:87`
`discover_routers(package_path, package_name, priority, container, content_mw) -> list[Router]` — Auto-discover routers from feature subpackages. · `libs/core/discovery.py:22`

## drain
`drain_pending_calendar_edits() -> None` · `libs/telegram/calendar.py:99`
`drain_pending_classifications() -> None` — Test/shutdown helper (testing.md §21 drain discipline). · `libs/files/capture.py:72`
`drain_pending_streams() -> None` · `libs/llm/engine/claude_runner.py:74`

## edit
`edit_forum_topic(chat_id, message_thread_id, name, icon_custom_emoji_id) -> None` · `libs/telegram/group_sender.py:309`
`edit_general_forum_topic(chat_id, name) -> None` · `libs/telegram/group_sender.py:347`
`edit_keyboard(bot, chat_id, message_id, reply_markup) -> None` — Edit only the keyboard without touching message text. · `libs/telegram/edit_message.py:72`
`edit_message(bot, chat_id, message_id, text, reply_markup, parse_mode) -> None` — Edit an existing bot message. Log+return on recoverable errors. · `libs/telegram/edit_message.py:24`
`edit_message_caption(chat_id, message_id, caption, parse_mode, reply_markup) -> None` · `libs/telegram/group_sender.py:234`
`edit_message_reply_markup(chat_id, message_id, reply_markup) -> None` · `libs/telegram/group_sender.py:258`
`edit_message_text(chat_id, message_id, text, parse_mode, reply_markup) -> None` · `libs/telegram/group_sender.py:210`

## find
`find_live_contact_by_phone_on_conn(conn, phone) -> AdDedupMatch | None` · `libs/ad_intake/repo.py:45`
`find_trashed_contact_by_phone_on_conn(conn, phone) -> int | None` · `libs/ad_intake/repo.py:67`

## format
`format_anketa_block(title, name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> str` — Title + phone block + label-per-line anketa. Used by BOTH cards. · `libs/templates/anketa_block.py:45`
`format_bmi_line(height_cm, weight_kg) -> str` — Standalone `📊 ИМТ: X` line. Suffix ⬆️/⬇️ only when out of [18, 33]. · `libs/templates/anketa_block.py:26`
`format_day_month(d, today) -> str` · `libs/core/date_format.py:79`
`format_day_month_short(d, today) -> str` · `libs/core/date_format.py:89`
`format_phone_block(phones) -> str` — Build the card phone block, or "" when there are no phones. · `libs/templates/phone_block.py:101`
`format_phone_markers(phone, show_star) -> str` — Clickable channel markers for one phone: ⭐ (primary) 💬 (wa.me) 📣 (t.me). · `libs/templates/phone_block.py:70`

## get
`get(telegram_id, container) -> Manager | None` — Return the manager (or None) for ``telegram_id``; cache the result. · `libs/telegram/manager_lookup.py:30`
`get_ad_receiver_seats_on_conn(conn, pool_flag_column, recency_source) -> list[ManagerSeat]` · `libs/ad_intake/repo.py:85`
`get_launch_phrase() -> str` — Phase-1 animation text (design §2.7): honest «starting up» until the SDK · `libs/templates/waiting_phrases.py:46`
`get_named(name) -> int | None` — Get a named message ID, or None if not stored. · `libs/telegram/message_tracker.py:77`
`get_pointer(telegram_id) -> str | None` · `libs/llm/engine/redis_session_store.py:89`
`get_random_phrase() -> str` · `libs/templates/waiting_phrases.py:41`
`get_settings() -> Settings` — Cached settings singleton. Call get_settings.cache_clear() in tests. · `libs/core/config.py:151`

## is
`is_ad_source(source) -> bool` — True when ``source`` is one of the curated ad origins. · `libs/core/ad_sources.py:17`
`is_thread_gone(exc) -> bool` — Shared thread-gone matcher — TopicService internals + the lab deliver · `libs/topics/topic_service.py:142`

## now
`now_kyiv() -> datetime` — Current time in Europe/Kyiv (UTC+2 winter / UTC+3 summer). Unitalk API only. · `libs/core/timezone.py:16`
`now_tashkent() -> datetime` — Current time in Asia/Tashkent (UTC+5, no DST). · `libs/core/timezone.py:21`

## parse
`parse_document_reply(text) -> DocumentFacts` · `libs/llm/engine/document_reader.py:118`
`parse_phone_for_form(raw) -> ParsedPhone | PhoneFormError` — Parse a manager-typed phone into (country, local digits). · `libs/core/phone.py:86`
`parse_uz_phone(raw) -> str | None` — Return E.164 (``+998…``) for any *dialable* Uzbek number, else ``None``. · `libs/core/phone.py:61`

## read
`read(ref, prompt, telegram_id, contact_id, surface) -> DocumentFacts` · `libs/vision/claude_reader.py:88`
`read(ref, prompt, telegram_id, contact_id, surface) -> DocumentFacts` · `libs/vision/gemini_reader.py:98`
`read(telegram_id, prompt, file_id, surface) -> DocumentFacts` · `libs/llm/engine/document_reader.py:177`

## register
`register(scheduler, jobs) -> None` · `libs/scheduler/scheduler.py:45`
`register(state, rule) -> None` — Register a content rule for an FSM state. · `libs/middleware/dialog/content_filter.py:57`
`register_content_rules(content_mw) -> None` — Register the BrainDialogSG ContentRules (1d Task 15 / Gemini F4). · `libs/flows/brain_dialog.py:159`
`register_redis_hook_globally(dp, storage) -> None` — Redis flush on startup/shutdown, preserving menu and session keys. · `libs/dev/redis_hooks.py:62`
`register_surface(cfg) -> None` · `libs/llm/engine/normalizer_surface.py:63`
`register_text_step(router, step, anchor, on_done, on_anchor_lost) -> None` — Register the message handler for one `TextStep` on `router`. · `libs/flows/text_step.py:68`
`register_tool(tool) -> None` · `libs/llm/mcp/registry.py:127`

## send
`send(telegram_id, question, remember, on_init, tool_context, media) -> AsyncGenerator[StreamEvent]` · `libs/llm/engine/claude_process_manager.py:332`
`send_and_track(bot, chat_id, text, message_thread_id, kwargs) -> int` — Send a message and track its ID. Returns message_id. · `libs/telegram/message_tracker.py:34`
`send_document(chat_id, document, message_thread_id, caption, parse_mode) -> Message` · `libs/telegram/group_sender.py:168`
`send_llm_text(bot, chat_id, text, reply_markup, message_thread_id) -> list[Message]` — Send `text` (LLM Markdown) as one or more HTML messages. Returns every · `libs/telegram/llm_message.py:106`
`send_message(chat_id, message_thread_id, text, parse_mode, reply_markup, reply_parameters) -> Message` · `libs/telegram/group_sender.py:122`
`send_photo(chat_id, photo, message_thread_id, caption, parse_mode, reply_markup) -> Message` · `libs/telegram/group_sender.py:145`
`send_video(chat_id, video, message_thread_id, caption, parse_mode) -> Message` · `libs/telegram/group_sender.py:189`

## set
`set_category(file_id, category) -> None` · `libs/files/repo.py:72`
`set_gs_uri(file_id, gs_uri) -> None` · `libs/files/repo.py:129`
`set_pointer(telegram_id, session_id) -> None` · `libs/llm/engine/redis_session_store.py:93`
`set_source_on_conn(conn, contact_id, source) -> None` · `libs/ad_intake/repo.py:193`

## setup
`setup_bot_info(bot, name, description_ru, description_uz, short_description_ru, short_description_uz) -> None` — Set bot name, descriptions per language at startup; remove command menu. · `libs/telegram/bot_info.py:10`
`setup_logging(json_logs, noisy_loggers) -> None` — Configure structlog over stdlib logging. · `libs/core/logging_config.py:69`
`setup_telegram_error_handler(bot, chat_id, topic_id) -> None` — Attach TelegramErrorHandler to root logger. No-op if chat_id=0. · `libs/telegram/telegram_error_handler.py:83`

## split
`split_confirm_sentinel(text) -> tuple[str, bool]` — Strip the sentinel when the LAST non-empty line is exactly the marker. · `libs/flows/brain_dialog.py:95`
`split_facts_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[FACTS: {json}]]` line; return (text, raw json). · `libs/flows/brain_dialog.py:128`
`split_photo_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[PHOTO: <file_id>]]` line; return (text, id). · `libs/flows/brain_dialog.py:135`
`split_toast_line(text) -> tuple[str, str | None]` — Strip the FIRST whole `[[TOAST: …]]` line; return (text, toast|None). · `libs/flows/brain_dialog.py:123`

## stop
`stop() -> None` — Drain up to DRAIN_TIMEOUT_S, then cancel workers + leftover futures. · `libs/telegram/group_sender.py:355`
`stop(telegram_id, reason) -> None` · `libs/llm/engine/claude_process_manager.py:224`
`stop_all() -> None` · `libs/llm/engine/claude_process_manager.py:257`
`stop_background(telegram_id, reason) -> None` · `libs/llm/engine/claude_process_manager.py:247`

## sweep
`sweep(source, now, on_deleted) -> int` — Delete every overdue + deletable topic; clear its thread cache. A · `libs/topics/topic_service.py:295`
`sweep_orphans_once() -> int` · `libs/files/reconcile.py:112`

## tab
`tab_already_active_popup() -> str` · `libs/templates/main_keyboard.py:99`
`tab_blocked_from_card_popup() -> str` · `libs/templates/main_keyboard.py:103`

## track
`track(message_id) -> None` — Add a message ID to the bulk tracked list. · `libs/telegram/message_tracker.py:27`
`track_named(name, message_id) -> None` — Store a message ID under a name and add to bulk list. · `libs/telegram/message_tracker.py:65`

## verify
`verify_mrz(mrz) -> MrzVerdict | None` — Dispatch by shape: 2×44 → TD3, 3×30 → TD1, else None (shape unknown, · `libs/core/mrz.py:83`
`verify_td1(line1, line2) -> MrzVerdict` — Verify the first two lines of a 3×30 TD1 MRZ (line 3 has no digits). · `libs/core/mrz.py:69`
`verify_td3(line2) -> MrzVerdict` — Verify the second (data) line of a 2×44 TD3 MRZ. · `libs/core/mrz.py:57`

## other verbs
`acquire() -> asyncpg.pool.PoolAcquireContext` — Expose pool acquisition so the service owns the submit transaction. · `libs/ad_intake/repo.py:30`
`add_sheet(spec) -> None` · `libs/reporting/workbook.py:114`
`age_from_dob(dob, today) -> int` — Full years elapsed since `dob` on the Tashkent business day. The ONE · `libs/models/age.py:16`
`all_tools() -> tuple[AssistantTool, ...]` — Immutable snapshot of registered tools (registration order). · `libs/llm/mcp/registry.py:140`
`arm_delete_timer(group_id, key, seconds) -> None` — Redis fast-path marker (design §3.4). The sweep is the DB-fallback + · `libs/topics/topic_service.py:290`
`bootstrap_board(group_id, board_name) -> int` — Rename the built-in General topic to the board name (item 13) and return · `libs/topics/topic_service.py:165`
`business_today() -> date` — Today's date in the business timezone (Asia/Tashkent). · `libs/core/timezone.py:26`
`by_telegram_file_id(telegram_file_id) -> FileRecord | None` · `libs/files/repo.py:136`
`cancel_pending(tid) -> None` — Cancel a trainee's in-flight runner task (its send() finally reaps the proc). · `libs/llm/engine/claude_runner.py:67`
`capture(local_path, file_id, source, contact_id, created_by, mime) -> FileRef` · `libs/files/capture.py:95`
`category_by_hash(content_hash) -> FileCategory | None` — The newest NON-unclassified label of the same bytes (1d Task 18 · `libs/files/repo.py:79`
`check_digit(field) -> str` · `libs/core/mrz.py:44`
`classify(gs_uri, mime, contact_id) -> FileCategory` · `libs/vision/classifier.py:55`
`collapse_dialog(bot, chat_id, dialog_msg_ids, last_bot_msg_id, policy) -> None` · `libs/flows/dialog_collapse.py:35`
`confirm_turn(deps, tool_context, outcome_ok, on_success, log_extra) -> None` — ✅: state → committing FIRST (handlers.md §33), send one `CONFIRMED` · `libs/flows/brain_dialog.py:436`
`current_lang() -> Lang` — The current UI language, narrowed to the supported set ``{ru, uz}``. · `libs/core/i18n.py:28`
`detect_lang(code) -> Lang` — Resolve a Telegram ``language_code`` to a supported UI language. · `libs/core/i18n.py:14`
`display_age(contact, today) -> int | None` — Age from date_of_birth when present (Tashkent business day), else the · `libs/models/age.py:24`
`download(gs_uri, dest) -> None` · `libs/storage/gcs.py:73`
`emit(record) -> None` · `libs/telegram/telegram_error_handler.py:25`
`ensure_personal_topic(group_id, key, name, icon_custom_emoji_id) -> int` · `libs/topics/topic_service.py:190`
`escalate(source, cause, line) -> None` · `libs/vision/escalation.py:35`
`extract_montage(in_path, frames, timeout_s) -> Path` — Run ffmpeg off the loop → ONE montage JPEG in /tmp. Raise VideoExtractError · `libs/vision/frames.py:80`
`feed_input(deps, prompt, tool_context, log_extra) -> None` — in_dialog → normalizing, then fire_and_forget_stream(_turn_task). The · `libs/flows/brain_dialog.py:282`
`file_record_from_row(row) -> FileRecord` · `libs/files/model.py:29`
`fire_and_forget_stream(coro, tid, name) -> None` · `libs/llm/engine/claude_runner.py:54`
`flow_prompt_text_input(_telegram_id, _entity_id, _lang) -> str` — Phase S13 sub-scope E — single async prompt for all text-input flows. · `libs/templates/flows.py:121`
`forget_thread(group_id, key) -> None` — Clear the Redis thread cache for a key (after a delete / sweep). · `libs/topics/topic_service.py:335`
`girls_with_unseen(manager_id) -> int` · `libs/repositories/unseen_lab_messages.py:54`
`gs_uris_chunk(after_id, limit) -> list[tuple[int, str]]` — Keyset page of (id, gs_uri) for the orphan sweep's DB set. · `libs/files/repo.py:113`
`has_uz_number(phones) -> bool` — True if any phone in the list is a dialable Uzbek number. · `libs/core/phone.py:120`
`health() -> dict[str, str]` · `libs/api/routes/health.py:8`
`hide_general_forum_topic(chat_id) -> None` · `libs/telegram/group_sender.py:340`
`insert(contact_id, category, telegram_file_id, content_hash, mime, size_bytes, source, created_by, gs_uri) -> FileRecord` · `libs/files/repo.py:30`
`leave_claude_surface(tid, managers, after) -> None` — Unified catch-all cleanup (design §4.1/§2.3): cancel the in-flight runner · `libs/llm/engine/claude_runner.py:217`
`list_keys(prefix) -> list[tuple[str, int]]` · `libs/storage/gcs.py:45`
`load(key) -> list[SessionStoreEntry] | None` · `libs/llm/engine/redis_session_store.py:67`
`lock_ad_assignment_on_conn(conn) -> None` — Serialize the count→assign critical section across concurrent submits. · `libs/ad_intake/repo.py:34`
`log_claude_error(classified, event, fields) -> None` — ONE choke point for Claude-error logging (design §2.5): always · `libs/templates/claude_banners.py:49`
`md_to_telegram_html(text) -> str` — Escape `text`, then convert the **bold** / *italic* / `code` subset, · `libs/telegram/markdown_html.py:57`
`normalize_phone(raw) -> str` — Strip spaces, dashes and the leading ``+`` → digit-only storage/lookup form. · `libs/core/phone.py:42`
`owner_tab_unavailable_popup() -> str` · `libs/templates/main_keyboard.py:111`
`passport_date_checks(fields, today) -> PassportDateChecks | None` — Ready-made date facts for a passport read. MRZ dates win over printed · `libs/core/passport_dates.py:48`
`period_picker_title() -> str` · `libs/templates/report_picker.py:24`
`pick_least_recently_assigned(seats) -> ManagerSeat | None` — Pick the seat assigned an ad lead least recently. · `libs/ad_intake/round_robin.py:12`
`pin_chat_message(chat_id, message_id, disable_notification) -> None` · `libs/telegram/group_sender.py:277`
`primary_phone(phones) -> str` · `libs/models/contact_phone.py:25`
`process_selection(query, data) -> tuple[bool, datetime | None]` · `libs/telegram/calendar.py:271`
`put_file(path, key, mime) -> str` · `libs/storage/gcs.py:35`
`qa_unavailable_popup() -> str` · `libs/templates/main_keyboard.py:107`
`rebuild_from_files(group_id, thread_id, files) -> None` — Re-post each file by `file_id`. A stale id → a · `libs/topics/topic_service.py:264`
`record(provider, surface, contact_id, tokens_in, tokens_out, cost_usd, purpose) -> None` · `libs/llm/usage.py:25`
`refresh_ad_contact_on_conn(conn, contact_id, source, assigned_to) -> None` · `libs/ad_intake/repo.py:166`
`replace_primary_phone_on_conn(conn, contact_id, phone) -> None` · `libs/ad_intake/repo.py:157`
`reply_and_autodelete(message, text, delay) -> None` — Reply with `text`, then schedule deletion of BOTH the reply and the · `libs/telegram/autodelete.py:20`
`report_window(kind) -> tuple[date, date]` — Inclusive (start, end) for a fixed window, in Tashkent business time. · `libs/reporting/report_window.py:30`
`reupload_once(limit) -> int` · `libs/files/reconcile.py:70`
`route_vision_read(mime, category, surface) -> VisionRoute` · `libs/vision/route.py:76`
`run_once(bot, chat_id, process_manager, prompt, remember, tool_context, message_thread_id) -> tuple[str, str | None]` — Run one fresh Claude process behind a placeholder + waiting animation. · `libs/llm/engine/claude_runner.py:114`
`schedule_delete(bot, chat_id, message_ids, delay) -> None` — Schedule message deletion after delay. Fire-and-forget safe. · `libs/telegram/schedule_delete.py:32`
`start_calendar(year, month, extra_rows) -> InlineKeyboardMarkup` · `libs/telegram/calendar.py:119`
`static_prompt(getter) -> AsyncStrGetter` — Adapt a sync no-arg bilingual template method to `AsyncStrGetter`. · `libs/templates/flows.py:136`
`styled_button(text, callback_data, url, style) -> InlineKeyboardButton` · `libs/telegram/colored_button.py:26`
`submit(channel, telegram_id, name, age, phone_e164, has_ad) -> IntakeOutcome` — Create/refresh/keep/skip a contact for this phone in ONE transaction. · `libs/ad_intake/service.py:41`
`surface_config(surface) -> SurfaceConfig` · `libs/llm/engine/normalizer_surface.py:69`
`telegram_webhook(request) -> Response` — Receive Telegram update via webhook, validate secret, feed to Dispatcher. · `libs/api/routes/telegram.py:15`
`to_bytes() -> bytes` · `libs/reporting/workbook.py:199`
`unuploaded(older_than_minutes, limit) -> list[FileRecord]` — Rows whose GCS upload failed (gs_uri IS NULL) and are old enough · `libs/files/repo.py:94`
`usage_to_cost(usage, model) -> CostBreakdown` — cost = (prompt-cached)*in + cached*cache + (candidates+thoughts)*out, · `libs/llm/gemini/cost.py:27`
`validate_window(start, end) -> None` — Guard a free-text (Claude-parsed) window. Raises ValueError on a · `libs/reporting/report_window.py:52`
`with_dots(text, tick) -> str` — Walking-dots suffix: `.` → `..` → `...` cycling with the tick counter. · `libs/templates/waiting_phrases.py:52`

## types
`AdDedupMatch` — An existing live contact found by phone at submit time. · `libs/ad_intake/models.py:19`
`AdIntakeRepo` · `libs/ad_intake/protocols.py:12`
`AdPoolSourcesReader` — BatchService — which ad sources this manager's pool flags cover (AD4). · `libs/repositories/protocols.py:31`
`AssistantTool` — A thin tool wrapper (umbrella design): name + description + JSON input · `libs/llm/mcp/registry.py:108`
`BlobStore` · `libs/storage/blob.py:9`
`BloodType` — Blood type values stored in contacts. · `libs/models/enums.py:72`
`BotDescriptionTemplates` — Texts for set_my_description — whole bot, not domain-specific. · `libs/templates/bot_description.py:6`
`BrainTurnDeps` · `libs/flows/brain_dialog.py:149`
`CalendarAct` · `libs/telegram/calendar.py:32`
`CallBotConfig` — Call-bot domain settings (env prefix: CALL__). · `libs/core/config.py:18`
`Channel` · `libs/ad_intake/channel.py:13`
`City` — Uzbekistan regions stored in contacts. DB stores Russian values. · `libs/models/enums.py:86`
`ClaudeBannerTemplates` · `libs/templates/claude_banners.py:56`
`ClaudePool` — A named concurrency pool. `name` is a log field + DI key discriminator; · `libs/llm/engine/claude_pool.py:22`
`CollapsePolicy` — The two project-owned seams (design §4.1 seam 5): how the fresh anchor · `libs/flows/dialog_collapse.py:25`
`Contact` · `libs/models/contact.py:10`
`ContactArchiveWriter` — ArchiveService — atomic event + status='archived' + move-to-trash write. · `libs/repositories/protocols.py:75`
`ContactByIdReader` — Dialog getters — fetch single contact by ID. · `libs/repositories/protocols.py:50`
`ContactInProgramWriter` — FinaleService — atomic event + status='in_program' write. · `libs/repositories/protocols.py:64`
`ContactPhone` · `libs/models/contact_phone.py:11`
`ContactPhoneReader` — Webapp form — read phones for a contact. · `libs/repositories/protocols.py:57`
`ContactReturnToQueueWriter` — ReturnToQueueService — reset contact ownership for callback flow. · `libs/repositories/protocols.py:95`
`ContactStatus` — Contact distribution status. · `libs/models/enums.py:105`
`ContentFilterTemplates` — Texts for `libs/middleware/dialog/content_filter.py::ContentFilterMiddleware`. · `libs/templates/content_filter.py:8`
`ContentRule` — Rule for an FSM state. `allowed` is checked against `event.content_type`. · `libs/middleware/dialog/content_filter.py:24`
`CostBreakdown` · `libs/llm/gemini/cost.py:14`
`DatePickerConfig` · `libs/flows/date_picker.py:66`
`DialogTarget` · `libs/flows/brain_dialog.py:140`
`Disposition` — Disposition after a call — trainee's assessment of the contact. · `libs/models/enums.py:118`
`DocumentFacts` · `libs/llm/engine/document_reader.py:63`
`FileCategory` — What a captured file IS. Stored as text in call_bot.files.category. In · `libs/models/enums.py:55`
`FileRecord` · `libs/files/model.py:15`
`FileRef` · `libs/topics/topic_service.py:118`
`FileRef` — A vision handle for one captured file (NOT the DB row — that is · `libs/vision/reader.py:22`
`FileSource` — Which surface an inbound file arrived through. Stored as text in · `libs/models/enums.py:45`
`FlowPrompts` — Bilingual prompt strings for text-input + date-picker flows. · `libs/templates/flows.py:21`
`FlowStepAction` · `libs/flows/text_input_llm.py:50`
`GeminiConfig` — Review-tuned generation knobs. 3.1 Pro defaults to thinking 'low'; · `libs/llm/gemini/config.py:34`
`GroupApi` — The bot-shaped transport subset TopicService drives. Satisfied by BOTH · `libs/topics/topic_service.py:50`
`InfraErrorCause` — WHY a vision read infra-failed (1d §D-4.14). None on the facts = · `libs/vision/errors.py:21`
`IntakeOutcome` — Result of a submit: what happened + which manager to name (if any). · `libs/ad_intake/models.py:31`
`LabBindingConfig` — Lab INFRA settings (env prefix: LAB__). Lab IDENTITY (id/name/group/ · `libs/core/config.py:33`
`LabOperatorPool` — The lab-operator pool (Sonnet 5). MUST be a different semaphore than LabPool: · `libs/llm/engine/claude_pool.py:48`
`LabPool` — The read_file / document-reader spawn pool (Sonnet 5 vision). Distinct DI key · `libs/llm/engine/claude_pool.py:43`
`LlmProvider` — Which LLM vendor served a call. Stored as text in call_bot.llm_usage. · `libs/models/enums.py:29`
`LlmPurpose` — Why an LLM call was made. Stored as text in call_bot.llm_usage.purpose. · `libs/models/enums.py:36`
`Manager` — Frozen Pydantic model for a manager record. · `libs/models/manager.py:10`
`ManagerAccessTemplates` — Texts for the ManagerAccessMiddleware (libs/middleware/feature). · `libs/templates/manager_access.py:8`
`ManagerAuthChecker` — Access middleware — check if user is registered manager. · `libs/repositories/protocols.py:17`
`ManagerListReader` — Manager list read access (retained for future admin surface). · `libs/repositories/protocols.py:42`
`ManagerRole` — Manager roles — stored as text in public.managers. · `libs/models/enums.py:6`
`ManagerRoleReader` — BatchService — get active managers for position calc. · `libs/repositories/protocols.py:24`
`ManagerSeat` — A round-robin candidate: who, what name, last ad-lead assignment. · `libs/ad_intake/models.py:10`
`MediaAttachment` — One in-memory file handed DIRECTLY to the model as a streaming-input · `libs/llm/engine/claude_process_manager.py:65`
`MrzVerdict` · `libs/core/mrz.py:17`
`ObzvonGateReader` — Obzvon discipline gate — implemented in potential/, consumed by call_bot. · `libs/repositories/protocols.py:129`
`OverdueTopic` · `libs/topics/topic_service.py:125`
`OverdueTopicSource` — The DB-fallback sweep source (design §3.4). LAB1 supplies the asyncpg · `libs/topics/topic_service.py:134`
`ParsedPhone` — A valid number in one of the 7 supported countries, split for the form. · `libs/core/phone.py:27`
`PassportDateChecks` · `libs/core/passport_dates.py:40`
`PipelineEntryWriter` — call_bot pipeline entry — write the potential-domain · `libs/repositories/protocols.py:109`
`PreconfirmConfig` · `libs/flows/preconfirm.py:84`
`PriceRow` — USD per 1M tokens. Named fields (not a bare 3-tuple) so adding a model · `libs/llm/gemini/config.py:11`
`QaSurface` · `libs/models/qa_surface.py:14`
`ReportFile` — A built .xlsx ready to send as a Telegram document. · `libs/models/report_file.py:11`
`ReportFileBuilder` · `libs/reporting/builder.py:17`
`ReportTemplates` · `libs/templates/report.py:12`
`RouteRule` — WHICH precedence rule fired — logged so any read is reconstructable. · `libs/vision/route.py:56`
`SaveContext` — Data passed to preconfirm SAVE handler (archive/return flows). · `libs/flows/text_input_llm.py:60`
`ScheduledJob` · `libs/scheduler/scheduler.py:24`
`SheetSpec` · `libs/reporting/workbook.py:88`
`StepValue` — Validator result: parsed value when `ok`, else bilingual error text. · `libs/flows/text_step.py:36`
`StreamEvent` · `libs/llm/engine/claude_process_manager.py:59`
`Suggestion` · `libs/flows/preconfirm.py:53`
`Surface` — Which BRAIN is running. The MCP gate's second axis (design §5) and the · `libs/models/enums.py:15`
`SurfaceConfig` · `libs/llm/engine/normalizer_surface.py:30`
`TextInputLLMConfig` — Phase S12 — slimmed-down config (no confirm/manual/manual_confirm). · `libs/flows/text_input_llm.py:99`
`TextStep` — One validated text-input step. · `libs/flows/text_step.py:44`
`ToolContext` — Per-request identity handed to a tool at call time. Carries everything a · `libs/llm/mcp/registry.py:58`
`ToolResult` — The MCP content dict a tool returns. `content` is the SDK text-block list; · `libs/llm/mcp/registry.py:21`
`ToolSignals` — Mutable side-channel carrying CODE-set delivery-truth signals from a tool · `libs/llm/mcp/registry.py:37`
`TopicGroupTemplates` · `libs/templates/topic_group.py:10`
`UnseenLabCounts` · `libs/repositories/unseen_lab_messages.py:43`
`VisionErrorSource` — WHICH eye/stage failed — the throttle-key namespace (`vision:err:{source}:…`). · `libs/vision/errors.py:13`
`VisionReader` — Reads one file into `DocumentFacts`. Adapters: Gemini (primary) / Claude · `libs/vision/reader.py:41`
`VisionRoute` · `libs/vision/route.py:66`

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
`BehaviourLogMiddleware` — Central raw capture: button_pressed / message_received / popup_shown. · `libs/middleware/dispatcher/behaviour_log.py:44`
`CachedManagerLookup` — Resolve a manager by telegram_id with a 60s positive+negative cache. · `libs/telegram/manager_lookup.py:22`
`ClaudeProcessManager` · `libs/llm/engine/claude_process_manager.py:143`
`ClaudeVisionReader` · `libs/vision/claude_reader.py:81`
`ContentFilterMiddleware` — Block message-events whose content type is not allowed for the current FSM state. · `libs/middleware/dialog/content_filter.py:38`
`DocumentReaderService` — The ONE shared vision service (unchanged external contract). Holds BOTH · `libs/llm/engine/document_reader.py:146`
`FSMMessageTracker` — FSM-backed implementation of both bulk and named message tracking. · `libs/telegram/message_tracker.py:17`
`FileCaptureService` · `libs/files/capture.py:78`
`FileClassifier` · `libs/vision/classifier.py:45`
`FilesRepository` · `libs/files/repo.py:24`
`GcsReconciler` · `libs/files/reconcile.py:54`
`GcsStore` · `libs/storage/gcs.py:28`
`GeminiVisionReader` · `libs/vision/gemini_reader.py:88`
`GroupSender` · `libs/telegram/group_sender.py:75`
`IntakeService` · `libs/ad_intake/service.py:30`
`LangMiddleware` — Set i18n language ContextVar from user's Telegram language_code. · `libs/middleware/dispatcher/lang.py:15`
`LlmUsageRecorder` · `libs/llm/usage.py:19`
`LoggingContextMiddleware` — Bind user_id, update_type and a per-update flow_run_id on every update. · `libs/middleware/dispatcher/logging_context.py:14`
`ManagerAccessMiddleware` — Private chat access guard with one-time denial reply. · `libs/middleware/feature/manager_access.py:34`
`NotManagerFilter` — Pass ONLY for users who are NOT registered managers (public surface). · `libs/telegram/filters.py:35`
`PgUnseenLabCounts` · `libs/repositories/unseen_lab_messages.py:48`
`PrivateChatFilter` — Pass events only when they originate from a 1-on-1 private chat. · `libs/telegram/filters.py:15`
`RedisSessionStore` · `libs/llm/engine/redis_session_store.py:35`
`ReportWorkbook` · `libs/reporting/workbook.py:107`
`Settings` — Application settings loaded from environment variables. · `libs/core/config.py:55`
`StyledCalendar` · `libs/telegram/calendar.py:108`
`TelegramErrorHandler` — Sends ERROR/CRITICAL logs to a Telegram forum topic via Bot. · `libs/telegram/telegram_error_handler.py:12`
`TelegramErrorMiddleware` — Global middleware: Telegram API errors + unhandled exception logging. · `libs/middleware/dispatcher/error_handler.py:19`
`ThrottleMiddleware` — Block duplicate callback_query from same user+data within TTL. · `libs/middleware/dispatcher/throttle.py:19`
`TopicGroupGuard` · `libs/middleware/feature/topic_group_guard.py:40`
`TopicService` · `libs/topics/topic_service.py:149`
`VisionEscalator` · `libs/vision/escalation.py:29`

## constants
`AD_ASSIGN_ADVISORY_LOCK_KEY = 778866001` · `libs/core/constants.py:11`
`AD_SOURCES = frozenset({TELEGRAM_AD})` · `libs/core/ad_sources.py:14`
`ALL_TAB_LABELS = OBZVON_LABELS | POTENTIAL_LABELS | QA_LABELS` · `libs/templates/main_keyboard.py:38`
`BATCH_SIZE = 10` · `libs/core/constants.py:7`
`CONFIRM_SENTINEL = '[[CONFIRM]]'` · `libs/flows/brain_dialog.py:56`
`DEDUP_CACHE_MAX = 512` · `libs/telegram/group_sender.py:59`
`DEFAULT_CONCURRENCY = 2` · `libs/llm/engine/claude_pool.py:19`
`DEFAULT_POOL = ClaudePool('default', asyncio.Semaphore(DEFAULT_CONCURRENCY)…` · `libs/llm/engine/claude_pool.py:40`
`DENY_ALL_FS = (*DENY_WRITE_EXEC, 'Read')` · `libs/llm/engine/claude_process_manager.py:56`
`DENY_WRITE_EXEC = ('Edit', 'Write', 'Bash', 'NotebookEdit')` · `libs/llm/engine/claude_process_manager.py:55`
`DRAIN_TIMEOUT_S = 5.0` · `libs/telegram/group_sender.py:53`
`FACTS_PREFIX = '[[FACTS:'` · `libs/flows/brain_dialog.py:68`
`FFMPEG_TIMEOUT_S = 60` · `libs/vision/frames.py:27`
`FRAME_COUNT = 6` · `libs/vision/frames.py:22`
`GEMINI_VISION_SEMAPHORE = asyncio.Semaphore(2)` · `libs/vision/gemini_reader.py:45`
`GENERAL_THREAD_ID = 1` · `libs/topics/topic_service.py:41`
`HALVED_DRAIN_WINDOW_S = 60.0` · `libs/telegram/group_sender.py:51`
`KYIV = ZoneInfo('Europe/Kyiv')` · `libs/core/timezone.py:12`
`LARGE_RETRY_AFTER_S = 10` · `libs/telegram/group_sender.py:50`
`LOCKED_TABS = frozenset({'potential', 'qa'})` · `libs/templates/main_keyboard.py:42`
`MAX_ACTIONS_PER_MINUTE = 18` · `libs/telegram/group_sender.py:45`
`MAX_FRAME_WIDTH = 1024` · `libs/vision/frames.py:26`
`MODEL_OPUS = 'opus'` · `libs/llm/engine/claude_process_manager.py:48`
`MODEL_SONNET = 'sonnet'` · `libs/llm/engine/claude_process_manager.py:47`
`NEUTRAL_VISION_PROMPT = 'You are a document-reading eye. Transcribe EXACTLY what is …` · `libs/vision/prompt.py:14`
`OBZVON_LABELS = frozenset({_OBZVON_RU, _OBZVON_UZ})` · `libs/templates/main_keyboard.py:35`
`PACING_WINDOW_S = 60.0` · `libs/telegram/group_sender.py:46`
`PHOTO_PREFIX = '[[PHOTO:'` · `libs/flows/brain_dialog.py:69`
`POOL_FLAG_SOURCES = MappingProxyType({'receives_ad_leads': frozenset({TELEGRAM_A…` · `libs/ad_intake/pool_flags.py:17`
`POTENTIAL_LABELS = frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})` · `libs/templates/main_keyboard.py:36`
`PRICING = {'gemini-3.1-pro-preview': PriceRow(input=2.0, output=12.0, …` · `libs/llm/gemini/config.py:25`
`QA_LABELS = frozenset({_QA_RU, _QA_UZ})` · `libs/templates/main_keyboard.py:37`
`QUEUE_DEPTH_WARN = 20` · `libs/telegram/group_sender.py:52`
`REPO_ROOT = Path(__file__).resolve().parents[2]` · `libs/core/config.py:15`
`REVIEW_SEMAPHORE = asyncio.Semaphore(2)` · `libs/llm/gemini/client.py:23`
`SAME_MESSAGE_EDIT_SPACING_S = 1.1` · `libs/telegram/group_sender.py:48`
`SERVICE_CONTENT_TYPES = frozenset({ContentType.FORUM_TOPIC_CREATED, ContentType.FORU…` · `libs/telegram/service_messages.py:10`
`SUPPORTED_COUNTRIES = frozenset({'UZ', 'KZ', 'UA', 'MD', 'RU', 'TR', 'KG'})` · `libs/core/phone.py:12`
`SUPPORTED_COUNTRY_FLAGS = '🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬'` · `libs/core/phone.py:17`
`SURFACES = {}` · `libs/llm/engine/normalizer_surface.py:60`
`TASHKENT = ZoneInfo('Asia/Tashkent')` · `libs/core/timezone.py:13`
`TELEGRAM_AD = 'telegram_ad'` · `libs/core/ad_sources.py:12`
`TELEGRAM_ICON = '📣'` · `libs/templates/channel_icons.py:11`
`TOAST_PREFIX = '[[TOAST:'` · `libs/flows/brain_dialog.py:62`
`TOAST_SUFFIX = ']]'` · `libs/flows/brain_dialog.py:63`
`UNREADABLE = 'unreadable'` · `libs/llm/engine/document_reader.py:47`
`WHATSAPP_ICON = '💬'` · `libs/templates/channel_icons.py:12`
`WINDOW_KINDS = ('today', 'yesterday', 'last_7d', 'last_14d', 'this_month', …` · `libs/reporting/report_window.py:17`
