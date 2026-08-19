# Event-Driven Architecture — Domain Events + Async Event Bus

Services publish domain events, handlers subscribe. Decouples side effects from core logic.

## Domain events as frozen dataclasses

```python
@dataclass(frozen=True)
class DomainEvent:
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))

@dataclass(frozen=True)
class UserRegistered(DomainEvent):
    user_id: int = 0
    email: str = ""

@dataclass(frozen=True)
class OrderPlaced(DomainEvent):
    order_id: str = ""
    user_id: int = 0
    total: Decimal = Decimal("0")
```

## Type-safe async event bus

```python
type EventHandler[E] = Callable[[E], Awaitable[None]]

class AsyncEventBus:
    def __init__(self) -> None:
        self._handlers: dict[type[DomainEvent], list[EventHandler]] = defaultdict(list)

    def subscribe[E: DomainEvent](self, event_type: type[E], handler: EventHandler[E]) -> None:
        self._handlers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        handlers = self._handlers.get(type(event), [])
        results = await asyncio.gather(
            *(self._safe_call(h, event) for h in handlers), return_exceptions=True,
        )
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Handler {handlers[i].__qualname__} failed: {result}")

    async def _safe_call(self, handler: EventHandler, event: DomainEvent) -> None:
        try:
            await asyncio.wait_for(handler(event), timeout=30.0)
        except asyncio.TimeoutError:
            logger.error(f"Handler timed out for {type(event).__name__}")
```

## Service publishes events

```python
class UserService:
    def __init__(self, repo: UserRepository, events: AsyncEventBus) -> None:
        self._repo = repo
        self._events = events

    async def register(self, username: str, email: str) -> User:
        saved = await self._repo.add(User(username=username, email=email))
        await self._events.publish(UserRegistered(user_id=saved.id, email=email))
        return saved

# Wire at startup
bus = AsyncEventBus()
bus.subscribe(UserRegistered, send_welcome_email)
bus.subscribe(UserRegistered, create_default_workspace)
bus.subscribe(UserRegistered, track_analytics)
```

## When events vs direct calls

**Direct calls**: Core business flow that must be transactional (create order → reserve stock).
**Events**: Side effects where consumers are independent (email, logging, analytics, cache).
**External brokers**: Cross-service boundaries, guaranteed delivery, high throughput (>1K events/sec).
