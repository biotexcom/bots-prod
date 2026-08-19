# Python Testing Strategies (pytest-asyncio)

## Contents

- [Overview](#overview)
- [Testing Pyramid](#testing-pyramid)
- [Configuration](#configuration)
- [Test Structure (AAA)](#test-structure-aaa)
- [Async Fixtures](#async-fixtures)

> **This file assumes a stack. Assume nothing here is portable until you check it.**
> The reasoning is general — the pyramid, mocking boundaries, fixtures, parametrization, the
> no-sleep law, everything about pytest-asyncio. The CODE is not: it was written against an
> aiogram bot wired with Dishka DI and `stamina` retries, over a SQL database. Concrete names,
> imports, `Dispatcher`/`MockTelegramBot`/`MockHolder`/`TestProvider`, «real SQL», and every
> `Contact`/`ContactService` identifier are that project's, not yours.
>
> The biggest blocks carry **[stack]** in their heading, but treat that as a courtesy, NOT an
> inventory — stack-shaped lines also sit in both tables, the Per-Layer bullets, the conftest
> sketch, the Common Mistakes rows, and in every `testing-*` part of this group. Read code here as
> shape and translate it; a literal copy will not resolve.

## Overview

Tests run on pytest with pytest-asyncio. **Read the project's `asyncio_mode` before writing a test** — it decides whether markers are required (see Configuration). Fixtures use `@pytest_asyncio.fixture`. Mock at service boundaries, not internals. One concept per test.

## Testing Pyramid

5 levels. Each level has clear boundaries for what's mocked vs real.

The «Typical location» column is ILLUSTRATIVE, not a recommendation — it happens to show one
scheme (a directory per level). A project may equally split `tests/` by component, or mirror
its source tree one-for-one. Follow the project's existing scheme; this skill does not pick
one, and no path below is prescriptive.

| Level | Tests | Mocked | Real | Typical location |
|-------|-------|--------|------|-----------|
| Unit (services) | Business logic, validation, state transitions | Repos, time, external APIs | Service under test | `tests/services/` |
| Unit (workers) | Background tasks, scheduled jobs | Repos, time, bot/clients, settings | Worker function | `tests/workers/` |
| Integration (handlers) | Routing, FSM, DI wiring, Telegram flow | Repos + services via MockHolder+Dishka | Dispatcher, MockTelegramBot | `tests/handlers/` |
| Integration (repos) | Data access, queries, constraints | Nothing | The project's real DB | `tests/repositories/` |
| E2E (scenarios) | Full user flows across layers | Only external APIs (AI, payments) | Services, repos, DB, MockTelegramBot | `tests/scenarios/` |

### Decision Table: Component -> Test Type

| Component | Primary test | Why |
|-----------|-------------|-----|
| Service method | Unit (services) | Pure logic, fast, mock repos |
| Worker/cron function | Unit (workers) | Isolated task, mock everything external |
| Handler / FSM state | Integration (handlers) | Needs Dispatcher routing + DI |
| Repository method | Integration (repos) | Must verify real SQL against DB |
| Multi-step user flow | E2E (scenarios) | Spans handler -> service -> repo |
| Middleware / filter | Integration (handlers) | Needs real Dispatcher pipeline |

### Per-Layer Boundaries

**Unit (services):** Mock all repos with `AsyncMock(spec=Repo)`, and every external API the service calls. Use a `frozen_now` fixture to control time — patch the clock WHERE IT IS USED (`patch("<your.service.module>.<clock_fn>")`, a placeholder, not a real path). Service receives mocks via constructor injection. Assert return values + mock call assertions.

**Unit (workers):** Factory functions (`make_contact()`, `make_job()`) for test data. Mock repos, bot/clients, settings AND time — a worker is the most clock-dependent thing in the codebase. Workers are plain async functions — call directly, assert side effects on mocks.

**Integration (handlers):** `MockHolder` class holds all `AsyncMock` dependencies. `TestProvider(Provider)` wraps MockHolder for Dishka. `create_test_dispatcher()` wires routers + Dishka container. `MockTelegramBot` simulates user — `send_message()`, `click_button()`, then assert via `get_last_bot_message()`, `assert_message_contains()`.

**Integration (repos):** The project's real DB client, configured from its test env file. A `cleanup_db` fixture deletes all test data before/after. `create_test_*()` helpers insert test records. Assert the repo's declared return type and query correctness.

⚠️ **«Delete all test data» is only safe on a database this worker owns.** Under
`pytest-xdist` several workers share the run; against ONE shared DB, worker A's cleanup wipes
worker B's in-flight rows. Either give each worker its own database (clone a migrated
template per worker) or do not run DB tests in parallel — never both a shared DB and a
delete-everything fixture.

**E2E (scenarios):** `ScenarioProvider` — real repos + real services + mocked external APIs. `create_scenario_dispatcher()` wires everything. MockTelegramBot drives the full flow. The same DB cleanup as the repo layer, wired `autouse=True` so every scenario starts clean.

### When to Write Scenario Tests

Write E2E scenario tests when:
- **Multi-step FSM flows** — user goes through several states (onboarding, payment flow)
- **Cross-layer business rules** — handler parses input -> service validates -> repo persists -> service returns result
- **State-dependent behavior** — outcome depends on DB state set up in previous steps
- **Regression for bugs** that only reproduce with real service+repo interaction

Do NOT use scenarios for: single service method validation, repo query correctness, handler routing.

### MockTelegramBot Pattern **[stack]**

Architecture: `FakeTelegramServer` (aiohttp app) + `UpdateBuilder` (creates Telegram Update objects) + `ChatState` (tracks messages, edits, deletes) + `TrackedRequest` (records API calls).

**MockTelegramBot** wraps all of this. User actions: `send_message()`, `click_button()`, `send_photo()`. Assertions: `assert_message_contains()`, `assert_keyboard_has_button()`, `get_last_bot_message()`, `get_conversation()`.

**MockBot** (lightweight) — just `FakeTelegramServer` + `Bot` instance, no Dispatcher. Use it in the narrow case where a worker/service test needs a REAL `Bot` object (it type-checks, and its network layer is faked). The default for a worker unit test is still an `AsyncMock` bot — reach for MockBot only when the code under test touches the `Bot` API in a way a mock cannot express.

See `testing-pyramid.md` for detailed code examples per level.

## Configuration

Every value below is the PROJECT's to choose — this block is a shape, not a set of defaults to
copy. Read the project's own config before writing a test.

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "strict"   # or "auto" — see below; CHECK the project, do not assume
asyncio_default_fixture_loop_scope = "function"
asyncio_default_test_loop_scope = "function"
testpaths = ["tests"]
filterwarnings = ["error"]
```

**Two discovery modes — the project's choice, never this skill's.** Read
`pyproject.toml`/`pytest.ini` (or the project's own testing rule) FIRST; a `--asyncio-mode`
command-line flag overrides the file.

| Mode | What it does | Marker on an async test |
|---|---|---|
| `strict` (pytest-asyncio's default) | Only `asyncio`-marked tests and `@pytest_asyncio.fixture` fixtures are handled | **Required** — `@pytest.mark.asyncio` |
| `auto` | Async tests are marked automatically; pytest-asyncio owns every async fixture | **Never write one** — it is redundant |

Upstream recommends `strict` for a suite that must run under more than one async FRAMEWORK
(asyncio + trio + …), where an unmarked async test would be ambiguous — not merely for a
project that happens to use several async-capable libraries. A project on asyncio alone
commonly picks `auto` to drop marker noise. Both are correct — match
the project. The examples below are written in the `strict` form; on an `auto` project drop
every `@pytest.mark.asyncio` line from them.

## Test Structure (AAA)

Every test follows Arrange-Act-Assert:

```python
@pytest.mark.asyncio  # strict mode only — drop this line on an `auto` project
async def test_create_contact_returns_result(contact_service, mock_contact_repo):
    # Arrange
    mock_contact_repo.create.return_value = Contact(id=1, name="Alice", manager_id=10)

    # Act
    result = await contact_service.create_contact(name="Alice", manager_id=10)

    # Assert
    assert result.contact_id == 1
    assert result.name == "Alice"
    mock_contact_repo.create.assert_called_once()
```

**One concept per test.** If you write "and" in the test name, split into two tests.

## Async Fixtures

Use `@pytest_asyncio.fixture`, never `@pytest.fixture` for async fixtures.

**Unlike the marker, this rule is NOT mode-dependent.** In `auto` mode pytest-asyncio owns
every async fixture, so a plain `@pytest.fixture` happens to work — write the explicit
decorator anyway: it is the only form that survives a project switching to `strict`.

```python
import pytest_asyncio

@pytest_asyncio.fixture
async def contact_service(mock_contact_repo):
    return ContactService(repo=mock_contact_repo)

@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def db_client():
    # placeholder — your driver's factory + your test DSN
    client = await make_client(dsn=settings.test_dsn)
    yield client
    await client.aclose()
```

**Scope rule:** a fixture's `loop_scope` must be >= its `scope`. Setting BOTH to `function` is
the safest default — the example above widens both to `module` deliberately, because opening a
DB connection per test is wasteful; widen only when you have that reason. (`scope` here is
pytest's fixture scope — unrelated to a DI container's `Scope`, which appears further down.)

### Factory Fixtures

When tests need multiple instances with varying data:

```python
@pytest.fixture
def make_contact():
    """Sync factory — returns callable that builds test contacts."""
    counter = 0

    def factory(
        name: str = "Test Contact",
        status: str = "active",
        manager_id: int = 1,
    ) -> Contact:
        nonlocal counter
        counter += 1
        return Contact(id=counter, name=name, status=status, manager_id=manager_id)

    return factory


@pytest.mark.asyncio  # strict mode only — drop this line on an `auto` project
async def test_list_filters_by_status(contact_service, make_contact):
    active = make_contact(status="active")
    archived = make_contact(status="archived")
    # ...
```
