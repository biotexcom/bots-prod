# Command caching, the startup setup pattern and the menu button

## Client caching

Telegram clients cache bot profile info:
- **Name, commands**: propagate within seconds.
- **Descriptions**: ~5 minutes client-side cache (some docs cite up to 24h; in practice ~5 min).
- **Profile photo**: similar to descriptions.

`deleteMyCommands` forces a client refresh for commands.

## Startup setup pattern

Set everything once at bot startup:

```python
from aiogram.types import BotCommand, BotCommandScopeDefault

@dp.startup()
async def setup_bot_profile(bot: Bot) -> None:
    # Commands
    await bot.set_my_commands([
        BotCommand(command="start", description="Begin"),
        BotCommand(command="help", description="Get help"),
    ], scope=BotCommandScopeDefault())

    # Russian translations
    await bot.set_my_commands([
        BotCommand(command="start", description="Начать"),
        BotCommand(command="help", description="Помощь"),
    ], scope=BotCommandScopeDefault(), language_code="ru")

    # Name, description, short description
    await bot.set_my_name("MyBot")
    await bot.set_my_description("I do X. Type /start to begin.")
    await bot.set_my_short_description("Does X")

    await bot.set_my_name("МойБот", language_code="ru")
    await bot.set_my_description("Я делаю X. Нажмите /start.", language_code="ru")
    await bot.set_my_short_description("Делает X", language_code="ru")
```

## Menu button (MenuButton)

Separate from commands — the ☰ icon in the chat input area.

```python
from aiogram.types import MenuButtonWebApp, MenuButtonCommands, MenuButtonDefault, WebAppInfo

# Open a Mini App instead of showing commands:
await bot.set_chat_menu_button(
    chat_id=chat_id,
    menu_button=MenuButtonWebApp(text="Open", web_app=WebAppInfo(url="https://...")),
)

# Show command list explicitly:
await bot.set_chat_menu_button(chat_id=chat_id, menu_button=MenuButtonCommands())

# Default behavior (command list if any, else nothing):
await bot.set_chat_menu_button(chat_id=chat_id, menu_button=MenuButtonDefault())
```

Omit `chat_id` to set the default for all private chats.

## Bot API 9.6 — Managed Bots

`getManagedBotToken(managed_bot_id)` / `replaceManagedBotToken(managed_bot_id, new_token)` — for platforms managing multiple bot tokens. Outside typical use.

## Version requirements

| Method | Bot API | aiogram |
|---|---|---|
| `setMyCommands` / `getMyCommands` / `deleteMyCommands` | 5.3 | 3.0+ |
| `setMyName` / `getMyName` | 6.7 | 3.0+ |
| `setMyDescription` / `getMyDescription` | 6.7 | 3.0+ |
| `setMyShortDescription` / `getMyShortDescription` | 6.7 | 3.0+ |
| `setMyProfilePhoto` / `removeMyProfilePhoto` | 9.4 | 3.25+ |
| `setChatMenuButton` / `getChatMenuButton` | 6.0 | 3.0+ |

## Common issues

- **Commands don't show up** — verify the user's client language matches the `language_code` you set. Default is fallback.
- **Command description is truncated** — client-side truncation varies; keep under 100 chars for safety.
- **Admin-only commands leak to non-admins** — users outside `BotCommandScopeChatAdministrators` see the scope's fallback (default). Don't rely on scope for security — validate in handler.
- **Description cache is sticky** — if you change description and don't see the update, wait 5–10 min or kill the chat to force refresh.
- **Invalid `command` format** — must match `[a-z0-9_]{1,32}`. Uppercase or dashes rejected with `BOT_COMMAND_INVALID`.
