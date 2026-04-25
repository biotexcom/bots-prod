# Project Structure
File map for the codebase. Update when adding new modules.
```
main.py                          # Entry point: create_app() FastAPI factory — uvicorn main:create_app --factory
db/
  __init__.py                      # Package marker
  migrate.py                       # run_migrations(pool) — startup migration runner with advisory lock
  migrations/call_bot/             # SQL migration files (applied in filename order)
    001_init.sql                   # Consolidated schema: tables, indexes, triggers, RPCs
libs/
  errors.py                      # BaseAppError → UserError / InfraError — shared base hierarchy
  logging_config.py              # setup_logging(json_logs, noisy_loggers) — structlog config
  i18n.py                        # _t(ru, uz), _plural_ru(), _plural_uz(), _city_display(), _blood_type_display() — ContextVar-based per-user language + enum display
  config.py                        # Settings(BaseSettings) + CallBotConfig — env_nested_delimiter="__"
  bot_info.py                    # BotDescriptionTemplates + setup_bot_info() — bot profile at startup
  common/
    __init__.py
    schedule_delete.py           # fire-and-forget message deletion
    message_tracker.py           # FSMMessageTracker — bulk + named message ID tracking
    telegram_error_handler.py    # TelegramErrorHandler(logging.Handler) + setup — sends ERROR+ to Telegram topic
  templates/
    __init__.py
    bot_description.py           # BotDescriptionTemplates — bot name + description (set from main.py)
  api/                           # Shared API routes (FastAPI)
    __init__.py
    routes/
      __init__.py
      health.py                  # GET /health — liveness probe
      telegram.py                # POST /webhook/telegram — validate secret, feed Update to Dispatcher
  models/
    __init__.py                    # Re-exports Manager, ManagerRole
    enums.py                       # ManagerRole(StrEnum) — shared roles for all bots
    manager.py                     # Manager(BaseModel, frozen) — pseudonym, unitalk_password, email_password, unitalk_login. Shared by both bots + middleware
  repositories/
    __init__.py
    protocols.py                   # ManagerAuthChecker, ManagerRoleReader, ManagerListReader
  providers/
    __init__.py                    # get_libs_providers() → [InfraProvider]
    infra.py                       # InfraProvider (APP: Settings, asyncpg.Pool, Bot, Redis)
  middleware/                    # Shared middleware library
    __init__.py                  # get_global_middleware(notify) + re-exports (ContentFilterMiddleware, ContentRule, etc.)
    dispatcher/
      __init__.py
      error_handler.py           # TelegramErrorMiddleware(notify: NotifyCallback) — callback pattern, no Dishka
      logging_context.py         # LoggingContextMiddleware — binds user_id/update_type to structlog
      lang.py                    # LangMiddleware(supported, default) — parameterized language detection
    feature/
      __init__.py
      manager_access.py          # ManagerAccessMiddleware(no_access_text, deactivated_text, allowed_roles, data_key)
    dialog/
      __init__.py
      content_filter.py          # ContentFilterMiddleware + ContentRule — two modes: block-all / FSM-rules
call_bot/
  errors.py                      # CallBotError = BaseAppError alias + domain errors (CallError, UnitalkError, etc.)
  common/constants.py            # BATCH_SIZE, DB_SCHEMA
  models/contact.py              # Contact(BaseModel, frozen) — no phone field (phones in contact_phones)
  models/contact_phone.py        # ContactPhone(BaseModel, frozen) — contact_phones table + primary_phone() helper
  models/form_data.py            # FormData + PhoneData (frozen dataclasses) — ContactFormService return type
  models/call_state.py           # ContactState(frozen dataclass) — complete call state per contact (incl. lang)
  models/card_data.py            # CardData(frozen dataclass) — result of TraineeCardService for card rendering, includes phones: list[ContactPhone]
  models/refresh_result.py       # RefreshResult(frozen dataclass) — refresh() return type
  models/enums.py                # BloodType, CallResult, City, CesareanCount, SipCause (call_bot-specific domain enums)
  models/render_flags.py         # CardFlags + BatchFlags — frozen dataclass for UI rendering
  models/import_result.py        # ImportResult(frozen dataclass) — CSV import result
  models/unitalk.py              # CallData, CallEndPayload, HistoryCallEntry — Unitalk API/webhook models
  ngrok_tunnel.py                # start_tunnel(), stop_tunnel() — ngrok for dev webhooks
  services/
    protocols.py                 # CallInitiator, BatchFetcher, CardDataFetcher, ContactCaller, CallHistoryRefresher, DispositionReporter, FormReader, FormWriter, PageDataReader, ContactCreator
    contact_form_service.py      # ContactFormService — webapp form get_form + update_form
    batch_service.py             # BatchService(5 deps) — get_batch, resume_batch, release_and_get_batch, reconcile, calc_start_position
    call_service.py              # CallService: call() + refresh() — extracted from card.py
    unitalk_service.py           # UnitalkService(httpx.AsyncClient) — direct_call() + get_call_history()
    trainee_card_service.py      # TraineeCardService — collects CardData from Contact repo + RedisCallState + RedisTraineeSession
  repositories/
    protocols.py                 # Contact protocols: ContactBatchReader, ContactCallMarker, ContactAssignmentFetcher, ContactAssignmentReleaser, ContactByIdReader, ContactDispositionWriter, ContactFieldUpdater, ContactPhoneChecker, ContactPhoneReader, ContactPhoneWriter, ContactCreator
    manager_repo.py              # ManagerRepository(asyncpg.Pool) — call_bot.managers read-only (get_by_telegram_id, get_active_by_role, get_all, get_by_id)
    contact_repo.py              # ContactRepository(asyncpg.Pool) — assign_batch (RPC), mark_called, mark_called_batch, get_assigned_ids, release_assigned, count_all, get_id_at_offset, update_fields
    contact_phone_repo.py        # ContactPhoneRepository(asyncpg.Pool) — CRUD for contact_phones (get_by_contact_id, replace_phones via RPC)
    redis_session.py             # RedisTraineeSession — Redis hash for batch + UI state + msg tracking (trainee:session:{tid})
    redis_call_state.py          # RedisCallState — Redis hash for per-contact call lifecycle (trainee:call:{tid})
  providers/
    __init__.py                  # get_all_providers() auto-discovery
    manager.py                   # ManagerProvider (REQUEST: ManagerRepository(Pool) → ManagerAuthChecker/RoleReader/ListReader)
    contact.py                   # ContactProvider (REQUEST: repo + BatchReader/AssignmentFetcher/AssignmentReleaser/DispositionWriter/FieldUpdater/ContactCreator; APP: ContactByIdReader + ContactCallMarker)
    batch.py                     # BatchProvider (REQUEST: BatchService(5 deps: reader, call_marker, releaser, fetcher, call_state) + BatchFetcher)
    storage.py                   # StorageProvider (APP: BaseStorage for FSM cleanup)
    unitalk.py                   # UnitalkProvider (APP: httpx.AsyncClient + UnitalkService → CallInitiator, CallHistoryReader)
    trainee_session.py           # TraineeSessionProvider (APP: RedisTraineeSession)
    call_state.py                # CallStateProvider (APP: RedisCallState)
    trainee_card.py              # TraineeCardProvider (REQUEST: TraineeCardService(4 deps: session, call_state, reader, phone_reader) → CardDataFetcher)
    call_service.py              # CallServiceProvider (REQUEST: CallService → ContactCaller + CallHistoryRefresher)
    contact_phone.py             # ContactPhoneProvider (REQUEST: repo → ContactPhoneReader + ContactPhoneWriter + ContactPhoneChecker)
    contact_form.py              # ContactFormProvider (REQUEST: service → FormReader + FormWriter + PageDataReader)
  features/
    __init__.py                  # auto_discover() -> list[Router]
    trainee/                     # Trainee private chat
      __init__.py                # setup() → Router + F.chat.type==PRIVATE + ManagerAccessMW + ContentFilter sub-router
      callbacks.py               # TraineeAction(CallbackData, prefix="trainee") — all inline button actions
      render_card.py             # Card rendering: format_card_text, build_card_keyboard, render_card, _edit_message
      render_batch.py            # Batch rendering: format_batch_text, build_batch_keyboard, render_batch_list
      templates/
        __init__.py              # Re-exports BatchListTemplates, ContactCardTemplates, DispositionTemplates
        batch_list.py            # BatchListTemplates — batch_header, batch_empty, btn_new_batch
        contact_card.py          # ContactCardTemplates — contact_card, call results, call errors, buttons
      handlers/
        __init__.py              # register_all(router) — start → tab_switch_callback → batch → card (S5c order)
        start.py                 # /start → drain_legacy + batch_delete cleanup_msg_ids + ReplyKeyboardRemove wipe + install_main (MainMessageService)
        tab_switch_callback.py   # @router.callback_query(TabSwitch.filter()) → TabRenderCoordinator.switch_tab (S5c)
        batch.py                 # on_back, on_new_batch, on_refresh_batch — batch list callbacks
        card.py                  # on_contact, on_call, on_refresh — card callbacks + current_contact_id tracking
  templates/                      # (empty — lifecycle texts moved to libs/bot_info.py)
  api/
    __init__.py
    routes/
      __init__.py              # POST /webhook/unitalk — dispatch by event, _verify_secret, lifecycle logging
      call_end.py              # handle_call_end() — CALL_END business logic (_KNOWN_COMBOS)
      call_answer.py           # handle_call_answer() — CALL_ANSWER: set answered flag, render ✏️
      webhook_utils.py         # parse_meta() — shared meta parser for call_end + call_answer
      webapp/
        __init__.py            # Webapp router assembly — prefix /api/webapp
        auth.py                # validate_init_data() + get_telegram_user dependency
        schemas.py             # TelegramUser, FormResponse, FormUpdateRequest, PhoneInput, PhoneResponse, ContactCreateRequest
        form.py                # GET + PUT /api/webapp/form/{contact_id}
        contact.py             # POST /api/webapp/contact — create new contact, background Sheets write
        error.py               # POST /api/webapp/error — frontend error reporting, rate-limited
        page.py                # GET /webapp — dynamic HTML with embedded form JSON (no auth)
deployment/
  compose.yaml                     # Docker Compose: postgres, redis, api, caddy, watchdog
  Dockerfile                       # Multi-stage Python build (slim-bookworm)
  Caddyfile                        # Caddy reverse proxy
  watchdog/
    watchdog.py                    # Docker event listener → Telegram alerts (die/oom)
    Dockerfile                     # Minimal Python image for watchdog
  backup/
    backup.sh                      # Daily Postgres backup (cron)
    restore-test.sh                # Smoke-test backup restore
tests/
  conftest.py                    # shared: env loading, stamina, asyncpg cleanup, test data helpers
  strategies.py                  # shared: Hypothesis strategies for property-based tests
  mock_server/                   # shared: FakeTelegramServer + UpdateBuilder + ChatState
  call_bot/                      # tests for call_bot/ source code
    features/trainee/            # trainee handler + render + template tests
    services/                    # call_bot service tests (incl. test_contact_form_service.py)
    repositories/                # contact repo (DB) + Redis session/call_state + contact_phone_repo
    api/                         # FastAPI webhook tests
      webapp/                    # Webapp endpoint tests (test_auth, test_schemas, test_form, test_error)
    models/                      # Contact, ContactPhone, ContactState, enums, unitalk models
    providers/                   # call_bot provider tests
    templates/                   # bot_description, card templates
  libs/                          # tests for libs/ source code
    test_migrate.py              # Migration runner integration tests (5 tests)
    middleware/                   # all middleware tests (error, logging, lang, content_filter, manager_access)
    models/                      # Manager model, enums, protocols
    repositories/                # manager repo (DB)
    providers/                   # InfraProvider, ManagerProvider
    common/                      # schedule_delete, message_tracker, telegram_error_handler
    api/                         # health endpoint tests
libs/telegram/                   # Generic Telegram helpers
  __init__.py
  filters.py                     # PrivateChatFilter — chat-type filter
  edit_message.py                # edit_message() — edit-only update with safe error swallowing
  colored_button.py              # styled_button() — Bot API 9.4+ colored button wrapper
libs/templates/                  # Shared UI texts per middleware
  __init__.py
  bot_description.py             # BotDescriptionTemplates — bot name + description (set from main.py)
  manager_access.py              # ManagerAccessTemplates — no_access, deactivated (for ManagerAccessMiddleware)
  content_filter.py              # ContentFilterTemplates — use_menu_buttons (soft default), send_text (per-rule reply)
  main_keyboard.py               # build_tab_row(active_tab) + tab_already_active_popup() + TabSwitch CallbackData (prefix="tab") + ALL_TAB_LABELS / OBZVON_LABELS / POTENTIAL_LABELS (S5c — inline-tab anchor)
libs/flows/                      #  # Generic FSM flow constructors
  __init__.py                    # re-exports + __all__; includes build_save_context / build_date_context / build_suggestion_context / build_calendar
  text_input_llm.py              # TextInputWithLLMFlow: FlowStepAction/FlowStepCb, SaveContext, TextInputLLMConfig, create_text_input_llm_router (4 states, FSM-only; LLM via @inject)
  date_picker.py                 # DatePickerFlow: DatePickerConfig, create_date_picker_router (aiogram_calendar wrapper + graceful locale fallback)
  preconfirm.py                  # PreconfirmTextInputFlow: Suggestion, _SuggestionDict, SugCb, PreconfirmConfig, create_preconfirm_router (step-0 suggestions + nested text_input_llm)
libs/common/time.py              # BUSINESS_TZ=Asia/Tashkent + business_today()
potential/                       # Potential pipeline — Потенциальные tab workflow (single-chat after S5b)
  __init__.py
  errors.py                      # PotentialError, LLMApiError, EventNotFoundError
  common/
    constants.py                 # PAGE_SIZE=10
    popup.py                     # popup_if() — guard for disabled-button handlers
    hints.py                     # HintRule + HintTable + compute_hint() — data-driven dynamic hints
  models/
    enums.py                     # EventType, TrackKind, TrackStateKind, FilterCategory, FinalStatus, CardMode, ReasonCode
    candidate_event.py           # CandidateEvent (Pydantic, frozen)
    track_state.py               # PeriodTrackState / AnalysisTrackState / OtherTrackState (empty stubs until S4-S6)
    list_page.py                 # ContactRow + CandidateRow + ListPageData
    card_data.py                 # PotentialCardData — TraineeCardService result
    llm.py                       # NormalizedPair (Pydantic) + NormalizedResult (frozen slots dc)
  repositories/
    protocols.py                 # EventReader/Writer/BulkReader/BulkWriter + ContactPotentialReader (ISP)
    candidate_events_repo.py     # CandidateEventsRepository(Pool) — append, append_many, complete_and_schedule, get_for_contact, get_batch_for_contacts, get_counts_by_category
    contact_potential_repo.py    # ContactPotentialRepository(Pool) — has_candidates_in_pipeline, get_page, count_active, get_filter_counts (S2)
    redis_potential_session.py   # RedisPotentialSession (pot:session:{tid}, 30d TTL, pipelined HSET+EXPIRE) + PotentialUIState TypedDict
  services/
    protocols.py                 # ListPageFetcher, CardFetcher, LLMNormalizer service Protocols
    topic_service.py             # PotentialTopicService (ensure/hide_if_empty/refresh_work_message) — stamina retry
    list_service.py              # ListPageService.fetch_page — 3-parallel TaskGroup + batch events fetch
    card_service.py              # TraineeCardService.fetch_card — 3-parallel TaskGroup
    llm_normalizer.py            # GeminiLLMNormalizer — Gemini 2.5 Flash-Lite, stamina retry_context + graceful degradation + asyncio.Semaphore(5)
    track_state/
      __init__.py                # Re-exports compute_* + FinalState
      period.py                  # compute_track_a
      analysis.py                # compute_track_b
      other.py                   # compute_track_c
      finality.py                # FinalState + compute_finality
      card_mode.py               # compute_card_mode
  providers/
    potential_session.py         # APP: RedisPotentialSession
    candidate_events.py          # REQUEST: CandidateEventsRepository → Event{Reader,Writer,BulkReader,BulkWriter}
    contact_potential.py         # REQUEST: ContactPotentialRepository → ContactPotentialReader
    topic_service.py             # REQUEST: PotentialTopicService → PotentialTopic{Ensurer,Hider,Refresher}
    list_service.py              # REQUEST: ListPageService → ListPageFetcher
    card_service.py              # REQUEST: TraineeCardService → CardFetcher
    llm_normalizer.py            # APP: LLMNormalizerProvider → AnyOf[LLMNormalizer, GeminiLLMNormalizer]
    period_service.py            # APP: PeriodServiceProvider → AnyOf[PeriodService + 6 narrow protocols]
  services/
    period_service.py            # PeriodService (6 methods: save_waiting_period, start_coke_from_waiting, reschedule_waiting, cancel_waiting_period, finish_coke, stop_coke)
  features/
    __init__.py                  # auto_discover() → [potential_pipeline]
    potential_pipeline/
      __init__.py                # setup() → Router with ManagerAccessMiddleware + PrivateChatFilter (no TopicFilter; S5b)
      callbacks.py               # 5 narrow CallbackData classes + PeriodSub + PeriodSubAction
      states.py                  # CardSG.viewing FSM state
      handlers/
        list.py                  # PotListPage + PotListOpen handlers (module-level helpers + router wiring)
        card.py                  # PotCard (BACK_TO_LIST + PERIOD delegates to Track A dispatcher + 6 popup stubs) + PotFilter stub
        track_a/                 # Track A (period + coke) handlers
          dispatcher.py          # handle_period_entry: EMPTY/CLOSED → enter_period_picker, WAITING → sub_period, COKE → sub_coke
          period_waiting_picker.py  # DatePicker for expected_date; enter_period_picker + build_router
          coke_start_picker.py   # DatePicker entered on PeriodSub.WAITING_START_COKE → complete_and_schedule
          period_reschedule_picker.py  # DatePicker entered on PeriodSub.WAITING_RESCHEDULE → action_extended
          period_cancel_flow.py  # TextInputWithLLMFlow on PeriodSub.WAITING_CANCEL → action_cancelled(period_cancelled)
          coke_stop_flow.py      # TextInputWithLLMFlow on PeriodSub.COKE_STOP → action_cancelled(stopped_coke)
          sub_card_buttons.py    # WAITING_BACK / COKE_BACK / COKE_FINISH (@inject + FromDishka)
        track_b/                 # Track B (analyses + treatment + verdict + retake) handlers
          dispatcher.py          # handle_analyses_entry: EMPTY/CLOSED → enter_analyses_picker, ANALYSIS_ACTIVE+!submitted → sub_waiting, ANALYSIS_ACTIVE+submitted → sub_result, TREATMENT_ACTIVE → sub_treatment
          analyses_picker.py     # DatePicker for new appointment (initial OR retake via is_retake flag); enter_analyses_picker + create_analyses_picker_router
          analyses_reschedule_picker.py  # DatePicker on WAITING_RESCHEDULE → action_extended for analysis chain
          analyses_submit.py     # WAITING_ARRIVED single-event handler → analysis_submitted
          analyses_cancel_flow.py # TextInputWithLLMFlow on WAITING_NO_SHOW → action_cancelled(no_show)
          verdict_ok.py          # VERDICT_OK single-event handler → analysis_result(verdict=ok)
          verdict_treatment_flow.py # COMPOUND 2-stage flow: text description → calendar end_date → 2-event txn (analysis_result + action_scheduled treatment)
          verdict_rejected_flow.py # TextInputWithLLMFlow → 2-event txn (analysis_result + contact_rejected); compute_card_mode flips to REJECTED
          treatment_retake_picker.py # TREATMENT_RETAKE → enter_analyses_picker(is_retake=True)
          treatment_prolong_flow.py # COMPOUND 2-stage flow: addition text → new end_date → action_extended for treatment chain
          treatment_cancel_flow.py # TextInputWithLLMFlow on TREATMENT_CANCEL → action_cancelled(not_treated)
          sub_card_buttons.py    # WAITING_BACK / RESULT_BACK / TREATMENT_BACK (@inject + FromDishka)
      render/
        list_view.py             # build_list_text/keyboard + fire_and_forget_list_render
        main_card.py             # build_main_card_text/keyboard + fire_and_forget_card_render
        formatting.py            # format_candidate_state_lines + format_card_header
        track_a_line.py          # build_track_a_line(state) — 8 states bilingual
        track_b_line.py          # build_track_b_line(state) — 14 states bilingual + 30-char reason truncation
        sub_period.py            # "Ждём месячные" sub-card render + fire_and_forget
        sub_coke.py              # "Пьёт коки" sub-card render + fire_and_forget
        sub_analyses_waiting.py  # "Анализы назначены, ждём явку" sub-card with 4 buttons + dynamic hint
        sub_analyses_result.py   # "Сдала анализы, ждём результат" sub-card with 3 verdict buttons
        sub_treatment.py         # "Лечится до DD.MM" sub-card with 4 buttons + PM-S5-11 description truncation
      templates/
        list.py                  # ListTemplates (+ EmptyListTemplates alias) — bilingual ru/uz
        main_card.py             # MainCardTemplates — 8 button labels, 3 mode banners, 9 popups (S2 + S5 mode-guard popups)
        period_templates.py      # PeriodMainLineTemplates + PeriodWaitingTemplates + CokeActiveTemplates + PeriodCancelTemplates + CokeStopTemplates + WAITING_HINTS_RU/UZ + COKE_HINTS_RU/UZ
        analysis_templates.py    # AnalysisMainLineTemplates (14 states) + SubAnalyses{Waiting,Result}Templates + SubTreatmentTemplates + AnalysesCancelTemplates + VerdictTreatmentTemplates + VerdictRejectedTemplates + TreatmentProlongTemplates + TreatmentCancelTemplates + RejectedBannerTemplates + 3 HintTables
potential/services/analysis_service.py  # AnalysisService (9 methods: save_analyses_appointment, reschedule_analyses, mark_analysis_submitted, cancel_analyses_no_show, record_verdict_ok, record_verdict_treatment, record_verdict_rejected, prolong_treatment, cancel_treatment_not_treated)
potential/providers/analysis_service.py # AnalysisServiceProvider (REQUEST: AnyOf[AnalysisService + 7 narrow ISP protocols])
call_bot/services/main_message_service.py  # MainMessageService — install_main + update_anchor_tab + render_main (S5c — inline-tab anchor)
call_bot/providers/main_message.py       # MainMessageServiceProvider (REQUEST: MainMessageService)
call_bot/services/tab_render_coordinator.py # TabRenderCoordinator — switch_tab Facade over CardFetcher + ListPageFetcher + MainMessageService + 4 deps (S5c)
call_bot/providers/tab_render_coordinator.py # TabRenderCoordinatorProvider (REQUEST: TabRenderCoordinator, 7 deps)
call_bot/services/webhook_card_renderer.py # WebhookCardRenderer — active-tab+current-contact filter before render (S5b)
call_bot/providers/webhook_card_renderer.py # WebhookCardRendererProvider (REQUEST)
db/migrations/potential/001_init.sql     # candidate_events table + contacts.pipeline_added_at + indexes + backfill
db/migrations/call_bot/003_applied_migrations_namespace.sql  # namespace column + composite PK
db/migrations/call_bot/005_archive_preserve_id.sql  # drop CASCADE FK + contacts_trash.id preserve + assign_batch NOT EXISTS + idx_events_finalized
db/migrations/potential/002_unique_finalization.sql  # contacts.in_program_at + 2 partial unique indexes (joined_program, archived)
potential/services/other_service.py     # OtherService — Track C event-write
potential/providers/other_service.py    # OtherServiceProvider (REQUEST: AnyOf[Service, OtherSaver, OtherCompleter, OtherRescheduler, OtherCanceller])
potential/services/finale_service.py    # FinaleService (mark_joined_program transactional, mark_not_joined_program single-event)
potential/providers/finale_service.py   # FinaleServiceProvider (REQUEST: AnyOf[Service, ProgramJoinedMarker, NotJoinedMarker])
potential/services/archive_service.py   # ArchiveService (event + status + move_to_trash in one transaction)
potential/providers/archive_service.py  # ArchiveServiceProvider (REQUEST: AnyOf[Service, ContactArchiver])
potential/services/callback_service.py  # ReturnToQueueService (event + UPDATE contacts)
potential/providers/callback_service.py # CallbackServiceProvider (REQUEST: AnyOf[Service, QueueReturner])
potential/services/history_suggestion.py  # build_history_suggestion — pure helper for return-to-queue PreconfirmFlow
potential/services/batch_cleanup.py     # remove_contact_from_all_batches — Redis cleanup across pot:session:*/call:session:*
potential/services/track_state/finale_preconditions.py  # compute_finale_preconditions (pure)
potential/models/finale.py              # FinalePreconditions frozen dataclass
potential/features/potential_pipeline/handlers/track_c/  # Track C handlers (dispatcher, states, text_flow, end_date_picker, sub_card_buttons, complete, reschedule_picker, cancel_flow)
potential/features/potential_pipeline/handlers/finale/   # Finale handlers (dispatcher, joined_handler, not_joined_flow)
potential/features/potential_pipeline/handlers/archive/  # Archive handlers (auto_criteria, archive_flow — PreconfirmTextInputFlow consumer)
potential/features/potential_pipeline/handlers/callback/ # Return-to-queue handlers (return_flow — PreconfirmTextInputFlow consumer)
potential/features/potential_pipeline/render/sub_other.py        # Track C sub-card render
potential/features/potential_pipeline/render/sub_finale.py       # Finale sub-card render
potential/features/potential_pipeline/render/archive_confirm.py  # Archive confirmation card
potential/features/potential_pipeline/render/callback_confirm.py # Return-to-queue confirmation card
potential/features/potential_pipeline/templates/track_c.py       # SubOtherTemplates + OtherFlowTemplates + OtherCancelTemplates
potential/features/potential_pipeline/templates/finale_not_joined.py  # FinaleNotJoinedTemplates
potential/features/potential_pipeline/templates/archive_flow.py  # ArchiveFlowTemplates
potential/features/potential_pipeline/templates/callback_flow.py # CallbackFlowTemplates
tests/potential/                         # Mirror of potential/ — conftest.PotentialMockHolder + PotentialTestProvider
```
