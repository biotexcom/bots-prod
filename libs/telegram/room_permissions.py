"""The permission set a two-language room runs on (queue §16 (4)/(5)/(7)).

Every switch aiogram carries is named EXPLICITLY — none is left to Telegram's
default. That is what makes `tests/libs/telegram/test_room_permissions.py` a
drift-lock: when Bot API grows a 17th member switch or an 18th admin right, the
field-set tests go red and a human decides ON or OFF, rather than the new switch
arriving silently with whatever value Telegram picked.

Read as a policy: a person in a room may TALK and send every media kind and react;
a person may NOT run the room (pin, manage topics, invite, edit tags, change info)
nor post polls. The bot runs the room with exactly seven rights.
"""

from __future__ import annotations

from typing import Final

from aiogram.types import ChatAdministratorRights, ChatPermissions

# `setChatPermissions` couples the media switches to `can_send_messages` unless
# this rides along — without it the chat does NOT get the 16-switch set below.
USE_INDEPENDENT_CHAT_PERMISSIONS: Final[bool] = True

ROOM_MEMBER_PERMISSIONS: Final[ChatPermissions] = ChatPermissions(
    # --- a person talks, and may send anything a girl's file could be ---
    can_send_messages=True,
    can_send_audios=True,
    can_send_documents=True,
    can_send_photos=True,
    can_send_videos=True,
    can_send_video_notes=True,
    can_send_voice_notes=True,
    can_send_other_messages=True,
    can_add_web_page_previews=True,
    # The mirror carries reactions between the twins — off here, nothing to mirror.
    can_react_to_messages=True,
    # --- a person does not RUN the room ---
    can_send_polls=False,
    can_edit_tag=False,
    can_change_info=False,
    can_invite_users=False,
    # queue §16 (7): pinning stays the bot's, so the pinned card is never buried.
    can_pin_messages=False,
    can_manage_topics=False,
)

# The seven the bot needs, and nothing more: it opens and titles a girl's topic,
# pins her card, deletes junk, tags an approved joiner, invites by link, and can
# restrict. It deliberately does NOT promote, post stories, or go anonymous.
ROOM_BOT_ADMIN_RIGHTS: Final[ChatAdministratorRights] = ChatAdministratorRights(
    is_anonymous=False,
    can_manage_chat=True,
    can_delete_messages=True,
    can_manage_video_chats=False,
    can_restrict_members=True,
    can_promote_members=False,
    can_change_info=False,
    can_invite_users=True,
    can_post_stories=False,
    can_edit_stories=False,
    can_delete_stories=False,
    can_post_messages=False,
    can_edit_messages=False,
    can_pin_messages=True,
    can_manage_topics=True,
    can_manage_direct_messages=False,
    can_manage_tags=True,
)
