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
## call_bot — completed phases
Full phase history: `git log --oneline`. Completed phases: 17–55.
Phase 55 (Remove Poller + /start Resumes + TelegramErrorHandler) complete. Commits: 233acf9..a4f6048.
## visa_bot — phases
Спеки: `docs/visa/`. Архитектура: `docs/visa/architecture.md`. БД: `docs/visa/database.md`.
Каждая фаза: plan + TDD + /lint + /test + /test-quality + /audit + /commit + /progress. /clear между фазами.
Phase V1 (Фундамент) complete. Commits: 56d48f4..1bde467. Plan: `docs/plans/2026-03-25-phase-v1-foundation.md`.
### V2: Репозитории + калькулятор
Все repos (girl, passport, stay, extension, program, blacklist, post_birth). `visa_calculator.py` — скользящее окно 90/180, все статусы (безвиз, продление, просрочка, выдворение, ВНЖ, грейс). Тест-кейсы из `visa_flows_ukraine.md`. Спек: `database.md`.
### V3: Скелет + меню + bot description
Providers (Dishka DI). `features/topic/` скелет (setup, TopicAccessMiddleware, ContentFilter). Меню (provide_menu, callbacks). Общее описание бота (call_bot + visa_bot). Спек: `menu/menu.md`, `architecture.md`.
### V4a: Добавление девушки — основной
OCR паспорта (Textract → Gemini), создание девушки + паспорта. Основной флоу (нет совпадений). Спек: `girls/add-girl.md`.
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
