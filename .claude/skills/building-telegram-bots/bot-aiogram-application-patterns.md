# Common aiogram application patterns and source-file references

## Contents

- [Common application patterns](#common-application-patterns)
- [Source file references (for debugging)](#source-file-references-for-debugging)

## Common application patterns

### Fire-and-forget task tracking

```python
_pending: set[asyncio.Task] = set()

def fire_and_forget(coro, *, name: str) -> None:
    task = asyncio.create_task(coro, name=name)
    _pending.add(task)
    task.add_done_callback(_pending.discard)
    task.add_done_callback(_log_errors)

def _log_errors(task: asyncio.Task) -> None:
    if task.cancelled():
        return
    if exc := task.exception():
        log.exception("background_task_failed", task=task.get_name(), exc_info=exc)
```

Why: `asyncio.create_task` without saving a reference is subject to GC at any point, silently killing the task. `_pending` keeps the reference; `add_done_callback(_pending.discard)` cleans up. `_log_errors` surfaces exceptions that would otherwise be swallowed.

### Startup: bot profile

```python
from aiogram.types import BotCommand, BotCommandScopeDefault

@dp.startup()
async def on_startup(bot: Bot) -> None:
    await bot.set_my_name("MyBot")
    await bot.set_my_description("Short pitch shown on empty-chat splash screen")
    await bot.set_my_short_description("Even shorter, shown in bot profile")
    await bot.set_my_commands([
        BotCommand(command="start", description="Begin"),
        BotCommand(command="help", description="Get help"),
    ], scope=BotCommandScopeDefault())
```

Caching: name/commands propagate in seconds; description ~5 min client-side. `deleteMyCommands` forces refresh.

### Graceful shutdown

```python
@router.shutdown()
async def cleanup(bot: Bot, dispatcher: Dispatcher) -> None:
    await bot.delete_webhook(drop_pending_updates=False)
    ...
```

`dp.emit_shutdown(bot=bot, **workflow_data)` runs automatically from `start_polling`/`run_polling`/`setup_application`.

### Workflow data injection

```python
dp["dishka_container"] = container
dp["settings"] = settings

# In a startup hook:
async def on_startup(dispatcher: Dispatcher, bot: Bot) -> None:
    container = dispatcher["dishka_container"]

# In a handler — auto-injected via kwarg name:
async def handler(message: Message, settings: Settings) -> None:
    ...
```

### i18n (aiogram.utils.i18n)

```python
from aiogram.utils.i18n import I18n, gettext as _, lazy_gettext as __, ngettext
from aiogram.utils.i18n.middleware import SimpleI18nMiddleware

i18n = I18n(path="locales", default_locale="en", domain="messages")
dp.update.outer_middleware(SimpleI18nMiddleware(i18n))

async def handler(message: Message) -> None:
    await message.answer(_("Hello, {name}!").format(name="Ada"))
```

Middleware variants:
- `I18nMiddleware(i18n)` — abstract; implement `get_locale(event, data)`.
- `SimpleI18nMiddleware` — reads from `event.from_user.language_code`.
- `ConstI18nMiddleware(locale)` — fixed.
- `FSMI18nMiddleware(i18n, key="locale")` — reads from FSM data.

ContextVar backend: locale binds to a `ContextVar`, so `gettext`/`ngettext` work in `asyncio.create_task` (ContextVar auto-propagates) and `asyncio.to_thread`.

Compile with `aiogram-cli` extras: `pip install aiogram[cli,i18n]`, then `aiogram i18n extract`, `aiogram i18n compile`.

## Source file references (for debugging)

In an aiogram install:
- `aiogram/exceptions.py` — full exception tree
- `aiogram/dispatcher/router.py` — Router class
- `aiogram/dispatcher/dispatcher.py` — Dispatcher class, feed_webhook_update timing
- `aiogram/dispatcher/event/telegram.py` — `TelegramEventObserver`, middleware wiring
- `aiogram/dispatcher/middlewares/manager.py` + `base.py` — middleware chain building
- `aiogram/client/session/base.py` — `check_response` (HTTP status → exception)
- `aiogram/client/session/aiohttp.py` — session, wraps ClientError/TimeoutError
- `aiogram/fsm/context.py` — FSMContext
- `aiogram/fsm/strategy.py` — 5 FSMStrategy values
- `aiogram/fsm/storage/base.py` — StorageKey, DefaultKeyBuilder
- `aiogram/fsm/storage/redis.py` — RedisStorage, RedisEventIsolation
- `aiogram/fsm/scene.py` — Scenes
- `aiogram/filters/__init__.py` + `command.py` + `callback_data.py` — filters
- `aiogram/methods/base.py` — TelegramMethod base for custom methods
- `aiogram/utils/callback_answer.py` — CallbackAnswer middleware
- `aiogram/utils/keyboard.py` — KeyboardBuilder
- `aiogram/utils/web_app.py` — Mini App initData validation
- `aiogram/webhook/aiohttp_server.py` — SimpleRequestHandler, TokenBasedRequestHandler, IP filter
