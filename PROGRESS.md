# Progress

## Phase: Test Quality Skill & Command

**Date:** 2026-02-26

**Goal:** Create a skill and slash command for checking test suite quality via property-based testing (hypothesis) and mutation testing (mutmut).

### Created Files

| File | Purpose |
|------|---------|
| `~/.claude/skills/test-quality/SKILL.md` | Main skill reference (224 lines). Covers: hypothesis strategies (`st.builds`, `@st.composite`), property types (roundtrip, idempotence, invariants, boundary), async+hypothesis pattern, settings profiles (dev/ci), mutmut configuration, CLI usage, interpreting results (killed/survived/timeout), targeting only `services/` for mutations, analyzing survived mutants workflow |
| `~/.claude/skills/test-quality/references/examples.md` | Code examples (154 lines). Contains: central `tests/strategies.py` with Contact/CallResult strategies, hypothesis test for service validation, roundtrip serialize/deserialize test, mutmut `pyproject.toml` config, step-by-step survived mutant analysis with fix (mutant 42: `==`→`!=`, mutant 57: `>`→`>=` boundary) |
| `.claude/commands/test-quality.md` | Slash command `/test-quality` (71 lines). Steps: 1) write hypothesis property-based tests with central strategies file, 2) run mutmut mutation testing targeting services, 3) analyze survived mutants and write missing tests, 4) iterate until score >= 80%. Includes report template |

### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `"hypothesis>=6.130.0"` and `"mutmut>=3.2.0"` to `[dependency-groups.dev]` |

### How It Works

1. User runs `/test-quality` with optional scope argument (file/directory)
2. Command reads the skill from `~/.claude/skills/test-quality/SKILL.md`
3. For hypothesis: checks/creates `tests/strategies.py`, writes property-based tests for services in scope, runs `pytest -k hypothesis`
4. For mutmut: runs `mutmut run --paths-to-mutate <service>`, analyzes survived mutants via `mutmut show <id>`, writes tests to kill survivors
5. Iterates until mutation score >= 80%, produces summary report

## Phase 1: Infrastructure
**Date:** 2026-02-26
**Goal:** Create foundational infrastructure — config, exceptions, constants, SQL migration, test setup. First code in the project.
### Created Files

| File | Purpose |
|------|---------|
| `.env.example` | Template with 5 env vars: `BOT_TOKEN`, `SUPABASE_URL`, `SUPABASE_KEY`, `ADMIN_IDS` (JSON list), `MANAGER_IDS` (JSON list) |
| `call_bot/__init__.py` | Empty package init for main `call_bot` package |
| `call_bot/common/__init__.py` | Empty package init for `common` subpackage |
| `call_bot/common/constants.py` | `BATCH_SIZE: Final[int] = 10` — number of contacts per manager batch |
| `call_bot/config.py` | `Settings(BaseSettings)` — frozen Pydantic Settings, reads from env vars. Fields: `bot_token`, `supabase_url`, `supabase_key`, `admin_ids: list[int]`, `manager_ids: list[int]`. Uses `SettingsConfigDict(frozen=True)` |
| `call_bot/errors.py` | Exception hierarchy: `CallBotError(Exception)` base with `message` attr → `ContactNotFoundError` (stores `contact_id`), `BatchExhaustedError` (no args, fixed message), `ImportValidationError` (stores `row: int|None`, `details: dict[str, Any]`) |
| `db/migrations/001_initial.sql` | Contacts table: `bigint` PK, `text` fields, `timestamptz` timestamps, CHECK constraints for field lengths, unique index on `phone`, `update_updated_at_column()` trigger |
| `docs/plans/2026-02-26-phase1-infrastructure.md` | Implementation plan with TDD steps for all 5 tasks |
| `tests/__init__.py` | Empty package init |
| `tests/conftest.py` | Autouse fixture `_disable_retries()` — `stamina.set_testing(True)` to disable retries in all tests |
| `tests/strategies.py` | Central Hypothesis strategies: `error_messages`, `contact_ids`, `row_numbers`, `error_details` |
| `tests/test_constants.py` | 2 tests: BATCH_SIZE value and type |
| `tests/test_config.py` | 3 tests: loads from env vars, frozen immutability, missing required field raises ValidationError |
| `tests/test_errors.py` | 12 tests: hierarchy (4), attributes (4), catchability (2), defaults (2) |
| `tests/test_errors_hypothesis.py` | 7 property-based tests: message roundtrip, contact_id preservation, ImportValidationError attributes, defaults |
### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Replaced weak mypy config with `strict = true`. Added `[tool.pytest.ini_options]` with `asyncio_mode = "strict"` and `testpaths = ["tests"]`. Added `[tool.mutmut]` section |
### How It Works
1. `Settings` loads config from environment variables at startup (no `.env` file reading — user fills `.env` manually)
2. All bot errors inherit from `CallBotError` — handlers catch by base class, router error handlers catch specific subclasses
3. `BATCH_SIZE = 10` used by future `BatchService` to determine contacts per manager
4. `001_initial.sql` creates the `contacts` table with auto-incrementing `bigint` PK, unique phone index for dedup, and auto-updating `updated_at` trigger
### Known Issues
- **mutmut v3 crashes** on this environment (flatpak symlink `FileNotFoundError`). Not a code issue — environment-specific. Will retry in Phase 3 when services have business logic worth mutating
- **PyCharm diagnostics timeout** — IDE MCP server not responding. Ruff + mypy provide sufficient coverage

## Phase 2 Prep: Database Infrastructure + Mock Server
**Date:** 2026-02-26
**Goal:** Set up `call_bot` Postgres schema in both Supabase projects, test DB infrastructure, port mock_server from koki-bot.
### Created Files

| File | Purpose |
|------|---------|
| `.env` | Prod Supabase keys: `SUPABASE_URL=fwpjgiqcytjurpjjhdzx`, `SUPABASE_KEY`, `ADMIN_IDS`, `MANAGER_IDS`. Gitignored |
| `.env.test` | Test Supabase keys: `ENV=test`, `SUPABASE_URL=plpqbgemyfpusdkcttjp`, `SUPABASE_KEY`. Gitignored |
| `tests/test_db_smoke.py` | 3 async tests: `test_can_connect_to_test_db`, `test_create_and_read_contact`, `test_cleanup_works`. Uses `call_bot` schema via real test Supabase |
| `tests/mock_server/` (12 files) | Ported from koki-bot. `MockTelegramBot` — full-lifecycle mock: creates `FakeTelegramServer` (aiohttp), patches `Bot.session`, runs `Dispatcher.feed_update`. `MockBot` — low-level mock for direct API testing. `ChatState` — tracks messages, forum topics, pins. `UpdateBuilder` — creates Telegram Update objects. `RequestTracker` — records API calls. `methods/` — handlers for 19 Telegram API methods |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/common/constants.py` | Added `DB_SCHEMA: Final[str] = "call_bot"` — all queries use `supabase.schema(DB_SCHEMA)` |
| `call_bot/config.py` | Added `IS_TEST_MODE`, `_ENV_FILE` (auto-detects `.env.test` vs `.env`), `get_settings()` with `@lru_cache`. `SettingsConfigDict` now has `env_file`, `case_sensitive=False`, `extra="ignore"` |
| `db/migrations/001_initial.sql` | Rewritten: `CREATE SCHEMA call_bot`, `GRANT USAGE`, all objects prefixed `call_bot.`, `BEGIN/COMMIT` for atomicity, `GRANT ALL` + `ALTER DEFAULT PRIVILEGES` |
| `.gitignore` | Added `.env.test` (user request: not tracked in git) |
| `.env.example` | Added `ENV=` field |
| `pyproject.toml` | Added `python-dotenv>=1.1.0` to dev deps |
| `tests/conftest.py` | Full rewrite: `load_dotenv(.env.test)` before imports, `settings()` with `cache_clear()`, `supabase()` async fixture via `acreate_client`, `cleanup_db()` yield fixture, `create_test_contact()` helper |
| `tests/test_config.py` | Added `test_get_settings_returns_same_instance`, `test_loads_from_env_file`. Existing tests use `_env_file=None` to avoid `.env.test` fallback |
| `tests/strategies.py` | Fixed `categories=("L",)` tuple → `["L"]` list for mypy |
### How It Works
1. `config.py` checks `ENV=test` env var → selects `.env.test` or `.env` for settings
2. `tests/conftest.py` loads `.env.test` at module level BEFORE importing `call_bot` — ensures `IS_TEST_MODE=True`
3. `get_settings()` cached singleton — `cache_clear()` in tests for isolation
4. DB tests connect to real test Supabase (`plpqbgemyfpusdkcttjp`) using `call_bot` schema
5. Migration applied via Supabase Management API to both prod and test projects
6. `call_bot` schema exposed in PostgREST config on both projects
### Database Changes
- **Schema `call_bot`** created on both Supabase projects
- **PostgREST config** updated: `db_schema` and `db_extra_search_path` include `call_bot`
- **Test project:** `plpqbgemyfpusdkcttjp` — `public, meeting, leads, kok, call_bot`
- **Prod project:** `fwpjgiqcytjurpjjhdzx` — `public, meeting, leads, kok, call_bot`
