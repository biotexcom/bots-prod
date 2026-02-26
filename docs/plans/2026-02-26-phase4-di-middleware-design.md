# Phase 4 Design: DI + Middleware

## Goal
Create Dishka DI providers and aiogram middleware — the wiring layer between infrastructure and business logic.

## 1. Dishka Providers

### InfraProvider (APP scope)
- `Settings` — via `get_settings()`
- `AsyncClient` (Supabase) — `acreate_client()` with `yield`, `aclose()` on shutdown

```python
class InfraProvider(Provider):
    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        return get_settings()

    @provide(scope=Scope.APP)
    async def get_supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client
        await client.aclose()
```

### ServiceProvider (REQUEST scope)
- `ContactRepository` exposed as `ContactReader` + `ContactWriter` via `AnyOf`
- `BatchService`, `CallResultService`, `ImportService` — declarative `provide()`

```python
class ServiceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def get_contact_repo(
        self, client: AsyncClient,
    ) -> AnyOf[ContactRepository, ContactReader, ContactWriter]:
        return ContactRepository(client)

    batch_service = provide(BatchService)
    call_result_service = provide(CallResultService)
    import_service = provide(ImportService)
```

### Container assembly
```python
container = make_async_container(InfraProvider(), ServiceProvider(), AiogramProvider())
setup_dishka(container, dp, auto_inject=True)
```

## 2. Middleware

### Order (first = outermost)

| # | Middleware | Level | Purpose |
|---|-----------|-------|---------|
| 1 | `TelegramErrorMiddleware` | `dp.update.outer_middleware` | Catch Telegram API errors globally |
| 2 | `LoggingContextMiddleware` | `dp.update.outer_middleware` | Bind user_id + update_type to structlog |
| 3 | `ChatActionMiddleware` (built-in aiogram) | `dp.message.middleware` | "typing..." on flagged handlers |

### TelegramErrorMiddleware
- `TelegramRetryAfter` → warning log → `asyncio.sleep(retry_after)` → 1 retry → if again: error log, re-raise
- `TelegramBadRequest "message is not modified"` → debug log, swallow
- `TelegramForbiddenError` → warning log, swallow

### LoggingContextMiddleware
- `clear_contextvars()` at start (remove leftover from previous update)
- `bind_contextvars(user_id=..., update_type=...)` — extracted from `Update`
- `clear_contextvars()` in `finally`
- `Update.event_type` property exists in aiogram (cached, returns str)

### ChatActionMiddleware
- Use `aiogram.utils.chat_action.ChatActionMiddleware` directly — no custom code

## 3. structlog Configuration

New file `call_bot/logging_config.py` with `setup_logging(json_logs: bool)`:
- `merge_contextvars` MUST be first processor
- `JSONRenderer` when `json_logs=True` (production)
- `ConsoleRenderer` when `json_logs=False` (development)
- `ExceptionRenderer()` (not deprecated `format_exc_info`)
- Suppress noisy loggers: `httpx`, `aiogram.event`, `hpack` → WARNING

## 4. Files to Create

```
call_bot/
├── logging_config.py           # setup_logging()
├── providers/
│   ├── __init__.py
│   ├── infra_provider.py       # APP scope: Settings, AsyncClient
│   └── service_provider.py     # REQUEST scope: repo + services (AnyOf)
├── middlewares/
│   ├── __init__.py
│   ├── error_handler.py        # TelegramErrorMiddleware
│   └── logging_context.py      # LoggingContextMiddleware
```

## 5. Decisions Made
- **Built-in ChatActionMiddleware** — no custom code, aiogram's version does exactly what we need
- **1 retry for TelegramRetryAfter** — with warning/error logging; rate limit unlikely in MVP but cheap to handle
- **Minimal log context** — `user_id` + `update_type` only; no PII (username/phone)
- **2 providers** — InfraProvider + ServiceProvider as per architecture plan
- **AnyOf for protocol binding** — cleanest Dishka pattern for one class → multiple interfaces
