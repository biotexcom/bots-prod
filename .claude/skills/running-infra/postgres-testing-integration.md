# Postgres integration tests — repositories, SQL functions, constraints

## Repository Integration Tests

```python
class TestContactRepository:
    pytestmark = pytest.mark.xdist_group("db")   # strategy A; OMIT under per-worker DBs (strategy B)

    async def test_get_by_id_returns_contact(self, test_pool: asyncpg.Pool) -> None:
        mgr_id = await make_manager(test_pool)
        contact_id = await make_contact(test_pool, manager_id=mgr_id, name="Alice")

        repo = ContactRepository(test_pool)
        result = await repo.get_by_id(contact_id)

        assert result is not None
        assert result.name == "Alice"

    async def test_get_by_id_returns_none_for_missing(self, test_pool: asyncpg.Pool) -> None:
        repo = ContactRepository(test_pool)
        result = await repo.get_by_id(999999)
        assert result is None

    async def test_bulk_insert_returns_ids(self, test_pool: asyncpg.Pool) -> None:
        mgr_id = await make_manager(test_pool)
        repo = ContactRepository(test_pool)

        ids = await repo.bulk_insert(
            manager_id=mgr_id,
            contacts=[{"name": "A", "city": "Tashkent"}, {"name": "B", "city": "Moscow"}],
        )

        assert len(ids) == 2
        assert all(isinstance(i, int) for i in ids)
```

## Testing SQL Functions

```python
async def test_assign_batch_returns_contact_ids(test_pool: asyncpg.Pool) -> None:
    mgr_id = await make_manager(test_pool)
    for i in range(5):
        await make_contact(test_pool, manager_id=mgr_id, name=f"Contact {i}")

    result = await test_pool.fetch(
        "SELECT * FROM call_bot.assign_batch($1, $2, $3)", mgr_id, 0, 3,
    )

    assert len(result) == 3
```

## Testing Constraint Violations

```python
async def test_duplicate_phone_raises(test_pool: asyncpg.Pool) -> None:
    mgr_id = await make_manager(test_pool)
    cid = await make_contact(test_pool, manager_id=mgr_id)
    await make_phone(test_pool, contact_id=cid, phone="+998901234567")

    with pytest.raises(asyncpg.UniqueViolationError):
        await make_phone(test_pool, contact_id=cid, phone="+998901234567")

async def test_fk_violation_on_invalid_contact(test_pool: asyncpg.Pool) -> None:
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await make_phone(test_pool, contact_id=999999)
```

## Test Database Setup

### Local Postgres databases

```
bots_dev   — manual testing (bot runs), data persists
bots_test  — pytest, data wiped after each test
```

### .env.test

```
DATABASE_URL=postgresql://ruslan@localhost:5432/bots_dev
DATABASE_TEST_URL=postgresql://ruslan@localhost:5432/bots_test
```

### conftest.py reads test URL

```python
@pytest.fixture(scope="session")
def _load_env():
    from dotenv import load_dotenv
    load_dotenv(".env.test")
```

## Anti-Patterns

- **Not cleaning up between tests** — test order dependency, flaky tests
- **Using dev database for tests** — data corruption, unpredictable state
- **Sharing one DB across xdist workers with no isolation** — parallel cleanup conflicts. Fix with
  strategy A (`xdist_group("db")`) OR strategy B (per-worker DBs) — not both, they're exclusive
- **Mocking the database** — misses real SQL errors, constraint violations, type mismatches
- **Testing with production data** — PII exposure, unpredictable volumes
