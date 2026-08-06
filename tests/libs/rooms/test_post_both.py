"""T38 (C6): the bot's own words reach BOTH rooms too.

A person reading the Russian room must not have to guess what the bot told the
Uzbek one. The code/Claude split is a CALL-SITE decision: a bilingual template
re-renders per room and costs nothing, while a sentence Claude wrote goes through
the translator. `post_both` never learns which of the two it was handed.
"""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from libs.rooms.feed import FeedRow, RoomFeed
from libs.rooms.mirror import BotText, RoomMirror
from libs.rooms.models import AuthorKind, RoomLanguage, RoomRef
from libs.telegram.group_sender import GroupSender

pytestmark = [pytest.mark.asyncio]

UZ = RoomRef(room_id=1, group_id=-1_001_000_000_001, language="uz")
RU = RoomRef(room_id=2, group_id=-1_001_000_000_002, language="ru")
ROOMS = (RU, UZ)  # `rooms_in_order` sorts by language
SEND_ID = 5

_WORDS = {"uz": "Tahlil natijasi emas", "ru": "Не результат анализа"}


async def _instant(_seconds: float) -> None:
    return None


@dataclass(frozen=True, slots=True)
class _Surface:
    thread_id: int | None


class _Surfaces:
    def __init__(self, threads: dict[int, int | None]) -> None:
        self._threads = threads

    async def surface_in(self, send_id: int, room_id: int) -> _Surface | None:
        del send_id
        if room_id not in self._threads:
            return None
        return _Surface(thread_id=self._threads[room_id])


def _bot() -> AsyncMock:
    bot = AsyncMock(spec=Bot)
    bot.send_message.side_effect = [
        MagicMock(message_id=700),
        MagicMock(message_id=800),
    ]
    return bot


def _mirror(
    bot: AsyncMock, feed: AsyncMock, *, threads: dict[int, int | None] | None = None
) -> tuple[RoomMirror, GroupSender]:
    sender = GroupSender(bot, sleeper=_instant)
    return (
        RoomMirror(
            sender=sender,
            feed=feed,
            translator=AsyncMock(),
            surfaces=_Surfaces(threads if threads is not None else {1: 55, 2: 77}),
        ),
        sender,
    )


def _feed(twin: FeedRow | None = None) -> AsyncMock:
    feed = AsyncMock(spec=RoomFeed)
    feed.append.return_value = 101
    feed.twin_of.return_value = twin
    return feed


async def _code_words(language: RoomLanguage) -> str:
    return _WORDS[language]


def _text(**overrides: object) -> BotText:
    base: dict[str, object] = {
        "place": "girl_topic",
        "render": _code_words,
        "send_id": SEND_ID,
        "contact_id": 42,
    }
    return BotText(**{**base, **overrides})  # type: ignore[arg-type]


async def test_a_file_outcome_reply_appears_in_both_rooms_in_each_language() -> None:
    bot, feed = _bot(), _feed()
    mirror, sender = _mirror(bot, feed)

    try:
        posted = await mirror.post_both(origin=UZ, rooms=ROOMS, text=_text())
    finally:
        await sender.stop()

    said = {
        c.kwargs["chat_id"]: (c.kwargs["text"], c.kwargs["message_thread_id"])
        for c in bot.send_message.await_args_list
    }
    assert said == {
        UZ.group_id: (_WORDS["uz"], 55),
        RU.group_id: (_WORDS["ru"], 77),
    }
    assert posted == 700  # the ORIGIN's id — the one a caller can quote


async def test_the_origin_is_bot_own_and_the_twin_is_bot_mirror() -> None:
    bot, feed = _bot(), _feed()
    mirror, sender = _mirror(bot, feed)

    try:
        await mirror.post_both(origin=UZ, rooms=ROOMS, text=_text())
    finally:
        await sender.stop()

    origin_row, twin_row = (c.args[0] for c in feed.append.await_args_list)
    assert (origin_row.room_id, origin_row.author_kind) == (
        UZ.room_id,
        AuthorKind.BOT_OWN,
    )
    assert twin_row.room_id == RU.room_id
    assert twin_row.author_kind is AuthorKind.BOT_MIRROR
    assert twin_row.mirror_of == 101
    assert origin_row.author_id == 0  # the bot has no roster identity


async def test_a_claude_answer_is_translated_for_the_twin_room() -> None:
    """C6/C17: Claude answers in Uzbek, and the Russian room gets a translation
    — the SAME port the human mirror uses, called at the call site."""
    translator = AsyncMock()
    translator.translate.return_value = "Готово"
    bot, feed = _bot(), _feed()
    mirror, sender = _mirror(bot, feed)

    async def _claude(language: RoomLanguage) -> str:
        if language == "uz":
            return "Tayyor"
        out = await translator.translate("Tayyor", source="uz", target=language)
        assert out is not None
        return str(out)

    try:
        await mirror.post_both(
            origin=UZ, rooms=ROOMS, text=_text(render=_claude)
        )
    finally:
        await sender.stop()

    said = {
        c.kwargs["chat_id"]: c.kwargs["text"]
        for c in bot.send_message.await_args_list
    }
    assert said == {UZ.group_id: "Tayyor", RU.group_id: "Готово"}


async def test_the_twin_reply_anchors_to_the_twin_of_the_file() -> None:
    twin = FeedRow(
        room_id=RU.room_id,
        place="girl_topic",
        message_id=321,
        author_id=1,
        author_kind=AuthorKind.BOT_MIRROR,
        lang="ru",
    )
    bot, feed = _bot(), _feed(twin)
    mirror, sender = _mirror(bot, feed)

    try:
        await mirror.post_both(
            origin=UZ, rooms=ROOMS, text=_text(reply_to_message_id=900)
        )
    finally:
        await sender.stop()

    anchors = {
        c.kwargs["chat_id"]: c.kwargs["reply_parameters"].message_id
        for c in bot.send_message.await_args_list
    }
    assert anchors == {UZ.group_id: 900, RU.group_id: 321}


async def test_a_reply_whose_target_has_no_twin_posts_unanchored() -> None:
    """The words matter more than the thread — a bot line that cannot quote is
    still a bot line the other room has to see."""
    bot, feed = _bot(), _feed(None)
    mirror, sender = _mirror(bot, feed)

    try:
        await mirror.post_both(
            origin=UZ, rooms=ROOMS, text=_text(reply_to_message_id=900)
        )
    finally:
        await sender.stop()

    anchors = {
        c.kwargs["chat_id"]: c.kwargs["reply_parameters"]
        for c in bot.send_message.await_args_list
    }
    assert anchors[UZ.group_id].message_id == 900
    assert anchors[RU.group_id] is None


async def test_a_room_with_no_place_for_the_line_is_skipped_loudly() -> None:
    import structlog

    bot, feed = _bot(), _feed()
    mirror, sender = _mirror(bot, feed, threads={1: 55})

    with structlog.testing.capture_logs() as logs:
        try:
            await mirror.post_both(origin=UZ, rooms=ROOMS, text=_text())
        finally:
            await sender.stop()

    assert [c.kwargs["chat_id"] for c in bot.send_message.await_args_list] == [
        UZ.group_id
    ]
    assert any(e["event"] == "room_bot_text_no_place" for e in logs)
