# Candidate list — trainee UI

> **Audience.** The reader is a manager (trainee) who works in a Telegram bot. She presses buttons, sees cards, popups and lists. She does NOT know about code, databases, Redis or FSM. When the AI bot answers questions based on this document:
> - Explain through what trainee SEES: buttons, screens, icons, texts.
> - Technical details in this file are for answer accuracy — trainee should never see them.
> - **Answer language = question language.** The manager may write in Russian, Uzbek, Kazakh, Ukrainian or any other language. The AI bot responds in the same language as the question.

Trainee sees the candidate list in the `💎 Потенциальные` tab. The screen always shows one message that is redrawn on every action (page change, filter, opening a card). Tabs at the top: `[📞 Обзвон] [· 💎 Потенциальные ·]`.

A contact is visible in the list when **all three** conditions are met:
1. `assigned_to = telegram_id trainee` — assigned to this trainee
2. `status IN ('hot', 'warm')` — active status
3. `pipeline_added_at IS NOT NULL` — was added to the pipeline

**How a contact enters the list (3 ways):**
- Trainee presses `🟢 Хочет в программу` after a call → status = `hot`, assigned_to = trainee
- Trainee presses `💬 Думает` after a call → status = `warm`, assigned_to = trainee
- Trainee adds a contact manually via Mini App (➕) → status = `assigned`, assigned_to = trainee

In all cases the bot writes an `added_to_pipeline` event and sets `pipeline_added_at`. The contact appears as 🆕.

**How a contact leaves the list (4 ways):**
- `🟢 Попала в программу` → status = `in_program` (not hot/warm → disappears)
- `🗑 В архив` → contact moved to `contacts_trash` (physically removed from table)
- `↩️ В обзвон` → assigned_to = NULL (condition 1 not met → disappears)
- Reassignment to another trainee (owner via SQL) → assigned_to ≠ trainee

**How to open the list:** switch to `[💎 Потенциальные]` tab from Обзвон, or `/start` (recreates anchor + main message).

---

## 1. List screen

```
<b>🗓 пт, 23 мая</b>  <b>5/28</b>
┈┈┈┈┈┈┈┈┈┈┈┈

1. <b>Дилнора</b> 🆕
2. <b>Зарема</b> 🆕
3. ⚠️ <b>Шахноза Х.</b>
   ↳ 🌙 12 мая через 5 дн.
   <blockquote expandable>перенесли из-за болезни</blockquote>
4. <b>Гульнара К.</b>
   ↳ 💊 22 мая 5/21
5. <b>Камила И.</b>
   ↳ 🧪 20 мая через 2 дн.

[1][2][3][4][5]
[⏮][◀] 1/6 [🧪 ▶][⏭]
[🎯 Фильтр] [🔄 Обновить]
[🔍 Поиск]
```

### 1.1. Header

`<b>🗓 {weekday}, {day} {month}</b>  <b>{shown}/{total}</b>` + separator `┈` × 12.
- No filter/search: `shown = total` (all contacts).
- With filter: `shown = filtered_count`, `total = total_unfiltered`.
- With search: `shown = matched_count`, `total = total_unfiltered`.

Weekdays — RU: пн/вт/ср/чт/пт/сб/вс. UZ: dush/sesh/chor/pay/juma/shan/yak.

### 1.2. Row format

**New (🆕):** `{N}. <b>{Name}</b> 🆕`
**With track:** `{N}. <b>{Name}</b>` + `   ↳ {track_line}` + blockquotes.
**Idle (💤):** `{N}. <b>{Name}</b>` + `   ↳ 💤 {status} {icon} {date}`.
- Name in bold (`<b>`), HTML-escaped. No name: `<b>без имени</b>` / `<b>ismsiz</b>`.
- `⚠️` before name if any track is overdue.
- **One `↳` line** — the highest-priority track (§2.1), with treatment demotion (§2.4). No second `↳` line.
- **Blockquotes** — `<blockquote expandable>` for full text (`full_ru`/`full_uz`), HTML-escaped:
  - Main track text → no icon prefix.
  - Treatment (🤒), if demoted (§2.4) → with icon `🤒`.
  - Other secondary tracks (not treatment) → NOT shown in blockquote.
  - If a track has no `full_ru`/`full_uz` → no blockquote.

**Example — two active tracks (flight + treatment, flight rescheduled):**
```
3. <b>Камила И.</b>
   ↳ ✈️ 25 мая через 18 дн.
   <blockquote expandable>перенесли на следующую неделю</blockquote>
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```
✈️ FINAL (priority 1) > 🤒 TREATMENT (priority 3) → flight in `↳`, treatment only in blockquote.

**Example — one track without text:**
```
4. <b>Гульнара К.</b>
   ↳ 💊 22 мая 5/21
```
No `full_ru` → no blockquote.

### 1.3. Name abbreviation

| In DB | In list |
|---|---|
| `Дилнора` | `Дилнора` |
| `Гульнара Каримова` | `Гульнара К.` |
| `Камила Исраилова Болатовна` | `Камила И. Б.` |

One word → full. Two+ words → first in full, rest abbreviated to first letter + dot.
On the card — full name (see `main-card.md`).

### 1.4. Month abbreviations

Only in `↳` lines of the list. Header and card use full month names.

| RU | янв. | фев. | мар. | апр. | мая | июн. | июл. | авг. | сен. | окт. | ноя. | дек. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UZ | yan. | fev. | mar. | apr. | may | iyn. | iyl. | avg. | sen. | okt. | noy. | dek. |

`мая` / `may` — no dot (already short). Year added only if different from current.

### 1.5. Relative date format

All active track `↳` lines use a single format:

| Condition | RU | UZ |
|---|---|---|
| target > today | `{icon} {date} через {N} дн.` | `{icon} {date} {N} k. keyin` |
| target == today | `{icon} сегодня` | `{icon} bugun` |
| target < today | `{icon} {date} ⚠️ {N} дн. назад` | `{icon} {date} ⚠️ {N} k. oldin` |

Closed tracks do not appear in list `↳` — they are only visible in idle rows (§1.7) and on the card (see `main-card.md`).

### 1.6. Track line format catalog

**🌙 Period (WAITING):**
`🌙 12 мая через 5 дн.` / `🌙 сегодня` / `🌙 5 мая ⚠️ 2 дн. назад`
Blockquote: if `full_ru`/`full_uz` exists (after rescheduling).

**💊 Coke (ACTIVE):**
`💊 22 мая 5/21` — course day / 21. Overdue: `💊 22 мая 21/21 ⚠️ 4 дн. назад`.
Counter: `min(coke_day, 21) / 21`. In the list the denominator is **always 21** (even with extensions). In idle (§1.7) the denominator accounts for extensions: `21 × (1 + extension_count)`.
Blockquote: if `full_ru`/`full_uz` exists.

**Track A priority in list:** coke ACTIVE is shown before period WAITING (if both active).

**🧪 Analyses (ANALYSIS_ACTIVE, substage != doctor_1st_waiting):**
`🧪 20 мая через 2 дн.` / `🧪 сегодня` / `🧪 20 мая ⚠️ 3 дн. назад`
Blockquote: only if `extension_count > 0` (was rescheduled).

**🥼 Doctor 1st (ANALYSIS_ACTIVE, substage == doctor_1st_waiting):**
`🥼 15 мая 3 дн. назад`
No blockquote.

**🤒 Treatment (TREATMENT_ACTIVE):**
`🤒 12 мая через 5 дн.` / `🤒 сегодня` / `🤒 12 мая ⚠️ 2 дн. назад`
Blockquote: if `full_ru`/`full_uz` exists.

**🥼🥼 Donor verdict (WAITING_DONOR_VERDICT):**
`🥼🥼 28 мая через 10 дн.`
Blockquote: if `donor_full_ru`/`donor_full_uz` exists.

**🔖 Other (OTHER_ACTIVE):**
`🔖 30 мая через 23 дн.` / `🔖 сегодня` / `🔖 30 мая ⚠️ 5 дн. назад`
Blockquote: always (task description).

**💉 DIF (dif_phase == rescheduled):**
`💉 14 мая через 7 дн.`
Blockquote: if `dif_full_ru`/`dif_full_uz` exists (after rescheduling).

**✈️ Flight (flight_phase == rescheduled):**
`✈️ 25 мая через 18 дн.`
Blockquote: if `flight_full_ru`/`flight_full_uz` exists (after rescheduling).

### 1.7. Idle row (💤)

Contact with no active tracks (all EMPTY/CLOSED, not NEW):

`💤 {status_icon} {domain_icon} {date}` + optional blockquote + optional coke counter.

**status_icon** — outcome of the last closed track:
| Outcome | Icon | When |
|---|---|---|
| CLOSED_SUCCESS | ✅ | Successful completion (analyses ok, coke finished, treatment done) |
| Doctor (🥼/🥼🥼) negative | 🔴 | Doctor rejection — 1st or 2nd doctor. Not the same as ❌ |
| All other negative | ❌ | Trainee cancellation: no-show, stopped coke, cancelled other |

**domain_icon** — icon of the most recently closed track (by `closed_at` desc): 🌙/💊/🧪/🤒/🥼/🥼🥼/🔖/💉/✈️.

**Coke counter** — if domain_icon == 💊 and `coke_total_days > 0`: appended `{coke_total_days}/{21 × (1 + extension_count)}`.
- No extensions: `16/21` (stopped on day 16 of 21).
- With 1 extension: `30/42` (took 30 days out of 42).

**Expandable text (accordion ▶) (S51):** shown for ALL close outcomes — both ✅ success and ❌ failure — whenever the trainee wrote a reason during the flow. Previously hidden for ✅; now visible so the trainee can review what happened even on successful closes. If no text was entered, no accordion appears.

Examples:
```
↳ 💤 ✅ 🧪 20 апр.                        ← analyses ok, no reason text entered → no accordion
↳ 💤 ✅ 💊 15 мая 21/21                   ← coke finished with reason text
   <blockquote expandable>Экзамены.</blockquote>
↳ 💤 ❌ 🌙 12 апр.                        ← period cancelled
   <blockquote expandable>не хочет ждать</blockquote>
↳ 💤 🔴 🥼 25 апр.                        ← 1st doctor rejected (global stop)
   <blockquote expandable>не подходит по весу</blockquote>
↳ 💤 🔴 🥼🥼 28 апр.                      ← 2nd doctor rejected (program → Сурмама)
   <blockquote expandable>не подходит по гормонам</blockquote>
↳ 💤 ❌ 💊 5 мая 16/21                    ← stopped coke on day 16
   <blockquote expandable>тошнота</blockquote>
↳ 💤 ❌ 💊 5 мая 30/42                    ← stopped after extension (30 of 42)
   <blockquote expandable>головокружение</blockquote>
```

### 1.8. Track visibility in list

All active tracks are visible simultaneously:
- **A**: period WAITING or coke ACTIVE
- **B**: ANALYSIS_ACTIVE, TREATMENT_ACTIVE, WAITING_DONOR_VERDICT
- **C**: OTHER_ACTIVE
- **D**: dif rescheduled or flight rescheduled

If 2+ active — one in `↳` line (highest priority, with treatment demotion §2.4). Treatment (🤒) when other tracks exist is shown only in `<blockquote expandable>` with icon. Other secondary tracks (not treatment) are not shown. Track C exclusivity (blocks starting others) is enforced at the card button level (see `main-card.md`), not at the list level.

### 1.9. When ⚠️ appears before the name

`⚠️` before name (`⚠️ <b>Name</b>`) if **at least one** track is overdue:

| Track | Overdue condition |
|---|---|
| 🌙 Period | `expected < today` |
| 💊 Coke | `coke_day > 21` |
| Track B | `overdue_days > 0` |
| 🔖 Other | `overdue_days > 0` |
| ✈️ Flight | `flight_date < today` |
| 💉 DIF | `dif_date < today` |

---

## 2. Sorting and grouping

### 2.1. 11 priority groups (top to bottom)

| # | Group | Icon | Condition |
|---|---|---|---|
| 0 | NEW | 🆕 | Contact added to pipeline but trainee hasn't assigned anything yet (no period, no analyses, no other). First assignment removes 🆕. Re-adding (after return to queue) makes her 🆕 again. |
| 1 | FINAL | ✈️ | flight_phase == rescheduled |
| 2 | DIF | 💉 | dif_phase == rescheduled |
| 3 | TREATMENT | 🤒 | track_b.kind == TREATMENT_ACTIVE |
| 4 | DOCTOR_1ST | 🥼 | track_b.substage == doctor_1st_waiting |
| 5 | DOCTOR_2ND | 🥼🥼 | track_b.kind == WAITING_DONOR_VERDICT |
| 6 | ANALYSES | 🧪 | track_b.kind == ANALYSIS_ACTIVE (not doctor) |
| 7 | COKE | 💊 | coke.kind == ACTIVE |
| 8 | WAITING_PERIOD | 🌙 | period.kind == WAITING |
| 9 | OTHER | 🔖 | track_c.kind == OTHER_ACTIVE |
| 10 | IDLE | 💤 | all tracks EMPTY/CLOSED |

One contact = one group (highest-priority active track). No group headers — category is identified by the icon in the row.

### 2.2. Within-group sorting

- **Active tracks** (TREATMENT, DOCTOR, ANALYSES, COKE, PERIOD, OTHER, DIF, FINAL): by date of the main track event. Overdue first (oldest on top), then upcoming (today → tomorrow → in N days).
- **NEW**: by `pipeline_added_at` desc (newest additions first).
- **IDLE**: by `pipeline_added_at` desc. Track close date does **not** affect position — whoever entered the pipeline more recently is higher.
- Tie-breaker for all: `-pipeline_added_at`, `-id`.

### 2.3. Track promotion with filter

Without filter — main track determined by base priority (§2.1) with treatment demotion (§2.4). With filter — the matched track becomes main (goes into `↳`), but treatment still demotes even when filter matches Track B:
```
Filter [💊🌙] + contact with 💊 coke + 🤒 treatment:
   ↳ 💊 23 мая 6/21                              ← coke main (treatment demoted §2.4)
   <blockquote expandable>🤒 антибиотики</blockquote>  ← treatment in blockquote

Same contact without filter:
   ↳ 💊 23 мая 6/21                              ← coke main (treatment demoted)
   <blockquote expandable>🤒 антибиотики</blockquote>
```

### 2.4. Treatment demotion (S50)

Treatment (🤒) has special behavior in the list:
- **Only** active track → main line `↳ 🤒` as usual, blockquote with `full_ru` (no icon).
- **Other** active tracks present → treatment drops out of main line priority, next track becomes main. Treatment shown as `<blockquote expandable>🤒 {full_ru}</blockquote>` after main track's blockquote (only if `full_ru`/`full_uz` non-empty).
- Other secondary tracks (not treatment) are **not shown** in blockquote.
- Rule applies on all list screens (no filter, any filter, including `🤒🥼🧪`).
- Card, filter sort, and `⚠️` are not affected.

**Treatment alone — main line (no demotion):**
```
1. <b>Саида</b>
   ↳ 🤒 3 июн. через 11 дн.
   <blockquote expandable>антибиотики 2 недели</blockquote>
```

**Treatment + coke (coke has no text):**
```
2. <b>Камила</b>
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```
Coke becomes main. Treatment in blockquote with 🤒 icon.

**Treatment + coke (coke has text after extension):**
```
3. <b>Камила</b>
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>начала со 2го дня</blockquote>
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```
Two blockquotes: coke's text (no icon), then treatment's text (🤒 icon).

**Treatment + flight (flight wins, coke invisible):**
```
4. <b>Гавхар</b>
   ↳ ✈️ 15 июн. через 23 дн.
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```
FINAL(1) > TREATMENT(3). Coke (if active) is invisible — not treatment, not shown.

**Treatment without full_ru + coke — treatment invisible:**
```
5. <b>Матлюба</b>
   ↳ 💊 8 июн. 5/21
```
Treatment has no text → no blockquote. Only coke visible.

**Coke + period (no treatment) — no secondary blockquotes:**
```
6. <b>Рано</b>
   ↳ 💊 8 июн. 5/21
```
Period is not treatment → not shown in blockquote. Only main track visible.

**Treatment overdue + coke — ⚠️ still works:**
```
7. ⚠️ <b>Матлюба</b>
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>🤒 воспаление</blockquote>
```
⚠️ because treatment is overdue. Treatment in blockquote (demoted).

---

## 3. Filter

### 3.1. Filter menu (overlay)

Pressing `[🎯 Фильтр]` changes **only the keyboard** (list text stays):

```
[1][2][3][4][5]
[⏮][◀] 1/6 [▶][⏭]
[🆕]    [💊🌙]   [🤒🥼🧪]
[🔖]    [✈️💉]   [💤]
[◀ Назад] [🗑 Сбросить]
```

| Button | Category | Who appears here |
|---|---|---|
| `🆕` | NEW | Contacts just added to the pipeline (fresh cycle, no actions yet) |
| `💊🌙` | TRACK_A | Contacts whose highest-priority active track is period or coke |
| `🤒🥼🧪` | TRACK_B | Contacts whose highest-priority active track is analyses, doctor, or treatment |
| `🔖` | TRACK_C | Contacts whose highest-priority active track is Другое |
| `✈️💉` | TRACK_D | Contacts whose highest-priority active track is DIF or flight |
| `💤` | IDLE | No active tracks, not new |

**One contact = one filter (S51).** A contact with multiple active tracks appears in exactly ONE filter — the one matching the most urgent track. This prevents duplicates across filters.

Priority from highest to lowest:
| Priority | Track | Filter |
|---|---|---|
| 1 | ✈️ Flight (in program) | `✈️💉` Track D |
| 2 | 💉 DIF | `✈️💉` Track D |
| 3 | 🤒 Treatment | `🤒🥼🧪` Track B |
| 4 | 🥼 1st doctor | `🤒🥼🧪` Track B |
| 5 | 🥼🥼 2nd doctor | `🤒🥼🧪` Track B |
| 6 | 🧪 Analyses | `🤒🥼🧪` Track B |
| 7 | 💊 Coke | `💊🌙` Track A |
| 8 | 🌙 Period | `💊🌙` Track A |
| 9 | 🔖 Другое | `🔖` Track C |

**Example:** contact has flight + treatment + coke active simultaneously → appears ONLY in `✈️💉` (flight has priority 1). She does NOT appear in `🤒🥼🧪` or `💊🌙`.

**Sub-filter exclusion in Track A:** when both coke and period are active, the 🌙 sub-filter excludes that contact (shows in 💊 sub-filter only, because coke has higher priority).

### 3.2. Filter button colors

| Color | When |
|---|---|
| 🔵 primary | Normal, not active |
| 🟢 success | Active filter |
| 🔴 danger | Category with 0 contacts / `🗑 Сбросить` when no filter active |

### 3.3. Filter popup texts

| Case | RU | UZ |
|---|---|---|
| Category has 0 contacts | `Нет кандидаток в этой категории` | `Bu kategoriyada nomzod yo'q` |
| Reset without filter | `Нечего сбрасывать` | `Tashlab yuborish uchun hech narsa yo'q` |
| Sub-filter already active | `Этот подфильтр уже выбран` | `Bu kichik filtr allaqachon tanlangan` |
| Reset successful | `✅ Фильтр сброшен` | `✅ Filtr tashlab yuborildi` |
| Pipeline empty | `Список пуст — нечего фильтровать` | `Ro'yxat bo'sh — filtrlash uchun hech narsa yo'q` |

### 3.4. Sub-filters (Level 2)

Multi-icon categories have sub-filters. Tap on category → Level 1 (both subgroups). Tap on specific icon → Level 2 (one subgroup).

| Category | Sub-filters |
|---|---|
| `💊🌙` TRACK_A | `💊` coke (ACTIVE), `🌙` period (WAITING) |
| `🤒🥼🧪` TRACK_B | `🤒` treatment, `🥼` doctor (1st waiting or donor verdict), `🧪` analyses, `🥼🥼` donor |
| `✈️💉` TRACK_D | `✈️` flight (rescheduled), `💉` dif (rescheduled) |

Level 2 keyboard (example: TRACK_A, coke selected):
```
[1][2][3]
[⏮][◀] 1/2 [▶][⏭]
[💊🟢] [🌙🔵]
[◀ Назад] [🗑 Сбросить]
```

Single-icon categories (`🆕`, `🔖`, `💤`) have no sub-filters.

### 3.5. Back navigation — 3 levels

| From | What `[◀ Назад]` does | What trainee sees |
|---|---|---|
| Level 2 (sub-filter active, e.g. 💊 within 💊🌙) | Clears both filter and sub-filter (S51) | 6-category overlay (🆕 / 💊🌙 / 🤒🥼🧪 / 🔖 / ✈️💉 / 💤) with full unfiltered list |
| Level 1 (filter active, no sub-filter, e.g. 💊🌙) | Clears filter | Same 6-category overlay with full unfiltered list |
| No filter | Hides overlay | Main list without filter buttons |

`[🗑 Сбросить]` at any level: remove everything → main list.

### 3.6. Filter button on the main list

| State | Label | Color |
|---|---|---|
| No filter | `🎯 Фильтр` / `🎯 Filtr` | 🔵 primary |
| Filter without sub-filter | `🎯 ✈️💉` (category icons) | 🟢 success |
| Filter + sub-filter | `🎯 ✈️` (sub-filter icon) | 🟢 success |

### 3.7. Filter-dependent sorting

With filter — sorting by subgroups. Icon order on the button (L→R) = subgroup order (top→bottom):

| Filter | Subgroups (top→bottom) |
|---|---|
| `💊🌙` | 💊 coke → 🌙 period |
| `🤒🥼🧪` | 🤒 treatment → 🥼 doctor 1st → 🥼🥼 donor → 🧪 analyses |
| `✈️💉` | ✈️ flight → 💉 DIF |
| `🆕` / `🔖` / `💤` | single group |

Tie-breaker: `-pipeline_added_at`, `-id`.

---

## 4. Search

Button `[🔍 Поиск]` / `[🔍 Qidiruv]` — separate row below filter.

### 4.1. Search overlay

```
[1][2][3]
[⏮][◀] 1/1 [▶][⏭]
[🔍 «Камила» 🟢]
[◀ Назад] [🗑 Сбросить]
```

- Trainee presses `[🔍 Поиск]` → popup hint: `Введи слово в чат для поиска` / `Qidirish uchun chatga so'z yozing`.
- Trainee types a word in chat → bot deletes her message → filters by name (substring search, case-insensitive).
- Max 20 characters. Popup `⚠️ Поиск максимум 20 символов` / `⚠️ Qidiruv maksimum 20 belgi` if exceeded.
- `[🗑 Сбросить]` clears query. Popup: `✅ Поиск сброшен` / `✅ Qidiruv tashlab yuborildi`. If no query: `Нечего сбрасывать` / `Tashlab yuborish uchun hech narsa yo'q`.
- `[◀ Назад]` → main list (query stays active).

### 4.2. Search button colors

| State | Color | Label |
|---|---|---|
| On list, search NOT open | 🔵 primary | `🔍 Поиск` |
| Inside search overlay, no query | ⚪ default | `🔍 Поиск` |
| Query entered, >0 results | 🟢 success | `🔍 «{query}»` |
| Query entered, 0 results | 🔴 danger | `🔍 «{query}»` |

Zero results text: `<b>«Ничего не найдено»</b>` / `<b>«Hech narsa topilmadi»</b>`.

### 4.3. Mutual exclusion

Opening search → resets filter. Opening filter → resets search. `[🔄 Обновить]` resets both.

---

## 5. Pagination

### 5.1. Page size

5 contacts per page.

### 5.2. Pagination buttons

```
[⏮][◀] 1/6 [🧪 ▶][⏭]
```

| Button | Neighbour icon | Color |
|---|---|---|
| `⏮` | none | 🟢 success / 🔴 danger (first page) |
| `◀` | icon of the last card on previous page | 🟢 / 🔴 |
| `N/M` | none | no color (informational). Click → popup `Страница N из M` / `M dan N-sahifa` |
| `▶` | icon of the first card on next page | 🟢 / 🔴 |
| `⏭` | none | 🟢 / 🔴 |

### 5.3. Popups on red buttons

| Button | RU | UZ |
|---|---|---|
| `⏮` red | `Вы на первой странице` | `Birinchi sahifadasiz` |
| `◀` red | `Это первая страница` | `Bu birinchi sahifa` |
| `▶` red | `Это последняя страница` | `Bu oxirgi sahifa` |
| `⏭` red | `Вы на последней странице` | `Oxirgi sahifadasiz` |

### 5.4. Card selection buttons

```
[1][2][3][4][5]
```

Blue (`primary`). Pressing → main message redrawn as contact card (see `main-card.md`).
Card selection + pagination are visible on ALL screens (list, filter overlay, search overlay) — always when there are records. Empty list hides both rows.

Each screen uses its own callback prefix: `lp:` (list), `fp:` (filter), `sp:` (search).

---

## 6. Empty states

### 6.1. By filter category

| Category | RU | UZ |
|---|---|---|
| NEW | `🆕 Новых нет` | `🆕 Yangilari yo'q` |
| TRACK_A | `🌙 Нет активных циклов` | `🌙 Faol sikllar yo'q` |
| TRACK_B | `🧪 Нет активных анализов или лечения` | `🧪 Faol tahlillar yoki davolanish yo'q` |
| TRACK_C | `🔖 Никто не в «Другое»` | `🔖 Hech kim «Boshqa» da emas` |
| TRACK_D | `💉 Нет активных ДИФ или финалов` | `💉 Faol DIF yoki finallar yo'q` |
| IDLE | `💤 Никто не простаивает` | `💤 Hech kim bo'sh turmagan` |

### 6.2. Pipeline completely empty

```
📋 Потенциальные

Пока нет кандидаток.
Закончи обзвон — они появятся здесь.
```

### 6.3. Search with no results

`<b>«Ничего не найдено»</b>` / `<b>«Hech narsa topilmadi»</b>`.

---

## 7. Other buttons

### 7.1. Refresh

`[🔄 Обновить]` / `[🔄 Yangilash]` — 🔵 primary. Redraws with fresh data from DB. **Resets filter, search and page** (returns to full list, page 1). Popup: `✅ Обновлено {HH:MM}` / `✅ Yangilandi {HH:MM}`.

### 7.2. Return from card

`[◀ К списку]` → list with saved filter/search/page from session. Page-clamp: `page = min(page, total_pages)`.

---

## 8. Switching to Обзвон

Two tabs at the top: `[📞 Обзвон]` and `[💎 Потенциальные]`. Trainee can switch to Обзвон **only when on the list** (not inside a card).

**When allowed:** trainee sees the list (or filter, or search) → `📞 Обзвон` button is blue → pressing switches to the call screen.

**When blocked:** trainee opened a contact card (or subcard, or text input flow) → `📞 Обзвон` button is red → pressing shows popup:
- RU: `Сначала вернитесь на список`
- UZ: `Avval ro'yxatga qayting`

To switch — first press `[◀ К списку]` or `[◀ Назад]`, return to the list, then switch tab.

**If tab already active** (pressing 💎 when already on 💎) → popup:
- RU: `Эта вкладка уже активна`
- UZ: `Bu tab allaqachon faol`

Technical detail: blocking is determined by `opened_contact_id is not None` in the session.

---

## 9. What is saved between screens

Filter, search query and page number are saved when trainee opens a card and comes back. `/start` resets everything. The `[🔄 Обновить]` button also resets filter, search and page.
