"""
Telegram API method handlers.

Each module handles a group of related API methods.
"""

from tests.mock_server.methods.callbacks import handle_answer_callback_query
from tests.mock_server.methods.chat_action import handle_send_chat_action
from tests.mock_server.methods.forum import (
    handle_close_forum_topic,
    handle_create_forum_topic,
    handle_delete_forum_topic,
    handle_edit_forum_topic,
    handle_edit_general_forum_topic,
    handle_get_file,
    handle_hide_general_forum_topic,
    handle_pin_chat_message,
    handle_reopen_forum_topic,
)
from tests.mock_server.methods.media import (
    handle_edit_message_caption,
    handle_edit_message_media,
    handle_send_document,
    handle_send_media_group,
    handle_send_photo,
    handle_send_video,
    handle_send_video_note,
)
from tests.mock_server.methods.membership import (
    handle_approve_chat_join_request,
    handle_create_chat_invite_link,
    handle_decline_chat_join_request,
    handle_set_chat_member_tag,
)
from tests.mock_server.methods.messages import (
    handle_delete_message,
    handle_delete_messages,
    handle_edit_message_reply_markup,
    handle_edit_message_text,
    handle_send_message,
    handle_send_message_draft,
)
from tests.mock_server.methods.profile import (
    handle_get_my_description,
    handle_get_my_name,
    handle_get_my_short_description,
    handle_set_my_description,
    handle_set_my_name,
    handle_set_my_short_description,
)
from tests.mock_server.methods.reactions import handle_set_message_reaction
from tests.mock_server.methods.rich_messages import handle_send_rich_message

__all__ = [
    "handle_answer_callback_query",
    "handle_approve_chat_join_request",
    "handle_close_forum_topic",
    "handle_create_chat_invite_link",
    "handle_create_forum_topic",
    "handle_decline_chat_join_request",
    "handle_delete_forum_topic",
    "handle_delete_message",
    "handle_delete_messages",
    "handle_edit_forum_topic",
    "handle_edit_general_forum_topic",
    "handle_edit_message_caption",
    "handle_edit_message_media",
    "handle_edit_message_reply_markup",
    "handle_edit_message_text",
    "handle_get_file",
    "handle_get_my_description",
    "handle_get_my_name",
    "handle_get_my_short_description",
    "handle_hide_general_forum_topic",
    "handle_pin_chat_message",
    "handle_reopen_forum_topic",
    "handle_send_chat_action",
    "handle_send_document",
    "handle_send_media_group",
    "handle_send_message",
    "handle_send_message_draft",
    "handle_send_photo",
    "handle_send_rich_message",
    "handle_send_video",
    "handle_send_video_note",
    "handle_set_chat_member_tag",
    "handle_set_message_reaction",
    "handle_set_my_description",
    "handle_set_my_name",
    "handle_set_my_short_description",
]
