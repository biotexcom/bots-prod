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
    provide_menu.py              # provide_menu(bot, group_id, thread_id, header, keyboard, log_prefix) — shared topic menu
    clear_handler.py             # create_clear_router(name, callback_cls, action_value, log_event) — shared clear handler
  templates/
    __init__.py
    topic.py                     # TopicTemplates — no_access, use_menu_buttons, cleared (shared between domains)
    bot_description.py           # BotDescriptionTemplates — bot name + description (set from main.py)
  api/                           # Shared API routes (FastAPI)
    __init__.py
    routes/
      __init__.py
      health.py                  # GET /health — liveness probe
      telegram.py                # POST /webhook/telegram — validate secret, feed Update to Dispatcher
  ocr/                           # OCR toolkit — generic for all bots
    __init__.py
    errors.py                    # OcrApiError(InfraError), OcrExtractionError(UserError) — imports from libs.errors
    templates.py                 # OcrTemplates — Russian-only OCR error messages
    textract_service.py          # TextractService — AWS Textract API → raw text, @stamina.retry
    gemini_service.py            # GeminiService — generic extract[T: BaseModel](prompt, raw_text, schema) → T, google-genai SDK
    ocr_pipeline.py              # OcrPipeline — download → preprocess (Pillow) → Textract → raw text
  models/
    __init__.py                    # Re-exports Manager, ManagerRole
    enums.py                       # ManagerRole(StrEnum) — shared roles for all bots
    manager.py                     # Manager(BaseModel, frozen) — pseudonym, unitalk_password, email_password, unitalk_login. Shared by both bots + middleware
  repositories/
    __init__.py
    protocols.py                   # ManagerAuthChecker, ManagerRoleReader, ManagerListReader, ManagerActiveWriter, ManagerBulkWriter, ManagerBulkDeleter
  providers/
    __init__.py                    # get_libs_providers() → [InfraProvider, OcrInfraProvider]
    infra.py                       # InfraProvider (APP: Settings, asyncpg.Pool, Supabase AsyncClient, Bot, Redis)
    ocr.py                         # OcrInfraProvider (APP: TextractService, GeminiService, OcrPipeline) — shared between domains
  middleware/                    # Shared middleware library
    __init__.py                  # get_global_middleware(notify) + re-exports (ContentFilterMiddleware, ContentRule, etc.)
    dispatcher/
      __init__.py
      error_handler.py           # TelegramErrorMiddleware(notify: NotifyCallback) — callback pattern, no Dishka
      logging_context.py         # LoggingContextMiddleware — binds user_id/update_type to structlog
      lang.py                    # LangMiddleware(supported, default) — parameterized language detection
    feature/
      __init__.py
      topic_access.py            # TopicAccessMiddleware(group_id, thread_id, allowed_roles, no_access_text)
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
  models/ocr.py                  # CallPassportResult(BaseModel) — passport extraction result with error field
  ngrok_tunnel.py                # start_tunnel(), stop_tunnel() — ngrok for dev webhooks
  services/
    protocols.py                 # CallInitiator, BatchFetcher, CsvImporter, CardDataFetcher, PassportRecognizer, ContactCaller, CallHistoryRefresher, DispositionReporter, FormReader, FormWriter, PageDataReader
    contact_form_service.py      # ContactFormService — webapp form get_form + update_form
    batch_service.py             # BatchService(5 deps) — get_batch, resume_batch, release_and_get_batch, reconcile, calc_start_position
    call_service.py              # CallService: call() + refresh() — extracted from card.py
    import_service.py            # ImportService(ContactPhoneChecker, ContactBulkWriter, ContactPhoneBulkWriter) — inserts phones into contact_phones
    unitalk_service.py           # UnitalkService(httpx.AsyncClient) — direct_call() + get_call_history()
    trainee_card_service.py      # TraineeCardService — collects CardData from Contact repo + RedisCallState + RedisTraineeSession
    passport_ocr.py              # CallPassportRecognizer — call_bot-specific prompt + Gemini structured extraction
  repositories/
    protocols.py                 # Contact protocols (13): ContactBatchReader, ContactCallMarker, ContactAssignmentFetcher, ContactAssignmentReleaser, ContactByIdReader, ContactBulkWriter, ContactBulkDeleter, ContactDispositionWriter, ContactFieldUpdater, ContactPhoneChecker, ContactPhoneReader, ContactPhoneWriter, ContactPhoneBulkWriter
    manager_repo.py              # ManagerRepository(asyncpg.Pool) — call_bot.managers CRUD (get_by_telegram_id, get_active_by_role, upsert, etc.)
    contact_repo.py              # ContactRepository(asyncpg.Pool) — assign_batch (RPC), mark_called, mark_called_batch, get_assigned_ids, release_assigned, count_all, get_id_at_offset, delete_all, update_fields
    contact_phone_repo.py        # ContactPhoneRepository(asyncpg.Pool) — CRUD for contact_phones (get_by_contact_id, replace_phones via RPC)
    redis_session.py             # RedisTraineeSession — Redis hash for batch + UI state + msg tracking (trainee:session:{tid})
    redis_call_state.py          # RedisCallState — Redis hash for per-contact call lifecycle (trainee:call:{tid})
  providers/
    __init__.py                  # get_all_providers() auto-discovery
    manager.py                   # ManagerProvider (REQUEST: ManagerRepository(Pool) → ManagerAuthChecker/RoleReader/ListReader/ActiveWriter/BulkWriter/BulkDeleter)
    contact.py                   # ContactProvider (REQUEST: repo + BatchReader/BulkWriter/BulkDeleter/AssignmentFetcher/AssignmentReleaser/DispositionWriter/FieldUpdater; APP: ContactByIdReader + ContactCallMarker)
    batch.py                     # BatchProvider (REQUEST: BatchService(5 deps: reader, call_marker, releaser, fetcher, call_state) + BatchFetcher)
    import_.py                   # ImportProvider (REQUEST: ImportService(3 deps: phone_checker, writer, phone_writer) + CsvImporter)
    ocr.py                       # OcrProvider (APP: TextractService, GeminiService, OcrPipeline, CallPassportRecognizer → PassportRecognizer)
    storage.py                   # StorageProvider (APP: BaseStorage for FSM cleanup)
    unitalk.py                   # UnitalkProvider (APP: httpx.AsyncClient + UnitalkService → CallInitiator, CallHistoryReader)
    trainee_session.py           # TraineeSessionProvider (APP: RedisTraineeSession)
    call_state.py                # CallStateProvider (APP: RedisCallState)
    trainee_card.py              # TraineeCardProvider (REQUEST: TraineeCardService(4 deps: session, call_state, reader, phone_reader) → CardDataFetcher)
    call_service.py              # CallServiceProvider (REQUEST: CallService → ContactCaller + CallHistoryRefresher)
    contact_phone.py             # ContactPhoneProvider (REQUEST: repo → ContactPhoneReader + ContactPhoneWriter + ContactPhoneChecker + ContactPhoneBulkWriter)
    contact_form.py              # ContactFormProvider (REQUEST: service → FormReader + FormWriter + PageDataReader)
  features/
    __init__.py                  # auto_discover() -> list[Router]
    trainee/                     # Trainee private chat (Phase 44)
      __init__.py                # setup() → Router + F.chat.type==PRIVATE + ManagerAccessMW + ContentFilter sub-router
      callbacks.py               # TraineeAction(CallbackData, prefix="trainee") — all inline button actions
      render_card.py             # Card rendering: format_card_text, build_card_keyboard, render_card, _edit_message
      render_batch.py            # Batch rendering: format_batch_text, build_batch_keyboard, render_batch_list
      templates/
        __init__.py              # Re-exports BatchListTemplates, ContactCardTemplates, OnboardingTemplates (S4b: AccessTemplates moved to libs/templates/manager_access.py)
        batch_list.py            # BatchListTemplates — batch_header, batch_empty, btn_new_batch
        contact_card.py          # ContactCardTemplates — contact_card, call results, call errors, buttons
        onboarding.py            # OnboardingTemplates — help_instruction, ready_prompt, btn_understood
      handlers/
        __init__.py              # register_all(router) — start → batch → card
        start.py                 # /start → Redis reset + onboarding (two messages: instruction + "Understood" button)
        batch.py                 # on_understood, on_back, on_new_batch — batch list callbacks
        card.py                  # on_contact, on_call — card callbacks + on_call_impl
    topic/                       # setup() -> Router with TopicAccessMiddleware + ContentFilterMiddleware(rules) + sub-routers
      states.py                  # TopicSG (waiting_csv, waiting_manager_id, waiting_passport_photo, waiting_pseudonym, waiting_email, waiting_password)
      callbacks.py               # TopicMenuCallback(CallbackData), ManagerActionCallback(CallbackData)
      menu.py                    # build_menu_keyboard(), MENU_ITEMS
      provide_menu.py            # provide_menu(bot) + register_menu_hooks() — startup/shutdown hooks
      templates/                 # Per-handler bilingual templates (_t(ru, uz))
        __init__.py              # Re-exports all template classes
        menu.py                  # MenuTemplates — header, buttons, no_access, use_menu_buttons
        upload.py                # UploadTemplates — request_csv, import_result, invalid_file, processing
        clear.py                 # ClearTemplates — cleared
        get_id.py                # GetIdTemplates — enter_manager_id, invalid_manager_id, send_text
        get_passport.py          # GetPassportTemplates — ask_passport_photo, processing_photo, passport_result
        get_pseudonym.py         # GetPseudonymTemplates — ask_pseudonym, invalid_pseudonym, send_text
        get_email.py             # GetEmailTemplates — ask_email, invalid_email, send_text
        get_password.py          # GetPasswordTemplates — ask_password, invalid_password, trainee_saved, send_text
        trainee_list.py          # TraineeListTemplates — list_header, list_item, manager_card, activate/deactivate
      handlers/                  # sub-router per flow
        __init__.py              # register_all(router) — include sub-routers
        upload.py                # upload_router: on_upload, on_csv_received
        clear.py                 # clear_router: on_clear
        add_trainee/             # Multi-step add trainee flow (Phase 30)
          __init__.py            # create_router() — assembles 5 step sub-routers
          get_id.py              # Step 1: callback entry + Telegram ID validation (isdigit, ≤15)
          get_passport.py        # Step 2: photo/document → PassportRecognizer → extracted name
          get_pseudonym.py       # Step 3: pseudonym validation (3–50 chars)
          get_email.py           # Step 4: email validation → transition to password step
          get_password.py        # Step 5: password validation → upsert manager → done
        trainee_list.py          # trainee_list_router: list/card/activate/deactivate + FSM cleanup
  templates/                      # (empty — lifecycle texts moved to libs/bot_info.py)
  api/
    __init__.py
    routes/
      __init__.py              # POST /webhook/unitalk — dispatch by event, _verify_secret, lifecycle logging
      call_end.py              # handle_call_end() — CALL_END business logic (_KNOWN_COMBOS)
      call_answer.py           # handle_call_answer() — CALL_ANSWER: set answered flag, render ✏️
      call_events.py           # publish_call_event() + SSE endpoint GET /api/call-events/{telegram_id}
      call_new.py              # handle_call_new() — CALL_NEW: log lifecycle, publish for recorder
      webhook_utils.py         # parse_meta() — shared meta parser for call_end + call_answer
      webapp/
        __init__.py            # Webapp router assembly — prefix /api/webapp
        auth.py                # validate_init_data() + get_telegram_user dependency
        schemas.py             # TelegramUser, FormResponse, FormUpdateRequest, PhoneInput, PhoneResponse, ContactCreateRequest
        form.py                # GET + PUT /api/webapp/form/{contact_id}
        contact.py             # POST /api/webapp/contact — create new contact, background Sheets write
        error.py               # POST /api/webapp/error — frontend error reporting, rate-limited
        page.py                # GET /webapp — dynamic HTML with embedded form JSON (no auth)
visa_bot/
  __init__.py                        # Package marker
  errors.py                          # VisaBotError = BaseAppError alias + GirlNotFoundError + PassportNotFoundError
  common/
    __init__.py
    constants.py                     # DB_SCHEMA = "visa_bot"
    date_utils.py                    # parse_date, format_date_ru, format_date_full_ru, today_for_country
  models/
    __init__.py
    enums.py                         # Country, GirlStatus, FinishReason, ExtensionType, StaySource, ProgramStatus
    girl.py                          # Girl(BaseModel, frozen) — visa_bot.girls
    passport.py                      # Passport(BaseModel, frozen) — visa_bot.passports
    stay.py                          # Stay(BaseModel, frozen) — visa_bot.stays
    extension.py                     # Extension(BaseModel, frozen) — visa_bot.extensions
    program.py                       # Program(BaseModel, frozen) — visa_bot.programs
    blacklist.py                     # Blacklist(BaseModel, frozen) — visa_bot.blacklist
    post_birth.py                    # PostBirthRecord + PostBirthPhone (BaseModel, frozen)
    visa_result.py                   # VisaResult(frozen dataclass) + VisaStatusType
    ocr.py                           # PassportOcrResult(BaseModel) — Gemini structured output
    add_girl_result.py               # AddGirlResult(frozen dataclass) — service result
  repositories/
    __init__.py
    protocols.py                     # ISP protocols for all repos (17 protocols)
    girl_repo.py                     # GirlRepository — visa_bot.girls
    passport_repo.py                 # PassportRepository — visa_bot.passports
    stay_repo.py                     # StayRepository — visa_bot.stays
    extension_repo.py                # ExtensionRepository — visa_bot.extensions
    program_repo.py                  # ProgramRepository — visa_bot.programs
    blacklist_repo.py                # BlacklistRepository — visa_bot.blacklist
    post_birth_repo.py               # PostBirthRepository — post_birth_records + phones
  services/
    __init__.py
    protocols.py                     # PassportPhotoRecognizer, GirlCreator — service protocols
    visa_calculator.py               # calculate() — 90/180 sliding window, all statuses
    passport_ocr.py                  # VisaPassportRecognizer — visa-specific prompt + Gemini extraction
    add_girl_service.py              # AddGirlService — create girl + passport from OCR data
  providers/
    __init__.py                      # get_all_providers() auto-discovery
    girl.py                          # GirlProvider (REQUEST: GirlRepo → 3 protocols)
    passport.py                      # PassportProvider (REQUEST: PassportRepo → 4 protocols)
    stay.py                          # StayProvider (REQUEST: StayRepo → 2 protocols)
    extension.py                     # ExtensionProvider (REQUEST: ExtensionRepo → 2 protocols)
    program.py                       # ProgramProvider (REQUEST: ProgramRepo → 3 protocols)
    blacklist.py                     # BlacklistProvider (REQUEST: BlacklistRepo → 2 protocols)
    post_birth.py                    # PostBirthProvider (REQUEST: PostBirthRepo → 2 protocols)
    ocr.py                           # VisaOcrProvider (APP: VisaPassportRecognizer → PassportPhotoRecognizer)
    add_girl.py                      # AddGirlProvider (REQUEST: AddGirlService → GirlCreator)
  features/
    __init__.py                      # auto_discover() → list[Router]
    topic/
      __init__.py                    # setup() → Router + TopicAccessMW + ContentFilterMW
      callbacks.py                   # VisaMenuAction(StrEnum) + VisaTopicMenuCallback(prefix="visa_menu")
      states.py                      # VisaTopicSG (waiting_passport_photo)
      menu.py                        # build_menu_keyboard(), MENU_ITEMS
      templates/
        __init__.py                  # re-exports MenuTemplates, AddGirlTemplates
        menu.py                      # MenuTemplates (header, buttons)
        add_girl.py                  # AddGirlTemplates — passport photo + result texts
      handlers/
        __init__.py                  # register_all(router) — add_girl + clear
        add_girl/                    # Add girl flow (V4a: photo, V4b: duplicate_confirm, blacklist_restore, restore_reason)
          __init__.py                # create_router() — assembles sub-routers
          photo.py                   # callback entry + photo + OCR + create girl + _safe_edit
unitalk_recorder/                    # Standalone client for trainee machines (not part of main app)
  recorder.py                        # SSE listener + parecord + main loop
  transcriber.py                     # ElevenLabs Scribe transcription
  analyze.py                         # 3-way mapping: transcription × state/cause × disposition
  config.py                          # Per-machine settings (SERVER_URL, TELEGRAM_ID, SSE_SECRET)
  install.sh                         # Setup: pip, systemd, config prompts
  call-recorder.service              # systemd unit file
  requirements.txt                   # httpx, httpx-sse, elevenlabs
deployment/call-bot/
  compose.yaml                     # Docker Compose: postgres, bot, api, caddy, watchdog
  Dockerfile                       # Multi-stage Python build (slim-bookworm)
  watchdog/
    watchdog.py                    # Docker event listener → Telegram alerts (die/oom)
    Dockerfile                     # Minimal Python image for watchdog
tests/
  conftest.py                    # shared: env loading, stamina, supabase, cleanup, test data helpers
  strategies.py                  # shared: Hypothesis strategies for property-based tests
  mock_server/                   # shared: FakeTelegramServer + UpdateBuilder + ChatState
  call_bot/                      # tests for call_bot/ source code
    features/trainee/            # trainee handler + render + template tests
    features/topic/              # topic handler + template tests (incl. handlers/, services/)
    services/                    # call_bot service tests (incl. test_contact_form_service.py)
    repositories/                # contact repo (DB) + Redis session/call_state + contact_phone_repo
    api/                         # FastAPI webhook tests
      webapp/                    # Webapp endpoint tests (test_auth, test_schemas, test_form, test_error)
    models/                      # Contact, ContactPhone, ContactState, enums, unitalk, OCR models
    providers/                   # call_bot provider tests
    templates/                   # bot_description, card templates
    scenarios/                   # multi-step flow E2E tests
  libs/                          # tests for libs/ source code
    test_migrate.py              # Migration runner integration tests (5 tests)
    middleware/                   # all middleware tests (error, logging, lang, content_filter, manager_access)
    models/                      # Manager model, enums, protocols
    repositories/                # manager repo (DB)
    providers/                   # InfraProvider, ManagerProvider
    ocr/                         # OCR pipeline tests
    common/                      # schedule_delete, message_tracker, telegram_error_handler
    api/                         # health endpoint tests
  visa_bot/                        # tests for visa_bot/ source code
    conftest.py                    # visa_bot fixtures + DB test data factories
    test_errors.py                 # error hierarchy tests
    models/                        # enum, model, visa_result tests
    common/                        # date_utils tests
    repositories/                  # repo integration tests (DB, xdist_group)
    services/                      # calculator unit tests
    providers/                     # provider protocol compliance tests
    features/
      topic/
        conftest.py                # VisaMockHolder, _VisaMockProvider, dp, visa_bot_kwargs
        test_templates.py          # template + callback + states tests
        test_menu.py               # keyboard structure tests
        test_setup.py              # setup() Router + middleware + auto_discover
libs/telegram/                   # Generic Telegram helpers (Phase S1b)
  __init__.py
  topics.py                      # create/hide/unhide/delete_topic Bot API wrappers; DEFAULT_ICON_COLOR=16_766_590 (yellow)
  protocols.py                   # ISP: CallTopicEnsurer, PotentialTopicEnsurer, PotentialTopicHider, PotentialTopicRefresher, TopicApi
  filters.py                     # TopicFilter(reader) + PrivateChatFilter (Phase S4b) — generic thread-id + chat-type filters
  edit_message.py                # edit_message() — edit-only update + topic-dead session.clear_thread_id
  colored_button.py              # styled_button() — Bot API 9.4+ colored button wrapper (Phase S2)
libs/templates/                  # Shared UI texts per middleware (Phase S4b: §12 rule)
  __init__.py
  bot_description.py             # BotDescriptionTemplates — bot name + description (set from main.py)
  topic.py                       # TopicTemplates — no_access, use_menu_buttons, cleared (bilingual)
  manager_access.py              # ManagerAccessTemplates — no_access, deactivated (for ManagerAccessMiddleware)
  content_filter.py              # ContentFilterTemplates — use_menu_buttons (soft default), send_text (per-rule reply)
libs/flows/                      # Generic FSM flow constructors (Phase S3; S4b FSM-only contract)
  __init__.py                    # re-exports + __all__; includes build_save_context / build_date_context / build_suggestion_context / build_calendar
  text_input_llm.py              # TextInputWithLLMFlow: FlowStepAction/FlowStepCb, SaveContext, TextInputLLMConfig, create_text_input_llm_router (4 states, FSM-only; SAVE/CANCEL moved to consumer @inject after S4b; LLM via @inject)
  date_picker.py                 # DatePickerFlow: DatePickerConfig, create_date_picker_router (aiogram_calendar wrapper + graceful locale fallback)
  preconfirm.py                  # PreconfirmTextInputFlow: Suggestion, _SuggestionDict, SugCb, PreconfirmConfig, create_preconfirm_router (step-0 suggestions + nested text_input_llm)
libs/common/time.py              # BUSINESS_TZ=Asia/Tashkent + business_today() (Phase S1b)
potential/                       # Potential pipeline — "⭐ Потенциальные" topic workflow (Phase S1b+)
  __init__.py
  errors.py                      # SelectionError, TopicCreationError, LLMApiError, EventNotFoundError
  common/
    constants.py                 # PAGE_SIZE=10, TOPIC_TITLE_RU, TOPIC_ICON_EMOJI
    popup.py                     # popup_if() — guard for disabled-button handlers (Phase S2)
    hints.py                     # HintRule + HintTable + compute_hint() — data-driven dynamic hints (Phase S2)
  models/
    enums.py                     # EventType, TrackKind, TrackStateKind, FilterCategory, FinalStatus, CardMode, ReasonCode
    candidate_event.py           # CandidateEvent (Pydantic, frozen)
    track_state.py               # PeriodTrackState / AnalysisTrackState / OtherTrackState (empty stubs until S4-S6)
    list_page.py                 # ContactRow + CandidateRow + ListPageData (Phase S2)
    card_data.py                 # PotentialCardData — TraineeCardService result (Phase S2)
    llm.py                       # NormalizedPair (Pydantic) + NormalizedResult (frozen slots dc) (Phase S3)
  repositories/
    protocols.py                 # EventReader/Writer/BulkReader/BulkWriter + ContactPotentialReader (ISP)
    candidate_events_repo.py     # CandidateEventsRepository(Pool) — append, append_many, complete_and_schedule, get_for_contact, get_batch_for_contacts, get_counts_by_category (S1b zeros)
    contact_potential_repo.py    # ContactPotentialRepository(Pool) — has_candidates_in_pipeline, get_page, count_active, get_filter_counts (S2)
    redis_potential_session.py   # RedisPotentialSession (pot:session:{tid}, 30d TTL, pipelined HSET+EXPIRE) + PotentialUIState TypedDict
  services/
    protocols.py                 # ListPageFetcher, CardFetcher, LLMNormalizer service Protocols (Phase S2-S3)
    topic_service.py             # PotentialTopicService (ensure/hide_if_empty/refresh_work_message) — stamina retry
    list_service.py              # ListPageService.fetch_page — 3-parallel TaskGroup + batch events fetch (Phase S2)
    card_service.py              # TraineeCardService.fetch_card — 3-parallel TaskGroup (Phase S2)
    llm_normalizer.py            # GeminiLLMNormalizer — Gemini 2.5 Flash-Lite, stamina retry_context + graceful degradation + asyncio.Semaphore(5) (Phase S3)
    track_state/
      __init__.py                # Re-exports compute_* + FinalState (Phase S2)
      period.py                  # compute_track_a (S2 empty stub, S4 extends)
      analysis.py                # compute_track_b (S2 empty stub, S5 extends)
      other.py                   # compute_track_c (S2 empty stub, S6 extends)
      finality.py                # FinalState + compute_finality (Phase S2 — final)
      card_mode.py               # compute_card_mode (Phase S2 — final)
  providers/
    potential_session.py         # APP: RedisPotentialSession
    candidate_events.py          # REQUEST: CandidateEventsRepository → Event{Reader,Writer,BulkReader,BulkWriter}
    contact_potential.py         # REQUEST: ContactPotentialRepository → ContactPotentialReader
    topic_service.py             # REQUEST: PotentialTopicService → PotentialTopic{Ensurer,Hider,Refresher}
    list_service.py              # REQUEST: ListPageService → ListPageFetcher (Phase S2)
    card_service.py              # REQUEST: TraineeCardService → CardFetcher (Phase S2)
    llm_normalizer.py            # APP: LLMNormalizerProvider → AnyOf[LLMNormalizer, GeminiLLMNormalizer] (Phase S3)
    period_service.py            # APP: PeriodServiceProvider → AnyOf[PeriodService + 6 narrow protocols] (Phase S4)
  services/
    period_service.py            # PeriodService (6 methods: save_waiting_period, start_coke_from_waiting, reschedule_waiting, cancel_waiting_period, finish_coke, stop_coke) (Phase S4)
  features/
    __init__.py                  # auto_discover() → [potential_pipeline]
    potential_pipeline/
      __init__.py                # setup() → Router (no TopicFilter yet — wiring deferred)
      callbacks.py               # 5 narrow CallbackData classes (Phase S2) + PeriodSub + PeriodSubAction (Phase S4)
      states.py                  # CardSG.viewing FSM state (Phase S2)
      handlers/
        start.py                 # /start — empty-list OR real-list render depending on has_pipeline
        list.py                  # PotListPage + PotListOpen handlers (module-level helpers + router wiring)
        card.py                  # PotCard (BACK_TO_LIST + PERIOD delegates to Track A dispatcher + 6 popup stubs) + PotFilter stub (Phase S4 modifies)
        track_a/                 # Phase S4 — Track A (period + coke) handlers
          dispatcher.py          # handle_period_entry: EMPTY/CLOSED → enter_period_picker, WAITING → sub_period, COKE → sub_coke
          period_waiting_picker.py  # DatePicker for expected_date; enter_period_picker + build_router
          coke_start_picker.py   # DatePicker entered on PeriodSub.WAITING_START_COKE → complete_and_schedule
          period_reschedule_picker.py  # DatePicker entered on PeriodSub.WAITING_RESCHEDULE → action_extended
          period_cancel_flow.py  # TextInputWithLLMFlow on PeriodSub.WAITING_CANCEL → action_cancelled(period_cancelled)
          coke_stop_flow.py      # TextInputWithLLMFlow on PeriodSub.COKE_STOP → action_cancelled(stopped_coke)
          sub_card_buttons.py    # WAITING_BACK / COKE_BACK / COKE_FINISH (@inject + FromDishka)
      render/
        empty_list.py            # render_empty_list(bot, tid, thread_id, session) — S1b placeholder
        list_view.py             # build_list_text/keyboard + fire_and_forget_list_render (Phase S2)
        main_card.py             # build_main_card_text/keyboard + fire_and_forget_card_render (Phase S2; S4 wires Track A line)
        formatting.py            # format_candidate_state_lines + format_card_header (Phase S2; S4 wires Track A line)
        track_a_line.py          # build_track_a_line(state) — 8 states bilingual (Phase S4)
        sub_period.py            # "Ждём месячные" sub-card render + fire_and_forget (Phase S4)
        sub_coke.py              # "Пьёт коки" sub-card render + fire_and_forget (Phase S4)
      templates/
        list.py                  # ListTemplates (+ EmptyListTemplates alias) — bilingual ru/uz
        main_card.py             # MainCardTemplates — 8 button labels, 3 mode banners, 2 popups (Phase S2)
        period_templates.py      # PeriodMainLineTemplates + PeriodWaitingTemplates + CokeActiveTemplates + PeriodCancelTemplates + CokeStopTemplates + WAITING_HINTS_RU/UZ + COKE_HINTS_RU/UZ (Phase S4)
call_bot/services/call_topic_service.py  # CallTopicService — implements CallTopicEnsurer, thread_id in RedisTraineeSession
call_bot/providers/call_topic_service.py # CallTopicServiceProvider (REQUEST)
db/migrations/potential/001_init.sql     # candidate_events table + contacts.pipeline_added_at + indexes + backfill
db/migrations/call_bot/003_applied_migrations_namespace.sql  # namespace column + composite PK
tests/potential/                         # Mirror of potential/ — conftest.PotentialMockHolder + PotentialTestProvider
```
