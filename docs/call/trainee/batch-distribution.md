# Распределение контактов между девушками (batch distribution)

> Этот файл описывает **бизнес-логику** распределения контактов. Реализовано в Phase 60.

## Зачем
Когда несколько девушек работают одновременно — каждая получает свои контакты, без пересечений. Атомарность через `FOR UPDATE SKIP LOCKED` в Postgres.

## Жизненный цикл контакта

| Status | Значение | Выдаётся другим? |
|--------|----------|------------------|
| `new` | Свободен | Да |
| `assigned` | Выдан девушке, видит в списке | Нет |
| `called` | Обзвонён, обработан | Нет, никогда |

Переходы:
- `new` → `assigned` — выдача batch через `assign_batch()` RPC
- `assigned` → `called` — вебхук (ANSWER, NOANSWER, BUSY, FAIL) / 🔄 refresh / WRONG_PHONE
- `assigned` → `new` — /start (reconcile_and_release: обзвоненным ставит called, остальных возвращает в new)

**НЕ переходят в `called`:** NOMONEY, BUSYOUT, SIP_NOT_FOUND, SIP_BUSY, API_DOWN — системные ошибки, контакт остаётся `assigned`.

## Выдача контактов

Девушка нажимает "Понятно" или "Новый список" → `assign_batch(telegram_id, count, after_id)`:
1. Берёт `count` свободных контактов (`status=new`, `id > after_id`)
2. Атомарно помечает `status=assigned`, `assigned_to=telegram_id`
3. Если нет контактов после `after_id` — wrap-around с `after_id=0`
4. `last_contact_id` сохраняется в Redis для следующего batch

Новая девушка: `calc_start_position()` вычисляет стартовый ID (делит базу на число активных).

## "Новый список"

Кнопка появляется **только когда все 10 контактов processed** (обработаны). NOMONEY, BUSYOUT и SIP ошибки НЕ processed → кнопка не появится пока девушка не перезвонит.

## /start (перезапуск)

1. `reconcile_and_release(telegram_id)`:
   - Получает assigned_ids из БД
   - Проверяет Redis (`get_batch_states`) — у кого есть результат
   - Обзвоненным (кроме NOMONEY и BUSYOUT) → `mark_called_batch`
   - Остальным → `release_assigned` (status → new)
   - `mark_called_batch` и `release_assigned` выполняются параллельно через `TaskGroup`
2. `reset_keep_cursor` — чистит batch и msg_id, но сохраняет `last_contact_id`
3. `call_state.reset` — чистит Redis call state

## Когда status меняется на `called`

| Событие | Где в коде | Примеры |
|---------|------------|---------|
| Вебхук CALL_END | `unitalk.py` → `mark_called()` | ANSWER, NOANSWER, BUSY, FAIL |
| Кнопка 🔄 | `card.py on_refresh` → `mark_called()` | Те же результаты |
| WRONG_PHONE | `card.py on_call` → `mark_called()` | Номер битый |
| /start reconciliation | `batch_service.reconcile_and_release()` → `mark_called_batch()` | Все результаты кроме NOMONEY и BUSYOUT |

**НЕ вызывают `mark_called`:**
- NOMONEY — системная ошибка (нет денег на Unitalk), контакт остаётся `assigned`
- BUSYOUT — системная ошибка (все линии заняты на Unitalk), контакт остаётся `assigned`
- SIP_NOT_FOUND, SIP_BUSY, API_DOWN — ошибки до звонка, контакт остаётся `assigned`

## Цвет кнопки в batch списке

| Состояние | Цвет | processed? |
|-----------|------|------------|
| Не звонила / NOMONEY / BUSYOUT / SIP ошибки | Синий (primary) | Нет |
| ANSWER | Зелёный (success) | Да |
| NOANSWER, BUSY, FAIL, WRONG_PHONE | Красный (danger) | Да |

## Колонки в БД

| Колонка | Тип | Назначение |
|---------|-----|------------|
| `status` | `text` | new / assigned / called (CHECK constraint) |
| `assigned_to` | `bigint` | telegram_id девушки (NULL = свободен) |
| `assigned_at` | `timestamptz` | когда выдан |
| `last_call_status` | `text` | последний результат (ANSWER/NOANSWER/WRONG_PHONE/...) |

Индексы: `(status, id)` composite, `(assigned_to) WHERE status='assigned'` partial.
RPC функция: `call_bot.assign_batch(p_telegram_id, p_count, p_after_id)` с `SET search_path = call_bot, public`.

## Связь с contact-funnel

batch-distribution отвечает за **механику выдачи**: new → assigned → called → обратно new.
contact-funnel (отдельный спек) отвечает за **бизнес-правила после звонка**: когда возвращать в пул, когда банить навсегда, когда закреплять за менеджером.
