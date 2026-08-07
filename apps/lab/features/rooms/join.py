"""Join-by-link: approve a roster member, tag them, decline everyone else.

The whole point of a join-REQUEST link is that the link itself grants nothing.
A stranger who finds it gets declined; a doctor who joins the Russian room walks
in already labelled `врач`. Nobody has to be told who is who.
"""

from __future__ import annotations

import structlog
from aiogram import Router
from aiogram.types import ChatJoinRequest
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig, lab_and_room_for_chat
from libs.rooms.roster import RoomRoster
from libs.rooms.tags import tag_for

logger = structlog.get_logger(__name__)


def create_rooms_router() -> Router:
    """The join-request router: one handler, one decision per arrival."""
    router = Router(name="lab_rooms")

    @router.chat_join_request()
    @inject
    async def on_chat_join_request(
        event: ChatJoinRequest,
        registry: FromDishka[dict[int, LabConfig]],
        roster: FromDishka[RoomRoster],
    ) -> None:
        await handle_join_request(event, registry, roster)

    return router


async def handle_join_request(
    event: ChatJoinRequest,
    registry: dict[int, LabConfig],
    roster: RoomRoster,
) -> None:
    """Decide one arrival. An unexpected failure propagates to
    `TelegramErrorMiddleware` (the sanctioned bugs-page-loudly path) — the
    request is then left pending and the person can simply knock again."""
    chat_id = event.chat.id
    user_id = event.from_user.id
    resolved = lab_and_room_for_chat(registry, chat_id)
    if resolved is None:
        # Not one of our rooms — some other chat this bot happens to be in.
        # Deciding it would be answering a question nobody asked us.
        return
    cfg, room = resolved
    await logger.ainfo(
        "room_join_request_started",
        room_id=room.room_id,
        lab_id=cfg.lab_id,
        user_id=user_id,
    )

    # The Bot API methods are called by NAME, not through aiogram's
    # `event.approve()` shortcut: the shortcut resolves through `bot(method)`,
    # which hides the call from the mock-parity drift-lock (it greps production
    # `bot.<method>(` sites) — and a Telegram call the mock cannot serve is a
    # rejected change (`testing.md` Mock parity).
    assert event.bot is not None
    role = await roster.role_of(cfg.lab_id, user_id)
    if role is None:
        await event.bot.decline_chat_join_request(chat_id, user_id)
        await logger.ainfo("room_join_declined", room_id=room.room_id, user_id=user_id)
        return

    await event.bot.approve_chat_join_request(chat_id, user_id)
    tag = tag_for(role, room.language)
    if tag is not None:
        await event.bot.set_chat_member_tag(chat_id, user_id, tag=tag)
    await logger.ainfo(
        "room_join_approved",
        room_id=room.room_id,
        user_id=user_id,
        role=str(role),
        tag=tag,
    )
