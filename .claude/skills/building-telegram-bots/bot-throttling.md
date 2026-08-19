# Throttling

## Contents

- [1. Duplicate-click dedup with TTLCache](#1-duplicate-click-dedup-with-ttlcache)
- [2. Broadcast rate limiting with aiolimiter](#2-broadcast-rate-limiting-with-aiolimiter)

aiogram has no built-in throttling middleware. `TelegramRetryAfter` is raised on 429, but aiogram auto-retries it ONLY for `getUpdates` (internal polling loop). User-initiated calls raise — you handle it.

Three distinct throttling concerns:

1. **Duplicate-click dedup** — user mashes the same button; avoid running the handler twice.
2. **Broadcast rate limiting** — avoid the 30 msg/sec bot-wide limit when mass-messaging.
3. **Centralized retry** — wrap every call at the session level to auto-retry `TelegramRetryAfter` and `TelegramServerError`.

## 1. Duplicate-click dedup with TTLCache

Blocks the second identical callback from running the handler. Pattern used widely in production aiogram bots.

```python
from cachetools import TTLCache
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from typing import Any, Callable, Awaitable

class ThrottleMiddleware(BaseMiddleware):
    """Drops duplicate callback_query / message events within `rate` seconds."""

    def __init__(self, rate: float = 1.0, maxsize: int = 10_000):
        self._cache: TTLCache = TTLCache(maxsize=maxsize, ttl=rate)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        key = self._key(event)
        if key is None:
            return await handler(event, data)
        if key in self._cache:
            return   # silently drop duplicate — user sees no error
        self._cache[key] = True
        return await handler(event, data)

    @staticmethod
    def _key(event: TelegramObject) -> tuple[int, str] | None:
        if isinstance(event, CallbackQuery):
            return (event.from_user.id, event.data or "")
        if isinstance(event, Message) and event.from_user:
            return (event.from_user.id, event.text or "")
        return None
```

### Registration

Register BEFORE your handlers, AFTER `CallbackAnswerMiddleware(pre=True)`:

```python
from aiogram.utils.callback_answer import CallbackAnswerMiddleware

# Pre-answer runs first — user's spinner clears instantly.
dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
# Then throttle — drops the duplicate invocation.
dp.callback_query.middleware(ThrottleMiddleware(rate=1.0))
```

### Why TTLCache, not Redis?

- Typical throttle window is 1 second — Redis latency is comparable to the time you're trying to save.
- In-memory is fine for a single-process bot.
- For multi-worker deployments with a shared bot token: you have a bigger problem (TelegramConflictError). Single process is the correct deployment.

### Extending the key

Add more discriminators:

```python
key = (event.from_user.id, event.data or "", event.message.chat.id)
```

## 2. Broadcast rate limiting with aiolimiter

Leaky-bucket limiter. Prevents hitting the 30 msg/sec bot-wide limit:

```python
from aiolimiter import AsyncLimiter

broadcast_limiter = AsyncLimiter(max_rate=25, time_period=1)  # 25/s leaves headroom

async def broadcast(bot: Bot, user_ids: list[int], text: str) -> None:
    for uid in user_ids:
        async with broadcast_limiter:
            try:
                await bot.send_message(uid, text)
            except TelegramForbiddenError:
                await mark_user_inactive(uid)
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
                await bot.send_message(uid, text)   # retry once
```

Per-chat limits (1/sec in private, 20/min in group) are NOT enforced by `aiolimiter` — that's per-chat, limiter is global. For per-chat throttling, key limiters by chat_id:

```python
from collections import defaultdict

per_chat_limiters: dict[int, AsyncLimiter] = defaultdict(
    lambda: AsyncLimiter(max_rate=1, time_period=1.1)   # slight headroom
)

async def send_to_chat(chat_id: int, text: str) -> None:
    async with per_chat_limiters[chat_id]:
        await bot.send_message(chat_id, text)
```
