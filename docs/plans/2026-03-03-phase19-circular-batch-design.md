# Phase 19: Circular Batch — Design
## Scope
**Входит:**
1. `BatchService` rewrite — circular cursor, manager spread
2. FSM batch в Redis (`dialog_data`) — batch хранится в state, не в DB status
3. Batch lock — нет нового батча пока не обработаны все 10
4. `call_result` окно адаптировать — кнопки пишут `call_state` в FSM batch вместо DB
5. `batch_list` getter — читает из FSM, показывает иконки статуса
6. Удалить `CallResultService`, `CallResultProvider`, `CallResult`
7. Новые методы в `ContactReader` / `ContactRepository`
8. Новые шаблоны в `ManagerTemplates` (иконки, кнопка "Новый список")
**Не входит (Phase 20+):**
- Кнопка "Позвонить" через UnitalkService
- Удаление call_result окна и tel: ссылки
- Webhook обработка (Phase 21)
## Подход
Cursor в FSM state (dialog_data). BatchService stateless — cursor приходит извне.
**Обоснование:** FSM state через aiogram уже в Redis, переживает рестарты. Cursor и batch — часть состояния менеджера.
**Отвергнут:** Отдельный Redis key (`batch:cursor:{manager_id}`) — новая зависимость, нарушает layered architecture.
## Поток данных
### Было
```
/start → BatchService.get_batch() → DB (status='new') → список
  → выбрал контакт → карточка → "Результат" → 3-е окно
  → "Дозвонилась" → CallResultService.record() → DB UPDATE status
  → назад к списку → снова DB запрос
```
### Стало
```
/start → first_request:
  calc_start_position(manager_index, manager_count) → DB offset query
  → get_batch(cursor) → DB (WHERE id > cursor) → сохранить batch в FSM (Redis)
  → повторные открытия → читать из FSM, в DB не ходить
  → выбрал контакт → карточка → "Дозвонилась" → FSM batch[i].call_state = "reached"
  → назад к списку → FSM с иконками ⬜/✅/❌
  → все 10 обработаны → кнопка "Новый список" → get_batch(last_id) → новый cursor
```
## FSM batch structure
```python
# dialog_data (Redis через aiogram FSM)
{
    "batch": [
        {"contact_id": 123, "call_state": None},
        {"contact_id": 124, "call_state": "reached"},
        {"contact_id": 125, "call_state": "not_reached"},
        # ... 10 items
    ],
    "last_contact_id": 132,  # cursor для следующего батча
}
```
`call_state` значения: `None` (не обработан), `"reached"`, `"not_reached"`.
## Batch lock
- Проверка: `all(e["call_state"] is not None for e in batch)`
- Не все обработаны → кнопка "Новый список" скрыта (`when="all_processed"`)
- Все обработаны → кнопка видна
## Manager spread (стартовая позиция)
- Сортировать активных менеджеров по `id` (из БД)
- `manager_index` = позиция текущего менеджера в отсортированном списке
- `offset = (total_contacts // manager_count) * manager_index`
- `start_id` = ID контакта на позиции `offset`
- Вычисляется один раз при первом запросе (когда `batch` отсутствует в FSM)
## Изменения по файлам
### `services/batch_service.py` — полный rewrite
- `get_batch(last_contact_id: int | None) -> list[Contact]` — circular cursor
- `calc_start_position(manager_index, manager_count) -> int` — стартовый cursor
- Wrap around: если контакты кончились → `after_id=0`
- Stateless: cursor приходит извне
### `services/protocols.py` — 3 новых метода в ContactReader
- `get_batch_after(after_id: int, count: int) -> list[Contact]` — cursor-based
- `count_all() -> int` — `SELECT count(*)`
- `get_id_at_offset(offset: int) -> int` — ID на позиции offset
### `repositories/contact_repo.py` — реализация новых методов
- `get_batch_after()` — `WHERE id > after_id ORDER BY id LIMIT count`
- `count_all()` — `SELECT count(*)` exact
- `get_id_at_offset()` — `ORDER BY id RANGE(offset, offset)`
### `features/manager/dialog/windows/batch_list.py` — getter из FSM
- Первый запуск: `calc_start_position` → `get_batch` → сохранить в `dialog_data`
- Повторные: читать `dialog_data["batch"]`
- Иконки статуса из `ManagerTemplates`
- `all_processed` флаг для кнопки "Новый список"
- Новый `on_new_batch` on_click handler
- Новый `NEW_BATCH_BUTTON` виджет (`when="all_processed"`)
### `features/manager/dialog/windows/call_result.py` — FSM вместо DB
- `on_reached_impl` / `on_not_reached_impl` — обновляют `dialog_data["batch"]`
- Убрана зависимость от `CallResultService`
- DI wrapper без `FromDishka[CallResultService]`
### `features/manager/dialog/__init__.py` — добавить NEW_BATCH_BUTTON
- `NEW_BATCH_BUTTON` в Window batch_list
### `features/manager/templates.py` — новые шаблоны
- `status_icon(call_state)` — `⬜` / `✅` / `❌`
- `btn_new_batch()` — текст кнопки "Новый список"
### Удалить
| Файл | Причина |
|---|---|
| `services/call_result_service.py` | Результат в FSM, не в DB |
| `providers/call_result.py` | Нет сервиса → нет провайдера |
| `CallResult` из `services/results.py` | Не используется |
## Оптимизации (из скиллов)
- **Cursor pagination** (не OFFSET для батча) — `WHERE id > last_id ORDER BY id LIMIT 10`
- **Один запрос для spread** — `count_all()` + `get_id_at_offset()` вместо загрузки всех ID
- **FSM read без DB** — повторные открытия batch_list не ходят в БД
- **`__slots__`** на BatchService — экономия памяти
- **Materialized list** — 10 контактов нужны целиком для UI (индексация, len)
