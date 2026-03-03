# Phase 17: Infrastructure — RedisStorage + Config + DB Migration

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Prepare infrastructure for Unitalk integration — persistent FSM storage (Redis), Unitalk config fields, and `sip_line` column on managers.

**Architecture:** Replace `MemoryStorage` with `RedisStorage.from_url()` for persistent FSM state across restarts. Add Unitalk-related settings to `config.py`. Add `sip_line text` column to `managers` table (both prod and test DBs). No new services or features — just infrastructure groundwork.

**Tech Stack:** aiogram `RedisStorage`, `redis` package (via `redis.asyncio`), Supabase (ALTER TABLE), pydantic-settings.

---

### Task 1: Add `redis` dependency

**Files:**
- Modify: `pyproject.toml:6-17`

**Step 1: Add redis to dependencies**

```toml
dependencies = [
    "aiogram>=3.25.0",
    "aiogram-dialog>=2.5.0",
    "dishka>=1.8.0",
    "pydantic>=2.12.5",
    "phonenumbers>=8.13.0",
    "pydantic-settings>=2.13.1",
    "redis>=5.0.0",
    "stamina>=25.2.0",
    "structlog>=25.5.0",
    "supabase>=2.28.0",
    "cachetools>=5.5.2",
]
```

**Step 2: Install**

Run: `uv sync`
Expected: redis package installed

**Step 3: Verify import**

Run: `python -c "from aiogram.fsm.storage.redis import RedisStorage; print('OK')"`
Expected: `OK`

**Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "feat(phase17): add redis dependency for FSM storage"
```

---

### Task 2: Add Unitalk config fields + redis_url

**Files:**
- Modify: `call_bot/config.py:14-30`
- Modify: `.env`
- Modify: `.env.test`
- Test: `tests/test_config.py`

**Step 1: Write failing tests for new config fields**

Add to `tests/test_config.py`:

```python
def test_redis_url_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
    _env_vars(monkeypatch)
    monkeypatch.delenv("REDIS_URL", raising=False)
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.redis_url == "redis://localhost:6379/0"

def test_redis_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
    _env_vars(monkeypatch, REDIS_URL="redis://myhost:6380/1")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.redis_url == "redis://myhost:6380/1"

def test_unitalk_fields_required(self, monkeypatch: pytest.MonkeyPatch) -> None:
    _env_vars(
        monkeypatch,
        UNITALK_API_TOKEN="tok",
        UNITALK_WEBHOOK_SECRET="sec",
    )
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.unitalk_api_url == "https://api.unitalk.cloud/api"
    assert s.unitalk_api_token == "tok"
    assert s.unitalk_webhook_secret == "sec"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_config.py -v -k "redis or unitalk"`
Expected: FAIL — fields don't exist yet

**Step 3: Add fields to Settings**

In `call_bot/config.py`, add to `Settings`:

```python
redis_url: str = "redis://localhost:6379/0"
unitalk_api_url: str = "https://api.unitalk.cloud/api"
unitalk_api_token: str = ""
unitalk_webhook_secret: str = ""
```

Note: `unitalk_api_token` and `unitalk_webhook_secret` default to `""` (empty) so existing tests/envs without Unitalk don't break. Phase 18 will validate non-empty at service level.

**Step 4: Add to .env files**

Append to `.env`:
```
REDIS_URL=redis://localhost:6379/0
UNITALK_API_URL=https://api.unitalk.cloud/api
UNITALK_API_TOKEN=
UNITALK_WEBHOOK_SECRET=
```

Append to `.env.test`:
```
REDIS_URL=redis://localhost:6379/1
UNITALK_API_TOKEN=test-unitalk-token
UNITALK_WEBHOOK_SECRET=test-webhook-secret
```

Note: test uses Redis DB 1 to avoid conflicts with dev DB 0.

**Step 5: Run tests to verify they pass**

Run: `pytest tests/test_config.py -v`
Expected: ALL PASS

**Step 6: Commit**

```bash
git add call_bot/config.py .env .env.test tests/test_config.py
git commit -m "feat(phase17): add redis_url and unitalk config fields"
```

---

### Task 3: Switch MemoryStorage → RedisStorage

**Files:**
- Modify: `main.py:9,44-45`
- Test: `tests/test_main.py`

**Step 1: Update test — RedisStorage instead of MemoryStorage**

In `tests/test_main.py`, replace `test_has_memory_storage`:

```python
def test_has_redis_storage(self) -> None:
    from aiogram.fsm.storage.redis import RedisStorage

    from main import create_dp

    dp = create_dp()
    assert isinstance(dp.storage, RedisStorage)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_main.py::TestCreateDispatcher::test_has_redis_storage -v`
Expected: FAIL — still MemoryStorage

**Step 3: Update main.py**

Replace in `main.py`:

```python
# OLD:
from aiogram.fsm.storage.memory import MemoryStorage

# NEW:
from aiogram.fsm.storage.redis import RedisStorage
```

Replace in `create_dp()`:

```python
# OLD:
def create_dp() -> Dispatcher:
    """Build Dispatcher with middleware, routers, and dialog setup."""
    dp = Dispatcher(
        storage=MemoryStorage(),
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )

# NEW:
def create_dp(storage: RedisStorage | None = None) -> Dispatcher:
    """Build Dispatcher with middleware, routers, and dialog setup."""
    if storage is None:
        storage = RedisStorage.from_url(get_settings().redis_url)
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
```

Why `storage` param: allows tests to inject mock/memory storage when Redis isn't available. Production calls `create_dp()` without args.

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_main.py -v`
Expected: ALL PASS (needs local Redis running or mock)

Important: if local Redis isn't available during test, `RedisStorage.from_url()` won't fail on construction — only on actual operations. The `test_has_redis_storage` test just checks `isinstance`, so it passes without a running Redis.

**Step 5: Commit**

```bash
git add main.py tests/test_main.py
git commit -m "feat(phase17): switch MemoryStorage to RedisStorage"
```

---

### Task 4: Add `sip_line` to Manager model

**Files:**
- Modify: `call_bot/models/manager.py:20-24`
- Test: `tests/models/test_manager.py`

**Step 1: Write failing test for sip_line field**

Add to `tests/models/test_manager.py`:

```python
def test_sip_line_defaults_to_none(self) -> None:
    m = Manager(
        id=1,
        telegram_id=123,
        name="Test",
        role=ManagerRole.MANAGER,
        is_active=True,
        created_at=datetime.now(tz=UTC),
    )
    assert m.sip_line is None

def test_sip_line_set(self) -> None:
    m = Manager(
        id=1,
        telegram_id=123,
        name="Test",
        role=ManagerRole.MANAGER,
        is_active=True,
        created_at=datetime.now(tz=UTC),
        sip_line="10001",
    )
    assert m.sip_line == "10001"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/models/test_manager.py -v -k "sip_line"`
Expected: FAIL — field doesn't exist

**Step 3: Add sip_line field to Manager**

In `call_bot/models/manager.py`:

```python
class Manager(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    name: str
    real_name: str | None = None
    role: ManagerRole
    is_active: bool
    sip_line: str | None = None
    created_at: datetime
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/models/test_manager.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add call_bot/models/manager.py tests/models/test_manager.py
git commit -m "feat(phase17): add sip_line field to Manager model"
```

---

### Task 5: DB migration — add sip_line column (prod + test)

**Files:**
- No code files — SQL executed directly on both databases

**Step 1: Run migration on PROD Supabase**

Open Supabase dashboard for **prod** (`fwpjgiqcytjurpjjhdzx`) → SQL Editor:

```sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text;
```

Verify:
```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'managers' AND column_name = 'sip_line';
```

Expected: `sip_line | text | YES`

**Step 2: Run migration on TEST Supabase**

Open Supabase dashboard for **test** (`plpqbgemyfpusdkcttjp`) → SQL Editor:

```sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text;
```

Verify same query as above.

**Step 3: Update create_test_manager helper**

In `tests/conftest.py`, add `sip_line` param to `create_test_manager()`:

```python
async def create_test_manager(
    supabase: AsyncClient,
    *,
    telegram_id: int = 111222333,
    name: str = "Test Manager",
    real_name: str | None = None,
    role: str = "manager",
    is_active: bool = True,
    sip_line: str | None = None,
) -> Manager:
    """Create a test manager in public.managers."""
    data: dict[str, Any] = {
        "telegram_id": telegram_id,
        "name": name,
        "role": role,
        "is_active": is_active,
    }
    if real_name is not None:
        data["real_name"] = real_name
    if sip_line is not None:
        data["sip_line"] = sip_line
    response = await supabase.table("managers").insert(data).execute()
    return Manager.model_validate(response.data[0])
```

**Step 4: Write integration test for sip_line in DB**

Add to `tests/repositories/test_manager_repo.py`:

```python
@pytest.mark.asyncio
async def test_get_manager_with_sip_line(
    self, supabase: AsyncClient, cleanup_db: None
) -> None:
    manager = await create_test_manager(
        supabase, telegram_id=555, sip_line="10001"
    )
    repo = ManagerRepository(supabase)
    result = await repo.get_by_telegram_id(555)
    assert result is not None
    assert result.sip_line == "10001"

@pytest.mark.asyncio
async def test_get_manager_without_sip_line(
    self, supabase: AsyncClient, cleanup_db: None
) -> None:
    await create_test_manager(supabase, telegram_id=556)
    repo = ManagerRepository(supabase)
    result = await repo.get_by_telegram_id(556)
    assert result is not None
    assert result.sip_line is None
```

**Step 5: Run repo tests**

Run: `pytest tests/repositories/test_manager_repo.py -v -k "sip_line"`
Expected: ALL PASS

**Step 6: Commit**

```bash
git add tests/conftest.py tests/repositories/test_manager_repo.py
git commit -m "feat(phase17): DB migration sip_line + test helpers"
```

---

### Task 6: Verify all existing tests pass with new changes

**Files:** none (verification only)

**Step 1: Run full test suite**

Run: `pytest tests/ -v --tb=short`
Expected: ALL PASS

If any tests reference `MemoryStorage` explicitly (like `test_has_memory_storage`), they should have been updated in Task 3. Check for leftover references:

Run: `grep -r "MemoryStorage" tests/`
Expected: no matches

**Step 2: Run ruff + mypy**

Run: `ruff check . && mypy .`
Expected: no errors

---

### Task 7: Update rules files

**Files:**
- Modify: `.claude/rules/architecture.md` — add Redis to Project Structure
- Modify: `.claude/rules/handlers.md` — note FSM storage is Redis

**Step 1: Update architecture.md**

In Project Structure section, update `main.py` comment:

```
main.py                          # Entry point: create_dp(RedisStorage), main() — uses 3 discovery functions
```

Add to `call_bot/config.py` description:

```
  config.py                      # Settings(BaseSettings) + get_settings() — includes redis_url, unitalk_* fields
```

**Step 2: Update handlers.md**

Update rule 8:

```
8. **FSM storage = Redis** — `RedisStorage.from_url(settings.redis_url)` in `create_dp()`. State persists across restarts. aiogram-dialog manages dialog state internally; FSM for non-dialog flows stored in Redis
```

**Step 3: Commit**

```bash
git add .claude/rules/architecture.md .claude/rules/handlers.md
git commit -m "docs(phase17): update rules for Redis storage and unitalk config"
```

---

## Summary of changes

| File | Change |
|---|---|
| `pyproject.toml` | Add `redis>=5.0.0` dependency |
| `call_bot/config.py` | Add `redis_url`, `unitalk_api_url`, `unitalk_api_token`, `unitalk_webhook_secret` |
| `.env` | Add `REDIS_URL`, `UNITALK_*` vars |
| `.env.test` | Add `REDIS_URL` (DB 1), `UNITALK_*` test values |
| `main.py` | `MemoryStorage()` → `RedisStorage.from_url(settings.redis_url)` |
| `call_bot/models/manager.py` | Add `sip_line: str \| None = None` |
| `tests/test_config.py` | Tests for new config fields |
| `tests/test_main.py` | Test RedisStorage instead of MemoryStorage |
| `tests/models/test_manager.py` | Tests for sip_line field |
| `tests/conftest.py` | `create_test_manager()` gets `sip_line` param |
| `tests/repositories/test_manager_repo.py` | Integration tests for sip_line in DB |
| `.claude/rules/architecture.md` | Redis in Project Structure |
| `.claude/rules/handlers.md` | FSM storage = Redis note |
| **DB (prod)** | `ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text` |
| **DB (test)** | Same migration |

## Pre-requisites

- **Redis running locally** — `docker run -d --name redis -p 6379:6379 redis:7-alpine` or system Redis
- **Supabase access** to both prod and test dashboards for SQL migration

## Post-plan cycle

After all tasks complete: `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`
