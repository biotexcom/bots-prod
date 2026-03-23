# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
- `~/.claude/skills/python-layered-architecture/SKILL.md` — layer violations, wrong imports direction, misplaced logic
- `~/.claude/skills/python-idioms/SKILL.md` — anti-patterns (mutable defaults, bare except, range(len)), modern syntax
- `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget tasks, blocking calls in async, missing cancellation
- `~/.claude/skills/error-handling-patterns/SKILL.md` — bare except, swallowed errors, missing validation at boundaries
Read each SKILL.md **in full** (including all references/), not just the summary. 1M context allows this. Skipping is **not allowed**.
Then write the plan applying this knowledge.
## Plan Review (MANDATORY — after writing plan, before implementation)
After the plan is written, read ALL remaining global skills and review the plan against them:
- `~/.claude/skills/structured-logging/SKILL.md` — missing log statements, wrong log levels, PII in logs
- `~/.claude/skills/tighten-types/SKILL.md` — loose types, missing annotations, Any usage
- `~/.claude/skills/try-except/SKILL.md` — broad except, by-catch risk, swallowed errors
- `~/.claude/skills/pre-mortem/SKILL.md` — fragile spots, implicit assumptions, likely failures
- `~/.claude/skills/python-testing-strategies/SKILL.md` — missing test cases, wrong test type
- `~/.claude/skills/test-quality/SKILL.md` — untested edge cases, mutation gaps
Read each in full. Then re-check the plan: report issues found, fix the plan, then proceed to implementation.
## Workflow (MANDATORY — superpowers skills)
- **Brainstorm first** — `superpowers:brainstorming` when task is unclear or involves architecture decisions
- **Plan** — `superpowers:writing-plans` for implementation plan with TDD steps + `superpowers:code-reviewer` agent review
- **TDD for new code** — `superpowers:test-driven-development`: write failing test → implement → pass. NOT for renames/refactoring
- **Execute** — `superpowers:executing-plans` or `superpowers:subagent-driven-development`
- One phase = plan + review + implement in same session (1M context fits all)
- Plan checklist BEFORE writing plan (see above)
- Plan review AFTER writing plan, BEFORE implementation (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- /clear between phases — previous phase context is noise for the next one
## Completed Phase Cleanup
After a phase is done and committed: delete its description from this file. Keep only one-line reference with commit hash. Full details live in PROGRESS.md and `docs/plans/`.
## Current Phase: 50
Full phase history: `git log --oneline`. Completed phases: 17–49, 50, 52–54.
Phase 44 (Trainee handlers) complete — see `docs/plans/2026-03-20-phase44-trainee-handlers.md`.
Phase 45 (FastAPI webhook) complete — see `docs/plans/2026-03-21-phase45-fastapi-webhook.md`.
Phase 46 (Sentry + notify_error removal) complete — see `docs/plans/2026-03-21-phase46-sentry-notify-removal.md`.
Phase 47 (Lifecycle → Router Events) complete — see `docs/plans/2026-03-21-phase47-lifecycle-to-router-events.md`.
Phase 48 (Monorepo Preparation) complete — see `docs/plans/2026-03-22-phase48-monorepo-prep.md`.
Phase 49 (Test Reorganization) complete — see `docs/plans/2026-03-22-phase49-test-reorganization.md`.
Phase 52 (Production Deploy) complete — see `docs/plans/2026-03-23-phase52-production-deploy.md`. Commits: 7044755, 6cca1e0.
Phase 50 (OCR Generic Refactor) complete — see `docs/plans/2026-03-23-phase50-ocr-generic-refactor.md`. Commits: 9833df4..a7deca4.
## Phase 51: API refactor + Sentry → Telegram error topic
**Goal:** Вынести FastAPI app из `call_bot/api/` на корневой уровень (shared API для всех ботов). Добавить Sentry webhook → Telegram error topic.
**Changes:**
1. `api_main.py` (корень) — новый shared FastAPI entry point, перенос из `call_bot/api/main.py` (create_app, lifespan, Dishka, sentry_sdk.init). Запуск: `uvicorn api_main:create_app --factory`
2. `libs/api/routes/health.py` — перенос из `call_bot/api/routes/health.py`
3. `libs/api/routes/sentry.py` — **новый**: POST /webhook/sentry → парсит Sentry alert → отправляет в Telegram error-топик
4. `call_bot/api/routes/unitalk.py` — остаётся (call_bot-specific)
5. `call_bot/api/main.py` — **удалить** (заменён `api_main.py`)
6. `call_bot/api/routes/health.py` — **удалить** (перенесён в libs)
7. `libs/config.py` — добавить `error_topic_group_id: int`, `error_topic_id: int`, `sentry_webhook_secret: str` в shared `Settings`
8. `call_bot/config.py` — убрать `sentry_webhook_secret` из `CallBotConfig` (перенесён в shared)
9. `deployment/call-bot/compose.yaml` — переименовать сервис `webhook` → `api`, обновить command на `uvicorn api_main:create_app --factory`
10. `deployment/call-bot/Caddyfile` — `reverse_proxy api:8080`
11. `.github/workflows/deploy.yml` — обновить имя сервиса webhook → api
12. Настройка в Sentry UI: Settings → Integrations → WebHooks → URL, затем Alert Rule (после деплоя)
13. `call_bot/services/call_poller.py` — `_SILENCE_TIMEOUT` 60→20 сек. Unitalk показывает звонок в истории сразу (даже пока гудки). Если после первого опроса (20 сек) звонка нет — он потерян на стороне Unitalk (~50% звонков). Поллер сбрасывает silence_since когда видит звонок in-progress, так что долгие разговоры не пострадают
**Size:** ~50 строк нового кода + рефакторинг переноса
**Rules to update after:** `project-structure.md`, `main.md`, `error-handling.md`, `dependency-injection.md` (#14)
**Depends on:** nothing
Phase 53 (Per-Trainee SIP Line) complete — see `docs/plans/2026-03-23-phase53-per-trainee-sip.md`. Commit: 35df2d4.
Phase 54 (Webhook Payload Fix) complete — see `docs/plans/2026-03-23-phase54-webhook-payload-fix.md`. Commit: a99e665.
