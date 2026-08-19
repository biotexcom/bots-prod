# Middleware Patterns — Detailed Implementations

## aiogram middleware layers

**Outer middleware** — runs for ALL events, before filters:

```python
class DatabaseMiddleware(BaseMiddleware):
    def __init__(self, session_factory: async_sessionmaker) -> None:
        self.session_factory = session_factory

    async def __call__(self, handler, event: TelegramObject, data: dict[str, Any]) -> Any:
        async with self.session_factory() as session:
            data["session"] = session
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise

# Register on dp.update for all events
dp.update.outer_middleware(DatabaseMiddleware(session_factory))
```

**Inner middleware** — runs only when handler matched:

```python
class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, rate_limit: float = 0.5) -> None:
        self.rate_limit = rate_limit
        self._cache: dict[int, float] = {}

    async def __call__(self, handler, event: Message, data: dict[str, Any]) -> Any:
        user_id = event.from_user.id
        now = time.monotonic()
        if now - self._cache.get(user_id, 0) < self.rate_limit:
            return  # Short-circuit — don't call handler
        self._cache[user_id] = now
        return await handler(event, data)

# Register on specific router
router.message.middleware(ThrottlingMiddleware(rate_limit=1.0))
```

## ContextVar for request-scoped data

When you need request data deep in the call stack without passing through every function:

```python
from contextvars import ContextVar

@dataclass
class RequestContext:
    request_id: str = ""
    user_id: str | None = None
    start_time: float = 0.0

_request_ctx: ContextVar[RequestContext] = ContextVar("request_ctx")

# FastAPI middleware sets it
@app.middleware("http")
async def context_middleware(request: Request, call_next):
    ctx = RequestContext(request_id=str(uuid.uuid4()), start_time=time.perf_counter())
    token = _request_ctx.set(ctx)
    try:
        return await call_next(request)
    finally:
        _request_ctx.reset(token)

# Accessible ANYWHERE without passing through parameters
async def some_deep_service_function():
    ctx = _request_ctx.get()
    logger.info(f"[{ctx.request_id}] Processing...")
```

Use `request.state` when you have the Request object available.
Use `ContextVar` for deep utility/service code without Request access.
