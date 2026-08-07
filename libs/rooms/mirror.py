"""The mirror — every human word said in one room appears in the other (T35).

A lab is a PAIR of rooms, one per language, and the whole point is that nobody
has to choose which one to write in. Somebody speaks Uzbek in the Uzbek room and
the Russian room sees the same words in Russian, under the same name, in the same
place, quoting the same message.

Three rules the shape enforces:

- **The feed is written BEFORE the twin is posted.** A post that fails leaves a
  recoverable row rather than a lost line (norms §4).
- **A word is never dropped.** A translation the engine could not produce degrades
  to the ORIGINAL text plus a page (`room_mirror_untranslated`); a girl's topic
  with no twin surface yet is skipped LOUDLY rather than posted into General,
  where it would be visible to a room that is not her conversation (C14).
- **No aiogram type crosses this seam** (`handlers.md` §3). The handler flattens
  its `Message` into `MirrorMessage`, a frozen record of primitives, so this
  module can be tested without a Telegram object anywhere in sight.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, Protocol
from uuid import uuid4

import structlog
from aiogram.types import ReactionTypeEmoji, ReplyParameters
from structlog.contextvars import bound_contextvars

from libs.rooms.feed import FeedRow, RoomFeed
from libs.rooms.models import (
    AuthorKind,
    FeedKind,
    RoomLanguage,
    RoomPlace,
    RoomRef,
)
from libs.telegram.media_albums import post_file_albums
from libs.telegram.speech import compose_relayed_speech
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from libs.models.enums import FileKind, SpeakerRole
    from libs.rooms.translator import RoomTranslator
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)


class RoomSurface(Protocol):
    """Where one send lives in one room. The mirror needs only the thread."""

    @property
    def thread_id(self) -> int | None:
        """The girl's topic in THIS room, or None before it is created."""
        ...


class SendSurfaces(Protocol):
    """The per-(send, room) surface rows — a PORT, so `libs` never imports `apps`.

    `apps.lab.repositories.lab_rooms_repo.LabRoomsRepository` satisfies it
    structurally (`python-layered-architecture`: a port is defined WITH its
    consumer and implemented in the adapter)."""

    async def surface_in(self, send_id: int, room_id: int) -> RoomSurface | None:
        """One send's surfaces in one room, or None before it has any."""
        ...


@dataclass(frozen=True, slots=True)
class MirrorMessage:
    """One human message, flattened to primitives (`handlers.md` §3).

    `speaker_role` is resolved by the HANDLER at write time and travels with the
    message, so a later role change never rewrites who somebody was when they
    spoke (C18). `from_name` is the speaker's own display name: everyone in the
    room already sees it on the original, so the twin carrying it hides nothing
    and invents nothing.
    """

    message_id: int
    from_id: int
    from_name: str
    speaker_role: SpeakerRole
    place: RoomPlace
    thread_id: int | None = None
    send_id: int | None = None
    contact_id: int | None = None
    text: str | None = None
    files: tuple[tuple[str, FileKind], ...] = ()
    reply_to_message_id: int | None = None


@dataclass(frozen=True, slots=True)
class BotText:
    """A line the BOT wrote that every room has to be able to read (C6).

    `render` is the whole code/Claude split, made a CALL-SITE decision: a
    code-composed string returns its own `_t` half per language and costs
    nothing; a sentence Claude wrote is handed to the translator. The mirror
    never needs to know which of the two it was given.
    """

    place: RoomPlace
    render: Callable[[RoomLanguage], Awaitable[str]]
    send_id: int | None = None
    contact_id: int | None = None
    # In the ORIGIN room. Each other room quotes the TWIN of it, and posts
    # un-anchored when there is none.
    reply_to_message_id: int | None = None
    # The closed Telegram set — a typo («Html») must fail the type-check, not
    # the eventual API call (post-work type review).
    parse_mode: Literal["HTML", "MarkdownV2", "Markdown"] | None = "HTML"
    # 2026-08-07: a bot line can carry a PACK. The same `file_id` rides into
    # every room (no re-upload), as ONE album, with the words replying to it —
    # queue №9's shape, which the human mirror beside this already uses. A
    # manager's delivered question is text AND files, so a text-only bot poster
    # could only ever carry half of it.
    files: tuple[tuple[str, FileKind], ...] = ()


@dataclass(frozen=True, slots=True)
class MirrorReaction:
    """One reaction, flattened. An EMPTY `emoji` is a removal, which is exactly
    how Telegram reports it — the same call with nothing in it."""

    message_id: int
    actor_id: int
    emoji: tuple[str, ...] = ()


class RoomMirror:
    """Carries messages, edits and reactions from one room into its twin."""

    __slots__ = ("_feed", "_sender", "_surfaces", "_translator")

    def __init__(
        self,
        *,
        sender: GroupSender,
        feed: RoomFeed,
        translator: RoomTranslator,
        surfaces: SendSurfaces,
    ) -> None:
        self._sender = sender
        self._feed = feed
        self._translator = translator
        self._surfaces = surfaces

    async def mirror_message(
        self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage
    ) -> None:
        """Record the line, then say it in the other room."""
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info(
                "room_mirror_started",
                room_id=origin.room_id,
                twin_room_id=twin.room_id,
                message_id=msg.message_id,
                place=msg.place,
            )
            origin_id = await self._feed.append(self._origin_row(origin, msg))
            thread_id = await self._twin_thread(twin, msg)
            if thread_id is None:
                logger.warning(
                    "room_mirror_no_twin_surface",
                    twin_room_id=twin.room_id,
                    send_id=msg.send_id,
                    message_id=msg.message_id,
                )
                return
            text = await self._twin_text(msg, origin=origin, twin=twin)
            posted_id = await self._post(origin, twin, thread_id, msg, text)
            await self._feed.append(
                self._twin_row(twin, msg, posted_id, text, mirror_of=origin_id)
            )
            logger.info(
                "room_mirror_completed",
                room_id=origin.room_id,
                twin_room_id=twin.room_id,
                message_id=msg.message_id,
                twin_message_id=posted_id,
            )

    async def post_both(
        self, *, origin: RoomRef, rooms: Sequence[RoomRef], text: BotText
    ) -> int | None:
        """Say something the BOT composed, in every room, each in its words (C6).

        The origin room goes first and its feed row is `bot_own`; every other
        room is a `bot_mirror` pointing back at it. Returns the ORIGIN's message
        id, because that is the one a caller can quote later — or None when the
        origin room had no place for the line, so a caller that persists the id
        as «posted» (the outcome reply's `set_queue_reply`) correctly retries
        later instead of marking a message nobody saw as done (post-work
        review, lab-acceptance-queue: the old `0` sentinel read as a real id).

        `text.render` is what makes the code/Claude split a call-site decision:
        a CODE-composed string returns its own `_t` half per language and costs
        nothing, while a sentence Claude wrote is handed to the translator. The
        mirror does not need to know which it got.
        """
        posted = await self._post_one(origin, text, anchor=text.reply_to_message_id)
        return await self.mirror_bot_post(
            origin=origin, rooms=rooms, text=text, origin_message_id=posted
        )

    async def mirror_bot_post(
        self,
        *,
        origin: RoomRef,
        rooms: Sequence[RoomRef],
        text: BotText,
        origin_message_id: int | None,
    ) -> int | None:
        """The same fan-out for a bot line the CALLER has already posted.

        `post_both` is this plus the origin's own post. The split exists because
        some senders cannot hand their posting over: the delivered manager
        question (`BoardService.deliver_message`) has to keep posting its own
        origin copy, since the message ids it gets back are the Q↔A pairing
        anchors recorded as delivered refs. Making that caller give up its post
        to gain the fan-out would have cost the anchors; this way it gains the
        fan-out and keeps them.

        A room with NO place for the line gets no feed row either — the feed
        records what was said, and a row with a made-up message id collides with
        every other failed post on `(room_id, 0)` in `by_message`/`twin_of`
        (post-work review; the human mirror always skipped loudly, this path now
        matches it). The other rooms still get their copy: one room's missing
        surface must not silence the rest.

        Returns `origin_message_id` unchanged, so both entry points answer with
        the id a later reply quotes.
        """
        origin_id = (
            await self._feed.append(
                self._bot_row(origin, text, origin_message_id, AuthorKind.BOT_OWN)
            )
            if origin_message_id is not None
            else None
        )
        for room in rooms:
            if room.room_id == origin.room_id:
                continue
            anchor = await self._twin_of_id(origin, text.reply_to_message_id)
            twin_id = await self._post_one(room, text, anchor=anchor)
            if twin_id is None:
                continue  # `room_bot_text_no_place` already said it, loudly
            await self._feed.append(
                self._bot_row(
                    room, text, twin_id, AuthorKind.BOT_MIRROR, mirror_of=origin_id
                )
            )
        return origin_message_id

    def render_translated(
        self, text: str, *, source: RoomLanguage
    ) -> Callable[[RoomLanguage], Awaitable[str]]:
        """A `BotText.render` for words that exist in ONE language only.

        The code/Claude split lives at the call site (`BotText.render`), which
        leaves every caller of the Claude half needing the translator — and the
        translator lives in here. So the mirror hands out the callable instead of
        making four services inject a port they use for one line each. Degrades
        to the ORIGINAL text exactly like the human mirror does: a room puzzling
        over an untranslated line beats a room that never saw it.
        """

        async def _render(language: RoomLanguage) -> str:
            if language == source:
                return text
            out = await self._translator.translate(text, source=source, target=language)
            if out is None:
                logger.error("room_mirror_untranslated", source=source, target=language)
                return text
            return out

        return _render

    async def _post_one(
        self, room: RoomRef, text: BotText, *, anchor: int | None
    ) -> int | None:
        """One room's copy of a bot line, in that room's language.

        A PACK rides one album and the words reply to it (queue №9), the same
        shape the human mirror uses beside this — an explicit `anchor` is the
        caller's own fact and outranks the pack's head. The returned id is the
        WORDS', because that is what a later reply quotes; a caption-less pack
        answers with its first file instead. None = NOTHING was posted (no place
        in this room, or an empty render with no files) — never a made-up id."""
        thread_id = await self._thread_in(room, text.place, text.send_id)
        if thread_id is None:
            logger.warning(
                "room_bot_text_no_place", room_id=room.room_id, send_id=text.send_id
            )
            return None
        file_ids = (
            await post_file_albums(self._sender, room.group_id, thread_id, text.files)
            if text.files
            else []
        )
        body = await text.render(room.language)
        if not body:
            return next(iter(file_ids), None)
        anchor = anchor if anchor is not None else next(iter(file_ids), None)
        msg = await self._sender.send_message(
            room.group_id,
            message_thread_id=thread_id,
            text=body,
            parse_mode=text.parse_mode,
            reply_parameters=(
                ReplyParameters(message_id=anchor, allow_sending_without_reply=True)
                if anchor is not None
                else None
            ),
        )
        return int(msg.message_id)

    async def _twin_of_id(self, origin: RoomRef, message_id: int | None) -> int | None:
        """The twin of a message id in the origin room, or None.

        A bot line that replies to something with no twin posts UN-ANCHORED
        rather than not at all — the words matter more than the thread."""
        if message_id is None:
            return None
        row = await self._feed.twin_of(origin.room_id, message_id)
        return row.message_id if row is not None else None

    def _bot_row(
        self,
        room: RoomRef,
        text: BotText,
        message_id: int,
        author_kind: AuthorKind,
        *,
        mirror_of: int | None = None,
    ) -> FeedRow:
        return FeedRow(
            room_id=room.room_id,
            place=text.place,
            message_id=message_id,
            author_id=0,  # the bot has no roster identity
            author_kind=author_kind,
            lang=room.language,
            kind=FeedKind.MESSAGE,
            contact_id=text.contact_id,
            send_id=text.send_id,
            mirror_of=mirror_of,
            # The pack's head, same as the human mirror records — a feed row for
            # a line that carried files must say so.
            telegram_file_id=text.files[0][0] if text.files else None,
        )

    async def mirror_edit(
        self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage
    ) -> None:
        """Somebody reworded a line. The twin says the new words; the feed keeps
        BOTH — an `edit` row `revises` the one before it and nothing is erased,
        because the record of what was said at the time is the point of a feed.
        """
        previous = await self._feed.by_message(origin.room_id, msg.message_id)
        if previous is None:
            # A line the mirror never saw (it predates the feed) — there is no
            # twin to correct and nothing to revise.
            logger.debug(
                "room_edit_unknown_message",
                room_id=origin.room_id,
                message_id=msg.message_id,
            )
            return
        await self._feed.append_edit(previous, msg.text or "")
        twin_row = await self._feed.twin_of(origin.room_id, msg.message_id)
        if twin_row is None:
            logger.warning(
                "room_edit_no_twin",
                room_id=origin.room_id,
                message_id=msg.message_id,
            )
            return
        text = await self._twin_text(msg, origin=origin, twin=twin)
        if text is None:
            # The words were removed entirely — there is nothing to say in their
            # place, and blanking the twin would erase the speaker's name too.
            return
        await self._sender.edit_message_text(
            twin.group_id,
            twin_row.message_id,
            compose_relayed_speech(msg.speaker_role, msg.from_name, text),
            parse_mode="HTML",
        )
        logger.info(
            "room_edit_mirrored",
            room_id=origin.room_id,
            twin_room_id=twin.room_id,
            message_id=msg.message_id,
            twin_message_id=twin_row.message_id,
        )

    async def mirror_reaction(
        self, *, origin: RoomRef, twin: RoomRef, reaction: MirrorReaction
    ) -> None:
        """Put the same reaction on the twin — or take it off.

        An EMPTY `emoji` IS the removal: Telegram reports a removal as the same
        update with nothing left in it, and `setMessageReaction` clears with an
        empty list, so one code path serves both and neither needs a flag."""
        twin_row = await self._feed.twin_of(origin.room_id, reaction.message_id)
        if twin_row is None:
            logger.debug(
                "room_reaction_no_twin",
                room_id=origin.room_id,
                message_id=reaction.message_id,
            )
            return
        await self._sender.set_message_reaction(
            twin.group_id,
            twin_row.message_id,
            [ReactionTypeEmoji(emoji=e) for e in reaction.emoji],
        )
        logger.info(
            "room_reaction_mirrored",
            room_id=origin.room_id,
            twin_room_id=twin.room_id,
            message_id=reaction.message_id,
            emoji=list(reaction.emoji),
        )

    async def _twin_thread(self, twin: RoomRef, msg: MirrorMessage) -> int | None:
        """Where in the twin room this line belongs.

        General maps to General — the two rooms' board threads are the same
        place. A girl's topic maps through `room_send_surfaces`, because her
        topic in the twin room is a DIFFERENT thread id in a different chat, and
        posting into the wrong one would put her conversation somewhere it does
        not belong. None = the twin has no such place yet (C14): the caller skips
        the line loudly and the watchman's `ensure_send_surface` creates it.
        """
        return await self._thread_in(twin, msg.place, msg.send_id)

    async def _thread_in(
        self, room: RoomRef, place: RoomPlace, send_id: int | None
    ) -> int | None:
        """The thread one room uses for a given place, or None when it has none."""
        if place == "general":
            return GENERAL_THREAD_ID
        if send_id is None:
            return None
        surface = await self._surfaces.surface_in(send_id, room.room_id)
        return surface.thread_id if surface is not None else None

    async def _twin_text(
        self, msg: MirrorMessage, *, origin: RoomRef, twin: RoomRef
    ) -> str | None:
        """The words as the twin room should read them.

        A failed translation degrades to the ORIGINAL and pages: the other room
        seeing a line it has to puzzle over beats it never seeing the line."""
        if not msg.text:
            return None
        translated = await self._translator.translate(
            msg.text,
            source=origin.language,
            target=twin.language,
            contact_id=msg.contact_id,
        )
        if translated is None:
            logger.error(
                "room_mirror_untranslated",
                room_id=origin.room_id,
                twin_room_id=twin.room_id,
                message_id=msg.message_id,
            )
            return msg.text
        return translated

    async def _post(
        self,
        origin: RoomRef,
        twin: RoomRef,
        thread_id: int,
        msg: MirrorMessage,
        text: str | None,
    ) -> int:
        """Post the twin: files as one album, the words anchored under it.

        The shape is T6's, deliberately — the owner's live ruling on queue №9 was
        «the pack rides ONE album and the words REPLY to it», and a mirrored pack
        is the same pack. An explicit reply (the speaker quoting something) beats
        the pack's head, because that is the speaker's own fact."""
        file_ids = (
            await post_file_albums(self._sender, twin.group_id, thread_id, msg.files)
            if msg.files
            else []
        )
        quoted = await self._twin_anchor(origin, msg)
        anchor = quoted if quoted is not None else next(iter(file_ids), None)
        if text is None:
            # A caption-less pack: the album IS the message, and its first item
            # is what a later reply has to be able to point at.
            return next(iter(file_ids), 0)
        sent = await self._sender.send_message(
            twin.group_id,
            message_thread_id=thread_id,
            text=compose_relayed_speech(msg.speaker_role, msg.from_name, text),
            # F2-45: relayed speech is HTML (bold name) — every site that
            # composes it declares the parse mode.
            parse_mode="HTML",
            reply_parameters=(
                ReplyParameters(message_id=anchor) if anchor is not None else None
            ),
        )
        return int(sent.message_id)

    async def _twin_anchor(self, origin: RoomRef, msg: MirrorMessage) -> int | None:
        """The twin of the message this one replies to, or None.

        The quoted message lives in the ORIGIN room, so that is the room the feed
        is asked about. A quote whose target has no twin — it was deleted, or it
        predates the mirror — drops the QUOTE and keeps the message: a reply
        nobody can follow is still worth more than a reply nobody receives."""
        if msg.reply_to_message_id is None:
            return None
        row = await self._feed.twin_of(origin.room_id, msg.reply_to_message_id)
        return row.message_id if row is not None else None

    def _origin_row(self, origin: RoomRef, msg: MirrorMessage) -> FeedRow:
        return FeedRow(
            room_id=origin.room_id,
            place=msg.place,
            message_id=msg.message_id,
            author_id=msg.from_id,
            author_kind=AuthorKind.HUMAN,
            lang=origin.language,
            kind=FeedKind.MESSAGE,
            contact_id=msg.contact_id,
            send_id=msg.send_id,
            thread_id=msg.thread_id,
            speaker_role=str(msg.speaker_role),
            text=msg.text,
            telegram_file_id=msg.files[0][0] if msg.files else None,
            reply_to_message_id=msg.reply_to_message_id,
        )

    def _twin_row(
        self,
        twin: RoomRef,
        msg: MirrorMessage,
        message_id: int,
        text: str | None,
        *,
        mirror_of: int,
    ) -> FeedRow:
        return FeedRow(
            room_id=twin.room_id,
            place=msg.place,
            message_id=message_id,
            author_id=msg.from_id,
            author_kind=AuthorKind.BOT_MIRROR,
            lang=twin.language,
            kind=FeedKind.MESSAGE,
            contact_id=msg.contact_id,
            send_id=msg.send_id,
            speaker_role=str(msg.speaker_role),
            text=text,
            telegram_file_id=msg.files[0][0] if msg.files else None,
            mirror_of=mirror_of,
        )
