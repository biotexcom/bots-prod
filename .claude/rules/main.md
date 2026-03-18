# main.py Patterns
## Boot order (CRITICAL)
1. `get_settings()` FIRST — `libs.config.get_settings()` reads `.env` file via Pydantic-settings, `os.getenv` alone won't find `.env`-only vars
2. `setup_logging(json_logs=not settings.debug)` — uses parsed settings for correct dev/prod mode
3. `make_async_container()` → resolve `RedisStorage`, `Bot`
4. `create_dp()` → `setup_dialogs()` → `setup_dishka()` — order critical, create_dp is plain factory NOT in Dishka
5. `LifecycleManager` — register prod hooks always, dev hooks under `if settings.debug:`
6. `dp.startup.register(lambda: lifecycle.startup(bot, settings))`
## Shutdown (CRITICAL)
- `finally` block: resilient loop — each step (`container.close()`, `webhook_runner.cleanup()`, `bot.session.close()`) in own try/except to ensure all run
- `LifecycleManager.shutdown()` runs hooks in LIFO order, catches errors per-hook
## Dev hooks
- Lazy import: `from call_bot.dev.hooks import ...` inside `if settings.debug:`
- Not loaded in production — zero overhead
## Non-Dishka components
- `create_dp()` is plain factory, NOT in Dishka (circular bootstrap)
- `BgManagerFactory` stays in `app["bg_factory"]`, NOT in Dishka (webhook is aiohttp)
