# Telegram retries, recovery and the global error handler

## Contents

- [5xx Server Errors — `TelegramServerError`](#5xx-server-errors-telegramservererror)
- [Network errors — `TelegramNetworkError`](#network-errors-telegramnetworkerror)
- [Retry decision matrix](#retry-decision-matrix)
- [stamina retry pattern](#stamina-retry-pattern)
- [Session middleware for centralized retry (recommended)](#session-middleware-for-centralized-retry-recommended)
- [Global error handler (aiogram 3.x)](#global-error-handler-aiogram-3x)
- [When NOT to catch](#when-not-to-catch)
- [Webhook behavior and timeouts](#webhook-behavior-and-timeouts)
- [Common gotchas cross-reference](#common-gotchas-cross-reference)

## 5xx Server Errors — `TelegramServerError`

`Internal Server Error`, `Bad Gateway`, `Gateway Timeout`, `Service Unavailable` — transient. Retry with exponential backoff. Never hard-coded try/except — use a retry decorator.

`RestartingTelegram` subclass: description contains "restart". Legacy — Telegram now prefers returning `TelegramRetryAfter(5s)`. Keep the class for backward compat but don't expect it often.

## Network errors — `TelegramNetworkError`

From `aiogram/client/session/aiohttp.py::make_request`:
- `asyncio.TimeoutError` → `TelegramNetworkError("Request timeout error")`
- `aiohttp.ClientError` (parent of `ClientConnectorError`, `ServerDisconnectedError`, `ClientSSLError`, DNS failures) → `TelegramNetworkError(f"{type(e).__name__}: {e}")`

Retry with backoff. Typically 3 attempts covers transient failures.

## Retry decision matrix

```python
SAFE_TO_RETRY = (TelegramRetryAfter, TelegramServerError, TelegramNetworkError)
NEVER_RETRY = (
    TelegramBadRequest, TelegramForbiddenError,
    TelegramUnauthorizedError, TelegramNotFound,
    TelegramConflictError, TelegramEntityTooLarge,
)
# Special: TelegramMigrateToChat — not a retry, a migration.
# Update chat_id in DB to exc.migrate_to_chat_id, then re-call.
```

## stamina retry pattern

```python
import stamina
from aiogram.exceptions import TelegramRetryAfter, TelegramServerError, TelegramNetworkError

@stamina.retry(
    on=(TelegramRetryAfter, TelegramServerError, TelegramNetworkError),
    attempts=3,
    timeout=90,           # covers 60s flood wait + buffer
    wait_initial=1.0,
    wait_max=30.0,
)
async def send_safe(bot, chat_id, text):
    await bot.send_message(chat_id, text)
```

stamina does NOT read `retry_after` natively. Two options:
1. Accept default backoff — `wait_max=30` covers most floods. Simple, fine for most cases.
2. Write a session middleware (below) — cleaner, catches calls from aiogram-dialog internals too.

## Session middleware for centralized retry (recommended)

Wraps every Telegram call at the session level. Handles `TelegramRetryAfter` with the exact `retry_after` value, and `TelegramServerError` with exponential backoff.

```python
import asyncio
from aiogram import Bot
from aiogram.methods import TelegramMethod
from aiogram.exceptions import TelegramRetryAfter, TelegramServerError

class RetryMiddleware:
    async def __call__(self, make_request, bot: Bot, method: TelegramMethod):
        attempt = 0
        while True:
            try:
                return await make_request(bot, method)
            except TelegramRetryAfter as e:
                if attempt >= 2:
                    raise
                await asyncio.sleep(e.retry_after)
                attempt += 1
            except TelegramServerError:
                if attempt >= 2:
                    raise
                await asyncio.sleep(2 ** attempt)
                attempt += 1

bot = Bot(token="...")
bot.session.middleware(RetryMiddleware())
```

## Global error handler (aiogram 3.x)

```python
from aiogram import Router, F
from aiogram.types import ErrorEvent, Message
from aiogram.filters import ExceptionTypeFilter
from aiogram.exceptions import (
    TelegramForbiddenError, TelegramBadRequest, TelegramMigrateToChat,
)

@dp.errors(ExceptionTypeFilter(TelegramForbiddenError), F.update.message.as_("message"))
async def on_blocked(event: ErrorEvent, message: Message) -> None:
    # User blocked bot or account deactivated — mark inactive
    await deactivate_user(message.from_user.id)

@dp.errors(ExceptionTypeFilter(TelegramMigrateToChat))
async def on_migration(event: ErrorEvent) -> None:
    exc: TelegramMigrateToChat = event.exception  # type: ignore
    # Update chat_id in DB. Re-send if needed.

@dp.errors(ExceptionTypeFilter(TelegramBadRequest))
async def on_bad_request(event: ErrorEvent) -> None:
    logger.warning("bad_request", exc_info=event.exception)

@dp.errors()  # fallback — always keep at end
async def fallback(event: ErrorEvent) -> None:
    logger.exception("unhandled",
                     update_id=event.update.update_id,
                     exc_info=event.exception)
```

`ErrorEvent(update: Update, exception: Exception)`.

**Critical**: error handlers CANNOT raise — exceptions inside them are logged and swallowed. So stacking critical logic inside an error handler is dangerous.

## When NOT to catch

Let `ErrorsMiddleware` (built-in on `dp.update`) + your `dp.errors(...)` fallback handle:
- `TelegramUnauthorizedError` — config broken; fix deployment.
- `TelegramConflictError` — two instances running; fix deployment.
- `ClientDecodeError` — Telegram returned invalid JSON; surface the infra incident.
- Any unknown/unclassified `TelegramAPIError` — better to see it than silence it.

## Webhook behavior and timeouts

aiogram `Dispatcher.feed_webhook_update` has internal `_timeout=55` (seconds). Docstring: "Telegram is waiting for response only first 60 seconds and then re-send update."

So the effective answer to "how long does Telegram wait?" → **~60 seconds**, then resends. aiogram responds 200 at 55 s and moves the handler to background with a `RuntimeWarning`.

Telegram retry behavior (from `core.telegram.org/bots/webhooks`):
- Non-2xx response → retries with "increasing intervals up to a few minutes".
- Gives up after a "reasonable number of attempts" (not publicly numbered).

Always return HTTP 200 within seconds. Heavy work → `asyncio.create_task` with tracking. See `bot-webhooks.md`.

## Common gotchas cross-reference

| Symptom | Root cause | Fix |
|---|---|---|
| Double-click on inline button → handler runs twice | No dedup | `CallbackAnswerMiddleware(pre=True)` + `ThrottleMiddleware` |
| Edit fails silently after user deletes the message | Lost msg_id in Redis | Catch `TelegramNotFound` → let /start recover |
| Every send 403s a user | Blocked — no tracking | Catch `TelegramForbiddenError`, mark user inactive |
| FSM lost after restart | `MemoryStorage` used | Use `RedisStorage.from_url(...)` |
| Webhook handler slow → Telegram resends → duplicates | Handler >60s | `create_task` background, return 200 fast |
| Supergroup migration breaks sends | Old chat_id unusable | Catch `TelegramMigrateToChat`, update DB, retry |
| "message is not modified" floods error topic | Logged at `warning` or `error` | Log at `debug` — it's a routine no-op |
| Forum topic deleted → sends fail | Stale thread_id | Catch `TelegramBadRequest` + `MESSAGE_THREAD_INVALID` → retry without thread or mark dead |
