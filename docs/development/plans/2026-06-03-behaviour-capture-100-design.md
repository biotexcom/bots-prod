# Phase: 100% Behavioural Capture (logging foundation)

Date: 2026-06-03 · Type: infra (logging). NO manager-facing behaviour change.

## Goal
Любое действие менеджера реконструируется ИЗ ОДНИХ ЛОГОВ, на всех трёх surface
(обзвон / потенциальные / помощник), каждая строка атрибутирована менеджеру и
девушке. Лента по менеджеру: какую кнопку → в какой последовательности → что
написал → что Claude/бот ответил → какой попап увидел → сколько звонков. Гарантия —
ЦЕНТРАЛЬНЫЙ слой захвата, а не дисциплина каждого из 174 хендлеров.

## Out of scope (СТРОГО)
- **Аналитика / ежедневный отчёт** (воронка, досье, KPI, аномалии, авто-постинг в
  топик) — ОТДЕЛЬНАЯ вторая фича в чистой сессии ПОСЛЕ этого фундамента. Не трогаем.
- **БД-стор событий** — НЕ делаем. Храним в логах (journald на проде = 10 ГБ, срез
  по времени убран, ~год хранения).

## Что строим (Часть A — код)
1. **Новый `BehaviourLogMiddleware`** — единственный источник сырого захвата. На
   `dp.update.outer_middleware`, выше throttle. Эмитит на INFO:
   `button_pressed` (callback_data + порядок) / `message_received` (text /
   content_type) / `popup_shown` (текст попапа). Дополнительно биндит `contact_id`
   из сессии (см. ниже).
2. **`LoggingContextMiddleware`** — добавить `flow_run_id` (uuid4) в contextvars.
3. **`ManagerAccessMiddleware`** — биндит `manager_id` + `manager` (псевдоним) при
   резолве менеджера (он там уже достаётся — без лишнего запроса в БД).
4. **`get_global_middleware()`** — подключить `BehaviourLogMiddleware` последним.
5. **Webhook звонков** (`call_end`/`call_answer`) — биндить `manager_id` из meta.
6. LLM-вход/выход (`normalizer_input_received`/`normalizer_claude_response`) и
   помощник (`qa_answer_sent`: question+answer) УЖЕ логируются — получают
   атрибуцию из contextvars бесплатно, код не трогаем.

## Code anchors (точное current state 2026-06-03 — чтобы Plan не гадал)
- **Список middleware:** `libs/middleware/__init__.py::get_global_middleware()` →
  `[TelegramErrorMiddleware(), LoggingContextMiddleware(), LangMiddleware()]`.
  Подключается в `main.py` (~91-92): `for mw in get_global_middleware(): dp.update.outer_middleware(mw)`.
  → ДОБАВИТЬ `BehaviourLogMiddleware()` ПОСЛЕДНИМ (после Lang).
- **flow_run_id:** `libs/middleware/dispatcher/logging_context.py` сейчас биндит
  `user_id`+`update_type`, `clear_contextvars()` в `finally`. Добавить `flow_run_id`
  в тот же `bind_contextvars`.
- **Бинд менеджера:** `libs/middleware/feature/manager_access.py::_check_access`,
  СРАЗУ после `data[self._data_key] = manager` →
  `structlog.contextvars.bind_contextvars(manager_id=user_id, manager=manager.pseudonym)`.
  Модель: `libs/models/manager.py` (`pseudonym: str`).
- **Сессии (для contact_id):** обзвон —
  `call_bot/repositories/redis_session.py::RedisSession.get_current_contact_id(telegram_id) -> int|None`;
  потенциальные —
  `potential/repositories/redis_potential_session.py::RedisPotentialSession.get_ui_state(tid).opened_contact_id`.
  Сессии резолвятся из `data[CONTAINER_NAME]` (тот же контейнер, что ManagerAccess).
- **Webhook meta:** `call_bot/api/routes/webhook_utils.py::parse_meta(meta) -> tuple[int,int]|None`
  = `(contact_id, telegram_id)`. В `call_end.py`/`call_answer.py` второй = менеджер.
- **Throttle:** `main.py` `dp.callback_query.middleware(ThrottleMiddleware())` (inner) →
  BehaviourLog на `dp.update.outer` автоматически ВЫШЕ него (ловит спам-клики).
- **Попап:** хендлеры ставят `callback_answer.text` (пример
  `call_bot/features/trainee/handlers/card.py:120`), `CallbackAnswerMiddleware(pre=True)`.

## contact_id — определение surface
`BehaviourLogMiddleware` читает СООТВЕТСТВУЮЩУЮ сессию по surface апдейта:
- `callback_query` → по префиксу `callback_data` (потенциальные `Pot*` → potential;
  обзвон `TraineeAction`/`Tab*` → obzvon). Точный список префиксов Plan берёт из `*/callbacks.py`.
- `message` → по активной FSM-группе. Если surface не ясен → читать обе, биндить
  если ровно одна задана.
- Нет открытой карточки / помощник / реклама / список / `/start` → `contact_id` пустой.

## КРИТИЧНО: порядок и POST-фаза
`BehaviourLogMiddleware` (на `dp.update.outer`) исполняется ДО `ManagerAccessMiddleware`
(она на роутере фичи). Значит на ВХОДЕ `manager_id`/`contact_id` ещё не привязаны.
Решение: время нажатия фиксировать на входе, но СОБЫТИЕ эмитить в POST-фазе (после
`await handler`), когда атрибуция уже в contextvars. `popup_shown` — тоже POST
(`callback_answer.text` ставится во время хендлера).

## Часть B — governance (УЖЕ СДЕЛАНО в этой сессии)
`CLAUDE.md`, `.claude/rules/handlers.md`, `.claude/rules/development-plan.md`
(строка-правило + строка бэклога), `.claude/rules/logging.md` (§3 bind+webhook,
§10 попапы/выше-throttle/contact_id-из-сессии, §13 drift-lock). Дублей не создавали.

## Acceptance criteria (DoD) — готово, ЕСЛИ
1. `BehaviourLogMiddleware` зарегистрирован ПОСЛЕДНИМ в `get_global_middleware()`.
2. Каждый callback → `button_pressed`; каждое message → `message_received`; каждый
   попап → `popup_shown`. Всё INFO.
3. Каждое событие несёт `manager_id`+`manager` (для менеджеров), `flow_run_id`, и
   `contact_id` когда карточка открыта.
4. Webhook `call_end`/`call_answer` несут `manager_id` из meta.
5. Хендлеры НЕ добавляют сырого лога кнопок/сообщений (нет дублей).
6. `normalizer_*` и `qa_answer_sent` — без изменений кода.
7. Аналитика/отчёт — НЕ тронуты.
8. Тесты: юнит на каждый тип события + drift-lock зелёные; полный suite зелёный.
9. Нет manager-facing строк, нет миграций БД, нет cross-project импортов.

## Файловая карта
| Файл | Изменение |
|---|---|
| `libs/middleware/dispatcher/behaviour_log.py` | НОВЫЙ — button_pressed/message_received/popup_shown + bind contact_id |
| `libs/middleware/dispatcher/logging_context.py` | + flow_run_id |
| `libs/middleware/feature/manager_access.py` | bind manager_id + manager |
| `libs/middleware/__init__.py` | подключить BehaviourLogMiddleware (последним) |
| `call_bot/api/routes/call_end.py`, `call_answer.py` | bind manager_id из meta |
| `docs/{call,potential,qa}/logging-events.md` | зарегистрировать новые события |
| `tests/libs/logging/test_behaviour_capture.py` | НОВЫЙ drift-lock |
| `tests/libs/middleware/.../test_behaviour_log.py` | НОВЫЙ юнит middleware |

## Cold-start (как Plan-сессия не поплывёт)
- **Читать в основном контексте:** `CLAUDE.md` → `.claude/rules/{development-plan,logging,middleware,handlers}.md`
  → этот дизайн → скиллы `async-python-patterns`, `structured-logging`, `telegram-features`, `python-testing-strategies`.
- **Жёсткие инварианты:** (a) ОДИН центральный источник, никакого сырого лога в
  хендлерах; (b) эмит в POST-фазе ради атрибуции; (c) middleware последним; (d)
  contact_id из сессии по surface; (e) аналитика OUT of scope.
- **Audit trail** (скиллы read/skipped) в плане ОБЯЗАТЕЛЕН.
- **Цель плана:** TDD-шаги под Acceptance criteria, файлы — из «Файловой карты».
