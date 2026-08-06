"""IdentitySearchService — one indexed round-trip over passports/DOB/phones
incl. the trash (1c §4.5/§4.8). LabPartnersReader — potential-owned thin
reader of call_bot.lab_partners (boundary: never imports apps.lab)."""

from __future__ import annotations

from datetime import UTC, date, datetime

import asyncpg
import pytest
import structlog.testing

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.repositories.lab_partners_reader import LabPartnersReader
from apps.potential.repositories.passport_repo import PassportRepository
from apps.potential.services.identity_search import (
    IdentitySearchService,
    open_identity_pairs,
)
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
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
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
        phones=[],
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
        phones=["998901234567"],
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
        passport_no="AB9998887", dob=None, phones=[], exclude_contact_id=me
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
        phones=["998907654321"],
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
            (name, address, language, group_id)
        VALUES ('Zilola', 'Ташкент', 'uz', -1) RETURNING id
        """
    )
    await pg_pool.execute(
        """
        INSERT INTO call_bot.lab_partners
            (name, language, group_id, is_active)
        VALUES ('Dead', 'uz', -2, false)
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
        phones=["+998 90 123-45-67"],
        exclude_contact_id=me,
    )
    assert [c.contact_id for c in found] == [other]
    assert found[0].matched_on == ("phone",)


# ---- 1d Task 13: enriched confrontation data + refuted-pair suppression ------


async def _write_link(
    pool: asyncpg.Pool, contact_id: int, other_id: int, *, confirmed: bool
) -> None:
    # The pool's jsonb codec encodes Python objects itself — passing a
    # pre-dumped string would DOUBLE-encode (the 2026-06 reassign prod bug).
    await pool.execute(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, 'contact_link_suspected', $2, 1)
        """,
        contact_id,
        {"other_contact_id": other_id, "confirmed": confirmed},
    )


async def _event(
    pool: asyncpg.Pool, cid: int, etype: str, payload: dict[str, object]
) -> None:
    await pool.execute(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, $2, $3, 1)
        """,
        cid,
        etype,
        payload,
    )


async def test_search_returns_all_phones_and_match(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_phone(pg_pool, other, "998901112233")
    await _add_phone(pg_pool, other, "998907778899")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000",
        dob=None,
        phones=["+998 90 111-22-33"],
        exclude_contact_id=me,
    )
    assert len(found) == 1
    assert set(found[0].phones) == {"998901112233", "998907778899"}
    assert found[0].matched_phone == "998901112233"  # the one that hit


async def test_latest_passport_file_id_returned(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1112223")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
    )
    assert found[0].passport_file_id == "tg1"


async def test_manager_name_and_month(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await pg_pool.execute(
        """
        INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active)
        VALUES (555001, 'Дана', 'manager', true)
        ON CONFLICT DO NOTHING
        """
    )
    await pg_pool.execute(
        "UPDATE call_bot.contacts SET assigned_to=555001, "
        "pipeline_added_at='2026-05-14T10:00:00Z' WHERE id=$1",
        other,
    )
    await _add_passport(pg_pool, other, "AB1112223")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
    )
    assert found[0].manager_name == "Дана"
    assert found[0].owned_since == "2026-05"


async def test_refuted_pair_excluded_both_directions(
    pg_pool: asyncpg.Pool,
) -> None:
    # fix-3 §4.3.2: suppression re-keyed to identity_refuted (the old
    # contact_link_suspected{confirmed:false} key is dead).
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1112223")
    svc = IdentitySearchService(pg_pool)

    await _event(pg_pool, me, "identity_refuted", {"other_contact_id": other})
    found = await svc.search(
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
    )
    assert found == []  # direction me→other

    third = await _contact(pg_pool, name="Третья")
    await _add_passport(pg_pool, third, "CD4445556")
    await _event(pg_pool, third, "identity_refuted", {"other_contact_id": me})
    found = await svc.search(
        passport_no="CD4445556", dob=None, phones=[], exclude_contact_id=me
    )
    assert found == []  # direction other→me


async def test_confirmed_pair_not_excluded(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1112223")
    await _write_link(pg_pool, me, other, confirmed=True)
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
    )
    assert [c.contact_id for c in found] == [other]


async def test_every_found_candidate_is_returned_even_beside_a_passport_hit(
    pg_pool: asyncpg.Pool,
) -> None:
    """№5 (queue §5, owner «чтобы показывал всех — и потолок 10»): the §D-4.12
    ladder is DEAD. A passport-№ hit used to make phone-only rows «noise» and
    drop them in code, so a manager never saw a girl the search had actually
    found. Everyone found is shown; SHE decides."""
    me = await _contact(pg_pool)
    passport_girl = await _contact(pg_pool, name="Паспорт")
    await _add_passport(pg_pool, passport_girl, "AB1112223")
    phone_girl = await _contact(pg_pool, name="Телефон")
    await _add_phone(pg_pool, phone_girl, "998901112233")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1112223",
        dob=None,
        phones=["998901112233"],
        exclude_contact_id=me,
    )
    assert {c.contact_id for c in found} == {passport_girl, phone_girl}


async def test_the_cap_is_ten(pg_pool: asyncpg.Pool) -> None:
    """The cap moves 20 → 10, aligning it with Telegram's 10-photo bound so one
    confrontation message always fits every candidate that has a photo."""
    me = await _contact(pg_pool)
    for i in range(12):
        girl = await _contact(pg_pool, name=f"Дубль {i}")
        await _add_passport(pg_pool, girl, "AB1112223")
    svc = IdentitySearchService(pg_pool)
    with structlog.testing.capture_logs() as logs:
        found = await svc.search(
            passport_no="AB1112223",
            dob=None,
            phones=[],
            exclude_contact_id=me,
        )
    assert len(found) == 10
    completed = [e for e in logs if e["event"] == "identity_search_completed"]
    assert completed and completed[0]["truncated"] is True


# ---- 1d Task 14 (mig conduit/005): passports survive trash --------------------


async def test_trashed_contact_passport_still_found(pg_pool: asyncpg.Pool) -> None:
    # The return-from-trash duplicate is the identity layer's main catch
    # (§D-4.17): FK SET NULL keeps the row; original_contact_id resolves her.
    me = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Ушла в корзину")
    await _add_passport(pg_pool, other, "AB1112223")

    await pg_pool.execute("SELECT call_bot.move_to_trash($1, 'test', 1)", other)

    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
    )
    assert len(found) == 1
    assert found[0].contact_id == other  # the ORIGINAL id
    assert found[0].in_trash is True
    assert "passport_no" in found[0].matched_on


# ---- fix-3 Task 3: the girl's phone LIST + the matched stored number ----------


async def test_phone_arm_matches_any_of_the_girls_numbers(
    pg_pool: asyncpg.Pool,
) -> None:
    girl = await _contact(pg_pool, name="Новая")
    other = await _contact(pg_pool, name="Старая")
    await _add_phone(pg_pool, other, "998901112233")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000",
        dob=None,
        phones=["+998 90 000-00-00", "+998901112233"],
        exclude_contact_id=girl,
    )
    assert [c.contact_id for c in found] == [other]
    assert found[0].matched_on == ("phone",)
    # the ACTUAL number that hit, not the first input
    assert found[0].matched_phone == "998901112233"


async def test_empty_phones_disables_the_phone_arm(pg_pool: asyncpg.Pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_phone(pg_pool, other, "998901112233")
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="ZZ0000000", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found == []


# ---- fix-3 Task 6: suppression re-key + pending flag -------------------------


async def test_refuted_pair_is_suppressed(pg_pool: asyncpg.Pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(pg_pool, girl, "identity_refuted", {"other_contact_id": other})
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found == []


async def test_old_link_suspected_false_no_longer_suppresses(
    pg_pool: asyncpg.Pool,
) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(
        pg_pool,
        girl,
        "contact_link_suspected",
        {"other_contact_id": other, "confirmed": False},
    )
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert [c.contact_id for c in found] == [other]  # dead key no longer hides her


async def test_pending_pair_returned_flagged(pg_pool: asyncpg.Pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(pg_pool, girl, "identity_check_pending", {"other_contact_id": other})
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found[0].pending is True


async def test_pending_cleared_by_newer_resolution(pg_pool: asyncpg.Pool) -> None:
    girl = await _contact(pg_pool)
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1234567")
    await _event(pg_pool, girl, "identity_check_pending", {"other_contact_id": other})
    await _event(
        pg_pool,
        girl,
        "contact_link_suspected",
        {"other_contact_id": other, "confirmed": True},
    )
    svc = IdentitySearchService(pg_pool)
    found = await svc.search(
        passport_no="AB1234567", dob=None, phones=[], exclude_contact_id=girl
    )
    assert found[0].pending is False


# ---- C19 (b): the SQL `pending` and the events fold are ONE source of truth ---


@pytest.mark.parametrize(
    "sequence",
    [
        ["identity_check_pending"],
        ["identity_check_pending", "identity_refuted"],
        ["identity_check_pending", "contact_link_suspected"],
        ["identity_check_pending", "identity_refuted", "identity_check_pending"],
        ["identity_refuted", "identity_check_pending"],
    ],
    ids=["asked", "refuted", "linked", "re-asked", "older-answer"],
)
async def test_the_state_predicate_agrees_with_the_search_sql(
    pg_pool: asyncpg.Pool, sequence: list[str]
) -> None:
    """Two implementations answer «is this pair still open?» — the SQL for the
    search, `open_identity_pairs` for the producer's STATE line. C19 (b) demands
    ONE source of truth, and the only honest way to know they agree is to run
    both over the SAME rows.

    They live in the same module so a reader who changes one sees the other; this
    test is what makes that more than an intention."""
    me = await _contact(pg_pool, name="Я")
    other = await _contact(pg_pool, name="Другая")
    await _add_passport(pg_pool, other, "AB1112223")
    for event_type in sequence:
        await pg_pool.execute(
            "INSERT INTO call_bot.candidate_events (contact_id, event_type, payload) "
            "VALUES ($1, $2, $3)",
            me,
            event_type,
            {"other_contact_id": other, "matched_on": ["passport_no"]},
        )

    found = await IdentitySearchService(pg_pool).search(
        passport_no="AB1112223", dob=None, phones=[], exclude_contact_id=me
    )
    rows = await pg_pool.fetch(
        "SELECT id, event_type, payload FROM call_bot.candidate_events "
        "WHERE contact_id = $1 ORDER BY id",
        me,
    )
    events = [
        CandidateEvent(
            id=r["id"],
            contact_id=me,
            event_type=EventType(r["event_type"]),
            payload=r["payload"],
            created_at=datetime(2026, 8, 6, tzinfo=UTC),
            created_by=None,
        )
        for r in rows
    ]

    sql_says_open = bool(found) and found[0].pending
    fold_says_open = other in open_identity_pairs(events)
    assert sql_says_open == fold_says_open, sequence
