"""E2E: fetch list page + render card via the potential services (Phase S5b)."""

from __future__ import annotations

from unittest.mock import AsyncMock

import asyncpg
import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.contact_repo import ContactRepository
from call_bot.repositories.redis_session import RedisTraineeSession
from db.migrate import run_migrations
from potential.features.potential_pipeline.render.list_view import (
    drain_pending_list_renders,
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    drain_pending_card_renders,
    fire_and_forget_card_render,
)
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.repositories.contact_potential_repo import ContactPotentialRepository
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.card_service import TraineeCardService
from potential.services.filter_counts_service import FilterCountsService
from potential.services.list_service import ListPageService
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
]


async def test_single_candidate_end_to_end(
    test_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    """Seed pipeline contact -> fetch list -> open card -> Режим 1."""
    await run_migrations(test_pool)

    telegram_id = 55555
    contact = await create_test_contact_pg(test_pool, name="Маша")
    contact_id = contact.id
    await test_pool.execute(
        """
        UPDATE call_bot.contacts
        SET status = 'hot', assigned_to = $1, pipeline_added_at = now()
        WHERE id = $2
        """,
        telegram_id,
        contact_id,
    )

    from potential.models.enums import EventType

    events_repo = CandidateEventsRepository(test_pool)
    await events_repo.append(
        contact_id=contact_id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=telegram_id,
    )

    pot_session = RedisPotentialSession(FakeRedis(decode_responses=True))
    trainee_session = RedisTraineeSession(FakeRedis(decode_responses=True))
    contact_reader = ContactPotentialRepository(test_pool)
    counts_service = FilterCountsService(
        reader=contact_reader,
        events=events_repo,
    )
    list_service = ListPageService(
        reader=contact_reader,
        events=events_repo,
        counts_reader=counts_service,
    )
    card_service = TraineeCardService(
        contacts=ContactRepository(test_pool),
        phones=ContactPhoneRepository(test_pool),
        events=events_repo,
    )

    # Fabricate Bot that records outgoing messages.
    bot = AsyncMock()
    sent = AsyncMock()
    sent.message_id = 9001
    bot.send_message.return_value = sent

    # S5b: /start installs the main message; simulate that by seeding main_msg_id.
    await trainee_session.save_main_msg_id(telegram_id, 9001)
    msg_id = await trainee_session.get_main_msg_id(telegram_id)
    assert msg_id == 9001

    has = await contact_reader.has_candidates_in_pipeline(telegram_id)
    assert has is True

    page = await list_service.fetch_page(
        telegram_id,
        filter_=None,
        page=1,
    )
    assert len(page.rows) == 1
    assert page.total == 1

    await pot_session.save_ui_state(
        telegram_id, page=1, filter_key=None, opened_contact_id=None
    )

    # Render list (edit).
    fire_and_forget_list_render(bot, telegram_id, page, msg_id=msg_id)
    await drain_pending_list_renders()
    assert bot.edit_message_text.await_count >= 1
    list_call = bot.edit_message_text.call_args
    first_edit_text = list_call.args[0] if list_call.args else list_call.kwargs["text"]
    assert "<b>1/1</b>" in first_edit_text
    assert "Маша" in first_edit_text

    # Open the card.
    card = await card_service.fetch_card(contact_id, telegram_id)
    fire_and_forget_card_render(bot, telegram_id, card, msg_id=msg_id)
    await drain_pending_card_renders()
    card_call = bot.edit_message_text.call_args
    card_edit_text = card_call.args[0] if card_call.args else card_call.kwargs["text"]
    # S14 Rule 10 + §7.5: empty tracks render no placeholder lines.
    assert "Цикл/Коки — не назначено" not in card_edit_text
    assert "Анализы — не назначено" not in card_edit_text
    assert "Маша" in card_edit_text
    card_kb = card_call.kwargs["reply_markup"]
    # S23a: 5-row layout (2 action pairs + flight/edit + archive/return + back).
    assert len(card_kb.inline_keyboard) == 5
