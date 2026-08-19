# Direct-link Mini Apps, the 8.0+ surfaces and version requirements

## Contents

- [Direct-link Mini Apps (`startapp`)](#direct-link-mini-apps-startapp)
- [Fullscreen / Home Screen / Biometrics (8.0+)](#fullscreen-home-screen-biometrics-80)
- [Prepared messages (8.0+) / Prepared keyboard buttons (9.6+)](#prepared-messages-80-prepared-keyboard-buttons-96)
- [Mini App button in messages](#mini-app-button-in-messages)
- [Common errors](#common-errors)
- [Version requirements](#version-requirements)

## Direct-link Mini Apps (`startapp`)

Configure a "Main Mini App" via @BotFather for your bot. Users can then open:

```
https://t.me/<bot_username>?startapp=<payload>
https://t.me/<bot_username>?startapp=<payload>&mode=compact
https://t.me/<bot_username>?startapp=<payload>&mode=fullscreen      (8.0+)
https://t.me/<bot_username>/<short_name>?startapp=<payload>         (named Mini App slot)
```

- `<payload>` shows up in `initData.start_param`.
- Max 64 chars. Use base64url for binary payloads.
- `mode=fullscreen` requires Bot API 8.0+ and client support.

`User.has_main_web_app: bool` (7.8+) tells you if a bot has a Main Mini App configured.

### Generating start links from the bot

```python
def make_mini_app_link(bot_username: str, payload: str, fullscreen: bool = False) -> str:
    base = f"https://t.me/{bot_username}?startapp={payload}"
    if fullscreen:
        base += "&mode=fullscreen"
    return base
```

Payload encoding for safety:

```python
import base64

def encode_payload(data: bytes) -> str:
    encoded = base64.urlsafe_b64encode(data).rstrip(b"=").decode()
    if len(encoded) > 64:
        raise ValueError("payload too large")
    return encoded

def decode_payload(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)
```

## Fullscreen / Home Screen / Biometrics (8.0+)

All client-side — bot has no API for these. The Mini App JS uses:
- `Telegram.WebApp.requestFullscreen()`, `exitFullscreen()`
- `addToHomeScreen()`, `checkHomeScreenStatus()`
- `LocationManager`, `BiometricManager`
- `CloudStorage` (cross-device KV)
- `DeviceStorage` (9.0+, per-device KV)
- `SecureStorage` (9.0+, encrypted per-device KV)

See the `telegram-webapp` skill for JS SDK details.

## Prepared messages (8.0+) / Prepared keyboard buttons (9.6+)

- `savePreparedInlineMessage(user_id, result: InlineQueryResult, allow_user_chats, allow_bot_chats, allow_group_chats, allow_channel_chats) -> PreparedInlineMessage{id, expiration_date}` — pre-approve an inline result that a Mini App can later share via `Telegram.WebApp.shareMessage(id)`.
- `savePreparedKeyboardButton(user_id, button: PreparedKeyboardButton)` (9.6+) — pre-approved keyboard button for a Mini App to later use.

Used to bridge "Mini App wants to post something" to "user sees share dialog with that something ready to go".

## Mini App button in messages

Inline keyboard with `web_app`:
```python
from aiogram.types import WebAppInfo
kb.button(text="Open form", web_app=WebAppInfo(url="https://example.com/app?contact=42"))
```

Reply keyboard with `web_app`:
```python
rkb = ReplyKeyboardBuilder()
rkb.button(text="Scan QR", web_app=WebAppInfo(url="https://example.com/qr"))
markup = rkb.as_markup(resize_keyboard=True)
```

**Reply-keyboard WebApp button only works in private chats.** Inline-keyboard WebApp buttons work anywhere the inline keyboard works.

## Common errors

| Error | Cause |
|---|---|
| `WEB_APP_BUTTON_URL_INVALID` | Not HTTPS, or domain not registered with @BotFather |
| `BOT_DOMAIN_INVALID` | WebApp domain not set in @BotFather (`/setdomain`) |
| `INLINE_KEYBOARD_EXPECTED` | Tried to put WebApp on a reply keyboard in a group chat |

## Version requirements

| Feature | Bot API | aiogram |
|---|---|---|
| `web_app` buttons, `answerWebAppQuery` | 6.0 | 3.0+ |
| Mini App menu button | 6.0 | 3.0+ |
| `setChatMenuButton` with `t.me` URL | 7.6 | 3.9+ |
| `savePreparedInlineMessage` | 8.0 | 3.15+ |
| `savePreparedKeyboardButton` | 9.6 | 3.27+ |
| Ed25519 signature on initData | 9.0 | 3.22+ (`hmac.compare_digest` since) |
| Mini App fullscreen mode | 8.0 | 3.15+ |
| DeviceStorage / SecureStorage | 9.0 | 3.20+ |
