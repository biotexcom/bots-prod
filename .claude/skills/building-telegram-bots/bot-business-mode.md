# Business Mode

## Contents

- [Concept](#concept)
- [BusinessConnection](#businessconnection)
- [BusinessBotRights (9.0+)](#businessbotrights-90)
- [Updates in Business Mode](#updates-in-business-mode)
- [Acting on behalf of the user](#acting-on-behalf-of-the-user)
- [Business account management (Bot API 9.0+)](#business-account-management-bot-api-90)
- [Registration](#registration)
- [Storing connections](#storing-connections)
- [FSM isolation for business messages](#fsm-isolation-for-business-messages)
- [Gotchas](#gotchas)
- [Version requirements](#version-requirements)

Bots acting on behalf of Telegram Premium users with Business Accounts. Introduced Bot API 7.2 (March 2024), expanded through 9.0 (April 2025).

## Concept

A Premium user with a Business Account connects a bot via @BotFather or Business Account settings. The bot then receives the user's incoming messages and can reply, edit, delete on the user's behalf. In 9.0+, the bot can also manage the user's account (name, bio, profile photo, gift balance, stories).

Use cases: auto-replies, customer support automation, AI-augmented DMs.

## BusinessConnection

When a user connects your bot to their Business Account, your bot receives a `business_connection` update:

```python
@router.business_connection()
async def on_connection(event: BusinessConnection) -> None:
    # event.id                   — str, unique per-connection ID (pass to all methods)
    # event.user                 — User, the Business Account owner
    # event.user_chat_id         — int, chat_id of the bot's conversation with the user
    # event.date                 — int, Unix timestamp of connection
    # event.rights               — BusinessBotRights (9.0+; replaces the single can_reply field)
    # event.is_enabled           — bool; False when the user temporarily disables the bot
    ...
```

Store `event.id` keyed by `user_chat_id` — you'll need it on every business action.

## BusinessBotRights (9.0+)

Fine-grained permissions. Boolean flags:

- `can_reply` — send messages on behalf of the user
- `can_read_messages` — read incoming messages
- `can_delete_sent_messages` — delete messages the bot sent
- `can_delete_all_messages` — delete any messages in the user's chats
- `can_edit_name`, `can_edit_bio`, `can_edit_profile_photo`, `can_edit_username` — profile edits
- `can_change_gift_settings` — toggle who can gift the user
- `can_view_gifts_and_stars` — read gift/star balance
- `can_convert_gifts_to_stars` — convert gifts to stars
- `can_transfer_and_upgrade_gifts` — manage gifts
- `can_transfer_stars` — transfer star balance
- `can_manage_stories` — post/edit/delete stories

The user picks which rights to grant when connecting the bot. `event.rights.can_reply` is the bare minimum for replying.

## Updates in Business Mode

Opt-in via `allowed_updates`:

| Update | Handler |
|---|---|
| `business_connection` | `@router.business_connection()` — new connection, update, disconnect |
| `business_message` | `@router.business_message()` — incoming message to Business user |
| `edited_business_message` | `@router.edited_business_message()` — message edited |
| `deleted_business_messages` | `@router.deleted_business_messages()` — user deleted messages |

### Incoming business_message

```python
@router.business_message()
async def on_biz_message(message: Message) -> None:
    # message.business_connection_id — the connection this message belongs to
    # message.chat                    — the chat the user was having
    # message.from_user               — the other party (user talking to your user)
    # message.text / .photo / ...     — the content
    ...
```

### Deleted messages

```python
@router.deleted_business_messages()
async def on_deleted(event: BusinessMessagesDeleted) -> None:
    # event.business_connection_id, event.chat, event.message_ids: list[int]
    ...
```

## Acting on behalf of the user

Every send/edit/delete method accepts `business_connection_id`. When set, the action appears as if the user did it themselves.

```python
# Reply as the user:
await bot.send_message(
    chat_id=message.chat.id,
    text="Got it, thanks!",
    business_connection_id=message.business_connection_id,
)

# Edit a business message:
await bot.edit_message_text(
    chat_id=..., message_id=...,
    text="corrected text",
    business_connection_id=connection_id,
)

# Delete:
await bot.delete_message(
    chat_id=..., message_id=...,
    business_connection_id=connection_id,
)
```

Methods with `business_connection_id` parameter:
- All `send*` methods (Bot API 7.2+).
- All `edit*` methods (7.5+).
- `pinChatMessage` / `unpinChatMessage` (7.8+).
- `readBusinessMessage` (9.0+) — mark as read.
- `deleteBusinessMessages` (9.0+).

## Business account management (Bot API 9.0+)

`getBusinessConnection(business_connection_id)` — fetch connection details.

Profile edits:
- `setBusinessAccountName(business_connection_id, first_name, last_name)`
- `setBusinessAccountUsername(business_connection_id, username)`
- `setBusinessAccountBio(business_connection_id, bio)`
- `setBusinessAccountProfilePhoto(business_connection_id, photo: InputProfilePhoto, is_public)`
- `removeBusinessAccountProfilePhoto(business_connection_id, is_public)`
- `setBusinessAccountGiftSettings(business_connection_id, show_gift_button, accepted_gift_types)`

Stars:
- `getBusinessAccountStarBalance(business_connection_id) -> StarAmount`
- `transferBusinessAccountStars(business_connection_id, star_count)`

Gifts:
- `getBusinessAccountGifts(business_connection_id, ...) -> OwnedGifts`
- `convertGiftToStars(business_connection_id, owned_gift_id)`
- `upgradeGift(business_connection_id, owned_gift_id, keep_original_details, star_count)`
- `transferGift(business_connection_id, owned_gift_id, new_owner_chat_id, star_count)`

Stories (9.0+):
- `postStory(business_connection_id, content: InputStoryContent, active_period, ...)`
- `editStory(business_connection_id, story_id, content, ...)`
- `deleteStory(business_connection_id, story_id)`
- `repostStory(business_connection_id, story_id)` (9.3+)

## Registration

Enable business updates by listing them in `allowed_updates`:

```python
await bot.set_webhook(
    url=...,
    secret_token=...,
    allowed_updates=[
        "business_connection",
        "business_message",
        "edited_business_message",
        "deleted_business_messages",
        # ... plus your regular updates
    ],
)
```

`dp.resolve_used_update_types()` auto-includes these if you register handlers for them.

## Storing connections

Typical pattern: DB table keyed by `user_chat_id`:

```python
CREATE TABLE business_connections (
    user_chat_id BIGINT PRIMARY KEY,
    connection_id TEXT NOT NULL,
    user_id BIGINT NOT NULL,
    is_enabled BOOLEAN NOT NULL,
    can_reply BOOLEAN NOT NULL,
    -- other rights as needed
    connected_at TIMESTAMPTZ NOT NULL,
    UNIQUE (connection_id)
);
```

On `business_connection`:
- `is_enabled=True`, new connection ID → upsert.
- `is_enabled=False` → keep the row but mark disabled (user may re-enable).
- Connection deleted → `is_enabled=False` comes first with deletion signaled separately (spec vague — verify with production).

## FSM isolation for business messages

Set `DefaultKeyBuilder(with_business_connection_id=True)` when using RedisStorage — otherwise state from different Business users collides.

```python
from aiogram.fsm.storage.redis import RedisStorage, DefaultKeyBuilder

storage = RedisStorage.from_url(
    "redis://...",
    key_builder=DefaultKeyBuilder(
        with_bot_id=True,
        with_business_connection_id=True,
    ),
)
```

`StorageKey.business_connection_id` is automatically set when handling business updates (aiogram 3.22+).

## Gotchas

- `business_connection_id` must be passed on every act-as-user call. Forgetting it means the bot sends as itself, not as the user — silently wrong.
- When the user disables the bot (`is_enabled=False`), sends fail with `TelegramBadRequest` or `TelegramForbiddenError`. Check before sending or catch.
- Rights can be reduced without a new `business_connection` update — always check the current `rights` field before attempting an action.
- Cross-chat `ReplyParameters` (replying to a message in a different chat) is **not allowed** in Business Mode.
- `business_connection_id` has its own rate limits from the user's side — flooding can get the user flagged by anti-spam.
- `has_main_web_app` is unrelated to Business Mode — they're orthogonal features.

## Version requirements

| Feature | Bot API | aiogram |
|---|---|---|
| Business Mode framework, `can_reply`, `business_connection_id` on send* | 7.2 | 3.5+ |
| Business on edit* methods | 7.5 | 3.8+ |
| Pinning in business chats | 7.8 | 3.11+ |
| BusinessBotRights, account management, stories, gifts, `readBusinessMessage`, `deleteBusinessMessages` | 9.0 | 3.20+ |
| `repostStory` in business | 9.3 | 3.24+ |
