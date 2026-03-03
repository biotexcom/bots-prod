# Architecture (Layered)
Before creating modules or deciding where code belongs, read the skills:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/` (layers, UoW, events, DI, middleware)
- `~/.claude/skills/python-design-patterns/SKILL.md` and relevant `references/` (GoF, SOLID, combinations)
## CRITICAL
1. **Handler/Dialog → Service → Repository** — dependencies point DOWN only; never import upward
2. **Service returns frozen dataclass** — immutable business results with `@dataclass(frozen=True, slots=True)`
3. **Repository returns Pydantic BaseModel** — validated data from DB with `ConfigDict(frozen=True)`
## HIGH
4. **Handlers AND dialog getters are thin** — parse input, call service, format output; zero business logic. Dialog getters return `dict` for widgets, `on_click` calls service and switches window
5. **One service per aggregate** — cross-aggregate logic goes in a coordinator service, not service-to-service calls
6. **Repository = data access only** — Supabase queries, no business rules; service never touches `AsyncClient` directly
7. **No Telegram types in services** — pass primitives (`int`, `str`), never `Message` / `CallbackQuery` / `User`
8. **Presentation layer = `features/`** — each feature is a subpackage with `setup() -> Router`. Dialogs (aiogram-dialog) and plain handlers both live in `features/`
## MEDIUM
9. **Protocol for repository interfaces** — define in `services/protocols.py`, implement in `repositories/`
10. **No service-to-service calls** — use coordinator service or domain events for cross-aggregate operations
11. **Validation placement** — Pydantic for structure/format, Service for business rules, DB for constraints
## Project Structure
```
main.py                          # Entry point: create_dp(RedisStorage), main() — uses 3 discovery functions
call_bot/
  config.py                      # Settings(BaseSettings) + get_settings() — includes redis_url, unitalk_* fields
  errors.py                      # CallBotError hierarchy
  i18n.py                        # _t(ru, uz), _plural_ru(), _plural_uz()
  logging_config.py              # setup_logging(json_logs=bool)
  common/constants.py            # BATCH_SIZE, DB_SCHEMA
  common/schedule_delete.py      # Shared schedule_delete() — auto-delete after delay
  models/contact.py              # Contact(BaseModel, frozen)
  models/enums.py                # ManagerRole(StrEnum)
  models/manager.py              # Manager(BaseModel, frozen)
  services/
    protocols.py                 # ContactReader, ContactWriter, ManagerReader, CallInitiator (Protocol)
    results.py                   # ImportResult, CallResult (frozen dataclass)
    batch_service.py             # BatchService(ContactReader)
    call_result_service.py       # CallResultService(ContactWriter)
    import_service.py            # ImportService(ContactReader, ContactWriter)
    unitalk_service.py           # UnitalkService(httpx.AsyncClient) — direct_call()
  repositories/contact_repo.py   # ContactRepository(AsyncClient)
  repositories/manager_repo.py   # ManagerRepository(AsyncClient)
  providers/
    __init__.py                  # get_all_providers() auto-discovery
    infra.py                     # InfraProvider (APP: Settings, Supabase)
    contact.py                   # ContactProvider (REQUEST: repo + protocol aliases)
    batch.py                     # BatchProvider (REQUEST: BatchService)
    call_result.py               # CallResultProvider (REQUEST: CallResultService)
    import_.py                   # ImportProvider (REQUEST: ImportService)
    manager.py                   # ManagerProvider (REQUEST: repo + protocol alias)
    unitalk.py                   # UnitalkProvider (APP: httpx.AsyncClient + UnitalkService)
  middleware/
    __init__.py                  # get_global_middleware() explicit ordered list
    error_handler.py             # TelegramErrorMiddleware
    logging_context.py           # LoggingContextMiddleware
  features/
    __init__.py                  # auto_discover() -> list[Router]
    manager/                     # Manager private chat (Phase 14)
      __init__.py                # setup() → Router + F.chat.type==PRIVATE + ManagerAccessMW + Dialog
      states.py                  # ManagerSG (batch_list, contact_card, call_result)
      templates.py               # ManagerTemplates — access + filter + dialog + start + help
      middleware/
        access.py                # ManagerAccessMiddleware + TTLCache (на родителе)
        content_filter.py        # ContentFilterMiddleware (на dialog sub-router)
      handlers/
        __init__.py              # register_all(router) — ПОРЯДОК ВАЖЕН: start_router ДО dialog
        start.py                 # /start → dialog_manager.start()
        help.py                  # /help → ManagerTemplates.help_instruction()
      dialog/
        __init__.py              # create_dialog() → Dialog (3 windows)
        windows/
          batch_list.py          # batch list getter + widget
          contact_card.py        # contact card getter + widget
          call_result.py         # call result on_click handlers
    topic/                       # setup() -> Router with TopicAccessMiddleware + sub-routers
      states.py                  # TopicSG (waiting_csv, waiting_manager_id)
      callbacks.py               # TopicMenuCallback(CallbackData)
      menu.py                    # build_menu_keyboard(), MENU_ITEMS
      templates.py               # TopicTemplates (Russian-only)
      provide_menu.py            # provide_menu(bot) — startup hook
      handlers/                  # sub-router per flow
        __init__.py              # register_all(router) — include sub-routers + error handler
        upload.py                # upload_router: on_upload, on_csv_received, on_non_csv
        clear.py                 # clear_router: on_clear
        add_manager.py           # add_manager_router: on_add_manager, on_manager_id_entered
        errors.py                # topic_error_handler (на общий topic_router)
      services/message_tracker.py # MessageTracker (FSM-based msg ID tracking)
      middleware/topic_access.py # TopicAccessMiddleware (импорт schedule_delete из common/)
  templates/bot_description.py   # BotDescriptionTemplates (lifecycle texts)
```
