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
7. **Router order** — `dp.include_router(manager_dialog)` first (dialog), then `dp.include_router(admin_router)` (handlers)
8. **FSM storage not needed for dialogs** — aiogram-dialog manages state internally; FSM only for non-dialog flows
## MEDIUM
9. **tel: links** — `Url(text=Format("..."), url=Format("tel:{phone}"))` for phone calls; works only on mobile
10. **Admin filters** — `AdminFilter` checks `user_id in settings.admin_ids`; apply at router level, not per-handler
11. **Error in getter/on_click** — let it propagate to `TelegramErrorMiddleware`; don't catch and swallow in dialog code
