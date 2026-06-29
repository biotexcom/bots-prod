# Phase 31 Design: Lifecycle Hooks + main.py Refactor

## Goal
Extract startup/shutdown logic from `main.py` closures into lifecycle hooks. Separate prod/dev hooks. Fix `bot.session.close()` leak, logging order, Redis key isolation.

## Design Decisions
1. **`setup_logging()` before `get_settings()`** — read `os.getenv("DEBUG")` directly for `json_logs` flag, then parse full settings after. Config parse errors go through structlog.
2. **Hook signature: `on_startup(bot, settings)` / `on_shutdown(bot, settings)`** — uniform interface, hooks ignore unused params. Simple, predictable.
3. **`DevSeedHook(container, seeds)`** — hook calls `container.get(DevLoadService)` lazily in `on_startup`. Part of composition root logic.
4. **`LifecycleHook` as base class** (not Protocol) — default no-op methods let hooks override only what they need. Hooks carry state (e.g. `MenuMessageHook._msg_id`), so classes are appropriate.

## Components

### A. `call_bot/lifecycle.py` (~30 lines)
- `LifecycleHook`: base class with async no-op `on_startup(bot, settings)` and `on_shutdown(bot, settings)`
- `LifecycleManager`: `register(hook)`, `startup(bot, settings)` runs in order, `shutdown(bot, settings)` runs in **reversed** order (LIFO)
- No dependencies on features — reusable

### B. `call_bot/prod/hooks.py`
- `BotInfoHook` — `on_startup`: calls `setup_bot_info(bot)`
- `MenuMessageHook` — `on_startup`: calls `provide_menu(bot)`, stores `_msg_id`. `on_shutdown`: deletes menu message with `suppress(TelegramAPIError)`

### C. `call_bot/dev/hooks.py`
- `DevRedisHook(storage)` — `on_startup`/`on_shutdown`: `flushdb()`
- `DevSeedHook(container, seeds)` — `on_startup`: `container.get(DevLoadService)` then `seed_managers()`. `on_shutdown`: `cleanup()`
- `NgrokHook(port, auth_token, domain)` — `on_startup`: `start_tunnel()`. `on_shutdown`: `stop_tunnel()`
- Dev hooks only imported under `if settings.debug:` in main.py

### D. `call_bot/config.py` simplification
- Remove `IS_TEST_MODE` and `_ENV_FILE` module-level variables
- `get_settings()`: `if os.getenv("ENV") == "test"` -> `Settings(_env_file=BASE_DIR / ".env.test")`, else `Settings()`

### E. `call_bot/providers/storage.py`
- Add `with_bot_id=True` to `DefaultKeyBuilder` — Redis key namespace per bot

### F. `main.py` rewrite
- `setup_logging(json_logs=not os.getenv("DEBUG"))` BEFORE `get_settings()`
- Remove `_on_startup`/`_on_shutdown` closures, `nonlocal`, `bootstrap` variable
- Create `LifecycleManager`, register prod hooks always, dev hooks under `if settings.debug:`
- Register `manager.startup`/`manager.shutdown` with `dp.startup`/`dp.shutdown`
- `finally` block: `container.close()` + `webhook_runner.cleanup()` + `bot.session.close()`

### G. Tests
- Unit: `LifecycleManager` — startup order, shutdown reversed, empty manager
- Unit: `MenuMessageHook` — stores msg_id, deletes on shutdown, handles None
- Unit: `DevRedisHook` — flushdb on startup and shutdown
- Unit: `DevSeedHook` — seed on startup, cleanup on shutdown
- Integration: update `test_main.py` if imports changed
