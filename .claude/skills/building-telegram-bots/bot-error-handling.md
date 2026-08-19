# Error Handling

## Contents

- [Full aiogram exception tree](#full-aiogram-exception-tree)
- [HTTP status → exception mapping](#http-status-exception-mapping)
- [400 Bad Request — full error-string table](#400-bad-request-full-error-string-table)
- [401 Unauthorized — `TelegramUnauthorizedError`](#401-unauthorized-telegramunauthorizederror)
- [403 Forbidden — `TelegramForbiddenError`](#403-forbidden-telegramforbiddenerror)
- [404 Not Found — `TelegramNotFound`](#404-not-found-telegramnotfound)
- [409 Conflict — `TelegramConflictError`](#409-conflict-telegramconflicterror)
- [413 Payload Too Large — `TelegramEntityTooLarge`](#413-payload-too-large-telegramentitytoolarge)
- [429 Too Many Requests — `TelegramRetryAfter`](#429-too-many-requests-telegramretryafter)

Complete error taxonomy for aiogram 3.x Telegram bots: exception hierarchy, HTTP code mapping, every known 400-error string with recommended handling, retry matrix, session-level retry middleware, and global `dp.errors` handlers.

## Full aiogram exception tree

From `aiogram/exceptions.py` in the current install:

```
Exception
└── AiogramError                             # base for all aiogram errors
    ├── CallbackAnswerException               # mutation of an already-answered CallbackAnswer
    ├── SceneException                        # scene flow errors (wrong state, missing scene)
    ├── ClientDecodeError                     # malformed JSON from Telegram; has .original, .data
    └── DetailedAiogramError(message)         # has .message + optional .url ("background on this error at: ...")
        ├── UnsupportedKeywordArgument        # observer.register(handler, **kwargs) — pre-3.0 style
        ├── DataNotDictLikeError              # storage.set_data() called with non-dict
        └── TelegramAPIError(method, message) # base for all HTTP responses from Telegram
            ├── TelegramNetworkError          # aiohttp timeouts, connection failures, SSL errors
            │   └── TelegramEntityTooLarge    # HTTP 413
            ├── TelegramRetryAfter            # HTTP 429. Has .retry_after: int (seconds)
            ├── TelegramMigrateToChat         # group → supergroup. Has .migrate_to_chat_id: int
            ├── TelegramBadRequest            # HTTP 400
            ├── TelegramNotFound              # HTTP 404
            ├── TelegramConflictError         # HTTP 409 (double-polling, getUpdates+webhook)
            ├── TelegramUnauthorizedError     # HTTP 401 (invalid token)
            ├── TelegramForbiddenError        # HTTP 403
            └── TelegramServerError           # HTTP 5xx
                └── RestartingTelegram        # 5xx with "restart" in description (legacy; Telegram now prefers RetryAfter(5s))
```

Source of truth: run `python -c "from aiogram.exceptions import *; ..."` in your environment.

## HTTP status → exception mapping

From `aiogram/client/session/base.py::check_response`:

1. `response.parameters.retry_after` set (at ANY status) → `TelegramRetryAfter` (takes precedence).
2. `response.parameters.migrate_to_chat_id` set → `TelegramMigrateToChat`.
3. Then dispatch by status:

| Status | Exception |
|---|---|
| 400 | `TelegramBadRequest` |
| 401 | `TelegramUnauthorizedError` |
| 403 | `TelegramForbiddenError` |
| 404 | `TelegramNotFound` |
| 409 | `TelegramConflictError` |
| 413 | `TelegramEntityTooLarge` (subclass of `TelegramNetworkError`) |
| 5xx | `TelegramServerError` (→ `RestartingTelegram` if "restart" in description) |
| other non-2xx | `TelegramAPIError` |
| network before response | `TelegramNetworkError` (wraps `aiohttp.ClientError` and `asyncio.TimeoutError`) |

## 400 Bad Request — full error-string table

Substring match against `exc.message`.

### Edit / Delete / Send errors

| Error string | Log level | Action |
|---|---|---|
| `message is not modified` | **debug** | Return — routine no-op (duplicate refresh click). If you log this at `warning` it will spam your error topic. |
| `message to edit not found` | warning | Return — user deleted the message. Recovery via `/start` or equivalent. (Actually raised as `TelegramNotFound`.) |
| `message to delete not found` | debug/warning | Swallow — already deleted or wrong id. |
| `message can't be edited` | warning | Return — too old (>48h in group) or sent by another bot. |
| `message can't be deleted` | warning | Return. |
| `message can't be deleted for everyone` | warning | Return. |
| `message text is empty` | error | BUG — validate input before send. |
| `MESSAGE_ID_INVALID` | warning | Stale msg_id (e.g. Redis survived a restart, but the message didn't). Clear the key, user /starts. |
| `MESSAGE_TOO_LONG` | error | BUG — truncate text to 4096 chars or caption to 1024 before sending. |
| `message to be replied not found` / `REPLY_MESSAGE_NOT_FOUND` | warning | Drop `reply_to_message_id` (or `reply_parameters`) and retry. |
| `MESSAGE_THREAD_INVALID` / `THREAD_NOT_FOUND` | warning | Forum topic deleted. Retry without `message_thread_id` or mark topic dead. |
| `can't parse entities` (+ position number) | error | BUG — bad HTML/MarkdownV2. Escape input or disable `parse_mode`. |
| `entities too long` | error | Strip entities or split message. |

### Chat / user errors

| Error | Action |
|---|---|
| `chat not found` / `CHAT_ID_INVALID` / `PEER_ID_INVALID` | Mark user/chat inactive, swallow. User hasn't /started the bot, or chat deleted. |
| `user not found` / `USER_ID_INVALID` | Swallow, log. |
| `GROUP_CHAT_WAS_DEACTIVATED` / `group is deactivated` | Mark chat inactive. |
| `chat was upgraded to supergroup` | `TelegramMigrateToChat` raised. Read `exc.migrate_to_chat_id`, update DB, retry. |
| `member not found` | Swallow. |

### Button / media / WebApp errors

| Error | Action |
|---|---|
| `BUTTON_DATA_INVALID` | BUG — `callback_data` exceeds 64 UTF-8 bytes. |
| `BUTTON_URL_INVALID` | BUG — malformed URL. |
| `REPLY_MARKUP_INVALID` | BUG — mixed inline + reply keyboard types, or malformed builder. |
| `INLINE_KEYBOARD_EXPECTED` | BUG — WebApp buttons must be inline, not reply. |
| `WEB_APP_BUTTON_URL_INVALID` | BUG — WebApp URL must be HTTPS and domain registered with @BotFather. |
| `BOT_DOMAIN_INVALID` | CONFIG — register WebApp domain via @BotFather. |
| `MEDIA_EMPTY` | BUG — empty file reference. |
| `PHOTO_INVALID_DIMENSIONS` | BUG — too small, wrong ratio, or >10000px side. |
| `WEBPAGE_CURL_FAILED` | URL unreachable when embedding preview — disable preview or accept. |
| `file is too big` | >20 MB download or >50 MB upload on Bot API cloud. Use self-hosted `telegram-bot-api` server for up to 2 GB, or MTProto library. |
| `INVALID_PARSE_MODE` | BUG — unknown parse_mode value. |
| `STICKER_PNG_DIMENSIONS` | BUG — stickers must be 512×512 PNG. |

### Forum topic errors

| Error | Action |
|---|---|
| `THREAD_NOT_FOUND` / `MESSAGE_THREAD_INVALID` | Topic deleted — skip or retry without thread_id. |
| `TOPIC_CLOSED` | Reopen (if permitted) or swallow. |
| `TOPIC_DELETED` | Mark topic dead in DB. |

### Permission errors (sometimes 400, sometimes 403)

| Error | Action |
|---|---|
| `not enough rights to send text messages to the chat` | warning, mark chat read-only. |
| `not enough rights to send photos` / `media` | Drop media; send text only. |
| `CHAT_SEND_STICKERS_FORBIDDEN` / `CHAT_SEND_MEDIA_FORBIDDEN` | Swallow, log. |

## 401 Unauthorized — `TelegramUnauthorizedError`

Single error: `Unauthorized` — bot token invalid or revoked via @BotFather.

**Never catch, never retry.** Crash the process. This surfaces the incident to your monitoring. Silently continuing means your bot is down and you don't know.

## 403 Forbidden — `TelegramForbiddenError`

| Error | Action |
|---|---|
| `bot was blocked by the user` | Mark user inactive, STOP all sends to them. Every further send will also 403. |
| `user is deactivated` | Mark user deleted. |
| `bot was kicked from the group chat` / `supergroup chat` / `channel chat` | Mark chat inactive. |
| `bot is not a member of the channel chat` / `supergroup chat` | Bot was never added; drop. |
| `bot can't initiate conversation with a user` | Expected when you try to send to someone who hasn't /started the bot. Instruct them to /start. |
| `bot can't send messages to bots` | BUG — you tried to DM another bot. |
| `CHAT_WRITE_FORBIDDEN` | Warning, mark chat read-only. |
| `MESSAGE_DELETE_FORBIDDEN` | Swallow. |
| `USER_IS_BLOCKED` / `USER_IS_BOT` | Mark target inactive. |

## 404 Not Found — `TelegramNotFound`

- `Not Found` on an unknown method name = BUG (typo in custom `TelegramMethod.__api_method__`).
- `chat not found` and `user not found` are also seen here (not always 400), same handling as above.

## 409 Conflict — `TelegramConflictError`

- `terminated by other getUpdates request; make sure that only one bot instance is running` — two pollers are fighting. DEPLOYMENT BUG.
- `can't use getUpdates method while webhook is active; use deleteWebhook to delete the webhook first` — bad boot order. Call `bot.delete_webhook()` in startup before polling.

**Never catch.** Crash the process.

## 413 Payload Too Large — `TelegramEntityTooLarge`

`Request Entity Too Large` — file exceeds 50 MB on the Bot API cloud. Options:
- Run a self-hosted `telegram-bot-api` server (up to 2 GB).
- Use an MTProto library for uploads — see `bot-alt-libraries.md`.
- User-facing: reject and ask for smaller file.

## 429 Too Many Requests — `TelegramRetryAfter`

Body:
```json
{"ok": false, "error_code": 429, "description": "Too Many Requests: retry after 12", "parameters": {"retry_after": 12}}
```

aiogram exposes `retry_after` as `TelegramRetryAfter.retry_after: int` (seconds).

Bot API 7.0 (Jan 2025) replaced the 30/sec soft guideline with a token-bucket algorithm that always returns `retry_after`. Rate limits:
- Same chat: ~1/sec
- Same group: 20/min
- Broadcast: ~30/sec
- Paid broadcast: up to 1000/sec (0.1 Stars per msg over 30/sec)

Handling: `await asyncio.sleep(e.retry_after); retry`. Don't tight-loop retry.

aiogram auto-retries `TelegramRetryAfter` ONLY for `getUpdates` (the polling internal loop). Your user calls raise — app must handle. See "Session middleware for centralized retry" below.
