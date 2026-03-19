# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: libs/ extraction complete
Source: `docs/plans/2026-03-13-monorepo-libs-extraction.md`.
Full phase history: `git log --oneline`. Completed phases: 17–42.
### Monorepo: libs/ extraction (Phases 38–42)
Goal: extract shared code from `call_bot/` into `libs/`, fix `libs → call_bot` dependency violations, parameterize middleware. Prepares monorepo for `visa_bot/`.
- **Phase 38: Foundation** (plan Фаза A) — `libs/errors.py`, `libs/common/schedule_delete.py`, `libs/common/message_tracker.py`, `libs/lifecycle.py`, `libs/logging_config.py`. Fix cyclic deps, move pure utilities. Rules: `error-handling.md`, `project-structure.md`
- **Phase 39: Models + Repos** (plan Фаза B) — `libs/models/` (Manager, ManagerRole), `libs/repositories/` (ManagerRepository, protocols). Split shared from domain-specific. Rules: `architecture.md`, `project-structure.md`
- **Phase 40: Config** (plan Фаза C1) — `libs/config.py` (Settings with nested CallBotConfig, `env_nested_delimiter="__"`). Update `.env`, all imports, all tests. Rules: `main.md`, `project-structure.md`
- **Phase 41: Providers** (plan Фаза C2) — `libs/providers/` (InfraProvider: Settings+Supabase+Redis, ManagerProvider: repo+protocols). Update `main.py` container assembly. Rules: `dependency-injection.md`, `project-structure.md`
- **Phase 42: Middleware** ✅ (f3c68f8) — parameterize and move all middleware to `libs/middleware/` (dispatcher: error_handler, logging_context, lang; feature: topic_access, manager_access; dialog: content_filter). Update `notify_error.py` signature. Rules to update: `middleware.md`, `handlers.md`, `project-structure.md`, `error-handling.md`, `dependency-injection.md`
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
