"""E2E: the manual-add flow adopts instead of duplicating.

The SCREEN half runs through the real dispatcher, real middleware and real
services against MockTelegramBot; the SAVE half runs through the real
ManualAddService against the real Postgres (the webapp endpoint's own HTTP
mapping is covered by tests/apps/call_bot/api/webapp/test_contact.py).
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

import asyncpg
import pytest

from apps.call_bot.errors import ManualAddRefusalCode, ManualAddRefused
from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from apps.call_bot.repositories.contact_repo import ContactRepository
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.repositories.redis_session import RedisTraineeSession
from apps.call_bot.services.contact_form_service import PhoneUpdate
from apps.call_bot.services.manual_add_service import ManualAddService
from apps.call_bot.services.pipeline_entry import PipelineEntryService
from apps.call_bot.services.take_replace_service import (
    TakeReplaceService,
    drain_pending_take_replace,
)
from apps.potential.repositories.candidate_events_repo import CandidateEventsRepository
from libs.core.config import Settings
from libs.repositories.protocols import ObzvonGateReader
from tests.conftest import create_test_manager_pg

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007  # the e2e_bot user
_HOLDER = 70_008  # «manager B» — the previous holder


def _add_contact_cd() -> str:
    return TraineeAction(action="add_contact").pack()


def _phone(number: str, *, primary: bool = True) -> PhoneUpdate:
    return PhoneUpdate(
        phone=number,
        country_code="UZ",
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


def _manual_add(pool: asyncpg.Pool, bot: Any, redis: Any, settings: Settings):  # type: ignore[no-untyped-def]
    contacts = ContactRepository(pool)
    session = RedisTraineeSession(redis)
    call_state = AsyncMock(spec=RedisCallState)
    call_state.get_state.return_value = ContactState()
    take_replace = TakeReplaceService(
        session=session,
        redis=redis,
        batch=contacts,
        call_state=RedisCallState(redis),
        bot=bot,
        settings=settings,
    )
    return ManualAddService(
        contacts=contacts,
        phones=ContactPhoneRepository(pool),
        pool=pool,
        pipeline_entry=PipelineEntryService(
            pipeline_writer=CandidateEventsRepository(pool), contacts=contacts
        ),
        gate=AsyncMock(spec=ObzvonGateReader),
        call_state=call_state,
        take_replace=take_replace,
    )


async def _screen_text(e2e_bot: Any, phone: str) -> str:
    """Drive /start → ➕ Добавить анкету → type a phone; return the screen."""
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button(_add_contact_cd())
    await e2e_bot.send_message(phone)
    edits = e2e_bot.get_edited_messages()
    return str(edits[-1].data.get("text", ""))


async def _card_with_phone(
    pool: asyncpg.Pool, number: str, **fields: object
) -> int:
    contact_id: int = await pool.fetchval(
        "INSERT INTO call_bot.contacts (name, status) VALUES ('Кандидатка','new')"
        " RETURNING id"
    )
    await pool.execute(
        "INSERT INTO call_bot.contact_phones (contact_id, phone) VALUES ($1,$2)",
        contact_id,
        number,
    )
    for column, value in fields.items():
        await pool.execute(
            f"UPDATE call_bot.contacts SET {column} = $2 WHERE id = $1",
            contact_id,
            value,
        )
    return contact_id


async def test_happy_path_free_number_offers_the_create_button(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool, settings: Settings
) -> None:
    del seeded_trainee
    text = await _screen_text(e2e_bot, "+998931110001")

    assert text == "✅ Номер свободен"
    edits = e2e_bot.get_edited_messages()
    buttons = json.dumps(edits[-1].data.get("reply_markup", ""), ensure_ascii=False)
    assert "Создать анкету" in buttons

    outcome = await _manual_add(
        test_pool, e2e_bot.bot, e2e_bot._redis, settings
    ).create_contact(telegram_id=_TG, name="Зайнаб", phones=[_phone("998931110001")])

    owner = await test_pool.fetchval(
        "SELECT assigned_to FROM call_bot.contacts WHERE id = $1", outcome.contact_id
    )
    assert owner == _TG


async def test_adopt_from_another_manager_is_silent(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool, settings: Settings
) -> None:
    del seeded_trainee
    await create_test_manager_pg(
        test_pool, telegram_id=_HOLDER, role="trainee", pseudonym="Nigora"
    )
    existing = await _card_with_phone(
        test_pool, "+998931110002", status="called", assigned_to=_HOLDER
    )
    redis = e2e_bot._redis
    holder_session = RedisTraineeSession(redis)
    await holder_session.save_batch(_HOLDER, [existing], existing)

    text = await _screen_text(e2e_bot, "+998931110002")
    # The screen says NOTHING about the manager whose list she sits in.
    assert text == "✅ Номер свободен"
    assert "Nigora" not in text

    sent_before = len(e2e_bot.get_sent_messages())
    outcome = await _manual_add(test_pool, e2e_bot.bot, redis, settings).create_contact(
        telegram_id=_TG, name="Зайнаб", phones=[_phone("998931110002")]
    )
    await drain_pending_take_replace()

    assert outcome.contact_id == existing  # adopted, not duplicated
    assert outcome.previous_holder == _HOLDER
    owner = await test_pool.fetchval(
        "SELECT assigned_to FROM call_bot.contacts WHERE id = $1", existing
    )
    assert owner == _TG
    # She left his list, and he was told nothing.
    assert await holder_session.get_batch(_HOLDER) == []
    assert len(e2e_bot.get_sent_messages()) == sent_before


async def test_a_number_with_a_past_shows_one_accordion(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
) -> None:
    del seeded_trainee
    rejected = await _card_with_phone(test_pool, "+998931110003")
    await test_pool.execute(
        "SELECT call_bot.move_to_trash($1, 'rejected', NULL)", rejected
    )
    archived = await _card_with_phone(test_pool, "+998931110003")
    await test_pool.execute(
        """INSERT INTO call_bot.candidate_events
               (contact_id, event_type, payload, created_by)
           VALUES ($1, 'contact_archived', $2::jsonb, NULL)""",
        archived,
        {
            "reason_code": "manager_custom",
            "full_ru": "Пока не хочет участвовать в программе",
            "full_uz": "Hozircha dasturda qatnashishni xohlamaydi",
            "criteria_matched": [],
        },
    )
    await test_pool.execute(
        "SELECT call_bot.move_to_trash($1, 'archived_by_manager', NULL)", archived
    )

    text = await _screen_text(e2e_bot, "+998931110003")

    assert text.startswith("♻️ История")
    assert text.count("<blockquote expandable>") == 1
    assert "👎 Не интересно" in text
    assert "Пока не хочет участвовать в программе" in text
    # Oldest first: the disposition was trashed before the archive.
    assert text.index("👎 Не интересно") < text.index("Пока не хочет")


async def test_a_georgian_number_passes_the_screen_and_the_save(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool, settings: Settings
) -> None:
    del seeded_trainee
    text = await _screen_text(e2e_bot, "+995 571 07 85 22")

    assert text == "✅ Номер свободен"

    georgian = PhoneUpdate(
        phone="+995571078522",
        country_code="GE",
        is_primary=True,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )
    outcome = await _manual_add(
        test_pool, e2e_bot.bot, e2e_bot._redis, settings
    ).create_contact(telegram_id=_TG, name="Aynura", phones=[georgian])

    stored = await test_pool.fetchval(
        "SELECT phone FROM call_bot.contact_phones WHERE contact_id = $1",
        outcome.contact_id,
    )
    assert stored == "+995571078522"
    # A Georgian-only card is deliberately not обзвон-eligible.
    has_uz = await test_pool.fetchval(
        "SELECT has_uz_phone FROM call_bot.contacts WHERE id = $1", outcome.contact_id
    )
    assert has_uz is False


async def test_two_numbers_on_two_cards_refuse_and_write_nothing(  # type: ignore[no-untyped-def]
    e2e_bot, seeded_trainee, test_pool: asyncpg.Pool, settings: Settings
) -> None:
    del seeded_trainee
    await _card_with_phone(test_pool, "998931110004")
    await _card_with_phone(test_pool, "998931110005")
    before = await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts")

    with pytest.raises(ManualAddRefused) as caught:
        await _manual_add(
            test_pool, e2e_bot.bot, e2e_bot._redis, settings
        ).create_contact(
            telegram_id=_TG,
            name="Зайнаб",
            phones=[
                _phone("998931110004"),
                _phone("998931110005", primary=False),
            ],
        )

    assert caught.value.code is ManualAddRefusalCode.TWO_CARDS
    assert await test_pool.fetchval("SELECT count(*) FROM call_bot.contacts") == before
