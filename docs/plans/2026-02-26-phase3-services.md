# Phase 3 — Services Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Create three services (BatchService, CallResultService, ImportService) — the business logic layer between handlers and repositories.

**Architecture:** Services depend on `ContactReader`/`ContactWriter` protocols (not concrete repos). Each service method returns a frozen dataclass result. Services log via `structlog.get_logger(__name__)`. No Telegram types.

**Tech Stack:** Python 3.13+, structlog, Pydantic, csv stdlib, pytest-asyncio, AsyncMock

---

## Pre-work: Update Contact model + repo for `status` field

Migration `002_add_status.sql` already applied to both Supabase projects.

### Task 1: Add `status` field to Contact model

**Files:**
- Modify: `call_bot/models/contact.py:17` (add field after `source`)
- Test: `tests/models/test_contact.py` (update existing tests)

**Step 1: Add status field to model**

In `call_bot/models/contact.py`, add after line 27 (`source`):
```python
    status: str = "new"
```

**Step 2: Run existing model tests**

Run: `uv run pytest tests/models/ -v`
Expected: all pass (status has default, existing tests don't need changes)

**Step 3: Update strategies**

In `tests/strategies.py`, add:
```python
statuses = st.sampled_from(["new", "called", "not_reached"])
```

**Step 4: Run all tests to verify nothing breaks**

Run: `uv run pytest -v`
Expected: all pass

### Task 2: Filter `get_batch` by status='new'

**Files:**
- Modify: `call_bot/repositories/contact_repo.py:37-40` (add `.eq("status", "new")`)
- Test: `tests/repositories/test_contact_repo.py` (add status filter test)

**Step 1: Write failing test**

In `tests/repositories/test_contact_repo.py`, add to `TestGetBatch`:
```python
@pytest.mark.asyncio
async def test_get_batch_skips_called_contacts(
    self, repo: ContactRepository, supabase: AsyncClient,
) -> None:
    """get_batch only returns contacts with status='new'."""
    from tests.conftest import create_test_contact
    c1 = await create_test_contact(supabase, phone="+79001111111")
    c2 = await create_test_contact(supabase, phone="+79002222222")
    # Mark c1 as called
    from call_bot.common.constants import DB_SCHEMA
    await supabase.schema(DB_SCHEMA).table("contacts").update(
        {"status": "called"}
    ).eq("id", c1.id).execute()

    batch = await repo.get_batch(10)
    ids = [c.id for c in batch]
    assert c1.id not in ids
    assert c2.id in ids
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/repositories/test_contact_repo.py::TestGetBatch::test_get_batch_skips_called_contacts -v`
Expected: FAIL (c1 still returned because no filter)

**Step 3: Update get_batch to filter by status**

In `call_bot/repositories/contact_repo.py`, change `get_batch`:
```python
async def get_batch(self, count: int) -> list[Contact]:
    """Get up to *count* new contacts ordered by ID (ascending)."""
    response = (
        await self._table()
        .select("*")
        .eq("status", "new")
        .order("id")
        .limit(count)
        .execute()
    )
    return [Contact.model_validate(row) for row in response.data]
```

**Step 4: Run test to verify it passes**

Run: `uv run pytest tests/repositories/test_contact_repo.py::TestGetBatch -v`
Expected: all pass

---

## Service result dataclasses

### Task 3: Create service result types

**Files:**
- Create: `call_bot/services/results.py`
- Test: `tests/services/__init__.py` (create empty)
- Test: `tests/services/test_results.py`

**Step 1: Write failing tests**

Create `tests/services/__init__.py` (empty).

Create `tests/services/test_results.py`:
```python
"""Tests for service result dataclasses."""

import pytest

from call_bot.services.results import CallResult, ImportResult


class TestImportResult:
    def test_creation(self) -> None:
        result = ImportResult(total=50, imported=45, skipped=5, errors=[])
        assert result.total == 50
        assert result.imported == 45
        assert result.skipped == 5
        assert result.errors == []

    def test_frozen(self) -> None:
        result = ImportResult(total=10, imported=10, skipped=0, errors=[])
        with pytest.raises(AttributeError):
            result.total = 20  # type: ignore[misc]

    def test_with_errors(self) -> None:
        errors = ["Row 2: invalid phone", "Row 5: duplicate"]
        result = ImportResult(total=10, imported=8, skipped=0, errors=errors)
        assert len(result.errors) == 2


class TestCallResult:
    def test_creation(self) -> None:
        result = CallResult(contact_id=42, status="called")
        assert result.contact_id == 42
        assert result.status == "called"

    def test_frozen(self) -> None:
        result = CallResult(contact_id=1, status="not_reached")
        with pytest.raises(AttributeError):
            result.status = "called"  # type: ignore[misc]
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/services/test_results.py -v`
Expected: FAIL (module not found)

**Step 3: Create result dataclasses**

Create `call_bot/services/results.py`:
```python
"""Frozen dataclass results returned by services."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ImportResult:
    """Result of CSV import operation."""

    total: int
    imported: int
    skipped: int
    errors: list[str]


@dataclass(frozen=True, slots=True)
class CallResult:
    """Result of recording a call outcome."""

    contact_id: int
    status: str
```

**Step 4: Run tests**

Run: `uv run pytest tests/services/test_results.py -v`
Expected: all pass

---

## Services

### Task 4: BatchService

**Files:**
- Create: `call_bot/services/batch_service.py`
- Test: `tests/services/test_batch_service.py`

**Step 1: Write failing tests**

Create `tests/services/test_batch_service.py`:
```python
"""Tests for BatchService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.batch_service import BatchService


def _make_contact(id: int, phone: str) -> Contact:
    """Create a Contact with minimal required fields."""
    from datetime import UTC, datetime
    now = datetime.now(UTC)
    return Contact(id=id, phone=phone, created_at=now, updated_at=now)


class TestGetBatch:
    @pytest.mark.asyncio
    async def test_returns_contacts(self) -> None:
        reader = AsyncMock()
        reader.get_batch.return_value = [
            _make_contact(1, "+79001111111"),
            _make_contact(2, "+79002222222"),
        ]
        service = BatchService(reader=reader)

        result = await service.get_batch()

        assert len(result) == 2
        assert result[0].id == 1
        reader.get_batch.assert_awaited_once_with(10)

    @pytest.mark.asyncio
    async def test_raises_batch_exhausted_when_empty(self) -> None:
        reader = AsyncMock()
        reader.get_batch.return_value = []
        service = BatchService(reader=reader)

        with pytest.raises(BatchExhaustedError):
            await service.get_batch()

    @pytest.mark.asyncio
    async def test_uses_batch_size_constant(self) -> None:
        reader = AsyncMock()
        reader.get_batch.return_value = [_make_contact(1, "+79001111111")]
        service = BatchService(reader=reader)

        await service.get_batch()

        from call_bot.common.constants import BATCH_SIZE
        reader.get_batch.assert_awaited_once_with(BATCH_SIZE)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/services/test_batch_service.py -v`
Expected: FAIL (module not found)

**Step 3: Implement BatchService**

Create `call_bot/services/batch_service.py`:
```python
"""Batch service -- delivers contact batches to managers."""

import structlog

from call_bot.common.constants import BATCH_SIZE
from call_bot.errors import BatchExhaustedError
from call_bot.models.contact import Contact
from call_bot.services.protocols import ContactReader

logger = structlog.get_logger(__name__)


class BatchService:
    """Delivers a batch of contacts to a trainee."""

    __slots__ = ("_reader",)

    def __init__(self, reader: ContactReader) -> None:
        self._reader = reader

    async def get_batch(self) -> list[Contact]:
        """Get next batch of new contacts.

        Raises BatchExhaustedError if no contacts available.
        """
        contacts = await self._reader.get_batch(BATCH_SIZE)
        if not contacts:
            logger.warning("batch_exhausted")
            raise BatchExhaustedError
        logger.info("batch_delivered", count=len(contacts))
        return contacts
```

**Step 4: Run tests**

Run: `uv run pytest tests/services/test_batch_service.py -v`
Expected: all pass

### Task 5: CallResultService

**Files:**
- Create: `call_bot/services/call_result_service.py`
- Test: `tests/services/test_call_result_service.py`

**Step 1: Write failing tests**

Create `tests/services/test_call_result_service.py`:
```python
"""Tests for CallResultService."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.models.contact import Contact
from call_bot.services.call_result_service import CallResultService
from call_bot.services.results import CallResult


def _make_contact(id: int, phone: str, status: str = "new") -> Contact:
    now = datetime.now(UTC)
    return Contact(id=id, phone=phone, status=status, created_at=now, updated_at=now)


class TestRecord:
    @pytest.mark.asyncio
    async def test_record_reached(self) -> None:
        writer = AsyncMock()
        writer.update.return_value = _make_contact(42, "+79001111111", status="called")
        service = CallResultService(writer=writer)

        result = await service.record(contact_id=42, reached=True)

        assert isinstance(result, CallResult)
        assert result.contact_id == 42
        assert result.status == "called"
        writer.update.assert_awaited_once_with(42, {"status": "called"})

    @pytest.mark.asyncio
    async def test_record_not_reached(self) -> None:
        writer = AsyncMock()
        writer.update.return_value = _make_contact(42, "+79001111111", status="not_reached")
        service = CallResultService(writer=writer)

        result = await service.record(contact_id=42, reached=False)

        assert result.status == "not_reached"
        writer.update.assert_awaited_once_with(42, {"status": "not_reached"})

    @pytest.mark.asyncio
    async def test_propagates_contact_not_found(self) -> None:
        from call_bot.errors import ContactNotFoundError
        writer = AsyncMock()
        writer.update.side_effect = ContactNotFoundError(contact_id=99)
        service = CallResultService(writer=writer)

        with pytest.raises(ContactNotFoundError):
            await service.record(contact_id=99, reached=True)
```

**Step 2: Run test to verify it fails**

Run: `uv run pytest tests/services/test_call_result_service.py -v`
Expected: FAIL (module not found)

**Step 3: Implement CallResultService**

Create `call_bot/services/call_result_service.py`:
```python
"""Call result service -- records call outcomes."""

import structlog

from call_bot.services.protocols import ContactWriter
from call_bot.services.results import CallResult

logger = structlog.get_logger(__name__)


class CallResultService:
    """Records the outcome of a trainee's call to a contact."""

    __slots__ = ("_writer",)

    def __init__(self, writer: ContactWriter) -> None:
        self._writer = writer

    async def record(self, *, contact_id: int, reached: bool) -> CallResult:
        """Record whether the contact was reached.

        Raises ContactNotFoundError if contact doesn't exist.
        """
        status = "called" if reached else "not_reached"
        contact = await self._writer.update(contact_id, {"status": status})
        logger.info("call_result_recorded", contact_id=contact.id, status=status)
        return CallResult(contact_id=contact.id, status=status)
```

**Step 4: Run tests**

Run: `uv run pytest tests/services/test_call_result_service.py -v`
Expected: all pass

### Task 6: ImportService

**Files:**
- Create: `call_bot/services/import_service.py`
- Test: `tests/services/test_import_service.py`

**Step 1: Write failing tests**

Create `tests/services/test_import_service.py`:
```python
"""Tests for ImportService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import ImportValidationError
from call_bot.services.import_service import ImportService
from call_bot.services.results import ImportResult


def _csv_bytes(lines: list[str]) -> bytes:
    """Helper to create CSV bytes from lines."""
    return "\n".join(lines).encode("utf-8")


class TestImportCsv:
    @pytest.mark.asyncio
    async def test_import_minimal_csv(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 2
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", "+79001111111", "+79002222222"])
        result = await service.import_csv(csv)

        assert isinstance(result, ImportResult)
        assert result.total == 2
        assert result.imported == 2
        assert result.skipped == 0

    @pytest.mark.asyncio
    async def test_import_with_optional_fields(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes([
            "phone,name,city,age",
            "+79001111111,Anna,Moscow,28",
        ])
        result = await service.import_csv(csv)

        assert result.imported == 1
        # Verify the row dict passed to bulk_insert
        call_args = writer.bulk_insert.call_args[0][0]
        assert call_args[0]["name"] == "Anna"
        assert call_args[0]["city"] == "Moscow"
        assert call_args[0]["age"] == 28

    @pytest.mark.asyncio
    async def test_skips_duplicates(self) -> None:
        from datetime import UTC, datetime
        from call_bot.models.contact import Contact
        now = datetime.now(UTC)
        existing = Contact(
            id=1, phone="+79001111111", created_at=now, updated_at=now,
        )
        reader = AsyncMock()
        writer = AsyncMock()
        # First phone exists, second doesn't
        reader.get_by_phone.side_effect = [existing, None]
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", "+79001111111", "+79002222222"])
        result = await service.import_csv(csv)

        assert result.total == 2
        assert result.imported == 1
        assert result.skipped == 1

    @pytest.mark.asyncio
    async def test_skips_csv_duplicates_within_file(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", "+79001111111", "+79001111111"])
        result = await service.import_csv(csv)

        assert result.total == 2
        assert result.imported == 1
        assert result.skipped == 1

    @pytest.mark.asyncio
    async def test_raises_on_missing_phone_column(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["name,city", "Anna,Moscow"])
        with pytest.raises(ImportValidationError, match="phone"):
            await service.import_csv(csv)

    @pytest.mark.asyncio
    async def test_raises_on_empty_csv(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        service = ImportService(reader=reader, writer=writer)

        with pytest.raises(ImportValidationError, match="[Ee]mpty"):
            await service.import_csv(b"")

    @pytest.mark.asyncio
    async def test_strips_formula_injection(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone,name", "+79001111111,=SUM(A1)"])
        await service.import_csv(csv)

        call_args = writer.bulk_insert.call_args[0][0]
        assert not call_args[0]["name"].startswith("=")

    @pytest.mark.asyncio
    async def test_normalizes_phone(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone", " +7 900 111 11 11 "])
        await service.import_csv(csv)

        call_args = writer.bulk_insert.call_args[0][0]
        assert call_args[0]["phone"] == "+79001111111"
        reader.get_by_phone.assert_awaited_once_with("+79001111111")

    @pytest.mark.asyncio
    async def test_skips_row_with_empty_phone(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(["phone,name", ",Anna", "+79001111111,Maria"])
        result = await service.import_csv(csv)

        assert result.total == 2
        assert result.imported == 1
        assert len(result.errors) == 1

    @pytest.mark.asyncio
    async def test_integer_fields_parsed(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes([
            "phone,age,height,weight,children_count",
            "+79001111111,28,170,60,2",
        ])
        await service.import_csv(csv)

        row = writer.bulk_insert.call_args[0][0][0]
        assert row["age"] == 28
        assert row["height"] == 170
        assert row["weight"] == 60
        assert row["children_count"] == 2

    @pytest.mark.asyncio
    async def test_boolean_field_parsed(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes([
            "phone,has_cesarean",
            "+79001111111,true",
        ])
        await service.import_csv(csv)

        row = writer.bulk_insert.call_args[0][0][0]
        assert row["has_cesarean"] is True
```

**Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/services/test_import_service.py -v`
Expected: FAIL (module not found)

**Step 3: Implement ImportService**

Create `call_bot/services/import_service.py`:
```python
"""Import service -- parses CSV and bulk-inserts contacts."""

import csv
import io
import re

import structlog

from call_bot.errors import ImportValidationError
from call_bot.services.protocols import ContactReader, ContactWriter
from call_bot.services.results import ImportResult

logger = structlog.get_logger(__name__)

_FORMULA_CHARS = frozenset("=+\-@\t\r")

_VALID_COLUMNS: frozenset[str] = frozenset({
    "phone", "name", "city", "age", "height", "weight",
    "children_count", "has_cesarean", "blood_type", "source",
})

_INT_FIELDS: frozenset[str] = frozenset({
    "age", "height", "weight", "children_count",
})


class ImportService:
    """Parses CSV, deduplicates, and bulk-inserts contacts."""

    __slots__ = ("_reader", "_writer")

    def __init__(self, reader: ContactReader, writer: ContactWriter) -> None:
        self._reader = reader
        self._writer = writer

    async def import_csv(self, content: bytes) -> ImportResult:
        """Parse CSV content and insert new contacts.

        Raises ImportValidationError if CSV is empty or missing phone column.
        """
        text = content.decode("utf-8-sig").strip()
        if not text:
            raise ImportValidationError("Empty CSV file")

        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None or "phone" not in reader.fieldnames:
            raise ImportValidationError(
                "CSV must contain a 'phone' column",
            )

        rows_to_insert: list[dict[str, object]] = []
        seen_phones: set[str] = set()
        total = 0
        skipped = 0
        errors: list[str] = []

        for row_num, row in enumerate(reader, start=2):
            total += 1
            phone = _normalize_phone(row.get("phone", ""))
            if not phone:
                errors.append(f"Row {row_num}: empty phone")
                continue

            # Dedup within file
            if phone in seen_phones:
                skipped += 1
                continue
            seen_phones.add(phone)

            # Dedup against DB
            existing = await self._reader.get_by_phone(phone)
            if existing is not None:
                skipped += 1
                continue

            parsed = _parse_row(row, phone)
            rows_to_insert.append(parsed)

        imported = 0
        if rows_to_insert:
            imported = await self._writer.bulk_insert(rows_to_insert)

        logger.info(
            "csv_imported",
            total=total,
            imported=imported,
            skipped=skipped,
            errors=len(errors),
        )
        return ImportResult(
            total=total,
            imported=imported,
            skipped=skipped,
            errors=errors,
        )


def _normalize_phone(raw: str) -> str:
    """Strip spaces from phone, return empty string if invalid."""
    return re.sub(r"\s", "", raw.strip())


def _sanitize(value: str) -> str:
    """Strip leading formula-injection characters."""
    while value and value[0] in _FORMULA_CHARS:
        value = value[1:]
    return value.strip()


def _parse_row(row: dict[str, str], phone: str) -> dict[str, object]:
    """Convert a CSV row dict to a clean insert dict."""
    result: dict[str, object] = {"phone": phone}

    for col, raw_value in row.items():
        col = col.strip().lower()
        if col == "phone" or col not in _VALID_COLUMNS:
            continue

        value = _sanitize(raw_value.strip())
        if not value:
            continue

        if col in _INT_FIELDS:
            result[col] = int(value)
        elif col == "has_cesarean":
            result[col] = value.lower() in ("true", "1", "yes", "да")
        else:
            result[col] = value

    return result
```

**Step 4: Run tests**

Run: `uv run pytest tests/services/test_import_service.py -v`
Expected: all pass

---

## Final verification

### Task 7: Run full test suite + lint

**Step 1: Run all tests**

Run: `uv run pytest -v`
Expected: all pass (existing + new)

**Step 2: Run post-work commands**

Run `/lint`, `/test`, `/test-quality`, `/audit`, `/commit`, `/progress` in order per CLAUDE.md.
