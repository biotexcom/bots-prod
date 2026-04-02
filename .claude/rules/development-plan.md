# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Rule: Spec files = business logic (MANDATORY)
Files in `docs/call/` describe **business logic**, not code. They are the single source of truth for business rules (button colors, called/not called, processed/not processed, disposition effects, timers, streak thresholds).
**After every phase:** update specs to match the implementation. Delete outdated behavior, add new behavior. If code and spec diverge — update the spec.
**In every phase plan:** the last task MUST list which `docs/call/` files to create or update, with specific sections. A phase is NOT complete until specs match the code. Examples:
- New feature (e.g. "potential sheet") → create `docs/call/trainee/sheets-sync.md` section or new file
- Changed behavior (e.g. "FAIL/41 now shows call button") → update `docs/call/trainee/call.md` result table + `docs/call/system/sip-cause-codes.md`
- New DB column → update `docs/call/trainee/batch-distribution.md` or relevant spec
- Changed disposition logic → update `docs/call/trainee/contact-funnel.md` disposition table
Be thorough — every button text, every timer value, every status transition must be documented in specs. Don't be lazy with docs.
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
- **Execute** — ALWAYS `superpowers:subagent-driven-development` (one subagent per task from the written plan, two-stage review after each)
- One phase = plan + review + implement in same session (1M context fits all)
- Plan checklist BEFORE writing plan (see above)
- Plan review AFTER writing plan, BEFORE implementation (see above)
- **Post-implementation full cycle (MANDATORY, always last step after plan execution):** /lint → /test → /test-quality → /audit → /pr-review-toolkit:review-pr → /commit → /progress. Skipping is **not allowed**. Changing the order is **not allowed**
- /clear between phases — previous phase context is noise for the next one
## Completed Phase Cleanup
After a phase is done and committed: delete its description from this file. Keep only one-line reference with commit hash. Full details live in PROGRESS.md and `docs/plans/`.
## call_bot — completed phases
Full phase history: `git log --oneline`. Completed phases: 17–56.
Phase 56 (Remove Retry + Lifecycle Hooks Refactoring) complete. Commits: 871d557..a780572. Plan: `docs/plans/2026-03-27-phase56-remove-retry-lifecycle-hooks.md`.
Phase 57 (Bugfix NOMONEY) complete. Commit: db54603. Plan: `docs/plans/2026-03-29-phase57-bugfix-nomoney.md`.
Phase 58 (SIP Cause Codes) complete. Commits: 79399d9..89bfba4. Plan: `docs/plans/2026-03-29-phase58-sip-cause-codes.md`.
Phase 59 (Call Refresh 🔄) complete. Commits: 72dee2e..378ec3a. Plan: `docs/plans/2026-03-29-phase59-call-refresh.md`.
Phase 60 (Batch Distribution) complete. Commits: 515f73d..efc9034. Plan: `docs/plans/2026-03-30-phase60-batch-distribution.md`.
Phase 61 (Audit Fixes) complete. Commits: 5a9bfc1..f7f3619. Plan: `docs/plans/2026-03-30-phase61-audit-fixes.md`.
Phase 62 (Contact Funnel) complete. Commits: 561687b..7502e66. Plan: `docs/plans/2026-03-30-phase62-contact-funnel.md`.
Phase 63 (Cleanup) complete. Commits: 9b561a8..9837d01. Plan: `docs/plans/2026-03-31-phase63-cleanup.md`.
Phase 64 (Google Sheets Disposition Sync) complete. Commit: 91c94fa. Plan: `docs/plans/2026-03-31-phase64-google-sheets.md`.
Phase 65 (Onboarding 3 Steps) complete. Commit: e7a5240. Plan: `docs/plans/2026-03-31-phase65-onboarding-steps.md`.
Phase 66 (Architecture Refactoring) complete. Commits: e3bde91..b406814. Plan: `docs/plans/2026-03-31-phase66-implementation-plan.md`.
Phase 67 (Onboarding UX Bugfixes) complete. Commits: see git log. Plan: `docs/plans/2026-04-01-phase67-onboarding-ux-bugfixes.md`.
Phase 68 (Hardening + UX polish) complete. Commits: see git log.
Phase 69 (Chat cleanup + Redis lifecycle) complete. Commits: 37d35bd..b264451. Plan: `docs/plans/2026-04-01-phase69-chat-cleanup-redis-lifecycle.md`.
Phase 70 (Google Sheets Bugfix + UX) complete. Commits: 1f26528..b6bef5f. Plan: `docs/plans/2026-04-02-phase70-sheets-bugfix-ux.md`.
Phase 71 (Card UX — section headers, button renames, load_batch, /start full onboarding, refresh cooldown 5s) complete. Commits: c2e65f3..c7907d1.
Phase 72 (Unitalk Webhook Lifecycle + Potential Sheet) complete. Commits: 68dff5c..d81eeb7. Plan: `docs/plans/2026-04-02-phase72-webhook-lifecycle-sheets.md`. Manual step remaining: configure CALL_START/TRANSFER/ANSWER webhooks in Unitalk panel.
### Phase 73: last_call_cause + 📞 после disposition + FAIL/41 fix
1. **Добавить `last_call_cause` в БД** — колонка `integer` в `call_bot.contacts` и `call_bot.contacts_trash`. При `mark_called` сохранять cause рядом со state. При `move_to_trash` копировать `last_call_status` + `last_call_cause` в trash. Цель: через 2 недели SQL-аналитику state+cause vs disposition → что автоматизировать
2. **📞 Позвонить после disposition** — та же кнопка `📞 Позвонить` что и для первого звонка, показывается рядом с "◀️ К списку" после выбора disposition:
   - ✅ Показать: `not_talked`, `no_audio`, `no_answer`, `busy`
   - ❌ Скрыть: `phone_off`, `unavailable`, `blocked`, `rejected`, `wrong_gender`, `not_exists`, `wrong_number`, `wants_program`, `thinking`
3. **FAIL/41 fix** — убрать `("FAIL", 41)` из `_NO_CALL_COMBOS`. Текст: `❌ Неверный номер` → `⚠️ Временный сбой сети`. Кнопка 📞 видна (можно перезвонить). FAIL/1 — без изменений (номер мёртвый, 📞 скрыта)
Rules to update: `database.md` (new column), `project-structure.md` (models), `handlers.md` (📞 after disposition), `sip-cause-codes.md` (FAIL/41 separate from FAIL/1)
Specs to update:
- `docs/call/trainee/call.md` — FAIL/41 separate text+button, 📞 after disposition table
- `docs/call/trainee/contact-funnel.md` — full disposition table: add "📞 after" column, update FAIL/41 row
- `docs/call/system/sip-cause-codes.md` — split FAIL/1 vs FAIL/41 (different text, different button visibility, different icon)
## visa_bot — phases
Спеки: `docs/visa/`. Архитектура: `docs/visa/architecture.md`. БД: `docs/visa/database.md`.
Каждая фаза: plan + TDD + /lint + /test + /test-quality + /audit + /commit + /progress. /clear между фазами.
Phase V1 (Фундамент) complete. Commits: 56d48f4..1bde467. Plan: `docs/plans/2026-03-25-phase-v1-foundation.md`.
Phase V2 (Репозитории + калькулятор) complete. Commits: c4f8152..8e74272. Plan: `docs/plans/2026-03-26-phase-v2-repos-calculator.md`.
Phase V3 (Скелет + меню + bot description) complete. Commits: b3f229c..4780b53. Plan: `docs/plans/2026-03-26-phase-v3-skeleton-menu.md`.
- `setup_bot_info()` → вызов из `main.py` (не из feature startup), общее описание обоих доменов
Phase V4a (Добавление девушки — основной) complete. Commits: 57504bc..19ca58f. Plan: `docs/plans/2026-03-27-phase-v4a-add-girl-main-flow.md`.
### V4b: Добавление девушки — дубликаты
Уровень 1 (тот же паспорт), уровень 2 (ФИО+ДР, новый паспорт). Флоу паузы, ЧС, восстановление из ЧС. Спек: `girls/add-girl.md`.
### V5: Список девушек
Загрузка всех active, расчёт дней, сортировка по срочности. Фильтры (📋🇺🇦🇲🇩🇺🇿🤰⏸). Пагинация (◀️ 2/3 ▶️). Спек: `girls/girl-list.md`.
### V6a: Карточка — card_builder + UA
`card_builder.py`, рендер 9 флоу Украины, блок беременности, блок Молдовы. Спек: `girls/girl-card.md`, `girls/cards-ukraine.md`.
### V6b: Карточка — MD + UZ + кнопки + toggle
Рендер 2 флоу Молдовы, 2 флоу Узбекистана. Кнопки по состоянию. Toggle история (🔽/🔼). Навигация (◀️ Назад). Спек: `girls/cards-moldova.md`, `girls/cards-uzbekistan.md`, `girls/buttons-keyboard.md`.
### V7: Загрузка фото штампов
OCR штампов (Textract → Gemini, массив результатов). Пакетная загрузка + [Готово]. Проверка номера паспорта. Смена паспорта. Все 10 флоу (А–К). Спек: `actions/photo-stamps.md`.
### V8: Ручной ввод дат
Умные кнопки по состоянию (UA: выезд/продление/выдворение/ВНЖ, MD: выезд, UZ: выезд). Перестроение после каждого ввода. Валидация дат. Спек: `actions/manual-dates.md`.
### V9: Беременность — ввод/обновление/срыв
Ввод дней, обновление срока, срыв + подтверждение. Блок 🤰 в карточке (5 состояний). Алерты паспорта. Спек: `actions/pregnancy.md`.
### V10: Беременность — Родила
7-шаговый флоу (дата, кесарево, телефоны, can_return). Валидация phonenumbers. post_birth_records + post_birth_phones. Блокировка 📥/✏️ до заполнения. Только в UA. Спек: `actions/pregnancy.md`, `system/post-birth.md`.
### V11: Завершение + пауза
🏁 Завершить: кнопки по состоянию (UZ+born → 🏁+🖤, остальные → 🖤+🔄). Карточка паузы (UA/MD с 📥✏️, UZ с 🔓). Восстановление. Спек: `actions/archive.md`.
### V12: Расчёт на дату
Кнопки 🇲🇩/🇺🇦 в карточке. Ввод даты, пересчёт. Независимые даты в UZ. FSM data, сброс при закрытии. Спек: `actions/calc-date.md`.
### V13: Алерты
Scheduler (APScheduler или asyncio). AlertService — 5 типов алертов. Daily digest в general топик. Дедупликация Redis. Спек: `system/alerts.md`.
### V14: Интеграция + деплой
main.py — discover visa features. Config (visa_bot topic_thread_id). Тесты E2E. Деплой.
