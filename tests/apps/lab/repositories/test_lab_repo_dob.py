"""lab-dob-cross-check §4.2 — the two reads the DOB belt needs, against real PG.

`contact_dob` is read FRESH at match time on purpose (design §2.1): a snapshot
copy would freeze a passport date the manager later corrects. `arrived_sibling_names`
is ARRIVED-only by the owner's scope ruling (§2.4) — the mix-up question must be
answerable, which it only is while the other girl is physically at the lab.
"""

from __future__ import annotations

from datetime import date

import asyncpg
import pytest

from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.repositories.lab_repo import LabRepository
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def _send(
    repo: LabRepository,
    *,
    lab_id: int = 1,
    contact_id: int | None = None,
) -> int:
    return await repo.create_send(
        lab_id=lab_id,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=contact_id,
    )


async def _contact_with_dob(pool: asyncpg.Pool, dob: date | None, name: str) -> int:
    contact = await create_test_contact_pg(pool, name=name)
    await pool.execute(
        "UPDATE call_bot.contacts SET date_of_birth=$2 WHERE id=$1", contact.id, dob
    )
    return contact.id


async def _set_passport_name(
    pool: asyncpg.Pool, send_id: int, passport_name: str | None
) -> None:
    """`to_jsonb($2::text)` rather than a hand-built `'"…"'::jsonb` literal: the
    pool registers a JSONB codec, so a Python string bound to a jsonb parameter
    is json-encoded a SECOND time and `->>` then yields a name still wearing its
    quotes."""
    await pool.execute(
        "UPDATE call_bot.lab_sends "
        "SET snapshot = jsonb_set(snapshot, '{passport_name}', "
        "coalesce(to_jsonb($2::text), 'null'::jsonb)) WHERE id=$1",
        send_id,
        passport_name,
    )


async def _arrive(pool: asyncpg.Pool, send_id: int, passport_name: str | None) -> None:
    """Put a send in the state the belt looks for: ARRIVED, with a passport name
    on its snapshot. Written straight to the columns — the belt reads them, and
    a full intake round would prove nothing extra about this SQL."""
    await pool.execute(
        "UPDATE call_bot.lab_sends SET status=$2 WHERE id=$1",
        send_id,
        LabSendStatus.ARRIVED.value,
    )
    await _set_passport_name(pool, send_id, passport_name)


# ---- contact_dob -----------------------------------------------------------


async def test_contact_dob_returns_her_date(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    repo = LabRepository(db_pool)
    contact_id = await _contact_with_dob(db_pool, date(1989, 11, 12), "Endirbayeva M")
    send_id = await _send(repo, contact_id=contact_id)

    assert await repo.contact_dob(send_id) == date(1989, 11, 12)


async def test_contact_dob_is_none_when_the_column_is_unset(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    repo = LabRepository(db_pool)
    contact_id = await _contact_with_dob(db_pool, None, "Endirbayeva M")
    send_id = await _send(repo, contact_id=contact_id)

    # None is «no reference», which the matcher reads as «fall back to the
    # name-only rule» — never as «every date mismatches».
    assert await repo.contact_dob(send_id) is None


async def test_contact_dob_is_none_for_a_send_with_no_contact(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    # A pre-1c send carries no contact_id at all; the JOIN yields no row.
    repo = LabRepository(db_pool)
    send_id = await _send(repo, contact_id=None)

    assert await repo.contact_dob(send_id) is None


# ---- arrived_sibling_names -------------------------------------------------


async def test_arrived_sibling_names_returns_another_arrived_girl_of_the_same_lab(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    repo = LabRepository(db_pool)
    mine = await _send(repo)
    hers = await _send(repo)
    await _arrive(db_pool, hers, "Enderbayeva Muslima")

    assert await repo.arrived_sibling_names(mine) == ["Enderbayeva Muslima"]


async def test_arrived_sibling_names_excludes_the_send_itself(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    repo = LabRepository(db_pool)
    mine = await _send(repo)
    await _arrive(db_pool, mine, "Endirbayeva Muslima")

    assert await repo.arrived_sibling_names(mine) == []


async def test_arrived_sibling_names_excludes_an_announced_sibling(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    # The owner's ARRIVED-only ruling (§2.4): the question «did you mix the forms
    # up, both girls are here today» is unanswerable about a girl who has not come.
    repo = LabRepository(db_pool)
    mine = await _send(repo)
    hers = await _send(repo)
    await _set_passport_name(db_pool, hers, "Enderbayeva Muslima")

    assert await repo.arrived_sibling_names(mine) == []


@pytest.mark.parametrize("closed", [LabSendStatus.NO_SHOW, LabSendStatus.CANCELLED])
async def test_arrived_sibling_names_excludes_a_closed_sibling(
    db_pool: asyncpg.Pool,
    cleanup_lab: None,
    cleanup_pg: None,
    closed: LabSendStatus,
) -> None:
    repo = LabRepository(db_pool)
    mine = await _send(repo)
    hers = await _send(repo)
    await _arrive(db_pool, hers, "Enderbayeva Muslima")
    await db_pool.execute(
        "UPDATE call_bot.lab_sends SET status=$2 WHERE id=$1", hers, closed.value
    )

    assert await repo.arrived_sibling_names(mine) == []


async def test_arrived_sibling_names_excludes_a_sibling_of_another_lab(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    # A girl collecting across town cannot have handed her form to this worker.
    repo = LabRepository(db_pool)
    mine = await _send(repo, lab_id=1)
    hers = await _send(repo, lab_id=2)
    await _arrive(db_pool, hers, "Enderbayeva Muslima")

    assert await repo.arrived_sibling_names(mine) == []


async def test_arrived_sibling_names_drops_a_sibling_with_no_passport_name(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    repo = LabRepository(db_pool)
    mine = await _send(repo)
    nameless = await _send(repo)
    named = await _send(repo)
    await _arrive(db_pool, nameless, None)
    await _arrive(db_pool, named, "Enderbayeva Muslima")

    assert await repo.arrived_sibling_names(mine) == ["Enderbayeva Muslima"]


async def test_arrived_sibling_names_is_ordered_by_send_id(
    db_pool: asyncpg.Pool, cleanup_lab: None, cleanup_pg: None
) -> None:
    # The belt reports the FIRST matching sibling, so the order must not be the
    # planner's choice — a matcher test depends on this being deterministic.
    repo = LabRepository(db_pool)
    mine = await _send(repo)
    first = await _send(repo)
    second = await _send(repo)
    await _arrive(db_pool, second, "B Muslima")
    await _arrive(db_pool, first, "A Muslima")

    assert await repo.arrived_sibling_names(mine) == ["A Muslima", "B Muslima"]
