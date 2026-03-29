# Звонок (📞 Позвонить)

> Этот файл описывает только текущий рабочий код. Без планов и TODO.

## Состояния карточки

4 состояния в `render.py` → `format_card_text()`, проверяются в таком порядке:

### 1. DONE — `state.result is not None`
Webhook пришёл, результат записан. Кнопки определяются по `(state, cause)` — см. таблицу ниже.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📵 Не берёт трубку

[📞 Позвонить]
[◀️ К списку]
```

### 2. ERROR — `state.before_call_error is not None`
Ошибка до звонка (Unitalk API отклонил). Кнопка "Позвонить" видна для всех ошибок кроме WRONG_PHONE.
```
📋 Карточка контакта
📞 +998901234567

🛑 Ваш SIP номер не работает

[📞 Позвонить]
[◀️ К списку]
```

### 3. CALLING — `state.started_at is not None`
Звонок идёт, ждём webhook. Одна кнопка — 🔄 для ручной проверки если webhook не пришёл.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить]
```

### 4. INITIAL — ничего не задано
Контакт ещё не обзванивался.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

[📞 Позвонить]
[◀️ К списку]
```

## Кнопки по состояниям

| Состояние | show_call | show_back | Кнопки | Как определяется |
|-----------|-----------|-----------|--------|------------------|
| DONE (ANSWER,16 / FAIL,1) | `False` | `True` | ◀️ К списку | `_NO_CALL_COMBOS` frozenset |
| DONE (остальные, вкл. NOMONEY,16) | `True` | `True` | 📞 + ◀️ | `_show_call_after_result()` — не в `_NO_CALL_COMBOS` |
| ERROR (WRONG_PHONE) | `False` | `True` | ◀️ К списку | `before_call_error == WRONG_PHONE` |
| ERROR (SIP_NOT_FOUND, SIP_BUSY, API_DOWN) | `True` | `True` | 📞 + ◀️ | Можно перезвонить после устранения |
| CALLING | `False` | `False` | 🔄 Обновить | `is_calling=True` → кнопка refresh |
| INITIAL | `True` | `True` | 📞 + ◀️ | Default → `show_call = True` |

## Результаты ПОСЛЕ звонка — (state, cause)

Dispatch через `_RESULT_BY_COMBO` dict в `contact_card.py`. 7 известных комбинаций + fallback.

| state | cause | Иконка | Текст RU | 📞 |
|-------|-------|--------|----------|----|
| ANSWER | 16 | ✅ | Дозвонилась ({sec} сек) | Нет |
| NOANSWER | 16 | 📵 | Не берёт трубку | Да |
| BUSY | 17 | 📵 | Занято | Да |
| FAIL | 41 | ⚠️ | Временный сбой сети | Да |
| FAIL | 1 | ❌ | Номер не существует | Нет |
| NOMONEY | 16 | 🛑 | Пополните баланс | Да |
| BUSYOUT | 16 | ⚠️ | Неизвестная ошибка | Да |
| * | * | ⚠️ | Неизвестная ошибка + logger.error | Да |

## Ошибки ДО звонка (CallError)

| Исключение | CallError | Текст | Иконка | 📞 |
|-----------|-----------|-------|--------|-----|
| `SipNotFoundError` | SIP_NOT_FOUND | Ваш SIP номер не работает | 🛑 | Да |
| `SipNotReadyError` | SIP_BUSY | Линия занята, попробуйте через пару минут | ⚠️ | Да |
| `WrongPhoneError` | WRONG_PHONE | Номер неверный, обзванивайте следующих | ⚠️ | Нет |
| `UnitalkError` | API_DOWN | Проблемы с телефонией, попробуйте через полчаса | ⚠️ | Да |

## Flow

### Нажала "Позвонить"
```
card.py:on_call()
  → manager_reader.get_by_telegram_id() — получить SIP линию
  → card_fetcher.get_card_data() — загрузить контакт
  → on_call_impl() — вызвать Unitalk API
    → OK: call_state.set_calling() → render_card (CALLING)
    → Error: call_state.set_error() → render_card (ERROR)
```

### Webhook CALL_END пришёл
```
unitalk.py:handle_call_end()
  → parse meta → contact_id, telegram_id
  → cause = payload.call.cause
  → call_state.set_result(cause=cause) → записать в Redis
  → (state, cause) not in _KNOWN_COMBOS → logger.error("unknown_call_combo")
  → state == "NOMONEY" → logger.error("unitalk_nomoney")
  → card_fetcher.get_card_data() → render_card() → DONE
```

### Нажала "🔄 Обновить"
```
card.py:on_refresh()
  → call_state.get_state() — проверить CALLING + не result
  → < 15 сек → попап "Подождите"
  → get_call_history(phone, ±1h окно)
  → фильтр по phone.lstrip("+") in entry.to
  → финальная запись найдена → set_result() → render_card (DONE)
  → записи есть, не финальные → попап "Звонок ещё идёт"
  → записей нет → clear_calling() → render_card (INITIAL)
  → API ошибка → попап "Сбой телефонии"
```

Подробнее: `call-refresh.md`

## Файлы

| Файл | Что делает |
|------|-----------|
| `features/trainee/handlers/card.py` | `on_call()`, `on_call_impl()`, `on_refresh()` — звонок + обновление |
| `features/trainee/render.py` | `format_card_text()` — состояния + `_show_call_after_result()`, `_NO_CALL_COMBOS` |
| `features/trainee/templates/contact_card.py` | Тексты + `_RESULT_BY_COMBO` dict (7 комбо), `_CALL_ERROR_MAP` |
| `repositories/redis_call_state.py` | `set_calling` / `set_result(cause=)` / `set_error` / `get_state` |
| `api/routes/unitalk.py` | Webhook: CALL_END → `set_result(cause=)` + `_KNOWN_COMBOS` |
| `services/unitalk_service.py` | `direct_call()` — HTTP к Unitalk API |
| `models/enums.py` | `CallResult` (7: ANSWER..UNKNOWN), `SipCause` (13 Q.850 кодов) |
| `models/call_state.py` | `ContactState` — frozen dataclass с result/cause/before_call_error/started_at |
| `errors.py` | `CallError` enum + исключения (SipNotFoundError и др.) |
