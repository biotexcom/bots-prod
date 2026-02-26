"""Import service -- parses CSV and bulk-inserts contacts."""

import csv
import io
import re

import structlog

from call_bot.errors import ImportValidationError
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
        "has_cesarean",
        "blood_type",
        "source",
    }
)

_INT_FIELDS: frozenset[str] = frozenset(
    {
        "age",
        "height",
        "weight",
        "children_count",
    }
)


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
            try:
                result[col] = int(value)
            except ValueError:
                continue
        elif col == "has_cesarean":
            result[col] = value.lower() in ("true", "1", "yes", "да")
        else:
            result[col] = value

    return result
