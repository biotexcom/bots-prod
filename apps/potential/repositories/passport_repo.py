"""PassportRepository — call_bot.contact_passports (mig conduit/003, 1c §4.7).

A passport LIST per contact (re-issue ≠ conflict); the newest row is
"current". `doc_type` is a closed set coerced at the DB boundary — an
out-of-set value FAILS LOUD (add-member-first discipline, cf. 1b C4)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, cast, get_args

import asyncpg

type PassportDocType = Literal["id_card", "booklet", "international"]

# Public — the producer tool validates the model-supplied doc_type against
# THIS set (one home for the closed set; the Literal mirrors it).
DOC_TYPES: frozenset[str] = frozenset(get_args(PassportDocType.__value__))

_COLUMNS = (
    "id, contact_id, surname, given_name, patronymic, dob, passport_no, "
    "doc_type, mrz, telegram_file_id, expiry_date, created_at"
)


@dataclass(frozen=True, slots=True)
class PassportRecord:
    id: int
    contact_id: int
    surname: str
    given_name: str
    patronymic: str | None
    dob: date | None
    passport_no: str
    doc_type: PassportDocType
    mrz: str | None
    telegram_file_id: str
    # vision-speed §4.4: the passport's own expiry, as read by the eye. None =
    # UNKNOWN (every pre-vision-speed row), never "does not expire". It warns
    # the manager; it never blocks a send.
    expiry_date: date | None = None
    # None only on hand-built test records; the read path always fills it.
    created_at: datetime | None = None


def _record_from_row(row: asyncpg.Record) -> PassportRecord:
    doc_type = row["doc_type"]
    if doc_type not in DOC_TYPES:
        # Fail loud — a silent fallback would mask corruption; new doc types
        # must be added to the Literal BEFORE a writer emits them.
        msg = f"unknown contact_passports.doc_type: {doc_type!r} (row {row['id']})"
        raise ValueError(msg)
    return PassportRecord(
        id=row["id"],
        contact_id=row["contact_id"],
        surname=row["surname"],
        given_name=row["given_name"],
        patronymic=row["patronymic"],
        dob=row["dob"],
        passport_no=row["passport_no"],
        doc_type=cast(PassportDocType, doc_type),
        mrz=row["mrz"],
        telegram_file_id=row["telegram_file_id"],
        expiry_date=row["expiry_date"],
        created_at=row["created_at"],
    )


class PassportRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def insert(  # noqa: PLR0913
        self,
        *,
        contact_id: int,
        surname: str,
        given_name: str,
        patronymic: str | None,
        dob: date | None,
        passport_no: str,
        doc_type: PassportDocType,
        mrz: str | None,
        telegram_file_id: str,
        file_row_id: int | None,
        created_by: int,
        expiry_date: date | None = None,
        conn: asyncpg.Connection | None = None,
    ) -> int:
        """INSERT one passport row; `conn` lets PassportApplyService run this
        inside its one apply transaction."""
        if doc_type not in DOC_TYPES:
            # Fail loud at the WRITE (annotations don't survive the Any-typed
            # Protocol resolution) — one bad row would otherwise brick every
            # future read of this contact's passports in _record_from_row.
            msg = f"unknown contact_passports.doc_type: {doc_type!r}"
            raise ValueError(msg)
        executor: asyncpg.Connection | asyncpg.Pool = conn or self._pool
        passport_id: int = await executor.fetchval(
            """
            INSERT INTO call_bot.contact_passports
                (contact_id, surname, given_name, patronymic, dob, passport_no,
                 doc_type, mrz, telegram_file_id, expiry_date, file_id,
                 created_by, original_contact_id)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $1)
            RETURNING id
            """,
            contact_id,
            surname,
            given_name,
            patronymic,
            dob,
            passport_no,
            doc_type,
            mrz,
            telegram_file_id,
            expiry_date,
            file_row_id,
            created_by,
        )
        return passport_id

    async def backfill_expiry(
        self,
        passport_id: int,
        expiry_date: date,
        conn: asyncpg.Connection | None = None,
    ) -> None:
        """Fill expiry_date on a reused row — only while still unknown, never
        overwriting a value we already hold; `conn` lets PassportApplyService
        run this inside its one apply transaction."""
        executor: asyncpg.Connection | asyncpg.Pool = conn or self._pool
        await executor.execute(
            """
            UPDATE call_bot.contact_passports
            SET expiry_date = $1
            WHERE id = $2 AND expiry_date IS NULL
            """,
            expiry_date,
            passport_id,
        )

    async def get(self, passport_id: int) -> PassportRecord | None:
        row = await self._pool.fetchrow(
            f"SELECT {_COLUMNS} FROM call_bot.contact_passports WHERE id = $1",
            passport_id,
        )
        return _record_from_row(row) if row else None

    async def latest_for_contact(self, contact_id: int) -> PassportRecord | None:
        row = await self._pool.fetchrow(
            f"""
            SELECT {_COLUMNS} FROM call_bot.contact_passports
            WHERE contact_id = $1
            ORDER BY id DESC
            LIMIT 1
            """,
            contact_id,
        )
        return _record_from_row(row) if row else None

    async def max_id_for_contact(self, contact_id: int) -> int:
        """C7 outcome snapshot: 0 when the contact has no passports."""
        max_id: int = await self._pool.fetchval(
            """
            SELECT COALESCE(MAX(id), 0) FROM call_bot.contact_passports
            WHERE contact_id = $1
            """,
            contact_id,
        )
        return max_id
