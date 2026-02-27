# Handlers & Dialogs
Before writing handlers or dialogs, read the skill:
- `~/.claude/skills/python-layered-architecture/SKILL.md` and relevant `references/`
For aiogram-dialog API details, use Context7: `resolve-library-id` → `query-docs` for `aiogram-dialog`.
## CRITICAL
1. **aiogram-dialog for manager UI** — Window = getter (data) + widgets (UI) + on_click (actions); one message redrawn between windows
2. **Handlers are thin** — parse input → call service → send response; zero business logic
3. **No Telegram types in services** — pass primitives (`int`, `str`, `list[int]`), never `Message` / `CallbackQuery` / `User`
## HIGH
4. **getter = async function** — receives `FromDishka[Service]` via DI, returns `dict` for widget rendering
5. **Navigation** — `dialog_manager.switch_to(State)` between windows, `Back()` widget to go back
6. **Data passing** — `dialog_manager.dialog_data["contact_id"]` for inter-window state within a dialog
7. **Feature auto-discovery** — `auto_discover()` in `features/__init__.py` scans subpackages for `setup() -> Router`. Each feature is self-contained. `PRIORITY` dict controls ordering. No manual registration in main.py
8. **FSM storage not needed for dialogs** — aiogram-dialog manages state internally; FSM only for non-dialog flows
## MEDIUM
9. **tel: links** — `Url(text=Format("..."), url=Format("tel:{phone}"))` for phone calls; works only on mobile
10. **Owner filter** — `OwnerFilter(ManagerReader)` in `filters/roles.py`; DB-driven via `ManagerReader` protocol. Wrapped in `_OwnerOnlyFilter(BaseFilter)` inside feature that resolves DI container from `**data` kwargs
11. **Error in getter/on_click** — let it propagate to `TelegramErrorMiddleware`; don't catch and swallow in dialog code
12. **Admin FSM flow** — `/upload` sets `_AdminUploadSG.waiting_csv` (local to feature) → file handler validates `.csv` extension → downloads bytes → calls service → clears state. Non-document catch-all reminds to send CSV
13. **Router error handler** — `@admin_router.errors()` catches `ImportValidationError` → replies with `AdminTemplates.import_error()`. Return `True` to mark handled, `False` to propagate
14. **`@inject` on FSM handlers** — Dishka `@inject` decorator goes AFTER `@router.message(...)`, not before. Handler receives `FromDishka[Service]` in signature
15. **impl/wrapper split for testable DI** — dialog getters/handlers: `*_impl` (pure logic, testable) + `@inject` wrapper. Plain FSM handlers: `@inject` directly on handler, test with `MockTelegramBot` + DI mocks
