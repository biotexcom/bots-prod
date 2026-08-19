# PostgreSQL Testing Patterns

## Contents

- [Test Pool Fixture](#test-pool-fixture)
- [Database Cleanup](#database-cleanup)
- [Test Data Factories](#test-data-factories)
- [Dishka Test Provider](#dishka-test-provider)

## Test Pool Fixture

```python
import asyncpg
import pytest_asyncio

@pytest_asyncio.fixture(scope="session")
async def test_pool() -> AsyncIterator[asyncpg.Pool]:
    """Session-wide asyncpg pool for integration tests."""
    pool = await asyncpg.create_pool(
        dsn=os.environ["DATABASE_TEST_URL"],
        min_size=1,
        max_size=5,
        command_timeout=10,
    )
    yield pool
    await pool.close()
```

Uses `DATABASE_TEST_URL` from `.env.test` pointing to test database (separate from dev).

## Database Cleanup

### DELETE-based cleanup (FK-order aware)

```python
@pytest_asyncio.fixture(autouse=True)
async def cleanup_db(test_pool: asyncpg.Pool) -> AsyncIterator[None]:
    """Clean tables before and after each test."""
    async def _clean() -> None:
        async with test_pool.acquire() as conn:
            # Delete in FK dependency order (children first)
            await conn.execute("DELETE FROM call_bot.contact_phones")
            await conn.execute("DELETE FROM call_bot.contacts")
            await conn.execute("DELETE FROM call_bot.managers")

    await _clean()
    yield
    await _clean()
```

### Parallelism: two strategies (pick by suite size)

Under `pytest-xdist`, multiple workers hit the DB at once — shared tables mean one test's cleanup
wipes another's rows. Two ways to make it race-free:

**A. `xdist_group("db")` — simple, serializes DB tests.** Pin every DB test to ONE worker so they
run sequentially while non-DB tests still parallelize:
```python
pytestmark = pytest.mark.xdist_group("db")
```
Zero infra. Fine for small/medium suites. Cost: DB tests get no parallelism — they become the
long pole as the suite grows.

**B. Per-worker database — full parallelism (preferred for large suites).** Give each xdist
worker its OWN database, cloned from a once-migrated template, so workers never share tables and
nothing needs grouping:
```python
@pytest_asyncio.fixture(scope="session")
def worker_db_url(worker_id: str) -> str:
    # worker_id is "gw0", "gw1", … under xdist ("master" when -n0)
    base = os.environ["DATABASE_TEST_ADMIN_URL"]
    db_name = f"test_{worker_id}"
    # CREATE DATABASE test_gwN TEMPLATE test_template  (template migrated once per session)
    _clone_from_template(base, db_name, template="test_template")
    return base.rsplit("/", 1)[0] + f"/{db_name}"
```
Then `TRUNCATE ... RESTART IDENTITY` (not DROP) between tests within a worker. No `xdist_group`
markers at all — every DB test runs in parallel, race-free. Cost: a bit of session-setup
machinery (template DB + per-worker clone). This is the modern default for CPU-bound suites; use
`-n auto`. (Some projects layer this into their root `conftest.py` — check yours before adding
`xdist_group`, since the two approaches are mutually exclusive: per-worker DBs make grouping
pointless.)

### Transaction rollback strategy (faster)

```python
@pytest_asyncio.fixture
async def conn(test_pool: asyncpg.Pool) -> AsyncIterator[asyncpg.Connection]:
    """Connection with auto-rollback transaction for test isolation."""
    conn = await test_pool.acquire()
    tr = conn.transaction()
    await tr.start()
    yield conn
    await tr.rollback()
    await test_pool.release(conn)
```

Each test runs in a transaction that is always rolled back. No data persists. Faster than DELETE-based cleanup (no I/O to remove data).

**Limitation**: Cannot test code that uses `pool.fetch()` (acquires its own connection outside the test transaction). Use for repository unit tests where you control the connection.

## Test Data Factories

```python
async def make_manager(pool: asyncpg.Pool, *, telegram_id: int = 12345, name: str = "Test Manager", role: str = "trainee") -> int:
    return await pool.fetchval(
        "INSERT INTO call_bot.managers (telegram_id, name, role) VALUES ($1, $2, $3) RETURNING id",
        telegram_id, name, role,
    )

async def make_contact(pool: asyncpg.Pool, *, manager_id: int, name: str = "Test Contact", city: str | None = None) -> int:
    return await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, city, manager_id) VALUES ($1, $2, $3) RETURNING id",
        name, city, manager_id,
    )

async def make_phone(pool: asyncpg.Pool, *, contact_id: int, phone: str = "+998901234567", is_primary: bool = True) -> int:
    return await pool.fetchval(
        "INSERT INTO call_bot.contact_phones (contact_id, phone, is_primary) VALUES ($1, $2, $3) RETURNING id",
        contact_id, phone, is_primary,
    )
```

## Dishka Test Provider

```python
from dishka import Provider, Scope, provide
from asyncpg import Pool

class TestInfraProvider(Provider):
    """Replaces real InfraProvider in tests with test pool."""
    scope = Scope.APP

    def __init__(self, pool: Pool) -> None:
        super().__init__()
        self._pool = pool

    @provide
    def get_pool(self) -> Pool:
        return self._pool  # no yield — pool lifecycle managed by test fixture
```

Usage in test conftest:
```python
@pytest_asyncio.fixture
async def container(test_pool: asyncpg.Pool) -> AsyncIterator[AsyncContainer]:
    container = make_async_container(
        TestInfraProvider(test_pool),
        ContactProvider(),
        # ... other domain providers
    )
    yield container
    await container.close()
```
