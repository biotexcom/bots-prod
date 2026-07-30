"""file_send — the ONE type-aware single-file sender (fix-3 §4.4).

The live defect this closes: a passport that rode a DOCUMENT file_id was posted
with a hardcoded `sendPhoto`, so Telegram answered «can't use file of type
Document as Photo» and the lab board card was never created.
"""

from __future__ import annotations

from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup

from libs.telegram.file_send import (
    FileSendApi,
    SendOpts,
    resolve_kind,
    send_as_photo_or_document,
    send_file,
    upload_bytes_as_photo,
)

_PHOTO_ID = "AgACAgIAAxkBAAIB-photo"
_DOC_ID = "BQACAgIAAxkBAAIB-doc"

_KB = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="ok", callback_data="ok")]]
)


def _api() -> AsyncMock:
    return AsyncMock(spec_set=FileSendApi)


def _bad_request(message: str) -> TelegramBadRequest:
    return TelegramBadRequest(method=MagicMock(), message=message)


# --------------------------------------------------------------------------- #
# resolve_kind — stored truth first, mime second, the id prefix last           #
# --------------------------------------------------------------------------- #
def test_stored_kind_wins_over_mime_and_prefix() -> None:
    assert resolve_kind(_DOC_ID, stored_kind="photo", mime="video/mp4") == "photo"


def test_mime_decides_when_no_stored_kind() -> None:
    assert resolve_kind("XX", stored_kind=None, mime="image/jpeg") == "photo"
    assert resolve_kind("XX", stored_kind=None, mime="video/mp4") == "video"
    assert resolve_kind("XX", stored_kind=None, mime="application/pdf") == "document"


def test_id_prefix_is_last_resort() -> None:
    assert resolve_kind("BQACAgIAAxk", stored_kind=None, mime=None) == "document"
    assert resolve_kind("AgACAgIAAxk", stored_kind=None, mime=None) == "photo"
    assert resolve_kind("BAACAgIAAxk", stored_kind=None, mime=None) == "video"


def test_unknown_everything_is_a_document() -> None:
    # The safe default: a document send accepts every file type, a photo send
    # accepts only photos.
    assert resolve_kind("XX", stored_kind=None, mime=None) == "document"


def test_an_unknown_stored_kind_is_ignored_not_trusted() -> None:
    assert resolve_kind("XX", stored_kind="sticker", mime="image/jpeg") == "photo"


# --------------------------------------------------------------------------- #
# send_file — the 3-way method dispatch                                        #
# --------------------------------------------------------------------------- #
async def test_send_file_photo_dispatches_to_send_photo() -> None:
    api = _api()
    await send_file(
        cast(FileSendApi, api),
        7,
        _PHOTO_ID,
        "photo",
        thread_id=3,
        opts=SendOpts(caption="cap", parse_mode="HTML", reply_markup=_KB),
    )
    api.send_photo.assert_awaited_once_with(
        7,
        _PHOTO_ID,
        message_thread_id=3,
        caption="cap",
        parse_mode="HTML",
        reply_markup=_KB,
        reply_parameters=None,
    )
    api.send_document.assert_not_awaited()
    api.send_video.assert_not_awaited()


async def test_send_file_document_dispatches_to_send_document() -> None:
    api = _api()
    await send_file(cast(FileSendApi, api), 7, _DOC_ID, "document", thread_id=3)
    api.send_document.assert_awaited_once_with(
        7,
        _DOC_ID,
        message_thread_id=3,
        caption=None,
        parse_mode=None,
        reply_markup=None,
        reply_parameters=None,
    )
    api.send_photo.assert_not_awaited()


async def test_send_file_video_dispatch_keeps_its_keyboard() -> None:
    # Plan amendment A1: a video may legally carry a keyboard — both transports
    # (GroupSender, aiogram Bot) accept one, so nothing is dropped or refused.
    api = _api()
    await send_file(
        cast(FileSendApi, api),
        7,
        "vid",
        "video",
        thread_id=3,
        opts=SendOpts(reply_markup=_KB),
    )
    api.send_video.assert_awaited_once_with(
        7,
        "vid",
        message_thread_id=3,
        caption=None,
        parse_mode=None,
        reply_markup=_KB,
        reply_parameters=None,
    )


# --------------------------------------------------------------------------- #
# send_as_photo_or_document — the «photo look» arm                             #
# --------------------------------------------------------------------------- #
async def test_a_photo_id_goes_straight_out_without_fetching_bytes() -> None:
    api = _api()
    fetch = AsyncMock(return_value=b"never-read")
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _PHOTO_ID,
        thread_id=3,
        mime="image/jpeg",
        fetch_bytes=fetch,
        opts=SendOpts(caption="cap"),
    )
    api.send_photo.assert_awaited_once()
    assert api.send_photo.await_args.args[1] == _PHOTO_ID
    fetch.assert_not_awaited()


async def test_document_with_image_mime_is_reuploaded_as_a_photo() -> None:
    api = _api()
    fetch = AsyncMock(return_value=b"jpeg-bytes")
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime="image/jpeg",
        fetch_bytes=fetch,
        opts=SendOpts(caption="cap", parse_mode="HTML", reply_markup=_KB),
    )
    fetch.assert_awaited_once()
    sent = api.send_photo.await_args.args[1]
    assert isinstance(sent, BufferedInputFile)
    assert sent.data == b"jpeg-bytes"
    assert api.send_photo.await_args.kwargs["caption"] == "cap"
    assert api.send_photo.await_args.kwargs["reply_markup"] is _KB
    api.send_document.assert_not_awaited()


async def test_an_undrawable_mime_goes_out_as_a_document_without_fetching() -> None:
    # Neither an image nor a PDF — nothing to draw, so no bytes are even read.
    api = _api()
    fetch = AsyncMock(return_value=b"zip")
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime="application/zip",
        fetch_bytes=fetch,
        opts=SendOpts(caption="cap"),
    )
    fetch.assert_not_awaited()
    api.send_photo.assert_not_awaited()
    api.send_document.assert_awaited_once()
    assert api.send_document.await_args.args[1] == _DOC_ID


async def test_a_photo_refusal_degrades_with_caption_and_keyboard() -> None:
    api = _api()
    api.send_photo.side_effect = _bad_request("PHOTO_INVALID_DIMENSIONS")
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime="image/jpeg",
        fetch_bytes=AsyncMock(return_value=b"jpeg-bytes"),
        opts=SendOpts(caption="cap", parse_mode="HTML", reply_markup=_KB),
    )
    api.send_document.assert_awaited_once_with(
        7,
        _DOC_ID,
        message_thread_id=3,
        caption="cap",
        parse_mode="HTML",
        reply_markup=_KB,
        reply_parameters=None,
    )


async def test_unfetchable_bytes_degrade_to_the_document() -> None:
    # The closure owns its own error handling and reports failure as None —
    # file_send stays storage-agnostic (plan Clarify 8).
    api = _api()
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime="image/jpeg",
        fetch_bytes=AsyncMock(return_value=None),
        opts=SendOpts(caption="cap"),
    )
    api.send_photo.assert_not_awaited()
    api.send_document.assert_awaited_once()


async def test_no_byte_source_at_all_still_never_crashes() -> None:
    # The doctor card has no files repo — it may pass no source at all. With
    # nothing known the photo is tried, and Telegram's own «wrong type» refusal
    # (the live crash) turns into a document post instead of an exception.
    api = _api()
    api.send_photo.side_effect = _bad_request(
        "Bad Request: can't use file of type Document as Photo"
    )
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime=None,
        opts=SendOpts(caption="cap"),
    )
    api.send_document.assert_awaited_once()
    assert api.send_document.await_args.kwargs["caption"] == "cap"


async def test_an_unknown_id_with_nothing_known_is_still_tried_as_a_photo() -> None:
    # No mime, no source: the id may well BE a photo (only its prefix is
    # unfamiliar) — degrading it to a document unasked would be a regression.
    api = _api()
    await send_as_photo_or_document(
        cast(FileSendApi, api), 7, "unknown-id", thread_id=3, mime=None
    )
    api.send_photo.assert_awaited_once()
    api.send_document.assert_not_awaited()


async def test_a_non_type_refusal_propagates_instead_of_hiding_as_a_document() -> None:
    # A too-long caption is OUR bug — silently re-posting it as a document
    # would hide it behind a card that merely looks different.
    api = _api()
    api.send_photo.side_effect = _bad_request("MEDIA_CAPTION_TOO_LONG")
    with pytest.raises(TelegramBadRequest):
        await send_as_photo_or_document(
            cast(FileSendApi, api), 7, _DOC_ID, thread_id=3, mime=None
        )
    api.send_document.assert_not_awaited()


# --------------------------------------------------------------------------- #
# upload_bytes_as_photo — bytes in, a photo file_id out, no trace left         #
# --------------------------------------------------------------------------- #
async def test_upload_bytes_returns_the_new_photo_id_and_deletes_the_flash() -> None:
    bot = AsyncMock()
    bot.send_photo.return_value = MagicMock(
        message_id=55, photo=[MagicMock(file_id="small"), MagicMock(file_id="big")]
    )
    got = await upload_bytes_as_photo(bot, 42, b"jpeg-bytes")
    assert got == "big"
    assert isinstance(bot.send_photo.await_args.kwargs["photo"], BufferedInputFile)
    bot.delete_message.assert_awaited_once_with(42, 55)


async def test_upload_bytes_without_photo_sizes_is_a_none_not_a_guess() -> None:
    bot = AsyncMock()
    bot.send_photo.return_value = MagicMock(message_id=55, photo=[])
    assert await upload_bytes_as_photo(bot, 42, b"jpeg-bytes") is None


@pytest.mark.parametrize("exc", [_bad_request("IMAGE_PROCESS_FAILED")])
async def test_upload_bytes_degrades_on_a_telegram_refusal(exc: Exception) -> None:
    bot = AsyncMock()
    bot.send_photo.side_effect = exc
    assert await upload_bytes_as_photo(bot, 42, b"jpeg-bytes") is None


# ---- owner 2026-07-30: паспорт на карточке — всегда картинка -----------------

_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 100]/Contents 4 0 R"
    b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
    b"4 0 obj<</Length 44>>stream\n"
    b"BT /F1 24 Tf 20 40 Td (PASSPORT) Tj ET\n"
    b"endstream endobj\n"
    b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
    b"trailer<</Root 1 0 R>>\n"
)


async def test_a_pdf_passport_is_drawn_and_sent_as_a_photo() -> None:
    # A PDF cannot be re-uploaded into a photo — its first page is RENDERED,
    # and that picture is what the card shows.
    api = _api()
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime="application/pdf",
        fetch_bytes=AsyncMock(return_value=_PDF),
        opts=SendOpts(caption="cap"),
    )
    sent = api.send_photo.await_args.args[1]
    assert isinstance(sent, BufferedInputFile)
    assert sent.data.startswith(b"\xff\xd8\xff")  # a real JPEG, not the PDF
    api.send_document.assert_not_awaited()


async def test_an_undrawable_pdf_degrades_to_the_document() -> None:
    api = _api()
    await send_as_photo_or_document(
        cast(FileSendApi, api),
        7,
        _DOC_ID,
        thread_id=3,
        mime="application/pdf",
        fetch_bytes=AsyncMock(return_value=b"not really a pdf"),
        opts=SendOpts(caption="cap"),
    )
    api.send_photo.assert_not_awaited()
    api.send_document.assert_awaited_once()
