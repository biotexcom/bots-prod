"""
Stateful chat storage for mock Telegram server.

Maintains conversation history like real Telegram, enabling realistic testing
of message flows, edits, and deletions. Includes forum topic tracking.
"""

import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger("mock_server.chat_state")


@dataclass
class StoredMessage:
    """Message stored in chat state."""

    message_id: int
    chat_id: int
    from_user_id: int
    is_bot: bool
    text: str | None = None
    reply_markup: dict[str, Any] | None = None
    contact: dict[str, Any] | None = None
    photo: list[dict[str, Any]] | None = None
    video: dict[str, Any] | None = None
    video_note: dict[str, Any] | None = None
    animation: dict[str, Any] | None = None
    document: dict[str, Any] | None = None
    message_thread_id: int | None = None
    # Bot API 10.2 (aiogram 3.30): a rich message's block tree, stored as the
    # payload we were sent. A rich message has NO `text` — the words live inside
    # its blocks — so a test asserts on this rather than on `text`.
    rich_message: dict[str, Any] | None = None
    # ф6 T9: the parent message id from reply_parameters (secondary-round chain).
    reply_to_message: int | None = None
    is_pinned: bool = False
    created_at: float = field(default_factory=time.time)
    edited_at: float | None = None
    is_deleted: bool = False

    def has_inline_keyboard(self) -> bool:
        """Check if message has inline keyboard."""
        if self.reply_markup is None:
            return False
        return "inline_keyboard" in self.reply_markup

    def get_button_callback_data(self, button_text: str) -> str | None:
        """Find callback_data for button with given text."""
        if not self.has_inline_keyboard():
            return None

        assert self.reply_markup is not None  # has_inline_keyboard guarantees
        for row in self.reply_markup.get("inline_keyboard", []):
            for button in row:
                if button_text in button.get("text", ""):
                    return (
                        str(button["callback_data"])
                        if "callback_data" in button
                        else None
                    )
        return None

    def get_button_at(self, row: int, col: int) -> dict[str, Any] | None:
        """Get button at specific position."""
        if not self.has_inline_keyboard():
            return None

        assert self.reply_markup is not None  # has_inline_keyboard guarantees
        keyboard = self.reply_markup.get("inline_keyboard", [])
        if row < 0 or row >= len(keyboard):
            return None

        row_buttons = keyboard[row]
        if col < 0 or col >= len(row_buttons):
            return None

        button: dict[str, Any] = row_buttons[col]
        return button


# The built-in General forum topic is always message_thread_id 1 (Telegram).
GENERAL_THREAD_ID = 1


@dataclass
class ForumTopic:
    """Forum topic stored in chat state."""

    message_thread_id: int
    chat_id: int
    name: str
    icon_color: int = 7322096
    icon_custom_emoji_id: str | None = None
    is_closed: bool = False


@dataclass
class MessageDraft:
    """Streaming message draft sent via sendMessageDraft (Bot API 9.5+).

    A draft is a transient preview keyed by ``(chat_id, draft_id)`` — NOT a
    real message: it never enters the conversation history. Repeated sends with
    the same ``draft_id`` overwrite the visible frame (Telegram animates the
    change). Tracked so tests can assert the latest visible frame — e.g. that a
    waiting animation was blanked with a zero-width frame instead of being left
    to linger until the draft's server-side TTL.
    """

    draft_id: int
    chat_id: int
    text: str | None = None
    message_thread_id: int | None = None
    update_count: int = 0
    updated_at: float = field(default_factory=time.time)


@dataclass
class MembershipState:
    """Room membership, as the mock saw it happen."""

    approved: list[tuple[int, int]] = field(default_factory=list)
    declined: list[tuple[int, int]] = field(default_factory=list)
    pending: set[tuple[int, int]] = field(default_factory=set)
    tags: dict[tuple[int, int], str] = field(default_factory=dict)
    invite_links: dict[str, int] = field(default_factory=dict)


class ChatState:
    """
    Maintains conversation state like real Telegram.

    Stores all messages sent in chats, tracks edits, deletions,
    and forum topics. Provides query methods for testing assertions.
    """

    def __init__(self) -> None:
        # chat_id -> message_id -> StoredMessage
        self._chats: dict[int, dict[int, StoredMessage]] = {}
        # chat_id -> message_thread_id -> ForumTopic
        self._forum_topics: dict[int, dict[int, ForumTopic]] = {}
        # chat_ids whose General topic has been hidden (hideGeneralForumTopic)
        self._hidden_general: set[int] = set()
        # chat_id -> draft_id -> MessageDraft (sendMessageDraft streaming previews)
        self._drafts: dict[int, dict[int, MessageDraft]] = {}
        # T29: who the bot let into a room, who it refused, and what tag each
        # approved person carries — the join flow's whole observable outcome.
        self.membership = MembershipState()
        # T36: (chat_id, message_id) -> the standard emoji currently on it.
        # A removal DROPS the key rather than storing an empty list, so
        # «has no reactions» is one condition and not two.
        self.reactions: dict[tuple[int, int], list[str]] = {}
        # Use random base to avoid collisions in parallel tests
        self._message_id_counter: int = random.randint(100000, 900000000)
        self._thread_id_counter: int = random.randint(1000, 9000)

    def _get_next_message_id(self) -> int:
        """Generate next unique message ID."""
        self._message_id_counter += 1
        return self._message_id_counter

    def _get_next_thread_id(self) -> int:
        """Generate next unique thread ID."""
        self._thread_id_counter += 1
        return self._thread_id_counter

    def _ensure_chat_exists(self, chat_id: int) -> None:
        """Create chat storage if it doesn't exist."""
        if chat_id not in self._chats:
            self._chats[chat_id] = {}

    def add_message(  # noqa: PLR0913 — a mock message carries many optional fields
        self,
        chat_id: int,
        from_user_id: int,
        is_bot: bool,
        text: str | None = None,
        reply_markup: dict[str, Any] | None = None,
        contact: dict[str, Any] | None = None,
        photo: list[dict[str, Any]] | None = None,
        video: dict[str, Any] | None = None,
        video_note: dict[str, Any] | None = None,
        animation: dict[str, Any] | None = None,
        document: dict[str, Any] | None = None,
        message_id: int | None = None,
        message_thread_id: int | None = None,
        reply_to_message: int | None = None,
        rich_message: dict[str, Any] | None = None,
    ) -> StoredMessage:
        """Add a new message to the chat."""
        self._ensure_chat_exists(chat_id)

        if message_id is None:
            message_id = self._get_next_message_id()
        elif message_id in self._chats[chat_id]:
            logger.error(
                "Duplicate message_id %d in chat %d - this should not happen",
                message_id,
                chat_id,
            )

        message = StoredMessage(
            message_id=message_id,
            chat_id=chat_id,
            from_user_id=from_user_id,
            is_bot=is_bot,
            text=text,
            reply_markup=reply_markup,
            contact=contact,
            photo=photo,
            video=video,
            video_note=video_note,
            animation=animation,
            document=document,
            message_thread_id=message_thread_id,
            reply_to_message=reply_to_message,
            rich_message=rich_message,
        )

        self._chats[chat_id][message_id] = message
        logger.debug(
            "Added message %d to chat %d: %s",
            message_id,
            chat_id,
            text[:50] if text else "(no text)",
        )

        return message

    def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str | None = None,
        reply_markup: dict[str, Any] | None = None,
        rich_message: dict[str, Any] | None = None,
    ) -> StoredMessage | None:
        """Edit message text, or REPLACE a rich message's block tree.

        Bot API 10.2 gives `editMessageText` a `rich_message` field, so exactly
        one of the two arrives; the other stays as it was."""
        message = self.get_message(chat_id, message_id)
        if message is None:
            logger.warning(
                "Cannot edit message %d in chat %d - not found",
                message_id,
                chat_id,
            )
            return None

        if message.is_deleted:
            logger.warning(
                "Cannot edit message %d in chat %d - already deleted",
                message_id,
                chat_id,
            )
            return None

        if text is not None:
            message.text = text
        if rich_message is not None:
            message.rich_message = rich_message
        message.edited_at = time.time()
        if reply_markup is not None:
            message.reply_markup = reply_markup

        logger.debug(
            "Edited message %d in chat %d: %s",
            message_id,
            chat_id,
            text[:50] if text else "(no text)",
        )

        return message

    def edit_message_reply_markup(
        self,
        chat_id: int,
        message_id: int,
        reply_markup: dict[str, Any] | None,
    ) -> StoredMessage | None:
        """Edit message reply markup (keyboard)."""
        message = self.get_message(chat_id, message_id)
        if message is None:
            logger.warning(
                "Cannot edit markup for message %d in chat %d - not found",
                message_id,
                chat_id,
            )
            return None

        if message.is_deleted:
            logger.warning(
                "Cannot edit markup for message %d in chat %d - already deleted",
                message_id,
                chat_id,
            )
            return None

        message.reply_markup = reply_markup
        message.edited_at = time.time()

        logger.debug(
            "Edited markup for message %d in chat %d",
            message_id,
            chat_id,
        )

        return message

    def delete_message(self, chat_id: int, message_id: int) -> bool:
        """Mark message as deleted."""
        message = self.get_message(chat_id, message_id)
        if message is None:
            logger.warning(
                "Cannot delete message %d in chat %d - not found",
                message_id,
                chat_id,
            )
            return False

        if message.is_deleted:
            logger.warning(
                "Message %d in chat %d already deleted",
                message_id,
                chat_id,
            )
            return False

        message.is_deleted = True
        logger.debug("Deleted message %d in chat %d", message_id, chat_id)

        return True

    def pin_message(self, chat_id: int, message_id: int) -> bool:
        """Pin a message in chat."""
        message = self.get_message(chat_id, message_id)
        if message is None:
            return False
        message.is_pinned = True
        logger.debug("Pinned message %d in chat %d", message_id, chat_id)
        return True

    # =========================================================================
    # Message Drafts (sendMessageDraft — Bot API 9.5+)
    # =========================================================================

    def set_draft(
        self,
        chat_id: int,
        draft_id: int,
        text: str | None = None,
        message_thread_id: int | None = None,
    ) -> MessageDraft:
        """Upsert a streaming draft frame keyed by ``(chat_id, draft_id)``.

        First send creates the slot; repeated sends overwrite the visible frame
        and bump ``update_count`` so tests can distinguish a single frame from a
        full animation followed by a blank.
        """
        chat_drafts = self._drafts.setdefault(chat_id, {})
        draft = chat_drafts.get(draft_id)
        if draft is None:
            draft = MessageDraft(
                draft_id=draft_id,
                chat_id=chat_id,
                message_thread_id=message_thread_id,
            )
            chat_drafts[draft_id] = draft

        draft.text = text
        if message_thread_id is not None:
            draft.message_thread_id = message_thread_id
        draft.update_count += 1
        draft.updated_at = time.time()

        logger.debug(
            "Draft %d in chat %d -> %s (update #%d)",
            draft_id,
            chat_id,
            text[:50] if text else "(no text)",
            draft.update_count,
        )
        return draft

    def get_draft(self, chat_id: int, draft_id: int) -> MessageDraft | None:
        """Get the current draft frame for ``(chat_id, draft_id)``."""
        return self._drafts.get(chat_id, {}).get(draft_id)

    def get_drafts(self, chat_id: int) -> list[MessageDraft]:
        """Get all drafts in a chat, ordered oldest-updated first."""
        drafts = self._drafts.get(chat_id)
        if not drafts:
            return []
        return sorted(drafts.values(), key=lambda d: d.updated_at)

    # =========================================================================
    # Forum Topics
    # =========================================================================

    def create_forum_topic(
        self,
        chat_id: int,
        name: str,
        icon_color: int = 7322096,
        icon_custom_emoji_id: str | None = None,
    ) -> ForumTopic:
        """Create a forum topic in a chat."""
        if chat_id not in self._forum_topics:
            self._forum_topics[chat_id] = {}

        thread_id = self._get_next_thread_id()
        topic = ForumTopic(
            message_thread_id=thread_id,
            chat_id=chat_id,
            name=name,
            icon_color=icon_color,
            icon_custom_emoji_id=icon_custom_emoji_id,
        )
        self._forum_topics[chat_id][thread_id] = topic

        logger.debug(
            "Created forum topic %d in chat %d: %s",
            thread_id,
            chat_id,
            name,
        )
        return topic

    def edit_forum_topic(
        self,
        chat_id: int,
        message_thread_id: int,
        name: str | None = None,
        icon_custom_emoji_id: str | None = None,
    ) -> bool:
        """Edit a forum topic. Returns False when the edit changes NOTHING —
        real Telegram 400s a no-op edit (TOPIC_NOT_MODIFIED), and the mock must
        be exactly as strict (a lenient mock let the same-name bootstrap-rename
        bug pass the whole suite, fix-2a Post-work)."""
        topic = self.get_forum_topic(chat_id, message_thread_id)
        if topic is None:
            # Telegram API returns True even for non-existent topics in some cases
            # But we'll track it if exists
            return True

        changes_name = name is not None and name != topic.name
        changes_icon = (
            icon_custom_emoji_id is not None
            and icon_custom_emoji_id != topic.icon_custom_emoji_id
        )
        if not changes_name and not changes_icon:
            return False  # → route layer answers 400 TOPIC_NOT_MODIFIED

        if name is not None:
            topic.name = name
        if icon_custom_emoji_id is not None:
            topic.icon_custom_emoji_id = icon_custom_emoji_id

        logger.debug(
            "Edited forum topic %d in chat %d: name=%s, icon=%s",
            message_thread_id,
            chat_id,
            name,
            icon_custom_emoji_id,
        )
        return True

    def rename_general(self, chat_id: int, name: str) -> bool:
        """editGeneralForumTopic — rename the built-in General topic (thread 1),
        modelled as a ForumTopic with message_thread_id=GENERAL_THREAD_ID so
        `get_forum_topic(chat_id, 1)` reflects the rename. Returns False on a
        SAME-NAME rename — real Telegram 400s it (TOPIC_NOT_MODIFIED; that is
        every bot restart after the first), and the mock must match."""
        topics = self._forum_topics.setdefault(chat_id, {})
        general = topics.get(GENERAL_THREAD_ID)
        if general is None:
            topics[GENERAL_THREAD_ID] = ForumTopic(
                message_thread_id=GENERAL_THREAD_ID, chat_id=chat_id, name=name
            )
        elif general.name == name:
            return False  # → route layer answers 400 TOPIC_NOT_MODIFIED
        else:
            general.name = name
        logger.debug("renamed General topic in chat %d: %s", chat_id, name)
        return True

    def close_forum_topic(self, chat_id: int, message_thread_id: int) -> bool:
        """Close a forum topic."""
        topic = self.get_forum_topic(chat_id, message_thread_id)
        if topic is not None:
            topic.is_closed = True
            logger.debug(
                "Closed forum topic %d in chat %d",
                message_thread_id,
                chat_id,
            )
        return True

    def reopen_forum_topic(self, chat_id: int, message_thread_id: int) -> bool:
        """Reopen a forum topic."""
        topic = self.get_forum_topic(chat_id, message_thread_id)
        if topic is not None:
            topic.is_closed = False
            logger.debug(
                "Reopened forum topic %d in chat %d",
                message_thread_id,
                chat_id,
            )
        return True

    def delete_forum_topic(self, chat_id: int, message_thread_id: int) -> bool:
        """Delete a forum topic. False when the thread does not exist."""
        topics = self._forum_topics.get(chat_id)
        if topics is None or message_thread_id not in topics:
            return False
        del topics[message_thread_id]
        logger.debug("Deleted forum topic %d in chat %d", message_thread_id, chat_id)
        return True

    def hide_general_forum_topic(self, chat_id: int) -> bool:
        """Hide the General forum topic for a chat."""
        self._hidden_general.add(chat_id)
        logger.debug("Hid General forum topic in chat %d", chat_id)
        return True

    def get_forum_topic(
        self, chat_id: int, message_thread_id: int
    ) -> ForumTopic | None:
        """Get forum topic by chat_id and thread_id."""
        if chat_id not in self._forum_topics:
            return None
        return self._forum_topics[chat_id].get(message_thread_id)

    def get_forum_topics(self, chat_id: int) -> list[ForumTopic]:
        """Get all forum topics for a chat."""
        if chat_id not in self._forum_topics:
            return []
        return list(self._forum_topics[chat_id].values())

    # =========================================================================
    # Query Methods
    # =========================================================================

    def get_message(self, chat_id: int, message_id: int) -> StoredMessage | None:
        """Get message by ID."""
        if chat_id not in self._chats:
            return None
        return self._chats[chat_id].get(message_id)

    def get_conversation(
        self,
        chat_id: int,
        include_deleted: bool = False,
    ) -> list[StoredMessage]:
        """Get all messages in chat ordered by creation time."""
        if chat_id not in self._chats:
            return []

        messages = list(self._chats[chat_id].values())

        if not include_deleted:
            messages = [m for m in messages if not m.is_deleted]

        return sorted(messages, key=lambda m: m.created_at)

    def get_thread_messages(
        self,
        chat_id: int,
        message_thread_id: int,
        include_deleted: bool = False,
    ) -> list[StoredMessage]:
        """Get all messages in a specific forum topic thread."""
        conversation = self.get_conversation(chat_id, include_deleted)
        return [m for m in conversation if m.message_thread_id == message_thread_id]

    def get_bot_messages(
        self,
        chat_id: int,
        include_deleted: bool = False,
    ) -> list[StoredMessage]:
        """Get all bot messages in chat."""
        conversation = self.get_conversation(chat_id, include_deleted)
        return [m for m in conversation if m.is_bot]

    def get_user_messages(
        self,
        chat_id: int,
        include_deleted: bool = False,
    ) -> list[StoredMessage]:
        """Get all user messages in chat."""
        conversation = self.get_conversation(chat_id, include_deleted)
        return [m for m in conversation if not m.is_bot]

    def find_message_with_button(
        self,
        chat_id: int,
        button_text: str,
    ) -> StoredMessage | None:
        """Find the most recent message containing a button with given text."""
        bot_messages = self.get_bot_messages(chat_id)

        # Search from newest to oldest
        for message in reversed(bot_messages):
            if message.get_button_callback_data(button_text) is not None:
                return message

        return None

    def get_last_bot_message(self, chat_id: int) -> StoredMessage | None:
        """Get the most recent bot message."""
        bot_messages = self.get_bot_messages(chat_id)
        return bot_messages[-1] if bot_messages else None

    def clear(self, chat_id: int | None = None) -> None:
        """Clear chat state."""
        if chat_id is not None:
            if chat_id in self._chats:
                self._chats[chat_id].clear()
            if chat_id in self._forum_topics:
                self._forum_topics[chat_id].clear()
            if chat_id in self._drafts:
                self._drafts[chat_id].clear()
            self._hidden_general.discard(chat_id)
            logger.debug("Cleared chat %d", chat_id)
        else:
            self._chats.clear()
            self._forum_topics.clear()
            self._drafts.clear()
            self._hidden_general.clear()
            self._message_id_counter = random.randint(100000, 900000000)
            self._thread_id_counter = random.randint(1000, 9000)
            logger.debug("Cleared all chats")

    def get_message_count(self, chat_id: int, include_deleted: bool = False) -> int:
        """Get number of messages in chat."""
        return len(self.get_conversation(chat_id, include_deleted))
