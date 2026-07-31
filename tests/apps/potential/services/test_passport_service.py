"""PassportApplyService — insert passport + contact name/DOB in ONE
transaction; MRZ verified non-blocking (1c §4.7 / plan C9)."""

from __future__ import annotations

from datetime import date

import asyncpg
import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.potential.errors import PassportDobMissingError
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.services.passport_service import (
    PassportApplyService,
    _title_case_name,
)
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest.fixture
def pg_pool(test_pool: asyncpg.Pool, cleanup_pg: None) -> asyncpg.Pool:
    _ = cleanup_pg
    return test_pool


async def make_contact_id(pool: asyncpg.Pool, *, name: str | None = None) -> int:
    contact = await create_test_contact_pg(pool, name=name, age=24)
    return contact.id


_TD3_OK = (
    "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\n"
    "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
)
_TD3_TAMPERED = (
    "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\n"
    "L898902C46UTO7408122F1204159ZE184226B<<<<<10"
)


def _service(pool: asyncpg.Pool) -> PassportApplyService:
    return PassportApplyService(pool, PassportRepository(pool))


async def _apply(
    svc: PassportApplyService,
    contact_id: int,
    *,
    mrz: str | None,
    expiry_date: date | None = None,
) -> tuple[int, bool | None]:
    return await svc.apply(
        contact_id=contact_id,
        surname="Каримова",
        given_name="Азиза",
        patronymic="Бахтияровна",
        dob=date(2000, 1, 2),
        passport_no="AB7654321",
        doc_type="id_card",
        mrz=mrz,
        telegram_file_id="tgfile-2",
        file_row_id=None,
        created_by=900001,
        expiry_date=expiry_date,
    )


async def test_a_reused_row_backfills_a_missing_expiry(pg_pool: asyncpg.Pool) -> None:
    # F-B7 reuse branch: the same passport re-read later, this time with an
    # expiry the first read could not see — fill it in, never lose it.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    first, _ = await _apply(svc, cid, mrz=None, expiry_date=None)
    second, _ = await _apply(svc, cid, mrz=None, expiry_date=date(2029, 1, 15))
    assert second == first  # same row reused
    row = await PassportRepository(pg_pool).get(first)
    assert row is not None and row.expiry_date == date(2029, 1, 15)


async def test_a_reused_row_never_overwrites_an_expiry_it_already_holds(
    pg_pool: asyncpg.Pool,
) -> None:
    # The backfill fills a GAP; a later read that saw a different date must not
    # silently rewrite what we already hold.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    first, _ = await _apply(svc, cid, mrz=None, expiry_date=date(2029, 1, 15))
    await _apply(svc, cid, mrz=None, expiry_date=date(2031, 6, 1))
    row = await PassportRepository(pg_pool).get(first)
    assert row is not None and row.expiry_date == date(2029, 1, 15)


async def test_apply_writes_passport_and_contact(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool, name="старое имя")
    svc = _service(pg_pool)
    passport_id, mrz_ok = await _apply(svc, cid, mrz=None)
    assert passport_id > 0
    assert mrz_ok is None  # no MRZ → nothing to verify
    row = await pg_pool.fetchrow(
        "SELECT name, date_of_birth, age FROM call_bot.contacts WHERE id = $1",
        cid,
    )
    assert row is not None
    assert row["name"] == "Каримова Азиза Бахтияровна"
    assert row["date_of_birth"] == date(2000, 1, 2)
    assert row["age"] == 24  # C9 pin: the stored anketa age column is untouched


async def test_apply_name_without_patronymic(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    await svc.apply(
        contact_id=cid,
        surname="Каримова",
        given_name="Азиза",
        patronymic=None,
        dob=date(2000, 1, 2),  # fix-4 §4.9: a dob-less apply now refuses
        passport_no="AB0007777",
        doc_type="booklet",
        mrz=None,
        telegram_file_id="tgfile-3",
        file_row_id=None,
        created_by=900001,
    )
    name = await pg_pool.fetchval(
        "SELECT name FROM call_bot.contacts WHERE id = $1", cid
    )
    assert name == "Каримова Азиза"


async def test_apply_mrz_ok_true_for_specimen(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    _, mrz_ok = await _apply(_service(pg_pool), cid, mrz=_TD3_OK)
    assert mrz_ok is True


async def test_apply_mrz_ok_false_for_tampered(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    _, mrz_ok = await _apply(_service(pg_pool), cid, mrz=_TD3_TAMPERED)
    assert mrz_ok is False


async def test_apply_mrz_unknown_shape_is_none(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    _, mrz_ok = await _apply(_service(pg_pool), cid, mrz="???")
    assert mrz_ok is None


async def test_apply_refuses_dob_none_new_passport(pg_pool: asyncpg.Pool) -> None:
    # fix-4 §4.9 (owner: «нечитаемый паспорт не принимаем»): a dob-less row
    # would let the age gate (contact_passports.dob) and the card
    # (contacts.date_of_birth) diverge.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    with pytest.raises(PassportDobMissingError):
        await svc.apply(
            contact_id=cid,
            surname="Каримова",
            given_name="Азиза",
            patronymic=None,
            dob=None,
            passport_no="AB9999999",
            doc_type="id_card",
            mrz=None,
            telegram_file_id="tgfile-9",
            file_row_id=None,
            created_by=900001,
        )
    count = await pg_pool.fetchval(
        "SELECT count(*) FROM call_bot.contact_passports WHERE contact_id = $1",
        cid,
    )
    assert count == 0  # nothing persisted


async def test_apply_refuses_dob_none_reread_of_known_passport(
    pg_pool: asyncpg.Pool,
) -> None:
    # Deliberate (design §4.9): an unreadable read must not refresh
    # passport freshness either — the re-read path refuses too.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    await _apply(svc, cid, mrz=None)  # seeds AB7654321 with a real dob
    with pytest.raises(PassportDobMissingError):
        await svc.apply(
            contact_id=cid,
            surname="Каримова",
            given_name="Азиза",
            patronymic=None,
            dob=None,
            passport_no="AB7654321",  # the SAME № — the reuse path
            doc_type="id_card",
            mrz=None,
            telegram_file_id="tgfile-2",
            file_row_id=None,
            created_by=900001,
        )


async def test_insert_runs_on_the_transaction_connection() -> None:
    # Atomicity hinges on `conn=conn` being threaded into repo.insert — if a
    # future edit drops it, the INSERT silently runs on the pool OUTSIDE the
    # transaction and the "one apply transaction" docstring becomes a lie.
    from unittest.mock import AsyncMock, MagicMock

    conn = AsyncMock()
    conn.transaction = MagicMock(return_value=AsyncMock())  # async CM
    pool = MagicMock()
    acquire_cm = AsyncMock()
    acquire_cm.__aenter__.return_value = conn
    pool.acquire = MagicMock(return_value=acquire_cm)
    repo = AsyncMock(spec=PassportRepository)
    repo.insert.return_value = 44

    svc = PassportApplyService(pool, repo)
    await svc.apply(
        contact_id=1,
        surname="KARIMOVA",
        given_name="AZIZA",
        patronymic=None,
        dob=date(2000, 1, 2),  # fix-4 §4.9: a dob-less apply now refuses
        passport_no="AB1234567",
        doc_type="international",
        mrz=None,
        telegram_file_id="F",
        file_row_id=None,
        created_by=77,
    )
    assert repo.insert.await_args.kwargs["conn"] is conn


# ---- F-B7 (live acceptance 2026-07-06): same-document re-read reuses the row


async def test_apply_same_passport_reuses_row(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    first_id, _ = await _apply(svc, cid, mrz=None)
    second_id, _ = await _apply(svc, cid, mrz=None)
    assert second_id == first_id
    count = await pg_pool.fetchval(
        "SELECT count(*) FROM call_bot.contact_passports WHERE contact_id=$1", cid
    )
    assert count == 1


# ---- F2-30: Title Case at passport save -------------------------------------


async def test_apply_title_cases_the_stored_name(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    repo = PassportRepository(pg_pool)
    passport_id, _ = await svc.apply(
        contact_id=cid,
        surname="SARTBAYEVA",
        given_name="ULJAN",
        patronymic="ARAPBOYEVNA",
        dob=date(1992, 10, 27),
        passport_no="AC1931575",
        doc_type="id_card",
        mrz=None,
        telegram_file_id="f1",
        file_row_id=None,
        created_by=9,
    )
    row = await repo.get(passport_id)
    assert row is not None
    assert row.surname == "Sartbayeva"
    assert row.given_name == "Uljan"
    assert row.patronymic == "Arapboyevna"
    name = await pg_pool.fetchval(
        "SELECT name FROM call_bot.contacts WHERE id = $1", cid
    )
    assert name == "Sartbayeva Uljan Arapboyevna"


async def test_apply_title_cases_hyphenated_surnames(pg_pool: asyncpg.Pool) -> None:
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    repo = PassportRepository(pg_pool)
    passport_id, _ = await svc.apply(
        contact_id=cid,
        surname="SARTBAYEVA-TESTOVA",
        given_name="ULJAN",
        patronymic=None,
        dob=date(1992, 10, 27),
        passport_no="AC1931576",
        doc_type="id_card",
        mrz=None,
        telegram_file_id="f2",
        file_row_id=None,
        created_by=9,
    )
    row = await repo.get(passport_id)
    assert row is not None
    assert row.surname == "Sartbayeva-Testova"


async def test_apply_title_case_keeps_uzbek_apostrophe_letters_lower(
    pg_pool: asyncpg.Pool,
) -> None:
    # F2-30: `str.title()` treats the apostrophe as a word boundary and would
    # mangle Uzbek oʻ/gʻ names (G'ANIYEVA → G'Aniyeva). Only space/hyphen
    # separate name parts — the letter after ' / ʻ stays lower.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    repo = PassportRepository(pg_pool)
    passport_id, _ = await svc.apply(
        contact_id=cid,
        surname="G'ANIYEVA",
        given_name="O'G'ILOY",
        patronymic="G'ANI QIZI",
        dob=date(1992, 10, 27),
        passport_no="AC1931577",
        doc_type="id_card",
        mrz=None,
        telegram_file_id="f3",
        file_row_id=None,
        created_by=9,
    )
    row = await repo.get(passport_id)
    assert row is not None
    assert row.surname == "G'aniyeva"
    assert row.given_name == "O'g'iloy"
    assert row.patronymic == "G'ani Qizi"


async def test_apply_title_case_does_not_affect_mrz_verification(
    pg_pool: asyncpg.Pool,
) -> None:
    # F2-30 normalizes ONLY the stored/displayed name — the mrz string itself
    # (verified separately by verify_mrz) must be untouched.
    cid = await make_contact_id(pg_pool)
    _, mrz_ok = await _apply(_service(pg_pool), cid, mrz=_TD3_OK)
    assert mrz_ok is True


async def test_apply_different_passport_no_appends(pg_pool: asyncpg.Pool) -> None:
    # A NEW document (e.g. a new passport after marriage) must still append.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    first_id, _ = await _apply(svc, cid, mrz=None)
    second_id, _ = await svc.apply(
        contact_id=cid,
        surname="Каримова",
        given_name="Азиза",
        patronymic="Бахтияровна",
        dob=date(2000, 1, 2),
        passport_no="FB9999999",
        doc_type="international",
        mrz=None,
        telegram_file_id="tgfile-3",
        file_row_id=None,
        created_by=900001,
    )
    assert second_id != first_id
    count = await pg_pool.fetchval(
        "SELECT count(*) FROM call_bot.contact_passports WHERE contact_id=$1", cid
    )
    assert count == 2


# ---- F2-30 property tests (pure helper, no DB) --------------------------------

_uzbek_caps_names = st.text(
    alphabet="ABDEFGHIJKLMNOPQRSTUVXYZ'ʻ- ", min_size=1, max_size=40
)


@given(name=_uzbek_caps_names)
def test_title_case_is_idempotent(name: str) -> None:
    once = _title_case_name(name)
    assert _title_case_name(once) == once


@given(name=_uzbek_caps_names)
def test_title_case_never_capitalizes_after_apostrophe(name: str) -> None:
    # The oʻ/gʻ digraph invariant: a letter directly after ' / ʻ stays lower.
    out = _title_case_name(name)
    for i in range(1, len(out)):
        if out[i - 1] in "'ʻ":
            assert not out[i].isupper()
