"""libs.telegram.dm_files — the shared named-DM composer (f8c Task 10, extracted
from RelayExecutor._compose_dm; the doctor manager-relay + lab General relay share
it). Locked rule 8: text+1 file → captioned; text+N same-kind → album; oversize
caption or mixed kinds → text first, then bare files. The album caption rides
the LAST item (F2-55)."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.telegram.dm_files import send_named_dm
from libs.telegram.media_albums import FilePair

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


def _bot() -> AsyncMock:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=700)
    bot.send_photo.return_value = MagicMock(message_id=701)
    bot.send_video.return_value = MagicMock(message_id=702)
    bot.send_document.return_value = MagicMock(message_id=703)
    bot.send_media_group.return_value = [
        MagicMock(message_id=710),
        MagicMock(message_id=711),
    ]
    return bot


async def test_no_files_sends_one_text_message() -> None:
    bot = _bot()
    ids = await send_named_dm(bot, 42, "Salom", [])
    assert ids == [700]
    bot.send_message.assert_awaited_once_with(chat_id=42, text="Salom")


async def test_one_file_captioned() -> None:
    bot = _bot()
    ids = await send_named_dm(bot, 42, "podpis", [("f1", "photo")])
    assert ids == [701]
    bot.send_photo.assert_awaited_once_with(chat_id=42, photo="f1", caption="podpis")
    bot.send_message.assert_not_awaited()


async def test_same_kind_album_with_caption_on_last() -> None:
    bot = _bot()
    ids = await send_named_dm(bot, 42, "cap", [("f1", "document"), ("f2", "document")])
    assert ids == [710, 711]
    bot.send_media_group.assert_awaited_once()
    bot.send_message.assert_not_awaited()  # caption fits → rides the LAST item


async def test_mixed_kinds_text_first_then_bare_files() -> None:
    bot = _bot()
    ids = await send_named_dm(bot, 42, "cap", [("f1", "photo"), ("f2", "document")])
    assert ids == [700, 701, 703]  # text, then each bare file
    bot.send_message.assert_awaited_once()
    assert bot.send_photo.await_args.kwargs["caption"] is None


async def test_oversize_caption_album_posts_text_first() -> None:
    bot = _bot()
    big = "x" * 1500
    ids = await send_named_dm(bot, 42, big, [("f1", "video"), ("f2", "video")])
    assert ids == [700, 710, 711]  # text message, then the album (no caption)
    bot.send_message.assert_awaited_once_with(chat_id=42, text=big)


# ---- fix-1 T7: the album caption rides the LAST item (F2-55) ------------------


async def test_dm_album_caption_rides_the_last_item() -> None:
    """F2-55: «подпись пачки ложится СНИЗУ — цеплять к последнему файлу» —
    common rule for EVERY bot album with text (doctor, lab, DM relays)."""
    bot = AsyncMock()
    bot.send_media_group.return_value = [MagicMock(message_id=i) for i in (1, 2, 3)]
    files: list[FilePair] = [("f1", "photo"), ("f2", "photo"), ("f3", "photo")]
    await send_named_dm(bot, 77, "сводка", files)
    media = bot.send_media_group.await_args.kwargs["media"]
    assert [m.caption for m in media] == [None, None, "сводка"]
