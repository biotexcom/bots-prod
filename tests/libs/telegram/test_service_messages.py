"""SERVICE_CONTENT_TYPES — one shared list for both group/DM middlewares."""

from aiogram.enums import ContentType

from libs.telegram.service_messages import (
    DELETABLE_SERVICE_TYPES,
    SERVICE_CONTENT_TYPES,
    UNDELETABLE_SERVICE_TYPES,
)


def test_covers_forum_and_chat_service_types() -> None:
    expected = {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.FORUM_TOPIC_EDITED,
        ContentType.FORUM_TOPIC_CLOSED,
        ContentType.FORUM_TOPIC_REOPENED,
        ContentType.GENERAL_FORUM_TOPIC_HIDDEN,
        ContentType.GENERAL_FORUM_TOPIC_UNHIDDEN,
        ContentType.PINNED_MESSAGE,
        ContentType.NEW_CHAT_MEMBERS,
        ContentType.LEFT_CHAT_MEMBER,
        ContentType.MESSAGE_AUTO_DELETE_TIMER_CHANGED,
        ContentType.DELETE_CHAT_PHOTO,
        ContentType.NEW_CHAT_PHOTO,
        ContentType.NEW_CHAT_TITLE,
        ContentType.CHAT_OWNER_CHANGED,
        ContentType.CHAT_OWNER_LEFT,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
        ContentType.BOOST_ADDED,
        ContentType.CHAT_BACKGROUND_SET,
        ContentType.VIDEO_CHAT_SCHEDULED,
        ContentType.VIDEO_CHAT_STARTED,
        ContentType.VIDEO_CHAT_ENDED,
        ContentType.VIDEO_CHAT_PARTICIPANTS_INVITED,
    }
    assert {ContentType(v) for v in SERVICE_CONTENT_TYPES} == expected


def test_is_a_frozenset_of_plain_values() -> None:
    # Message.content_type returns the str value — membership must work on str.
    assert isinstance(SERVICE_CONTENT_TYPES, frozenset)
    assert "pinned_message" in SERVICE_CONTENT_TYPES


def test_deletable_set_covers_the_f2_61_classes() -> None:
    # Ledger F2-61: вход/выход, смена владельца, названия/фото, закреп, таймер,
    # фон, буст, темы (edited/closed/reopened/hidden), видеозвонки — все виды.
    extra = {
        ContentType.NEW_CHAT_TITLE,
        ContentType.CHAT_OWNER_CHANGED,
        ContentType.CHAT_OWNER_LEFT,
        ContentType.BOOST_ADDED,
        ContentType.CHAT_BACKGROUND_SET,
        ContentType.VIDEO_CHAT_SCHEDULED,
        ContentType.VIDEO_CHAT_STARTED,
        ContentType.VIDEO_CHAT_ENDED,
        ContentType.VIDEO_CHAT_PARTICIPANTS_INVITED,
    }
    assert extra <= DELETABLE_SERVICE_TYPES
    assert ContentType.PINNED_MESSAGE in DELETABLE_SERVICE_TYPES


def test_undeletable_set_is_exactly_the_api_permanent_plaques() -> None:
    # Bot API: topic/chat creation service messages can't be deleted by anyone.
    assert UNDELETABLE_SERVICE_TYPES == {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.GROUP_CHAT_CREATED,
        ContentType.SUPERGROUP_CHAT_CREATED,
        ContentType.CHANNEL_CHAT_CREATED,
    }
    assert not (UNDELETABLE_SERVICE_TYPES & DELETABLE_SERVICE_TYPES)
    assert DELETABLE_SERVICE_TYPES | UNDELETABLE_SERVICE_TYPES == SERVICE_CONTENT_TYPES
