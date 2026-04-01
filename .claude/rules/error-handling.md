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
│   ├── NoEmailError (call_bot/errors.py)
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

| Notify owner? | User continues? | Pattern |
|---|---|---|
| No | Yes | `except SpecificError: reply → return` (user error) |
| Yes | No | Don't catch — `TelegramErrorMiddleware` handles, TelegramErrorHandler sends to Telegram |
| Yes | Yes | `except SpecificError: reply → logger.error() → return` |
- **User errors** (`OcrExtractionError`, `WrongPhoneError`, `BatchExhaustedError`) — catch, reply, return. No re-raise
- **Infra errors** (`OcrApiError`, `SipNotFoundError`, `UnitalkError`) — catch, reply, `logger.error()` (TelegramErrorHandler sends to Telegram). In regular handlers: also re-raise for middleware
- **Bugs** (`TypeError`, `KeyError`, etc.) — never catch. Middleware handles automatically
### 3. TelegramErrorHandler (CRITICAL)
`setup_telegram_error_handler(bot, chat_id, topic_id)` in both `main.py` and `api_main.py` lifespan. Attaches `TelegramErrorHandler(logging.Handler)` to root logger — captures ERROR+ logs, formats as HTML, sends to Telegram error topic. Duplicate suppression, 4000-char limit, fire-and-forget with `_pending` set tracking.
- **TelegramErrorMiddleware** — catches unhandled exceptions, `logger.exception()` → TelegramErrorHandler sends to Telegram
- **Webhook errors** — `logger.exception()` → TelegramErrorHandler sends to Telegram
- **Card handler infra errors** (SIP_NOT_FOUND, API_DOWN) — `logger.error()` → TelegramErrorHandler sends to Telegram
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
- **`raise X from e`** — always chain exceptions to preserve the original traceback. Inside `except` blocks: `from e` (preserve cause), `from None` (hide internals), or bare `raise` (re-raise). Never `raise NewError("msg")` without `from`
- **Log OR raise, not both** — logging and re-raising causes duplicate log entries up the call stack. Log at the level where you **handle** the error (decide what to do); raise everywhere else. Service raises → handler catches and logs once
- **`logger.exception()` for caught errors** — always use `logger.exception()` (not `logger.error()`) when catching exceptions you want to log. `exception()` auto-includes traceback; `error()` does not. Lost tracebacks = impossible debugging
- **No PII in exception messages** — no phone numbers, names, emails in `Exception(message)`. Use only IDs. `self.phone` attribute for code access, but `message` must be PII-free. Exception messages may appear in logs, Sentry, Telegram error topic
- **Narrow except types** — catch specific SDK/library exception types, not `except Exception`. `except Exception` in services wraps bugs as business errors, hiding them from middleware. Catch `google.api_core.exceptions.GoogleAPIError`, not `Exception`
- **Webhooks: 500 on retryable failure** — if webhook handler can't persist the result (Redis/DB down), return HTTP 500 so the sender retries. Returning 200 on failure = lost data forever. Only return 200 when data is persisted successfully
### 7. Async error safety
Never fire-and-forget `asyncio.create_task()`. Unhandled exceptions in tasks are silently lost. Always `await` the task or attach `add_done_callback` to handle errors.
### 8. `except*` for TaskGroup/ExceptionGroup (CRITICAL)
Errors thrown inside `asyncio.TaskGroup` are wrapped in `ExceptionGroup`. Regular `except SomeError` does NOT catch them — use `except* SomeError`. Cannot mix `except` and `except*` in same try block — use `except*` for all clauses. Example: `get_card_data()` uses TaskGroup → `ContactNotFoundError` inside → must catch with `except* ContactNotFoundError`
