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
        raise _error(
            "Не удалось разобрать CSV — проверьте формат файла",
        ) from None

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
        raw = dict(zip(headers, row))

        # Sanitize all values
        for col in raw:
            raw[col] = _sanitize(raw[col])

        # Check 12: phone empty
        phone_raw = raw["phone"]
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
            if col in _INT_RANGES:
                if "." in value:
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" '
                        f"— должно быть целое число",
                        row=row_num,
                    )
                try:
                    int_val = int(value)
                except ValueError:
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" — не число',
                        row=row_num,
                    ) from None
                lo, hi = _INT_RANGES[col]
                if not (lo <= int_val <= hi):
                    raise _error(
                        f'Строка {row_num}: {col} "{value}" '
                        f"— допустимо {lo}\u2013{hi}",
                        row=row_num,
                    )
                record[col] = int_val
                continue

            # Check 17: blood_type
            if col == "blood_type":
                if value not in _BLOOD_TYPE_VALUES:
                    raise _error(
                        f'Строка {row_num}: blood_type "{value}" — '
                        f"допустимо: {', '.join(sorted(_BLOOD_TYPE_VALUES))}",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Check 18: city
            if col == "city":
                if value not in _CITY_VALUES:
                    raise _error(
                        f'Строка {row_num}: city "{value}" — '
                        f"допустимо: {', '.join(sorted(_CITY_VALUES))}",
                        row=row_num,
                    )
                record[col] = value
                continue

            # Check 19: cesarean_count
            if col == "cesarean_count":
                if value not in _CESAREAN_COUNT_VALUES:
                    raise _error(
                        f'Строка {row_num}: cesarean_count "{value}" — '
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

    async def _dedup_and_insert(
        self,
        rows: list[dict[str, object]],
    ) -> ImportResult:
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
