# Mini Apps — Bot Side

## Contents

- [Two entry points for Mini Apps](#two-entry-points-for-mini-apps)
- [answerWebAppQuery](#answerwebappquery)
- [setChatMenuButton](#setchatmenubutton)
- [web_app_data field](#web-app-data-field)
- [initData HMAC validation](#initdata-hmac-validation)

Bot-side support for Telegram Mini Apps (Web Apps). Covers `answerWebAppQuery`, `setChatMenuButton`, `web_app_data` field, `initData` HMAC validation, fullscreen mode (client-only), and direct-link Mini Apps.

For client-side JS SDK usage, see the `telegram-webapp` skill. This file is Python-side only.

## Two entry points for Mini Apps

**1. Inline-keyboard `web_app` button** → Mini App → user fills form → client calls `Telegram.WebApp.sendData(data)` is **NOT supported here**. Instead, client calls `answerWebAppQuery` flow:
   - Mini App picks a result (InlineQueryResult) and posts it to the current chat on behalf of the bot.
   - Used for sharing content the Mini App generates.

**2. Reply-keyboard `web_app` button** → Mini App → user interacts → `Telegram.WebApp.sendData("...")` → bot receives `Message.web_app_data: WebAppData{data, button_text}`.
   - Only in private chats with the bot.
   - `data` is a string (the Mini App serializes whatever it wants).

**3. Menu button (setChatMenuButton)** → Mini App opens from a permanent menu slot.

**4. Main Mini App (`t.me/<bot>?startapp=<payload>`)** → direct link opens the bot's primary Mini App. Configured via @BotFather.

**5. Server-side backend calls from the Mini App JS** → custom HTTP endpoints with `initData` HMAC validation. This is the most common pattern for rich Mini Apps — the button launches the app, the app talks to YOUR backend via `fetch()`, and `initData` lets your backend verify the request came from a valid Telegram client.

## answerWebAppQuery

```
answerWebAppQuery(
    web_app_query_id: str,
    result: InlineQueryResult,
) -> SentWebAppMessage{inline_message_id: str}
```

Used when a Mini App (launched from an inline-keyboard `web_app` button) produces content to post. The Mini App JS sends the result to your bot (via your own HTTP endpoint), your bot then calls `answerWebAppQuery` with the prepared inline result.

```python
from aiogram.types import InlineQueryResultArticle, InputTextMessageContent

async def on_mini_app_result(bot: Bot, query_id: str, text: str) -> None:
    result = InlineQueryResultArticle(
        id="1",
        title="Shared text",
        input_message_content=InputTextMessageContent(message_text=text),
    )
    await bot.answer_web_app_query(web_app_query_id=query_id, result=result)
```

## setChatMenuButton

Sets the menu button (the ☰ icon) in a chat.

```python
from aiogram.types import MenuButtonWebApp, WebAppInfo, MenuButtonDefault, MenuButtonCommands

# WebApp button — launches Mini App
await bot.set_chat_menu_button(
    chat_id=chat_id,
    menu_button=MenuButtonWebApp(
        text="Open App",
        web_app=WebAppInfo(url="https://example.com/app"),
    ),
)

# Reset to default (shows command list)
await bot.set_chat_menu_button(chat_id=chat_id, menu_button=MenuButtonDefault())

# Explicitly show command list
await bot.set_chat_menu_button(chat_id=chat_id, menu_button=MenuButtonCommands())
```

- Omit `chat_id` to set the default for all private chats.
- `web_app.url` can be a `t.me/<bot>?startapp=<payload>` link since Bot API 7.6.

## web_app_data field

Sent when a reply-keyboard `web_app` button's Mini App calls `Telegram.WebApp.sendData("...")`.

```python
@router.message(F.web_app_data)
async def on_web_app_data(message: Message) -> None:
    data = message.web_app_data.data         # str — whatever the Mini App sent
    button_text = message.web_app_data.button_text  # str — the button's text
    # Parse `data` however you serialized it client-side (JSON is typical)
```

Only works for reply-keyboard `web_app` buttons in private chats. Inline-keyboard `web_app` buttons use the `answerWebAppQuery` flow instead.

## initData HMAC validation

Whenever the Mini App calls your HTTP backend, it sends `Telegram.WebApp.initData` (URL-encoded query string) — typically in an `Authorization` header or request body. Your backend MUST verify the signature AND the freshness.

### Algorithm

1. Parse query string into `(key, value)` pairs.
2. Remove `hash` entry.
3. Sort remaining entries by key alphabetically.
4. Build `data_check_string` = `"\n".join(f"{k}={v}" for k, v in sorted_entries)`.
5. `secret_key = HMAC_SHA256(key=b"WebAppData", msg=bot_token.encode())`.
6. `computed_hash = HMAC_SHA256(key=secret_key.digest(), msg=data_check_string.encode()).hexdigest()`.
7. `hmac.compare_digest(computed_hash, received_hash)` (constant-time).
8. **Check `auth_date`** — must be less than 300 seconds old.

### aiogram built-in

```python
from aiogram.utils.web_app import check_webapp_signature, safe_parse_webapp_init_data

# Just verify signature:
ok = check_webapp_signature(token, init_data_string)

# Verify and parse:
try:
    parsed = safe_parse_webapp_init_data(token, init_data_string)
    # parsed.user: WebAppUser | None
    # parsed.chat: WebAppChat | None
    # parsed.auth_date: datetime
    # parsed.hash: str
    # parsed.query_id: str | None     # for inline-mode Mini Apps
    # parsed.start_param: str | None
    # parsed.chat_type: str | None
    # parsed.chat_instance: str | None
    # parsed.can_send_after: int | None
except ValueError:
    # bad signature
    raise
```

### Critical — auth_date check

aiogram does **not** check `auth_date` expiration in `safe_parse_webapp_init_data`. You must do it yourself:

```python
from datetime import datetime, timedelta, UTC

def validate_init_data(token: str, init_data: str) -> WebAppInitData:
    parsed = safe_parse_webapp_init_data(token, init_data)
    if datetime.now(UTC) - parsed.auth_date > timedelta(seconds=300):
        raise ValueError("init_data expired")
    return parsed
```

Without this, an attacker who captures a valid `initData` once can replay it forever.

### FastAPI dependency pattern

```python
from fastapi import Depends, HTTPException, Header
from aiogram.utils.web_app import safe_parse_webapp_init_data

def get_telegram_user(authorization: str = Header(...)) -> WebAppUser:
    # Expect header: "tma <initData>"
    if not authorization.startswith("tma "):
        raise HTTPException(401)
    init_data = authorization.removeprefix("tma ")
    try:
        parsed = safe_parse_webapp_init_data(BOT_TOKEN, init_data)
    except ValueError:
        raise HTTPException(401)
    if datetime.now(UTC) - parsed.auth_date > timedelta(seconds=300):
        raise HTTPException(401, detail="expired")
    if parsed.user is None:
        raise HTTPException(401, detail="no user")
    return parsed.user

@router.post("/api/webapp/do-thing")
async def endpoint(user: WebAppUser = Depends(get_telegram_user)):
    # user.id, user.first_name, user.language_code, ...
    ...
```

### Ed25519 signature (Bot API 9.0+)

A `signature` field was added in Bot API 9.0 — Ed25519 signed by Telegram's published public key. Lets third-party verifiers validate initData without holding the bot token. Useful if your backend service shouldn't see the token.

Public key: published at `core.telegram.org/api/obtaining_api_id` (rotating). Verification algorithm uses the same data_check_string input.

For most bots, HMAC (via the bot token) is simpler and what aiogram supports out of the box. Add Ed25519 only if you have a specific token-isolation requirement.
