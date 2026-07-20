# Handlers
## Feature lifecycle
Features register `@router.startup()` / `@router.shutdown()` in `setup()` for init/cleanup.
## CRITICAL
1. **Handlers are thin** — parse input → call service → send response; zero business logic. If a handler has 5+ steps of orchestration (get data → call API → handle error → write state → render), extract a service.
2. **Max 5 DI deps per handler** — 6+ `FromDishka[...]` parameters means too many responsibilities. Extract a coordinator service.
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`.
4. **Trainee: callback handlers + render** — `TraineeAction(CallbackData)` for trainee actions; render via `_edit_message()`. No aiogram-dialog.
5. **Descriptive DI parameter names** — `trainee_session` not `session`, `contact_caller` not `caller`. Name must tell what the dep IS without reading the type annotation.
## HIGH
6. **Feature auto-discovery** — `auto_discover()` scans subpackages for `setup() -> Router`. `PRIORITY` dict controls ordering. No manual registration in main.py.
7. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)`. State persists across restarts.
8. **FSMStrategy.CHAT_TOPIC** — set on Dispatcher for FSM key isolation. Key = `(chat_id, chat_id, thread_id)` — topic-shared: every writer in one topic shares FSM state (in private chats chat == user, so behaviour is unchanged there). Drift-locked in `tests/apps/call_bot/test_main.py`.
9. **Sub-routers per flow** — multi-flow features create `handlers/` with one Router per flow. Common middleware on parent (inherited). `register_all(router)` includes all sub-routers.
10. **Sub-router order matters** — `include_router()` order = handler priority. Command handlers (`/start`) BEFORE content-filter sub-router, otherwise filter blocks commands.
11. **`@inject` AFTER `@router`** — Dishka `@inject` decorator goes AFTER `@router.message(...)` / `@router.callback_query(...)`.
12. **Callback answer pattern** — `CallbackAnswerMiddleware(pre=True)` auto-answers all callbacks. Handlers WITH dynamic text use `@flags.callback_answer(pre=False)` between `@router` and `@inject`, plus `callback_answer: CallbackAnswer` parameter, set `.text`. Decorator order CRITICAL: `@router` → `@flags` → `@inject` → `async def`.
13. **Background render** — `fire_and_forget_render()` for edit_message handlers. NOT for send_message handlers that need msg_id back. Strong-reference set + `add_done_callback` for error logging.
## MEDIUM
14. **Error handling: expected vs unexpected** — expected business errors catch in handler → reply to user. Unexpected propagate to `TelegramErrorMiddleware`. Catch `ContactNotFoundError`, show alert via `callback.answer()`.
15. **CallbackData prefix uniqueness** — every `CallbackData` class has a unique prefix. Before adding a new one, `grep -r 'prefix=' */callbacks.py` to verify no collision. 64-byte serialization budget — pick short prefixes for high-cardinality classes.
16. **Webhook handler** — FastAPI route with `DishkaRoute` + `FromDishka[Type]`. `_verify_secret` via `Depends()`. Reads per-user state via injected services, never directly from Redis in the route function.
17. **Assert type narrowing** — `assert isinstance(event, Message)`, `assert callback.bot is not None` for aiogram dynamic types.
18. **Edit-only message updates** — `_edit_message()` tries `edit_message_text()`, catches `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError`, logs and returns. No fallback `send_message`. `TelegramNetworkError` NOT caught (transient — propagates to fire-and-forget callback). Stale msg_id recovery is via `/start`.
19. **/start full onboarding** — always sends 3 onboarding messages regardless of returning trainee. Old bot messages deleted via `delete_messages()` before reset. Empty-state placeholder + 🔄 Обновить when batch is exhausted.
20. **Card on_call marks WRONG_PHONE** before rendering error card.
21. **Card on_refresh marks called** when refresh finds a final result, before re-rendering.
22. **Disposition — no external sync** — `on_disposition`: fetch → `apply_disposition()` → patch contact → fire-and-forget render.
23. **Call button after disposition** — `_CALL_AFTER_DISPOSITIONS` frozenset whitelists which dispositions still show 📞 (currently `not_talked`, `no_audio`, `no_answer`, `busy`).
24. **Mini App buttons** — `InlineKeyboardButton(web_app=WebAppInfo(url=settings.call.webapp_url))` when `call_state.answered=True`. PUT `/form/{id}` triggers card re-render after save (best-effort).
25. **POST /api/webapp/error** — frontend error reporting. Auth via `get_telegram_user`. Rate limit 10/min per user via in-memory `TTLCache`. Logs `logger.error("webapp_error", ...)` → TelegramErrorHandler. No service layer — endpoint logs directly.
26. **POST /api/webapp/contact** — create contact with `status=assigned`, `disposition=manually_added`. Validates 1-5 phones. Returns `{ contact_id }`.
## Feature-specific handler rules (path-scoped)
§27–29 обзвон /start+tabs+cards → `handlers-obzvon.md` (auto-loads on `apps/call_bot/**`). §30–40 potential pipeline + libs/flows consumer contract → `handlers-potential.md` (auto-loads on `apps/potential/**`, `libs/flows/**`).
## New feature package checklist (MANDATORY)
A new top-level feature package (`<project>/features/<name>/`) is complete ONLY with ALL of:
- `setup() -> Router` discovered by `auto_discover()` (§6); priority registered if order matters.
- Access layer — `ManagerAccessMiddleware` on the parent for internal/private surfaces, OR an inverse `NotManager` filter at HIGHEST priority for PUBLIC surfaces (see `middleware.md`).
- `PrivateChatFilter` on the parent (message + callback) for DM surfaces.
- `templates.py` — every user-facing string via `_t(ru, uz)` + a UZ-branch test; no strings in handlers.
- `content_mw.register(state, ContentRule(...))` for every `waiting_*` state (drift-locked).
- DI provider in its OWN file under `<project>/providers/` — zero edits elsewhere.
- Structured logging per `.claude/rules/logging.md` (`module` tag, `flow_run_id`, `*_started`/`*_completed`, behavioural capture at INFO).
- Behavioural capture is inherited from `BehaviourLogMiddleware` (no manual raw logging in handlers); the feature emits only business events carrying `manager_id` + `contact_id` + `flow_run_id`. Drift-locked.
- Tests mirroring source under `tests/<project>/features/<name>/`: unit + handler-integration via `MockTelegramBot` + one E2E happy-path & one failure-path.
- Business spec `docs/<project>/<name>.md` (phase's final task).
- No cross-project imports — shared code in `libs/`.
