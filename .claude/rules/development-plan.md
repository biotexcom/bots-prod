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
## Completed phases
All completed phases: `git log --oneline` + `docs/plans/` + `PROGRESS.md`. Phases 17–72 complete.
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
Specs: `docs/visa/`. Completed: V1–V4a (see `docs/plans/` + `PROGRESS.md`).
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
