"""
Fake Telegram Bot API HTTP server.

Accepts requests in the same format as api.telegram.org and returns
realistic responses. Used for integration testing without real Telegram.

Includes forum topic support for koki-bot group topic testing.
"""

import json
import logging
from typing import TYPE_CHECKING, Any

from aiohttp import web

if TYPE_CHECKING:
    from tests.mock_server.chat_state import ChatState
    from tests.mock_server.validators import ValidationError

from tests.mock_server.methods import (
    handle_answer_callback_query,
    handle_approve_chat_join_request,
    handle_close_forum_topic,
    handle_create_chat_invite_link,
    handle_create_forum_topic,
    handle_decline_chat_join_request,
    handle_delete_forum_topic,
    handle_delete_message,
    handle_delete_messages,
    handle_edit_forum_topic,
    handle_edit_general_forum_topic,
    handle_edit_message_caption,
    handle_edit_message_media,
    handle_edit_message_reply_markup,
    handle_edit_message_text,
    handle_get_file,
    handle_get_my_description,
    handle_get_my_name,
    handle_get_my_short_description,
    handle_hide_general_forum_topic,
    handle_pin_chat_message,
    handle_reopen_forum_topic,
    handle_send_chat_action,
    handle_send_document,
    handle_send_media_group,
    handle_send_message,
    handle_send_message_draft,
    handle_send_photo,
    handle_send_rich_message,
    handle_send_video,
    handle_send_video_note,
    handle_set_chat_member_tag,
    handle_set_message_reaction,
    handle_set_my_description,
    handle_set_my_name,
    handle_set_my_short_description,
)
from tests.mock_server.tracker import RequestTracker

logger = logging.getLogger("mock_server.server")


class FakeTelegramServer:
    """
    Fake Telegram Bot API server.

    Routes requests to appropriate handlers and tracks all API calls.
    Maintains stateful chat storage and forum topics via ChatState.
    """

    def __init__(self) -> None:
        self.tracker = RequestTracker()
        self.app = web.Application()
        self._setup_routes()

    def reset(self) -> None:
        """Reset server state for reuse between tests."""
        self.tracker.clear()

    def _setup_routes(self) -> None:
        """Setup URL routes for Telegram API methods."""
        self.app.router.add_post("/bot{token}/{method}", self._handle_request)
        self.app.router.add_get("/bot{token}/{method}", self._handle_request)
        # File download route (for bot.download)
        self.app.router.add_get(
            "/file/bot{token}/{path:.*}", self._handle_file_download
        )

    async def _handle_request(self, request: web.Request) -> web.Response:
        """Handle incoming API request."""
        method = request.match_info["method"]

        data = await self._parse_request_data(request)

        self.tracker.add_request(method, data)

        response_data = self._route_method(method, data)

        logger.debug(
            "API %s -> %s", method, "ok" if response_data.get("ok") else "error"
        )

        status = 200
        if not response_data.get("ok") and "error_code" in response_data:
            status = response_data["error_code"]

        return web.json_response(response_data, status=status)

    @staticmethod
    async def _handle_file_download(request: web.Request) -> web.Response:
        """Handle file download requests (for bot.download)."""
        # Return fake video bytes
        return web.Response(
            body=b"\x00\x00\x00\x1cftypisom" + b"\x00" * 100,
            content_type="video/mp4",
        )

    @staticmethod
    async def _parse_request_data(request: web.Request) -> dict[str, Any]:
        """Parse request body based on content type."""
        content_type = request.content_type

        if content_type == "application/json":
            try:
                body: dict[str, Any] = await request.json()
            except json.JSONDecodeError:
                return {}
            return body

        try:
            post_data = await request.post()
            result: dict[str, Any] = {}
            for key, value in post_data.items():
                # Uploaded files (aiogram BufferedInputFile) arrive as FileField
                # under a random attach name (the `document` field is then the
                # string `attach://<name>`). Preserve every upload's filename
                # keyed `<name>_filename` so handlers can resolve the attach
                # reference and echo the real name back (e.g. the report .xlsx).
                filename = getattr(value, "filename", None)
                if filename is not None:
                    result[f"{key}_filename"] = filename
                    result[key] = value
                elif isinstance(value, str) and value and value[0] in "{[":
                    try:
                        result[key] = json.loads(value)
                    except json.JSONDecodeError:
                        result[key] = value
                else:
                    result[key] = value
            return result
        except ValueError:
            return {}

    def _route_method(self, method: str, data: dict[str, Any]) -> dict[str, Any]:
        """Route API method to appropriate handler.

        Phase S8: every send/edit method passes through the validator chain
        before mutating state — text length, callback_data byte length,
        caption length, and parse_mode HTML allowlist (matches real Telegram).
        """
        # PM-S8-1: validate before mutating state.
        if (validation_response := self._validate_send(method, data)) is not None:
            return validation_response

        chat_state = self.tracker.chat_state
        bot_profile = self.tracker.bot_profile

        # Methods that use ChatState
        stateful_handlers: dict[str, Any] = {
            "sendMessage": lambda d: handle_send_message(d, chat_state),
            "sendMessageDraft": lambda d: handle_send_message_draft(d, chat_state),
            "deleteMessage": lambda d: handle_delete_message(d, chat_state),
            "deleteMessages": lambda d: handle_delete_messages(d, chat_state),
            "editMessageText": lambda d: handle_edit_message_text(d, chat_state),
            "editMessageReplyMarkup": lambda d: handle_edit_message_reply_markup(
                d, chat_state
            ),
            "editMessageCaption": lambda d: handle_edit_message_caption(d, chat_state),
            "editMessageMedia": lambda d: handle_edit_message_media(d, chat_state),
            "sendPhoto": lambda d: handle_send_photo(d, chat_state),
            "sendVideo": lambda d: handle_send_video(d, chat_state),
            "sendVideoNote": lambda d: handle_send_video_note(d, chat_state),
            "sendMediaGroup": lambda d: handle_send_media_group(d, chat_state),
            "sendDocument": lambda d: handle_send_document(d, chat_state),
            # Bot API 10.2 — the block-tree message (the checklist card and the
            # identity confrontation). `editMessageText` above learned its
            # `rich_message` argument in the same bump.
            "sendRichMessage": lambda d: handle_send_rich_message(d, chat_state),
            # Forum topics
            "createForumTopic": lambda d: handle_create_forum_topic(d, chat_state),
            "editForumTopic": lambda d: handle_edit_forum_topic(d, chat_state),
            "editGeneralForumTopic": lambda d: handle_edit_general_forum_topic(
                d, chat_state
            ),
            "closeForumTopic": lambda d: handle_close_forum_topic(d, chat_state),
            "reopenForumTopic": lambda d: handle_reopen_forum_topic(d, chat_state),
            "deleteForumTopic": lambda d: handle_delete_forum_topic(d, chat_state),
            "hideGeneralForumTopic": lambda d: handle_hide_general_forum_topic(
                d, chat_state
            ),
            # Chat operations
            "pinChatMessage": lambda d: handle_pin_chat_message(d, chat_state),
            # T29 room membership: the bot decides who gets into a lab's rooms.
            "approveChatJoinRequest": lambda d: handle_approve_chat_join_request(
                d, chat_state
            ),
            "declineChatJoinRequest": lambda d: handle_decline_chat_join_request(
                d, chat_state
            ),
            "setChatMemberTag": lambda d: handle_set_chat_member_tag(d, chat_state),
            "createChatInviteLink": lambda d: handle_create_chat_invite_link(
                d, chat_state
            ),
            # T36: the mirror puts the same reaction on the twin message.
            "setMessageReaction": lambda d: handle_set_message_reaction(
                d, chat_state
            ),
            # Bot profile (Phase S8) — set + get pairs share BotProfile state
            "setMyName": lambda d: handle_set_my_name(d, bot_profile),
            "setMyDescription": lambda d: handle_set_my_description(d, bot_profile),
            "setMyShortDescription": lambda d: handle_set_my_short_description(
                d, bot_profile
            ),
            "getMyName": lambda d: handle_get_my_name(d, bot_profile),
            "getMyDescription": lambda d: handle_get_my_description(d, bot_profile),
            "getMyShortDescription": lambda d: handle_get_my_short_description(
                d, bot_profile
            ),
        }

        # Methods without state
        stateless_handlers: dict[str, Any] = {
            "answerCallbackQuery": handle_answer_callback_query,
            "getFile": handle_get_file,
            "getMe": self._handle_get_me,
            "setMyCommands": self._handle_set_my_commands,
            "deleteMyCommands": self._handle_delete_my_commands,
            "setWebhook": self._handle_set_webhook,
            "deleteWebhook": self._handle_delete_webhook,
            "getUpdates": self._handle_get_updates,
            "sendChatAction": handle_send_chat_action,
        }

        handler = stateful_handlers.get(method)
        if handler is not None:
            result: dict[str, Any] = handler(data)
            return result

        handler = stateless_handlers.get(method)
        if handler is not None:
            if method in (
                "getMe",
                "setMyCommands",
                "deleteMyCommands",
                "setWebhook",
                "deleteWebhook",
                "getUpdates",
            ):
                result = handler()
                return result
            result = handler(data)
            return result

        return self._handle_unknown_method(method)

    @staticmethod
    def _validate_send(method: str, data: dict[str, Any]) -> dict[str, Any] | None:
        """Run the validator chain for send/edit methods (Phase S8 PM-S8-1).

        Each validator returns `ValidationError | None`. The first non-None
        result is converted to a 400 response in the same shape as
        `make_error_response` and short-circuits the route.
        """
        from tests.mock_server.responses import make_error_response
        from tests.mock_server.validators import (
            validate_callback_data_size,
            validate_caption_length,
            validate_html_parse_mode,
            validate_message_thread_id,
            validate_text_length,
        )

        text_methods = {"sendMessage", "editMessageText", "sendMessageDraft"}
        caption_methods = {
            "sendPhoto",
            "sendVideo",
            "sendVideoNote",
            "sendDocument",
            "sendMediaGroup",
            "editMessageCaption",
        }
        markup_methods = (
            text_methods
            | caption_methods
            | {"editMessageReplyMarkup", "sendRichMessage"}
        )
        # Every method that carries message_thread_id (all sends) — the General
        # myth (thread=1) must 400 like the real API (F-2A-1).
        thread_methods = {
            "sendMessage",
            "sendPhoto",
            "sendVideo",
            "sendVideoNote",
            "sendDocument",
            "sendMediaGroup",
            "sendRichMessage",
        }

        if (
            method in thread_methods
            and (err := validate_message_thread_id(data.get("message_thread_id")))
            is not None
        ):
            return make_error_response(err.description, error_code=err.error_code)

        if method in text_methods:
            if (err := validate_text_length(data.get("text"))) is not None:
                return make_error_response(err.description, error_code=err.error_code)
            if (
                data.get("parse_mode") == "HTML"
                and (err := validate_html_parse_mode(data.get("text"))) is not None
            ):
                return make_error_response(err.description, error_code=err.error_code)

        if method in caption_methods:
            if (err := validate_caption_length(data.get("caption"))) is not None:
                return make_error_response(err.description, error_code=err.error_code)
            if (
                data.get("parse_mode") == "HTML"
                and (err := validate_html_parse_mode(data.get("caption"))) is not None
            ):
                return make_error_response(err.description, error_code=err.error_code)

        if (
            method in markup_methods
            and (err := validate_callback_data_size(data.get("reply_markup")))
            is not None
        ):
            return make_error_response(err.description, error_code=err.error_code)

        if (err := _per_method_error(method, data)) is not None:
            return make_error_response(err.description, error_code=err.error_code)

        return None

    @staticmethod
    def _validate_media_kinds(
        method: str, data: dict[str, Any]
    ) -> "ValidationError | None":
        """fix-1 F2-18/F2-28: a stored file_id's TYPE is frozen — reusing one
        under the wrong method (or inside the wrong InputMedia) 400s live."""
        from tests.mock_server.validators import (
            validate_media_group_kinds,
            validate_media_kind,
        )

        if method == "sendMediaGroup":
            return validate_media_group_kinds(data.get("media"))
        # For the single-file sends the frozen KIND equals the payload field name.
        kind = {"sendPhoto": "photo", "sendVideo": "video", "sendDocument": "document"}
        if method not in kind:
            return None
        return validate_media_kind(kind[method], data.get(kind[method]))

    @staticmethod
    def _handle_get_me() -> dict[str, Any]:
        """Handle getMe API call."""
        return {
            "ok": True,
            "result": {
                "id": 1234567890,
                "is_bot": True,
                "first_name": "TestBot",
                "username": "test_bot",
                "can_join_groups": True,
                "can_read_all_group_messages": False,
                "supports_inline_queries": False,
            },
        }

    @staticmethod
    def _handle_set_my_commands() -> dict[str, Any]:
        """Handle setMyCommands API call."""
        return {"ok": True, "result": True}

    @staticmethod
    def _handle_delete_my_commands() -> dict[str, Any]:
        """Handle deleteMyCommands API call."""
        return {"ok": True, "result": True}

    @staticmethod
    def _handle_set_webhook() -> dict[str, Any]:
        """Handle setWebhook API call (used by main.py lifespan)."""
        return {"ok": True, "result": True}

    @staticmethod
    def _handle_delete_webhook() -> dict[str, Any]:
        """Handle deleteWebhook API call."""
        return {"ok": True, "result": True}

    @staticmethod
    def _handle_get_updates() -> dict[str, Any]:
        """Handle getUpdates API call (returns empty list)."""
        return {"ok": True, "result": []}

    @staticmethod
    def _handle_unknown_method(method: str) -> dict[str, Any]:
        """Handle unknown API method."""
        logger.warning("Unknown API method: %s", method)
        return {
            "ok": False,
            "error_code": 404,
            "description": f"Method '{method}' not implemented in mock server",
        }

    @property
    def chat_state(self) -> "ChatState":
        """Access chat state directly."""
        return self.tracker.chat_state

    def clear(self) -> None:
        """Clear all tracked requests and chat state."""
        self.tracker.clear()


def _rich_message_error(method: str, data: dict[str, Any]) -> "ValidationError | None":
    """What the real API rejects about a `sendRichMessage` payload, or None.

    Bot API 10.2 gives this method NO `parse_mode` — formatting is either the
    block tree or the payload's own html/markdown — so a caller that sends one
    has a bug, and a mock that quietly accepted it would hide that until
    production. Its own function because `_validate_send` sits at its complexity
    cap; that ratchet is fixed by extraction, never by a suppression.
    """
    from tests.mock_server.validators import ValidationError

    if method != "sendRichMessage":
        return None
    if data.get("parse_mode") is not None:
        return ValidationError(
            error_code=400,
            description="Bad Request: parse_mode is not supported for rich messages",
        )
    if data.get("rich_message") is None:
        return ValidationError(
            error_code=400, description="Bad Request: rich_message is required"
        )
    return None


def _per_method_error(
    method: str, data: dict[str, Any]
) -> "ValidationError | None":
    """The per-method checks that do not fit the generic text/caption/markup
    chain: media-kind agreement, and the rich-message rules above. Kept OUT of
    `_validate_send` because that function sits at its complexity cap, and the
    ratchet is fixed by extraction, never by a suppression."""
    media = FakeTelegramServer._validate_media_kinds(method, data)
    return media if media is not None else _rich_message_error(method, data)
