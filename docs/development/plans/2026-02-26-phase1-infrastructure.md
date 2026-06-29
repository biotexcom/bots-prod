# Phase 1 — Infrastructure Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create the foundational infrastructure layer: configuration, error hierarchy, constants, SQL migration, and env template.

**Architecture:** Pydantic Settings for typed config from `.env`, a custom exception hierarchy rooted at `CallBotError`, a constants module, and the initial SQL migration for the `contacts` table. All code follows Python 3.13+ syntax, strict mypy, layered architecture rules.

**Tech Stack:** pydantic-settings, structlog, Python 3.13+, PostgreSQL (Supabase)

---

### Task 1: `.env.example` and project package init

**Files:**
- Create: `.env.example`
- Create: `call_bot/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

**Step 1: Create `.env.example` with placeholder values**

```
BOT_TOKEN=your-telegram-bot-token
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-anon-key
ADMIN_IDS=[123456789]
MANAGER_IDS=[111111111,222222222]
```

**Step 2: Create empty package inits and root conftest**

`call_bot/__init__.py` — empty file.

`tests/__init__.py` — empty file.

`tests/conftest.py`:
```python
import stamina


@stamina.testing.set_testing(active=True)
def stamina_disable() -> None:
    """Disable stamina retries globally in tests."""
```

Note: `stamina.testing.set_testing` is used as a context manager or fixture. We need an autouse pytest fixture:

```python
import pytest
import stamina


@pytest.fixture(autouse=True)
def _disable_retries() -> None:
    stamina.set_testing(active=True)
```

**Step 3: Update `pyproject.toml` — add mypy strict + pytest-asyncio strict + src layout**

Add these sections to `pyproject.toml`:

```toml
[tool.pytest.ini_options]
asyncio_mode = "strict"
testpaths = ["tests"]

[tool.mypy]
python_version = "3.13"
strict = true
ignore_missing_imports = true
```

Replace the existing `[tool.mypy]` section (which has weaker settings) with the strict version above.

**Step 4: Commit**

```bash
git add .env.example call_bot/__init__.py tests/__init__.py tests/conftest.py pyproject.toml
git commit -m "feat: add project skeleton — .env.example, package inits, test conftest, strict mypy"
```

---

### Task 2: `common/constants.py`

**Files:**
- Create: `call_bot/common/__init__.py`
- Create: `call_bot/common/constants.py`
- Test: `tests/test_constants.py`

**Step 1: Write the failing test**

```python
from call_bot.common.constants import BATCH_SIZE


def test_batch_size_is_ten() -> None:
    assert BATCH_SIZE == 10


def test_batch_size_is_int() -> None:
    assert isinstance(BATCH_SIZE, int)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_constants.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.common'`

**Step 3: Write minimal implementation**

`call_bot/common/__init__.py` — empty file.

`call_bot/common/constants.py`:
```python
from typing import Final

BATCH_SIZE: Final[int] = 10
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_constants.py -v`
Expected: 2 passed

**Step 5: Commit**

```bash
git add call_bot/common/ tests/test_constants.py
git commit -m "feat: add common/constants with BATCH_SIZE"
```

---

### Task 3: `errors.py` — exception hierarchy

**Files:**
- Create: `call_bot/errors.py`
- Test: `tests/test_errors.py`

**Step 1: Write the failing test**

```python
import pytest

from call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
    ImportValidationError,
)


class TestExceptionHierarchy:
    def test_call_bot_error_is_exception(self) -> None:
        assert issubclass(CallBotError, Exception)

    def test_contact_not_found_is_call_bot_error(self) -> None:
        assert issubclass(ContactNotFoundError, CallBotError)

    def test_batch_exhausted_is_call_bot_error(self) -> None:
        assert issubclass(BatchExhaustedError, CallBotError)

    def test_import_validation_is_call_bot_error(self) -> None:
        assert issubclass(ImportValidationError, CallBotError)


class TestCallBotError:
    def test_message(self) -> None:
        err = CallBotError(message="something broke")
        assert str(err) == "something broke"
        assert err.message == "something broke"

    def test_default_message(self) -> None:
        err = CallBotError()
        assert err.message == ""


class TestContactNotFoundError:
    def test_stores_contact_id(self) -> None:
        err = ContactNotFoundError(contact_id=42)
        assert err.contact_id == 42
        assert "42" in str(err)

    def test_is_catchable_as_call_bot_error(self) -> None:
        with pytest.raises(CallBotError):
            raise ContactNotFoundError(contact_id=1)


class TestBatchExhaustedError:
    def test_message(self) -> None:
        err = BatchExhaustedError()
        assert str(err) != ""

    def test_is_catchable_as_call_bot_error(self) -> None:
        with pytest.raises(CallBotError):
            raise BatchExhaustedError()


class TestImportValidationError:
    def test_stores_details(self) -> None:
        err = ImportValidationError(
            message="bad csv", row=5, details={"field": "phone"}
        )
        assert err.row == 5
        assert err.details == {"field": "phone"}
        assert "bad csv" in str(err)

    def test_defaults(self) -> None:
        err = ImportValidationError(message="fail")
        assert err.row is None
        assert err.details == {}
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_errors.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

`call_bot/errors.py`:
```python
from typing import Any


class CallBotError(Exception):
    """Base exception for call-bot project."""

    def __init__(self, message: str = "") -> None:
        self.message = message
        super().__init__(message)


class ContactNotFoundError(CallBotError):
    """Contact not found in database."""

    def __init__(self, *, contact_id: int) -> None:
        self.contact_id = contact_id
        super().__init__(f"Contact not found: {contact_id}")


class BatchExhaustedError(CallBotError):
    """No more contacts available in the pool."""

    def __init__(self) -> None:
        super().__init__("No contacts available in the pool")


class ImportValidationError(CallBotError):
    """Error during CSV import validation."""

    def __init__(
        self,
        message: str,
        row: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.row = row
        self.details = details or {}
        super().__init__(message)
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_errors.py -v`
Expected: 10 passed

**Step 5: Commit**

```bash
git add call_bot/errors.py tests/test_errors.py
git commit -m "feat: add exception hierarchy — CallBotError, ContactNotFound, BatchExhausted, ImportValidation"
```

---

### Task 4: `config.py` — Pydantic Settings

**Files:**
- Create: `call_bot/config.py`
- Test: `tests/test_config.py`

**Docs to check:** pydantic-settings docs for `BaseSettings`, `model_config`, JSON-parsed list fields.

**Step 1: Write the failing test**

```python
from call_bot.config import Settings


class TestSettings:
    def test_loads_from_env_vars(self, monkeypatch: "pytest.MonkeyPatch") -> None:
        monkeypatch.setenv("BOT_TOKEN", "test-token-123")
        monkeypatch.setenv("SUPABASE_URL", "https://test.supabase.co")
        monkeypatch.setenv("SUPABASE_KEY", "test-key-abc")
        monkeypatch.setenv("ADMIN_IDS", "[111]")
        monkeypatch.setenv("MANAGER_IDS", "[222,333]")

        settings = Settings()

        assert settings.bot_token == "test-token-123"
        assert settings.supabase_url == "https://test.supabase.co"
        assert settings.supabase_key == "test-key-abc"
        assert settings.admin_ids == [111]
        assert settings.manager_ids == [222, 333]

    def test_frozen(self, monkeypatch: "pytest.MonkeyPatch") -> None:
        monkeypatch.setenv("BOT_TOKEN", "t")
        monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
        monkeypatch.setenv("SUPABASE_KEY", "k")
        monkeypatch.setenv("ADMIN_IDS", "[1]")
        monkeypatch.setenv("MANAGER_IDS", "[2]")

        settings = Settings()
        with pytest.raises(ValidationError):
            settings.bot_token = "new"  # type: ignore[misc]

    def test_missing_required_field_raises(
        self, monkeypatch: "pytest.MonkeyPatch"
    ) -> None:
        monkeypatch.delenv("BOT_TOKEN", raising=False)
        monkeypatch.delenv("SUPABASE_URL", raising=False)
        monkeypatch.delenv("SUPABASE_KEY", raising=False)
        monkeypatch.delenv("ADMIN_IDS", raising=False)
        monkeypatch.delenv("MANAGER_IDS", raising=False)

        with pytest.raises(ValidationError):
            Settings()
```

Note: add `import pytest` and `from pydantic import ValidationError` at top.

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write minimal implementation**

`call_bot/config.py`:
```python
from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = ConfigDict(frozen=True)

    bot_token: str
    supabase_url: str
    supabase_key: str
    admin_ids: list[int]
    manager_ids: list[int]
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_config.py -v`
Expected: 3 passed

**Step 5: Commit**

```bash
git add call_bot/config.py tests/test_config.py
git commit -m "feat: add Settings — pydantic-settings with frozen config"
```

---

### Task 5: `db/migrations/001_initial.sql`

**Files:**
- Create: `db/migrations/001_initial.sql`

**Conventions from rules:** `bigint` not `int`, `text` not `varchar(n)`, `timestamptz` not `timestamp`, indexes on FK/WHERE columns.

Note: The architecture plan specifies `serial` and `varchar` types, but `.claude/rules/database.md` overrides with `bigint`/`text`/`timestamptz`. We follow the rules — they take precedence. However, for `phone` we keep a constraint (`varchar(20)`) since it's a bounded external input. For `blood_type` and `source` which have limited values, `text` is fine.

Actually, rules say `text` not `varchar(n)`. So we use `text` with CHECK constraints for length where needed.

**Step 1: Write the migration SQL**

```sql
-- 001_initial.sql
-- Create contacts table and updated_at trigger

CREATE TABLE IF NOT EXISTS contacts (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    phone       text        NOT NULL,
    name        text,
    city        text,
    age         integer,
    height      integer,
    weight      integer,
    children_count integer,
    has_cesarean boolean,
    blood_type  text,
    source      text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT contacts_phone_length CHECK (char_length(phone) <= 20),
    CONSTRAINT contacts_name_length CHECK (char_length(name) <= 100),
    CONSTRAINT contacts_city_length CHECK (char_length(city) <= 100),
    CONSTRAINT contacts_blood_type_length CHECK (char_length(blood_type) <= 10),
    CONSTRAINT contacts_source_length CHECK (char_length(source) <= 20)
);

-- Index on phone for deduplication lookups
CREATE UNIQUE INDEX IF NOT EXISTS idx_contacts_phone ON contacts (phone);

-- Trigger to auto-update updated_at on row modification
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_contacts_updated_at
    BEFORE UPDATE ON contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
```

**Step 2: Verify SQL is syntactically valid (no runtime test — applied manually)**

No automated test for raw SQL. Visually inspect: table has `bigint` PK, `text` fields, `timestamptz`, unique index on phone, update trigger.

**Step 3: Commit**

```bash
git add db/migrations/001_initial.sql
git commit -m "feat: add 001_initial migration — contacts table with updated_at trigger"
```

---

### Task 6: Run post-work commands

After all tasks complete, run the mandatory post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
