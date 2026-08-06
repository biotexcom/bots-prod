"""card_ops — the shared card post/edit helpers.

queue №10 turned the card from a photo-with-HTML-caption into a RICH message, so
these tests moved with it: the helpers keep their NAMES and call sites (the
ast-grep rule and every caller depend on that), and what changed is the wire —
`send_rich_message` / `edit_message_text(rich_message=…)`, no `parse_mode`, no
caption, and the passport riding INSIDE the tree as its first block.
"""

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.types import (
    InlineKeyboardMarkup,
    InputRichBlockParagraph,
    InputRichMessage,
)

from apps.lab.features.board.card_ops import (
    edit_card_rich_raw,
    post_card_photo,
)
from apps.lab.features.board.render import card_keyboard, force_lang
from apps.lab.features.board.rich_card import build_rich_card
from apps.lab.models.enums import LabProgram
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot
from libs.telegram.group_sender import GroupSender
from tests.apps.lab.conftest import rich_groups, rich_text
from tests.apps.lab.services.conftest import _instant

_TREE = InputRichMessage(blocks=[InputRichBlockParagraph(text="cap")])


async def test_edit_card_rich_raw_suppresses_edit_errors() -> None:
    # A stale/deleted card must not turn a committed transition into error-topic
    # noise (handlers.md §18): _EDIT_ERRORS are swallowed + logged at WARNING.
    bot = AsyncMock(spec=Bot)
    bot.edit_message_text.side_effect = TelegramNotFound(
        method=MagicMock(), message="Bad Request: message to edit not found"
    )
    sender = GroupSender(bot, sleeper=_instant)
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    with structlog.testing.capture_logs() as logs:
        await edit_card_rich_raw(sender, -100, 42, _TREE, kb)  # must not raise
    assert any(
        e["event"] == "lab_board_edit_failed" and e["log_level"] == "warning"
        for e in logs
    )
    await sender.stop()


async def test_a_not_modified_400_reads_as_landed_not_lost() -> None:
    """fix-4 F2-62 post-work: the card already shows this content — a benign
    «message is not modified» must return True, or the seam re-posts a DUPLICATE
    card the first time a repeat edit reaches Telegram (post-restart, the
    GroupSender no-op dedup cache is empty)."""
    bot = AsyncMock(spec=Bot)
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: message is not modified"
    )
    sender = GroupSender(bot, sleeper=_instant)
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    assert await edit_card_rich_raw(sender, -100, 42, _TREE, kb) is True
    await sender.stop()


async def test_edit_card_rich_raw_honours_log_event() -> None:
    # The intake sync path keeps its distinct analytics key `lab_card_sync_failed`.
    bot = AsyncMock(spec=Bot)
    bot.edit_message_text.side_effect = TelegramNotFound(
        method=MagicMock(), message="gone"
    )
    sender = GroupSender(bot, sleeper=_instant)
    with structlog.testing.capture_logs() as logs:
        await edit_card_rich_raw(
            sender,
            -100,
            42,
            _TREE,
            InlineKeyboardMarkup(inline_keyboard=[]),
            log_event="lab_card_sync_failed",
        )
    assert any(e["event"] == "lab_card_sync_failed" for e in logs)
    await sender.stop()


async def test_kb_none_strips_the_keyboard_and_no_parse_mode_is_sent() -> None:
    """The tombstone caller passes kb=None → keyboard stripped. And a rich edit
    carries NO `parse_mode`: Bot API 10.2 has none on this path (formatting is
    the blocks), so sending one would be a caller bug the real API rejects."""
    bot = AsyncMock(spec=Bot)
    sender = GroupSender(bot, sleeper=_instant)
    await edit_card_rich_raw(sender, -100, 43, _TREE, None)  # tombstone path
    await sender.stop()
    kwargs = bot.edit_message_text.await_args.kwargs
    assert kwargs["reply_markup"] is None
    assert kwargs.get("parse_mode") is None
    assert kwargs["rich_message"] is _TREE


async def test_post_card_photo_builds_the_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    force_lang("uz")
    send = make_lab_send(send_id=5, program="surrogate", status="announced")
    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    sender = GroupSender(bot, sleeper=_instant)

    msg = await post_card_photo(
        sender,
        group_id=-100,
        thread_id=9,
        photo="AgACAgIAAxkBAAI-photo",
        send=send,
        snapshot=snap,
        place="board",
        jump_url=None,
        manager=None,
        photo_source=None,
    )

    assert msg.message_id == 70
    kwargs = bot.send_rich_message.await_args.kwargs
    assert kwargs["rich_message"] == build_rich_card(
        send, snap, manager=None, photo_file_id="AgACAgIAAxkBAAI-photo"
    )
    assert kwargs["reply_markup"] == card_keyboard(
        send, place="board", collected=snap.collected, jump_url=None
    )
    assert kwargs["message_thread_id"] == 9
    await sender.stop()


async def test_a_document_stored_passport_yields_a_card_with_no_picture(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """queue №3's general rule, applied here: `InputRichBlockPhoto` takes an
    `InputMediaPhoto`, so a passport stored under a DOCUMENT id may not ride it.
    The card posts WITHOUT a top image instead of failing the send — strictly
    better than the «can't use file of type Document as Photo» crash it
    replaced, and the checklist (the point of the card) is untouched."""
    force_lang("uz")
    send = make_lab_send(send_id=5, program="surrogate", status="announced")
    snap = build_initial_snapshot(LabProgram.SURROGATE, "X")
    bot = AsyncMock(spec=Bot)
    bot.send_rich_message.return_value = MagicMock(message_id=70)
    sender = GroupSender(bot, sleeper=_instant)

    await post_card_photo(
        sender,
        group_id=-100,
        thread_id=9,
        photo="BQACAgIAAxkBAAI-doc",
        send=send,
        snapshot=snap,
        place="board",
        jump_url=None,
        manager=None,
        photo_source=None,
    )
    await sender.stop()

    tree = bot.send_rich_message.await_args.kwargs["rich_message"]
    dumped = tree.model_dump(exclude_none=True)
    assert not any(b.get("type") == "photo" for b in dumped["blocks"])
    # The card still says everything it is for.
    assert rich_groups(tree)
    assert "X" in rich_text(tree)
