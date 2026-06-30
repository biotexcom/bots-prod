"""E2E: each pipeline entry point lands the contact in «Потенциальные»."""

from __future__ import annotations

import asyncpg
import pytest

from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.models.enums import Disposition

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007  # matches e2e_bot user_id + seeded_trainee


async def _seed_contact(pool: asyncpg.Pool, *, status: str = "called") -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts (name, status, assigned_to, noanswer_streak)
           VALUES ('Кандидатка', $1, $2, 0) RETURNING id""",
        status,
        _TG,
    )
    return contact_id


async def _in_potential_list(
    pool: asyncpg.Pool, *, assigned_to: int, contact_id: int
) -> bool:
    row = await pool.fetchrow(
        """SELECT 1 FROM call_bot.contacts
           WHERE id = $1 AND assigned_to = $2
             AND status IN ('hot','warm') AND pipeline_added_at IS NOT NULL""",
        contact_id,
        assigned_to,
    )
    return row is not None


def _disposition_cd(contact_id: int, disposition: Disposition) -> str:
    return TraineeAction(
        action="disposition", contact_id=contact_id, value=disposition
    ).pack()


class TestPipelineEntryHappyPath:
    async def test_wants_program_appears_in_potential(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        await e2e_bot.click_button(
            _disposition_cd(contact_id, Disposition.WANTS_PROGRAM)
        )

        assert await _in_potential_list(
            test_pool, assigned_to=_TG, contact_id=contact_id
        )
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert status == "hot"
        events = await test_pool.fetch(
            "SELECT event_type, payload FROM call_bot.candidate_events "
            "WHERE contact_id = $1",
            contact_id,
        )
        added = [e for e in events if e["event_type"] == "added_to_pipeline"]
        assert len(added) == 1
        assert added[0]["payload"]["disposition"] == "wants_program"
        assert "previous_queue_return_event_id" not in added[0]["payload"]

    async def test_thinking_appears_warm(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        await e2e_bot.click_button(_disposition_cd(contact_id, Disposition.THINKING))

        assert await _in_potential_list(
            test_pool, assigned_to=_TG, contact_id=contact_id
        )
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert status == "warm"


class TestPipelineEntryRollback:
    async def test_pipeline_write_failure_leaves_no_hot_without_marker(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool, monkeypatch
    ) -> None:
        del seeded_trainee
        from apps.potential.repositories.candidate_events_repo import (
            CandidateEventsRepository,
        )

        async def _boom(*_args: object, **_kwargs: object) -> int:
            raise asyncpg.PostgresError("forced event-write failure")

        # Fail the event INSERT inside the txn, AFTER the status write — proves
        # the status change rolls back too (the exact invariant of this phase).
        monkeypatch.setattr(
            CandidateEventsRepository, "append_on_conn", _boom, raising=True
        )

        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        await e2e_bot.click_button(
            _disposition_cd(contact_id, Disposition.WANTS_PROGRAM)
        )

        row = await test_pool.fetchrow(
            "SELECT status, pipeline_added_at FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        # The invariant the phase exists to guarantee: never hot/warm w/o marker.
        assert not (
            row["status"] in ("hot", "warm") and row["pipeline_added_at"] is None
        )
        # Nothing persisted from the rolled-back transaction.
        added = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events "
            "WHERE contact_id = $1 AND event_type = 'added_to_pipeline'",
            contact_id,
        )
        assert added == 0


class TestPipelineMultiCycle:
    async def test_return_then_repress_links_previous_return(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        # First cycle: enter the pipeline.
        await e2e_bot.click_button(
            _disposition_cd(contact_id, Disposition.WANTS_PROGRAM)
        )

        # Simulate the return-to-queue leg (the full potential flow is heavy;
        # the single return event per contact is what the re-entry links to).
        return_id = await test_pool.fetchval(
            """INSERT INTO call_bot.candidate_events
                   (contact_id, event_type, payload, created_by)
               VALUES ($1, 'contact_returned_to_queue',
                       '{"reason_code": "period_started"}'::jsonb, $2)
               RETURNING id""",
            contact_id,
            _TG,
        )

        # Second cycle: re-press wants_program.
        await e2e_bot.click_button(
            _disposition_cd(contact_id, Disposition.WANTS_PROGRAM)
        )

        events = await test_pool.fetch(
            """SELECT id, event_type, payload, created_at
               FROM call_bot.candidate_events
               WHERE contact_id = $1 ORDER BY created_at, id""",
            contact_id,
        )
        added = [e for e in events if e["event_type"] == "added_to_pipeline"]
        assert len(added) == 2
        assert added[-1]["payload"]["previous_queue_return_event_id"] == return_id
        marker = await test_pool.fetchval(
            "SELECT pipeline_added_at FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert marker is not None  # bumped to the newer press
