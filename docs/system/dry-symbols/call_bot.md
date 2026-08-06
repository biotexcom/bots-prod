# dry symbols — call_bot — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 6f4a9d7b5 · symbols 379 · documented 237 · undocumented 142 -->

## apply
`apply_disposition(contact_id, disposition, telegram_id, unitalk_state, seconds_talk, cause) -> None` — Apply disposition: trash, pipeline-entry (atomic), or plain status. · `apps/call_bot/services/disposition_service.py:57`
`apply_disposition(contact_id, disposition, telegram_id, unitalk_state, seconds_talk, cause) -> None` · `apps/call_bot/services/protocols.py:84`
`apply_disposition(contact_id, status, disposition, disposition_by, increment_streak, reset_streak) -> int` · `apps/call_bot/repositories/contact_repo.py:255`
`apply_disposition(contact_id, status, disposition, disposition_by, increment_streak, reset_streak) -> int` · `apps/call_bot/repositories/protocols.py:171`
`apply_disposition_on_conn(conn, contact_id, status, disposition, disposition_by, increment_streak, reset_streak) -> int` — `apply_disposition` RPC on a caller-supplied connection. · `apps/call_bot/repositories/contact_repo.py:291`
`apply_disposition_on_conn(conn, contact_id, status, disposition, disposition_by, increment_streak, reset_streak) -> int` · `apps/call_bot/repositories/protocols.py:182`

## archive
`archive_block(description, archived_at, count) -> str` — Header line (with count when >1) + an expandable «date — description». · `apps/call_bot/features/trainee/templates/archive.py:14`
`archive_prefix() -> str` — What an archive entry starts with, before its criterion or reason. · `apps/call_bot/features/trainee/templates/history.py:44`

## assign
`assign_batch(telegram_id, count, after_id) -> list[Contact]` · `apps/call_bot/repositories/contact_repo.py:115`
`assign_batch(telegram_id, count, after_id) -> list[Contact]` · `apps/call_bot/repositories/protocols.py:62`
`assign_priority_batch(telegram_id, count, sources) -> list[Contact]` · `apps/call_bot/repositories/contact_repo.py:138`
`assign_priority_batch(telegram_id, count, sources) -> list[Contact]` · `apps/call_bot/repositories/protocols.py:65`

## batch
`batch_empty() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:22`
`batch_header(count, processed) -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:12`

## btn
`btn_add_contact() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:60`
`btn_back() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:190`
`btn_blocked() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:57`
`btn_busy() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:45`
`btn_call() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:186`
`btn_cancel() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:124`
`btn_confirm_no() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:95`
`btn_confirm_yes() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:87`
`btn_confirm_yes_trash() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:91`
`btn_create_contact() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:128`
`btn_edit() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:198`
`btn_new_batch() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:32`
`btn_no_answer() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:41`
`btn_no_audio() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:35`
`btn_not_exists() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:61`
`btn_not_talked() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:31`
`btn_phone_off() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:49`
`btn_refresh() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:194`
`btn_rejected() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:23`
`btn_thinking() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:19`
`btn_unavailable() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:53`
`btn_wants_program() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:15`
`btn_wrong_gender() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:27`
`btn_wrong_number() -> str` · `apps/call_bot/features/trainee/templates/disposition.py:65`

## build
`build_batch_content(batch, states, webapp_url, fresh_ad_ids, locked) -> tuple[str, InlineKeyboardMarkup]` — Pure: assemble (text, inline_kb) for the batch list. Reused everywhere. · `apps/call_bot/features/trainee/render_batch.py:124`
`build_batch_keyboard(batch, states, webapp_url, fresh_ad_ids, locked) -> InlineKeyboardMarkup` — Build inline keyboard for batch list with colored buttons. · `apps/call_bot/features/trainee/render_batch.py:56`
`build_card_content(data, webapp_url) -> tuple[str, InlineKeyboardMarkup]` — Pure: assemble (full_text, inline_kb) from CardData. · `apps/call_bot/features/trainee/render_card.py:307`
`build_card_keyboard(contact_id, flags, webapp_url) -> InlineKeyboardMarkup` — Build inline keyboard for contact card based on flags. · `apps/call_bot/features/trainee/render_card.py:148`
`build_disposition_keyboard(contact_id, disposition_type) -> InlineKeyboardMarkup` — Build disposition button keyboard (one button per row). · `apps/call_bot/features/trainee/render_card.py:230`
`build_priority_batch(tg, after_id) -> BatchResult` — Two-step build: fresh ad leads first (POOL managers only), keyset-fill. · `apps/call_bot/services/batch_service.py:80`

## calc
`calc_start_position(manager_index, manager_count) -> int` — Calculate starting contact_id for trainee spread. · `apps/call_bot/services/batch_service.py:158`
`calc_start_position(manager_index, manager_count) -> int` · `apps/call_bot/services/protocols.py:66`

## call
`call(telegram_id, contact_id, phone) -> ContactState` — Initiate call. Returns ContactState (CALLING or ERROR). · `apps/call_bot/services/call_service.py:59`
`call(telegram_id, contact_id, phone) -> ContactState` · `apps/call_bot/services/protocols.py:114`
`call_error_generic() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:108`
`call_error_no_sip() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:81`
`call_error_sip_busy() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:88`
`call_error_text(error) -> str` — Map CallError value to display text. · `apps/call_bot/features/trainee/templates/contact_card.py:115`
`call_error_wrong_phone() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:101`
`call_in_progress() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:74`
`call_initiated() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:60`
`call_result_busyout() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:143`
`call_result_dead_number() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:150`
`call_result_nomoney() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:136`
`call_result_not_reached() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:129`
`call_result_reached(seconds_talk) -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:122`
`call_result_text(unitalk_state, seconds_talk, cause) -> str` — Map (state, cause) to result text; state-aware fallback for the rest. · `apps/call_bot/features/trainee/templates/contact_card.py:164`
`call_result_unknown() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:157`

## clear
`clear_batch(telegram_id) -> None` — Clear the `batch` field only. All other session fields are preserved. · `apps/call_bot/repositories/redis_session.py:276`
`clear_calling(telegram_id, contact_id) -> None` — Clear calling state for a contact (cancel/timeout). · `apps/call_bot/repositories/redis_call_state.py:293`
`clear_cleanup_msg_ids(telegram_id) -> None` · `apps/call_bot/repositories/redis_session.py:236`

## contact
`contact_card(name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:30`
`contact_not_found() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:23`

## count
`count_all() -> int` · `apps/call_bot/repositories/contact_repo.py:238`
`count_all() -> int` · `apps/call_bot/repositories/protocols.py:68`

## create
`create_contact(body, user, contact_creator, session, call_state, main_msg, bot, settings) -> dict[str, int]` — Create a new contact assigned to the authenticated trainee. · `apps/call_bot/api/routes/webapp/contact.py:37`
`create_contact(telegram_id, name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> CreateOutcome` — Save the form: adopt the card that owns one of these numbers, or INSERT. · `apps/call_bot/services/manual_add_service.py:125`
`create_contact(telegram_id, name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> CreateOutcome` · `apps/call_bot/services/protocols.py:172`
`create_contact_on_conn(conn, name, telegram_id, city, age, height, weight, children_count, cesarean_count, blood_type, has_uz_phone) -> int` — Create a manually-added candidate inside the caller's transaction. · `apps/call_bot/repositories/contact_repo.py:507`
`create_contact_on_conn(conn, name, telegram_id, city, age, height, weight, children_count, cesarean_count, blood_type, has_uz_phone) -> int` · `apps/call_bot/repositories/protocols.py:256`

## direct
`direct_call(sip, number, meta) -> None` · `apps/call_bot/services/protocols.py:26`
`direct_call(sip, number, meta) -> None` — Initiate a direct call from SIP line to phone number. · `apps/call_bot/services/unitalk_service.py:66`

## drain
`drain_legacy_keyboard_anchor(telegram_id) -> int | None` — One-shot S5b → S5c migration: read old anchor id and delete atomically. · `apps/call_bot/repositories/redis_session.py:253`
`drain_pending_batch_renders() -> None` — Await all pending background batch render tasks. For tests only. · `apps/call_bot/features/trainee/render_batch.py:213`
`drain_pending_potential_tab_renders() -> None` — Await all in-flight потенциальные tab renders. For tests only. · `apps/call_bot/services/tab_render_coordinator.py:78`
`drain_pending_recomputes() -> None` — Await all pending recompute tasks. For tests + E2E teardown. · `apps/call_bot/features/trainee/gate_recompute.py:51`
`drain_pending_renders() -> None` — Await all pending background render tasks. For tests only. · `apps/call_bot/features/trainee/render_card.py:398`
`drain_pending_take_replace() -> None` — Await all pending hand-over tasks. For tests + E2E teardown. · `apps/call_bot/services/take_replace_service.py:159`

## find
`find_live_cards_by_digits(digits) -> list[LiveCardByDigits]` — Every LIVE card owning any of these digit keys, newest card first. · `apps/call_bot/repositories/contact_phone_repo.py:234`
`find_live_cards_by_digits(digits) -> list[LiveCardByDigits]` — Live cards owning any of these digit keys, newest card first. · `apps/call_bot/repositories/protocols.py:103`
`find_live_cards_by_digits_on_conn(conn, digits) -> list[LiveCardByDigits]` — The in-transaction twin — the save-side guard reads through this. · `apps/call_bot/repositories/contact_phone_repo.py:244`
`find_live_cards_by_digits_on_conn(conn, digits) -> list[LiveCardByDigits]` — Live cards owning any of these digit keys, inside the transaction. · `apps/call_bot/repositories/protocols.py:127`
`find_trashed_by_digits_on_conn(conn, digits) -> int | None` — The newest TRASHED contact number owning any of these digit keys. · `apps/call_bot/repositories/contact_phone_repo.py:253`
`find_trashed_by_digits_on_conn(conn, digits) -> int | None` — The newest trashed contact number owning any of these digit keys. · `apps/call_bot/repositories/protocols.py:147`

## fire
`fire_and_forget_batch_render(bot, telegram_id, batch, states, msg_id, webapp_url, fresh_ad_ids, locked) -> None` — Fire render_batch_list as a background task. Safe for fire-and-forget. · `apps/call_bot/features/trainee/render_batch.py:184`
`fire_and_forget_recompute(gate, telegram_id, rerender) -> None` — Recompute the trainee's obzvon lock in the background (never blocks UI). · `apps/call_bot/features/trainee/gate_recompute.py:30`
`fire_and_forget_render(bot, telegram_id, data, webapp_url) -> None` — Fire render_card as a background task. Safe for fire-and-forget. · `apps/call_bot/features/trainee/render_card.py:382`
`fire_and_forget_take_replace(service, previous_holder, contact_id) -> None` — Run the hand-over in the background — the adopter never waits for it. · `apps/call_bot/services/take_replace_service.py:147`

## format
`format_batch_text(batch, states) -> tuple[str, BatchFlags]` — Build batch list header text and flags. · `apps/call_bot/features/trainee/render_batch.py:21`
`format_card_text(contact, call_state, disposition, phones) -> tuple[str, CardFlags]` — Build card text and UI flags from contact + call state. · `apps/call_bot/features/trainee/render_card.py:47`

## get
`get_active_by_role(role) -> list[Manager]` · `apps/call_bot/repositories/manager_repo.py:33`
`get_active_tab(telegram_id) -> ActiveTab | None` · `apps/call_bot/repositories/redis_session.py:135`
`get_active_tab_and_current_contact(telegram_id) -> tuple[ActiveTab | None, int | None]` — Single HMGET used by webhook to decide whether to render. · `apps/call_bot/repositories/redis_session.py:262`
`get_ad_pool_sources(telegram_id) -> frozenset[str]` · `apps/call_bot/repositories/manager_repo.py:58`
`get_adding_contact(telegram_id) -> bool` · `apps/call_bot/repositories/redis_session.py:202`
`get_all() -> list[Manager]` · `apps/call_bot/repositories/manager_repo.py:41`
`get_anchor_msg_id(telegram_id) -> int | None` · `apps/call_bot/repositories/redis_session.py:215`
`get_archive_history_by_contact(contact_id) -> ArchiveHistory | None` — Newest archive record matching this contact's phone(s) + total count. · `apps/call_bot/repositories/contact_phone_repo.py:141`
`get_archive_history_by_contact(contact_id) -> ArchiveHistory | None` · `apps/call_bot/repositories/protocols.py:53`
`get_assigned_contacts(telegram_id) -> list[Contact]` · `apps/call_bot/repositories/contact_repo.py:212`
`get_assigned_contacts(telegram_id) -> list[Contact]` · `apps/call_bot/repositories/protocols.py:89`
`get_assigned_ids(telegram_id) -> list[int]` · `apps/call_bot/repositories/contact_repo.py:203`
`get_assigned_ids(telegram_id) -> list[int]` · `apps/call_bot/repositories/protocols.py:88`
`get_batch(telegram_id) -> list[int] | None` — Get batch of contact IDs from Redis. Returns None if no batch stored. · `apps/call_bot/repositories/redis_session.py:100`
`get_batch(telegram_id, last_contact_id) -> BatchResult` — Atomically assign a batch (ad-priority first). Wraps around at end. · `apps/call_bot/services/batch_service.py:105`
`get_batch(telegram_id, last_contact_id) -> BatchResult` · `apps/call_bot/services/protocols.py:46`
`get_batch_ad_fresh(telegram_id) -> set[int]` · `apps/call_bot/repositories/redis_session.py:114`
`get_batch_states(telegram_id, contact_ids) -> dict[int, ContactState]` — Get call states for multiple contacts in a single hmget call. · `apps/call_bot/repositories/redis_call_state.py:256`
`get_by_contact_id(contact_id) -> list[ContactPhone]` · `apps/call_bot/repositories/contact_phone_repo.py:131`
`get_by_contact_id_on_conn(conn, contact_id) -> list[ContactPhone]` — This card's phones, read inside the caller's transaction (adopt-merge). · `apps/call_bot/repositories/contact_phone_repo.py:293`
`get_by_contact_id_on_conn(conn, contact_id) -> list[ContactPhone]` — This card's existing phones — the left half of the adopt merge. · `apps/call_bot/repositories/protocols.py:153`
`get_by_id(contact_id) -> Contact` · `apps/call_bot/repositories/contact_repo.py:48`
`get_by_id(manager_id) -> Manager | None` · `apps/call_bot/repositories/manager_repo.py:48`
`get_by_id_any(contact_id) -> Contact | None` — Fetch a contact from `contacts` first, fall back to `contacts_trash`. · `apps/call_bot/repositories/contact_repo.py:58`
`get_by_id_any(contact_id) -> Contact | None` · `apps/call_bot/repositories/protocols.py:164`
`get_by_telegram_id(telegram_id) -> Manager | None` · `apps/call_bot/repositories/manager_repo.py:23`
`get_call_history(phone, date_from, date_to) -> list[HistoryCallEntry]` · `apps/call_bot/services/protocols.py:33`
`get_call_history(phone, date_from, date_to) -> list[HistoryCallEntry]` — Fetch call history from Unitalk API. · `apps/call_bot/services/unitalk_service.py:145`
`get_card_data(telegram_id, contact_id) -> CardData` · `apps/call_bot/services/protocols.py:77`
`get_card_data(telegram_id, contact_id) -> CardData` — Fetch contact, call state, msg_id, phones, and archive in parallel. · `apps/call_bot/services/trainee_card_service.py:61`
`get_cleanup_msg_ids(telegram_id) -> list[int]` · `apps/call_bot/repositories/redis_session.py:228`
`get_current_contact_id(telegram_id) -> int | None` · `apps/call_bot/repositories/redis_session.py:179`
`get_for_update_on_conn(conn, contact_id) -> Contact | None` — Lock ONE live card for the rest of the transaction, or None if gone. · `apps/call_bot/repositories/contact_repo.py:561`
`get_for_update_on_conn(conn, contact_id) -> Contact | None` — Lock one live card for the rest of the transaction. · `apps/call_bot/repositories/protocols.py:282`
`get_form(contact_id, telegram_id) -> FormData` — Load contact + phones for the form. Checks access. · `apps/call_bot/services/contact_form_service.py:102`
`get_form(contact_id, telegram_id) -> FormData` · `apps/call_bot/services/protocols.py:137`
`get_form(contact_id, user, form_reader) -> FormData` — Return contact form data for editing. · `apps/call_bot/api/routes/webapp/form.py:42`
`get_id_at_offset(offset) -> int` · `apps/call_bot/repositories/contact_repo.py:245`
`get_id_at_offset(offset) -> int` · `apps/call_bot/repositories/protocols.py:69`
`get_lang(telegram_id) -> str` — `ru` | `uz`; `ru` for a session that predates this field. · `apps/call_bot/repositories/redis_session.py:144`
`get_last_contact_id(telegram_id) -> int | None` — Get last_contact_id for next batch pagination. · `apps/call_bot/repositories/redis_session.py:122`
`get_last_start_msg_id(telegram_id) -> int | None` · `apps/call_bot/repositories/redis_session.py:247`
`get_main_msg_id(telegram_id) -> int | None` · `apps/call_bot/repositories/redis_session.py:160`
`get_page_data(contact_id) -> FormData` — Load contact + phones for page embedding. No access check. · `apps/call_bot/services/contact_form_service.py:111`
`get_page_data(contact_id) -> FormData` · `apps/call_bot/services/protocols.py:144`
`get_phone_history(digits) -> list[HistoryEntry]` — This number's past, oldest first — ONLY what LOCKED §11 admits. · `apps/call_bot/repositories/contact_phone_repo.py:274`
`get_phone_history(digits) -> list[HistoryEntry]` — Admitted past events for these digit keys, oldest first. · `apps/call_bot/repositories/protocols.py:114`
`get_state(telegram_id, contact_id) -> ContactState` — Get complete call state for a contact. · `apps/call_bot/repositories/redis_call_state.py:234`
`get_telegram_user(request) -> TelegramUser` — FastAPI dependency: validate initData from Authorization header. · `apps/call_bot/api/routes/webapp/auth.py:56`
`get_webapp_page(page_reader, contact_id) -> HTMLResponse` — Serve webapp HTML with embedded form data. · `apps/call_bot/api/routes/webapp/page.py:28`

## handle
`handle_call_answer(payload, call_state, renderer) -> Response` — Process CALL_ANSWER event: set answered flag, render card if active. · `apps/call_bot/api/routes/call_answer.py:17`
`handle_call_end(payload, call_state, call_marker, renderer) -> Response` — Process CALL_END event: store result, mark called, render card if active. · `apps/call_bot/api/routes/call_end.py:78`

## has
`has_active_call(telegram_id) -> bool` — Check if trainee has any active call. O(1) via flag key. · `apps/call_bot/repositories/redis_call_state.py:313`
`has_result(telegram_id, contact_id) -> bool` — Check if a result exists for a contact (non-destructive). · `apps/call_bot/repositories/redis_call_state.py:308`

## header
`header() -> str` — The one line outside the accordion. No count — the owner said so. · `apps/call_bot/features/trainee/templates/history.py:39`
`header_answered(seconds_talk) -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:230`
`header_not_reached() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:223`

## load
`load_batch(telegram_id, last_contact_id) -> BatchResult` — Load batch: resume existing or fetch new. Raises BatchExhaustedError. · `apps/call_bot/services/batch_service.py:130`
`load_batch(telegram_id, last_contact_id) -> BatchResult` · `apps/call_bot/services/protocols.py:60`

## mark
`mark_adopted_on_conn(conn, contact_id, telegram_id) -> None` — Hand an existing card to its new owner, exactly like a fresh create. · `apps/call_bot/repositories/contact_repo.py:601`
`mark_adopted_on_conn(conn, contact_id, telegram_id) -> None` — Hand the card to its new owner (status, disposition, call leftovers). · `apps/call_bot/repositories/protocols.py:297`
`mark_archived_on_conn(conn, contact_id) -> None` — Set status='archived' inside an open txn. · `apps/call_bot/repositories/contact_repo.py:407`
`mark_called(contact_id, last_call_status, cause) -> None` · `apps/call_bot/repositories/contact_repo.py:159`
`mark_called(contact_id, last_call_status, cause) -> None` · `apps/call_bot/repositories/protocols.py:76`
`mark_called_batch(updates) -> None` · `apps/call_bot/repositories/contact_repo.py:187`
`mark_called_batch(updates) -> None` · `apps/call_bot/repositories/protocols.py:79`
`mark_in_program_on_conn(conn, contact_id) -> None` — Set status='in_program' + in_program_at=now() inside an open txn. · `apps/call_bot/repositories/contact_repo.py:379`

## move
`move_to_trash(contact_id, trash_reason, trashed_by) -> None` · `apps/call_bot/repositories/contact_repo.py:348`
`move_to_trash(contact_id, trash_reason, trashed_by) -> None` · `apps/call_bot/repositories/protocols.py:194`
`move_to_trash_on_conn(conn, contact_id, reason, by) -> None` — Invoke `call_bot.move_to_trash` RPC on a caller-supplied connection. · `apps/call_bot/repositories/contact_repo.py:435`

## obzvon
`obzvon_blocked_tabs(telegram_id) -> frozenset[ActiveTab]` — Single source of truth for the Обзвон red-block predicate: the 💎/❓ · `apps/call_bot/services/main_message_service.py:298`
`obzvon_list_rerender_target(session, telegram_id) -> int | None` — The trainee's main-message id IFF they are sitting on the obzvon LIST. · `apps/call_bot/services/lock_sweep.py:35`
`obzvon_locked() -> str` — Toast shown when the obzvon is locked by the potential-roster gate. · `apps/call_bot/features/trainee/templates/batch_list.py:46`

## phone
`phone_call_in_progress(manager_name) -> str` — A call is running on her RIGHT NOW — do not touch her. · `apps/call_bot/features/trainee/templates/batch_list.py:85`
`phone_free() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:101`
`phone_in_program() -> str` — She is IN the program — adopting her would silently pull her out. · `apps/call_bot/features/trainee/templates/batch_list.py:96`
`phone_invalid() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:105`
`phone_own() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:78`
`phone_prompt() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:64`
`phone_taken(manager_name) -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:71`
`phone_unsupported_country() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:109`

## record
`record_on_conn(conn, contact_id, disposition, telegram_id, source) -> int` — Write the pipeline event + marker on the caller's connection. · `apps/call_bot/services/pipeline_entry.py:36`
`record_on_conn(conn, contact_id, disposition, telegram_id, source) -> int` · `apps/call_bot/services/protocols.py:99`

## refresh
`refresh(telegram_id, contact_id) -> RefreshResult` — Check call result via History API. Returns RefreshResult. · `apps/call_bot/services/call_service.py:135`
`refresh(telegram_id, contact_id) -> RefreshResult` · `apps/call_bot/services/protocols.py:126`
`refresh_api_error() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:216`
`refresh_still_calling() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:209`
`refresh_too_early() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:202`

## release
`release_and_get_batch(telegram_id, last_contact_id) -> BatchResult` — Release old assigned contacts, then assign new batch. · `apps/call_bot/services/batch_service.py:228`
`release_and_get_batch(telegram_id, last_contact_id) -> BatchResult` · `apps/call_bot/services/protocols.py:54`
`release_assigned(telegram_id) -> int` · `apps/call_bot/repositories/contact_repo.py:226`
`release_assigned(telegram_id) -> int` · `apps/call_bot/repositories/protocols.py:96`

## render
`render_batch_list(bot, telegram_id, batch, states, msg_id, webapp_url, fresh_ad_ids, locked) -> None` — Render batch list. Requires pre-fetched data. · `apps/call_bot/features/trainee/render_batch.py:146`
`render_card(bot, telegram_id, data, webapp_url) -> None` — Render contact card. Requires pre-fetched CardData. · `apps/call_bot/features/trainee/render_card.py:335`
`render_history_block(entries) -> str` — Header line + ONE <blockquote expandable> holding every entry. · `apps/call_bot/features/trainee/templates/history.py:99`
`render_if_active(telegram_id, contact_id, with_timeout) -> None` — No-op unless the trainee currently has this contact's card open. · `apps/call_bot/services/webhook_card_renderer.py:54`
`render_main(telegram_id, active_tab, main_msg_id, content_text, content_kb, blocked_tabs) -> None` — Edit the main message and, on tab flip, also flip anchor colours. · `apps/call_bot/services/main_message_service.py:196`
`render_trash_block(archive) -> str` — Render the archive-history block, or '' when there is no archive record. · `apps/call_bot/features/trainee/render_card_trash.py:47`

## replace
`replace_phones(contact_id, phones) -> list[ContactPhone]` · `apps/call_bot/repositories/contact_phone_repo.py:202`
`replace_phones(contact_id, phones) -> list[ContactPhone]` · `apps/call_bot/repositories/protocols.py:240`
`replace_phones_on_conn(conn, contact_id, phones) -> None` — `replace_contact_phones` RPC on a caller-supplied connection. · `apps/call_bot/repositories/contact_phone_repo.py:215`
`replace_phones_on_conn(conn, contact_id, phones) -> None` · `apps/call_bot/repositories/protocols.py:244`
`replace_phones_on_conn(conn, contact_id, phones) -> None` — Write the merged phone set through the de-duplicating RPC. · `apps/call_bot/repositories/protocols.py:133`

## reset
`reset(telegram_id) -> None` — Delete all call state for a trainee. · `apps/call_bot/repositories/redis_call_state.py:317`
`reset(telegram_id) -> None` — Delete all session data for a trainee. · `apps/call_bot/repositories/redis_session.py:281`

## resume
`resume_batch(telegram_id) -> BatchResult | None` — Resume a returning trainee's assigned batch. · `apps/call_bot/services/batch_service.py:184`
`resume_batch(telegram_id) -> BatchResult | None` · `apps/call_bot/services/protocols.py:52`

## run
`run(previous_holder, contact_id) -> None` — Strip, top up, repaint — the whole silent hand-over. · `apps/call_bot/services/take_replace_service.py:60`
`run_lock_sweep(trainee_ids, gate, rerender) -> SweepSummary` — Recompute every trainee's lock; re-render their obzvon list on a flip. · `apps/call_bot/services/lock_sweep.py:119`

## save
`save_active_tab(telegram_id, tab) -> None` · `apps/call_bot/repositories/redis_session.py:131`
`save_adding_contact(telegram_id, active) -> None` — Set (active=True) or clear (active=False) the add-contact-flow flag. · `apps/call_bot/repositories/redis_session.py:185`
`save_anchor_msg_id(telegram_id, msg_id) -> None` — Track the inline-tab anchor message id (S5c). · `apps/call_bot/repositories/redis_session.py:208`
`save_batch(telegram_id, batch, last_contact_id) -> None` — Save batch of contact IDs and last_contact_id to Redis. · `apps/call_bot/repositories/redis_session.py:76`
`save_batch_ad_fresh(telegram_id, fresh_ids) -> None` — Persist the set of fresh-ad contact ids in the current batch (AD3). · `apps/call_bot/repositories/redis_session.py:108`
`save_current_contact_id(telegram_id, contact_id) -> None` — Set (or clear) the contact id the trainee currently has open in obzvon. · `apps/call_bot/repositories/redis_session.py:164`
`save_lang(telegram_id, lang) -> None` — Remember this trainee's UI language (written on every /start). · `apps/call_bot/repositories/redis_session.py:139`
`save_last_start_msg_id(telegram_id, msg_id) -> None` — Track the trainee's most recent /start message id so the NEXT /start · `apps/call_bot/repositories/redis_session.py:240`
`save_main_msg_id(telegram_id, msg_id) -> None` — Save the message_id of THE main editable message (S5b). · `apps/call_bot/repositories/redis_session.py:155`

## section
`section_call_result() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:237`
`section_your_choice() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:241`

## selected
`selected_disposition(state) -> Disposition | None` — The итог the obzvon UI renders, taken from Redis call state ONLY. · `apps/call_bot/features/trainee/call_state_view.py:36`
`selected_text(disposition) -> str` — Map disposition value to display text for the card. · `apps/call_bot/features/trainee/templates/disposition.py:101`

## set
`set_anchor_block(telegram_id, blocked_tabs) -> None` · `apps/call_bot/services/main_message_service.py:279`
`set_answered(telegram_id, contact_id) -> None` — Mark that the contact answered the call (CALL_ANSWER received). · `apps/call_bot/repositories/redis_call_state.py:184`
`set_calling(telegram_id, contact_id, phone, started_at, lang) -> None` — Mark a contact as being called. · `apps/call_bot/repositories/redis_call_state.py:98`
`set_disposition(telegram_id, contact_id, disposition) -> None` — Mirror the chosen итог into the call-state blob. · `apps/call_bot/repositories/redis_call_state.py:193`
`set_error(telegram_id, contact_id, error) -> None` — Store pre-call error. Clears calling flag. · `apps/call_bot/repositories/redis_call_state.py:157`
`set_pending_disposition(telegram_id, contact_id, disposition) -> None` — Stage (or clear, with None) the итог awaiting confirm (obzvon-1 §G). · `apps/call_bot/repositories/redis_call_state.py:215`
`set_pipeline_added_at_on_conn(conn, contact_id) -> None` — Stamp `pipeline_added_at = now()` inside the caller's transaction. · `apps/call_bot/repositories/contact_repo.py:332`
`set_pipeline_added_at_on_conn(conn, contact_id) -> None` · `apps/call_bot/repositories/protocols.py:308`
`set_result(telegram_id, contact_id, result, seconds_talk, cause) -> None` — Store call result for a contact. Clears calling flag. · `apps/call_bot/repositories/redis_call_state.py:125`

## show
`show_call_after_disposition(disposition) -> bool` — Whether 📞 reappears after a selected итог. · `apps/call_bot/features/trainee/call_state_view.py:115`
`show_call_after_result(state, cause) -> bool` — Whether 📞 reappears after a (non-disposition) call result. · `apps/call_bot/features/trainee/call_state_view.py:110`

## update
`update_anchor_tab(telegram_id, active_tab, blocked_tabs) -> None` — Swap colours on the anchor inline-tab row (text unchanged). · `apps/call_bot/services/main_message_service.py:138`
`update_fields(contact_id, fields) -> None` · `apps/call_bot/repositories/contact_repo.py:363`
`update_fields(contact_id, fields) -> None` · `apps/call_bot/repositories/protocols.py:207`
`update_fields_on_conn(conn, contact_id, fields) -> None` — Write the merged form fields inside the caller's transaction. · `apps/call_bot/repositories/contact_repo.py:573`
`update_fields_on_conn(conn, contact_id, fields) -> None` — Write the merged form fields onto the locked card. · `apps/call_bot/repositories/protocols.py:288`
`update_fields_on_conn(conn, contact_id, fields) -> None` — The in-transaction twin — the edit path writes fields + phones as one. · `apps/call_bot/repositories/protocols.py:211`
`update_form(contact_id, body, user, form_writer, card_fetcher, bot, settings, pot_card_fetcher, pot_session) -> dict[str, bool]` — Update contact form data and re-render active cards (call + potential). · `apps/call_bot/api/routes/webapp/form.py:57`
`update_form(contact_id, telegram_id, name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> None` — Validate and save form fields + phones. Checks access. · `apps/call_bot/services/contact_form_service.py:117`
`update_form(contact_id, telegram_id, name, city, age, height, weight, children_count, cesarean_count, blood_type, phones) -> None` · `apps/call_bot/services/protocols.py:151`

## other verbs
`as_fields() -> dict[str, object]` — The column→value mapping the field updater writes. · `apps/call_bot/services/manual_add_service.py:70`
`button_style(state) -> str` — Map ContactState to a Telegram button style (explicit precedence). · `apps/call_bot/features/trainee/call_state_view.py:70`
`cleanup(telegram_id) -> list[int]` · `apps/call_bot/services/protocols.py:194`
`confirm_question(disposition) -> str` — Bold «label»? — label re-uses the itog button text (one source). · `apps/call_bot/features/trainee/templates/disposition.py:81`
`criterion(code) -> str` — «🗑 Архив: возраст» — the archive-flow vocabulary, not a second dialect. · `apps/call_bot/features/trainee/templates/history.py:49`
`decide(adder_tid, parsed) -> AddScreenDecision` — Resolve the screen for a typed number. First match wins. · `apps/call_bot/services/add_contact_screen.py:95`
`empty_batch_content(locked) -> tuple[str, InlineKeyboardMarkup]` — Empty-batch placeholder with the single 🔄 Новый список button. · `apps/call_bot/features/trainee/render_batch.py:112`
`enter(telegram_id) -> QaSurface` · `apps/call_bot/services/protocols.py:192`
`fresh_ad_ids(contacts) -> list[int]` — ids of contacts that are fresh ad leads (ad source, not yet called). · `apps/call_bot/services/batch_service.py:53`
`install_main(telegram_id, active_tab, content_text, content_kb) -> tuple[int, int]` — Send anchor + main, persist ids, track for /start cleanup. · `apps/call_bot/services/main_message_service.py:91`
`is_processed(state) -> bool` — Готово (processed) iff an итог (disposition) is set. · `apps/call_bot/features/trainee/call_state_view.py:57`
`lock_contact_on_conn(conn, contact_id) -> None` — Row-lock ONE contact for the rest of the transaction. · `apps/call_bot/repositories/contact_repo.py:634`
`make_obzvon_rerender(bot, session, call_state, settings) -> Callable[[int, bool], Awaitable[None]]` — Build the shared rerender closure (guard + render_batch_list). · `apps/call_bot/services/lock_sweep.py:77`
`merge_phones(existing, entered, cap) -> MergedPhones` — Existing rows first (flags kept), then the entered numbers that are new. · `apps/call_bot/services/adopt.py:91`
`merged_fields(form, existing) -> dict[str, object]` — Form value when it is not None, else KEEP what the card already has. · `apps/call_bot/services/adopt.py:32`
`must_process_all_first() -> str` · `apps/call_bot/features/trainee/templates/batch_list.py:39`
`normalize_phones(phones) -> NormalizedPhones` — Validate phones, enforce the ⭐-on-Uzbek invariant, compute has_uz_phone. · `apps/call_bot/services/contact_form_service.py:196`
`parse_meta(meta) -> tuple[int, int] | None` — Parse 'contact_id:telegram_id' from Unitalk meta string. · `apps/call_bot/api/routes/webhook_utils.py:4`
`pending_confirm_disposition(state) -> Disposition | None` — The итог awaiting confirm (obzvon-1 §G), from the Redis blob ONLY. · `apps/call_bot/features/trainee/call_state_view.py:48`
`persist_batch_result(session, telegram_id, result) -> tuple[list[int], frozenset[int]]` — Persist a built batch and its fresh-ad set together, return both. · `apps/call_bot/services/batch_service.py:62`
`pipeline_error() -> str` — Shown when the atomic pipeline-entry transaction fails. · `apps/call_bot/features/trainee/templates/disposition.py:71`
`reason_code_label(reason_code) -> str` — Short bilingual label for a Потенциальные `reason_code`. · `apps/call_bot/features/trainee/templates/archive.py:37`
`recompute_and_rerender(telegram_id, gate, rerender) -> bool` — Recompute the lock; re-render ONLY when the cached flag flips. · `apps/call_bot/services/lock_sweep.py:57`
`report_error(body, user) -> dict[str, bool]` — Accept frontend error report, log it for TelegramErrorHandler. · `apps/call_bot/api/routes/webapp/error.py:25`
`repost_main(telegram_id, active_tab, old_main_msg_id, content_text, content_kb) -> int` — Delete the old main message, send a fresh one at the bottom (Bug #1). · `apps/call_bot/services/main_message_service.py:240`
`return_to_queue_fields_on_conn(conn, contact_id, status, available_from) -> None` — Reset assignment + status + available_from inside an open transaction. · `apps/call_bot/repositories/contact_repo.py:467`
`stop_all() -> None` · `apps/call_bot/services/protocols.py:196`
`strip_now(holder, contact_id) -> None` — The SYNCHRONOUS half — she leaves every batch that still holds her. · `apps/call_bot/services/take_replace_service.py:76`
`switch_tab(telegram_id, target) -> SwitchResult` · `apps/call_bot/services/tab_render_coordinator.py:134`
`sync_obzvon_anchor(telegram_id) -> None` — Bug #1: the 💎/❓ tabs stay red the whole time the Обзвон surface is · `apps/call_bot/services/main_message_service.py:308`
`track_cleanup_msg_id(telegram_id, msg_id) -> None` — Append a bot-sent message id for /start batch-delete (S5c). · `apps/call_bot/repositories/redis_session.py:219`
`validate_init_data(init_data, bot_token) -> TelegramUser` — Validate Telegram WebApp initData and return the user. · `apps/call_bot/api/routes/webapp/auth.py:20`
`wrong_phone_trashed() -> str` · `apps/call_bot/features/trainee/templates/contact_card.py:67`

## types
`AddScreenDecision` — The rendered screen: its kind, its text, and whether ➕ is offered. · `apps/call_bot/services/add_contact_screen.py:55`
`AddScreenKind` — Which of the six screens the manager gets. · `apps/call_bot/services/add_contact_screen.py:44`
`ArchiveHistory` — Newest archive record matching a contact's phone(s), plus total count. · `apps/call_bot/models/archive_history.py:7`
`BatchFetcher` — Batch list — fetch contact batch + reconciliation. · `apps/call_bot/services/protocols.py:42`
`BatchFlags` — UI flags for batch list rendering. · `apps/call_bot/models/render_flags.py:28`
`BatchListTemplates` — Texts for batch list window. · `apps/call_bot/features/trainee/templates/batch_list.py:8`
`BatchResult` — A built batch and the cursor to persist. · `apps/call_bot/models/batch_result.py:8`
`CallData` — Call data from Unitalk webhook — all events. · `apps/call_bot/models/unitalk.py:6`
`CallEndPayload` — Top-level Unitalk webhook payload. · `apps/call_bot/models/unitalk.py:23`
`CallHistoryReader` — Refresh button — check call status via Unitalk History API. · `apps/call_bot/services/protocols.py:29`
`CallHistoryRefresher` — Contact card — check call result via History API. · `apps/call_bot/services/protocols.py:122`
`CallInitiator` — Contact card — initiate phone call via Unitalk. · `apps/call_bot/services/protocols.py:22`
`CallResult` — Call result from Unitalk API. · `apps/call_bot/models/enums.py:54`
`CardData` — Complete data needed to render a contact card. · `apps/call_bot/models/card_data.py:11`
`CardDataFetcher` — Trainee card — fetch all data needed for card rendering. · `apps/call_bot/services/protocols.py:73`
`CardFlags` — UI flags for contact card rendering. · `apps/call_bot/models/render_flags.py:11`
`ContactAdopter` — Everything the manual-add save writes to `contacts`, in ONE transaction. · `apps/call_bot/repositories/protocols.py:273`
`ContactArchiveHistoryReader` — Trainee card — newest archive record matching a contact's phone(s). · `apps/call_bot/repositories/protocols.py:49`
`ContactAssignmentFetcher` — BatchService — get assigned contact IDs/objects for reconciliation. · `apps/call_bot/repositories/protocols.py:84`
`ContactAssignmentReleaser` — BatchService — release assigned contacts back to pool. · `apps/call_bot/repositories/protocols.py:92`
`ContactBatchReader` — BatchService — assign + cursor positioning. · `apps/call_bot/repositories/protocols.py:58`
`ContactByIdAnyReader` — History readers — fetch a contact by ID from contacts OR contacts_trash. · `apps/call_bot/repositories/protocols.py:160`
`ContactCallMarker` — Webhook/card/refresh — mark contact as called. · `apps/call_bot/repositories/protocols.py:72`
`ContactCaller` — Contact card — initiate phone call. · `apps/call_bot/services/protocols.py:110`
`ContactCardTemplates` — Texts for contact card window. · `apps/call_bot/features/trainee/templates/contact_card.py:19`
`ContactCreator` — Webapp — create a new contact inside a transaction. · `apps/call_bot/repositories/protocols.py:252`
`ContactCreator` — Webapp — save the Mini App form: adopt an existing card, or insert one. · `apps/call_bot/services/protocols.py:168`
`ContactDispositionWriter` — DispositionService — set disposition + move to trash. · `apps/call_bot/repositories/protocols.py:167`
`ContactFieldUpdater` — Webapp form — update basic contact fields. · `apps/call_bot/repositories/protocols.py:203`
`ContactPhoneWriter` — Webapp form — replace all phones for a contact (atomic). · `apps/call_bot/repositories/protocols.py:236`
`ContactPipelineMarker` — PipelineEntryService — stamp pipeline_added_at inside a transaction. · `apps/call_bot/repositories/protocols.py:304`
`ContactState` — Complete call state for a single contact. · `apps/call_bot/models/call_state.py:8`
`ContactTrash` — Frozen Pydantic model for a trashed contact record. · `apps/call_bot/models/contact_trash.py:10`
`CreateOutcome` — What the save did — the endpoint returns the id, the service acts on the rest. · `apps/call_bot/services/manual_add_service.py:84`
`DispositionApplier` — Disposition handler — apply disposition after call result. · `apps/call_bot/services/protocols.py:80`
`DispositionTemplates` — Texts for disposition buttons after call result. · `apps/call_bot/features/trainee/templates/disposition.py:9`
`ErrorReportRequest` — POST /api/webapp/error request body. · `apps/call_bot/api/routes/webapp/schemas.py:145`
`FormData` — Service return type for webapp form — immutable business result. · `apps/call_bot/models/form_data.py:21`
`FormReader` — Webapp form — read form data for a contact. · `apps/call_bot/services/protocols.py:133`
`FormResponse` — GET /api/webapp/form/{contact_id} response. · `apps/call_bot/api/routes/webapp/schemas.py:74`
`FormWriter` — Webapp form — update form data for a contact. · `apps/call_bot/services/protocols.py:147`
`HistoryCallEntry` — Single call record from Unitalk api/history/get response. · `apps/call_bot/models/unitalk.py:32`
`HistoryEntry` — One past event on a number, oldest first in the rendered block. · `apps/call_bot/models/history_entry.py:37`
`HistoryEntryKind` — What the entry says happened, which decides how it renders. · `apps/call_bot/models/history_entry.py:13`
`HistoryTemplates` — Fixed labels of the history block (LOCKED §13 — every one bilingual). · `apps/call_bot/features/trainee/templates/history.py:35`
`LiveCardByDigits` — A live card found by a phone's digits, with what the screen must decide on. · `apps/call_bot/models/live_card.py:11`
`LiveCardByDigitsReader` — The add screen — who, if anybody, already owns this number. · `apps/call_bot/repositories/protocols.py:99`
`ManualAddForm` — The eight card fields the Mini App form submits, already normalized. · `apps/call_bot/services/manual_add_service.py:52`
`ManualAddRefusalCode` — Why the save refused to adopt — one code, one bilingual webapp message. · `apps/call_bot/errors.py:36`
`MergedPhones` — The final phone set of an adopted card, plus what it cost. · `apps/call_bot/services/adopt.py:23`
`NormalizedPhones` — Result of normalize_phones: the corrected phone list + dialability flag. · `apps/call_bot/services/contact_form_service.py:61`
`PageDataReader` — Webapp page — read form data for embedding (no auth check). · `apps/call_bot/services/protocols.py:140`
`PhoneConflictGateway` — What ANY guarded phone writer needs: the conflict lookup + the write. · `apps/call_bot/repositories/protocols.py:119`
`PhoneData` — Phone data for form rendering. · `apps/call_bot/models/form_data.py:8`
`PhoneGuardGateway` — The manual-add save's WHOLE data surface — conflict slice + adopt pair. · `apps/call_bot/repositories/protocols.py:143`
`PhoneHistoryReader` — The add screen — what this number's past says, if anything. · `apps/call_bot/repositories/protocols.py:110`
`PhoneInput` — Phone data from frontend. · `apps/call_bot/api/routes/webapp/schemas.py:46`
`PhoneResponse` — Phone data returned to frontend. · `apps/call_bot/api/routes/webapp/schemas.py:57`
`PhoneRow` — The jsonb row shape for `replace_contact_phones`. · `apps/call_bot/repositories/protocols.py:221`
`PhoneUpdate` — Validated phone data for writing. No API schema dependency. · `apps/call_bot/services/contact_form_service.py:49`
`PipelineRecorder` — Disposition + webapp create — write pipeline event + marker in a txn. · `apps/call_bot/services/protocols.py:95`
`QATabHandler` — Tab coordinator delegates Q&A enter/exit to this Protocol. · `apps/call_bot/services/protocols.py:188`
`RefreshResult` — Result of checking call status via History API. · `apps/call_bot/models/refresh_result.py:6`
`SipCause` — SIP cause codes (Q.850 standard). · `apps/call_bot/models/enums.py:27`
`SweepSummary` · `apps/call_bot/services/lock_sweep.py:112`
`SwitchResult` — Outcome of a tab-switch click. · `apps/call_bot/services/tab_render_coordinator.py:84`
`TelegramUser` — Telegram user from initData. · `apps/call_bot/api/routes/webapp/schemas.py:34`
`TrashReason` — Reason for moving a contact to trash. · `apps/call_bot/models/enums.py:75`

## errors
`BatchExhaustedError` — No more contacts available in the pool. · `apps/call_bot/errors.py:66`
`CallError` — SIP call error types for card display. · `apps/call_bot/models/enums.py:45`
`PhoneValidationError` — Phone validation failed in webapp form. · `apps/call_bot/errors.py:101`
`PipelineEntryWriteError` — Pipeline-entry transaction failed (status/event/marker rolled back). · `apps/call_bot/errors.py:105`
`SipNotFoundError` — SIP line not found in Unitalk system. · `apps/call_bot/errors.py:77`
`SipNotReadyError` — SIP line is offline or busy. · `apps/call_bot/errors.py:85`
`UnitalkError` — Base exception for Unitalk telephony errors. · `apps/call_bot/errors.py:73`
`WrongPhoneError` — Invalid phone number format. · `apps/call_bot/errors.py:93`

## services
`AddContactScreenService` — Decides the post-phone screen from the girl's live state. · `apps/call_bot/services/add_contact_screen.py:79`
`ArchiveHistoryTemplates` — Bilingual archive-history block at the bottom of the обзвон card. · `apps/call_bot/features/trainee/templates/archive.py:11`
`BatchService` — Assigns contact batches (priority ad-leads first) and resumes existing ones. · `apps/call_bot/services/batch_service.py:25`
`CallService` — Call initiation and history refresh logic. · `apps/call_bot/services/call_service.py:31`
`ContactCreateRequest` — POST /api/webapp/contact request body. · `apps/call_bot/api/routes/webapp/schemas.py:128`
`ContactFormService` — Webapp form: read + update contact fields and phones. · `apps/call_bot/services/contact_form_service.py:73`
`ContactPhoneRepository` — asyncpg wrapper for contact_phones table. · `apps/call_bot/repositories/contact_phone_repo.py:123`
`ContactRepository` — asyncpg wrapper for call_bot.contacts table. · `apps/call_bot/repositories/contact_repo.py:17`
`DispositionService` — Applies trainee's disposition choice after a call. · `apps/call_bot/services/disposition_service.py:39`
`FormUpdateRequest` — PUT /api/webapp/form/{contact_id} request body. · `apps/call_bot/api/routes/webapp/schemas.py:111`
`MainMessageService` · `apps/call_bot/services/main_message_service.py:66`
`ManagerRepository` — asyncpg wrapper for call_bot.managers table. · `apps/call_bot/repositories/manager_repo.py:15`
`ManualAddRefused` — The save re-evaluated the screen's branches and said no. · `apps/call_bot/errors.py:45`
`ManualAddService` — «➕ Добавить анкету» — one transaction, adopt-or-insert. · `apps/call_bot/services/manual_add_service.py:93`
`PipelineEntryService` · `apps/call_bot/services/pipeline_entry.py:24`
`RedisCallState` — Redis hash store for per-contact call state. · `apps/call_bot/repositories/redis_call_state.py:33`
`RedisTraineeSession` — Redis hash store for trainee session data. · `apps/call_bot/repositories/redis_session.py:62`
`TabRenderCoordinator` · `apps/call_bot/services/tab_render_coordinator.py:95`
`TakeReplaceService` — Strip a taken girl from the previous holder's list and top it back up. · `apps/call_bot/services/take_replace_service.py:38`
`TraineeCardService` — Collects card data from Contact repo + Redis + ContactPhones. · `apps/call_bot/services/trainee_card_service.py:21`
`UnitalkService` — Initiates calls via Unitalk directCall API. · `apps/call_bot/services/unitalk_service.py:51`
`WebhookCardRenderer` · `apps/call_bot/services/webhook_card_renderer.py:31`

## constants
`ANSWER_DISPOSITIONS = frozenset({Disposition.WANTS_PROGRAM, Disposition.THINKING, …` · `apps/call_bot/models/enums.py:85`
`DB_SCHEMA = 'call_bot'` · `apps/call_bot/common/constants.py:5`
`HISTORY_MAX_CHARS = 4000` · `apps/call_bot/features/trainee/templates/history.py:30`
`HISTORY_TRASH_REASONS = frozenset({'rejected', 'wrong_gender', PipelineTrashReason.A…` · `apps/call_bot/models/history_entry.py:28`
`HOT_DISPOSITIONS = frozenset({Disposition.WANTS_PROGRAM})` · `apps/call_bot/models/enums.py:126`
`MAX_PHONES = 10` · `apps/call_bot/services/contact_form_service.py:46`
`NON_CALL_DISPOSITIONS = frozenset({Disposition.MANUALLY_ADDED})` · `apps/call_bot/models/enums.py:128`
`NOT_REACHED_DISPOSITIONS = frozenset({Disposition.NO_ANSWER, Disposition.BUSY, Disposit…` · `apps/call_bot/models/enums.py:96`
`STREAK_DISPOSITIONS = frozenset({Disposition.NO_ANSWER, Disposition.BUSY, Disposit…` · `apps/call_bot/models/enums.py:117`
`SYSTEM_ERRORS = frozenset({CallResult.NOMONEY, CallResult.BUSYOUT})` · `apps/call_bot/models/enums.py:67`
`TRASH_DISPOSITIONS = frozenset({Disposition.REJECTED, Disposition.WRONG_GENDER, D…` · `apps/call_bot/models/enums.py:108`
`WARM_DISPOSITIONS = frozenset({Disposition.THINKING})` · `apps/call_bot/models/enums.py:130`
