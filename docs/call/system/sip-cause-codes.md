# SIP Cause Codes — автоматизация по результату звонка

## Зачем
Unitalk возвращает поле `cause` (SIP cause code, стандарт ITU-T Q.850) в каждом завершённом звонке. По этому коду бот **автоматически** определяет что делать с контактом — без участия девушки. Девушка выбирает статус вручную **только** когда дозвонилась и поговорила.

## Проверено на реальных данных (24 марта 2026)

| state | cause | count | Что это |
|-------|-------|-------|---------|
| ANSWER | 16 | 14 | Дозвонились, нормальный разговор |
| NOANSWER | 16 | 68 | Не взяли трубку |
| BUSY | 17 | 3 | Занято или сбросили |
| NOMONEY | 16 | 4 | Нет денег на аккаунте Unitalk |

Дополнительные поля из History API (ранее не использовались):
- `cause: int` — SIP cause code
- `link: str | null` — URL записи разговора (только для ANSWER)
- `cost: int | null` — стоимость звонка

## SIP cause codes — справочник

### Основные (встретятся чаще всего)

| Код | Значение | Категория | Действие |
|-----|----------|-----------|----------|
| 1 | Номер не существует | `INVALID` | Убрать из базы |
| 16 | Нормальное завершение | `OK` | Всё ОК |
| 17 | Занято | `RETRY` | Перезвонить |
| 18 | Не отвечает (гудки идут, никто не берёт) | `RETRY` | Перезвонить |
| 19 | Не отвечает (абонент не реагирует) | `RETRY` | Перезвонить |
| 21 | Вызов отклонён (нажал "Отбой") | `RETRY` | Перезвонить или пропустить |

### Проблемы с номером

| Код | Значение | Категория | Действие |
|-----|----------|-----------|----------|
| 27 | Номер не обслуживается / вне зоны | `RETRY` | Перезвонить позже |
| 28 | Неверный формат номера | `INVALID` | Убрать из базы |
| 34 | Нет свободных каналов | `NETWORK` | Перезвонить (не наша проблема) |

### Проблемы сети/оператора

| Код | Значение | Категория | Действие |
|-----|----------|-----------|----------|
| 38 | Сеть не работает | `NETWORK` | Подождать |
| 41 | Временный сбой | `NETWORK` | Подождать |
| 42 | Перегрузка сети | `NETWORK` | Подождать |
| 127 | Неизвестная ошибка | `NETWORK` | Подождать |

Источник: [Q.850 Cause Codes — ITU-T Standard](https://www.startelecom.ca/resources/q-850-cause-codes/)

## Матрица автоматизации: cause + state → действие

| cause | state | Авто-действие | Девушка нажимает? |
|-------|-------|--------------|-------------------|
| 16 | ANSWER | — | **Да**, выбирает статус |
| 16 | NOANSWER | +1 попытка, остаётся в batch | Нет |
| 17 | BUSY | остаётся в batch | Нет |
| 18/19 | NOANSWER | +1 попытка, остаётся в batch | Нет |
| 21 | BUSY | +1 попытка, остаётся в batch | Нет |
| 1 | FAIL | → `invalid` (убрать из базы) | Нет |
| 28 | FAIL | → `invalid` (убрать из базы) | Нет |
| 27 | NOANSWER | остаётся, перезвонить позже | Нет |
| 38/41/42 | FAIL | ничего не менять, проблема сети | Нет |

**Правило:** девушка выбирает статус **только** при `state == ANSWER`. Всё остальное — автоматика.

## Код — Enums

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


class SipCategory(StrEnum):
    """Категория SIP cause для автоматизации."""

    INVALID = "invalid"     # номер мёртвый → убрать из базы
    RETRY = "retry"         # временная проблема → перезвонить
    NETWORK = "network"     # проблема сети → подождать
    OK = "ok"               # нормальное завершение
```

## Код — Маппинг категорий

```python
# call_bot/models/enums.py

SIP_CAUSE_CATEGORY: dict[int, SipCategory] = {
    1: SipCategory.INVALID,      # номер не существует
    28: SipCategory.INVALID,     # неверный формат
    16: SipCategory.OK,          # нормальное завершение
    17: SipCategory.RETRY,       # занято
    18: SipCategory.RETRY,       # не отвечает (гудки)
    19: SipCategory.RETRY,       # не отвечает (нет реакции)
    21: SipCategory.RETRY,       # отклонил
    27: SipCategory.RETRY,       # не обслуживается
    34: SipCategory.NETWORK,     # нет каналов
    38: SipCategory.NETWORK,     # сеть не работает
    41: SipCategory.NETWORK,     # временный сбой
    42: SipCategory.NETWORK,     # перегрузка
    127: SipCategory.NETWORK,    # неизвестная ошибка
}

SIP_CAUSE_DESCRIPTION: dict[int, str] = {
    1: "Номер не существует",
    16: "Нормальное завершение",
    17: "Занято",
    18: "Не отвечает (гудки)",
    19: "Не отвечает (нет реакции)",
    21: "Вызов отклонён",
    27: "Не обслуживается / вне зоны",
    28: "Неверный формат номера",
    34: "Нет свободных каналов",
    38: "Сеть не работает",
    41: "Временный сбой",
    42: "Перегрузка сети",
    127: "Неизвестная ошибка",
}
```

## Код — Автоматизация в webhook handler

```python
# В unitalk.py или в новом сервисе CallResultProcessor

cause = payload.call.cause
state = payload.call.state
category = SIP_CAUSE_CATEGORY.get(cause, SipCategory.RETRY)

if state == "ANSWER":
    # Дозвонились → показать кнопки статусов девушке
    # Девушка сама выберет: заинтересована / отказ / перезвонить
    pass

elif category == SipCategory.INVALID:
    # cause=1 или cause=28 → номер мёртвый
    await contact_repo.update_status(contact_id, "invalid")
    # Контакт больше никому не выдаётся

elif category == SipCategory.RETRY:
    # cause=17/18/19/21/27 → перезвонить
    await contact_repo.increment_attempts(contact_id)
    # Контакт остаётся в batch девушки

elif category == SipCategory.NETWORK:
    # cause=38/41/42/127 → проблема сети, не наша
    logger.warning("network_issue", cause=cause, contact_id=contact_id)
    # Ничего не меняем, контакт остаётся как был
```

## Неизвестный cause code

Если Unitalk вернул код, которого нет в `SIP_CAUSE_CATEGORY` — fallback на `SipCategory.RETRY`:
```python
category = SIP_CAUSE_CATEGORY.get(cause, SipCategory.RETRY)
```
Безопасный вариант: перезвонить. Лучше лишний раз позвонить, чем потерять контакт.

## Изменения в моделях Unitalk

Добавить `cause` в обе модели (`call_bot/models/unitalk.py`):
```python
class CallData(BaseModel):
    # ... существующие поля ...
    cause: int | None = None

class HistoryCallEntry(BaseModel):
    # ... существующие поля ...
    cause: int | None = None
    link: str | None = None
    cost: int | None = None
```
