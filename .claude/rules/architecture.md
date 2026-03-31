# Architecture (Layered)
Before creating modules or deciding where code belongs, read the skills:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/` (layers, UoW, events, DI, middleware)
For design patterns (GoF, SOLID): see `patterns.md`
For project file map: see `project-structure.md`
## CRITICAL
1. **Handler/Dialog → Service → Repository** — dependencies point DOWN only; never import upward
2. **Service returns frozen dataclass** — immutable business results with `@dataclass(frozen=True, slots=True)`
3. **Repository returns Pydantic BaseModel** — validated data from DB with `ConfigDict(frozen=True)`
## HIGH
4. **Handlers AND dialog getters are thin** — parse input, call service, format output; zero business logic. Dialog getters return `dict` for widgets, `on_click` calls service and switches window
5. **Extract service when handler orchestrates 5+ steps** — if handler does: get data → call API → handle error → write state → render — it's business logic. Extract a service. Handler becomes: call service → render. Signs: 6+ DI deps, 40+ lines, multiple try/except blocks, Redis/DB writes mixed with API calls
6. **One service per aggregate** — cross-aggregate logic goes in a coordinator service, not service-to-service calls
7. **Repository = data access only** — Supabase queries, no business rules; service never touches `AsyncClient` directly
8. **No Telegram types in services** — pass primitives (`int`, `str`), never `Message` / `CallbackQuery` / `User`
9. **Render functions take models, not primitives** — `format_card_text(contact: Contact, call_state: ContactState)` not `format_card_text(phone, name, city, age, height, weight, ...)`. Unpacking 10+ fields is error-prone and hard to maintain. The model IS the contract
10. **Presentation layer = `features/`** — each feature is a subpackage with `setup() -> Router`. Dialogs (aiogram-dialog) and plain handlers both live in `features/`
## MEDIUM
11. **ISP protocols by use-case** — Manager protocols in `libs/repositories/protocols.py`, Contact protocols in `call_bot/repositories/protocols.py` (`<Entity><Action>`: `ContactBatchReader`, `ManagerAuthChecker`), service protocols in `services/protocols.py` (`CallInitiator`, `BatchFetcher`, `CsvImporter`, `CardDataFetcher`, `PassportRecognizer`, `ContactCaller`, `CallHistoryRefresher`, `DispositionReporter`). Handlers depend on protocols, never concrete classes. Manager model/repo/protocols are canonical in `libs/`, imported directly — no re-exports. See also `patterns.md` #9
12. **No service-to-service calls** — use coordinator service or domain events for cross-aggregate operations
13. **Validation placement** — Pydantic for structure/format, Service for business rules, DB for constraints
14. **`__slots__` on service classes** — `__slots__ = ("_repo",)` on all services. Services are created per-request, slots reduce memory per instance
