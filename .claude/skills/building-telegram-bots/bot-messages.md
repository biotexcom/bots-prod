# Messages — Edit, Delete, Reactions, Effects, ReplyParameters, Media Groups

## Contents

- [Edit — time limits and methods](#edit-time-limits-and-methods)
- [Delete — time limits and methods](#delete-time-limits-and-methods)
- [Reactions — `setMessageReaction`](#reactions-setmessagereaction)
- [LinkPreviewOptions (Bot API 7.0)](#linkpreviewoptions-bot-api-70)
- [ReplyParameters (Bot API 7.0)](#replyparameters-bot-api-70)
- [Message Effects (Bot API 7.7+)](#message-effects-bot-api-77)

Complete reference for the message lifecycle and metadata features introduced in Bot API 7.0+.

## Edit — time limits and methods

Methods (all take either `{chat_id, message_id}` or `{inline_message_id}` for inline-mode messages; plus `business_connection_id` 7.5+):

- `editMessageText(..., text, parse_mode?, entities?, link_preview_options?, reply_markup?)`
- `editMessageCaption(..., caption, parse_mode?, caption_entities?, reply_markup?, show_caption_above_media? (7.4+))`
- `editMessageMedia(..., media: InputMedia, reply_markup?)` — can add media to a previously text-only message (7.11+)
- `editMessageReplyMarkup(..., reply_markup?)`
- `editMessageLiveLocation(..., latitude, longitude, horizontal_accuracy?, heading?, proximity_alert_radius?, live_period?, reply_markup?)`
- `stopMessageLiveLocation(..., reply_markup?)`

`live_period=0x7FFFFFFF` (7.3+) = indefinite.

### Time limits

- **Bot's own messages, private chats**: no time limit.
- **Bot's own messages, groups**: documented 48h limit; in practice often succeeds beyond that for channel posts.
- **Bot's own messages, channels**: no time limit.
- **Other bots' messages**: CANNOT edit.
- **User messages**: CANNOT edit.
- **Media**: `editMessageCaption` anytime; `editMessageMedia` has stricter constraints on media replacement.

### Common errors

- `TelegramBadRequest: message is not modified` — sending identical text + keyboard. Routine; log at debug, return.
- `TelegramBadRequest: message can't be edited` — too old or not bot's message.
- `TelegramNotFound: message to edit not found` — user deleted it.

## Delete — time limits and methods

- `deleteMessage(chat_id, message_id) -> True` — single delete.
- `deleteMessages(chat_id, message_ids: list[int]) -> True` — 1–100 IDs per call (Bot API 7.0+), all same chat.

### Permission matrix

| Scenario | Can delete? |
|---|---|
| Bot's own message, private chat | Yes, any age |
| Bot's own message, group/channel | Yes, any age (bots can always delete their own messages) |
| Any other message in group, bot admin WITHOUT `can_delete_messages` | No |
| Any message in group/supergroup, bot admin WITH `can_delete_messages` | Yes, within 48h for user messages; no limit for bot messages |
| Any message in channel | Only if bot sent it (own messages), admin rights needed for others |
| Dice message (private chat, bot-sent) | Cannot delete within 24h of sending (Telegram reserves the animation window) |
| Service `forum_topic_created` / `channel_chat_created` / `group_chat_created` / `supergroup_chat_created` | **Never** — undeletable by anyone |
| Service `new_chat_members` / `left_chat_member` | Yes (with `can_delete_messages`) |
| Service `pinned_message` | Yes |

### Rate note

`deleteMessages` counts as ~1 request for rate limits. Channel-side delete throughput is internally capped at ~20/sec server-side.

## Reactions — `setMessageReaction`

```
setMessageReaction(
    chat_id: int | str,
    message_id: int,
    reaction: list[ReactionType] = None,   # empty list = remove all
    is_big: bool = False,                   # large animation overlay; only first reaction
) -> True
```

### Reaction types

- `ReactionTypeEmoji(type="emoji", emoji=str)` — emoji from a curated allow-list (see below).
- `ReactionTypeCustomEmoji(type="custom_emoji", custom_emoji_id=str)` — Premium / channel-curated custom emoji.
- `ReactionTypePaid(type="paid")` — Star reactions. **Bots cannot SET paid reactions** (only users via MTProto). Bots can only observe aggregate counts via `message_reaction_count`.

### Default emoji allow-list

👍 👎 ❤ 🔥 🥰 👏 😁 🤔 🤯 😱 🤬 😢 🎉 🤩 🤮 💩 🙏 👌 🕊 🤡 🥱 🥴 😍 🐳 ❤‍🔥 🌚 🌭 💯 🤣 ⚡ 🍌 🏆 💔 🤨 😐 🍓 🍾 💋 🖕 😈 😴 😭 🤓 👻 👨‍💻 👀 🎃 🙈 😇 😨 🤝 ✍ 🤗 🫡 🎅 🎄 ☃ 💅 🤪 🗿 🆒 💘 🙉 🦄 😘 💊 🙊 😎 👾 🤷‍♂ 🤷 🤷‍♀ 😡

### Updates from reactions

Opt-in via `allowed_updates`. Registered handlers:

```python
@router.message_reaction()
async def on_reaction(event: MessageReactionUpdated) -> None:
    # event.chat, event.message_id, event.user or event.actor_chat
    # event.date
    # event.old_reaction: list[ReactionType]
    # event.new_reaction: list[ReactionType]
    ...

@router.message_reaction_count()
async def on_reaction_count(event: MessageReactionCountUpdated) -> None:
    # event.chat, event.message_id, event.date
    # event.reactions: list[ReactionCount{type, total_count}]
    ...
```

- `message_reaction` — **requires** bot to be admin in groups/supergroups AND `allowed_updates=["message_reaction", ...]` in `set_webhook` / `start_polling`.
- `message_reaction_count` — always for channels; aggregate counts (anonymous).

### is_big

Triggers the large animated emoji overlay that plays once on the screen. Only applies to the first reaction being set (ignored when removing all).

### Setting a reaction

```python
from aiogram.types import ReactionTypeEmoji

await bot.set_message_reaction(
    chat_id=chat_id,
    message_id=message_id,
    reaction=[ReactionTypeEmoji(emoji="🔥")],
    is_big=True,
)

# Remove all reactions:
await bot.set_message_reaction(chat_id=chat_id, message_id=message_id, reaction=[])
```

## LinkPreviewOptions (Bot API 7.0)

```python
from aiogram.types import LinkPreviewOptions

await message.answer(
    "Check https://example.com",
    link_preview_options=LinkPreviewOptions(
        is_disabled=False,
        url=None,                       # override which URL to preview (default: first URL in text)
        prefer_small_media=False,
        prefer_large_media=True,
        show_above_text=False,
    ),
)
```

Fields:
- `is_disabled: bool` — fully disable link preview. Takes precedence over other fields.
- `url: str` — override the URL to preview (otherwise the first URL in the text).
- `prefer_small_media: bool` — prefer small media (if source supports it).
- `prefer_large_media: bool` — prefer large. If `url` isn't explicitly set and auto-detected URL doesn't support size, this is silently ignored.
- `show_above_text: bool` — preview above the text (default: below).

## ReplyParameters (Bot API 7.0)

Replaces legacy `reply_to_message_id` + `allow_sending_without_reply`. Supports quote reply.

```python
from aiogram.types import ReplyParameters

await message.answer(
    "reply to a specific quote",
    reply_parameters=ReplyParameters(
        message_id=123,
        chat_id=None,                   # optional: cross-chat reply. NOT allowed for business accounts.
        allow_sending_without_reply=True,  # only effective for same-chat reply
        quote="specific phrase",         # 0–1024 chars; MUST be an exact substring of the replied message
        quote_parse_mode="HTML",
        quote_entities=None,
        quote_position=0,                # UTF-16 code unit offset of quote start in the replied message
        checklist_task_id=None,          # 9.2+: reply to a specific checklist task
        poll_option_id=None,             # 9.6+: reply to a specific poll option
    ),
)
```

Gotchas:
- `quote` must be an **exact substring** of the message being replied to. Whitespace and case matter.
- `quote_position` is the UTF-16 offset, not code point offset. For ASCII it matches Python's `str.find`; for emoji/CJK it doesn't.
- `chat_id` for cross-chat replies: the replied message must be public (channel post or forward) and the bot must have read access.

## Message Effects (Bot API 7.7+)

`message_effect_id: str` parameter on:
- `sendMessage`
- `sendPhoto`
- `sendVideo`
- `sendAnimation`
- `sendVoice`
- `sendPaidMedia`
- `sendDocument`

**Only works in private chats.** Silently ignored in groups and channels — not raised as an error.

### Known effects

Telegram intentionally doesn't publish the effect ID list — they change. Common observed IDs correspond to: 🔥 🎉 👍 👎 ❤️ 💩 — but the mapping isn't official.

### Pattern for discovering IDs

Users can send messages with effects from their client. The bot receives `Message.effect_id: str | None`. Capture these and reuse:

```python
@router.message(F.effect_id)
async def capture_effect(message: Message) -> None:
    logger.info("observed_effect", effect_id=message.effect_id, sender=message.from_user.id)
    # Store if interesting, echo back to confirm
```

### Sending

```python
await message.answer(
    "🎉 Happy birthday!",
    message_effect_id="5046509860389126442",  # hypothetical — capture real one
)
```
