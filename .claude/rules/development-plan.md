# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 28.A
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–28.
## Phase 28.A (draft) — Fix Unitalk states + retry logic + TypedDict
**Goal:** Fix wrong Unitalk state names, change retry to 1, "засчитывается" only after retry, TypedDict for getter returns.
**Scope:**
### A. Fix Unitalk state names
- `_RETRYABLE_STATES`: `NO_ANSWER` → `NOANSWER`, `CANCEL` → `FAIL`
- `call_result_text()`: `"NO_ANSWER"` → `"NOANSWER"`, `"CANCEL"` → `"FAIL"`
- `call_result_cancel()` → `call_result_fail()`: текст "Сбой соединения, можете перезвонить"
### B. Retry = 1, засчитывается после перезвона
- `_MAX_RETRIES`: 2 → 1
- `status_icon()`: принимает `retry_count` + новая логика:
  - `None` → ⬜ (не звонили)
  - `ANSWER` → ✅ (дозвонилась)
  - `NOANSWER/BUSY/FAIL`, retry=0 → 🔄 (нужен перезвон)
  - `NOANSWER/BUSY/FAIL`, retry≥1 → 📵 (не дозвонилась, лимит)
  - `WRONG_PHONE` / неизвестный → 📵
- `processed` count: контакт засчитан только если `ANSWER`, `WRONG_PHONE`, неизвестный, или retryable с retry≥1
- Кнопка текст: retry=0 → "📞 Позвонить", retry≥1 → "📞 Перезвонить"
### C. ContactCardData TypedDict
- Define `ContactCardData(TypedDict)` in `features/trainee/types.py`
- Required keys: `contact_id`, `phone`, `name`, `card_text`, `has_result`, `show_call`, `show_retry`, `is_calling`, `show_back`
- Optional keys (`NotRequired`): `result_text`, `calling_text`
- `contact_card_getter_impl` returns `ContactCardData` instead of `dict[str, object]`
### D. BatchListData TypedDict
- Define `BatchListData(TypedDict)` in `features/trainee/types.py`
- Keys: `contacts`, `count`, `is_empty`, `all_processed`, `batch_header` (NotRequired), `batch_empty` (NotRequired)
- `batch_list_getter_impl` and `_empty_batch()` return `BatchListData`
### E. Fix upload tracker bug
- `on_csv_received`: когда файл не `.csv` — `tracker.track(message.message_id)` не вызывается → файл не удаляется при Clear
- Добавить `await tracker.track(message.message_id)` перед ответом об ошибке формата (строка 52 в `upload.py`)
### F. Update unit tests
- Fix all test state strings: `NO_ANSWER` → `NOANSWER`, `CANCEL` → `FAIL`
- Add tests for new retry=1 logic, status_icon with retry_count, processed count
- Test type annotations: `result: ContactCardData = await ...`
### G. Усилить сценарные тесты (test_manager_flow.py) — 100% покрытие flow
Каждый тест проверяет: точный текст результата, ВСЕ кнопки (есть + каких НЕТ), иконки в списке.
Новые сценарии:
- **CALLING state**: после "Позвонить" → текст "Звонок идёт", нет кнопок "Позвонить"/"Перезвонить"/"К списку"
- **ANSWER result**: текст "✅ Дозвонилась (X сек)", нет "Позвонить"/"Перезвонить", есть "К списку"
- **NOANSWER retry flow**: позвонить → NOANSWER → текст "📵 Не ответил" + кнопка "Перезвонить" + нет "Позвонить" → перезвонить → ANSWER → "✅ Дозвонилась"
- **NOANSWER retry limit**: позвонить → NOANSWER → перезвонить → NOANSWER → нет "Перезвонить", только "К списку"
- **BUSY retry flow**: аналогично NOANSWER
- **FAIL retry flow**: аналогично NOANSWER
- **Иконки в списке**: после ANSWER → ✅, после NOANSWER retry=0 → 🔄, после NOANSWER retry=1 → 📵
- **Processed count**: после NOANSWER retry=0 → "(0/1 обработано)", после retry=1 → "(1/1 обработано)"
- **Кнопка текст**: retry=0 → "Позвонить", после retry → "Перезвонить"
- **WRONG_PHONE**: текст "⚠️ Номер неверный", нет "Позвонить"/"Перезвонить", только "К списку", иконка 📵
- **Каждый SIP error**: точный текст ошибки (не просто "⚠️"), правильные кнопки
- Fix `NO_ANSWER` → `NOANSWER` в `test_new_batch_after_all_processed_via_webhook`
Существующие тесты: добавить недостающие assert на кнопки и текст (assert_last_bot_message_has_NO_button)
### Rules to update after Phase 28.A
- `project-structure.md` — update `types.py` description (add TypedDicts: ContactCardData, BatchListData)
- `handlers.md` #4 — mark as implemented for trainee getters
- `handlers.md` #19 — document: `when=` widget keys must match TypedDict, add retry button text logic
- `templates.md` — document Unitalk state mapping (ANSWER/NOANSWER/BUSY/FAIL), rename cancel→fail
- `testing.md` #13 — add: scenario tests must check exact text + all buttons (present AND absent)
### After all Unitalk phases: update CLAUDE.md
- Remove completed items from "Upcoming priorities" (Unitalk, batch lock, circular calling, manager separation)
## Phase 28 (done: 83b7563) — Retry + Error UX + Error Notifications
**Done:** Retry on Redis/Supabase, SIP errors on card (not popups), error topic notifications, drop per-manager sip_line. Sentry deferred to Phase 29.
**Scope:**
### A. Redis retry (`@stamina.retry`)
- `store_result()` — webhook записывает результат (потеря = контакт потерян)
- `consume_results()` — getter читает результат
- FSM хелперы: `safe_get_data()`, `safe_update_data()`, `safe_set_state()` — обёртки над `state.*` с retry
- `FSMMessageTracker` — все `self._state.get_data()`/`update_data()` через те же хелперы
- `on=(ConnectionError, TimeoutError)`, attempts=3, timeout=5s
- Один модуль `call_bot/common/resilient_redis.py`
### B. Supabase retry
- Repository read operations (idempotent): `get_batch()`, `get_by_id()`, `get_active_by_role()`, `get_existing_phones()`
- Write operations: `bulk_insert()` — idempotent (ON CONFLICT), safe to retry
- `on=(httpx.ConnectError, httpx.TimeoutException)`, attempts=3
### C. SIP ошибки → текст на карточке (не попап)
- `on_call_impl` возвращает `CallError(StrEnum)` вместо строки: `SIP_NOT_FOUND`, `SIP_BUSY`, `WRONG_PHONE`, `API_DOWN`
- `on_call` handler: при ошибке записывает `call_error` в batch entry → getter показывает текст на карточке
- `contact_card_getter_impl`: читает `call_error` из batch entry → возвращает текст + нужные кнопки
- Убрать `callback.answer(error, show_alert=True)` — никаких попапов
- **SIP не найден**: текст "⚠️ Сервисная ошибка, починим скоро. Вернитесь через полчаса" + кнопки "Позвонить" + "К списку"
- **SIP занят**: текст "⚠️ Линия занята, попробуйте через пару минут" + кнопки "Позвонить" + "К списку"
- **Unitalk API упал**: текст "⚠️ Проблемы с телефонией, попробуйте через полчаса" + кнопки "Позвонить" + "К списку"
- **Неверный номер**: текст "⚠️ Номер неверный, обзванивайте следующих" + только "К списку". Записать `unitalk_state="WRONG_PHONE"` → контакт считается обработанным (📵 в списке)
### D. Убрать `sip_line` из менеджера
- Удалить `sip_line` из `Manager` модели, `manager` таблицы, `ManagerRepository`
- Брать SIP из `Settings.trainee_sip_line` (env) — один на всех
- Убрать `sip_line` из `dialog_data`, `onboarding_getter`, `batch_list_getter`, `start.py` FSM persistence
- Topic trainee card: убрать отображение SIP
### E. Sentry integration
- `sentry-sdk` dependency
- DSN в `.env` (`SENTRY_DSN`)
- Все необработанные ошибки → Sentry автоматически
- Контекст: `telegram_id`, `contact_id`, `manager_id` через Sentry scope
### F. Managed Redis (Upstash) — config only
- Замена: `REDIS_URL=rediss://...upstash.io:6379` в `.env`
- Код не меняется — `Redis.from_url()` работает с любым URL
- Документировать в README
### Rules to update after Phase 28
- `error-handling.md` — add retry patterns (`@stamina.retry` on Redis, Supabase), SIP error UX (text on card, not popup)
- `project-structure.md` — add `common/resilient_redis.py`, update Redis section (Upstash), remove `sip_line` from Manager
- `handlers.md` — update SIP error handling (card text instead of popup), `WRONG_PHONE` status
- `templates.md` — new SIP error templates (card-based)
- `dependency-injection.md` — update providers (remove sip_line from manager provider)
- `CLAUDE.md` — remove Phase 29 from upcoming
## Phase 29 (draft) — Dev/Prod split
**Goal:** Разделить dev и prod окружения. Один `main.py` + конфиг через env. Dev-only код вынести из main.
**Scope:**
### A. Settings: env-based mode
- `Settings.environment: str = "dev"` — `dev` / `prod` / `test`
- `.env` — dev (локальный Redis, polling, ConsoleRenderer, seeds)
- `.env.prod` — prod (Upstash, webhook mode, JSONRenderer, Sentry, no seeds)
- `.env.test` — уже существует для тестов
- Запуск: `ENV_FILE=.env.prod python main.py` или `ENVIRONMENT=prod`
### B. Вынести startup/shutdown в `call_bot/bootstrap/`
- `call_bot/bootstrap/__init__.py` — `async def run(settings: Settings)` основной entry point
- `call_bot/bootstrap/dev.py` — `dev_on_startup()` / `dev_on_shutdown()`: seeds, flushdb, ngrok, menu cleanup
- `call_bot/bootstrap/bot.py` — `create_bot()`, `create_dp()`, `setup_container()` — общий код
- `call_bot/bootstrap/webhook.py` — webhook server setup (aiohttp)
- `main.py` — минимальный: `asyncio.run(bootstrap.run(get_settings()))`
### C. Поведение по окружению
| | Dev | Prod |
|---|-----|------|
| Redis | `redis://localhost:6379` | `rediss://...upstash.io:6379` |
| Telegram | Polling | Polling (webhook Telegram позже) |
| Logging | `ConsoleRenderer` | `JSONRenderer` |
| Sentry | Выключен | Включен (Phase 28) |
| Seeds + flushdb | Да | Нет |
| ngrok | Да (если token) | Нет |
| Menu cleanup | Да | Нет |
### D. `.env.prod` в `.gitignore`
- `.env.prod` содержит prod-секреты — не коммитить
- `.env.prod.example` — шаблон с пустыми значениями (коммитится)
### Rules to update after Phase 29
- `project-structure.md` — add `bootstrap/` package, update `main.py` description
- `CLAUDE.md` — document `ENV_FILE` / `ENVIRONMENT` usage
- `dependency-injection.md` — update composition root location (bootstrap/bot.py)
## Phase 30 (draft) — Per-user i18n via Telegram language_code
**Goal:** Показывать тексты на языке пользователя (ru/uz) автоматически по `language_code` из Telegram, вместо глобального `bot_lang`.
**Scope:**
### A. ContextVar в `i18n.py`
- Заменить `get_settings().bot_lang` на `ContextVar[str]` с default `"ru"`
- `_t()` читает из `ContextVar` вместо Settings
- `_plural()` — выбирает `_plural_ru` / `_plural_uz` по текущему языку
- Удалить `bot_lang` из `Settings` (больше не нужен)
### B. LangMiddleware
- `call_bot/middleware/lang.py` — `LangMiddleware(BaseMiddleware)`
- Читает `event.from_user.language_code`, ставит `_lang_var.set("uz" if code.startswith("uz") else "ru")`
- Регистрация: `dp.message.outer_middleware()` + `dp.callback_query.outer_middleware()` — глобально на dispatcher
- Добавить в `get_global_middleware()` список
### C. Обновить шаблоны
- Проверить все вызовы `_t()` — убедиться что работают с ContextVar
- Topic templates (Russian-only) — не затрагиваются
### D. Тесты
- Unit: `_t()` возвращает правильный текст по значению ContextVar
- Unit: LangMiddleware ставит правильный язык по `language_code`
- Integration: handler получает текст на языке пользователя
### Rules to update after Phase 30
- `project-structure.md` — add `middleware/lang.py`
- `middleware.md` — document LangMiddleware
- `templates.md` — update: language determined per-user, not globally
- `CLAUDE.md` — remove `bot_lang` from Settings description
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