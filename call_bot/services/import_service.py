"""Import service -- parses CSV and bulk-inserts contacts."""

import csv
import io

import phonenumbers
import structlog

from call_bot.errors import ImportValidationError
from call_bot.models.enums import BloodType, City
from call_bot.models.import_result import ImportResult
from call_bot.repositories.protocols import (
    ContactBulkWriter,
    ContactPhoneBulkWriter,
    ContactPhoneChecker,
)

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
    },
)

_INT_RANGES: dict[str, tuple[int, int]] = {
    "age": (0, 100),
    "height": (0, 250),
    "weight": (0, 300),
    "children_count": (0, 20),
    "cesarean_count": (0, 5),
}

_ENUM_VALIDATORS: dict[str, frozenset[str]] = {
    "blood_type": frozenset(BloodType),
    "city": frozenset(City),
}

_STR_MAX_LEN: dict[str, int] = {
    "name": 100,
}

_CSV_HINT = (
    "\nФормат CSV:\n"
    "- Обязательно: phone\n"
    "- Опционально: name, city, age, height, weight, "
    "children_count, cesarean_count, blood_type"
)


def _error(msg: str, *, row: int | None = None) -> ImportValidationError:
    """Create ImportValidationError with CSV format hint appended."""
    return ImportValidationError(msg + _CSV_HINT, row=row)


_FORMULA_STRIP = "".join(_FORMULA_CHARS)


def _sanitize(value: str) -> str:
    """Strip leading formula-injection characters and surrounding whitespace."""
    result = value.strip()
    while result and result[0] in _FORMULA_CHARS:
        result = result.lstrip(_FORMULA_STRIP).strip()
    return result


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
        # Single-column CSV or no recognizable delimiter — default to comma
        dialect = csv.excel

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
        raise _error(
            f"Неизвестная колонка: {', '.join(sorted(unknown))}",
        )

    # Check 10: no data rows
    data_rows = all_rows[1:]
    if not data_rows:
        raise _error("Нет строк данных — только заголовки")

    return headers, data_rows


def _validate_rows(
    headers: list[str],
    rows: list[list[str]],
) -> list[dict[str, object]]:
    """Validate all rows. Fail fast -- first error raises. Checks 11-21."""
    result: list[dict[str, object]] = []
    seen_phones: set[str] = set()

    for row_num, row in enumerate(rows, start=2):
        # Check 11: column count
        if len(row) != len(headers):
            raise _error(
                f"Строка {row_num}: ожидалось {len(headers)} колонок, "
                f"получено {len(row)}",
                row=row_num,
            )

        record: dict[str, object] = {}
        raw = dict(zip(headers, row, strict=True))

        # Sanitize all values except phone (leading '+' must be preserved)
        phone_raw = raw["phone"].strip()
        for col in raw:
            if col != "phone":
                raw[col] = _sanitize(raw[col])

        # Check 12: phone empty
        if not phone_raw:
            raise _error(
                f"Строка {row_num}: phone пустой",
                row=row_num,
            )

        # Check 13: phone invalid
        try:
            parsed_phone = phonenumbers.parse(phone_raw, "UZ")
            if not phonenumbers.is_valid_number(parsed_phone):
                raise ValueError
        except (phonenumbers.NumberParseException, ValueError):
            raise _error(
                f'Строка {row_num}: phone "{phone_raw}" — невалидный номер',
                row=row_num,
            ) from None

        phone_e164 = phonenumbers.format_number(
            parsed_phone,
            phonenumbers.PhoneNumberFormat.E164,
        )

        # Check 14: duplicate phone within file
        if phone_e164 in seen_phones:
            raise _error(
                f'Строка {row_num}: phone "{phone_e164}" — дубль внутри файла',
                row=row_num,
            )
        seen_phones.add(phone_e164)
        record["phone"] = phone_e164

        # Validate optional fields
        for col, value in raw.items():
            if col == "phone" or not value:
                continue

            # Checks 15-16: int fields
            if (int_range := _INT_RANGES.get(col)) is not None:
                if "." in value:
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" — должно быть целое число',
                        row=row_num,
                    )
                try:
                    int_val = int(value)
                except ValueError:
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" — не число',
                        row=row_num,
                    ) from None
                lo, hi = int_range
                if not (lo <= int_val <= hi):
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" — допустимо {lo}\u2013{hi}',
                        row=row_num,
                    )
                record[col] = int_val
                continue

            # Checks 17-19: enum fields (blood_type, city, cesarean_count)
            if (allowed := _ENUM_VALIDATORS.get(col)) is not None:
                if value not in allowed:
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" — '
                        f"допустимо: {', '.join(sorted(allowed))}",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Checks 20-21: string length fields (name, source)
            if (max_len := _STR_MAX_LEN.get(col)) is not None:
                if len(value) > max_len:
                    raise _error(
                        f"Строка {row_num}: {col} — максимум {max_len} символов",
                        row=row_num,
                    )
                record[col] = value
                continue

        if "name" in record and isinstance(record["name"], str):
            record["name"] = record["name"].title()

        result.append(record)

    return result


class ImportService:
    """Parses CSV, validates, deduplicates, and bulk-inserts contacts."""

    __slots__ = ("_phone_checker", "_phone_writer", "_writer")

    def __init__(
        self,
        phone_checker: ContactPhoneChecker,
        writer: ContactBulkWriter,
        phone_writer: ContactPhoneBulkWriter,
    ) -> None:
        self._phone_checker = phone_checker
        self._writer = writer
        self._phone_writer = phone_writer

    async def import_csv(self, content: bytes) -> ImportResult:
        """Parse CSV, validate all rows (fail fast), dedup against DB, insert."""
        text = _decode(content)
        headers, rows = _parse_csv(text)
        parsed = _validate_rows(headers, rows)
        return await self._dedup_and_insert(parsed)

    async def _dedup_and_insert(
        self,
        rows: list[dict[str, object]],
    ) -> ImportResult:
        """Batch-dedup against DB and bulk insert new rows."""
        phones = [str(row["phone"]) for row in rows]
        existing = await self._phone_checker.get_existing_phones(phones)

        new_rows = [r for r in rows if r["phone"] not in existing]
        skipped = len(rows) - len(new_rows)

        imported = 0
        if new_rows:
            phones_by_index = [str(r["phone"]) for r in new_rows]
            contact_rows = [
                {k: v for k, v in r.items() if k != "phone"} for r in new_rows
            ]
            inserted_ids = await self._writer.bulk_insert(contact_rows)
            imported = len(inserted_ids)

            phone_rows = [
                {
                    "contact_id": cid,
                    "phone": phone,
                    "is_primary": True,
                    "country_code": "UZ",
                }
                for cid, phone in zip(inserted_ids, phones_by_index, strict=True)
            ]
            try:
                phone_count = await self._phone_writer.bulk_insert_phones(
                    phone_rows,
                )
            except Exception:
                logger.exception(
                    "phone_insert_failed_orphan_contacts",
                    orphan_contact_ids=inserted_ids,
                    phone_count=len(phone_rows),
                )
                raise
            if phone_count != len(phone_rows):
                logger.error(
                    "phone_insert_count_mismatch",
                    expected=len(phone_rows),
                    actual=phone_count,
                )

        logger.info(
            "csv_imported",
            total=len(rows),
            imported=imported,
            skipped=skipped,
        )
        return ImportResult(total=len(rows), imported=imported, skipped=skipped)
