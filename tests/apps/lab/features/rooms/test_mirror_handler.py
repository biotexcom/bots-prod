"""T35, the lab side: which messages reach the mirror, and with what facts.

The seam takes primitives, so this file's job is the flattening — that the
handler puts the right room, the right send and the right speaker on the record,
and that it never SWALLOWS the message the board and the dialog still need.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
import structlog
from aiogram.types import (
    Chat,
    Document,
    Message,
    MessageReactionUpdated,
    PhotoSize,
    ReactionTypeCustomEmoji,
    ReactionTypeEmoji,
    User,
)

from apps.lab.config import LabConfig
from apps.lab.features.rooms.handlers import (
    mirror_or_degrade,
    mirror_room_edit,
    mirror_room_message,
    mirror_room_reaction,
)
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_repo import LabRepository
from libs.models.enums import SpeakerRole
from libs.rooms.mirror import RoomMirror
from libs.rooms.roster import RoomRoster
from tests.apps.lab.conftest import one_room, two_rooms

_UZ_GROUP = -1_001_000_000_001
_RU_GROUP = -1_001_000_000_002
_SPEAKER = 8_542_208_463
LAB_ID = 7

_REGISTRY = {
    LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=two_rooms(_UZ_GROUP, _RU_GROUP))
}


def _message(chat_id: int = _UZ_GROUP, **overrides: Any) -> Message:
    base: dict[str, Any] = {
        "message_id": 900,
        "date": datetime(2026, 8, 6, tzinfo=UTC),
        "chat": Chat(id=chat_id, type="supergroup"),
        "from_user": User(
            id=_SPEAKER, is_bot=False, first_name="Sabina", last_name="Y."
        ),
        "text": "Assalomu alaykum",
        "message_thread_id": 55,
    }
    return Message(**{**base, **overrides}).as_(AsyncMock())


def _roster(role: SpeakerRole | None = SpeakerRole.LAB_OPERATOR) -> RoomRoster:
    roster = AsyncMock(spec=RoomRoster)
    roster.role_of.return_value = role
    return roster


def _repo(send: LabSend | None) -> LabRepository:
    repo = AsyncMock(spec=LabRepository)
    repo.by_thread.return_value = send
    return repo


async def test_a_girl_topic_line_carries_her_send_and_her_room(
    make_lab_send: Callable[..., LabSend],
) -> None:
    mirror = AsyncMock(spec=RoomMirror)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, contact_id=42, topic_thread_id=55)

    await mirror_room_message(_message(), _REGISTRY, _roster(), mirror, _repo(send))

    kwargs = mirror.mirror_message.await_args.kwargs
    assert kwargs["origin"].group_id == _UZ_GROUP
    assert kwargs["twin"].group_id == _RU_GROUP
    msg = kwargs["msg"]
    assert (msg.place, msg.send_id, msg.contact_id) == ("girl_topic", 5, 42)
    assert msg.speaker_role is SpeakerRole.LAB_OPERATOR
    assert msg.from_name == "Sabina Y."


async def test_a_general_line_is_mirrored_without_a_send() -> None:
    mirror = AsyncMock(spec=RoomMirror)

    await mirror_room_message(
        _message(message_thread_id=None),
        _REGISTRY,
        _roster(),
        mirror,
        _repo(None),
    )

    msg = mirror.mirror_message.await_args.kwargs["msg"]
    assert (msg.place, msg.send_id) == ("general", None)


async def test_a_girl_topic_with_no_live_send_is_plain_chatter() -> None:
    mirror = AsyncMock(spec=RoomMirror)

    await mirror_room_message(_message(), _REGISTRY, _roster(), mirror, _repo(None))

    mirror.mirror_message.assert_not_awaited()


async def test_a_speaker_who_is_not_on_the_roster_is_not_copied() -> None:
    """The guard refuses an outsider before this runs; if the roster changed
    mid-flight, copying words we would not have accepted is worse than dropping
    them."""
    mirror = AsyncMock(spec=RoomMirror)

    await mirror_room_message(_message(), _REGISTRY, _roster(None), mirror, _repo(None))

    mirror.mirror_message.assert_not_awaited()


async def test_a_lab_with_one_room_has_nowhere_to_mirror_to(
    make_lab_send: Callable[..., LabSend],
) -> None:
    mirror = AsyncMock(spec=RoomMirror)
    registry = {LAB_ID: LabConfig(lab_id=LAB_ID, name="Lab", rooms=one_room(_UZ_GROUP))}
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=55)

    await mirror_room_message(_message(), registry, _roster(), mirror, _repo(send))

    mirror.mirror_message.assert_not_awaited()


@pytest.mark.parametrize(
    ("field", "value", "kind"),
    [
        (
            "photo",
            [PhotoSize(file_id="AgAC1", file_unique_id="u1", width=1, height=1)],
            "photo",
        ),
        ("document", Document(file_id="BQAC1", file_unique_id="u2"), "document"),
    ],
)
async def test_a_file_travels_by_the_kind_telegram_gave_it(
    make_lab_send: Callable[..., LabSend],
    field: str,
    value: Any,
    kind: str,
) -> None:
    mirror = AsyncMock(spec=RoomMirror)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=55)

    await mirror_room_message(
        _message(text=None, caption="qarang", **{field: value}),
        _REGISTRY,
        _roster(),
        mirror,
        _repo(send),
    )

    msg = mirror.mirror_message.await_args.kwargs["msg"]
    assert msg.files[0][1] == kind
    assert msg.text == "qarang"  # the caption IS the words


def test_the_handler_hands_the_message_on_instead_of_swallowing_it() -> None:
    """The board's file intake and the dialog's brain entry are still owed this
    message. Without `SkipHandler` the mirror — which runs FIRST — would consume
    every line in the room and silently switch both of them off."""
    source = Path("apps/lab/features/rooms/handlers.py").read_text(encoding="utf-8")
    assert "raise SkipHandler" in source


async def test_a_mirror_failure_never_eats_the_update(
    make_lab_send: Callable[..., LabSend],
) -> None:
    """Post-work silent-failure review: an exception escaping the mirror stops
    aiogram's router walk BEFORE `raise SkipHandler`, so ONE mirror transient
    would silently switch off the board's file intake and the dialog's brain
    entry for that message — with no Telegram retry. The degrade boundary
    swallows it LOUDLY instead."""
    mirror = AsyncMock(spec=RoomMirror)
    mirror.mirror_message.side_effect = RuntimeError("feed insert lost the pool")
    send = make_lab_send(send_id=5, lab_id=LAB_ID, contact_id=42, topic_thread_id=55)

    with structlog.testing.capture_logs() as logs:
        await mirror_or_degrade(_message(), _REGISTRY, _roster(), mirror, _repo(send))

    assert any(e["event"] == "room_mirror_update_degraded" for e in logs)


def test_the_mirror_never_sees_a_bot_message() -> None:
    """The echo guard, and it is not the mirror's own: `TopicGroupGuard` drops
    every bot-authored message before any handler runs, so the bot's own twin
    post cannot come back round and be mirrored again. Pinned HERE because the
    loop it prevents is this feature's, not the guard's."""
    guard = Path("libs/middleware/feature/topic_group_guard.py").read_text(
        encoding="utf-8"
    )
    assert "msg.from_user.is_bot" in guard
    # The guard attachment moved to the shared wiring helper (post-work
    # extraction, dry clone radar): the rooms setup must still CALL it, and the
    # helper must still hang the guard on the message observer.
    rooms = Path("apps/lab/features/rooms/__init__.py").read_text(encoding="utf-8")
    assert "scope_router_to_lab_rooms(" in rooms
    wiring = Path("apps/lab/features/wiring.py").read_text(encoding="utf-8")
    assert "TopicGroupGuard" in wiring
    assert "router.message.outer_middleware(" in wiring


def _reaction(
    *,
    emoji: list[ReactionTypeEmoji | ReactionTypeCustomEmoji] | None = None,
    user: User | None = None,
    actor_chat: Chat | None = None,
) -> MessageReactionUpdated:
    return MessageReactionUpdated(
        chat=Chat(id=_UZ_GROUP, type="supergroup"),
        message_id=900,
        date=datetime(2026, 8, 6, tzinfo=UTC),
        old_reaction=[],
        new_reaction=emoji or [],
        user=user or User(id=_SPEAKER, is_bot=False, first_name="S"),
        actor_chat=actor_chat,
    )


async def test_a_standard_reaction_reaches_the_mirror() -> None:
    mirror = AsyncMock(spec=RoomMirror)

    await mirror_room_reaction(
        _reaction(emoji=[ReactionTypeEmoji(emoji="👍")]), _REGISTRY, mirror
    )

    assert mirror.mirror_reaction.await_args.kwargs["reaction"].emoji == ("👍",)


async def test_a_custom_emoji_reaction_is_skipped_not_crashed() -> None:
    """A bot cannot set a custom or paid emoji. The message still carries every
    STANDARD reaction beside it, and the skip is INFO, not a failure."""
    mirror = AsyncMock(spec=RoomMirror)

    with structlog.testing.capture_logs() as logs:
        await mirror_room_reaction(
            _reaction(
                emoji=[
                    ReactionTypeEmoji(emoji="👍"),
                    ReactionTypeCustomEmoji(custom_emoji_id="5379"),
                ]
            ),
            _REGISTRY,
            mirror,
        )

    assert mirror.mirror_reaction.await_args.kwargs["reaction"].emoji == ("👍",)
    assert any(e["event"] == "room_reaction_unmirrored" for e in logs)


async def test_the_bots_own_reaction_does_not_loop() -> None:
    """C4: the bot setting a reaction on the twin comes back as an update, and
    mirroring THAT would set it again — forever."""
    mirror = AsyncMock(spec=RoomMirror)

    await mirror_room_reaction(
        _reaction(
            emoji=[ReactionTypeEmoji(emoji="👍")],
            user=User(id=1, is_bot=True, first_name="bot"),
        ),
        _REGISTRY,
        mirror,
    )

    mirror.mirror_reaction.assert_not_awaited()


async def test_an_anonymous_admins_reaction_is_dropped_too() -> None:
    mirror = AsyncMock(spec=RoomMirror)

    await mirror_room_reaction(
        _reaction(
            emoji=[ReactionTypeEmoji(emoji="👍")],
            actor_chat=Chat(id=_UZ_GROUP, type="supergroup"),
        ),
        _REGISTRY,
        mirror,
    )

    mirror.mirror_reaction.assert_not_awaited()


async def test_an_edit_reaches_the_mirrors_edit_arm(
    make_lab_send: Callable[..., LabSend],
) -> None:
    mirror = AsyncMock(spec=RoomMirror)
    send = make_lab_send(send_id=5, lab_id=LAB_ID, topic_thread_id=55)

    await mirror_room_edit(
        _message(text="Xayrli kun"), _REGISTRY, _roster(), mirror, _repo(send)
    )

    mirror.mirror_message.assert_not_awaited()
    assert mirror.mirror_edit.await_args.kwargs["msg"].text == "Xayrli kun"
