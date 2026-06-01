# Звонок (📞 Позвонить)

> Этот файл описывает **бизнес-логику** звонка и карточки контакта. Для таблицы результатов (called/processed/цвет) см. `system/sip-cause-codes.md`. Для batch distribution см. `trainee/batch-distribution.md`.

## Состояния карточки

4 состояния в `render_card.py` → `format_card_text()`, проверяются в таком порядке:

### 1. DONE — `state.result is not None`
Webhook пришёл, результат записан. Кнопки определяются по `(state, cause)`.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📵 Не берёт трубку

[📞 Позвонить]
[◀️ К списку]
```
Если disposition уже выбран — карточка показывает секции с заголовками:
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Результат звонка:
📵 Не берёт трубку

📋 Ваш выбор:
⏳ Абонент недоступен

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

### 3a. CALLING + ANSWERED — `state.started_at is not None and state.answered`
Человек поднял трубку (CALL_ANSWER webhook). Кнопка ✏️ открывает Mini App для редактирования.
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить] [✏️ Изменить]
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

## Телефонные номера на карточке

Номера контакта показываются единым блоком — **точно таким же**, как на карточке «Потенциальные» (общий формат). Первая строка начинается с 📞, остальные номера идут ниже с отступом без 📞. В строке самого номера сразу за ним идут значки (подряд, без пробелов):
- **⭐** — основной номер. По нему звонит бот, он всегда первый в списке. Основным может быть только узбекский номер (+998).
- **💬** — нажми, чтобы открыть чат WhatsApp с этим номером.
- **📱** — нажми, чтобы открыть чат Telegram.

Если у номера задан Telegram-логин, то **под номером отдельной строкой** показывается кликабельный `@имя` (значок 📱 при этом остаётся в строке номера; и значок, и `@имя` ведут в один и тот же Telegram). Сам номер — обычный текст, его можно выделить и скопировать. Если у номера не отмечен WhatsApp/Telegram — значка нет. Значки независимы и комбинируются: у основного номера с Telegram и WhatsApp будет `📞номер⭐💬📱`, а строкой ниже — `@имя`.

| Значок | RU | UZ |
|---|---|---|
| ⭐ | основной номер (звонит бот) | asosiy raqam (bot qo'ng'iroq qiladi) |
| 💬 | открыть чат WhatsApp | WhatsApp chatini ochish |
| 📱 / @имя | открыть чат Telegram | Telegram chatini ochish |

## Кнопки по состояниям

| Состояние | show_call | show_back | Кнопки | Как определяется |
|-----------|-----------|-----------|--------|------------------|
| DONE (ANSWER,16 / FAIL,1 / FAIL,41) | `False` | `True` | ◀️ К списку | `_NO_CALL_COMBOS` frozenset |
| DONE (остальные, вкл. NOMONEY,16) | `True` | `True` | 📞 + ◀️ | `_show_call_after_result()` — не в `_NO_CALL_COMBOS` |
| ERROR (WRONG_PHONE) | `False` | `True` | ◀️ К списку | `before_call_error == WRONG_PHONE` |
| ERROR (SIP_NOT_FOUND, SIP_BUSY, API_DOWN) | `True` | `True` | 📞 + ◀️ | Можно перезвонить после устранения |
| CALLING | `False` | `False` | 🔄 Обновить | `is_calling=True` → кнопка refresh |
| CALLING + ANSWERED | `False` | `False` | 🔄 + ✏️ | `is_calling=True, show_edit=True` → refresh + WebAppInfo |
| DONE (ANSWER) + disposition | varies | `True` | 📞/◀️ + ✏️ | `show_edit=call_state.answered` |
| INITIAL | `True` | `True` | 📞 + ◀️ | Default → `show_call = True` |

## Кнопка 📞 после disposition

После выбора disposition, кнопка 📞 Позвонить показывается для:
- `not_talked` (🔁 Не поговорили)
- `no_audio` (🔇 Ничего не слышно)
- `no_answer` (🔔 Гудки, не берёт)
- `busy` (☎️ Занято)

Для остальных 9 disposition — только ◀️ К списку.

## Результаты ПОСЛЕ звонка — (state, cause)

| state | cause | Иконка | Текст RU | 📞 | Цвет кнопки | called? |
|-------|-------|--------|----------|-----|-------------|---------|
| ANSWER | 16 | ✅ | Дозвонилась ({sec} сек) | Нет | Зелёный | Да |
| NOANSWER | 16 | 📵 | Не берёт трубку или недоступен | Да | Красный | Да |
| BUSY | 17 | ☎️ | Занято | Да | Красный | Да |
| FAIL | 41 | 💔 | Звонок оборвался | Нет | Красный | Да |
| FAIL | 1 | ❌ | Номер не существует | Нет | Красный | Да |
| NOMONEY | 16 | 🛑 | Пополните баланс | Да | **Синий** | **Нет** |
| BUSYOUT | 16 | ⚠️ | Все линии заняты, попробуйте позже | Да | **Синий** | **Нет** |
| * | * | ⚠️ | Неизвестная ошибка + logger.error | Да | Красный | Да |

## Ошибки ДО звонка (CallError)

| Ошибка | CallError | Текст | 📞 | Цвет кнопки | called? |
|--------|-----------|-------|-----|-------------|---------|
| SIP_NOT_FOUND | Ваш SIP номер не работает | 🛑 | Да | **Синий** | **Нет** |
| SIP_BUSY | Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети» | 🛑 | Да | **Синий** | **Нет** |
| WRONG_PHONE | Номер неверный | ⚠️ | Нет | Красный | **Да** |
| API_DOWN | Проблемы с телефонией | ⚠️ | Да | **Синий** | **Нет** |

Эти сообщения появляются на карточке **сразу** при нажатии «Позвонить», когда звонок даже не начался — в отличие от результата, который показывается уже после завершения разговора. У карточки с такой ошибкой всегда есть кнопка «◀️ К списку»: при неверном номере она единственная (перезвонить нельзя), при остальных ошибках рядом остаётся «📞 Позвонить» (можно попробовать снова, когда линия восстановлена).

## Batch distribution: что происходит с контактом при звонке

- **Вебхук** (ANSWER, NOANSWER, BUSY, FAIL): `mark_called()` → `status=called` в БД (при `state not in {"NOMONEY", "BUSYOUT"}`)
- **Вебхук NOMONEY / BUSYOUT**: НЕ mark_called → остаётся `assigned`, кнопка синяя
- **WRONG_PHONE**: `mark_called("WRONG_PHONE")` → `status=called`
- **SIP ошибки**: НЕ mark_called → остаётся `assigned`, кнопка синяя
- **🔄 Refresh нашёл результат**: `mark_called()` → `status=called`

## Flow

### Нажала "Позвонить"
```
card.py:on_call()
  → manager_reader.get_by_telegram_id() — получить SIP линию
  → card_fetcher.get_card_data() — загрузить контакт
  → on_call_impl() — вызвать Unitalk API
    → OK: call_state.set_calling() → render_card (CALLING)
    → WRONG_PHONE: call_state.set_error() + mark_called("WRONG_PHONE") + logger.error("call_error_wrong_phone") → render_card (ERROR)
    → SIP ошибка: call_state.set_error() → render_card (ERROR) — НЕ mark_called
```

### Webhook CALL_END пришёл
```
unitalk.py:handle_call_end()
  → parse meta → contact_id, telegram_id
  → call_state.set_result(cause=cause) → записать в Redis
  → state not in {"NOMONEY", "BUSYOUT"} → mark_called(contact_id, state) → записать в БД
  → (state, cause) not in _KNOWN_COMBOS → logger.error("unknown_call_combo")
  → state == "NOMONEY" → logger.error("unitalk_nomoney") — НЕ mark_called
  → state == "BUSYOUT" → logger.warning("unitalk_busyout") — НЕ mark_called
  → (state, cause) in {(FAIL,1),(FAIL,41)} → logger.error("dead_number_detected")
  → card_fetcher.get_card_data() → render_card() → DONE
  → render_card при обрыве сети (TelegramNetworkError) повторяется 1 раз через ~1 сек;
    если повтор тоже не удался — кнопка 🔄 перерисует карточку при нажатии (см. call-refresh.md, Флоу Е)
```

### Webhook CALL_ANSWER пришёл
```
call_answer.py:handle_call_answer()
  → parse meta → contact_id, telegram_id
  → call_state.set_answered() → записать в Redis
  → card_fetcher.get_card_data() → render_card() → CALLING+ANSWERED (✏️ кнопка)
```

### Mini App flow (✏️ Изменить)
```
1. CALL_ANSWER → ✏️ кнопка (WebAppInfo) в карточке
2. Менеджер нажимает ✏️ → Mini App открывается
3. Редактирует данные → "Сохранить" → PUT /api/webapp/form/{id}
4. API сохраняет + перерисовывает карточку
5. Mini App закрывается → менеджер видит обновлённую карточку

Если CALL_END пришёл пока Mini App открыта:
- Webhook перерисовывает карточку (disposition кнопки)
- PUT re-render показывает обновлённые данные + disposition
- Оба рендера безопасны — _edit_message игнорирует ошибки edit (сообщение удалено / бот заблокирован / контент не изменился)
```

### Нажала "🔄 Обновить"
```
card.py:on_refresh()
  → call_state.get_state() — проверить CALLING + не result
  → result уже записан (вебхук не дорисовал карточку) → перерисовать карточку, History API не вызывается
  → < 5 сек → тост "Подождите"
  → get_call_history(phone, ±5min Kyiv time)
  → фильтр по phone.lstrip("+") in entry.to
  → финальная запись найдена → set_result() + mark_called() → render_card (DONE)
  → записи есть, не финальные → тост "Звонок ещё идёт"
  → записей нет → clear_calling() → render_card (INITIAL)
  → API ошибка → тост "Сбой телефонии"
```

Все `callback.answer()` уведомления в карточке — тосты (`show_alert=False`): полоска сверху, исчезает ~5 сек, без кнопки OK.

Подробнее: `call-refresh.md`

## Файлы

| Файл | Что делает |
|------|-----------|
| `features/trainee/handlers/card.py` | `on_call()`, `on_call_impl()`, `on_refresh()` + `mark_called` |
| `services/call_service.py` | `CallService.call()` — orchestrates Unitalk API call + state transitions |
| `features/trainee/render_card.py` | `format_card_text()`, `_is_processed()`, `contact_button_style()` |
| `features/trainee/templates/contact_card.py` | Тексты + `_RESULT_BY_COMBO` dict |
| `repositories/redis_call_state.py` | `set_calling` / `set_result(cause=)` / `set_error` / `get_state` |
| `repositories/contact_repo.py` | `mark_called()`, `mark_called_batch()` |
| `api/routes/unitalk.py` | Webhook: CALL_END → `set_result` + `mark_called` (skip NOMONEY) |
| `services/batch_service.py` | `reconcile()` — mark_called_batch (без release), `resume_batch()`, `release_and_get_batch()` |
| `services/unitalk_service.py` | `direct_call()` — HTTP к Unitalk API |
| `models/enums.py` | `CallResult`, `ContactStatus`, `SipCause` |
| `models/call_state.py` | `ContactState` — frozen dataclass |
| `errors.py` | `CallError` enum + исключения |
