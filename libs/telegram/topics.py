"""Thin Bot API wrappers for Private Chat Topics (Bot API 9.4+, aiogram 3.25+).

Requirements:
- Bot owner has enabled "Threaded Mode" in @BotFather (architecture §6.0).
- `icon_color` MUST be one of the six allowed constants — any other value is rejected
  by Telegram.

Allowed icon_color values (from telegram-features/references/forum-topics.md):
    7_322_096   blue
    16_766_590  yellow (= 0xFFD67E)
    13_338,331  purple
    9_367_192   green
    16_749_490  pink
    16_478_047  red

Note on "hide_topic": Telegram Bot API does not expose `editForumTopic(hidden=true)` for
regular topics — that's only for the General topic. For domain "hide_if_empty" semantics we
use `closeForumTopic`, which prevents new posts and visually marks the topic closed.
Reopening via `reopenForumTopic` is symmetric.
"""

from __future__ import annotations

from typing import Final

from aiogram import Bot

ICON_COLOR_YELLOW: Final[int] = 16_766_590  # architecture §6 default for ⭐ Потенциальные
DEFAULT_ICON_COLOR: Final[int] = ICON_COLOR_YELLOW


async def create_topic(
    bot: Bot,
    *,
    chat_id: int,
    name: str,
    icon_color: int = DEFAULT_ICON_COLOR,
) -> int:
    """Call createForumTopic; return the new message_thread_id.

    Raises `TelegramBadRequest` if user hasn't enabled topics for this bot or
    `icon_color` is not one of the six allowed values.
    """
    topic = await bot.create_forum_topic(
        chat_id=chat_id, name=name, icon_color=icon_color,
    )
    return topic.message_thread_id


async def hide_topic(bot: Bot, *, chat_id: int, thread_id: int) -> None:
    """Close the topic — prevents new posts, signals "not active" to trainee.

    Telegram API has no true "hide" for regular topics; close is the closest
    user-visible marker.
    """
    await bot.close_forum_topic(chat_id=chat_id, message_thread_id=thread_id)


async def unhide_topic(bot: Bot, *, chat_id: int, thread_id: int) -> None:
    """Reopen a previously-closed topic."""
    await bot.reopen_forum_topic(chat_id=chat_id, message_thread_id=thread_id)


async def delete_topic(bot: Bot, *, chat_id: int, thread_id: int) -> None:
    """Delete the topic and all its messages. Irreversible."""
    await bot.delete_forum_topic(chat_id=chat_id, message_thread_id=thread_id)
