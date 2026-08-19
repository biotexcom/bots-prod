# Fixture Patterns

## conftest Layering

```
tests/
  conftest.py              # root: shared infrastructure
  unit/
    conftest.py            # unit: mock repos, services
    test_contact_service.py
  integration/
    conftest.py            # integration: real DB, cleanup
    test_contact_repo.py
```

Each level inherits from parent. Don't duplicate fixtures.

## Root conftest.py

```python
import pytest
import pytest_asyncio
import stamina
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture(autouse=True)
def _disable_retries():
    """Disable stamina retries globally — tests fail fast."""
    stamina.set_testing(testing=True)
    yield
    stamina.set_testing(testing=False)


```

## Factory Fixture

```python
@pytest.fixture
def make_contact():
    """Create test contacts with sequential IDs."""
    counter = 0

    def factory(
        name: str = "Test Contact",
        phone: str = "+1234567890",
        status: str = "active",
        manager_id: int = 1,
    ) -> Contact:
        nonlocal counter
        counter += 1
        return Contact(
            id=counter,
            name=name,
            phone=phone,
            status=status,
            manager_id=manager_id,
        )

    return factory
```

## Async Factory with Cleanup

```python
@pytest_asyncio.fixture
async def make_db_record(db_client):
    """Insert records during test, clean up after."""
    created: list[tuple[str, int]] = []

    async def factory(table: str, data: dict) -> dict:
        record = await db_client.insert(table, data)   # your repo/driver call
        created.append((table, record["id"]))
        return record

    yield factory

    for table, record_id in reversed(created):
        await db_client.delete_by_id(table, record_id)
```

## Scope Rules

| Fixture scope | Compatible loop_scope | Use case |
|--------------|----------------------|----------|
| `function` | `function`, `class`, `module`, `session` | Default, fully isolated |
| `module` | `module`, `session` | Shared DB connection |
| `session` | `session` | Global resource (Redis pool) |

**Rule:** `loop_scope >= scope`. Function-scoped is safest default.
