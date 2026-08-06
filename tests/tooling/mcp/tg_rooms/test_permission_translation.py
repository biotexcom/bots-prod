"""The aiogram → pyrogram permission translation (plan T20's live finding).

T20 wrote the sixteen switches to a real room and read six of them back as False.
Cause: pyrogram writes MTProto's LEGACY umbrella `send_media` from
`can_send_media_messages`, a field aiogram dropped when Bot API split media into
six kinds. Absent from our constant, it arrived as None, and «unknown» reads as
«banned» — so the room silently refused every photo, document and voice note the
whole lab surface exists to carry.

These tests hold the adapter that fixes it. They need no network: they assert the
translated model, which is exactly the object that failed live.
"""

from __future__ import annotations

import pytest

from libs.telegram.room_permissions import (
    ROOM_BOT_ADMIN_RIGHTS,
    ROOM_MEMBER_PERMISSIONS,
)
from tooling.mcp.tg_rooms.daemon.userbot import (
    _MEDIA_KINDS,
    _bot_privileges,
    _member_permissions,
)


def test_the_legacy_media_umbrella_is_open() -> None:
    # Without this the six granular flags below are overridden into a ban.
    assert _member_permissions().can_send_media_messages is True


@pytest.mark.parametrize("kind", _MEDIA_KINDS)
def test_every_media_kind_survives_the_translation(kind: str) -> None:
    assert getattr(_member_permissions(), kind) is True


def test_every_switch_we_pin_reaches_the_translated_model() -> None:
    translated = _member_permissions()
    for name in ROOM_MEMBER_PERMISSIONS.model_fields_set:
        assert getattr(translated, name) == getattr(ROOM_MEMBER_PERMISSIONS, name), name


def test_the_umbrella_is_derived_not_hardcoded() -> None:
    # It must follow the constant: if every media kind were ever turned off, the
    # umbrella has to close with them.
    assert _MEDIA_KINDS, "the media-kind list cannot be empty"
    assert all(
        name in ROOM_MEMBER_PERMISSIONS.model_fields_set for name in _MEDIA_KINDS
    )


def test_the_bot_privileges_translate_to_exactly_seven() -> None:
    privileges = _bot_privileges()
    granted = {
        name
        for name in ROOM_BOT_ADMIN_RIGHTS.model_fields_set
        if getattr(privileges, name, None) is True
    }
    assert len(granted) == 7


def test_pinning_and_topic_management_stay_shut_for_humans() -> None:
    translated = _member_permissions()
    assert translated.can_pin_messages is False
    assert translated.can_manage_topics is False
