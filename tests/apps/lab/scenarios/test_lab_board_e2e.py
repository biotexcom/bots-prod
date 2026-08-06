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
from apps.lab.services.lab_send_watchman import drain_pending_surface_tasks
from apps.lab.services.send_service import SendService
from libs.topics.topic_service import TopicService
from tests.apps.lab.conftest import rich_groups, rich_rows
from tests.apps.lab.scenarios.conftest import GROUP_ID, OPERATOR_ID
from tests.mock_server import MockTelegramBot

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def _create_send(bot: MockTelegramBot, program: LabProgram) -> int:
    # F2-32: create_send posts ONLY the board card — no personal topic yet
    # (the topic is created lazily by one of the 3 triggers: Keldi / first
    # delivered question / the blue Mavzu button). F2-29: the board-card post
    # is now backgrounded — drain it so the card exists deterministically.
    container = bot._lab_container  # type: ignore[attr-defined]
    async with container() as rc:
        svc: SendService = await rc.get(SendService)
        sid = await svc.create_send(
            lab_id=7, program=program, passport_file_id="passport-file"
        )
    await drain_pending_surface_tasks()
    return sid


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
    # queue №10 + T30: the ANNOUNCED board card carries ✅ + ❌ and no 📂 — the
    # blue create-on-press Mavzu is gone, and F2-32 still means no topic exists
    # at send time, so there is nothing to link to yet. The [📋] toggle is gone
    # too (the card is a rich message and the client expands its groups).
    board_card = lab_e2e_bot.chat_state.find_message_with_button(
        lab_e2e_bot.chat_id, "✅ Keldi"
    )
    assert board_card is not None and board_card.reply_markup is not None
    flat = [b for row in board_card.reply_markup["inline_keyboard"] for b in row]
    assert len(flat) == 2  # ✅ + ❌

    await lab_e2e_bot.click_button_by_text("✅ Keldi")  # confirm row
    await lab_e2e_bot.click_button_by_text("✅ Ha, keldi")  # commit

    send = await LabRepository(test_pool).get(sid)
    assert send is not None and send.status == "arrived"
    # F2-32 trigger #1: "Keldi" lazily opens the topic AFTER the arrival status
    # transition commits — came, then topic_created (the reverse of the old
    # eager-at-send order).
    assert await _event_types(test_pool, sid) == [
        "announced",
        "came",
        "topic_created",
    ]


async def test_board_lives_in_general(
    lab_e2e_bot: MockTelegramBot, test_pool: asyncpg.Pool
) -> None:
    # item 13: bootstrap renamed General to the board title; new girl cards post
    # into thread 1 (General), not a separate board topic.
    from apps.lab.features.board.render import force_lang
    from apps.lab.features.board.templates import BoardTemplates
    from libs.topics.topic_service import GENERAL_THREAD_ID

    force_lang("uz")
    general = lab_e2e_bot.chat_state.get_forum_topic(GROUP_ID, GENERAL_THREAD_ID)
    assert general is not None
    assert general.name == BoardTemplates.board_topic_title()

    await _create_send(lab_e2e_bot, LabProgram.SURROGATE)
    board_card = lab_e2e_bot.chat_state.find_message_with_button(
        lab_e2e_bot.chat_id, "✅ Keldi"
    )
    assert board_card is not None
    # General is posted wire-correct with message_thread_id=None, not 1 (F-2A-1).
    assert board_card.message_thread_id is None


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

    # F2-32: the "Keldi" press just above lazily created the topic; the board
    # 📂 is now a live green jump-link.
    assert "topic_created" in await _event_types(test_pool, sid)

    # simulate a sweep: delete the topic + NULL the DB thread + clear the cache
    # + repaint the board card exactly as scheduled_jobs does. T30: the card
    # loses its 📂 row entirely rather than flipping to a blue callback — a
    # press that CREATED a topic would create a second one beside the room's.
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

    # T30: nothing is left to press — the swept card carries no 📂 at all.
    swept = lab_e2e_bot.chat_state.find_message_with_button(
        lab_e2e_bot.chat_id, "✅ Keldi"
    )
    if swept is not None and swept.reply_markup is not None:
        labels = [
            b["text"] for row in swept.reply_markup["inline_keyboard"] for b in row
        ]
        assert "📂 Mavzu" not in labels

    # The REBUILD path itself is unchanged and still self-heals — it is now
    # driven by `ensure_send_surface` (the watchman's retry) rather than by a
    # human press.
    async with container() as rc:
        board = await rc.get(BoardService)
        await board.open_topic(sid, operator_id=OPERATOR_ID)
    assert "topic_restored" in await _event_types(test_pool, sid)


async def test_general_text_is_deleted_and_never_reaches_the_engine(
    lab_e2e_bot: MockTelegramBot,
    test_pool: asyncpg.Pool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fix-3 §4.19 (item t): General carries board cards only. An operator's
    text there is deleted by the guard and reaches no dialog — proven end to end
    through the real dispatcher + real middleware + the real conductor."""
    import asyncio
    from typing import Any
    from unittest.mock import AsyncMock, patch

    from aiogram.types import Chat, Message, Update, User

    from libs.flows import topic_turns
    from libs.topics.topic_service import GENERAL_THREAD_ID
    from tests.apps.lab.scenarios.conftest import OPERATOR_ID

    monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)
    operator = User(id=OPERATOR_ID, is_bot=False, first_name="Operator")
    msg = Message(
        message_id=910_001,
        date=0,  # type: ignore[arg-type]
        chat=Chat(id=GROUP_ID, type="supergroup"),
        message_thread_id=GENERAL_THREAD_ID,
        from_user=operator,
        text="Umumiy savol: natijalar qachon tayyor?",
    ).as_(lab_e2e_bot.bot)
    update = Update(update_id=987_100, message=msg)

    seen: list[dict[str, Any]] = []

    async def scripted(*args: Any, **kwargs: Any) -> tuple[str, str | None]:
        seen.append({"prompt": args[3], "route": kwargs.get("route")})
        return ("Ertaga tayyor bo'ladi.", None)

    with patch("libs.flows.brain_dialog.run_once", AsyncMock(side_effect=scripted)):
        await lab_e2e_bot.dispatcher.feed_update(lab_e2e_bot.bot, update)
        await asyncio.sleep(0.05)  # the conductor would have fired by now

    assert not seen, "a General line still reached the dialog engine"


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
        (LabProgram.SURROGATE, 35),
        (LabProgram.SURROGATE_DONOR, 37),
        (LabProgram.DONOR, 12),
    ],
)
async def test_program_variants_list(
    lab_e2e_bot: MockTelegramBot, program: LabProgram, expected: int
) -> None:
    from apps.lab.features.board.panels import panel_items

    assert len(panel_items(program)) == expected
    await _create_send(lab_e2e_bot, program)
    # F2-32: only the board card exists at this point (no topic yet). queue №10:
    # there is nothing to press — the whole panel travels IN the card as
    # collapsed groups of native checkboxes, so the assertion reads the tree.
    board_card = lab_e2e_bot.chat_state.find_message_with_button(
        lab_e2e_bot.chat_id, "✅ Keldi"
    )
    assert board_card is not None
    assert board_card.get_button_callback_data("📋 Ro'yxat") is None
    assert board_card.rich_message is not None
    assert len(rich_rows(board_card.rich_message)) == expected
    assert rich_groups(board_card.rich_message)  # …grouped, and collapsed
