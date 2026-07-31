"""Real-DB integration for the webapp create_contact pipeline entry point.

The Mini App «➕ Add contact» form is one of the three pipeline entry points
this phase wires. The mocked service/endpoint tests prove call-order and HTTP
status, but only a real transaction against Postgres can prove the all-or-nothing
invariant: a manually-added woman appears in «Потенциальные» complete
(contact + phones + added_to_pipeline event + marker) or not at all. This mirrors
the disposition path's TestPipelineEntryRollback so BOTH entry points are
regression-locked against the original "hot without marker" bug.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.contact_form_service import PhoneUpdate
from apps.call_bot.services.manual_add_service import ManualAddService
from apps.call_bot.services.pipeline_entry import PipelineEntryService
from apps.call_bot.services.take_replace_service import TakeReplaceService
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from db.migrate import run_migrations

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_TG = 778_899


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


def _service(
    test_pool: asyncpg.Pool, gate: AsyncMock | None = None
) -> ManualAddService:
    contact_repo = ContactRepository(test_pool)
    call_state = AsyncMock(spec=RedisCallState)
    call_state.get_state.return_value = ContactState()
    return ManualAddService(
        contacts=contact_repo,
        phones=ContactPhoneRepository(test_pool),
        pool=test_pool,
        pipeline_entry=PipelineEntryService(
            pipeline_writer=CandidateEventsRepository(test_pool),
            contacts=contact_repo,
        ),
        gate=gate or AsyncMock(),
        call_state=call_state,
        take_replace=AsyncMock(spec=TakeReplaceService),
    )


def _phone() -> PhoneUpdate:
    return PhoneUpdate(
        phone="+998901234567",
        country_code="UZ",
        is_primary=True,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


class TestWebappCreateHappyPath:
    async def test_lands_in_potential_complete(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        from apps.call_bot.features.trainee.gate_recompute import (
            drain_pending_recomputes,
        )

        gate = AsyncMock()
        gate.recompute.return_value = False
        service = _service(test_pool, gate=gate)

        contact_id = (
            await service.create_contact(
                telegram_id=_TG, name="мария тест", age=30, phones=[_phone()]
            )
        ).contact_id

        row = await test_pool.fetchrow(
            """SELECT status, disposition, assigned_to, pipeline_added_at, name
               FROM call_bot.contacts WHERE id = $1""",
            contact_id,
        )
        assert row is not None
        assert row["status"] == "hot"
        assert row["disposition"] == "manually_added"
        assert row["assigned_to"] == _TG
        assert row["pipeline_added_at"] is not None  # the bug this phase kills
        assert row["name"] == "Мария Тест"  # title-cased

        events = await test_pool.fetch(
            "SELECT event_type, payload FROM call_bot.candidate_events "
            "WHERE contact_id = $1",
            contact_id,
        )
        added = [e for e in events if e["event_type"] == "added_to_pipeline"]
        assert len(added) == 1
        assert added[0]["payload"]["disposition"] == "manually_added"
        assert "previous_queue_return_event_id" not in added[0]["payload"]

        phone_count = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contact_phones WHERE contact_id = $1",
            contact_id,
        )
        assert phone_count == 1

        # POST-COMMIT: the new roster member recomputes her owner's obzvon lock.
        await drain_pending_recomputes()
        gate.recompute.assert_awaited_once_with(_TG)


class TestWebappCreateRollback:
    async def test_pipeline_write_failure_persists_nothing(
        self,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # Force the event INSERT to fail AFTER the contact + phones writes, so
        # the whole transaction must roll back — no orphan contact-without-pipeline.
        async def _boom(*_args: object, **_kwargs: object) -> int:
            raise asyncpg.PostgresError("forced event-write failure")

        monkeypatch.setattr(
            CandidateEventsRepository, "append_on_conn", _boom, raising=True
        )
        gate = AsyncMock()
        service = _service(test_pool, gate=gate)

        with pytest.raises(asyncpg.PostgresError):
            await service.create_contact(
                telegram_id=_TG, name="откатится", phones=[_phone()]
            )

        # POST-COMMIT only: a rolled-back create must NOT recompute the lock.
        gate.recompute.assert_not_called()

        # Nothing from the rolled-back transaction survives.
        contacts = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contacts WHERE assigned_to = $1", _TG
        )
        assert contacts == 0
        phones = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contact_phones WHERE phone = $1",
            "+998901234567",
        )
        assert phones == 0
        events = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.candidate_events "
            "WHERE event_type = 'added_to_pipeline'"
        )
        assert events == 0
