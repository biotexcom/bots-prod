# Testing (pytest-asyncio)
Before writing tests, read the skill:
- `~/.claude/skills/python-testing-strategies/SKILL.md` and relevant `references/`
## CRITICAL
1. **pytest-asyncio strict mode + xdist parallel** — `asyncio_mode = "strict"`, `addopts = "-n auto --dist loadgroup"` in pyproject.toml. DB tests: `pytestmark = pytest.mark.xdist_group("db")` at module level to group into one worker. All other tests run in parallel automatically
2. **Dishka test container** — `TestProvider` overrides real providers with in-memory/mock implementations
3. **`stamina.set_testing(active=True)`** — autouse fixture in root conftest; disable retries globally
4. **Testing pyramid** — unit for services/workers, integration for handlers/repos, E2E for multi-step flows; component determines test type
## HIGH
5. **Mock at service boundary** — mock the injected dependency (repo/client), not deep internals
6. **Factory fixtures** — `make_contact()`, `make_call_result()` callables; sequential IDs; avoid raw dict construction
7. **One concept per test** — if test name contains "and", split it; AAA structure (Arrange-Act-Assert)
8. **`@pytest_asyncio.fixture`** — never `@pytest.fixture` for async fixtures; `loop_scope >= scope`
9. **MockTelegramBot for handler tests** — `FakeTelegramServer` + `UpdateBuilder` + `ChatState`; never mock Telegram API directly. Keep mock_server in sync with aiogram version — run `/mock-sync` after upgrades. Use `from call_bot.app import create_dispatcher` (not `from main import create_dp`)
10. **MockHolder + TestProvider for handler DI** — `MockHolder` holds all `AsyncMock` deps; `TestProvider(Provider)` wraps it for Dishka
11. **Real DB for repo tests** — Supabase from `.env.test`; `cleanup_db` fixture deletes in FK order before/after
12. **Scenario tests for multi-step flows** — `ScenarioProvider` with real services + real repos + mocked external APIs
13. **Getter tests must assert ALL widget keys** — for aiogram-dialog getters returning dict, every test MUST assert all keys used in `when=` conditions (`is_calling`, `has_result`, `show_call`, `show_retry`, `show_back`) — both `True` and `False` values. Missing assertion = missed bug (e.g. `is_calling=True` in DONE state caused production KeyError)
## MEDIUM
14. **Parametrize edge cases** — `@pytest.mark.parametrize` for validation boundaries, error conditions
15. **No sleep in tests** — use `asyncio.wait_for()` or direct `await`; sleeping makes tests slow and flaky
16. **conftest layering** — root (shared infra) → services (mocks) → handlers (MockHolder) → repos (real DB) → scenarios (real everything)
17. **freezegun for time** — `frozen_now` fixture via `patch("services.module.get_now")`; never `time.sleep()` or real clock in tests
