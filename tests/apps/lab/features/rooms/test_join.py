"""Join-by-link (plan T29): approve a roster member, tag them, decline the rest."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from aiogram.types import Chat, ChatInviteLink, ChatJoinRequest, User

from apps.lab.config import LabConfig
from apps.lab.features.rooms.join import handle_join_request
from libs.models.enums import SpeakerRole
from libs.rooms.roster import RoomRoster
from libs.rooms.tags import tag_for
from tests.apps.lab.conftest import two_rooms

_UZ_GROUP = -1_001_000_000_001
_RU_GROUP = -1_001_000_000_002
_JOINER = 8_542_208_463

_REGISTRY = {7: LabConfig(lab_id=7, name="Lab", rooms=two_rooms(_UZ_GROUP, _RU_GROUP))}


def _request(chat_id: int) -> ChatJoinRequest:
    event = ChatJoinRequest(
        chat=Chat(id=chat_id, type="supergroup"),
        from_user=User(id=_JOINER, is_bot=False, first_name="Sabina"),
        user_chat_id=_JOINER,
        date=datetime(2026, 8, 6, tzinfo=UTC),
    )
    # `.as_(bot)` is how aiogram binds a bot to a model — the shortcuts
    # (`event.approve()`) reach for it, so a hand-set attribute is not enough.
    return event.as_(AsyncMock())


def _roster(role: SpeakerRole | None) -> RoomRoster:
    roster = AsyncMock(spec=RoomRoster)
    roster.role_of.return_value = role
    return roster


@pytest.mark.parametrize(
    ("chat_id", "language"), [(_UZ_GROUP, "uz"), (_RU_GROUP, "ru")]
)
@pytest.mark.parametrize(
    "role",
    [
        SpeakerRole.LAB_OPERATOR,
        SpeakerRole.MANAGER,
        SpeakerRole.DOCTOR,
        SpeakerRole.CHIEF_DOCTOR,
        SpeakerRole.NURSE,
    ],
)
async def test_a_roster_member_is_approved_and_tagged(
    chat_id: int, language: str, role: SpeakerRole
) -> None:
    event = _request(chat_id)
    await handle_join_request(event, _REGISTRY, _roster(role))

    event.bot.approve_chat_join_request.assert_awaited_once()  # type: ignore[union-attr]
    event.bot.decline_chat_join_request.assert_not_awaited()  # type: ignore[union-attr]
    event.bot.set_chat_member_tag.assert_awaited_once_with(  # type: ignore[union-attr]
        chat_id,
        _JOINER,
        tag=tag_for(role, language),  # type: ignore[arg-type]
    )


async def test_a_stranger_is_declined_and_never_tagged() -> None:
    event = _request(_UZ_GROUP)
    await handle_join_request(event, _REGISTRY, _roster(None))

    event.bot.decline_chat_join_request.assert_awaited_once()  # type: ignore[union-attr]
    event.bot.approve_chat_join_request.assert_not_awaited()  # type: ignore[union-attr]
    event.bot.set_chat_member_tag.assert_not_awaited()  # type: ignore[union-attr]


async def test_the_owner_is_approved_without_a_tag() -> None:
    event = _request(_UZ_GROUP)
    await handle_join_request(event, _REGISTRY, _roster(SpeakerRole.OWNER))

    event.bot.approve_chat_join_request.assert_awaited_once()  # type: ignore[union-attr]
    event.bot.set_chat_member_tag.assert_not_awaited()  # type: ignore[union-attr]


async def test_tag_language_follows_the_room() -> None:
    # The SAME doctor, two rooms, two words.
    uz = _request(_UZ_GROUP)
    await handle_join_request(uz, _REGISTRY, _roster(SpeakerRole.DOCTOR))
    ru = _request(_RU_GROUP)
    await handle_join_request(ru, _REGISTRY, _roster(SpeakerRole.DOCTOR))

    assert uz.bot.set_chat_member_tag.await_args.kwargs["tag"] == "shifokor"  # type: ignore[union-attr]
    assert ru.bot.set_chat_member_tag.await_args.kwargs["tag"] == "врач"  # type: ignore[union-attr]


async def test_a_request_in_a_chat_we_do_not_own_is_left_alone() -> None:
    # Answering it would be deciding a question nobody asked us.
    event = _request(-999_999)
    roster = _roster(SpeakerRole.MANAGER)
    await handle_join_request(event, _REGISTRY, roster)

    event.bot.approve_chat_join_request.assert_not_awaited()  # type: ignore[union-attr]
    event.bot.decline_chat_join_request.assert_not_awaited()  # type: ignore[union-attr]
    roster.role_of.assert_not_awaited()  # type: ignore[attr-defined]


async def test_the_roster_is_asked_about_the_owning_lab() -> None:
    event = _request(_RU_GROUP)
    roster = _roster(SpeakerRole.NURSE)
    await handle_join_request(event, _REGISTRY, roster)
    roster.role_of.assert_awaited_once_with(7, _JOINER)  # type: ignore[attr-defined]


def test_link_creation_never_passes_member_limit() -> None:
    # `creates_join_request` and `member_limit` are mutually exclusive in the Bot
    # API — passing both is a 400, and passing the limit alone would let people
    # in WITHOUT a request, which is the entire gate.
    from pathlib import Path

    source = Path("tooling/mcp/tg_rooms/server.py").read_text(encoding="utf-8")
    assert "creates_join_request=True" in source
    code = [
        line
        for line in source.splitlines()
        if "member_limit" in line and not line.lstrip().startswith("#")
    ]
    assert code == [], code


async def test_an_approved_link_is_a_join_request_link() -> None:
    # A belt on the aiogram shape itself: the model carries the flag we rely on.
    link = ChatInviteLink(
        invite_link="https://t.me/+x",
        creator=User(id=1, is_bot=True, first_name="bot"),
        creates_join_request=True,
        is_primary=False,
        is_revoked=False,
    )
    assert link.creates_join_request is True
