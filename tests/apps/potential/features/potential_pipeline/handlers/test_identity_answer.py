"""C19 (a): the buttons ARE the manager's answer.

Owner 2026-08-06: a number press means «this is her» and links that candidate;
«✖️ Совпадений нет» refutes EVERY candidate the message listed, in one
transaction, so the pair is never re-asked. Answering in WORDS keeps working —
the buttons are the fast lane, not the only channel, and the last test here is
what stops a future session from deleting the words path as "replaced".
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import asyncpg
import pytest

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.services.identity_answer_service import IdentityAnswerService
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


@pytest.fixture
def pg_pool(test_pool: asyncpg.Pool, cleanup_pg: None) -> asyncpg.Pool:
    _ = cleanup_pg
    return test_pool


def _service(pool: asyncpg.Pool) -> IdentityAnswerService:
    repo = CandidateEventsRepository(pool)
    return IdentityAnswerService(writer=repo, bulk=repo, events=repo)


async def _contact(pool: asyncpg.Pool, name: str) -> int:
    c = await create_test_contact_pg(pool, name=name)
    return c.id


async def _events(pool: asyncpg.Pool, contact_id: int) -> list[CandidateEvent]:
    rows = await pool.fetch(
        "SELECT id, event_type, payload, created_by FROM call_bot.candidate_events "
        "WHERE contact_id = $1 ORDER BY id",
        contact_id,
    )
    return [
        CandidateEvent(
            id=r["id"],
            contact_id=contact_id,
            event_type=EventType(r["event_type"]),
            payload=r["payload"],
            created_at=datetime(2026, 8, 6, tzinfo=UTC),
            created_by=r["created_by"],
        )
        for r in rows
    ]


def _of_type(events: list[CandidateEvent], kind: EventType) -> list[dict[str, Any]]:
    return [e.payload for e in events if e.event_type == kind]


async def test_posting_the_confrontation_marks_every_candidate_pending(
    pg_pool: asyncpg.Pool,
) -> None:
    """The mechanism behind «она не может пропустить этот ход»: the question is
    on the record from the moment it is asked, not only while a fresh search
    happens to be running."""
    me = await _contact(pg_pool, "Я")
    a = await _contact(pg_pool, "А")
    b = await _contact(pg_pool, "Б")

    await _service(pg_pool).mark_pending(
        contact_id=me,
        candidates=[(a, ("passport_no",)), (b, ("phone",))],
        created_by=42,
    )

    pending = _of_type(
        await _events(pg_pool, me), EventType.IDENTITY_CHECK_PENDING
    )
    assert {p["other_contact_id"] for p in pending} == {a, b}
    assert pending[0]["matched_on"] == ["passport_no"]


async def test_picking_a_number_links_that_candidate(pg_pool: asyncpg.Pool) -> None:
    """The link is byte-identical to what the brain's `link_by_passport` writes,
    so nothing downstream can tell the two channels apart."""
    me = await _contact(pg_pool, "Я")
    a = await _contact(pg_pool, "А")
    b = await _contact(pg_pool, "Б")
    svc = _service(pg_pool)
    await svc.mark_pending(
        contact_id=me, candidates=[(a, ("passport_no", "dob")), (b, ("phone",))],
        created_by=42,
    )

    await svc.link(contact_id=me, other_contact_id=a, created_by=42)

    links = _of_type(await _events(pg_pool, me), EventType.CONTACT_LINK_SUSPECTED)
    assert len(links) == 1
    assert links[0]["other_contact_id"] == a
    assert links[0]["confidence"] == "partial"
    assert links[0]["confirmed"] is True
    # The keys the confrontation ASKED about ride the answer.
    assert links[0]["matched_on"] == ["passport_no", "dob"]
    # The other candidate is untouched — she was not answered about.
    assert not _of_type(await _events(pg_pool, me), EventType.IDENTITY_REFUTED)


async def test_no_match_refutes_every_listed_candidate(pg_pool: asyncpg.Pool) -> None:
    me = await _contact(pg_pool, "Я")
    a = await _contact(pg_pool, "А")
    b = await _contact(pg_pool, "Б")
    svc = _service(pg_pool)
    await svc.mark_pending(
        contact_id=me,
        candidates=[(a, ("passport_no",)), (b, ("phone",))],
        created_by=42,
    )

    closed = await svc.refute_all_open(contact_id=me, created_by=42)

    assert closed == 2
    refuted = _of_type(await _events(pg_pool, me), EventType.IDENTITY_REFUTED)
    assert {r["other_contact_id"] for r in refuted} == {a, b}


async def test_a_second_press_on_a_settled_question_writes_nothing(
    pg_pool: asyncpg.Pool,
) -> None:
    """The keyboard is stripped after the first answer, but a race (or a stale
    client) must not double-write either."""
    me = await _contact(pg_pool, "Я")
    a = await _contact(pg_pool, "А")
    svc = _service(pg_pool)
    await svc.mark_pending(
        contact_id=me, candidates=[(a, ("passport_no",))], created_by=42
    )
    assert await svc.refute_all_open(contact_id=me, created_by=42) == 1

    assert await svc.refute_all_open(contact_id=me, created_by=42) == 0
    refuted = _of_type(await _events(pg_pool, me), EventType.IDENTITY_REFUTED)
    assert len(refuted) == 1


async def test_a_link_closes_only_its_own_pair(pg_pool: asyncpg.Pool) -> None:
    """Pressing «2» answers about girl 2 — girl 1's question stays open, and the
    STATE keeps blocking until she answers it too."""
    from apps.potential.services.identity_search import open_identity_pairs

    me = await _contact(pg_pool, "Я")
    a = await _contact(pg_pool, "А")
    b = await _contact(pg_pool, "Б")
    svc = _service(pg_pool)
    await svc.mark_pending(
        contact_id=me,
        candidates=[(a, ("passport_no",)), (b, ("phone",))],
        created_by=42,
    )

    await svc.link(contact_id=me, other_contact_id=b, created_by=42)

    assert open_identity_pairs(await _events(pg_pool, me)) == (a,)


async def test_the_words_channel_is_not_removed() -> None:
    """`record_identity_answer` and `link_by_passport` stay registered: the owner
    said the buttons are the FAST lane, not the only one (C19 a)."""
    from apps.potential import mcp_producer_tools as tools

    assert "link_by_passport" in tools.PRODUCER_TOOL_RUNNERS
    assert hasattr(tools, "_run_record_identity_answer")
