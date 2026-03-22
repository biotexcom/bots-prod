# Добавление девушки

## Зачем
Менеджер добавляет новую девушку по фото загранпаспорта. OCR распознаёт данные, бот создаёт девушку + паспорт в БД.

## Флоу — основной (нет совпадений)

```
1. Менеджер нажимает ➕ Добавить девушку
2. Бот: "📸 Загрузите фото первой страницы загранпаспорта"
   → FSM: waiting_passport_photo
3. Менеджер отправляет фото (F.photo или F.document image/*)
4. Бот: "⏳ Обрабатываю фото..."
5. Textract → Gemini (structured output, Pydantic модель)
6. Бот: "✅ Девушка добавлена:
   Мирзакаримова Дильноза Азадбековна
   Дата рождения: 29 Июл 1990
   Паспорт: FA9011248
   Действителен до: 16 Янв 2034"
   → FSM: None (сброс)
```

## Флоу — совпадение найдено (active или archived)

Совпадение по: `first_name + middle_name + date_of_birth` (не фамилия — могла смениться).

```
1–5. Как в основном флоу
6. Бот отправляет одно сообщение:
   - Фото старого паспорта (по file_id из БД)
   - Caption: "📋 Найдена похожая девушка:
     Мирзакаримова Дильноза Азадбековна
     Паспорт: FA9011248

     Это она?"
   - Кнопки: [✅ Да, это она] [❌ Нет, другая]
   → FSM: waiting_duplicate_confirm

7а. "Да, это она":
   - Добавляем новый паспорт к существующей девушке
   - Старый паспорт: is_current = false
   - Если archived → status = active
   - Бот (active): "✅ Паспорт обновлён:
     Мирзакаримова Дильноза Азадбековна
     Дата рождения: 29 Июл 1990
     Новый паспорт: FB1234567
     Действителен до: 20 Мар 2036"
   - Бот (archived): "✅ Девушка восстановлена из архива:
     Мирзакаримова Дильноза Азадбековна
     Дата рождения: 29 Июл 1990
     Новый паспорт: FB1234567
     Действителен до: 20 Мар 2036"
   → FSM: None

7б. "Нет, другая":
   - Создаём новую девушку + паспорт
   - Бот: "✅ Девушка добавлена: ..." (как основной флоу)
   → FSM: None
```

## Приём фото

Как в call_bot `add_trainee/get_passport.py`:
- `F.photo` — сжатое фото. `message.photo[-1].file_id`
- `F.document` — без сжатия. Проверка `mime_type.startswith("image/")`, иначе ошибка
- ContentFilter rule: `waiting_passport_photo → frozenset({"photo", "document"})`
- ContentFilter rule: `waiting_duplicate_confirm` — не нужен (callback-only, не message)
- Фото менеджера НЕ удаляется (трекается для "Очистить")

## OCR — Gemini structured output

Новый подход (не как в call_bot): Gemini возвращает Pydantic модель, не raw JSON.

```python
class PassportOcrResult(BaseModel):
    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    date_of_birth: str | None = None
    passport_number: str | None = None
    valid_until: str | None = None
    error: str | None = None  # причина ошибки от Gemini

config = GenerateContentConfig(
    response_mime_type="application/json",
    response_json_schema=PassportOcrResult,
)
```

- Если `error is not None` → `OcrExtractionError(error)` — текст причины от Gemini
- Если все обязательные поля None → `OcrExtractionError("Не удалось распознать данные")`
- `model_validate_json(response.text)` — парсинг без ручного JSON

Промпт просит Gemini указать **конкретную причину** если не удалось:
- какое поле не читается
- что мешает (блик, палец, обрезано, размыто)

## Ошибки

| Ошибка | Тип | Что видит менеджер | Что дальше |
|--------|-----|-------------------|------------|
| Фото нечитаемое | `OcrExtractionError` (UserError) | `❌ Не удалось распознать паспорт:\n{причина от Gemini}` | Остаётся в `waiting_passport_photo`, может отправить другое фото |
| Не image/* документ | Валидация в хендлере | `❌ Отправьте фото или изображение` | Остаётся в `waiting_passport_photo` |
| Textract/Gemini упали | `OcrApiError` (InfraError) | `⚠️ Сервис распознавания временно недоступен.\nПопробуйте через 2 минуты.` | Остаётся в `waiting_passport_photo`. Sentry через re-raise → middleware |

Ретраи: `@stamina.retry(attempts=3)` встроены в Textract и Gemini сервисы. Ошибка дойдёт до менеджера только после 3 неудачных попыток.

## Сообщения

| # | Сообщение | Тип | Трекинг |
|---|-----------|-----|---------|
| 1 | 📸 Загрузите фото паспорта | Бот → менеджер | `send_and_track` |
| 2 | Фото паспорта | Менеджер → бот | `tracker.track(msg_id)` |
| 3 | ⏳ Обрабатываю фото... | Бот → менеджер | `send_and_track` |
| 4 | ✅ Девушка добавлена / ошибка | Бот → менеджер | `send_and_track` |
| 4' | 📋 Найдена похожая (фото+caption+кнопки) | Бот → менеджер (при дубликате) | `send_and_track` |
| 5' | ✅ результат после кнопки | Бот → менеджер (при дубликате) | `send_and_track` |

Все сообщения трекаются через `FSMMessageTracker`. "Очистить" удаляет всё.

## Отмена и прерывание

- Менеджер нажал другую кнопку меню → FSM перезаписывается, старый флоу отменён
- Данные OCR хранятся в FSM до сохранения в БД — при отмене теряются

## БД — запись

**Новая девушка (нет совпадений):**
1. INSERT `visa_bot.girls` (first_name, last_name, patronymic, date_of_birth, status='active', current_country='uz')
2. INSERT `visa_bot.passports` (girl_id, passport_number, full_name, valid_until, is_current=true, file_id)

**Совпадение + "Да, это она":**
1. UPDATE `visa_bot.passports` SET `is_current = false` WHERE girl_id AND is_current
2. INSERT `visa_bot.passports` (girl_id, ..., is_current=true, file_id)
3. Если archived: UPDATE `visa_bot.girls` SET `status = 'active'`
4. UPDATE `visa_bot.girls` SET `last_name` (из нового паспорта — фамилия могла смениться)

## Код

- `visa_bot/features/topic/handlers/add_girl.py` — хендлеры (callback entry + photo + duplicate confirm)
- `visa_bot/features/topic/states.py` — `TopicSG.waiting_passport_photo`, `TopicSG.waiting_duplicate_confirm`
- `visa_bot/features/topic/templates/add_girl.py` — `AddGirlTemplates`
- `visa_bot/features/topic/callbacks.py` — `DuplicateConfirmCallback(CallbackData)`
- `visa_bot/models/ocr.py` — `PassportOcrResult(BaseModel)` с полем `error`
- `visa_bot/services/passport_ocr.py` — промпт + Gemini structured output
- `visa_bot/repositories/girl_repo.py` — `find_by_name_and_dob()`, `create()`
- `visa_bot/repositories/passport_repo.py` — `create()`, `deactivate_current()`
