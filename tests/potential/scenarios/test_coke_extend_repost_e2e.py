"""Bug #1 E2E: coke-extend confirm re-posts the card as a fresh bottom message.

Drives the real dispatcher through [📅 Продлить] → reason → [✅ Подтвердить] and
asserts the card is RE-POSTED (new main_msg_id, old card deleted) rather than
edited in place.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import date
from unittest.mock import patch

import asyncpg
import pytest

from db.migrate import run_migrations
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.services.claude_process_manager import StreamEvent
from libs.templates.main_keyboard import TabSwitch
from potential.features.potential_pipeline.callbacks import (
    PeriodSub,
    PeriodSubAction,
    PotListOpen,
)
from potential.models.enums import EventType
from potential.providers.normalizer import NormalizerProcessManager
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.services.period_service import PeriodService
from tests.conftest import create_test_contact_pg

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TID = 70_007
_REASON = "Врач назначил вторую упаковку КОК."


async def _one_frame_animation(bot: object, chat_id: int, draft_id: int) -> None:
    await bot.send_message_draft(  # type: ignore[attr-defined]
        chat_id=chat_id, draft_id=draft_id, text="🔧 Настраиваю ответ."
    )
    while True:  # pragma: no cover - cancelled while sleeping
        await asyncio.sleep(3600)


async def _fake_send(chat_id: int, prompt: str) -> AsyncIterator[StreamEvent]:
    await asyncio.sleep(0)
    yield StreamEvent(kind="end", text=_REASON)


async def _main_msg_id(redis: object) -> int | None:
    raw = await redis.hget(f"call:session:{_TID}", "main_msg_id")  # type: ignore[attr-defined]
    return int(raw) if raw else None


async def test_coke_extend_confirm_reposts_card(
    e2e_bot,  # type: ignore[no-untyped-def]
    seeded_trainee,  # type: ignore[no-untyped-def]
    test_pool: asyncpg.Pool,
) -> None:
    del seeded_trainee
    await run_migrations(test_pool)

    contact = await create_test_contact_pg(test_pool, name="Coke Repost E2E")
    await test_pool.execute(
        "UPDATE call_bot.contacts SET status = 'hot', assigned_to = $1, "
        "pipeline_added_at = now() WHERE id = $2",
        _TID,
        contact.id,
    )
    repo = CandidateEventsRepository(test_pool)
    await repo.append(
        contact_id=contact.id,
        event_type=EventType.ADDED_TO_PIPELINE,
        payload={},
        created_by=_TID,
    )
    period = PeriodService(writer=repo, bulk=repo)
    waiting_id = await period.save_waiting_period(
        contact_id=contact.id, telegram_id=_TID, expected_date=date(2026, 5, 1)
    )
    await period.complete_period_waiting(
        contact_id=contact.id,
        telegram_id=_TID,
        previous_waiting_event_id=waiting_id,
        period_date=date(2026, 5, 1),
    )
    await period.start_coke(
        contact_id=contact.id, telegram_id=_TID, start_date=date(2026, 5, 14)
    )

    container = e2e_bot.dispatcher["dishka_container"]
    pm = await container.get(NormalizerProcessManager)
    pm.send = _fake_send
    pm.is_alive = lambda _tid: True
    redis = e2e_bot._redis

    with (
        patch("libs.services.claude_streaming.waiting_animation", _one_frame_animation),
        patch("libs.flows.text_input_cli.waiting_animation", _one_frame_animation),
    ):
        await e2e_bot.send_message("/start")
        await e2e_bot.click_button(TabSwitch(to="potential").pack())
        await e2e_bot.click_button(PotListOpen(contact_id=contact.id).pack())

        card_msg_id = await _main_msg_id(redis)
        assert card_msg_id is not None

        await e2e_bot.click_button(
            PeriodSub(action=PeriodSubAction.COKE_EXTEND, contact_id=contact.id).pack()
        )
        await e2e_bot.send_message(_REASON)
        await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    # The card was re-posted: main_msg_id now points at a NEW bottom message.
    new_main_id = await _main_msg_id(redis)
    assert new_main_id is not None
    assert new_main_id != card_msg_id, "card must be re-posted as a fresh message"

    # The old card message + CLI clutter were deleted (deleteMessages, plural)
    # as part of the re-post.
    delete_calls = [
        r for r in e2e_bot.get_all_requests() if r.method == "deleteMessages"
    ]
    assert delete_calls, "re-post must delete the old card + clutter"

    # The new bottom message is tracked in the /start cleanup list (checklist
    # #2: the id is durable in Redis — survives a bot restart, so the next
    # action edits the right message).
    cleanup = await redis.lrange(f"call:session:{_TID}:cleanup", 0, -1)
    assert str(new_main_id) in cleanup

    # Checklist #5: the re-post does NOT re-pin the anchor — no growing stream of
    # "X закрепил(а) …" service messages. Only /start pins (once, at the start).
    pin_calls = [r for r in e2e_bot.get_all_requests() if r.method == "pinChatMessage"]
    assert len(pin_calls) <= 1, "re-post must not re-pin the anchor"
