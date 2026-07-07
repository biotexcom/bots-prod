"""SERVICE_CONTENT_TYPES — one shared list for both group/DM middlewares."""

from aiogram.enums import ContentType

from libs.telegram.service_messages import SERVICE_CONTENT_TYPES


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
    }
    assert {ContentType(v) for v in SERVICE_CONTENT_TYPES} == expected


def test_is_a_frozenset_of_plain_values() -> None:
    # Message.content_type returns the str value — membership must work on str.
    assert isinstance(SERVICE_CONTENT_TYPES, frozenset)
    assert "pinned_message" in SERVICE_CONTENT_TYPES
