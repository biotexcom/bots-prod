"""№1 (queue §1): a brain turn's photo ids are KIND-RESOLVED before they go out.

The live 2026-08-04 crash: the brain answered with a passport whose stored id is
a DOCUMENT id, `send_photo` was hardcoded, and Telegram replied «can't use file
of type Document as Photo» — the manager saw nothing at all. `send_photo` now
dispatches through `libs.telegram.file_send`, so a document-stored passport still
SHOWS as a picture where it can, and degrades to a document post carrying the
same caption and keyboard where it cannot.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.flows.brain_dialog import BrainTurnDeps, DialogTarget
from libs.flows.brain_reply_send import send_reply

# Telegram file_id families — the prefixes `resolve_kind` reads last.
_PHOTO_ID = "AgACAgIAAxkBAAI"
_VIDEO_ID = "BAACAgIAAxkBAAI"
_DOC_ID = "BQACAgIAAxkBAAI"

_KB = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="ok", callback_data="ok")]]
)


def _wrong_type() -> TelegramBadRequest:
    return TelegramBadRequest(
        method=AsyncMock(),
        message="Bad Request: can't use file of type Document as Photo",
    )


def _msg(message_id: int = 10) -> AsyncMock:
    m = AsyncMock()
    m.message_id = message_id
    return m


def _deps(*, bot: AsyncMock, group_sender: AsyncMock | None = None) -> BrainTurnDeps:
    return BrainTurnDeps(
        bot=bot,
        manager=AsyncMock(),
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=1, user_id=1),
        ),
        target=DialogTarget(chat_id=1, thread_id=7 if group_sender else None),
        dialog_key=1,
        output_language=None,
        group_sender=group_sender,
    )


def _dm_bot() -> AsyncMock:
    bot = AsyncMock()
    bot.send_photo.return_value = _msg(11)
    bot.send_document.return_value = _msg(12)
    bot.send_video.return_value = _msg(13)
    bot.send_media_group.return_value = [_msg(21), _msg(22)]
    bot.send_message.return_value = _msg(30)
    return bot


def _kwargs(call: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = call.kwargs
    return kwargs


async def test_a_document_stored_passport_is_not_sent_as_a_photo() -> None:
    bot = _dm_bot()
    bot.send_photo.side_effect = _wrong_type()

    ids = await send_reply(_deps(bot=bot), "тело ответа", _KB, (_DOC_ID,))

    bot.send_document.assert_awaited_once()
    doc_kwargs = _kwargs(bot.send_document.await_args)
    assert doc_kwargs["caption"] == "тело ответа"
    assert doc_kwargs["reply_markup"] is _KB
    assert ids == [12]


async def test_a_photo_id_still_rides_send_photo() -> None:
    bot = _dm_bot()

    ids = await send_reply(_deps(bot=bot), "тело ответа", _KB, (_PHOTO_ID,))

    bot.send_photo.assert_awaited_once()
    bot.send_document.assert_not_awaited()
    assert ids == [11]


@pytest.mark.parametrize(
    ("file_id", "expected"),
    [(_VIDEO_ID, "send_video"), (_DOC_ID, "send_document"), (_PHOTO_ID, "send_photo")],
)
async def test_the_group_branch_dispatches_by_kind(
    file_id: str, expected: str
) -> None:
    sender = AsyncMock()
    sender.send_photo.return_value = _msg(41)
    sender.send_video.return_value = _msg(42)
    sender.send_document.return_value = _msg(43)
    bot = _dm_bot()

    await send_reply(_deps(bot=bot, group_sender=sender), "тело", _KB, (file_id,))

    getattr(sender, expected).assert_awaited_once()
    for other in {"send_photo", "send_video", "send_document"} - {expected}:
        getattr(sender, other).assert_not_awaited()


async def test_the_album_arm_is_unchanged() -> None:
    """2+ ids still ride ONE `send_media_group` with the caption on the LAST
    item and the keyboard on its own trailing message (F2-55)."""
    bot = _dm_bot()

    ids = await send_reply(_deps(bot=bot), "тело ответа", _KB, (_PHOTO_ID, _DOC_ID))

    bot.send_media_group.assert_awaited_once()
    media = _kwargs(bot.send_media_group.await_args)["media"]
    assert [m.caption for m in media] == [None, "тело ответа"]
    bot.send_message.assert_awaited_once()
    assert _kwargs(bot.send_message.await_args)["reply_markup"] is _KB
    assert ids == [21, 22, 30]


def test_the_module_no_longer_raw_sends_a_stored_id() -> None:
    """The `test_file_send_guard` allowlist entry is removed with this change, so
    this module must hold no hardcoded single-kind send of a stored id."""
    from tests.libs.telegram.test_file_send_guard import _offenders_in

    rel = "libs/flows/brain_reply_send.py"
    assert _offenders_in(Path(rel), rel) == []
