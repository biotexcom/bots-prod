# Architecture (Layered)
Before creating modules or deciding where code belongs, read the skill:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/`
## CRITICAL
1. **Handler/Dialog → Service → Repository** — dependencies point DOWN only; never import upward
2. **Service returns frozen dataclass** — immutable business results with `@dataclass(frozen=True, slots=True)`
3. **Repository returns Pydantic BaseModel** — validated data from DB with `ConfigDict(frozen=True)`
## HIGH
4. **Handlers AND dialog getters are thin** — parse input, call service, format output; zero business logic. Dialog getters return `dict` for widgets, `on_click` calls service and switches window
5. **One service per aggregate** — cross-aggregate logic goes in a coordinator service, not service-to-service calls
6. **Repository = data access only** — Supabase queries, no business rules; service never touches `AsyncClient` directly
7. **No Telegram types in services** — pass primitives (`int`, `str`), never `Message` / `CallbackQuery` / `User`
8. **Presentation layer = `handlers/` + `dialogs/`** — `dialogs/` uses aiogram-dialog (manager UI), `handlers/` uses plain aiogram routers (admin commands)
## MEDIUM
9. **Protocol for repository interfaces** — define in `services/protocols.py`, implement in `repositories/`
10. **No service-to-service calls** — use coordinator service or domain events for cross-aggregate operations
11. **Validation placement** — Pydantic for structure/format, Service for business rules, DB for constraints
