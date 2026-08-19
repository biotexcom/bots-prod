# Dishka + FastAPI Integration

## Contents

- [Container Setup](#container-setup)
- [DishkaRoute vs Plain APIRouter](#dishkaroute-vs-plain-apirouter)
- [Depends() Functions and DI](#depends-functions-and-di)
- [Provider Scopes for API](#provider-scopes-for-api)
- [Testing API Endpoints](#testing-api-endpoints)
- [Router Assembly](#router-assembly)

## Container Setup

The container is created in the app factory lifespan and attached to the app via `setup_dishka()`:

```python
from dishka import make_async_container
from dishka.integrations.fastapi import FastapiProvider, setup_dishka

container = make_async_container(
    InfraProvider(),          # APP scope: Settings, Supabase, Bot, Redis
    ContactProvider(),        # REQUEST+APP scope: repos + protocols
    TraineeCardProvider(),    # REQUEST scope: services
    FastapiProvider(),        # always last — provides Request object
)
setup_dishka(container, app)
```

### What `setup_dishka` does

1. Stores container on `app.state.dishka_container`
2. Installs middleware that creates a REQUEST-scoped sub-container per HTTP request
3. Attaches the sub-container to `request.state.dishka_container`
4. Tears down the sub-container after the response

### Minimal provider set

The API process includes only providers used by its routes — not the full bot provider set. The bot process has ~15 providers; the API might only need 5-6. This reduces startup time and avoids importing unused modules.

```python
# Bot process (main.py) — full set
container = make_async_container(*get_libs_providers(), *get_all_providers())

# API process (api_main.py) — minimal set
container = make_async_container(
    *get_libs_providers(),          # InfraProvider, ManagerProvider, etc.
    CallStateProvider(),            # only what webhook routes need
    TraineeSessionProvider(),
    ContactProvider(),
    TraineeCardProvider(),
    FastapiProvider(),
)
```

## DishkaRoute vs Plain APIRouter

```python
# With DishkaRoute — FromDishka works
router = APIRouter(route_class=DishkaRoute)

@router.get("/items")
async def get_items(service: FromDishka[ItemService]) -> list[Item]:
    return await service.get_all()

# Without DishkaRoute — FromDishka silently becomes None
router = APIRouter()  # plain router

@router.get("/items")
async def get_items(service: FromDishka[ItemService]) -> list[Item]:
    # service is None here — no error, just broken
    return await service.get_all()  # AttributeError: 'NoneType' has no attribute 'get_all'
```

Use plain `APIRouter()` only for routes that need zero DI (health checks, static responses).

## Depends() Functions and DI

Dishka auto-injection only applies to endpoint functions on a DishkaRoute router. For `Depends()` functions, manually resolve from the container:

```python
async def _verify_secret(request: Request) -> None:
    """Webhook auth — resolve Settings manually from Dishka container."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    secret = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(secret, settings.call.unitalk_webhook_secret):
        raise HTTPException(status_code=403)


async def get_telegram_user(request: Request) -> TelegramUser:
    """Telegram initData auth — resolve Settings manually."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    raw = request.headers.get("Authorization", "")
    if not raw.startswith("tma "):
        raise HTTPException(status_code=401, detail="missing_init_data")
    return validate_init_data(raw[4:], settings.call.bot_token)
```

### Why not use FromDishka in Depends()?

`FromDishka[T]` is a type annotation hint that `DishkaRoute` intercepts during route resolution. Standard `Depends()` functions go through FastAPI's normal dependency injection, which doesn't know about Dishka. The two DI systems are separate — they coexist but don't merge.

## Provider Scopes for API

| Scope | Lifetime | Examples |
|-------|----------|----------|
| APP | Entire process | Settings, Supabase AsyncClient, Bot, Redis, httpx clients |
| REQUEST | Single HTTP request | Repositories, services, per-request state |

APP-scoped providers are created once at startup. REQUEST-scoped providers are created and destroyed per HTTP request by Dishka's middleware.

```python
class ContactProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def contact_repo(self, client: AsyncClient) -> AnyOf[ContactRepository, ContactReader, ContactWriter]:
        return ContactRepository(client)

    # APP scope override for webhook (stateless, no per-request lifecycle needed)
    @provide(scope=Scope.APP)
    def contact_by_id_reader(self, client: AsyncClient) -> ContactByIdReader:
        return ContactRepository(client)
```

## Testing API Endpoints

Use `TestClient` with a test container that overrides real providers:

```python
from dishka import make_async_container
from dishka.integrations.fastapi import setup_dishka
from httpx import ASGITransport, AsyncClient

@pytest_asyncio.fixture
async def test_app():
    app = FastAPI()
    app.include_router(webapp_router)

    container = make_async_container(TestProvider())
    setup_dishka(container, app)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client

    await container.close()
```

`TestProvider` provides mock implementations of all protocols the routes need. This tests the full HTTP path (serialization, auth, error handling) without real infrastructure.

## Router Assembly

Each domain gets its own router file. The app factory includes them:

```python
# call_bot/api/routes/webapp/__init__.py
router = APIRouter(prefix="/api/webapp", tags=["webapp"])
router.include_router(form_router)  # from form.py

# api_main.py
app.include_router(health_router)       # /health
app.include_router(unitalk_router)      # /webhook/unitalk
app.include_router(webapp_router)       # /api/webapp/form/...
```

`DishkaRoute` is set on the leaf routers (e.g., `form_router`), not on the parent assembly router. This keeps DI explicit per feature.
