# Project Structure
File map for the codebase. Update when adding new modules.
```
main.py                          # Entry point: create_dp() + setup_dialogs() + webhook server + polling
libs/
  errors.py                      # BaseAppError → UserError / InfraError — shared base hierarchy
  lifecycle.py                   # LifecycleHook + LifecycleManager — startup/shutdown hooks
  logging_config.py              # setup_logging(json_logs, noisy_loggers) — structlog config
  i18n.py                        # _t(ru, uz), _plural_ru(), _plural_uz() — ContextVar-based per-user language
  config.py                        # Settings(BaseSettings) + CallBotConfig — env_nested_delimiter="__"
  bot_info.py                    # BotDescriptionTemplates + setup_bot_info() — bot profile at startup
  common/
    __init__.py
    notify_error.py              # notify_error_topic(bot, chat_id, thread_id, text) + format_error_message() — primitives, no Settings
    schedule_delete.py           # fire-and-forget message deletion
    message_tracker.py           # FSMMessageTracker — bulk + named message ID tracking
  ocr/                           # OCR pipeline (Phase 30)
    __init__.py
    models.py                    # PassportOcrResult(frozen dataclass) — last_name, first_name, middle_name
    errors.py                    # OcrApiError(InfraError), OcrExtractionError(UserError) — imports from libs.errors
    templates.py                 # OcrTemplates — bilingual OCR error messages
    textract_service.py          # TextractService — AWS Textract API → raw text, @stamina.retry
    gemini_service.py            # GeminiService — Gemini API → PassportOcrResult, lazy client, Semaphore(5)
    ocr_pipeline.py              # OcrPipeline — download → preprocess (Pillow) → Textract → Gemini
  models/
    __init__.py                    # Re-exports Manager, ManagerRole
    enums.py                       # ManagerRole(StrEnum) — shared roles for all bots
    manager.py                     # Manager(BaseModel, frozen) — shared manager model
  repositories/
    __init__.py
    protocols.py                   # ManagerAuthChecker, ManagerRoleReader, ManagerListReader, ManagerActiveWriter, ManagerBulkWriter, ManagerBulkDeleter
    manager_repo.py                # ManagerRepository(AsyncClient) — public.managers
  providers/
    __init__.py                    # get_libs_providers() → [InfraProvider, ManagerProvider]
    infra.py                       # InfraProvider (APP: Settings, Supabase AsyncClient, Bot, Redis)
    manager.py                     # ManagerProvider (REQUEST: repo + ManagerAuthChecker/RoleReader/ListReader/ActiveWriter/BulkWriter/BulkDeleter)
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
  prod/
    __init__.py
    hooks.py                     # BotInfoHook (setup_bot_info) + MenuMessageHook (provide_menu + delete)
  dev/
    __init__.py
    hooks.py                     # DevRedisHook (flushdb) + DevSeedHook (seed/cleanup) + NgrokHook (tunnel)
  common/active_pollers.py         # PollerInfo(NamedTuple) + register/unregister/cancel/get_active_pollers + poller_done_callback
  common/bg.py                   # BgManagerFactory module-level getter/setter (set_bg_factory / get_bg_factory)
  common/constants.py            # BATCH_SIZE, DB_SCHEMA
  models/contact.py              # Contact(BaseModel, frozen)
  models/call_state.py           # ContactState(frozen dataclass) — complete call state per contact
  models/enums.py                # BloodType, CallResult, City, CesareanCount (call_bot-specific domain enums)
  ngrok_tunnel.py                # start_tunnel(), stop_tunnel() — ngrok for dev webhooks
  services/
    protocols.py                 # CallInitiator, BatchFetcher, CsvImporter, WebhookResult*, CallHistoryReader, CallResultPoller, CallPollerEnsurer, PassportRecognizer
    results.py                   # ImportResult (frozen dataclass)
    batch_service.py             # BatchService(ContactBatchReader) — get_batch(last_contact_id), calc_start_position()
    import_service.py            # ImportService(ContactPhoneChecker, ContactBulkWriter)
    unitalk_service.py           # UnitalkService(httpx.AsyncClient) — direct_call() + get_call_history()
    call_poller.py               # CallPollerService — background Unitalk history poller + ensure_polling
    webhook_result_store.py      # WebhookResultStore(Redis) + CallResult — Redis hash for webhook results
    dev_load.py                  # DevLoadService(ManagerBulkWriter, ManagerBulkDeleter, ContactBulkDeleter) — dev seed/cleanup
  repositories/
    protocols.py                 # Contact protocols (5): ContactBatchReader, ContactPhoneChecker, ContactByIdReader, ContactBulkWriter, ContactBulkDeleter
    contact_repo.py              # ContactRepository(AsyncClient) — includes delete_all()
    redis_session.py             # RedisTraineeSession — Redis hash for batch + UI state (trainee:session:{tid})
    redis_call_state.py          # RedisCallState — Redis hash for per-contact call lifecycle (trainee:call:{tid})
  providers/
    __init__.py                  # get_all_providers() auto-discovery
    contact.py                   # ContactProvider (REQUEST: repo + ContactBatchReader/PhoneChecker/ByIdReader/BulkWriter/BulkDeleter)
    batch.py                     # BatchProvider (REQUEST: BatchService + BatchFetcher)
    import_.py                   # ImportProvider (REQUEST: ImportService + CsvImporter)
    ocr.py                       # OcrProvider (APP: TextractService, GeminiService, OcrPipeline → PassportRecognizer)
    storage.py                   # StorageProvider (APP: BaseStorage for FSM cleanup)
    unitalk.py                   # UnitalkProvider (APP: httpx.AsyncClient + UnitalkService → CallInitiator, CallHistoryReader)
    call_poller.py               # CallPollerProvider (APP: CallPollerService → CallResultPoller, CallPollerEnsurer)
    webhook.py                   # WebhookProvider (APP: WebhookResultStore/Writer/Consumer — Redis injected from libs)
    trainee_session.py           # TraineeSessionProvider (APP: RedisTraineeSession)
    call_state.py                # CallStateProvider (APP: RedisCallState)
    dev_load.py                  # DevLoadProvider (APP: DevLoadService)
  features/
    __init__.py                  # auto_discover() -> list[Router]
    trainee/                     # Trainee private chat (Phase 14)
      __init__.py                # setup() → Router + F.chat.type==PRIVATE + ManagerAccessMW + Dialog
      states.py                  # ManagerSG (onboarding, batch_list, contact_card)
      templates/
        __init__.py              # Re-exports AccessTemplates, BatchListTemplates, ContactCardTemplates, OnboardingTemplates
        access.py                # AccessTemplates — no_access, deactivated, text_only, start_blocked
        batch_list.py            # BatchListTemplates — batch_header, batch_empty, status_icon, btn_new_batch
        contact_card.py          # ContactCardTemplates — contact_card, call results, call errors, buttons
        onboarding.py            # OnboardingTemplates — help_instruction, btn_understood
      types.py                   # BatchEntry(TypedDict) — typed FSM batch structure
      handlers/
        __init__.py              # register_all(router) — ПОРЯДОК ВАЖЕН: start_router ДО dialog
        start.py                 # /start → dialog_manager.start() + call protection + batch persistence
      dialog/
        __init__.py              # create_dialog() → Dialog (2 windows)
        windows/
          onboarding.py          # onboarding window: instruction + "Понятно" button → switch to batch_list
          batch_list.py          # batch list getter (BatchFetcher, ManagerRoleReader, WebhookResultConsumer) + BatchEntry
          helpers.py             # find_batch_entry() + merge_webhook_results() — shared by batch_list and contact_card
          contact_card.py        # contact card getter + _base_card() + widget constants
          contact_card_actions.py # on_call/on_retry/on_cancel_call handlers (extracted from contact_card.py)
    topic/                       # setup() -> Router with TopicAccessMiddleware + ContentFilterMiddleware(rules) + sub-routers
      states.py                  # TopicSG (waiting_csv, waiting_manager_id, waiting_passport_photo, waiting_pseudonym, waiting_email, waiting_password)
      callbacks.py               # TopicMenuCallback(CallbackData), ManagerActionCallback(CallbackData)
      menu.py                    # build_menu_keyboard(), MENU_ITEMS
      provide_menu.py            # provide_menu(bot) — startup hook
      templates/                 # Per-handler bilingual templates (_t(ru, uz))
        __init__.py              # Re-exports all template classes
        menu.py                  # MenuTemplates — header, buttons, no_access, use_menu_buttons
        monitor.py               # MonitorTemplates — poller_list, no_active_pollers, btn_pollers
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
          get_passport.py        # Step 2: photo/document → OcrPipeline → extracted name
          get_pseudonym.py       # Step 3: pseudonym validation (3–50 chars)
          get_email.py           # Step 4: email validation → transition to password step
          get_password.py        # Step 5: password validation → upsert manager → done
        monitor.py               # monitor_router: on_pollers (active poller count + elapsed)
        trainee_list.py          # trainee_list_router: list/card/activate/deactivate + FSM cleanup
  templates/                      # (empty — lifecycle texts moved to libs/bot_info.py)
  webhook/
    __init__.py                  # empty
    models.py                    # CallEndPayload, CallData (Pydantic) — Unitalk webhook JSON
    unitalk.py                   # handle_call_end() — Unitalk CALL_END handler
    server.py                    # create_webhook_app() + run_webhook_server() — aiohttp alongside polling
```
