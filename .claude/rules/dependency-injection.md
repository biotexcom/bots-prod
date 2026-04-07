# Dependency Injection (Dishka)
For Dishka API details, use Context7: `resolve-library-id` → `query-docs` for `dishka`.
For DI patterns (manual, FastAPI, aiogram, Dishka comparison): `~/.claude/skills/python-layered-architecture/references/dependency-injection.md`
## CRITICAL
1. **APP scope** — shared long-lived resources: `Settings`, `asyncpg.Pool`, `AsyncClient` (Supabase, visa_bot only), HTTP clients
2. **REQUEST scope** — per-request: repositories, services; created and destroyed each request
3. **`auto_inject=True`** — use `FromDishka[ServiceType]` in handler signatures; never resolve manually
## HIGH
4. **`yield` for lifecycle** — ALL APP-scoped resources use `yield` in provider for consistent lifecycle management. Even if cleanup happens elsewhere (e.g. dp.shutdown), `yield` makes the contract explicit
5. **Never `container.get()` in business code** — only in composition root (startup); use injection everywhere else
6. **Two-level provider assembly** — `libs/providers/`: `InfraProvider` (APP: Settings, asyncpg.Pool, Supabase AsyncClient, Bot, Redis), `GoogleSheetsProvider` (APP: GoogleSheetsClient). `call_bot/providers/`: domain providers auto-discovered via `get_all_providers()`, including `ManagerProvider` (REQUEST: repo + 7 protocols). Container: `make_async_container(*get_libs_providers(), *get_all_providers())`. New call_bot provider = new file in `call_bot/providers/`, zero edits elsewhere. call_bot repos receive `Pool`, visa_bot repos receive `AsyncClient`. Manager protocols stay in `libs/repositories/protocols.py` (shared by middleware)
## MEDIUM
7. **Test overrides** — create `TestProvider` that replaces real providers with in-memory implementations
8. **No circular providers** — if A needs B and B needs A, introduce a coordinator or split responsibilities
9. **`AnyOf` for Protocol aliases** — `ContactProvider` returns `AnyOf[ContactRepository, ContactReader, ContactWriter]` from single `@provide` method
10. **`StorageProvider` key builder** — `DefaultKeyBuilder(with_destiny=True, with_bot_id=True)` — namespaces Redis keys per bot ID
11. **RedisTraineeSession + RedisCallState** — both APP scope, injected with shared Redis from `InfraProvider`. `TraineeSessionProvider` provides `RedisTraineeSession`, `CallStateProvider` provides `RedisCallState`. Both are stateless wrappers — one instance shared across all requests
12. **ContactByIdReader at two scopes** — `ContactProvider` provides `ContactByIdReader` at APP scope (for webhook, stateless) and full `ContactRepository` at REQUEST scope (for handlers). Two `@provide` methods, different scopes
13. **TraineeCardProvider** — REQUEST scope: `TraineeCardService` → `CardDataFetcher`. Collects `CardData` from 4 sources (Contact repo, ContactPhoneReader, RedisCallState, RedisTraineeSession)
13a. **CallServiceProvider** — REQUEST scope: `CallService` → `AnyOf[CallService, ContactCaller, CallHistoryRefresher]`. 7 deps (UnitalkService, RedisCallState, RedisTraineeSession, ContactCallMarker, ContactByIdReader, CardDataFetcher, GoogleSheetsClient)
13b. **SheetsReportProvider** — REQUEST scope: `SheetsReportService` → `AnyOf[SheetsReportService, DispositionReporter]`. 4 deps (GoogleSheetsClient, ManagerSpreadsheetWriter, Settings, ManagerRoleReader)
14. **FastAPI Dishka integration** — `api_main.py` uses `DishkaRoute` on `APIRouter` (auto-injection without `@inject`), `FastapiProvider()` in container (provides `Request`), `setup_dishka(container, app)` for middleware. Provider set: `InfraProvider` + `CallState/TraineeSession/Contact/TraineeCard/ContactPhone/ContactForm` providers. `_verify_secret` dependency resolves `Settings` manually from `request.state.dishka_container` (Dishka only injects endpoints, not `Depends()` functions)
14a. **ContactPhoneProvider** — REQUEST scope: `ContactPhoneRepository` → `AnyOf[ContactPhoneReader, ContactPhoneWriter, ContactPhoneChecker, ContactPhoneBulkWriter]`. Supabase CRUD for contact_phones table
14b. **ContactFormProvider** — REQUEST scope: `ContactFormService` → `AnyOf[FormReader, FormWriter]`. 4 deps: ContactByIdReader, ContactFieldUpdater, ContactPhoneReader, ContactPhoneWriter
15. **OcrInfraProvider in libs** — `libs/providers/ocr.py`: TextractService, GeminiService, OcrPipeline at APP scope (shared between domains). Domain recognizers (`call_bot/providers/ocr.py`: CallPassportRecognizer, `visa_bot/providers/ocr.py`: VisaPassportRecognizer) inject shared OcrPipeline + GeminiService. `visa_bot/providers/add_girl.py`: AddGirlService at REQUEST scope
16. **Container in startup handlers** — `dp["dishka_container"] = container` in `main.py` exposes container to `router.startup()` handlers. Dishka middleware only injects during update handling, NOT during startup/shutdown events. Startup handlers access via `kwargs["dispatcher"]["dishka_container"]`
