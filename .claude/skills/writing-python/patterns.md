# Python Design Patterns for Backend Development (3.13–3.14)

## Contents

- [Overview](#overview)
- [Python 3.13–3.14 typing features for patterns](#python-313314-typing-features-for-patterns)
- [GoF Pattern 1: Strategy — swap algorithms at runtime](#gof-pattern-1-strategy-swap-algorithms-at-runtime)
- [GoF Pattern 2: State — behavior changes by internal state](#gof-pattern-2-state-behavior-changes-by-internal-state)
- [GoF Pattern 3: Observer — notify multiple listeners](#gof-pattern-3-observer-notify-multiple-listeners)
- [GoF Pattern 4: Factory Method — create without specifying class](#gof-pattern-4-factory-method-create-without-specifying-class)
- [GoF Pattern 5: Decorator — add behavior without modification](#gof-pattern-5-decorator-add-behavior-without-modification)

## Overview

Core philosophy: **start with functions, graduate to Protocol-based classes only when you need
state or multiple methods**. Every pattern uses Python's native strengths — first-class functions,
Protocol, dataclasses, context managers, decorators — not Java/C# class hierarchies.

For SOLID principles and anti-patterns → read `patterns-solid-and-antipatterns.md`
For real-world pattern combinations → read `patterns-combinations.md`

## Python 3.13–3.14 typing features for patterns

```python
# 3.12+ generic syntax — no TypeVar imports
class Repository[T](Protocol):
    async def get(self, id: str) -> T | None: ...
    async def save(self, entity: T) -> T: ...

# Type aliases (lazy-evaluated)
type EntityId = UUID | int | str
type Handler[T] = Callable[[T], Awaitable[None]]

# 3.13: TypeIs — narrows types in BOTH branches (PEP 742)
from typing import TypeIs
def is_admin(user: User | Guest) -> TypeIs[User]:
    return isinstance(user, User) and user.role == "admin"
# if is_admin(u): u is User; else: u is Guest

# 3.13: ReadOnly — immutable TypedDict fields (PEP 705)
from typing import ReadOnly
class Settings(TypedDict):
    db_url: ReadOnly[str]    # type checker prevents mutation
    debug: bool              # mutable

# 3.13: Type parameter defaults — simplify generic Protocols (PEP 696)
class Cache[K = str, V = Any]: ...
cache: Cache       # defaults to Cache[str, Any]
cache2: Cache[int] # Cache[int, Any]

# 3.13: copy.replace() — immutable updates via __replace__ protocol
from copy import replace
updated = replace(config, timeout=60)  # dataclass, namedtuple, datetime
# Custom classes: define __replace__(**changes) to support copy.replace()

# 3.14: io.Reader[T] / io.Writer[T] — generic stdlib Protocols for I/O
from io import Reader, Writer
def process(source: Reader[str]) -> None: ...  # replaces typing.IO

# 3.14: functools.Placeholder — positional holes in partial()
from functools import partial, Placeholder
div_by_two = partial(operator.truediv, Placeholder, 2)

# 3.14: deferred annotations (PEP 649) — forward refs work without quotes
# No need for from __future__ import annotations — it's the default behavior
```

**Protocol vs ABC**: Protocol = structural subtyping (default for all interfaces). ABC = only when
sharing implementation logic. **dataclass vs Pydantic**: dataclass for internal models, Pydantic
at API boundaries for validation. **Self** (3.11+) for fluent interfaces. **@override** (3.12)
catches refactoring errors. **warnings.deprecated** (3.13) for deprecation markers.
**concurrent.interpreters** (3.14) for Actor-model parallelism → see Pattern 11.

## GoF Pattern 1: Strategy — swap algorithms at runtime

Three approaches, simplest to most structured:

**A) First-class functions (default choice — single-method, stateless):**

```python
type AIStrategy = Callable[[str], Awaitable[str]]

async def openai_complete(prompt: str) -> str: ...
async def claude_complete(prompt: str) -> str: ...

provider: AIStrategy = openai_complete
result = await provider("Summarize this...")
```

**B) Dict of callables (config-driven selection):**

```python
CHANNELS: dict[str, Callable[[str, str], Awaitable[None]]] = {
    "email": send_email, "sms": send_sms, "telegram": send_telegram,
}
await CHANNELS[channel](user_id, message)
```

**C) Protocol classes (multi-method strategies with state):**

```python
class PaymentProcessor(Protocol):
    async def charge(self, amount: Decimal, token: str) -> str: ...
    async def refund(self, transaction_id: str) -> bool: ...
```

**When**: Functions for single-method. Dict when config-driven. Protocol when multiple methods + state.
**Don't**: Create single-method Strategy classes. Use Strategy for ≤2 options — just use if/else.

## GoF Pattern 2: State — behavior changes by internal state

**Enum + dict dispatch (preferred):**

```python
class OrderStatus(Enum):
    PENDING = auto(); PAID = auto(); SHIPPED = auto(); CANCELLED = auto()

TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING:  {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID:     {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED:  {OrderStatus.DELIVERED},
}

@dataclass
class Order:
    status: OrderStatus = OrderStatus.PENDING
    def transition(self, new: OrderStatus) -> None:
        if new not in TRANSITIONS[self.status]:
            raise ValueError(f"Cannot {self.status} → {new}")
        self.status = new
```

**aiogram FSM — real State pattern in bots:**

```python
class OnboardingForm(StatesGroup):
    name = State()
    company = State()

@router.message(OnboardingForm.name)
async def process_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text)
    await state.set_state(OnboardingForm.company)
```

**Don't**: Use State for <3 states — just if/else.

## GoF Pattern 3: Observer — notify multiple listeners

**Async event bus:**

```python
@dataclass
class AsyncEventBus:
    _handlers: dict[str, list[Callable[..., Awaitable]]] = field(default_factory=dict)

    def on(self, event: str, handler: Callable[..., Awaitable]) -> None:
        self._handlers.setdefault(event, []).append(handler)

    async def emit(self, event: str, *args, **kwargs) -> None:
        await asyncio.gather(*(h(*args, **kwargs) for h in self._handlers.get(event, [])))
```

**Don't**: Use observer for 1–2 handlers — call directly. For guaranteed delivery → use message broker.

## GoF Pattern 4: Factory Method — create without specifying class

**Dict of constructors (primary approach):**

```python
FORMATTERS: dict[str, type[MessageFormatter]] = {
    "html": HTMLFormatter, "markdown": MarkdownFormatter, "plain": PlainFormatter,
}
formatter = FORMATTERS["html"]()
```

**@classmethod factories — alternative constructors:**

```python
@dataclass
class Config:
    host: str; port: int; timeout: float = 30.0

    @classmethod
    def from_env(cls) -> "Config":
        return cls(host=os.environ["HOST"], port=int(os.environ["PORT"]))
```

**Async factory** — since `__init__` can't be async:

```python
class DatabasePool:
    @classmethod
    async def create(cls, dsn: str) -> "DatabasePool":
        pool = await asyncpg.create_pool(dsn)
        return cls(pool)
```

**Don't**: Abstract Factory in Python — never needed. Factory for 1–2 simple classes.

## GoF Pattern 5: Decorator — add behavior without modification

Always use `@functools.wraps`. Python's `@decorator` syntax IS the GoF Decorator pattern.

**Async retry decorator:**

```python
def async_retry(max_attempts: int = 3, delay: float = 1.0):
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    if attempt < max_attempts:
                        await asyncio.sleep(delay * attempt)
            raise last_exc
        return wrapper
    return decorator
```

**Production**: Use `tenacity` library over hand-rolled retries.
**Don't**: Stack >3–4 decorators. Hide business logic in decorators.
