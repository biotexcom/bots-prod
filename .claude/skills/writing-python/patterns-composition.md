# GoF patterns 6-10 — chain, facade, builder, adapter, singleton

## Contents

- [GoF Pattern 6: Chain of Responsibility — handler pipeline](#gof-pattern-6-chain-of-responsibility-handler-pipeline)
- [GoF Pattern 7: Facade — simplified interface to subsystem](#gof-pattern-7-facade-simplified-interface-to-subsystem)
- [GoF Pattern 8: Builder — step-by-step construction](#gof-pattern-8-builder-step-by-step-construction)
- [GoF Pattern 9: Adapter — wrap external APIs to match your interface](#gof-pattern-9-adapter-wrap-external-apis-to-match-your-interface)
- [GoF Pattern 10: Singleton — single instance](#gof-pattern-10-singleton-single-instance)

## GoF Pattern 6: Chain of Responsibility — handler pipeline

aiogram and FastAPI middleware ARE Chain of Responsibility. Each middleware calls `await handler(event, data)` to pass to next link, or returns to short-circuit.

**A) Function-based middleware (preferred — simpler, no classes needed):**

```python
type Next = Callable[[dict], Awaitable[dict]]
type Middleware = Callable[[dict, Next], Awaitable[dict]]

def signature_middleware(secret: str) -> Middleware:
    """Closure captures config — no class needed."""
    async def middleware(ctx: dict, nxt: Next) -> dict:
        if not verify_hmac(ctx["body"], ctx["signature"], secret):
            raise SignatureError("Invalid signature")
        return await nxt(ctx)
    return middleware

async def parsing_middleware(ctx: dict, nxt: Next) -> dict:
    ctx["payload"] = json.loads(ctx["body"])
    return await nxt(ctx)

def routing_middleware(handlers: dict[str, Callable]) -> Middleware:
    async def middleware(ctx: dict, nxt: Next) -> dict:
        handler = handlers.get(ctx["payload"]["event"])
        if not handler:
            raise UnknownEventError(ctx["payload"]["event"])
        ctx["result"] = await handler(ctx["payload"])
        return await nxt(ctx)
    return middleware
```

**B) Pipeline runner — composes middleware into a chain:**

```python
@dataclass
class Pipeline:
    _middlewares: list[Middleware] = field(default_factory=list)

    def use(self, mw: Middleware) -> "Pipeline":
        self._middlewares.append(mw)
        return self

    async def execute(self, ctx: dict) -> dict:
        async def terminal(c: dict) -> dict:
            return c
        chain = terminal
        for mw in reversed(self._middlewares):
            prev = chain
            chain = lambda c, m=mw, n=prev: m(c, n)
        return await chain(ctx)

# Usage:
pipe = Pipeline()
pipe.use(signature_middleware(secret="s3cret"))
pipe.use(parsing_middleware)
pipe.use(routing_middleware({"push": handle_push, "pr": handle_pr}))
result = await pipe.execute({"body": raw, "signature": sig})
```

The key insight: each middleware is a plain function. Use closures (factory functions) when
middleware needs configuration — this avoids creating classes just to hold one config value.

**Don't**: Roll own pipeline when framework provides middleware. Use CoR for <3 handlers.

## GoF Pattern 7: Facade — simplified interface to subsystem

```python
class CRMFacade:
    def __init__(self, db: DatabaseRepo, email: EmailService, crm: ExternalCRM) -> None:
        self._db = db; self._email = email; self._crm = crm

    async def create_customer(self, data: CustomerCreate) -> Customer:
        customer = await self._db.customers.create(data)
        await self._crm.sync_customer(customer)
        await self._email.send_welcome(customer.email)
        return customer
```

**Don't**: Facade a single service. Create "God Facades" with 30+ methods — split by domain.

## GoF Pattern 8: Builder — step-by-step construction

Python rarely needs Builder. Keyword args + dataclass defaults cover 80% of cases.

**When Builder IS useful — aiogram keyboards:**

```python
builder = InlineKeyboardBuilder()
for i in range(1, 11):
    builder.button(text=f"Set {i}", callback_data=f"set:{i}")
builder.adjust(3, 2)
markup = builder.as_markup()
```

**Don't**: Builder class for <5 params without interdependencies.

## GoF Pattern 9: Adapter — wrap external APIs to match your interface

Adapter is essential when integrating third-party services. Your domain defines the
Protocol it needs; the adapter translates the external API to match.

**Wrapping an external payment API:**

```python
# Your domain Protocol — what your code expects
class PaymentGateway(Protocol):
    async def charge(self, amount: Decimal, currency: str) -> str: ...
    async def refund(self, tx_id: str) -> bool: ...

# Adapter — translates Stripe's API to your Protocol
class StripeAdapter:
    def __init__(self, client: stripe.AsyncClient) -> None:
        self._client = client

    async def charge(self, amount: Decimal, currency: str) -> str:
        intent = await self._client.payment_intents.create(
            amount=int(amount * 100), currency=currency,
        )
        return intent.id

    async def refund(self, tx_id: str) -> bool:
        r = await self._client.refunds.create(payment_intent=tx_id)
        return r.status == "succeeded"

# Tomorrow switch to another provider — just write a new adapter
class YookassaAdapter:
    def __init__(self, client: YookassaClient) -> None:
        self._client = client

    async def charge(self, amount: Decimal, currency: str) -> str: ...
    async def refund(self, tx_id: str) -> bool: ...
```

**When**: Integrating external APIs, wrapping legacy code, or making incompatible interfaces work together.
**Don't**: Adapter for your own code — just refactor the interface directly.

## GoF Pattern 10: Singleton — single instance

**Modules ARE Python's singleton.** Module code runs once, cached in `sys.modules`.

**Don't**: Use `__new__` override — hidden global state, breaks testing.
**Better**: Dependency injection with app-scoped lifecycle via dishka:

```python
from dishka import Provider, Scope, provide, make_async_container

class InfraProvider(Provider):
    @provide(scope=Scope.APP)  # created once, lives for app lifetime
    async def get_pool(self) -> AsyncGenerator[asyncpg.Pool, None]:
        pool = await asyncpg.create_pool(dsn)
        yield pool
        await pool.close()

    @provide(scope=Scope.APP)
    def get_config(self) -> Config:
        return Config.from_env()

    @provide(scope=Scope.REQUEST)  # new instance per request
    async def get_repo(self, pool: asyncpg.Pool) -> UserRepository:
        return PostgresUserRepository(pool)

# In FastAPI:
from dishka.integrations.fastapi import setup_dishka, FromDishka

@router.get("/users/{user_id}")
async def get_user(user_id: int, service: FromDishka[UserService]) -> UserResponse:
    return await service.get_by_id(user_id)

container = make_async_container(InfraProvider())
setup_dishka(container, app)
```

Only DB pools, config objects, and Bot instances are genuine singleton candidates.
Use `Scope.APP` for singletons, `Scope.REQUEST` for per-request objects. Manual DI
(passing deps via constructors) is fine until you have 5+ services with deep dependency trees.
