# Google Sheets — запись disposition в таблицу

## Зачем
После disposition (девушка выбрала результат звонка) — данные контакта + результат автоматически записываются в персональную Google Sheets таблицу девушки. Менеджер и девушка видят таблицу в Google Drive (только чтение).

## Когда записываем
Только при disposition — девушка нажала одну из 13 кнопок. Системные ошибки (NOMONEY, BUSYOUT, WRONG_PHONE) — не записываем (нет disposition, нет решения девушки).

## Таблица
**Название:** `"Звонки — {псевдоним}"` (UZ: `"Qo'ng'iroqlar — {псевдоним}"`)
**Шапка:** freeze row 1, bold. Заголовки на языке девушки (RU или UZ).
**Листы:** основной "Результаты" / "Natijalar", второй "Потенциальные" / "Potentsial".

### Колонки (15)

| # | RU заголовок | UZ заголовок | Пример | Источник |
|---|-------------|-------------|--------|----------|
| 1 | Дата | Sana | 31.03.2026 | момент disposition (UTC) |
| 2 | Время | Vaqt | 14:32 | момент disposition (UTC) |
| 3 | Телефон | Telefon | +998901234567 | контакт |
| 4 | Имя | Ism | Мария Иванова | контакт |
| 5 | Город | Shahar | Ташкент | контакт |
| 6 | Возраст | Yosh | 28 | контакт |
| 7 | Рост | Bo'y | 168 | контакт |
| 8 | Вес | Vazn | 55 | контакт |
| 9 | Дети | Bolalar | 1 | контакт |
| 10 | Кесарево | Kesarevo | 0 | контакт |
| 11 | Группа крови | Qon guruhi | II+ | контакт |
| 12 | Решение | Qaror | 🔔 Гудки, не берёт | текст кнопки disposition |
| 13 | Длительность (сек) | Davomiylik (sek) | 45 | длительность разговора |
| 14 | Unitalk код | Unitalk kod | NOANSWER:16 | state:cause |
| 15 | Unitalk текст | Unitalk matn | 📵 Не берёт трубку | текст результата звонка |

Колонки 12-13 — основные для менеджера. Колонки 14-15 — техническая инфа.
Язык данных (disposition текст, Unitalk текст) — на языке девушки.

## Доступ
- **Owner** — Google Service Account (робот). Только он пишет в таблицу.
- **Девушка** — reader. Видит в своём Google Drive, не может редактировать.
- **Менеджер** — reader. Видит все таблицы девушек. Email из настроек.

## Флоу

### Первый disposition (таблицы ещё нет)
1. Девушка нажала disposition кнопку
2. Disposition применяется в БД (основное, ждём)
3. Проверяем spreadsheet_id — пусто
4. Проверяем email — если нет → popup "Нет email" + error в топик → return
5. Собираем данные для строки (пока REQUEST scope жив)
6. Запускаем background task (handler возвращается мгновенно)
7. Рендер карточки (параллельно с background)
8. Background task (последовательно, под asyncio.Lock по telegram_id):
   a. Re-check spreadsheet_id (другой task мог создать)
   b. Создать таблицу → spreadsheet_id
   c. Сохранить spreadsheet_id в БД
   d. Share девушке (reader)
   e. Share менеджеру (reader, если email настроен)
   f. Записать шапку (row 1, freeze, bold)
   g. Append row с данными
   h. Уведомление "📊 Таблица создана" (сообщение, удаляется через 3 сек)

### Обычный disposition (таблица есть)
1. Девушка нажала disposition
2. Disposition → БД
3. spreadsheet_id заполнен → append row
4. Рендер карточки

### Sheets API недоступен (append)
1. Retry — 3 попытки с backoff
2. Все 3 упали → warning лог (НЕ error — данные в БД)
3. При следующем disposition — снова попытается append

### Sheets API недоступен (создание таблицы)
1. Retry — 3 попытки с backoff
2. Все 3 упали → error в топик менеджеру
3. spreadsheet_id остаётся NULL → при следующем disposition снова попытается создать
4. Disposition применён в БД — данные не потеряны

### Email девушки не заполнен
1. Девушка нажала disposition → apply в БД (работает)
2. Sheets sync проверяет email в background → нет
3. Error в топик менеджеру (без popup девушке)
4. Disposition применён, в таблицу не записано

## Sheet1 переименован
При создании таблицы, Sheet1 → "Результаты" через `update_title()` в `setup_header()`.
Для девушек с узбекским языком — "Natijalar". Старые таблицы с именем "Лист1" переименовываются автоматически при следующей записи.

## Второй лист "Потенциальные" / "Potentsial"
Создаётся автоматически при первом disposition `wants_program` или `thinking`.

### Колонки (12)

| # | RU | UZ | Источник |
|---|----|----|----------|
| 1 | Дата | Sana | момент disposition |
| 2 | Время | Vaqt | момент disposition |
| 3 | Телефон | Telefon | контакт |
| 4 | Имя | Ism | контакт |
| 5 | Город | Shahar | контакт |
| 6 | Возраст | Yosh | контакт |
| 7 | Рост | Bo'y | контакт |
| 8 | Вес | Vazn | контакт |
| 9 | Дети | Bolalar | контакт |
| 10 | Кесарево | Kesarevo | контакт |
| 11 | Группа крови | Qon guruhi | контакт |
| 12 | Решение | Qaror | текст disposition |

### Какие disposition записываются
- `wants_program` (🟢 Хочет в программу)
- `thinking` (💬 Интересно, думает)
Остальные — только в основной лист "Результаты" / "Natijalar".
Колонка Решение (Qaror) в листе "Потенциальные" / "Potentsial" содержит только иконку (🟢 или 💬) без текста.

## Настройки
- `GOOGLE_SERVICE_ACCOUNT_PATH` — путь к Service Account JSON ключу
- `SHEETS_MANAGER_EMAIL` — email менеджера (reader на все таблицы)
- `public.managers.spreadsheet_id` — Google Sheets ID таблицы девушки (создаётся автоматически)
