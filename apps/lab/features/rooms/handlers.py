"""The lab side of the mirror: one handler, every human message, both rooms.

It runs FIRST (the `lab_rooms` router has PRIORITY 0) and then gets out of the
way with `SkipHandler`, so the board's file intake and the dialog's brain entry
still see the very same message. That ordering is the whole design: a line is
mirrored because it was SAID, not because some later handler decided to act on
it, and T40's narrowing of the brain entry therefore cannot make a message
invisible to the other room.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig, lab_and_room_for_chat

# Runtime import, NOT TYPE_CHECKING: dishka resolves a handler's annotations at
# call time, and `from __future__ import annotations` makes them strings — a
# type only the type-checker can see resolves to a NameError inside `@inject`.
from apps.lab.repositories.lab_repo import LabRepository
from libs.models.enums import FileKind
from libs.rooms.mirror import MirrorMessage, RoomMirror
from libs.rooms.models import RoomPlace, RoomRef
from libs.rooms.roster import RoomRoster
from libs.topics.topic_service import GENERAL_THREAD_ID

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
        await mirror_room_message(msg, registry, roster, mirror, repo)
        # The board's file intake and the dialog's brain entry are still owed
        # this message; SkipHandler hands it on instead of swallowing it.
        raise SkipHandler

    return router


async def mirror_room_message(
    msg: Message,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
    mirror: RoomMirror,
    repo: LabRepository,
) -> None:
    """Carry one human message into the twin room. Never raises at the caller."""
    assert msg.from_user is not None
    resolved = lab_and_room_for_chat(registry, msg.chat.id)
    if resolved is None:
        return
    cfg, room = resolved
    twin = _twin_of(cfg, room)
    if twin is None:
        # A lab with one room has nowhere to mirror to. Not an error — it is
        # every lab's state until its second room is bootstrapped.
        return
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
        return
    thread_id = msg.message_thread_id
    in_general = thread_id is None or thread_id == GENERAL_THREAD_ID
    place: RoomPlace = "general" if in_general else "girl_topic"
    send = None if in_general else await repo.by_thread(thread_id or 0)
    if place == "girl_topic" and send is None:
        # A girl topic with no live send is plain group chatter — the same
        # judgement the board and the dialog make about it.
        return
    file = _file_of(msg)
    await mirror.mirror_message(
        origin=room,
        twin=twin,
        msg=MirrorMessage(
            message_id=msg.message_id,
            from_id=msg.from_user.id,
            from_name=msg.from_user.full_name,
            speaker_role=role,
            place=place,
            thread_id=thread_id,
            send_id=send.id if send is not None else None,
            contact_id=send.contact_id if send is not None else None,
            text=msg.text or msg.caption,
            files=(file,) if file is not None else (),
            reply_to_message_id=(
                msg.reply_to_message.message_id
                if msg.reply_to_message is not None
                else None
            ),
        ),
    )
