# Running a webhook — timeouts, switching, signals and debugging

## Contents

- [Timeout behavior](#timeout-behavior)
- [Switching from polling to webhook](#switching-from-polling-to-webhook)
- [getWebhookInfo](#getwebhookinfo)
- [Dev workflow with ngrok](#dev-workflow-with-ngrok)
- [Signal handling](#signal-handling)
- [Debug: webhook isn't receiving updates](#debug-webhook-isnt-receiving-updates)
- [Common errors](#common-errors)

## Timeout behavior

- **Telegram waits ~60 seconds** for a 200 response, then resends the update.
- **aiogram's internal timeout is 55 seconds** (`feed_webhook_update(_timeout=55)`). If the handler exceeds 55s, aiogram responds 200 OK and continues the handler in the background. Logs `RuntimeWarning: Telegram webhook handler took longer than 55 seconds`.
- **Non-2xx response**: Telegram retries with "increasing intervals up to a few minutes", then gives up after a "reasonable number of attempts" (not publicly numbered).

### Implication — always return 200 fast

Heavy work → `asyncio.create_task` with tracking:

```python
_pending_tasks: set[asyncio.Task] = set()

@app.post("/webhook/telegram")
async def telegram_webhook(request: Request, ...):
    # ...validate...
    update = Update.model_validate(payload, context={"bot": bot})
    task = asyncio.create_task(dp.feed_webhook_update(bot, update))
    _pending_tasks.add(task)
    task.add_done_callback(_pending_tasks.discard)
    return {"ok": True}   # responds within milliseconds
```

This is what `dp.feed_webhook_update` already does internally on timeout — doing it explicitly just shifts the threshold to 0.

## Switching from polling to webhook

```python
# On startup:
await bot.delete_webhook(drop_pending_updates=True)   # clear any stale webhook
await bot.set_webhook(url=..., secret_token=..., allowed_updates=..., drop_pending_updates=True)

# On shutdown:
await bot.delete_webhook(drop_pending_updates=False)  # keep unprocessed updates for next boot
```

Fail-safe: if you get `TelegramConflictError` on polling startup, call `delete_webhook` first.

## getWebhookInfo

```python
info = await bot.get_webhook_info()
# info.url: str
# info.has_custom_certificate: bool
# info.pending_update_count: int
# info.ip_address: str | None
# info.last_error_date: int | None           # Unix ts of last delivery failure
# info.last_error_message: str | None        # error text
# info.last_synchronization_error_date: int | None
# info.max_connections: int
# info.allowed_updates: list[str]
```

Use for health checks:

```python
@app.get("/health/webhook")
async def health_webhook():
    info = await bot.get_webhook_info()
    if info.last_error_date:
        age = time.time() - info.last_error_date
        if age < 300:  # error within last 5 min
            return {"status": "degraded", "error": info.last_error_message}
    return {"status": "ok", "pending": info.pending_update_count}
```

## Dev workflow with ngrok

For local dev you need an HTTPS URL. Use ngrok or similar tunnel:

```bash
ngrok http 8080 --domain=<your-static-domain>
```

Then `set_webhook(url=f"https://<your-static-domain>/webhook/telegram", ...)`.

aiogram provides an optional integration in some projects via the `pyngrok` library — start ngrok in lifespan, set webhook to the tunnel URL.

## Signal handling

Graceful shutdown flow:
1. Receive SIGTERM/SIGINT.
2. Stop accepting new webhook deliveries (close HTTP server).
3. `await dp.emit_shutdown(...)` — fires `@router.shutdown()` handlers.
4. `await bot.delete_webhook()` — optional; keeps updates queued in Telegram until restart.
5. `await bot.session.close()` — close aiohttp session.

With aiohttp's built-in runner (`setup_application`), SIGTERM/SIGINT handling is automatic.

With FastAPI + uvicorn:
```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    await bot.set_webhook(...)
    await dp.emit_startup(bot=bot)
    yield
    # shutdown
    await dp.emit_shutdown(bot=bot)
    await bot.delete_webhook()
    await bot.session.close()

app = FastAPI(lifespan=lifespan)
```

## Debug: webhook isn't receiving updates

1. `getWebhookInfo` — check `url`, `last_error_message`.
2. Verify HTTPS cert is valid (not self-signed unless you passed `certificate`).
3. Check `allowed_updates` — did you forget to opt into `chat_member` / `message_reaction` etc?
4. Verify `secret_token` matches on both sides.
5. `getMe` — verify the token itself is valid.
6. Check `max_connections` isn't capped too low for traffic (Telegram ramps up gradually).
7. Verify the server accepts POST on port 443/80/88/8443 — Telegram only uses these.
8. Check firewall/cloud security group allows Telegram's IP ranges inbound.

## Common errors

| Error | Cause | Fix |
|---|---|---|
| `TelegramConflictError: can't use getUpdates method while webhook is active` | Tried polling while webhook set | `await bot.delete_webhook()` first |
| `TelegramConflictError: terminated by other getUpdates request` | Two pollers | Deployment bug — only one instance should poll |
| `TelegramBadRequest: Bad webhook: URL must be HTTPS` | Used http:// | Use HTTPS |
| `TelegramBadRequest: Bad webhook: SSL error` | Bad cert | Use Let's Encrypt or pass `certificate=` for self-signed |
| No updates arriving | Forgot `allowed_updates` opt-in | Pass `dp.resolve_used_update_types()` |
