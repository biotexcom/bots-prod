# Google Sheets — запись disposition в таблицу

> Phase 64. Зависит от Phase 62 (contact-funnel).

## Зачем
После disposition (девушка выбрала результат звонка) — данные контакта + результат автоматически записываются в персональную Google Sheets таблицу девушки. Менеджер и девушка видят таблицу в Google Drive (только чтение).

## Когда записываем
Только при disposition — девушка нажала одну из 13 кнопок. Системные ошибки (NOMONEY, BUSYOUT, WRONG_PHONE) — не записываем (нет disposition, нет решения девушки).

## Таблица

**Название:** `"Звонки — {псевдоним}"` (UZ: `"Qo'ng'iroqlar — {псевдоним}"`)
**Шапка:** freeze row 1, bold. Заголовки на языке девушки (RU или UZ).

### Колонки (15)

| # | RU заголовок | UZ заголовок | Пример | Откуда |
|---|-------------|-------------|--------|--------|
| 1 | Дата | Sana | 31.03.2026 | disposition_at |
| 2 | Время | Vaqt | 14:32 | disposition_at |
| 3 | Телефон | Telefon | +998901234567 | contact.phone |
| 4 | Имя | Ism | Мария Иванова | contact.name |
| 5 | Город | Shahar | Ташкент | contact.city |
| 6 | Возраст | Yosh | 28 | contact.age |
| 7 | Рост | Bo'y | 168 | contact.height |
| 8 | Вес | Vazn | 55 | contact.weight |
| 9 | Дети | Bolalar | 1 | contact.children_count |
| 10 | Кесарево | Kesarevo | 0 | contact.cesarean_count |
| 11 | Группа крови | Qon guruhi | II+ | contact.blood_type |
| 12 | Решение | Qaror | 🔔 Гудки, не берёт | DispositionTemplates.selected_text() |
| 13 | Длительность (сек) | Davomiylik (sek) | 45 | call_state.seconds_talk |
| 14 | Unitalk код | Unitalk kod | NOANSWER:16 | f"{state}:{cause}" |
| 15 | Unitalk текст | Unitalk matn | 📵 Не берёт трубку | ContactCardTemplates.call_result_text() |

Колонки 12-13 — основные для менеджера. Колонки 14-15 — техническая инфа для анализа маппинга Unitalk.
Язык данных (disposition текст, Unitalk текст) — на языке девушки.

## Доступ

- **Owner** — Google Service Account (робот). Только он пишет в таблицу.
- **Девушка** — reader. Видит в своём Google Drive, не может редактировать.
- **Менеджер** — reader. Видит все таблицы девушек. Email из Settings.

Никто кроме робота не может редактировать — данные защищены от случайных правок.

## Флоу

### Первый disposition (таблицы ещё нет)
1. Девушка нажала disposition кнопку
2. `apply_disposition()` → БД (основное, ждём)
3. Проверяем `manager.spreadsheet_id` — пусто
4. Проверяем `manager.email` — если нет → popup "Нет email" + error в топик → return
5. `create_spreadsheet("Звонки — {псевдоним}")` → spreadsheet_id
6. `share(spreadsheet_id, девушка_email, reader)`
7. `share(spreadsheet_id, менеджер_email, reader)`
8. Записать шапку (row 1, freeze, bold)
9. Сохранить spreadsheet_id в `managers.spreadsheet_id`
10. `append_row(данные)` → строка с контактом
11. Рендер карточки (не ждём Sheets)

### Обычный disposition (таблица есть)
1. Девушка нажала disposition
2. `apply_disposition()` → БД
3. `manager.spreadsheet_id` заполнен → `append_row(данные)`
4. Рендер карточки

### Sheets API недоступен (append)
1. `stamina.retry` — 3 попытки с backoff
2. Все 3 упали → `logger.warning("sheets_append_failed")` (НЕ error — данные в БД)
3. При следующем disposition — снова попытается append

### Sheets API недоступен (создание таблицы)
1. `stamina.retry` — 3 попытки с backoff
2. Все 3 упали → `logger.error("sheets_create_failed")` → **в топик менеджеру**
3. `spreadsheet_id` остаётся NULL → при следующем disposition снова попытается создать
4. Disposition применён в БД — данные не потеряны

### Email девушки не заполнен
1. Девушка нажала disposition → apply в БД (работает)
2. Sheets sync проверяет email → нет
3. `callback.answer("Нет email, обратитесь к менеджеру", show_alert=True)`
4. `logger.error("sheets_no_email")` → в топик менеджеру
5. Disposition применён, в таблицу не записано

## Архитектура

### Новые файлы
| Файл | Что делает |
|------|-----------|
| `libs/google_sheets.py` | `GoogleSheetsClient` — gspread + to_thread. APP scope |
| `call_bot/services/sheets_service.py` | `SheetsSyncService` — бизнес-логика: создать/найти таблицу, append row |
| `call_bot/providers/google_sheets.py` | DI: GoogleSheetsClient (APP) + SheetsSyncService (REQUEST) |

### Изменения
| Файл | Что меняется |
|------|-------------|
| `libs/config.py` | Settings: +google_credentials_path, +sheets_manager_email |
| `libs/models/manager.py` | Manager: +spreadsheet_id |
| `libs/repositories/manager_repo.py` | +update_spreadsheet_id() |
| `call_bot/features/trainee/handlers/disposition.py` | +fire-and-forget create_task для sheets sync |
| `supabase/migrations/...` | managers +spreadsheet_id |

### Async паттерн
gspread — синхронная. Каждый вызов через `asyncio.to_thread()`. В хендлере — `asyncio.create_task()` (fire-and-forget, не блокируем рендер карточки). `_pending: set[Task]` для GC protection.

## Данные

### `public.managers` — новая колонка
```
spreadsheet_id text — Google Sheets ID таблицы девушки
```

### Settings — новые поля
```
GOOGLE_CREDENTIALS_PATH — путь к service account JSON
CALL__SHEETS_MANAGER_EMAIL — email менеджера (reader на все таблицы)
```
