# Error Handling
Before writing or fixing error handling, read these skills:
- `~/.claude/skills/error-handling-patterns/SKILL.md` — patterns (retry, circuit breaker, degradation)
- `~/.claude/skills/try-except/SKILL.md` — auditing try/except blocks
## Rules
### 1. Custom exception hierarchy
Never raise bare `Exception`. Use project-specific hierarchy:
```
BaseAppError (libs/errors.py)
├── UserError (libs/errors.py) — user mistake → reply → return
│   ├── OcrExtractionError (libs/ocr/errors.py)
│   ├── WrongPhoneError (call_bot/errors.py)
│   ├── BatchExhaustedError (call_bot/errors.py)
│   └── ImportValidationError (call_bot/errors.py)
├── InfraError (libs/errors.py) — infra down → reply → raise/notify
│   ├── OcrApiError (libs/ocr/errors.py)
│   └── UnitalkError (call_bot/errors.py) → SipNotFoundError, SipNotReadyError
└── ContactNotFoundError (call_bot/errors.py)
```
`CallBotError = BaseAppError` (alias in `call_bot/errors.py` for backward compat).
Each with `message` (human-readable). Add `details` dict for context when needed. Exception type itself serves as the error code for `except` blocks
### 2. Handler error matrix (CRITICAL)
Every `except` in a handler must follow this matrix:

| Notify owner? | User continues? | Context | Pattern |
|---|---|---|---|
| No | Yes | any | `except SpecificError: reply → return` (user error) |
| Yes | No | any | Don't catch — `TelegramErrorMiddleware` handles |
| Yes | Yes | regular handler | `except SpecificError: reply → raise` (middleware notifies) |
| Yes | Yes | dialog on_click / webhook | `reply + notify_error_topic() → return` (see rule #3) |
- **User errors** (`OcrExtractionError`, `WrongPhoneError`, `BatchExhaustedError`) — catch, reply, return. No re-raise
- **Infra errors in regular handlers** (`OcrApiError`) — catch, reply, **raise**. Middleware sends traceback to error topic
- **Infra errors in dialog on_click** (`SipNotFoundError`, `UnitalkError`) — catch, reply, call `notify_error_topic()` directly, **return**. See rule #3
- **Bugs** (`TypeError`, `KeyError`, etc.) — never catch. Middleware handles automatically
### 3. Shared `notify_error_topic()` (CRITICAL)
`libs/common/notify_error.py` — `notify_error_topic(bot, chat_id, thread_id, error_text)` accepts primitives (no Settings). Used when middleware can't reach:
- **aiogram-dialog on_click** — `raise` after `switch_to()` breaks dialog redraw (card won't re-render, user sees nothing). Instead: write error to state → `switch_to` → `notify_error_topic()` → `return`
- **aiohttp webhook handlers** — outside aiogram middleware scope, `TelegramErrorMiddleware` doesn't run. Call `notify_error_topic()` directly from `except` block
- **`TelegramErrorMiddleware`** itself — uses the same shared function internally
Never duplicate `_notify_error_topic()` locally in handlers — import from `libs.common.notify_error`
### 4. Retry with backoff for ALL external I/O (CRITICAL)
Every call that leaves the process MUST have retry. No exceptions. Three categories:
- **Supabase (repos)** — `@stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException), attempts=3, timeout=10)` on every repo method
- **Redis (webhook store)** — `@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)` on `store_result`/`consume_results`
- **Redis (FSM state)** — `stamina.retry` wrapper on critical `state.update_data()`/`state.set_state()` calls (batch save, call protection). Without retry, transient Redis blip = lost trainee progress
- **External APIs** — `@stamina.retry(on=SpecificError)` on telephony, OCR, etc.
Specify exact exception types to retry — never retry on all exceptions. Use `@stamina.retry` decorator for methods, `await stamina.retry(func, on=...)` for inline calls
### 5. Graceful degradation
When a primary data source or service is unavailable, fall back to an alternative (cache, default value, secondary provider). Don't crash on a single dependency failure. Narrow the `except` to real infra errors (`ConnectionError`, `TimeoutError`, `RedisError`) — never bare `except Exception` for degradation (hides bugs)
### 6. Best practices
- **Fail fast** — validate inputs at the top of the function, before any logic
- **`raise X from e`** — always chain exceptions to preserve the original traceback
- **Log OR raise, not both** — logging and re-raising causes duplicate log entries up the call stack. Log at the level where you handle the error; raise everywhere else
- **`logger.exception()` for unexpected errors** — includes full traceback automatically
### 7. Async error safety
Never fire-and-forget `asyncio.create_task()`. Unhandled exceptions in tasks are silently lost. Always `await` the task or attach `add_done_callback` to handle errors.
### 8. Background poller error handling
Poller runs outside middleware scope (like webhook handler). Errors in `get_call_history()` → `notify_error_topic()` + `continue` (keep polling). Errors in `store_result()` → retried by `@stamina.retry`. `CancelledError` → re-raised cleanly (task ends). `bg.update()` errors → logged, not fatal (card redraws on next getter call)
- Poller exits by timeout after `_MAX_POLL_DURATION` (600s) — logs `poll_timeout`, sends `notify_error_topic()`, returns
- Poller checks Redis (`has_result()`) before each `get_call_history()` call — if webhook delivered, logs `poll_webhook_delivered`, returns
