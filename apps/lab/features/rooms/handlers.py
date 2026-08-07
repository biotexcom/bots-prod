"""The lab side of the mirror: one handler, every human message, both rooms.

It runs FIRST (the `lab_rooms` router has PRIORITY 0) and then gets out of the
way with `SkipHandler`, so the board's file intake and the dialog's brain entry
still see the very same message. That ordering is the whole design: a line is
mirrored because it was SAID, not because some later handler decided to act on
it, and T40's narrowing of the brain entry therefore cannot make a message
invisible to the other room.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog
from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.types import Message, MessageReactionUpdated, ReactionTypeEmoji
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig, lab_and_room_for_chat

# Runtime import, NOT TYPE_CHECKING: dishka resolves a handler's annotations at
# call time, and `from __future__ import annotations` makes them strings — a
# type only the type-checker can see resolves to a NameError inside `@inject`.
from apps.lab.repositories.lab_repo import LabRepository
from libs.models.enums import FileKind, SpeakerRole
from libs.rooms.mirror import MirrorMessage, MirrorReaction, RoomMirror
from libs.rooms.models import RoomPlace, RoomRef
from libs.rooms.roster import RoomRoster
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend

logger = structlog.get_logger(__name__)


def _file_of(msg: Message) -> tuple[str, FileKind] | None:
    """The one file this message carries, by the kind Telegram gave it.

    The KIND is the message's own shape, never a guess: a photo id cannot ride
    `sendDocument` and vice versa (the bug queue §1 was about)."""
    if msg.photo:
        return msg.photo[-1].file_id, "photo"
    if msg.video:
        return msg.video.file_id, "video"
    if msg.document:
        return msg.document.file_id, "document"
    return None


def _twin_of(cfg: LabConfig, room: RoomRef) -> RoomRef | None:
    """The other room of this lab, or None while the lab has only one."""
    return next(
        (other for other in cfg.rooms_in_order if other.room_id != room.room_id), None
    )


def create_room_mirror_router() -> Router:
    """The mirror router — one message handler, and it never consumes."""
    router = Router(name="lab_rooms_mirror")

    @router.message(F.text | F.caption | F.photo | F.video | F.document)
    @inject
    async def on_room_message(
        msg: Message,
        registry: FromDishka[dict[int, LabConfig]],
        roster: FromDishka[RoomRoster],
        mirror: FromDishka[RoomMirror],
        repo: FromDishka[LabRepository],
    ) -> None:
        await mirror_or_degrade(msg, registry, roster, mirror, repo)
        # The board's file intake and the dialog's brain entry are still owed
        # this message; SkipHandler hands it on instead of swallowing it.
        raise SkipHandler

    @router.edited_message()
    @inject
    async def on_room_edit(
        msg: Message,
        registry: FromDishka[dict[int, LabConfig]],
        roster: FromDishka[RoomRoster],
        mirror: FromDishka[RoomMirror],
        repo: FromDishka[LabRepository],
    ) -> None:
        await mirror_room_edit(msg, registry, roster, mirror, repo)

    @router.message_reaction()
    @inject
    async def on_room_reaction(
        event: MessageReactionUpdated,
        registry: FromDishka[dict[int, LabConfig]],
        mirror: FromDishka[RoomMirror],
    ) -> None:
        await mirror_room_reaction(event, registry, mirror)

    return router


@dataclass(frozen=True, slots=True)
class _MirrorContext:
    """Where this message's twin lives, and how to attribute it there —
    everything `_flatten` needs that is NOT read straight off `msg` itself."""

    room: RoomRef
    twin: RoomRef
    role: SpeakerRole
    place: RoomPlace
    thread_id: int | None
    send: LabSend | None


async def _resolve_context(
    msg: Message,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
    repo: LabRepository,
) -> _MirrorContext | None:
    """None means «not ours to carry», for one of four honest reasons: a chat
    that is not one of our rooms, a lab whose second room does not exist yet,
    a speaker the roster does not know, or a girl topic with no live send
    (plain group chatter, the same judgement the board and the dialog make
    about it)."""
    assert msg.from_user is not None
    resolved = lab_and_room_for_chat(registry, msg.chat.id)
    if resolved is None:
        return None
    cfg, room = resolved
    twin = _twin_of(cfg, room)
    if twin is None:
        # A lab with one room has nowhere to mirror to. Not an error — it is
        # every lab's state until its second room is bootstrapped.
        return None
    role = await roster.role_of(cfg.lab_id, msg.from_user.id)
    if role is None:
        # The guard refuses an outsider before this ever runs; reaching here
        # means the roster changed mid-flight, and copying words we would not
        # have accepted is worse than dropping them.
        logger.warning(
            "room_mirror_speaker_unknown",
            room_id=room.room_id,
            user_id=msg.from_user.id,
        )
        return None
    thread_id = msg.message_thread_id
    if thread_id is None or thread_id == GENERAL_THREAD_ID:
        return _MirrorContext(room, twin, role, "general", thread_id, None)
    send = await repo.by_thread(thread_id)
    if send is None:
        # A girl topic with no live send is plain group chatter.
        return None
    return _MirrorContext(room, twin, role, "girl_topic", thread_id, send)


async def _flatten(
    msg: Message,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
    repo: LabRepository,
) -> tuple[RoomRef, RoomRef, MirrorMessage] | None:
    """The aiogram→primitives boundary, shared by a fresh line and a rewording."""
    assert msg.from_user is not None
    ctx = await _resolve_context(msg, registry, roster, repo)
    if ctx is None:
        return None
    file = _file_of(msg)
    return (
        ctx.room,
        ctx.twin,
        MirrorMessage(
            message_id=msg.message_id,
            from_id=msg.from_user.id,
            from_name=msg.from_user.full_name,
            speaker_role=ctx.role,
            place=ctx.place,
            thread_id=ctx.thread_id,
            send_id=ctx.send.id if ctx.send is not None else None,
            contact_id=ctx.send.contact_id if ctx.send is not None else None,
            text=msg.text or msg.caption,
            files=(file,) if file is not None else (),
            reply_to_message_id=(
                msg.reply_to_message.message_id
                if msg.reply_to_message is not None
                else None
            ),
        ),
    )


async def mirror_or_degrade(
    msg: Message,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
    mirror: RoomMirror,
    repo: LabRepository,
) -> None:
    """Mirror the line, and NEVER let a mirror failure eat the update.

    Deliberately broader than error-handling.md §5's transient set: the rooms
    router runs FIRST, and an exception escaping its handler — Telegram, DB or
    a plain bug — stops aiogram's router walk BEFORE `raise SkipHandler`,
    silently switching off the board's file intake AND the dialog's brain entry
    for this message with no retry (the webhook answers 200 either way). A
    missed mirror is recoverable from the feed; a swallowed update is not.
    Loud (error topic) via `logger.exception`, never re-raised (post-work
    silent-failure review, lab-acceptance-queue)."""
    try:
        await mirror_room_message(msg, registry, roster, mirror, repo)
    except Exception:
        logger.exception(
            "room_mirror_update_degraded",
            chat_id=msg.chat.id,
            message_id=msg.message_id,
        )


async def mirror_room_message(
    msg: Message,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
    mirror: RoomMirror,
    repo: LabRepository,
) -> None:
    """Carry one human message into the twin room."""
    flat = await _flatten(msg, registry, roster, repo)
    if flat is None:
        return
    room, twin, mirrored = flat
    await mirror.mirror_message(origin=room, twin=twin, msg=mirrored)


async def mirror_room_edit(
    msg: Message,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
    mirror: RoomMirror,
    repo: LabRepository,
) -> None:
    """Carry a rewording into the twin room. Same flattening as a fresh line —
    what differs is only what the mirror DOES with it."""
    flat = await _flatten(msg, registry, roster, repo)
    if flat is None:
        return
    room, twin, mirrored = flat
    await mirror.mirror_edit(origin=room, twin=twin, msg=mirrored)


async def mirror_room_reaction(
    event: MessageReactionUpdated,
    registry: dict[int, LabConfig],
    mirror: RoomMirror,
) -> None:
    """Put the same reaction on the twin, or take it off.

    Two things are dropped here, at the aiogram boundary where they are visible:
    OUR OWN reaction (C4 — the bot setting a reaction on the twin comes back as
    an update, and mirroring it would set it again, forever), and any emoji the
    Bot API will not let a bot set (custom or paid). A skipped emoji is INFO, not
    a failure: the message still carries every standard reaction beside it."""
    resolved = lab_and_room_for_chat(registry, event.chat.id)
    if resolved is None:
        return
    cfg, room = resolved
    twin = _twin_of(cfg, room)
    if twin is None:
        return
    if event.user is None or event.user.is_bot or event.actor_chat is not None:
        # An anonymous admin reacts as `actor_chat` (the chat itself) and our own
        # mirrored reaction comes back as the bot — neither is a person's act.
        logger.debug(
            "room_reaction_echo_dropped",
            room_id=room.room_id,
            message_id=event.message_id,
        )
        return
    standard = tuple(
        r.emoji for r in event.new_reaction if isinstance(r, ReactionTypeEmoji)
    )
    if len(standard) != len(event.new_reaction):
        logger.info(
            "room_reaction_unmirrored",
            room_id=room.room_id,
            message_id=event.message_id,
            kinds=[r.type for r in event.new_reaction],
        )
    await mirror.mirror_reaction(
        origin=room,
        twin=twin,
        reaction=MirrorReaction(
            message_id=event.message_id,
            actor_id=event.user.id,
            emoji=standard,
        ),
    )
