"""T35: the mirror — every human word said in one room reaches the other.

The seam is deliberately free of aiogram types: the handler flattens a `Message`
into `MirrorMessage`, so everything below is exercised with primitives and one
fake sender.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog

from libs.models.enums import SpeakerRole
from libs.rooms.feed import FeedRow, RoomFeed
from libs.rooms.mirror import MirrorMessage, RoomMirror
from libs.rooms.models import AuthorKind, RoomRef
from libs.telegram.group_sender import GroupSender
from libs.telegram.speech import SPEAKER_ICONS

pytestmark = [pytest.mark.asyncio]

UZ = RoomRef(room_id=1, group_id=-1_001_000_000_001, language="uz")
RU = RoomRef(room_id=2, group_id=-1_001_000_000_002, language="ru")
SEND_ID = 5


@dataclass(frozen=True, slots=True)
class _Surface:
    thread_id: int | None


class _Surfaces:
    """The port `LabRoomsRepository` satisfies — a dict is enough here."""

    def __init__(self, threads: dict[int, int | None]) -> None:
        self._threads = threads

    async def surface_in(self, send_id: int, room_id: int) -> _Surface | None:
        del send_id
        if room_id not in self._threads:
            return None
        return _Surface(thread_id=self._threads[room_id])


def _feed(twin_row: FeedRow | None = None) -> AsyncMock:
    feed = AsyncMock(spec=RoomFeed)
    feed.append.return_value = 101
    feed.twin_of.return_value = twin_row
    return feed


def _translator(answer: str | None = "Здравствуйте") -> AsyncMock:
    translator = AsyncMock()
    translator.translate.return_value = answer
    return translator


def _mirror(
    bot: AsyncMock,
    *,
    feed: AsyncMock | None = None,
    translator: AsyncMock | None = None,
    threads: dict[int, int | None] | None = None,
) -> tuple[RoomMirror, GroupSender]:
    sender = GroupSender(bot, sleeper=_instant)
    return (
        RoomMirror(
            sender=sender,
            feed=feed or _feed(),
            translator=translator or _translator(),
            surfaces=_Surfaces(threads if threads is not None else {2: 77}),
        ),
        sender,
    )


async def _instant(_seconds: float) -> None:
    return None


def _msg(**overrides: Any) -> MirrorMessage:
    base: dict[str, Any] = {
        "message_id": 900,
        "from_id": 777,
        "from_name": "Aziza",
        "speaker_role": SpeakerRole.LAB_OPERATOR,
        "place": "girl_topic",
        "thread_id": 55,
        "send_id": SEND_ID,
        "contact_id": 42,
        "text": "Assalomu alaykum",
    }
    return MirrorMessage(**{**base, **overrides})


def _bot(message_id: int = 500) -> AsyncMock:
    from aiogram import Bot

    bot = AsyncMock(spec=Bot)
    bot.send_message.return_value = MagicMock(message_id=message_id)
    bot.send_photo.return_value = MagicMock(message_id=message_id - 1)
    bot.send_media_group.return_value = [
        MagicMock(message_id=message_id - 2),
        MagicMock(message_id=message_id - 1),
    ]
    return bot


async def _run(mirror: RoomMirror, sender: GroupSender, msg: MirrorMessage) -> None:
    try:
        await mirror.mirror_message(origin=UZ, twin=RU, msg=msg)
    finally:
        await sender.stop()


async def test_a_uz_line_appears_translated_in_the_ru_room() -> None:
    bot = _bot()
    mirror, sender = _mirror(bot)

    await _run(mirror, sender, _msg())

    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["chat_id"] == RU.group_id
    assert kwargs["message_thread_id"] == 77
    assert "Здравствуйте" in kwargs["text"]
    # F2-45: the icon carries the role and the name is bold.
    assert kwargs["text"].startswith(SPEAKER_ICONS[SpeakerRole.LAB_OPERATOR])
    assert "<b>Aziza</b>" in kwargs["text"]
    assert kwargs["parse_mode"] == "HTML"


async def test_a_file_rides_the_same_file_id() -> None:
    """No re-upload: the twin room gets the very same Telegram file, sent by the
    kind the original carried."""
    bot = _bot()
    mirror, sender = _mirror(bot)

    await _run(mirror, sender, _msg(files=(("AgAC-photo", "photo"),), text=None))

    bot.send_photo.assert_awaited_once()
    assert bot.send_photo.await_args.kwargs["photo"] == "AgAC-photo"
    bot.send_message.assert_not_awaited()  # a caption-less pack IS the message


async def test_an_album_is_partitioned_and_the_words_anchor_to_it() -> None:
    """queue №9's shape, applied to a mirrored pack: ONE album, the words
    replying to it."""
    bot = _bot()
    mirror, sender = _mirror(bot)

    await _run(
        mirror,
        sender,
        _msg(files=(("p1", "photo"), ("p2", "photo"))),
    )

    bot.send_media_group.assert_awaited_once()
    media = bot.send_media_group.await_args.kwargs["media"]
    assert [m.media for m in media] == ["p1", "p2"]
    assert bot.send_message.await_args.kwargs["reply_parameters"].message_id == 498


async def test_a_reply_lands_as_a_reply_to_the_twin() -> None:
    twin_row = FeedRow(
        room_id=RU.room_id,
        place="girl_topic",
        message_id=321,
        author_id=1,
        author_kind=AuthorKind.BOT_MIRROR,
        lang="ru",
    )
    bot = _bot()
    mirror, sender = _mirror(bot, feed=_feed(twin_row))

    await _run(mirror, sender, _msg(reply_to_message_id=888))

    assert bot.send_message.await_args.kwargs["reply_parameters"].message_id == 321


async def test_a_reply_whose_target_was_deleted_keeps_the_message() -> None:
    bot = _bot()
    mirror, sender = _mirror(bot, feed=_feed(None))

    await _run(mirror, sender, _msg(reply_to_message_id=888))

    bot.send_message.assert_awaited_once()
    assert bot.send_message.await_args.kwargs["reply_parameters"] is None


async def test_a_translation_failure_posts_the_original_and_pages() -> None:
    bot = _bot()
    mirror, sender = _mirror(bot, translator=_translator(None))

    with structlog.testing.capture_logs() as logs:
        await _run(mirror, sender, _msg())

    assert "Assalomu alaykum" in bot.send_message.await_args.kwargs["text"]
    pages = [e for e in logs if e["event"] == "room_mirror_untranslated"]
    assert pages and pages[0]["log_level"] == "error"


async def test_a_girl_topic_line_without_a_twin_surface_is_skipped_loudly() -> None:
    """C14: her topic in the other room does not exist yet. Posting the line
    into General instead would put her conversation where it does not belong."""
    bot = _bot()
    mirror, sender = _mirror(bot, threads={})

    with structlog.testing.capture_logs() as logs:
        await _run(mirror, sender, _msg())

    bot.send_message.assert_not_awaited()
    assert any(e["event"] == "room_mirror_no_twin_surface" for e in logs)


async def test_a_general_line_maps_to_the_other_rooms_general() -> None:
    bot = _bot()
    mirror, sender = _mirror(bot, threads={})

    await _run(mirror, sender, _msg(place="general", thread_id=None, send_id=None))

    # GENERAL_THREAD_ID=1 is the internal sentinel; GroupSender turns it into
    # the wire-correct None at the one send boundary.
    assert bot.send_message.await_args.kwargs["message_thread_id"] is None


async def test_both_feed_rows_are_written_before_and_after_the_post() -> None:
    feed = _feed()
    bot = _bot()
    mirror, sender = _mirror(bot, feed=feed)

    await _run(mirror, sender, _msg())

    origin_row, twin_row = (c.args[0] for c in feed.append.await_args_list)
    assert origin_row.room_id == UZ.room_id
    assert origin_row.author_kind is AuthorKind.HUMAN
    assert origin_row.text == "Assalomu alaykum"
    assert origin_row.speaker_role == "lab_operator"
    assert twin_row.room_id == RU.room_id
    assert twin_row.author_kind is AuthorKind.BOT_MIRROR
    assert twin_row.mirror_of == 101
    assert twin_row.text == "Здравствуйте"
    assert twin_row.message_id == 500


async def test_the_pair_emits_a_started_and_a_completed_event() -> None:
    bot = _bot()
    mirror, sender = _mirror(bot)

    with structlog.testing.capture_logs() as logs:
        await _run(mirror, sender, _msg())

    names = {e["event"] for e in logs}
    assert {"room_mirror_started", "room_mirror_completed"} <= names


async def test_an_edit_is_mirrored_and_the_previous_version_survives() -> None:
    """The twin says the new words; the feed keeps BOTH — an `edit` row revises
    the one before it and nothing is erased."""
    previous = FeedRow(
        room_id=UZ.room_id,
        place="girl_topic",
        message_id=900,
        author_id=777,
        author_kind=AuthorKind.HUMAN,
        lang="uz",
        text="Assalomu alaykum",
        id=101,
    )
    twin_row = FeedRow(
        room_id=RU.room_id,
        place="girl_topic",
        message_id=500,
        author_id=777,
        author_kind=AuthorKind.BOT_MIRROR,
        lang="ru",
    )
    feed = _feed(twin_row)
    feed.by_message.return_value = previous
    bot = _bot()
    sender = GroupSender(bot, sleeper=_instant)
    mirror = RoomMirror(
        sender=sender,
        feed=feed,
        translator=_translator("Добрый день"),
        surfaces=_Surfaces({2: 77}),
    )
    try:
        await mirror.mirror_edit(origin=UZ, twin=RU, msg=_msg(text="Xayrli kun"))
    finally:
        await sender.stop()

    feed.append_edit.assert_awaited_once_with(previous, "Xayrli kun")
    kwargs = bot.edit_message_text.await_args.kwargs
    assert kwargs["message_id"] == 500
    assert "Добрый день" in kwargs["text"]
    assert kwargs["parse_mode"] == "HTML"


async def test_an_edit_of_a_line_the_mirror_never_saw_is_ignored() -> None:
    feed = _feed()
    feed.by_message.return_value = None
    bot = _bot()
    sender = GroupSender(bot, sleeper=_instant)
    mirror = RoomMirror(
        sender=sender,
        feed=feed,
        translator=_translator(),
        surfaces=_Surfaces({2: 77}),
    )
    try:
        await mirror.mirror_edit(origin=UZ, twin=RU, msg=_msg(text="Xayrli kun"))
    finally:
        await sender.stop()

    feed.append_edit.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()


async def test_a_standard_reaction_is_mirrored() -> None:
    from libs.rooms.mirror import MirrorReaction

    twin_row = FeedRow(
        room_id=RU.room_id,
        place="girl_topic",
        message_id=500,
        author_id=1,
        author_kind=AuthorKind.BOT_MIRROR,
        lang="ru",
    )
    bot = _bot()
    sender = GroupSender(bot, sleeper=_instant)
    mirror = RoomMirror(
        sender=sender,
        feed=_feed(twin_row),
        translator=_translator(),
        surfaces=_Surfaces({2: 77}),
    )
    try:
        await mirror.mirror_reaction(
            origin=UZ,
            twin=RU,
            reaction=MirrorReaction(message_id=900, actor_id=777, emoji=("👍",)),
        )
    finally:
        await sender.stop()

    kwargs = bot.set_message_reaction.await_args.kwargs
    assert kwargs["message_id"] == 500
    assert [r.emoji for r in kwargs["reaction"]] == ["👍"]


async def test_removing_a_reaction_is_the_same_call_with_nothing_in_it() -> None:
    from libs.rooms.mirror import MirrorReaction

    twin_row = FeedRow(
        room_id=RU.room_id,
        place="girl_topic",
        message_id=500,
        author_id=1,
        author_kind=AuthorKind.BOT_MIRROR,
        lang="ru",
    )
    bot = _bot()
    sender = GroupSender(bot, sleeper=_instant)
    mirror = RoomMirror(
        sender=sender,
        feed=_feed(twin_row),
        translator=_translator(),
        surfaces=_Surfaces({2: 77}),
    )
    try:
        await mirror.mirror_reaction(
            origin=UZ,
            twin=RU,
            reaction=MirrorReaction(message_id=900, actor_id=777),
        )
    finally:
        await sender.stop()

    assert bot.set_message_reaction.await_args.kwargs["reaction"] == []


async def test_a_reaction_on_a_line_with_no_twin_is_dropped() -> None:
    from libs.rooms.mirror import MirrorReaction

    bot = _bot()
    sender = GroupSender(bot, sleeper=_instant)
    mirror = RoomMirror(
        sender=sender,
        feed=_feed(None),
        translator=_translator(),
        surfaces=_Surfaces({2: 77}),
    )
    try:
        await mirror.mirror_reaction(
            origin=UZ,
            twin=RU,
            reaction=MirrorReaction(message_id=900, actor_id=777, emoji=("👍",)),
        )
    finally:
        await sender.stop()

    bot.set_message_reaction.assert_not_awaited()
