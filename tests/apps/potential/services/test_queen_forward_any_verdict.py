"""F2-68 case-4: after ANY doctor-1 verdict the queen's card goes to doctor-2.

Owner 2026-07-26: «отказал первый — второму карточка ВСЁ РАВНО едет автоматом:
его программа — его решение». The sweep used to filter on the verdict KIND
(`approved`, `cure_first`, `preliminary_approved` — the last added early by owner
order, `ca9d84aa`), so a REJECTED queen silently never reached the second doctor.

The SQL is the subject, so nothing is mocked: the rows go into the real test
Postgres and the real query reads them back.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import asyncpg
import pytest

from apps.potential.services.doctor_dispatch import _FORWARD_PENDING_SQL

# testing.md §1: DB tests ride the session loop that owns the per-worker pool.
pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_VERDICT_AT = datetime(2026, 7, 20, 10, 0, tzinfo=UTC)
_LATER = _VERDICT_AT + timedelta(hours=2)


async def _seed_verdict(
    pool: asyncpg.Pool, *, kind: str, program: str = "surrogate_donor"
) -> int:
    """One girl with one doctor-1 verdict. Returns her contact id."""
    async with pool.acquire() as conn:
        contact_id: int = await conn.fetchval(
            "INSERT INTO call_bot.contacts (name, status) "
            "VALUES ('Королева', 'hot') RETURNING id"
        )
        await conn.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_at)
            VALUES ($1, 'doctor_verdict', $2, $3)
            """,
            contact_id,
            # A dict, not a pre-encoded string: the pool registers a JSONB codec
            # (`providers/infra.py::_init_connection`), so a string would be
            # double-encoded and `payload->>'duty'` would read NULL.
            {"duty": "surrogate_verdict", "program": program, "kind": kind},
            _VERDICT_AT,
        )
        return contact_id


async def _forward_pending(pool: asyncpg.Pool) -> list[asyncpg.Record]:
    async with pool.acquire() as conn:
        rows: list[asyncpg.Record] = await conn.fetch(_FORWARD_PENDING_SQL, _LATER)
        return rows


@pytest.mark.parametrize(
    "kind", ["approved", "cure_first", "preliminary_approved", "rejected"]
)
async def test_any_surrogate_verdict_makes_the_queen_forward_pending(
    test_pool: asyncpg.Pool, cleanup_pg: None, kind: str
) -> None:
    _ = cleanup_pg
    contact_id = await _seed_verdict(test_pool, kind=kind)
    pending = await _forward_pending(test_pool)
    assert [r["contact_id"] for r in pending] == [contact_id], (
        f"a {kind!r} verdict must still send the queen's card to the second "
        f"doctor — his programme is his decision"
    )


async def test_a_plain_surrogate_verdict_is_not_swept(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The other WHERE clauses stay: only a `surrogate_donor` queen forwards."""
    _ = cleanup_pg
    await _seed_verdict(test_pool, kind="rejected", program="surrogate")
    assert await _forward_pending(test_pool) == []


async def test_an_already_forwarded_queen_is_not_swept_twice(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    """The NOT EXISTS idempotency clause is untouched by the kind-filter removal."""
    _ = cleanup_pg
    contact_id = await _seed_verdict(test_pool, kind="rejected")
    async with test_pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_at)
            VALUES ($1, 'sent_to_doctor', $3, $2)
            """,
            contact_id,
            _VERDICT_AT + timedelta(minutes=5),
            {"duty": "donor_verdict"},
        )
    assert await _forward_pending(test_pool) == []
