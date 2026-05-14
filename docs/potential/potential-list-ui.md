> **Updated by Phase S19b (2026-05-08)** — relative days in ↳ lines, coke N/21 counter, «short» text descriptions, filter pagination with list keyboard.
> **Updated by Phase S19a (2026-05-08)** — bold header + progress counter, bold names, abbreviated months in ↳ lines, NEW-first priority, updated popup texts.
> **Updated by Phase S18a (2026-05-06)** — priority/sort/exclusivity rewrite + two-line layout + pagination.
> **Updated by Phase S18b (2026-05-06)** — filter menu overhaul + search feature.
>
> **S18b changes summary:**
> - **6 icon-only filters:** `[🆕]` `[🌙💊]` `[🥼🤒🧪]` `[🔖]` `[💉🎉]` `[💤]` — no text labels, no counts on buttons.
> - **Overlay filter menu:** opening filter only swaps keyboard (text stays). Picking a filter re-renders list with filter keyboard visible.
> - **Search feature:** `[🔍 Поиск]` button, text input by name (ILIKE), max 20 chars, message deletion, mutual exclusion with filter.
> - **Refresh resets all:** `[🔄 Обновить]` clears filter + search + page, popup with time `HH:MM`.
> - **Filter persistence:** 6 new values (`new`, `track_a`..`track_d`, `idle`). Old values auto-migrated.
> - **Search persistence:** `search_query` in Redis session, cleared on `/start`.
> - **Default view:** no filter on first render (was `📌 На сегодня`).
>
> **S18a changes summary:**
> - **10-group hierarchy:** NEW → FINAL → DIF → WAITING_DONOR_VERDICT → ANALYSES → TREATMENT → WAITING_PERIOD → COKE → OTHER → IDLE (S19a: NEW moved to first).
> - **Two-line `↳` layout:** `N. Full Name` on line 1, `   ↳ icon date` per active track on line 2+. Full names (no abbreviation).
> - **Absolute dates + relative suffix (S19b):** `DD месяц через N дн.` for active tracks. Idle tracks = date only. Coke = `N/21` counter.
> - **5 per page** (was 10). One row of up to 5 number buttons.
> - **Track C exclusivity in list:** when Track C active, A/B/D hidden in list (visible on card).
> - **D + A coke parallel** allowed (DIF rescheduled + coke active). Flight phase hides coke.
> - **Idle format:** `💤 {✅/❌} {domain_icon} {date}` — status + domain icon + absolute date.
> - **Icons:** 🔖 for Track C (not 💭), 🥼🥼 for 2nd doctor, 💉 for DIF, 🎉 for Final.
> - **Page counter:** `N/M` (dropped `стр.` / `sah.` prefix).
> - **Refresh button:** `🔄 Обновить` / `🔄 Yangilash`.
> - **Group assignment:** contact belongs to the highest-hierarchy group among its visible tracks. Within-contact track ordering: determining track first, rest in A→B→C→D order.

---

# Список потенциальных — UI trainee (Phase S11)

> Как trainee видит список кандидаток в табе `💎 Потенциальные` (до того как открыть конкретную карточку).
> Ожидаемый объём у одной trainee: 30–40 активных, редко до 100. Pagination через edit одного `main_msg_id` (S5b).

Общие правила размещения UI (главное сообщение в private DM, inline-tab anchor сверху, язык интерфейса) — см. `architecture.md`. Карточка конкретной девушки — см. `main-card.md`. История событий — см. `history.md`.

---

## Контекст

**Trainee = одна роль.** Та же trainee которая делала обзвон (и поставила disposition `wants_program` / `thinking` / `manually_added`) автоматически получает девушку в свою воронку Потенциальные. `contact.assigned_to` ставится на её `telegram_id` при сохранении disposition + событие `added_to_pipeline` пишется в `candidate_events`.

**Архитектура UI после S5b/S5c:**
- В DM один **inline-tab anchor** сверху: `[Обзвон]   [· 💎 Потенциальные ·]`
- Под ним **одно main-сообщение** (`RedisTraineeSession.main_msg_id`) которое edit'ится при смене страницы, фильтра, открытии карточки и т.д.
- Видны только девушки где `contact.assigned_to = telegram_id trainee`
- `IN_PROGRAM` контакты в списке не показываются (см. `architecture.md §17`)

---

## 1. Главный экран — список

### Пример (28 контактов в работе, S19a)

```
<b>🗓 пн, 27 апреля</b>  <b>5/28</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈

1. <b>Дилнора</b> 🆕
2. <b>Зарема</b> 🆕
3. <b>Айша</b> 🆕
4. <b>Шахноза Х.</b>
   ↳ 🌙 12 мая
5. <b>Гульнара К.</b>
   ↳ 🌙 8 мая

[1][2][3][4][5]
[⏮][◀] 1/6 [🧪 ▶][⏭]
[🎯 Фильтр] [🔄 Обновить]
[🔍 Поиск]
```

### 1.1. Шапка (S19a)

**Без активного фильтра:**
```
<b>🗓 пн, 27 апреля</b>  <b>5/28</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

**С активным фильтром (12 совпадений):**
```
<b>🗓 пн, 27 апреля</b>  <b>5/12</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

**Правила:**
- Дата + день недели (bold) + progress counter `shown/total` (bold).
- Формула: `shown = min(page × 5, total)`, `total` = count after filter/search.
- Без label фильтра в шапке — trainee видит зелёную кнопку фильтра.
- Separator `┈` × 20 под заголовком.

**Билингвально:**
- RU: `<b>🗓 пн, 27 апреля</b>  <b>5/28</b>`
- UZ: `<b>🗓 dush, 27 aprel</b>  <b>5/28</b>`

День недели: `пн / вт / ср / чт / пт / сб / вс` (RU), `dush / sesh / chor / pay / juma / shan / yak` (UZ).

### 1.2. Формат строки (S19a, S19b)

**Одна строка (🆕):** `{номер}. <b>{Имя}</b> 🆕`
**Многострочная:** `{номер}. <b>{Имя}</b>` + `↳` track lines ниже.

- Имя жирным через HTML `<b>` (parse_mode="HTML"), HTML-escape пользовательского ввода.
- Без имени: `<b>без имени</b>` / `<b>ismsiz</b>`.
- Track lines с отступом `   ↳ {состояние}` (3 пробела).
- `«short»` continuation lines с отступом 6 пробелов (без `↳`).

**Активные ↳ строки — relative suffix (S19b §4):**
- Будущее: `↳ 🌙 12 мая через 5 дн.` / `↳ 🌙 12 may 5 k. keyin`
- Сегодня: `↳ 🌙 сегодня` / `↳ 🌙 bugun`
- Просрочено: `↳ 🌙 5 мая ⚠️ 2 дн. назад` / `↳ 🌙 5 may ⚠️ 2 k. oldin`
Аббревиатуры: `дн.` (RU), `k.` (UZ). Без склонения.

**Коки N/21 (S19b §8):**
- Активный курс: `↳ 💊 22 мая 5/21`
- Завершённый: `↳ 💊 22 мая 21/21`
- Просроченный: `↳ 💊 22 мая 21/21 ⚠️ 4 дн. назад`

**Idle строки** показывают только дату (без relative suffix): `↳ 💤 ❌ 🌙 12 апр.`

**«short» текст (S19b §12)** — continuation line под `↳` с 6-пробельным отступом:
```
4. Нигора Каримова
   ↳ 🤒 12 мая через 5 дн.
      «антибиотики»
   ↳ 💊 22 мая 5/21
```
Tracks с «short»: лечение (short_ru), вердикт донора (donor_short_ru), другое (description_ru), ДИФ/рейс (dif_short_ru/flight_short_ru), idle ❌ (short от закрытого трека), **Track A месячные/коки (closed_reason_ru)**.
Tracks без «short»: 🧪 анализы, 🆕 новые, 💤 ✅ успешно закрытые.
Track A coke idle entries also show counter: `💤 ❌ 💊 20 мая 7/21` (counter = `coke_total_days / (21 × (1 + extension_count))`).

### 1.3. Сокращение имён

| В БД | В списке |
|---|---|
| `Дилнора` (одно слово) | `Дилнора` |
| `Гульнара Каримова` | `Гульнара К.` |
| `Камила Исраилова Болатовна` | `Камила И. Б.` |
| `Yulduz Ahmedova` | `Yulduz A.` |

**Правило:**
- Одно слово → целиком
- Два+ слов → первое полностью, остальные одной буквой с точкой

В **открытой карточке** имя полное (точность важнее, места хватает) — см. `main-card.md`.

### 1.4. Сокращения месяцев в ↳ строках (S19a)

**Только в `↳` строках списка.** Шапка списка и карточка используют полные названия.

| RU | янв. | фев. | мар. | апр. | мая | июн. | июл. | авг. | сен. | окт. | ноя. | дек. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UZ | yan. | fev. | mar. | apr. | may | iyn. | iyl. | avg. | sen. | okt. | noy. | dek. |

`мая` / `may` — без точки (уже короткое). Год добавляется только если отличается от текущего.

### 1.5. Состояние строки — все возможные тексты

**Иконки `⚠️` НЕТ нигде.** Слова «задержка», «не пришла», «закончилось», «срок прошёл» сами несут смысл просрочки.

#### 🆕 НОВЫЕ
| Состояние | Текст |
|---|---|
| Только добавлена в pipeline, событий нет | `🆕 новая` |

#### 🌙 ЖДУТ МЕСЯЧНЫЕ (Track A — period part, состояние `WAITING_PERIOD`)
| Условие | RU |
|---|---|
| `overdue_days > 0` | `🌙 задержка N дней` |
| `expected_date == today` | `🌙 М сегодня` |
| `days_until == 1` | `🌙 М завтра` |
| `days_until > 1` | `🌙 М через N дней` |

#### 💊 КОКИ (Track A — coke part, состояние `COKE_ACTIVE`)
| Условие | RU |
|---|---|
| `1 ≤ coke_day ≤ 21` | `💊 коки N/21` |
| `coke_day == 21` | `💊 коки 21/21` (последний день) |
| `coke_day ≥ 22` | `💊 коки N/21, перетянула M дней` |

#### 🧪 АНАЛИЗЫ (Track B, состояние `ANALYSIS_ACTIVE`)
**Просрочки:**
- `🧪 не пришла N дней назад` (на первичные)
- `🧪 не пришла на пересдачу N дней назад`
- `🧪 сдала, N дней без результата` (без вердикта врача)
- `🧪 пересдала, N дней без результата`

**В графике:**
- `🧪 анализы сегодня`
- `🧪 анализы завтра`
- `🧪 анализы через N дней`
- `🧪 пересдача через N дней`
- `🧪 сдала, ждём результат N дней`
- `🧪 пересдала, ждём результат N дней`

#### 🤒 ЛЕЧЕНИЕ (Track B, состояние `TREATMENT_ACTIVE`)
| Условие | RU |
|---|---|
| `treatment_end_date < today` | `🤒 закончилось N дней назад` |
| `treatment_end_date == today` | `🤒 лечится последний день` |
| `treatment_end_date > today` | `🤒 лечится ещё N дней` |

#### 💭 ДРУГОЕ (Track C, состояние `OTHER_ACTIVE`)
**Описание сжимается LLM до ≤20 символов** при сохранении (новый prompt для `GeminiLLMNormalizer`). Это убирает truncate `…` из списка.

| Условие | RU |
|---|---|
| `end_date < today` | `💭 [описание] · просрочено N дней` |
| `end_date == today` | `💭 [описание] · сегодня срок` |
| `end_date > today` | `💭 [описание] · ещё N дней` |

Примеры: `💭 ГВ · ещё 18 дней` / `💭 кредит · ещё 5 дней` / `💭 муж против · сегодня срок` / `💭 учёба · просрочено 3 дня`.

##### LLM prompt для сжатия Track C ≤20 chars

**Цель**: получить из произвольного описания пациентки (1-200 chars) краткое осмысленное summary ≤20 chars для отображения в списке.

**Prompt (RU branch — UZ branch симметричный с переводом):**
```
Сократи описание причины ожидания пациентки до НЕ БОЛЕЕ 20 символов.
Сохрани смысл. Используй общепринятые сокращения (ГВ = грудное вскармливание).
Без кавычек, без точки в конце. Только суть.

Примеры:
"грудное вскармливание ещё 6 месяцев" → "ГВ долго"
"муж против, не хочет участвовать" → "муж против"
"учёба до сессии в университете" → "учёба"
"кредит надо закрыть, потом думать" → "кредит"
"болезнь свекрови, ухаживает" → "свекровь больна"
"переезд в другой город" → "переезд"
"ремонт квартиры заканчивает" → "ремонт"
"путешествие за границу" → "путешествие"

Описание: "{user_input}"
Результат:
```

**Hard-clamp post-LLM**: если LLM вернул >20 chars (галлюцинация/игнор инструкций) — `description = result[:20].rstrip()`. Если LLM упал/timeout — `description = original[:20].rstrip()`. Это защита по PM-S11-2.

**UZ-prompt** — структурно такой же, но с примерами на узбекском (`ГВ долго` → `ko'krak suti`, `муж против` → `er qarshi` и т.д.). LLM получает ru или uz prompt в зависимости от `_lang_var`.

#### 💤 ПРОСТАИВАЮТ (все треки `EMPTY`/`CLOSED`, **не** `NEW`)
Формат: `💤 [иконка-последнего-трека] N дней назад`

| Последний закрытый трек | RU |
|---|---|
| Месячные/коки (Track A) | `💤 🌙 N дней назад` |
| Коки специально | `💤 💊 N дней назад` |
| Анализы (Track B) | `💤 🧪 N дней назад` |
| Лечение (Track B) | `💤 🤒 N дней назад` |
| Другое (Track C) | `💤 💭 N дней назад` |

«Иконка-последнего-трека» = иконка трека закрывшегося позже всех (по `closed_at`). Описание Track C **не показывается** в простаивающих (контекст потерян, нужны только дни паузы).

#### 🔴 НЕ ПОДХОДИТ (`CardMode.REJECTED`)
| Состояние | RU |
|---|---|
| Любое | `🔴 N дней назад` |

Отсчёт N — от даты события `analysis_result(verdict=rejected)`.

#### 🏁❌ НЕ ПОПАЛА В ПРОГРАММУ (`CardMode.NOT_JOINED`)
| Состояние | RU |
|---|---|
| Любое | `🏁❌ N дней назад` |

Отсчёт N — от даты события `not_joined_program`.

### 1.5. Двухтрековые карточки

Если у пациентки активны **два трека одновременно** (например `🌙 М через 1 день` + `🤒 лечится ещё 8 дней`):

```
6. Камила И.
   ↳ 🌙 М через 1 день
   ↳ 🤒 лечится ещё 8 дней
```

**Правила:**
- Имя на отдельной строке (заголовок)
- Каждый активный трек — на своей строке с маркером `↳` и отступом
- Один трек — формат `{N}. {Имя} · {состояние}` (рядом с именем)
- Два+ треков — `{N}. {Имя}` сверху + `   ↳ {состояние}` каждый
- Маркер `↳` (U+21B3) с отступом 3 пробела

**Track C эксклюзивный:** если активен `OTHER_ACTIVE`, треки A/B не показываются (см. `architecture.md §15`).

### 1.6. Группировка и сортировка (S19a)

**Иерархия групп (без визуальных заголовков, категория видна по иконке):**

1. 🆕 НОВЫЕ — нужен первый контакт
2. 🎉 ФИНАЛ — DIF + перелёт
3. 💉 ДИФ — инъекция назначена
4. 🥼🥼 ОЖИДАНИЕ ВЕРДИКТА ДОНОРА
5. 🧪 АНАЛИЗЫ
6. 🤒 ЛЕЧЕНИЕ
7. 🌙 ЖДУТ МЕСЯЧНЫЕ
8. 💊 КОКИ
9. 🔖 ДРУГОЕ
10. 💤 ПРОСТАИВАЮТ

**Один контакт = одна группа.** Если активны несколько треков — определяющий трек = **самый горячий**.

**Что значит «самый горячий» (определение):**
- Каждый активный трек имеет вычисленное `days_to_event_zero: int`:
  - Просрочка → отрицательное число дней (`-overdue_days`). Чем больше просрочка — тем меньше (отрицательнее) число.
  - Сегодняшнее событие → 0
  - Будущее событие → положительное (`+days_until`)
- **Самый горячий трек у контакта = трек с минимальным `days_to_event_zero`** (включая отрицательные).

Примеры:
- Контакт с `🌙 задержка 7 дней` (`-7`) + `🤒 лечится ещё 3 дня` (`+3`) → главный = 🌙 (`-7 < +3`).
- Контакт с `🌙 М через 5 дней` (`+5`) + `🤒 закончилось 2 дня назад` (`-2`) → главный = 🤒 (`-2 < +5`).
- Контакт с `🌙 М завтра` (`+1`) + `💊 коки 9/21` (нет события — `+999` или None) → главный = 🌙.

**Tie-breaker** при равной `days_to_event_zero` — приоритет трека: A > B > C (`Track A > Track B > Track C`). Это совпадает с архитектурным приоритетом из `compute_card_mode` (см. `architecture.md`).

**Внутри группы (после распределения по группам):**
- Просрочки сверху, по давности DESC (самые давние первыми)
- Потом «в графике», по близости события (сегодня → завтра → через N дней)
- Финалы 🔴 / 🏁❌ — свежие сверху (5 дней назад выше чем 30 дней назад)

**Финальный tie-breaker** при полностью равных sort-ключах — `pipeline_added_at DESC`, затем `id DESC` (для стабильности порядка между рендерами).

### 1.7. Заголовки групп — НЕТ

В списке **НЕТ** разделителей типа `━━━ 🌙 ЖДУТ МЕСЯЧНЫЕ ━━━`. Категория узнаётся по иконке в строке.

---

## 2. Клавиатура

```
[1][2][3][4][5]
[6][7][8][9][10]
[⏮][◀] стр.1/3 [🧪 ▶][⏭]
[🎯 Фильтр] [🔄]
```

### 2.1. Цифровые кнопки `[N]` — открыть карточку

- 10 кнопок (или меньше на последней странице)
- 2 ряда по 5
- **Цвет:** синий (`style="primary"`, Bot API 9.4+)
- Нажатие → главное сообщение перерисовывается в карточку контакта (см. `main-card.md`)

### 2.2. Пагинация — 5 кнопок

```
[⏮][◀] стр.1/3 [🧪 ▶][⏭]
```

| Кнопка | Действие | Иконка категории |
|---|---|---|
| `⏮` | В начало (стр. 1) | Нет |
| `◀` | Предыдущая страница | Иконка категории **последней карточки** предыдущей страницы |
| `стр.N/M` | Информационная | Нет |
| `▶` | Следующая страница | Иконка категории **первой карточки** следующей страницы |
| `⏭` | В конец | Нет |

**Цвета пагинации:**
- 🟢 **Зелёная** (`style="success"`) — кнопка работает (есть куда переходить)
- 🔴 **Красная** (`style="danger"`) — кнопка не работает (мы уже там)

**Popup на красные кнопки** (при клике):

| Кнопка | RU | UZ |
|---|---|---|
| `⏮` красная | `Вы на первой странице` | `Birinchi sahifadasiz` |
| `◀` красная | `Это первая страница` | `Bu birinchi sahifa` |
| `▶` красная | `Это последняя страница` | `Bu oxirgi sahifa` |
| `⏭` красная | `Вы на последней странице` | `Oxirgi sahifadasiz` |

### 2.3. Кнопка фильтра

- **Без активного фильтра:** `[🎯 Фильтр]` — синяя (`style="primary"`)
- **С активным фильтром:** `[🎯 На сегодня]` / `[🎯 Месячные]` / etc. — зелёная (`style="success"`), с именем активного фильтра

Имя берётся короткое (без слова «Только»):
- `📌 На сегодня`
- `🌙 Месячные`
- `🧪 Анализы`
- `💤 Простаивают`
- `🔴 Отказы`

### 2.4. Кнопка обновить `🔄`

- Синяя (`style="primary"`)
- Перерисовывает главное сообщение с **актуальными данными из БД**
- **Сохраняет** активный фильтр и текущую страницу
- НЕ сбрасывает выбор фильтра

---

## 3. Меню фильтра (S18b)

Нажатие `[🎯 Фильтр]` → **только клавиатура меняется** (текст списка остаётся — overlay-style):

```
[🆕]      [🌙💊]      [🥼🤒🧪]
[🔖]      [💉🎉]      [💤]
[◀ Назад] [🗑 Сбросить]
```

### 3.1. 6 icon-only фильтров

| Кнопка | Что показывает |
|---|---|
| `[🆕]` | Новые (никогда не было событий) |
| `[🌙💊]` | Track A active — ждут месячные / пьют коки |
| `[🥼🤒🧪]` | Track B active — анализы / 1-й врач / лечение / 2-й врач |
| `[🔖]` | Track C active — Другое |
| `[💉🎉]` | Track D active — ДИФ + Финал |
| `[💤]` | Простаивают (все треки не active, не new) |

### 3.2. Default view

При первом `/start` — **без активного фильтра** (полный список).

### 3.3. Layout кнопок

3×2 grid icon-only + back/reset row:
- Row 1: `[🆕]` `[🌙💊]` `[🥼🤒🧪]`
- Row 2: `[🔖]` `[💉🎉]` `[💤]`
- Row 3: `[◀ Назад]` `[🗑 Сбросить]`

### 3.4. Цвета кнопок фильтра

| Цвет | Когда |
|---|---|
| 🔵 Синий (`style="primary"`) | Обычная кнопка фильтра, не активна |
| 🟢 Зелёный (`style="success"`) | Активный (выбранный сейчас) фильтр |
| 🔴 Красный (`style="danger"`) | Кнопка с счётчиком 0 / `[🗑 Сбросить]` когда нет активного фильтра |

### 3.5. Popups

| Кейс | RU | UZ |
|---|---|---|
| Категория счётчик 0 | Нет кандидаток в этой категории | Bu kategoriyada nomzod yo'q |
| `[🗑 Сбросить]` без фильтра | Нечего сбрасывать | Tashlab yuborish uchun hech narsa yo'q |
| Повторный клик | Этот фильтр уже выбран | Bu filtr allaqachon tanlangan |
| Сброс успешен | ✅ Фильтр сброшен | ✅ Filtr tashlab yuborildi |

### 3.6. Overlay-поведение фильтра (S19b update)

- **Открытие:** `[🎯 Фильтр]` → keyboard-only swap (текст списка не меняется)
- **Выбор фильтра (S19b §9):** список перерисовывается с **полной list keyboard** (номерные кнопки + пагинация + фильтр/поиск/обновить). Filter overlay закрывается.
- **Другой фильтр:** то же — list keyboard, не filter overlay.
- **Сброс (S19b §9):** список возвращается к полному с **полной list keyboard**.
- **Назад:** keyboard-only swap обратно к list keyboard. Если фильтр активен — кнопка `[🎯 {icon}]` 🟢

### 3.7. Persistence

- `RedisPotentialSession.PotentialUIState.filter` — `new` / `track_a` / `track_b` / `track_c` / `track_d` / `idle` / `None`
- При `/start`: сбрасывается на `None` (без фильтра)
- При возврате с карточки: восстанавливается

### 3.8. Поиск по имени (S18b)

**Кнопка `[🔍 Поиск]`** — отдельная строка под `[🎯 Фильтр] [🔄 Обновить]`.

**Search submenu:** keyboard-only swap (overlay):
```
[🔍 «query»]
[◀ Назад] [🗑 Сбросить]
```

- Менеджер пишет слово в чат → бот удаляет сообщение, применяет поиск по `contact.name` (case-insensitive substring), перерисовывает список
- Максимум 20 символов
- `[🗑 Сбросить]` удаляет query
- `[◀ Назад]` → list keyboard (query остаётся активным)
- `[🔄 Обновить]` сбрасывает И фильтр И поиск

**Mutual exclusion:** фильтр и поиск взаимоисключающие. Открытие одного сбрасывает другой.

**Persistence:** `search_query: str | None` в Redis session. При `/start` → `None`.

---

## 4. Empty state

Когда применённый фильтр обнулил список (например все на сегодня разобраны):

```
🗓 пн, 27 апреля   ·   фильтр: 📌 На сегодня

✨ Все на сегодня разобраны!
```

**Правила:**
- Никаких карточек, никаких цифровых кнопок, никакой пагинации
- Только текст с праздником
- Внизу остаётся клавиатура с **только кнопкой фильтра** (зелёная `[🎯 На сегодня]`) и `[🔄]`
- Менеджер либо переключается на другой фильтр через кнопку фильтра, либо ждёт новых событий

**Тексты по фильтрам:**

| Фильтр | RU | UZ |
|---|---|---|
| `📌 На сегодня` | `✨ Все на сегодня разобраны!` | `✨ Bugungi hammasi tugatildi!` |
| `🌙 Месячные` | `🌙 Сейчас никто не ждёт месячные` | `🌙 Hozir hech kim hayz kutmayapti` |
| `🧪 Анализы` | `🧪 Никто не на анализах` | `🧪 Hech kim tahlilda emas` |
| `💤 Простаивают` | `💤 Все при деле` | `💤 Hammasi ish bilan band` |
| `🔴 Отказы` | `🔴 Отказов нет` | `🔴 Rad etishlar yo'q` |
| Без фильтра (pipeline пустой) | `📋 Список пуст` | `📋 Ro'yxat bo'sh` |

### 4.1. Pipeline пустой совсем (нет ни одного контакта)

Главная кнопка фильтра становится **красной** `[🎯 Фильтр]`. Клик → popup:
- RU: `Список пуст — нечего фильтровать`
- UZ: `Ro'yxat bo'sh — filtrlash uchun hech narsa yo'q`

---

## 5. Возврат с карточки

Из открытой карточки кнопка `[◀ К списку]` → главное сообщение перерисовывается обратно в список.

**Сохраняется:**
- Активный фильтр (`current_filter`)
- Текущая страница (`current_page`)

Если пациентка которую только что разобрала пропала из текущего фильтра (например она была в `📌 На сегодня` с задержкой М, trainee нажала `📞 Не дозвонилась` → событие `analysis_no_show` → пациентка остаётся в фильтре `📌 На сегодня` пока есть просрочка) — список перерисуется с актуальными данными.

Если страница после переноса карточки в архив стала пустой → **page-clamp**: `current_page = min(current_page, total_pages)`. Если `total_pages = 0` → empty state (см. §4).

---

## 6. Пагинация

### 6.1. Размер страницы

10 карточек на страницу (двухтрековые занимают больше вертикали, но помещаются).

### 6.2. Расчёт количества страниц

Пагинация считается **от применённого фильтра**, не от общего количества:
- Без фильтра: 28 в работе → 3 страницы
- `📌 На сегодня` (9): 1 страница
- `🌙 Месячные` (15): 2 страницы

### 6.3. Иконка категории на кнопках `◀` / `▶`

**Правило:** иконка категории первой/последней карточки соседней страницы.

| Сценарий | Кнопка `▶` |
|---|---|
| На стр.1 последняя 🌙, на стр.2 первая 🌙 | `[🌙 ▶]` |
| На стр.1 последняя 🌙, на стр.2 первая 🧪 | `[🧪 ▶]` |
| На стр.1 последняя 💤, на стр.2 первая 🔴 | `[🔴 ▶]` |
| На последней странице | `[▶]` (без иконки, красная) |

Симметрично для `[◀]`.

### 6.4. Смена страницы при двухтрековых карточках

Если карточка двухтрековая (3 строки в сообщении) — алгоритм пагинации не меняется (всё ещё 10 карточек на страницу). Разная вертикаль допустима, главное чтобы вмещалось в 4096 chars (≤10 карточек × ≤200 chars = безопасно).

---

## 7. Поведение `📌 На сегодня`

### 7.1. Что входит

Computed-фильтр объединяет:
1. Все 🆕 новые (нужен первый контакт)
2. Все просрочки (любая категория, computed `overdue_days > 0`)
3. Все сегодняшние events (М сегодня, анализы сегодня, лечение/«другое» заканчивается сегодня, последний день коков)

### 7.2. Что НЕ входит

- 💤 Простаивающие — отдельная категория review-режима, у них нет события сегодня
- 🔴 Отказы и 🏁❌ Не дошла — финалы
- Будущие events (М через 3 дня, анализы через неделю)

### 7.3. Сортировка внутри

Без заголовков групп. Один общий список, но **порядок строк фиксирован**:

1. Сначала все 🆕 новые
2. Потом все просрочки (любая категория, по давности DESC — 14 дней, 7 дней, 3 дня)
3. В конце все сегодняшние events (без особой сортировки между ними)

Пример:
```
🗓 пн, 27 апреля   ·   фильтр: 📌 На сегодня (9)

1. Дилнора · 🆕 новая
2. Зарема · 🆕 новая
3. Айша · 🆕 новая
4. Шахноза Х. · 🌙 задержка 14 дней
5. Гульнара К. · 🌙 задержка 7 дней
6. Лола Т. · 🧪 не пришла 5 дней назад
7. Камила И. · 🌙 задержка 3 дня
8. Дилнура Ю. · 🌙 М сегодня
9. Юлдуз А. · 🧪 анализы сегодня
```

---

## 8. Билингвальность

**Все** UI-тексты обязательно через `libs.i18n._t(ru, uz)`. См. правило в `architecture.md §0` и `.claude/rules/templates.md §11`.

Каждый templates-файл должен иметь хотя бы один тест который ассертит UZ-ветку через `_lang_var.set("uz")`.

**Исключения** (русский без перевода):
- Persisted enum values (event_type, reason_code, FilterCategory) — стабильность данных
- Log event names (snake_case)
- Exception messages
- Code comments / docstrings

---

## 9. Технические детали

### 9.1. Computed-поля в `CandidateRow`

Для рендера и сортировки нужны вычисленные поля:
- `priority_group: PriorityGroup` — enum (NEW / WAITING_PERIOD / ANALYSES / TREATMENT / COKE / OTHER / IDLE / REJECTED / NOT_JOINED), определяет позицию в иерархии групп
- `is_overdue: bool` — для сортировки внутри группы
- `overdue_days: int` — для сортировки просрочек по давности
- `days_to_event_zero: int` — для сортировки внутри в-графике (0 = сегодня, 1 = завтра, и т.д.)
- `today_match: bool` — попадает ли в `📌 На сегодня`
- `idle_days: int` — для 💤 простаивающих
- `idle_last_track: TrackKind | None` — для рендера `💤 [иконка-трека]`
- `final_days: int` — для 🔴 / 🏁❌

#### Псевдокод `compute_priority_group(card, today)`

```
def compute_priority_group(card, today):
    # Финалы — отдельные группы
    if card.mode == REJECTED: return REJECTED
    if card.mode == NOT_JOINED: return NOT_JOINED

    # Новая (нет ни одного события трека)
    if all_tracks_empty(card): return NEW

    # Простаивающие (все треки EMPTY или CLOSED, но не все EMPTY)
    if all_tracks_idle(card): return IDLE

    # Иначе — определяем главный трек по "самый горячий"
    main_track = pick_hottest_track(card, today)

    if main_track == TRACK_A:
        # Track A может быть в WAITING_PERIOD или COKE_ACTIVE
        if card.track_a.kind == WAITING_PERIOD: return WAITING_PERIOD
        if card.track_a.kind == COKE_ACTIVE:   return COKE
    if main_track == TRACK_B:
        if card.track_b.kind == ANALYSIS_ACTIVE:  return ANALYSES
        if card.track_b.kind == TREATMENT_ACTIVE: return TREATMENT
    if main_track == TRACK_C:
        return OTHER

    # Fallback (не должен случиться)
    return IDLE
```

#### Псевдокод `pick_hottest_track(card, today)`

```
def pick_hottest_track(card, today):
    # Собираем кандидатов: только активные треки
    candidates = []
    if card.track_a.kind in {WAITING_PERIOD, COKE_ACTIVE}:
        candidates.append((TRACK_A, days_to_event_zero(card.track_a, today)))
    if card.track_b.kind in {ANALYSIS_ACTIVE, TREATMENT_ACTIVE}:
        candidates.append((TRACK_B, days_to_event_zero(card.track_b, today)))
    if card.track_c.kind == OTHER_ACTIVE:
        candidates.append((TRACK_C, days_to_event_zero(card.track_c, today)))

    if not candidates:
        return None

    # Sort: меньшее days_to_event_zero = горячее. Tie-breaker: A > B > C.
    candidates.sort(key=lambda t: (t[1], track_order(t[0])))
    return candidates[0][0]


def track_order(track_kind):
    # A=0 < B=1 < C=2 → A выигрывает tie-break
    return {TRACK_A: 0, TRACK_B: 1, TRACK_C: 2}[track_kind]
```

#### Псевдокод `days_to_event_zero(track_state, today)`

```
def days_to_event_zero(state, today):
    # Период: ожидаемая дата М или конец цикла коков
    if state.kind == WAITING_PERIOD:
        return (state.expected - today).days  # отрицательно если просрочка
    if state.kind == COKE_ACTIVE:
        # 21-й день коков = "событие" (последний день)
        return 21 - state.coke_day  # ≤0 если перетянула

    # Анализы: appointment_date или N дней без результата как просрочка
    if state.kind == ANALYSIS_ACTIVE:
        if state.no_show_days > 0:
            return -state.no_show_days  # не пришла
        if state.no_result_days > 0:
            return -state.no_result_days  # ждём результат, давно
        if state.appointment_date is not None:
            return (state.appointment_date - today).days
        return 999  # неопределённое будущее

    # Лечение: end_date
    if state.kind == TREATMENT_ACTIVE:
        return (state.treatment_end_date - today).days

    # Track C: end_date
    if state.kind == OTHER_ACTIVE:
        return (state.end_date - today).days

    return 999  # CLOSED / EMPTY — не должны попадать сюда
```

#### Псевдокод `compute_sort_key(card, today)`

```
def compute_sort_key(card, today):
    group = compute_priority_group(card, today)

    # Внутри группы: просрочки сверху (самые давние первыми)
    # Используем days_to_event_zero главного трека.
    if group in {WAITING_PERIOD, COKE, ANALYSES, TREATMENT, OTHER}:
        main = pick_hottest_track(card, today)
        d = days_to_event_zero(...) для main
        # Сортируем по d ASC: -14, -7, -3, 0, 1, 5, 14
        within_group_key = d
    elif group == NEW:
        within_group_key = -card.pipeline_added_at.timestamp()  # новейшие добавления первыми
    elif group == IDLE:
        within_group_key = -card.idle_days  # самые давние паузы первыми
    elif group in {REJECTED, NOT_JOINED}:
        within_group_key = card.final_days  # свежие отказы первыми (меньше дней = выше)
    else:
        within_group_key = 0

    # Финальный tie-breaker
    return (
        group_order(group),         # позиция группы (0..8)
        within_group_key,
        -card.pipeline_added_at.timestamp(),
        -card.id,
    )
```

`group_order(group)` возвращает 0..9 по `PriorityGroup` IntEnum: NEW=0, FINAL=1, DIF=2, WAITING_DONOR_VERDICT=3, ANALYSES=4, TREATMENT=5, WAITING_PERIOD=6, COKE=7, OTHER=8, IDLE=9 (S19a).

### 9.2. Главный SQL-запрос (примерная структура)

```sql
SELECT contacts.*, candidate_events_aggregate
FROM contacts
LEFT JOIN candidate_events ON ...
WHERE contacts.assigned_to = $1
  AND contacts.is_active = TRUE
  AND contacts.in_program_at IS NULL
ORDER BY <computed_priority_group>, <computed_sort_within_group>
LIMIT 10 OFFSET $2
```

В реальности группа + sort_key вычисляются в Python (track-state machine уже работает на in-process fold), не в SQL — см. существующий `ContactPotentialReader.get_page` + `compute_track_*`.

### 9.3. Файлы под удар (для имплементации)

```
potential/services/track_state/
  priority.py                  # NEW — compute_priority_group(card) -> PriorityGroup
  sort_key.py                  # NEW — compute_sort_key(card) -> tuple
  formatting.py                # NEW — relative_date(date, today) -> str (пример: "через 3 дня", "задержка 14 дней")
  filter_predicates.py         # MODIFIED — упростить FilterCategory enum до 5 значений
potential/features/potential_pipeline/
  templates/
    list.py                    # MODIFIED — header с днём недели, формат строки с `·`
    period_templates.py        # MODIFIED — убрать ⚠️, перейти на relative dates
    analysis_templates.py      # MODIFIED — убрать ⚠️, перейти на relative dates
    track_c.py                 # MODIFIED — формат `· ещё N дней`/`· сегодня срок`/`· просрочено N дней`
    filter_menu.py             # MODIFIED — 5 пресетов вместо 10, убрать "Только"
  render/
    list_view.py               # MODIFIED — иконки на кнопках пагинации, цвета, popups, empty state
    formatting.py              # MODIFIED — `↳` маркер для двух треков, сокращение имён
    track_a_line.py            # MODIFIED — relative dates
    track_b_line.py            # MODIFIED — relative dates
  callbacks.py                 # MODIFIED — добавить PotRefresh для кнопки 🔄
  handlers/
    list.py                    # MODIFIED — handler для 🔄, popups на красные кнопки
potential/services/llm_normalizer.py  # MODIFIED — prompt для Track C: "сжать до ≤20 chars"
potential/repositories/
  redis_potential_session.py   # MODIFIED — миграция значений current_filter (10 → 5)
```

### 9.4. Миграция `current_filter` в Redis (S18b)

S18b enum: `new`, `track_a`, `track_b`, `track_c`, `track_d`, `idle`.

| Старое (S11) | Новое (S18b) |
|---|---|
| `today_inbox` | None |
| `period` | `track_a` |
| `analyses` | `track_b` |
| `finals` | None |
| `idle` | `idle` |

| Старое (pre-S11) | Новое (S18b) |
|---|---|
| `today` / `overdue` | None |
| `new` | `new` |
| `waiting_period` / `coke` | `track_a` |
| `other` | `track_c` |
| `rejected` / `not_joined` | None |

Если в Redis значение не в текущем enum и не в legacy таблице → `None` (без фильтра).

### 9.5. Bot API 9.4+ цветные кнопки

Используем aiogram 3.27+ (после S8). Проверить что параметр `style` в `InlineKeyboardButton` корректно мапится в `style="primary" / "success" / "danger"`. Если нет — обернуть через `libs/telegram/colored_button.py` (уже существует).

---

## 10. Pre-mortem (что может пойти не так)

| ID | Сценарий | Митигация |
|---|---|---|
| PM-S11-1 | Drift в шаблонах: добавили новый state в `period_templates.py` без обновления спеки | Drift-lock test: walk все TrackStateKind enum значения, ассерт что есть шаблон с relative date |
| PM-S11-2 | LLM не сжал описание Track C ≤20 chars (длинный input или галлюцинация) | Hard-clamp в коде: `description[:20]` после LLM. Тест: 50 случайных длинных описаний — все ≤20 chars |
| PM-S11-3 | Иконка `▶` показывает иконку с следующей страницы — но если разные группы на стр.2, какую брать? | Правило: **первая карточка** следующей страницы. Не «доминирующая группа», не «следующая категория». Тест на edge case (1 карточка перехода) |
| PM-S11-4 | aiogram 3.27 не поддерживает `style="success"` параметр | Pre-flight: `python -c "from aiogram.types import InlineKeyboardButton; InlineKeyboardButton(text='x', callback_data='x', style='success')"`. Если падает — обновить aiogram или fallback на `libs/telegram/colored_button.py` |
| PM-S11-5 | Главный сорт по `priority_group` стабилен, но внутри tie-breaker не определён → нестабильный порядок при пагинации (карточки прыгают) | Tie-breaker через `pipeline_added_at DESC` затем `id DESC`. Все sort keys кладутся в tuple — стабильно |
| PM-S11-6 | Empty state для каждого фильтра разный текст — забыли обновить при добавлении нового фильтра | Drift-lock test: walk все FilterCategory значения, ассерт что есть текст empty state |
| PM-S11-7 | Сжатие имени `Имя Ф. О.` на узбекских именах (`Yulduz Ahmedova Karimovna`) — те же правила работают | Тесты с RU + UZ именами, edge cases (одно слово, два, три, четыре) |
| PM-S11-8 | Возврат с карточки на удалённую страницу (была стр. 3, теперь только 2 страницы) | Page-clamp: `current_page = min(current_page, total_pages)`. Тест |
| PM-S11-9 | Старый Redis `current_filter` (10 категорий) после деплоя → handler может упасть | Защитный mapping в `RedisPotentialSession.get_ui_state` — старые значения мапятся в новые или сбрасываются на default |
| PM-S11-10 | Computed `priority_group` и `sort_key` пересчитываются на каждый рендер списка → O(N) на каждой странице | Кеш в `CandidateRow` — pure функции от состояний треков, не I/O. ~10 контактов на странице × 5 функций = ~50 vызовов, далеко до 50 ms |
| PM-S11-11 | `📌 На сегодня` пустой при первом `/start` (новый менеджер, нет контактов) → empty state с праздником «Все разобраны» — некорректный текст | Отдельный текст для `pipeline_empty` (см. §4.1) |
| PM-S11-12 | Telegram автоматически переносит длинную строку с `·` некрасиво на iPhone SE | Сокращение имени до `Имя Ф.` решает 90% случаев. На критически длинных описаниях Track C — LLM-сжатие до 20 chars. Тестировать на реальных устройствах |
| PM-S11-13 | Одинаково горячие 2 трека (просрочка М 5 дней + просрочка анализов 5 дней) — какой главный? | Tie-breaker по приоритету трека: A > B > C (логика из `compute_card_mode`). Документировать в коде |
| PM-S11-14 | Кнопка `[🎯 На сегодня]` зелёная при default — но если default фильтр пустой, клик на неё ничего не делает | Default фильтр всегда «активен» (зелёный). Если список пустой — empty state. Клик на зелёную не делает ничего нового (та же страница) |

---

## 11. Что больше не используется (удалить из кода / шаблонов)

- ❌ Иконка `⚠️` в шаблонах состояний (было в `period_templates.py::waiting_overdue`, `analysis_templates.py::*_overdue`, `track_c.py::hint_overdue_*`)
- ❌ Категория `📅 Сегодня` в `FilterCategory` (заменена на `today_inbox`)
- ❌ Категория `⚠️ С просрочкой` (растворилась в `today_inbox`)
- ❌ Категория `🆕 Новые` отдельно (растворилась в `today_inbox`)
- ❌ Категория `💊 Пьют коки` отдельно (растворилась в `🌙 Месячные`)
- ❌ Категория `💭 Другое` отдельно (нет фильтра, видно только в общем списке)
- ❌ Категории `🔴 Не подходит` + `🏁❌ Не дошла` отдельно (объединены в `🔴 Отказы`)
- ❌ Слово «Только» в кнопках фильтра (`[🌙 Только месячные]` → `[🌙 Месячные]`)
- ❌ Топик «⭐ Потенциальные» (удалено в S5b)
- ❌ Абсолютные даты в строках списка (`до 26.04.2026` → `через N дней`)

---

## 12. Связанные документы

- `architecture.md` — общая архитектура potential pipeline, FSM, треки A/B/C
- `main-card.md` — открытая карточка контакта (детали, кнопки, sub-cards)
- `period-flow.md`, `analyses-flow.md`, `other-flow.md` — флоу действий по трекам
- `archive-flow.md`, `callback-flow.md`, `final-flow.md` — финализация
- `history.md` — история событий
- `db-schema.md` — `candidate_events`, `contacts`, `pipeline_added_at`, `in_program_at`


---

**Phase S11 — applied 2026-04-28.** All sections of this spec are reflected in code; drift-locks in `tests/potential/features/potential_pipeline/test_drift_locks_s11.py` enforce conformance.
