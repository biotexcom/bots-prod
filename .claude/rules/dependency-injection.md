# Dependency Injection (Dishka)
## CRITICAL
1. **APP scope** — shared long-lived resources: `Settings`, `asyncpg.Pool`, HTTP clients, `Bot`, `Redis`.
2. **REQUEST scope** — per-request: repositories, services; created and destroyed each request.
3. **`auto_inject=True`** — use `FromDishka[ServiceType]` in handler signatures; never resolve manually.
## HIGH
4. **`yield` for lifecycle** — ALL APP-scoped resources use `yield` in provider for consistent lifecycle. Even if cleanup happens elsewhere (e.g. `dp.shutdown`), `yield` makes the contract explicit.
5. **Never `container.get()` in business code** — only in composition root (startup); use injection everywhere else.
6. **Two-level provider assembly** — `libs/providers/`: `InfraProvider` (APP: `Settings`, `asyncpg.Pool`, `Bot`, `Redis`). Domain providers in `apps/call_bot/providers/` and `apps/potential/providers/` auto-discovered via `get_all_providers()`. Container: `make_async_container(*get_libs_providers(), *get_all_providers(), *get_potential_providers())`. New domain provider = new file in the matching `providers/` directory, zero edits elsewhere.
## MEDIUM
7. **Test overrides** — `TestProvider` replaces real providers with in-memory implementations.
8. **No circular providers** — if A needs B and B needs A, introduce a coordinator or split responsibilities.
9. **`AnyOf` for Protocol aliases** — single `@provide` returns `AnyOf[ConcreteRepo, *NarrowProtocols]`. Handlers inject only the slice they need.
10. **`StorageProvider` key builder** — `DefaultKeyBuilder(with_destiny=True, with_bot_id=True)` namespaces Redis keys per bot ID.
11. **Same Protocol at two scopes is allowed** — e.g. `ContactByIdReader` provided at APP scope (for stateless webhook) and full `ContactRepository` at REQUEST scope (for handlers). Two `@provide` methods, different scopes.
12. **FastAPI Dishka integration** — `main.py` uses `DishkaRoute` on `APIRouter` (auto-injection without `@inject`), `FastapiProvider()` in container, `setup_dishka(container, app)` for middleware. `_verify_secret` dependency resolves `Settings` manually from `request.state.dishka_container` — Dishka only injects endpoints, not `Depends()` functions.
13. **Container in startup handlers** — `dp["dishka_container"] = container` exposes container to `router.startup()` handlers. Dishka middleware only injects during update handling, NOT during startup/shutdown events. Startup handlers access via `kwargs["dispatcher"]["dishka_container"]`.
14. **Service-with-narrow-Protocols pattern** — REQUEST-scope provider returns one service instance via `AnyOf[Service, *NarrowProtocols]`. Each narrow Protocol covers one use-case method (or a tightly-coupled small group sharing one trainee-facing surface). `__slots__` on every service. Handlers inject only the slice they need — keeps DI surface minimal, makes test mocks narrow.
15. **LLM provider** — single `ClaudeSonnet46LLMNormalizer` instance at APP scope, exposed as `AnyOf[LLMNormalizer, ClaudeSonnet46LLMNormalizer]`. Consumers inject the `LLMNormalizer` Protocol; tests mock with `AsyncMock(spec=ClaudeSonnet46LLMNormalizer)` via `@runtime_checkable`. Reads `Settings.anthropic_api_key`; raises `ValueError` at first resolution if empty. Wraps `anthropic.AsyncAnthropic` with `messages.parse(output_format=NormalizedResult)` for native Pydantic structured output, `cache_control={"type":"ephemeral"}` on system prompt for prompt caching, `asyncio.Semaphore(5)` for concurrency cap. Alternative concrete adapters (e.g. `OpusNormalizer`) wire in the same provider without touching consumers.
