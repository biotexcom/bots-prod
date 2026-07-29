# dry symbols — potential — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: ca6a947db · symbols 1034 · documented 260 · undocumented 774 -->

## action
`action_label(icon, repeat, supplement) -> str` · `apps/potential/services/report/templates/detail.py:86`
`action_word(icon) -> str` · `apps/potential/services/report/templates/detail.py:64`

## active
`active_circle(due, today) -> str` — Circle for an ACTIVE stage sub-card: 🟡 upcoming / 🟠 overdue. · `apps/potential/features/potential_pipeline/render/track_line.py:109`
`active_labs() -> list[LabRow]` · `apps/potential/repositories/lab_partners_reader.py:29`

## analyses
`analyses_appointment_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:135`
`analyses_collected(contact_id, send_id, collected_on, deviations, composed_ru, composed_uz) -> None` · `apps/potential/adapters/lab_sink.py:132`
`analyses_owes_reason(analyses) -> bool` — F2-43: the lab's bare-fact auto-close is NOT the end of the action — · `apps/potential/features/potential_pipeline/render/main_card.py:247`

## append
`append(contact_id, event_type, payload, created_by) -> int` · `apps/potential/repositories/candidate_events_repo.py:80`
`append(contact_id, event_type, payload, created_by) -> int` · `apps/potential/repositories/protocols.py:23`
`append_many(events) -> list[int]` — Atomic batch insert. · `apps/potential/repositories/candidate_events_repo.py:196`
`append_many(events) -> list[int]` · `apps/potential/repositories/protocols.py:52`
`append_on_conn(conn, contact_id, event_type, payload, created_by) -> int` — Append an event using a caller-supplied connection. · `apps/potential/repositories/candidate_events_repo.py:113`
`append_on_conn(conn, contact_id, event_type, payload, created_by) -> int` · `apps/potential/repositories/protocols.py:37`

## apply
`apply(contact_id, surname, given_name, patronymic, dob, passport_no, doc_type, mrz, telegram_file_id, file_row_id, created_by) -> tuple[int, bool | None]` — INSERT passport row; UPDATE contacts SET name=«Фамилия Имя · `apps/potential/services/passport_service.py:43`
`apply_donor_ok_program(contact_id, telegram_id) -> None` — B5 persisted side: a 🥼🥼 approval keeps a pure 'donor' a 'donor'; · `apps/potential/services/analysis_service.py:625`
`apply_donor_ok_program(contact_id, telegram_id) -> None` — B5: a 🥼🥼 approval keeps a pure 'donor', else writes · `apps/potential/services/protocols.py:331`

## archive
`archive_contact(contact_id, telegram_id, reason_code, criteria_matched, original_lang, normalized_by_llm, full_ru, full_uz) -> int` — Atomically persist the `[🗑 В архив]` finalization. Returns event id. · `apps/potential/services/archive_service.py:74`
`archive_contact(contact_id, telegram_id, reason_code, criteria_matched, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:511`
`archive_custom_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:325`

## body
`body() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:12`
`body() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:35`
`body(day_month) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:496`

## btn
`btn_analyses() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:46`
`btn_analyses() -> str` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:10`
`btn_archive() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:78`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:529`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:515`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:116`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:20`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:41`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:131`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:275`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:69`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:26`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:63`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:28`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:51`
`btn_back() -> str` · `apps/potential/features/potential_pipeline/templates/transfer.py:8`
`btn_back_from_submenu() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:245`
`btn_back_to_list() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:144`
`btn_back_to_list() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:105`
`btn_back_to_list() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:82`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:186`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:718`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:727`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:101`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:467`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:401`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:321`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:255`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:46`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:249`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:184`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:236`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:172`
`btn_cancel() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:59`
`btn_cancel_label() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:33`
`btn_cancel_picker() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:405`
`btn_cancel_picker() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:259`
`btn_cancel_step() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:105`
`btn_cancel_step() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:113`
`btn_cancel_step() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:73`
`btn_cancel_step() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:67`
`btn_coke() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:90`
`btn_coke() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:271`
`btn_confirm_no() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:119`
`btn_confirm_no() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:65`
`btn_confirm_yes() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:115`
`btn_confirm_yes() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:61`
`btn_dif() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:66`
`btn_doctor_1st() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:50`
`btn_doctor_1st() -> str` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:14`
`btn_doctor_2nd() -> str` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:22`
`btn_done() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:93`
`btn_done() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:51`
`btn_donor_2nd() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:94`
`btn_donor_ok() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:503`
`btn_donor_rejected() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:507`
`btn_donor_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:511`
`btn_edit() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:70`
`btn_extend() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:109`
`btn_filter() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:188`
`btn_final() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:62`
`btn_finish() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:101`
`btn_first() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:168`
`btn_flown() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:39`
`btn_injected() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:16`
`btn_last() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:180`
`btn_next() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:176`
`btn_not_flown() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:43`
`btn_ok() -> str` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:12`
`btn_other() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:58`
`btn_page_counter(page, total_pages) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:184`
`btn_period() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:42`
`btn_period() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:267`
`btn_period_menu() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:263`
`btn_period_started() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:54`
`btn_prev() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:172`
`btn_prolong() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:97`
`btn_read() -> str` — Mark the item seen and delete its message. · `apps/potential/features/potential_pipeline/templates/inbox.py:18`
`btn_refresh() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:192`
`btn_refusal() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:65`
`btn_rejected() -> str` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:24`
`btn_reply() -> str` — Enter the reply dialog seeded with the answered question. · `apps/potential/features/potential_pipeline/templates/inbox.py:13`
`btn_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:28`
`btn_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:61`
`btn_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:55`
`btn_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:24`
`btn_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:47`
`btn_reset() -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:37`
`btn_return_to_queue() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:74`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:182`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:463`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:397`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:317`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:251`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:129`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:78`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:245`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:180`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:232`
`btn_save() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:168`
`btn_search() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:219`
`btn_search_active(query) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:223`
`btn_search_reset() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:249`
`btn_skipped() -> str` · `apps/potential/features/potential_pipeline/templates/track_d.py:20`
`btn_stop() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:105`
`btn_transfer() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:86`
`btn_treatment() -> str` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:16`
`btn_treatment() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:54`
`btn_treatment() -> str` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:18`

## build
`build_advisor_context(contact_id, telegram_id) -> str` · `apps/potential/services/protocols.py:622`
`build_advisor_context(contact_id, telegram_id, scope) -> str` · `apps/potential/services/advisor_context.py:509`
`build_all_track_lines(card, today) -> list[TrackLine]` — S32 Bug 1 fix: build ALL track lines from ALL tracks. · `apps/potential/features/potential_pipeline/render/track_line.py:119`
`build_analyses_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_analyses_line.py:74`
`build_archive_confirm_keyboard(contact_id) -> InlineKeyboardMarkup` — Single `[◀ К списку]` row using the existing BACK_TO_LIST callback. · `apps/potential/features/potential_pipeline/render/archive_confirm.py:58`
`build_archive_confirm_text(card) -> str` — Header + body for the 'В архиве' confirmation card. · `apps/potential/features/potential_pipeline/render/archive_confirm.py:41`
`build_b_winner_line(row, today) -> TrackLine | None` — The girl's ONE track-B line — the SAME line the card renders (F2-24). · `apps/potential/features/potential_pipeline/render/track_b_stage_view.py:50`
`build_callback_confirm_keyboard(contact_id) -> InlineKeyboardMarkup` — Single `[◀ К списку]` row using the existing BACK_TO_LIST callback. · `apps/potential/features/potential_pipeline/render/callback_confirm.py:99`
`build_callback_confirm_text(card) -> str` — Header + body for the '↩️ Вернули в обзвон' confirmation card. · `apps/potential/features/potential_pipeline/render/callback_confirm.py:60`
`build_candidate_row(contact, events, now) -> CandidateRow` — Fold one contact into a fully-computed CandidateRow. · `apps/potential/services/track_state/fold.py:258`
`build_card_selection_row(data) -> list[InlineKeyboardButton]` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:49`
`build_coke_lines(coke, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_a_line.py:64`
`build_coke_track_line(coke, today, prev_close) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_a_line.py:36`
`build_detail_rows(contact, events, now, folded) -> list[RowOut]` · `apps/potential/services/report/detailed_rows.py:631`
`build_dif_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_d_line.py:18`
`build_doctor_1st_lines(state, treatment, today, plan, both_remaining) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py:43`
`build_doctor_2nd_lines(state, today, plan, both_remaining) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_doctor_2nd_line.py:33`
`build_doctor_wait_line(sent_on, icon, today) -> TrackLine` — The ф4 conveyor blue «ждём заключение» wait line (SENT_TO_DOCTOR fold). · `apps/potential/features/potential_pipeline/render/track_line.py:32`
`build_file(start, end, kind) -> ReportFile | None` · `apps/potential/services/pipeline_report_service.py:113`
`build_filter_keyboard(active, counts, data, sub_filter, sub_counts) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/filter_view.py:65`
`build_flight_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_d_line.py:48`
`build_flow_screen_text(card, program_type, track_context, full_ru_override, full_uz_override) -> str` · `apps/potential/features/potential_pipeline/render/flow_screen.py:78`
`build_history_suggestion(events) -> Suggestion | None` — Pick the newest eligible cancellation event and wrap as a Suggestion. · `apps/potential/services/history_suggestion.py:47`
`build_idle_line(row, today) -> tuple[str, str]` · `apps/potential/features/potential_pipeline/render/idle_line.py:60`
`build_inbox_items(events, section) -> list[InboxItem]` — The unread items of one section, oldest first, one per group_key. · `apps/potential/features/potential_pipeline/render/inbox_items.py:62`
`build_list_keyboard(data) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/list_view.py:169`
`build_list_text(data, today) -> str` · `apps/potential/features/potential_pipeline/render/list_view.py:90`
`build_main_card_header(card, program_type) -> str` · `apps/potential/features/potential_pipeline/render/header.py:49`
`build_main_card_keyboard(card, webapp_url) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/main_card.py:398`
`build_main_card_text(card) -> str` · `apps/potential/features/potential_pipeline/render/main_card.py:66`
`build_negative_event_suggestion(events) -> Suggestion | None` — Find the LATEST negative event and wrap as a Suggestion. · `apps/potential/services/history_suggestion.py:147`
`build_pagination_row(data, page_callback) -> list[InlineKeyboardButton]` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:68`
`build_pending_identity_part(card) -> str` — 1d §D-4.3: the ⚠️ «жду ответа: та же ли девушка» line + accordion — · `apps/potential/features/potential_pipeline/render/main_card.py:102`
`build_period_lines(period, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_a_line.py:123`
`build_question_line(q, today) -> TrackLine | None` — The girl's doctor-question line, or None when she has none (§4.10). · `apps/potential/features/potential_pipeline/render/question_line.py:43`
`build_search_keyboard(query, data) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/search_view.py:30`
`build_sub_coke_keyboard(contact_id, extension_count) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_coke.py:63`
`build_sub_coke_text(card, state, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_coke.py:40`
`build_sub_dif_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_dif.py:78`
`build_sub_dif_text(card, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_dif.py:41`
`build_sub_doctor_1st_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_doctor_1st.py:71`
`build_sub_doctor_1st_text(card, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_doctor_1st.py:42`
`build_sub_donor_verdict_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_donor_verdict.py:79`
`build_sub_donor_verdict_text(card, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_donor_verdict.py:42`
`build_sub_final_new_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_final_new.py:78`
`build_sub_final_new_text(card, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_final_new.py:41`
`build_sub_other_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_other.py:74`
`build_sub_other_text(card, state, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_other.py:47`
`build_sub_period_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_period.py:67`
`build_sub_period_text(card, state, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_period.py:42`
`build_sub_track_a_menu_keyboard(card) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_track_a_menu.py:75`
`build_sub_track_a_menu_text(card, today) -> str` · `apps/potential/features/potential_pipeline/render/sub_track_a_menu.py:40`
`build_sub_track_b_menu_keyboard(card) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:108`
`build_sub_track_b_menu_text(card, today) -> str` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:82`
`build_sub_treatment_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:80`
`build_sub_treatment_text(card, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:46`
`build_subcard_header(card, program_type) -> str` · `apps/potential/features/potential_pipeline/render/header.py:73`
`build_summary_tables(grouped, window, folded) -> SummaryTables` · `apps/potential/services/report/summary_tables.py:166`
`build_thread_keyboard(contact_id, performer) -> InlineKeyboardMarkup` — [Ответить] [Прочитано] — the thread's only two buttons. · `apps/potential/features/potential_pipeline/render/thread_message.py:91`
`build_thread_view(conversation, performer, header_name, role_label, links, conversation_key, contact_id, domain) -> ThreadView` — Render one performer's current round into a sendable message. · `apps/potential/features/potential_pipeline/render/thread_message.py:139`
`build_track_a_lines(period, coke, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_a_line.py:170`
`build_track_a_list_line(period, coke, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_a_list_line.py:19`
`build_track_c_line(state) -> str` · `apps/potential/features/potential_pipeline/render/track_c_line.py:66`
`build_track_c_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_c_line.py:19`
`build_track_c_list_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_c_list_line.py:16`
`build_track_d_block(state) -> str | None` · `apps/potential/features/potential_pipeline/render/track_d_line.py:92`
`build_track_d_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_d_line.py:77`
`build_track_d_list_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_d_list_line.py:15`
`build_treatment_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_treatment_line.py:20`

## calendar
`calendar_strip(today) -> str` — The two-week strip for the brain's STATE. Opens on the Monday of TODAY's · `apps/potential/common/calendar_strip.py:60`
`calendar_title(description) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:161`

## cancel
`cancel_other(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, cancel_date, full_ru, full_uz) -> int` · `apps/potential/services/other_service.py:130`
`cancel_other(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, cancel_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:438`
`cancel_treatment_not_treated(contact_id, telegram_id, previous_event_id, cancel_date, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:316`
`cancel_treatment_not_treated(contact_id, telegram_id, previous_event_id, cancel_date, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:281`
`cancel_waiting_period(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, cancel_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:149`
`cancel_waiting_period(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, cancel_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:120`

## coke
`coke_extend_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:83`
`coke_finish_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:79`
`coke_start_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:75`
`coke_stop_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:99`
`coke_stop_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:92`

## compact
`compact_counts(start, end) -> dict[str, ManagerCounts]` — Ready per-manager stage counts for the assistant (~300 tokens): the · `apps/potential/services/pipeline_report_service.py:274`
`compact_data(start, end, manager, name, only_overdue, only_donors) -> dict[str, Any]` — Free-text path data (§11.3): the SAME content the .xlsx is built from · `apps/potential/services/pipeline_report_service.py:191`

## complete
`complete_and_schedule(contact_id, completed_event_type, completed_payload, scheduled_event_type, scheduled_payload, created_by) -> tuple[int, int]` · `apps/potential/repositories/candidate_events_repo.py:227`
`complete_and_schedule(contact_id, completed_event_type, completed_payload, scheduled_event_type, scheduled_payload, created_by) -> tuple[int, int]` · `apps/potential/repositories/protocols.py:57`
`complete_other(contact_id, telegram_id, previous_event_id, completion_date) -> int` · `apps/potential/services/other_service.py:69`
`complete_other(contact_id, telegram_id, previous_event_id, completion_date) -> int` · `apps/potential/services/protocols.py:409`
`complete_period_waiting(contact_id, telegram_id, previous_waiting_event_id, period_date) -> int` · `apps/potential/services/period_service.py:65`
`complete_period_waiting(contact_id, telegram_id, previous_waiting_event_id, period_date) -> int` · `apps/potential/services/protocols.py:80`
`complete_treatment(contact_id, telegram_id, completion_date) -> int` · `apps/potential/services/analysis_service.py:72`
`complete_treatment(contact_id, telegram_id, completion_date) -> int` · `apps/potential/services/protocols.py:197`

## compose
`compose_accordion_body(summary, hints, label) -> str` — The doctor's accordion: BOLD outcome label, the brain's live summary, then · `apps/potential/features/potential_pipeline/render/track_line.py:45`
`compose_doctors_line(names) -> str` — The `doctors:` STATE line — the clinic's doctors per program, by name. · `apps/potential/services/producer_state.py:27`

## compute
`compute_age_pin(events, dob) -> AgePin` — Freeze her age at the ACTIVE cycle's send-to-lab, or return an empty pin. · `apps/potential/services/track_state/age_pin.py:38`
`compute_analyses(events, now) -> AnalysesState` · `apps/potential/services/track_state/compute_analyses.py:113`
`compute_card_mode(events, tracks, final, block) -> CardMode` — One source of truth for the mode dispatcher (main-card.md). · `apps/potential/services/track_state/card_mode.py:25`
`compute_coke(events, now) -> CokeState` — Pure fold for coke sub-track only. · `apps/potential/services/track_state/period.py:141`
`compute_conduit_gates(age_block, effective_program, doctor_1st, doctor_2nd, program_switched_to_donor_after_reject, surrogate_denied_pre_entry, donor_closed) -> ConduitGates` — Compute the ДИФ/Вылет gate from folded states + the donor-switch flag. · `apps/potential/services/program_age_block.py:217`
`compute_conversation_state(events) -> ConversationState` — Fold every performer's CURRENT conversation round out of the events. · `apps/potential/services/track_state/conversation_state.py:176`
`compute_counts(telegram_id) -> dict[FilterCategory, int]` · `apps/potential/services/filter_counts_service.py:56`
`compute_counts(telegram_id) -> dict[FilterCategory, int]` · `apps/potential/services/protocols.py:58`
`compute_doctor_1st(events, now) -> Doctor1stState` · `apps/potential/services/track_state/compute_doctor_1st.py:154`
`compute_doctor_2nd(events, now) -> Doctor2ndState` · `apps/potential/services/track_state/compute_doctor_2nd.py:121`
`compute_effective_program(contact, events) -> str | None` · `apps/potential/features/potential_pipeline/render/program_line.py:27`
`compute_effective_program(program_type, events) -> str | None` · `apps/potential/services/track_state/effective_program.py:44`
`compute_filtered_sort_key(row, filter_, today) -> tuple[int, int, float, int]` — Filter-aware sort key: (sub_group, days_to_event, -pipeline_ts, -id). · `apps/potential/services/track_state/sort_key.py:145`
`compute_finale_preconditions(events) -> FinalePreconditions` — Return the resolved finale precondition flag + supporting event ids. · `apps/potential/services/track_state/finale_preconditions.py:55`
`compute_finality(events) -> FinalState | None` — Return the most recent finalization event, or None if still active. · `apps/potential/services/track_state/finality.py:41`
`compute_gate_verdict(row, today, entered_state_on) -> GateVerdict` — fresh / idle / overdue / clean for one roster contact. · `apps/potential/services/track_state/gate_verdict.py:44`
`compute_is_fresh_cycle(events) -> bool` · `apps/potential/services/track_state/fresh_cycle.py:30`
`compute_pending_identity(events) -> PendingIdentity | None` — The LAST IDENTITY_CHECK_PENDING not yet answered by a NEWER · `apps/potential/services/track_state/fold.py:166`
`compute_period(events, now) -> PeriodState` — Pure fold for period sub-track only. · `apps/potential/services/track_state/period.py:26`
`compute_priority_group(row) -> PriorityGroup` · `apps/potential/services/track_state/priority.py:104`
`compute_program_age_block(dob, anketa_age, effective_program, donor_rejected, today, pin) -> ProgramAgeBlock` · `apps/potential/services/program_age_block.py:60`
`compute_question_state(events) -> QuestionState` — Fold the girl's questions — one per PERFORMER (fix-5), plus the shipped · `apps/potential/services/track_state/question_state.py:296`
`compute_sort_key(row, today) -> tuple[int, int, float, int]` — Return `(group_order, within_group_key, -pipeline_ts, -id)`. · `apps/potential/services/track_state/sort_key.py:61`
`compute_sub_counts(rows, category) -> dict[SubFilterKind, int]` · `apps/potential/services/track_state/filter_predicates.py:88`
`compute_track_b_btn_style(card, track_c, anketa_incomplete) -> ButtonStyle` — S32 color rules: other_active > own_active > anketa > blue. · `apps/potential/features/potential_pipeline/render/main_card.py:269`
`compute_track_c(events, now) -> OtherTrackState` · `apps/potential/services/track_state/other.py:67`
`compute_track_d(events) -> DifTrackState` · `apps/potential/services/track_state/dif.py:32`
`compute_treatment(events, now) -> TreatmentState` · `apps/potential/services/track_state/compute_treatment.py:28`
`compute_unseen_doctor_msgs(events) -> int` — f7 §4.10: the doctor-section unseen count (relays + answers). · `apps/potential/services/track_state/fold.py:154`
`compute_unseen_lab_msgs(events, section) -> int` — Count LAB_MESSAGE(direction="lab") rows the manager has not seen. · `apps/potential/services/track_state/fold.py:140`
`compute_verdict_plan(events) -> VerdictPlanState` — Fold the girl's events into the live remaining-plan picture (§4.1). · `apps/potential/services/track_state/verdict_plan.py:214`

## confirm
`confirm(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:143`
`confirm(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:424`
`confirm(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:278`
`confirm(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:213`
`confirm(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:148`
`confirm(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:191`
`confirm_addition(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:348`
`confirm_card(archived_iso, reason) -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:135`
`confirm_card_text(reason, available_from_iso, returned_at_iso) -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:84`
`confirm_description(original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:205`
`confirm_text(telegram_id, entity_id, lang, original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:105`

## confirmation
`confirmation_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:108`
`confirmation_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:54`

## count
`count_active(telegram_id) -> int` — Total active pipeline contacts for trainee (no filter). · `apps/potential/repositories/contact_potential_repo.py:81`
`count_active(telegram_id) -> int` · `apps/potential/repositories/protocols.py:115`
`count_active_actions(card) -> int` — Count active actions among the 5 tracks (period, coke, analyses, DIF, flight). · `apps/potential/features/potential_pipeline/render/main_card.py:200`

## delete
`delete(row_id) -> None` — Close the trace — the background work landed. · `apps/potential/repositories/unfinished_confirms_repo.py:79`
`delete_cli_messages(bot, chat_id, cli_msg_ids) -> None` · `apps/potential/flows/text_input_cli.py:708`

## dif
`dif_entry_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:254`
`dif_ok_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:258`
`dif_reschedule_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:269`
`dif_reschedule_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:262`
`dif_skip_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:280`
`dif_skip_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:273`

## doctor
`doctor_1st_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:144`
`doctor_1st_reschedule_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:185`
`doctor_1st_reschedule_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:178`
`doctor_2nd_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:191`
`doctor_2nd_reschedule_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:217`
`doctor_2nd_reschedule_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:210`
`doctor_message(contact_id, recipient, case_id, doctor_id, text_ru, text_uz, sender_name, file_ids, topic_message_id, group_key, answers_event_id, dialog_id, created_by, performer) -> int` — f7 §4.10/§4.12: one delivered relay = one event. The m-anchor · `apps/potential/adapters/doctor_sink.py:310`
`doctor_verdict(record) -> None` — Append the girl's `doctor_verdict` event (append-only; a later verdict · `apps/potential/adapters/doctor_sink.py:63`

## donor
`donor_age_exceeds(age, limit) -> str` · `apps/potential/mcp_producer_messages.py:227`
`donor_switch_after_reject(events) -> bool` — True iff a PROGRAM_SWITCHED{program:donor, decided_by:doctor} exists with · `apps/potential/services/program_age_block.py:278`
`donor_verdict_ok_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:198`
`donor_verdict_rejected_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:206`
`donor_verdict_rejected_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:202`

## drain
`drain_pending_archive_confirm_renders() -> None` · `apps/potential/features/potential_pipeline/render/archive_confirm.py:129`
`drain_pending_callback_confirm_renders() -> None` · `apps/potential/features/potential_pipeline/render/callback_confirm.py:168`
`drain_pending_card_renders() -> None` · `apps/potential/features/potential_pipeline/render/main_card.py:549`
`drain_pending_dispatch_tasks() -> None` — Await the supervised f&f dispatch + forward tasks (E2E teardown §21). · `apps/potential/services/doctor_dispatch.py:188`
`drain_pending_filter_renders() -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:239`
`drain_pending_list_renders() -> None` · `apps/potential/features/potential_pipeline/render/list_view.py:282`
`drain_pending_search_renders() -> None` · `apps/potential/features/potential_pipeline/render/search_view.py:169`
`drain_pending_sub_coke_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_coke.py:161`
`drain_pending_sub_dif_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_dif.py:148`
`drain_pending_sub_doctor_1st_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_doctor_1st.py:145`
`drain_pending_sub_donor_verdict_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_donor_verdict.py:153`
`drain_pending_sub_final_new_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_final_new.py:148`
`drain_pending_sub_other_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_other.py:156`
`drain_pending_sub_period_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_period.py:158`
`drain_pending_sub_track_a_menu_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_track_a_menu.py:151`
`drain_pending_sub_track_b_menu_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:204`
`drain_pending_sub_treatment_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:154`

## empty
`empty_placeholder() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:74`
`empty_search_results() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:101`
`empty_state_for(category) -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:82`
`empty_state_for(category) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:93`

## exit
`exit_archive() -> str` · `apps/potential/services/report/templates/detail.py:118`
`exit_label(col) -> str` · `apps/potential/services/report/templates/summary.py:134`
`exit_reassigned() -> str` · `apps/potential/services/report/templates/detail.py:126`
`exit_to_calling() -> str` · `apps/potential/services/report/templates/detail.py:122`

## extend
`extend(event_id) -> None` · `apps/potential/services/track_state/analysis.py:31`
`extend_action_payload(previous_event_id, full_ru, full_uz, extra, important) -> dict[str, Any]` — Build the `ACTION_EXTENDED` payload. · `apps/potential/common/action_payload.py:35`
`extend_coke(contact_id, telegram_id, previous_event_id, new_start_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:242`
`extend_coke(contact_id, telegram_id, previous_event_id, new_start_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:162`

## fetch
`fetch_card(contact_id, telegram_id) -> PotentialCardData` · `apps/potential/services/card_service.py:44`
`fetch_card(contact_id, telegram_id) -> PotentialCardData` · `apps/potential/services/protocols.py:42`
`fetch_page(telegram_id, filter_, page, search_query, sub_filter, counts) -> ListPageData` · `apps/potential/services/list_service.py:118`
`fetch_page(telegram_id, filter_, page, search_query, sub_filter, counts) -> ListPageData` · `apps/potential/services/protocols.py:20`

## finish
`finish_coke(contact_id, telegram_id, previous_event_id, end_date) -> int` · `apps/potential/services/period_service.py:185`
`finish_coke(contact_id, telegram_id, previous_event_id, end_date) -> int` · `apps/potential/services/protocols.py:136`

## fire
`fire_and_forget_archive_confirm_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/archive_confirm.py:114`
`fire_and_forget_callback_confirm_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/callback_confirm.py:153`
`fire_and_forget_card_render(bot, telegram_id, card, msg_id, webapp_url) -> None` · `apps/potential/features/potential_pipeline/render/main_card.py:527`
`fire_and_forget_filter_keyboard(bot, chat_id, message_id, active, counts, data) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:185`
`fire_and_forget_filter_with_list(bot, chat_id, message_id, list_text, active, counts, data, sub_filter, sub_counts) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:209`
`fire_and_forget_list_render(bot, telegram_id, data, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/list_view.py:267`
`fire_and_forget_search_keyboard(bot, chat_id, message_id, query, data) -> None` · `apps/potential/features/potential_pipeline/render/search_view.py:104`
`fire_and_forget_search_with_list(bot, chat_id, message_id, list_text, query, data) -> None` · `apps/potential/features/potential_pipeline/render/search_view.py:145`
`fire_and_forget_sub_coke_render(bot, telegram_id, card, state, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_coke.py:139`
`fire_and_forget_sub_dif_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_dif.py:128`
`fire_and_forget_sub_doctor_1st_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_doctor_1st.py:125`
`fire_and_forget_sub_donor_verdict_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_donor_verdict.py:133`
`fire_and_forget_sub_final_new_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_final_new.py:128`
`fire_and_forget_sub_other_render(bot, telegram_id, card, state, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_other.py:134`
`fire_and_forget_sub_period_render(bot, telegram_id, card, state, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_period.py:136`
`fire_and_forget_sub_track_a_menu_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_track_a_menu.py:131`
`fire_and_forget_sub_track_b_menu_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:184`
`fire_and_forget_sub_treatment_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:134`
`fire_dispatch(service, contact_id, send_id) -> None` — Supervised fire-and-forget dispatch — strong-ref set + done-callback that · `apps/potential/services/doctor_dispatch.py:147`
`fire_forward(service, contact_id, verdict_payload) -> None` — ф6 T8: supervised f&f donor-slice forward — mirrors `fire_dispatch`. The · `apps/potential/services/doctor_dispatch.py:172`

## flight
`flight_entry_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:286`
`flight_reschedule_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:301`
`flight_reschedule_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:294`

## fold
`fold_card_states(events, now, block) -> FoldedStates` — Fold all track states: 4 common tracks + 4 per-stage Track B boxes. · `apps/potential/services/track_state/fold.py:199`
`fold_report_contact(contact, events, now) -> CandidateRow` · `apps/potential/services/report/contact_fold.py:15`

## for
`for_performer(performer) -> Conversation` — This performer's current round, or an empty one when he has none. · `apps/potential/services/track_state/conversation_state.py:87`
`for_performer(performer) -> QuestionState` — This performer's latest question, or an empty state when he has none. · `apps/potential/services/track_state/question_state.py:107`

## format
`format_candidate_state_lines(row, today, filter_) -> list[str]` · `apps/potential/features/potential_pipeline/render/formatting.py:227`
`format_candidate_view(row, today, filter_) -> CandidateListView | None` · `apps/potential/features/potential_pipeline/render/formatting.py:134`
`format_card_header(contact, phones) -> str` — Multi-line top block per main-card.md. Hides empty fields. · `apps/potential/features/potential_pipeline/render/formatting.py:284`
`format_date_with_relative(emoji, target, today, warn) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:56`
`format_full_text_block(full_ru, full_uz) -> str` — Return `<blockquote expandable>{converted}</blockquote>` or `""`. · `apps/potential/features/potential_pipeline/render/full_text_block.py:15`
`format_list_name(raw) -> str` · `apps/potential/features/potential_pipeline/render/name_format.py:8`
`format_relative_suffix(days_delta, warn) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:45`

## get
`get(passport_id) -> PassportRecord | None` · `apps/potential/repositories/passport_repo.py:119`
`get(telegram_id) -> bool | None` — Cached flag. None = no key yet (cold cache → caller treats as unlocked). · `apps/potential/repositories/redis_obzvon_lock.py:28`
`get(telegram_id) -> list[CandidateRow] | None` · `apps/potential/services/list_cache.py:44`
`get_active_ids(telegram_id) -> dict[int, str | None]` · `apps/potential/repositories/contact_potential_repo.py:96`
`get_active_ids(telegram_id) -> dict[int, str | None]` · `apps/potential/repositories/protocols.py:126`
`get_active_manager_names() -> list[str]` · `apps/potential/repositories/protocols.py:92`
`get_active_manager_names() -> list[str]` — Pseudonyms of every active pipeline operator (manager/trainee) — the · `apps/potential/repositories/report_repo.py:87`
`get_batch_for_contacts(contact_ids) -> dict[int, list[CandidateEvent]]` · `apps/potential/repositories/candidate_events_repo.py:278`
`get_batch_for_contacts(contact_ids) -> dict[int, list[CandidateEvent]]` · `apps/potential/repositories/protocols.py:76`
`get_counts_by_category(telegram_id) -> dict[FilterCategory, int]` — S1b: all zeros (S7 wires real predicates so callers are consistent). · `apps/potential/repositories/candidate_events_repo.py:300`
`get_counts_by_category(telegram_id) -> dict[FilterCategory, int]` · `apps/potential/repositories/protocols.py:81`
`get_filter_counts(telegram_id) -> dict[FilterCategory, int]` — S2 stub: zero per category. S7 implements with COUNT(*) FILTER. · `apps/potential/repositories/contact_potential_repo.py:74`
`get_filter_counts(telegram_id) -> dict[FilterCategory, int]` · `apps/potential/repositories/protocols.py:110`
`get_for_contact(contact_id) -> list[CandidateEvent]` · `apps/potential/repositories/candidate_events_repo.py:263`
`get_for_contact(contact_id) -> list[CandidateEvent]` · `apps/potential/repositories/protocols.py:71`
`get_handler_state(tid) -> tuple[int | None, PotentialUIState]` — Read main_msg_id + UI state in one Redis round-trip (S22d §19). · `apps/potential/repositories/redis_potential_session.py:92`
`get_missing_anketa_fields(contact, has_phones) -> list[str]` — S32: return list of missing required fields (8-field validation). · `apps/potential/features/potential_pipeline/render/main_card.py:172`
`get_page(telegram_id, filter_, offset, limit) -> list[ContactRow]` — One SQL, partial index `idx_contacts_pipeline_active` picks rows. · `apps/potential/repositories/contact_potential_repo.py:35`
`get_page(telegram_id, filter_, offset, limit) -> list[ContactRow]` · `apps/potential/repositories/protocols.py:101`
`get_program_type(contact_id) -> str | None` — Current persisted program_type (NULL until the first choice). · `apps/potential/repositories/contact_potential_repo.py:126`
`get_program_type(contact_id) -> str | None` · `apps/potential/repositories/protocols.py:142`
`get_report_contacts(window_start, window_end) -> list[ReportContactRow]` · `apps/potential/repositories/protocols.py:88`
`get_report_contacts(window_start, window_end) -> list[ReportContactRow]` · `apps/potential/repositories/report_repo.py:35`
`get_thread_msg_id(tid, contact_id, performer) -> int | None` — The thread message id on screen, or None when none is. · `apps/potential/repositories/redis_potential_session.py:140`
`get_ui_state(tid) -> PotentialUIState` · `apps/potential/repositories/redis_potential_session.py:86`

## global
`global_stop_on_doctor_rejection(contact_id, telegram_id, rejection_date, full_ru, full_uz, doctor_event_id, card) -> list[int]` · `apps/potential/services/analysis_service.py:475`
`global_stop_on_doctor_rejection(contact_id, telegram_id, rejection_date, full_ru, full_uz, doctor_event_id, card) -> list[int]` · `apps/potential/services/protocols.py:376`

## handle
`handle_confirm_callback(cb, state, bot, process_manager) -> CliSaveContext | None` · `apps/potential/flows/text_input_cli.py:526`
`handle_edit_callback(cb, state) -> None` · `apps/potential/flows/text_input_cli.py:491`

## has
`has(events, etype) -> bool` · `apps/potential/services/report/event_query.py:64`
`has_candidates_in_pipeline(telegram_id) -> bool` — True if the trainee has any active (hot/warm) pipeline contacts. · `apps/potential/repositories/contact_potential_repo.py:20`
`has_candidates_in_pipeline(telegram_id) -> bool` · `apps/potential/repositories/protocols.py:99`

## header
`header(description, end_iso) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:28`
`header(end_iso, description) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:49`
`header(expected_iso) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:26`
`header(start_iso) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:87`
`header(total, filter_label, matched) -> str` — Phase S11 header. Without filter: '📋 Потенциальные (N)' (legacy). · `apps/potential/features/potential_pipeline/templates/list.py:34`
`header_date_phrase(today) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:37`
`header_today(header_date, shown, total) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:61`
`header_with_extension(description, end_iso, count_word) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:35`
`header_with_extension(end_iso, description, count_word) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:56`
`header_with_extension(expected_iso, count_word) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:33`
`header_with_filter(header_date, shown, total) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:65`

## insert
`insert(contact_id, manager_id, facts, confirm_msg_id) -> int` — Open the trace; returns the row id the caller deletes on success. · `apps/potential/repositories/unfinished_confirms_repo.py:55`
`insert(contact_id, surname, given_name, patronymic, dob, passport_no, doc_type, mrz, telegram_file_id, file_row_id, created_by, conn) -> int` — INSERT one passport row; `conn` lets PassportApplyService run this · `apps/potential/repositories/passport_repo.py:71`

## invalidate
`invalidate(telegram_id) -> None` · `apps/potential/services/list_cache.py:56`
`invalidate(telegram_id) -> None` — Drop this trainee's cached rows — forces a fresh fold + `now` refresh. · `apps/potential/services/list_service.py:110`
`invalidate(telegram_id) -> None` — Drop this trainee's cached folded rows (force a fresh fold). · `apps/potential/services/protocols.py:31`

## is
`is_a_active(period, coke) -> bool` · `apps/potential/services/track_state/priority.py:15`
`is_any_track_active(card) -> bool` · `apps/potential/features/potential_pipeline/render/main_card.py:290`
`is_d_active(td) -> bool` · `apps/potential/services/track_state/priority.py:19`
`is_d_flight(td) -> bool` · `apps/potential/services/track_state/priority.py:25`
`is_donor_rejected(events) -> bool` — True when the LATEST 🥼🥼 verdict is a rejection (B10 block / B5 · `apps/potential/services/track_state/effective_program.py:38`
`is_obzvon_locked(telegram_id) -> bool` — O(1) cached read. Cold cache (None) → unlocked (edge j). · `apps/potential/services/obzvon_gate_service.py:74`
`is_overdue(folded, now) -> bool` — A girl is overdue if any OPEN stage's due date is past `now`. · `apps/potential/services/report/girl_sort.py:133`
`is_track_d_active(card) -> bool` · `apps/potential/features/potential_pipeline/render/main_card.py:195`

## lab
`lab_came(contact_id, send_id, came_on) -> None` · `apps/potential/adapters/lab_sink.py:114`
`lab_message(contact_id, send_id, text_uz, text_ru, file_ids, reply_to_message_id, created_by) -> None` · `apps/potential/adapters/lab_sink.py:228`
`lab_no_show(contact_id, send_id, on_date) -> None` · `apps/potential/adapters/lab_sink.py:122`
`lab_no_show_fact() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:623`
`lab_not_loaded(lab_id) -> str` · `apps/potential/mcp_producer_messages.py:62`
`lab_unknown(lab_id) -> str` · `apps/potential/mcp_producer_messages.py:58`

## label
`label_age() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:34`
`label_cesarean() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:38`
`label_custom_reason() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:30`
`label_custom_reason() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:29`
`label_no_children() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:42`
`label_ready_reason() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:26`
`label_ready_reason() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:25`

## latest
`latest_donor_verdict(events) -> str | None` · `apps/potential/services/track_state/effective_program.py:20`
`latest_for_contact(contact_id) -> PassportRecord | None` · `apps/potential/repositories/passport_repo.py:126`

## llm
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:160`
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:441`
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:365`
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:295`
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:230`
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:165`
`llm_failed(original) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:217`
`llm_failed_description(original) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:222`
`llm_failed_text(telegram_id, entity_id, lang, original, normalized) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:138`

## manual
`manual_description() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:237`
`manual_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:175`
`manual_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:456`
`manual_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:380`
`manual_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:310`
`manual_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:208`
`manual_prompt_text(telegram_id, entity_id, lang) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:130`

## mark
`mark_dif_injected(contact_id, telegram_id, dif_date, previous_coke_event_id) -> int` · `apps/potential/services/dif_service.py:159`
`mark_dif_injected(contact_id, telegram_id, dif_date, previous_coke_event_id) -> int` · `apps/potential/services/protocols.py:530`
`mark_dif_skipped(contact_id, telegram_id, original_lang, normalized_by_llm, skip_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:37`
`mark_dif_skipped(contact_id, telegram_id, original_lang, normalized_by_llm, skip_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:542`
`mark_flown(contact_id, telegram_id, flight_date) -> int` · `apps/potential/services/dif_service.py:209`
`mark_flown(contact_id, telegram_id, flight_date) -> int` · `apps/potential/services/protocols.py:570`
`mark_joined_program(contact_id, telegram_id, previous_coke_event_id, previous_analysis_event_id, joined_date) -> int` — Atomically persist the `[✅ Попала в программу]` finalization. · `apps/potential/services/finale_service.py:77`
`mark_joined_program(contact_id, telegram_id, previous_coke_event_id, previous_analysis_event_id, joined_date) -> int` · `apps/potential/services/protocols.py:464`
`mark_not_flown(contact_id, telegram_id, original_lang, normalized_by_llm, not_flown_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:98`
`mark_not_flown(contact_id, telegram_id, original_lang, normalized_by_llm, not_flown_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:581`

## matches
`matches_filter(category, row) -> bool` · `apps/potential/services/track_state/filter_predicates.py:30`
`matches_sub_filter(sub, row) -> bool` · `apps/potential/services/track_state/filter_predicates.py:72`

## no
`no_candidates_yet() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:89`
`no_deviations() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:633`
`no_managers() -> str` · `apps/potential/features/potential_pipeline/templates/transfer.py:16`

## not
`not_flown_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:312`
`not_flown_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:305`

## other
`other_cancel_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:55`
`other_cancel_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:48`
`other_complete_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:44`
`other_describe_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:36`
`other_reschedule_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:66`
`other_reschedule_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:59`
`other_until_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:40`

## outcome
`outcome(contact_id, snap) -> ConfirmOutcome` — The event arms, cheapest-first: a new SENT_TO_LAB / link / · `apps/potential/services/producer_outcome.py:60`
`outcome_mismatch_banner() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:547`

## parse
`parse_date(value) -> date | None` · `apps/potential/services/report/event_query.py:104`
`parse_filter_or_default(raw) -> FilterCategory | None` · `apps/potential/services/track_state/filter_migration.py:37`
`parse_iso_date(raw) -> date` — Tolerant parser for payload date strings. · `apps/potential/services/track_state/analysis.py:44`
`parse_sub_filter_or_default(raw) -> SubFilterKind | None` · `apps/potential/services/track_state/filter_migration.py:54`

## pending
`pending_doctor_verdict(card) -> PendingDoctor | None` — Which doctor stage still awaits a conclusion, or None. · `apps/potential/services/track_state/pending_verdict.py:17`
`pending_identity_full(other_contact_id) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:664`
`pending_identity_line() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:657`

## period
`period_cancel_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:118`
`period_cancel_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:114`
`period_reschedule_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:129`
`period_reschedule_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:122`
`period_started_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:110`
`period_waiting_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:103`

## picker
`picker_title() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:711`
`picker_title() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:94`
`picker_title() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:40`
`picker_title_end_date(description_preview) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:244`
`picker_title_extend_with_preview(preview) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:117`
`picker_title_new_end(preview) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:387`
`picker_title_prolong_end_date(description_preview) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:78`
`picker_title_reschedule() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:71`
`picker_title_reschedule_with_preview(preview) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:109`
`picker_title_reschedule_with_preview(preview) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:77`
`picker_title_reschedule_with_preview(preview) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:78`
`picker_title_retake() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:71`
`picker_title_stop_with_preview(preview) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:253`

## plan
`plan_hint_for_row(row) -> tuple[str, str]` — ф6 §4.3-E: the row's remaining-plan hint as (full_ru, full_uz) Markdown, · `apps/potential/features/potential_pipeline/render/formatting.py:118`
`plan_hint_texts(steps) -> tuple[str, str]` — Render remaining steps into (full_ru, full_uz) Markdown accordion text. · `apps/potential/features/potential_pipeline/render/verdict_plan_hint.py:32`

## popup
`popup_active_tracks_block_action() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:137`
`popup_age_normal() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:85`
`popup_already_archived() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:150`
`popup_already_first_page() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:196`
`popup_already_last_page() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:200`
`popup_archive_failed() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:157`
`popup_archived() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:292`
`popup_blocked_by_rejected() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:111`
`popup_cesarean_low() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:89`
`popup_close_actions_for_other() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:151`
`popup_close_other_first() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:144`
`popup_contact_not_found() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:99`
`popup_dif_blocked_donor() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:189`
`popup_dif_blocked_surrogate_donor() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:197`
`popup_dif_cure_first() -> str` — §4.16-D: ДИФ closed until the doctor clears his cure-first plan. · `apps/potential/features/potential_pipeline/templates/main_card.py:214`
`popup_dif_surrogate_pre_entry() -> str` — f9 §4.7 (owner-APPROVED 2026-07-20): сурмама closed before analyses. · `apps/potential/features/potential_pipeline/templates/main_card.py:299`
`popup_dif_verdict_pending() -> str` — §4.16-D: ДИФ closed while the doctor verdict is still pending. · `apps/potential/features/potential_pipeline/templates/main_card.py:256`
`popup_doctor_rejected() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:206`
`popup_donor_age_limit() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:685`
`popup_donor_rejected_2nd() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:692`
`popup_door_age_surrogate() -> str` — F2-65: the surrogate door closed by age (mirrors the shipped donor pair). · `apps/potential/features/potential_pipeline/templates/main_card.py:167`
`popup_door_doctor_refused(reason) -> str` — F2-65: a door closed by a doctor's ruling — his own words, clipped to · `apps/potential/features/potential_pipeline/templates/main_card.py:158`
`popup_door_full_stop() -> str` — F2-65: the girl is finished — every dispatch-shaped action is closed. · `apps/potential/features/potential_pipeline/templates/main_card.py:178`
`popup_empty_in_category() -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:63`
`popup_extend_limit() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:124`
`popup_filter_reset() -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:70`
`popup_flight_both_doctors() -> str` — §4.16-D: сурмама+донор Вылет closed until both doctors approve. · `apps/potential/features/potential_pipeline/templates/main_card.py:248`
`popup_flight_cure_first() -> str` — §4.16-D: Вылет closed until the doctor clears his cure-first plan. · `apps/potential/features/potential_pipeline/templates/main_card.py:223`
`popup_flight_doctor2_pending() -> str` — §4.16-D: pure-donor Вылет closed until doctor 2 approves. · `apps/potential/features/potential_pipeline/templates/main_card.py:232`
`popup_flight_doctor2_rejected() -> str` — f7 T14 bug #3 (owner Q5): pure-donor Вылет closed by d2's reject. · `apps/potential/features/potential_pipeline/templates/main_card.py:240`
`popup_flight_verdict_pending() -> str` — §4.16-D: Вылет closed while the doctor verdict is still pending. · `apps/potential/features/potential_pipeline/templates/main_card.py:264`
`popup_flown() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:285`
`popup_for_cause(cause, gate) -> str` — Map a ConduitGates cause to its owner-approved toast (§4.16-D). The global · `apps/potential/features/potential_pipeline/templates/main_card.py:340`
`popup_has_children() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:96`
`popup_no_next_page() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:204`
`popup_no_prev_page() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:208`
`popup_no_ready_reason() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:78`
`popup_no_ready_reason() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:45`
`popup_nothing_to_reset() -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:45`
`popup_pre_entry_stop() -> str` — f9 §4.7 (owner-APPROVED 2026-07-20): both programs closed pre-entry. · `apps/potential/features/potential_pipeline/templates/main_card.py:307`
`popup_refreshed(time_str) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:212`
`popup_returned_to_queue() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:315`
`popup_save_failed_retry() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:118`
`popup_save_failed_retry() -> str` — Shown when an infra error (`FinaleWriteError`) blocks the write. · `apps/potential/features/potential_pipeline/templates/main_card.py:129`
`popup_search_nothing_to_reset() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:238`
`popup_search_reset() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:227`
`popup_search_too_long() -> str` · `apps/potential/features/potential_pipeline/templates/list.py:231`
`popup_session_expired() -> str` — FSM data evicted (Redis TTL / restart) while the trainee was mid-flow. · `apps/potential/features/potential_pipeline/templates/main_card.py:272`
`popup_sub_already_active() -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:56`
`popup_treatment_not_active() -> str` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:30`
`popup_validation_required(missing) -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:106`

## preconfirm
`preconfirm_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:102`
`preconfirm_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:39`

## program
`program_label(col) -> str` · `apps/potential/services/report/templates/summary.py:139`
`program_set(program) -> str` · `apps/potential/mcp_producer_messages.py:98`
`program_switched_by_doctor(contact_id, program, prev_program, motivation, created_by, dialog_id) -> int` — f7 §4.6: the doctor-decided program switch — flips the contact's · `apps/potential/adapters/doctor_sink.py:404`
`program_token(program_type) -> str` · `apps/potential/services/report/templates/detail.py:24`

## prolong
`prolong_treatment(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, new_end_date, reason) -> int` · `apps/potential/services/analysis_service.py:276`
`prolong_treatment(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, new_end_date, reason) -> int` · `apps/potential/services/protocols.py:266`

## prompt
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:136`
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:417`
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:271`
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:206`
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:141`
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:184`
`prompt() -> str` · `apps/potential/features/potential_pipeline/templates/transfer.py:12`
`prompt_addition(current_description) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:333`
`prompt_description() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:198`
`prompt_text(telegram_id, entity_id, lang) -> str` · `apps/potential/features/potential_pipeline/templates/track_c.py:93`
`prompt_treatment_supplement() -> str` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:32`

## question
`question_answer_full(question_ru, question_uz, answer_ru, answer_uz, clinician_kind) -> tuple[str, str]` — The ONE Q/A expandable composer (f9 §4.10 — rule of three at birth: · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:809`
`question_cancelled() -> str` — The cancel_doctor_question success line. · `apps/potential/mcp_producer_messages.py:199`
`question_package(contact_id) -> QuestionPackage` — fix-5 F2-68 case-1: what a doctor-bound QUESTION carries beside the · `apps/potential/services/doctor_dispatch.py:553`
`question_sent(message_id) -> str` — The ask_doctor success line — the posted question's message id. · `apps/potential/mcp_producer_messages.py:194`
`question_to_doctor() -> str` — f9 §4.10: the owner-FIXED question line wording (no counter yet). · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:568`
`question_to_doctor_days(days) -> str` — fix-5 (owner 2026-07-26): an OPEN question grows the SAME day counter · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:573`
`question_to_lab() -> str` — T12: the lab's own formal question, one rung below the doctor's. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:583`
`question_to_lab_days(days) -> str` — The same growing counter the doctor question wears — «asked once» · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:588`

## read
`read_label() -> str` — [Прочитано] — closes the round; the next message starts fresh. · `apps/potential/features/potential_pipeline/templates/thread_templates.py:19`
`read_toast() -> str` — What the press answers with. · `apps/potential/features/potential_pipeline/templates/thread_templates.py:24`

## reason
`reason_age_ru() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:52`
`reason_age_uz() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:56`
`reason_cesarean_ru() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:60`
`reason_cesarean_uz() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:64`
`reason_is_important(payload) -> bool` — F2-33: does this reason belong on the card? · `apps/potential/services/track_state/reason_flags.py:12`
`reason_no_children_ru() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:68`
`reason_no_children_uz() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:72`

## reassign
`reassign(contact_id, from_manager_id, to_manager_id) -> str` · `apps/potential/services/protocols.py:609`
`reassign(contact_id, from_manager_id, to_manager_id) -> str` · `apps/potential/services/reassign_service.py:31`

## record
`record_conveyor_treatment(contact_id, telegram_id, verdict_event_id, plan_step, original_lang, normalized_by_llm, treatment_end_date, full_ru, full_uz) -> int` — ф6 GRILL-9: a conveyor cure-first treatment — ONE ACTION_SCHEDULED · `apps/potential/services/analysis_service.py:179`
`record_conveyor_treatment(contact_id, telegram_id, verdict_event_id, plan_step, original_lang, normalized_by_llm, treatment_end_date, full_ru, full_uz) -> int` — ф6: record a conveyor cure-first treatment (one ACTION_SCHEDULED). · `apps/potential/services/protocols.py:235`
`record_donor_verdict(contact_id, telegram_id, previous_event_id, verdict, donor_expected_at, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:350`
`record_donor_verdict(contact_id, telegram_id, previous_event_id, verdict, donor_expected_at, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:300`
`record_verdict_ok(contact_id, telegram_id, previous_event_id, verdict_date) -> int` · `apps/potential/services/analysis_service.py:97`
`record_verdict_ok(contact_id, telegram_id, previous_event_id, verdict_date) -> int` · `apps/potential/services/protocols.py:213`
`record_verdict_rejected(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, full_ru, full_uz) -> tuple[int, int]` · `apps/potential/services/analysis_service.py:224`
`record_verdict_rejected(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, full_ru, full_uz) -> tuple[int, int]` · `apps/potential/services/protocols.py:251`
`record_verdict_treatment(contact_id, telegram_id, previous_analysis_event_id, original_lang, normalized_by_llm, treatment_end_date, full_ru, full_uz) -> tuple[int, int]` · `apps/potential/services/analysis_service.py:125`
`record_verdict_treatment(contact_id, telegram_id, previous_analysis_event_id, original_lang, normalized_by_llm, treatment_end_date, full_ru, full_uz) -> tuple[int, int]` · `apps/potential/services/protocols.py:222`

## register
`register() -> None` · `apps/potential/mcp_producer_tools.py:2103`
`register() -> None` · `apps/potential/mcp_tools.py:181`

## render
`render_archive_confirm(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/archive_confirm.py:82`
`render_callback_confirm(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/callback_confirm.py:121`
`render_filter_keyboard_only(bot, chat_id, message_id, active, counts, data) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:140`
`render_filter_with_list(bot, chat_id, message_id, list_text, active, counts, data, sub_filter, sub_counts) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:153`
`render_list(bot, telegram_id, data, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/list_view.py:236`
`render_main_card(bot, telegram_id, card, msg_id, webapp_url) -> None` — Phase S12 §1 — render with `parse_mode=HTML` for `<blockquote>` support. · `apps/potential/features/potential_pipeline/render/main_card.py:493`
`render_neg_event_line(ev, lang, coke) -> str` · `apps/potential/features/potential_pipeline/render/neg_event_line.py:34`
`render_search_keyboard_only(bot, chat_id, message_id, query, data) -> None` · `apps/potential/features/potential_pipeline/render/search_view.py:84`
`render_search_with_list(bot, chat_id, message_id, list_text, query, data) -> None` · `apps/potential/features/potential_pipeline/render/search_view.py:126`
`render_sub_coke(bot, telegram_id, card, state, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_coke.py:99`
`render_sub_dif(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_dif.py:96`
`render_sub_doctor_1st(bot, telegram_id, card, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_doctor_1st.py:90`
`render_sub_donor_verdict(bot, telegram_id, card, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_donor_verdict.py:98`
`render_sub_final_new(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_final_new.py:96`
`render_sub_other(bot, telegram_id, card, state, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_other.py:95`
`render_sub_period(bot, telegram_id, card, state, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_period.py:98`
`render_sub_track_a_menu(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_track_a_menu.py:99`
`render_sub_track_b_menu(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:152`
`render_sub_treatment(bot, telegram_id, card, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:98`

## repost
`repost_list_fresh(bot, session, telegram_id, old_msg_id, clutter_msg_ids, text, kb) -> int` — Re-post the LIST (pre-built text+kb) as a fresh bottom message. · `apps/potential/features/potential_pipeline/render/repost.py:100`
`repost_main_card_fresh(bot, session, telegram_id, card, old_msg_id, clutter_msg_ids, webapp_url) -> int` — Delete old card + clutter, send the card anew at the bottom, persist id. · `apps/potential/features/potential_pipeline/render/repost.py:67`

## reschedule
`reschedule_dif(contact_id, telegram_id, new_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:70`
`reschedule_dif(contact_id, telegram_id, new_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:557`
`reschedule_doctor(contact_id, telegram_id, previous_event_id, new_scheduled_date, stage, full_ru, full_uz, important) -> int` · `apps/potential/services/analysis_service.py:438`
`reschedule_doctor(contact_id, telegram_id, previous_event_id, new_scheduled_date, stage, full_ru, full_uz, important) -> int` · `apps/potential/services/protocols.py:179`
`reschedule_flight(contact_id, telegram_id, new_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:131`
`reschedule_flight(contact_id, telegram_id, new_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:596`
`reschedule_other(contact_id, telegram_id, previous_event_id, new_end_date, full_ru, full_uz, important) -> int` · `apps/potential/services/other_service.py:97`
`reschedule_other(contact_id, telegram_id, previous_event_id, new_end_date, full_ru, full_uz, important) -> int` · `apps/potential/services/protocols.py:421`
`reschedule_title() -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:47`
`reschedule_waiting(contact_id, telegram_id, previous_event_id, new_expected_date, full_ru, full_uz, important) -> int` · `apps/potential/services/period_service.py:116`
`reschedule_waiting(contact_id, telegram_id, previous_event_id, new_expected_date, full_ru, full_uz, important) -> int` · `apps/potential/services/protocols.py:103`

## rescheduled
`rescheduled(new_send_id) -> str` · `apps/potential/mcp_producer_messages.py:118`
`rescheduled_event_write_failed(new_send_id) -> str` · `apps/potential/mcp_producer_messages.py:122`

## return
`return_custom_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:318`
`return_to_queue(contact_id, telegram_id, reason_code, original_lang, normalized_by_llm, previous_event_id, full_ru, full_uz) -> int` — Atomically persist the callback finalization. Returns event id. · `apps/potential/services/callback_service.py:77`
`return_to_queue(contact_id, telegram_id, reason_code, original_lang, normalized_by_llm, previous_event_id, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:482`

## save
`save_doctor_1st_appointment(contact_id, telegram_id, scheduled_date) -> int` · `apps/potential/services/analysis_service.py:390`
`save_doctor_1st_appointment(contact_id, telegram_id, scheduled_date) -> int` · `apps/potential/services/protocols.py:346`
`save_doctor_2nd_appointment(contact_id, telegram_id, scheduled_date) -> int` · `apps/potential/services/analysis_service.py:414`
`save_doctor_2nd_appointment(contact_id, telegram_id, scheduled_date) -> int` · `apps/potential/services/protocols.py:359`
`save_main_msg_id(tid, msg_id) -> None` — Write THE main message id into the trainee key shared by both tabs. · `apps/potential/repositories/redis_potential_session.py:106`
`save_thread_msg_id(tid, contact_id, performer, msg_id) -> None` — Remember the thread message now on screen for this performer. · `apps/potential/repositories/redis_potential_session.py:130`
`save_ui_state(tid, page, filter_key, opened_contact_id, search_query, sub_filter, current_screen) -> None` · `apps/potential/repositories/redis_potential_session.py:48`
`save_waiting_other(contact_id, telegram_id, original_lang, normalized_by_llm, end_date, full_ru, full_uz) -> int` · `apps/potential/services/other_service.py:37`
`save_waiting_other(contact_id, telegram_id, original_lang, normalized_by_llm, end_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:394`
`save_waiting_period(contact_id, telegram_id, expected_date) -> int` · `apps/potential/services/period_service.py:41`
`save_waiting_period(contact_id, telegram_id, expected_date) -> int` · `apps/potential/services/protocols.py:69`

## send
`send_id_int(payload) -> int | None` — Parse `send_id` off a SENT_TO_DOCTOR payload; garbage/absent → None (never · `apps/potential/services/track_state/doctor_dispatch_fold.py:14`
`send_passport_stale(read_date) -> str` · `apps/potential/mcp_producer_messages.py:47`

## sent
`sent(send_id) -> str` · `apps/potential/mcp_producer_messages.py:69`
`sent_event_not_found(send_id) -> str` · `apps/potential/mcp_producer_messages.py:110`
`sent_event_write_failed(send_id) -> str` · `apps/potential/mcp_producer_messages.py:73`

## set
`set(telegram_id, locked) -> None` · `apps/potential/repositories/redis_obzvon_lock.py:35`
`set(telegram_id, rows) -> None` · `apps/potential/services/list_cache.py:51`
`set_current_screen(tid, screen) -> None` · `apps/potential/repositories/redis_potential_session.py:153`
`set_program_type(contact_id, program_type) -> bool` — Upsert — overwrites whenever the value differs (B7: latest choice · `apps/potential/repositories/contact_potential_repo.py:108`
`set_program_type(contact_id, program_type) -> bool` · `apps/potential/repositories/protocols.py:136`
`set_program_type(contact_id, telegram_id, program_type) -> bool` — Upsert program_type. Returns True if the column changed, False if · `apps/potential/services/analysis_service.py:599`
`set_program_type(contact_id, telegram_id, program_type) -> bool` · `apps/potential/services/protocols.py:323`

## source
`source_col() -> str` · `apps/potential/services/report/templates/summary.py:113`
`source_token(source, manually_added) -> str` · `apps/potential/services/report/templates/detail.py:36`

## start
`start(event_id) -> None` · `apps/potential/services/track_state/analysis.py:28`
`start_cli_normalization(msg, state, bot, process_manager, event_context, advisor, existing_text) -> None` · `apps/potential/flows/text_input_cli.py:199`
`start_coke(contact_id, telegram_id, start_date) -> int` · `apps/potential/services/period_service.py:92`
`start_coke(contact_id, telegram_id, start_date) -> int` · `apps/potential/services/protocols.py:92`

## stop
`stop_coke(contact_id, telegram_id, previous_event_id, stop_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:212`
`stop_coke(contact_id, telegram_id, previous_event_id, stop_date, full_ru, full_uz) -> int` · `apps/potential/services/protocols.py:148`

## subrow
`subrow_came() -> str` · `apps/potential/services/report/templates/detail.py:109`
`subrow_extension() -> str` · `apps/potential/services/report/templates/detail.py:105`
`subrow_lab_message() -> str` · `apps/potential/services/report/templates/detail.py:114`
`subrow_reschedule() -> str` · `apps/potential/services/report/templates/detail.py:101`

## summary
`summary_sheet_title() -> str` · `apps/potential/services/report/templates/summary.py:69`
`summary_to_sheets(tables) -> list[SheetSpec]` — One sheet per summary table; the first is «📊 Сводка» (the headline · `apps/potential/services/report/summary_tables.py:143`

## text
`text_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/archive_flow.py:125`
`text_prompt() -> str` · `apps/potential/features/potential_pipeline/templates/callback_flow.py:71`

## track
`track_a_empty() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:18`
`track_b_empty() -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:25`
`track_cleanup_msg_id(tid, msg_id) -> None` — Append a bot-sent message id to the /start batch-delete cleanup list. · `apps/potential/repositories/redis_potential_session.py:117`
`track_days_to_event(row, track, today) -> int` — Days-to-event for one ACTIVE track (negative = overdue). · `apps/potential/services/track_state/sort_key.py:128`

## treatment
`treatment_cancel_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:245`
`treatment_cancel_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:241`
`treatment_describe_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:155`
`treatment_done_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:223`
`treatment_end_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:166`
`treatment_prolong_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:237`
`treatment_prolong_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:230`
`treatment_supplement_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:159`

## unknown
`unknown_doc_type(doc_type) -> str` · `apps/potential/mcp_producer_messages.py:87`
`unknown_program(program, programs) -> str` · `apps/potential/mcp_producer_messages.py:54`

## unread
`unread_hint() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:538`
`unread_partner_message_events(events, event_type, direction, section) -> list[CandidateEvent]` — The generalized unseen fold (§D-4.8 + f7 Clarify 1): one pass collects · `apps/potential/services/track_state/fold.py:102`

## verdict
`verdict_label_for(verdict, has_treatment, has_retake) -> VerdictLabel | None` — Map a folded verdict + its plan to the label — ONE pure function, so the · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:780`
`verdict_label_line(label) -> str` — `**Подходит**` — bold, own line, bilingual (F2-59, owner 2026-07-27). · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:770`
`verdict_ok_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:151`
`verdict_opener(state, plan, stage) -> str` — F2-59: the BOLD outcome label that opens THIS doctor's accordion. · `apps/potential/features/potential_pipeline/render/track_line.py:68`
`verdict_rejected_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:174`
`verdict_rejected_text() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:170`

## waiting
`waiting_conclusion() -> str` — The conveyor blue 🥼 tail on dispatch day (no day counter yet). · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:610`
`waiting_conclusion_days(days) -> str` — The conveyor blue 🥼 tail with the days-waiting counter. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:615`
`waiting_results(days) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:603`

## weekday
`weekday_mismatch(input_text, iso_date) -> str | None` — Seatbelt: if the manager named a weekday that disagrees with `iso_date`, · `apps/potential/common/calendar_strip.py:73`
`weekday_short(d) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:32`

## other verbs
`accepts(previous_event_id) -> bool` · `apps/potential/services/track_state/analysis.py:34`
`add_to_pipeline_on_conn(conn, contact_id, disposition, created_by) -> int` — Write `added_to_pipeline` inside the caller's transaction. · `apps/potential/repositories/candidate_events_repo.py:153`
`ask_kind_unknown(kind, allowed) -> str` — The ask_doctor `kind` is outside the closed set — name the options. · `apps/potential/mcp_producer_messages.py:204`
`auto_stop_reason(trigger) -> str` · `apps/potential/features/potential_pipeline/templates/period_templates.py:194`
`banner(rejection_date, reason_truncated) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:479`
`blood_type_verified(contact_id, value, file_id) -> None` — Overwrite contacts.blood_type + write an idempotent audit event (ф3 §4.5). · `apps/potential/adapters/lab_sink.py:182`
`cancelled(events, reason) -> bool` · `apps/potential/services/report/event_query.py:83`
`case_brain_facts(contact_id) -> CaseBrainFacts` — The girl's DOCTOR-scope history + her donor age-gate line, as text. · `apps/potential/adapters/doctor_history.py:37`
`category_label_for_header(category_value) -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:74`
`clear_thread_msg_id(tid, contact_id, performer) -> None` — Forget one performer's thread — the message is gone from screen. · `apps/potential/repositories/redis_potential_session.py:147`
`close_pending_verdict(which) -> str` — The bilingual close-refusal shown while a doctor verdict is pending. · `apps/potential/mcp_producer_messages.py:138`
`column_headers() -> list[str]` · `apps/potential/services/report/templates/headers.py:20`
`conduit_gates_for_card(card) -> ConduitGates` — The card-scoped wire: fold-derived states + the one events-derived flag. · `apps/potential/services/program_age_block.py:303`
`conv_col() -> str` · `apps/potential/services/report/templates/summary.py:101`
`could_not_process() -> str` · `apps/potential/flows/normalizer_templates.py:10`
`days_word(n) -> str` · `apps/potential/features/potential_pipeline/render/relative_date.py:8`
`delivered(message_id) -> str` · `apps/potential/mcp_producer_messages.py:155`
`deviation_line(d) -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:640`
`dispatch_one(contact_id, send_id) -> bool` — True = SENT_TO_DOCTOR now exists (dispatched or already there). · `apps/potential/services/doctor_dispatch.py:242`
`disposition(events) -> str | None` · `apps/potential/services/report/event_query.py:97`
`doctors_line() -> str` — The `doctors:` line, or "" when the registry has nothing seeded. · `apps/potential/services/producer_state.py:61`
`entered_col() -> str` · `apps/potential/services/report/templates/summary.py:93`
`entry_token(disposition) -> str` · `apps/potential/services/report/templates/detail.py:46`
`exits_sheet_title() -> str` · `apps/potential/services/report/templates/summary.py:77`
`extension_count_suffix(n) -> str` — Plural-correct "(перенесено N раз)" suffix. · `apps/potential/features/potential_pipeline/templates/track_c.py:44`
`failure_label(col) -> str` · `apps/potential/services/report/templates/summary.py:129`
`failures_sheet_title() -> str` · `apps/potential/services/report/templates/summary.py:73`
`fallback_name_for(performer) -> str` — The header name when the DB registry has none — never an invention. · `apps/potential/features/potential_pipeline/render/thread_message.py:84`
`find_last_negative_event(events) -> CandidateEvent | None` — Find the LATEST negative event, with CONTACT_REJECTED priority. · `apps/potential/services/history_suggestion.py:168`
`flew_col() -> str` · `apps/potential/services/report/templates/summary.py:109`
`fly_ok_date() -> str` · `apps/potential/features/potential_pipeline/templates/action_prompts.py:290`
`forward_to_doctor(contact_id, verdict_payload) -> bool` — Forward her case to the NEXT doctor — ALL of the cycle's submissions · `apps/potential/services/doctor_dispatch.py:449`
`funnel_label(col) -> str` · `apps/potential/services/report/templates/summary.py:124`
`group_for_track(row, track_letter) -> PriorityGroup` · `apps/potential/services/track_state/priority.py:86`
`icon_label(category) -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:33`
`idle_label() -> str` · `apps/potential/services/report/templates/summary.py:117`
`in_window(events, window) -> list[CandidateEvent]` · `apps/potential/services/report/event_query.py:68`
`labs_lines() -> str` — The active labs, one per line — `- <id> · <name> · <address>`. · `apps/potential/services/producer_state.py:50`
`left_col() -> str` · `apps/potential/services/report/templates/summary.py:97`
`line_anketa_age_unconfirmed(age) -> str` · `apps/potential/features/potential_pipeline/templates/main_card.py:33`
`list_visible_tracks(row) -> list[str]` · `apps/potential/services/track_state/priority.py:29`
`make_flow_screen_builder(track_context) -> Callable[[int, int, Any], Awaitable[str]]` · `apps/potential/features/potential_pipeline/render/flow_screen.py:216`
`manager_col() -> str` · `apps/potential/services/report/templates/summary.py:89`
`max_id_for_contact(contact_id) -> int` — C7 outcome snapshot: 0 when the contact has no passports. · `apps/potential/repositories/passport_repo.py:138`
`min_open_action_days(row, today) -> int` — Smallest days-to-event across all ACTIVE tracks (negative = overdue). · `apps/potential/services/track_state/gate_verdict.py:24`
`neighbour_icon(row) -> str | None` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:43`
`now_bucket(item, folded) -> FunnelColumn | NowBucket | None` — Classify a girl into EXACTLY ONE current-state bucket for the `now` · `apps/potential/services/report/girl_sort.py:92`
`page_stale_confirms(pool) -> int` — Page every confirm left in flight by a dead process. Returns the count. · `apps/potential/services/stale_confirms.py:30`
`passport_unavailable(passport_id) -> str` · `apps/potential/mcp_producer_messages.py:114`
`pre_entry_decision(ruling) -> tuple[int, int | None]` — f9 §4.6 steps 1-2: append the pre-entry ruling, then land its answer · `apps/potential/adapters/doctor_sink.py:183`
`programs_sheet_title() -> str` · `apps/potential/services/report/templates/summary.py:85`
`recompute(telegram_id) -> bool` — Fold the roster, refresh the cache, return the new flag. · `apps/potential/services/obzvon_gate_service.py:79`
`reentry_tag() -> str` · `apps/potential/services/report/templates/detail.py:58`
`relative_date_phrase(days_offset) -> str` · `apps/potential/features/potential_pipeline/render/relative_date.py:14`
`remaining(doctor) -> tuple[PlanStep, ...]` — Steps not started and not done, optionally for one doctor only. · `apps/potential/services/track_state/verdict_plan.py:67`
`remove_contact_from_all_batches(redis, contact_id) -> int` — Strip `contact_id` from every trainee's persisted batch. · `apps/potential/services/batch_cleanup.py:42`
`repeat_entry_decision(contact_id, case_id, round_no, answer, when_date, note, clinician_id, clinician_kind, created_by, dialog_id, full_ru, full_uz, group_key) -> tuple[int, int | None]` — f7 §4.6: append the girl's repeat-entry ruling. f9 §4.6: when it · `apps/potential/adapters/doctor_sink.py:240`
`reply_label() -> str` — [Ответить] — binds the manager's next text to this conversation. · `apps/potential/features/potential_pipeline/templates/thread_templates.py:14`
`report_ready_caption(period_phrase) -> str` · `apps/potential/services/report/templates/caption.py:15`
`reset() -> None` · `apps/potential/services/track_state/analysis.py:40`
`resolve_date(payload) -> date | None` · `apps/potential/services/report/event_query.py:113`
`role_label_for(performer) -> str` — The bracketed role in the header — «(лаборатория)» / «(врач)». · `apps/potential/features/potential_pipeline/render/thread_message.py:77`
`row(index, name, view, state_lines, is_new, program_icon) -> str` · `apps/potential/features/potential_pipeline/templates/list.py:108`
`rows_to_cells(rows) -> list[list[object]]` · `apps/potential/services/report/detailed_rows.py:806`
`run_sweep_once() -> int` — Re-dispatch every pending collected girl (ANALYSES_COLLECTED without a · `apps/potential/services/doctor_dispatch.py:353`
`safe_fetch_card(fetcher, contact_id, telegram_id) -> PotentialCardData | None` — Returns None if the contact was deleted between clicks (graceful no-op). · `apps/potential/services/safe_fetch.py:16`
`scheduled(events, kind) -> bool` · `apps/potential/services/report/event_query.py:73`
`search(passport_no, dob, phones, exclude_contact_id) -> list[IdentityCandidate]` · `apps/potential/services/identity_search.py:149`
`show_stage2_calendar(bot, ctx, cancel_label, card_fetcher, lang, track_context, full_ru_override, full_uz_override, telegram_id, entity_id, send_new, title_text) -> Message | None` · `apps/potential/features/potential_pipeline/render/flow_screen.py:156`
`sort_report_items(items, now, folded) -> list[_Item]` · `apps/potential/services/report/girl_sort.py:183`
`sources_sheet_title() -> str` · `apps/potential/services/report/templates/summary.py:81`
`stale(older_than_s) -> list[UnfinishedConfirmRow]` — Traces older than `older_than_s` — the startup sweep's input. · `apps/potential/repositories/unfinished_confirms_repo.py:85`
`status_circle(expected, today, prev_close) -> str` · `apps/potential/features/potential_pipeline/render/track_line.py:99`
`strip_confirm_line(text) -> str` — Safety net: the normalizer prompt no longer appends a confirmation line, · `apps/potential/flows/text_input_cli.py:94`
`sub_icon(sub) -> str` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:52`
`success(name) -> str` · `apps/potential/features/potential_pipeline/templates/transfer.py:30`
`surrogate_age_blocked(age) -> str` · `apps/potential/mcp_producer_messages.py:223`
`take_snapshot(contact_id) -> OutcomeSnapshot` · `apps/potential/services/producer_outcome.py:52`
`taking_analyses() -> str` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:597`
`total_row() -> str` · `apps/potential/services/report/templates/summary.py:105`
`transfer_failed() -> str` · `apps/potential/features/potential_pipeline/templates/transfer.py:23`
`truncation_hint() -> str` — Shown when treatment description has been truncated for display. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:120`
`try_rerender_potential_card(telegram_id, contact_id, card_fetcher, session, bot, webapp_url) -> None` · `apps/potential/services/webapp_card_rerender.py:27`
`unlink(tid) -> None` — Full cleanup for deactivation procedure (architecture §18). · `apps/potential/repositories/redis_potential_session.py:156`

## types
`ActionIcon` · `apps/potential/features/potential_pipeline/render/action_icon.py:13`
`ActionPrompts` — Terse bold per-action prompts (text step) + calendar titles (date step). · `apps/potential/features/potential_pipeline/templates/action_prompts.py:30`
`AdvisorContextSource` — HISTORY + CURRENT STATE prompt block for the curator (design §4.2). · `apps/potential/services/protocols.py:618`
`AgePin` — The age frozen at the ACTIVE cycle's entry — empty until she enters. · `apps/potential/services/track_state/age_pin.py:29`
`AgeSource` · `apps/potential/services/program_age_block.py:39`
`AnalysesCancelTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:134`
`AnalysesMenuAction` — S32: submenu 🧪🥼🤒 — 4 independent stage buttons + back. · `apps/potential/features/potential_pipeline/callbacks.py:342`
`AnalysesState` · `apps/potential/models/analyses_state.py:32`
`AnalysisVerdictRecorder` — Three verdict methods on one Protocol -- trainee's verdict screen has · `apps/potential/services/protocols.py:206`
`ArchiveConfirmAction` · `apps/potential/features/potential_pipeline/handlers/archive/archive_flow.py:140`
`ArchiveFlowTemplates` — All trainee-facing texts for the [🗑 В архив] flow. · `apps/potential/features/potential_pipeline/templates/archive_flow.py:20`
`ArchiveReason` · `apps/potential/features/potential_pipeline/handlers/archive/archive_flow.py:127`
`CalendarHandoff` — Where stage 1 stashes its text and which calendar screen follows it (§37). · `apps/potential/features/potential_pipeline/handlers/confirm_flow.py:194`
`CallbackFlowTemplates` — All trainee-facing texts for the [↩️ В обзвон] flow. · `apps/potential/features/potential_pipeline/templates/callback_flow.py:19`
`CandidateEvent` — Shallow-immutable projection of one event row. · `apps/potential/models/candidate_event.py:12`
`CandidateListView` · `apps/potential/features/potential_pipeline/render/formatting.py:57`
`CandidateRow` — Fully computed row for list rendering. · `apps/potential/models/list_page.py:39`
`CardAction` · `apps/potential/features/potential_pipeline/callbacks.py:129`
`CardFetcher` · `apps/potential/services/protocols.py:40`
`CardMode` · `apps/potential/models/enums.py:157`
`CliSaveContext` · `apps/potential/flows/text_input_cli.py:134`
`CokeActiveTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:85`
`CokeExtender` · `apps/potential/services/protocols.py:160`
`CokeFinisher` · `apps/potential/services/protocols.py:134`
`CokeKind` · `apps/potential/models/period_enums.py:11`
`CokeStarter` · `apps/potential/services/protocols.py:90`
`CokeState` · `apps/potential/models/track_state.py:42`
`CokeStopTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:192`
`CokeStopper` · `apps/potential/services/protocols.py:146`
`ConduitGates` — The computed ДИФ/Вылет gate: each cause (or None=open) + the reject stop. · `apps/potential/services/program_age_block.py:132`
`ConfirmOutcome` · `apps/potential/services/producer_outcome.py:28`
`ContactActiveIdsReader` — Bulk fetch of active (hot/warm) contact ids for a trainee. · `apps/potential/repositories/protocols.py:118`
`ContactArchiver` — ArchiveService.archive_contact — atomic event + status flip + trash copy. · `apps/potential/services/protocols.py:499`
`ContactPotentialReader` — Thin reader over call_bot.contacts restricted to potential queries. · `apps/potential/repositories/protocols.py:95`
`ContactReassigner` · `apps/potential/services/protocols.py:607`
`ContactRow` — Raw contact data from SQL, before state computation. · `apps/potential/models/list_page.py:29`
`Conversation` — One performer's CURRENT round — everything after his read watermark. · `apps/potential/services/track_state/conversation_state.py:71`
`ConversationItem` — One message in a thread, either direction. · `apps/potential/services/track_state/conversation_state.py:59`
`ConversationPerformer` — WHO the manager is corresponding with. · `apps/potential/services/track_state/conversation_state.py:45`
`ConversationState` — Every performer's current round, folded once per card render. · `apps/potential/services/track_state/conversation_state.py:79`
`DetailTemplates` · `apps/potential/services/report/templates/detail.py:22`
`Deviation` — One entry in an ANALYSES_COLLECTED deviations payload (§D-4.2). A `numeric` · `apps/potential/models/analyses_state.py:12`
`DifInjector` · `apps/potential/services/protocols.py:528`
`DifRescheduler` · `apps/potential/services/protocols.py:555`
`DifSkipper` · `apps/potential/services/protocols.py:540`
`DifTrackState` · `apps/potential/models/track_state.py:86`
`Doctor1stScheduler` — Schedule a first doctor appointment — returns the event ID. · `apps/potential/services/protocols.py:342`
`Doctor1stState` · `apps/potential/models/doctor_1st_state.py:11`
`Doctor2ndScheduler` — Schedule a second doctor visit — returns the event ID. · `apps/potential/services/protocols.py:355`
`Doctor2ndState` · `apps/potential/models/doctor_2nd_state.py:11`
`DoctorRescheduleConfig` · `apps/potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py:94`
`DoctorRescheduler` · `apps/potential/services/protocols.py:177`
`DonorVerdictOkTemplates` — [✅ Подходит] → DatePicker flow strings. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:707`
`DonorVerdictRecorder` · `apps/potential/services/protocols.py:298`
`DonorVerdictRejectedTemplates` — [❌ Не подходит] → LLM text-input flow strings. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:723`
`EventBulkReader` · `apps/potential/repositories/protocols.py:74`
`EventBulkWriter` — Atomic multi-event append (transactional). · `apps/potential/repositories/protocols.py:48`
`EventReader` · `apps/potential/repositories/protocols.py:69`
`EventType` — All event_type values that may appear in candidate_events. · `apps/potential/models/enums.py:6`
`EventWriter` — Write a single event. · `apps/potential/repositories/protocols.py:19`
`EventWriterOnConn` — Write a single event on a caller-supplied connection (transactional). · `apps/potential/repositories/protocols.py:33`
`ExitColumn` · `apps/potential/services/report/enums.py:49`
`FailureColumn` · `apps/potential/services/report/enums.py:37`
`FilterCategory` — Values persisted in Redis pot:session:{tid}.filter. · `apps/potential/models/enums.py:114`
`FilterCountsReader` — Service Protocol — implemented by FilterCountsService (Phase S7). · `apps/potential/services/protocols.py:49`
`FilterMenuTemplates` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:31`
`FinalState` · `apps/potential/services/track_state/finality.py:24`
`FinalStatus` · `apps/potential/models/enums.py:150`
`FinalePreconditions` — Pure result; no behaviour, no I/O. · `apps/potential/models/finale.py:15`
`FlightRescheduler` · `apps/potential/services/protocols.py:594`
`FlownMarker` · `apps/potential/services/protocols.py:568`
`FoldedStates` — The shared track states folded from one event list, once. · `apps/potential/services/track_state/fold.py:70`
`FunnelColumn` · `apps/potential/services/report/enums.py:23`
`GateResult` — One roster fold outcome (named fields, not a positional tuple). · `apps/potential/services/obzvon_gate_service.py:42`
`GlobalStopExecutor` — Atomic doctor-rejection stop — writes ANALYSIS_RESULT + CONTACT_REJECTED · `apps/potential/services/protocols.py:368`
`HeaderTemplates` · `apps/potential/services/report/templates/headers.py:14`
`HistoryScope` — Whose slice of the SAME source (candidate_events, current cycle). The · `apps/potential/services/advisor_context.py:36`
`IdentityCandidate` · `apps/potential/services/identity_search.py:125`
`InboxItem` — One unread partner-message cluster, ready to render. · `apps/potential/features/potential_pipeline/render/inbox_items.py:28`
`InboxTemplates` — The two blue buttons under an unread partner-message item. · `apps/potential/features/potential_pipeline/templates/inbox.py:9`
`LabRow` · `apps/potential/repositories/lab_partners_reader.py:14`
`ListExpandable` · `apps/potential/features/potential_pipeline/render/formatting.py:50`
`ListPageData` · `apps/potential/models/list_page.py:81`
`ListPageFetcher` · `apps/potential/services/protocols.py:18`
`ListTemplates` · `apps/potential/features/potential_pipeline/templates/list.py:32`
`MainCardTemplates` · `apps/potential/features/potential_pipeline/templates/main_card.py:15`
`ManagerCounts` — One manager's counts for the assistant. `now` = current-stage snapshot · `apps/potential/services/pipeline_report_service.py:70`
`ManagerReason` — The manager's reason for an action, plus the brain's materiality flag. · `apps/potential/common/action_payload.py:21`
`NormalizerBannerTemplates` · `apps/potential/flows/normalizer_templates.py:8`
`NotFlownMarker` · `apps/potential/services/protocols.py:579`
`NowBucket` — The 💤 idle bucket for the `now` snapshot. Deliberately NOT a FunnelColumn · `apps/potential/services/report/girl_sort.py:84`
`OtherCancelTemplates` — Texts for the [❌ Отменить] cancel-reason TextInputWithLLMFlow. · `apps/potential/features/potential_pipeline/templates/track_c.py:180`
`OtherCanceller` · `apps/potential/services/protocols.py:436`
`OtherCompleter` · `apps/potential/services/protocols.py:407`
`OtherFlowTemplates` — Texts for the entry compound 2-stage flow ([💭 Другое] click). · `apps/potential/features/potential_pipeline/templates/track_c.py:89`
`OtherRescheduler` · `apps/potential/services/protocols.py:419`
`OtherSaver` · `apps/potential/services/protocols.py:392`
`OtherTrackState` · `apps/potential/models/track_state.py:61`
`OutcomeSnapshot` — Taken BEFORE the CONFIRMED turn; compared against after it. · `apps/potential/services/producer_outcome.py:19`
`PassportRecord` · `apps/potential/repositories/passport_repo.py:27`
`PendingIdentity` · `apps/potential/models/pending_identity.py:16`
`PeriodCancelTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:139`
`PeriodCanceller` · `apps/potential/services/protocols.py:118`
`PeriodKind` · `apps/potential/models/period_enums.py:4`
`PeriodMenuAction` · `apps/potential/features/potential_pipeline/callbacks.py:332`
`PeriodMenuTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:261`
`PeriodReschedule` · `apps/potential/services/protocols.py:101`
`PeriodState` · `apps/potential/models/track_state.py:24`
`PeriodSubAction` — Sub-card actions for Track A (Phase S4). · `apps/potential/features/potential_pipeline/callbacks.py:194`
`PeriodWaitingCompleter` · `apps/potential/services/protocols.py:78`
`PeriodWaitingSaver` · `apps/potential/services/protocols.py:67`
`PeriodWaitingTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:24`
`PlanStep` — One executable plan step, doctor-attributed, with live started/done marks. · `apps/potential/services/track_state/verdict_plan.py:46`
`PotFilterAction` — Filter-menu meta actions (Phase S7). · `apps/potential/models/enums.py:131`
`PotSearchAction` · `apps/potential/models/enums.py:144`
`PotentialCardData` · `apps/potential/models/card_data.py:43`
`PotentialUIState` · `apps/potential/repositories/redis_potential_session.py:24`
`PriorityGroup` — List grouping order (NEW first, IDLE last). · `apps/potential/models/enums.py:206`
`ProducerDialogTemplates` — 1c §4.4 — the buttonless brain-conducted 🧪 dialog frame. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:525`
`ProducerMsg` · `apps/potential/mcp_producer_messages.py:23`
`ProgramAgeBlock` · `apps/potential/services/program_age_block.py:44`
`ProgramChoiceTemplates` — 1c §4.4: the 2-button program screen is GONE (the brain sets the · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:678`
`ProgramColumn` · `apps/potential/services/report/enums.py:56`
`ProgramJoinedMarker` — FinaleService.mark_joined_program — atomic event + status='in_program' write. · `apps/potential/services/protocols.py:455`
`ProgramType` · `apps/potential/models/enums.py:108`
`ProgramTypeSetter` — Service surface for the program-choice handler. Upsert semantics — · `apps/potential/services/protocols.py:318`
`ProgramTypeWriter` — Upsert contacts.program_type via the call_bot.set_program_type RPC. · `apps/potential/repositories/protocols.py:129`
`QuestionHistory` — Which of the owner's two histories this question is living (2026-07-27). · `apps/potential/services/track_state/question_state.py:59`
`QuestionPackage` — What a doctor-bound QUESTION carries beside the card + passport (F2-68 · `apps/potential/services/doctor_dispatch.py:195`
`QuestionPerformer` — WHO was asked. A question belongs to a performer, never to «the girl» — · `apps/potential/services/track_state/question_state.py:49`
`QuestionState` — The folded question picture — the ONE source (§4.11). · `apps/potential/services/track_state/question_state.py:78`
`QuestionStateKind` — Where the girl's latest doctor question stands. · `apps/potential/services/track_state/question_state.py:69`
`QueueReturner` — ReturnToQueueService — atomic event + contact-fields write. · `apps/potential/services/protocols.py:478`
`ReasonCode` — Persisted reason codes -- renaming requires data migration (PM-1). · `apps/potential/models/enums.py:167`
`ReceiveTemplates` — 1d §D-4.3 — receive-side card lines (lab milestones + identity). · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:564`
`RejectedBannerTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:477`
`ReportCaptionTemplates` · `apps/potential/services/report/templates/caption.py:13`
`ReportContactRow` — One pipeline girl as pulled for the report (contact fields only; her · `apps/potential/models/report.py:18`
`ReportContactsReader` · `apps/potential/repositories/protocols.py:87`
`ReturnConfirmAction` · `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:130`
`ReturnReason` · `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:120`
`RowOut` · `apps/potential/services/report/detailed_rows.py:61`
`StatusGlyph` — Per-row close status glyphs (StrEnum so a cell value is still the exact · `apps/potential/services/report/enums.py:12`
`SubCardRender` — Re-render the sub-card a cancelled flow returns to (§33). · `apps/potential/features/potential_pipeline/handlers/confirm_flow.py:54`
`SubDifTemplates` · `apps/potential/features/potential_pipeline/templates/track_d.py:10`
`SubDoctor1stTemplates` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:10`
`SubDonorVerdictTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:494`
`SubFilterKind` — Sub-filter within a multi-icon FilterCategory (S22d §14). · `apps/potential/models/enums.py:190`
`SubFinalNewTemplates` · `apps/potential/features/potential_pipeline/templates/track_d.py:33`
`SubOtherTemplates` — Texts for the active "Другое" sub-card. · `apps/potential/features/potential_pipeline/templates/track_c.py:17`
`SubTreatmentTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:47`
`SummaryTables` · `apps/potential/services/report/summary_tables.py:57`
`SummaryTemplates` · `apps/potential/services/report/templates/summary.py:67`
`Table` · `apps/potential/services/report/summary_tables.py:39`
`ThreadTemplates` — The thread's two buttons and its read toast. · `apps/potential/features/potential_pipeline/templates/thread_templates.py:10`
`ThreadView` — A rendered thread message, ready to send. · `apps/potential/features/potential_pipeline/render/thread_message.py:61`
`TrackBMenuTemplates` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:8`
`TrackBStageKind` — S32: per-stage state for independent Track B stages. · `apps/potential/models/enums.py:99`
`TrackBSubAction` — Sub-card actions for Track B (Phase S5). · `apps/potential/features/potential_pipeline/callbacks.py:230`
`TrackCSubAction` — Sub-card actions for Track C (Phase S6 Phase 4). · `apps/potential/features/potential_pipeline/callbacks.py:278`
`TrackDSubAction` — Sub-card actions for Track D (Phase S16b). · `apps/potential/features/potential_pipeline/callbacks.py:305`
`TrackKind` · `apps/potential/models/enums.py:78`
`TrackLine` · `apps/potential/features/potential_pipeline/render/track_line.py:24`
`TrackStateKind` · `apps/potential/models/enums.py:85`
`TransferTemplates` · `apps/potential/features/potential_pipeline/templates/transfer.py:6`
`TreatmentCancelTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:415`
`TreatmentCanceller` · `apps/potential/services/protocols.py:279`
`TreatmentCompleter` · `apps/potential/services/protocols.py:195`
`TreatmentProlongTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:331`
`TreatmentProlonger` · `apps/potential/services/protocols.py:264`
`TreatmentState` · `apps/potential/models/treatment_state.py:11`
`UnfinishedConfirmRow` — One confirm still in flight. · `apps/potential/repositories/unfinished_confirms_repo.py:22`
`VerdictLabel` — The six outcomes the doctor accordion names in full (owner 2026-07-27). · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:740`
`VerdictPlanState` — Both doctors' latest plans folded into one attributed, mark-aware picture. · `apps/potential/services/track_state/verdict_plan.py:61`
`VerdictRejectedTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:269`
`VerdictTreatmentTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:196`

## errors
`ArchiveWriteError` — Failed to write contact_archived event + UPDATE contacts.status='archived' · `apps/potential/errors.py:54`
`CallbackQueueWriteError` — Failed to write contact_returned_to_queue + UPDATE contacts (Phase 9). · `apps/potential/errors.py:46`
`DifWriteError` — Failed to write a Track D event (dif_injected/flown + side effects). · `apps/potential/errors.py:79`
`EventNotFoundError` — CandidateEvent not found by id — lookup during flow finalization (S4+). · `apps/potential/errors.py:28`
`FinaleWriteError` — Failed to write contact_joined_program + UPDATE contacts (Phase 6). · `apps/potential/errors.py:50`
`FinalizationError` — Base for finalization transactional errors (Phase S6). · `apps/potential/errors.py:42`
`PassportDobMissingError` — fix-4 §4.9: a passport read without a DOB is not saved — the send/ · `apps/potential/errors.py:32`
`PotentialError` — Root for potential domain errors. · `apps/potential/errors.py:24`
`ReassignTargetMissingError` — Transfer target manager row no longer exists — deleted (or its telegram_id · `apps/potential/errors.py:92`
`ReassignWriteError` — Reassign transaction (UPDATE contacts + INSERT contact_reassigned) failed — · `apps/potential/errors.py:101`

## services
`AdvisorCaseHistoryReader` — DOCTOR-scope history + the donor age-gate line, for the doctor brain. · `apps/potential/adapters/doctor_history.py:28`
`AdvisorContextBuilder` · `apps/potential/services/advisor_context.py:500`
`AnalysisService` · `apps/potential/services/analysis_service.py:58`
`ArchiveService` — Atomic archive finalization for the `[🗑 В архив]` flow (Phase S6.8). · `apps/potential/services/archive_service.py:52`
`CallbackAlreadyReturned` — Return-to-queue blocked by partial UNIQUE index — already returned. · `apps/potential/errors.py:83`
`CandidateEventsRepository` · `apps/potential/repositories/candidate_events_repo.py:74`
`ContactPotentialRepository` · `apps/potential/repositories/contact_potential_repo.py:14`
`DifService` · `apps/potential/services/dif_service.py:23`
`DoctorDispatchService` — Reads the girl, routes her to her doctor, writes the SENT_TO_DOCTOR mark. · `apps/potential/services/doctor_dispatch.py:203`
`EventCandidateDoctorSink` — Insert `doctor_verdict` rows into the girl's event history. · `apps/potential/adapters/doctor_sink.py:54`
`EventCandidateLabSink` · `apps/potential/adapters/lab_sink.py:33`
`EventChain` — previous_event_id bookkeeping for one ACTION_SCHEDULED chain. · `apps/potential/services/track_state/analysis.py:14`
`FilterCountsService` · `apps/potential/services/filter_counts_service.py:44`
`FinalePreconditionsNotMet` — Finale-write blocked by stale-keyboard re-check. · `apps/potential/errors.py:65`
`FinaleService` — Track-finalization writes for the [🏁 Финал] sub-card (Phase S6.6/7). · `apps/potential/services/finale_service.py:54`
`IdentitySearchService` · `apps/potential/services/identity_search.py:143`
`LabPartnersReader` · `apps/potential/repositories/lab_partners_reader.py:23`
`ListPageService` · `apps/potential/services/list_service.py:56`
`ListRowCache` · `apps/potential/services/list_cache.py:26`
`NormalizerKillMiddleware` · `apps/potential/middleware/normalizer_kill.py:32`
`ObzvonGateService` — Roster fold → locked bool, Redis-cached. Implements libs ObzvonGateReader. · `apps/potential/services/obzvon_gate_service.py:58`
`OtherService` · `apps/potential/services/other_service.py:31`
`PassportApplyService` · `apps/potential/services/passport_service.py:36`
`PassportRepository` · `apps/potential/repositories/passport_repo.py:65`
`PeriodService` · `apps/potential/services/period_service.py:29`
`PipelineReportService` · `apps/potential/services/pipeline_report_service.py:81`
`ProducerOutcomeService` · `apps/potential/services/producer_outcome.py:38`
`ProducerStateSource` — Composes the producer first turn's code-side STATE blocks. · `apps/potential/services/producer_state.py:41`
`ReassignService` · `apps/potential/services/reassign_service.py:18`
`RedisObzvonLock` · `apps/potential/repositories/redis_obzvon_lock.py:22`
`RedisPotentialSession` · `apps/potential/repositories/redis_potential_session.py:42`
`ReportContactsRepository` · `apps/potential/repositories/report_repo.py:29`
`ReturnToQueueService` · `apps/potential/services/callback_service.py:63`
`TraineeCardService` · `apps/potential/services/card_service.py:30`
`UnfinishedConfirmsRepo` — Open · close · sweep the ✅-in-flight traces. · `apps/potential/repositories/unfinished_confirms_repo.py:47`

## constants
`AGE_STOP_BLOCKED_ACTIONS = frozenset({CardAction.PERIOD, CardAction.PERIOD_MENU, CardAc…` · `apps/potential/features/potential_pipeline/callbacks.py:150`
`CATEGORY_SUBS = {FilterCategory.TRACK_A: (SubFilterKind.COKE, SubFilterKind.…` · `apps/potential/services/track_state/filter_predicates.py:40`
`COKE_COURSE_DAYS = 21` · `apps/potential/common/constants.py:17`
`COLUMN_COUNT = HeaderTemplates.COLUMN_COUNT` · `apps/potential/services/report/display_tokens.py:50`
`DASH = '—'` · `apps/potential/services/report/templates/detail.py:19`
`DEAD_END_POPUP = {0: ListTemplates.popup_already_first_page, -1: ListTemplate…` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:21`
`DEFAULT_FILE_KIND = 'document'` · `apps/potential/services/track_state/conversation_state.py:42`
`DOCTOR_1ST_RESCHEDULE_CONFIG = DoctorRescheduleConfig(stage='doctor_1st', states=Doctor1stR…` · `apps/potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py:110`
`DOCTOR_2ND_RESCHEDULE_CONFIG = DoctorRescheduleConfig(stage='doctor_2nd', states=Doctor2ndR…` · `apps/potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py:123`
`DOC_TYPES = frozenset(get_args(PassportDocType.__value__))` · `apps/potential/repositories/passport_repo.py:19`
`DONOR_AGE_MAX_INCLUSIVE = 31` · `apps/potential/common/constants.py:8`
`FLEW_RU = '🛫 улетели'` · `apps/potential/services/report/templates/summary.py:19`
`FLEW_UZ = '🛫 uchib ketdi'` · `apps/potential/services/report/templates/summary.py:20`
`KEY_ORDER = ('passport_no', 'dob', 'phone')` · `apps/potential/models/identity.py:14`
`PAGE_SIZE = 5` · `apps/potential/common/constants.py:5`
`PASSPORT_FRESH_DAYS = 60` · `apps/potential/common/constants.py:14`
`POPUP_MAX_LEN = 200` · `apps/potential/common/constants.py:22`
`STALE_AFTER_SECONDS = 120` · `apps/potential/services/stale_confirms.py:27`
`STOP_BLOCKED_ACTIONS = frozenset({CardAction.PERIOD, CardAction.PERIOD_MENU, CardAc…` · `apps/potential/features/potential_pipeline/callbacks.py:171`
`SURROGATE_AGE_MAX_INCLUSIVE = 40` · `apps/potential/common/constants.py:10`
`THINK_HARD_LINE = "Think hard about this turn: it carries a file — read it car…` · `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:95`
`THREAD_REPOST_DEBOUNCE_S = 3.0` · `apps/potential/features/potential_pipeline/handlers/track_b/thread.py:67`
