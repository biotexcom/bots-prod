# Deep Linking

## Contents

- [Formats](#formats)
- [Payload rules](#payload-rules)
- [Programmatic link generation](#programmatic-link-generation)
- [Sharing links](#sharing-links)
- [Mode parameter for Mini Apps](#mode-parameter-for-mini-apps)
- [has_main_web_app](#has-main-web-app)
- [Referral attribution — pattern](#referral-attribution-pattern)
- [Gotchas](#gotchas)

`t.me` URLs that launch into your bot with a specific action. Used for referral tracking, shareable invites, Mini App deep links, and add-to-group flows.

## Formats

### Start in private chat

```
https://t.me/<bot_username>?start=<payload>
```

User taps the link → Telegram opens the chat with your bot → shows Start button → user presses → bot receives `/start <payload>` as a `message` update.

### Add to group with start

```
https://t.me/<bot_username>?startgroup=<payload>
```

User taps → chat picker → pick a group → bot added → bot receives `/start <payload>` in that group (if bot has `can_receive_commands` right).

### Add to group with admin rights request

```
https://t.me/<bot_username>?startgroup=<payload>&admin=post_messages,edit_messages,delete_messages
```

`admin` is comma-separated list of requested admin rights. User sees a permission dialog.

Allowed admin right names (mapping to `ChatAdministratorRights` fields):
- `change_info`
- `post_messages` (channels only)
- `edit_messages` (channels only)
- `delete_messages`
- `restrict_members`
- `invite_users`
- `pin_messages`
- `promote_members`
- `manage_video_chats`
- `manage_chat`
- `manage_topics` (supergroups with forum)
- `can_post_stories`, `can_edit_stories`, `can_delete_stories` (for channel bots)

### Direct-link Mini App

```
https://t.me/<bot_username>?startapp=<payload>
https://t.me/<bot_username>?startapp=<payload>&mode=compact
https://t.me/<bot_username>?startapp=<payload>&mode=fullscreen      (8.0+)
```

Opens the bot's Main Mini App (configured via @BotFather). `payload` appears in `initData.start_param`.

### Named Mini App slot

```
https://t.me/<bot_username>/<short_name>?startapp=<payload>
```

Opens a specific Mini App configured under `/newapp` in @BotFather, with the named `short_name`.

### Add bot to channel

```
https://t.me/<bot_username>?startchannel=true&admin=...
```

Less common but works for channel-specialized bots.

## Payload rules

- **Max 64 characters** after URL encoding.
- Allowed chars: `A-Z`, `a-z`, `0-9`, `_`, `-`.
- No spaces, dots, slashes, special chars.
- Recommended encoding: **base64url without padding** for binary/complex data.

### Encoding helpers

```python
import base64

def encode_payload(data: bytes) -> str:
    """Base64url encode without padding. Fits more data into 64 chars."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

def decode_payload(encoded: str) -> bytes:
    """Decode base64url, adding back padding as needed."""
    pad = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + pad)
```

64 base64url chars encode 48 raw bytes. Plenty for a UUID + a few flags. For larger payloads, store server-side and pass only a reference.

### Ref tracking example

```python
def make_ref_link(bot_username: str, referrer_id: int) -> str:
    payload = encode_payload(str(referrer_id).encode())
    return f"https://t.me/{bot_username}?start={payload}"

# In /start handler:
@router.message(CommandStart(deep_link=True, deep_link_encoded=True))
async def on_start_deep(message: Message, command: CommandObject) -> None:
    try:
        referrer_id = int(command.args)  # CommandStart auto-decodes with deep_link_encoded
        await record_referral(new_user=message.from_user.id, referrer=referrer_id)
    except (ValueError, TypeError):
        pass  # invalid payload — treat as plain /start
    await message.answer("Welcome!")
```

### aiogram CommandStart(deep_link=True)

```python
from aiogram.filters import CommandStart, CommandObject

# Accepts /start and /start <anything>
@router.message(CommandStart(deep_link=True))
async def on_start(message: Message, command: CommandObject) -> None:
    payload = command.args   # None if no payload, else the raw string

# With encoded payload (base64url decoded automatically):
@router.message(CommandStart(deep_link=True, deep_link_encoded=True))
async def on_start_encoded(message: Message, command: CommandObject) -> None:
    decoded = command.args   # None if missing, else decoded string (raises on bad base64)
```

**3.27 change**: `CommandStart(deep_link=False)` now properly REJECTS `/start <payload>` — previously it accepted silently. If you rely on the old behavior, pass `deep_link=True` explicitly.

### Reject invalid payloads cleanly

```python
@router.message(CommandStart(deep_link=True))
async def on_start(message: Message, command: CommandObject) -> None:
    if command.args:
        try:
            handle_payload(command.args)
        except ValueError:
            # Log the bad payload and treat as plain /start — don't leak error to user
            log.warning("bad_start_payload", payload=command.args[:50])
```

## Programmatic link generation

aiogram helper (`aiogram.utils.deep_linking`):

```python
from aiogram.utils.deep_linking import create_start_link, create_startgroup_link, create_startapp_link

# /start:
link = await create_start_link(bot, payload="ref_42")
# → https://t.me/<bot_username>?start=ref_42

# Base64url-encoded payload:
link = await create_start_link(bot, payload="ref_42", encode=True)

# /startgroup:
link = await create_startgroup_link(bot, payload="invite_xyz")

# /startapp (Mini App direct link, aiogram 3.19+):
link = await create_startapp_link(bot, payload="from_ad_123")
```

These fetch the bot username via `get_me()` if not cached. Cache your bot's username at startup to avoid repeated API calls.

## Sharing links

- **From inline button** (opens deep link in another chat):
  ```python
  kb.button(
      text="Invite a friend",
      switch_inline_query=f"Try this bot: https://t.me/{bot_username}?start={payload}",
  )
  ```
- **QR code**: render the URL as a QR image, send as photo.
- **URL button** (opens directly):
  ```python
  kb.button(text="Open site", url=f"https://t.me/{bot_username}?start={payload}")
  ```

## Mode parameter for Mini Apps

`?startapp=<payload>&mode=<mode>` where `<mode>` is:
- `compact` — default, Mini App opens in compact window.
- `fullscreen` — full screen (Bot API 8.0+, supported client versions only).

## has_main_web_app

`User.has_main_web_app: bool` (7.8+) on bot `User` objects tells you if a bot has a Main Mini App configured via @BotFather. Use to conditionally show `?startapp=` links.

## Referral attribution — pattern

```python
# On generating a link for user to share:
async def make_invite_link(bot: Bot, inviter_id: int) -> str:
    payload = encode_payload(str(inviter_id).encode())
    me = await bot.get_me()   # cache this at startup
    return f"https://t.me/{me.username}?start={payload}"

# On /start with payload:
@router.message(CommandStart(deep_link=True, deep_link_encoded=True))
async def on_start(message: Message, command: CommandObject) -> None:
    if command.args:
        try:
            inviter_id = int(command.args)
        except ValueError:
            inviter_id = None

        if inviter_id and inviter_id != message.from_user.id:
            await record_referral(
                new_user_id=message.from_user.id,
                inviter_id=inviter_id,
            )

    await message.answer("Welcome!")
```

## Gotchas

- **Payload limit is 64 chars, AFTER URL encoding.** If you put `?start=hello world`, the space becomes `%20` and counts as 3 chars.
- **Forward users don't get the payload.** If User A shares the deep link in a chat as a forward, the link works; but forwarded /start MESSAGES don't carry the payload (the user has to tap the link fresh).
- **Only `/start`** triggers on deep link. `startgroup` produces `/start` in the group, `startapp` doesn't produce a message at all (it opens the Mini App directly, payload in initData).
- **User must not already be in the chat** for `startgroup` to do anything useful — if they are, the link just opens the chat.
- **Invalid payload chars** (e.g. uppercase after encoding) get rejected by Telegram — test your encoding.
- **`CommandStart(deep_link_encoded=True)` raises `ValueError`** on malformed base64 — wrap in try/except.
