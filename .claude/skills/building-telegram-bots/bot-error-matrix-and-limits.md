# The aiogram error-handling matrix and Telegram's rate limits

## The error handling matrix

Every call that hits Telegram can fail. Categorize the exception correctly or you get either silent data loss or a crash loop.

```
                                                          HTTP  Retry?       Action
TelegramRetryAfter (.retry_after: int)                    429   YES          sleep(retry_after), retry
TelegramServerError                                       5xx   YES          exponential backoff
  └── RestartingTelegram                                  5xx   YES          legacy; Telegram now prefers RetryAfter(5s)
TelegramNetworkError                                       —    YES          exponential backoff (timeouts, connection, SSL)
  └── TelegramEntityTooLarge                              413   NO           user-facing error; split file or use local Bot API server

TelegramMigrateToChat (.migrate_to_chat_id: int)          400   SPECIAL      update chat_id in DB, retry with new id

TelegramBadRequest                                        400   NO           see error-handling.md for per-string handling
TelegramNotFound                                          404   NO           "message to edit not found" → warn, recover via /start
TelegramForbiddenError                                    403   NO           mark user/chat inactive, STOP sends to this target
TelegramConflictError                                     409   NO           DEPLOYMENT BUG — two pollers / getUpdates+webhook
TelegramUnauthorizedError                                 401   NO           DEPLOYMENT BUG — token revoked, CRASH LOUD

ClientDecodeError                                          —    NO           Telegram returned bad JSON — do not swallow
AiogramError (fallback)                                    —    NO           unclassified — let propagate
```

**Read this carefully:**

- `TelegramRetryAfter` is the ONLY exception aiogram auto-retries — and only for `getUpdates` (polling internal loop). Your user-initiated calls (`bot.send_message`, `bot.edit_message_text`, etc.) raise it; you must handle.
- Telegram's 429 response contains `parameters.retry_after` (seconds). `TelegramRetryAfter.retry_after` is an `int` (seconds). Use this exact value; guessing leads to more 429s.
- `TelegramUnauthorizedError` on a live bot means the token was revoked in @BotFather. Crashing is correct — it surfaces the incident.
- `TelegramConflictError` means two bot instances are fighting over the same updates. Crashing is correct — fix your deployment.
- `TelegramMigrateToChat` happens when a regular group is upgraded to a supergroup. Read `exc.migrate_to_chat_id`, update your DB, retry. Never treat as error.
- **Do NOT catch with `except Exception`** in handlers. Let `dp.errors.register` / `@dp.errors()` handle unclassified errors centrally — it gives you traceback at one place and doesn't hide bugs.

**Common `TelegramBadRequest` strings** (substring match against `exc.message`):

| String | Log level | Recovery |
|---|---|---|
| `message is not modified` | **debug** | Return — routine no-op (duplicate refresh click) |
| `message to edit not found` | warning | Return — user deleted it; they can /start again |
| `message can't be edited` | warning | Return — too old (>48h in group) or sent by another bot |
| `MESSAGE_ID_INVALID` | warning | Clear stale Redis key, user /starts |
| `MESSAGE_TOO_LONG` | error | BUG — truncate to 4096 chars (text) or 1024 (caption) before sending |
| `can't parse entities` | error | BUG — escape user input or disable parse_mode |
| `chat not found` / `PEER_ID_INVALID` | warning | Mark user/chat inactive, stop further sends |
| `BUTTON_DATA_INVALID` | error | BUG — callback_data exceeds 64 UTF-8 bytes |
| `MESSAGE_THREAD_INVALID` / `THREAD_NOT_FOUND` | warning | Topic deleted — retry without `message_thread_id` or mark topic dead |
| `TOPIC_CLOSED` | warning | Reopen topic or swallow |

`message is not modified` MUST be at DEBUG level — treating it as error floods your error topic when users spam a refresh button. It's routine.

Full string list, HTTP code mapping, session-level retry middleware, global error handler via `dp.errors.register(...)`: `bot-error-handling.md`.

## Rate limits (quick reference)

| Scope | Limit |
|---|---|
| Outbound bot-wide | 30 messages/second |
| Per private chat | ~1 msg/second (short bursts OK) |
| Per group | 20 msgs/minute |
| Paid broadcast (after enabling in @BotFather) | up to 1000 msgs/sec (0.1 Stars per msg over 30/sec) |
| `answerCallbackQuery` | 15 seconds to respond |
| `answerPreCheckoutQuery` | 10 seconds |
| `deleteMessages` batch | 100 IDs per call |
| `sendMediaGroup` | 2–10 items |
| Message text | 4096 chars |
| Message caption | 1024 chars |
| `callback_data` | 1–64 UTF-8 bytes |
| Deep-link payload | 64 chars (base64url recommended) |
| Inline query results | 50 max |
| Bot commands per (scope, lang) | 100 max |
| `setMyName` | 0–64 chars |
| `setMyDescription` | 0–512 chars |
| `setMyShortDescription` | 0–120 chars |
| Bot API upload | 50 MB (cloud) / 2 GB (self-hosted Bot API server) |
| Bot API download | 20 MB (cloud) / 2 GB (self-hosted) |

429 response body format:

```json
{"ok": false, "error_code": 429, "description": "Too Many Requests: retry after 12", "parameters": {"retry_after": 12}}
```

`retry_after` is in `parameters`, not top-level. aiogram exposes it as `TelegramRetryAfter.retry_after: int`.
