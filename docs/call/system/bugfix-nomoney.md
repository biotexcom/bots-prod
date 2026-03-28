# Багфикс: NOMONEY — неизвестный статус от Unitalk

## Проблема

24 марта Unitalk вернул `state = "NOMONEY"` в webhook CALL_END — на аккаунте кончились деньги. `CallResult` enum не содержит этот статус → `ValueError` → карточка не перерисовалась → девушка видит "Звонок идёт..." вечно.

```
ValueError: 'NOMONEY' is not a valid CallResult
```

Логи с сервера (`bots-prod-webhook-1`, 2026-03-24T14:16:21):
```json
{"contact_id": 2509, "unitalk_state": "NOMONEY", "event": "webhook_call_end"}
{"event": "webhook_render_failed", "exception": "ValueError: 'NOMONEY' is not a valid CallResult"}
```

## Корневая причина

`CallResult` enum содержит только 4 статуса: `ANSWER`, `NOANSWER`, `BUSY`, `FAIL`. Unitalk может вернуть и другие (`NOMONEY`, `ANSW_RJCT`, и возможно ещё). Любой неизвестный статус ломает бота.

## Решение

### 1. Добавить известные статусы в `CallResult`

```python
# call_bot/models/enums.py
class CallResult(StrEnum):
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
```

### 2. Обработать неизвестные статусы без падения

В `RedisCallState.get_state()` и `get_batch_states()` — если статус неизвестный, не падать:

```python
try:
    result = CallResult(data["result"])
except ValueError:
    result = CallResult.FAIL  # fallback: показать как "не дозвонилась"
    logger.warning("unknown_call_result", raw_result=data["result"])
```

### 3. Текст для девушки

В `ContactCardTemplates.call_result_text()`:

```python
if unitalk_state == "NOMONEY":
    return "⚠️ Сервисная ошибка, починим скоро"
```

Девушка видит: сервисная ошибка. Не "Не дозвонилась" — потому что это не её контакт виноват, а наш аккаунт.

### 4. Алерт менеджеру

В `unitalk.py` webhook handler — после `set_result()`:

```python
if payload.call.state == "NOMONEY":
    logger.error("unitalk_nomoney", contact_id=contact_id)
```

`logger.error()` → `TelegramErrorHandler` → сообщение в error-топик → менеджер видит "NOMONEY" → пополняет баланс.

### 5. Шаблон (ru + uz)

```python
@staticmethod
def call_result_nomoney() -> str:
    return _t(
        ru="⚠️ Сервисная ошибка, починим скоро. Вернитесь через полчаса",
        uz="⚠️ Xizmat xatosi, tez orada tuzatamiz. Yarim soatdan keyin qayting",
    )
```

## Файлы для изменения

| Файл | Что менять |
|------|-----------|
| `call_bot/models/enums.py` | Добавить `NOMONEY` в `CallResult` |
| `call_bot/repositories/redis_call_state.py` | try/except на `CallResult(data["result"])` в `get_state()` и `get_batch_states()` |
| `call_bot/features/trainee/templates/contact_card.py` | Добавить `call_result_nomoney()` + маппинг в `call_result_text()` |
| `call_bot/api/routes/unitalk.py` | `logger.error("unitalk_nomoney")` после set_result |

## Тесты

- Unit: `CallResult("NOMONEY")` не падает
- Unit: `CallResult("UNKNOWN_STATE")` → fallback, не ValueError
- Unit: `call_result_text(unitalk_state="NOMONEY")` → "⚠️ Сервисная ошибка..."
- Integration: webhook с `state="NOMONEY"` → карточка перерисовывается без ошибки
