"""card_ops — the shared card post/edit helpers (T1). Behaviour-preserving
merge of the 3 edit-dups + 2 post-blocks; parse_mode stays None here (T2 flips
it to HTML)."""

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramNotFound
from aiogram.types import InlineKeyboardMarkup

from apps.lab.features.board.card_ops import (
    edit_card_caption_raw,
    post_card_photo,
)
from apps.lab.features.board.intake_render import card_caption
from apps.lab.features.board.render import card_keyboard, force_uz
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.services.conftest import _instant


async def test_edit_card_caption_raw_suppresses_edit_errors() -> None:
    # A stale/deleted card must not turn a committed transition into error-topic
    # noise (handlers.md §18): _EDIT_ERRORS are swallowed + logged at WARNING.
    bot = AsyncMock(spec=Bot)
    bot.edit_message_caption.side_effect = TelegramNotFound(
        method=MagicMock(), message="Bad Request: message to edit not found"
    )
    sender = GroupSender(bot, sleeper=_instant)
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    with structlog.testing.capture_logs() as logs:
        await edit_card_caption_raw(sender, -100, 42, "cap", kb)  # must not raise
    assert any(
        e["event"] == "lab_board_edit_failed" and e["log_level"] == "warning"
        for e in logs
    )
    await sender.stop()


async def test_edit_card_caption_raw_honours_log_event() -> None:
    # The intake sync path keeps its distinct analytics key `lab_card_sync_failed`.
    bot = AsyncMock(spec=Bot)
    bot.edit_message_caption.side_effect = TelegramNotFound(
        method=MagicMock(), message="gone"
    )
    sender = GroupSender(bot, sleeper=_instant)
    with structlog.testing.capture_logs() as logs:
        await edit_card_caption_raw(
            sender,
            -100,
            42,
            "cap",
            InlineKeyboardMarkup(inline_keyboard=[]),
            log_event="lab_card_sync_failed",
        )
    assert any(e["event"] == "lab_card_sync_failed" for e in logs)
    await sender.stop()


async def test_post_card_photo_builds_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    force_uz()
    send = make_lab_send(send_id=5, program="surrogate", status="announced")
    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=70)
    sender = GroupSender(bot, sleeper=_instant)

    msg = await post_card_photo(
        sender,
        group_id=-100,
        thread_id=9,
        photo="pX",
        send=send,
        snapshot=snap,
        place="board",
        expanded=False,
        jump_url=None,
        manager=None,
    )

    assert msg.message_id == 70
    kwargs = bot.send_photo.await_args.kwargs
    assert kwargs["caption"] == card_caption(send, snap, expanded=False, manager=None)
    assert kwargs["reply_markup"] == card_keyboard(
        send, place="board", expanded=False, collected=snap.collected, jump_url=None
    )
    assert kwargs["message_thread_id"] == 9
    assert kwargs["photo"] == "pX"
    await sender.stop()
