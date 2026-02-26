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
