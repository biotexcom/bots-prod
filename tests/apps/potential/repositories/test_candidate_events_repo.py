"""Integration tests for CandidateEventsRepository + schema."""

from __future__ import annotations

import asyncpg
import pytest
from structlog.testing import capture_logs

from apps.potential.models.enums import EventType, FilterCategory
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from db.migrate import run_migrations
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


class TestSchema:
    async def test_candidate_events_table_has_expected_columns(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        cols = await test_pool.fetch(
            """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema='call_bot' AND table_name='candidate_events'
            ORDER BY ordinal_position
            """
        )
        colmap = {c["column_name"]: (c["data_type"], c["is_nullable"]) for c in cols}
        assert colmap["id"] == ("bigint", "NO")
        assert colmap["contact_id"] == ("bigint", "NO")
        assert colmap["event_type"] == ("text", "NO")
        assert colmap["payload"] == ("jsonb", "NO")
        assert colmap["created_at"] == ("timestamp with time zone", "NO")
        assert colmap["created_by"] == ("bigint", "YES")

    async def test_contacts_pipeline_added_at_exists(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        row = await test_pool.fetchrow(
            """
            SELECT data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema='call_bot'
              AND table_name='contacts'
              AND column_name='pipeline_added_at'
            """
        )
        assert row is not None
        assert row["data_type"] == "timestamp with time zone"
        assert row["is_nullable"] == "YES"

    async def test_candidate_events_indexes_exist(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        rows = await test_pool.fetch(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname = 'call_bot'
              AND tablename IN ('candidate_events', 'contacts')
            """
        )
        indexes = {r["indexname"] for r in rows}
        assert "idx_events_contact_created_desc" in indexes
        assert "idx_events_type" in indexes
        assert "idx_contacts_pipeline_active" in indexes


class TestRepository:
    async def test_append_and_read_back(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)

        event_id = await repo.append(
            contact_id=contact.id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "wants_program"},
            created_by=777,
        )
        assert event_id > 0

        events = await repo.get_for_contact(contact.id)
        assert len(events) == 1
        ev = events[0]
        assert ev.contact_id == contact.id
        assert ev.event_type == EventType.ADDED_TO_PIPELINE
        assert ev.payload == {"disposition": "wants_program"}
        assert ev.created_by == 777

    async def test_append_many_is_atomic(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)

        ids = await repo.append_many(
            [
                {
                    "contact_id": contact.id,
                    "event_type": EventType.ADDED_TO_PIPELINE,
                    "payload": {"d": "wants_program"},
                    "created_by": 1,
                },
                {
                    "contact_id": contact.id,
                    "event_type": EventType.ACTION_SCHEDULED,
                    "payload": {
                        "kind": "waiting_period",
                        "expected_date": "2026-05-01",
                    },
                    "created_by": 1,
                },
            ]
        )
        assert len(ids) == 2

        events = await repo.get_for_contact(contact.id)
        assert len(events) == 2
        assert events[0].event_type == EventType.ADDED_TO_PIPELINE
        assert events[1].event_type == EventType.ACTION_SCHEDULED

    async def test_append_many_empty_returns_empty_list(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        repo = CandidateEventsRepository(test_pool)
        assert await repo.append_many([]) == []

    async def test_append_many_preserves_order_for_verdict_treatment_pm_s5_2(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """PM-S5-2: ANALYSIS_RESULT MUST come BEFORE ACTION_SCHEDULED(treatment).

        Order is encoded by list position; serial id breaks created_at ties.
        Future refactors of append_many MUST NOT parallelize / reorder.
        """
        _ = cleanup_pg
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)

        ids = await repo.append_many(
            [
                {
                    "contact_id": contact.id,
                    "event_type": EventType.ANALYSIS_RESULT,
                    "payload": {"verdict": "treatment_needed"},
                    "created_by": 1,
                },
                {
                    "contact_id": contact.id,
                    "event_type": EventType.ACTION_SCHEDULED,
                    "payload": {
                        "kind": "treatment",
                        "end_date": "2026-05-02",
                    },
                    "created_by": 1,
                },
            ]
        )
        # Result id MUST be strictly less than scheduled id.
        assert ids[0] < ids[1]
        # Read-back order matches insertion order.
        events = await repo.get_for_contact(contact.id)
        assert events[0].event_type == EventType.ANALYSIS_RESULT
        assert events[1].event_type == EventType.ACTION_SCHEDULED

    async def test_append_many_preserves_order_for_verdict_rejected_pm_s5_2(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """PM-S5-2: ANALYSIS_RESULT MUST come BEFORE CONTACT_REJECTED."""
        _ = cleanup_pg
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)

        ids = await repo.append_many(
            [
                {
                    "contact_id": contact.id,
                    "event_type": EventType.ANALYSIS_RESULT,
                    "payload": {"verdict": "rejected"},
                    "created_by": 1,
                },
                {
                    "contact_id": contact.id,
                    "event_type": EventType.CONTACT_REJECTED,
                    "payload": {"reason_code": "doctor_reject"},
                    "created_by": 1,
                },
            ]
        )
        assert ids[0] < ids[1]
        events = await repo.get_for_contact(contact.id)
        assert events[0].event_type == EventType.ANALYSIS_RESULT
        assert events[1].event_type == EventType.CONTACT_REJECTED

    async def test_get_batch_returns_dict_keyed_by_contact_id(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        a = await create_test_contact_pg(test_pool, name="A")
        b = await create_test_contact_pg(test_pool, name="B")
        repo = CandidateEventsRepository(test_pool)

        await repo.append(
            contact_id=a.id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={},
            created_by=1,
        )
        await repo.append(
            contact_id=b.id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={},
            created_by=1,
        )
        await repo.append(
            contact_id=a.id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "coke"},
            created_by=1,
        )

        batch = await repo.get_batch_for_contacts([a.id, b.id])
        assert len(batch[a.id]) == 2
        assert len(batch[b.id]) == 1

    async def test_get_batch_empty_returns_empty_dict(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        repo = CandidateEventsRepository(test_pool)
        assert await repo.get_batch_for_contacts([]) == {}

    async def test_complete_and_schedule_is_atomic(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)

        completed_id, scheduled_id = await repo.complete_and_schedule(
            contact_id=contact.id,
            completed_event_type=EventType.ACTION_COMPLETED,
            completed_payload={"kind": "period_started"},
            scheduled_event_type=EventType.ACTION_SCHEDULED,
            scheduled_payload={"kind": "coke_course", "expected_date": "2026-05-22"},
            created_by=777,
        )
        assert completed_id > 0
        assert scheduled_id > completed_id

        events = await repo.get_for_contact(contact.id)
        assert [e.event_type for e in events] == [
            EventType.ACTION_COMPLETED,
            EventType.ACTION_SCHEDULED,
        ]

    async def test_get_counts_by_category_returns_all_zeros_in_s1b(
        self,
        test_pool: asyncpg.Pool,
    ) -> None:
        await run_migrations(test_pool)
        repo = CandidateEventsRepository(test_pool)
        counts = await repo.get_counts_by_category(telegram_id=42)
        assert set(counts.keys()) == set(FilterCategory)
        assert all(v == 0 for v in counts.values())

    async def test_get_for_contact_returns_chronological_order(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """PM-S4-9: the per-stage folds require events in
        (created_at, id) ascending order. Regression test pins the contract."""
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)

        # Insert in reverse of desired order.
        third = await repo.append(
            contact_id=contact.id,
            event_type=EventType.ACTION_SCHEDULED,
            payload={"kind": "period_waiting", "expected_date": "2026-05-01"},
            created_by=1,
        )
        second = await repo.append(
            contact_id=contact.id,
            event_type=EventType.ACTION_EXTENDED,
            payload={"previous_event_id": 0, "new_expected_date": "2026-05-05"},
            created_by=1,
        )
        first = await repo.append(
            contact_id=contact.id,
            event_type=EventType.ACTION_COMPLETED,
            payload={"previous_event_id": 0, "reason_code": "period_started"},
            created_by=1,
        )

        events = await repo.get_for_contact(contact.id)
        # Events ordered by (created_at, id) -- insertion order since
        # timestamps happen in the same second or slightly later.
        ids = [e.id for e in events]
        assert ids == sorted(ids), (
            "get_for_contact must return events in (created_at, id) ascending "
            "order; the per-stage folds depend on it (PM-S4-9)."
        )
        # Also verify the insertion order was preserved despite reverse-semantic names.
        assert ids == [third, second, first]

    async def test_unknown_event_type_is_skipped_and_logged_on_read(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """A row with an event_type outside the EventType enum (raw insert /
        future-code drift) must NOT wedge the read: skip it, log at ERROR (so
        TelegramErrorHandler forwards it to the error topic), and return the
        well-formed events. One unknown row must never blank a contact's history.

        Reversal of the former 'fail loudly' contract: failing loudly on read
        meant a single drifted row wedged the whole obzvon-lock roster fold
        (prod incident 2026-06-08, EventType('contact_reassigned')). Resilient
        read + ERROR log keeps the topic notification without the crash.
        """
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)
        good_id = await repo.append(
            contact_id=contact.id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "wants_program"},
            created_by=777,
        )
        await test_pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3::jsonb, $4)
            """,
            contact.id,
            "__bogus_event__",
            {},
            777,
        )

        with capture_logs() as logs:
            events = await repo.get_for_contact(contact.id)

        assert [e.id for e in events] == [good_id]
        skipped = [e for e in logs if e["event"] == "candidate_event_unknown_type"]
        assert len(skipped) == 1
        assert skipped[0]["log_level"] == "error"
        assert skipped[0]["event_type"] == "__bogus_event__"
        assert skipped[0]["contact_id"] == contact.id

    async def test_unknown_event_type_is_skipped_and_logged_in_batch_read(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        """get_batch_for_contacts is the hot path the obzvon-lock roster fold and
        the list service read. The same resilient skip+ERROR-log contract holds
        here, independently locked so a drifted row can't wedge the whole batch.
        """
        await run_migrations(test_pool)
        contact = await create_test_contact_pg(test_pool)
        repo = CandidateEventsRepository(test_pool)
        good_id = await repo.append(
            contact_id=contact.id,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={"disposition": "wants_program"},
            created_by=777,
        )
        await test_pool.execute(
            """
            INSERT INTO call_bot.candidate_events
                (contact_id, event_type, payload, created_by)
            VALUES ($1, $2, $3::jsonb, $4)
            """,
            contact.id,
            "__bogus_event__",
            {},
            777,
        )

        with capture_logs() as logs:
            batch = await repo.get_batch_for_contacts([contact.id])

        assert [e.id for e in batch[contact.id]] == [good_id]
        skipped = [e for e in logs if e["event"] == "candidate_event_unknown_type"]
        assert len(skipped) == 1
        assert skipped[0]["log_level"] == "error"
        assert skipped[0]["event_type"] == "__bogus_event__"
        assert skipped[0]["contact_id"] == contact.id
