# Bot Commands and Profile

## Contents

- [setMyCommands](#setmycommands)
- [setMyName](#setmyname)
- [setMyDescription](#setmydescription)
- [setMyShortDescription](#setmyshortdescription)
- [setMyProfilePhoto (Bot API 9.4+, aiogram 3.25+)](#setmyprofilephoto-bot-api-94-aiogram-325)

`setMyCommands`, `setMyName`, `setMyDescription`, `setMyShortDescription`, `setMyProfilePhoto` — how to configure the bot's public identity. All support per-language and per-scope variants.

## setMyCommands

```python
from aiogram.types import BotCommand, BotCommandScopeDefault

await bot.set_my_commands(
    commands=[
        BotCommand(command="start", description="Begin"),
        BotCommand(command="help", description="Get help"),
        BotCommand(command="settings", description="Preferences"),
    ],
    scope=BotCommandScopeDefault(),
    language_code=None,   # empty = default language
)
```

### Limits

- Max **100 commands** per `(scope, language_code)` bucket.
- `BotCommand.command`: 1–32 chars, `[a-z0-9_]` only, no leading `/`.
- `BotCommand.description`: 1–256 chars.

### Scopes

From most specific to least:

```python
from aiogram.types import (
    BotCommandScopeDefault,
    BotCommandScopeAllPrivateChats,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllChatAdministrators,
    BotCommandScopeChat,
    BotCommandScopeChatAdministrators,
    BotCommandScopeChatMember,
)
```

**Resolution order** (first match wins):

1. `BotCommandScopeChatMember` — specific user in specific chat
2. `BotCommandScopeChatAdministrators` — admins of specific chat
3. `BotCommandScopeChat` — everyone in specific chat
4. `BotCommandScopeAllChatAdministrators` — all chat admins globally
5. `BotCommandScopeAllGroupChats` or `BotCommandScopeAllPrivateChats`
6. `BotCommandScopeDefault`

For each scope, the language-specific override (matching user's `language_code`) beats the default language. Telegram uses the user's client language or account preference.

### Per-language commands

```python
# Default:
await bot.set_my_commands([
    BotCommand(command="start", description="Start"),
], scope=BotCommandScopeDefault())

# Russian override:
await bot.set_my_commands([
    BotCommand(command="start", description="Начать"),
], scope=BotCommandScopeDefault(), language_code="ru")

# Uzbek override:
await bot.set_my_commands([
    BotCommand(command="start", description="Boshlash"),
], scope=BotCommandScopeDefault(), language_code="uz")
```

Supported codes: IETF / ISO 639-1 two-letter codes. Examples: `en`, `ru`, `uz`, `es`, `de`, `fr`, `pt`, `pt_BR` (regional, less common).

### Per-chat commands (privileged users)

Show an admin-only `/broadcast` in a specific group:

```python
await bot.set_my_commands(
    commands=[
        BotCommand(command="broadcast", description="Post announcement"),
        BotCommand(command="ban", description="Ban user"),
    ],
    scope=BotCommandScopeChatAdministrators(chat_id=group_chat_id),
)
```

### Deleting commands

```python
await bot.delete_my_commands(
    scope=BotCommandScopeDefault(),
    language_code="ru",
)
```

Falls back to the less-specific scope's commands.

### Reading commands

```python
commands = await bot.get_my_commands(
    scope=BotCommandScopeDefault(),
    language_code=None,
)
```

## setMyName

```python
await bot.set_my_name(name="MyBot", language_code=None)   # 0–64 chars
```

Per-language variants same as commands. Empty `name=""` with `language_code="ru"` removes the Russian override.

```python
name = await bot.get_my_name(language_code="ru")
# name.name: str
```

## setMyDescription

Shown on the bot's empty-chat splash screen (before user sends anything).

```python
await bot.set_my_description(
    description="I help with X and Y.\nType /start to begin.",
    language_code=None,
)
# 0–512 chars
```

Per-language supported.

```python
desc = await bot.get_my_description(language_code="ru")
# desc.description: str
```

## setMyShortDescription

Shown in the bot's profile (under the bot name and @username).

```python
await bot.set_my_short_description(
    short_description="X helper",
    language_code=None,
)
# 0–120 chars
```

## setMyProfilePhoto (Bot API 9.4+, aiogram 3.25+)

```python
from aiogram.types import InputProfilePhoto

await bot.set_my_profile_photo(photo=InputProfilePhoto(photo=FSInputFile("bot_avatar.jpg")))
```

`removeMyProfilePhoto()` removes it.
