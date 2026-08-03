# Error Handling
## 1. Custom exception hierarchy
Never raise bare `Exception`. Use project-specific hierarchy:
```
BaseAppError (libs/errors.py)
├── UserError (libs/errors.py) — user mistake → reply → return
│   ├── WrongPhoneError (apps/call_bot/errors.py)
│   └── BatchExhaustedError (apps/call_bot/errors.py)
├── InfraError (libs/errors.py) — infra down → reply → raise/notify
│   └── UnitalkError (apps/call_bot/errors.py) → SipNotFoundError, SipNotReadyError
└── ContactNotFoundError (apps/call_bot/errors.py)
```
`CallBotError = BaseAppError` (alias for backward compat). Each with `message` (human-readable). Add `details` dict for context when needed. Exception type itself serves as the error code for `except` blocks.
## 2. Handler error matrix (CRITICAL)
Every `except` in a handler must follow this matrix:

| Notify owner? | User continues? | Pattern |
|---|---|---|
| No | Yes | `except SpecificError: reply → return` (user error) |
| Yes | No | Don't catch — `TelegramErrorMiddleware` handles, `TelegramErrorHandler` sends to Telegram |
| Yes | Yes | `except SpecificError: reply → logger.error() → return` |
- **User errors** (`WrongPhoneError`, `BatchExhaustedError`) — catch, reply, return. No re-raise.
- **Infra errors** (`SipNotFoundError`, `UnitalkError`) — catch, reply, `logger.error()`. In regular handlers also re-raise for middleware.
- **Bugs** (`TypeError`, `KeyError`, etc.) — never catch. Middleware handles automatically.
## 3. TelegramErrorHandler
`setup_telegram_error_handler(bot, chat_id, topic_id)` in lifespan attaches `TelegramErrorHandler(logging.Handler)` to root logger — captures ERROR+ logs, formats as HTML, sends to Telegram error topic. Duplicate suppression, 4000-char limit, fire-and-forget with strong-ref set.
- `TelegramErrorMiddleware` catches unhandled exceptions → `logger.exception()` → forwards to topic.
- Webhook errors → `logger.exception()` → forwards.
- Card handler infra errors (SIP_NOT_FOUND, API_DOWN) → `logger.error()` → forwards.
- **Prod-reachable errors MUST surface in the topic** — any error path possible in production MUST emit `logger.error` / `logger.exception` (never swallow silently) so `TelegramErrorHandler` forwards it to the error topic (`settings.error_topic_group_id` / `error_topic_id`). If a developer can't see it in the topic, it is NOT handled.
- **No silent bot failure toward the user** — when a flow error would leave the user with no bot response, reply with a bilingual fallback ("что-то пошло не так, попробуйте позже / менеджер уведомлён") AND `logger.exception`. Dead silence on the user is a rejected change. See `logging.md` §5.
## 4. Retry with backoff for ALL external I/O
**Guidance (no mechanical guard)** — "every call that leaves the process MUST have a retry
story" cannot be a blanket MUST: `call_service.py` calls out through the injected
`CallInitiator`/`CallHistoryReader` protocols and is covered by delegation (the retry lives in
`unitalk_service.py`, the implementation), while `libs/storage/gcs.py` and
`libs/llm/gemini/client.py` deliberately use SDK-native retry instead of `@stamina.retry`. The
enforceable half already has its own guard — `_EXTERNAL_RETRY_REGISTRY`
(`tests/test_rule_guards_drift.py`) — which does not need a MUST restated here. WHICH mechanism
is a per-boundary decision, and SDK-native retry counts. Three categories:
- **asyncpg (call_bot + potential repos)** — no `@stamina.retry` (Pool handles reconnection). Webhook handlers keep explicit `except (asyncpg.PostgresError, asyncpg.InterfaceError)` at HTTP boundary for 500 response.
- **Redis (local Docker)** — no `@stamina.retry` (redis-py handles reconnection). Webhook handlers keep explicit `try/except (ConnectionError, TimeoutError)` at HTTP boundary for 500 response.
- **External APIs** — retry REQUIRED; mechanism per boundary: `@stamina.retry(on=SpecificError)` for plain HTTP clients (telephony etc.), OR the SDK's native retry where the SDK ships one (google-genai `HttpRetryOptions`, GCS `DEFAULT_RETRY`) — never stack stamina on top of SDK retry. Every external-client module holds a row in `_EXTERNAL_RETRY_REGISTRY` (`tests/test_rule_guards_drift.py`) so a lost retry goes red; a NEW external client adds its row in the phase that ships it.

Specify exact exception types — never retry on all exceptions. Use `@stamina.retry` decorator for methods, `await stamina.retry(func, on=...)` for inline calls.
## 5. Graceful degradation
When a primary data source is unavailable, fall back to cache / default / secondary. Don't crash on a single dependency failure. Narrow the `except` to real infra errors (`ConnectionError`, `TimeoutError`, `RedisError`) — never bare `except Exception` for degradation (hides bugs).
- **Telegram degradation catches must be transient-complete** — a "degrade, never fail" catch around an outbound Telegram call (failure must not kill the task or fail an already-committed operation) MUST include `TelegramNetworkError` + `TelegramServerError` (+ `TelegramRetryAfter` only where no `GroupSender` queue absorbs it). BadRequest/Forbidden alone is the proven-too-narrow set (cf. `edfba072`). Do NOT "complete" catches that deliberately let transients propagate to a supervised fire-and-forget callback (`_edit_message` — `handlers.md` §18): that narrowness is their contract.
## 6. Best practices
- **Fail fast** — validate inputs at the top of the function, before any logic.
- **`raise X from e`** — always chain exceptions to preserve traceback. Inside `except`: `from e` (preserve), `from None` (hide), or bare `raise` (re-raise). Never `raise NewError("msg")` without `from`.
- **Log OR raise, not both** — duplicate log entries up the call stack. Log at the level where you HANDLE the error; raise everywhere else. Service raises → handler catches and logs once.
- **`logger.exception()` for caught errors** — not `logger.error()`. `exception()` auto-includes traceback.
- **No PII in exception messages** — no phone numbers, names, emails in `Exception(message)`. Use IDs only. `self.phone` attribute for code access, but `message` must be PII-free.
- **Narrow except types** — catch specific SDK exception types, not `except Exception`. `except Exception` in services wraps bugs as business errors, hiding them from middleware.
- **Webhooks: 500 on retryable failure** — if you can't persist (Redis/DB down), return HTTP 500 so the sender retries. Returning 200 on failure = lost data forever.
## 7. Async error safety
Never fire-and-forget `asyncio.create_task()` without supervision. Always `await` the task or attach `add_done_callback` + keep a strong-reference set so the task isn't GC'd mid-flight.
## 8. `except*` for TaskGroup / ExceptionGroup
Errors thrown inside `asyncio.TaskGroup` are wrapped in `ExceptionGroup`. Regular `except SomeError` does NOT catch them — use `except* SomeError`. Cannot mix `except` and `except*` in the same try block. Cannot `return` inside `except*` — use a flag variable.
