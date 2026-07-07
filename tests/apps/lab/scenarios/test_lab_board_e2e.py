"""LAB1 E2E — lifecycle, no-show, topic create/rebuild, access, program variants.

Real SendService/BoardService/LabRepository over real PG + fakeredis; Bot =
MockTelegramBot (supergroup); TopicGroupGuard live. The board card is seeded by
calling SendService.create_send directly (the producer/test path, design §1.2);
the operator then drives the card via button clicks.
"""

from __future__ import annotations

import asyncpg
import pytest

from apps.lab.models.enums import LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.send_service import SendService
from libs.topics.topic_service import TopicService
from tests.apps.lab.scenarios.conftest import GROUP_ID
from tests.mock_server import MockTelegramBot

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def _create_send(bot: MockTelegramBot, program: LabProgram) -> int:
    container = bot._lab_container  # type: ignore[attr-defined]
    async with container() as rc:
        svc: SendService = await rc.get(SendService)
        return await svc.create_send(
            lab_id=7, program=program, passport_file_id="passport-file"
        )


async def _event_types(pool: asyncpg.Pool, send_id: int) -> list[str]:
    rows = await pool.fetch(
        "SELECT event_type FROM call_bot.lab_events WHERE send_id=$1 ORDER BY id",
        send_id,
    )
    return [r["event_type"] for r in rows]


async def test_lifecycle_came(
    lab_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    sid = await _create_send(lab_e2e_bot, LabProgram.SURROGATE)
    card = lab_e2e_bot.get_last_bot_message()
    assert card is not None and card.reply_markup is not None
    flat = [b for row in card.reply_markup["inline_keyboard"] for b in row]
    assert len(flat) == 3  # 📋 + ✅ + ❌

    await lab_e2e_bot.click_button_by_text("✅ Keldi")  # confirm row
    await lab_e2e_bot.click_button_by_text("✅ Ha, keldi")  # commit

    send = await LabRepository(test_pool).get(sid)
    assert send is not None and send.status == "arrived"
    assert await _event_types(test_pool, sid) == ["announced", "came"]


async def test_no_show(lab_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool) -> None:
    sid = await _create_send(lab_e2e_bot, LabProgram.DONOR)
    await lab_e2e_bot.click_button_by_text("❌ Kelmadi")
    await lab_e2e_bot.click_button_by_text("❌ Ha, kelmadi")

    send = await LabRepository(test_pool).get(sid)
    assert send is not None and send.status == "no_show"
    assert "no_show" in await _event_types(test_pool, sid)


async def test_topic_create_then_rebuild(
    lab_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    sid = await _create_send(lab_e2e_bot, LabProgram.SURROGATE)
    await lab_e2e_bot.click_button_by_text("✅ Keldi")
    await lab_e2e_bot.click_button_by_text("✅ Ha, keldi")

    # first 📂 → create the personal topic (passport posted + pinned)
    await lab_e2e_bot.click_button_by_text("📂 Mavzu")
    assert "topic_created" in await _event_types(test_pool, sid)

    # simulate a sweep: delete the topic + NULL the DB thread + clear the cache
    # + repaint the board card (🟢 → 🔵) exactly as scheduled_jobs does — so the
    # Mavzu button becomes a clickable callback again (fix-2 §4.10).
    container = lab_e2e_bot._lab_container  # type: ignore[attr-defined]
    async with container() as rc:
        repo = await rc.get(LabRepository)
        topics = await rc.get(TopicService)
        board = await rc.get(BoardService)
        send = await repo.get(sid)
        assert send is not None and send.topic_thread_id is not None
        await topics.delete_topic(group_id=GROUP_ID, thread_id=send.topic_thread_id)
        await topics.forget_thread(group_id=GROUP_ID, key=f"send:{sid}")
        await repo.mark_topic_swept(sid)
        await board.refresh_board_keyboard(sid)

    # second 📂 → rebuild 1:1 by file_id → topic_restored
    await lab_e2e_bot.click_button_by_text("📂 Mavzu")
    assert "topic_restored" in await _event_types(test_pool, sid)


async def test_access_denied_for_non_operator(
    lab_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    sid = await _create_send(lab_e2e_bot, LabProgram.DONOR)
    # Feed a callback from an intruder (not the whitelisted operator).
    from aiogram.types import (
        CallbackQuery,
        Chat,
        InlineKeyboardButton,
        InlineKeyboardMarkup,
        Message,
        Update,
        User,
    )

    card = lab_e2e_bot.get_last_bot_message()
    assert card is not None
    intruder = User(id=999_001, is_bot=False, first_name="Intruder")
    chat = Chat(id=GROUP_ID, type="supergroup")
    msg = Message(
        message_id=card.message_id,
        date=0,  # type: ignore[arg-type]
        chat=chat,
        message_thread_id=lab_e2e_bot.message_thread_id,
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="✅", callback_data=f"labc:arr:{sid}")]
            ]
        ),
    )
    update = Update(
        update_id=987_001,
        callback_query=CallbackQuery(
            id="cb-intruder",
            from_user=intruder,
            chat_instance="ci",
            message=msg,
            data=f"labc:arr:{sid}",
        ),
    )
    await lab_e2e_bot.dispatcher.feed_update(lab_e2e_bot.bot, update)

    # the intruder's click never reached a handler → send stays announced
    send = await LabRepository(test_pool).get(sid)
    assert send is not None and send.status == "announced"


@pytest.mark.parametrize(
    ("program", "expected"),
    [
        (LabProgram.SURROGATE, 33),
        (LabProgram.SURROGATE_DONOR, 36),
        (LabProgram.DONOR, 11),
    ],
)
async def test_program_variants_list(
    lab_e2e_bot: MockTelegramBot, program: LabProgram, expected: int
) -> None:
    from apps.lab.features.board.panels import panel_items

    assert len(panel_items(program)) == expected
    await _create_send(lab_e2e_bot, program)
    await lab_e2e_bot.click_button_by_text("📋 Ro'yxat")
    card = lab_e2e_bot.get_last_bot_message()
    assert card is not None
    # the toggled caption now carries the checklist
    assert card.text is not None and "⬜" in card.text
