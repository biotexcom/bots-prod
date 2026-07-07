"""Service-message content types shared by the group/DM middlewares.

ONE list (design §4.4): `TopicGroupGuard` silently ignores these in the lab
group; `ManagerAccessMiddleware` passes them through in private chats. Values
mirror aiogram's ContentType service members (verified against aiogram 3.29.1).
"""

from aiogram.enums import ContentType

SERVICE_CONTENT_TYPES: frozenset[ContentType] = frozenset(
    {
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
)
