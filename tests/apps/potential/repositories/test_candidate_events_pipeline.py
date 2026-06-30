"""add_to_pipeline_on_conn — event INSERT + previous-return lookup."""

from __future__ import annotations

import asyncpg
import pytest

from apps.potential.models.enums import EventType
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from db.migrate import run_migrations
from libs.repositories.protocols import PipelineEntryWriter

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def _make_contact(pool: asyncpg.Pool, *, telegram_id: int = 555) -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to)
           VALUES ('Pipeline Test', 'called', $1) RETURNING id""",
        telegram_id,
    )
    return contact_id


class TestAddToPipelineOnConn:
    async def test_is_runtime_checkable_writer(self, test_pool: asyncpg.Pool) -> None:
        repo = CandidateEventsRepository(test_pool)
        assert isinstance(repo, PipelineEntryWriter)

    async def test_first_cycle_writes_event_without_prev_key(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await run_migrations(test_pool)
        repo = CandidateEventsRepository(test_pool)
        contact_id = await _make_contact(test_pool)

        async with test_pool.acquire() as conn, conn.transaction():
            event_id = await repo.add_to_pipeline_on_conn(
                conn, contact_id=contact_id, disposition="wants_program", created_by=555
            )

        events = await repo.get_for_contact(contact_id)
        added = [e for e in events if e.event_type == EventType.ADDED_TO_PIPELINE]
        assert len(added) == 1
        assert added[0].id == event_id
        assert added[0].payload == {"disposition": "wants_program"}
        assert added[0].created_by == 555

    async def test_multi_cycle_links_previous_return_event(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await run_migrations(test_pool)
        repo = CandidateEventsRepository(test_pool)
        contact_id = await _make_contact(test_pool)
        return_id = await repo.append(
            contact_id=contact_id,
            event_type=EventType.CONTACT_RETURNED_TO_QUEUE,
            payload={"reason_code": "period_started"},
            created_by=555,
        )

        async with test_pool.acquire() as conn, conn.transaction():
            await repo.add_to_pipeline_on_conn(
                conn, contact_id=contact_id, disposition="thinking", created_by=555
            )

        events = await repo.get_for_contact(contact_id)
        added = [e for e in events if e.event_type == EventType.ADDED_TO_PIPELINE][-1]
        assert added.payload == {
            "disposition": "thinking",
            "previous_queue_return_event_id": return_id,
        }


class TestProviderVendsPipelineWriter:
    async def test_anyof_exposes_pipeline_entry_writer(self) -> None:
        import inspect

        from apps.potential.providers.candidate_events import CandidateEventsProvider

        src = inspect.getsource(CandidateEventsProvider)
        assert "PipelineEntryWriter" in src
