# Воронка контактов (contact funnel)

> **ВНИМАНИЕ: Этот спек — черновик для обсуждения. НЕ реализовывать без согласования всех деталей с пользователем. Каждый пункт требует подтверждения. Особенно: список ручных статусов, лимиты попыток, правила архивации.**

## Зачем
После звонка контакт должен куда-то двигаться: заинтересована → в работу, отказ → в архив, не дозвонилась 5 раз → в архив. Без воронки все контакты копятся в одном статусе и непонятно что с ними делать.

## Статусы контакта

### Полная схема
```
new → assigned → [звонок] → ?
                              ├── interested   — заинтересована (ручной)
                              ├── in_program   — в программе (ручной)
                              ├── callback     — перезвонить позже (ручной)
                              ├── refused      — полный отказ (ручной)
                              ├── wrong_person — ошиблись номером / мужчина (ручной)
                              ├── not_interested — не интересно (ручной)
                              ├── invalid      — номер нерабочий (автоматический)
                              └── no_answer    — не дозвонились N раз (автоматический)
```

### Enum
```python
class ContactStatus(StrEnum):
    NEW = "new"                     # загружен из CSV, ещё никому не выдан
    ASSIGNED = "assigned"           # выдан девушке, в работе
    INTERESTED = "interested"       # заинтересована → горячий лид
    IN_PROGRAM = "in_program"       # в программе → финал
    CALLBACK = "callback"           # перезвонить позже
    REFUSED = "refused"             # полный отказ
    WRONG_PERSON = "wrong_person"   # ошиблись номером / мужчина
    NOT_INTERESTED = "not_interested" # не интересно
    INVALID = "invalid"             # номер нерабочий (авто)
    NO_ANSWER = "no_answer"         # не дозвонились N раз (авто)
```

> **Обсудить:** этот список статусов — правильный? Нужно добавить/убрать/переименовать?

## Два типа статусов

### Автоматические (бот ставит сам, девушка не нажимает)

| Условие | Новый статус | Источник |
|---------|-------------|---------|
| `sip_cause = 1` (номер не существует) | `invalid` | webhook cause |
| `sip_cause = 28` (неверный формат) | `invalid` | webhook cause |
| `WRONG_PHONE` от Unitalk API | `invalid` | directCall ошибка |
| 3x `sip_cause = 27` (не обслуживается) | `invalid` | call_log count |
| 5x подряд NOANSWER | `no_answer` | call_log count |

> **Обсудить:** лимиты 3 и 5 — правильные? Или другие числа?

### Ручные (девушка нажимает кнопку после ANSWER)

| Кнопка | Статус | В архив? |
|--------|--------|----------|
| Заинтересована | `interested` | Нет, горячий лид |
| В программе | `in_program` | Нет, финал |
| Перезвонить | `callback` | Нет, появится снова |
| Отказ полный | `refused` | Да, сразу |
| Ошиблись номером | `wrong_person` | Да, сразу |
| Не интересно (1-й раз) | `not_interested` | Нет, остаётся |
| Не интересно (2-й раз) | `not_interested` | Да, архив |

> **Обсудить:** "Не интересно" — архивировать после 2-й попытки? Или после 1-й?
> **Обсудить:** нужна ли кнопка "Перезвонить"? Или достаточно — контакт остаётся в batch?
> **Обсудить:** текст каждой кнопки на русском и узбекском

## Кнопки статусов на карточке (после ANSWER)

```
✅ Дозвонилась (45 сек)

[🟢 Заинтересована] [🔄 Перезвонить]
[🚫 Не интересно] [❌ Отказ]
[👤 Ошиблись номером]
```

> **Обсудить:** расположение кнопок — сколько в ряд? Порядок? Иконки?

## Правила автоархивации

### По SIP cause (из `call_log`)
```python
# После каждого звонка — проверить нужно ли архивировать
async def check_auto_archive(contact_id: int) -> ContactStatus | None:
    # 1. Мгновенный архив по cause
    if sip_cause in (SipCause.NUMBER_NOT_EXISTS, SipCause.INVALID_FORMAT):
        return ContactStatus.INVALID

    # 2. N попыток cause=27 → архив
    count_27 = await call_log_repo.count_by_cause(contact_id, cause=27)
    if count_27 >= 3:
        return ContactStatus.INVALID

    # 3. N попыток NOANSWER → архив
    noanswer_count = await call_log_repo.count_consecutive_noanswer(contact_id)
    if noanswer_count >= 5:
        return ContactStatus.NO_ANSWER

    return None  # не архивировать
```

> **Обсудить:** `count_consecutive_noanswer` — подряд или всего? Если девушка дозвонилась, а потом 5 раз не дозвонилась — архивировать? Наверное подряд.

### По ручному статусу
```python
if manual_status == "refused":
    return ContactStatus.REFUSED  # сразу архив

if manual_status == "wrong_person":
    return ContactStatus.WRONG_PERSON  # сразу архив

if manual_status == "not_interested":
    count = await call_log_repo.count_manual_status(contact_id, "not_interested")
    if count >= 2:
        return ContactStatus.NOT_INTERESTED  # архив после 2-й
```

## Callback — перезвонить позже

> **Обсудить:** нужна ли эта фича? Если да:

```
Девушка нажала "Перезвонить"
→ status = 'callback'
→ contacts.callback_at = now() + 7 days
→ Контакт исчезает из batch
→ Через 7 дней: status = 'assigned' → появляется в batch снова
```

> **Обсудить:** через сколько дней перезванивать? 3? 7? Девушка выбирает?

## Что видно в batch

```sql
-- Контакты для batch: только new (для новых) и assigned за этой девушкой
SELECT * FROM contacts
WHERE status = 'new'                              -- свободные
   OR (status = 'assigned' AND assigned_to = :tid) -- её незавершённые
ORDER BY id
LIMIT 10
```

Контакты со статусом `interested`, `refused`, `invalid`, `no_answer`, `in_program`, `wrong_person` — **не показываются** в batch. Они в Google Sheets и в аналитике.

## Новые колонки в `call_bot.contacts`

```sql
ALTER TABLE call_bot.contacts ADD COLUMN assigned_to bigint;
ALTER TABLE call_bot.contacts ADD COLUMN assigned_at timestamptz;
ALTER TABLE call_bot.contacts ADD COLUMN call_attempts int NOT NULL DEFAULT 0;
ALTER TABLE call_bot.contacts ADD COLUMN callback_at timestamptz;
ALTER TABLE call_bot.contacts ADD COLUMN last_call_status text;  -- последний ручной статус
```

> **Обсудить:** `call_attempts` — считать все попытки или только NOANSWER?

## Связь с другими спеками

- `sip-cause-codes.md` — автоматические категории (INVALID/RETRY/NETWORK)
- `call-log.md` — таблица для подсчёта попыток
- `call-status-sheets.md` — запись в Google Sheets + ручные статусы
- `batch-distribution.md` — выдача контактов (использует status + assigned_to)

## SIP Cause — автоматизация (из sip-cause-codes.md)

### SipCategory enum (для автоматизации)
```python
class SipCategory(StrEnum):
    INVALID = "invalid"     # номер мёртвый → убрать из базы
    RETRY = "retry"         # временная проблема → перезвонить
    NETWORK = "network"     # проблема сети → подождать
    OK = "ok"               # нормальное завершение
```

### Маппинг категорий
```python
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
```

### Код — Автоматизация в webhook handler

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

### Неизвестный cause code

Если Unitalk вернул код, которого нет в `SIP_CAUSE_CATEGORY` — fallback на `SipCategory.RETRY`:
```python
category = SIP_CAUSE_CATEGORY.get(cause, SipCategory.RETRY)
```
Безопасный вариант: перезвонить. Лучше лишний раз позвонить, чем потерять контакт.

## Код

> **Обсудить:** архитектура — отдельный `FunnelService` или логика в `BatchService`?

### Новые файлы (предварительно)
```
call_bot/
  models/
    enums.py                     # + ContactStatus(StrEnum)
  services/
    funnel_service.py            # check_auto_archive(), apply_manual_status()
    protocols.py                 # + FunnelChecker protocol
  providers/
    funnel.py                    # FunnelProvider (REQUEST)
```
