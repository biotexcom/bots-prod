# FastAPI Patterns for Dishka DI Projects

## Contents

- [Pattern 1: DishkaRoute Endpoint](#pattern-1-dishkaroute-endpoint)
- [Pattern 2: Depends() Escape Hatch](#pattern-2-depends-escape-hatch)
- [Pattern 3: response_model + from_attributes](#pattern-3-response-model-from-attributes)
- [Pattern 4: Domain Exceptions to HTTPException](#pattern-4-domain-exceptions-to-httpexception)
- [Pattern 5: Write Endpoints (PUT/POST)](#pattern-5-write-endpoints-putpost)

This project uses Dishka for dependency injection instead of FastAPI's built-in `Depends()`. The two systems coexist but have different injection rules. Getting this wrong means silent `None` injections or runtime errors.

For Dishka DI fundamentals (scopes, providers, AnyOf) -> see `.claude/skills/writing-python/layers-dependency-injection.md`
For error handling patterns (exception hierarchies, chaining) -> see `.claude/skills/writing-python/errors.md`
For detailed Dishka+FastAPI wiring -> read `fastapi-dishka-integration.md`
For validation patterns -> read `fastapi-validation-patterns.md`

## Pattern 1: DishkaRoute Endpoint

The core pattern. `DishkaRoute` on the router enables auto-injection of `FromDishka[Type]` in endpoint signatures — no `@inject` decorator needed.

```python
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends

router = APIRouter(route_class=DishkaRoute)

@router.get("/form/{contact_id}", response_model=FormResponse)
async def get_form(
    contact_id: int,                          # path param — FastAPI
    user: TelegramUser = Depends(get_user),   # auth — FastAPI Depends
    form_reader: FromDishka[FormReader],       # DI — Dishka auto-injects
) -> FormData:
    return await form_reader.get_form(contact_id, telegram_id=user.id)
```

Key rules:
- `FromDishka[Protocol]` — always inject protocols, never concrete classes
- FastAPI params (path, query, body, Depends) and Dishka params coexist in the same signature
- Return a frozen dataclass from service; `response_model` + `from_attributes=True` serializes it
- **Endpoints have zero business logic** — the only things a route handler does: (1) parse input (FastAPI handles this), (2) convert API schema to domain types if needed, (3) call one service method, (4) catch domain exceptions -> HTTPException, (5) return. If an endpoint has conditionals, loops, multiple service calls, data transformation, or validation beyond Pydantic — that logic belongs in a service. The route is a thin HTTP adapter, nothing more

**Don't**: Put `FromDishka` on a plain `APIRouter()` without `route_class=DishkaRoute` — params will be `None`.
**Don't**: Put business logic in routes — no `if/else` branching on data, no loops, no multi-step orchestration. Extract a service.

## Pattern 2: Depends() Escape Hatch

Dishka only auto-injects endpoint function parameters. `Depends()` functions do NOT get injection. To access DI inside a dependency, resolve manually from the request's container:

```python
async def get_telegram_user(request: Request) -> TelegramUser:
    settings: Settings = await request.state.dishka_container.get(Settings)
    # ... validate initData using settings.bot_token ...
    return user
```

This is necessary because Dishka middleware attaches the container to `request.state.dishka_container`, but only the route handler (via `DishkaRoute`) gets automatic parameter injection.

**When**: Auth dependencies, webhook secret verification, any reusable `Depends()` that needs config or services.

**Don't**: Try to use `FromDishka` inside a `Depends()` function — it won't work. Don't store resolved services on module-level variables either.

## Pattern 3: response_model + from_attributes

Service layer returns frozen dataclasses. API layer needs JSON. Bridge them with `from_attributes=True` on the response schema:

```python
# Service layer — frozen dataclass (no Pydantic dependency)
@dataclass(frozen=True, slots=True)
class FormData:
    name: str | None = None
    age: int | None = None
    phones: list[PhoneData] = field(default_factory=list)

# API layer — Pydantic schema that reads dataclass attributes
class PhoneResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    id: int
    phone: str
    is_primary: bool

class FormResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    name: str | None = None
    age: int | None = None
    phones: list[PhoneResponse] = []

# Route — just return the dataclass, FastAPI does the rest
@router.get("/form/{contact_id}", response_model=FormResponse)
async def get_form(...) -> FormData:
    return await form_reader.get_form(contact_id, telegram_id=user.id)
```

How it works: FastAPI sees `response_model=FormResponse`, calls `FormResponse.model_validate(result, from_attributes=True)` on the returned dataclass. Pydantic reads attributes (not dict keys) because `from_attributes=True`. Nested dataclasses (`PhoneData` -> `PhoneResponse`) convert automatically if the nested schema also has `from_attributes=True`.

**When**: Any GET endpoint that returns service-layer data. This is the standard pattern for read endpoints.

**Don't**: Use `from_attributes` on request body schemas (`FormUpdateRequest`) — those parse from JSON dicts, not dataclass attributes. Don't return Pydantic models from services — that leaks API concerns into the service layer.

## Pattern 4: Domain Exceptions to HTTPException

Route handlers catch domain-specific exceptions and convert them to HTTP error responses. Use `from None` to hide internal tracebacks from the client:

```python
from call_bot.errors import ContactNotFoundError, AccessDeniedError

@router.get("/form/{contact_id}", response_model=FormResponse)
async def get_form(
    contact_id: int,
    user: TelegramUser = Depends(get_telegram_user),
    form_reader: FromDishka[FormReader],
) -> FormData:
    try:
        return await form_reader.get_form(contact_id, telegram_id=user.id)
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except AccessDeniedError:
        raise HTTPException(status_code=403, detail="access_denied") from None
```

Error code conventions:
- `detail` is a string error code (`"contact_not_found"`), not a human-readable message
- Frontend resolves codes to the user's language — no bilingual text in API responses
- 401 for auth failures, 403 for access denied, 404 for not found, 422 for validation
- Service raises domain exceptions; route converts to HTTP. Service never imports `HTTPException`

**Don't**: Catch `Exception` broadly — let unexpected errors propagate to middleware. Don't put error messages in `detail` — use codes. Don't raise `HTTPException` inside services.

## Pattern 5: Write Endpoints (PUT/POST)

Write endpoints receive a Pydantic request body, convert API schemas to domain types before calling the service, then return a simple success response:

```python
@router.put("/form/{contact_id}")
async def update_form(
    contact_id: int,
    body: FormUpdateRequest,                  # Pydantic validates on parse
    user: TelegramUser = Depends(get_telegram_user),
    form_writer: FromDishka[FormWriter],
) -> dict[str, bool]:
    # Convert API types to domain types — no schema leakage into service
    phones = [
        PhoneUpdate(
            phone=p.phone,
            country_code=p.country_code,
            is_primary=p.is_primary,
        )
        for p in body.phones
    ]
    try:
        await form_writer.update_form(
            contact_id,
            telegram_id=user.id,
            name=body.name,
            phones=phones,
        )
    except ContactNotFoundError:
        raise HTTPException(status_code=404, detail="contact_not_found") from None
    except PhoneValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from None
    return {"ok": True}
```

The conversion step (`PhoneInput` -> `PhoneUpdate` frozen dataclass) is important: it prevents Pydantic API schemas from leaking into the service layer. Services accept primitives and domain types only.

**Don't**: Pass `body` (a Pydantic schema) directly to a service method. Don't return the updated entity on PUT unless the client needs it — `{"ok": True}` is simpler and avoids an extra DB read.
