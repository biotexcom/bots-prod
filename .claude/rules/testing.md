# Testing (pytest-asyncio)
## CRITICAL
1. **pytest-asyncio auto mode + xdist parallel** — `asyncio_mode = "auto"`, `addopts = "-n auto --dist worksteal"`, `import_mode = "importlib"`. No `@pytest.mark.asyncio` decorators needed. **DB tests:** every xdist worker gets its OWN Postgres, cloned from a per-session migrated template (`tests/conftest.py::worker_db_url`) → DB tests run fully parallel and race-free; NO `xdist_group` markers, `TRUNCATE … RESTART IDENTITY` between tests. Needs the dedicated test-PG container — `docker compose -f deployment/dev/compose.test.yaml up -d` once; see `dev-setup.md` «Test database». **Run (SINGLE SOURCE — the project's test command lives only here; never duplicate it into `CLAUDE.md`/skills/other rules):** `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ tests/tooling/` (~15s); full `pytest tests/` for cross-cutting changes.
2. **Dishka test container** — `TestProvider` overrides real providers with in-memory / mock implementations.
3. **`stamina.set_testing(active=True)`** — autouse fixture in root conftest; disables retries globally.
4. **Testing pyramid** — unit for services / workers, integration for handlers / repos, E2E for multi-step flows.
## HIGH
5. **Mock at service boundary** — mock the injected dependency (repo / client), not deep internals.
6. **Factory fixtures** — `make_contact()`, `make_call_result()` callables; sequential IDs; avoid raw dict construction.
7. **One concept per test** — if test name contains "and", split it; AAA structure.
8. **`@pytest_asyncio.fixture`** — never `@pytest.fixture` for async fixtures; `loop_scope >= scope`.
9. **MockTelegramBot for handler tests** — `FakeTelegramServer` + `UpdateBuilder` + `ChatState`; never mock Telegram API directly. Run `/mock-sync` after aiogram upgrades.
10. **MockHolder + TestProvider for handler DI** — `MockHolder` holds all `AsyncMock` deps; `TestProvider(Provider)` wraps it for Dishka.
11. **Real DB for repo tests** — local Postgres from `.env.test`; `cleanup_pg` fixture deletes in FK order before/after.
12. **Scenario tests** — `ScenarioProvider` with real services + real repos + mocked external APIs.
## MEDIUM
13. **Parametrize edge cases** — `@pytest.mark.parametrize` for validation boundaries, error conditions.
14. **No sleep in tests** — use `asyncio.wait_for()` or direct `await`; sleeping makes tests slow and flaky.
15. **conftest layering** — root (shared infra) → `apps/call_bot/` or `libs/` conftest → per-dir conftest (repos: `_with_clean_db` autouse).
16. **freezegun for time** — `frozen_now` fixture patches the clock where it's used (e.g. `patch("<module>.business_today")`); never `time.sleep()` or real clock. Business code MUST use the shared clock in `libs/core/`: `now_tashkent()` / `now_kyiv()` (tz-aware `datetime`) and `business_today()` (today's `date` in Tashkent) — all from `libs/core/timezone.py` (the single clock module); NEVER `datetime.now()` / `date.today()` / inline `ZoneInfo` directly (correct TZ + `frozen_now` testability). See `.claude/rules/timezone.md`.
17. **Test directory mirrors source** — `tests/apps/call_bot/` for `apps/call_bot/`, `tests/libs/` for `libs/`. Shared infra at root: `conftest.py`, `strategies.py`, `mock_server/`.
## Mock parity — MANDATORY
Any change that makes production call a Telegram API method, or register a handler for an update type, NOT yet supported by `tests/mock_server/` MUST, in the SAME phase: (1) add the handler/route in the mock (`tests/mock_server/methods/` + register in `server.py::_route_method`); (2) add a mock-feature test under `tests/mock_server/tests/`; (3) run `/mock-sync`. A handler whose Telegram API surface the mock cannot serve is a rejected change — the mock stays a 100% replacement for what the bot actually does. Preferred enforcement is a drift-lock test (greps production `bot.<method>` calls + registered update types, asserts each is routed in the mock) over relying on memory.
## E2E scenarios via mock_server
18. **`e2e_bot` fixture** boots the production `create_dp(storage)` against `MockTelegramBot` so real outer middleware (FSM, lang, throttle, content-filter) runs. `_TestProvider` overrides ONLY external boundaries (`asyncpg.Pool`, `Bot`, `Redis`, `RedisStorage`, `Settings`, `LLMNormalizer`, `httpx.AsyncClient`). Internal services + repos stay real.
19. **E2E markers** — every E2E test module carries `pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]` at module level. NO `xdist_group` — per-worker DBs (§1) make grouping unnecessary; a grouping marker would serialize DB tests into one worker and undo the ~15s suite.
20. **`fakeredis[lua]` required** — `RedisEventIsolation` uses `EVALSHA`; vanilla `fakeredis` 404s on `evalsha`. Pin in `[dependency-groups] dev`.
21. **Drain ALL fire-and-forget render queues after every user action** — `MockTelegramBot.send_message` and `.click_button` MUST call `_drain_all_renders()` (`tests/mock_server/client.py`). Without this, fire-and-forget renders complete after fixture teardown → `aiohttp.ServerDisconnectedError`. New `fire_and_forget_*_render` modules MUST be added to `_drain_all_renders` — there is no auto-discovery.
22. **Hybrid bug-tracking policy** — when an E2E test fails:
    - **Quick fix** (< 5 min, < 3 files) → fix in the same commit as the test. Both go green.
    - **Big fix** (architecture, > 5 files, ambiguous root cause) → mark `@pytest.mark.xfail(strict=True, reason="bug-NN, see BUGS-FOUND.md")` AND log the bug. `strict=True` is mandatory — the test goes RED the moment the bug is fixed → forces removal of the marker.
    - **Cap:** ≥ 5 active xfails halts new E2E development until existing ones are triaged.
23. **Real Redis behaviour via fakeredis** — `fakeredis.aioredis.FakeRedis(server=FakeServer(), decode_responses=True)` per-test, function-scoped. `decode_responses=True` matches production to avoid `b"value"` vs `"value"` assertion drift.
24. **Real Postgres + run_migrations** — `e2e_bot` fixture calls `await run_migrations(test_pool)` on entry (idempotent). `cleanup_pg` (FK-ordered DELETE) handles between-test cleanup.
25. **Mock LLM, never spawn a real `claude`** — LLM/normalizer surfaces run as Claude Code CLI subprocesses via `ClaudeProcessManager` (DI §15), so tests OVERRIDE those providers with `AsyncMock(spec=NormalizerProcessManager)` / `AsyncMock(spec=TreatmentNormalizerProcessManager)` / `AsyncMock(spec=ClaudeProcessManager)` (canonical example: `tests/mock_server/e2e_harness.py`) — a real subprocess is NEVER spawned. The entrypoint is `send(telegram_id, question, ...) -> AsyncGenerator[StreamEvent]` (streaming), stubbed to yield canned `StreamEvent`s; the old `normalize_bilingual` → `NormalizedResult` (anthropic-SDK) API is removed.
26. **Mock-server validators** — `tests/mock_server/validators.py` returns `ValidationError | None` for: `callback_data ≤ 64 UTF-8 bytes`, `text ≤ 4096`, `caption ≤ 1024`, `parse_mode=HTML` allowlist. Route layer translates to 400; aiogram's session translates 400 → `TelegramBadRequest`. Without these, E2E HTML/oversize tests pass false-green.
27. **Drift-lock tests for handler-source contracts** — when a parametrized test enumerates handler registrations, the drift-lock MUST be a source-grep, not aiogram-internal introspection. `re.compile(r"FlowStepCb\.filter\(F\.step\s*==\s*FlowStepAction\.CANCEL\)")` survives aiogram refactors.
