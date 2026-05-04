# Phase S18 — List view overhaul (post-S14/S15/S16/S17 alignment)

> Status: SCOPE — design in progress (session 2026-05-04 part 1).
> Authoritative source for S18 implementation. Supersedes `docs/potential/potential-list-ui.md` once shipped.

---

## 1. Motivation

`docs/potential/potential-list-ui.md` was finalized in Phase S11 (2026-04-28). Since then S14/S15/S16/S17 introduced changes that the list spec doesn't reflect:

1. **All Mode banners deleted** (S14 §7.7 Rule 1, Rule 9, S14 §7.6) — the list spec still has groups `🔴 НЕ ПОДХОДИТ` and `🏁❌ НЕ ПОПАЛА В ПРОГРАММУ` and a filter `🔴 Отказы` that operate on `CardMode.REJECTED` / `CardMode.NOT_JOINED`. Both modes are gone — rejected contacts now stay in the list as normal cards with `❌ Анализы {date}` track-line; not-joined contacts disappear from the list (status='not_joined' is filtered out the same way `joined_program` is).
2. **Track C parallelism** (S14 §7.7 Rule 9) — list spec §1.5 still says "Track C эксклюзивный". We now allow parallel display on the card, but in the LIST Track C remains exclusive (its own UX rationale — see §3 below).
3. **New Track B state — WAITING_DONOR_VERDICT** (S15) — needs a list-line.
4. **New Track D — ДИФ + Финал** (S16, was S17) — needs list-lines for active states.
5. **Track icons drift** — list uses `💭` for Track C, card uses `🔖` (S14 §7.7 Rule 1 example). Must match.

In addition, this phase delivers a UX overhaul agreed in session 2026-05-04:
- **Two-line layout with `↳` markers** for all contacts that have at least one active track.
- **5 contacts per page** instead of 10.
- **Full names** instead of `Имя Ф.` abbreviation.
- **Absolute final dates only** (`12 мая`) — drop relative phrases (`через 5 дней`, `задержка 14 дней`, `N дней назад`) on track-lines.
- **No `·` separator** between name and `🆕` marker — just space.

---

## 2. List item format (DECIDED — session 2026-05-04)

### 2.1 Single-line items

```
1. Дилнора Ахмедова 🆕
```

Only `🆕` (newly added, no events) uses single-line. No `·`, just space before icon.

### 2.2 Two-line items (active track) — Variant Z (DECIDED — session 2026-05-04)

```
2. Шахноза Хошимова
   ↳ 🌙 12 мая

3. Дилнура Юнусова
   ↳ 🥼 1-й врач 18 мая
```

**Rule (Variant Z hybrid):**
- **Line 1** = `{N}. {Full Name}` — full name from DB (no abbreviation).
- **Line 2+** = `   ↳ {icon} [<label> ]{date}` per active track. Indent 3 spaces, marker `↳` (U+21B3), space.
- **Label** appears only for ambiguous icons:
  - 🥼 → `1-й врач` (label needed — "lab coat" is not self-explanatory)
  - 🥼🥼 → `2-й врач` (label needed — same)
  - All other icons (🌙 / 💊 / 🤒 / 🔖 / 💉 / 🎉) — **no label** (icon is self-explanatory after 1-day learning).

### 2.3 No «short» in list (DECIDED — session 2026-05-04)

`«short»` text is **NEVER** rendered in the list — neither for active tracks (Track C / treatment / etc.) nor for closed/idle states. Manager opens the card to see «short» + full text accordion.

Trade-off accepted: Track C in list shows just `🔖 15 мая` without context (was «ГВ» / «командировка» earlier). Manager taps to open card for context. List stays compact.

### 2.4 Multiple parallel tracks

```
4. Камила Исраилова
   ↳ 💊 25 мая
   ↳ 🤒 30 мая
```

Each visible active track (after §3 exclusivity rules) gets its own `↳` line. **No «short»** under any line per §2.3.

### 2.5 Date format

Absolute date only: `DD месяц` (e.g. `12 мая`, `25 мая`, `5 июня`).

- **No relative phrase** ("через N дней", "N дней назад", "задержка N дней", "сегодня", "завтра").
- Manager сама сравнивает дату с today.
- **Year suffix** appended only when `event.year != business_today().year` (`14 июня 2025` for prior year, `5 января 2027` for future year).
- **Russian/Uzbek** month name via existing `format_day_month()` (S13).

### 2.6 Track icons (must match cards — S14 §7.5 + §7.7 Rule 10)

| Track | Substage | Icon | Name (на main, list) |
|-------|----------|------|----------------------|
| A | period waiting | `🌙` | `Месячные` |
| A | coke active | `💊` | `Коки` |
| B | appointment (придёт сдавать) | `🧪` | `Анализы` |
| B | sdala, ждём результат (1-й врач verdict pending) | `🥼` | `1-й врач` |
| B | treatment active | `🤒` | `Лечение` |
| B | donor verdict awaited (S15) | `🥼🥼` | `2-й врач` |
| C | other active | `🔖` | `Другое` |
| D | DIF active (S16) | `💉` | `ДИФ` |
| D | Final active (S16) | `🎉` | `Финал` |

**Critical drift fixes:**
- Track C icon `💭` → `🔖` (matches S14 card spec).
- Track B имеет 4 substages с разными иконками + lable per S14 §7.7 Rule 10. Список рендерит иконку + название текущей substage'и.

---

## 3. Track exclusivity rules in list (DECIDED — session 2026-05-04)

The card always shows ALL parallel active tracks (S14 §7.7 Rule 9). The **list** simplifies to keep entries scannable.

### 3.1 Exclusivity hierarchy (in list only)

| Active tracks at this contact | Shown in list |
|--------------------------------|---------------|
| C (Другое) is active | **only C** — A/B/D track-lines hidden in list (visible on card) |
| D ДИФ + A Коки both active | both ↳ (real medical parallel) |
| D ДИФ alone | only D ↳ |
| D Финал alone (after Уколола ДИФ → coke auto-stopped) | only D ↳ |
| A + B both active (no C, no D) | both ↳ |
| A alone, no others | one ↳ A |
| B alone, no others | one ↳ B |
| No active track | `🆕` (no events ever) / `💤 ...` (idle) / nothing if finalized |

### 3.2 Why C is exclusive in list

`🔖 Другое` is a **PAUSE marker** ("в командировке", "ГВ", "кредит") — the contact is temporarily out of active flow. Showing parallel A/B tracks at the same time would dilute the pause signal. Manager scans the list and sees "this one is paused, deal with the others first". On the card she still sees the full picture.

### 3.3 Why D + A is allowed in list

`💉 ДИФ` becomes available only after `analysis_result(verdict=ok) + coke_day ≥ 17`. At that point coke is **still drinking** (typically day 17-21). Both states are time-critical and the manager needs to see them simultaneously: "коки на 19/21 + ДИФ available 28 мая". After `[✅ Уколола]` coke auto-stops via `coke_stopped(reason='dif_injected')` — so `🎉 Финал` typically shows alone.

### 3.4 Why B can't be parallel with D

D becomes available only after Track B closes positive (`analysis_result(verdict=ok)`). So `D + B(active)` is impossible by state machine.

### 3.5 Global group hierarchy (DECIDED — session 2026-05-04)

Iconic order from top of list to bottom — by "miss-cost" (что страшнее пропустить сегодня):

| # | Group | Icon | Why this position |
|---|-------|------|-------------------|
| 1 | Финал | 🎉 | Пропуск вылета = провалена операция, full restart |
| 2 | ДИФ | 💉 | Пропуск укола = весь цикл коков впустую |
| 3 | Новые | 🆕 | Вход в воронку — нужен первый звонок |
| 4 | 2-й врач | 🧪 | Donor verdict awaited (S15) |
| 5 | Анализы | 🧪 | Appointment slot — пропуск = перезапись |
| 6 | Лечение | 🤒 | Long-running, день погоды не делает |
| 7 | Месячные | 🌙 | Пассивное ожидание |
| 8 | Коки | 💊 | Пассивный счёт по дням |
| 9 | Другое | 🔖 | Manager явно отложила |
| 10 | Простаивают | 💤 | Review-режим, раз в неделю |

### 3.6 Group assignment for multi-track contacts (DECIDED)

**Главная группа контакта = самая высокая в иерархии (§3.5) среди его visible-в-списке активных треков.**

Examples:
- Камила: Коки 25 мая + Лечение 30 мая → группа **Лечение** (Лечение #6 выше Коки #8). Сортировка внутри группы по дате лечения.
- Айгуль: Анализы 18 мая + Коки 22 мая → группа **Анализы** (#5 выше #8).
- Юлдуз: ДИФ 28 мая + Коки 25 мая → группа **ДИФ** (#2 выше #8).
- Зарема: только Лечение 28 мая → группа **Лечение** (одиночный B).

**Внутри группы** (after assignment):
- Просрочки сверху (date < today, давность DESC)
- Потом «в график» (date >= today, ASC по близости)
- Сортировка по дате того трека, который ОПРЕДЕЛИЛ группу контакта

### 3.7 Within-contact track ordering — list (DECIDED REVISED — session 2026-05-04 part 5)

Когда у контакта 2+ visible треков, **главный трек идёт первым** — это тот что определил группу контакта (самый высокий в иерархии §3.5). Остальные после него в порядке A → B → C → D.

Example (Камила: A коки + B лечение → группа Лечение):
```
4. Камила Исраилова
   ↳ 🤒 30 мая                  ← Track B первым (определил группу Лечение)
   ↳ 💊 25 мая                  ← Track A после
```

Example (Юлдуз: A коки + D ДИФ → группа ДИФ):
```
9. Юлдуз Ахмедова
   ↳ 💉 28 мая                  ← Track D первым (определил группу ДИФ)
   ↳ 💊 25 мая                  ← Track A после
```

Example (Айгуль: A коки + B анализы → группа Анализы):
```
3. Айгуль Махмудова
   ↳ 🥼 1-й врач 18 мая          ← Track B первым (определил группу Анализы)
   ↳ 💊 25 мая                  ← Track A после
```

**Why priority-first (not fixed A→B→C→D):** manager сканирует список → ↳ строка #1 объясняет почему контакт в этой группе. Action который «положил её сюда» — на виду.

**Asymmetry vs card** (S14 Rule 16): на карточке порядок треков фиксированный A → B → C → D (предсказуемо для detail-view). В списке — priority-first (главный сверху для триажа).

**No group headers** in list — categories visible by icon alone (S11 §1.7 unchanged).

---

## 4. Pagination (DECIDED — session 2026-05-04)

### 4.1 Page size: 5

Was 10 (S11). New format averages 2-3 lines per contact (name + 1-2 track lines + optional «short» line) → 5 contacts × ~3 lines = ~15 lines per screen. Fits iPhone SE 1 without scroll.

### 4.2 Numeric buttons

5 buttons in one row (was 10 in two rows of 5):

```
[1][2][3][4][5]
```

`style="primary"` (blue), one per visible contact on current page.

### 4.3 Navigation row (DECIDED — session 2026-05-04)

```
[⏮][◀] 1/3 [▶][⏭]
```

**Drop the word "стр."** — пагинация показывает только `N/M` (page/total).

Same color rules (S11 §2.2): green = active, red = at-boundary with popup.
Same icon-on-side-buttons rule (S11 §6.3): icon of first/last contact on next/prev page.

### 4.4 Filter + Refresh row (DECIDED — session 2026-05-04)

```
[🎯 Фильтр] [🔄 Обновить]
```

- `[🎯 Фильтр]` 🔵 — нет активного фильтра
- `[🎯 {filter_icon}]` 🟢 — активный фильтр (например `[🎯 🌙💊]`). Слово «Фильтр» заменяется иконкой выбранного фильтра.
- `[🔄 Обновить]` 🔵 — всегда со словом «Обновить»

### 4.5 Refresh button behavior (DECIDED — session 2026-05-04)

При тапе `[🔄 Обновить]`:
1. **Сбрасывает активный фильтр** (если был)
2. **Возвращает на страницу 1**
3. **Перерисовывает список** с актуальными данными из БД
4. **Toast popup:** `✅ Обновлено · HH:MM` (RU) / `✅ Yangilangan · HH:MM` (UZ)

Format времени — `HH:MM` (24-часовой) в Asia/Tashkent (`business_today()` timezone consistency).

### 4.6 Filter menu (DECIDED — session 2026-05-04)

При тапе `[🎯 Фильтр]` или `[🎯 {filter_icon}]`:
1. **Текст списка НЕ меняется** — manager видит те же контакты что и до тапа
2. **Клавиатура заменяется на меню фильтров**:

```
[🆕]      [🌙💊]      [🥼🤒🧪]
[🔖]      [💉🎉]      [💤]
[◀ Назад] [🗑 Сбросить]
```

**6 иконочных фильтров (без текста)** — иконки самодостаточны:

| Кнопка | Что показывает |
|--------|----------------|
| `[🆕]` | Новые (никогда не было событий) |
| `[🌙💊]` | Track A active — ждут месячные / пьют коки |
| `[🥼🤒🧪]` | Track B active — анализы / 1-й врач / лечение / 2-й врач |
| `[🔖]` | Track C active — Другое |
| `[💉🎉]` | Track D active — финал (ДИФ + Финал) |
| `[💤]` | Простаивают (включая отказников) |

**Цвета:**
- 🔵 (`primary`) — кнопка не активна
- 🟢 (`success`) — текущий выбранный фильтр
- ⚪️ (без style) — `[◀ Назад]`
- 🔴 (`danger`) — `[🗑 Сбросить]` если ничего не выбрано (popup `Нечего сбрасывать`); иначе 🔵

### 4.7 Filter UX flow (DECIDED — session 2026-05-04)

1. **Список** — обычная клавиатура (numeric + nav + filter+refresh)
2. **Тап `[🎯 Фильтр]`** → клавиатура меняется на меню фильтров. Текст списка остаётся **тот же**.
3. **Тап на фильтр** (например `[🌙💊]`) → список **перерисовывается** под фильтр. Кнопки фильтров **остаются**, выбранный 🟢.
4. **Тап на другой фильтр** → список перерисовывается, новый фильтр 🟢, старый 🔵.
5. **Тап `[🗑 Сбросить]`** → список возвращается к полному, все фильтры 🔵, меню остаётся открытым.
6. **Тап `[◀ Назад]`** → клавиатура возвращается к нормальной. Если фильтр был активен, кнопка `[🎯]` показывает иконку выбранного фильтра 🟢. Если был сброс — обычная `[🎯 Фильтр]`.

**Ключевое:** текст списка обновляется **только** при изменении фильтрации (тап фильтра / сброс). Открытие/закрытие меню НЕ трогает контент.

### 4.8 Filter persistence (carried over from S11 §3.7)

- **Внутри сессии:** выбранный фильтр сохраняется в `RedisPotentialSession.PotentialUIState.current_filter`
- **При `/start`:** сбрасывается на `None` (без фильтра — был «📌 На сегодня» в S11, теперь дефолт = no filter)
- **При возврате с карточки:** восстанавливается фильтр + страница

### 4.9 Search functionality (NEW — session 2026-05-04 part 6)

**Кнопка `[🔍 Поиск]` отдельной строкой под `[🎯 Фильтр] [🔄 Обновить]`:**

```
[1][2][3][4][5]
[⏮][◀] 1/3 [▶][⏭]
[🎯 Фильтр] [🔄 Обновить]
[🔍 Поиск]                        ← без активного query
```

Когда активен поиск — кнопка показывает query:
```
[🔍 «ма»] 🟢
```

**Search submenu (после тапа `[🔍 Поиск]`):**

Текст списка остаётся (как у фильтра). Клавиатура меняется:
```
[🔍 «ма»] 🟢                       ← статус во всю ширину
[◀ Назад] [🗑 Сбросить]
```

Цвета status кнопки:
- 🔵 / серый — query пусто (`[🔍 «»]`)
- 🟢 — query активен

**Ввод query:**

Manager пишет слово в чат → бот:
1. Применяет к списку (`name ILIKE '%query%'` — case-insensitive substring по полю `contact.name`)
2. Перерисовывает список с отфильтрованными результатами
3. Удаляет сообщение manager'а из чата (чтобы не засорять)
4. Обновляет кнопку `[🔍 «query»]` 🟢

Если manager пишет ещё одно слово — старый query заменяется новым.

**Поле поиска:** `contact.name` (имя контакта). Только это поле — телефон / возраст / город НЕ ищутся.

**Validation:** max 20 chars query.
- `query > 20 chars` → reply `⚠️ Поиск максимум 20 символов`, query НЕ применяется

**Кнопки submenu:**

| Кнопка | Поведение |
|--------|-----------|
| `[🔍 «query»]` | Тап → popup `Введи слово в чат для поиска` |
| `[🗑 Сбросить]` 🔵 (если query есть) | удаляет query, popup `✅ Поиск сброшен` |
| `[🗑 Сбросить]` 🔴 (если query пусто) | popup `Нечего сбрасывать` |
| `[◀ Назад]` | возврат к основной клавиатуре. **Query остаётся активным** — список продолжает быть отфильтрованным; кнопка `[🔍 «query»]` 🟢 |

**Сброс через `[🔄 Обновить]`** — сбрасывает И фильтр И поиск (стандартное поведение).

**Mutual exclusion с фильтром (Variant A — взаимоисключающие):**

- Тап на `[🎯 Фильтр]` когда активен поиск → поиск сбрасывается, открывается меню фильтров
- Тап на `[🔍 Поиск]` когда активен фильтр → фильтр сбрасывается, открывается submenu поиска
- Одновременно работает только ОДИН режим

**Why mutually exclusive:** простой mental model «один режим за раз», избегаем confusion «фильтр+поиск пересечение = пусто».

**Симметричная логика `[🗑 Сбросить]` для filter menu:**

| Состояние | `[🗑 Сбросить]` |
|-----------|-----------------|
| Активен фильтр | 🔵 → удаляет фильтр, popup `✅ Фильтр сброшен` |
| Нет активного фильтра | 🔴 → popup `Нечего сбрасывать` |

**Persistence:**
- Query сохраняется в `RedisPotentialSession.PotentialUIState.search_query: str | None`
- При `/start` → сбрасывается на `None`
- При возврате с карточки → восстанавливается query + страница

---

## 5. Header (mostly unchanged)

```
🗓 пн, 27 апреля   ·   28 в работе
```

Or with active filter:
```
🗓 пн, 27 апреля   ·   фильтр: 📌 На сегодня (9)
```

Bilingual via `_t(ru, uz)`. Day name table from S11 §1.1 unchanged.

---

## 6. Examples — full page

### 6.1 Default view (no filter, mixed states)

```
🗓 пн, 27 апреля   ·   28 в работе

1. Дилнора Ахмедова 🆕
2. Шахноза Хошимова
   ↳ 🌙 Месячные 12 мая
3. Гульнара Каримова
   ↳ 🌙 Месячные 18 мая
4. Камила Исраилова
   ↳ 💊 Коки 25 мая
   ↳ 🤒 Лечение 30 мая
     «эутирокс 60 дней»
5. Дилнура Юнусова
   ↳ 🧪 Анализы 14 мая

[1][2][3][4][5]
[⏮][◀] стр.1/6 [🌙 ▶][⏭]
[🎯 Фильтр] [🔄]
```

### 6.2 Track C dominance

```
6. Зарема Бекмуратова
   ↳ 🤒 Лечение 30 мая
     «эутирокс 60 дней»
7. Айгуль Махмудова
   ↳ 🔖 Другое 15 мая
     «ГВ»
8. Лолазон Каримова
   ↳ 🧪 2-й врач 22 мая
9. Юлдуз Ахмедова
   ↳ 💊 Коки 25 мая
   ↳ 💉 ДИФ 28 мая
10. Малика Турсунова
    ↳ 🎉 Финал 5 июня
```

---

## 7. Removed from S11 spec (DECIDED — supersedes)

| Removed | Why |
|---------|-----|
| Group `🔴 НЕ ПОДХОДИТ` (§1.4) | Mode 3 deleted — rejected contacts show as normal cards with `❌ Анализы` track-line per S14 §7.7 Rule 1 |
| Group `🏁❌ НЕ ПОПАЛА В ПРОГРАММУ` (§1.4) | Mode 5 deleted — `not_joined_program` contacts have status='not_joined' and disappear from list (same as `joined_program`) |
| Filter `🔴 Отказы` (§3.1) | No more rejected/not_joined groups in list |
| Empty-state text «🔴 Отказов нет» (§4) | Same |
| `PriorityGroup.REJECTED` and `.NOT_JOINED` enum values (§9.1) | Same |
| Filter migration `rejected/not_joined → finals` (§9.4) | Same |
| Track C exclusivity claim (§1.5 «Track C эксклюзивный» on **card**) | S14 §7.7 Rule 9 — Track C parallel on card. **In list** still exclusive (§3 here) |
| Icon `💭` for Track C | Replaced by `🔖` to match S14 cards |
| All relative date phrases ("через N", "задержка N", "сегодня", "завтра", "N дней назад") | §2.5 — only absolute `DD месяц` |
| Word «Только» in filter buttons | Already removed in S11 |
| Name abbreviation rule `Имя Ф.` (§1.3) | §2.2 — full names always |
| `·` separator in `{Name} · 🆕` | §2.1 — just space |
| Single-line layout for two active tracks (§1.5 «один трек = одна строка рядом с именем») | §2.2 — TWO-LINE for ALL contacts with active tracks |

---

## 8. Open items (NEXT SESSION — TBD)

### 8.1 💤 Простаивающие format (RESOLVED — session 2026-05-04)

DECIDED — Variant B+ (two-line + 💤 + статус + domain icon + date, no «short» / no label):

```
11. Лола Турсунова
    ↳ 💤 ❌ 🤒 12 апреля
12. Дилнора Сафарова
    ↳ 💤 ❌ 🥼 8 апреля
13. Камила Исраилова
    ↳ 💤 ❌ 🥼🥼 5 апреля
14. Зулайхо Каримова
    ↳ 💤 ✅ 🌙 5 апреля
15. Айгуль Махмудова
    ↳ 💤 ✅ 🔖 30 марта
16. Лолазон Каримова
    ↳ 💤 ❌ 💉 22 апреля
```

**Format:** `↳ 💤 {status} {domain_icon} {date}`
- `💤` — маркер «карточка вся в простое» (все треки closed/empty, нет active)
- `{status}` — `❌` (negative close) or `✅` (positive close)
- `{domain_icon}` — иконка трека где случилось последнее закрытие (🌙/💊/🥼/🥼🥼/🤒/🔖/💉/🎉)
- `{date}` — дата закрытия (DD месяц)
- **No label** in idle line even for halats — краткость важнее (manager в idle режиме всё равно открывает карточку для деталей)
- **No «short»** per §2.3

**«Последнее закрытие» rule:** если у контакта несколько closed events — берём **самое свежее по дате**.

**Track C cancelled** (`other_cancelled`) → `💤 ❌ 🔖 {date}` even if technically `cancelled` not `failed` — the consolidation simplifies UX (one symbol for negative close regardless of trigger).

### 8.2 Filter presets (RESOLVED — session 2026-05-04)

DECIDED — see §4.6 / §4.7. 6 иконочных фильтров без текста (`🆕` / `🌙💊` / `🥼🤒🧪` / `🔖` / `💉🎉` / `💤`). Дроппнули `📌 На сегодня` (default = no filter) и `🔴 Отказы` (Mode 3+5 удалены, отказники видны через `💤`).

Filter UI = overlay-style (текст списка не меняется при открытии меню). Refresh кнопка сбрасывает фильтр + показывает popup с временем.

### 8.3 New states list-lines (S15 + S16)

Define list-line text for:
- **WAITING_DONOR_VERDICT (S15)** — proposal: `🧪 2-й врач {date}` (already in §6.2 example).
- **ДИФ active (S16 D track)** — proposal: `💉 ДИФ {date}`.
- **ДИФ rescheduled (S16)** — same icon + new date + `«short»` reason on next line.
- **Финал active (S16)** — proposal: `🎉 Финал {date}`.
- **Финал rescheduled (S16)** — same icon + new date + `«short»` reason.

Confirm exact labels.

### 8.4 PriorityGroup hierarchy (RESOLVED — see §3.5)

DECIDED — global order from top to bottom of list:

```
FINAL (1) < DIF (2) < NEW (3) < WAITING_DONOR_VERDICT (4) <
ANALYSES (5) < TREATMENT (6) < WAITING_PERIOD (7) < COKE (8) <
OTHER (9) < IDLE (10)
```

`PriorityGroup` enum updated:
- DROP: `REJECTED`, `NOT_JOINED`
- ADD: `FINAL`, `DIF`, `WAITING_DONOR_VERDICT`
- KEEP: `NEW`, `WAITING_PERIOD`, `ANALYSES`, `TREATMENT`, `COKE`, `OTHER`, `IDLE`

Group assignment rule + within-contact track ordering — see §3.6 and §3.7.

### 8.5 Group-of-tracks priority for list exclusivity

§3 says "C dominates A/B/D in list", "D dominates A/B (except A coke is allowed parallel)". Need to formalize the priority function:

```
def list_visible_tracks(card) -> list[TrackKind]:
    if card.track_c.kind == OTHER_ACTIVE:
        return [TRACK_C]
    visible = []
    if card.track_d.kind in {DIF_ACTIVE, DIF_RESCHEDULED, FINAL_ACTIVE, FINAL_RESCHEDULED}:
        visible.append(TRACK_D)
        # D + A coke parallel is allowed
        if card.track_a.kind == COKE_ACTIVE:
            visible.insert(0, TRACK_A)  # show coke first
        return visible
    # No C, no D → A and B (parallel allowed)
    if card.track_a.kind in {WAITING_PERIOD, COKE_ACTIVE}:
        visible.append(TRACK_A)
    if card.track_b.kind in {ANALYSIS_ACTIVE, TREATMENT_ACTIVE, WAITING_DONOR_VERDICT}:
        visible.append(TRACK_B)
    return visible
```

To confirm.

---

## 9. Affected files (preview)

```
docs/potential/potential-list-ui.md            # Rewritten end-to-end (§7 deletions + §2-§6 new)
potential/services/track_state/priority.py     # PriorityGroup enum + compute_priority_group (drop REJECTED/NOT_JOINED, add DIF/FINALE/WAITING_DONOR_VERDICT)
potential/services/track_state/sort_key.py     # Group order tuple updated
potential/services/track_state/filter_migration.py  # Drop rejected/not_joined → finals mapping
potential/features/potential_pipeline/render/list_view.py    # 5-per-page, two-line layout, ↳ marker
potential/features/potential_pipeline/render/list_line_*.py  # Refactor — single function per track returns list[str] (multi-line for short)
potential/features/potential_pipeline/render/idle_line.py    # 💤 format per §8.1 decision
potential/features/potential_pipeline/render/final_line.py   # Delete (no more REJECTED/NOT_JOINED groups)
potential/features/potential_pipeline/render/name_format.py  # format_full_name (no abbreviation) — replaces existing abbreviation logic
potential/features/potential_pipeline/render/relative_date.py # Delete or keep only absolute path; remove "через N дней" etc.
potential/features/potential_pipeline/templates/list.py      # Header unchanged, drop empty_state for rejected
potential/features/potential_pipeline/templates/period_templates.py    # List-line templates trimmed to absolute date format
potential/features/potential_pipeline/templates/analysis_templates.py  # Same — drop overdue verbal markers
potential/features/potential_pipeline/templates/track_c.py             # Drop verbal phrasings
potential/features/potential_pipeline/templates/list_lines_finale.py   # NEW — Track D list-lines
potential/features/potential_pipeline/templates/list_lines_donor.py    # NEW — S15 donor verdict list-line
potential/features/potential_pipeline/handlers/list.py                 # Adjust page-size constant (10 → 5)
potential/common/constants.py                                          # PAGE_SIZE 10 → 5
potential/repositories/redis_potential_session.py                      # Filter migration table updated (drop rejected/not_joined)
tests/potential/features/potential_pipeline/render/test_list_view.py   # Rewrite — 5-per-page, two-line, no relative dates
tests/potential/features/potential_pipeline/test_drift_locks_s19.py    # NEW — drift-lock per §10
```

---

## 10. Drift-locks

| ID | Contract | Test |
|----|----------|------|
| DL-S18-1 | List-line templates emit only absolute dates `DD месяц` (no «через», «задержка», «N дней назад») | source-grep templates files for forbidden phrases |
| DL-S18-2 | Track C list-line uses `🔖`, never `💭` | source-grep |
| DL-S18-3 | `format_full_name` returns name verbatim from DB (no `Ф.` abbreviation pattern) | unit + property tests |
| DL-S18-4 | `PAGE_SIZE = 5` | constant assertion |
| DL-S18-5 | `list_visible_tracks` exclusivity rules per §3 | parametrized table-test for every combo of A/B/C/D states |
| DL-S18-6 | No `CardMode.REJECTED` / `CardMode.NOT_JOINED` references in list code | source-grep |

---

## 11. Workflow

1. This design doc commits as initial scope.
2. Open items (§8) resolved in next session — append to this doc.
3. Once all §8 items decided → `/clear` + write implementation plan via `superpowers:writing-plans` per `development-plan.md §3.1` + §2.1/§2.2 skill review.
4. Implementation plan → `docs/plans/2026-05-04-phase-s18.md`.
5. Implement in main context (no subagents per §3.1).
6. Post-work cycle per §3.2.

---

## 12. Sequencing relative to other phases

S18 depends on:
- **S14** (track-line format on cards, icon table, full-text «short» — list inherits the format).
- **S15** (`WAITING_DONOR_VERDICT` state must exist before list can render its list-line).
- **S16** (Track D Track D `ДИФ` / `Финал` states must exist before list can render their list-lines).

Recommended order: **S14 → S15 → S16 → S17 → S18**.

S18 is the LAST of the card/list overhaul cluster — it polishes the list once all the new states are in place.
