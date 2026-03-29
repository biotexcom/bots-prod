# Обновление карточки звонка (🔄 Обновить)

> После реализации: этот файл должен содержать полную бизнес-логику. Убрать код, оставить только правила и флоу.

## Зачем
Если webhook от Unitalk не пришёл (сеть, сбой) — карточка зависает на "📞 Звонок идёт..." с 0 кнопок. Девушка залочена. Кнопка 🔄 — единственный выход.

## Когда видна
Кнопка 🔄 существует **только** в CALLING стейте (`started_at is not None` и `result is None`).
Пропадает автоматически когда приходит вебхук (карточка перерисовывается с результатом).

| Стейт | Кнопки |
|-------|--------|
| INITIAL | 📞 Позвонить + ◀️ К списку |
| CALLING | 🔄 Обновить |
| DONE | [📞] + ◀️ К списку |
| ERROR | [📞] + ◀️ К списку |

## Как выглядит

```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить]
```

Кнопка рендерится сразу при входе в CALLING. Таймаут 15 сек — проверка в хендлере (не таймер).

## Флоу А: Webhook опоздал, история есть

```
1. Карточка: "Звонок идёт..." + [🔄]
2. Девушка нажимает [🔄 Обновить] (15+ сек)
3. Хендлер: now - started_at > 15 сек → OK
4. UnitalkService.get_call_history(phone, date_from=started_at)
5. Найден финальный результат (state=NOANSWER, secondsFullTime > 0)
6. RedisCallState.set_result(telegram_id, contact_id, "NOANSWER", 0, cause=16)
7. Карточка перерисовывается: "📵 Не берёт трубку" + [📞] + [◀️]
8. Кнопка 🔄 пропадает (стейт = DONE)
```

## Флоу Б: Звонок потерялся, истории нет

```
1–4. Как в Флоу А
5. History API: нет записей с этим номером за последние 5 минут
6. RedisCallState.clear_calling(telegram_id, contact_id)
7. Карточка перерисовывается: исходное состояние [📞] + [◀️]
8. Лог: call_lost, contact_id=..., phone=...
```

## Флоу В: Звонок ещё идёт

```
1–4. Как в Флоу А
5. History API: запись есть, но не финальная (state=null или ANSWER + secondsFullTime=0)
6. callback.answer("📞 Звонок ещё идёт", show_alert=True)
7. Карточка не меняется, 🔄 остаётся
```

## Флоу Г: Нажала слишком рано (< 15 сек)

```
1. Карточка: "Звонок идёт..." + [🔄] (5 сек назад)
2. Девушка нажимает [🔄 Обновить]
3. Хендлер: now - started_at = 5 сек < 15 сек
4. callback.answer("📞 Подождите, звонок ещё идёт", show_alert=True)
5. Карточка не меняется
```

## Флоу Д: History API недоступен

```
1–4. Как в Флоу А
5. UnitalkService.get_call_history(...) → ошибка (timeout, 5xx)
6. callback.answer("⚠️ Ошибка на стороне телефонии, попробуйте через минуту", show_alert=True)
7. Карточка не меняется, 🔄 остаётся
8. Лог: history_check_failed, contact_id=...
```

## Засчитывание звонка

Контакт считается "обработанным" когда `result is not None` (`_is_processed()` в `render.py`).

| Исход 🔄 | result записан? | Контакт засчитан? |
|----------|----------------|-------------------|
| Флоу А: результат из истории | Да (`set_result()`) | Да — красная/зелёная кнопка |
| Флоу Б: звонок потерялся | Нет (`clear_calling()`) | **Нет** — возврат в INITIAL, можно звонить заново |
| Флоу В: ещё идёт | Нет (попап) | Нет — CALLING остаётся |
| Флоу Г: < 15 сек | Нет (попап) | Нет — CALLING остаётся |
| Флоу Д: API сбой | Нет (попап) | Нет — CALLING остаётся |

Вебхук тоже вызывает `set_result()` — засчитывается так же как Флоу А. Разницы нет.

## Определение финального статуса

Из `unitalk-api.md` — правило финальности:
```
state is not None AND secondsFullTime > 0 → финальный
```

## Таймаут 15 секунд

**Почему 15:** обычный звонок — гудки 5-10 сек, ответ или сброс, webhook приходит через 2-3 сек после завершения. 15 сек покрывает 95% случаев.
**Реализация:** проверка в хендлере при нажатии. Не таймер, не scheduler.

```python
if time.time() - state.started_at < 15:
    await callback.answer("📞 Подождите, звонок ещё идёт", show_alert=True)
    return
```

## Ошибки

| Ошибка | Тип | Что видит девушка | Что дальше |
|--------|-----|-------------------|------------|
| Нажала < 15 сек | Ожидаемая | "📞 Подождите, звонок ещё идёт" (popup) | Ждёт |
| History API недоступен | Инфра | "⚠️ Сбой телефонии, попробуйте позже" (popup) | Нажмёт ещё раз |
| Неизвестный state в истории | Ожидаемая | Обработать как UNKNOWN | Показать ⚠️ + [📞] |

## Изменения при реализации call-refresh

### NOMONEY и SIP_NOT_FOUND — вернуть кнопку "Позвонить"
Сейчас NOMONEY и SIP_NOT_FOUND прячут кнопку 📞 (`show_call=False`). Нужно вернуть `show_call=True`:
- Убрать `("NOMONEY", 16)` из `_NO_CALL_COMBOS` в `render.py`
- Убрать `CallError.SIP_NOT_FOUND` из no-call tuple в `render.py`
Причина: `/start` сбрасывает батч → девушка теряет прогресс. Кнопка 📞 позволяет перезвонить после того как менеджер починил проблему, не теряя прогресс по остальным контактам.

### FAIL cause=1 (мёртвый номер) — оставить без кнопки
Номер не существует → перезвон бесполезен → `show_call=False` остаётся.

## Данные

Новых полей не нужно. Используем существующие:
- `RedisCallState.started_at` — время начала (для таймаута 15 сек)
- `RedisCallState.phone` — номер (для History API запроса)
- `UnitalkService.get_call_history()` — уже реализован

## Код

### Callback
```python
TraineeAction(action="refresh", contact_id=contact_id)
```

### Хендлер в card.py
```python
@router.callback_query(TraineeAction.filter(F.action == "refresh"))
@inject
async def on_refresh(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    call_state: FromDishka[RedisCallState],
    call_history: FromDishka[CallHistoryReader],
    card_fetcher: FromDishka[CardDataFetcher],
    session: FromDishka[RedisTraineeSession],
) -> None: ...
```

### Кнопка в render.py (build_card_keyboard)
```python
if flags.get("is_calling"):
    rows.append([
        InlineKeyboardButton(
            text=ContactCardTemplates.btn_refresh(),
            callback_data=TraineeAction(action="refresh", contact_id=contact_id).pack(),
        )
    ])
```

### Шаблон
```python
@staticmethod
def btn_refresh() -> str:
    return _t(ru="🔄 Обновить", uz="🔄 Yangilash")
```
