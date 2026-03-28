# Лог звонков (call_log)

## Зачем
Каждый звонок через бота записывается в БД — полная история для аналитики и отладки. Не зависит от Docker логов (ротируются), не зависит от Google Sheets (может быть недоступен). БД — источник правды.

## Что записываем

| Ситуация | `unitalk_state` | `source` |
|----------|----------------|----------|
| Дозвонились | `ANSWER` | `webhook` |
| Не взяли трубку | `NOANSWER` | `webhook` |
| Занято / сбросили | `BUSY` | `webhook` |
| Тех. ошибка соединения | `FAIL` | `webhook` |
| Нет денег на аккаунте | `NOMONEY` | `webhook` |
| Неизвестный статус от Unitalk | как есть (текст) | `webhook` |
| Webhook не пришёл, девушка нажала 🔄 | `null` | `refresh` |
| Неверный номер (ошибка до звонка) | `WRONG_PHONE` | `bot` |

**`unitalk_state` — текст, не enum.** Сохраняем как есть от Unitalk. Если завтра Unitalk добавит новый статус (`CANCEL`, `ANSW_RJCT`, ...) — он запишется без изменений в коде.

## Таблица `call_bot.call_log`

```sql
CREATE TABLE call_bot.call_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id bigint NOT NULL REFERENCES call_bot.contacts(id),
    trainee_id bigint NOT NULL,           -- telegram_id девушки
    phone text NOT NULL,                   -- номер контакта
    unitalk_state text,                    -- ANSWER/NOANSWER/BUSY/FAIL/NOMONEY/null/...
    seconds_talk int NOT NULL DEFAULT 0,   -- длительность разговора
    seconds_full_time int NOT NULL DEFAULT 0, -- полная длительность (с гудками)
    sip_cause int,                         -- SIP cause code (404=не существует, 480=не в сети, 486=занято, 487=сброшен, 503=оператор недоступен)
    unitalk_id bigint,                     -- ID звонка в Unitalk (для сверки)
    source text NOT NULL DEFAULT 'webhook', -- webhook / refresh / bot
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_call_log_contact ON call_bot.call_log (contact_id);
CREATE INDEX idx_call_log_trainee ON call_bot.call_log (trainee_id);
CREATE INDEX idx_call_log_state ON call_bot.call_log (unitalk_state);
CREATE INDEX idx_call_log_created ON call_bot.call_log (created_at);
```

## Когда пишем

### 1. Webhook CALL_END (source = "webhook")
В `unitalk.py` после `call_state.set_result()`:
```python
await call_log_repo.create(
    contact_id=contact_id,
    trainee_id=telegram_id,
    phone=call_state.phone,
    unitalk_state=payload.call.state,     # текст как есть
    seconds_talk=payload.call.seconds_talk,
    seconds_full_time=payload.call.seconds_full_time,
    sip_cause=payload.call.cause,         # SIP cause code
    unitalk_id=payload.call.id,
    source="webhook",
)
```

### 2. Кнопка 🔄 Обновить — результат найден (source = "refresh")
В `card.py` `on_refresh()` после получения результата из History API:
```python
await call_log_repo.create(
    contact_id=contact_id,
    trainee_id=telegram_id,
    phone=phone,
    unitalk_state=history_entry.state,    # может быть None
    seconds_talk=history_entry.seconds_talk,
    seconds_full_time=history_entry.seconds_full_time,
    unitalk_id=history_entry.id,
    source="refresh",
)
```

### 3. Кнопка 🔄 Обновить — результат НЕ найден (source = "refresh")
```python
await call_log_repo.create(
    contact_id=contact_id,
    trainee_id=telegram_id,
    phone=phone,
    unitalk_state=None,                   # звонок потерялся
    source="refresh",
)
```

### 4. Ошибка WRONG_PHONE до звонка (source = "bot")
В `card.py` `on_call_impl()` при `WrongPhoneError`:
```python
await call_log_repo.create(
    contact_id=contact_id,
    trainee_id=telegram_id,
    phone=phone,
    unitalk_state="WRONG_PHONE",
    source="bot",
)
```

## Что НЕ записываем

- Звонки не через бота (webhook без `meta` — уже игнорируются в `unitalk.py`)
- Повторные webhook для того же звонка (дубликаты от Unitalk — проверка по `unitalk_id`)
- Ошибки SIP до начала звонка (`SIP_NOT_FOUND`, `SIP_NOT_READY`) — звонок не состоялся, нечего логировать

## Дедупликация

Unitalk может отправить webhook дважды (retry при timeout). Проверка:
```python
if unitalk_id and await call_log_repo.exists_by_unitalk_id(unitalk_id):
    logger.debug("call_log_duplicate", unitalk_id=unitalk_id)
    return
```

## Примеры SQL-запросов для аналитики

**Статистика по статусам:**
```sql
SELECT unitalk_state, count(*)
FROM call_bot.call_log
GROUP BY unitalk_state
ORDER BY count DESC;
```

**Конверсия по девушке:**
```sql
SELECT trainee_id,
       count(*) as total,
       count(*) FILTER (WHERE unitalk_state = 'ANSWER') as answered
FROM call_bot.call_log
GROUP BY trainee_id;
```

**Потерянные звонки:**
```sql
SELECT * FROM call_bot.call_log
WHERE unitalk_state IS NULL
ORDER BY created_at DESC;
```

**Неизвестные статусы:**
```sql
SELECT unitalk_state, count(*)
FROM call_bot.call_log
WHERE unitalk_state NOT IN ('ANSWER', 'NOANSWER', 'BUSY', 'FAIL', 'NOMONEY', 'WRONG_PHONE')
  AND unitalk_state IS NOT NULL
GROUP BY unitalk_state;
```

**Причины FAIL по SIP-кодам:**
```sql
SELECT sip_cause, count(*)
FROM call_bot.call_log
WHERE unitalk_state = 'FAIL'
GROUP BY sip_cause
ORDER BY count DESC;
```

**Номера не существуют (SIP 404):**
```sql
SELECT contact_id, phone
FROM call_bot.call_log
WHERE sip_cause = 404;
```

## SIP cause codes (справочник)

| Код | Значение | Что делать |
|-----|----------|-----------|
| 200 | OK (успех) | — |
| 404 | Номер не существует | Убрать из базы |
| 480 | Абонент не в сети | Перезвонить позже |
| 486 | Занято | Перезвонить через 5 мин |
| 487 | Вызов сброшен | Перезвонить или пропустить |
| 503 | Оператор недоступен | Подождать, не наша проблема |
| 603 | Номер не обслуживается | Убрать из базы |

## Изменения в моделях Unitalk

Добавить `cause` в обе модели (`call_bot/models/unitalk.py`):
```python
class CallData(BaseModel):
    # ... существующие поля ...
    cause: int | None = None        # SIP cause code

class HistoryCallEntry(BaseModel):
    # ... существующие поля ...
    cause: int | None = None        # SIP cause code
```

## Архитектура

### Новые файлы
```
call_bot/
  models/
    call_log.py                  # CallLog(BaseModel, frozen) — модель записи
  repositories/
    call_log_repo.py             # CallLogRepository — create(), exists_by_unitalk_id()
    protocols.py                 # + CallLogWriter protocol
  providers/
    call_log.py                  # CallLogProvider (REQUEST: repo → CallLogWriter)
```

### Dishka scope
`CallLogWriter` — REQUEST scope (как все репозитории). Инжектится в webhook handler и card handler.
