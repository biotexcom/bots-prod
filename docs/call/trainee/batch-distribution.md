# Распределение контактов между девушками (batch distribution)

> Реализовано в Phase 60. Расширено в Phase 62 (contact-funnel).

## Зачем
Когда несколько девушек работают одновременно — каждая получает свои контакты, без пересечений. Атомарность через `FOR UPDATE SKIP LOCKED` в Postgres.

## Жизненный цикл контакта (механика)

| Status | Значение | Выдаётся другим? |
|--------|----------|------------------|
| `new` | Свободен, в пуле | Да |
| `assigned` | Выдан девушке, видит в списке | Нет |
| `called` | Обзвонён, ждёт disposition (выбор девушки) | Нет |
| `warm` | Закреплён за девушкой (думает) | Нет |
| `hot` | Закреплён за девушкой (хочет в программу) | Нет |
| `blocked` | Заблокирован оператором, ждёт 30 дней | Нет |
| `archived` | 5x недозвон подряд, ждёт 60 дней | Нет |
| `in_program` | Конечная стадия, менеджер перевёл | Нет |

Переходы:
- `new` → `assigned` — выдача batch через `assign_batch()` RPC
- `assigned` → `called` — вебхук (ANSWER, NOANSWER, BUSY, FAIL) / 🔄 refresh
- `called` → `warm`/`hot`/`blocked`/`archived` — disposition девушки (см. contact-funnel.md)
- `called` → DELETE (contacts_trash) — disposition мусор (rejected, wrong_gender, not_exists, wrong_number)
- `assigned` → остаётся `assigned` при /start (reconcile: обзвоненным ставит called, НЕ освобождает остальных)
- `assigned` → `new` — "Новый список" (`release_and_get_batch`: сначала освобождает всё, потом выдаёт новый batch)
- `warm`/`hot`/`blocked`/`archived` → `assigned` — ленивый возврат через assign_batch по таймеру

**НЕ переходят в `called`:** NOMONEY, BUSYOUT, SIP_NOT_FOUND, SIP_BUSY, API_DOWN — системные ошибки, контакт остаётся `assigned`.
**WRONG_PHONE:** контакт удаляется в `contacts_trash` с причиной `dead_number`.

## Выдача контактов

Девушка нажимает "Понятно" или "Новый список" → `assign_batch(telegram_id, count, after_id)`:
1. Берёт `count` свободных контактов: `status=new` ИЛИ "созревшие" по таймеру (ленивый возврат):
   - disposition `no_answer`/`busy`/`phone_off`/`unavailable` + прошло 3 дня
   - disposition `not_talked`/`no_audio` + прошёл 1 день
   - status `blocked` + прошло 30 дней
   - status `archived` + прошло 60 дней
2. Атомарно помечает `status=assigned`, `assigned_to=telegram_id`
3. Если нет контактов после `after_id` — wrap-around с `after_id=0`
4. `last_contact_id` сохраняется в Redis для следующего batch

Новая девушка: `calc_start_position()` вычисляет стартовый ID (делит базу на число активных).

## /start (перезапуск)

1. Удаляет старые сообщения бота (онбординг + batch) через `bot.delete_messages()` (batch API, до 100 за вызов). Список msg_id хранится в Redis hash
2. `reconcile(telegram_id)`:
   - Получает assigned_ids из БД
   - Проверяет Redis — у кого есть результат звонка
   - Обзвоненным (кроме NOMONEY и BUSYOUT) → `mark_called_batch`
   - **Остальным assigned — ничего не делает**, контакты остаются `assigned` за девушкой
   - Параллельно через `TaskGroup`
3. Чистит batch и msg_id в Redis, но сохраняет `last_contact_id` (курсор)
4. Чистит Redis call state

После reconcile:
- **Returning trainee** → `resume_batch()`: берёт существующие assigned контакты из БД, добивает до 10 новыми если меньше, сохраняет в Redis — девушка продолжает тот же список
- **Новая девушка** (нет assigned) → `calc_start_position()` + обычный `get_batch()`

## "Новый список" (release_and_get_batch)

Кнопка появляется когда все контакты в batch processed. При нажатии — `release_and_get_batch(telegram_id)`:
1. `release_assigned()` — освобождает все assigned контакты (status → new)
2. `get_batch()` — выдаёт следующие 10 после курсора
Иначе чем при /start: там assigned сохраняются, здесь явно освобождаются.

## Цвет кнопки в batch списке

| Состояние | Цвет | processed? |
|-----------|------|------------|
| Не звонила / NOMONEY / BUSYOUT / SIP ошибки | Синий | Нет |
| ANSWER | Зелёный | Да |
| NOANSWER, BUSY, FAIL, WRONG_PHONE | Красный | Да |

## Колонки в БД (contacts)

| Колонка | Тип | Назначение |
|---------|-----|------------|
| `status` | `text` | 8 значений (CHECK constraint) |
| `assigned_to` | `bigint` | telegram_id девушки (NULL = свободен) |
| `assigned_at` | `timestamptz` | когда выдан |
| `last_call_status` | `text` | последний результат от Unitalk |
| `disposition` | `text` | выбор девушки после звонка (Disposition enum) |
| `disposition_at` | `timestamptz` | когда выбрала disposition |
| `disposition_by` | `bigint` | telegram_id девушки которая выбрала |
| `noanswer_streak` | `int` | счётчик недозвонов подряд (0-5) |

## Связь с contact-funnel

batch-distribution отвечает за **механику выдачи**: выдать batch, вернуть в пул, reconcile при /start.
contact-funnel (отдельный спек) отвечает за **бизнес-правила после звонка**: disposition кнопки, таймеры возврата, streak, trash.
