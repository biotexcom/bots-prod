# aiogram integrations — raw API calls, Dishka DI, dialogs, scenes, transports

## Contents

- [Raw API call pattern](#raw-api-call-pattern)
- [Dishka integration (DI)](#dishka-integration-di)
- [aiogram-dialog](#aiogram-dialog)
- [Scenes (`aiogram.fsm.scene`)](#scenes-aiogramfsmscene)
- [Webhook with aiohttp](#webhook-with-aiohttp)
- [Long polling](#long-polling)

## Raw API call pattern

Every Bot API method is a subclass of `TelegramMethod[ReturnType]` in `aiogram.methods`. `bot(method)` sends it.

```python
from aiogram.methods import SendMessage
result = await bot(SendMessage(chat_id=42, text="hi"))   # equivalent to bot.send_message(42, "hi")
```

For a method not yet wrapped by aiogram (or a Bot API version newer than the installed aiogram):

```python
from typing import ClassVar
from aiogram.methods import TelegramMethod
from aiogram.types import Message

class SendFuturisticMessage(TelegramMethod[Message]):
    __returning__: ClassVar = Message
    __api_method__: ClassVar[str] = "sendFuturisticMessage"

    chat_id: int
    text: str
    # any new field from Telegram docs — Pydantic BaseModel, extra="allow"

msg = await bot(SendFuturisticMessage(chat_id=42, text="from the future"))
```

- `TelegramMethod` is a Pydantic `BaseModel` with `extra="allow"` — unknown fields preserved.
- `__api_method__` = Telegram method name (camelCase as in API docs).
- `__returning__` = response type; aiogram parses the JSON response into this.
- For response-side unknown fields (Telegram added a field aiogram doesn't know), `Message`/`Update`/`CallbackQuery` all use `ConfigDict(extra="allow")` → unknown fields land in `__pydantic_extra__` dict.

Low-level alternative: `await bot.session.make_request(bot, method)` — equivalent.

## Dishka integration (DI)

`dishka.integrations.aiogram` is part of `dishka>=1.x` — not a separate package.

```python
from dishka import make_async_container
from dishka.integrations.aiogram import (
    setup_dishka, FromDishka, AiogramProvider,
    inject,            # only if auto_inject=False
)

container = make_async_container(*my_providers, AiogramProvider())
setup_dishka(container=container, router=dp, auto_inject=True)

@router.message(Command("start"))
async def on_start(message: Message, service: FromDishka[MyService]) -> None:
    ...
```

- `auto_inject=True` (default): Dishka patches handler registration so every handler auto-injects `FromDishka[T]` params. No `@inject` needed.
- `AiogramProvider()` provides `aiogram.types.TelegramObject` and `dishka.integrations.aiogram.AiogramMiddlewareData` at REQUEST scope. Use inside custom providers that need the current event.
- REQUEST scope is created per-update; APP-scoped deps persist for process lifetime.
- **Quirk** (dishka issue #185): a middleware that manually patches handler kwargs can break auto-injection. Fix: register your middleware BEFORE `setup_dishka`, or switch to `@inject` manually.
- **Access container outside handlers** (e.g. FastAPI endpoints): `container = request.state.dishka_container`, then `await container.get(Protocol)`.
- **Access container in startup hooks** (`@dp.startup()`): `container = dispatcher["dishka_container"]` — `setup_dishka` does NOT inject into startup events, only update handlers. Set `dp["dishka_container"] = container` in the composition root first.

## aiogram-dialog

Version 2.6.0 (2026-03-22) — actively maintained, supports aiogram 3.x.

```python
from aiogram_dialog import Dialog, DialogManager, Window, setup_dialogs
from aiogram_dialog.widgets.kbd import Button
from aiogram_dialog.widgets.text import Const, Format

async def getter(dialog_manager: DialogManager, **_) -> dict:
    user_id = dialog_manager.event.from_user.id
    return {"name": "World", "user_id": user_id}

async def on_click(c, b, mgr: DialogManager) -> None:
    await mgr.next()

greet = Window(
    Format("Hello, {name}!"),
    Button(Const("Next"), id="n", on_click=on_click),
    state=SG.greet,
    getter=getter,
)
dialog = Dialog(greet, second_window)
dp.include_router(dialog)
setup_dialogs(dp)   # call once at startup
```

**Widgets:**
- Text: `Const`, `Format` (f-string-like), `Jinja`, `List`, `Multi`, `Case`, `Progress`.
- Keyboard: `Button`, `Url`, `SwitchTo` (within dialog), `Start` (new dialog), `Cancel`, `Back`, `Next`, `Row`, `Column`, `Group`, `Keyboard`.
- Stateful: `Checkbox`, `Multiselect`, `Counter`, `TextInput`, `ManagedCheckbox`, `ManagedCounter`.
- Layout: `ScrollingGroup`, `StubScroll`, `NumberedPager`, `SwitchPage`, `FirstPage`, `LastPage`, `PrevPage`, `NextPage`, `CurrentPage`.
- Specialized: `Calendar` (Days/Months/Years), `Select`, `Radio`, `ListGroup`.
- Media: `StaticMedia`, `DynamicMedia`.

**When to choose what:**
- Plain FSM: 2–5 linear steps.
- aiogram Scenes (built-in): wizard with branching / back / retake; no UI widgets.
- aiogram-dialog: complex multi-window UIs, repeating widgets, paginated lists.

## Scenes (`aiogram.fsm.scene`)

Built into aiogram. Declarative wrapper over FSM:

```python
from aiogram.fsm.scene import Scene, SceneRegistry, on

class OnboardingScene(Scene, state="onboarding"):
    @on.message.enter()
    async def on_enter(self, message, state):
        await message.answer("Welcome! Send your name.")

    @on.message(F.text)
    async def on_name(self, message, state):
        await state.update_data(name=message.text)
        await self.wizard.goto(Step2)

scene_registry = SceneRegistry(dp)
scene_registry.add(OnboardingScene)
```

- `SceneWizard`: `goto(NextScene)`, `back()`, `exit()`, `retake()` — history stored in FSM data under `"scenes_history"` destiny (max 10 entries).
- `@on.<event>.enter()` / `.leave()` — lifecycle hooks per scene.
- `after=After.exit()` / `After.back()` — declarative step transitions.
- **3.26 bug fix**: middleware data (incl. Dishka container) preserved across `goto`/`back`.

## Webhook with aiohttp

```python
from aiohttp import web
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

app = web.Application()
SimpleRequestHandler(
    dispatcher=dp,
    bot=bot,
    handle_in_background=True,   # return 200 immediately; handler runs in background Task
    secret_token="...",          # validates X-Telegram-Bot-Api-Secret-Token header
).register(app, path="/webhook")
setup_application(app, dp, key="value")  # wires dp.emit_startup/shutdown to aiohttp lifecycle
web.run_app(app, host="0.0.0.0", port=8080)
```

- `handle_in_background=False`: webhook response body CAN carry the reply method (aiogram returns it as `multipart/form-data`), saving one Telegram round-trip — but Telegram waits for handler completion. Only useful for fast handlers.
- `TokenBasedRequestHandler` reads bot token from URL path (`/webhook/{token}`) — **not recommended**: token leaks to proxy logs.
- Secret validation uses `secrets.compare_digest` against `X-Telegram-Bot-Api-Secret-Token`. Set the SAME value on `bot.set_webhook(secret_token=...)`.
- IP filter: `aiogram.webhook.aiohttp_server.ip_filter_middleware(IPFilter)` with `IPFilter.default()` pre-loaded with Telegram's public IP ranges.

FastAPI users skip these handlers — call `dp.feed_webhook_update(bot, update)` directly in a route. See `bot-webhooks.md`.

## Long polling

```python
dp.run_polling(bot)   # sync wrapper, uses uvloop if installed
# or:
await dp.start_polling(
    bot,
    polling_timeout=10,                      # long-poll wait on getUpdates
    handle_as_tasks=True,                    # each update in its own asyncio.Task
    backoff_config=DEFAULT_BACKOFF_CONFIG,   # 1s → 5s, factor 1.3, jitter 0.1
    allowed_updates=UNSET,                   # UNSET = auto-resolve from registered observers
    handle_signals=True,                     # register SIGTERM/SIGINT handlers
    close_bot_session=True,                  # close bot.session on shutdown
    tasks_concurrency_limit=None,            # since 3.20; Semaphore cap
    **workflow_kwargs,                        # merged into handler kwargs
)
```

- On network error, `getUpdates` logs + exponential backoff and retries.
- SIGTERM/SIGINT → graceful shutdown via internal `_stop_signal` Event.
