"""THE invariant: no phone (by digits) ever lives on two LIVE contacts.

Driven through ALL THREE writers of `contact_phones`, because closing only one
mouth leaves the bug alive: the manual-add save, the form edit, and ad intake.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import asyncpg
import pytest
import pytest_asyncio

from apps.call_bot.errors import ManualAddRefusalCode, ManualAddRefused
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.contact_form_service import ContactFormService, PhoneUpdate
from apps.call_bot.services.manual_add_service import ManualAddService
from apps.call_bot.services.pipeline_entry import PipelineEntryService
from apps.call_bot.services.take_replace_service import TakeReplaceService
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from db.migrate import run_migrations
from libs.ad_intake import AdIntakeRepository
from libs.ad_intake.channel import Channel
from libs.ad_intake.service import IntakeService
from libs.repositories.protocols import ObzvonGateReader

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
]

_TG_CHANNEL = Channel(
    source="telegram_ad", pool_flag_column="receives_ad_leads", icon="i"
)

MANAGER = 810001
OTHER = 810002

_INVARIANT_SQL = r"""
    SELECT regexp_replace(phone, '\D', '', 'g') AS d,
           count(DISTINCT contact_id) AS n
    FROM call_bot.contact_phones
    GROUP BY 1
    HAVING count(DISTINCT contact_id) > 1
"""


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def _ensure_migrations(test_pool: asyncpg.Pool) -> None:
    await run_migrations(test_pool)


async def _violations(pool: asyncpg.Pool) -> list[asyncpg.Record]:
    return list(await pool.fetch(_INVARIANT_SQL))


def _manual_add(pool: asyncpg.Pool) -> ManualAddService:
    contacts = ContactRepository(pool)
    call_state = AsyncMock(spec=RedisCallState)
    call_state.get_state.return_value = ContactState()
    return ManualAddService(
        contacts=contacts,
        phones=ContactPhoneRepository(pool),
        pool=pool,
        pipeline_entry=PipelineEntryService(
            pipeline_writer=CandidateEventsRepository(pool), contacts=contacts
        ),
        gate=AsyncMock(spec=ObzvonGateReader),
        call_state=call_state,
        take_replace=AsyncMock(spec=TakeReplaceService),
    )


def _form(pool: asyncpg.Pool) -> ContactFormService:
    contacts = ContactRepository(pool)
    return ContactFormService(
        contact_reader=contacts,
        field_updater=contacts,
        phone_reader=ContactPhoneRepository(pool),
        phone_writer=ContactPhoneRepository(pool),
        pool=pool,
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


async def _save(service: ManualAddService, number: str, *, adder: int = MANAGER) -> int:
    outcome = await service.create_contact(
        telegram_id=adder, name="Зайнаб", phones=[_phone(number)]
    )
    return outcome.contact_id


async def _edit(
    service: ContactFormService, contact_id: int, *numbers: str, editor: int = MANAGER
) -> None:
    await service.update_form(
        contact_id,
        telegram_id=editor,
        name=None,
        city=None,
        age=None,
        height=None,
        weight=None,
        children_count=None,
        cesarean_count=None,
        blood_type=None,
        phones=[_phone(n, primary=(i == 0)) for i, n in enumerate(numbers)],
    )


class TestWriterOne:
    async def test_adopting_an_obzvon_card_keeps_one_holder(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # A card sitting in the call queue, stored with the «+» spelling the
        # form uses; the manager types the bare digits.
        existing = await test_pool.fetchval(
            "INSERT INTO call_bot.contacts (name, status) VALUES ('Q','new')"
            " RETURNING id"
        )
        await test_pool.execute(
            "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1,$2)",
            existing,
            "+998921000001",
        )

        adopted = await _save(_manual_add(test_pool), "998921000001")

        assert adopted == existing
        assert await _violations(test_pool) == []

    async def test_a_second_manager_cannot_take_a_pipeline_card(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        service = _manual_add(test_pool)
        await _save(service, "+998921000009")

        with pytest.raises(ManualAddRefused) as caught:
            await _save(service, "998921000009", adder=OTHER)

        assert caught.value.code is ManualAddRefusalCode.TAKEN
        assert await _violations(test_pool) == []


class TestWriterTwo:
    async def test_a_manager_cannot_type_another_live_cards_number(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # The second mouth: update_form validated format and ownership of the
        # CARD, nothing else — so this used to SUCCEED and make two live cards
        # share one number, a twin without creating a card.
        manual = _manual_add(test_pool)
        hers = await _save(manual, "998921000002")
        his = await _save(manual, "998921000003", adder=MANAGER)

        with pytest.raises(ManualAddRefused) as caught:
            await _edit(_form(test_pool), his, "998921000002")

        assert caught.value.code is ManualAddRefusalCode.TWO_CARDS
        assert hers in caught.value.contact_ids
        assert await _violations(test_pool) == []

    async def test_a_legal_edit_still_saves_and_can_delete_a_number(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        # REPLACE semantics are KEPT on the edit path (hand-off gotcha): the
        # form is prefilled, so a removed number means the manager deleted it.
        manual = _manual_add(test_pool)
        card = await _save(manual, "998921000004")
        form = _form(test_pool)

        await _edit(form, card, "998921000004", "998921000005")
        await _edit(form, card, "998921000004")

        stored = await test_pool.fetch(
            "SELECT phone FROM call_bot.contact_phones WHERE contact_id=$1", card
        )
        assert [r["phone"] for r in stored] == ["998921000004"]
        assert await _violations(test_pool) == []

    async def test_its_own_number_is_not_a_conflict_with_itself(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        manual = _manual_add(test_pool)
        card = await _save(manual, "+998921000006")

        await _edit(_form(test_pool), card, "998921000006")

        assert await _violations(test_pool) == []


class TestWriterThree:
    async def test_ad_intake_does_not_duplicate_a_manually_added_number(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        manual = _manual_add(test_pool)
        await _save(manual, "+998921000007")
        intake = IntakeService(AdIntakeRepository(test_pool))

        await intake.submit(
            channel=_TG_CHANNEL,
            telegram_id=None,
            name="Ad Lead",
            age=None,
            phone_e164="+998921000007",
            has_ad=True,
        )

        assert await _violations(test_pool) == []


class TestConcurrency:
    async def test_manual_add_and_ad_intake_racing_one_number(
        self, test_pool: asyncpg.Pool, cleanup_pg: None
    ) -> None:
        intake = IntakeService(AdIntakeRepository(test_pool))

        await asyncio.gather(
            _save(_manual_add(test_pool), "998921000008"),
            intake.submit(
                channel=_TG_CHANNEL,
                telegram_id=None,
                name="Ad Lead",
                age=None,
                phone_e164="+998921000008",
                has_ad=True,
            ),
            return_exceptions=True,
        )

        assert await _violations(test_pool) == []
