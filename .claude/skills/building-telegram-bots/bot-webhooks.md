# Webhooks

## Contents

- [setWebhook](#setwebhook)
- [FastAPI integration (recommended)](#fastapi-integration-recommended)
- [aiohttp integration (aiogram built-in)](#aiohttp-integration-aiogram-built-in)

Telegram → HTTPS → your bot. The production deployment pattern. Covers `setWebhook`, `secret_token`, `allowed_updates`, FastAPI integration, aiohttp integration, and timeout behavior.

## setWebhook

```
setWebhook(
    url: str,                              # HTTPS, ports 443/80/88/8443 only
    certificate: InputFile = None,         # self-signed cert for ports other than 443
    ip_address: str = None,                # force specific IP (skip DNS)
    max_connections: int = 40,             # 1–100 (self-hosted Bot API server: up to 100000)
    allowed_updates: list[str] = None,     # opt-in update types; empty = all EXCEPT opt-in-required
    drop_pending_updates: bool = None,     # clear queue on switch
    secret_token: str = None,              # 1–256 chars, [A-Za-z0-9_-], header validation
) -> True
```

### Example

```python
await bot.set_webhook(
    url=f"{PUBLIC_HTTPS_URL}/webhook/telegram",
    secret_token=WEBHOOK_SECRET,           # REQUIRED — prevents fake updates
    allowed_updates=dp.resolve_used_update_types(),  # auto-derive from registered observers
    drop_pending_updates=True,             # on boot, discard whatever piled up
    max_connections=40,
)
```

### X-Telegram-Bot-Api-Secret-Token header

When `secret_token` is set, Telegram includes `X-Telegram-Bot-Api-Secret-Token: <your-secret>` on every webhook POST. Validate server-side with `secrets.compare_digest` before processing. Reject with 401 on mismatch.

**This is mandatory in production.** Without it, anyone who discovers your webhook URL (via DNS scan, certificate transparency logs, or a leaked screenshot) can POST arbitrary updates, potentially triggering expensive actions.

### allowed_updates — full list

```
message, edited_message,
channel_post, edited_channel_post,
business_connection, business_message, edited_business_message, deleted_business_messages,
message_reaction, message_reaction_count,
inline_query, chosen_inline_result,
callback_query,
shipping_query, pre_checkout_query,
purchased_paid_media,
poll, poll_answer,
my_chat_member, chat_member, chat_join_request,
chat_boost, removed_chat_boost,
suggested_post_approved, suggested_post_declined
```

### Opt-in-required updates

Not delivered unless explicitly listed in `allowed_updates`:
- `chat_member` — who joins/leaves the chat (normal members, not just admins)
- `message_reaction` — per-user reactions
- `message_reaction_count` — aggregate counts
- `business_*` (all four) — Business Mode events
- `chat_boost`, `removed_chat_boost` — chat boost events
- `purchased_paid_media` — user bought access to paid media

Leaving `allowed_updates=[]` or `None` means "all types EXCEPT the opt-in-required ones". You MUST explicitly list them if you want them.

`dp.resolve_used_update_types()` walks the registered router tree and returns exactly what observers have handlers for — the recommended auto-derivation.

## FastAPI integration (recommended)

aiogram doesn't provide a FastAPI request handler directly. Call `dp.feed_webhook_update(bot, update)` in a route:

```python
from fastapi import FastAPI, Request, Header, HTTPException
from aiogram import Bot, Dispatcher
from aiogram.types import Update

app = FastAPI()

@app.post("/webhook/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default=""),
):
    if not secrets.compare_digest(x_telegram_bot_api_secret_token, WEBHOOK_SECRET):
        raise HTTPException(status_code=401)

    payload = await request.json()
    update = Update.model_validate(payload, context={"bot": bot})
    await dp.feed_webhook_update(bot, update)
    return {"ok": True}
```

`dp.feed_webhook_update` uses an internal 55-second timeout. If the handler takes longer, aiogram responds 200 OK and continues the handler in a background Task (`RuntimeWarning` is logged).

## aiohttp integration (aiogram built-in)

```python
from aiohttp import web
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

app = web.Application()

SimpleRequestHandler(
    dispatcher=dp,
    bot=bot,
    handle_in_background=True,           # 200 OK immediately; handler runs in background Task
    secret_token=WEBHOOK_SECRET,         # validates X-Telegram-Bot-Api-Secret-Token
).register(app, path="/webhook")

setup_application(app, dp, key="value")  # wires dp.emit_startup/shutdown to aiohttp lifecycle

web.run_app(app, host="0.0.0.0", port=8080)
```

### handle_in_background=False

Webhook response body CAN carry the reply method as `multipart/form-data`, saving one Telegram round-trip. Only useful for fast handlers — if the handler is slow, Telegram blocks waiting.

```python
SimpleRequestHandler(
    dispatcher=dp,
    bot=bot,
    handle_in_background=False,   # response carries the reply method
    secret_token=WEBHOOK_SECRET,
).register(app, path="/webhook")
```

This is the "webhook reply" optimization. Rarely worth the complexity.

### TokenBasedRequestHandler

Multi-bot setup reading bot token from URL path (`/webhook/{bot_token}`). **Do not use** — the token leaks into proxy access logs.

### IP filter

```python
from aiogram.webhook.aiohttp_server import ip_filter_middleware
from aiogram.webhook.security import IPFilter

app.middlewares.append(ip_filter_middleware(IPFilter.default()))
```

`IPFilter.default()` contains Telegram's public IP ranges. Rejects POSTs from other IPs.

Telegram's documented webhook IP ranges (verify via `core.telegram.org/bots/webhooks` — subject to change):
- `149.154.160.0/20`
- `91.108.4.0/22`
