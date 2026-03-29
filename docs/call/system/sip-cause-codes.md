# SIP Cause Codes — шаблоны карточки по результату звонка

## Зачем
Unitalk возвращает поле `cause` (SIP cause code, стандарт ITU-T Q.850) в каждом завершённом звонке. Комбинация `state + cause` определяет какой **текст** показать девушке в карточке контакта.

## Реальные данные (март 2026, 866 исходящих звонков через бот)

| state | cause | talk | count | % | Что это |
|-------|-------|------|-------|---|---------|
| NOANSWER | 16 | 0 | 565 | 65% | Не взяли трубку |
| ANSWER | 16 | >0 | 254 | 29% | Дозвонились, поговорили |
| BUSY | 17 | 0 | 22 | 2.5% | Занято |
| FAIL | 41 | 0 | 14 | 1.6% | Временный сбой сети |
| FAIL | 1 | 0 | 5 | 0.6% | Номер не существует |
| NOMONEY | 16 | 0 | 3 | 0.3% | Нет денег на аккаунте Unitalk |
| BUSYOUT | 16 | 0 | 3 | 0.3% | ? (уточнить у Unitalk) |

Источник: Unitalk History API, `direction=OUT`, `2026-03-01..2026-03-29`.
cause=16 ("Normal Clearing" по Q.850) — самый частый код (95%). Означает "звонок завершён штатно" — не говорит, ответили или нет. Только `state` + `secondsTalk` это определяют.

## Шаблоны карточки (state + cause → текст девушке)

| # | state | cause | Текст RU | Текст UZ | 📞 |
|---|-------|-------|----------|----------|----|
| 1 | ANSWER | 16 | ✅ Дозвонилась ({sec} сек) | ✅ Javob berdi ({sec} sek) | Нет |
| 2 | NOANSWER | 16 | 📵 Не берёт трубку | 📵 Telefon ko'tarmayapti | Да |
| 3 | BUSY | 17 | 📵 Занято | 📵 Band | Да |
| 4 | FAIL | 41 | ⚠️ Временный сбой сети, попробуйте позже | ⚠️ Vaqtinchalik tarmoq xatosi, keyinroq urinib ko'ring | Да |
| 5 | FAIL | 1 | ❌ Номер не существует или не обслуживается | ❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi | Нет |
| 6 | NOMONEY | 16 | 🛑 Деньги закончились, пополните баланс | 🛑 Pul tugadi, balansni to'ldiring | Нет |
| 7 | BUSYOUT | 16 | ⚠️ Неизвестная ошибка, попробуйте ещё раз | ⚠️ Noma'lum xato, qaytadan urinib ko'ring | Да |
| 8 | * | * | ⚠️ Неизвестная ошибка, попробуйте ещё раз + `logger.error` | ⚠️ Noma'lum xato, qaytadan urinib ko'ring | Да |

📞 = кнопка "Позвонить": **Нет** для ANSWER, мёртвых номеров (cause=1) и 🛑 ошибок (NOMONEY, SIP_NOT_FOUND). Разблокировка через `/start` или будущий call-refresh (🔄).
Шаблон #8 (fallback) — для любой неизвестной комбинации state+cause. Обязательно `logger.error("unknown_call_combo")` → попадёт в error-топик Telegram.

### Иконки категорий
| Иконка | Категория | Что делать |
|--------|-----------|------------|
| ✅ | дозвонилась | — |
| 📵 | не дозвонилась (номер рабочий) | перезвони |
| ⚠️ | системная проблема | подожди |
| 🛑 | требует вмешательства (деньги, SIP) | исправь |
| ❌ | номер мёртвый | пропусти |

### Изменения иконок в ошибках ДО звонка (CallError)
Обновить `call_error_no_sip()` — иконку ⚠️ → 🛑 (требует вмешательства менеджера):
```python
# Было: ⚠️ Ваш SIP номер не работает
# Стало: 🛑 Ваш SIP номер не работает
```

## Отлов неизвестных комбинаций

В webhook handler (`call_bot/api/routes/unitalk.py`), после `set_result()`:
```python
_KNOWN_COMBOS: frozenset[tuple[str, int]] = frozenset({
    ("ANSWER", 16),
    ("NOANSWER", 16),
    ("BUSY", 17),
    ("FAIL", 41),
    ("FAIL", 1),
    ("NOMONEY", 16),
    ("BUSYOUT", 16),
})

if (state, cause) not in _KNOWN_COMBOS:
    logger.error(
        "unknown_call_combo",
        state=state,
        cause=cause,
        contact_id=contact_id,
    )
```
`logger.error` → `TelegramErrorHandler` → сообщение в error-топик → менеджер видит новую комбинацию → добавляем шаблон.

## SipCause enum

```python
# call_bot/models/enums.py

class SipCause(IntEnum):
    """SIP cause codes (Q.850 standard)."""

    # --- Основные ---
    NUMBER_NOT_EXISTS = 1
    NORMAL_CLEARING = 16
    USER_BUSY = 17
    NO_ANSWER = 18
    NO_RESPONSE = 19
    CALL_REJECTED = 21

    # --- Проблемы с номером ---
    OUT_OF_SERVICE = 27
    INVALID_FORMAT = 28
    NO_CHANNELS = 34

    # --- Проблемы сети ---
    NETWORK_DOWN = 38
    TEMPORARY_FAILURE = 41
    NETWORK_OVERLOAD = 42
    INTERWORKING = 127
```

Используется при маппинге шаблонов (через try/except, как `_parse_call_result` — неизвестный код не крашит).

## Изменения в моделях Unitalk

Добавить `cause` в обе модели (`call_bot/models/unitalk.py`):
```python
class CallData(BaseModel):
    # ... существующие поля ...
    cause: int | SipCause | None = None

class HistoryCallEntry(BaseModel):
    # ... существующие поля ...
    cause: int | SipCause | None = None
```

Тип `int | SipCause | None` — переходный вариант. Pydantic v2 возвращает `int` (не кастит в `SipCause` при union). Не падает на неизвестных кодах.
**Правило:** когда все реальные cause коды будут собраны и добавлены в `SipCause` — убрать `int` из union, оставить `SipCause | None`. До этого момента `int` остаётся как safety net.

## Изменения в RedisCallState + ContactState

`cause` должен пройти через Redis до карточки. Паттерн как `lang`:

1. **`set_result()`** — добавить параметр `cause: int | None`, сохранять в Redis JSON blob
2. **`get_state()` / `get_batch_states()`** — читать `cause` из data, передавать в `ContactState`
3. **`ContactState`** (`call_bot/models/call_state.py`) — добавить поле `cause: int | None = None`

## Изменения в CallResult enum

Добавить `BUSYOUT` в `CallResult` (`call_bot/models/enums.py`):
```python
class CallResult(StrEnum):
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    BUSYOUT = "BUSYOUT"
    UNKNOWN = "UNKNOWN"
```

## SIP cause codes — справочник Q.850

### Номер рабочий — результат звонка

| Код | Значение | Q.850 |
|-----|----------|-------|
| 16 | Нормальное завершение | Normal Clearing |
| 17 | Занято | User Busy |
| 18 | Не отвечает (гудки) | No User Responding |
| 19 | Не отвечает (нет реакции) | No Answer From User |
| 21 | Вызов отклонён | Call Rejected |

### Проблемы с номером

| Код | Значение | Q.850 |
|-----|----------|-------|
| 1 | Номер не существует | Unallocated Number |
| 27 | Не обслуживается / вне зоны | Destination Out Of Order |
| 28 | Неверный формат номера | Invalid Number Format |

### Проблемы сети/оператора

| Код | Значение | Q.850 |
|-----|----------|-------|
| 34 | Нет свободных каналов | No Circuit/Channel Available |
| 38 | Сеть не работает | Network Out Of Order |
| 41 | Временный сбой | Temporary Failure |
| 42 | Перегрузка сети | Switching Equipment Congestion |
| 127 | Неизвестная ошибка шлюза | Interworking, Unspecified |

Источник: [Q.850 Cause Codes — ITU-T Standard](https://www.startelecom.ca/resources/q-850-cause-codes/)

