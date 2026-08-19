# FSM — states, storage, strategy, isolation and scenes

## Contents

- [FSM: states](#fsm-states)
- [FSMContext API](#fsmcontext-api)
- [FSMStrategy — 5 values](#fsmstrategy-5-values)
- [Storage backends](#storage-backends)
- [StorageKey & DefaultKeyBuilder](#storagekey-defaultkeybuilder)
- [Event isolation](#event-isolation)
- [Scenes framework (aiogram.fsm.scene)](#scenes-framework-aiogramfsmscene)
- [Inner vs outer middleware on observers](#inner-vs-outer-middleware-on-observers)
- [Common gotchas](#common-gotchas)

## FSM: states

```python
from aiogram.fsm.state import State, StatesGroup

class OnboardingSG(StatesGroup):
    waiting_name = State()
    waiting_age = State()
    waiting_confirm = State()
```

State transitions in handlers:

```python
from aiogram.fsm.context import FSMContext

@router.message(Command("start"))
async def start(message: Message, state: FSMContext) -> None:
    await state.set_state(OnboardingSG.waiting_name)
    await message.answer("What's your name?")

@router.message(OnboardingSG.waiting_name)
async def got_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text)
    await state.set_state(OnboardingSG.waiting_age)
    await message.answer("How old?")
```

## FSMContext API

```python
class FSMContext:
    async def set_state(self, state: str | State | None = None) -> None
    async def get_state(self) -> str | None
    async def set_data(self, data: Mapping[str, Any]) -> None
    async def get_data(self) -> dict[str, Any]
    async def get_value(self, key: str, default: Any = None) -> Any   # 3.14+
    async def update_data(self, data=None, **kwargs) -> dict[str, Any]
    async def clear(self) -> None   # resets state=None AND data={}
```

## FSMStrategy — 5 values

Controls the `(chat_id, user_id, thread_id)` tuple fed into storage.

| Strategy | Key | Use case |
|---|---|---|
| `USER_IN_CHAT` (default) | `(chat_id, user_id, None)` | Standard per-user per-chat FSM |
| `CHAT` | `(chat_id, chat_id, None)` | One FSM per chat shared by all users (group-wide quiz) |
| `GLOBAL_USER` | `(user_id, user_id, None)` | Per-user global across all chats |
| `USER_IN_TOPIC` (3.0.0b7+) | `(chat_id, user_id, thread_id)` | Per-user per-chat per-forum-topic — essential if using forum topics |
| `CHAT_TOPIC` (3.2+) | `(chat_id, chat_id, thread_id)` | Per-chat per-topic, shared by all users in the topic |

Set at Dispatcher construction: `Dispatcher(storage=..., fsm_strategy=FSMStrategy.USER_IN_TOPIC)`.

## Storage backends

### MemoryStorage (dev only)

```python
from aiogram.fsm.storage.memory import MemoryStorage
storage = MemoryStorage()
```

In-process dict. Lost on restart. Unsuitable for production with multiple workers.

### RedisStorage (recommended)

```python
from aiogram.fsm.storage.redis import RedisStorage, DefaultKeyBuilder

storage = RedisStorage.from_url(
    "redis://localhost:6379/0",
    connection_kwargs={"decode_responses": False},
    key_builder=DefaultKeyBuilder(
        prefix="fsm",
        separator=":",
        with_bot_id=True,                 # required for multi-bot on same Redis
        with_business_connection_id=False,
        with_destiny=False,
    ),
    state_ttl=None,                        # seconds or None (no expiry)
    data_ttl=None,
)
# Or pass an existing redis.asyncio.Redis instance:
# RedisStorage(redis=client, ...)
```

Each state is stored as two Redis keys: `<prefix>:<...>:state` and `<prefix>:<...>:data`. TTL is optional per-key.

### MongoStorage (3.7+)

```python
from aiogram.fsm.storage.mongo import MongoStorage
storage = MongoStorage(client, db_name="aiogram_fsm", collection_name="states")
```

### Custom storage

Subclass `BaseStorage` and implement `set_state`, `get_state`, `set_data`, `get_data`, `close`.

## StorageKey & DefaultKeyBuilder

```python
@dataclass(frozen=True)
class StorageKey:
    bot_id: int
    chat_id: int
    user_id: int
    thread_id: int | None = None
    business_connection_id: str | None = None
    destiny: str = "default"
```

`destiny` separates namespaces within the same user/chat — e.g. Scenes use `destiny="scenes_history"`.

`DefaultKeyBuilder` formats the key:

```
<prefix>:<bot_id?>:<business_connection_id?>:<chat_id>:<thread_id?>:<user_id>:<destiny?>:<field>
```

Rules:
- `with_bot_id=True` is required when multiple bots share one Redis instance. Otherwise keys collide.
- `with_destiny=True` is required if you set `destiny != "default"` on any `StorageKey` — otherwise `ValueError` at build time.
- `with_business_connection_id=True` is required when handling business messages.

## Event isolation

Prevents two updates for the same FSM key from running handlers concurrently. Example: user spams the same button, both handlers would read the same state and write conflicting updates.

```python
from aiogram.fsm.storage.redis import RedisStorage

storage = RedisStorage.from_url("redis://localhost:6379/0")
events_isolation = storage.create_isolation()   # Redis SETNX lock, default 60s

dp = Dispatcher(
    storage=storage,
    events_isolation=events_isolation,
)
```

Without isolation: `DisabledEventIsolation` (default) — no locking, concurrent handlers can race.

`BaseEventIsolation.lock(key)` is an async context manager; aiogram uses it internally around handler calls when configured.

## Scenes framework (aiogram.fsm.scene)

Declarative FSM wrapper. Useful for multi-step wizards with branching.

```python
from aiogram.fsm.scene import Scene, SceneRegistry, on, After

class Step1(Scene, state="onboarding:1"):
    @on.message.enter()
    async def on_enter(self, message, state):
        await message.answer("Welcome! Send your name.")

    @on.message(F.text)
    async def on_name(self, message, state):
        await state.update_data(name=message.text)
        await self.wizard.goto(Step2)

class Step2(Scene, state="onboarding:2"):
    @on.message.enter()
    async def on_enter(self, message, state):
        await message.answer("How old?")

    @on.message(F.text)
    async def on_age(self, message, state):
        await state.update_data(age=int(message.text))
        data = await state.get_data()
        await message.answer(f"Hello {data['name']}, you are {data['age']}")
        await self.wizard.exit()

scene_registry = SceneRegistry(dp)
scene_registry.add(Step1, Step2)

# Entry point — start the first scene:
@router.message(Command("start"))
async def start(message, scenes):
    await scenes.enter(Step1)
```

`SceneWizard` methods:
- `goto(NextScene)` — push new scene on stack, run its `on_enter`.
- `back()` — pop current scene, re-enter previous. History stored in FSM destiny `"scenes_history"` (max 10 entries).
- `exit()` — leave the wizard entirely; clears state.
- `retake()` — re-enter current scene's `on_enter`.

`@on.<event>.enter()` / `.leave()` — per-scene lifecycle hooks.

`after=After.exit()` / `After.back()` — declarative transition annotations.

**3.26 fix**: middleware data (incl. Dishka container) is preserved across `goto`/`back` transitions.

### When to use Scenes vs plain FSM vs aiogram-dialog

| Complexity | Choice |
|---|---|
| 2–5 linear steps | Plain `StatesGroup` + per-state message handlers |
| Branching wizard with back/retake | Scenes |
| Multi-window UI, repeating widgets, paginated lists | aiogram-dialog 2.6+ |

## Inner vs outer middleware on observers

```python
# outer — runs BEFORE filter matching, sees every event reaching this router
router.message.outer_middleware(LoggingMiddleware())

# inner — runs AFTER filters match, wraps the handler call
router.message.middleware(AuthMiddleware())
```

Use outer for logging, language detection, access control. Use inner for per-handler data injection that's expensive to compute and shouldn't run if the event doesn't match any handler.

Parent router outer middleware is inherited by children automatically.

## Common gotchas

- `StateFilter` defaults to `None` when not specified on a handler. A handler without `StateFilter` only matches when `state=None`. Use `StateFilter("*")` to match any state.
- `CommandStart(deep_link=False)` before 3.27 accepted `/start payload` silently; 3.27+ rejects — if you rely on the old behavior, pass `deep_link=True` explicitly.
- Filter returning a dict: the dict merges into handler kwargs. Same-named keys in middleware data take precedence depending on order.
- `F.photo` is truthy for `list[PhotoSize]` — even a single photo. Don't check `len(message.photo) > 0`.
- `F.text` is `None` for non-text messages (photos, videos with no caption). For captioned media: `F.caption`.
- Multiple handlers in one observer: first match wins. `raise SkipHandler` to move to the next.
