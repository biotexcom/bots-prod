# Core aiogram code patterns

## Contents

- [Bot + Dispatcher + handler skeleton](#bot-dispatcher-handler-skeleton)
- [Handle `CallbackQuery` with `CallbackData`](#handle-callbackquery-with-callbackdata)
- [Colored button (Bot API 9.4+, aiogram 3.25.0+)](#colored-button-bot-api-94-aiogram-3250)
- [LLM text streaming (Bot API 9.5+, aiogram 3.26.0+)](#llm-text-streaming-bot-api-95-aiogram-3260)
- [Forum topic in a private chat (Bot API 9.4+, aiogram 3.25.0+)](#forum-topic-in-a-private-chat-bot-api-94-aiogram-3250)
- [Webhook with FastAPI (canonical)](#webhook-with-fastapi-canonical)
- [Central retry via session middleware](#central-retry-via-session-middleware)
- [Global error handler](#global-error-handler)

## Core code patterns

### Bot + Dispatcher + handler skeleton

```python
from aiogram import Bot, Dispatcher, Router, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import Message

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),  # 3.7+ idiom; old kwargs removed
)
storage = RedisStorage.from_url("redis://localhost:6379/0")
dp = Dispatcher(
    storage=storage,
    fsm_strategy=FSMStrategy.USER_IN_TOPIC,  # per-user-per-chat-per-forum-topic
    events_isolation=storage.create_isolation(),  # prevents parallel updates on same key
)

router = Router(name="main")

@router.message(Command("start"))
async def start(message: Message) -> None:
    await message.answer("hi")

dp.include_router(router)
```

### Handle `CallbackQuery` with `CallbackData`

```python
from aiogram.filters.callback_data import CallbackData
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswerMiddleware
from aiogram.utils.keyboard import InlineKeyboardBuilder

class ItemAction(CallbackData, prefix="item"):
    action: str
    item_id: int

# pre=True answers INSTANTLY on every callback — handlers don't need callback.answer()
dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))

@router.callback_query(ItemAction.filter(F.action == "buy"))
async def on_buy(callback: CallbackQuery, callback_data: ItemAction) -> None:
    # Do the work. No need to call callback.answer() — middleware already did.
    ...

kb = InlineKeyboardBuilder()
kb.button(text="Buy", callback_data=ItemAction(action="buy", item_id=42))
kb.button(text="Info", callback_data=ItemAction(action="info", item_id=42))
kb.adjust(2)
```

### Colored button (Bot API 9.4+, aiogram 3.25.0+)

```python
from aiogram.types import InlineKeyboardButton

button = InlineKeyboardButton(
    text="Delete",
    callback_data="delete_123",
    style="danger",                                 # "primary" | "success" | "danger"
    icon_custom_emoji_id="5391040790739037686",     # requires bot owner has Premium
)
```

`style` and `icon_custom_emoji_id` are **orthogonal** to the action fields (`callback_data`, `url`, `web_app`, ...). The "exactly one action field" rule still applies; style/icon are additions.

### LLM text streaming (Bot API 9.5+, aiogram 3.26.0+)

```python
import uuid

draft_id = uuid.uuid4().hex
accumulated = ""

async for chunk in llm_stream():
    accumulated += chunk
    await bot.send_message_draft(
        chat_id=chat_id,
        text=accumulated,
        draft_id=draft_id,
    )

# MUST finalize — otherwise it stays a draft (no reactions, no replies possible)
await bot.send_message(chat_id=chat_id, text=accumulated)
```

On Bot API < 9.3 or < 9.5 (restricted cohort): fall back to throttled `edit_message_text` — ~1 edit/sec per chat, expect `TelegramBadRequest("message is not modified")` when chunk equals previous. See `bot-text-streaming.md`.

### Forum topic in a private chat (Bot API 9.4+, aiogram 3.25.0+)

```python
# First: check user opted in
user = await bot.get_chat(user_id)   # returns ChatFullInfo
if not user.has_topics_enabled:
    await bot.send_message(user_id, "Please enable topics for this bot in settings first.")
    return

# Then: create a topic in the bot's DM with the user
topic = await bot.create_forum_topic(
    chat_id=user_id,
    name="Support ticket #1234",
    icon_color=7322096,   # blue
)
await bot.send_message(
    chat_id=user_id,
    text="Describe the issue",
    message_thread_id=topic.message_thread_id,
)
```

### Webhook with FastAPI (canonical)

```python
from fastapi import FastAPI, Request, Header, HTTPException
from aiogram.types import Update

app = FastAPI()

@app.post("/webhook/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str = Header(default=""),
):
    if x_telegram_bot_api_secret_token != WEBHOOK_SECRET:
        raise HTTPException(status_code=401)
    update = Update.model_validate(await request.json(), context={"bot": bot})
    await dp.feed_webhook_update(bot, update)  # responds fast; handler continues in background if slow
    return {"ok": True}

# Register:
await bot.set_webhook(
    url=PUBLIC_URL,
    secret_token=WEBHOOK_SECRET,
    allowed_updates=dp.resolve_used_update_types(),  # auto-derives from registered observers
    drop_pending_updates=True,
    max_connections=40,
)
```

Telegram waits ~60 seconds for a 200 response, then resends the update. aiogram's `feed_webhook_update` uses an internal 55s timeout — if your handler takes longer, it responds 200 and continues the handler in the background. Full details + IP filter + aiohttp alternative in `bot-webhooks.md`.

### Central retry via session middleware

```python
import asyncio
from aiogram.exceptions import TelegramRetryAfter, TelegramServerError

class RetryMiddleware:
    async def __call__(self, make_request, bot, method):
        attempt = 0
        while True:
            try:
                return await make_request(bot, method)
            except TelegramRetryAfter as e:
                if attempt >= 2:
                    raise
                await asyncio.sleep(e.retry_after)
                attempt += 1
            except TelegramServerError:
                if attempt >= 2:
                    raise
                await asyncio.sleep(2 ** attempt)
                attempt += 1

bot.session.middleware(RetryMiddleware())
```

Covers every call — including aiogram-dialog internals. See `bot-throttling.md` for duplicate-click dedup and broadcast rate limiting patterns.

### Global error handler

```python
from aiogram.filters import ExceptionTypeFilter
from aiogram.exceptions import TelegramForbiddenError, TelegramMigrateToChat
from aiogram.types import ErrorEvent

@dp.errors(ExceptionTypeFilter(TelegramForbiddenError), F.update.message.as_("message"))
async def on_blocked(event: ErrorEvent, message: Message) -> None:
    # User blocked bot, or chat deactivated — stop sending to this target
    await mark_user_inactive(message.from_user.id)

@dp.errors(ExceptionTypeFilter(TelegramMigrateToChat))
async def on_migration(event: ErrorEvent) -> None:
    exc: TelegramMigrateToChat = event.exception  # type: ignore
    old_chat_id = extract_chat_id_from(event.update)
    await update_chat_id_in_db(old_chat_id, exc.migrate_to_chat_id)

@dp.errors()
async def fallback(event: ErrorEvent) -> None:
    logger.exception("unhandled_update_error",
                     update_id=event.update.update_id,
                     exc_info=event.exception)
```

Error handlers CANNOT raise — uncaught exceptions inside them are logged and swallowed.
