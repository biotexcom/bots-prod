# Phase 57: Bugfix NOMONEY + обновление текстов ошибок

**Spec:** `docs/call/system/bugfix-nomoney.md`
**Cycle:** Минимальный — /lint → /test → /commit
**Date:** 2026-03-29

## Проблема

24 марта Unitalk вернул `state = "NOMONEY"` в webhook. `CallResult` enum не содержит этот статус → `ValueError` → карточка не перерисовалась → девушка видит "Звонок идёт..." навсегда.

## Обзор изменений

5 файлов кода, 4 файла тестов, 2 файла документации.

| # | Файл | Что менять |
|---|------|-----------|
| 1 | `call_bot/models/enums.py` | +NOMONEY, +UNKNOWN в CallResult |
| 2 | `call_bot/repositories/redis_call_state.py` | +`_parse_call_result()`, заменить `CallResult()` в `get_state()` и `get_batch_states()` |
| 3 | `call_bot/features/trainee/templates/contact_card.py` | Обновить `call_error_no_sip()` текст, +`call_result_nomoney()`, обновить `call_result_unknown()` текст, +NOMONEY в `call_result_text()` |
| 4 | `call_bot/features/trainee/render.py` | `show_call=True` для NOMONEY и UNKNOWN в `format_card_text()` |
| 5 | `call_bot/api/routes/unitalk.py` | `logger.error("unitalk_nomoney")` после `set_result` |

## Step 1: CallResult enum — добавить NOMONEY + UNKNOWN

**File:** `call_bot/models/enums.py`

```python
class CallResult(StrEnum):
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
    UNKNOWN = "UNKNOWN"
```

**Тесты** (`tests/call_bot/models/test_enums.py`):
- `test_nomoney_value` — `CallResult.NOMONEY.value == "NOMONEY"`
- `test_unknown_value` — `CallResult.UNKNOWN.value == "UNKNOWN"`
- Обновить `test_has_exactly_four_members` → `test_has_exactly_six_members`
- `test_from_string_nomoney` — `CallResult("NOMONEY") is CallResult.NOMONEY`

## Step 2: _parse_call_result — безопасный парсинг

**File:** `call_bot/repositories/redis_call_state.py`

Добавить модульную функцию:
```python
def _parse_call_result(raw: str | None) -> CallResult | None:
    if not raw:
        return None
    try:
        return CallResult(raw)
    except ValueError:
        logger.error("unknown_call_result", raw_result=raw)
        return CallResult.UNKNOWN
```

Заменить в `get_state()` (строка 157):
```python
# Было:
result=CallResult(data["result"]) if data.get("result") else None,
# Стало:
result=_parse_call_result(data.get("result")),
```

Заменить в `get_batch_states()` (строка 189):
```python
# Было:
result=CallResult(data["result"]) if data.get("result") else None,
# Стало:
result=_parse_call_result(data.get("result")),
```

**Тесты** (`tests/call_bot/repositories/test_redis_call_state.py`):
- `test_nomoney_result_parsed` — `set_result("NOMONEY")` → `get_state()` → `result is CallResult.NOMONEY`
- `test_unknown_result_fallback` — `set_result("ANSW_RJCT")` → `get_state()` → `result is CallResult.UNKNOWN`
- `test_unknown_result_does_not_raise` — подтвердить что нет ValueError
- `test_batch_states_unknown_fallback` — `set_result("SOME_NEW_STATE")` → `get_batch_states()` → `result is CallResult.UNKNOWN`

## Step 3: Обновить шаблоны

**File:** `call_bot/features/trainee/templates/contact_card.py`

### 3a: Обновить `call_error_no_sip()` текст

```python
@staticmethod
def call_error_no_sip() -> str:
    return _t(
        ru="⚠️ Ваш SIP номер не работает",
        uz="⚠️ Sizning SIP raqamingiz ishlamayapti",
    )
```

### 3b: Добавить `call_result_nomoney()`

```python
@staticmethod
def call_result_nomoney() -> str:
    return _t(
        ru="⚠️ Деньги закончились, телефония временно недоступна",
        uz="⚠️ Pul tugadi, telefoniya vaqtincha ishlamayapti",
    )
```

### 3c: Обновить `call_result_unknown()` текст

Было: "📵 Не дозвонилась" (нормальный исход).
Стало: "⚠️ Неизвестная ошибка, попробуйте ещё раз" (системная ошибка — теперь этот fallback вызывается только для UNKNOWN, а конкретные статусы обрабатываются выше).

```python
@staticmethod
def call_result_unknown() -> str:
    return _t(
        ru="⚠️ Неизвестная ошибка, попробуйте ещё раз",
        uz="⚠️ Noma'lum xato, qaytadan urinib ko'ring",
    )
```

### 3d: Обновить `call_result_text()` — добавить NOMONEY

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

**Тесты** (`tests/call_bot/features/trainee/test_templates.py`):
- `test_call_result_nomoney` — `call_result_nomoney()` возвращает непустую строку
- `test_call_result_text_nomoney` — `call_result_text(unitalk_state="NOMONEY", seconds_talk=0)` содержит "⚠️"
- `test_call_result_text_unknown` — `call_result_text(unitalk_state="UNKNOWN", seconds_talk=0)` содержит "⚠️"
- `test_call_error_no_sip_updated` — `call_error_no_sip()` содержит "SIP" (обновлённый текст)

## Step 4: render.py — show_call=True для NOMONEY/UNKNOWN

**File:** `call_bot/features/trainee/render.py`

В `format_card_text()`, блок "DONE states" (строки 72-78). Добавить условие после `result_text`:

```python
# DONE states (result is set)
if state.result is not None:
    flags["has_result"] = True
    flags["result_text"] = ContactCardTemplates.call_result_text(
        unitalk_state=state.result.value,
        seconds_talk=state.seconds_talk,
    )
    # System errors — allow retry
    if state.result in (CallResult.NOMONEY, CallResult.UNKNOWN):
        flags["show_call"] = True
    return card_text, flags
```

**Влияние на `_is_processed()`:** Не меняется. NOMONEY/UNKNOWN имеют `result is not None` → `_is_processed() == True`. Контакт считается обработанным (звонок был), но кнопка "📞 Позвонить" доступна для повтора. Это консистентно — в батче контакт показан красным (danger), но девушка может вернуться и попробовать ещё раз.

**Влияние на `contact_button_style()`:** Не меняется. NOMONEY/UNKNOWN → `result != ANSWER` → "danger" (красный). Корректно.

**Тесты** (`tests/call_bot/features/trainee/test_render.py`):
- `test_result_nomoney_shows_call_button` — `format_card_text(state=ContactState(result=CallResult.NOMONEY))` → `flags["show_call"] is True`, `flags["has_result"] is True`
- `test_result_unknown_shows_call_button` — `format_card_text(state=ContactState(result=CallResult.UNKNOWN))` → `flags["show_call"] is True`, `flags["has_result"] is True`
- `test_result_answer_no_call_button` — confirm existing behavior `flags["show_call"] is False`
- `test_result_nomoney_button_style_danger` — `contact_button_style(ContactState(result=CallResult.NOMONEY))` → "danger"

## Step 5: Webhook — logger.error для NOMONEY

**File:** `call_bot/api/routes/unitalk.py`

После `set_result()` (строка 88), перед render (строка 105):

```python
# 4.5 Alert on NOMONEY — admin needs to top up balance
if payload.call.state == "NOMONEY":
    logger.error(
        "unitalk_nomoney",
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
```

`logger.error()` → `TelegramErrorHandler` → сообщение в error-топик Telegram.

**Тесты** (`tests/call_bot/api/test_unitalk.py`):
- `test_nomoney_returns_200` — webhook с `state="NOMONEY"` → 200, `set_result` вызван
- `test_nomoney_logs_error` — webhook с `state="NOMONEY"` → `logger.error` вызван (patch logger, assert called)

## Step 6: Обновить документацию

### 6a: `.claude/rules/unitalk-api.md`
Добавить строку в таблицу "Call states":
```
| `"NOMONEY"` | `>0` | `0` | No money on account | Yes |
```

### 6b: `docs/call/trainee/call.md`
Обновить таблицу ошибок с новыми текстами (SIP_NOT_FOUND, NOMONEY, UNKNOWN).

## Порядок реализации

1. Step 1 (enum) — нет зависимостей
2. Step 2 (parse) — зависит от Step 1
3. Step 3 (templates) — нет зависимостей от Step 2, но логически после Step 1
4. Step 4 (render) — зависит от Step 1
5. Step 5 (webhook) — независимый
6. Step 6 (docs) — после всех code changes

Steps 1 → 2 → (3, 4, 5 параллельно) → 6.

## Что НЕ меняется

- `_is_processed()` — NOMONEY/UNKNOWN считаются processed (есть result). Консистентно с FAIL/BUSY.
- `contact_button_style()` — NOMONEY/UNKNOWN → "danger". Корректно.
- `status_icon()` в `BatchListTemplates` — NOMONEY/UNKNOWN → "📵". Корректно — не дозвонилась.
- `CallError` enum — без изменений (это pre-call ошибки, NOMONEY — post-call).
- `set_result()` — сохраняет raw string как и раньше. Парсинг на чтении.

## Правила обновить после реализации

| Файл | Что обновить |
|------|-------------|
| `.claude/rules/unitalk-api.md` | +NOMONEY в таблицу состояний |
| `.claude/rules/development-plan.md` | Phase 57 → completed с commit hash |
