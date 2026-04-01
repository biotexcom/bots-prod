# Handlers
Before writing handlers, read the skill:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/`
For middleware patterns: see `middleware.md` and `~/.claude/skills/python-layered-architecture/references/middleware-patterns.md`
## Feature lifecycle
Features register `@router.startup()` / `@router.shutdown()` in `setup()` for init/cleanup. Topic: `setup_bot_info` + `provide_menu` startup, delete menu shutdown. Dev: `register_redis_hook_globally()` on dp, seed hooks in trainee `setup()` (debug only).
## CRITICAL
1. **Handlers are thin** — parse input → call service → send response; zero business logic. If handler has 5+ steps of orchestration (get data → call API → handle error → write state → render) — extract a service. Handler should be: parse → call → render
2. **Max 5 DI deps per handler** — if a handler needs 6+ `FromDishka[...]` parameters, it has too many responsibilities. Extract a service that encapsulates the logic and inject that service instead. Examples: `on_call`: 3 deps (ContactCaller, CardDataFetcher, RedisTraineeSession); `on_refresh`: 3 deps (CallHistoryRefresher, CardDataFetcher, RedisTraineeSession); `on_disposition`: 4 deps (DispositionApplier, DispositionReporter, CardDataFetcher, RedisTraineeSession)
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`
4. **Trainee: callback handlers + render** — `TraineeAction(CallbackData)` for all trainee actions. `render_card()` / `render_batch_list()` → `_edit_or_send()`. No aiogram-dialog
5. **Descriptive DI parameter names** — `trainee_session` not `session`, `contact_caller` not `caller`, `history_refresher` not `refresher`, `sheets_reporter` not `reporter`. Name must tell what the dependency IS and WHERE it comes from without reading the type annotation
## HIGH
6. **Feature auto-discovery** — `auto_discover()` in `features/__init__.py` scans subpackages for `setup() -> Router`. Each feature is self-contained. `PRIORITY` dict controls ordering. No manual registration in main.py
7. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)` in `create_dp()`. State persists across restarts. Topic handlers use FSM for multi-step flows
8. **FSMStrategy.USER_IN_TOPIC** — set on Dispatcher for forum topic FSM isolation. Key = `(chat_id, user_id, thread_id)` — prevents cross-topic interference
9. **Sub-routers per flow** — feature with multiple flows creates `handlers/` with separate Router per flow. Common middleware on feature router (inherited by sub-routers). Flow-specific middleware/filters on sub-router. `handlers/__init__.py` contains `register_all(router)` which includes all sub-routers
10. **Sub-router order matters** — `include_router()` order = handler priority. Command handlers (e.g. /start) BEFORE content filter sub-router, otherwise filter blocks commands
11. **`@inject` on handlers** — Dishka `@inject` decorator goes AFTER `@router.message(...)` or `@router.callback_query(...)`. Handler receives `FromDishka[Service]` in signature
## MEDIUM
10. **Error handling: expected vs unexpected** — expected business errors (`ImportValidationError`) catch in the handler → reply to user. Unexpected errors propagate to `TelegramErrorMiddleware`. In trainee handlers — catch `ContactNotFoundError`, show alert via `callback.answer()`
11. **CallbackData pattern** — `TraineeAction(CallbackData, prefix="trainee")` with `action: str` and optional `contact_id: int | None`. Topic uses `TopicMenuCallback` + `ManagerActionCallback`
12. **FSMMessageTracker** — bulk tracking (track/send_and_track/clear_all) + named tracking (track_named/get_named/delete_named). Used in topic handlers. Trainee uses `RedisTraineeSession.save_msg_id()` instead
13. **Webhook handler** — FastAPI `call_bot/api/routes/unitalk.py` with `DishkaRoute` + `FromDishka[Type]`. `_verify_secret` via `Depends()`, `CallEndPayload` as body param → `call_state.set_result()` → `call_marker.mark_called()` (skip NOMONEY) → `render_card()` → 200. Separate uvicorn process. Reads `lang` from `data.call_state.lang` (saved when trainee clicked "Call")
14. **Assert type narrowing** — `assert isinstance(event, Message)`, `assert callback.bot is not None` in handlers for aiogram dynamic types
15. **Edit-or-send fallback** — `_edit_or_send()` in `render_card.py`: try `edit_message_text()`, catch `TelegramBadRequest`/`TelegramNotFound`, fall back to `send_message()` + update `msg_id` in Redis
16. **Two messages on /start** — Message 1: instruction (permanent). Message 2: "Understood" button → edited to batch → card → batch. `msg_id` in Redis = message 2 ID
17. **/start preserves batch** — `reconcile()` marks called + keeps assigned contacts (no release). `reset_keep_cursor()` clears batch/msg_id/onboarding. Call states NOT reset — preserved for batch resume. Old bot messages deleted via `delete_messages()` before reset
18. **Batch handlers pass telegram_id** — `on_understood`/`on_new_batch` pass `telegram_id` to `get_batch(telegram_id, last_contact_id)` for atomic assignment
19. **Card on_call marks WRONG_PHONE** — `on_call` calls `call_marker.mark_called(contact_id, "WRONG_PHONE")` before rendering error card
20. **Card on_refresh marks called** — when refresh finds a final result, calls `call_marker.mark_called(contact_id, state)` before re-rendering
21. **Disposition sheets sync** — after `apply_disposition()`, service resolves manager + builds row (while REQUEST scope + `_lang_var` alive). ALL Sheets ops run in background `create_task`: first disposition → `asyncio.Lock` per telegram_id → create → save sid → share → header → append → notify "Таблица создана" (via handler callback). Subsequent → append only (silent). `_pending: set[Task]` for GC protection. Handler passes `notify: Callable[[str], Awaitable[None]]` (sends message + schedule_delete). No email → popup + error log. Sheets API down → error/warning log, disposition still saved in DB
