# Callback Queries

## Contents

- [answerCallbackQuery](#answercallbackquery)
- [CallbackAnswerMiddleware — recommended](#callbackanswermiddleware-recommended)
- [Middleware registration order with ThrottleMiddleware](#middleware-registration-order-with-throttlemiddleware)
- [Common patterns](#common-patterns)
- [Gotchas](#gotchas)
- [Accessing the event](#accessing-the-event)
- [When to use `url` vs `callback_data`](#when-to-use-url-vs-callback-data)

The mechanism for inline-button interactions. Every inline button press with `callback_data` creates a `CallbackQuery` that the bot MUST answer within 15 seconds.

## answerCallbackQuery

```
answerCallbackQuery(
    callback_query_id: String,
    text: String = None,           # 0–200 chars
    show_alert: Boolean = False,   # True = modal dialog; False = toast
    url: String = None,            # restricted — see below
    cache_time: Integer = 0,       # client-side cache TTL in seconds
) -> True
```

### Behavior

- **Must answer within 15 seconds** or the query expires; the spinner stays on the user's button forever (bad UX).
- `show_alert=True`: modal popup with OK button. User must tap OK to dismiss.
- `show_alert=False` (default): transient toast at top of screen.
- `url`: restricted:
  - Must be `t.me/<your_bot>?start=<payload>` (your own bot's deep link), OR
  - A game URL declared via @BotFather's `/setgamename` flow.
  - **Arbitrary URLs are rejected.**
- `cache_time`: how long the client caches this answer. Useful when the same callback fires repeatedly (user mashing the button) — Telegram won't re-dispatch during the cache window.

### Response body example

Empty text (dismisses the spinner silently):
```python
await callback.answer()
```

Toast:
```python
await callback.answer("Saved", show_alert=False)
```

Modal:
```python
await callback.answer("Cannot delete: item is locked", show_alert=True)
```

Open bot deep link (e.g. to force user to /start the bot in another chat):
```python
await callback.answer(url=f"https://t.me/{bot_username}?start=onboarding")
```

## CallbackAnswerMiddleware — recommended

aiogram provides `CallbackAnswerMiddleware` that auto-answers every `CallbackQuery`. Two modes:

### `pre=True` — answer before handler (recommended default)

```python
from aiogram.utils.callback_answer import CallbackAnswerMiddleware
dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
```

- Middleware calls `callback.answer()` **instantly** on every incoming callback, before any handler runs.
- Handlers don't need to call `callback.answer()` themselves.
- Eliminates spinner as fast as Telegram allows — perceived latency drops significantly.
- **Side effect**: if a handler tries `await callback.answer()` again, it raises `CallbackAnswerException` — the answer already happened.

### `pre=False` — answer after handler (when you need dynamic response)

```python
dp.callback_query.middleware(CallbackAnswerMiddleware(pre=False))
```

Middleware answers AFTER the handler completes. Handler can mutate `CallbackAnswer` object (injected as kwarg) to customize:

```python
from aiogram.dispatcher.flags import flags
from aiogram.utils.callback_answer import CallbackAnswer

@router.callback_query(MyAction.filter(F.action == "delete"))
@flags.callback_answer(pre=False, cache_time=60)
async def handler(cb: CallbackQuery, callback_answer: CallbackAnswer) -> None:
    success = await do_work()
    callback_answer.text = "Deleted" if success else "Cannot delete"
    callback_answer.show_alert = True
    # Middleware fires the answer with these values after return
```

`CallbackAnswer` fields (set before middleware fires the answer):
- `text: str | None`
- `show_alert: bool | None`
- `url: str | None`
- `cache_time: int | None`
- `disabled: bool` — skip answering entirely (rare; use when you want to leave the spinner on for a follow-up message edit)

### `@flags.callback_answer(...)` decorator

Attaches a flag dict to the handler that the middleware reads. Works with `pre=True` (static text) or `pre=False` (handler mutates).

```python
# Static text, answered BEFORE handler:
@router.callback_query(...)
@flags.callback_answer(text="Processing...", show_alert=False, cache_time=3)
async def handler(cb: CallbackQuery): ...
```

### Decorator order (CRITICAL)

```python
@router.callback_query(MyAction.filter(F.action == "x"))
@flags.callback_answer(pre=False)
@inject                                          # if using Dishka with auto_inject=False
async def handler(...): ...
```

Wrong order breaks the middleware's flag detection. Pattern: `@router` → `@flags` → `@inject` → `async def`.

## Middleware registration order with ThrottleMiddleware

If you use a `ThrottleMiddleware` (for duplicate-click dedup), register it AFTER `CallbackAnswerMiddleware(pre=True)`:

```python
# 1. Pre-answer — runs first, answers instantly
dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
# 2. Throttle — runs second, dedups the second click
dp.callback_query.middleware(ThrottleMiddleware(rate=1.0))
```

Reason: pre-answer wins for the user (instant dismiss of spinner even if throttled), throttle then silently drops the duplicate handler invocation.

## Common patterns

### Confirm and update card

```python
@router.callback_query(Confirm.filter())
async def on_confirm(cb: CallbackQuery, callback_data: Confirm) -> None:
    await service.mark_confirmed(callback_data.item_id)
    # Edit the original message to reflect the new state
    await cb.message.edit_text("✅ Confirmed", reply_markup=None)
    # If using CallbackAnswerMiddleware(pre=True), no need to callback.answer() explicitly
```

### Pagination with edit

```python
@router.callback_query(Page.filter())
async def on_page(cb: CallbackQuery, callback_data: Page) -> None:
    items = await fetch_page(callback_data.n)
    await cb.message.edit_text(
        format_page(items, callback_data.n),
        reply_markup=build_page_keyboard(items, callback_data.n, total_pages),
    )
```

### Dynamic per-user answer text

```python
@router.callback_query(ShowPrice.filter())
@flags.callback_answer(pre=False)
async def show_price(cb: CallbackQuery, callback_data: ShowPrice, callback_answer: CallbackAnswer) -> None:
    price = await pricing_service.for_user(cb.from_user.id, callback_data.sku)
    callback_answer.text = f"Your price: {price} Stars"
    callback_answer.show_alert = True
```

### URL-open callback (deep link to start another chat with the bot)

```python
@router.callback_query(OpenHelp.filter())
@flags.callback_answer(pre=False)
async def open_help(cb: CallbackQuery, callback_answer: CallbackAnswer) -> None:
    callback_answer.url = f"https://t.me/{BOT_USERNAME}?start=help_menu"
```

## Gotchas

- **15-second budget** — if your handler takes longer than 15 s to call `answer()`, the query expires. Always either use `CallbackAnswerMiddleware(pre=True)` or answer first, work second.
- **`url` restriction** — only `t.me/<your_bot>?start=` or a registered game URL. Random URLs are rejected as `BUTTON_URL_INVALID`.
- **Don't call `answer()` twice** — the second call raises `CallbackAnswerException`. Pre-middleware already did it.
- **`cache_time` caching is client-side** — if you need the answer to re-compute, leave it at 0. Otherwise users see stale answers.
- **Dynamic text only with `pre=False`** — with `pre=True` the answer is already sent; mutating `callback_answer` is a no-op.
- **Alerts are modal** — don't use `show_alert=True` for trivial confirmations; toast is better UX.
- **Double-click protection** — the `CallbackQuery.id` is unique per press. Without throttling middleware, two fast taps = two handler invocations = potential race condition.

## Accessing the event

```python
@router.callback_query(...)
async def handler(cb: CallbackQuery) -> None:
    cb.id           # str — callback query ID, needed for answerCallbackQuery
    cb.from_user    # User who pressed
    cb.message      # Message the button was on (may be MaybeInaccessibleMessage if old)
    cb.chat_instance  # unique chat-message identifier for game scores
    cb.data         # str — the callback_data string (parse via CallbackData.unpack)
    cb.inline_message_id  # set when the button was on an inline-mode message, not a regular message
```

`cb.message` can be `InaccessibleMessage` if the message is too old — check `isinstance(cb.message, Message)` before calling `.edit_text()`:

```python
from aiogram.types import Message as TgMessage

if not isinstance(cb.message, TgMessage):
    await cb.answer("Message too old to edit", show_alert=True)
    return
await cb.message.edit_text(...)
```

## When to use `url` vs `callback_data`

- `callback_data` — bot-internal action. Bot parses it, mutates state, possibly edits the message.
- `url` — opens a URL in the client. Bot doesn't get notified unless the URL is a `t.me/<bot>?start=` deep link (which counts as a `/start` in that chat).
- `web_app` — opens a Mini App (uses `answerWebAppQuery` flow, not callback_query). Separate mechanism entirely.

For arbitrary external URLs, use `url=` on the button directly — that doesn't generate a callback_query at all; Telegram opens the browser.
