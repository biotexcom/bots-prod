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
5. **One service per aggregate** — cross-aggregate logic goes in a coordinator service, not service-to-service calls
6. **Repository = data access only** — Supabase queries, no business rules; service never touches `AsyncClient` directly
7. **No Telegram types in services** — pass primitives (`int`, `str`), never `Message` / `CallbackQuery` / `User`
8. **Presentation layer = `features/`** — each feature is a subpackage with `setup() -> Router`. Dialogs (aiogram-dialog) and plain handlers both live in `features/`
## MEDIUM
9. **ISP protocols by use-case** — Manager protocols in `libs/repositories/protocols.py`, Contact protocols in `call_bot/repositories/protocols.py` (`<Entity><Action>`: `ContactBatchReader`, `ManagerAuthChecker`), service protocols in `services/protocols.py` (`CallInitiator`, `BatchFetcher`, `CsvImporter`, `WebhookResult*`). Handlers depend on protocols, never concrete classes. Manager model/repo/protocols are canonical in `libs/`, imported directly — no re-exports. See also `patterns.md` #9
10. **No service-to-service calls** — use coordinator service or domain events for cross-aggregate operations
11. **Validation placement** — Pydantic for structure/format, Service for business rules, DB for constraints
12. **`__slots__` on service classes** — `__slots__ = ("_repo",)` on all services. Services are created per-request, slots reduce memory per instance
