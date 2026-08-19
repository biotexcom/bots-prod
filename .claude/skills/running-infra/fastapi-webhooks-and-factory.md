# Webhook endpoints, the app factory and the decision framework

## Pattern 6: Webhook Endpoints

Webhooks differ from user-facing APIs in error handling philosophy. A retryable failure (Redis/DB down) must return 500 so the sender retries. A non-critical failure (card render) returns 200 — the core data is already saved.

```python
@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_webhook(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    bot: FromDishka[Bot],
) -> Response:
    try:
        await call_state.set_result(payload.call_id, payload.state)
    except (ConnectionError, TimeoutError):
        logger.exception("webhook_redis_failure", call_id=payload.call_id)
        return Response(status_code=500)  # sender retries

    # Best-effort: card render failure is not worth a retry
    try:
        await _render_card(bot, payload)
    except Exception:
        logger.exception("webhook_render_failure", call_id=payload.call_id)

    return Response(status_code=200)
```

Key differences from user-facing endpoints:
- Return `Response(status_code=N)` directly — no response_model, no JSON body needed
- 500 = "retry this webhook", 200 = "I got it, stop sending"
- `dependencies=[Depends(_verify_secret)]` for header-based auth (X-Webhook-Secret)
- `RequestValidationError` handler returns 200 (malformed payloads shouldn't cause infinite retries)

## Pattern 7: App Factory

The FastAPI app factory sets up Dishka, routes, error handlers, and lifespan in one place:

```python
def create_app() -> FastAPI:
    app = FastAPI(lifespan=_lifespan, docs_url=None, redoc_url=None)

    # Routes — each domain gets its own router
    app.include_router(health_router)
    app.include_router(unitalk_router)
    app.include_router(webapp_router)

    # Webhook-specific: swallow malformed payloads
    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        return JSONResponse({"ok": True}, status_code=200)

    return app

@asynccontextmanager
async def _lifespan(app: FastAPI):
    container = make_async_container(
        *get_libs_providers(),
        ContactProvider(),
        # ... only providers needed by API routes
        FastapiProvider(),  # always last — provides Request to Dishka
    )
    setup_dishka(container, app)

    bot = await container.get(Bot)
    setup_telegram_error_handler(bot, settings.call.chat_id, settings.call.error_topic_id)

    yield

    await container.close()
```

Key rules:
- **Minimal provider set** — only include providers used by API routes, not the full bot provider set
- `FastapiProvider()` always last — it bridges FastAPI's `Request` into Dishka's container
- `setup_dishka(container, app)` installs middleware that creates/destroys REQUEST scope per HTTP request
- Container cleanup in lifespan `yield` — ensures connections close on shutdown
- `docs_url=None` in production — no Swagger UI exposed

## Decision Framework

1. **New read endpoint** -> Pattern 1 (DishkaRoute) + Pattern 3 (response_model + from_attributes)
2. **New write endpoint** -> Pattern 1 + Pattern 5 (convert schemas to domain types)
3. **New webhook endpoint** -> Pattern 6 (500 for retryable, 200 for best-effort)
4. **Need DI in a Depends() function** -> Pattern 2 (request.state.dishka_container)
5. **New domain error** -> Pattern 4 (catch in route, HTTPException from None)
6. **New API route file** -> Add router to app factory (Pattern 7), use DishkaRoute

## Detailed References

- `fastapi-dishka-integration.md` — container setup, provider scopes, DishkaRoute internals, testing
- `fastapi-validation-patterns.md` — Pydantic v2 field_validator, custom error codes, ConfigDict options
