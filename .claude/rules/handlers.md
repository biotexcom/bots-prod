# Handlers & Dialogs
Before writing handlers or dialogs, read the skill:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/`
For aiogram-dialog API details, use Context7: `resolve-library-id` → `query-docs` for `aiogram-dialog`.
For middleware patterns (outer/inner, ContextVar): `~/.claude/skills/python-layered-architecture/references/middleware-patterns.md`
## CRITICAL
1. **aiogram-dialog for manager UI** — Window = getter (data) + widgets (UI) + on_click (actions); one message redrawn between windows
2. **Handlers are thin** — parse input → call service → send response; zero business logic
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`
## HIGH
4. **getter = async function** — receives `FromDishka[Protocol]` via DI (never concrete class), returns `dict` for widget rendering
5. **Navigation** — `dialog_manager.switch_to(State)` between windows, `Back()` widget to go back
6. **Data passing** — `dialog_manager.dialog_data["contact_id"]` for inter-window state within a dialog
7. **Feature auto-discovery** — `auto_discover()` in `features/__init__.py` scans subpackages for `setup() -> Router`. Each feature is self-contained. `PRIORITY` dict controls ordering. No manual registration in main.py
8. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)` in `create_dp()`. State persists across restarts. aiogram-dialog manages dialog state internally; FSM for non-dialog flows stored in Redis
## MEDIUM
9. **Call button** — `Button(on_click=on_call)` calls `CallInitiator.direct_call()` via Unitalk API. `on_call_impl` (pure logic) returns error string or None. Wrapper `on_call` shows `callback.answer()` with result. `sip_line` from `dialog_data` (stored by batch_list_getter), `phone` from `dialog_data` (stored by contact_card_getter). Reached/not_reached buttons on same contact_card window — update `call_state` in FSM batch, switch back to batch_list
10. **Owner filter** — `OwnerFilter(ManagerReader)` in `filters/roles.py`; DB-driven via `ManagerReader` protocol. Wrapped in `_OwnerOnlyFilter(BaseFilter)` inside feature that resolves DI container from `**data` kwargs
11. **Error in getter/on_click** — let it propagate to `TelegramErrorMiddleware`; don't catch and swallow in dialog code
12. **Admin FSM flow** — `/upload` sets `_AdminUploadSG.waiting_csv` (local to feature) → file handler validates `.csv` extension → downloads bytes → calls service → clears state. Non-document catch-all reminds to send CSV
13. **Router error handler** — `@admin_router.errors()` catches `ImportValidationError` → replies with `AdminTemplates.import_error()`. Return `True` to mark handled, `False` to propagate
14. **`@inject` on FSM handlers** — Dishka `@inject` decorator goes AFTER `@router.message(...)`, not before. Handler receives `FromDishka[Service]` in signature
15. **impl/wrapper split for testable DI** — dialog getters/handlers: `*_impl` (pure logic, testable) + `@inject` wrapper. Plain FSM handlers: `@inject` directly on handler, test with `MockTelegramBot` + DI mocks
16. **Topic CallbackData menu** — `TopicMenuCallback(CallbackData, prefix="topic_menu")` with `action: str`. `build_menu_keyboard()` creates `InlineKeyboardMarkup` from `MENU_ITEMS`. `provide_menu(bot)` sends at startup via `dp.startup.register()`
17. **Topic FSM flow** — `TopicSG(StatesGroup)` in `states.py` with `waiting_csv` and `waiting_manager_id`. `@router.callback_query(TopicMenuCallback.filter(F.action == "..."))` for menu buttons
18. **TopicAccessMiddleware** — `BaseMiddleware` on feature router outer middleware (message + callback_query). Checks `chat_id == owner_group_id`, `thread_id == owner_thread_id`, resolves `ManagerAuthChecker` from Dishka. Non-owner CallbackQuery → popup alert; non-owner Message → reply + `schedule_delete()`
19. **FSMMessageTracker** — protocols: `BulkMessageTracker` (track/send_and_track/clear_all) + `NamedMessageTracker` (track_named/get_named/delete_named). `FSMMessageTracker` implements both. Bulk tracking for "Clear" button, named tracking for manager list/card messages
20. **FSMStrategy.USER_IN_TOPIC** — set on Dispatcher for forum topic FSM isolation. Key = `(chat_id, user_id, thread_id)` — prevents cross-topic interference
21. **Sub-routers per flow** — feature with multiple flows creates `handlers/` with separate Router per flow (`upload_router`, `clear_router`, `add_manager_router`). Common middleware on feature router (inherited by sub-routers). Flow-specific middleware/filters on sub-router. `handlers/__init__.py` contains `register_all(router)` which includes all sub-routers. Error handler registered on the feature router (catches errors from all sub-routers)
22. **ManagerAccessMiddleware** — `features/trainee/middleware/access.py`. On parent router (message + callback_query). DB check via `ManagerAuthChecker` → TTLCache(maxsize=10_000, ttl=86400) for denied users. `data["trainee"] = manager` for active. Messages NOT deleted in private chat
23. **ContentFilterMiddleware** — `features/trainee/middleware/content_filter.py`. On dialog sub-router (message only, NOT callback_query). Blocks ALL messages reaching dialog — /start caught earlier by handlers/start.py. Reply + `schedule_delete()` both after 3s. No content_type check needed
24. **Manager sub-router order is critical** — `register_all(router)` includes `start_router` FIRST, then `dialog` SECOND. aiogram tries sub-routers in order of `include_router()`. /start must be caught before dialog, otherwise ContentFilterMiddleware on dialog blocks it. If order is wrong, /start → dialog → ContentFilterMW → deleted as junk
25. **Manager middleware placement** — ManagerAccessMiddleware on parent router (message + callback_query) as access gate. ContentFilterMiddleware on dialog sub-router (message only) as cleanup gate. Flow: /start → AccessMW ✅ → start_router catches → done. Junk → AccessMW ✅ → start_router skips → dialog → ContentFilterMW → delete. Button → AccessMW ✅ → dialog handles (ContentFilterMW not on callback_query)
26. **Webhook handler** — aiohttp `web.Request` → verify secret → parse payload → store result in Redis → trigger BgManager.update() → return 200. Webhook results stored separately from FSM (Redis hash), merged by dialog getters
27. **BgManagerFactory** — `setup_dialogs(dp)` returns it. Store at startup, pass to webhook server. `bg.update({})` triggers dialog window redraw from background
28. **Conditional widget visibility** — `when="no_result"` hides call/reached/not_reached buttons when webhook result arrives. `when="has_result"` shows `result_text` Format. Getters set `has_result`/`no_result` booleans
29. **Manager management sub-router** — `features/topic/handlers/managers.py`. Uses `FSMMessageTracker` with named keys `mgr_list`/`mgr_card` instead of manual FSM keys. `ManagerActionCallback(prefix="mgr")` with `action` (list/detail/activate/deactivate/back), `manager_id`, `page`. DI: `ManagerListReader` + `ManagerActiveWriter`. Deactivation clears trainee FSM+dialog state via `BaseStorage` from DI (StorageProvider). Pure functions `build_list_text/keyboard`, `build_card_text/keyboard` for testability
