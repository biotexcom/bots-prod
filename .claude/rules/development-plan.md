# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 28
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–27.
### After all Unitalk phases: update CLAUDE.md
- Remove completed items from "Upcoming priorities" (Unitalk, batch lock, circular calling, manager separation)
## Phase 27 — Автоматизация результатов звонков
**Goal:** Убрать ручные кнопки "Дозвонилась/Не дозвонилась". Webhook CALL_END автоматически определяет результат. Добавить кнопку "Перезвонить" для BUSY/NO_ANSWER/CANCEL.
**Scope:**
### A. Маппинг Unitalk статусов
| state | Карточка | Кнопки | В batch |
|-------|----------|--------|---------|
| ANSWER | ✅ Дозвонилась (N сек) | К списку | ✅ reached |
| BUSY | 📞 Абонент занят, перезвоните через пару минут | Перезвонить + К списку | ✅ reached |
| NO_ANSWER | 📵 Абонент не ответил, можете перезвонить | Перезвонить + К списку | 📵 not_reached |
| CANCEL | 📵 Звонок прервался, можете перезвонить | Перезвонить + К списку | 📵 not_reached |
| Неизвестный | 📵 Не дозвонилась | К списку | 📵 not_reached |
### B. Изменения по файлам
**`webhook_result_store.py`** — добавить `unitalk_state: str` в `CallResult` и `store_result()`
**`webhook/unitalk.py`** — `_map_call_state` маппинг ANSWER→reached, BUSY→reached, остальное→not_reached. Передать `unitalk_state` в `store_result()`
**`types.py`** — добавить `unitalk_state: str`, `retry_count: int` (default 0) в `BatchEntry`
**`contact_card.py`**:
- Убрать MANUAL state (show_manual), кнопки `on_reached`/`on_not_reached`, `_record_result`
- Убрать `_delayed_redraw` 60с → заменить на `_await_call_result` (polling)
- Добавить RETRY state: кнопка "Перезвонить" для BUSY/NO_ANSWER/CANCEL (не для неизвестных)
- `time.monotonic()` → `time.time()` (переживает перезапуск бота)
- Getter: читать `unitalk_state` из batch entry, определять текст и кнопки
**`templates.py`**:
- Убрать: `call_manual_prompt`, `btn_reached`, `btn_not_reached`
- Добавить: `call_result_busy()`, `call_result_no_answer()`, `call_result_cancel()`, `call_result_unknown()`, `btn_retry_call()`
- Иконка not_reached: ❌ → 📵
- Обновить `status_icon()`: reached=✅, not_reached=📵
- Обновить `call_result_text()`: маппинг по `unitalk_state`
**`services/protocols.py`** — обновить `WebhookResultWriter` протокол: добавить `unitalk_state` параметр
### C. Состояния карточки (новые)
`INITIAL` → кнопка "Позвонить" + "К списку"
`CALLING` → текст "Звонок идёт...", кнопок нет
`DONE_REACHED` → "✅ Дозвонилась (N сек)" + "К списку"
`DONE_RETRY` → текст по unitalk_state + "Перезвонить" (если `retry_count < 2`) + "К списку" (BUSY/NO_ANSWER/CANCEL)
`DONE_UNKNOWN` → "📵 Не дозвонилась" + "К списку" (неизвестный статус, без перезвона)
### D. Кнопка "Перезвонить"
- Сбрасывает `call_state`, `unitalk_state`, `call_initiated_at` в batch entry
- Инкрементирует `retry_count` в batch entry
- Карточка возвращается в INITIAL → девушка нажимает "Позвонить" снова
- **Лимит: 2 перезвона** на контакт (`retry_count >= 2` → кнопка "Перезвонить" не показывается)
### E. Pull API fallback (`_await_call_result`)
**Зачем:** webhook может потеряться. Polling через pull API подстраховывает.
**Где:** `contact_card.py` — заменяет `_delayed_redraw`. Запускается из `on_call_impl()` после `direct_call()`.
**Логика:**
1. Каждые 30 сек → `POST /api/history/get` с `exactPhone=[phone]`, `dateFrom=call_initiated_at`
2. Нет записи → звонок ещё идёт → продолжаем polling
3. Есть запись (звонок завершился) → проверяем Redis:
   - Redis есть результат → webhook сработал → стоп (ничего не делаем)
   - Redis пуст → webhook потерялся → polling записывает результат из pull API → `bg.update()` → стоп
4. Макс 30 мин → timeout → `not_reached` + `unitalk_state="timeout"` → `bg.update()`
**Новый код:**
- `unitalk_service.py` — метод `check_call_history(phone, since) -> CallHistoryResult | None`
- `services/protocols.py` — протокол `CallHistoryChecker`
- `providers/unitalk.py` — добавить `CallHistoryChecker` в provide
### F. Неизвестные статусы
- Любой `unitalk_state` кроме ANSWER/BUSY/NO_ANSWER/CANCEL → обрабатывается как "Неизвестный"
- Сохраняется в Redis как есть (для логов и отладки)
- В карточке: 📵 Не дозвонилась + К списку (без "Перезвонить")
### G. Логирование
Весь новый и изменённый код обязательно с `structlog` логами. Паттерны из `.claude/rules/logging.md`:
- `_await_call_result`: `poll_started`, `poll_webhook_found`, `poll_api_found`, `poll_timeout`
- `on_retry`: `retry_call`, retry_count, contact_id
- `check_call_history`: `history_request`, `history_response`, `history_not_found`
### H. Scenario тесты (`tests/scenarios/test_manager_flow.py`)
Полная проверка UI: текст карточки, какие кнопки есть, каких нет, переходы между состояниями.
**Happy path — каждый Unitalk статус (5 тестов):**
1. ANSWER → ✅ текст с секундами + "К списку", нет "Позвонить", нет "Перезвонить"
2. BUSY → 📞 текст + "Перезвонить" + "К списку", нет "Позвонить"
3. NO_ANSWER → 📵 текст + "Перезвонить" + "К списку"
4. CANCEL → 📵 текст + "Перезвонить" + "К списку"
5. Неизвестный → 📵 текст + "К списку", нет "Перезвонить"
**Retry flow (3 теста):**
6. Перезвонить → карточка INITIAL → "Позвонить" снова появляется
7. Перезвонить 2 раза → лимит → "Перезвонить" исчезает, только "К списку"
8. Перезвонить → новый звонок → ANSWER → ✅ reached обновлён
**Batch list иконки (2 теста):**
9. reached → иконка ✅ в списке
10. not_reached → иконка 📵 в списке
**Polling fallback (2 теста):**
11. Webhook пришёл нормально → polling не вмешивается
12. Webhook потерялся → pull API нашёл → карточка обновилась
**Ошибки (3 теста):**
13. Unitalk API error → toast, карточка остаётся INITIAL
14. Redis down при consume_results → рендерится без результатов
15. Pull API недоступен → polling продолжает, не крашится
**Добавить в mock_server:** `assert_last_bot_message_has_no_button(text)` — проверка отсутствия кнопки
### Rules to update after Phase 27
- `handlers.md` — убрать MANUAL state, добавить RETRY state, описать маппинг статусов
- `project-structure.md` — обновить описание contact_card.py, webhook_result_store.py
- `templates.md` — обновить список шаблонов trainee feature
- `CLAUDE.md` — убрать "Воронка" из Upcoming priorities если готово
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