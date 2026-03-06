# Project Structure
File map for the codebase. Update when adding new modules.
```
main.py                          # Prod entry point: json_logs=True, no seeds/ngrok
main_dev.py                      # Dev entry point: json_logs=False, seeds, ngrok, cleanup
call_bot/
  app/
    __init__.py                  # Re-exports: create_bot, create_container, create_dispatcher, on_startup, on_shutdown
    bot.py                       # create_bot(settings) -> Bot
    container.py                 # create_container() -> AsyncContainer
    dispatcher.py                # create_dispatcher(storage) -> Dispatcher (middleware + routers)
    prod.py                      # on_startup(bot), on_shutdown(container, storage), _setup_bot_info(bot)
    dev.py                       # DevState, _build_manager_seeds(), dev_on_startup(), dev_on_shutdown()
  config.py                      # Settings(BaseSettings) + get_settings() — includes redis_url, unitalk_* fields
  errors.py                      # CallBotError hierarchy
  i18n.py                        # _t(ru, uz), _plural_ru(), _plural_uz()
  logging_config.py              # setup_logging(json_logs=bool)
  common/constants.py            # BATCH_SIZE, DB_SCHEMA
  common/schedule_delete.py      # Shared schedule_delete() — auto-delete after delay
  models/contact.py              # Contact(BaseModel, frozen)
  models/enums.py                # ManagerRole(StrEnum)
  models/manager.py              # Manager(BaseModel, frozen)
  ngrok_tunnel.py                # start_tunnel(), stop_tunnel() — ngrok for dev webhooks
  services/
    protocols.py                 # CallInitiator, BatchFetcher, CsvImporter, WebhookResultWriter, WebhookResultConsumer
    results.py                   # ImportResult (frozen dataclass)
    batch_service.py             # BatchService(ContactBatchReader) — get_batch(last_contact_id), calc_start_position()
    import_service.py            # ImportService(ContactPhoneChecker, ContactBulkWriter)
    unitalk_service.py           # UnitalkService(httpx.AsyncClient) — direct_call()
    webhook_result_store.py      # WebhookResultStore(Redis) + CallResult — Redis hash for webhook results
    dev_load.py                  # DevLoadService(ManagerBulkWriter, ManagerBulkDeleter, ContactBulkDeleter) — dev seed/cleanup
  repositories/
    protocols.py                 # ContactBatchReader, ContactPhoneChecker, ContactByIdReader, ContactBulkWriter, ContactBulkDeleter, ManagerAuthChecker, ManagerRoleReader, ManagerListReader, ManagerActiveWriter, ManagerBulkWriter, ManagerBulkDeleter
    contact_repo.py              # ContactRepository(AsyncClient) — includes delete_all()
    manager_repo.py              # ManagerRepository(AsyncClient) — includes upsert(), delete_by_telegram_ids()
  providers/
    __init__.py                  # get_all_providers() auto-discovery
    infra.py                     # InfraProvider (APP: Settings, Supabase)
    contact.py                   # ContactProvider (REQUEST: repo + ContactBatchReader/PhoneChecker/ByIdReader/BulkWriter/BulkDeleter)
    batch.py                     # BatchProvider (REQUEST: BatchService + BatchFetcher)
    import_.py                   # ImportProvider (REQUEST: ImportService + CsvImporter)
    manager.py                   # ManagerProvider (REQUEST: repo + ManagerAuthChecker/RoleReader/ListReader/ActiveWriter/BulkWriter/BulkDeleter)
    storage.py                   # StorageProvider (APP: BaseStorage for FSM cleanup)
    unitalk.py                   # UnitalkProvider (APP: httpx.AsyncClient + UnitalkService)
    webhook.py                   # WebhookProvider (APP: Redis + WebhookResultStore/Writer/Consumer)
    dev_load.py                  # DevLoadProvider (APP: DevLoadService)
  middleware/
    __init__.py                  # get_global_middleware() explicit ordered list
    error_handler.py             # TelegramErrorMiddleware
    logging_context.py           # LoggingContextMiddleware
  features/
    __init__.py                  # auto_discover() -> list[Router]
    trainee/                     # Trainee private chat (Phase 14)
      __init__.py                # setup() → Router + F.chat.type==PRIVATE + ManagerAccessMW + Dialog
      states.py                  # ManagerSG (onboarding, batch_list, contact_card)
      templates.py               # ManagerTemplates — access + filter + dialog + start + onboarding + call results
      types.py                   # BatchEntry(TypedDict) — typed FSM batch structure
      middleware/
        access.py                # ManagerAccessMiddleware(ManagerAuthChecker) + TTLCache (на родителе)
        content_filter.py        # ContentFilterMiddleware (на dialog sub-router)
      handlers/
        __init__.py              # register_all(router) — ПОРЯДОК ВАЖЕН: start_router ДО dialog
        start.py                 # /start → dialog_manager.start() + call protection + batch persistence
      dialog/
        __init__.py              # create_dialog() → Dialog (2 windows)
        windows/
          onboarding.py          # onboarding window: instruction + "Понятно" button → switch to batch_list
          batch_list.py          # batch list getter (BatchFetcher, ManagerRoleReader, WebhookResultConsumer) + BatchEntry
          contact_card.py        # contact card getter (ContactByIdReader, WebhookResultConsumer) + BatchEntry + call flow state machine
    topic/                       # setup() -> Router with TopicAccessMiddleware + sub-routers
      states.py                  # TopicSG (waiting_csv, waiting_manager_id)
      callbacks.py               # TopicMenuCallback(CallbackData), ManagerActionCallback(CallbackData)
      menu.py                    # build_menu_keyboard(), MENU_ITEMS
      templates.py               # TopicTemplates (Russian-only)
      provide_menu.py            # provide_menu(bot) — startup hook
      handlers/                  # sub-router per flow
        __init__.py              # register_all(router) — include sub-routers
        upload.py                # upload_router: on_upload, on_csv_received, on_non_csv
        clear.py                 # clear_router: on_clear
        add_trainee.py           # add_trainee_router: on_add_manager, on_manager_id_entered
        trainee_list.py          # trainee_list_router: list/card/activate/deactivate + FSM cleanup
      services/message_tracker.py # FSMMessageTracker impl (bulk + named tracking)
      middleware/topic_access.py # TopicAccessMiddleware (импорт schedule_delete из common/)
  templates/bot_description.py   # BotDescriptionTemplates (lifecycle texts)
  webhook/
    __init__.py                  # empty
    models.py                    # CallEndPayload, CallData (Pydantic) — Unitalk webhook JSON
    unitalk.py                   # handle_call_end() — Unitalk CALL_END handler
    server.py                    # create_webhook_app() + run_webhook_server() — aiohttp alongside polling
```
