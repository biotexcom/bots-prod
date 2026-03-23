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
Full phase history: `git log --oneline`. Completed phases: 17–49, 52.
Phase 44 (Trainee handlers) complete — see `docs/plans/2026-03-20-phase44-trainee-handlers.md`.
Phase 45 (FastAPI webhook) complete — see `docs/plans/2026-03-21-phase45-fastapi-webhook.md`.
Phase 46 (Sentry + notify_error removal) complete — see `docs/plans/2026-03-21-phase46-sentry-notify-removal.md`.
Phase 47 (Lifecycle → Router Events) complete — see `docs/plans/2026-03-21-phase47-lifecycle-to-router-events.md`.
Phase 48 (Monorepo Preparation) complete — see `docs/plans/2026-03-22-phase48-monorepo-prep.md`.
Phase 49 (Test Reorganization) complete — see `docs/plans/2026-03-22-phase49-test-reorganization.md`.
Phase 52 (Production Deploy) complete — see `docs/plans/2026-03-23-phase52-production-deploy.md`. Commits: 7044755, 6cca1e0.
## Phase 50: OCR Generic Refactor
**Goal:** Make `libs/ocr/` generic so both call_bot and visa_bot can use it with their own prompts and models.
**Changes:**
1. `libs/ocr/gemini_service.py` — generic `extract[T: BaseModel](prompt, schema) -> T`, Gemini structured output (`response_json_schema`), migrate to `google-genai` SDK
2. `libs/ocr/ocr_pipeline.py` — becomes `get_raw_text(file_id, bot) -> str` (download→preprocess→textract only). Gemini call moves to domain Recognizers
3. `libs/ocr/models.py` — delete (each bot defines own models)
4. `libs/ocr/templates.py` — `unreadable_photo(reason: str)` — pass Gemini error reason, add `⚠️`/`❌` icons, update `service_unavailable` with "попробуйте через 2 минуты". Только русский (`_t(ru="текст")`) — OCR используется только в топиках (русскоязычные менеджеры). call_bot topic тоже русский — убрать узбекский из OCR шаблонов
5. `call_bot/models/ocr.py` — new `CallPassportResult(BaseModel)` with `error: str | None` field
6. `call_bot/services/passport_ocr.py` — new `CallPassportRecognizer` with call_bot-specific prompt, uses `pipeline.get_raw_text()` + `gemini.extract()`
7. `call_bot/providers/ocr.py` — update DI wiring
8. Update all call_bot OCR tests
**Rules to update after:** `project-structure.md` (new files), `architecture.md` (OCR section)
**Depends on:** nothing (can run before visa_bot implementation)
## Phase 51: Sentry → Telegram error topic
**Goal:** Ошибки из Sentry приходят в error-топик Telegram.
**Changes:**
1. `call_bot/api/routes/sentry_webhook.py` — новый FastAPI route: принимает Sentry webhook → отправляет в error-топик через Telegram Bot API
2. `libs/config.py` — добавить `error_thread_id: int` в Settings
3. Настройка в Sentry UI: Alert Rule → webhook → URL FastAPI endpoint
**Size:** ~20 строк кода + настройка в UI Sentry
**Rules to update after:** `error-handling.md` (добавить секцию про Telegram notifications)
**Depends on:** nothing
## Phase 53: Per-Trainee SIP Line
**Goal:** Каждый стажёр звонит через свою SIP-линию (вводится менеджером при создании), а не через глобальную `settings.call.sip_line`.
**Changes:**
1. Миграция: `ALTER TABLE public.managers ADD COLUMN sip_line text` + CHECK длина 3-10
2. `libs/models/manager.py` — `Manager` + `sip_line: str | None = None`
3. `call_bot/models/card_data.py` — `CardData` + `sip_line: str | None`
4. `call_bot/services/trainee_card_service.py` — прокинуть `manager.sip_line` → `CardData.sip_line`
5. `call_bot/features/trainee/handlers/card.py` — `on_call_impl`: читать `sip_line` из CardData, fallback на `settings.call.sip_line`
6. Новый шаг add_trainee (шаг 6, после password):
   - `call_bot/features/topic/handlers/add_trainee/get_sip.py` — ввод SIP, валидация: только цифры, 3-10 символов
   - `call_bot/features/topic/templates/get_sip.py` — шаблоны
   - `TopicSG.waiting_sip` + ContentFilterMiddleware rule
7. `get_password.py` → после пароля переход на `get_sip` (вместо upsert)
8. `get_sip.py` → upsert с `sip_line` в конце
9. Обновить тесты: card handlers, add_trainee flow, scenario tests
**Fallback:** `settings.call.sip_line` если у стажёра `sip_line is None`
**Rules to update after:** `project-structure.md`, `handlers.md` (add_trainee 6 шагов), `topic-handlers.md`
**Depends on:** nothing
