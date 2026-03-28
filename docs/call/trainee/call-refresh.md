# Обновление карточки звонка (🔄 Обновить)

## Зачем
Если webhook от Unitalk не пришёл (сеть, сбой, девушка отклонила входящий звонок от Unitalk) — карточка зависает на "📞 Звонок идёт...". Кнопка 🔄 появляется через 15 секунд и позволяет вручную проверить статус звонка через Unitalk History API.

## Как выглядит

### 0–15 секунд после "Позвонить" (без кнопки 🔄)
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа
```
Нормальный flow — ждём webhook.

### 15+ секунд, webhook не пришёл (появляется 🔄)
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова

📞 Звонок идёт... Ожидайте ответа

[🔄 Обновить]
```
Кнопка появляется автоматически — бот **не перерисовывает** карточку через 15 сек. Кнопка рендерится сразу, но **хендлер проверяет время**: если `now - started_at < 15` → `callback.answer("Подождите...")`.

## Кнопки

| Кнопка | Callback action | Когда видна | Что делает |
|--------|----------------|-------------|------------|
| 🔄 Обновить | `refresh` | Всегда при `started_at is not None` и `result is None` | History API → обновить или сбросить |

## Флоу А: Webhook опоздал, история есть

```
1. Карточка: "Звонок идёт..." (15+ сек)
2. Девушка нажимает [🔄 Обновить]
3. Хендлер: проверка started_at > 15 сек назад → OK
4. UnitalkService.get_call_history(phone, date_from=started_at)
5. Найден финальный результат (state=NOANSWER, secondsFullTime > 0)
6. RedisCallState.set_result(telegram_id, contact_id, "NOANSWER", 0)
7. Карточка edit: "📵 Абонент не ответил"
```

## Флоу Б: Звонок потерялся, истории нет

```
1–4. Как в Флоу А
5. History API: нет записей с этим номером за последние 5 минут
6. RedisCallState.clear_calling(telegram_id, contact_id)
7. Карточка edit: исходное состояние (кнопка "Позвонить")
8. Лог: call_lost, contact_id=..., phone=...
```

## Флоу В: Звонок ещё идёт (история есть, но не финальная)

```
1–4. Как в Флоу А
5. History API: запись есть, state=null или state=ANSWER + secondsFullTime=0
   → Звонок ещё в процессе
6. callback.answer("📞 Звонок ещё идёт", show_alert=True)
7. Карточка не меняется
```

## Флоу Г: Нажала слишком рано (< 15 сек)

```
1. Карточка: "Звонок идёт..." (5 сек назад)
2. Девушка нажимает [🔄 Обновить]
3. Хендлер: now - started_at = 5 сек < 15 сек
4. callback.answer("⏳ Подождите ещё немного", show_alert=True)
5. Карточка не меняется
```

## Флоу Д: Unitalk History API недоступен

```
1–4. Как в Флоу А
5. UnitalkService.get_call_history(...) → ошибка (timeout, 5xx)
6. callback.answer("⚠️ Не удалось проверить, попробуйте ещё раз", show_alert=True)
7. Карточка не меняется
8. Лог: history_check_failed, contact_id=...
```

## Определение финального статуса

Из `unitalk-api.md` — правило финальности:
```
state is not None AND secondsFullTime > 0 → финальный
```

| state | secondsFullTime | secondsTalk | Значение | Финальный? |
|-------|----------------|-------------|----------|------------|
| null | 0 | 0 | Ещё звонит | Нет |
| ANSWER | 0 | 0 | Разговаривает | Нет |
| ANSWER | >0 | >0 | Поговорили | Да |
| NOANSWER | >0 | 0 | Не взяли | Да |
| BUSY | >0 | 0 | Занято/сброс | Да |
| FAIL | >0 | 0 | Ошибка | Да |
| NOMONEY | >0 | 0 | Нет денег | Да |

## Таймаут 15 секунд

**Почему 15:** обычный звонок — гудки 5-10 сек, ответ или сброс, webhook приходит через 2-3 сек после завершения. 15 сек покрывает 95% случаев.

**Реализация:** кнопка 🔄 рендерится всегда в состоянии CALLING. Проверка таймаута — в хендлере:
```python
if time.time() - state.started_at < 15:
    await callback.answer("⏳ Подождите ещё немного", show_alert=True)
    return
```
Не нужен таймер, не нужен scheduler — проверка в момент нажатия.

## Ошибки

| Ошибка | Тип | Что видит девушка | Что дальше |
|--------|-----|-------------------|------------|
| Нажала < 15 сек | Ожидаемая | "⏳ Подождите ещё немного" (popup) | Ждёт |
| History API недоступен | Инфра | "⚠️ Не удалось проверить" (popup) | Нажмёт ещё раз |
| Неизвестный state | Ожидаемая | Показать "📵 Не дозвонилась" | Как для NOANSWER |

## Баг: NOMONEY

Из логов сервера (24 марта): Unitalk вернул `state = "NOMONEY"` — кончились деньги. Текущий `CallResult` enum не содержит этот статус → `ValueError` → карточка не рендерится.

**Исправление:** добавить `NOMONEY` в `CallResult` enum + обработать как "не дозвонилась":
```python
class CallResult(StrEnum):
    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
    NOMONEY = "NOMONEY"
```

Для девушки: "⚠️ Сервисная ошибка" (не "Не дозвонилась" — чтобы менеджер понял что нужно пополнить).

## Данные

Новых полей не нужно. Используем существующие:
- `RedisCallState.started_at` — время начала (для таймаута 15 сек)
- `RedisCallState.phone` — номер (для History API запроса)
- `UnitalkService.get_call_history()` — уже реализован

## Код

### Новый хендлер в card.py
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

### Обновление render.py
В `build_card_keyboard` — добавить кнопку 🔄 при `is_calling=True`:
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

## Обновление инструкции

Обновить существующий блок "Если что-то пошло не так" в `OnboardingTemplates.help_instruction()`:

**RU:**
```
━━ Если что-то пошло не так ━━
• Звонок завис — нажмите «🔄 Обновить»
• Карточка не обновилась — нажмите /start
• Бот даст следующие 10 контактов — прогресс не потеряется
```

**UZ:**
```
━━ Muammo bo'lsa ━━
• Qo'ng'iroq osilib qolsa — «🔄 Yangilash» bosing
• Karta yangilanmasa — /start bosing
• Bot keyingi 10 ta kontaktni beradi — progress yo'qolmaydi
```
