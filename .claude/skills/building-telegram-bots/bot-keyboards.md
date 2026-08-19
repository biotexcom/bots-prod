# Keyboards

## Contents

- [Two keyboard types](#two-keyboard-types)
- [InlineKeyboardBuilder](#inlinekeyboardbuilder)
- [ReplyKeyboardBuilder](#replykeyboardbuilder)
- [InlineKeyboardButton fields (full)](#inlinekeyboardbutton-fields-full)
- [switchInlineQueryChosenChat (Bot API 6.7+)](#switchinlinequerychosenchat-bot-api-67)
- [KeyboardButton (reply keyboard) fields](#keyboardbutton-reply-keyboard-fields)
- [Raw construction (without builder)](#raw-construction-without-builder)
- [Common patterns](#common-patterns)
- [Version gates for keyboard features](#version-gates-for-keyboard-features)

Inline vs reply keyboards, `InlineKeyboardBuilder`, colored buttons (9.4+), custom emoji icons, `copy_text` buttons, WebApp buttons, LoginUrl, and switch-inline-query variants.

## Two keyboard types

**Inline keyboard** (`InlineKeyboardMarkup`) — buttons attached to a specific message. Pressing them sends a `callback_query` to the bot OR opens a URL / WebApp / inline query.

**Reply keyboard** (`ReplyKeyboardMarkup`) — replaces the user's keyboard. Pressing a button sends its `text` as a normal message. Only visible in private chats by default (use `selective` for targeted display in groups).

## InlineKeyboardBuilder

```python
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import WebAppInfo, CopyTextButton

kb = InlineKeyboardBuilder()
kb.button(text="Buy", callback_data="buy_42")
kb.button(text="Open site", url="https://example.com")
kb.button(text="Mini App", web_app=WebAppInfo(url="https://example.com/app"))
kb.button(text="Copy code", copy_text=CopyTextButton(text="ABC123"))  # Bot API 7.7+
kb.adjust(2, 2)   # 2 buttons on first row, 2 on second
markup = kb.as_markup()
```

Methods:
- `.button(**kwargs)` — builds a button from kwargs (`text` + one action field).
- `.add(*buttons)` — append pre-constructed `InlineKeyboardButton`s.
- `.row(*buttons, width=int)` — append as one row.
- `.adjust(*sizes, repeat=False)` — re-arrange accumulated buttons into rows of the given sizes. `repeat=True` to cycle.
- `.attach(other_builder)` — append another builder's rows.
- `.from_markup(markup)` — initialize from existing markup.
- `.as_markup(**markup_kwargs)` — build `InlineKeyboardMarkup`.

## ReplyKeyboardBuilder

```python
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import KeyboardButton

kb = ReplyKeyboardBuilder()
kb.button(text="Profile")
kb.button(text="Help")
kb.adjust(2)
markup = kb.as_markup(
    resize_keyboard=True,
    one_time_keyboard=False,
    input_field_placeholder="Choose...",
    is_persistent=True,
    selective=False,
)
```

`ReplyKeyboardMarkup` options:
- `resize_keyboard: bool` — compact height (recommended).
- `one_time_keyboard: bool` — hide after first press.
- `input_field_placeholder: str` — greyed placeholder in the input field.
- `is_persistent: bool` — keyboard stays visible across re-focus.
- `selective: bool` — show only to users @mentioned in the message text or replying to the message's sender.

Remove or force-reply:
- `ReplyKeyboardRemove(selective=False)` — hides the custom keyboard.
- `ForceReply(input_field_placeholder="...", selective=False)` — forces the user to reply to the message.

## InlineKeyboardButton fields (full)

Exactly one of these must be set per button:
- `callback_data: str` — 1–64 UTF-8 bytes.
- `url: str` — any HTTPS URL.
- `web_app: WebAppInfo` — Mini App launched from inline button (uses `answerWebAppQuery` flow, not `sendData`).
- `login_url: LoginUrl` — Telegram Login Widget equivalent for bots with configured domain.
- `switch_inline_query: str` — prompts chat picker, inserts `@YourBot <query>` into selected chat.
- `switch_inline_query_current_chat: str` — inserts in current chat's input.
- `switch_inline_query_chosen_chat: SwitchInlineQueryChosenChat` — chat picker with per-chat-type allow list.
- `callback_game: CallbackGame` — HTML5 game (must be registered via @BotFather first).
- `pay: bool` — Pay button for invoices. **Must be the first button in the first row.**
- `copy_text: CopyTextButton{text: str}` — Bot API 7.11+, copies text to clipboard on press.

Additional orthogonal fields (Bot API 9.4+, aiogram 3.25+):
- `style: str` — `"primary"` (blue), `"success"` (green), `"danger"` (red). Omit for default.
- `icon_custom_emoji_id: str` — custom emoji shown next to text. Requires bot owner to have Telegram Premium.

### Colored button example

```python
from aiogram.types import InlineKeyboardButton

delete_btn = InlineKeyboardButton(
    text="Delete",
    callback_data="delete_123",
    style="danger",
)

primary_btn = InlineKeyboardButton(
    text="Save",
    callback_data="save",
    style="primary",
    icon_custom_emoji_id="5391040790739037686",
)
```

Gotcha: `style` and `icon_custom_emoji_id` are **orthogonal** to the action fields. The "exactly one action field" rule still applies — `style` + `callback_data` is fine; `callback_data` + `url` is not.

Builder variant:
```python
kb.button(text="Save", callback_data="save", style="primary")
```

## switchInlineQueryChosenChat (Bot API 6.7+)

```python
from aiogram.types import InlineKeyboardButton, SwitchInlineQueryChosenChat

btn = InlineKeyboardButton(
    text="Share",
    switch_inline_query_chosen_chat=SwitchInlineQueryChosenChat(
        query="",                       # prefill query
        allow_user_chats=True,
        allow_bot_chats=False,
        allow_group_chats=True,
        allow_channel_chats=False,
    ),
)
```

## KeyboardButton (reply keyboard) fields

- `text: str` — button label AND the text sent when pressed (unless a "request" field is set).
- `request_users: KeyboardButtonRequestUsers` — user picker. Returns `users_shared` service message.
  - `{request_id, user_is_bot?, user_is_premium?, max_quantity=1, request_name?, request_username?, request_photo?}` (7.0+/7.2+).
- `request_chat: KeyboardButtonRequestChat` — chat picker. Returns `chat_shared` service message.
- `request_contact: bool` — prompts user to share their contact. Returns `Message.contact`.
- `request_location: bool` — share location. Returns `Message.location`.
- `request_poll: KeyboardButtonPollType` — create a poll. Returns `Message.poll`.
- `web_app: WebAppInfo` — Mini App launched from reply keyboard (uses `Telegram.WebApp.sendData(data)` → `Message.web_app_data`).
- `request_managed_bot: KeyboardButtonRequestManagedBot` (9.6+) — managed bot picker.
- `style: str`, `icon_custom_emoji_id: str` — same as InlineKeyboardButton (9.4+/9.5+).

## Raw construction (without builder)

```python
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

markup = InlineKeyboardMarkup(inline_keyboard=[
    [
        InlineKeyboardButton(text="A", callback_data="a"),
        InlineKeyboardButton(text="B", callback_data="b"),
    ],
    [InlineKeyboardButton(text="C", callback_data="c")],
])
```

## Common patterns

### Paginated list

```python
def build_page_keyboard(items: list[Item], page: int, total_pages: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for item in items:
        kb.button(text=item.name, callback_data=ItemSelect(id=item.id).pack())
    kb.adjust(1)   # one item per row

    nav = InlineKeyboardBuilder()
    if page > 0:
        nav.button(text="◀", callback_data=Page(n=page - 1).pack())
    nav.button(text=f"{page + 1}/{total_pages}", callback_data="noop")
    if page < total_pages - 1:
        nav.button(text="▶", callback_data=Page(n=page + 1).pack())
    nav.adjust(3)

    kb.attach(nav)
    return kb.as_markup()
```

### Confirm/cancel

```python
kb = InlineKeyboardBuilder()
kb.button(text="Confirm", callback_data="confirm", style="success")
kb.button(text="Cancel", callback_data="cancel", style="danger")
kb.adjust(2)
```

### WebApp launcher

```python
from aiogram.types import WebAppInfo

kb = InlineKeyboardBuilder()
kb.button(
    text="Open form",
    web_app=WebAppInfo(url=f"{settings.webapp_url}?mode=edit&id={contact_id}"),
)
```

## Version gates for keyboard features

| Feature | Bot API | aiogram |
|---|---|---|
| `CopyTextButton` | 7.11 | 3.13+ |
| `style` / `icon_custom_emoji_id` on buttons | 9.4 | 3.25+ |
| `request_managed_bot` KeyboardButton | 9.6 | 3.27+ |
| `switchInlineQueryChosenChat` | 6.7 | 3.0+ |
| `request_users` / `request_chat` (new users/chat pickers) | 7.0 | 3.3+ |
| `pay` button | 5.1 | 3.0+ |

If the installed aiogram lacks a field, build the button as a dict and use `extra="allow"` via raw `TelegramMethod`, or upgrade. Typically aiogram lags Telegram by days.
