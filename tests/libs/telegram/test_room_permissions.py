"""The 17th-switch drift-locks (plan T15).

Telegram grows its permission and admin-right sets over time. Every one of these
tests fails the moment aiogram carries a switch our constants do not name — which
is the point: a human then decides ON or OFF, instead of a new switch silently
inheriting whatever Telegram's default happens to be.
"""

from __future__ import annotations

from aiogram.types import ChatAdministratorRights, ChatPermissions

from libs.telegram.room_permissions import (
    ROOM_BOT_ADMIN_RIGHTS,
    ROOM_MEMBER_PERMISSIONS,
    USE_INDEPENDENT_CHAT_PERMISSIONS,
)

# The seven rights the bot holds in a room (queue §16 (5)). Frozen HERE so the
# constant and its expectation cannot drift together in one edit.
_EXPECTED_BOT_RIGHTS = frozenset(
    {
        "can_manage_chat",
        "can_delete_messages",
        "can_pin_messages",
        "can_manage_topics",
        "can_restrict_members",
        "can_invite_users",
        "can_manage_tags",
    }
)


def test_member_permission_field_set_matches_aiogram() -> None:
    assert set(ROOM_MEMBER_PERMISSIONS.model_fields_set) == set(
        ChatPermissions.model_fields
    )


def test_admin_right_field_set_matches_aiogram() -> None:
    assert set(ROOM_BOT_ADMIN_RIGHTS.model_fields_set) == set(
        ChatAdministratorRights.model_fields
    )


def test_pinning_is_off_for_humans() -> None:
    # queue §16 (7): the assertion IS the decision.
    assert ROOM_MEMBER_PERMISSIONS.can_pin_messages is False


def test_topic_management_is_off_for_humans() -> None:
    assert ROOM_MEMBER_PERMISSIONS.can_manage_topics is False


def test_invites_are_off_for_humans() -> None:
    assert ROOM_MEMBER_PERMISSIONS.can_invite_users is False


def test_tag_editing_is_off_for_humans() -> None:
    assert ROOM_MEMBER_PERMISSIONS.can_edit_tag is False


def test_polls_are_off_for_humans() -> None:
    assert ROOM_MEMBER_PERMISSIONS.can_send_polls is False


def test_changing_group_info_is_off_for_humans() -> None:
    assert ROOM_MEMBER_PERMISSIONS.can_change_info is False


def test_reactions_are_on() -> None:
    # Without this the mirror has nothing to mirror (design: reactions travel).
    assert ROOM_MEMBER_PERMISSIONS.can_react_to_messages is True


def test_every_media_kind_a_room_needs_is_on() -> None:
    for name in (
        "can_send_messages",
        "can_send_photos",
        "can_send_videos",
        "can_send_documents",
        "can_send_audios",
        "can_send_voice_notes",
        "can_send_video_notes",
        "can_send_other_messages",
        "can_add_web_page_previews",
    ):
        assert getattr(ROOM_MEMBER_PERMISSIONS, name) is True, name


def test_bot_holds_exactly_seven_rights() -> None:
    granted = {
        name
        for name in ChatAdministratorRights.model_fields
        if getattr(ROOM_BOT_ADMIN_RIGHTS, name) is True
    }
    assert granted == _EXPECTED_BOT_RIGHTS


def test_no_permission_is_left_unset() -> None:
    # `None` means "Telegram decides" — a room never leaves a switch to chance.
    for name in ChatPermissions.model_fields:
        assert getattr(ROOM_MEMBER_PERMISSIONS, name) is not None, name
    for name in ChatAdministratorRights.model_fields:
        assert getattr(ROOM_BOT_ADMIN_RIGHTS, name) is not None, name


def test_independent_permissions_are_requested() -> None:
    # Without it Telegram couples the media switches to can_send_messages and the
    # 16-switch set we asked for is not the set the chat gets.
    assert USE_INDEPENDENT_CHAT_PERMISSIONS is True
