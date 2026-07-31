"""PassportApplyService — the CODE half of `link_by_passport` (1c §4.7).

INSERT the passport row and UPDATE the contact's name/date_of_birth in ONE
short transaction (no external I/O inside); verify the MRZ check digits
non-blocking (a failed check is a ⚠️ warning on the confirm, never an error).
The stored anketa `age` column is NOT touched (plan C9 — display age becomes
DOB-derived via `libs.models.age.display_age`)."""

from __future__ import annotations

import re
from datetime import date

import asyncpg
import structlog

from apps.potential.errors import PassportDobMissingError
from apps.potential.repositories.passport_repo import (
    PassportDocType,
    PassportRepository,
)
from libs.core.mrz import verify_mrz

logger = structlog.get_logger(__name__)

_NAME_PART = re.compile(r"[^\s-]+")


def _title_case_name(name: str) -> str:
    """F2-30 Title Case that only splits on space/hyphen: `str.title()` treats
    the apostrophe as a word boundary and mangles Uzbek oʻ/gʻ names
    (G'ANIYEVA → G'Aniyeva)."""
    return _NAME_PART.sub(lambda m: m.group()[:1].upper() + m.group()[1:].lower(), name)


class PassportApplyService:
    __slots__ = ("_pool", "_repo")

    def __init__(self, pool: asyncpg.Pool, repo: PassportRepository) -> None:
        self._pool = pool
        self._repo = repo

    async def apply(  # noqa: PLR0913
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
    ) -> tuple[int, bool | None]:
        """INSERT passport row; UPDATE contacts SET name=«Фамилия Имя
        [Отчество]», date_of_birth=dob; run verify_mrz(mrz) when mrz is not
        None. Returns (passport_id, mrz_ok) — mrz_ok None when no/unknown-shape
        MRZ."""
        if dob is None:
            # fix-4 §4.9: fail fast — no dob-less row ever reaches the DB (the
            # single choke point for every caller, incl. the reuse/re-read).
            raise PassportDobMissingError(
                f"passport save refused: dob missing (contact {contact_id})"
            )
        # F2-30: MRZ/vision extraction arrives ALL CAPS — normalize ONLY the
        # stored/displayed name (this + `mrz`'s own verify_mrz stay separate;
        # the raw `mrz` string is untouched).
        surname = _title_case_name(surname)
        given_name = _title_case_name(given_name)
        patronymic = _title_case_name(patronymic) if patronymic else patronymic
        name = " ".join(p for p in (surname, given_name, patronymic) if p)
        # F-B7 (live acceptance 2026-07-06): a re-read of the SAME document
        # (same girl, same №, no conflicting DOB) reuses the existing row —
        # a duplicate row per re-send carried no information. A DIFFERENT №
        # (new passport after marriage) still appends normally.
        latest = await self._repo.latest_for_contact(contact_id)
        reuse = (
            latest is not None
            and latest.passport_no == passport_no
            and (latest.dob is None or latest.dob == dob)
        )
        async with self._pool.acquire() as conn, conn.transaction():
            if reuse:
                assert latest is not None  # narrowed by `reuse`
                passport_id = latest.id
                backfill_expiry = latest.expiry_date is None and expiry_date is not None
                if backfill_expiry:
                    # A later read saw what the first could not — fill the gap,
                    # never overwrite a value we already hold.
                    await conn.execute(
                        """
                        UPDATE call_bot.contact_passports
                        SET expiry_date = $1
                        WHERE id = $2 AND expiry_date IS NULL
                        """,
                        expiry_date,
                        passport_id,
                    )
                logger.info(
                    "passport_row_reused",
                    contact_id=contact_id,
                    passport_id=passport_id,
                    expiry_backfilled=backfill_expiry,
                )
            else:
                passport_id = await self._repo.insert(
                    contact_id=contact_id,
                    surname=surname,
                    given_name=given_name,
                    patronymic=patronymic,
                    dob=dob,
                    passport_no=passport_no,
                    doc_type=doc_type,
                    mrz=mrz,
                    telegram_file_id=telegram_file_id,
                    file_row_id=file_row_id,
                    created_by=created_by,
                    expiry_date=expiry_date,
                    conn=conn,
                )
            await conn.execute(
                """
                UPDATE call_bot.contacts
                SET name = $1,
                    -- $2 (dob) is guaranteed non-None by the fail-fast guard
                    -- above (fix-4 §4.9), so this always writes a real date;
                    -- a dob-less read never reaches here (it raised).
                    date_of_birth = $2,
                    updated_at = now()
                WHERE id = $3
                """,
                name,
                dob,
                contact_id,
            )
        mrz_ok: bool | None = None
        if mrz is not None:
            verdict = verify_mrz(mrz)
            mrz_ok = verdict.ok if verdict is not None else None
        logger.info(
            "passport_applied",
            contact_id=contact_id,
            passport_id=passport_id,
            passport_no=passport_no,
            doc_type=doc_type,
            name=name,
            dob=str(dob) if dob else None,
            expiry=str(expiry_date) if expiry_date else None,
            mrz_ok=mrz_ok,
            created_by=created_by,
        )
        return passport_id, mrz_ok
