# Centralized retry middleware and per-chat write budgets

## Contents

- [3. Centralized retry via session middleware](#3-centralized-retry-via-session-middleware)
- [What NOT to do](#what-not-to-do)
- [Per-handler flag-based throttle](#per-handler-flag-based-throttle)
- [Per-chat write budget tracking](#per-chat-write-budget-tracking)
- [Summary](#summary)

## 3. Centralized retry via session middleware

Wraps `bot.session.make_request` — every Telegram API call flows through. Handles `TelegramRetryAfter` with the exact `retry_after` value and `TelegramServerError` with exponential backoff.

```python
import asyncio
from aiogram import Bot
from aiogram.methods import TelegramMethod
from aiogram.exceptions import (
    TelegramRetryAfter, TelegramServerError, TelegramNetworkError,
)
import structlog

log = structlog.get_logger()

class RetryMiddleware:
    def __init__(self, max_retries: int = 3):
        self._max = max_retries

    async def __call__(self, make_request, bot: Bot, method: TelegramMethod):
        attempt = 0
        while True:
            try:
                return await make_request(bot, method)
            except TelegramRetryAfter as e:
                attempt += 1
                if attempt >= self._max:
                    raise
                log.warning("flood_wait",
                            method=method.__api_method__,
                            retry_after=e.retry_after,
                            attempt=attempt)
                await asyncio.sleep(e.retry_after)
            except TelegramServerError as e:
                attempt += 1
                if attempt >= self._max:
                    raise
                wait = 2 ** attempt
                log.warning("server_error",
                            method=method.__api_method__,
                            status=e.message,
                            wait=wait,
                            attempt=attempt)
                await asyncio.sleep(wait)
            except TelegramNetworkError as e:
                attempt += 1
                if attempt >= self._max:
                    raise
                wait = 2 ** attempt
                log.warning("network_error",
                            method=method.__api_method__,
                            msg=str(e),
                            wait=wait,
                            attempt=attempt)
                await asyncio.sleep(wait)

bot = Bot(token="...")
bot.session.middleware(RetryMiddleware())
```

Advantages over per-call `@stamina.retry`:
- Works for EVERY call, including aiogram-dialog internals, Scenes, webhook replies.
- One place to tune backoff.
- Exception types correctly matched via aiogram hierarchy.
- Respects the ACTUAL `retry_after` value from Telegram (stamina's default backoff doesn't).

### Combining with stamina for outer retries

```python
import stamina
from aiogram.exceptions import TelegramRetryAfter

# Session middleware handles retry_after internally.
# Use stamina for HIGHER-LEVEL retries (e.g. full multi-step operations).

@stamina.retry(on=TelegramRetryAfter, attempts=2)
async def send_to_user(bot: Bot, user_id: int, text: str) -> None:
    await bot.send_message(user_id, text)
```

If the session middleware exhausts its retries (3 attempts by default), `TelegramRetryAfter` propagates and stamina can retry the whole operation.

## What NOT to do

- **Don't `except Exception` and silently retry** — masks bugs.
- **Don't retry `TelegramBadRequest`** — the request will fail the same way every time.
- **Don't retry `TelegramUnauthorizedError` / `TelegramConflictError`** — these are config/deployment bugs, not transient issues.
- **Don't tight-loop retry** `TelegramRetryAfter` without respecting `retry_after` — you'll just get more 429s, eventually Telegram escalates the wait.
- **Don't throttle outside the retry layer** — leaky-bucket limiter should run BEFORE the call so retries are also rate-limited.

## Per-handler flag-based throttle

For per-handler customization, use a flag:

```python
from aiogram.dispatcher.flags import flags

@router.callback_query(...)
@flags.throttle(rate=3)    # 3-second throttle for this handler
async def slow_handler(...): ...
```

Then read the flag in middleware:

```python
from aiogram.dispatcher.flags import get_flag

async def __call__(self, handler, event, data):
    rate = get_flag(data, "throttle", default=self._default_rate)
    # ... apply rate ...
```

## Per-chat write budget tracking

For advanced scenarios (multi-tenant bots, per-user quotas), maintain a counter:

```python
from cachetools import TTLCache

class QuotaMiddleware(BaseMiddleware):
    def __init__(self, per_user_per_minute: int = 20):
        self._budgets: TTLCache[int, int] = TTLCache(maxsize=10_000, ttl=60)
        self._limit = per_user_per_minute

    async def __call__(self, handler, event, data):
        user_id = getattr(event.from_user, "id", None)
        if user_id is None:
            return await handler(event, data)
        used = self._budgets.get(user_id, 0)
        if used >= self._limit:
            return   # drop / or reply with a quota message
        self._budgets[user_id] = used + 1
        return await handler(event, data)
```

## Summary

- **Dedup duplicate clicks** → in-memory TTLCache middleware on `dp.callback_query`.
- **Avoid flood wait on broadcasts** → `aiolimiter` leaky bucket at ~25 msg/sec.
- **Handle 429 centrally** → session middleware on `bot.session`, respecting `retry_after`.
- **Per-handler custom throttle** → `@flags.throttle(rate=N)` + middleware reading the flag.
- aiogram doesn't do this for you — all three patterns are project-level concerns.
