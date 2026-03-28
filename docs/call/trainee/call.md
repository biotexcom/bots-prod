# Звонок (📞 Позвонить)

## Зачем
Девушка нажимает кнопку — бот инициирует звонок через Unitalk. Карточка обновляется при каждом изменении состояния. Все ошибки обрабатываются — бот никогда не зависает.

## Состояния карточки

```
INITIAL → CALLING → DONE (result)
              ↘ ERROR (before_call)
```

### INITIAL — до звонка
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

[📞 Позвонить]
[✏️ Редактировать]
[◀️ К списку]
```

### CALLING — звонок идёт
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить]
```
Кнопки "Позвонить", "Редактировать", "К списку" скрыты. Только 🔄 (работает после 15 сек, см. `call-refresh.md`).

### DONE — результат получен (ANSWER)
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

✅ Дозвонилась (45 сек)

[Статусы звонка...]        ← см. call-status-sheets.md
[✏️ Редактировать]
[✈️ Написать в Telegram]   ← см. telegram-message.md
[◀️ К списку]
```

### DONE — результат получен (не дозвонилась)
```
📋 Карточка контакта
📞 +998901234567

📵 Абонент не ответил

[📞 Позвонить]
[✏️ Редактировать]
[◀️ К списку]
```

## Все ошибки — полная таблица

### Ошибки ДО звонка (CallError) — Unitalk API ответил сразу, звонок не начался

| Ошибка | Когда | Текст RU | Текст UZ | Кнопка 📞 | Кнопка ◀️ |
|--------|-------|----------|----------|-----------|-----------|
| SIP_NOT_FOUND | SIP линия не найдена в Unitalk (неправильный конфиг) | ⚠️ Ваш SIP номер не работает | ⚠️ Sizning SIP raqamingiz ishlamayapti | Да | Да |
| SIP_BUSY | SIP линия занята или оффлайн | ⚠️ Линия занята, попробуйте через пару минут | ⚠️ Liniya band, bir necha daqiqadan so'ng urinib ko'ring | Да | Да |
| WRONG_PHONE | Неверный формат номера (Unitalk отклонил) | ⚠️ Номер неверный, обзванивайте следующих | ⚠️ Raqam noto'g'ri, keyingilarni qo'ng'iroq qiling | **Нет** | Да |
| API_DOWN | Unitalk API не отвечает (5xx, timeout) | ⚠️ Проблемы с телефонией, попробуйте через полчаса | ⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring | Да | Да |

**WRONG_PHONE — единственная ошибка без кнопки "Позвонить"**, потому что повторный звонок на невалидный номер бессмысленный.

Где хранятся: `RedisCallState.before_call_error` (поле `CallError` enum).
Где отображаются: `render.py` → `format_card_text()` → блок ERROR state.
Где ловятся: `card.py` → `on_call_impl()`.

### Ошибки ПОСЛЕ звонка (CallResult) — Unitalk начал звонить, webhook пришёл с результатом

| Результат | Когда | Текст RU | Текст UZ | Кнопка 📞 | Кнопка ◀️ |
|-----------|-------|----------|----------|-----------|-----------|
| ANSWER | Дозвонились, разговор был | ✅ Дозвонилась ({seconds_talk} сек) | ✅ Javob berdi ({seconds_talk} sek) | Нет | Да |
| NOANSWER | Гудки, никто не взял | 📵 Абонент не ответил | 📵 Abonent javob bermadi | Да | Да |
| BUSY | Занято или сбросил вызов | 📞 Абонент занят | 📞 Abonent band | Да | Да |
| FAIL | Техническая ошибка соединения | 📵 Соединение не удалось | 📵 Ulanish amalga oshmadi | Да | Да |
| NOMONEY | На аккаунте Unitalk кончились деньги | ⚠️ Деньги закончились, телефония временно недоступна | ⚠️ Pul tugadi, telefoniya vaqtincha ishlamayapti | **Да** | Да |
| UNKNOWN | Unitalk вернул неизвестный статус | ⚠️ Неизвестная ошибка, попробуйте ещё раз | ⚠️ Noma'lum xato, qaytadan urinib ko'ring | **Да** | Да |

**Кнопка "Позвонить" при результатах:**
- ANSWER — **нет** (уже дозвонились, показываются кнопки статусов)
- NOANSWER, BUSY, FAIL — **да** (можно перезвонить)
- NOMONEY, UNKNOWN — **да** (сервисная ошибка, можно повторить когда починят)

Где хранятся: `RedisCallState.result` (поле `CallResult` enum).
Где отображаются: `render.py` → `format_card_text()` → блок DONE state.
Где ловятся: `unitalk.py` webhook handler → `call_state.set_result()`.

### Ошибка NOMONEY — алерт менеджеру

При `state == "NOMONEY"`:
- `logger.error("unitalk_nomoney")` → TelegramErrorHandler → сообщение в error-топик
- Менеджер видит алерт → пополняет баланс Unitalk

### Неизвестный статус — алерт менеджеру

При любом статусе которого нет в `CallResult` enum:
- `_parse_call_result()` возвращает `CallResult.UNKNOWN`
- `logger.error("unknown_call_result", raw_result=...)` → TelegramErrorHandler → алерт с точным статусом

## Когда карточка перерисовывается

| Событие | Перерисовка? | Что меняется |
|---------|-------------|-------------|
| Нажала "Позвонить", API OK | Да | INITIAL → CALLING |
| Нажала "Позвонить", API ошибка | Да | INITIAL → ERROR (текст ошибки + кнопки) |
| Webhook CALL_END пришёл | Да | CALLING → DONE (результат) |
| Webhook не пришёл, нажала 🔄 | Да | CALLING → DONE или INITIAL (см. call-refresh.md) |
| Webhook с неизвестным статусом | Да | CALLING → DONE (UNKNOWN, без краша) |
| Нажала "К списку" | Да | Карточка → batch list |
| Нажала "Редактировать" | Нет (новое сообщение) | Отдельное сообщение (см. edit-contact.md) |

## Когда карточка НЕ перерисовывается (баги)

| Ситуация | Было раньше | Сейчас (после фикса) |
|----------|------------|---------------------|
| Webhook с `state=NOMONEY` | ValueError → карточка зависает на "Звонок идёт..." | Карточка показывает "⚠️ Деньги закончились..." |
| Webhook с неизвестным state | ValueError → зависает | Карточка показывает "⚠️ Неизвестная ошибка..." |

## Flow — пошагово

### Успешный звонок (ANSWER)
```
1. Девушка нажимает [📞 Позвонить]
2. card.py → on_call() → on_call_impl()
3. UnitalkService.direct_call(sip, phone, meta="contact_id:telegram_id")
4. Unitalk API: 200 OK → звонок начался
5. RedisCallState.set_calling(telegram_id, contact_id, phone, started_at)
6. Карточка edit → "📞 Звонок идёт..." + [🔄 Обновить]
7. ... гудки, абонент берёт трубку, разговор ...
8. Звонок завершён → Unitalk отправляет webhook CALL_END
9. unitalk.py → handle_call_end()
10. RedisCallState.set_result(telegram_id, contact_id, "ANSWER", seconds_talk)
11. Карточка edit → "✅ Дозвонилась (45 сек)" + кнопки статусов
```

### Ошибка до звонка (SIP_NOT_FOUND)
```
1. Девушка нажимает [📞 Позвонить]
2. card.py → on_call() → on_call_impl()
3. UnitalkService.direct_call() → SipNotFoundError
4. on_call_impl() → return CallError.SIP_NOT_FOUND
5. RedisCallState.set_error(telegram_id, contact_id, CallError.SIP_NOT_FOUND)
6. Карточка edit → "⚠️ Ваш SIP номер не работает" + [📞 Позвонить]
```

### Ошибка после звонка (NOMONEY)
```
1–6. Как в успешном звонке (CALLING state)
7. Unitalk не смог дозвониться (нет денег)
8. Webhook CALL_END: state="NOMONEY"
9. RedisCallState.set_result(telegram_id, contact_id, "NOMONEY", 0)
10. logger.error("unitalk_nomoney") → алерт менеджеру
11. Карточка edit → "⚠️ Деньги закончились..." + [📞 Позвонить]
```

### Webhook не пришёл
```
1–6. Как в успешном звонке (CALLING state)
7. Проходит 15 секунд, webhook не пришёл
8. Девушка видит [🔄 Обновить], нажимает
9. → см. call-refresh.md
```

## Кнопки на карточке — полная матрица

| Состояние | 📞 Позвонить | ✏️ Редактировать | 🔄 Обновить | Статусы | ✈️ Telegram | ◀️ К списку |
|-----------|-------------|-----------------|------------|---------|------------|------------|
| INITIAL | ✅ | ✅ | — | — | — | ✅ |
| CALLING | — | — | ✅ | — | — | — |
| ANSWER | — | ✅ | — | ✅ | ✅ | ✅ |
| NOANSWER | ✅ | ✅ | — | — | — | ✅ |
| BUSY | ✅ | ✅ | — | — | — | ✅ |
| FAIL | ✅ | ✅ | — | — | — | ✅ |
| NOMONEY | ✅ | ✅ | — | — | — | ✅ |
| UNKNOWN | ✅ | ✅ | — | — | — | ✅ |
| WRONG_PHONE | — | ✅ | — | — | — | ✅ |
| SIP_NOT_FOUND | ✅ | ✅ | — | — | — | ✅ |
| SIP_BUSY | ✅ | ✅ | — | — | — | ✅ |
| API_DOWN | ✅ | ✅ | — | — | — | ✅ |

## Данные

### RedisCallState — JSON blob per contact
```json
{
  "started_at": 1711612800.0,
  "phone": "+998901234567",
  "result": "ANSWER",
  "seconds_talk": 45,
  "before_call_error": null,
  "lang": "ru"
}
```

| Поле | Тип | Когда заполняется |
|------|-----|-------------------|
| `started_at` | `float \| null` | set_calling() — начало звонка |
| `phone` | `str \| null` | set_calling() — номер контакта |
| `result` | `str \| null` | set_result() — webhook CALL_END |
| `seconds_talk` | `int` | set_result() — длительность разговора |
| `before_call_error` | `str \| null` | set_error() — ошибка до звонка |
| `lang` | `str` | set_calling() — язык девушки |

### Enum'ы

```python
# call_bot/errors.py
class CallError(StrEnum):
    """Ошибки ДО звонка."""
    SIP_NOT_FOUND = "sip_not_found"
    SIP_BUSY = "sip_busy"
    WRONG_PHONE = "wrong_phone"
    API_DOWN = "api_down"

# call_bot/models/enums.py
class CallResult(StrEnum):
    """Результаты ПОСЛЕ звонка."""
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    UNKNOWN = "UNKNOWN"
```

## Код

| Файл | Что делает |
|------|-----------|
| `call_bot/features/trainee/handlers/card.py` | `on_call()` — нажатие "Позвонить", `on_call_impl()` — вызов Unitalk API |
| `call_bot/features/trainee/render.py` | `format_card_text()` — состояния карточки, `build_card_keyboard()` — кнопки |
| `call_bot/features/trainee/templates/contact_card.py` | Все тексты: результаты, ошибки, кнопки |
| `call_bot/repositories/redis_call_state.py` | Redis: set_calling/set_result/set_error/get_state |
| `call_bot/api/routes/unitalk.py` | Webhook handler: CALL_END → set_result → render_card |
| `call_bot/services/unitalk_service.py` | UnitalkService.direct_call() — HTTP к Unitalk API |
| `call_bot/models/enums.py` | CallResult enum |
| `call_bot/errors.py` | CallError enum + исключения (SipNotFoundError и др.) |
