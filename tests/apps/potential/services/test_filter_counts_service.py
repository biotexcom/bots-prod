"""FilterCountsService integration tests — real Postgres.

Seeds 4 contacts with mixed states + events, asserts compute_counts returns
the correct per-category counts. PM-S7-8: assert exactly 2 SQL queries
per call (no N+1).
"""

from __future__ import annotations

from datetime import UTC, datetime

import asyncpg
import pytest

from apps.potential.models.enums import EventType, FilterCategory
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from apps.potential.repositories.contact_potential_repo import (
    ContactPotentialRepository,
)
from apps.potential.services.filter_counts_service import FilterCountsService
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _seed_active_contact(
    pool: asyncpg.Pool,
    *,
    telegram_id: int,
) -> int:
    contact = await create_test_contact_pg(pool)
    await pool.execute(
        """
        UPDATE call_bot.contacts
        SET status = 'hot', assigned_to = $1, pipeline_added_at = $2
        WHERE id = $3
        """,
        telegram_id,
        datetime.now(UTC),
        contact.id,
    )
    return contact.id


async def _emit(
    pool: asyncpg.Pool,
    *,
    contact_id: int,
    event_type: EventType,
    payload: dict[str, object],
    created_by: int,
) -> int:
    row = await pool.fetchrow(
        """
        INSERT INTO call_bot.candidate_events
            (contact_id, event_type, payload, created_by)
        VALUES ($1, $2, $3, $4)
        RETURNING id
        """,
        contact_id,
        event_type.value,
        payload,
        created_by,
    )
    assert row is not None
    return int(row["id"])


async def test_compute_counts_empty_trainee(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """No active contacts -> all-zero counts dict (10 categories)."""
    await run_migrations(test_pool)
    contacts_repo = ContactPotentialRepository(test_pool)
    events_repo = CandidateEventsRepository(test_pool)
    svc = FilterCountsService(reader=contacts_repo, events=events_repo)

    counts = await svc.compute_counts(telegram_id=999_777)

    assert set(counts.keys()) == set(FilterCategory)
    assert all(n == 0 for n in counts.values())


async def test_compute_counts_real_db_mixed_states(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """Seeds 3 active contacts:
       - 1 NEW (only added_to_pipeline)
       - 1 ANALYSES_ACTIVE (analysis appointment scheduled)
       - 1 IDLE (cancelled period — closed track only)
    Expects NEW=1, ANALYSES=1, IDLE=1, others=0.
    """
    await run_migrations(test_pool)
    tid = 888_888

    # NEW contact
    new_id = await _seed_active_contact(test_pool, telegram_id=tid)
    await _emit(
        test_pool,
        contact_id=new_id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_by=tid,
    )

    # ANALYSES_ACTIVE contact
    ana_id = await _seed_active_contact(test_pool, telegram_id=tid)
    await _emit(
        test_pool,
        contact_id=ana_id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_by=tid,
    )
    await _emit(
        test_pool,
        contact_id=ana_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "analysis", "appointment_date": "2026-05-10"},
        created_by=tid,
    )

    # IDLE contact (period waiting then cancelled)
    idle_id = await _seed_active_contact(test_pool, telegram_id=tid)
    await _emit(
        test_pool,
        contact_id=idle_id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"},
        created_by=tid,
    )
    period_eid = await _emit(
        test_pool,
        contact_id=idle_id,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "period_waiting", "expected_date": "2026-04-30"},
        created_by=tid,
    )
    await _emit(
        test_pool,
        contact_id=idle_id,
        event_type=EventType.ACTION_CANCELLED,
        payload={
            "previous_event_id": period_eid,
            "reason_code": "period_cancelled",
            "reason_ru": "test",
            "reason_uz": "test",
            "original_lang": "ru",
            "normalized_by_llm": False,
        },
        created_by=tid,
    )

    contacts_repo = ContactPotentialRepository(test_pool)
    events_repo = CandidateEventsRepository(test_pool)
    svc = FilterCountsService(reader=contacts_repo, events=events_repo)

    counts = await svc.compute_counts(telegram_id=tid)

    assert counts[FilterCategory.NEW] == 1
    assert counts[FilterCategory.TRACK_B] == 1
    assert counts[FilterCategory.IDLE] == 1
    assert counts[FilterCategory.TRACK_A] == 0
    assert counts[FilterCategory.TRACK_C] == 0
    assert counts[FilterCategory.TRACK_D] == 0
    assert set(counts.keys()) == set(FilterCategory)


async def test_compute_counts_uses_two_queries_no_n_plus_1(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PM-S7-8: get_active_ids (1 SELECT) + get_batch_for_contacts (1 SELECT).

    Spies via monkeypatch on `asyncpg.Pool.fetch` (instance attr is read-only,
    so we patch the class method).
    """
    await run_migrations(test_pool)
    tid = 555_555
    for _ in range(3):
        cid = await _seed_active_contact(test_pool, telegram_id=tid)
        await _emit(
            test_pool,
            contact_id=cid,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "thinking"},
            created_by=tid,
        )

    fetch_calls: list[str] = []
    pool_cls = type(test_pool)
    original_fetch = pool_cls.fetch

    async def spy_fetch(
        self: asyncpg.Pool,
        query: str,
        *args: object,
        **kwargs: object,
    ) -> list[asyncpg.Record]:
        fetch_calls.append(query)
        return await original_fetch(self, query, *args, **kwargs)  # type: ignore[no-any-return]

    monkeypatch.setattr(pool_cls, "fetch", spy_fetch)

    contacts_repo = ContactPotentialRepository(test_pool)
    events_repo = CandidateEventsRepository(test_pool)
    svc = FilterCountsService(reader=contacts_repo, events=events_repo)
    await svc.compute_counts(telegram_id=tid)

    # Exactly 2 .fetch() calls: get_active_ids + get_batch_for_contacts.
    # Other tests may have run other fetches before, but inside this scope
    # we measure only the calls between our patch + assert.
    assert len(fetch_calls) == 2, (
        f"expected 2 fetch calls, got {len(fetch_calls)}: {fetch_calls}"
    )
