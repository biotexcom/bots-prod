# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 29
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–28.A.
## Phase 29 (draft) — Dev/Prod split
**Goal:** Separate dev and prod environments. Single `main.py` + config via env. Extract dev-only code from main.
**Scope:**
### A. Settings: env-based mode
- `Settings.environment: str = "dev"` — `dev` / `prod` / `test`
- `.env` — dev (local Redis, polling, ConsoleRenderer, seeds)
- `.env.prod` — prod (Upstash, webhook mode, JSONRenderer, Sentry, no seeds)
- `.env.test` — already exists for tests
- Launch: `ENV_FILE=.env.prod python main.py` or `ENVIRONMENT=prod`
### B. Extract startup/shutdown to `call_bot/bootstrap/`
- `call_bot/bootstrap/__init__.py` — `async def run(settings: Settings)` main entry point
- `call_bot/bootstrap/dev.py` — `dev_on_startup()` / `dev_on_shutdown()`: seeds, flushdb, ngrok, menu cleanup
- `call_bot/bootstrap/bot.py` — `create_bot()`, `create_dp()`, `setup_container()` — shared code
- `call_bot/bootstrap/webhook.py` — webhook server setup (aiohttp)
- `main.py` — minimal: `asyncio.run(bootstrap.run(get_settings()))`
### C. Behavior by environment
| | Dev | Prod |
|---|-----|------|
| Redis | `redis://localhost:6379` | `rediss://...upstash.io:6379` |
| Telegram | Polling | Polling (webhook Telegram later) |
| Logging | `ConsoleRenderer` | `JSONRenderer` |
| Sentry | Disabled | Enabled (Phase 28) |
| Seeds + flushdb | Yes | No |
| ngrok | Yes (if token) | No |
| Menu cleanup | Yes | No |
### D. `.env.prod` in `.gitignore`
- `.env.prod` contains prod secrets — do not commit
- `.env.prod.example` — template with empty values (committed)
### Rules to update after Phase 29
- `project-structure.md` — add `bootstrap/` package, update `main.py` description
- `CLAUDE.md` — document `ENV_FILE` / `ENVIRONMENT` usage
- `dependency-injection.md` — update composition root location (bootstrap/bot.py)
## Phase 30 (draft) — Per-user i18n via Telegram language_code
**Goal:** Show texts in user's language (ru/uz) automatically via `language_code` from Telegram, instead of global `bot_lang`.
**Scope:**
### A. ContextVar in `i18n.py`
- Replace `get_settings().bot_lang` with `ContextVar[str]` with default `"ru"`
- `_t()` reads from `ContextVar` instead of Settings
- `_plural()` — selects `_plural_ru` / `_plural_uz` by current language
- Delete `bot_lang` from `Settings` (no longer needed)
### B. LangMiddleware
- `call_bot/middleware/lang.py` — `LangMiddleware(BaseMiddleware)`
- Reads `event.from_user.language_code`, sets `_lang_var.set("uz" if code.startswith("uz") else "ru")`
- Registration: `dp.message.outer_middleware()` + `dp.callback_query.outer_middleware()` — global on dispatcher
- Add to `get_global_middleware()` list
### C. Update templates
- Verify all `_t()` calls work with ContextVar
- Topic templates (Russian-only) — not affected
### D. Tests
- Unit: `_t()` returns correct text by ContextVar value
- Unit: LangMiddleware sets correct language by `language_code`
- Integration: handler receives text in user's language
### Rules to update after Phase 30
- `project-structure.md` — add `middleware/lang.py`
- `middleware.md` — document LangMiddleware
- `templates.md` — update: language determined per-user, not globally
- `CLAUDE.md` — remove `bot_lang` from Settings description
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
