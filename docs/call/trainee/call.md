# Звонок (📞 Позвонить) — текущее состояние кода

## Состояния карточки

4 состояния в `render.py` → `format_card_text()`, проверяются в таком порядке:

### 1. DONE — `state.result is not None`
Webhook пришёл, результат записан. Кнопка "Позвонить" **нет** (кроме NOMONEY/UNKNOWN — **да**), кнопка "К списку" **да**.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

✅ Дозвонилась (45 сек)

[◀️ К списку]
```

### 2. ERROR — `state.before_call_error is not None`
Ошибка до звонка (Unitalk API отклонил). Кнопка "Позвонить" **да** (кроме WRONG_PHONE). Кнопка "К списку" **да**.
```
📋 Карточка контакта
📞 +998901234567

⚠️ Линия занята, попробуйте через пару минут

[📞 Позвонить]
[◀️ К списку]
```

### 3. CALLING — `state.started_at is not None`
Звонок идёт, ждём webhook. Кнопка "Позвонить" **нет**, кнопка "К списку" **нет**.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа
```

### 4. INITIAL — ничего не задано
Контакт ещё не обзванивался. Кнопка "Позвонить" **да**, кнопка "К списку" **да**.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

[📞 Позвонить]
[◀️ К списку]
```

## Кнопки — как определяются в коде

Из `render.py` строки 62-69, начальные значения:
```python
flags = {
    "show_call": False,
    "is_calling": False,
    "show_back": True,
    "has_result": False,
    "result_text": None,
    "calling_text": None,
}
```

Из `build_card_keyboard()` строки 102-127:
- `show_call = True` → кнопка [📞 Позвонить]
- `show_back = True` → кнопка [◀️ К списку]

| Состояние | show_call | show_back | Как задаётся в коде |
|-----------|-----------|-----------|---------------------|
| DONE (ANSWER/NOANSWER/BUSY/FAIL) | `False` (default) | `True` (default) | Строки 72-78: ничего не меняет show_call/show_back |
| DONE (NOMONEY/UNKNOWN) | `True` | `True` (default) | Строки 79-80: `show_call = True` для системных ошибок |
| ERROR | `before_call_error != WRONG_PHONE` | `True` (default) | Строка 84: `show_call = error != WRONG_PHONE` |
| CALLING | `False` (default) | `False` | Строка 95: `show_back = False` |
| INITIAL | `True` | `True` (default) | Строка 100: `show_call = True` |

## Ошибки ДО звонка (CallError)

Enum в `call_bot/errors.py`:
```python
class CallError(StrEnum):
    SIP_NOT_FOUND = "sip_not_found"
    SIP_BUSY = "sip_busy"
    WRONG_PHONE = "wrong_phone"
    API_DOWN = "api_down"
```

Ловятся в `card.py` → `on_call_impl()` строки 42-64:

| Исключение | CallError | Текст RU (сейчас в коде) | Кнопка 📞 |
|-----------|-----------|--------------------------|-----------|
| `SipNotFoundError` | SIP_NOT_FOUND | ⚠️ Ваш SIP номер не работает | Да |
| `SipNotReadyError` | SIP_BUSY | ⚠️ Линия занята, попробуйте через пару минут | Да |
| `WrongPhoneError` | WRONG_PHONE | ⚠️ Номер неверный, обзванивайте следующих | **Нет** |
| `UnitalkError` | API_DOWN | ⚠️ Проблемы с телефонией, попробуйте через полчаса | Да |

Маппинг текстов в `contact_card.py` строки 182-187:
```python
_CALL_ERROR_MAP: dict[str, Callable[[], str]] = {
    "sip_not_found": ContactCardTemplates.call_error_no_sip,
    "sip_busy": ContactCardTemplates.call_error_sip_busy,
    "wrong_phone": ContactCardTemplates.call_error_wrong_phone,
    "api_down": ContactCardTemplates.call_error_generic,
}
```

Хранятся в: `RedisCallState.before_call_error`.

## Результаты ПОСЛЕ звонка (CallResult)

Enum в `call_bot/models/enums.py`:
```python
class CallResult(StrEnum):
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    UNKNOWN = "UNKNOWN"
```

Неизвестные статусы парсятся через `_parse_call_result()` → `CallResult.UNKNOWN` (без ValueError).

Маппинг текстов в `contact_card.py`:

| CallResult | Текст RU (сейчас в коде) | Кнопка 📞 |
|-----------|--------------------------|-----------|
| ANSWER | ✅ Дозвонилась ({seconds_talk} сек) | Нет |
| NOANSWER | 📵 Абонент не ответил | Нет |
| BUSY | 📞 Абонент занят | Нет |
| FAIL | 📵 Соединение не удалось | Нет |
| NOMONEY | ⚠️ Деньги закончились, телефония временно недоступна | **Да** |
| UNKNOWN | ⚠️ Неизвестная ошибка, попробуйте ещё раз | **Да** |

NOMONEY/UNKNOWN показывают кнопку "Позвонить" — девушка может повторить когда проблема решится. NOMONEY → `logger.error("unitalk_nomoney")` → алерт менеджеру в error-топик.

Хранятся в: `RedisCallState.result`.

## Известные ограничения

### Нет кнопки "Позвонить" после NOANSWER/BUSY/FAIL
Девушке не дозвонились → кнопки "Позвонить" нет → может только вернуться к списку → нажать на контакт снова → тогда увидит кнопку.
→ Это не баг, это текущий дизайн. Может быть изменено позже.

## Flow — как работает сейчас

### Нажала "Позвонить"
```
card.py:on_call() строки 96-153
  → manager_reader.get_by_telegram_id() — получить SIP линию
  → card_fetcher.get_card_data() — загрузить контакт
  → on_call_impl() — вызвать Unitalk API
    → OK: call_state.set_calling() → render_card (CALLING)
    → Error: call_state.set_error() → render_card (ERROR)
```

### Webhook CALL_END пришёл
```
unitalk.py:handle_call_end() строки 42-112
  → parse meta → contact_id, telegram_id
  → call_state.set_result() → записать в Redis
  → card_fetcher.get_card_data() → загрузить контакт
  → render_card() → перерисовать карточку (DONE)
```

## Файлы

| Файл | Что делает |
|------|-----------|
| `call_bot/features/trainee/handlers/card.py` | `on_call()` → нажатие "Позвонить", `on_call_impl()` → Unitalk API |
| `call_bot/features/trainee/render.py` | `format_card_text()` → состояния, `build_card_keyboard()` → кнопки |
| `call_bot/features/trainee/templates/contact_card.py` | Все тексты: результаты, ошибки, кнопки |
| `call_bot/repositories/redis_call_state.py` | set_calling / set_result / set_error / get_state |
| `call_bot/api/routes/unitalk.py` | Webhook handler: CALL_END → set_result → render_card |
| `call_bot/services/unitalk_service.py` | UnitalkService.direct_call() — HTTP к Unitalk API |
| `call_bot/models/enums.py` | CallResult enum (6 значений: ANSWER, NOANSWER, BUSY, FAIL, NOMONEY, UNKNOWN) |
| `call_bot/errors.py` | CallError enum + исключения (SipNotFoundError и др.) |
| `call_bot/models/call_state.py` | ContactState — frozen dataclass с result/before_call_error/started_at |
