# Forum Topics

## Contents

- [1. Supergroup forum topics](#1-supergroup-forum-topics)
- [2. Channel Direct Messages Topics (Bot API 9.2, aiogram 3.22+)](#2-channel-direct-messages-topics-bot-api-92-aiogram-322)
- [3. Private Chat Topics with a bot (Bot API 9.3 → 9.4, aiogram 3.24/3.25+)](#3-private-chat-topics-with-a-bot-bot-api-93-94-aiogram-324325)
- [Topic undeletability — UI implications](#topic-undeletability-ui-implications)
- [Error handling specific to topics](#error-handling-specific-to-topics)
- [Version gates](#version-gates)

Three distinct kinds of topics in Telegram:

1. **Supergroup forum topics** — the classic "forums" feature. Bot API 6.3+.
2. **Channel Direct Messages topics** — topics inside a channel's DM chat. Bot API 9.2+.
3. **Private chat topics with a bot** — topics in a 1:1 DM between the user and the bot. Bot API 9.3 (framework) → 9.4 (creation methods).

## 1. Supergroup forum topics

Bot must be admin with `can_manage_topics` right. Supergroup must have `is_forum=True`.

### Methods

- `createForumTopic(chat_id, name, icon_color?, icon_custom_emoji_id?) -> ForumTopic`
  - `name`: 1–128 chars.
  - `icon_color`: one of the six allowed colors (integer RGB). Allowed values:
    - `7322096` blue
    - `16766590` yellow
    - `13338331` purple
    - `9367192` green
    - `16749490` pink
    - `16478047` red
  - `icon_custom_emoji_id`: optional custom emoji (use `getForumTopicIconStickers()` for eligible IDs).
  - Returns `ForumTopic{message_thread_id, name, icon_color, icon_custom_emoji_id}`.

- `editForumTopic(chat_id, message_thread_id, name?, icon_custom_emoji_id?) -> True`
  - Omit `name` to keep current name.
  - **Gotcha**: empty string `""` for `icon_custom_emoji_id` REMOVES the icon; omit the field to keep it.

- `closeForumTopic(chat_id, message_thread_id) -> True`
- `reopenForumTopic(chat_id, message_thread_id) -> True`
- `deleteForumTopic(chat_id, message_thread_id) -> True` — **irreversible**, deletes the topic AND all its messages.
- `unpinAllForumTopicMessages(chat_id, message_thread_id) -> True` — requires `can_pin_messages`.
- `getForumTopicIconStickers() -> Array of Sticker` — no params; returns stickers usable as topic icons.

### General topic (always present — NO addressable thread id; omit `message_thread_id`)

The General topic is the chat's default thread, but it has **no usable
`message_thread_id`**. To post into General you **OMIT `message_thread_id`
entirely** (send with `None`) — passing `message_thread_id=1` (a common myth)
returns `400 Bad Request: message thread not found` (verified live + Bot API
docs 2026-07-09; python-telegram-bot #4739 closed *invalid*). Incoming messages
from General likewise arrive with **`Message.message_thread_id = None`** (never
`1`), so detect "is this General" by `message_thread_id is None`, never `== 1`.

It has its own management methods — each takes **`chat_id` ONLY, no thread id**
(that is *why* these separate methods exist — General is not addressable via the
regular `editForumTopic`/`closeForumTopic` which require `message_thread_id`):

- `editGeneralForumTopic(chat_id, name)` — rename.
- `closeGeneralForumTopic(chat_id)` — close (new posts blocked).
- `reopenGeneralForumTopic(chat_id)` — also auto-unhides if hidden.
- `hideGeneralForumTopic(chat_id)` — also auto-closes if open.
- `unhideGeneralForumTopic(chat_id)` — unhide.
- `unpinAllGeneralForumTopicMessages(chat_id)` — unpin all.

### Routing messages to a topic

All send methods accept an OPTIONAL `message_thread_id: Integer`:

```python
await bot.send_message(chat_id, "hi", message_thread_id=topic.message_thread_id)
await bot.send_photo(chat_id, photo, message_thread_id=topic.message_thread_id)
# ... send_video, send_audio, send_document, send_media_group, send_invoice, etc.
# General topic: OMIT the argument entirely (=None) — never pass 1.
await bot.send_message(chat_id, "hi")  # lands in General
```

Incoming updates: `Message.message_thread_id: int | None` and `Message.is_topic_message: bool`.
For General, `message_thread_id is None` and `is_topic_message is False`.

For routing replies to the same topic a user posted in:
```python
@router.message(F.is_topic_message)
async def reply_in_topic(message: Message) -> None:
    await message.answer("got it", message_thread_id=message.message_thread_id)
```

`message.answer(...)` in aiogram preserves `message_thread_id` automatically since 3.12.

### FSM isolation per topic

Use `FSMStrategy.USER_IN_TOPIC` to key FSM state by `(chat_id, user_id, thread_id)`:

```python
from aiogram.fsm.strategy import FSMStrategy

dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
```

Without this, multiple concurrent topic flows by the same user in the same group share state — a bug.

### Service messages

Fields on `Message` (nullable):
- `forum_topic_created: ForumTopicCreated` — `{name, icon_color, icon_custom_emoji_id}`. **Undeletable** — plan UI around it.
- `forum_topic_edited: ForumTopicEdited` — `{name, icon_custom_emoji_id}`.
- `forum_topic_closed: ForumTopicClosed` — empty object, fires on close.
- `forum_topic_reopened: ForumTopicReopened` — empty object.
- `general_forum_topic_hidden: GeneralForumTopicHidden`.
- `general_forum_topic_unhidden: GeneralForumTopicUnhidden`.

## 2. Channel Direct Messages Topics (Bot API 9.2, aiogram 3.22+)

**Not 1:1 private chats with a bot.** These are the "Direct Messages to Channel" chats — a channel enables DM mode, users message the channel publicly, the channel owner/admins reply.

Key fields:
- `Chat.is_direct_messages: bool` — identifies such chats.
- `Chat.parent_chat: Chat` — the channel this DM chat belongs to.
- `DirectMessagesTopic` type — a topic within a DM chat.
- `direct_messages_topic_id: int` — parameter on 9 send methods.
- `can_manage_direct_messages` admin right.
- Service: `DirectMessagePriceChanged` (9.1+) — price in Stars changed.

If you're not building a channel-reply bot, skip this — it's only relevant to bots that run on channels with DMs enabled.

## 3. Private Chat Topics with a bot (Bot API 9.3 → 9.4, aiogram 3.24/3.25+)

**This is the "topics in DMs with your bot" feature.** A user can enable topic mode for your bot via BotFather; your bot then gets its own thread sidebar in the user's DM with it.

### User opt-in

`User.has_topics_enabled: bool` — tells you if the user has topic mode enabled for YOUR bot. Without this, attempting to create a topic in the user's DM fails.

The user configures this via the BotFather Mini App (your bot's settings). You can't force-enable it. Typical UX: prompt the user to enable topics, then proceed.

### What works in 9.3

- `message_thread_id` and `is_topic_message` on private-chat `Message` objects.
- 15+ send methods accept `message_thread_id` in private chats.
- Management methods (`editForumTopic`, `deleteForumTopic`, `unpinAllForumTopicMessages`) support `message_thread_id` in private chats.

### What arrived in 9.4

- `createForumTopic` and `deleteForumTopic` **fully support private chats**. Bots can now create AND delete topics inside their DMs with users.
- Per-bot topic mode can be controlled via BotFather's Mini App — you (the bot owner) can restrict user topic creation/deletion.

### Permissions model

**No admin rights needed in private chats.** The bot controls its own topics in its DM with each user.

### Example — create a support-ticket topic in a user's DM

```python
from aiogram import Bot

async def open_ticket(bot: Bot, user_id: int, subject: str) -> int:
    # 1. Check user has opted into topic mode for this bot
    user_chat = await bot.get_chat(user_id)  # ChatFullInfo
    if not getattr(user_chat, "has_topics_enabled", False):
        await bot.send_message(
            user_id,
            "To use ticketed support, enable topics for this bot in settings.",
        )
        raise RuntimeError("user has not enabled topics for this bot")

    # 2. Create the topic
    topic = await bot.create_forum_topic(
        chat_id=user_id,
        name=f"Ticket: {subject}",
        icon_color=13338331,  # purple
    )

    # 3. Post initial message into the topic
    await bot.send_message(
        chat_id=user_id,
        text=f"Opened ticket: {subject}",
        message_thread_id=topic.message_thread_id,
    )

    return topic.message_thread_id
```

### Handling incoming messages in topics

```python
@router.message(F.chat.type == "private", F.is_topic_message)
async def on_topic_message(message: Message) -> None:
    ticket_id = message.message_thread_id
    # route to the correct ticket handler
    ...
```

### Close / reopen / delete

```python
await bot.close_forum_topic(chat_id=user_id, message_thread_id=topic_id)
await bot.reopen_forum_topic(chat_id=user_id, message_thread_id=topic_id)
await bot.delete_forum_topic(chat_id=user_id, message_thread_id=topic_id)  # deletes topic + all messages
```

## Topic undeletability — UI implications

`forum_topic_created` (and `channel_chat_created`, `group_chat_created`, `supergroup_chat_created`) service messages are **permanent** — the bot cannot delete them with `deleteMessage`, and neither can any admin. Plan your UX around this:

- Don't rely on deleting the `forum_topic_created` marker.
- Consider posting your own introductory message right after topic creation, which IS deletable.

## Error handling specific to topics

| Error string (in `TelegramBadRequest`) | Meaning | Action |
|---|---|---|
| `MESSAGE_THREAD_INVALID` / `THREAD_NOT_FOUND` | Topic deleted or wrong ID | Retry without `message_thread_id`, or mark topic dead |
| `TOPIC_CLOSED` | Topic closed | Reopen (if bot has rights) or drop the message |
| `TOPIC_DELETED` | Topic deleted permanently | Mark dead in DB |
| `not enough rights to manage topics` | Missing `can_manage_topics` | Instruct group admin to grant it |

## Version gates

```python
from aiogram import __api_version__

if tuple(map(int, __api_version__.split("."))) < (9, 4):
    # createForumTopic in private chats NOT supported
    raise RuntimeError("aiogram too old for private-chat topics creation")
```

For anything before Bot API 9.3, private chat topics don't exist. For 9.3 you can send/edit/delete in a topic if created via the client, but cannot create/delete programmatically until 9.4.
