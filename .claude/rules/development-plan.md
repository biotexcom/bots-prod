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
Phase 62 (Contact Funnel) complete. Commits: 561687b..7502e66. Plan: `docs/plans/2026-03-30-phase62-contact-funnel.md`.
Phase 63 (Cleanup) complete. Commits: 9b561a8..9837d01. Plan: `docs/plans/2026-03-31-phase63-cleanup.md`.
Phase 64 (Google Sheets Disposition Sync) complete. Commit: 91c94fa. Plan: `docs/plans/2026-03-31-phase64-google-sheets.md`.
Phase 65 (Onboarding 3 Steps) complete. Commit: e7a5240. Plan: `docs/plans/2026-03-31-phase65-onboarding-steps.md`.
Phase 66 (Architecture Refactoring) complete. Commits: e3bde91..b406814. Plan: `docs/plans/2026-03-31-phase66-implementation-plan.md`.
### Phase 67: Onboarding UX Bugfixes
1. **Пустая база → молчание** — при 0 контактов "Далее →" ничего не делает. Причина: `BatchExhaustedError` ловится, но `msg_id=None` (Redis пуст) → рендер пропускается → пустой `callback.answer()`. Ожидание: показать пустой батч с текстом "Контакты закончились"
2. **Кнопка "Далее →" не удаляется после нажатия** — онбординг-сообщение (message 1) и батч-сообщение (message 2) сохраняют кнопку после нажатия. Ожидание: после нажатия любой inline-кнопки — убирать клавиатуру с этого сообщения (`edit_message_reply_markup(reply_markup=None)`)
3. **Онбординг: кнопки не убираются с предыдущих шагов** — `on_next_step` (step 1→2, 2→3) и `on_understood` отправляют новое сообщение, но НЕ убирают inline-кнопку с предыдущего. Причина: `callback.message.answer()` шлёт новое сообщение, но `callback.message.edit_reply_markup(reply_markup=None)` не вызывается. Ожидание: при переходе на следующий шаг — убрать клавиатуру с текущего сообщения (`callback.message.edit_reply_markup(reply_markup=None)`), затем отправить следующее. Все 3 инструкции остаются в чате как текст (без кнопок), message 3 → перезаписывается в батч
4. **Жирные заголовки в онбординге** — все 3 заголовка (`━━ 📋 Список контактов ━━`, `━━ 📞 Как звонить ━━`, `━━ 🎧 После звонка ━━`) обернуть в `<b>...</b>`. Отправка с `parse_mode=HTML`
5. **Кнопки в тексте всегда в кавычках** — упоминания кнопок в шаблонах (🔄 Обновить, ◀️ К списку, 📞 Позвонить, 🔄 Новый список) оборачивать в «...». Пройтись по всем `OnboardingTemplates`, `BatchListTemplates`, `ContactCardTemplates`
6. **Step 2: результаты звонка = как в карточке** — убрать `📴 телефон выключен` (нет в карточке), заменить тексты на точные из `contact_card.py`: `✅ Дозвонилась`, `📵 Не берёт трубку или недоступен`, `☎️ Занято`, `❌ Неверный номер`, `🛑 Пополните баланс`, `⚠️ Все линии заняты`. Девушка должна видеть в инструкции ровно то, что потом увидит на карточке
7. **Msg 3 не должен перезаписываться в батч** — сейчас `on_understood` делает `edit_message_text` на msg 3 → превращает его в батч-лист. Ожидание: msg 3 ("После звонка") остаётся в чате как текст, кнопка "✅ Понятно" убирается (`edit_reply_markup(reply_markup=None)`), батч = **новое отдельное сообщение** (`bot.send_message`). `save_msg_id` сохраняет ID нового сообщения (батча), не msg 3. Изменение в `on_understood`: не использовать существующий `msg_id` для edit, а всегда слать новое сообщение
Rules to update: `handlers.md` (onboarding edge case), `templates.md` (HTML parse_mode), `docs/call/` specs if affected.
### Phase 68: Hardening + UX polish
1. **ThrottleMiddleware** — in-memory throttle на все callback_query (1 сек дебаунс). `libs/middleware/dispatcher/throttle.py`, регистрация в `get_global_middleware()` на `dp.callback_query`. Защищает все кнопки обоих ботов от двойного клика
2. **Background spreadsheet creation** — создание Google Sheets при первом disposition блокирует handler ~11 сек. Вынести в `create_task` fire-and-forget. Race condition: `asyncio.Lock` или проверка `spreadsheet_id`. Файлы: `disposition.py`, `sheets_report_service.py`
3. **provide_menu crash** — startup handler ронит бот если топик недоступен. Обернуть в try/except с `logger.error`. Файл: `libs/common/provide_menu.py`
4. **bot_info get+compare test** — тест: mock `get_my_name` → `set_my_name` не вызывается если совпадает. Файл: `tests/libs/common/test_bot_info.py`
5. **Msg 3 не перезаписывается в батч** — `on_understood` шлёт новое сообщение для батча вместо edit msg 3. Msg 3 остаётся как текст без кнопки
### Phase 69: Chat cleanup + Redis lifecycle
1. **deleteMessages при /start** — удалить все старые сообщения бота (онбординг + батч) через `bot.delete_messages()` (batch API, до 100 за вызов). Хранить `msg_ids` (JSON список) в Redis hash `call:session:{telegram_id}`. При каждом `send_message` — добавлять msg_id в список
2. **Убрать TTL 72 часа** — `_TTL_SECONDS` в `redis_session.py` → убрать. Redis ключи живут бессрочно. Нет `expire()` вызовов
3. **Чистить Redis при деактивации** — когда менеджер деактивируется в топике (trainee_list handler) → удалить `call:session:{telegram_id}` и `call:state:{telegram_id}` из Redis
4. **Создать `docs/call/system/redis-keys.md`** — таблица всех Redis ключей: формат, поля, TTL, когда чистится
5. **Обновить спеки** — `docs/call/trainee/onboarding.md` (удаление старых сообщений), `handlers.md` (убрать 72ч TTL)
6. **start_id off-by-one** — `calc_start_position` возвращает id контакта → `assign_batch WHERE id > start_id` пропускает этот контакт. Фикс: вернуть `start_id - 1` чтобы `WHERE id > (start_id - 1)` включил сам контакт
7. **Возвращающаяся трейни — сохранить батч** — при `/start` не освобождать assigned контакты без результата. Reconcile: только `mark_called` для контактов с результатом. Остальные assigned остаются. Показать тот же батч, добить до 10 новыми если нужно
8. **Ревью нейминга** — пройтись по всем новым/изменённым файлам фазы. Переменные, функции, файлы, классы — название должно быть самоочевидным, не сокращённым. `sid` → `spreadsheet_id`, `mw` → `middleware`, `cid` → `contact_id`. Если название требует комментария чтобы понять — переименовать
9. **Alert → Notification** — заменить все `show_alert=True` на `show_alert=False` (notification — полоска сверху, исчезает ~5 сек, без кнопки OK). 12 мест: `disposition.py:57,89`, `card.py:44,103,109,115`, `batch.py:141`, `trainee_list.py:318,385,412`, `libs/common/clear_handler.py:35`, `libs/middleware/feature/manager_access.py:72`
10. **ManagerAccessMiddleware: единая проверка для Message и CallbackQuery** — вынести шаги (denied кэш → allowed кэш → DB check → deny/allow) в `_check_access()`. Вызывать одинаково для обоих типов событий. Убирает дыру: деактивированная трейни больше не может нажимать кнопки бесконечно. DB запрос раз в 60 сек (TTL `_allowed`)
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
