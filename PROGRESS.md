# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–37 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563, 36aae96, bced9b0, 79e84eb, d532176, b98c984, a50fb05, d218e91, 3bc238c, 8600980, 0e34b49, 1a5a943)*

*(Phases 38–42 archived — see git history: 7be2bb0, 67a2019, Phase 40, eb7f6b3, f3c68f8)*

## Phase 43: Redis Storage — RedisTraineeSession + RedisCallState (4e54e9c)
**Date:** 2026-03-20
**Goal:** Create two Redis repository classes (`RedisTraineeSession`, `RedisCallState`) that will replace three fragmented storage layers (dialog_data, FSM context, WebhookResultStore) in Phase 44. Add `CallResult(StrEnum)` and `ContactState(frozen dataclass)` models.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/models/call_state.py` | `ContactState(frozen=True, slots=True)` — complete call state for a single contact: `result: CallResult \| None`, `seconds_talk: int`, `started_at: float \| None`, `phone: str \| None`, `before_call_error: CallError \| None`, `retry_count: int`. Returned by `RedisCallState.get_state()` |
| `call_bot/repositories/redis_session.py` | `RedisTraineeSession(Redis)` — Redis hash at `trainee:session:{telegram_id}`. Methods: `save_batch(tid, batch, last_contact_id)`, `get_batch(tid) -> list[int] \| None`, `get_last_contact_id(tid) -> int \| None`, `save_msg_id(tid, msg_id)`, `get_msg_id(tid) -> int \| None`, `reset(tid)`. All with `@stamina.retry`, 72h TTL refreshed on reads |
| `call_bot/repositories/redis_call_state.py` | `RedisCallState(Redis)` — Redis hash at `trainee:call:{telegram_id}` + flag key `trainee:calling:{telegram_id}`. Methods: `set_calling(tid, cid, phone, started_at)`, `set_result(tid, cid, result, seconds_talk)`, `set_error(tid, cid, error)`, `get_state(tid, cid) -> ContactState`, `clear_calling(tid, cid)`, `has_result(tid, cid) -> bool`, `has_active_call(tid) -> bool` (O(1) via flag key), `prepare_retry(tid, cid)` (increments retry_count, clears state), `reset(tid)`. All with `@stamina.retry`. Flag key TTL 11min, hash TTL 72h |
| `call_bot/providers/trainee_session.py` | `TraineeSessionProvider(Provider)` — APP scope, provides `RedisTraineeSession` backed by shared Redis from `InfraProvider` |
| `call_bot/providers/call_state.py` | `CallStateProvider(Provider)` — APP scope, provides `RedisCallState` backed by shared Redis from `InfraProvider` |
| `docs/plans/2026-03-20-phase43-redis-storage.md` | Implementation plan — Redis key schema, 6 tasks across 4 chunks |
| `tests/models/test_call_state.py` | 9 tests: defaults, result/calling/error/retry values, frozen, slots, equality |
| `tests/repositories/test_redis_session.py` | 13 tests: save/get batch, overwrite, user isolation, last_contact_id, msg_id, reset, TTL verification |
| `tests/repositories/test_redis_call_state.py` | 28 tests: set_calling (flag, retry preservation, phone preservation), set_result (stores, clears flag, preserves retry, without prior calling, has_result), set_error (stores, clears flag, preserves retry), get_state (default, contact/user isolation), clear_calling (started_at, flag, preserves result), prepare_retry (increment, clears state, double), has_active_call, reset, TTL (flag shorter than hash) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Added `CallResult(StrEnum)` with 4 members: `ANSWER`, `NOANSWER`, `BUSY`, `FAIL`. Updated `__all__` |
| `tests/models/test_enums.py` | Added `TestCallResult` class (5 tests): values, is_str, from_string, invalid_raises, has_exactly_four_members |
| `.claude/rules/project-structure.md` | Added `call_state.py`, `redis_session.py`, `redis_call_state.py`, `trainee_session.py`, `call_state.py` provider. Updated `enums.py` description to include `CallResult` |
| `.claude/rules/dependency-injection.md` | Added rule #11: `RedisTraineeSession + RedisCallState` — both APP scope, shared Redis from `InfraProvider` |
### How It Works
**Redis key schema:**
```
trainee:session:{telegram_id}     # Hash — TTL 72h (refreshed on read)
  batch         → JSON list of int (contact IDs)
  last_contact_id → str(int)
  msg_id        → str(int)

trainee:call:{telegram_id}        # Hash — TTL 72h (refreshed on read)
  {contact_id}  → JSON {started_at, phone, result, seconds_talk,
                         before_call_error, retry_count}

trainee:calling:{telegram_id}     # String "1" — TTL 11min
  (flag for O(1) has_active_call check)
```
**Read-modify-write pattern:** `_get_raw()` reads existing JSON blob for a contact, mutating methods merge new fields into it, `_save_raw()` writes back with pipeline (hset + expire + optional flag set/clear). Non-atomic but safe — one trainee per telegram_id, sequential UI interactions.
**TTL strategy:** 72h is a safety net, not a business limit. Read methods refresh TTL on every access. While trainee is active, TTL resets continuously. Calling flag has shorter 11min TTL (slightly > 10min poller timeout) — auto-expires if poller crashes.
### Design Decisions
- **No Protocols yet** — deferred to Phase 44 when consumers (handlers) are created (YAGNI)
- **`set_result(result: str)` accepts raw string** — webhook/poller passes raw Unitalk strings; validation at read time via `CallResult(data["result"])` in `get_state()`
- **Batch is `list[int]`** — single-field TypedDict is over-engineered; Phase 44 will add TypedDict if needed
- **`__slots__`** on both Redis classes — one instance per app, slots for consistency with architecture rules
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added 5 new files to call_bot/ sections |
| `.claude/rules/dependency-injection.md` | Added rule #11 for Redis providers |
| `.claude/rules/development-plan.md` | Phase 43 done, current → 44 |
### Test Results
- **66 new tests pass** (5 enum + 9 dataclass + 13 session + 28 call_state + 11 existing enum tests)
- Ruff clean, mypy clean (4 `type: ignore[misc]` on Redis `hget` matching project convention)
- Radon average A (1.42), bandit clean (0 issues), vulture clean (0 dead code)
- Manual mutation analysis: 25+ mutations checked across all 4 production files, all killed
- Commit: 4e54e9c

## Phase 44: Trainee Handlers — Dialog → Callback Handlers + Render (0f6c7f9, 019013a)
**Date:** 2026-03-20
**Goal:** Replace aiogram-dialog (3 windows + getters + bg.update) with plain callback handlers + render functions, using RedisTraineeSession + RedisCallState (from Phase 43) as the single storage layer.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/models/card_data.py` | `CardData(frozen=True, slots=True)` — complete data for card rendering: `contact: Contact`, `call_state: ContactState`, `msg_id: int \| None`. Returned by `TraineeCardService.get_card_data()` |
| `call_bot/services/trainee_card_service.py` | `TraineeCardService(__slots__)` — collects `CardData` from 3 sources: `ContactByIdReader.get_by_id()`, `RedisCallState.get_state()`, `RedisTraineeSession.get_msg_id()` |
| `call_bot/providers/trainee_card.py` | `TraineeCardProvider(Provider)` — REQUEST scope: `TraineeCardService` → `CardDataFetcher` via `AnyOf` |
| `call_bot/features/trainee/callbacks.py` | `TraineeAction(CallbackData, prefix="trainee")` — `action: str` + `contact_id: int \| None`. Actions: understood, contact, call, retry, back, new_batch |
| `call_bot/features/trainee/render.py` | Pure presentation: `format_card_text()` → `(str, CardFlags)`, `build_card_keyboard()`, `format_batch_text()` → `(str, BatchFlags)`, `build_batch_keyboard()` with colored `style` param, `_edit_or_send()` (edit or send new + update msg_id), `render_card()`, `render_batch_list()`, `contact_button_style()` (primary/success/danger) |
| `call_bot/features/trainee/handlers/batch.py` | `create_batch_router()` → `on_understood` (load batch via BatchFetcher + ManagerRoleReader, save to session, render), `on_back` (return to batch list), `on_new_batch` (next batch) |
| `call_bot/features/trainee/handlers/card.py` | `create_card_router()` → `on_contact` (show card via CardDataFetcher), `on_call` (initiate call via on_call_impl, set_calling, ensure_polling, render), `on_retry` (prepare_retry, re-call). `on_call_impl()` — pure function migrated from dialog |
| `tests/features/trainee/test_render.py` | 30 tests: contact_button_style (10), format_card_text (7), build_card_keyboard (3), build_batch_keyboard (4), format_batch_text (2), _edit_or_send (4) |
| `tests/features/trainee/test_card_handlers.py` | 6 tests: on_call_impl for all error scenarios (no sip, sip_not_found, sip_not_ready, wrong_phone, generic unitalk, success) |
| `tests/features/trainee/test_batch_handlers.py` | 6 tests: on_back/on_new_batch/get_batch_states logic |
| `tests/services/test_trainee_card_service.py` | 3 tests: returns CardData, delegates to correct sources, msg_id None |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/__init__.py` | Removed `create_dialog()` import. ContentFilterMiddleware moved to sub-router AFTER start/batch/card handlers (prevents blocking /start). No more aiogram-dialog setup |
| `call_bot/features/trainee/handlers/__init__.py` | `register_all()` now includes `create_start_router()` + `create_batch_router()` + `create_card_router()` in order |
| `call_bot/features/trainee/handlers/start.py` | Full rewrite: removed `dialog_manager.start()`, `FSMContext`, `time` import. Now uses `RedisCallState.has_active_call()` for protection, `session.reset()` + `call_state.reset()`, sends two messages (instruction + "Understood" button), saves `msg_id` |
| `call_bot/features/trainee/templates/onboarding.py` | New instruction text with sections (List/Card/Problem), added `ready_prompt()` method |
| `call_bot/features/trainee/templates/contact_card.py` | Added `call_result_exhausted()` — text for retry-exhausted contacts |
| `call_bot/services/protocols.py` | Added `CardDataFetcher(Protocol)`. Removed `WebhookResultWriter`, `WebhookResultConsumer`, `CallResultPoller` (dead protocols) |
| `call_bot/services/call_poller.py` | Full rewrite: deps changed from `(history, store, settings, bot)` to `(history, call_state, reader, session, settings, bot)`. `bg.update()` → `_render_result()` → `render_card()`. Silence timeout (60s) replaces general timeout (10min). Added `restore_active_pollers()` via Redis SCAN. Fixed bug: iterates all matching entries instead of `break` on first |
| `call_bot/providers/call_poller.py` | Updated deps: removed `WebhookResultWriter`, added `RedisCallState`, `ContactByIdReader`, `RedisTraineeSession`. Removed `CallResultPoller` from `AnyOf` |
| `call_bot/providers/contact.py` | Added APP-scope `contact_reader_app()` → `ContactByIdReader` for poller/webhook (stateless, safe to share) |
| `call_bot/repositories/redis_call_state.py` | Added `get_batch_states(tid, cids) -> dict[int, ContactState]` — single `hmget` instead of N `hget` calls |
| `call_bot/webhook/unitalk.py` | `result_store.store_result()` + `bg.update()` → `call_state.set_result()` + `render_card()` (immediate render ~1s) |
| `call_bot/webhook/server.py` | `create_webhook_app()` params: removed `bg_factory`/`result_store`, added `call_state`/`session`/`reader` |
| `main.py` | Removed `setup_dialogs()`, `set_bg_factory()`, `WebhookResultWriter`. Added `RedisCallState`/`RedisTraineeSession`/`ContactByIdReader` resolution. Added `restore_active_pollers()` at startup |
| `call_bot/features/topic/handlers/trainee_list.py` | Added `session.reset()` + `call_state.reset()` in `on_manager_deactivate` (Redis cleanup when owner deactivates trainee) |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/features/trainee/dialog/` | Entire directory (5 files) — replaced by callbacks + render |
| `call_bot/features/trainee/states.py` | `ManagerSG` no longer needed (no dialog windows) |
| `call_bot/features/trainee/types.py` | `BatchEntry`/`ContactCardData`/`BatchListData` — replaced by Redis models |
| `call_bot/common/bg.py` | `BgManagerFactory` accessor — no more `bg.update()` |
| `call_bot/services/webhook_result_store.py` | Replaced by `RedisCallState` |
| `call_bot/providers/webhook.py` | `WebhookProvider` — `WebhookResultStore` no longer exists |
| `tests/features/test_contact_card.py` | Replaced by `tests/features/trainee/test_card_handlers.py` |
| `tests/features/test_batch_list.py` | Replaced by `tests/features/trainee/test_batch_handlers.py` |
| `tests/features/test_manager_dialog.py` | Dialog removed |
| `tests/features/test_onboarding.py` | Dialog removed |
| `tests/features/test_retry_call.py` | Retry logic moved to card handler |
| `tests/services/test_webhook_result_store.py` | WebhookResultStore removed |
| `tests/services/test_webhook_result_store_has_result.py` | WebhookResultStore removed |
| `tests/services/test_retry_redis.py` | Old retry pattern removed |
| `tests/states/test_manager.py` | ManagerSG removed |
### How It Works
**A. User flow:**
1. `/start` → reset Redis → send instruction message + "Understood" button (save msg_id)
2. Click "Understood" → load batch via BatchFetcher → save to RedisTraineeSession → edit message to batch list
3. Click contact number → CardDataFetcher collects Contact + ContactState + msg_id → render_card edits message
4. Click "Call" → on_call_impl() → set_calling in Redis → ensure_polling → render calling state
5. Webhook arrives → call_state.set_result() → render_card immediately (~1s)
6. Poller fallback → finds result via API or writes FAIL after 60s silence → render_card
**B. Poller logic (rewritten):**
- Iterates ALL entries with matching meta (not `break` on first) — fixes bug where non-final entry before final caused infinite loop
- Silence timeout: 3 empty polls (60s) → writes FAIL (call lost by Unitalk)
- `restore_active_pollers()` at startup: SCAN `trainee:calling:*` keys → relaunch pollers
**C. Two messages on /start:**
- Message 1: instruction (permanent, never edited)
- Message 2: "Understood" button → edited to batch → card → back to batch. `msg_id` in Redis = message 2 ID
### Bugs Found and Fixed
- **Poller `break` on first matching entry** — if non-final entry (state=None) came before final entry (state=ANSWER) in same API response, poller took non-final, saw state=None → continue → infinite loop. Fixed by iterating all entries with matching meta, skipping non-final, returning on first final (019013a)
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Removed dialog/, states.py, types.py, bg.py, webhook_result_store.py, webhook.py. Added callbacks.py, render.py, handlers/batch.py, handlers/card.py, card_data.py, trainee_card_service.py, trainee_card.py |
| `.claude/rules/handlers.md` | Full rewrite: removed aiogram-dialog rules (#1,4,5,6,17-19), added trainee callback pattern (#3), webhook immediate render (#13), poller lifecycle with render_card (#16), two messages on /start (#17) |
| `.claude/rules/dependency-injection.md` | Removed WebhookProvider. Added #12 ContactByIdReader at two scopes, #13 TraineeCardProvider |
| `.claude/rules/development-plan.md` | Phase 44 done, current → 45 |
### Test Results
- **60 files changed:** 2111 insertions, 4370 deletions (net -2259 lines)
- Trainee tests: 49 passed (30 render + 6 card + 6 batch + 3 service + 4 start)
- Scenario tests: 46 passed (21 manager flow + 25 topic flow)
- Poller tests: 17 passed (all in 1.5s)
- Webhook tests: 19 passed
- Models/repos/libs/middleware: 229 passed
- Ruff clean, pre-existing TextractClient NameError in OCR (not Phase 44)
- Commits: 0f6c7f9, 019013a

## Phase 45: FastAPI Webhook Service (15ff88e)
**Date:** 2026-03-21
**Goal:** Replace aiohttp webhook server with FastAPI in a separate process. Move models to canonical locations. Fix webhook lang bug (uzbek trainee got russian card after webhook).
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/__init__.py` | Package init |
| `call_bot/api/main.py` | `create_app()` factory + `lifespan` context manager. Minimal Dishka container: `InfraProvider` + `CallState/TraineeSession/Contact/TraineeCard` providers + `FastapiProvider`. Run via `uvicorn call_bot.api.main:create_app --factory`. `docs_url=None, redoc_url=None` (internal service) |
| `call_bot/api/routes/__init__.py` | Package init |
| `call_bot/api/routes/health.py` | `GET /health` → `{"status": "ok"}` — liveness probe |
| `call_bot/api/routes/unitalk.py` | `POST /webhook/unitalk` — CALL_END handler. `DishkaRoute` on router for auto-injection. `_verify_secret(request)` resolves `Settings` manually from `request.state.dishka_container` (Dishka only injects endpoints, not `Depends()` functions). `_parse_meta(meta)` → `(contact_id, telegram_id)` pure function. Handler: ignore non-CALL_END → parse meta → `set_result()` → `render_card()` with `lang` from `data.call_state.lang` |
| `call_bot/models/import_result.py` | `ImportResult(frozen dataclass)` — moved from `services/results.py` |
| `call_bot/models/unitalk.py` | `CallData`, `CallEndPayload`, `HistoryCallEntry` — moved from `webhook/models.py` |
| `tests/api/__init__.py` | Package init |
| `tests/api/test_app.py` | 2 tests: health returns 200, webhook route exists. `_MinimalProvider` with APP-scope mocks |
| `tests/api/test_unitalk.py` | 17 tests: secret verification (3), call end processing (11), `_parse_meta` (4). `_MockProvider` wires mocked Dishka container. FastAPI `TestClient` (sync, httpx-based) |
| `tests/models/test_unitalk_models.py` | 4 tests — moved from `tests/webhook/test_models.py`, import updated |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/webhook/__init__.py` | Replaced by `call_bot/api/` |
| `call_bot/webhook/models.py` | Moved to `call_bot/models/unitalk.py` |
| `call_bot/webhook/unitalk.py` | Replaced by `call_bot/api/routes/unitalk.py` |
| `call_bot/webhook/server.py` | Replaced by `call_bot/api/main.py` |
| `call_bot/services/results.py` | Moved to `call_bot/models/import_result.py` |
| `tests/webhook/` | Entire directory — replaced by `tests/api/` and `tests/models/test_unitalk_models.py` |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/call_state.py` | Added `lang: str = "ru"` field — trainee's language saved when calling, restored by webhook/poller for correct card rendering |
| `call_bot/repositories/redis_call_state.py` | `set_calling()` gets `lang` param (default `"ru"`), saves to JSON blob. `set_result()`/`set_error()`/`prepare_retry()` preserve `lang` from existing blob via `existing.get("lang", "ru")`. `get_state()`/`get_batch_states()` read `lang` field |
| `call_bot/features/trainee/handlers/card.py` | `on_call`/`on_retry`: capture `lang = _lang_var.get()` before `set_calling()`, pass `lang=lang` to persist trainee's language |
| `call_bot/services/import_service.py` | Import: `call_bot.models.import_result` (was `services.results`) |
| `call_bot/services/protocols.py` | Import: `call_bot.models.import_result` + `call_bot.models.unitalk` (was `services.results` + `webhook.models`) |
| `call_bot/services/unitalk_service.py` | Import: `call_bot.models.unitalk` (was `webhook.models`) — both TYPE_CHECKING and runtime |
| `main.py` | Removed: `create_webhook_app`/`run_webhook_server` imports, webhook dep resolution (`call_state`/`session`/`reader`), `webhook_runner` startup/shutdown. Bot now does polling only |
| `pyproject.toml` | Added `fastapi>=0.115`, `uvicorn[standard]>=0.34` to dependencies |
### How It Works
**A. Separate processes:**
- Bot: `python main.py` → `dp.start_polling(bot)` — handles Telegram updates only
- API: `uvicorn call_bot.api.main:create_app --factory` — handles Unitalk webhooks
- Both share Redis + Supabase via separate connections (same env vars)
**B. Webhook lang fix:**
1. Trainee clicks "Call" → `on_call` captures `_lang_var.get()` (set by `LangMiddleware`) → passes to `set_calling(lang=lang)` → saved in Redis JSON blob
2. Webhook arrives → `card_fetcher.get_card_data()` → `get_state()` reads `lang` from blob → `_lang_var.set(data.call_state.lang)` → `render_card()` uses correct language
3. Poller already had `lang` param via `ensure_polling()` — now `set_calling()` also stores it for webhook path
**C. Dishka in FastAPI:**
- `DishkaRoute` on `APIRouter` — auto-injects `FromDishka[Type]` in route handlers (no `@inject`)
- `_verify_secret` uses `Depends()` — Dishka doesn't inject dependencies, only endpoints. Manual `request.state.dishka_container.get(Settings)` used instead
- `FastapiProvider()` provides `Request` to Dishka's container middleware
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Removed `webhook/`, added `api/` with main.py + routes. Added `models/import_result.py` + `models/unitalk.py`. Removed `services/results.py` |
| `.claude/rules/main.md` | Removed webhook server from boot/shutdown. Added "Webhook API (separate process)" section |
| `.claude/rules/handlers.md` | Rule #13: updated from aiohttp to FastAPI with DishkaRoute, added lang from `data.call_state.lang` |
| `.claude/rules/dependency-injection.md` | Added rule #14: FastAPI Dishka integration — `DishkaRoute`, `FastapiProvider`, manual container access in `Depends()` |
| `.claude/rules/development-plan.md` | Phase 45 done, current → 46 |
### Test Results
- **37 files changed:** 1223 insertions, 397 deletions (net +826 lines)
- API tests: 23 passed (17 unitalk handler + 2 app + 4 model)
- Lang tests: 8 new (7 redis_call_state + 1 call_state model)
- Full suite: 882 passed (4 pre-existing failures unchanged)
- Ruff clean, mypy clean (0 new errors)
- Radon average A (2.26), bandit clean (0 medium/high), vulture clean (0 dead code)
- Manual mutation analysis: 16 mutations across 3 files, all killed
- Commit: 15ff88e

## Phase 46: Sentry + notify_error Removal (626b5ea)
**Date:** 2026-03-21
**Goal:** Replace manual `notify_error_topic` error notification mechanism with Sentry SDK. Simplify error middleware, remove notification plumbing.
### Deleted Files
| File | Reason |
|------|--------|
| `libs/common/notify_error.py` | Sentry replaces manual Telegram notifications |
| `tests/common/test_notify_error.py` | Tests for deleted file |
### Changed Files
| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `sentry-sdk>=2.0` dependency |
| `libs/config.py` | Added `sentry_dsn: str` to `Settings`, `sentry_webhook_secret: str` to `CallBotConfig` |
| `main.py` | Added `sentry_sdk.init()`, removed `_notify_errors` closure, removed `notify` param from `create_dp()` |
| `call_bot/api/main.py` | Added `sentry_sdk.init()` in `create_app()` |
| `libs/middleware/dispatcher/error_handler.py` | Removed `__slots__`, `__init__`, `_notify` field, `NotifyCallback` type. `except Exception` now just logs (Sentry captures) |
| `libs/middleware/__init__.py` | Removed `NotifyCallback` type alias, removed `notify` param from `get_global_middleware()` |
| `call_bot/services/call_poller.py` | Removed `_settings` dep (only used for `notify_error_topic`), removed `notify_error_topic` calls |
| `call_bot/providers/call_poller.py` | Removed `Settings` from provider deps |
| `call_bot/features/trainee/handlers/card.py` | Upgraded `logger.warning` → `logger.error` for infra errors (SIP_NOT_FOUND, API_DOWN) in `on_call_impl()`. Removed `notify_error_topic` calls from `on_call`/`on_retry` |
| `call_bot/api/routes/unitalk.py` | Removed `notify_error_topic` import/call, removed `settings` from handler signature |
| `tests/middleware/test_error_handler.py` | Replaced `TestErrorNotification` with `TestUnhandledError` (3 tests: swallow, log, log-none-user) |
| `tests/services/test_call_poller.py` | Removed `_NOTIFY` patch, `_settings` from fixtures, renamed notify test |
| `tests/api/test_unitalk.py` | Renamed notify test, removed `bot.send_message` assertions |
### How It Works
**Sentry integration:**
1. `sentry_sdk.init(dsn=settings.sentry_dsn)` in both processes, guarded by `if settings.sentry_dsn:`
2. Sentry auto-discovers `LoggingIntegration` (captures ERROR+ as events) and `FastApiIntegration`
3. All `logger.exception()` calls → Sentry events automatically
4. Card handler infra errors upgraded to `logger.error()` → also captured by Sentry
**Error coverage after migration:**
- TelegramErrorMiddleware: `logger.exception()` → Sentry (was: + notify callback)
- CallPollerService: `logger.exception()` → Sentry (was: + notify_error_topic)
- on_call_impl infra errors: `logger.error()` → Sentry (was: `logger.warning()` + notify_error_topic in caller)
- Webhook store failure: `logger.exception()` → Sentry (was: + notify_error_topic)
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Removed `notify_error.py` entry |
| `.claude/rules/error-handling.md` | Rules #2, #3, #8 — Sentry replaces notify_error_topic |
| `.claude/rules/middleware.md` | Rules #11, #12, #13 — no notify callback |
| `.claude/rules/main.md` | Added sentry_sdk.init() to boot order (step 3) |
| `.claude/rules/dependency-injection.md` | Removed TelegramErrorMiddleware callback rule (#7) |
| `.claude/rules/development-plan.md` | Phase 46 done, current → 47 |
### Test Results
- **14 files changed:** 87 insertions, 281 deletions (net -194 lines)
- Affected tests: 179 passed (middleware + poller + API + trainee + models + common)
- Ruff clean, mypy clean (0 new errors, 1 pre-existing scan arg-type)
- Commits: 1f0686f → 626b5ea (8 commits)

## Phase 47: Lifecycle → Router Events (b08c7e7)
**Date:** 2026-03-21
**Goal:** Replace `LifecycleManager` + hook classes with aiogram's built-in `router.startup()` / `router.shutdown()`. Each feature owns its lifecycle.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/dev_hooks.py` | `register_dev_hooks()` — dev startup/shutdown on dp (debug only) |
| `tests/call_bot/test_dev_hooks.py` | 7 tests for dev hooks (register, flush, seed, cleanup, error resilience) |
| `tests/features/topic/test_lifecycle.py` | 5 tests for topic startup/shutdown (bot_info, menu, delete, suppress, skip) |
| `tests/features/trainee/test_lifecycle.py` | 1 test for trainee startup (restore pollers) |
### Deleted Files
| File | Reason |
|------|--------|
| `libs/lifecycle.py` | `LifecycleHook` + `LifecycleManager` replaced by router events |
| `call_bot/prod/` | Entire package — logic moved to topic `router.startup()` |
| `call_bot/dev/` | Entire package — replaced by `call_bot/dev_hooks.py` |
| `tests/libs/test_lifecycle.py` | Tests for deleted LifecycleManager |
| `tests/prod/` | Tests for deleted prod hooks |
| `tests/dev/` | Tests for deleted dev hooks |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | Removed LifecycleManager, added `dp["dishka_container"]`, removed 7 imports, -33 lines |
| `call_bot/features/topic/__init__.py` | Added `router.startup()` (setup_bot_info + provide_menu) and `router.shutdown()` (delete menu) |
| `call_bot/features/trainee/__init__.py` | Added `router.startup()` (restore_active_pollers via dishka container) |
| `tests/test_main.py` | Removed broken `TestMain` class (patched non-existent functions) |
### How It Works
**aiogram router lifecycle:**
1. `dp.start_polling(bot)` → `emit_startup()` recursively through router tree
2. Topic router: `setup_bot_info(bot)` + `provide_menu(bot)` → stores `menu_msg_id` via nonlocal
3. Trainee router: `dispatcher["dishka_container"]` → `container.get(CallPollerService)` → `restore_active_pollers()`
4. Dev hooks (if debug): `storage.redis.flushdb()` + `seed_managers()`
5. On shutdown: topic deletes menu message, dev cleans up + flushes Redis
**Key design decisions:**
- `dp["dishka_container"] = container` — Dishka middleware only injects during update handling, not startup
- Shutdown handlers wrap body in try/except — aiogram does not catch per-handler exceptions
- NgrokHook intentionally not migrated — already in FastAPI lifespan since Phase 45
- Redis flush now unconditional in debug (was: only if seeds existed)
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Removed `lifecycle.py`, `prod/`, `dev/`. Added `dev_hooks.py` |
| `.claude/rules/main.md` | New boot order, feature lifecycle section |
| `.claude/rules/handlers.md` | Feature lifecycle rule |
| `.claude/rules/dependency-injection.md` | Container in startup handlers rule (#15) |
| `.claude/rules/development-plan.md` | Phase 47 done, current → 48 |
### Test Results
- **12 files changed:** net -442 lines deleted (hooks + lifecycle), +352 lines added (new tests + router events)
- New tests: 13 (7 dev_hooks + 5 topic lifecycle + 1 trainee lifecycle)
- Full suite: 501 passed
- Ruff clean, mypy clean (0 new errors)
- Commits: 2d97f46 → b08c7e7 (7 commits)

## Phase 48: Monorepo Preparation (816a8c6)
**Date:** 2026-03-22
**Goal:** Prepare call_bot for coexistence with visa_bot — namespace all identifiers so a second domain can be added without conflicts.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/topic/__init__.py` | Router `"topic"` → `"call_topic"`, added `CallBotDescriptionTemplates` import |
| `call_bot/features/trainee/__init__.py` | Router `"trainee"` → `"call_trainee"` |
| `call_bot/features/__init__.py` | PRIORITY key `"trainee"` → `"call_trainee"` |
| `main.py` | `auto_discover` → `discover_call_features`, `get_all_providers` → `get_call_providers` |
| `call_bot/repositories/redis_session.py` | Key prefix `trainee:session` → `call:session` |
| `call_bot/repositories/redis_call_state.py` | Keys `trainee:call` → `call:state`, `trainee:calling` → `call:calling` |
| `call_bot/services/call_poller.py` | SCAN pattern + prefix updated |
| `libs/bot_info.py` | Parameterized: accepts name + descriptions as kwargs (no hardcoded templates) |
| `pyproject.toml` | `asyncio_mode = "strict"` → `"auto"` |
| 45 test files | Removed 363 `@pytest.mark.asyncio` decorators |
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/templates/__init__.py` | Templates package |
| `call_bot/templates/bot_description.py` | `CallBotDescriptionTemplates` — domain-specific bot name/descriptions |
### Reorganized
| Before | After | Why |
|--------|-------|-----|
| `db/migrations/*.sql` (flat) | `db/migrations/libs/` + `db/migrations/call_bot/` | Domain separation for monorepo |
### Test Results
- 854 passed (ignoring pre-existing OCR/provider/DB failures)
- Ruff: 0 new errors
- Commits: 1847056 → 816a8c6 (5 commits)

## Phase 49: Test Reorganization — tests/call_bot/ + tests/libs/ (bcdfe6b)
**Date:** 2026-03-22
**Goal:** Split flat `tests/` into `tests/call_bot/` and `tests/libs/` to mirror source structure, preparing for monorepo.
### Structure After
```
tests/
├── conftest.py              # shared: env, stamina, supabase, cleanup, helpers
├── strategies.py            # shared: Hypothesis strategies
├── mock_server/             # shared: FakeTelegramServer (unchanged)
├── call_bot/                # ~65 test files
│   ├── features/trainee/    # handlers, render, templates, lifecycle
│   ├── features/topic/      # handlers, templates, lifecycle
│   ├── services/            # all call_bot services
│   ├── repositories/        # contact repo (DB) + Redis session/call_state
│   ├── api/                 # FastAPI webhook
│   ├── models/              # Contact, ContactState, enums, unitalk
│   ├── providers/           # call_bot providers
│   ├── templates/           # bot_description, card templates
│   ├── scenarios/           # multi-step E2E
│   └── common/              # active_pollers
└── libs/                    # ~25 test files
    ├── middleware/           # error, logging, lang, content_filter, manager_access
    ├── models/              # Manager, enums, protocols
    ├── repositories/        # manager repo (DB)
    ├── providers/           # InfraProvider, ManagerProvider
    ├── ocr/                 # OCR pipeline
    └── common/              # schedule_delete, message_tracker
```
### Key Decisions
- **Shared at root:** `conftest.py`, `strategies.py`, `mock_server/` — too many cross-references to move (15+ files import mock_server, 4 import strategies)
- **No import updates needed** — all `from tests.*` imports reference root modules that didn't move
- **`test_enums.py` split** — had both `libs.models.enums.ManagerRole` and `call_bot.models.enums.*` tests → split into two files
- **`features/manager/` dissolved** — middleware tests → `libs/middleware/`, template tests → `call_bot/features/trainee/`
- **`_with_clean_db` autouse fixture** preserved in both `call_bot/repositories/conftest.py` and `libs/repositories/conftest.py`
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added test directory structure section |
| `.claude/rules/testing.md` | Added rule #18 (test dirs mirror source), updated rule #16 (conftest layering) |
| `.claude/rules/development-plan.md` | Phase 49 done |
### Test Results
- 910 passed (3 pre-existing failures in `test_integration_smoke.py`)
- No import updates needed — all tests found by pytest auto-discovery
- Commits: 7e47963 → bcdfe6b (5 commits)
