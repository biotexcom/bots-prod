# Phase 41: Providers Extraction to libs/

**Date:** 2026-03-19
**Source:** `docs/plans/2026-03-13-monorepo-libs-extraction.md`, Пункт 10 (Фаза C2)
**Goal:** Move `InfraProvider` and `ManagerProvider` from `call_bot/providers/` to `libs/providers/`. Consolidate shared infrastructure (Settings, Supabase, Bot, Redis) into libs. Update `main.py` container assembly.

---

## Current State

```
call_bot/providers/
├── __init__.py          # get_all_providers() — auto-discovery
├── infra.py             # APP: Settings, Supabase AsyncClient, Bot
├── manager.py           # REQUEST: ManagerRepository → AnyOf[6 protocols]
├── storage.py           # APP: RedisStorage (aiogram FSM, domain-specific key builder)
├── webhook.py           # APP: Redis client + WebhookResultStore
├── contact.py           # REQUEST: ContactRepository → AnyOf[5 protocols]
├── batch.py             # REQUEST: BatchService → BatchFetcher
├── import_.py           # REQUEST: ImportService → CsvImporter
├── unitalk.py           # APP: httpx.AsyncClient + UnitalkService
├── call_poller.py       # APP: CallPollerService
├── ocr.py               # APP: TextractService, GeminiService, OcrPipeline
└── dev_load.py          # APP: DevLoadService
```

**Problems:**
1. `InfraProvider` provides Settings, Supabase, Bot — all shared infrastructure that visa_bot will also need
2. `ManagerProvider` depends entirely on `libs.repositories` — already uses libs models/repos, provider belongs there too
3. `WebhookProvider` creates its own Redis client, but Redis is shared infrastructure (webhook store for call_bot, future visa_bot Redis usage)
4. `main.py` uses only `get_all_providers()` — no separation between shared and domain-specific

---

## Target State

```
libs/providers/
├── __init__.py          # get_libs_providers() → [InfraProvider, ManagerProvider]
├── infra.py             # APP: Settings, Supabase AsyncClient, Bot, Redis
└── manager.py           # REQUEST: ManagerRepository → AnyOf[6 protocols]

call_bot/providers/
├── __init__.py          # get_all_providers() — auto-discovery (fewer providers)
├── storage.py           # APP: RedisStorage (unchanged)
├── webhook.py           # APP: WebhookResultStore (injects Redis from libs)
├── contact.py           # REQUEST: unchanged
├── batch.py             # REQUEST: unchanged
├── import_.py           # REQUEST: unchanged
├── unitalk.py           # APP: unchanged
├── call_poller.py       # APP: unchanged
├── ocr.py               # APP: unchanged
└── dev_load.py          # APP: unchanged
```

**DI chain:** `libs InfraProvider` → Settings, Supabase, Bot, Redis → consumed by both libs ManagerProvider and all call_bot providers.

**Container assembly in main.py:**
```python
container = make_async_container(*get_libs_providers(), *get_all_providers())
```

---

## Tasks

### Task A: Create `libs/providers/` package

**A1. `libs/providers/__init__.py`**
Explicit list, no auto-discovery (only 2 providers — clear API contract):
```python
from dishka import Provider

from libs.providers.infra import InfraProvider
from libs.providers.manager import ManagerProvider


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots."""
    return [InfraProvider(), ManagerProvider()]
```

**A2. `libs/providers/infra.py`**
Move from `call_bot/providers/infra.py` + add Redis (from `call_bot/providers/webhook.py`):
```python
class InfraProvider(Provider):
    """APP scope: Settings, Supabase AsyncClient, Bot, Redis."""

    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        return get_settings()

    @provide(scope=Scope.APP)
    async def get_supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client
        await client.postgrest.aclose()

    @provide(scope=Scope.APP)
    def bot(self, settings: Settings) -> Bot:
        return Bot(
            token=settings.bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )

    @provide(scope=Scope.APP)
    async def redis(self, settings: Settings) -> AsyncIterable[Redis]:
        client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
        yield client
        await client.aclose()
```

**Why `decode_responses=True`:** Matches current WebhookProvider behavior. `WebhookResultStore` uses `hgetall()` which returns `dict[str, str]` with decode, `dict[bytes, bytes]` without. Both work (`json.loads` handles both), but str is cleaner. Future consumers also benefit from str responses.

**Why Redis in InfraProvider (not separate):** Redis is shared infrastructure like Supabase. One URL, one connection, one lifecycle. `StorageProvider` creates its own `RedisStorage` internally via `from_url()` — no type conflict.

**A3. `libs/providers/manager.py`**
Verbatim move from `call_bot/providers/manager.py` — all imports already point to `libs.repositories`:
```python
class ManagerProvider(Provider):
    """REQUEST scope: ManagerRepository exposed as concrete + protocols."""

    scope = Scope.REQUEST

    @provide
    def manager_repo(
        self,
        client: AsyncClient,
    ) -> AnyOf[
        ManagerRepository,
        ManagerAuthChecker,
        ManagerRoleReader,
        ManagerListReader,
        ManagerActiveWriter,
        ManagerBulkWriter,
        ManagerBulkDeleter,
    ]:
        return ManagerRepository(client)
```

### Task B: Update `call_bot/providers/`

**B1. Delete `call_bot/providers/infra.py`**
Moved to `libs/providers/infra.py`.

**B2. Delete `call_bot/providers/manager.py`**
Moved to `libs/providers/manager.py`.

**B3. Update `call_bot/providers/webhook.py`**
Remove `redis_client()` method — Redis now injected from libs InfraProvider. Remove `Settings` import (was used only for `redis_client()`):

Before:
```python
from libs.config import Settings

class WebhookProvider(Provider):
    @provide(scope=Scope.APP)
    async def redis_client(self, settings: Settings) -> AsyncIterable[Redis]:
        client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
        yield client
        await client.aclose()

    @provide(scope=Scope.APP)
    def result_store(self, redis: Redis) -> AnyOf[...]:
        return WebhookResultStore(redis)
```

After:
```python
# No Settings import — Redis comes from libs InfraProvider
class WebhookProvider(Provider):
    @provide(scope=Scope.APP)
    def result_store(self, redis: Redis) -> AnyOf[...]:
        return WebhookResultStore(redis)
```

**B4. `call_bot/providers/__init__.py` — no code change**
Auto-discovery scans `call_bot/providers/` directory. After deleting `infra.py` and `manager.py`, they won't be found. No edits to discovery logic.

### Task C: Update `main.py`

Add import, update container assembly:

```python
from libs.providers import get_libs_providers
from call_bot.providers import get_all_providers
# ...
container = make_async_container(*get_libs_providers(), *get_all_providers())
```

No other changes — `get_all_providers()` name stays (fewer providers discovered, but API identical).

### Task D: Update tests

**D1. `tests/providers/test_infra_provider.py`**
Update import: `call_bot.providers.infra` → `libs.providers.infra`. Add tests for new Redis and Bot provisions:
- `test_provides_redis_client` — resolves `Redis` type, is instance
- `test_provides_bot` — resolves `Bot` type, is instance
- Keep existing: `test_provides_settings`, `test_provides_supabase_client`, `test_settings_is_singleton`

**D2. `tests/providers/test_manager_provider.py`**
Update import: `call_bot.providers.manager` → `libs.providers.manager`. Test logic unchanged.

**D3. `tests/providers/test_providers.py`**
- Remove `InfraProvider` and `ManagerProvider` from `test_contains_expected_provider_types` expected set
- Remove their imports from `call_bot.providers.*`
- Update `test_returns_list` assertion: `len >= 5` → `len >= 7` (9 remaining providers)
- `TestProviderResolution` tests for Manager protocols need adjustment: they use `get_all_providers()` which no longer includes InfraProvider (Settings, Supabase needed for REQUEST-scope resolution). Fix: pass both `get_libs_providers()` + `get_all_providers()` to `make_async_container()`

**D4. New test: `tests/libs/providers/__init__.py`** (package init)

**D5. New test: `tests/libs/providers/test_libs_providers.py`**
Test `get_libs_providers()` returns correct provider types and count.

### Task E: Verify zero `libs → call_bot` violations

```bash
grep -r "from call_bot" libs/
```
Must return 0 results. The moved providers import only from `libs.*`, `supabase`, `aiogram`, `dishka`, `redis`.

### Task F: Update rules

**F1. `.claude/rules/dependency-injection.md`**
- Rule #6: Update InfraProvider description to mention `libs/providers/infra.py` (APP: Settings, Supabase, Bot, Redis)
- Add note about `get_libs_providers()` + `get_all_providers()` in main.py
- Note that ManagerProvider is now in `libs/providers/manager.py`

**F2. `.claude/rules/project-structure.md`**
- Add `libs/providers/` section with `__init__.py`, `infra.py`, `manager.py`
- Remove `infra.py` and `manager.py` from `call_bot/providers/` section
- Update `webhook.py` description (no longer creates Redis client)

---

## Dependency verification

After the move, all `libs/providers/` imports:

| File | Imports from |
|------|-------------|
| `libs/providers/__init__.py` | `dishka`, `libs.providers.infra`, `libs.providers.manager` |
| `libs/providers/infra.py` | `aiogram`, `dishka`, `libs.config`, `supabase`, `redis.asyncio` |
| `libs/providers/manager.py` | `dishka`, `libs.repositories.*`, `supabase` |

Zero imports from `call_bot/`. Dependency direction: `call_bot → libs → third-party`.

## Files changed summary

| Action | File | What |
|--------|------|------|
| Create | `libs/providers/__init__.py` | `get_libs_providers()` |
| Create | `libs/providers/infra.py` | InfraProvider (Settings+Supabase+Bot+Redis) |
| Create | `libs/providers/manager.py` | ManagerProvider (verbatim move) |
| Delete | `call_bot/providers/infra.py` | Moved to libs |
| Delete | `call_bot/providers/manager.py` | Moved to libs |
| Edit | `call_bot/providers/webhook.py` | Remove `redis_client()` and `Settings` import |
| Edit | `main.py` | Add `get_libs_providers`, update container assembly |
| Edit | `tests/providers/test_infra_provider.py` | Update imports, add Redis/Bot tests |
| Edit | `tests/providers/test_manager_provider.py` | Update imports |
| Edit | `tests/providers/test_providers.py` | Remove InfraProvider/ManagerProvider from set, fix resolution tests |
| Create | `tests/libs/providers/__init__.py` | Test package init |
| Create | `tests/libs/providers/test_libs_providers.py` | Test `get_libs_providers()` |

## Rules to update after implementation

| File | Change |
|------|--------|
| `.claude/rules/dependency-injection.md` | Rule #6: provider locations, `get_libs_providers()` note |
| `.claude/rules/project-structure.md` | Add `libs/providers/`, update `call_bot/providers/` |
| `.claude/rules/development-plan.md` | Mark Phase 41 done, set current to Phase 42 |
