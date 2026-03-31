# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Rule: Spec files = бизнес-логика (MANDATORY)
Файлы в `docs/call/` описывают **бизнес-логику**, не код. После каждой фазы — обновить спеки чтобы соответствовали реализации. Удалить устаревшее, добавить новое поведение. Спеки = единый источник правды для бизнес-правил (цвета кнопок, called/not called, processed/not processed). Если код и спек расходятся — спек обновляется.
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
- **Post-implementation full cycle (MANDATORY, always last step after plan execution):** /lint → /test → /test-quality → /audit → /commit → /progress. Skipping is **not allowed**. Changing the order is **not allowed**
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
### Phase 62: Contact Funnel (Воронка контактов)
Disposition кнопки после каждого звонка. 13 disposition + 6 frozenset-ов. Две таблицы БД: `contacts` (расширение) + `contacts_trash` (новая). Спек: `docs/call/trainee/contact-funnel.md`.
**Что делаем:**
- 3 enum-а: `ContactStatus` (8), `Disposition` (13), `TrashReason` (5)
- 6 frozenset-ов категорий: ANSWER_, NOT_REACHED_, TRASH_, STREAK_, HOT_, WARM_DISPOSITIONS
- SQL миграция: `contacts` +4 колонки (disposition, disposition_at, disposition_by, noanswer_streak), расширение CHECK на status (8 значений). **Применить к test (`plpqbgemyfpusdkcttjp`) и prod (`fwpjgiqcytjurpjjhdzx`)**
- SQL миграция: CREATE TABLE `contacts_trash` (все поля контакта + trash_reason + trashed_at + trashed_by + last_call_status). **Применить к test и prod**
- RPC: `move_to_trash(p_contact_id, p_reason, p_by)` — атомарный INSERT+DELETE. **Применить к test и prod**
- RPC: обновить `assign_batch()` — ленивый возврат через interval (1/3/30/60 дней). **Применить к test и prod**
- Модель: `ContactTrash(BaseModel, frozen)` в `call_bot/models/contact_trash.py`
- Модель: расширить `Contact` (+disposition, +disposition_at, +disposition_by, +noanswer_streak)
- Модель: расширить `CardFlags` (+disposition_type, +selected_disposition)
- Callback: расширить `TraineeAction` (+value: str | None)
- Хендлер: `features/trainee/handlers/disposition.py` — on_disposition callback
- Рендер: `render.py` +`build_disposition_keyboard()` — кнопки disposition в карточке
- Шаблоны: `features/trainee/templates/disposition.py` — тексты кнопок RU+UZ
- Сервис: `services/disposition_service.py` — apply_disposition() (мусор/warm/hot/перезвон/streak/mismatch)
- Репо: `repositories/trash_repo.py` — CRUD для contacts_trash
- Протоколы: +DispositionApplier, +TrashWriter в protocols.py
- Провайдеры: `providers/disposition.py`, `providers/trash.py`
- Логирование: disposition_selected (info), disposition_mismatch (error → topic)
- Правило: ◀️ К списку не показывается до выбора disposition
**Rules sync:** `project-structure.md`, `handlers.md`, `architecture.md`
### Phase 63: Cleanup (source + logging fixes + mismatch removal)
Мелкие фиксы после Phase 62.
**Что делаем:**
- Удалить поле `source` из Contact модели, CSV import (`_VALID_COLUMNS`, `_STR_MAX_LEN`), и колонку из БД (миграция). Поле не используется в бизнес-логике
- `_parse_call_result()`: `logger.error("unknown_call_result")` → `logger.warning` (спамит при каждом рендере, достаточно одного `error` в webhook `unknown_call_combo`)
- Удалить бесполезный mismatch check из `disposition_service.py` (ANSWER vs not-ANSWER невозможен — кнопки фильтруются). Info лог `disposition_selected` уже содержит `unitalk_state` + `unitalk_cause` + `disposition` для ручного сопоставления через месяц
- Миграция: DROP COLUMN source. **Применить к test и prod**
**Rules sync:** `project-structure.md` (Contact model description)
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
