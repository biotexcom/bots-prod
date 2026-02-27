# Phase 9 — Contact Rework: `has_cesarean` → `cesarean_count`

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace `has_cesarean (bool)` with `cesarean_count (str)` across the entire codebase — DB, model, services, templates, tests.

**Architecture:** Field rename + type change. Migration converts existing data (`true→"1"`, `false→"0"`, `NULL→NULL`). No new files created — only modifications to existing files.

**Tech Stack:** PostgreSQL (migration), Pydantic (model), pytest + hypothesis (tests)

---

## Task 1: Migration `004_cesarean_count.sql`

**Files:**
- Create: `db/migrations/004_cesarean_count.sql`

**Step 1: Write migration**

```sql
-- 004_cesarean_count.sql
-- Convert has_cesarean (boolean) → cesarean_count (text)
-- Values: '0', '1', '2', 'больше', NULL

BEGIN;

-- 1. Add new column
ALTER TABLE call_bot.contacts ADD COLUMN cesarean_count text;

-- 2. Migrate data: true → '1', false → '0', NULL → NULL
UPDATE call_bot.contacts
SET cesarean_count = CASE
    WHEN has_cesarean = true THEN '1'
    WHEN has_cesarean = false THEN '0'
    ELSE NULL
END;

-- 3. Drop old column
ALTER TABLE call_bot.contacts DROP COLUMN has_cesarean;

COMMIT;
```

**Step 2: Commit**

```
feat: add migration 004_cesarean_count.sql
```

---

## Task 2: Model `contact.py`

**Files:**
- Modify: `call_bot/models/contact.py:25`

**Step 1: Write the failing test**

In `tests/models/test_contact.py`, update `_make_contact` defaults and assertions:

```python
# In _make_contact defaults dict, replace:
#   "has_cesarean": None,
# with:
#   "cesarean_count": None,

# In test_all_fields, replace:
#   has_cesarean=False,
# with:
#   cesarean_count="0",
# and assertion:
#   assert contact.has_cesarean is False
# with:
#   assert contact.cesarean_count == "0"

# In test_optional_fields_default_none, replace:
#   assert contact.has_cesarean is None
# with:
#   assert contact.cesarean_count is None
```

Full updated `tests/models/test_contact.py`:

```python
"""Tests for Contact Pydantic model."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from call_bot.models.contact import Contact

_NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=UTC)


def _make_contact(**overrides: object) -> Contact:
    """Create a Contact with sensible defaults. Override any field."""
    defaults: dict[str, object] = {
        "id": 1,
        "phone": "+79001234567",
        "name": None,
        "city": None,
        "age": None,
        "height": None,
        "weight": None,
        "children_count": None,
        "cesarean_count": None,
        "blood_type": None,
        "source": None,
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestContactCreation:
    def test_minimal_fields(self) -> None:
        """Contact requires only id, phone, created_at, updated_at."""
        contact = _make_contact()
        assert contact.id == 1
        assert contact.phone == "+79001234567"
        assert contact.created_at == _NOW
        assert contact.updated_at == _NOW

    def test_all_fields(self) -> None:
        """Contact can hold all optional fields."""
        contact = _make_contact(
            name="Ivanova Anna",
            city="Moscow",
            age=28,
            height=170,
            weight=60,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
            source="manual",
        )
        assert contact.name == "Ivanova Anna"
        assert contact.city == "Moscow"
        assert contact.age == 28
        assert contact.height == 170
        assert contact.weight == 60
        assert contact.children_count == 1
        assert contact.cesarean_count == "0"
        assert contact.blood_type == "II+"
        assert contact.source == "manual"

    def test_optional_fields_default_none(self) -> None:
        """All optional fields default to None."""
        contact = _make_contact()
        assert contact.name is None
        assert contact.city is None
        assert contact.age is None
        assert contact.height is None
        assert contact.weight is None
        assert contact.children_count is None
        assert contact.cesarean_count is None
        assert contact.blood_type is None
        assert contact.source is None


class TestContactFrozen:
    def test_cannot_modify_field(self) -> None:
        """Frozen model rejects field assignment."""
        contact = _make_contact()
        with pytest.raises(ValidationError):
            contact.phone = "+70000000000"

    def test_cannot_modify_optional_field(self) -> None:
        """Frozen model rejects optional field assignment too."""
        contact = _make_contact(name="Test")
        with pytest.raises(ValidationError):
            contact.name = "Changed"


class TestContactValidation:
    def test_missing_required_field_raises(self) -> None:
        """Missing phone raises ValidationError."""
        with pytest.raises(ValidationError):
            Contact.model_validate({"id": 1, "created_at": _NOW, "updated_at": _NOW})

    def test_wrong_type_raises(self) -> None:
        """Wrong type for id raises ValidationError."""
        with pytest.raises(ValidationError):
            _make_contact(id="not_an_int")

    def test_parses_iso_datetime_string(self) -> None:
        """Pydantic parses ISO datetime strings from Supabase responses."""
        contact = _make_contact(
            created_at="2026-01-15T12:00:00+00:00",
            updated_at="2026-01-15T12:00:00+00:00",
        )
        assert contact.created_at == _NOW
        assert contact.updated_at == _NOW


class TestContactRoundtrip:
    def test_model_dump_roundtrip(self) -> None:
        """Contact survives dict -> model -> dict roundtrip."""
        contact = _make_contact(name="Anna", age=28)
        data = contact.model_dump()
        restored = Contact.model_validate(data)
        assert restored == contact

    def test_model_dump_mode_json(self) -> None:
        """model_dump(mode='json') produces JSON-serializable dict."""
        contact = _make_contact()
        data = contact.model_dump(mode="json")
        assert isinstance(data["created_at"], str)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_contact.py -v`
Expected: FAIL — `Contact` model still has `has_cesarean`, not `cesarean_count`

**Step 3: Update model**

In `call_bot/models/contact.py:25`, replace:
```python
    has_cesarean: bool | None = None
```
with:
```python
    cesarean_count: str | None = None
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_contact.py -v`
Expected: PASS

**Step 5: Commit**

```
feat: rename has_cesarean to cesarean_count in Contact model
```

---

## Task 3: Hypothesis strategies + model property tests

**Files:**
- Modify: `tests/strategies.py:29`
- Modify: `tests/models/test_contact_hypothesis.py:21,36,52`

**Step 1: Add `cesarean_counts` strategy**

In `tests/strategies.py:29`, ADD `cesarean_counts` **below** `booleans_or_none` (keep `booleans_or_none` — still imported by `test_messages_hypothesis.py` until Task 4):
```python
booleans_or_none = st.booleans() | st.none()
cesarean_counts = st.sampled_from(["0", "1", "2", "больше"]) | st.none()
```

**Step 2: Update hypothesis test**

Full updated `tests/models/test_contact_hypothesis.py`:

```python
"""Hypothesis property-based tests for Contact model."""

from datetime import datetime

from hypothesis import given, settings

from call_bot.models.contact import Contact
from tests import strategies as st_mod


@settings(max_examples=50)
@given(
    contact_id=st_mod.contact_ids,
    phone=st_mod.phones,
    name=st_mod.names,
    city=st_mod.cities,
    age=st_mod.ages,
    height=st_mod.heights,
    weight=st_mod.weights,
    children_count=st_mod.children_counts,
    cesarean_count=st_mod.cesarean_counts,
    blood_type=st_mod.blood_types,
    source=st_mod.sources,
    created_at=st_mod.aware_datetimes,
    updated_at=st_mod.aware_datetimes,
)
def test_contact_roundtrip(
    contact_id: int,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    source: str | None,
    created_at: datetime,
    updated_at: datetime,
) -> None:
    """Contact survives model_dump -> model_validate roundtrip for any valid input."""
    contact = Contact(
        id=contact_id,
        phone=phone,
        name=name,
        city=city,
        age=age,
        height=height,
        weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        blood_type=blood_type,
        source=source,
        created_at=created_at,
        updated_at=updated_at,
    )
    restored = Contact.model_validate(contact.model_dump())
    assert restored == contact


@settings(max_examples=50)
@given(phone=st_mod.phones, created_at=st_mod.aware_datetimes)
def test_contact_minimal_always_valid(phone: str, created_at: datetime) -> None:
    """Contact with only required fields is always valid."""
    contact = Contact(
        id=1,
        phone=phone,
        created_at=created_at,
        updated_at=created_at,
    )
    assert contact.phone == phone
    assert contact.name is None
```

**Step 3: Run ALL tests (not just models)**

Run: `pytest -v`
Expected: ALL PASS — `booleans_or_none` still exists so `test_messages_hypothesis.py` imports succeed

**Step 4: Commit**

```
feat: add cesarean_counts strategy, update model hypothesis tests
```

---

## Task 4: Templates `messages.py` + cleanup `booleans_or_none`

**Files:**
- Modify: `call_bot/templates/messages.py:30,47-49`
- Modify: `tests/templates/test_messages.py` (all `has_cesarean` refs)
- Modify: `tests/templates/test_messages_hypothesis.py` (import + all `has_cesarean` refs)
- Modify: `tests/strategies.py:29` (remove `booleans_or_none`, now unused)

**Step 1: Update template tests**

In `tests/templates/test_messages.py`, replace all `has_cesarean=False` → `cesarean_count="0"`, `has_cesarean=None` → `cesarean_count=None`:

```python
"""Tests for manager message templates."""

import dataclasses

from call_bot.templates.messages import ManagerTemplates


class TestManagerTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerTemplates)
        assert ManagerTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_batch_header(self) -> None:
        result = ManagerTemplates.batch_header(count=10)
        assert "10" in result

    def test_batch_header_zero(self) -> None:
        result = ManagerTemplates.batch_header(count=0)
        assert "0" in result

    def test_batch_empty(self) -> None:
        result = ManagerTemplates.batch_empty()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_contact_card(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name="Anna",
            city="Moscow",
            age=28,
            height=170,
            weight=60,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
        )
        assert "+79001234567" in result
        assert "Anna" in result
        assert "Moscow" in result
        assert "28" in result

    def test_contact_card_minimal(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        assert "+79001234567" in result

    def test_contact_card_omits_none_fields(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        lines = result.strip().split("\n")
        assert len(lines) <= 2

    def test_call_result_saved(self) -> None:
        result = ManagerTemplates.call_result_saved(reached=True)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_result_saved_not_reached(self) -> None:
        result = ManagerTemplates.call_result_saved(reached=False)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_result_reached_differs_from_not_reached(self) -> None:
        reached = ManagerTemplates.call_result_saved(reached=True)
        not_reached = ManagerTemplates.call_result_saved(reached=False)
        assert reached != not_reached
```

In `tests/templates/test_messages_hypothesis.py`, replace all `has_cesarean` → `cesarean_count`, `booleans_or_none` → `cesarean_counts`:

```python
"""Property-based tests for ManagerTemplates."""

from hypothesis import given, settings

from call_bot.templates.messages import ManagerTemplates
from tests.strategies import (
    ages,
    blood_types,
    cesarean_counts,
    children_counts,
    cities,
    heights,
    names,
    phones,
    weights,
)


class TestContactCardProperties:
    @given(phone=phones)
    @settings(max_examples=50)
    def test_phone_always_present_in_card(self, phone: str) -> None:
        result = ManagerTemplates.contact_card(
            phone=phone,
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        assert phone in result

    @given(
        phone=phones,
        name=names,
        city=cities,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        cesarean_count=cesarean_counts,
        blood_type=blood_types,
    )
    @settings(max_examples=50)
    def test_card_never_crashes(
        self,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> None:
        result = ManagerTemplates.contact_card(
            phone=phone,
            name=name,
            city=city,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            cesarean_count=cesarean_count,
            blood_type=blood_type,
        )
        assert isinstance(result, str)
        assert len(result) > 0

    @given(
        phone=phones,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        cesarean_count=cesarean_counts,
        blood_type=blood_types,
    )
    @settings(max_examples=50)
    def test_label_present_only_when_field_is_not_none(
        self,
        phone: str,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> None:
        result = ManagerTemplates.contact_card(
            phone=phone,
            name=None,
            city=None,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            cesarean_count=cesarean_count,
            blood_type=blood_type,
        )
        assert ("Возраст:" in result) == (age is not None)
        assert ("Рост:" in result) == (height is not None)
        assert ("Вес:" in result) == (weight is not None)
        assert ("Детей:" in result) == (children_count is not None)
        assert ("Кесарево:" in result) == (cesarean_count is not None)
        assert ("Группа крови:" in result) == (blood_type is not None)
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/templates/ -v`
Expected: FAIL — `ManagerTemplates.contact_card` still has `has_cesarean` parameter

**Step 3: Update template**

In `call_bot/templates/messages.py`, replace:
```python
        has_cesarean: bool | None,
```
with:
```python
        cesarean_count: str | None,
```

And replace the display logic (lines 47-49):
```python
        if has_cesarean is not None:
            text = "Да" if has_cesarean else "Нет"
            lines.append(f"\U0001f3e5 Кесарево: {text}")
```
with:
```python
        if cesarean_count is not None:
            lines.append(f"\U0001f3e5 Кесарево: {cesarean_count}")
```

**Step 4: Remove `booleans_or_none` from strategies**

In `tests/strategies.py:29`, remove:
```python
booleans_or_none = st.booleans() | st.none()
```

This line is now unused — `test_contact_hypothesis.py` uses `cesarean_counts` (Task 3), `test_messages_hypothesis.py` uses `cesarean_counts` (this task).

**Step 5: Run ALL tests**

Run: `pytest -v`
Expected: ALL PASS — no remaining references to `booleans_or_none`

**Step 6: Commit**

```
feat: update templates for cesarean_count, remove booleans_or_none strategy
```

---

## Task 5: Contact card getter

**Files:**
- Modify: `call_bot/features/manager_dialog/windows/contact_card.py:28`
- Modify: `tests/features/test_contact_card.py:27,78`

**Step 1: Update test**

In `tests/features/test_contact_card.py`, replace all `has_cesarean` with `cesarean_count`:

- `_make_contact` defaults: `"has_cesarean": False` → `"cesarean_count": "0"`
- Minimal test: `has_cesarean=None` → `cesarean_count=None`

```python
"""Tests for contact card window getter."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest

from call_bot.errors import ContactNotFoundError
from call_bot.features.manager_dialog.windows.contact_card import (
    contact_card_getter_impl,
)
from call_bot.models.contact import Contact


def _make_contact(**overrides: object) -> Contact:
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "id": 42,
        "phone": "+79001234567",
        "name": "Anna",
        "city": "Moscow",
        "age": 28,
        "height": 170,
        "weight": 60,
        "children_count": 1,
        "cesarean_count": "0",
        "blood_type": "II+",
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestContactCardGetter:
    @pytest.mark.asyncio
    async def test_returns_contact_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert result["phone"] == "+79001234567"
        assert result["name"] == "Anna"
        assert result["city"] == "Moscow"
        assert result["age"] == 28
        assert result["contact_id"] == 42
        reader.get_by_id.assert_awaited_once_with(42)

    @pytest.mark.asyncio
    async def test_builds_card_text_with_all_fields(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert "card_text" in result
        assert "+79001234567" in result["card_text"]
        assert "Anna" in result["card_text"]

    @pytest.mark.asyncio
    async def test_builds_card_text_minimal(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )

        result: dict[str, Any] = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert "+79001234567" in result["card_text"]

    @pytest.mark.asyncio
    async def test_propagates_contact_not_found(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.side_effect = ContactNotFoundError(contact_id=999)

        with pytest.raises(ContactNotFoundError):
            await contact_card_getter_impl(
                contact_id=999,
                reader=reader,
            )

    @pytest.mark.asyncio
    async def test_name_fallback_to_phone_when_none(self) -> None:
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(name=None)

        result = await contact_card_getter_impl(
            contact_id=42,
            reader=reader,
        )

        assert result["name"] == "+79001234567"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: FAIL

**Step 3: Update getter**

In `call_bot/features/manager_dialog/windows/contact_card.py:28`, replace:
```python
        has_cesarean=contact.has_cesarean,
```
with:
```python
        cesarean_count=contact.cesarean_count,
```

**Step 4: Run tests**

Run: `pytest tests/features/test_contact_card.py -v`
Expected: PASS

**Step 5: Commit**

```
feat: update contact card getter for cesarean_count
```

---

## Task 6: Import service

**Files:**
- Modify: `call_bot/services/import_service.py:26,143-144`
- Modify: `tests/services/test_import_service.py:185-201`

**Step 1: Update test**

In `tests/services/test_import_service.py`, rename `test_boolean_field_parsed` → `test_cesarean_count_field_parsed`:

```python
    @pytest.mark.asyncio
    async def test_cesarean_count_field_parsed(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_by_phone.return_value = None
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        csv = _csv_bytes(
            [
                "phone,cesarean_count",
                "+79001111111,2",
            ]
        )
        await service.import_csv(csv)

        row = writer.bulk_insert.call_args[0][0][0]
        assert row["cesarean_count"] == "2"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/services/test_import_service.py::TestImportCsv::test_cesarean_count_field_parsed -v`
Expected: FAIL

**Step 3: Update import service**

In `call_bot/services/import_service.py`:

1. In `_VALID_COLUMNS` (line 26): replace `"has_cesarean"` with `"cesarean_count"`
2. In `_parse_row` (lines 143-144): remove the `elif col == "has_cesarean":` branch entirely (cesarean_count is just a text field, falls through to the `else: result[col] = value` branch)

Updated `_VALID_COLUMNS`:
```python
_VALID_COLUMNS: frozenset[str] = frozenset(
    {
        "phone",
        "name",
        "city",
        "age",
        "height",
        "weight",
        "children_count",
        "cesarean_count",
        "blood_type",
        "source",
    }
)
```

Updated `_parse_row` — remove lines 143-144:
```python
        elif col == "has_cesarean":
            result[col] = value.lower() in ("true", "1", "yes", "да")
```

These lines are simply deleted. The `cesarean_count` field is text, so it falls through to the existing `else: result[col] = value` branch.

**Step 4: Run tests**

Run: `pytest tests/services/test_import_service.py -v`
Expected: PASS

**Step 5: Commit**

```
feat: update import service for cesarean_count
```

---

## Task 7: Test helper `conftest.py`

**Files:**
- Modify: `tests/conftest.py:93,114-115`

**Step 1: Update `create_test_contact`**

In `tests/conftest.py`, replace:
```python
    has_cesarean: bool | None = False,
```
with:
```python
    cesarean_count: str | None = "0",
```

And replace:
```python
    if has_cesarean is not None:
        data["has_cesarean"] = has_cesarean
```
with:
```python
    if cesarean_count is not None:
        data["cesarean_count"] = cesarean_count
```

**Step 2: Run all tests**

Run: `pytest -v`
Expected: PASS (all tests updated in previous tasks)

**Step 3: Commit**

```
feat: update test helpers for cesarean_count
```

---

## Task 8: Final verification

**Step 1: Grep for any remaining `has_cesarean` references in code**

Run: `grep -rn "has_cesarean" call_bot/ tests/ --include="*.py"`
Expected: **No matches** (docs/plans may still reference it — that's fine)

**Step 2: Grep for any remaining `booleans_or_none` references**

Run: `grep -rn "booleans_or_none" tests/ --include="*.py"`
Expected: **No matches**

**Step 3: Clear Hypothesis database**

The field type changed from `bool | None` to `str | None` — cached examples are invalid.

Run: `rm -rf .hypothesis/`

**Step 4: Run full test suite**

Run: `pytest -v`
Expected: All PASS

**Step 5: Run post-work commands**

Per CLAUDE.md (in this exact order, no skipping):
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — write tests, run them, fix failures
3. `/test-quality` — hypothesis + mutmut, verify test quality
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — commit the result
6. `/progress` — update PROGRESS.md
