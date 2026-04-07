# Phase 77a Design: Rewrite call_bot repositories to asyncpg

## Goal

Replace Supabase SDK with asyncpg in call_bot. Dev/test on local Postgres. visa_bot stays on Supabase untouched.

## Decisions

### Database access
- **asyncpg напрямую** — `pool.fetch/fetchrow/fetchval/execute` with `$1, $2` parameters
- No ORM (SQLAlchemy overkill for 3 repo files)
- No helper wrapper (asyncpg API is already DRY)
- `asyncpg.Pool` injected via Dishka at APP scope

### Manager table
- Move `public.managers` → `call_bot.managers` (new table in call_bot schema)
- Copy only trainee rows (not admins, not other roles)
- Move `libs/repositories/manager_repo.py` → `call_bot/repositories/manager_repo.py`
- Move manager protocols from `libs/repositories/protocols.py` → `call_bot/repositories/protocols.py`
- Move `libs/providers/manager.py` → `call_bot/providers/manager.py`
#### Schema (13 columns)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `bigint` | `GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | |
| `telegram_id` | `bigint` | `NOT NULL UNIQUE` | |
| `pseudonym` | `text` | `NOT NULL` | renamed from `name` |
| `real_name` | `text` | | OCR from passport |
| `email` | `text` | | Google Sheets email |
| `email_password` | `text` | | **new** — email password |
| `spreadsheet_id` | `text` | | Google Sheets report ID |
| `unitalk_login` | `text` | | **new** — Unitalk login |
| `unitalk_password` | `text` | | renamed from `password` |
| `sip_line` | `text` | | SIP line for calls |
| `role` | `text` | `NOT NULL DEFAULT 'trainee'` | |
| `is_active` | `boolean` | `NOT NULL DEFAULT true` | |
| `created_at` | `timestamptz` | `NOT NULL DEFAULT now()` | |
Grouping: identity → person → email block (email, email_password, spreadsheet_id) → unitalk block (login, password, sip_line) → meta (role, is_active, created_at)
#### Renames and new fields
- `name` → `pseudonym` — refactor all `manager.name` references across codebase
- `password` → `unitalk_password` — refactor all `manager.password` references
- Add `email_password` (nullable text) — new field, no existing references
- Add `unitalk_login` (nullable text) — new field, no existing references
#### Model (updated)
```python
class Manager(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: int
    telegram_id: int
    pseudonym: str
    real_name: str | None = None
    email: str | None = None
    email_password: str | None = None
    spreadsheet_id: str | None = None
    unitalk_login: str | None = None
    unitalk_password: str | None = None
    sip_line: str | None = None
    role: ManagerRole
    is_active: bool
    created_at: datetime
```

### RPC functions
- Stay in Postgres as SQL functions (all 5)
- Called via `pool.fetchval("SELECT call_bot.assign_batch($1,$2,$3)", ...)`
- No rewrite to Python — atomicity guaranteed, already tested

### Retry
- Remove `@stamina.retry` from all call_bot repositories
- Local Postgres (localhost or Docker on same host) — no network failures
- asyncpg Pool handles reconnection automatically

### Infrastructure
- **Prod**: Postgres 17 in Docker on AWS (Phase 77b, not this phase)
- **Dev**: Local Postgres, database `bots_dev` — manual testing, data persists between runs
- **Test**: Local Postgres, database `bots_test` — pytest, data wiped after each test
- `.env` (prod) → `DATABASE_URL=postgresql://bots:PASSWORD@postgres:5432/bots`
- `.env.test` (local) → `DATABASE_URL=...bots_dev` + `DATABASE_TEST_URL=...bots_test`
- Supabase `AsyncClient` stays in `InfraProvider` for visa_bot

### Migrations
- Keep `db/migrations/` structure as-is (plain SQL files by domain)
- Add `call_bot.managers` table creation migration
- `migrate.py` script deferred to Phase 77b

### Config
- Add `DATABASE_URL` to Settings (asyncpg connection string)
- Keep `SUPABASE_URL` + `SUPABASE_KEY` for visa_bot
- **`.env`** (prod, server) → `DATABASE_URL=postgresql://bots:PASSWORD@postgres:5432/bots` + `POSTGRES_PASSWORD`
- **`.env.test`** (local) → `DATABASE_URL=postgresql://ruslan@localhost:5432/bots_dev` (dev bot) + `DATABASE_TEST_URL=postgresql://ruslan@localhost:5432/bots_test` (pytest)
- `conftest.py` reads `DATABASE_TEST_URL` for test pool

## Scope

### In scope (Phase 77a)
- `libs/config.py` — add `DATABASE_URL`
- `libs/providers/infra.py` — add `asyncpg.create_pool()`, keep Supabase client
- `call_bot/repositories/contact_repo.py` — rewrite to asyncpg
- `call_bot/repositories/contact_phone_repo.py` — rewrite to asyncpg
- `call_bot/repositories/manager_repo.py` — move from libs + rewrite to asyncpg
- `call_bot/repositories/protocols.py` — add manager protocols
- `call_bot/providers/contact.py` — Pool instead of AsyncClient
- `call_bot/providers/contact_phone.py` — Pool instead of AsyncClient
- `call_bot/providers/manager.py` — move from libs, Pool instead of AsyncClient
- Migration SQL: `call_bot.managers` table
- Tests: asyncpg Pool fixture for call_bot
- Remove `@stamina.retry` from call_bot repos
- Rules update: `database.md`, `dependency-injection.md`, `project-structure.md`

### Out of scope
- visa_bot repos/providers (stays on Supabase)
- Docker Postgres setup (Phase 77b)
- `migrate.py` script (Phase 77b)
- Data migration from Supabase prod (Phase 77b)
- Backups (Phase 77c)
- Removing `supabase` from pyproject.toml (after visa_bot migrates)

## Files changed (estimated)

| File | Change |
|------|--------|
| `libs/config.py` | Add `database_url: str` field |
| `libs/providers/infra.py` | Add `asyncpg.Pool` provider alongside Supabase client |
| `call_bot/repositories/contact_repo.py` | Rewrite ~10 methods from Supabase to asyncpg |
| `call_bot/repositories/contact_phone_repo.py` | Rewrite ~5 methods from Supabase to asyncpg |
| `call_bot/repositories/manager_repo.py` | Move from libs + rewrite to asyncpg |
| `call_bot/repositories/protocols.py` | Add manager protocols (moved from libs) |
| `libs/repositories/protocols.py` | Remove manager protocols (keep visa_bot ones if any) |
| `libs/repositories/manager_repo.py` | Delete (moved to call_bot) |
| `libs/providers/manager.py` | Delete (moved to call_bot) |
| `libs/providers/__init__.py` | Remove ManagerProvider from libs providers list |
| `call_bot/providers/contact.py` | AsyncClient → Pool |
| `call_bot/providers/contact_phone.py` | AsyncClient → Pool |
| `call_bot/providers/manager.py` | Create (moved from libs) |
| `call_bot/providers/__init__.py` | Auto-discovery picks up new manager provider |
| `db/migrations/call_bot/managers_table.sql` | CREATE TABLE call_bot.managers |
| `tests/conftest.py` | Add asyncpg Pool fixture |
| `tests/call_bot/repositories/` | Rewrite to use asyncpg pool |
| `.claude/rules/database.md` | asyncpg patterns |
| `.claude/rules/dependency-injection.md` | Pool + AsyncClient coexistence |
| `.claude/rules/project-structure.md` | Manager move |
| `docs/call/system/database.md` | New: DB architecture, environments, asyncpg, schemas, tables |
