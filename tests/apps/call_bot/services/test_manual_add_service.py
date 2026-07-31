"""The save IS the guard — against real Postgres, where FOR UPDATE means something."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import cast
from unittest.mock import AsyncMock

import asyncpg
import pytest
import pytest_asyncio
from redis import exceptions as redis_exceptions

from apps.call_bot.errors import (
    ManualAddRefusalCode,
    ManualAddRefused,
    PhoneValidationError,
)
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
from libs.repositories.protocols import ObzvonGateReader
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

ADDER = 700001
OTHER = 700002


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


@pytest_asyncio.fixture
async def call_state() -> AsyncMock:
    state = AsyncMock(spec=RedisCallState)
    state.get_state.return_value = ContactState()
    return state


@pytest_asyncio.fixture
async def service(test_pool: asyncpg.Pool, call_state: AsyncMock) -> ManualAddService:
    contacts = ContactRepository(test_pool)
    return ManualAddService(
        contacts=contacts,
        phones=ContactPhoneRepository(test_pool),
        pool=test_pool,
        pipeline_entry=PipelineEntryService(
            pipeline_writer=CandidateEventsRepository(test_pool), contacts=contacts
        ),
        gate=AsyncMock(spec=ObzvonGateReader),
        call_state=call_state,
        take_replace=AsyncMock(spec=TakeReplaceService),
    )


def _phone(number: str, *, primary: bool = True) -> PhoneUpdate:
    return PhoneUpdate(
        phone=number,
        country_code="UZ",
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


async def _save(
    service: ManualAddService, *phones: PhoneUpdate, adder: int = ADDER
) -> object:
    return await service.create_contact(
        telegram_id=adder, name="Зайнаб", age=27, phones=list(phones)
    )


async def _card_with_phone(pool: asyncpg.Pool, number: str, **fields: object) -> int:
    contact = await create_test_contact_pg(pool)
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
        contact.id,
        number,
    )
    if fields:
        cols = ", ".join(f"{c} = ${i + 2}" for i, c in enumerate(fields))
        await pool.execute(
            f"UPDATE call_bot.contacts SET {cols} WHERE id = $1",
            contact.id,
            *fields.values(),
        )
    return contact.id


async def _events(pool: asyncpg.Pool, contact_id: int, event_type: str) -> int:
    count: int = await pool.fetchval(
        """SELECT count(*) FROM call_bot.candidate_events
           WHERE contact_id = $1 AND event_type = $2""",
        contact_id,
        event_type,
    )
    return count


class TestInsert:
    async def test_a_free_number_creates_a_new_card(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        outcome = await _save(service, _phone("+998911100001"))

        row = await test_pool.fetchrow(
            "SELECT status, assigned_to, disposition"
            " FROM call_bot.contacts WHERE id = $1",
            outcome.contact_id,  # type: ignore[attr-defined]
        )
        assert row["status"] == "hot"
        assert row["assigned_to"] == ADDER
        assert row["disposition"] == "manually_added"
        assert outcome.adopted is False  # type: ignore[attr-defined]

    async def test_the_name_is_title_cased(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        outcome = await service.create_contact(
            telegram_id=ADDER,
            name="мухаббатхон абдурахманова",
            phones=[_phone("+998911100021")],
        )

        name = await test_pool.fetchval(
            "SELECT name FROM call_bot.contacts WHERE id=$1", outcome.contact_id
        )
        assert name == "Мухаббатхон Абдурахманова"

    async def test_invalid_phones_fail_before_anything_is_written(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        before = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")

        with pytest.raises(PhoneValidationError):
            await _save(service, _phone("+998911100022", primary=False))

        assert (
            await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts") == before
        )

    async def test_a_trashed_number_gets_a_new_card_beside_the_trash_row(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        old = await _card_with_phone(test_pool, "+998911100002")
        await test_pool.execute(
            "SELECT call_bot.move_to_trash($1, 'rejected', NULL)", old
        )

        outcome = await _save(service, _phone("998911100002"))

        assert outcome.contact_id != old  # type: ignore[attr-defined]
        still_trashed = await test_pool.fetchval(
            "SELECT count(*) FROM call_bot.contacts_trash WHERE id = $1", old
        )
        assert still_trashed == 1


class TestAdopt:
    async def test_an_ownerless_card_is_adopted_not_duplicated(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        existing = await _card_with_phone(
            test_pool, "+998911100003", assigned_to=None, status="new"
        )
        before = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")

        outcome = await _save(service, _phone("998911100003"))

        assert outcome.contact_id == existing  # type: ignore[attr-defined]
        assert outcome.adopted is True  # type: ignore[attr-defined]
        assert (
            await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts") == before
        )
        row = await test_pool.fetchrow(
            "SELECT status, assigned_to, disposition, pipeline_added_at"
            " FROM call_bot.contacts WHERE id=$1",
            existing,
        )
        assert row["status"] == "hot"
        assert row["assigned_to"] == ADDER
        assert row["disposition"] == "manually_added"
        assert row["pipeline_added_at"] is not None
        assert await _events(test_pool, existing, "added_to_pipeline") == 1

    async def test_a_card_held_by_another_manager_names_him_as_previous_holder(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        existing = await _card_with_phone(
            test_pool, "998911100004", assigned_to=OTHER, status="called"
        )

        outcome = await _save(service, _phone("998911100004"))

        assert outcome.contact_id == existing  # type: ignore[attr-defined]
        assert outcome.previous_holder == OTHER  # type: ignore[attr-defined]

    async def test_previous_call_side_state_is_cleared_on_adopt(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # An adopted girl must not carry a stale return-to-queue schedule from
        # her previous life (mark_adopted_on_conn's reset trio).
        existing = await _card_with_phone(
            test_pool,
            "998911100015",
            assigned_to=None,
            status="called",
            noanswer_streak=3,
            last_call_status="NOANSWER",
            available_from=date(2027, 1, 1),
        )

        await _save(service, _phone("998911100015"))

        row = await test_pool.fetchrow(
            "SELECT noanswer_streak, last_call_status, available_from"
            " FROM call_bot.contacts WHERE id = $1",
            existing,
        )
        assert row["noanswer_streak"] == 0
        assert row["last_call_status"] is None
        assert row["available_from"] is None

    async def test_a_leftover_hot_status_without_pipeline_marker_is_adopted(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # `hot` + another owner but pipeline_added_at NULL is a LEFTOVER, not an
        # active pipeline card — the save must adopt, exactly as the screen
        # promised «Номер свободен» (the save-side _is_pipeline_active copy).
        existing = await _card_with_phone(
            test_pool, "998911100016", assigned_to=OTHER, status="hot"
        )
        await test_pool.execute(
            "UPDATE call_bot.contacts SET pipeline_added_at = NULL WHERE id = $1",
            existing,
        )

        outcome = await _save(service, _phone("998911100016"))

        assert outcome.contact_id == existing  # type: ignore[attr-defined]
        assert outcome.adopted is True  # type: ignore[attr-defined]

    async def test_a_self_adopt_strips_his_own_list_before_returning(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # The synchronous strip is what stops the adder's own re-render from
        # racing the background hand-over and showing her twice.
        existing = await _card_with_phone(
            test_pool, "998911100017", assigned_to=ADDER, status="called"
        )

        await _save(service, _phone("998911100017"))

        take_replace = cast("AsyncMock", service._take_replace)
        take_replace.strip_now.assert_awaited_once_with(ADDER, existing)

    async def test_a_redis_failure_after_the_commit_does_not_fail_the_save(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # A self-adopt awaits strip_now — the one post-commit call that can
        # raise. The card is already committed, so the save must still succeed.
        existing = await _card_with_phone(
            test_pool, "998911100014", assigned_to=ADDER, status="called"
        )
        take_replace = cast("AsyncMock", service._take_replace)
        take_replace.strip_now.side_effect = redis_exceptions.ConnectionError(
            "redis is down"
        )

        outcome = await _save(service, _phone("998911100014"))

        assert outcome.contact_id == existing  # type: ignore[attr-defined]
        assert outcome.adopted is True  # type: ignore[attr-defined]

    async def test_the_existing_numbers_are_kept_and_the_new_one_added(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        existing = await _card_with_phone(
            test_pool, "+998911100005", assigned_to=None, status="new"
        )

        await _save(
            service, _phone("998911100005", primary=False), _phone("998911100055")
        )

        rows = await test_pool.fetch(
            "SELECT phone, is_primary FROM call_bot.contact_phones WHERE contact_id=$1",
            existing,
        )
        stored = {r["phone"] for r in rows}
        assert stored == {"+998911100005", "998911100055"}
        assert sum(1 for r in rows if r["is_primary"]) == 1

    async def test_the_adders_own_pipeline_card_is_updated_without_a_second_event(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # A webapp double-submit must be idempotent.
        existing = await _card_with_phone(
            test_pool, "998911100006", assigned_to=ADDER, status="hot"
        )
        await test_pool.execute(
            "UPDATE call_bot.contacts SET pipeline_added_at = now() WHERE id=$1",
            existing,
        )

        outcome = await _save(service, _phone("998911100006"))

        assert outcome.contact_id == existing  # type: ignore[attr-defined]
        assert await _events(test_pool, existing, "added_to_pipeline") == 0
        assert outcome.previous_holder is None  # type: ignore[attr-defined]


class TestRefusals:
    async def test_two_numbers_on_two_cards_refuse_and_write_nothing(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        first = await _card_with_phone(test_pool, "998911100007", assigned_to=None)
        second = await _card_with_phone(test_pool, "998911100008", assigned_to=None)
        before = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")

        with pytest.raises(ManualAddRefused) as caught:
            await _save(
                service,
                _phone("998911100007"),
                _phone("998911100008", primary=False),
            )

        assert caught.value.code is ManualAddRefusalCode.TWO_CARDS
        assert caught.value.contact_ids == tuple(sorted((first, second)))
        assert (
            await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts") == before
        )

    async def test_a_girl_in_the_program_is_refused(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # Adopting her would flip her to `hot` and pull her OUT of the program.
        existing = await _card_with_phone(
            test_pool, "998911100009", assigned_to=OTHER, status="in_program"
        )

        with pytest.raises(ManualAddRefused) as caught:
            await _save(service, _phone("998911100009"))

        assert caught.value.code is ManualAddRefusalCode.IN_PROGRAM
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id=$1", existing
        )
        assert status == "in_program"

    async def test_another_managers_pipeline_card_is_refused(
        self, service: ManualAddService, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        await _card_with_phone(
            test_pool, "998911100010", assigned_to=OTHER, status="hot"
        )
        await test_pool.execute(
            "UPDATE call_bot.contacts SET pipeline_added_at = now()"
            " WHERE assigned_to = $1",
            OTHER,
        )

        with pytest.raises(ManualAddRefused) as caught:
            await _save(service, _phone("998911100010"))

        assert caught.value.code is ManualAddRefusalCode.TAKEN

    async def test_a_call_in_progress_is_refused(
        self,
        service: ManualAddService,
        call_state: AsyncMock,
        test_pool: asyncpg.Pool,
        cleanup_pg: None,
    ) -> None:
        await _card_with_phone(
            test_pool, "998911100011", assigned_to=OTHER, status="assigned"
        )
        call_state.get_state.return_value = ContactState(started_at=1_700_000_000.0)

        with pytest.raises(ManualAddRefused) as caught:
            await _save(service, _phone("998911100011"))

        assert caught.value.code is ManualAddRefusalCode.CALL_IN_PROGRESS


class TestConcurrency:
    async def test_two_simultaneous_saves_of_one_number_never_make_twins(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # The whole point of the phase: the guard is the SAVE, and it holds
        # under two connections racing on the same number.
        def _make() -> ManualAddService:
            contacts = ContactRepository(test_pool)
            state = AsyncMock(spec=RedisCallState)
            state.get_state.return_value = ContactState()
            return ManualAddService(
                contacts=contacts,
                phones=ContactPhoneRepository(test_pool),
                pool=test_pool,
                pipeline_entry=PipelineEntryService(
                    pipeline_writer=CandidateEventsRepository(test_pool),
                    contacts=contacts,
                ),
                gate=AsyncMock(spec=ObzvonGateReader),
                call_state=state,
                take_replace=AsyncMock(spec=TakeReplaceService),
            )

        results = await asyncio.gather(
            _save(_make(), _phone("998911100012"), adder=ADDER),
            _save(_make(), _phone("998911100012"), adder=OTHER),
            return_exceptions=True,
        )

        # Neither raised anything unexpected: each either created or adopted.
        for r in results:
            assert not isinstance(r, BaseException) or isinstance(r, ManualAddRefused)
        holders = await test_pool.fetch(
            r"""SELECT count(DISTINCT contact_id) AS n
                FROM call_bot.contact_phones
                WHERE regexp_replace(phone, '\D', '', 'g') = '998911100012'"""
        )
        assert holders[0]["n"] == 1

    async def test_one_card_adopted_through_two_numbers_gets_one_holder(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # Two managers adopt the SAME card via its two DIFFERENT numbers: the
        # digit advisory locks do not overlap, so the row lock in
        # get_for_update_on_conn is the only thing serializing them.
        existing = await _card_with_phone(
            test_pool, "998911100018", assigned_to=None, status="new"
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1, $2)",
            existing,
            "998911100019",
        )

        def _make() -> ManualAddService:
            contacts = ContactRepository(test_pool)
            state = AsyncMock(spec=RedisCallState)
            state.get_state.return_value = ContactState()
            return ManualAddService(
                contacts=contacts,
                phones=ContactPhoneRepository(test_pool),
                pool=test_pool,
                pipeline_entry=PipelineEntryService(
                    pipeline_writer=CandidateEventsRepository(test_pool),
                    contacts=contacts,
                ),
                gate=AsyncMock(spec=ObzvonGateReader),
                call_state=state,
                take_replace=AsyncMock(spec=TakeReplaceService),
            )

        results = await asyncio.gather(
            _save(_make(), _phone("998911100018"), adder=ADDER),
            _save(_make(), _phone("998911100019"), adder=OTHER),
            return_exceptions=True,
        )

        # The loser is refused TAKEN on the re-read of the locked row — never
        # a second silent adopt over the winner.
        refused = [r for r in results if isinstance(r, ManualAddRefused)]
        outcomes = [r for r in results if not isinstance(r, BaseException)]
        assert len(outcomes) == 1
        assert len(refused) == 1
        events = await _events(test_pool, existing, "added_to_pipeline")
        assert events == 1
