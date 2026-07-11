# dry symbols — potential — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 0b86e504 · symbols 506 · documented 139 · undocumented 367 -->

## active
`active_circle(due, today) -> str` — Circle for an ACTIVE stage sub-card: 🟡 upcoming / 🟠 overdue. · `apps/potential/features/potential_pipeline/render/track_line.py:42`
`active_labs() -> list[LabRow]` · `apps/potential/repositories/lab_partners_reader.py:29`

## append
`append(contact_id, event_type, payload, created_by) -> int` · `apps/potential/repositories/candidate_events_repo.py:80`
`append_many(events) -> list[int]` — Atomic batch insert. · `apps/potential/repositories/candidate_events_repo.py:196`
`append_on_conn(conn, contact_id, event_type, payload, created_by) -> int` — Append an event using a caller-supplied connection. · `apps/potential/repositories/candidate_events_repo.py:113`

## apply
`apply(contact_id, surname, given_name, patronymic, dob, passport_no, doc_type, mrz, telegram_file_id, file_row_id, created_by) -> tuple[int, bool | None]` — INSERT passport row; UPDATE contacts SET name=«Фамилия Имя · `apps/potential/services/passport_service.py:33`
`apply_donor_ok_program(contact_id, telegram_id) -> None` — B5 persisted side: a 🥼🥼 approval keeps a pure 'donor' a 'donor'; · `apps/potential/services/analysis_service.py:594`

## build
`build_advisor_context(contact_id, telegram_id, scope) -> str` · `apps/potential/services/advisor_context.py:413`
`build_all_track_lines(card, today) -> list[TrackLine]` — S32 Bug 1 fix: build ALL track lines from ALL tracks. · `apps/potential/features/potential_pipeline/render/track_line.py:52`
`build_analyses_active_line(a, today, circle) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_b_stage_view.py:49`
`build_analyses_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_analyses_line.py:66`
`build_archive_confirm_keyboard(contact_id) -> InlineKeyboardMarkup` — Single `[◀ К списку]` row using the existing BACK_TO_LIST callback. · `apps/potential/features/potential_pipeline/render/archive_confirm.py:58`
`build_archive_confirm_text(card) -> str` — Header + body for the 'В архиве' confirmation card. · `apps/potential/features/potential_pipeline/render/archive_confirm.py:41`
`build_b_winner_line(row, today) -> TrackLine | None` — The active line of the B stage selected by `group_for_track(row, "B")`. · `apps/potential/features/potential_pipeline/render/track_b_stage_view.py:111`
`build_callback_confirm_keyboard(contact_id) -> InlineKeyboardMarkup` — Single `[◀ К списку]` row using the existing BACK_TO_LIST callback. · `apps/potential/features/potential_pipeline/render/callback_confirm.py:99`
`build_callback_confirm_text(card) -> str` — Header + body for the '↩️ Вернули в обзвон' confirmation card. · `apps/potential/features/potential_pipeline/render/callback_confirm.py:60`
`build_candidate_row(contact, events, now) -> CandidateRow` — Fold one contact into a fully-computed CandidateRow. · `apps/potential/services/track_state/fold.py:183`
`build_card_selection_row(data) -> list[InlineKeyboardButton]` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:49`
`build_coke_lines(coke, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_a_line.py:64`
`build_coke_track_line(coke, today, prev_close) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_a_line.py:36`
`build_detail_rows(contact, events, now, folded) -> list[RowOut]` · `apps/potential/services/report/detailed_rows.py:595`
`build_dif_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_d_line.py:18`
`build_doctor_1st_active_line(d, today, circle) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_b_stage_view.py:66`
`build_doctor_1st_lines(state, treatment, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py:28`
`build_doctor_2nd_active_line(d, today, circle) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_b_stage_view.py:81`
`build_doctor_2nd_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_doctor_2nd_line.py:20`
`build_file(start, end, kind) -> ReportFile | None` · `apps/potential/services/pipeline_report_service.py:113`
`build_filter_keyboard(active, counts, data, sub_filter, sub_counts) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/filter_view.py:65`
`build_flight_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_d_line.py:48`
`build_flow_screen_text(card, program_type, track_context, full_ru_override, full_uz_override) -> str` · `apps/potential/features/potential_pipeline/render/flow_screen.py:78`
`build_history_suggestion(events) -> Suggestion | None` — Pick the newest eligible cancellation event and wrap as a Suggestion. · `apps/potential/services/history_suggestion.py:47`
`build_idle_line(row, today) -> tuple[str, str]` · `apps/potential/features/potential_pipeline/render/idle_line.py:53`
`build_list_keyboard(data) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/list_view.py:147`
`build_list_text(data, today) -> str` · `apps/potential/features/potential_pipeline/render/list_view.py:75`
`build_main_card_header(card, program_type) -> str` · `apps/potential/features/potential_pipeline/render/header.py:48`
`build_main_card_keyboard(card, webapp_url) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/main_card.py:305`
`build_main_card_text(card) -> str` · `apps/potential/features/potential_pipeline/render/main_card.py:58`
`build_negative_event_suggestion(events) -> Suggestion | None` — Find the LATEST negative event and wrap as a Suggestion. · `apps/potential/services/history_suggestion.py:147`
`build_pagination_row(data, page_callback) -> list[InlineKeyboardButton]` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:68`
`build_pending_identity_part(card) -> str` — 1d §D-4.3: the ⚠️ «жду ответа: та же ли девушка» line + accordion — · `apps/potential/features/potential_pipeline/render/main_card.py:94`
`build_period_lines(period, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_a_line.py:123`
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
`build_sub_track_b_menu_keyboard(card) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:97`
`build_sub_track_b_menu_text(card, today) -> str` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:71`
`build_sub_treatment_keyboard(contact_id) -> InlineKeyboardMarkup` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:80`
`build_sub_treatment_text(card, now) -> str` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:46`
`build_subcard_header(card, program_type) -> str` · `apps/potential/features/potential_pipeline/render/header.py:72`
`build_summary_tables(grouped, window, folded) -> SummaryTables` · `apps/potential/services/report/summary_tables.py:156`
`build_track_a_lines(period, coke, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_a_line.py:170`
`build_track_a_list_line(period, coke, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_a_list_line.py:19`
`build_track_c_line(state) -> str` · `apps/potential/features/potential_pipeline/render/track_c_line.py:66`
`build_track_c_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_c_line.py:19`
`build_track_c_list_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_c_list_line.py:16`
`build_track_d_block(state) -> str | None` · `apps/potential/features/potential_pipeline/render/track_d_line.py:92`
`build_track_d_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_d_line.py:77`
`build_track_d_list_line(state, today) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_d_list_line.py:15`
`build_treatment_active_line(t, today, circle) -> TrackLine | None` · `apps/potential/features/potential_pipeline/render/track_b_stage_view.py:96`
`build_treatment_lines(state, today) -> list[TrackLine]` · `apps/potential/features/potential_pipeline/render/track_b_treatment_line.py:20`

## cancel
`cancel_other(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, cancel_date, full_ru, full_uz) -> int` · `apps/potential/services/other_service.py:125`
`cancel_treatment_not_treated(contact_id, telegram_id, previous_event_id, cancel_date, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:289`
`cancel_waiting_period(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, cancel_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:144`

## compact
`compact_counts(start, end) -> dict[str, ManagerCounts]` — Ready per-manager stage counts for the assistant (~300 tokens): the · `apps/potential/services/pipeline_report_service.py:274`
`compact_data(start, end, manager, name, only_overdue, only_donors) -> dict[str, Any]` — Free-text path data (§11.3): the SAME content the .xlsx is built from · `apps/potential/services/pipeline_report_service.py:191`

## complete
`complete_and_schedule(contact_id, completed_event_type, completed_payload, scheduled_event_type, scheduled_payload, created_by) -> tuple[int, int]` · `apps/potential/repositories/candidate_events_repo.py:227`
`complete_other(contact_id, telegram_id, previous_event_id, completion_date) -> int` · `apps/potential/services/other_service.py:68`
`complete_period_waiting(contact_id, telegram_id, previous_waiting_event_id, period_date) -> int` · `apps/potential/services/period_service.py:64`
`complete_treatment(contact_id, telegram_id, completion_date) -> int` · `apps/potential/services/analysis_service.py:68`

## compute
`compute_analyses(events, now) -> AnalysesState` · `apps/potential/services/track_state/compute_analyses.py:87`
`compute_card_mode(events, tracks, final, block) -> CardMode` — One source of truth for the mode dispatcher (main-card.md). · `apps/potential/services/track_state/card_mode.py:25`
`compute_coke(events, now) -> CokeState` — Pure fold for coke sub-track only. · `apps/potential/services/track_state/period.py:141`
`compute_counts(telegram_id) -> dict[FilterCategory, int]` · `apps/potential/services/filter_counts_service.py:56`
`compute_doctor_1st(events, now) -> Doctor1stState` · `apps/potential/services/track_state/compute_doctor_1st.py:24`
`compute_doctor_2nd(events, now) -> Doctor2ndState` · `apps/potential/services/track_state/compute_doctor_2nd.py:27`
`compute_effective_program(contact, events) -> str | None` · `apps/potential/features/potential_pipeline/render/program_line.py:27`
`compute_effective_program(program_type, events) -> str | None` · `apps/potential/services/track_state/effective_program.py:35`
`compute_filtered_sort_key(row, filter_, today) -> tuple[int, int, float, int]` — Filter-aware sort key: (sub_group, days_to_event, -pipeline_ts, -id). · `apps/potential/services/track_state/sort_key.py:145`
`compute_finale_preconditions(events) -> FinalePreconditions` — Return the resolved finale precondition flag + supporting event ids. · `apps/potential/services/track_state/finale_preconditions.py:55`
`compute_finality(events) -> FinalState | None` — Return the most recent finalization event, or None if still active. · `apps/potential/services/track_state/finality.py:41`
`compute_gate_verdict(row, today, entered_state_on) -> GateVerdict` — fresh / idle / overdue / clean for one roster contact. · `apps/potential/services/track_state/gate_verdict.py:44`
`compute_is_fresh_cycle(events) -> bool` · `apps/potential/services/track_state/fresh_cycle.py:30`
`compute_pending_identity(events) -> PendingIdentity | None` — The LAST IDENTITY_CHECK_PENDING not yet answered by a NEWER · `apps/potential/services/track_state/fold.py:112`
`compute_period(events, now) -> PeriodState` — Pure fold for period sub-track only. · `apps/potential/services/track_state/period.py:26`
`compute_priority_group(row) -> PriorityGroup` · `apps/potential/services/track_state/priority.py:69`
`compute_program_age_block(dob, anketa_age, effective_program, donor_rejected, today) -> ProgramAgeBlock` · `apps/potential/services/program_age_block.py:48`
`compute_sort_key(row, today) -> tuple[int, int, float, int]` — Return `(group_order, within_group_key, -pipeline_ts, -id)`. · `apps/potential/services/track_state/sort_key.py:61`
`compute_sub_counts(rows, category) -> dict[SubFilterKind, int]` · `apps/potential/services/track_state/filter_predicates.py:88`
`compute_track_b_btn_style(card, track_c, is_doctor_rejected, anketa_incomplete) -> ButtonStyle` — S32 color rules: rejected > other_active > own_active > anketa > blue. · `apps/potential/features/potential_pipeline/render/main_card.py:245`
`compute_track_c(events, now) -> OtherTrackState` · `apps/potential/services/track_state/other.py:67`
`compute_track_d(events) -> DifTrackState` · `apps/potential/services/track_state/dif.py:32`
`compute_treatment(events, now) -> TreatmentState` · `apps/potential/services/track_state/compute_treatment.py:28`
`compute_unseen_lab_msgs(events, section) -> int` — Count LAB_MESSAGE(direction="lab") rows newer than the latest · `apps/potential/services/track_state/fold.py:86`

## count
`count_active(telegram_id) -> int` — Total active pipeline contacts for trainee (no filter). · `apps/potential/repositories/contact_potential_repo.py:81`
`count_active_actions(card) -> int` — Count active actions among the 5 tracks (period, coke, analyses, DIF, flight). · `apps/potential/features/potential_pipeline/render/main_card.py:190`

## drain
`drain_pending_archive_confirm_renders() -> None` · `apps/potential/features/potential_pipeline/render/archive_confirm.py:129`
`drain_pending_callback_confirm_renders() -> None` · `apps/potential/features/potential_pipeline/render/callback_confirm.py:168`
`drain_pending_card_renders() -> None` · `apps/potential/features/potential_pipeline/render/main_card.py:503`
`drain_pending_filter_renders() -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:239`
`drain_pending_list_renders() -> None` · `apps/potential/features/potential_pipeline/render/list_view.py:260`
`drain_pending_search_renders() -> None` · `apps/potential/features/potential_pipeline/render/search_view.py:169`
`drain_pending_sub_coke_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_coke.py:161`
`drain_pending_sub_dif_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_dif.py:148`
`drain_pending_sub_doctor_1st_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_doctor_1st.py:145`
`drain_pending_sub_donor_verdict_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_donor_verdict.py:153`
`drain_pending_sub_final_new_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_final_new.py:148`
`drain_pending_sub_other_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_other.py:156`
`drain_pending_sub_period_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_period.py:158`
`drain_pending_sub_track_a_menu_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_track_a_menu.py:151`
`drain_pending_sub_track_b_menu_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:188`
`drain_pending_sub_treatment_renders() -> None` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:154`

## extend
`extend(event_id) -> None` · `apps/potential/services/track_state/analysis.py:31`
`extend_coke(contact_id, telegram_id, previous_event_id, new_start_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:237`

## fetch
`fetch_card(contact_id, telegram_id) -> PotentialCardData` · `apps/potential/services/card_service.py:40`
`fetch_page(telegram_id, filter_, page, search_query, sub_filter, counts) -> ListPageData` · `apps/potential/services/list_service.py:118`

## fire
`fire_and_forget_archive_confirm_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/archive_confirm.py:114`
`fire_and_forget_callback_confirm_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/callback_confirm.py:153`
`fire_and_forget_card_render(bot, telegram_id, card, msg_id, webapp_url) -> None` · `apps/potential/features/potential_pipeline/render/main_card.py:481`
`fire_and_forget_filter_keyboard(bot, chat_id, message_id, active, counts, data) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:185`
`fire_and_forget_filter_with_list(bot, chat_id, message_id, list_text, active, counts, data, sub_filter, sub_counts) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:209`
`fire_and_forget_list_render(bot, telegram_id, data, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/list_view.py:245`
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
`fire_and_forget_sub_track_b_menu_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:168`
`fire_and_forget_sub_treatment_render(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:134`

## fold
`fold_card_states(events, now, block) -> FoldedStates` — Fold all track states: 4 common tracks + 4 per-stage Track B boxes. · `apps/potential/services/track_state/fold.py:145`
`fold_report_contact(contact, events, now) -> CandidateRow` · `apps/potential/services/report/contact_fold.py:15`

## format
`format_candidate_state_lines(row, today, filter_) -> list[str]` · `apps/potential/features/potential_pipeline/render/formatting.py:197`
`format_candidate_view(row, today, filter_) -> CandidateListView | None` · `apps/potential/features/potential_pipeline/render/formatting.py:113`
`format_card_header(contact, phones) -> str` — Multi-line top block per main-card.md. Hides empty fields. · `apps/potential/features/potential_pipeline/render/formatting.py:254`
`format_date_with_relative(emoji, target, today, warn) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:56`
`format_full_text_block(full_ru, full_uz) -> str` — Return `<blockquote expandable>{converted}</blockquote>` or `""`. · `apps/potential/features/potential_pipeline/render/full_text_block.py:15`
`format_list_name(raw) -> str` · `apps/potential/features/potential_pipeline/render/name_format.py:8`
`format_relative_suffix(days_delta, warn) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:45`

## get
`get(passport_id) -> PassportRecord | None` · `apps/potential/repositories/passport_repo.py:119`
`get(telegram_id) -> bool | None` — Cached flag. None = no key yet (cold cache → caller treats as unlocked). · `apps/potential/repositories/redis_obzvon_lock.py:28`
`get(telegram_id) -> list[CandidateRow] | None` · `apps/potential/services/list_cache.py:44`
`get_active_ids(telegram_id) -> dict[int, str | None]` · `apps/potential/repositories/contact_potential_repo.py:96`
`get_active_manager_names() -> list[str]` — Pseudonyms of every active pipeline operator (manager/trainee) — the · `apps/potential/repositories/report_repo.py:87`
`get_batch_for_contacts(contact_ids) -> dict[int, list[CandidateEvent]]` · `apps/potential/repositories/candidate_events_repo.py:278`
`get_counts_by_category(telegram_id) -> dict[FilterCategory, int]` — S1b: all zeros (S7 wires real predicates so callers are consistent). · `apps/potential/repositories/candidate_events_repo.py:300`
`get_filter_counts(telegram_id) -> dict[FilterCategory, int]` — S2 stub: zero per category. S7 implements with COUNT(*) FILTER. · `apps/potential/repositories/contact_potential_repo.py:74`
`get_for_contact(contact_id) -> list[CandidateEvent]` · `apps/potential/repositories/candidate_events_repo.py:263`
`get_handler_state(tid) -> tuple[int | None, PotentialUIState]` — Read main_msg_id + UI state in one Redis round-trip (S22d §19). · `apps/potential/repositories/redis_potential_session.py:87`
`get_missing_anketa_fields(contact, has_phones) -> list[str]` — S32: return list of missing required fields (8-field validation). · `apps/potential/features/potential_pipeline/render/main_card.py:162`
`get_page(telegram_id, filter_, offset, limit) -> list[ContactRow]` — One SQL, partial index `idx_contacts_pipeline_active` picks rows. · `apps/potential/repositories/contact_potential_repo.py:35`
`get_program_type(contact_id) -> str | None` — Current persisted program_type (NULL until the first choice). · `apps/potential/repositories/contact_potential_repo.py:126`
`get_report_contacts(window_start, window_end) -> list[ReportContactRow]` · `apps/potential/repositories/report_repo.py:35`
`get_ui_state(tid) -> PotentialUIState` · `apps/potential/repositories/redis_potential_session.py:81`

## handle
`handle_confirm_callback(cb, state, bot, process_manager) -> CliSaveContext | None` · `apps/potential/flows/text_input_cli.py:461`
`handle_edit_callback(cb, state) -> None` · `apps/potential/flows/text_input_cli.py:426`

## has
`has(events, etype) -> bool` · `apps/potential/services/report/event_query.py:64`
`has_candidates_in_pipeline(telegram_id) -> bool` — True if the trainee has any active (hot/warm) pipeline contacts. · `apps/potential/repositories/contact_potential_repo.py:20`

## invalidate
`invalidate(telegram_id) -> None` · `apps/potential/services/list_cache.py:56`
`invalidate(telegram_id) -> None` — Drop this trainee's cached rows — forces a fresh fold + `now` refresh. · `apps/potential/services/list_service.py:110`

## is
`is_a_active(period, coke) -> bool` · `apps/potential/services/track_state/priority.py:11`
`is_any_track_active(card) -> bool` · `apps/potential/features/potential_pipeline/render/main_card.py:264`
`is_d_active(td) -> bool` · `apps/potential/services/track_state/priority.py:15`
`is_d_flight(td) -> bool` · `apps/potential/services/track_state/priority.py:21`
`is_donor_rejected(events) -> bool` — True when the LATEST 🥼🥼 verdict is a rejection (B10 block / B5 · `apps/potential/services/track_state/effective_program.py:29`
`is_obzvon_locked(telegram_id) -> bool` — O(1) cached read. Cold cache (None) → unlocked (edge j). · `apps/potential/services/obzvon_gate_service.py:74`
`is_overdue(folded, now) -> bool` — A girl is overdue if any OPEN stage's due date is past `now`. · `apps/potential/services/report/girl_sort.py:133`
`is_track_d_active(card) -> bool` · `apps/potential/features/potential_pipeline/render/main_card.py:185`

## lab
`lab_came(contact_id, send_id, came_on) -> None` · `apps/potential/adapters/lab_sink.py:98`
`lab_message(contact_id, send_id, text_uz, text_ru, file_ids, reply_to_message_id, created_by) -> None` · `apps/potential/adapters/lab_sink.py:155`
`lab_no_show(contact_id, send_id, on_date) -> None` · `apps/potential/adapters/lab_sink.py:106`

## latest
`latest_donor_verdict(events) -> str | None` · `apps/potential/services/track_state/effective_program.py:20`
`latest_for_contact(contact_id) -> PassportRecord | None` · `apps/potential/repositories/passport_repo.py:126`

## mark
`mark_dif_injected(contact_id, telegram_id, dif_date, previous_coke_event_id) -> int` · `apps/potential/services/dif_service.py:159`
`mark_dif_skipped(contact_id, telegram_id, original_lang, normalized_by_llm, skip_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:37`
`mark_flown(contact_id, telegram_id, flight_date) -> int` · `apps/potential/services/dif_service.py:209`
`mark_joined_program(contact_id, telegram_id, previous_coke_event_id, previous_analysis_event_id, joined_date) -> int` — Atomically persist the `[✅ Попала в программу]` finalization. · `apps/potential/services/finale_service.py:77`
`mark_not_flown(contact_id, telegram_id, original_lang, normalized_by_llm, not_flown_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:98`

## matches
`matches_filter(category, row) -> bool` · `apps/potential/services/track_state/filter_predicates.py:30`
`matches_sub_filter(sub, row) -> bool` · `apps/potential/services/track_state/filter_predicates.py:72`

## parse
`parse_date(value) -> date | None` · `apps/potential/services/report/event_query.py:104`
`parse_filter_or_default(raw) -> FilterCategory | None` · `apps/potential/services/track_state/filter_migration.py:37`
`parse_iso_date(raw) -> date` — Tolerant parser for payload date strings. · `apps/potential/services/track_state/analysis.py:44`
`parse_sub_filter_or_default(raw) -> SubFilterKind | None` · `apps/potential/services/track_state/filter_migration.py:54`

## record
`record_donor_verdict(contact_id, telegram_id, previous_event_id, verdict, donor_expected_at, original_lang, normalized_by_llm, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:323`
`record_verdict_ok(contact_id, telegram_id, previous_event_id, verdict_date) -> int` · `apps/potential/services/analysis_service.py:93`
`record_verdict_rejected(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, full_ru, full_uz) -> tuple[int, int]` · `apps/potential/services/analysis_service.py:175`
`record_verdict_treatment(contact_id, telegram_id, previous_analysis_event_id, original_lang, normalized_by_llm, treatment_end_date, full_ru, full_uz) -> tuple[int, int]` · `apps/potential/services/analysis_service.py:121`

## register
`register() -> None` · `apps/potential/mcp_producer_tools.py:1171`
`register() -> None` · `apps/potential/mcp_tools.py:181`

## render
`render_archive_confirm(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/archive_confirm.py:82`
`render_callback_confirm(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/callback_confirm.py:121`
`render_filter_keyboard_only(bot, chat_id, message_id, active, counts, data) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:140`
`render_filter_with_list(bot, chat_id, message_id, list_text, active, counts, data, sub_filter, sub_counts) -> None` · `apps/potential/features/potential_pipeline/render/filter_view.py:153`
`render_list(bot, telegram_id, data, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/list_view.py:214`
`render_main_card(bot, telegram_id, card, msg_id, webapp_url) -> None` — Phase S12 §1 — render with `parse_mode=HTML` for `<blockquote>` support. · `apps/potential/features/potential_pipeline/render/main_card.py:447`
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
`render_sub_track_b_menu(bot, telegram_id, card, msg_id) -> None` · `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py:136`
`render_sub_treatment(bot, telegram_id, card, msg_id, now) -> None` · `apps/potential/features/potential_pipeline/render/sub_treatment.py:98`

## repost
`repost_list_fresh(bot, session, telegram_id, old_msg_id, clutter_msg_ids, text, kb) -> int` — Re-post the LIST (pre-built text+kb) as a fresh bottom message. · `apps/potential/features/potential_pipeline/render/repost.py:100`
`repost_main_card_fresh(bot, session, telegram_id, card, old_msg_id, clutter_msg_ids, webapp_url) -> int` — Delete old card + clutter, send the card anew at the bottom, persist id. · `apps/potential/features/potential_pipeline/render/repost.py:67`

## reschedule
`reschedule_dif(contact_id, telegram_id, new_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:70`
`reschedule_doctor(contact_id, telegram_id, previous_event_id, new_scheduled_date, stage, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:411`
`reschedule_flight(contact_id, telegram_id, new_date, full_ru, full_uz) -> int` · `apps/potential/services/dif_service.py:131`
`reschedule_other(contact_id, telegram_id, previous_event_id, new_end_date, full_ru, full_uz) -> int` · `apps/potential/services/other_service.py:96`
`reschedule_treatment(contact_id, telegram_id, previous_event_id, new_end_date, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:260`
`reschedule_waiting(contact_id, telegram_id, previous_event_id, new_expected_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:115`

## save
`save_doctor_1st_appointment(contact_id, telegram_id, scheduled_date) -> int` · `apps/potential/services/analysis_service.py:363`
`save_doctor_2nd_appointment(contact_id, telegram_id, scheduled_date) -> int` · `apps/potential/services/analysis_service.py:387`
`save_main_msg_id(tid, msg_id) -> None` — Write THE main message id into the trainee key shared by both tabs. · `apps/potential/repositories/redis_potential_session.py:101`
`save_ui_state(tid, page, filter_key, opened_contact_id, search_query, sub_filter, current_screen) -> None` · `apps/potential/repositories/redis_potential_session.py:43`
`save_waiting_other(contact_id, telegram_id, original_lang, normalized_by_llm, end_date, full_ru, full_uz) -> int` · `apps/potential/services/other_service.py:36`
`save_waiting_period(contact_id, telegram_id, expected_date) -> int` · `apps/potential/services/period_service.py:40`

## set
`set(telegram_id, locked) -> None` · `apps/potential/repositories/redis_obzvon_lock.py:35`
`set(telegram_id, rows) -> None` · `apps/potential/services/list_cache.py:51`
`set_current_screen(tid, screen) -> None` · `apps/potential/repositories/redis_potential_session.py:120`
`set_program_type(contact_id, program_type) -> bool` — Upsert — overwrites whenever the value differs (B7: latest choice · `apps/potential/repositories/contact_potential_repo.py:108`
`set_program_type(contact_id, telegram_id, program_type) -> bool` — Upsert program_type. Returns True if the column changed, False if · `apps/potential/services/analysis_service.py:568`

## start
`start(event_id) -> None` · `apps/potential/services/track_state/analysis.py:28`
`start_cli_normalization(msg, state, bot, process_manager, event_context, advisor, existing_text) -> None` · `apps/potential/flows/text_input_cli.py:145`
`start_coke(contact_id, telegram_id, start_date) -> int` · `apps/potential/services/period_service.py:91`

## track
`track_cleanup_msg_id(tid, msg_id) -> None` — Append a bot-sent message id to the /start batch-delete cleanup list. · `apps/potential/repositories/redis_potential_session.py:112`
`track_days_to_event(row, track, today) -> int` — Days-to-event for one ACTIVE track (negative = overdue). · `apps/potential/services/track_state/sort_key.py:128`

## other verbs
`accepts(previous_event_id) -> bool` · `apps/potential/services/track_state/analysis.py:34`
`add_to_pipeline_on_conn(conn, contact_id, disposition, created_by) -> int` — Write `added_to_pipeline` inside the caller's transaction. · `apps/potential/repositories/candidate_events_repo.py:153`
`analyses_collected(contact_id, send_id, collected_on, deviations) -> None` · `apps/potential/adapters/lab_sink.py:116`
`archive_contact(contact_id, telegram_id, reason_code, criteria_matched, original_lang, normalized_by_llm, full_ru, full_uz) -> int` — Atomically persist the `[🗑 В архив]` finalization. Returns event id. · `apps/potential/services/archive_service.py:74`
`cancelled(events, reason) -> bool` · `apps/potential/services/report/event_query.py:83`
`days_word(n) -> str` · `apps/potential/features/potential_pipeline/render/relative_date.py:8`
`delete_cli_messages(bot, chat_id, cli_msg_ids) -> None` · `apps/potential/flows/text_input_cli.py:638`
`disposition(events) -> str | None` · `apps/potential/services/report/event_query.py:97`
`find_last_negative_event(events) -> CandidateEvent | None` — Find the LATEST negative event, with CONTACT_REJECTED priority. · `apps/potential/services/history_suggestion.py:168`
`finish_coke(contact_id, telegram_id, previous_event_id, end_date) -> int` · `apps/potential/services/period_service.py:180`
`global_stop_on_doctor_rejection(contact_id, telegram_id, rejection_date, full_ru, full_uz, doctor_event_id, card) -> list[int]` · `apps/potential/services/analysis_service.py:444`
`group_for_track(row, track_letter) -> PriorityGroup` · `apps/potential/services/track_state/priority.py:43`
`header_date_phrase(today) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:37`
`in_window(events, window) -> list[CandidateEvent]` · `apps/potential/services/report/event_query.py:68`
`insert(contact_id, surname, given_name, patronymic, dob, passport_no, doc_type, mrz, telegram_file_id, file_row_id, created_by, conn) -> int` — INSERT one passport row; `conn` lets PassportApplyService run this · `apps/potential/repositories/passport_repo.py:71`
`list_visible_tracks(row) -> list[str]` · `apps/potential/services/track_state/priority.py:25`
`make_flow_screen_builder(track_context) -> Callable[[int, int, Any], Awaitable[str]]` · `apps/potential/features/potential_pipeline/render/flow_screen.py:211`
`max_id_for_contact(contact_id) -> int` — C7 outcome snapshot: 0 when the contact has no passports. · `apps/potential/repositories/passport_repo.py:138`
`min_open_action_days(row, today) -> int` — Smallest days-to-event across all ACTIVE tracks (negative = overdue). · `apps/potential/services/track_state/gate_verdict.py:24`
`neighbour_icon(row) -> str | None` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:43`
`now_bucket(item, folded) -> FunnelColumn | NowBucket | None` — Classify a girl into EXACTLY ONE current-state bucket for the `now` · `apps/potential/services/report/girl_sort.py:92`
`outcome(contact_id, snap) -> ConfirmOutcome` — The event arms, cheapest-first: a new SENT_TO_LAB / link / · `apps/potential/services/producer_outcome.py:60`
`prolong_treatment(contact_id, telegram_id, previous_event_id, original_lang, normalized_by_llm, new_end_date, full_ru, full_uz) -> int` · `apps/potential/services/analysis_service.py:227`
`reassign(contact_id, from_manager_id, to_manager_id) -> str` · `apps/potential/services/reassign_service.py:31`
`recompute(telegram_id) -> bool` — Fold the roster, refresh the cache, return the new flag. · `apps/potential/services/obzvon_gate_service.py:79`
`relative_date_phrase(days_offset) -> str` · `apps/potential/features/potential_pipeline/render/relative_date.py:14`
`remove_contact_from_all_batches(redis, contact_id) -> int` — Strip `contact_id` from every trainee's persisted batch. · `apps/potential/services/batch_cleanup.py:42`
`reset() -> None` · `apps/potential/services/track_state/analysis.py:40`
`resolve_date(payload) -> date | None` · `apps/potential/services/report/event_query.py:113`
`return_to_queue(contact_id, telegram_id, reason_code, original_lang, normalized_by_llm, previous_event_id, full_ru, full_uz) -> int` — Atomically persist the callback finalization. Returns event id. · `apps/potential/services/callback_service.py:77`
`rows_to_cells(rows) -> list[list[object]]` · `apps/potential/services/report/detailed_rows.py:770`
`safe_fetch_card(fetcher, contact_id, telegram_id) -> PotentialCardData | None` — Returns None if the contact was deleted between clicks (graceful no-op). · `apps/potential/services/safe_fetch.py:16`
`scheduled(events, kind) -> bool` · `apps/potential/services/report/event_query.py:73`
`search(passport_no, dob, phones, exclude_contact_id) -> list[IdentityCandidate]` · `apps/potential/services/identity_search.py:149`
`show_stage2_calendar(bot, ctx, cancel_label, card_fetcher, lang, track_context, full_ru_override, full_uz_override, telegram_id, entity_id, send_new, title_text) -> Message | None` · `apps/potential/features/potential_pipeline/render/flow_screen.py:151`
`sort_report_items(items, now, folded) -> list[_Item]` · `apps/potential/services/report/girl_sort.py:183`
`status_circle(expected, today, prev_close) -> str` · `apps/potential/features/potential_pipeline/render/track_line.py:32`
`stop_coke(contact_id, telegram_id, previous_event_id, stop_date, full_ru, full_uz) -> int` · `apps/potential/services/period_service.py:207`
`strip_confirm_line(text) -> str` — Safety net: the normalizer prompt no longer appends a confirmation line, · `apps/potential/flows/text_input_cli.py:90`
`summary_to_sheets(tables) -> list[SheetSpec]` — One sheet per summary table; the first is «📊 Сводка» (the headline · `apps/potential/services/report/summary_tables.py:133`
`take_snapshot(contact_id) -> OutcomeSnapshot` · `apps/potential/services/producer_outcome.py:52`
`try_rerender_potential_card(telegram_id, contact_id, card_fetcher, session, bot, webapp_url) -> None` · `apps/potential/services/webapp_card_rerender.py:27`
`unlink(tid) -> None` — Full cleanup for deactivation procedure (architecture §18). · `apps/potential/repositories/redis_potential_session.py:123`
`weekday_short(d) -> str` · `apps/potential/features/potential_pipeline/render/weekday.py:32`

## types
`ActionIcon` · `apps/potential/features/potential_pipeline/render/action_icon.py:13`
`ActionPrompts` — Terse bold per-action prompts (text step) + calendar titles (date step). · `apps/potential/features/potential_pipeline/templates/action_prompts.py:30`
`AdvisorContextSource` — HISTORY + CURRENT STATE prompt block for the curator (design §4.2). · `apps/potential/services/protocols.py:606`
`AgeSource` · `apps/potential/services/program_age_block.py:27`
`AnalysesCancelTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:133`
`AnalysesMenuAction` — S32: submenu 🧪🥼🤒 — 4 independent stage buttons + back. · `apps/potential/features/potential_pipeline/callbacks.py:321`
`AnalysesState` · `apps/potential/models/analyses_state.py:25`
`AnalysisVerdictRecorder` — Three verdict methods on one Protocol -- trainee's verdict screen has · `apps/potential/services/protocols.py:198`
`ArchiveConfirmAction` · `apps/potential/features/potential_pipeline/handlers/archive/archive_flow.py:140`
`ArchiveFlowTemplates` — All trainee-facing texts for the [🗑 В архив] flow. · `apps/potential/features/potential_pipeline/templates/archive_flow.py:20`
`ArchiveReason` · `apps/potential/features/potential_pipeline/handlers/archive/archive_flow.py:127`
`CallbackFlowTemplates` — All trainee-facing texts for the [↩️ В обзвон] flow. · `apps/potential/features/potential_pipeline/templates/callback_flow.py:19`
`CandidateEvent` — Shallow-immutable projection of one event row. · `apps/potential/models/candidate_event.py:12`
`CandidateListView` · `apps/potential/features/potential_pipeline/render/formatting.py:52`
`CandidateRow` — Fully computed row for list rendering. · `apps/potential/models/list_page.py:37`
`CardAction` · `apps/potential/features/potential_pipeline/callbacks.py:129`
`CardFetcher` · `apps/potential/services/protocols.py:38`
`CardMode` · `apps/potential/models/enums.py:138`
`CliSaveContext` · `apps/potential/flows/text_input_cli.py:133`
`CokeActiveTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:85`
`CokeExtender` · `apps/potential/services/protocols.py:155`
`CokeFinisher` · `apps/potential/services/protocols.py:129`
`CokeKind` · `apps/potential/models/period_enums.py:11`
`CokeStarter` · `apps/potential/services/protocols.py:88`
`CokeState` · `apps/potential/models/track_state.py:42`
`CokeStopTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:196`
`CokeStopper` · `apps/potential/services/protocols.py:141`
`ConfirmOutcome` · `apps/potential/services/producer_outcome.py:28`
`ContactActiveIdsReader` — Bulk fetch of active (hot/warm) contact ids for a trainee. · `apps/potential/repositories/protocols.py:118`
`ContactArchiver` — ArchiveService.archive_contact — atomic event + status flip + trash copy. · `apps/potential/services/protocols.py:487`
`ContactPotentialReader` — Thin reader over call_bot.contacts restricted to potential queries. · `apps/potential/repositories/protocols.py:95`
`ContactReassigner` · `apps/potential/services/protocols.py:595`
`ContactRow` — Raw contact data from SQL, before state computation. · `apps/potential/models/list_page.py:27`
`DetailTemplates` · `apps/potential/services/report/templates/detail.py:22`
`Deviation` — One out-of-reference parameter from an ANALYSES_COLLECTED payload · `apps/potential/models/analyses_state.py:12`
`DifInjector` · `apps/potential/services/protocols.py:516`
`DifRescheduler` · `apps/potential/services/protocols.py:543`
`DifSkipper` · `apps/potential/services/protocols.py:528`
`DifTrackState` · `apps/potential/models/track_state.py:86`
`Doctor1stScheduler` — Schedule a first doctor appointment — returns the event ID. · `apps/potential/services/protocols.py:333`
`Doctor1stState` · `apps/potential/models/doctor_1st_state.py:11`
`Doctor2ndScheduler` — Schedule a second doctor visit — returns the event ID. · `apps/potential/services/protocols.py:346`
`Doctor2ndState` · `apps/potential/models/doctor_2nd_state.py:11`
`DoctorRescheduleConfig` · `apps/potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py:93`
`DoctorRescheduler` · `apps/potential/services/protocols.py:172`
`DonorVerdictOkTemplates` — [✅ Подходит] → DatePicker flow strings. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:674`
`DonorVerdictRecorder` · `apps/potential/services/protocols.py:289`
`DonorVerdictRejectedTemplates` — [❌ Не подходит] → LLM text-input flow strings. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:690`
`EventBulkReader` · `apps/potential/repositories/protocols.py:74`
`EventBulkWriter` — Atomic multi-event append (transactional). · `apps/potential/repositories/protocols.py:48`
`EventReader` · `apps/potential/repositories/protocols.py:69`
`EventType` — All event_type values that may appear in candidate_events. · `apps/potential/models/enums.py:6`
`EventWriter` — Write a single event. · `apps/potential/repositories/protocols.py:19`
`EventWriterOnConn` — Write a single event on a caller-supplied connection (transactional). · `apps/potential/repositories/protocols.py:33`
`ExitColumn` · `apps/potential/services/report/enums.py:49`
`FailureColumn` · `apps/potential/services/report/enums.py:37`
`FilterCategory` — Values persisted in Redis pot:session:{tid}.filter. · `apps/potential/models/enums.py:95`
`FilterCountsReader` — Service Protocol — implemented by FilterCountsService (Phase S7). · `apps/potential/services/protocols.py:47`
`FilterMenuTemplates` · `apps/potential/features/potential_pipeline/templates/filter_menu.py:31`
`FinalState` · `apps/potential/services/track_state/finality.py:24`
`FinalStatus` · `apps/potential/models/enums.py:131`
`FinalePreconditions` — Pure result; no behaviour, no I/O. · `apps/potential/models/finale.py:15`
`FlightRescheduler` · `apps/potential/services/protocols.py:582`
`FlownMarker` · `apps/potential/services/protocols.py:556`
`FoldedStates` — The shared track states folded from one event list, once. · `apps/potential/services/track_state/fold.py:61`
`FunnelColumn` · `apps/potential/services/report/enums.py:23`
`GateResult` — One roster fold outcome (named fields, not a positional tuple). · `apps/potential/services/obzvon_gate_service.py:42`
`GlobalStopExecutor` — Atomic doctor-rejection stop — writes ANALYSIS_RESULT + CONTACT_REJECTED · `apps/potential/services/protocols.py:359`
`HeaderTemplates` · `apps/potential/services/report/templates/headers.py:14`
`HistoryScope` — Whose slice of the SAME source (candidate_events, current cycle). The · `apps/potential/services/advisor_context.py:31`
`IdentityCandidate` · `apps/potential/services/identity_search.py:125`
`LabRow` · `apps/potential/repositories/lab_partners_reader.py:14`
`ListExpandable` · `apps/potential/features/potential_pipeline/render/formatting.py:45`
`ListPageData` · `apps/potential/models/list_page.py:74`
`ListPageFetcher` · `apps/potential/services/protocols.py:16`
`ListTemplates` · `apps/potential/features/potential_pipeline/templates/list.py:32`
`MainCardTemplates` · `apps/potential/features/potential_pipeline/templates/main_card.py:10`
`ManagerCounts` — One manager's counts for the assistant. `now` = current-stage snapshot · `apps/potential/services/pipeline_report_service.py:70`
`NormalizerBannerTemplates` · `apps/potential/flows/normalizer_templates.py:8`
`NotFlownMarker` · `apps/potential/services/protocols.py:567`
`NowBucket` — The 💤 idle bucket for the `now` snapshot. Deliberately NOT a FunnelColumn · `apps/potential/services/report/girl_sort.py:84`
`OtherCancelTemplates` — Texts for the [❌ Отменить] cancel-reason TextInputWithLLMFlow. · `apps/potential/features/potential_pipeline/templates/track_c.py:184`
`OtherCanceller` · `apps/potential/services/protocols.py:424`
`OtherCompleter` · `apps/potential/services/protocols.py:398`
`OtherFlowTemplates` — Texts for the entry compound 2-stage flow ([💭 Другое] click). · `apps/potential/features/potential_pipeline/templates/track_c.py:89`
`OtherRescheduler` · `apps/potential/services/protocols.py:410`
`OtherSaver` · `apps/potential/services/protocols.py:383`
`OtherTrackState` · `apps/potential/models/track_state.py:61`
`OutcomeSnapshot` — Taken BEFORE the CONFIRMED turn; compared against after it. · `apps/potential/services/producer_outcome.py:19`
`PassportRecord` · `apps/potential/repositories/passport_repo.py:27`
`PendingIdentity` · `apps/potential/models/pending_identity.py:16`
`PeriodCancelTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:139`
`PeriodCanceller` · `apps/potential/services/protocols.py:113`
`PeriodKind` · `apps/potential/models/period_enums.py:4`
`PeriodMenuAction` · `apps/potential/features/potential_pipeline/callbacks.py:311`
`PeriodMenuTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:268`
`PeriodReschedule` · `apps/potential/services/protocols.py:99`
`PeriodState` · `apps/potential/models/track_state.py:24`
`PeriodSubAction` — Sub-card actions for Track A (Phase S4). · `apps/potential/features/potential_pipeline/callbacks.py:173`
`PeriodWaitingCompleter` · `apps/potential/services/protocols.py:76`
`PeriodWaitingSaver` · `apps/potential/services/protocols.py:65`
`PeriodWaitingTemplates` · `apps/potential/features/potential_pipeline/templates/period_templates.py:24`
`PotFilterAction` — Filter-menu meta actions (Phase S7). · `apps/potential/models/enums.py:112`
`PotSearchAction` · `apps/potential/models/enums.py:125`
`PotentialCardData` · `apps/potential/models/card_data.py:41`
`PotentialUIState` · `apps/potential/repositories/redis_potential_session.py:24`
`PriorityGroup` — List grouping order (NEW first, IDLE last). · `apps/potential/models/enums.py:187`
`ProducerDialogTemplates` — 1c §4.4 — the buttonless brain-conducted 🧪 dialog frame. · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:544`
`ProducerMsg` · `apps/potential/mcp_producer_messages.py:19`
`ProgramAgeBlock` · `apps/potential/services/program_age_block.py:32`
`ProgramChoiceTemplates` — 1c §4.4: the 2-button program screen is GONE (the brain sets the · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:645`
`ProgramColumn` · `apps/potential/services/report/enums.py:56`
`ProgramJoinedMarker` — FinaleService.mark_joined_program — atomic event + status='in_program' write. · `apps/potential/services/protocols.py:443`
`ProgramType` · `apps/potential/models/enums.py:89`
`ProgramTypeSetter` — Service surface for the program-choice handler. Upsert semantics — · `apps/potential/services/protocols.py:309`
`ProgramTypeWriter` — Upsert contacts.program_type via the call_bot.set_program_type RPC. · `apps/potential/repositories/protocols.py:129`
`QueueReturner` — ReturnToQueueService — atomic event + contact-fields write. · `apps/potential/services/protocols.py:466`
`ReasonCode` — Persisted reason codes -- renaming requires data migration (PM-1). · `apps/potential/models/enums.py:148`
`ReceiveTemplates` — 1d §D-4.3 — receive-side card lines (lab milestones + identity). · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:583`
`RejectedBannerTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:496`
`ReportCaptionTemplates` · `apps/potential/services/report/templates/caption.py:13`
`ReportContactRow` — One pipeline girl as pulled for the report (contact fields only; her · `apps/potential/models/report.py:18`
`ReportContactsReader` · `apps/potential/repositories/protocols.py:87`
`ReturnConfirmAction` · `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:130`
`ReturnReason` · `apps/potential/features/potential_pipeline/handlers/callback/return_flow.py:120`
`RowOut` · `apps/potential/services/report/detailed_rows.py:61`
`StatusGlyph` — Per-row close status glyphs (StrEnum so a cell value is still the exact · `apps/potential/services/report/enums.py:12`
`SubDifTemplates` · `apps/potential/features/potential_pipeline/templates/track_d.py:10`
`SubDoctor1stTemplates` · `apps/potential/features/potential_pipeline/templates/doctor_1st_templates.py:10`
`SubDonorVerdictTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:513`
`SubFilterKind` — Sub-filter within a multi-icon FilterCategory (S22d §14). · `apps/potential/models/enums.py:171`
`SubFinalNewTemplates` · `apps/potential/features/potential_pipeline/templates/track_d.py:33`
`SubOtherTemplates` — Texts for the active "Другое" sub-card. · `apps/potential/features/potential_pipeline/templates/track_c.py:17`
`SubTreatmentTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:46`
`SummaryTables` · `apps/potential/services/report/summary_tables.py:57`
`SummaryTemplates` · `apps/potential/services/report/templates/summary.py:67`
`Table` · `apps/potential/services/report/summary_tables.py:39`
`TrackBMenuTemplates` · `apps/potential/features/potential_pipeline/templates/track_b_menu.py:8`
`TrackBStageKind` — S32: per-stage state for independent Track B stages. · `apps/potential/models/enums.py:80`
`TrackBSubAction` — Sub-card actions for Track B (Phase S5). · `apps/potential/features/potential_pipeline/callbacks.py:209`
`TrackCSubAction` — Sub-card actions for Track C (Phase S6 Phase 4). · `apps/potential/features/potential_pipeline/callbacks.py:257`
`TrackDSubAction` — Sub-card actions for Track D (Phase S16b). · `apps/potential/features/potential_pipeline/callbacks.py:284`
`TrackKind` · `apps/potential/models/enums.py:59`
`TrackLine` · `apps/potential/features/potential_pipeline/render/track_line.py:11`
`TrackStateKind` · `apps/potential/models/enums.py:66`
`TransferTemplates` · `apps/potential/features/potential_pipeline/templates/transfer.py:6`
`TreatmentCancelTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:430`
`TreatmentCanceller` · `apps/potential/services/protocols.py:270`
`TreatmentCompleter` · `apps/potential/services/protocols.py:187`
`TreatmentProlongTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:342`
`TreatmentProlonger` · `apps/potential/services/protocols.py:240`
`TreatmentRescheduler` · `apps/potential/services/protocols.py:256`
`TreatmentState` · `apps/potential/models/treatment_state.py:11`
`VerdictRejectedTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:276`
`VerdictTreatmentTemplates` · `apps/potential/features/potential_pipeline/templates/analysis_templates.py:199`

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
`AdvisorContextBuilder` · `apps/potential/services/advisor_context.py:404`
`AnalysisService` · `apps/potential/services/analysis_service.py:54`
`ArchiveService` — Atomic archive finalization for the `[🗑 В архив]` flow (Phase S6.8). · `apps/potential/services/archive_service.py:52`
`CallbackAlreadyReturned` — Return-to-queue blocked by partial UNIQUE index — already returned. · `apps/potential/errors.py:83`
`CandidateEventsRepository` · `apps/potential/repositories/candidate_events_repo.py:74`
`ContactPotentialRepository` · `apps/potential/repositories/contact_potential_repo.py:14`
`DifService` · `apps/potential/services/dif_service.py:23`
`EventCandidateLabSink` · `apps/potential/adapters/lab_sink.py:25`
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
`OtherService` · `apps/potential/services/other_service.py:30`
`PassportApplyService` · `apps/potential/services/passport_service.py:26`
`PassportRepository` · `apps/potential/repositories/passport_repo.py:65`
`PeriodService` · `apps/potential/services/period_service.py:28`
`PipelineReportService` · `apps/potential/services/pipeline_report_service.py:81`
`ProducerOutcomeService` · `apps/potential/services/producer_outcome.py:38`
`ReassignService` · `apps/potential/services/reassign_service.py:18`
`RedisObzvonLock` · `apps/potential/repositories/redis_obzvon_lock.py:22`
`RedisPotentialSession` · `apps/potential/repositories/redis_potential_session.py:37`
`ReportContactsRepository` · `apps/potential/repositories/report_repo.py:29`
`ReturnToQueueService` · `apps/potential/services/callback_service.py:63`
`TraineeCardService` · `apps/potential/services/card_service.py:26`

## constants
`AGE_STOP_BLOCKED_ACTIONS = frozenset({CardAction.PERIOD, CardAction.PERIOD_MENU, CardAc…` · `apps/potential/features/potential_pipeline/callbacks.py:150`
`CATEGORY_SUBS = {FilterCategory.TRACK_A: (SubFilterKind.COKE, SubFilterKind.…` · `apps/potential/services/track_state/filter_predicates.py:40`
`COKE_COURSE_DAYS = 21` · `apps/potential/common/constants.py:17`
`COLUMN_COUNT = HeaderTemplates.COLUMN_COUNT` · `apps/potential/services/report/display_tokens.py:50`
`DASH = '—'` · `apps/potential/services/report/templates/detail.py:19`
`DEAD_END_POPUP = {0: ListTemplates.popup_already_first_page, -1: ListTemplate…` · `apps/potential/features/potential_pipeline/render/keyboard_parts.py:21`
`DOCTOR_1ST_RESCHEDULE_CONFIG = DoctorRescheduleConfig(stage='doctor_1st', states=Doctor1stR…` · `apps/potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py:109`
`DOCTOR_2ND_RESCHEDULE_CONFIG = DoctorRescheduleConfig(stage='doctor_2nd', states=Doctor2ndR…` · `apps/potential/features/potential_pipeline/handlers/track_b/doctor_reschedule_flow.py:122`
`DOC_TYPES = frozenset(get_args(PassportDocType.__value__))` · `apps/potential/repositories/passport_repo.py:19`
`DONOR_AGE_MAX_INCLUSIVE = 31` · `apps/potential/common/constants.py:8`
`FLEW_RU = '🛫 улетели'` · `apps/potential/services/report/templates/summary.py:19`
`FLEW_UZ = '🛫 uchib ketdi'` · `apps/potential/services/report/templates/summary.py:20`
`KEY_ORDER = ('passport_no', 'dob', 'phone')` · `apps/potential/models/identity.py:14`
`PAGE_SIZE = 5` · `apps/potential/common/constants.py:5`
`PASSPORT_FRESH_DAYS = 60` · `apps/potential/common/constants.py:14`
`SURROGATE_AGE_MAX_INCLUSIVE = 40` · `apps/potential/common/constants.py:10`
`THINK_HARD_LINE = "Think hard about this turn: it carries a file — read it car…` · `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:87`
