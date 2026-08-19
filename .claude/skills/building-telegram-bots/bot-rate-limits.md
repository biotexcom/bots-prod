# Rate Limits

## Contents

- [Sending limits (outbound)](#sending-limits-outbound)
- [Response-answer windows](#response-answer-windows)
- [Batch & collection limits](#batch-collection-limits)
- [Length limits](#length-limits)
- [File size limits](#file-size-limits)
- [429 handling](#429-handling)
- [Paid broadcasts (Bot API 7.11+)](#paid-broadcasts-bot-api-711)
- [Strategies to avoid hitting limits](#strategies-to-avoid-hitting-limits)
- [Aiogram built-in behavior](#aiogram-built-in-behavior)
- [Monitoring](#monitoring)
- [Quick reference — "when does this fail with 429?"](#quick-reference-when-does-this-fail-with-429)

Every numeric limit in the Telegram Bot API plus the 429 handling pattern.

## Sending limits (outbound)

| Scope | Limit |
|---|---|
| Bot-wide outbound | 30 messages/second |
| Per private chat | ~1 msg/second (short bursts OK) |
| Per group (non-paid) | 20 msgs/minute |
| Per channel | ~30 msgs/second (aligns with bot-wide) |
| Paid broadcast (enabled via @BotFather) | up to 1000 msgs/sec (0.1 Stars per msg over 30/sec) |

Bot API 7.0 (Jan 2025) replaced the 30/sec soft guideline with a **token-bucket algorithm** that always returns `retry_after` when exceeded.

## Response-answer windows

| Action | Deadline |
|---|---|
| `answerCallbackQuery` | 15 seconds from receiving the query |
| `answerPreCheckoutQuery` | 10 seconds from receiving the query |
| `answerShippingQuery` | 10 seconds |
| `answerInlineQuery` | Typical 10 seconds before client shows stale results |
| `answerWebAppQuery` | Longer window — tied to Mini App session, but answer within seconds |
| `getUpdates` long poll | 50 seconds max (Telegram closes) |
| Webhook response | ~60 seconds max before Telegram resends (aiogram internal timeout: 55s) |

## Batch & collection limits

| Thing | Limit |
|---|---|
| `deleteMessages` batch | 1–100 IDs per call, all same chat |
| `sendMediaGroup` | 2–10 items strict |
| `forwardMessages` / `copyMessages` batch | 1–100 per call |
| Bot commands per `(scope, language_code)` | 100 max |
| Inline query results per `answerInlineQuery` | 50 max |
| Chat member list iteration | Use `getChatAdministrators` (no full member list for regular members) |
| Webhook `max_connections` | 1–100 (cloud) or up to 100000 (self-hosted Bot API server) |

## Length limits

| Field | Limit |
|---|---|
| Message text | 4096 chars |
| Media caption | 1024 chars |
| Poll question | 1–300 chars |
| Poll option text | 1–100 chars |
| Poll options count | 2–12 (was 2–10 before 9.1) |
| Poll description (9.6+) | 0–200 chars |
| `ReplyParameters.quote` | 0–1024 chars |
| `answerCallbackQuery.text` | 0–200 chars |
| Invoice title | 1–32 |
| Invoice description | 1–255 |
| `sendInvoice` payload | 1–128 bytes |
| `callback_data` | 1–64 UTF-8 bytes |
| Deep link payload (`?start=`, `?startgroup=`, `?startapp=`) | 64 chars |
| `setMyName` | 0–64 chars |
| `setMyDescription` | 0–512 chars |
| `setMyShortDescription` | 0–120 chars |
| `BotCommand.command` | 1–32 chars (`[a-z0-9_]`) |
| `BotCommand.description` | 1–256 chars |
| Forum topic name | 1–128 chars |
| `sendGift` text | 0–255 chars (HTML/Markdown escape counted) |
| Webhook `secret_token` | 1–256 chars (`[A-Za-z0-9_-]`) |
| `MessageEntity` count per message | ~100 |
| Sticker set name | 1–64 chars (`[A-Za-z0-9_]`, must end with `_by_<bot_username>`) |

## File size limits

| API | Upload | Download |
|---|---|---|
| Bot API cloud | 50 MB | 20 MB |
| Self-hosted Bot API server | 2 GB | 2 GB |
| MTProto (Pyrogram/Hydrogram/Telethon) | 2 GB (4 GB Premium) | 2 GB (4 GB Premium) |

For files larger than 50 MB (upload) or 20 MB (download), either run a self-hosted `telegram-bot-api` server or use an MTProto library — see `bot-alt-libraries.md`.

## 429 handling

Response body:
```json
{
  "ok": false,
  "error_code": 429,
  "description": "Too Many Requests: retry after 12",
  "parameters": {"retry_after": 12}
}
```

aiogram wraps this as `TelegramRetryAfter` with `.retry_after: int` (seconds).

Pattern:
```python
try:
    await bot.send_message(chat_id, text)
except TelegramRetryAfter as e:
    await asyncio.sleep(e.retry_after)
    await bot.send_message(chat_id, text)
```

aiogram auto-retries `TelegramRetryAfter` ONLY for `getUpdates` (polling internal loop). For your user-initiated calls, you handle it — or use a session middleware (see `bot-throttling.md`).

**Important**: `retry_after` is in `parameters`, not top-level. Don't try to parse the description string — the integer is already on the exception.

## Paid broadcasts (Bot API 7.11+)

To exceed 30 msg/sec bot-wide, enable "paid broadcasts" for the bot via @BotFather. Then:

```python
await bot.send_message(
    chat_id=user_id,
    text="...",
    allow_paid_broadcast=True,   # every message over 30/sec costs 0.1 Stars
)
```

- Required bot balance: cost = `0.1 * (projected_count - 30 per second)` — debited from the bot's Star balance.
- Up to 1000 msg/sec cap (Telegram-side limit on paid).
- Available on send methods: `sendMessage`, `sendPhoto`, `sendVideo`, `sendMediaGroup`, `copyMessage`, `copyMessages`, `forwardMessage`, `forwardMessages`, `sendInvoice`.

Check bot balance:
```python
balance = await bot.get_my_star_balance()  # Bot API 9.1+
# balance.amount: int — stars available
```

## Strategies to avoid hitting limits

1. **Queue + rate limiter** for broadcasts (`aiolimiter`):
   ```python
   from aiolimiter import AsyncLimiter
   limiter = AsyncLimiter(max_rate=25, time_period=1)  # leave headroom vs 30/s
   async for user in users:
       async with limiter:
           await bot.send_message(user.id, text)
   ```

2. **Batch media into albums** (`sendMediaGroup`) — 1 request for up to 10 photos/videos instead of 10.

3. **Edit instead of re-send** when updating a card — 1 edit vs 2 calls (send + delete old).

4. **Cache callback answers** (`cache_time` on `answerCallbackQuery`) — client skips re-dispatching fast re-taps.

5. **Short `callback_data`** — avoids `BUTTON_DATA_INVALID` at the limit.

6. **Debounce edits** during streaming — `editMessageText` is capped ~1/sec per chat. Use `sendMessageDraft` (9.5+) for streaming instead.

7. **Merge small updates** — if you'd send 5 "typing" actions in a row, send one `sendChatAction("typing")` at the start (lasts ~5 seconds).

## Aiogram built-in behavior

| Behavior | Applies to |
|---|---|
| Auto-retry on 429 | `getUpdates` only (polling loop), not user calls |
| Auto-retry on network error | `getUpdates` only, with exponential backoff (1 s → 5 s, factor 1.3, jitter 0.1) |
| Per-handler concurrency limit | `tasks_concurrency_limit` in `start_polling` (Semaphore cap) |
| Session HTTP timeout | 60 seconds (DEFAULT_TIMEOUT in aiohttp session) |
| Callback query auto-answer | Only if `CallbackAnswerMiddleware(pre=True)` is installed |

## Monitoring

Expose metrics for:
- `TelegramRetryAfter` count (per method, per chat scope)
- `TelegramForbiddenError` count (bot-blocked ratio)
- `TelegramNetworkError` count (infra issue)
- Sent-message count per minute (observability for broadcast rate)

Simple session middleware that counts:

```python
from collections import Counter
from aiogram.exceptions import TelegramAPIError

class MetricsMiddleware:
    def __init__(self):
        self.counter: Counter[str] = Counter()

    async def __call__(self, make_request, bot, method):
        try:
            result = await make_request(bot, method)
            self.counter[f"ok:{method.__api_method__}"] += 1
            return result
        except TelegramAPIError as e:
            self.counter[f"err:{type(e).__name__}"] += 1
            raise
```

## Quick reference — "when does this fail with 429?"

- **Sending the same message** to one user faster than 1/sec — yes.
- **Broadcasting to different users** faster than 30/sec — yes (unless `allow_paid_broadcast`).
- **Editing the same message** faster than ~1/sec — yes.
- **Bulk-deleting with `deleteMessages`** — counts as 1 request for batch; but the total batch count contributes to 30/sec bot-wide.
- **Callbacks / inline queries** — no flood wait on answering, but time-limited (15 s / 10 s respectively).
- **`getFile` / `getUpdates` / `getMe`** — read-side calls typically don't hit 429 (they have different internal budgets).
