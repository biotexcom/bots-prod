"""Mock-feature: file_id-kind validation (F2-18/F2-28 false-green killer).

The real API froze a file_id's type; the mock now mirrors the three
live-proven 400s so a kind-mismatched reuse can never pass tests again."""

from __future__ import annotations

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InputMediaDocument

from tests.mock_server import MockBot
from tests.mock_server.validators import (
    validate_media_group_kinds,
    validate_media_kind,
)

GROUP_CHAT_ID = -1001234567890


def test_photo_id_in_document_album_is_rejected() -> None:
    media = [
        {"type": "document", "media": "document_1"},
        {"type": "document", "media": "photo_2"},
    ]
    err = validate_media_group_kinds(media)
    assert err is not None
    assert "can't use file of type Photo as DocumentAsFile" in err.description


def test_document_mixed_with_photo_album_is_rejected() -> None:
    media = [
        {"type": "document", "media": "document_1"},
        {"type": "photo", "media": "photo_2"},
    ]
    err = validate_media_group_kinds(media)
    assert err is not None
    assert "document can't be mixed" in err.description


def test_fixture_ids_and_fresh_uploads_pass() -> None:
    media = [
        {"type": "document", "media": "acc-fill-1"},
        {"type": "document", "media": "attach://file0"},
    ]
    assert validate_media_group_kinds(media) is None


def test_send_photo_with_document_id_is_rejected() -> None:
    err = validate_media_kind("photo", "document_9")
    assert err is not None
    assert "can't use file of type Document as Photo" in err.description


async def test_document_album_with_a_photo_id_400s_through_the_bot() -> None:
    """The wire path: aiogram translates the mock's 400 into
    TelegramBadRequest — exactly what production hit live."""
    async with MockBot() as mock:
        with pytest.raises(TelegramBadRequest, match="DocumentAsFile"):
            await mock.bot.send_media_group(
                chat_id=GROUP_CHAT_ID,
                media=[
                    InputMediaDocument(media="document_1"),
                    InputMediaDocument(media="photo_2"),
                ],
            )
