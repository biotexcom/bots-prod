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

Добавить `UNKNOWN` в `CallResult` + вспомогательная функция:

```python
# call_bot/models/enums.py
class CallResult(StrEnum):
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    UNKNOWN = "UNKNOWN"
```

```python
# call_bot/repositories/redis_call_state.py — новая функция
def _parse_call_result(raw: str | None) -> CallResult | None:
    if not raw:
        return None
    try:
        return CallResult(raw)
    except ValueError:
        logger.error("unknown_call_result", raw_result=raw)
        return CallResult.UNKNOWN
```

`logger.error` → TelegramErrorHandler → алерт в Telegram с точным неизвестным статусом.

Текст для UNKNOWN:
```python
@staticmethod
def call_result_unknown_error() -> str:
    return _t(
        ru="⚠️ Неизвестная ошибка, попробуйте ещё раз",
        uz="⚠️ Noma'lum xato, qaytadan urinib ko'ring",
    )
```

### 3. Обновить тексты ошибок — отдельный текст для каждого типа

Сейчас все сервисные ошибки показывают один текст. Обновить на индивидуальные:

| Ошибка | Когда | Текст RU | Текст UZ |
|--------|-------|----------|----------|
| SIP_NOT_FOUND | До звонка: SIP линия не найдена | ⚠️ Ваш SIP номер не работает | ⚠️ Sizning SIP raqamingiz ishlamayapti |
| SIP_BUSY | До звонка: SIP линия занята | ⚠️ Линия занята, попробуйте через пару минут | ⚠️ Liniya band, bir necha daqiqadan so'ng urinib ko'ring |
| API_DOWN | До звонка: Unitalk API упал | ⚠️ Проблемы с телефонией, попробуйте через полчаса | ⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring |
| NOMONEY | После звонка: нет денег на аккаунте | ⚠️ Деньги закончились, телефония временно недоступна | ⚠️ Pul tugadi, telefoniya vaqtincha ishlamayapti |

Все 4 ошибки показывают кнопку "📞 Позвонить" — девушка может повторить когда проблема решится.

### 4. Обновить шаблоны в `contact_card.py`

```python
# Ошибки до звонка (CallError) — уже существуют, обновить тексты
@staticmethod
def call_error_no_sip() -> str:
    return _t(
        ru="⚠️ Ваш SIP номер не работает",
        uz="⚠️ Sizning SIP raqamingiz ishlamayapti",
    )

@staticmethod
def call_error_sip_busy() -> str:
    return _t(
        ru="⚠️ Линия занята, попробуйте через пару минут",
        uz="⚠️ Liniya band, bir necha daqiqadan so'ng urinib ko'ring",
    )

@staticmethod
def call_error_generic() -> str:
    return _t(
        ru="⚠️ Проблемы с телефонией, попробуйте через полчаса",
        uz="⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring",
    )

# Ошибка после звонка (CallResult) — НОВЫЙ метод
@staticmethod
def call_result_nomoney() -> str:
    return _t(
        ru="⚠️ Деньги закончились, телефония временно недоступна",
        uz="⚠️ Pul tugadi, telefoniya vaqtincha ishlamayapti",
    )
```

### 5. Маппинг в `call_result_text()`

```python
@staticmethod
def call_result_text(*, unitalk_state: str, seconds_talk: int) -> str:
    if unitalk_state == "ANSWER":
        return ContactCardTemplates.call_result_reached(seconds_talk=seconds_talk)
    if unitalk_state == "BUSY":
        return ContactCardTemplates.call_result_busy()
    if unitalk_state == "NOANSWER":
        return ContactCardTemplates.call_result_no_answer()
    if unitalk_state == "FAIL":
        return ContactCardTemplates.call_result_fail()
    if unitalk_state == "NOMONEY":
        return ContactCardTemplates.call_result_nomoney()
    if unitalk_state == "WRONG_PHONE":
        return ContactCardTemplates.call_error_wrong_phone()
    return ContactCardTemplates.call_result_unknown()
```

### 6. Алерт менеджеру

В `unitalk.py` webhook handler — после `set_result()`:

```python
if payload.call.state == "NOMONEY":
    logger.error("unitalk_nomoney", contact_id=contact_id)
```

`logger.error()` → `TelegramErrorHandler` → сообщение в error-топик → менеджер видит "NOMONEY" → пополняет баланс.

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
