# Visa Tracker Bot — Флоу для Украины (в стране)

## Типы полей
- **[статик]** — вводится менеджером один раз
- **[динамик]** — пересчитывается каждый день
- **[вычисляемое]** — рассчитывается из других полей, после расчёта не меняется

---

## Флоу 1: Безвиз

```
📊 Мохинур — в Украине 🇺🇦
├ Въехала: 03.10.2025                        [статик]
├ Статус: безвиз
├ Доступно сегодня: 60 дней                  [динамик]
├ Всего с накоплением: 60 дней               [динамик]
├ Выехать не позднее: 31.12.2025 (вкл.)      [вычисляемое]
```

---

## Флоу 2: Безвиз + Продление

```
📊 Мохинур — в Украине 🇺🇦
├ Въехала: 03.10.2025                        [статик]
├ Статус: продление ДМС (+89 дней)           [статик]
├ Продление до: 30.03.2026 (вкл.)            [статик]
├ Осталось по продлению: 30 дней             [динамик]
```

---

## Флоу 3: Безвиз + Просрочка

```
📊 Мохинур — в Украине 🇺🇦 ⛔️
├ Въехала: 03.10.2025                        [статик]
├ Безвиз истёк: 31.12.2025                   [вычисляемое]
├ Просрочка: 14 дней                         [динамик]
└ ⚠️ СРОЧНО ВЫЕХАТЬ
```

---

## Флоу 4: Безвиз + Просрочка + Выдворение

```
📊 Мохинур — в Украине 🇺🇦 ⛔️
├ Въехала: 03.10.2025                        [статик]
├ Безвиз истёк: 31.12.2025                   [вычисляемое]
├ Просрочка: 14 дней                         [динамик]
├ ⚠️ Выдворение: 30 дней на выезд            [статик]
├ Выехать до: 13.02.2026 (вкл.)              [вычисляемое]
├ Осталось на выезд: 16 дней                 [динамик]
```

---

## Флоу 5: Безвиз + Продление + Просрочка

```
📊 Мохинур — в Украине 🇺🇦 ⛔️
├ Въехала: 03.10.2025                        [статик]
├ Продление истекло: 30.03.2026              [статик]
├ Просрочка: 14 дней                         [динамик]
└ ⚠️ СРОЧНО ВЫЕХАТЬ
```

---

## Флоу 6: Безвиз + Продление + Просрочка + Выдворение

```
📊 Мохинур — в Украине 🇺🇦 ⛔️
├ Въехала: 03.10.2025                        [статик]
├ Продление истекло: 30.03.2026              [статик]
├ Просрочка: 14 дней                         [динамик]
├ ⚠️ Выдворение: 30 дней на выезд            [статик]
├ Выехать до: 29.04.2026 (вкл.)              [вычисляемое]
├ Осталось на выезд: 16 дней                 [динамик]
```

---

## Последовательность статусов

```
Безвиз (до 90 дней)
  → Продление ДМС (до +90 дней сверх безвиза, не фиксировано)
    → Просрочка (безлимит, каждый день растёт)
      → Выдворение (30 дней на выезд)
```

## Правила подсчёта

- День въезда = день 1 (считается)
- День выезда = тоже считается
- Окно: control_date - 179 дней (сегодня входит в окно)
- "до" в штампах и документах = включительно
- 0 дней = въезд запрещён
- Восстановление: каждый день выпадает из окна через 180 дней после него
- Продление ДМС — дни считаются в 90/180, создаёт "долг"
- Разрешение на работу — информационное поле, не влияет на расчёт дней

## Два числа

- **Доступно сегодня** — сколько свободных дней в окне прямо сейчас
- **Всего с накоплением** — сколько реально можно пробыть, с учётом что старые дни выпадают

---

## Молдова (из карточки Украины)

Молдова — транзит на пути в Узбекистан. Счётчик полностью независимый от Украины.
Показывается внутри карточки Украины для планирования.

### Без вычисления (на сегодня)

**Состояние 1: Есть дни**
```
├ 🇲🇩 Молдова (на сегодня):
│  ├ Доступно: 45 дней
│  └ Всего с накоплением: 90 дней
```

**Состояние 2: Нет дней**
```
├ 🇲🇩 Молдова (на сегодня):
│  ├ Доступно: 0 дней
│  └ Первый доступный день: 15.04.2026
```

### С вычислением (менеджер указал дату)

Команда: `/status Мохинур 15.06.2026`

```
├ 🇲🇩 Молдова (на 15.06.2026):
│  ├ Доступно: 45 дней
│  └ Всего с накоплением: 90 дней
```

Без даты — считает на сегодня, с датой — на указанную дату.

---
---

# Молдова (Мохинур в Молдове)

Молдова — только безвиз 90/180. Без продлений, без выдворений.
Из Молдовы видно Украину (на сегодня или на дату).

---

## Состояние 1: Есть дни

```
📊 Мохинур — в Молдове 🇲🇩
├ Въехала: 31.03.2026                        [статик]
├ Доступно сегодня: 85 дней                  [динамик]
├ Всего с накоплением: 85 дней               [динамик]
├ Выехать не позднее: 28.06.2026 (вкл.)      [вычисляемое]
│
├ 🇺🇦 Украина (на сегодня):
│  ├ Доступно: 0 дней
│  └ Первый доступный день: 01.04.2026
```

---

## Состояние 2: Нет дней

```
📊 Мохинур — в Молдове 🇲🇩 ⛔️
├ Въехала: 31.03.2026                        [статик]
├ Доступно сегодня: 0 дней ❌               [динамик]
├ Просрочка: 5 дней                          [динамик]
└ ⚠️ СРОЧНО ВЫЕХАТЬ
│
├ 🇺🇦 Украина (на сегодня):
│  ├ Доступно: 15 дней
│  └ Всего с накоплением: 50 дней
```

---

## С вычислением на дату

Команда: `/status Мохинур 15.06.2026`

```
📊 Мохинур — в Молдове 🇲🇩
├ Въехала: 31.03.2026
├ Доступно сегодня: 85 дней
├ Всего с накоплением: 85 дней
├ Выехать не позднее: 28.06.2026 (вкл.)
│
├ 🇺🇦 Украина (на 15.06.2026):
│  ├ Доступно: 30 дней
│  └ Всего с накоплением: 75 дней
```

Без даты — считает на сегодня, с датой — на указанную дату.

---

## Украина из Молдовы — состояния

**Есть дни:**
```
├ 🇺🇦 Украина (на сегодня):
│  ├ Доступно: 15 дней
│  └ Всего с накоплением: 50 дней
```

**Нет дней:**
```
├ 🇺🇦 Украина (на сегодня):
│  ├ Доступно: 0 дней
│  └ Первый доступный день: 26.09.2026
```

---
---

# Карточки — реализация (Telegram HTML)

Как карточки выглядят в Telegram. Флоу в подзаголовке, HTML-форматирование, компактно для мобильного.

## Украина — все флоу

### Флоу 1: безвиз

```
📊 <b>Мохинур</b> 🇺🇦
<i>безвиз</i>

├ Въехала: 03.10.2025
├ Доступно сегодня: 60 дней
├ Всего с накоплением: 60 дней
├ Выехать не позднее:
  <u>31.12.2025</u> (вкл.)

🇲🇩 Молдова (на сегодня):
├ Доступно: 45 дней
├ Всего с накоплением: 90 дней
```

### Флоу 2: продление ДМС

```
📊 <b>Мохинур</b> 🇺🇦
<i>продление ДМС</i>

├ Въехала: 03.10.2025
├ Продление: +89 дней
├ Продление до: <u>30.03.2026</u> (вкл.)
├ Осталось по продлению: <b>30 дней</b>

🇲🇩 Молдова (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  01.04.2026
```

### Флоу 3: просрочка

```
📊 <b>Мохинур</b> ⛔️🇺🇦
<i>просрочка</i>

├ Въехала: 03.10.2025
├ Безвиз истёк: 31.12.2025
├ <b>Просрочка: 14 дней</b>
⛔️ СРОЧНО ВЫЕХАТЬ

🇲🇩 Молдова (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  15.04.2026
```

### Флоу 4: просрочка + выдворение

```
📊 <b>Мохинур</b> ⏳🇺🇦
<i>просрочка + выдворение</i>

├ Въехала: 03.10.2025
├ Безвиз истёк: 31.12.2025
├ <b>Просрочка: 14 дней</b>
├ ⏳ Выдворение: 30 дней на выезд
├ Выехать до: <u>13.02.2026</u> (вкл.)
├ <b>Осталось на выезд: 16 дней</b>

🇲🇩 Молдова (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  01.07.2026
```

### Флоу 5: продление + просрочка

```
📊 <b>Мохинур</b> ⛔️🇺🇦
<i>продление + просрочка</i>

├ Въехала: 03.10.2025
├ Продление истекло: 30.03.2026
├ <b>Просрочка: 14 дней</b>
⛔️ СРОЧНО ВЫЕХАТЬ

🇲🇩 Молдова (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  28.09.2026
```

### Флоу 6: продление + просрочка + выдворение

```
📊 <b>Мохинур</b> ⏳🇺🇦
<i>продление + просрочка + выдворение</i>

├ Въехала: 03.10.2025
├ Продление истекло: 30.03.2026
├ <b>Просрочка: 14 дней</b>
├ ⏳ Выдворение: 30 дней на выезд
├ Выехать до: <u>29.04.2026</u> (вкл.)
├ <b>Осталось на выезд: 16 дней</b>

🇲🇩 Молдова (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  25.11.2026
```

## Молдова внутри карточки Украины — состояния

### На сегодня, есть дни
```
🇲🇩 Молдова (на сегодня):
├ Доступно: 45 дней
├ Всего с накоплением: 90 дней
```

### На сегодня, нет дней
```
🇲🇩 Молдова (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  15.04.2026
```

### На дату, есть дни
```
🇲🇩 Молдова (на 15.06.2026):
├ Доступно: 45 дней
├ Всего с накоплением: 90 дней
```

### На дату, нет дней
```
🇲🇩 Молдова (на 15.06.2026):
├ Доступно: 0 дней
├ Первый доступный день:
  28.09.2026
```

## Молдова — девушка в Молдове (2 флоу)

Молдова — только безвиз 90/180. Без продлений, без выдворений. Из Молдовы видно Украину.

### Флоу 1: безвиз (есть дни)

```
📊 <b>Мохинур</b> 🇲🇩
<i>безвиз</i>

├ Въехала: 31.03.2026
├ Доступно сегодня: 85 дней
├ Всего с накоплением: 85 дней
├ Выехать не позднее:
  <u>28.06.2026</u> (вкл.)

🇺🇦 Украина (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  01.04.2026
```

### Флоу 2: просрочка

```
📊 <b>Мохинур</b> ⛔️🇲🇩
<i>просрочка</i>

├ Въехала: 31.03.2026
├ Безвиз истёк: 28.06.2026
├ <b>Просрочка: 5 дней</b>
⛔️ СРОЧНО ВЫЕХАТЬ

🇺🇦 Украина (на сегодня):
├ Доступно: 15 дней
├ Всего с накоплением: 50 дней
```

### Украина внутри карточки Молдовы — состояния

На сегодня, есть дни:
```
🇺🇦 Украина (на сегодня):
├ Доступно: 15 дней
├ Всего с накоплением: 50 дней
```

На сегодня, нет дней:
```
🇺🇦 Украина (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  01.04.2026
```

На дату (кнопка):
```
🇺🇦 Украина (на 15.06.2026):
├ Доступно: 30 дней
├ Всего с накоплением: 75 дней
```

## Узбекистан — девушка дома (1 флоу)

Гражданка Узбекистана, ограничений нет. Считаем дни для планирования. Видны обе страны.

### Единственный флоу: дома

```
📊 <b>Мохинур</b> 🇺🇿
<i>дома</i>

├ Въехала: 01.04.2026
├ Дней в Узбекистане: 45

🇺🇦 Украина (на сегодня):
├ Доступно: 3 дня
├ Всего с накоплением: 60 дней

🇲🇩 Молдова (на сегодня):
├ Доступно: 90 дней
├ Всего с накоплением: 90 дней
```

### Украина / Молдова внутри карточки Узбекистана

Есть дни:
```
🇺🇦 Украина (на сегодня):
├ Доступно: 3 дня
├ Всего с накоплением: 60 дней
```

Нет дней:
```
🇺🇦 Украина (на сегодня):
├ Доступно: 0 дней
├ Первый доступный день:
  26.09.2026
```

На дату (кнопка):
```
🇺🇦 Украина (на 15.06.2026):
├ Доступно: 30 дней
├ Всего с накоплением: 75 дней
```

Молдова — те же 3 состояния (есть дни / нет дней / на дату).

## Сводная таблица карточек

| Страна | Флоу | Кол-во |
|--------|------|--------|
| 🇺🇦 Украина | безвиз, продление, просрочка, просрочка+выдворение, продление+просрочка, продление+просрочка+выдворение | 6 |
| 🇲🇩 Молдова | безвиз, просрочка | 2 |
| 🇺🇿 Узбекистан | дома | 1 |
| **Итого** | | **9** |

## История въездов/выездов в карточке

Внизу каждой карточки (Украина, Молдова, Узбекистан) — последние 3 пребывания + кнопка "Все даты".

### В карточке — последние 3

```
📅 Последние:
🇺🇦 03 Окт 2025 → 30 Мар 2026 (179 дн)
🇲🇩 30 Мар → 31 Мар 2026 (2 дн)
🇺🇦 с 01 Июл 2026 (12 дн)

[📋 Все даты]
```

Правила:
- Последние 3 stay (любая страна), хронологически
- Завершённый stay: `🇺🇦 03 Окт 2025 → 30 Мар 2026 (179 дн)`
- Текущий stay (ещё в стране): `🇺🇦 с 01 Июл 2026 (12 дн)`
- Год пишется при первом упоминании и когда меняется
- Дни = полная длительность stay (день въезда + день выезда считаются)

### По кнопке "Все даты" — полная история

```
📋 История въездов/выездов

🇺🇦 03 Окт 2025 → 30 Мар 2026 (179 дн)
🇲🇩 30 Мар → 31 Мар 2026 (2 дн)
🇺🇿 01 Апр → 29 Июн 2026 (90 дн)
🇲🇩 29 Июн → 30 Июн 2026 (2 дн)
🇺🇦 с 01 Июл 2026 (12 дн)
```

Правила:
- Хронологический список, без группировки по годам
- Один stay = одна строка (даже если пересекает год)
- Год пишется при первом упоминании и когда меняется
- Формат тот же что в карточке

### Полная карточка с историей (пример Флоу 1)

```
📊 <b>Мохинур</b> 🇺🇦
<i>безвиз</i>

├ Въехала: 03.10.2025
├ Доступно сегодня: 60 дней
├ Всего с накоплением: 60 дней
├ Выехать не позднее:
  <u>31.12.2025</u> (вкл.)

🇲🇩 Молдова (на сегодня):
├ Доступно: 45 дней
├ Всего с накоплением: 90 дней

📅 Последние:
🇲🇩 30 Мар → 31 Мар 2025 (2 дн)
🇺🇿 01 Апр → 29 Июн 2025 (90 дн)
🇺🇦 с 03 Окт 2025 (60 дн)

[📋 Все даты]
```

Этот же формат (📅 Последние + кнопка) используется в карточках Молдовы и Узбекистана.

## Значки — справочник

| Значок | Значение |
|--------|----------|
| 📊 | Заголовок карточки |
| 🇺🇦 🇲🇩 🇺🇿 | Текущая страна |
| ⛔️ | Просрочка — нелегальное нахождение |
| ⏳ | Выдворение — обратный отсчёт, законный срок |
| `<b>` | Динамические значения (меняются каждый день) |
| `<u>` | Даты-дедлайны (включительно) |
| `<i>` | Название флоу |

## HTML-форматирование — правила

- `<b>жирный</b>` — динамические числа, опасные значения
- `<u>подчёркнутый</u>` — даты с дедлайном (все включительно)
- `<i>курсив</i>` — флоу в подзаголовке
- Обычный текст — статические поля, информационные значения

---
---

# Узбекистан (Мохинур в Узбекистане)

Мохинур — гражданка Узбекистана. Ограничений на пребывание нет.
Просто считаем дни для планирования.
Две кнопки: отдельно Украина на дату, отдельно Молдова на дату.

---

## Маршрут

```
🇺🇿 Узбекистан → (транзит: Турция/Грузия/Армения) → 🇲🇩 Молдова → 🇺🇦 Украина
🇺🇦 Украина → 🇲🇩 Молдова → (транзит: Турция/Грузия/Армения) → 🇺🇿 Узбекистан
```

Путь всегда: Узбекистан ↔ Молдова ↔ Украина.
Может лететь через Турцию, Грузию или Армению — это транзит, не считаем.

---

## Состояние: в Узбекистане (на сегодня)

```
📊 Мохинур — в Узбекистане 🇺🇿
├ Въехала: 01.04.2026                        [статик]
├ Дней в Узбекистане: 45                     [динамик]
│
├ 🇺🇦 Украина (на сегодня):
│  ├ Доступно: 3 дня
│  └ Всего с накоплением: 60 дней
│
├ 🇲🇩 Молдова (на сегодня):
│  ├ Доступно: 90 дней
│  └ Всего с накоплением: 90 дней
```

---

## Вычисление на дату (две отдельные кнопки)

**Кнопка Украина:**
```
Менеджер: /ua Мохинур 15.06.2026

├ 🇺🇦 Украина (на 15.06.2026):
│  ├ Доступно: 30 дней
│  └ Всего с накоплением: 75 дней
```

**Кнопка Молдова:**
```
Менеджер: /md Мохинур 20.07.2026

├ 🇲🇩 Молдова (на 20.07.2026):
│  ├ Доступно: 90 дней
│  └ Всего с накоплением: 90 дней
```

Без кнопок — обе страны на сегодня.

---
---

# Тест-кейсы

## Тест 1: Простой безвиз

- Вход: въезд 03.10.2025, проверка 15.11.2025 (в стране)
- Выход: прожила 44, доступно 47, макс 90, выехать до 31.12.2025

## Тест 2: Полные 90 дней, за границей

- Вход: въезд 03.10.2025, выезд 31.12.2025
- Выход: использовано 90, доступно 0, первый день 01.04.2026, восстановление 29.06.2026

## Тест 3: Продление 179 дней

- Вход: въезд 03.10.2025, выезд 30.03.2026
- Выход: использовано 179, доступно 0, первый день 29.06.2026, восстановление 26.09.2026

## Тест 4: Продление + просрочка + выдворение

- Вход: въезд 03.10.2025, выезд 29.05.2026 (239 дней)
- Выход: доступно 0, первый день 28.08.2026, восстановление 25.11.2026

## Тест 5: Два въезда

- Вход: 01.01–30.01 (30 дней), въезд 01.03.2026
- Выход: доступно 60, макс 60, выехать до 29.04.2026

## Тест 6: Реальная Мохинур

- Вход: въезд 03.10.2025, выезд 30.03.2026, повторный въезд 29.06.2026
- Выход: доступно 1, макс 90, выехать до 26.09.2026

---
---

# Алерты

```
🟡 14 дней до конца  → "Мохинур: осталось 14 дней"
🟠 7 дней до конца   → "Мохинур: осталось 7 дней!"
🔴 3 дня до конца    → "Мохинур: ОСТАЛОСЬ 3 ДНЯ!"
🔴 1 день            → "Мохинур: СЕГОДНЯ ПОСЛЕДНИЙ ДЕНЬ!"
⛔️ 0 дней            → "Мохинур: ПРОСРОЧКА X дней"
```

---
---

# Интерфейс бота

## Доступ

- Группа с топиками
- Один топик, конфиг в env
- Меню с кнопками при старте
- Менеджер пишет только когда FSM ожидает ввод (фото или дата)
- Кнопка **Clear** — чистит всё кроме меню, удаляет FSM из Redis

## FSM + Redis

- Все состояния менеджера хранятся в Redis
- TTL = 10 часов
- Clear → удаляет из Redis
- Если бот перезагрузился → менеджер продолжает с того же места

## Сообщения в чате

- Список + карточка = основные сообщения
- При FSM (ввод даты, загрузка фото) могут быть дополнительные сообщения
- Карточка **редактируется** при переключении девушек (не удаляется)
- Фото менеджера удаляется после загрузки (неважно сколько фото)
- Сообщения бота редактируются на месте (загрузите → обрабатываю → результат/ошибка)

---

# Создание девушки

1. Нажимает кнопку **"Добавить девушку"**
2. Бот: "Загрузите фото загранпаспорта"
3. Менеджер загружает фото → фото удаляется
4. Сообщение меняется на "Подождите, обрабатываю"
5. Textract + Gemini → сообщение меняется на результат:
   - ФИО (имя, фамилия, отчество)
   - Номер паспорта
   - Дата рождения
   - Действителен до
6. Если ошибка → ошибка в том же сообщении
7. Если ФИО + дата рождения совпадают с архивной девушкой → достаём из архива
8. Если номер паспорта другой → добавляем новый паспорт к той же девушке

---

# Список девушек

1. Кнопка **"Список"**
2. По 10 девушек с кнопками 1–10
3. Стрелки ← → для пагинации если больше 10
4. **Сортировка: самые срочные наверху** (меньше дней → выше):
   - ⛔️ Просрочка
   - 🔴 1–3 дня
   - 🟠 4–7 дней
   - 🟡 8–14 дней
   - 🟢 15+ дней
5. Нажимает номер → карточка девушки (редактируется одно сообщение)
6. Нажимает другой номер → карточка редактируется на другую девушку

---

# Кнопки в карточке

## В Украине

- 🇲🇩 **Молдова на дату**
- 📷 **Загрузить фото**
- ✏️ **Ввести даты**
- 🤰 **Беременность**
- 📋 **Все даты**

## В Молдове

- 🇺🇦 **Украина на дату**
- 📷 **Загрузить фото**
- ✏️ **Ввести даты**
- 📋 **Все даты**

## В Узбекистане

- 🇺🇦 **Украина на дату**
- 🇲🇩 **Молдова на дату**
- 📷 **Загрузить фото**
- ✏️ **Ввести даты**
- ✅ **Программа завершена**
- 📋 **Все даты**

## Формат ввода даты

Менеджер пишет текстом, бот парсит. Два формата:
- `ДД.ММ.ГГГГ` — полный: `15.06.2026`
- `ДД.ММ.ГГ` — короткий: `15.06.26`

## Поведение кнопок "на дату"

Расчётные даты живут в **сессии карточки** (Redis FSM), не в БД.

**Пример (Узбекистан, обе кнопки):**
1. Открыл карточку → Украина и Молдова показаны "на сегодня"
2. Нажал 🇲🇩 → ввёл `15.06.26` → Молдова пересчиталась на 15.06.2026, кнопка 🇲🇩 остаётся
3. Нажал 🇺🇦 → ввёл `20.07.26` → Украина пересчиталась на 20.07.2026, Молдова **осталась** на 15.06.2026
4. Видит обе страны на нужные даты → может планировать маршрут
5. Нажал 🇲🇩 ещё раз → ввёл новую дату → Молдова **перезаписалась**
6. Закрыл карточку → открыл заново → **всё сброшено на "на сегодня"**

**Пример (Украина, одна кнопка):**
1. Открыл карточку → Молдова показана "на сегодня"
2. Нажал 🇲🇩 → ввёл дату → Молдова пересчиталась, кнопка остаётся
3. Нажал 🇲🇩 → ввёл другую дату → **перезаписалась**
4. Закрыл → открыл → **сброс на "на сегодня"**

Правило: кнопки "на дату" **никогда не исчезают**. Данные **перезаписываются** при повторном вводе. **Сброс** при закрытии/открытии карточки.

---

# Загрузка фото штампов

1. Кнопка **"Загрузить фото"**
2. Бот: "Загрузите фото штампов"
3. Менеджер загружает 1–4 фото
4. Фото удаляется → "Подождите, обрабатываю"
5. Textract → Gemini → определяет:
   - Страна
   - Дата
   - Въезд/выезд (▷/◁)
   - Номер паспорта
6. **Валидация: номер паспорта обязателен.** Если не распознан → не принимаем, просим переснять.
7. Сравнивает номер паспорта с текущим → если другой, добавляет новый паспорт
8. Результат в том же сообщении
9. Карточка обновляется на страну последнего въезда

---

# Ручной ввод дат

1. Кнопка **"Ввести даты"**
2. Бот показывает кнопки исходя из текущей страны:
   - В Украине → `🇺🇦 выезд` `🇲🇩 въезд`
   - В Молдове → `🇲🇩 выезд` `🇺🇦 въезд` `🇺🇿 въезд`
   - В Узбекистане → `🇺🇿 выезд` `🇲🇩 въезд`
3. Менеджер выбирает кнопку
4. Бот: "Введите дату"
5. Менеджер пишет дату
6. Сохраняется → карточка обновляется
7. Одна дата за раз, для следующей → снова "Ввести даты"

---

# Смена паспорта — автоматически

- При загрузке фото штампов бот видит номер паспорта
- Сравнивает с текущим
- Если другой → добавляет новый паспорт в БД, `is_current = true`, старый `is_current = false`
- Stays привязаны к конкретному паспорту
- В карточке отображается информация о смене паспорта

---

# Беременность

1. Кнопка **"Беременность"**
2. Бот: "Введите количество дней беременности на сегодня"
3. Менеджер вводит число
4. Бот считает дальше динамически

В карточке:

```
├ 🤰 Беременность: 20 нед 3 дня
├ Роды: ~37–42 нед (01 Авг – 04 Сен 2026)
├ Дедлайн документов: 01 Окт 2026
├ Паспорт до: 30 Сен 2026
├ ⚠️ Паспорта может не хватить для оформления документов
```

Роды считаем от 37 недель (самый ранний нормальный срок) + 2 месяца оформление.

Алерты паспорта (в карточке):

```
🟡 Паспорт истекает в пределах срока (роды 37 нед + 2 мес)
🔴 Паспорт истекает до родов (37 нед)
⛔️ Паспорт истёк
```

---

# История въездов/выездов в карточке

Показываем записи в окне 180 дней + пару перед.

```
├ 📅 История:
│  ├ 🇺🇦 03 Окт 2025 → 30 Мар 2026 (179 дн)
│  ├ 🇲🇩 30 Мар 2026 → 31 Мар 2026 (2 дн)
│  └ 🇺🇿 01 Апр 2026 → 29 Июн 2026 (90 дн)
```

---

# Архив

- Кнопка **"Программа завершена"** (только из Узбекистана)
- Девушка уходит в архив (`status = archived`)
- При создании новой девушки: если ФИО + дата рождения совпадают → достаём из архива
- Если номер паспорта другой → добавляем новый паспорт к той же девушке
- Старые даты вне 180 дней не считаем

---

# Формат и часовые пояса

- Отображение дат: `03 Янв 2026`
- Ввод дат менеджером: `30.03.2026`
- Украина/Молдова: EET (UTC+2)
- Узбекистан: UZT (UTC+5)

---
---

# База данных (Supabase)

```
girls
├ id: uuid PK
├ first_name: text
├ last_name: text
├ patronymic: text (nullable)
├ date_of_birth: date
├ status: enum (active / archived)
├ current_country: enum (ua / md / uz)
├ created_at: timestamptz

passports
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_number: text
├ full_name: text (как в паспорте)
├ valid_until: date
├ is_current: boolean
├ created_at: timestamptz

stays
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_id: uuid FK → passports
├ country: enum (ua / md / uz)
├ entry_date: date
├ exit_date: date (nullable, NULL = в стране)
├ source: enum (photo / manual)
├ created_at: timestamptz

extensions
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_id: uuid FK → passports
├ country: enum (ua / md)
├ type: enum (dms_extension / deportation)
├ end_date: date (включительно)
├ days_granted: int
├ created_at: timestamptz

programs
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_id: uuid FK → passports
├ program_number: int (1, 2...)
├ pregnancy_days: int (nullable)
├ pregnancy_input_date: date (nullable)
├ finished_at: date (nullable)
├ created_at: timestamptz
```

## Связи

- girls → passports (1:N, один текущий `is_current = true`)
- girls → stays (1:N, каждый stay привязан к паспорту)
- girls → extensions (1:N, привязаны к паспорту)
- girls → programs (1:N, обычно 1–2, привязаны к паспорту)

---
---

# Архитектура: монорепо surrogacy

## Зачем монорепо

Оба домена (call_bot и visa_bot) живут в одном процессе:
- **Один Telegram бот-токен** → один `Bot`, один `Dispatcher`
- **Одна Supabase база** (разные схемы: `call_bot`, `visa_bot`, общая `public.managers`)
- **Одна группа с топиками** (`topic_group_id`) — каждый домен слушает СВОЙ `topic_thread_id`
- Общие middleware (Error, Logging, Lang), модели (Manager), утилиты (schedule_delete)
- Общий `public.managers` — один менеджер управляет обоими доменами

Один процесс, один Dispatcher, один Bot, один main.py. Домены не мешают друг другу потому что `TopicAccessMiddleware` фильтрует по `thread_id`.

Архитектурные паттерны собраны из двух проектов:
- **call-bot** — скелет: auto_discover, Dishka DI, features, providers, middleware chain
- **koki-bot** — мясо: OCR pipeline, GeminiService, Redis кеш, edit_or_send, scheduler

---

## 1. Три пакета: libs + call_bot + visa_bot

```
libs/      — общий код. НЕ импортирует из call_bot или visa_bot
call_bot/  — домен обзвона. Импортирует из libs, НЕ из visa_bot
visa_bot/  — домен виз. Импортирует из libs, НЕ из call_bot
main.py    — точка входа. Импортирует из всех трёх
```

**Зачем libs:** Config, Manager, Supabase client, Redis, middleware (Error, Logging), schedule_delete — одинаковые для обоих ботов. Дублировать = два места для правки.

**Зачем разделение:** call_bot не знает про Girl. visa_bot не знает про Contact. Если завтра добавишь третий бот — ещё один пакет, ноль правок в существующих.

---

## 2. Структура проекта

```
surrogacy/                               ← корень, один репо, один деплой
│
├ main.py                                ← точка входа: один Bot, один Dispatcher, polling
├ pyproject.toml                         ← один файл зависимостей
├ .env                                   ← один файл переменных (один BOT_TOKEN)
│
├ libs/                                  ← общий код (оба домена импортируют)
│  ├ __init__.py
│  ├ config.py                           ← Settings + CallBotConfig + VisaBotConfig
│  ├ errors.py                           ← BaseAppError (общий предок ошибок)
│  ├ logging_config.py                   ← structlog setup
│  ├ i18n.py                             ← _t(ru, uz), _plural_ru(), _lang_var ContextVar
│  ├ bot_info.py                         ← setup_bot_info(bot, **texts) — параметризованный
│  │
│  ├ common/
│  │  ├ schedule_delete.py               ← fire-and-forget удаление сообщений
│  │  └ message_tracker.py               ← track/clear через FSM data (оба домена)
│  │
│  ├ ocr/                                ← OCR транспорт (generic, без доменной логики)
│  │  ├ textract_service.py              ← image → raw text (@stamina.retry)
│  │  ├ gemini_service.py                ← image + prompt + schema → dict (@stamina.retry)
│  │  └ errors.py                        ← OcrApiError(InfraError), OcrExtractionError(UserError)
│  │
│  ├ middleware/
│  │  ├ __init__.py                      ← get_global_middleware() → [Error, Logging, Lang]
│  │  │
│  │  ├ dispatcher/                      ← dp.update.outer_middleware — ВСЕ updates проходят
│  │  │  ├ error_handler.py              ← TelegramErrorMiddleware — logger.exception, Sentry captures
│  │  │  ├ logging_context.py            ← LoggingContextMiddleware (structlog contextvars)
│  │  │  └ lang.py                       ← LangMiddleware(supported, default) — ContextVar per user
│  │  │
│  │  ├ feature/                         ← router.middleware / outer_middleware — после фильтров роутера
│  │  │  ├ topic_access.py               ← TopicAccessMiddleware(group_id, thread_id, roles) — outer
│  │  │  └ manager_access.py             ← ManagerAccessMiddleware(texts, roles) — inner (после F.chat.type)
│  │  │
│  │  └ dialog/                          ← dialog.message.outer_middleware — на sub-router
│  │     └ content_filter.py             ← ContentFilterMiddleware(rules) — блокирует мусор
│  │
│  ├ models/
│  │  ├ manager.py                       ← Manager(BaseModel, frozen) — public.managers
│  │  └ enums.py                         ← ManagerRole (owner, trainee, operator)
│  │
│  ├ repositories/
│  │  ├ protocols.py                     ← ManagerAuthChecker, ManagerRoleReader, etc.
│  │  └ manager_repo.py                  ← ManagerRepository (public schema, @stamina.retry)
│  │
│  └ providers/
│     ├ __init__.py                      ← get_libs_providers() → [Infra, Manager]
│     ├ infra.py                         ← APP scope: Settings, Supabase, Bot, Redis
│     └ manager.py                       ← REQUEST: ManagerRepo → AnyOf[Repo, Protocols...]
│
├ call_bot/                              ← домен: обзвон контактов (см. .claude/rules/project-structure.md)
│
├ visa_bot/                              ← домен: визовый трекер
│  ├ __init__.py
│  ├ errors.py                           ← VisaBotError(BaseAppError) — domain errors
│  ├ country_config.py                   ← CountryConfig + UA/MD/UZ конфиги
│  │
│  ├ common/
│  │  ├ constants.py                     ← DB_SCHEMA = "visa_bot"
│  │  └ date_utils.py                    ← parse_date, format_date_ru, today_for_country
│  │
│  ├ models/
│  │  ├ enums.py                         ← Country, GirlStatus, ExtensionType, StaySource
│  │  ├ girl.py                          ← Girl(BaseModel, frozen)
│  │  ├ passport.py                      ← Passport(BaseModel, frozen)
│  │  ├ stay.py                          ← Stay(BaseModel, frozen)
│  │  ├ extension.py                     ← Extension(BaseModel, frozen)
│  │  ├ program.py                       ← Program(BaseModel, frozen)
│  │  └ ocr.py                           ← PassportOcrResult, StampOcrResult (frozen dataclass)
│  │
│  ├ repositories/
│  │  ├ protocols.py                     ← GirlReader, GirlWriter, PassportReader, etc. (ISP)
│  │  ├ girl_repo.py                     ← GirlRepository (visa_bot schema, @stamina.retry)
│  │  ├ passport_repo.py
│  │  ├ stay_repo.py
│  │  ├ extension_repo.py
│  │  └ program_repo.py
│  │
│  ├ services/
│  │  ├ protocols.py                     ← PassportRecognizer, StampRecognizer, VisaCalculator, CardRenderer
│  │  ├ visa_calculator.py               ← VisaCalculator — sliding_window / fixed_program
│  │  ├ passport_ocr.py                  ← промпт + PassportOcrResult (полный: ФИО + номер + даты)
│  │  ├ stamp_ocr.py                     ← промпт + StampOcrResult (страна + дата + direction)
│  │  ├ alert_service.py                 ← AlertService — daily alerts per girl
│  │  └ card_builder.py                  ← CardBuilder — collect data + format card text
│  │
│  ├ providers/
│  │  ├ __init__.py                      ← get_visa_providers() auto-discovery
│  │  ├ girl.py, passport.py, stay.py, extension.py, program.py
│  │  └ ocr.py
│  │
│  ├ features/
│  │  ├ __init__.py                      ← auto_discover() → list[Router]
│  │  └ topic/                           ← единственная фича — топик визового трекера
│  │     ├ __init__.py                   ← setup() + TopicAccessMiddleware(visa settings)
│  │     ├ callbacks.py                  ← TopicMenuCallback, CardActionCallback
│  │     ├ keyboards.py                  ← card_keyboard(girl_id, config)
│  │     ├ menu.py                       ← build_menu_keyboard(), MENU_ITEMS
│  │     ├ provide_menu.py
│  │     ├ states.py                     ← TopicSG (waiting_passport_photo, waiting_date, etc.)
│  │     ├ templates/                    ← per-handler templates (Russian, через _t для расширяемости)
│  │     └ handlers/
│  │        ├ __init__.py                ← register_all()
│  │        ├ add_girl.py                ← фото паспорта → OCR → создание девушки
│  │        ├ girl_list.py               ← список девушек с пагинацией
│  │        ├ girl_card.py               ← карточка девушки (edit_or_send)
│  │        ├ upload_stamps.py           ← фото штампов → OCR → stays
│  │        ├ manual_dates.py            ← ручной ввод дат (кнопки по странам)
│  │        ├ pregnancy.py               ← ввод дней беременности
│  │        ├ calc_date.py               ← расчёт на указанную дату
│  │        ├ archive.py                 ← программа завершена
│  │        └ clear.py                   ← очистка чата + FSM
│  │
│  ├ templates/
│  │  └ bot_description.py               ← описание visa-bot (setup_bot_info)
│  │
│  └ workers/
│     ├ scheduler.py                     ← asyncio.create_task + while True + _safe_run
│     ├ dedup.py                         ← Redis was_sent/mark_sent TTL 24h
│     └ tasks/
│        └ daily_digest.py               ← ежедневная проверка алертов
│
├ db/
│  └ migrations/
│     ├ libs/                            ← public.managers (общая таблица)
│     ├ call_bot/                        ← call_bot schema + contacts
│     └ visa_bot/                        ← visa_bot schema + girls, passports, stays, extensions, programs
│
└ tests/
   ├ conftest.py                         ← общие fixtures (env, stamina, supabase, cleanup)
   ├ strategies.py                       ← Hypothesis strategies
   ├ mock_server/                        ← FakeTelegramServer + UpdateBuilder + ChatState
   ├ libs/                               ← тесты libs/ (middleware, models, repos, ocr, providers)
   ├ call_bot/                           ← тесты call_bot/ (см. project-structure.md)
   └ visa_bot/                           ← тесты visa_bot/
      ├ conftest.py                      ← create_test_girl
      ├ features/, models/, repositories/, services/
      └ scenarios/                       ← multi-step E2E tests
```

---

## 3. Что в libs (общее)

Перенос из call_bot в libs УЖЕ СДЕЛАН (Phase 48). libs содержит: config, logging, i18n, errors, middleware (Error, Logging, Lang, TopicAccess, ManagerAccess, ContentFilter), models (Manager, ManagerRole), repositories (ManagerRepository), providers (Infra, Manager), common (schedule_delete, message_tracker), ocr (GeminiService, TextractService).

visa_bot импортирует из libs по тем же правилам что и call_bot. Детали libs — см. `.claude/rules/project-structure.md`.

---

## 4. Правила нейминга

Все имена на английском, но чтобы русскоязычному разработчику было понятно что за файл.

### Папки

| Папка | Что внутри | Русское описание |
|-------|-----------|-----------------|
| `models/` | Pydantic модели (Girl, Stay, Passport) | Описание данных из БД |
| `repositories/` | Запросы к Supabase (`girl_repo.py`) | Чтение/запись в БД |
| `services/` | Бизнес-логика (`visa_calculator.py`) | Расчёты, OCR, алерты |
| `providers/` | Dishka DI (`infra.py`, `girl.py`) | Связывание зависимостей |
| `middleware/` | Глобальные middleware | Обработка ДО хендлера |
| `features/` | Фичи по контексту (`topic/`) | Хендлеры + настройка middleware |
| `workers/` | Фоновые задачи (scheduler, dedup) | Алерты, дайджесты |
| `utils/` | Утилиты (`message.py`, `image.py`) | Вспомогательные функции |
| `common/` | Общий код (`date_utils.py`, `constants.py`) | Разделяемый код |
| `templates/` | Тексты бота (`bot_description.py`) | UI строки |

### Файлы visa_bot

| Файл | Что делает |
|------|-----------|
| `girl_repo.py` | `get_by_id()`, `create()`, `update_country()` |
| `visa_calculator.py` | `calculate() → CalcResult` |
| `gemini_service.py` | AI распознавание фото |
| `textract_service.py` | AWS OCR фото (альтернатива Gemini) |
| `ocr_service.py` | Пайплайн: скачать → обработать → AI → результат |
| `country_config.py` | `UA_CONFIG`, `MD_CONFIG`, `UZ_CONFIG` |
| `girl_context.py` | Middleware: загрузить girl из Redis → `data["girl"]` |
| `callbacks.py` | `TopicMenuCallback`, `CardActionCallback` |
| `keyboards.py` | `card_keyboard(girl_id, config)` |
| `states.py` | `TopicSG.waiting_passport_photo` |
| `templates.py` | Все тексты фичи |
| `message_tracker.py` | `track()`, `clear_all()` |
| `dedup.py` | `was_sent()`, `mark_sent()` |
| `image.py` | `preprocess_image()` — EXIF, deskew, contrast |
| `message.py` | `edit_or_send()`, `delete_user_message()` |

### Хендлеры visa_bot — имя = что делает менеджер

| Файл | Действие |
|------|---------|
| `add_girl.py` | Добавляет девушку (фото паспорта) |
| `girl_list.py` | Смотрит список девушек |
| `girl_card.py` | Открывает карточку девушки |
| `upload_stamps.py` | Загружает фото штампов |
| `manual_dates.py` | Вводит даты вручную |
| `pregnancy.py` | Вводит данные беременности |
| `calc_date.py` | Считает дни на дату |
| `archive.py` | Завершает программу |
| `clear.py` | Чистит чат |

---

## 5. Правило шаблонов

**Зачем:** Все тексты бота в одном месте на feature. Поменять текст = открыть один файл. Хендлеры не содержат строк.

**Правило:** Каждая фича имеет свой `templates/` dir с per-handler template files:
- `visa_bot/features/topic/templates/` — per-handler templates (add_girl, girl_card, etc.)
- `visa_bot/templates/bot_description.py` — описание бота (setup_bot_info)

**visa_bot шаблоны — русский, через `_t()` для расширяемости:**

```python
# visa_bot/features/topic/templates/add_girl.py

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class AddGirlTemplates:
    @staticmethod
    def ask_passport() -> str:
        return _t(
            ru="📸 Отправьте фото загранпаспорта",
            uz="📸 Отправьте фото загранпаспорта",  # пока русский, потом заменим
        )

    @staticmethod
    def processing() -> str:
        return _t(ru="⏳ Обрабатываю...", uz="⏳ Обрабатываю...")
```

---

## 6. Config — один Settings, вложенные модели

**Зачем один:** Один процесс, один `.env`. Один Settings с вложенными моделями — `settings.call.*` vs `settings.visa.*` — сразу ясно чьё.

**Один бот, одна группа:** `bot_token` и `topic_group_id` — на верхнем уровне. `topic_thread_id` — в каждом домене (разные топики).

```python
# libs/config.py

class CallBotConfig(BaseModel):
    """Call-bot domain settings (env prefix: CALL__)."""
    model_config = ConfigDict(frozen=True)

    topic_thread_id: int | None = None
    error_topic_id: int | None = None

    # Unitalk telephony API
    unitalk_api_url: str = ""
    unitalk_api_token: str = ""
    unitalk_webhook_secret: str = ""
    webhook_port: int = 8080
    sip_line: str | None = None

    # ngrok dev tunnel
    ngrok_auth_token: str | None = None
    ngrok_domain: str | None = None

    # Dev bootstrap
    owner_telegram_id: int | None = None
    trainee_telegram_id: int | None = None


class VisaBotConfig(BaseModel):
    """Visa-bot domain settings (env prefix: VISA__)."""
    model_config = ConfigDict(frozen=True)

    topic_thread_id: int | None = None

    # OCR services (shared Gemini + Textract keys)
    gemini_api_key: str = ""
    aws_textract_access_key_id: str = ""
    aws_textract_secret_access_key: str = ""
    aws_textract_region_name: str = "us-east-1"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        frozen=True,
        env_file=BASE_DIR / ".env",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    # App mode
    debug: bool = False

    # Telegram bot (один на весь проект)
    bot_token: str

    # Telegram group (одна группа, разные топики)
    topic_group_id: int

    # Supabase
    supabase_url: str
    supabase_key: str

    # Redis (FSM storage + caching)
    redis_url: str = ""

    # Sentry error monitoring
    sentry_dsn: str = ""

    # Domains — вложенные модели
    call: CallBotConfig = CallBotConfig()
    visa: VisaBotConfig = VisaBotConfig()
```

### .env файл

```env
# === Shared ===
BOT_TOKEN=111111:AAA...
TOPIC_GROUP_ID=-1001234567890
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJ...
REDIS_URL=redis://localhost:6379/0
DEBUG=true
SENTRY_DSN=

# === Call-bot (prefix CALL__) ===
CALL__TOPIC_THREAD_ID=42
CALL__UNITALK_API_URL=https://api.unitalk.cloud
CALL__UNITALK_API_TOKEN=...
CALL__UNITALK_WEBHOOK_SECRET=...
CALL__SIP_LINE=10884

# === Visa-bot (prefix VISA__) ===
VISA__TOPIC_THREAD_ID=99
VISA__GEMINI_API_KEY=AIza...
VISA__AWS_TEXTRACT_ACCESS_KEY_ID=AKIA...
VISA__AWS_TEXTRACT_SECRET_ACCESS_KEY=...
```

### Использование в коде

```python
settings = get_settings()

settings.bot_token                    # один токен
settings.topic_group_id               # одна группа
settings.call.topic_thread_id         # топик обзвона
settings.visa.topic_thread_id         # топик виз
settings.visa.gemini_api_key          # OCR для visa_bot
settings.call.unitalk_api_token       # телефония для call_bot
```

---

## 7. main.py — один Dispatcher, оба домена

**Без app.py.** Как в текущем call_bot: main.py собирает всё. Каждый домен регистрирует startup/shutdown в `setup()` своих features через `@router.startup()`.

```python
# main.py

import asyncio

import sentry_sdk
import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.fsm.strategy import FSMStrategy
from dishka import make_async_container
from dishka.integrations.aiogram import setup_dishka

from call_bot.features import auto_discover as discover_call_features
from call_bot.providers import get_all_providers as get_call_providers
from visa_bot.features import auto_discover as discover_visa_features
from visa_bot.providers import get_all_providers as get_visa_providers
from libs.config import get_settings
from libs.logging_config import setup_logging
from libs.middleware import get_global_middleware
from libs.providers import get_libs_providers

logger = structlog.get_logger(__name__)


def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers from both domains."""
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in discover_call_features():
        dp.include_router(router)
    for router in discover_visa_features():
        dp.include_router(router)
    return dp


async def main() -> None:
    """Initialize and start the bot (polling only, webhook API is separate)."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment="development" if settings.debug else "production",
            send_default_pii=False,
        )
    logger.info("bot_starting")

    # Один контейнер Dishka — providers из ТРЁХ пакетов
    container = make_async_container(
        *get_libs_providers(),     # Settings, Supabase, Bot, Redis, Manager
        *get_call_providers(),     # Contact, Batch, Import, Unitalk, Poller, etc.
        *get_visa_providers(),     # Girl, Passport, Stay, OCR, Calculator, etc.
    )
    storage = await container.get(RedisStorage)
    bot = await container.get(Bot)
    logger.info("redis_connected", url=settings.redis_url)

    dp = create_dp(storage=storage)
    dp["dishka_container"] = container
    setup_dishka(container=container, router=dp, auto_inject=True)

    if settings.debug:
        from call_bot.dev_hooks import register_dev_hooks
        register_dev_hooks(dp, storage, container, settings)

    try:
        await dp.start_polling(bot)
    finally:
        for coro, label in [
            (container.close(), "container_close"),
            (bot.session.close(), "bot_session_close"),
        ]:
            try:
                await coro
            except Exception:
                logger.exception("shutdown_error", step=label)
        logger.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
```

**Ключевые отличия от текущего main.py:** добавлены `discover_visa_features()` и `get_visa_providers()`. Всё остальное — как сейчас.

**Startup/shutdown каждого домена:** регистрируется в `setup()` feature через `@router.startup()` / `@router.shutdown()`. main.py об этом не знает.

---

## 8. Как домены не мешают друг другу

**Один Dispatcher, одна группа.** Все сообщения группы проходят через один Dispatcher. Без фильтрации visa-bot хендлеры попытаются обработать сообщения из топика call-bot и наоборот.

**Решение:** параметризованный `TopicAccessMiddleware` в libs. Один класс — оба домена подставляют свои `thread_id` при создании.

```python
# libs/middleware/topic_access.py

class TopicAccessMiddleware(BaseMiddleware):
    """Проверяет: сообщение в моём топике + менеджер с нужной ролью."""

    def __init__(
        self,
        group_id: int,
        thread_id: int,
        allowed_roles: tuple[ManagerRole, ...] = (ManagerRole.OWNER,),
    ) -> None:
        self._group_id = group_id
        self._thread_id = thread_id
        self._allowed_roles = allowed_roles

    async def __call__(self, handler, event, data):
        if chat_id != self._group_id:
            return None    # не моя группа → игнор
        if thread_id != self._thread_id:
            return None    # не мой топик → игнор
        # проверка роли менеджера
        manager = await reader.get_by_telegram_id(user_id)
        if manager is None or manager.role not in self._allowed_roles:
            return None    # нет доступа
        data["trainee"] = manager
        return await handler(event, data)
```

**Как visa_bot использует:** `topic_group_id` из shared Settings, `topic_thread_id` из `settings.visa`.

```python
# visa_bot/features/topic/__init__.py

def setup() -> Router:
    settings = get_settings()
    router = Router(name="visa_topic")
    _mw = TopicAccessMiddleware(
        group_id=settings.topic_group_id,          # ← shared
        thread_id=settings.visa.topic_thread_id,   # ← visa domain
        allowed_roles=(ManagerRole.OWNER,),
    )
    router.message.outer_middleware(_mw)
    router.callback_query.outer_middleware(_mw)
    register_all(router)
    return router
```

call_bot — аналогично, `settings.call.topic_thread_id`. Код уже существует.

**Что происходит при сообщении в группе:**

```
Менеджер пишет в топик "Визы" (thread_id=99):
  → Dispatcher → all routers
  → call_topic: TopicAccess(thread=42) → 99 != 42 → skip ✅
  → visa_topic: TopicAccess(thread=99) → 99 == 99 → handler ✅

Менеджер пишет в топик "Обзвон" (thread_id=42):
  → call_topic: TopicAccess(thread=42) → handler ✅
  → visa_topic: TopicAccess(thread=99) → skip ✅
```

**Иерархия роутеров — ОДНО дерево (один Dispatcher):**

```
Dispatcher
├── [outer] TelegramErrorMiddleware, LoggingContextMiddleware, LangMiddleware
│
├── call_topic Router                            ← call_bot (см. project-structure.md)
├── call_trainee Router                          ← call_bot (private chat)
│
└── visa_topic Router                            ← visa_bot/features/topic/
    ├── [outer] TopicAccessMiddleware(thread=99, roles=[owner])
    ├── add_girl, girl_list, girl_card, upload_stamps
    ├── manual_dates, pregnancy, calc_date, archive, clear
    └── ContentFilterMiddleware на sub-router
```

---

## 9. Dishka DI — как libs + call + visa соединяются

**Зачем:** Dishka связывает зависимости. `make_async_container` принимает список провайдеров из трёх пакетов. Один контейнер знает ВСЕ типы.

### libs — общие провайдеры

```python
# libs/providers/infra.py

class InfraProvider(Provider):

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return get_settings()

    @provide(scope=Scope.APP)
    async def supabase(self, settings: Settings) -> AsyncIterable[AsyncClient]:
        client = await acreate_client(settings.supabase_url, settings.supabase_key)
        yield client

    @provide(scope=Scope.APP)
    async def redis(self, settings: Settings) -> AsyncIterable[Redis]:
        redis = Redis.from_url(settings.redis_url)
        yield redis
        await redis.aclose()
```

```python
# libs/providers/__init__.py

def get_libs_providers() -> list[Provider]:
    return [InfraProvider(), ManagerProvider()]
```

### visa_bot — использует Settings из libs + GeminiService из libs/ocr

```python
# visa_bot/providers/ocr.py — доменный провайдер, использует generic GeminiService из libs

class VisaOcrProvider(Provider):

    @provide(scope=Scope.APP)
    def passport_ocr(self, gemini: GeminiService) -> PassportOcr:
        #                        ↑ Dishka берёт GeminiService из libs OcrProvider
        return PassportOcr(gemini)

    @provide(scope=Scope.APP)
    def stamp_ocr(self, gemini: GeminiService) -> StampOcr:
        return StampOcr(gemini)
```

```python
# libs/providers/ocr.py — generic OCR transport

class OcrProvider(Provider):

    @provide(scope=Scope.APP)
    def gemini(self, settings: Settings) -> GeminiService:
        return GeminiService(api_key=settings.visa.gemini_api_key)
        #                              ↑ вложенная модель
```

### Цепочка зависимостей (пример)

```
InfraProvider.settings() → Settings                    (libs, APP scope)
                              ↓
OcrProvider.gemini(settings) → GeminiService            (libs, APP scope)
                                   ↓
VisaOcrProvider.passport_ocr(gemini) → PassportOcr      (visa_bot, APP scope)
                                           ↓
visa-bot handler: ocr: FromDishka[PassportOcr]
```

Провайдеры не знают друг о друге — они знают только **типы**. Dishka связывает автоматически.

### Каждый пакет экспортирует свои провайдеры

```python
# visa_bot/providers/__init__.py — auto_discover, как в call_bot

def get_all_providers() -> list[Provider]:
    """Auto-discover all Provider subclasses in this package."""
    providers: list[Provider] = []
    for module_info in pkgutil.iter_modules([str(Path(__file__).parent)]):
        module = importlib.import_module(f".{module_info.name}", __package__)
        for _name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, Provider) and obj is not Provider:
                providers.append(obj())
    return providers
```

**Масштабирование:** Третий домен → `*get_xxx_providers()` в main.py. Существующие провайдеры не трогаем.

---

## 10. Откуда паттерны

### Из call-bot (скелет проекта)

1. **auto_discover** для features и providers — `pkgutil.iter_modules`
2. **Dishka DI** — providers expose protocols через `AnyOf[Concrete, Protocol]`
3. **TopicAccessMiddleware** — параметризованный: group_id + thread_id + allowed_roles (теперь в libs)
4. **MessageTracker** — track/clear через FSM data (но FSM на Redis)
5. **menu.py** — MENU_ITEMS + `build_menu_keyboard()`
6. **handlers как sub-routers** — `create_router()` + `register_all()`
7. **Templates** — статические методы, один класс на feature
8. **schedule_delete** — fire-and-forget удаление
9. **Pydantic models** — frozen, `model_validate(response.data[0])`
10. **Repository pattern** — thin Supabase wrappers, `__slots__`
11. **TelegramErrorMiddleware** — retry, swallow "not modified"
12. **LoggingContextMiddleware** — structlog contextvars

### Из koki-bot (конкретные паттерны)

1. **GeminiService** — промпт + JSON schema → `_generate_vision()`, Semaphore(5), lazy client
2. **PassportOcr / StampOcr** — пайплайн download → preprocess → GeminiService → dataclass
3. **preprocess_image** — EXIF fix + deskew + CLAHE contrast, `asyncio.to_thread`
4. **edit_or_send** — edit или send новое + обновить FSM
5. **delete_user_message** — удалить фото менеджера, игнорировать ошибки
6. **extract_image_file_id** — из document проверить mime_type
7. **Redis dedup** — `was_sent()` / `mark_sent()` с TTL 24h
8. **Scheduler как asyncio.create_task** — `while True` + `_safe_run`
9. **photo + document** → общая `_handle_xxx()` функция
10. **@dataclass(frozen=True, slots=True)** — для OCR результатов
11. **GirlContextMiddleware** — Redis кеш 60s, fail-open

---

## 11. CountryConfig — ядро бизнес-логики visa_bot

**Зачем:** Каждая страна (UA, MD, UZ) имеет свои правила. Без конфига — if/else размазаны по всему коду. С конфигом — все правила в одном месте.

**Масштабирование:** Добавить страну = добавить конфиг. Добавить правило = добавить поле. Существующие страны не трогаем.

```python
# visa_bot/country_config.py

@dataclass(frozen=True, slots=True)
class CountryConfig:
    code: Country
    name: str
    calc_type: str              # "sliding_window" | "fixed_program"
    window_days: int            # 180 (ua/md) или 0 (uz)
    quota_days: int             # 90
    has_extensions: bool        # True → кнопки ДМС, Депортация
    has_pregnancy: bool         # True → кнопка Беременность
    timezone: ZoneInfo
    exit_countries: tuple[Country, ...]

UA_CONFIG = CountryConfig(
    code=Country.UA, name="Украина",
    calc_type="sliding_window", window_days=180, quota_days=90,
    has_extensions=True, has_pregnancy=True,
    timezone=ZoneInfo("Europe/Kyiv"),
    exit_countries=(Country.MD, Country.UZ),
)

MD_CONFIG = CountryConfig(
    code=Country.MD, name="Молдова",
    calc_type="sliding_window", window_days=180, quota_days=90,
    has_extensions=False, has_pregnancy=False,
    timezone=ZoneInfo("Europe/Chisinau"),
    exit_countries=(Country.UA, Country.UZ),
)

UZ_CONFIG = CountryConfig(
    code=Country.UZ, name="Узбекистан",
    calc_type="fixed_program", window_days=0, quota_days=90,
    has_extensions=False, has_pregnancy=False,
    timezone=ZoneInfo("Asia/Tashkent"),
    exit_countries=(),
)

COUNTRY_CONFIGS: dict[Country, CountryConfig] = {
    Country.UA: UA_CONFIG,
    Country.MD: MD_CONFIG,
    Country.UZ: UZ_CONFIG,
}
```

**Как config управляет клавиатурами:**

```python
def card_keyboard(girl_id: str, config: CountryConfig) -> InlineKeyboardMarkup:
    buttons = []
    buttons.append([InlineKeyboardButton(text="📊 Расчёт", ...)])

    if config.has_extensions:
        buttons.append([InlineKeyboardButton(text="📋 Продление ДМС", ...)])

    if config.has_pregnancy:
        buttons.append([InlineKeyboardButton(text="🤰 Беременность", ...)])

    return InlineKeyboardMarkup(inline_keyboard=buttons)
```

---

## 12. Слой данных visa_bot

### Models (Pydantic frozen)

```python
# visa_bot/models/girl.py
class Girl(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    first_name: str
    last_name: str
    patronymic: str | None = None
    date_of_birth: date
    status: GirlStatus
    current_country: Country
    created_at: datetime
```

### OCR результаты (dataclass, не Pydantic — не из БД)

```python
# visa_bot/models/ocr.py

@dataclass(frozen=True, slots=True)
class PassportOcrResult:
    is_document: bool
    last_name: str | None = None
    first_name: str | None = None
    patronymic: str | None = None
    birth_date: str | None = None
    passport_number: str | None = None
    valid_until: str | None = None

@dataclass(frozen=True, slots=True)
class StampEntry:
    country: str
    date: str
    direction: str  # "entry" | "exit"

@dataclass(frozen=True, slots=True)
class StampOcrResult:
    passport_number: str | None = None
    stamps: tuple[StampEntry, ...] = ()
```

### Repository (thin Supabase wrapper)

```python
# visa_bot/repositories/girl_repo.py

class GirlRepository:
    __slots__ = ("_client",)

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def get_by_id(self, girl_id: str) -> Girl | None:
        response = (
            await self._client.schema("visa_bot")
            .table("girls").select("*").eq("id", girl_id).execute()
        )
        if not response.data:
            return None
        return Girl.model_validate(response.data[0])

    async def get_active(self) -> list[Girl]:
        response = (
            await self._client.schema("visa_bot")
            .table("girls").select("*").eq("status", GirlStatus.ACTIVE).execute()
        )
        return [Girl.model_validate(row) for row in response.data]
```

### Protocols — ISP (Interface Segregation Principle)

**Зачем:** Каждый потребитель видит только те методы, которые ему нужны. Сервис зависит от протокола, не от конкретного репо/сервиса. В тестах подставляешь мок вместо реальной реализации.

**Правило:** Один файл = один репо/сервис. Протоколы для всех репо и сервисов в `protocols.py`. Провайдер возвращает через `AnyOf` — Dishka сама резолвит конкретный класс и все его протоколы из одного экземпляра.

#### Протоколы репозиториев

```python
# visa_bot/services/protocols.py

# --- Girl ---
@runtime_checkable
class GirlReader(Protocol):
    async def get_by_id(self, girl_id: str) -> Girl | None: ...
    async def get_active(self) -> list[Girl]: ...

@runtime_checkable
class GirlWriter(Protocol):
    async def create(self, ...) -> Girl: ...
    async def update_country(self, girl_id: str, country: Country) -> None: ...
    async def archive(self, girl_id: str) -> None: ...

# --- Passport ---
@runtime_checkable
class PassportReader(Protocol):
    async def get_current(self, girl_id: str) -> Passport | None: ...
    async def get_by_girl(self, girl_id: str) -> list[Passport]: ...

@runtime_checkable
class PassportWriter(Protocol):
    async def create(self, ...) -> Passport: ...
    async def deactivate_current(self, girl_id: str) -> None: ...

# --- Stay ---
@runtime_checkable
class StayReader(Protocol):
    async def get_by_girl(self, girl_id: str) -> list[Stay]: ...
    async def get_by_country(self, girl_id: str, country: Country) -> list[Stay]: ...

@runtime_checkable
class StayWriter(Protocol):
    async def create(self, ...) -> Stay: ...
    async def update_exit_date(self, stay_id: str, exit_date: date) -> None: ...

# --- Extension ---
@runtime_checkable
class ExtensionReader(Protocol):
    async def get_by_girl(self, girl_id: str) -> list[Extension]: ...

@runtime_checkable
class ExtensionWriter(Protocol):
    async def create(self, ...) -> Extension: ...

# --- Program ---
@runtime_checkable
class ProgramReader(Protocol):
    async def get_current(self, girl_id: str) -> Program | None: ...
    async def get_by_girl(self, girl_id: str) -> list[Program]: ...

@runtime_checkable
class ProgramWriter(Protocol):
    async def create(self, ...) -> Program: ...
    async def update_pregnancy(self, program_id: str, days: int, input_date: date) -> None: ...
```

#### Протоколы сервисов

```python
# visa_bot/services/protocols.py (продолжение)

# --- OCR (Gemini ↔ Textract — заменяемые) ---
@runtime_checkable
class PassportRecognizer(Protocol):
    async def process_passport(self, image_bytes: bytes) -> PassportOcrResult: ...

@runtime_checkable
class StampRecognizer(Protocol):
    async def process_stamps(self, image_bytes: bytes) -> StampOcrResult: ...

# --- Сервисы (ISP — потребитель видит только нужные методы) ---
@runtime_checkable
class VisaCalculator(Protocol):
    def calculate(self, config: CountryConfig, stays: list[Stay], extensions: list[Extension], pregnancy_days: int | None, control_date: date) -> CalcResult: ...

@runtime_checkable
class CardRenderer(Protocol):
    async def build_card(self, girl_id: str, control_date: date | None) -> str: ...

@runtime_checkable
class AlertSender(Protocol):
    async def check_and_send(self) -> None: ...
```

#### Провайдеры — AnyOf для протоколов

**Паттерн:** Один `@provide` метод возвращает `AnyOf[Concrete, Protocol1, Protocol2]`. Dishka резолвит все типы из одного экземпляра.

```python
# visa_bot/providers/girl.py
class GirlProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, client: AsyncClient) -> AnyOf[GirlRepository, GirlReader, GirlWriter]:
        return GirlRepository(client)

# visa_bot/providers/stay.py
class StayProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, client: AsyncClient) -> AnyOf[StayRepository, StayReader, StayWriter]:
        return StayRepository(client)

# visa_bot/providers/passport.py
class PassportProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, client: AsyncClient) -> AnyOf[PassportRepository, PassportReader, PassportWriter]:
        return PassportRepository(client)

# visa_bot/providers/extension.py
class ExtensionProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, client: AsyncClient) -> AnyOf[ExtensionRepository, ExtensionReader, ExtensionWriter]:
        return ExtensionRepository(client)

# visa_bot/providers/program.py
class ProgramProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def repo(self, client: AsyncClient) -> AnyOf[ProgramRepository, ProgramReader, ProgramWriter]:
        return ProgramRepository(client)

# visa_bot/providers/ocr.py
class OcrProvider(Provider):
    @provide(scope=Scope.APP)
    def gemini(self, settings: Settings) -> AnyOf[GeminiService, PassportRecognizer, StampRecognizer]:
        return GeminiService(api_key=settings.visa.gemini_api_key)

    @provide(scope=Scope.REQUEST)
    # OCRService убран — хендлеры используют PassportOcr / StampOcr напрямую

# visa_bot/providers/calc.py
class CalcProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def calculator(self) -> AnyOf[VisaCalculator, VisaCalculator]:
        return VisaCalculator()

    @provide(scope=Scope.REQUEST)
    def card_builder(self, calc: VisaCalculator, girls: GirlReader, stays: StayReader, passports: PassportReader, extensions: ExtensionReader, programs: ProgramReader) -> AnyOf[CardBuilder, CardRenderer]:
        return CardBuilder(calc, girls, stays, passports, extensions, programs)

    @provide(scope=Scope.REQUEST)
    def alert_service(self, girls: GirlReader, stays: StayReader, bot: Bot, redis: Redis) -> AnyOf[AlertService, AlertSender]:
        return AlertService(girls, stays, bot, redis)
```

#### Потребители получают только нужные протоколы

```python
# visa_calculator — только читает stays и extensions
class VisaCalculator:
    def calculate(self, config, stays: list[Stay], extensions: list[Extension], ...) -> CalcResult: ...

# card_builder — читает всё, считает через VisaCalculator
class CardBuilder:
    def __init__(self, calc: VisaCalculator, girls: GirlReader, stays: StayReader,
                 passports: PassportReader, extensions: ExtensionReader, programs: ProgramReader) -> None: ...

# хендлер manual_dates — только пишет stay
async def on_date_entered(stays: FromDishka[StayWriter]) -> None: ...

# хендлер girl_card — только рендерит карточку
async def on_girl_selected(card: FromDishka[CardRenderer]) -> None: ...

# хендлер upload_stamps — пишет stay + читает/пишет passport
async def on_stamp_photo(ocr: FromDishka[StampOcr], stays: FromDishka[StayWriter],
                         passports_r: FromDishka[PassportReader], passports_w: FromDishka[PassportWriter]) -> None: ...
```

#### Сводная таблица протоколов

```
Протокол            Реализация          Потребители                              Scope
──────────────────────────────────────────────────────────────────────────────────────────
GirlReader          GirlRepository      card_builder, alert_service              REQUEST
GirlWriter          GirlRepository      add_girl, upload_stamps, archive         REQUEST
PassportReader      PassportRepository  card_builder, upload_stamps              REQUEST
PassportWriter      PassportRepository  add_girl, upload_stamps                  REQUEST
StayReader          StayRepository      visa_calculator, card_builder            REQUEST
StayWriter          StayRepository      upload_stamps, manual_dates              REQUEST
ExtensionReader     ExtensionRepository visa_calculator, card_builder            REQUEST
ExtensionWriter     ExtensionRepository хендлер продления                        REQUEST
ProgramReader       ProgramRepository   card_builder                             REQUEST
ProgramWriter       ProgramRepository   pregnancy, archive                       REQUEST
PassportRecognizer   PassportOcr         add_girl handler                         APP
StampRecognizer      StampOcr            upload_stamps handler                    APP
VisaCalculator            VisaCalculator      card_builder, calc_date                  REQUEST
CardRenderer        CardBuilder         girl_card, upload_stamps, manual_dates   REQUEST
AlertSender         AlertService        scheduler (worker)                       REQUEST
```

---

## 13. Сервисы visa_bot

### VisaCalculator

```python
# visa_bot/services/visa_calculator.py

class VisaCalculator:
    def calculate(self, config: CountryConfig, stays, extensions, pregnancy_days, control_date) -> CalcResult:
        match config.calc_type:
            case "sliding_window":
                return self._sliding_window(config, stays, extensions, pregnancy_days, control_date)
            case "fixed_program":
                return self._fixed_program(config, stays, control_date)
```

### OCR pipeline (GeminiService → PassportOcr / StampOcr)

**Зачем три уровня:** AI движок (Gemini/Textract) → пайплайн (скачать/обработать/вызвать) → хендлер. Заменить AI = одна строка в провайдере.

```python
# visa_bot/services/gemini_service.py

class GeminiService:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._client: genai.Client | None = None  # lazy init
        self._semaphore = asyncio.Semaphore(5)

    async def process_passport(self, image_bytes: bytes) -> PassportOcrResult:
        data = await self._generate_vision(image_bytes, _PASSPORT_PROMPT, _PASSPORT_SCHEMA)
        return PassportOcrResult(**data)

    async def _generate_vision(self, image_bytes, prompt, schema) -> dict:
        async with self._semaphore:
            response = await self._get_client().aio.models.generate_content(...)
            return json.loads(response.text)
```

```python
# visa_bot/services/passport_ocr.py

class PassportOcr:
    """Пайплайн: скачать из Telegram → resize → GeminiService → PassportOcrResult."""

    __slots__ = ("_gemini", "_bot")

    def __init__(self, gemini: GeminiService, bot: Bot) -> None:
        self._gemini = gemini
        self._bot = bot

    async def recognize(self, file_id: str) -> PassportOcrResult:
        image_bytes = await self._download(file_id)
        data = await self._gemini.process_vision(image_bytes, _PASSPORT_PROMPT, _PASSPORT_SCHEMA)
        return PassportOcrResult(**data)
```

```python
# visa_bot/services/stamp_ocr.py — аналогично, свой промпт и StampOcrResult
```

---

## 14. Middleware chain

### Структура папок — по месту установки

```
libs/middleware/
├ __init__.py                    ← get_global_middleware() → [Error, Logging, Lang]
│
├ dispatcher/                    ← dp.update.outer_middleware — ВСЕ updates
│  ├ error_handler.py            ← TelegramErrorMiddleware — logger.exception, Sentry captures
│  ├ logging_context.py          ← LoggingContextMiddleware (structlog contextvars)
│  └ lang.py                     ← LangMiddleware(supported, default) — per-user language ContextVar
│
├ feature/                       ← router.middleware — после фильтров роутера
│  ├ topic_access.py             ← TopicAccessMiddleware (outer на router)
│  └ manager_access.py           ← ManagerAccessMiddleware (inner, после F.chat.type)
│
└ dialog/                        ← dialog.message.outer_middleware — на sub-router
   └ content_filter.py           ← ContentFilterMiddleware(rules) — блокирует мусор
```

### dispatcher/ — глобальные (ставятся в main.py create_dp)

```python
# libs/middleware/__init__.py

def get_global_middleware() -> list[BaseMiddleware]:
    return [
        TelegramErrorMiddleware(),       # logger.exception → Sentry captures
        LoggingContextMiddleware(),      # structlog contextvars
        LangMiddleware(supported=frozenset({"uz"}), default="ru"),
    ]
```

### feature/topic_access.py — outer на router фичи topic

Параметризованный. Стоит как outer потому что сам проверяет group_id + thread_id (нет отдельного фильтра).

```python
# libs/middleware/feature/topic_access.py

class TopicAccessMiddleware(BaseMiddleware):
    def __init__(self, group_id: int, thread_id: int, allowed_roles: tuple[ManagerRole, ...]) -> None:
        self._group_id = group_id
        self._thread_id = thread_id
        self._allowed_roles = allowed_roles
    # ...см. секцию 8 — полный код
```

### feature/manager_access.py — inner на router фичи trainee/operator

Параметризованный. Стоит как **inner** — ПОСЛЕ фильтра `F.chat.type == ChatType.PRIVATE`. Фильтр отсекает групповые бесплатно, middleware ходит в DB только для private.

```python
# libs/middleware/feature/manager_access.py

class ManagerAccessMiddleware(BaseMiddleware):
    """Private chat access guard. One-time denial reply (TTLCache 24h)."""

    def __init__(
        self,
        no_access_text: str,
        deactivated_text: str,
        allowed_roles: tuple[ManagerRole, ...] | None = None,  # None = любой active
    ) -> None:
        self._no_access_text = no_access_text
        self._deactivated_text = deactivated_text
        self._allowed_roles = allowed_roles
        self._denied: TTLCache[int, None] = TTLCache(maxsize=10_000, ttl=86400)

    async def __call__(self, handler, event, data):
        # Фильтр ChatType.PRIVATE уже отработал — сюда только private
        ...
        manager = await reader.get_by_telegram_id(user.id)
        if manager is None:
            # ответить один раз, потом молчать (TTLCache 24h)
            return None
        if not manager.is_active:
            return None
        if self._allowed_roles and manager.role not in self._allowed_roles:
            return None
        data["trainee"] = manager
        return await handler(event, data)
```

### dialog/content_filter.py — outer на sub-router dialog

Параметризованный текст. Стоит как **outer** на sub-router. Его задача: перехватить ВСЕ сообщения, дошедшие до dialog. Диалог работает через callback_query (кнопки), не через message. Любое текстовое сообщение = мусор. Если сделать inner — диалог не найдёт matching handler для мусора, inner не вызовется.

```python
# libs/middleware/dialog/content_filter.py

class ContentFilterMiddleware(BaseMiddleware):
    """Block all messages reaching dialog, reply + auto-delete both."""

    def __init__(self, reply_text: str, delay: float = 3.0) -> None:
        self._reply_text = reply_text
        self._delay = delay

    async def __call__(self, handler, event, data):
        if not isinstance(event, Message):
            return await handler(event, data)
        reply = await event.answer(self._reply_text)
        schedule_delete(event.bot, event.chat.id, [event.message_id, reply.message_id], delay=self._delay)
        return None
```

### GirlContextMiddleware (visa_bot) — НЕ в libs

Живёт в `visa_bot/middleware/girl_context.py`. Не переносим — у каждого бота свой тип, свой ключ FSM, свой репозиторий.

```python
# visa_bot/middleware/girl_context.py — ставится в visa_bot/app.py на Dispatcher

class GirlContextMiddleware(BaseMiddleware):
    """Enricher: загружает girl из FSM → data["girl"]. Fail-open."""
    async def __call__(self, handler, event, data):
        try:
            await self._load_context(data)
        except Exception:
            pass  # fail-open
        return await handler(event, data)
```

### Как каждый бот подключает middleware из libs

```python
# call_bot/features/topic/__init__.py
from libs.middleware.feature.topic_access import TopicAccessMiddleware

def setup() -> Router:
    settings = get_settings()
    router = Router(name="call_topic")
    router.message.outer_middleware(TopicAccessMiddleware(
        group_id=settings.call.topic_group_id,
        thread_id=settings.call.topic_thread_id,
        allowed_roles=(ManagerRole.OWNER,),
    ))
    router.callback_query.outer_middleware(TopicAccessMiddleware(...))
    register_all(router)
    return router
```

```python
# call_bot/features/trainee/__init__.py
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.middleware.dialog.content_filter import ContentFilterMiddleware

def setup() -> Router:
    router = Router(name="call_trainee")
    router.message.filter(F.chat.type == ChatType.PRIVATE)        # 1. фильтр (бесплатно)
    router.message.middleware(ManagerAccessMiddleware(             # 2. inner (DB, только private)
        no_access_text=TraineeTemplates.no_access(),
        deactivated_text=TraineeTemplates.deactivated(),
        allowed_roles=(ManagerRole.OWNER, ManagerRole.TRAINEE),
    ))
    router.callback_query.middleware(ManagerAccessMiddleware(...))

    register_all(router)                                          # 3. /start — ДО dialog

    dialog = create_dialog()                                      # 4. dialog sub-router
    dialog.message.outer_middleware(ContentFilterMiddleware(       # 5. мусор → delete
        reply_text=TraineeTemplates.text_only(),
    ))
    router.include_router(dialog)
    return router
```

### Порядок выполнения — outer vs filter vs inner

```
outer middleware → фильтры → inner middleware → handler
```

### Сводная таблица

```
Файл                              Где ставится                          Тип      Кто ставит
─────────────────────────────────────────────────────────────────────────────────────────────
dispatcher/error_handler.py       dp.update.outer_middleware             outer    app.py
dispatcher/logging_context.py     dp.update.outer_middleware             outer    app.py
feature/topic_access.py           router.message.outer_middleware        outer    features/topic/__init__.py
feature/manager_access.py         router.message.middleware              inner    features/trainee/__init__.py
dialog/content_filter.py          dialog.message.outer_middleware        outer    features/trainee/__init__.py
visa_bot/middleware/girl_context   dp.update.outer_middleware             outer    visa_bot/app.py
```

---

## 15. Утилиты visa_bot

```python
# visa_bot/utils/message.py

async def delete_user_message(message: Message) -> None:
    """Удалить фото менеджера после обработки. Игнорирует ошибки."""
    try:
        await message.delete()
    except TelegramBadRequest:
        pass

async def edit_or_send(message, state, bot_message_id, text, reply_markup=None) -> None:
    """Edit существующее → если не получилось → send новое + обновить FSM."""
    if bot_message_id is not None:
        try:
            await message.bot.edit_message_text(...)
            return
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                return
    sent = await message.answer(text=text, reply_markup=reply_markup)
    await state.update_data(bot_message_id=sent.message_id)

async def extract_image_file_id(message, state, error_text) -> str | None:
    """Из document проверить mime_type, вернуть file_id или None."""
    mime = message.document.mime_type or ""
    if not mime.startswith("image/"):
        await delete_user_message(message)
        await edit_or_send(message, state, ..., text=error_text)
        return None
    return message.document.file_id
```

---

## 16. Feature: topic (visa_bot)

### Паттерн: photo + document → общая _handle

```python
# visa_bot/features/topic/handlers/upload_stamps.py

@router.message(TopicSG.waiting_stamp_photo, F.photo)
async def on_stamp_photo(message, state, ocr: FromDishka[StampOcr]):
    await _handle_stamps(message, state, message.photo[-1].file_id, ocr)

@router.message(TopicSG.waiting_stamp_photo, F.document)
async def on_stamp_document(message, state, ocr: FromDishka[StampOcr]):
    file_id = await extract_image_file_id(message, state, TopicTemplates.photo_only())
    if not file_id:
        return
    await _handle_stamps(message, state, file_id, ocr)

async def _handle_stamps(message, state, file_id, ocr):
    """Общая логика. Не знает откуда file_id — из photo или document."""
    ...
```

### MessageTracker

```python
# libs/common/message_tracker.py

class MessageTracker:
    __slots__ = ("_state",)
    _KEY = "tracked_msg_ids"

    async def track(self, message_id: int) -> None:
        data = await self._state.get_data()
        ids: list[int] = data.get(self._KEY, [])
        ids.append(message_id)
        await self._state.update_data(tracked_msg_ids=ids)

    async def clear_all(self, bot, chat_id) -> int:
        """Удалить все tracked сообщения. Для кнопки 'Очистить'."""
        data = await self._state.get_data()
        ids: list[int] = data.get(self._KEY, [])
        if not ids:
            return 0
        try:
            await bot.delete_messages(chat_id, ids)
        except Exception:
            pass
        await self._state.update_data(tracked_msg_ids=[])
        return len(ids)
```

---

## 17. Нет отдельной фичи operator

visa_bot работает ТОЛЬКО через топик. Нет private chat фичи. Все операции (добавление девушки, список, карточка, загрузка штампов, расчёт дат, алерты) — через кнопки и FSM в топике visa_bot.

Алерты (daily digest) отправляются scheduler-ом в тот же топик.

---

## 18. Workers (visa_bot)

**Зачем asyncio.create_task:** Проще чем TaskIQ. Для одной крон-задачи не нужен отдельный worker.

```python
# visa_bot/workers/scheduler.py

async def start_scheduler(bot, redis):
    while True:
        try:
            await _safe_run("daily_digest", daily_digest(bot, redis))
        except Exception:
            log.exception("scheduler_tick_failed")
        await asyncio.sleep(300)  # 5 минут

# visa_bot/workers/dedup.py

async def was_sent(redis, key: str) -> bool:
    return await redis.exists(f"sent:{key}:{date.today()}")

async def mark_sent(redis, key: str) -> None:
    await redis.setex(f"sent:{key}:{date.today()}", 86400, "1")
```

---

## 19. Тесты

```bash
pytest                       # все
pytest tests/call_bot        # только call-bot
pytest tests/visa_bot        # только visa-bot
pytest tests/libs            # только libs
```

```python
# tests/conftest.py — общие fixtures

@pytest.fixture
def settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()

@pytest_asyncio.fixture
async def supabase(settings) -> AsyncClient:
    return await acreate_client(settings.supabase_url, settings.supabase_key)

async def create_test_manager(supabase, **kwargs) -> Manager:
    """Manager — общий, используется обоими ботами."""
    ...
```

```python
# tests/visa_bot/conftest.py

async def create_test_girl(supabase, **kwargs) -> Girl:
    """Girl — только visa-bot."""
    ...

@pytest_asyncio.fixture
async def cleanup_visa_db(supabase):
    await supabase.schema("visa_bot").table("girls").delete().neq("id", 0).execute()
    yield
    await supabase.schema("visa_bot").table("girls").delete().neq("id", 0).execute()
```

```python
# tests/call_bot/conftest.py

async def create_test_contact(supabase, **kwargs) -> Contact:
    """Contact — только call-bot."""
    ...
```

---

## 20. FSM data — что хранится в Redis

```python
{
    "tracked_msg_ids": [123, 456, 789],
    "current_girl_id": "uuid-...",
    "current_page": 0,
    "bot_message_id": 789,
    "manual_date_country": "ua",
    "manual_date_direction": "exit",
    "calc_country": "md",
}
```

---

## 21. База данных

### Схема (три источника)

```
public schema (libs)     — managers (общая таблица для обоих ботов)
call_bot schema          — contacts (домен обзвона)
visa_bot schema          — girls, passports, stays, extensions, programs (домен виз)
```

### Таблица managers (public schema — общая)

```
managers (public schema — shared между ботами)
├ id: bigint PK
├ telegram_id: bigint UNIQUE
├ name: text
├ real_name: text (nullable)
├ role: enum (owner / trainee / operator)
├ is_active: boolean
├ chat_id: bigint (nullable)     ← для алертов в личку
├ created_at: timestamptz
```

### SQL миграции visa_bot

```sql
-- db/migrations/visa_bot/001_initial.sql

BEGIN;

CREATE SCHEMA IF NOT EXISTS visa_bot;
GRANT USAGE ON SCHEMA visa_bot TO postgres, anon, authenticated, service_role;

CREATE TABLE IF NOT EXISTS visa_bot.girls (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    first_name      text NOT NULL,
    last_name       text NOT NULL,
    patronymic      text,
    date_of_birth   date NOT NULL,
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    current_country text NOT NULL DEFAULT 'uz' CHECK (current_country IN ('ua', 'md', 'uz')),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS visa_bot.passports (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_number text NOT NULL,
    full_name       text NOT NULL,
    valid_until     date NOT NULL,
    is_current      boolean NOT NULL DEFAULT true,
    file_id         text,           -- telegram file_id фото паспорта (nullable — ручной ввод)
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_passports_girl_id ON visa_bot.passports(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.stays (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id     uuid NOT NULL REFERENCES visa_bot.passports(id),
    country         text NOT NULL CHECK (country IN ('ua', 'md', 'uz')),
    entry_date      date NOT NULL,
    exit_date       date,
    source          text NOT NULL DEFAULT 'manual' CHECK (source IN ('photo', 'manual')),
    file_id         text,           -- telegram file_id фото штампа (nullable — ручной ввод)
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_stays_girl_id ON visa_bot.stays(girl_id);
CREATE INDEX idx_stays_country_dates ON visa_bot.stays(girl_id, country, entry_date);

CREATE TABLE IF NOT EXISTS visa_bot.extensions (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id     uuid NOT NULL REFERENCES visa_bot.passports(id),
    country         text NOT NULL CHECK (country IN ('ua', 'md')),
    type            text NOT NULL CHECK (type IN ('dms_extension', 'deportation')),
    end_date        date NOT NULL,
    days_granted    integer NOT NULL,
    file_id         text,           -- telegram file_id фото документа (nullable)
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_extensions_girl_id ON visa_bot.extensions(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.programs (
    id                   uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id              uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id          uuid NOT NULL REFERENCES visa_bot.passports(id),
    program_number       integer NOT NULL DEFAULT 1,
    pregnancy_days       integer,
    pregnancy_input_date date,
    finished_at          date,
    created_at           timestamptz NOT NULL DEFAULT now()
    -- БЕЗ file_id — беременность вводится вручную (количество дней)
);
CREATE INDEX idx_programs_girl_id ON visa_bot.programs(girl_id);

GRANT ALL ON ALL TABLES IN SCHEMA visa_bot TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA visa_bot TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA visa_bot GRANT ALL ON TABLES TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA visa_bot GRANT ALL ON SEQUENCES TO anon, authenticated, service_role;

COMMIT;
```

```sql
-- db/migrations/visa_bot/002_managers_chat_id.sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS chat_id bigint;
```

### file_id — что где хранится

```
passports.file_id   — 1 фото на паспорт. У девушки N паспортов → N фото
stays.file_id       — 1 фото на въезд/выезд. Может совпадать если два штампа на одном скане
extensions.file_id  — 1 фото на продление ДМС или выдворение
programs            — БЕЗ file_id (ручной ввод дней беременности)
```

**Зачем file_id в самих таблицах а не в отдельной таблице:** нет лишнего JOIN, нет неоднозначного linked_id, `passport.file_id` — сразу ясно это фото ЭТОГО паспорта. Nullable потому что ручной ввод дат = без фото.

**Как поднять файл потом:**

```python
passport = await passport_repo.get_current(girl_id)
if passport.file_id:
    await bot.send_document(chat_id, document=passport.file_id)
```

### Если БД уже создана без file_id — миграция

```sql
-- db/migrations/visa_bot/003_add_file_ids.sql
ALTER TABLE visa_bot.passports ADD COLUMN IF NOT EXISTS file_id text;
ALTER TABLE visa_bot.stays ADD COLUMN IF NOT EXISTS file_id text;
ALTER TABLE visa_bot.extensions ADD COLUMN IF NOT EXISTS file_id text;
```

---

## 22. Миграция call_bot → монорепо

### Порядок шагов

1. Создать `libs/` — перенести 10 файлов из call_bot (config, middleware, manager, schedule_delete)
2. Добавить `libs/middleware/topic_access.py` — параметризованный TopicAccessMiddleware
3. Обновить импорты в call_bot (find-replace)
4. Переименовать config: убрать `bot_token` из shared → `call.bot_token`, `owner_group_id` → `call.topic_group_id`
5. Убрать `infra.py`, `manager.py`, `topic_access.py` из `call_bot/` — они теперь в libs
6. Создать `call_bot/app.py` — вынести create_dispatcher + on_startup из main.py
7. Запустить тесты call_bot — всё должно пройти
8. Создать `visa_bot/` с новым кодом + `visa_bot/app.py`
9. Обновить `main.py` — два Bot, два Dispatcher, asyncio.gather
10. Создать второй бот в BotFather → получить VISA__BOT_TOKEN
11. Перенести тесты в `tests/call_bot/` и `tests/libs/`

### Массовая замена импортов

```python
# Было:
from call_bot.config import Settings, get_settings
from call_bot.middleware import get_global_middleware
from call_bot.models.manager import Manager
from call_bot.common.schedule_delete import schedule_delete

# Стало:
from libs.config import Settings, get_settings
from libs.middleware import get_global_middleware
from libs.models.manager import Manager
from libs.common.schedule_delete import schedule_delete
```

### Замена config полей

```python
# Было:
settings.bot_token                    → settings.call.bot_token (или settings.visa.bot_token)
settings.owner_group_id               → settings.call.topic_group_id
settings.owner_thread_id              → settings.call.topic_thread_id
```

---

## 23. Масштабирование

### Добавить третий бот (например crm_bot)

1. Создать пакет `crm_bot/` (models, repositories, services, providers, features, app.py)
2. В `libs/config.py` добавить `CrmBotConfig` + поле `crm: CrmBotConfig`
3. В `.env` добавить `CRM__BOT_TOKEN=...`, `CRM__TOPIC_GROUP_ID=...`, `CRM__TOPIC_THREAD_ID=...`
4. В `main.py`:
   ```python
   import crm_bot.app as crm_app
   crm_dp = crm_app.create_dispatcher()
   setup_dishka(container=container, router=crm_dp, auto_inject=True)
   crm_bot = Bot(token=settings.crm.bot_token, ...)
   await asyncio.gather(
       call_dp.start_polling(call_bot),
       visa_dp.start_polling(visa_bot),
       crm_dp.start_polling(crm_bot),
   )
   ```
5. Существующие боты — **ноль правок**

### Добавить страну в visa_bot

1. `GE_CONFIG` в `country_config.py`, добавить в `COUNTRY_CONFIGS`
2. Клавиатуры автоматически подстроятся (читают `config.has_extensions`, `config.exit_countries`)
3. Существующие конфиги — **ноль правок**

### Вынести бот в отдельный процесс

Если нагрузка вырастет — каждый бот уже имеет свой Bot + Dispatcher + app.py. Просто запусти отдельно:
1. `main_call.py` — только call_app + call_providers
2. `main_visa.py` — только visa_app + visa_providers
3. Общий libs импортируется обоими
4. Два процесса, два деплоя

Но пока один процесс + asyncio.gather хватит.
