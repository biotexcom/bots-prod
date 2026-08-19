# Testing Pyramid — Code Examples

## Contents

- [1. Unit: Services](#1-unit-services)
- [2. Unit: Workers](#2-unit-workers)

Detailed setup patterns for each pyramid level. Examples are illustrative shapes — adapt the client/driver calls to your project.

## 1. Unit: Services

### conftest.py (`tests/services/conftest.py`)

```python
"""Fixtures for service unit tests — all dependencies mocked."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ── Mock dependencies ────────────────────────────────────────────────────────

@pytest.fixture
def mock_contact_repo() -> AsyncMock:
    return AsyncMock()

@pytest.fixture
def mock_deal_repo() -> AsyncMock:
    return AsyncMock()

@pytest.fixture
def mock_db_client() -> MagicMock:
    """Mock the DB client. Configure per test."""
    return MagicMock()


# ── Service instances (with mocked deps) ─────────────────────────────────────

@pytest.fixture
def contact_service(mock_contact_repo, mock_deal_repo) -> ContactService:
    return ContactService(mock_contact_repo, mock_deal_repo)


# ── Time freezing ────────────────────────────────────────────────────────────

@pytest.fixture
def frozen_now():
    """Patch get_now() in the service module under test.

    Usage:
        def test_something(service, frozen_now):
            frozen_now.return_value = datetime(2026, 1, 15, 14, 0, tzinfo=TZ)
    """
    with patch("services.contact_service.get_now") as mock:
        yield mock
```

### Test example

```python
@pytest.mark.asyncio
async def test_create_contact_validates_phone(contact_service, mock_contact_repo):
    # Arrange
    mock_contact_repo.get_by_phone.return_value = None

    # Act
    result = await contact_service.create_contact(name="Alice", phone="+79001234567")

    # Assert
    assert result.contact_id > 0
    mock_contact_repo.create.assert_called_once()
```

**Key patterns:**
- Mock repos via `AsyncMock()` — no `spec=` needed for simple cases
- Inject mocks through constructor (not Dishka)
- `frozen_now` patches time at the module level where it's imported
- One concept per test, AAA structure

---

## 2. Unit: Workers

### conftest.py (`tests/workers/conftest.py`)

```python
"""Shared fixtures and helpers for worker tests."""
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from config import Settings
from models.contact import Contact
from utils.time import PROJECT_TZ

# ── Constants ────────────────────────────────────────────────────────────────

JAN_15 = datetime(2026, 1, 15, 14, 0, tzinfo=PROJECT_TZ)
GROUP_ID = -1001234567890


# ── Factory functions (plain functions, not fixtures) ────────────────────────

def make_contact(
    contact_id: int = 100,
    telegram_id: int | None = 555000,
    manager_id: int = 10,
) -> Contact:
    return Contact(
        id=contact_id, telegram_id=telegram_id,
        name="Test Contact", manager_id=manager_id, created_at=JAN_15,
    )


def make_settings() -> MagicMock:
    s = MagicMock(spec=Settings)
    s.group_id = GROUP_ID
    return s


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_redis() -> AsyncMock:
    return AsyncMock()
```

### Test example

```python
@pytest.mark.asyncio
async def test_reminder_worker_sends_notification(mock_redis):
    # Arrange
    mock_repo = AsyncMock()
    mock_bot = AsyncMock()
    contact = make_contact(telegram_id=12345)
    mock_repo.get_pending_reminders.return_value = [contact]

    # Act
    await send_reminders(repo=mock_repo, bot=mock_bot, redis=mock_redis)

    # Assert
    mock_bot.send_message.assert_called_once()
```

**Key patterns:**
- Factory functions (`make_contact()`) — plain functions, not fixtures; reusable across tests
- Workers are plain async functions — call directly
- Mock bot, repos, redis, settings — everything external
- Assert side effects on mocks

---
