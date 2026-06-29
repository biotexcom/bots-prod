# Phase 11 — Import Service Rework: Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Rewrite ImportService with phonenumbers validation, 21 fail-fast checks, enum-based validation, csv.Sniffer delimiter detection, encoding fallback, and batch deduplication.

**Architecture:** Pipeline of 4 pure functions + 1 async method. `import_csv()` orchestrates: `_decode()` → `_parse_csv()` → `_validate_rows()` → `self._dedup_and_insert()`. Pure functions are module-level, testable without mocks.

**Tech Stack:** phonenumbers, csv.Sniffer, csv.reader, StrEnum, ImportValidationError (fail fast)

---

### Task 1: Add phonenumbers dependency

**Files:**
- Modify: `pyproject.toml:6-15`

**Step 1: Add dependency**

In `pyproject.toml`, add `"phonenumbers>=8.13.0"` to the `dependencies` list after `"pydantic-settings>=2.13.1"`.

**Step 2: Install**

Run: `uv sync`

**Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "deps: add phonenumbers for phone validation"
```

---

### Task 2: Add BloodType, City, CesareanCount enums

**Files:**
- Modify: `call_bot/models/enums.py`
- Test: `tests/models/test_enums.py`

**Step 1: Write the failing test**

Create `tests/models/test_enums.py`:

```python
"""Tests for StrEnum models."""

from call_bot.models.enums import BloodType, CesareanCount, City


class TestBloodType:
    def test_all_values(self) -> None:
        values = set(BloodType)
        assert values == {
            "I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-", "не знаю",
        }

    def test_membership(self) -> None:
        assert "I+" in set(BloodType)
        assert "V+" not in set(BloodType)


class TestCity:
    def test_count(self) -> None:
        assert len(City) == 14

    def test_tashkent(self) -> None:
        assert City.TASHKENT == "Ташкент"

    def test_karakalpakstan(self) -> None:
        assert City.KARAKALPAKSTAN == "Каракалпакстан"


class TestCesareanCount:
    def test_all_values(self) -> None:
        values = set(CesareanCount)
        assert values == {"0", "1", "2", "больше"}
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_enums.py -v`
Expected: FAIL — `ImportError: cannot import name 'BloodType'`

**Step 3: Write implementation**

Add to `call_bot/models/enums.py` after `ManagerRole`:

```python
class BloodType(StrEnum):
    """Blood type values stored in contacts."""

    I_POS = "I+"
    I_NEG = "I-"
    II_POS = "II+"
    II_NEG = "II-"
    III_POS = "III+"
    III_NEG = "III-"
    IV_POS = "IV+"
    IV_NEG = "IV-"
    UNKNOWN = "не знаю"


class City(StrEnum):
    """Uzbekistan regions stored in contacts."""

    TASHKENT = "Ташкент"
    ANDIJAN = "Андижанская"
    BUKHARA = "Бухарская"
    JIZZAKH = "Джизакская"
    KASHKADARYA = "Кашкадарьинская"
    NAVOI = "Навоийская"
    NAMANGAN = "Наманганская"
    SAMARKAND = "Самаркандская"
    SURKHANDARYA = "Сурхандарьинская"
    SYRDARYA = "Сырдарьинская"
    TASHKENT_REGION = "Ташкентская"
    FERGANA = "Ферганская"
    KHOREZM = "Хорезмская"
    KARAKALPAKSTAN = "Каракалпакстан"


class CesareanCount(StrEnum):
    """Cesarean count values stored in contacts."""

    ZERO = "0"
    ONE = "1"
    TWO = "2"
    MORE = "больше"
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_enums.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/models/enums.py tests/models/test_enums.py
git commit -m "feat: add BloodType, City, CesareanCount enums"
```

---

### Task 3: Add `get_existing_phones` to protocol and repository

**Files:**
- Modify: `call_bot/services/protocols.py:14-21`
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/repositories/test_contact_repo.py` (if exists, add test)

**Step 1: Add method to ContactReader protocol**

In `call_bot/services/protocols.py`, add to `ContactReader` after `get_by_phone`:

```python
async def get_existing_phones(self, phones: list[str]) -> set[str]: ...
```

**Step 2: Write the failing test**

Add to `tests/services/test_import_service.py` (or create a separate test — we'll test it via import service in Task 6). For now, add a unit test for the repo method.

Create `tests/repositories/test_contact_repo_unit.py`:

```python
"""Unit tests for ContactRepository.get_existing_phones."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.repositories.contact_repo import ContactRepository


class TestGetExistingPhones:
    @pytest.mark.asyncio
    async def test_returns_matching_phones(self) -> None:
        client = AsyncMock()
        repo = ContactRepository(client)
        table = MagicMock()
        client.schema.return_value.table.return_value = table
        table.select.return_value.in_.return_value.execute = AsyncMock(
            return_value=MagicMock(data=[{"phone": "+998901111111"}]),
        )
        result = await repo.get_existing_phones(["+998901111111", "+998902222222"])
        assert result == {"+998901111111"}

    @pytest.mark.asyncio
    async def test_empty_list_returns_empty_set(self) -> None:
        client = AsyncMock()
        repo = ContactRepository(client)
        result = await repo.get_existing_phones([])
        assert result == set()
```

**Step 3: Run test to verify it fails**

Run: `pytest tests/repositories/test_contact_repo_unit.py -v`
Expected: FAIL — `AttributeError: 'ContactRepository' object has no attribute 'get_existing_phones'`

**Step 4: Write implementation**

Add to `call_bot/repositories/contact_repo.py` after `get_by_phone`:

```python
async def get_existing_phones(self, phones: list[str]) -> set[str]:
    """Check which phones already exist in DB. Returns set of existing phones."""
    if not phones:
        return set()
    response = await self._table().select("phone").in_("phone", phones).execute()
    return {row["phone"] for row in response.data}
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/repositories/test_contact_repo_unit.py -v`
Expected: PASS

**Step 6: Commit**

```bash
git add call_bot/services/protocols.py call_bot/repositories/contact_repo.py tests/repositories/test_contact_repo_unit.py
git commit -m "feat: add get_existing_phones to ContactReader and ContactRepository"
```

---

### Task 4: Simplify ImportResult (remove errors field)

**Files:**
- Modify: `call_bot/services/results.py:7-13`
- Modify: `call_bot/templates/messages.py:71-83` — update `AdminTemplates.import_result()`
- Modify: `call_bot/features/admin_upload/__init__.py:83-90` — remove errors from template call
- Modify: existing tests that reference `result.errors`

**Step 1: Update ImportResult**

In `call_bot/services/results.py`, remove `errors: list[str]` from `ImportResult`:

```python
@dataclass(frozen=True, slots=True)
class ImportResult:
    """Result of CSV import operation."""

    total: int
    imported: int
    skipped: int
```

**Step 2: Update AdminTemplates.import_result()**

In `call_bot/templates/messages.py`, remove `errors` param:

```python
@staticmethod
def import_result(
    *,
    total: int,
    imported: int,
    skipped: int,
) -> str:
    lines = [f"\u2705 Импорт: {imported} новых"]
    if skipped:
        lines.append(f"\u23ed Уже в базе: {skipped}")
    return "\n".join(lines)
```

**Step 3: Update admin_upload handler**

In `call_bot/features/admin_upload/__init__.py`, update the `handle_csv_upload` to remove `errors` from template call:

```python
await message.answer(
    AdminTemplates.import_result(
        total=result.total,
        imported=result.imported,
        skipped=result.skipped,
    ),
)
```

Also remove `error_count=len(result.errors)` from the logger call above. Replace with just:

```python
logger.info(
    "csv_import_completed",
    total=result.total,
    imported=result.imported,
    skipped=result.skipped,
)
```

**Step 4: Fix existing tests**

In `tests/services/test_import_service.py`, update all assertions that reference `result.errors` — remove them. Tests that check `len(result.errors) == 1` will need rework in Task 6 (fail fast means error = exception, not list).

For now, just remove references to `errors` field so existing tests compile. Tests for the new behavior come in Tasks 5–6.

**Step 5: Run tests**

Run: `pytest tests/ -v`
Expected: PASS (some import service tests may need adjustment)

**Step 6: Commit**

```bash
git add call_bot/services/results.py call_bot/templates/messages.py call_bot/features/admin_upload/__init__.py tests/
git commit -m "refactor: remove errors from ImportResult, update templates and handler"
```

---

### Task 5: Rewrite import_service.py — _decode and _parse_csv

**Files:**
- Rewrite: `call_bot/services/import_service.py`
- Test: `tests/services/test_import_service.py`

**Step 1: Write failing tests for _decode**

Replace content of `tests/services/test_import_service.py` with new tests. Start with decode:

```python
"""Tests for ImportService — Phase 11 rework."""

import pytest

from call_bot.errors import ImportValidationError
from call_bot.services.import_service import _decode


class TestDecode:
    def test_utf8(self) -> None:
        result = _decode("phone\n+998901111111".encode("utf-8"))
        assert "phone" in result

    def test_utf8_bom(self) -> None:
        result = _decode("phone\n+998901111111".encode("utf-8-sig"))
        assert result.startswith("phone")

    def test_windows_1251_fallback(self) -> None:
        result = _decode("phone\n+998901111111".encode("windows-1251"))
        assert "phone" in result

    def test_empty_bytes(self) -> None:
        with pytest.raises(ImportValidationError, match="Пустой файл"):
            _decode(b"")

    def test_whitespace_only(self) -> None:
        with pytest.raises(ImportValidationError, match="Пустой файл"):
            _decode(b"   \n  ")

    def test_undecodable(self) -> None:
        # Bytes that are invalid in both UTF-8 and Windows-1251 are hard to craft,
        # but we can test with bytes that decode but produce empty result
        with pytest.raises(ImportValidationError):
            _decode(b"\x80\x81\x82")
```

**Step 2: Write failing tests for _parse_csv**

```python
from call_bot.services.import_service import _parse_csv


class TestParseCsv:
    def test_comma_delimiter(self) -> None:
        headers, rows = _parse_csv("phone,name\n+998901111111,Anna")
        assert headers == ["phone", "name"]
        assert rows == [["+998901111111", "Anna"]]

    def test_semicolon_delimiter(self) -> None:
        headers, rows = _parse_csv("phone;name\n+998901111111;Anna")
        assert headers == ["phone", "name"]
        assert rows == [["+998901111111", "Anna"]]

    def test_header_normalization(self) -> None:
        headers, _ = _parse_csv("  Phone , NAME \n+998901111111,Anna")
        assert headers == ["phone", "name"]

    def test_duplicate_headers(self) -> None:
        with pytest.raises(ImportValidationError, match="[Дд]убл"):
            _parse_csv("phone,phone\n1,2")

    def test_missing_phone_column(self) -> None:
        with pytest.raises(ImportValidationError, match="phone"):
            _parse_csv("name,city\nAnna,Ташкент")

    def test_unknown_column(self) -> None:
        with pytest.raises(ImportValidationError, match="[Нн]еизвестн"):
            _parse_csv("phone,unknown_col\n+998901111111,x")

    def test_no_data_rows(self) -> None:
        with pytest.raises(ImportValidationError, match="[Нн]ет строк"):
            _parse_csv("phone,name")

    def test_broken_csv(self) -> None:
        # Single field, no structure for Sniffer
        with pytest.raises(ImportValidationError):
            _parse_csv("just some random text without any structure")
```

**Step 3: Run tests to verify they fail**

Run: `pytest tests/services/test_import_service.py::TestDecode tests/services/test_import_service.py::TestParseCsv -v`
Expected: FAIL — `ImportError: cannot import name '_decode'`

**Step 4: Write implementation**

Rewrite `call_bot/services/import_service.py`. Start with imports, constants, `_decode`, `_parse_csv`:

```python
"""Import service -- parses CSV and bulk-inserts contacts."""

import csv
import io

import phonenumbers
import structlog

from call_bot.errors import ImportValidationError
from call_bot.models.enums import BloodType, CesareanCount, City
from call_bot.services.protocols import ContactReader, ContactWriter
from call_bot.services.results import ImportResult

logger = structlog.get_logger(__name__)

_FORMULA_CHARS = frozenset("=+-@\t\r")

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
    },
)

_INT_RANGES: dict[str, tuple[int, int]] = {
    "age": (0, 100),
    "height": (0, 250),
    "weight": (0, 300),
    "children_count": (0, 20),
}

_BLOOD_TYPE_VALUES: frozenset[str] = frozenset(BloodType)
_CITY_VALUES: frozenset[str] = frozenset(City)
_CESAREAN_COUNT_VALUES: frozenset[str] = frozenset(CesareanCount)

_CSV_HINT = (
    "\nФормат CSV:\n"
    "- Обязательно: phone\n"
    "- Опционально: name, city, age, height, weight, "
    "children_count, cesarean_count, blood_type, source"
)


def _error(msg: str, *, row: int | None = None) -> ImportValidationError:
    """Create ImportValidationError with CSV format hint appended."""
    return ImportValidationError(msg + _CSV_HINT, row=row)


def _sanitize(value: str) -> str:
    """Strip leading formula-injection characters."""
    while value and value[0] in _FORMULA_CHARS:
        value = value[1:]
    return value.strip()


def _decode(content: bytes) -> str:
    """Decode bytes to str. Try UTF-8, then Windows-1251. Checks 1-3."""
    if not content or not content.strip():
        raise _error("Пустой файл")
    for encoding in ("utf-8-sig", "windows-1251"):
        try:
            text = content.decode(encoding).strip()
            if text:
                return text
        except (UnicodeDecodeError, ValueError):
            continue
    raise _error("Не удалось определить кодировку файла")


def _parse_csv(text: str) -> tuple[list[str], list[list[str]]]:
    """Parse CSV text into headers and rows. Checks 4-10."""
    try:
        dialect = csv.Sniffer().sniff(text, delimiters=",;")
    except csv.Error:
        raise _error("Не удалось разобрать CSV — проверьте формат файла")

    reader = csv.reader(io.StringIO(text), dialect)
    all_rows = list(reader)

    if not all_rows:
        raise _error("Пустой файл")

    # Check 6: normalize headers
    headers = [h.strip().lower() for h in all_rows[0]]

    # Check 7: duplicate headers
    if len(headers) != len(set(headers)):
        seen: set[str] = set()
        for h in headers:
            if h in seen:
                raise _error(f"Дублирующееся название колонки: {h}")
            seen.add(h)

    # Check 8: phone required
    if "phone" not in headers:
        raise _error("Нет обязательной колонки phone")

    # Check 9: unknown columns
    unknown = set(headers) - _VALID_COLUMNS
    if unknown:
        raise _error(f"Неизвестная колонка: {', '.join(sorted(unknown))}")

    # Check 10: no data rows
    data_rows = all_rows[1:]
    if not data_rows:
        raise _error("Нет строк данных — только заголовки")

    return headers, data_rows
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/services/test_import_service.py::TestDecode tests/services/test_import_service.py::TestParseCsv -v`
Expected: PASS

**Step 6: Commit**

```bash
git add call_bot/services/import_service.py tests/services/test_import_service.py
git commit -m "feat: implement _decode and _parse_csv with checks 1-10"
```

---

### Task 6: Implement _validate_rows (checks 11–21)

**Files:**
- Modify: `call_bot/services/import_service.py`
- Test: `tests/services/test_import_service.py`

**Step 1: Write failing tests**

Add to `tests/services/test_import_service.py`:

```python
from call_bot.services.import_service import _validate_rows


class TestValidateRows:
    def test_valid_minimal(self) -> None:
        headers = ["phone"]
        rows = [["+998901234567"]]
        result = _validate_rows(headers, rows)
        assert len(result) == 1
        assert result[0]["phone"] == "+998901234567"

    def test_valid_full(self) -> None:
        headers = ["phone", "name", "city", "age", "height", "weight",
                   "children_count", "cesarean_count", "blood_type", "source"]
        rows = [["+998901234567", "Anna", "Ташкент", "25", "170", "60",
                 "2", "1", "I+", "web"]]
        result = _validate_rows(headers, rows)
        assert result[0]["name"] == "Anna"
        assert result[0]["age"] == 25
        assert result[0]["city"] == "Ташкент"

    def test_wrong_column_count(self) -> None:
        with pytest.raises(ImportValidationError, match="Строка 2"):
            _validate_rows(["phone", "name"], [["+998901234567"]])

    def test_empty_phone(self) -> None:
        with pytest.raises(ImportValidationError, match="phone пуст"):
            _validate_rows(["phone"], [[""]])

    def test_invalid_phone(self) -> None:
        with pytest.raises(ImportValidationError, match="phone"):
            _validate_rows(["phone"], [["not-a-phone"]])

    def test_duplicate_phone_in_file(self) -> None:
        with pytest.raises(ImportValidationError, match="дубл"):
            _validate_rows(["phone"], [["+998901234567"], ["+998901234567"]])

    def test_int_field_not_number(self) -> None:
        with pytest.raises(ImportValidationError, match="age"):
            _validate_rows(["phone", "age"], [["+998901234567", "abc"]])

    def test_int_field_fractional(self) -> None:
        with pytest.raises(ImportValidationError, match="age"):
            _validate_rows(["phone", "age"], [["+998901234567", "25.5"]])

    def test_int_field_out_of_range(self) -> None:
        with pytest.raises(ImportValidationError, match="age.*0–100"):
            _validate_rows(["phone", "age"], [["+998901234567", "150"]])

    def test_invalid_blood_type(self) -> None:
        with pytest.raises(ImportValidationError, match="blood_type"):
            _validate_rows(["phone", "blood_type"], [["+998901234567", "V+"]])

    def test_invalid_city(self) -> None:
        with pytest.raises(ImportValidationError, match="city"):
            _validate_rows(["phone", "city"], [["+998901234567", "Москва"]])

    def test_invalid_cesarean_count(self) -> None:
        with pytest.raises(ImportValidationError, match="cesarean_count"):
            _validate_rows(["phone", "cesarean_count"], [["+998901234567", "3"]])

    def test_name_too_long(self) -> None:
        with pytest.raises(ImportValidationError, match="name.*100"):
            _validate_rows(["phone", "name"], [["+998901234567", "A" * 101]])

    def test_source_too_long(self) -> None:
        with pytest.raises(ImportValidationError, match="source.*20"):
            _validate_rows(["phone", "source"], [["+998901234567", "x" * 21]])

    def test_sanitizes_formula_injection(self) -> None:
        result = _validate_rows(["phone", "name"], [["+998901234567", "=SUM(A1)"]])
        assert not result[0]["name"].startswith("=")

    def test_empty_optional_fields_skipped(self) -> None:
        result = _validate_rows(["phone", "name", "age"], [["+998901234567", "", ""]])
        assert "name" not in result[0]
        assert "age" not in result[0]

    def test_phone_normalized_to_e164(self) -> None:
        result = _validate_rows(["phone"], [["901234567"]])
        assert result[0]["phone"].startswith("+998")
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/services/test_import_service.py::TestValidateRows -v`
Expected: FAIL — `ImportError: cannot import name '_validate_rows'`

**Step 3: Write implementation**

Add to `call_bot/services/import_service.py`:

```python
def _validate_rows(
    headers: list[str],
    rows: list[list[str]],
) -> list[dict[str, object]]:
    """Validate all rows. Fail fast — first error raises. Checks 11-21."""
    result: list[dict[str, object]] = []
    seen_phones: set[str] = set()
    phone_idx = headers.index("phone")

    for row_num, row in enumerate(rows, start=2):
        # Check 11: column count
        if len(row) != len(headers):
            raise _error(
                f"Строка {row_num}: ожидалось {len(headers)} колонок, "
                f"получено {len(row)}",
                row=row_num,
            )

        record: dict[str, object] = {}
        raw = dict(zip(headers, row))

        # Sanitize all values
        for col in raw:
            raw[col] = _sanitize(raw[col])

        # Check 12: phone empty
        phone_raw = raw["phone"]
        if not phone_raw:
            raise _error(f"Строка {row_num}: phone пустой", row=row_num)

        # Check 13: phone invalid
        try:
            parsed_phone = phonenumbers.parse(phone_raw, "UZ")
            if not phonenumbers.is_valid_number(parsed_phone):
                raise ValueError
        except (phonenumbers.NumberParseException, ValueError):
            raise _error(
                f"Строка {row_num}: phone \"{phone_raw}\" — невалидный номер",
                row=row_num,
            )

        phone_e164 = phonenumbers.format_number(
            parsed_phone, phonenumbers.PhoneNumberFormat.E164,
        )

        # Check 14: duplicate phone within file
        if phone_e164 in seen_phones:
            raise _error(
                f"Строка {row_num}: phone \"{phone_e164}\" — дубль внутри файла",
                row=row_num,
            )
        seen_phones.add(phone_e164)
        record["phone"] = phone_e164

        # Validate optional fields
        for col, value in raw.items():
            if col == "phone" or not value:
                continue

            # Checks 15-16: int fields
            if col in _INT_RANGES:
                if "." in value:
                    raise _error(
                        f"Строка {row_num}: {col} \"{value}\" — должно быть целое число",
                        row=row_num,
                    )
                try:
                    int_val = int(value)
                except ValueError:
                    raise _error(
                        f"Строка {row_num}: {col} \"{value}\" — не число",
                        row=row_num,
                    )
                lo, hi = _INT_RANGES[col]
                if not (lo <= int_val <= hi):
                    raise _error(
                        f"Строка {row_num}: {col} \"{value}\" — допустимо {lo}–{hi}",
                        row=row_num,
                    )
                record[col] = int_val
                continue

            # Check 17: blood_type
            if col == "blood_type":
                if value not in _BLOOD_TYPE_VALUES:
                    raise _error(
                        f"Строка {row_num}: blood_type \"{value}\" — "
                        f"допустимо: {', '.join(sorted(_BLOOD_TYPE_VALUES))}",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Check 18: city
            if col == "city":
                if value not in _CITY_VALUES:
                    raise _error(
                        f"Строка {row_num}: city \"{value}\" — "
                        f"допустимо: {', '.join(sorted(_CITY_VALUES))}",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Check 19: cesarean_count
            if col == "cesarean_count":
                if value not in _CESAREAN_COUNT_VALUES:
                    raise _error(
                        f"Строка {row_num}: cesarean_count \"{value}\" — "
                        f"допустимо: {', '.join(sorted(_CESAREAN_COUNT_VALUES))}",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Check 20: name length
            if col == "name":
                if len(value) > 100:
                    raise _error(
                        f"Строка {row_num}: name — максимум 100 символов",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Check 21: source length
            if col == "source":
                if len(value) > 20:
                    raise _error(
                        f"Строка {row_num}: source — максимум 20 символов",
                        row=row_num,
                    )
                record[col] = value
                continue

        result.append(record)

    return result
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/services/test_import_service.py::TestValidateRows -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/services/import_service.py tests/services/test_import_service.py
git commit -m "feat: implement _validate_rows with checks 11-21 (fail fast)"
```

---

### Task 7: Rewrite ImportService class (_dedup_and_insert + import_csv orchestrator)

**Files:**
- Modify: `call_bot/services/import_service.py`
- Test: `tests/services/test_import_service.py`

**Step 1: Write failing tests**

Add to `tests/services/test_import_service.py`:

```python
from unittest.mock import AsyncMock

from call_bot.services.import_service import ImportService
from call_bot.services.results import ImportResult


def _csv_bytes(lines: list[str], encoding: str = "utf-8") -> bytes:
    return "\n".join(lines).encode(encoding)


class TestImportService:
    @pytest.mark.asyncio
    async def test_full_import(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = 2
        service = ImportService(reader=reader, writer=writer)

        content = _csv_bytes(["phone,name", "+998901234567,Anna", "+998901234568,Maria"])
        result = await service.import_csv(content)

        assert isinstance(result, ImportResult)
        assert result.total == 2
        assert result.imported == 2
        assert result.skipped == 0

    @pytest.mark.asyncio
    async def test_skips_db_duplicates(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_existing_phones.return_value = {"+998901234567"}
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        content = _csv_bytes(["phone", "+998901234567", "+998901234568"])
        result = await service.import_csv(content)

        assert result.total == 2
        assert result.imported == 1
        assert result.skipped == 1

    @pytest.mark.asyncio
    async def test_all_duplicates_in_db(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_existing_phones.return_value = {"+998901234567"}
        service = ImportService(reader=reader, writer=writer)

        content = _csv_bytes(["phone", "+998901234567"])
        result = await service.import_csv(content)

        assert result.imported == 0
        assert result.skipped == 1
        writer.bulk_insert.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_windows_1251_encoding(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        content = _csv_bytes(["phone,name", "+998901234567,Анна"], encoding="windows-1251")
        result = await service.import_csv(content)

        assert result.imported == 1

    @pytest.mark.asyncio
    async def test_semicolon_delimiter(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        reader.get_existing_phones.return_value = set()
        writer.bulk_insert.return_value = 1
        service = ImportService(reader=reader, writer=writer)

        content = _csv_bytes(["phone;name", "+998901234567;Anna"])
        result = await service.import_csv(content)

        assert result.imported == 1

    @pytest.mark.asyncio
    async def test_fail_fast_raises_not_collects(self) -> None:
        reader = AsyncMock()
        writer = AsyncMock()
        service = ImportService(reader=reader, writer=writer)

        content = _csv_bytes(["phone,age", "+998901234567,abc"])
        with pytest.raises(ImportValidationError, match="age"):
            await service.import_csv(content)

        writer.bulk_insert.assert_not_awaited()
```

**Step 2: Run to verify they fail**

Run: `pytest tests/services/test_import_service.py::TestImportService -v`
Expected: FAIL

**Step 3: Write implementation**

Update `ImportService` class in `call_bot/services/import_service.py`:

```python
class ImportService:
    """Parses CSV, validates, deduplicates, and bulk-inserts contacts."""

    __slots__ = ("_reader", "_writer")

    def __init__(self, reader: ContactReader, writer: ContactWriter) -> None:
        self._reader = reader
        self._writer = writer

    async def import_csv(self, content: bytes) -> ImportResult:
        """Parse CSV, validate all rows (fail fast), dedup against DB, insert."""
        text = _decode(content)
        headers, rows = _parse_csv(text)
        parsed = _validate_rows(headers, rows)
        return await self._dedup_and_insert(parsed)

    async def _dedup_and_insert(self, rows: list[dict[str, object]]) -> ImportResult:
        """Batch-dedup against DB and bulk insert new rows."""
        phones = [str(row["phone"]) for row in rows]
        existing = await self._reader.get_existing_phones(phones)

        new_rows = [r for r in rows if r["phone"] not in existing]
        skipped = len(rows) - len(new_rows)

        imported = 0
        if new_rows:
            imported = await self._writer.bulk_insert(new_rows)

        logger.info(
            "csv_imported",
            total=len(rows),
            imported=imported,
            skipped=skipped,
        )
        return ImportResult(total=len(rows), imported=imported, skipped=skipped)
```

**Step 4: Run tests**

Run: `pytest tests/services/test_import_service.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add call_bot/services/import_service.py tests/services/test_import_service.py
git commit -m "feat: rewrite ImportService with pipeline orchestrator and batch dedup"
```

---

### Task 8: Delete old hypothesis tests, run full suite

**Files:**
- Delete: `tests/services/test_import_service_hypothesis.py`

The old hypothesis tests were written for the lenient (skip-and-continue) behavior. The new fail-fast behavior is fundamentally different. New hypothesis tests will be generated by `/test-quality`.

**Step 1: Delete old hypothesis tests**

```bash
rm tests/services/test_import_service_hypothesis.py
```

**Step 2: Run full test suite**

Run: `pytest tests/ -v`
Expected: ALL PASS

**Step 3: Commit**

```bash
git add -u tests/services/test_import_service_hypothesis.py
git commit -m "chore: remove outdated hypothesis tests for import service"
```

---

### Task 9: Run post-work command sequence

Run the mandatory sequence from CLAUDE.md:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
