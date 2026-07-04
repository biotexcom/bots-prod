"""IdentitySearchService — one indexed round-trip over passports/DOB/phones
incl. the trash (1c §4.5/§4.8). LabPartnersReader — potential-owned thin
reader of call_bot.lab_partners (boundary: never imports apps.lab)."""

from __future__ import annotations

from datetime import date

import asyncpg
import pytest

from apps.potential.repositories.lab_partners_reader import LabPartnersReader
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.services.identity_search import IdentitySearchService
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]


@pytest.fixture
def pg_pool(test_pool: asyncpg.Pool, cleanup_pg: None) -> asyncpg.Pool:
    _ = cleanup_pg
    return test_pool


async def _contact(pool: asyncpg.Pool, *, name: str = "Анна") -> int:
    c = await create_test_contact_pg(pool, name=name)
    return c.id


async def _set_dob(pool: asyncpg.Pool, cid: int, dob: date) -> None:
    await pool.execute(
        "UPDATE call_bot.contacts SET date_of_birth=$2 WHERE id=$1", cid, dob
    )


async def _add_passport(
    pool: asyncpg.Pool, cid: int, passport_no: str, *, dob: date | None = None
) -> None:
    await PassportRepository(pool).insert(
        contact_id=cid,
        surname="X",
        given_name="Y",
        patronymic=None,
        dob=dob,
        passport_no=passport_no,
        doc_type="international",
        mrz=None,
        telegram_file_id="tg1",
        file_row_id=None,
        created_by=1,
    )


async def _add_phone(pool: asyncpg.Pool, cid: int, phone: str) -> None:
    await pool.execute(
        """
        INSERT INTO call_bot.contact_phones (contact_id, phone)
        VALUES ($1, $2)
        """,
        cid,
        phone,
    )


async def test_exact_passport_hit(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1112223")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1112223", dob=None, phone=None, exclude_contact_id=me
    )
    assert [c.contact_id for c in found] == [other]
    assert found[0].matched_on == ("passport_no",)
    assert found[0].in_trash is False
    assert found[0].name == "Другая"


async def test_dob_only_hit(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="ДР")
    await _set_dob(pg_pool, other, date(2000, 1, 2))
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000",
        dob=date(2000, 1, 2),
        phone=None,
        exclude_contact_id=me,
    )
    assert [c.contact_id for c in found] == [other]
    assert found[0].matched_on == ("dob",)
    assert found[0].dob == date(2000, 1, 2)


async def test_phone_hit_from_trash_flagged(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    # contacts_trash: `id` = the girl's ORIGINAL contact number (non-unique,
    # mig 012); `trash_id` = the surrogate PK the phones FK points at.
    trash_pk: int = await pg_pool.fetchval(
        """
        INSERT INTO call_bot.contacts_trash (id, name, trash_reason)
        VALUES (990001, 'Архивная', 'archived') RETURNING trash_id
        """
    )
    await pg_pool.execute(
        """
        INSERT INTO call_bot.contact_phones_trash (contact_trash_id, phone)
        VALUES ($1, $2)
        """,
        trash_pk,
        "998901234567",
    )
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000",
        dob=None,
        phone="998901234567",
        exclude_contact_id=me,
    )
    assert len(found) == 1
    assert found[0].contact_id == 990001  # the ORIGINAL contact id
    assert found[0].in_trash is True
    assert found[0].matched_on == ("phone",)
    assert found[0].name == "Архивная"
    assert found[0].dob is None  # trash keeps no DOB


async def test_self_excluded(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    await _add_passport(pg_pool, me, "AB9998887")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB9998887", dob=None, phone=None, exclude_contact_id=me
    )
    assert found == []


async def test_two_keys_merge_on_one_contact(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Двойная")
    await _add_passport(pg_pool, other, "AB5556667")
    await _set_dob(pg_pool, other, date(1999, 3, 4))
    await _add_phone(pg_pool, other, "998907654321")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB5556667",
        dob=date(1999, 3, 4),
        phone="998907654321",
        exclude_contact_id=me,
    )
    assert len(found) == 1
    assert found[0].matched_on == ("passport_no", "dob", "phone")


async def test_labs_reader_active_only(pg_pool: asyncpg.Pool) -> None:
    await pg_pool.execute("DELETE FROM call_bot.lab_partner_operators")
    await pg_pool.execute("DELETE FROM call_bot.lab_partners")
    lab_id: int = await pg_pool.fetchval(
        """
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id, board_topic_id, panel)
        VALUES ('Zilola', 'Ташкент', 'uz', -1, 1, 'full') RETURNING id
        """
    )
    await pg_pool.execute(
        """
        INSERT INTO call_bot.lab_partners
            (name, language, group_id, board_topic_id, panel, is_active)
        VALUES ('Dead', 'uz', -2, 2, 'full', false)
        """
    )
    labs = await LabPartnersReader(pg_pool).active_labs()
    assert [(r.id, r.name, r.address) for r in labs] == [(lab_id, "Zilola", "Ташкент")]


async def test_phone_arm_normalizes_human_format(pg_pool: asyncpg.Pool) -> None:
    # The service's whole value-add over raw SQL: "+998 90 123-45-67" must
    # match the stored digit-only form.
    me = await _contact(pg_pool, name="Я")
    other = await _contact(pg_pool, name="Дубль")
    await _add_phone(pg_pool, other, "998901234567")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB0000000",
        dob=None,
        phone="+998 90 123-45-67",
        exclude_contact_id=me,
    )
    assert [c.contact_id for c in found] == [other]
    assert found[0].matched_on == ("phone",)
