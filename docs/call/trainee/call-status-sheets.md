# Статус звонка + Google Sheets

## Зачем
После завершения звонка девушка выбирает статус (результат разговора). Данные контакта + статус автоматически записываются в персональную Google Sheets таблицу девушки. Менеджер и девушка видят таблицу в своём Google Drive. Из таблицы можно открыть карточку контакта в боте через deep link.

## Как выглядит

### Карточка после звонка (ANSWER) — выбор статуса
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова
🏙 Ташкент

✅ Дозвонилась (45 сек)

Выберите результат:

[Статус 1] [Статус 2]
[Статус 3] [Статус 4]
[...другие статусы...]
```

### После выбора статуса
```
📋 Карточка контакта
📞 +998901234567
👤 Мария Иванова
🏙 Ташкент

✅ Дозвонилась (45 сек)
📊 Статус: {выбранный статус}
📝 Записано в таблицу

[✏️ Редактировать]
[✈️ Написать в Telegram]
[◀️ К списку]
```

### Карточка после звонка (NOANSWER/BUSY/FAIL)
```
📞 +998901234567
👤 —

📵 Абонент не ответил

[✏️ Редактировать]
[◀️ К списку]
```
Кнопки статусов **не показываются** — если не дозвонилась, статус не нужен. В таблицу пишется автоматически с техническим статусом (NOANSWER/BUSY/FAIL).

## Статусы звонка

> **TODO:** конкретные статусы обсудить отдельно. Ниже — placeholder.

```python
class TraineeCallStatus(StrEnum):
    # Заполнить после обсуждения
    ...
```

Статусы показываются inline-кнопками (как кесарево в edit-contact). Нажала — сразу выбрано.

## Google Sheets — персональная таблица

### Структура таблицы

Название: `"Отчёт — {псевдоним}"` (например: "Отчёт — Мария")

| Дата | Время | Телефон | Имя | Город | Возраст | Рост | Вес | Дети | Кесарево | Кровь | Телефон 2 | Telegram | WhatsApp | Статус звонка | Длительность | Ссылка |
|------|-------|---------|-----|-------|---------|------|-----|------|----------|-------|-----------|----------|----------|---------------|-------------|--------|
| 28.03.2026 | 14:32 | +998901234567 | Мария Иванова | Ташкент | 28 | 168 | 55 | 1 | нет | 2+ | | @maria | | Заинтересована | 45 сек | [Открыть](https://t.me/Bot?start=c_12345) |

- **Дата/Время** — момент завершения звонка
- **Поля контакта** — текущие значения из БД на момент записи
- **Статус** — выбранный девушкой (или технический: "Не ответил", "Занято", "Ошибка")
- **Длительность** — `seconds_talk` из webhook
- **Ссылка** — deep link на карточку в боте

### Шапка таблицы (первая строка)

Создаётся автоматически при создании таблицы. **Закреплена** (freeze row 1). Жирный шрифт.

## Флоу А: Первый звонок (таблицы ещё нет)

```
1. Webhook CALL_END → result = ANSWER
2. Карточка: результат + кнопки статусов
3. Девушка выбирает статус
4. managers.spreadsheet_id пусто?
   → Да: создать таблицу "Отчёт — {псевдоним}"
   → Расшарить: девушка@gmail.com (reader), менеджер@gmail.com (editor)
   → Записать шапку (row 1)
   → Сохранить spreadsheet_id в managers
5. Append строку с данными контакта + статус + deep link
6. Карточка edit: "📊 Статус: ... / 📝 Записано в таблицу"
```

## Флоу Б: Обычный звонок (таблица есть)

```
1. Webhook CALL_END → result = ANSWER
2. Карточка: результат + кнопки статусов
3. Девушка выбирает статус
4. managers.spreadsheet_id заполнен → append строку
5. Карточка edit: "📊 Статус: ... / 📝 Записано в таблицу"
```

## Флоу В: Не дозвонилась (автоматическая запись)

```
1. Webhook CALL_END → result = NOANSWER/BUSY/FAIL
2. Карточка: "📵 Абонент не ответил"
3. Автоматически append в таблицу: статус = "Не ответил" / "Занято" / "Ошибка"
   → Без выбора девушки — технический статус
4. Кнопки статусов не показываются
```

## Флоу Г: Google Sheets недоступен

```
1–3. Как в Флоу Б
4. gspread → ошибка (API down, quota, auth)
5. logger.error("sheets_append_failed", ...)
6. Карточка: "📊 Статус: ... / ⚠️ Не удалось записать в таблицу"
7. Статус сохранён в БД — данные не потеряны
   → Можно реализовать retry/sync позже (YAGNI на первый релиз)
```

## Флоу Д: Редактирование контакта → синхронизация с таблицей

```
1. Девушка открывает карточку (из batch или deep link из таблицы)
2. Нажимает ✏️ → редактирует поля → Готово
3. UPDATE call_bot.contacts в БД
4. Найти строку в Google Sheets по contact_id (колонка "Ссылка" содержит ID)
5. Обновить изменённые ячейки в этой строке
6. Карточка re-render
```

**Поиск строки:** deep link содержит `c_{contact_id}`. Ищем в колонке "Ссылка" по подстроке `c_12345`. Это `O(n)` по строкам, но при 20 записях/день — мгновенно.

**Что обновляется:** только поля, которые изменились в редактировании. Не перезаписываем дату/время/статус/длительность.

**Несколько строк с одним контактом:** если девушка звонила контакту дважды — в таблице две строки. Обновляем **все строки** с этим contact_id (данные контакта одинаковые для всех звонков).

## Deep Link — открытие карточки из таблицы

### URL формат
```
https://t.me/{bot_username}?start=c_{contact_id}
```
Пример: `https://t.me/BiotexcomBot?start=c_12345`

### Обработка в боте
```python
@router.message(CommandStart(deep_link=True))
async def cmd_start_deep(message: Message, command: CommandObject):
    if command.args and command.args.startswith("c_"):
        contact_id = int(command.args[2:])
        # Показать карточку этого контакта
        # Кнопки: ✏️ Редактировать, 📞 Позвонить, ✈️ Telegram, ◀️ К списку
```

### Что видит девушка
Нажала ссылку в Google Sheets → открылся бот → карточка контакта с полными данными + кнопки действий. Может:
- ✏️ Редактировать → данные обновятся и в БД, и в таблице
- 📞 Позвонить → обычный звонок
- ✈️ Написать в Telegram
- ◀️ К списку → вернуться к текущему batch

### Безопасность
- Deep link содержит только `contact_id` (число), не телефон или имя
- `ManagerAccessMiddleware` проверяет что девушка авторизована
- Контакт загружается из БД — если удалён, показываем "Не найден"

## Данные

### `public.managers` — новая колонка
```sql
ALTER TABLE public.managers ADD COLUMN spreadsheet_id text;
```

### `call_bot.contacts` — новая колонка
```sql
ALTER TABLE call_bot.contacts ADD COLUMN call_status text;
```
Хранит последний выбранный статус. При повторном звонке — перезаписывается.

### RedisCallState — новое поле
```json
{
  "started_at": 1711612800.0,
  "phone": "+998901234567",
  "result": "ANSWER",
  "seconds_talk": 45,
  "call_status": "interested",
  "sheets_synced": true
}
```

### Settings — новые поля
```python
class CallBotConfig(BaseModel):
    # ... существующие ...
    # Google Sheets
    google_credentials_path: str = ""
    sheets_owner_email: str = ""    # email менеджера (editor на все таблицы)
```

## Архитектура

### Новые файлы
```
libs/
  google_sheets.py               # GoogleSheetsClient — create/share/append/update_row

call_bot/
  services/
    sheets_sync.py               # SheetsSyncService — бизнес-логика записи/обновления
    protocols.py                 # + SheetsSyncer protocol
  providers/
    google_sheets.py             # GoogleSheetsProvider (APP: client, REQUEST: service)
  features/trainee/
    handlers/
      status.py                  # create_status_router() — кнопки статусов
    templates/
      call_status.py             # CallStatusTemplates — кнопки, тексты
```

### Слои
```
card.py: webhook → render card + status buttons
status.py: on_status_select → save status → sheets_sync → re-render

edit.py: on_edit_done → save to DB → sheets_sync.update_row(contact_id, changes) → re-render
```

### GoogleSheetsClient (libs/)
```python
class GoogleSheetsClient:
    """Async wrapper over gspread. APP scope."""

    __slots__ = ("_gc",)

    async def create_spreadsheet(self, title: str) -> str:
        """Create spreadsheet, return spreadsheet_id."""

    async def share(self, spreadsheet_id: str, email: str, role: str) -> None:
        """Share spreadsheet with email (reader/editor)."""

    async def append_row(self, spreadsheet_id: str, row: list[str]) -> None:
        """Append row to first sheet."""

    async def find_and_update(self, spreadsheet_id: str, contact_id: int, changes: dict) -> None:
        """Find rows by contact_id in link column, update changed fields."""
```

### Интеграция с edit-contact.md
В `on_edit_done` (edit.py) после UPDATE в БД:
```python
# Best-effort: обновить Google Sheets
try:
    await sheets_sync.update_row(contact_id, changes, spreadsheet_id)
except Exception:
    logger.warning("sheets_update_failed", contact_id=contact_id)
```
Ошибка синхронизации с Sheets не блокирует редактирование. Данные в БД — источник правды.

## Порядок кнопок на карточке (обновлённый)

### После ANSWER, статус не выбран
```
[Статус 1] [Статус 2]
[Статус 3] [Статус 4]
[✏️ Редактировать]
[✈️ Написать в Telegram]
[◀️ К списку]
```

### После ANSWER, статус выбран
```
[✏️ Редактировать]
[✈️ Написать в Telegram]
[◀️ К списку]
```

### До звонка / NOANSWER / BUSY
```
[📞 Позвонить]                    ← если ещё не звонили
[✏️ Редактировать]
[◀️ К списку]
```

## Обновление инструкции

Добавить в `OnboardingTemplates.help_instruction()`:

**RU:**
```
━━ После звонка ━━
12. Выберите результат разговора (кнопки статуса)
13. Данные автоматически сохранятся в вашу таблицу
```

**UZ:**
```
━━ Qo'ng'iroqdan keyin ━━
12. Suhbat natijasini tanlang (status tugmalari)
13. Ma'lumotlar avtomatik jadvalga saqlanadi
```
