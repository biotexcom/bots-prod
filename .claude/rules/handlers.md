# Handlers & Dialogs
Before writing handlers or dialogs, read the skill:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/`
For aiogram-dialog API details, use Context7: `resolve-library-id` → `query-docs` for `aiogram-dialog`.
For middleware patterns: see `middleware.md` and `~/.claude/skills/python-layered-architecture/references/middleware-patterns.md`
## CRITICAL
1. **aiogram-dialog for interactive UI** — Window = getter (data) + widgets (UI) + on_click (actions); one message redrawn between windows
2. **Handlers are thin** — parse input → call service → send response; zero business logic
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`
## HIGH
4. **getter = async function** — receives `FromDishka[Protocol]` via DI (never concrete class), returns `dict` for widget rendering. Use `TypedDict` for getter return contract when dict has 3+ keys — keeps getter and widgets in sync
5. **Navigation** — `dialog_manager.switch_to(State)` between windows, `Back()` widget to go back
6. **Data passing** — `dialog_manager.dialog_data["key"]` for inter-window state within a dialog. Define `TypedDict` for dialog_data shape (e.g. `BatchEntry(TypedDict)`) — typed FSM state instead of stringly-typed dicts
7. **Feature auto-discovery** — `auto_discover()` in `features/__init__.py` scans subpackages for `setup() -> Router`. Each feature is self-contained. `PRIORITY` dict controls ordering. No manual registration in main.py
8. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)` in `create_dp()`. State persists across restarts. aiogram-dialog manages dialog state internally; FSM for non-dialog flows stored in Redis
9. **FSMStrategy.USER_IN_TOPIC** — set on Dispatcher for forum topic FSM isolation. Key = `(chat_id, user_id, thread_id)` — prevents cross-topic interference
10. **Sub-routers per flow** — feature with multiple flows creates `handlers/` with separate Router per flow. Common middleware on feature router (inherited by sub-routers). Flow-specific middleware/filters on sub-router. `handlers/__init__.py` contains `register_all(router)` which includes all sub-routers
11. **Sub-router order matters** — `include_router()` order = handler priority. Command handlers (e.g. /start) BEFORE dialog sub-router, otherwise dialog middleware blocks commands
## MEDIUM
12. **Error handling: expected vs unexpected** — expected business errors (`ImportValidationError`) catch in the handler where context (FSMContext, tracker) is available → reply to user. Unexpected errors propagate to `TelegramErrorMiddleware`. Never catch expected errors in a separate error handler that lacks FSMContext. In dialog getters/on_click — let unexpected errors propagate, don't swallow
13. **`@inject` on FSM handlers** — Dishka `@inject` decorator goes AFTER `@router.message(...)`, not before. Handler receives `FromDishka[Service]` in signature
14. **impl/wrapper split for testable DI** — dialog getters/handlers: `*_impl` (pure logic, testable) + `@inject` wrapper. Plain FSM handlers: `@inject` directly on handler, test with `MockTelegramBot` + DI mocks
15. **CallbackData menu pattern** — `MenuCallback(CallbackData, prefix="...")` with `action: str`. `build_menu_keyboard()` creates `InlineKeyboardMarkup` from items dict. `provide_menu(bot)` sends at startup via `dp.startup.register()`
16. **FSMMessageTracker** — bulk tracking (track/send_and_track/clear_all) + named tracking (track_named/get_named/delete_named). **Every** bot reply and user message in tracked flows MUST go through tracker, never raw `message.answer()`. Catch errors in the handler where tracker is available
17. **Webhook handler** — aiohttp `web.Request` → verify secret → parse payload → store result → trigger background update → return 200. Results stored separately from FSM, merged by dialog getters
18. **BgManagerFactory** — `setup_dialogs(dp)` returns it. `set_bg_factory()` in `main.py` stores at module level (`common/bg.py`). `get_bg_factory()` used by poller service. Also stored in `app["bg_factory"]` for webhook aiohttp handler
19. **Conditional widget visibility** — `when="condition"` on widgets; getters set boolean flags to control visibility
20. **Assert type narrowing** — `assert isinstance(event, Message)`, `assert callback.bot is not None` in handlers for aiogram dynamic types. Acceptable for type narrowing where FSM state guarantees the type; not for business logic validation
21. **Edit-or-send fallback** — try `message.edit_text()`, catch `TelegramAPIError`, fall back to `message.answer()`. Used when message may already be deleted or unchanged
22. **Poller task lifecycle** — `CallPollerService.ensure_polling()` in getter (lazy restart), `cancel_poller()` in retry/cancel handlers. Registry in `common/active_pollers.py`: `PollerInfo(NamedTuple)` with `register_poller/unregister_poller/cancel_poller/get_active_pollers`. `poller_done_callback` removes from registry + logs exceptions. `ensure_polling()` accepts `lang: str` — user language from `_lang_var.get()` in getter/handler. Poller sets `_lang_var.set(lang)` before `bg.update()` — card redraws in user's language. Poller exits by: result found, timeout (10 min), webhook pre-delivered, or task cancelled
