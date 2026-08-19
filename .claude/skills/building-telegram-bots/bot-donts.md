# What not to do, the installed aiogram version, further reading

## Do NOT

- **Don't catch bare `except Exception`** in handlers. Let the global error handler see unclassified errors — catching them hides real bugs.
- **Don't call `await callback.answer()`** when `CallbackAnswerMiddleware(pre=True)` is installed — it raises `CallbackAnswerException`.
- **Don't return `None` to acknowledge** — if you want to stop propagation, any return works. If you want the router to try the next handler, `raise SkipHandler`.
- **Don't retry a `TelegramBadRequest`** — the same request will fail the same way. Fix the request or recover.
- **Don't assume `message.from_user` is always present** — absent for channel posts, some service messages, anonymous admins. Use `event_from_user` from `UserContextMiddleware` where appropriate.
- **Don't put business logic in middleware.** Middleware is for cross-cutting concerns (auth, logging, injection). Business logic goes in handlers (thin) calling services (domain).
- **Don't store FSM state in memory in production.** Use `RedisStorage` — in-memory state is lost on restart, and multi-worker deployments need shared storage anyway.
- **Don't hard-code a bot token** in code. Environment variable only.
- **Don't skip `secret_token` on `setWebhook`.** Anyone who discovers your webhook URL can inject fake updates otherwise.

## Installed aiogram version — how to check

```bash
python -c "import aiogram; print(aiogram.__version__, aiogram.__api_version__)"
```

If the feature you need requires a newer aiogram, either upgrade (`pip install -U aiogram`) or use the raw `TelegramMethod` pattern to call the API method anyway — see `bot-aiogram-architecture.md` §"Raw API call pattern".

## Further reading order

1. **Always**: `bot-error-handling.md` (the exception tree is non-obvious and covers all 10+ types).
2. **When designing a new bot**: `bot-aiogram-architecture.md` → `bot-filters.md` → `bot-webhooks.md`.
3. **When adding a specific feature**: the file named for that feature.
4. **Before shipping**: `bot-gotchas.md` end-to-end — one read saves hours of production debugging.
