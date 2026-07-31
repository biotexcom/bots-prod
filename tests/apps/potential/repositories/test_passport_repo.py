"""PassportRepository — contact_passports CRUD (mig call_bot/018, 1c §4.7)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import date

import asyncpg
import pytest

from apps.potential.repositories.passport_repo import PassportRepository

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


async def _insert(
    repo: PassportRepository,
    contact_id: int,
    *,
    passport_no: str = "AB1234567",
    created_by: int = 900001,
) -> int:
    return await repo.insert(
        contact_id=contact_id,
        surname="KARIMOVA",
        given_name="AZIZA",
        patronymic=None,
        dob=date(2000, 1, 2),
        passport_no=passport_no,
        doc_type="international",
        mrz=None,
        telegram_file_id="tgfile-1",
        file_row_id=None,
        created_by=created_by,
    )


async def test_insert_get_roundtrip(
    pg_pool: asyncpg.Pool,
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    cid = await make_contact(id=910001, assigned_to=None)
    repo = PassportRepository(pg_pool)
    pid = await _insert(repo, cid)
    rec = await repo.get(pid)
    assert rec is not None
    assert rec.contact_id == cid
    assert rec.surname == "KARIMOVA"
    assert rec.given_name == "AZIZA"
    assert rec.dob == date(2000, 1, 2)
    assert rec.passport_no == "AB1234567"
    assert rec.doc_type == "international"
    assert rec.telegram_file_id == "tgfile-1"


async def test_insert_and_read_back_the_expiry_date(
    pg_pool: asyncpg.Pool,
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    # vision-speed §4.4: the eye now reads the passport's own expiry date.
    cid = await make_contact(id=910004, assigned_to=None)
    repo = PassportRepository(pg_pool)
    pid = await repo.insert(
        contact_id=cid,
        surname="KARIMOVA",
        given_name="AZIZA",
        patronymic=None,
        dob=date(1998, 4, 12),
        passport_no="AB1234567",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-1",
        file_row_id=None,
        created_by=900001,
        expiry_date=date(2029, 1, 15),
    )
    row = await repo.get(pid)
    assert row is not None and row.expiry_date == date(2029, 1, 15)


async def test_an_absent_expiry_reads_back_as_none(
    pg_pool: asyncpg.Pool,
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    # Every pre-vision-speed row means "unknown", never "no expiry".
    cid = await make_contact(id=910005, assigned_to=None)
    repo = PassportRepository(pg_pool)
    row = await repo.get(await _insert(repo, cid))
    assert row is not None and row.expiry_date is None


async def test_latest_for_contact_returns_newest(
    pg_pool: asyncpg.Pool,
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    cid = await make_contact(id=910002, assigned_to=None)
    repo = PassportRepository(pg_pool)
    await _insert(repo, cid, passport_no="AB0000001")
    newer = await _insert(repo, cid, passport_no="AB0000002")
    rec = await repo.latest_for_contact(cid)
    assert rec is not None
    assert rec.id == newer
    assert rec.passport_no == "AB0000002"


async def test_get_absent_returns_none(pg_pool: asyncpg.Pool) -> None:
    repo = PassportRepository(pg_pool)
    assert await repo.get(999_999_999) is None


async def test_max_id_for_contact_empty_is_zero(
    pg_pool: asyncpg.Pool,
    make_contact: Callable[..., Awaitable[int]],
) -> None:
    cid = await make_contact(id=910003, assigned_to=None)
    repo = PassportRepository(pg_pool)
    assert await repo.max_id_for_contact(cid) == 0
    pid = await _insert(repo, cid)
    assert await repo.max_id_for_contact(cid) == pid


# ---- fail-loud closed set (Post-work review) ---------------------------------


async def test_insert_rejects_unknown_doc_type() -> None:
    # Loud at the WRITE: one bad row would otherwise brick every future read
    # of this contact in _record_from_row (annotations don't survive the
    # Any-typed Protocol resolution).
    from unittest.mock import AsyncMock

    repo = PassportRepository(AsyncMock())
    with pytest.raises(ValueError, match="doc_type"):
        await repo.insert(
            contact_id=1,
            surname="A",
            given_name="B",
            patronymic=None,
            dob=None,
            passport_no="AB1234567",
            doc_type="visa",  # type: ignore[arg-type]
            mrz=None,
            telegram_file_id="F",
            file_row_id=None,
            created_by=1,
        )


def test_record_from_row_rejects_unknown_doc_type() -> None:
    from apps.potential.repositories.passport_repo import _record_from_row

    row = {
        "id": 1,
        "contact_id": 1,
        "surname": "A",
        "given_name": "B",
        "patronymic": None,
        "dob": None,
        "passport_no": "AB1234567",
        "doc_type": "corrupted",
        "mrz": None,
        "telegram_file_id": "F",
    }
    with pytest.raises(ValueError, match="doc_type"):
        _record_from_row(row)  # type: ignore[arg-type]


async def test_insert_fills_original_contact_id(
    pg_pool: asyncpg.Pool,
) -> None:
    # 1d mig conduit/005: original_contact_id survives the FK SET NULL when
    # the girl is trashed — every insert fills it.
    from tests.conftest import create_test_contact_pg

    contact = await create_test_contact_pg(pg_pool, name="Orig")
    pid = await PassportRepository(pg_pool).insert(
        contact_id=contact.id,
        surname="X",
        given_name="Y",
        patronymic=None,
        dob=None,
        passport_no="AB0001112",
        doc_type="international",
        mrz=None,
        telegram_file_id="tg-x",
        file_row_id=None,
        created_by=1,
    )
    original = await pg_pool.fetchval(
        "SELECT original_contact_id FROM call_bot.contact_passports WHERE id=$1",
        pid,
    )
    assert original == contact.id
