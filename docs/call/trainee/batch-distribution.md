# Распределение контактов между девушками (batch distribution)

> **ВНИМАНИЕ: Этот спек — черновик для обсуждения. НЕ реализовывать без согласования всех деталей с пользователем. Каждый пункт требует подтверждения.**

## Зачем
Когда несколько девушек работают одновременно — каждая должна получать свои контакты, без пересечений. Новая девушка не должна обзванивать тех, кого уже обзвонили.

## Текущая проблема
Сейчас `calc_start_position()` распределяет по позиции в списке менеджеров. Если девушка ушла или пришла новая — позиции сдвигаются, возможны пересечения.

## Предлагаемый подход: assigned_to

### Новые колонки в `call_bot.contacts`
```sql
ALTER TABLE call_bot.contacts ADD COLUMN assigned_to bigint;  -- telegram_id девушки
ALTER TABLE call_bot.contacts ADD COLUMN assigned_at timestamptz;
CREATE INDEX idx_contacts_status ON call_bot.contacts (status);
CREATE INDEX idx_contacts_assigned ON call_bot.contacts (assigned_to);
```

### Как работает выдача
```sql
-- Атомарно: выбрать 10 свободных + пометить за девушкой
WITH batch AS (
    SELECT id FROM call_bot.contacts
    WHERE status = 'new'
    ORDER BY id
    LIMIT 10
    FOR UPDATE SKIP LOCKED
)
UPDATE call_bot.contacts
SET status = 'assigned', assigned_to = :trainee_id, assigned_at = now()
WHERE id IN (SELECT id FROM batch)
RETURNING *;
```

> **Обсудить:** `FOR UPDATE SKIP LOCKED` — работает ли через Supabase client? Или нужен raw SQL?

### Сценарии

**Девушка А запрашивает batch:**
```
SELECT 10 WHERE status = 'new' → контакты 1-10
UPDATE SET assigned_to = A → теперь её
```

**Девушка Б запрашивает batch одновременно:**
```
SKIP LOCKED пропускает 1-10 (залочены А)
SELECT 10 WHERE status = 'new' → контакты 11-20
UPDATE SET assigned_to = B
```

**Новая девушка В через неделю:**
```
SELECT 10 WHERE status = 'new' → только свободные контакты
Всё что assigned/interested/invalid — не выдаётся
```

> **Обсудить:** что если у девушки остались необзвоненные контакты из прошлого batch? Сначала их показать или новые?

### "Новый список"

> **Обсудить:** при нажатии "Новый список" — старые необзвоненные контакты:
> - Вариант А: остаются assigned за ней (она к ним вернётся)
> - Вариант Б: освобождаются (status → 'new', assigned_to → null) — другая девушка может получить
> - Вариант В: остаются assigned, но batch показывает только новые

### Девушка ушла (деактивирована)

> **Обсудить:** что с её контактами?
> - Вариант А: освободить все assigned → status = 'new'
> - Вариант Б: оставить assigned (менеджер решает вручную)

## Изменения в коде

> **Обсудить:** текущий `BatchService.get_batch()` и `calc_start_position()` — переписать полностью или адаптировать?

### Что меняется
| Файл | Что |
|------|-----|
| `call_bot/repositories/contact_repo.py` | Новый метод `assign_batch(trainee_id, limit)` с raw SQL |
| `call_bot/services/batch_service.py` | `get_batch()` → использует `assign_batch()` вместо cursor |
| `call_bot/repositories/redis_session.py` | Убрать `last_contact_id` — больше не нужен cursor |
| `call_bot/models/contact.py` | Добавить `assigned_to`, `assigned_at` |

### Что удаляется
- `calc_start_position()` — больше не нужен
- `last_contact_id` в Redis — распределение в БД, не в Redis
