# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 28
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–27.
### After all Unitalk phases: update CLAUDE.md
- Remove completed items from "Upcoming priorities" (Unitalk, batch lock, circular calling, manager separation)
## Phase 28 (draft) — Error mode + Sentry для trainee
**Goal:** При любой ошибке девушка видит понятное сообщение, кнопки исчезают до устранения. Админ управляет восстановлением. Все ошибки → Sentry.
**Scope:**
### A. Классификация ошибок по моменту звонка
**До звонка** (`call_initiated_at` НЕ установлен):
- Unitalk API error, Redis error, любая Exception → карточка остаётся в INITIAL (⬜), ошибка не меняет статус
- Девушка видит: error mode (кнопки исчезают, сообщение "Приостановите работу...")
**После звонка** (`call_initiated_at` установлен):
- Webhook пришёл → нормальный flow (Phase 27)
- Любая ошибка (Redis, bg.update, Exception) → автоматически `reached` ✅ (звонок был, контакт не потерян)
- Карточка: "✅ Дозвонилась" + "К списку" (без времени, т.к. данные потеряны)
### B. Error mode для trainee
- Необработанная ошибка в trainee flow → бот редактирует сообщение диалога: "Приостановите работу, как только ошибка будет устранена, вы сможете продолжить. Мы вам об этом сообщим"
- Все кнопки исчезают (диалог перерисовывается без кнопок)
- In-memory флаг `error_blocked: dict[int, bool]` (не Redis — он сам может быть причиной)
- Пока заблокирована: любое действие → повтор сообщения, кнопок нет
- Sentry алерт админу (с контекстом: telegram_id, contact_id, error type)
### C. Админская команда `/resume`
- Админ устраняет ошибку, отправляет `/resume` (или из topic)
- Бот отправляет девушке: "Всё работает, вы можете продолжить работу!"
- Диалог перерисовывается — кнопки появляются, продолжает с того же места
### D. Infrastructure error handling
- `TelegramErrorMiddleware` ловит `redis.ConnectionError`, Supabase errors → триггерит error mode
- Unitalk API unavailable → триггерит error mode
- Health check endpoint (`/health`) — checks Redis + Supabase + Unitalk
### E. Sentry integration
- `sentry-sdk` dependency
- DSN в `.env` (`SENTRY_DSN`)
- Все необработанные ошибки → Sentry автоматически
- Контекст: `telegram_id`, `contact_id`, `manager_id` через Sentry scope
### Rules to update after Phase 28
- `error-handling.md` — add error mode pattern, `/resume` command
- `middleware.md` — add infrastructure error catching in TelegramErrorMiddleware
- `handlers.md` — add error mode state (no buttons), `/resume` admin command
- `project-structure.md` — add health check endpoint
## Phase 29 (draft) — Retry на Redis и внешние вызовы
**Goal:** Кратковременные сбои Redis/сети не теряют данные. Retry с backoff на все критические операции.
**Scope:**
### A. Redis retry (`@stamina.retry`)
- `store_result()` — webhook записывает результат (потеря = контакт потерян)
- `consume_results()` — getter читает результат
- Определить: `on=ConnectionError`, attempts=3, timeout=5s
### B. FSM Redis retry
- `state.update_data()`, `state.get_data()` — внутри aiogram, обернуть конкретные вызовы
- Или middleware-уровень: retry wrapper вокруг FSM operations
### C. Supabase retry
- Repository operations — `get_batch()`, `get_by_id()`, `get_active_by_role()`
- Определить какие операции idempotent (safe to retry) vs non-idempotent
### D. Audit всех внешних вызовов
- Найти все точки без retry, оценить риск, добавить где критично
### E. Managed Redis (Upstash)
- Перейти с локального Redis на Upstash (облачный managed Redis)
- Как Supabase для Postgres — не надо следить за сервером, 99.99% uptime, автобэкапы
- Бесплатный план: 10K команд/день
- Замена: одна строка `REDIS_URL=rediss://...upstash.io:6379` в `.env`
### Rules to update after Phase 29
- `error-handling.md` — add retry patterns for Redis, Supabase
- `database.md` — add retry guidance for repo operations
- `project-structure.md` — update Redis section (Upstash)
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