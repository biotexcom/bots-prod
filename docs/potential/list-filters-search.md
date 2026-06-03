---
name: potential-list-filters-search
description: Use for the list controls — the 🎯 filter menu and its sub-filters, button colours and popups, 🔍 search, pagination, empty-category messages, 🔄 refresh, switching to Обзвон, and what page/filter/search is kept when returning from a card.
---

# Candidate list — filter, search, pagination, navigation

> **!! STRICT RULE !!**
> This document describes ONLY what the trainee sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

This skill covers the controls around the list. For how a row reads see **potential-list**; for the sort order and priority groups see **potential-list-sorting**.

---

## 1. Filter

### 1.1. Filter menu (overlay)

Pressing `[🎯 Фильтр]` changes **only the keyboard** (list text stays):

```
[1][2][3][4][5]
[⏮][◀] 1/6 [▶][⏭]
[🆕]    [💊🌙]   [🤒🥼🧪]
[🔖]    [✈️💉]   [💤]
[◀ Назад] [🗑 Сбросить]
```
Text buttons (RU / UZ): `◀ Назад` / `◀ Orqaga` · `🗑 Сбросить` / `🗑 Tashlab yuborish`. The category buttons (`🆕`, `💊🌙`, `🤒🥼🧪`, `🔖`, `✈️💉`, `💤`) and the row of numbers / arrows are emoji-only — identical in both languages.

| Button | Who appears here |
|---|---|
| `🆕` | Contacts just added to the pipeline (fresh cycle, no actions yet) |
| `💊🌙` | Contacts whose highest-priority active action is 🌙 period or 💊 coke |
| `🤒🥼🧪` | Contacts whose highest-priority active action is 🧪 analyses, 🥼 doctor, 🤒 treatment, or 🥼🥼 donor |
| `🔖` | Contacts whose highest-priority active action is 🔖 Другое |
| `✈️💉` | Contacts whose highest-priority active action is 💉 DIF or ✈️ flight |
| `💤` | No active actions, not new |

**Why the filter only swaps the keyboard:** the list text the trainee is reading stays in place while she picks a category, so the screen never jumps — the buttons turn into a filter menu and back, and the same single message is reused.

**One contact = one filter.** A contact with multiple active actions appears in exactly ONE filter — the one matching the most urgent action. This prevents duplicates across filters.

Priority from highest to lowest:
| Priority | Action | Filter button |
|---|---|---|
| 1 | ✈️ Flight | `✈️💉` |
| 2 | 💉 DIF | `✈️💉` |
| 3 | 🥼🥼 Doctor 2nd | `🤒🥼🧪` |
| 4 | 🥼 Doctor 1st | `🤒🥼🧪` |
| 5 | 🤒 Treatment | `🤒🥼🧪` |
| 6 | 🧪 Analyses | `🤒🥼🧪` |
| 7 | 💊 Coke | `💊🌙` |
| 8 | 🌙 Period | `💊🌙` |
| 9 | 🔖 Другое | `🔖` |

**Why one contact lands in exactly one filter:** if a woman with three active actions showed up under three categories, the counts would not add up and the trainee could act on the same person twice. Placing her only under her most urgent action keeps each category a clean, non-overlapping worklist.

**Example:** contact has ✈️ flight + 🤒 treatment + 💊 coke active simultaneously → appears ONLY in `✈️💉` (flight has priority 1). She does NOT appear in `🤒🥼🧪` or `💊🌙`.

**Sub-filter exclusion for 💊🌙:** when both 💊 coke and 🌙 period are active, the 🌙 sub-filter excludes that contact (shows in 💊 sub-filter only, because coke has higher priority).

**Treatment yielding in sub-filter:** when 🤒 treatment + another action like 🧪 analyses are both active, the candidate appears in the other action's sub-filter (🧪), NOT in 🤒. Treatment yielding applies to sub-filters the same way it applies to the main list (see potential-list-sorting).

### 1.2. Filter button colors

| Color | When |
|---|---|
| 🔵 primary | Normal, not active |
| 🟢 success | Active filter |
| 🔴 danger | Category with 0 contacts / `🗑 Сбросить` when no filter active |

**Why a category with nobody in it turns red:** the red colour tells the trainee at a glance that tapping it would show an empty screen, so she does not waste a tap. The same red on `🗑 Сбросить` when no filter is set signals there is nothing to reset.

### 1.3. Filter popup texts

| Case | RU | UZ |
|---|---|---|
| Category has 0 contacts | `Нет кандидаток в этой категории` | `Bu kategoriyada nomzod yo'q` |
| Reset without filter | `Нечего сбрасывать` | `Tashlab yuborish uchun hech narsa yo'q` |
| Sub-filter already active | `Этот подфильтр уже выбран` | `Bu kichik filtr allaqachon tanlangan` |
| Reset successful | `✅ Фильтр сброшен` | `✅ Filtr tashlab yuborildi` |

### 1.4. Sub-filters (Level 2)

Multi-icon categories have sub-filters. Tap on category → Level 1 (both subgroups). Tap on specific icon → Level 2 (one subgroup).

| Category | Sub-filters |
|---|---|
| `💊🌙` | `💊` coke, `🌙` period |
| `🤒🥼🧪` | `🥼🥼` donor, `🥼` doctor 1st, `🤒` treatment, `🧪` analyses |
| `✈️💉` | `✈️` flight, `💉` DIF |

Level 2 keyboard (example: 💊🌙, coke selected):
```
[1][2][3]
[⏮][◀] 1/2 [▶][⏭]
[💊🟢] [🌙🔵]
[◀ Назад] [🗑 Сбросить]
```
Text buttons (RU / UZ): `◀ Назад` / `◀ Orqaga` · `🗑 Сбросить` / `🗑 Tashlab yuborish`. `[💊🟢] [🌙🔵]` are emoji-only (the colour dot shows which sub-filter is active).

Single-icon categories (`🆕`, `🔖`, `💤`) have no sub-filters.

### 1.5. Back navigation — 3 levels

`[◀ Назад]` goes back one level. **Never resets the filter.** All active filters stay green.

| From | What `[◀ Назад]` does | What trainee sees |
|---|---|---|
| Level 2 (sub-filter screen) | Goes back to Level 1 | 6-category overlay. Active category button green. List stays filtered (by sub-filter if one was selected, or by category if not). |
| Level 1 (category screen) | Goes back to the list | Main list with filter still active. `🎯` button green. |
| No filter | Hides overlay | Main list without filter buttons |

`[🗑 Сбросить]` — the **only** way to clear a filter. At any level: removes all filters → main unfiltered list.

**Why only 🗑 Сбросить clears the filter:** `[◀ Назад]` is for stepping back through the menu levels without losing the filter the trainee chose — otherwise every step back would silently widen her list. Clearing is therefore a separate, deliberate button so a filter is never dropped by accident.

### 1.6. Filter button on the main list

| State | Label | Color |
|---|---|---|
| No filter | `🎯 Фильтр` / `🎯 Filtr` | 🔵 primary |
| Filter without sub-filter | `🎯 ✈️💉` (category icons) | 🟢 success |
| Filter + sub-filter | `🎯 ✈️` (sub-filter icon) | 🟢 success |

### 1.7. Filter-dependent sorting

With a filter, the list sorts by subgroups in the top→bottom order below. **Note:** for `🤒🥼🧪` this sort order is NOT the same as the sub-filter button order in §1.4 (the buttons read `🥼🥼 🥼 🤒 🧪`, but the list sorts treatment first).

| Filter | Subgroups (top→bottom) |
|---|---|
| `💊🌙` | 💊 coke → 🌙 period |
| `🤒🥼🧪` | 🤒 treatment → 🥼 doctor 1st → 🥼🥼 donor → 🧪 analyses |
| `✈️💉` | ✈️ flight → 💉 DIF |
| `🆕` / `🔖` / `💤` | single group |

Tie-breaker: most recently added first.

---

## 2. Search

Button `[🔍 Поиск]` / `[🔍 Qidiruv]` — separate row below filter.

### 2.1. Search overlay

```
[1][2][3]
[⏮][◀] 1/1 [▶][⏭]
[🔍 «Камила» 🟢]
[◀ Назад] [🗑 Сбросить]
```
Text buttons (RU / UZ): `◀ Назад` / `◀ Orqaga` · `🗑 Сбросить` / `🗑 Tashlab yuborish`. `[🔍 «Камила» 🟢]` shows the active query (`«Камила»` is sample text the trainee typed) — the 🔍 and the colour dot are emoji-only.

- Trainee presses `[🔍 Поиск]` → the search overlay opens (no popup hint).
- Trainee types a word in chat → bot deletes her message → filters by name (substring search, case-insensitive). Leading/trailing spaces are trimmed; sending only spaces clears the search.
- Max 20 characters. Popup `⚠️ Поиск максимум 20 символов` / `⚠️ Qidiruv maksimum 20 belgi` if exceeded.
- `[🗑 Сбросить]` clears query. Popup: `✅ Поиск сброшен` / `✅ Qidiruv tashlab yuborildi`. If no query: `Нечего сбрасывать` / `Tashlab yuborish uchun hech narsa yo'q`.
- `[◀ Назад]` → main list (query stays active).

**Why the bot deletes the typed word:** the search word is a control input, not a chat message — removing it keeps the single list message clean and stops the chat filling with stray search terms.

### 2.2. Search button colors

| State | Color | Label |
|---|---|---|
| On list, search NOT open | 🔵 primary | `🔍 Поиск` |
| Inside search overlay, no query | ⚪ default | `🔍 Поиск` |
| Query entered, >0 results | 🟢 success | `🔍 «{query}»` |
| Query entered, 0 results | 🔴 danger | `🔍 «{query}»` |

Zero results text: `<b>«Ничего не найдено»</b>` / `<b>«Hech narsa topilmadi»</b>`.

### 2.3. Mutual exclusion

Opening search → resets filter. Opening filter → resets search. `[🔄 Обновить]` resets both.

**Why search and filter are mutually exclusive:** combining a category filter with a name search would make the "shown/total" counts confusing and let the trainee end up on an empty screen for non-obvious reasons. Keeping them exclusive means there is always exactly one narrowing in effect, easy to read and easy to clear.

---

## 3. Pagination

### 3.1. Page size

5 contacts per page.

### 3.2. Pagination buttons

```
[⏮][◀] 1/6 [🧪 ▶][⏭]
```

| Button | Neighbour icon | Color |
|---|---|---|
| `⏮` | none | 🟢 success / 🔴 danger (first page) |
| `◀` | icon of the last card on previous page | 🟢 / 🔴 |
| `N/M` | none | no color (informational). Tapping it just redraws the current page — no popup |
| `▶` | icon of the first card on next page | 🟢 / 🔴 |
| `⏭` | none | 🟢 / 🔴 |

**Why the ◀ / ▶ arrows carry a neighbour icon:** showing the icon of the card just across the page boundary tells the trainee what kind of candidate she would land on before she taps — a small preview that saves blind page-flipping.

### 3.3. Popups on red buttons

| Button | RU | UZ |
|---|---|---|
| `⏮` red | `Вы на первой странице` | `Birinchi sahifadasiz` |
| `◀` red | `Это первая страница` | `Bu birinchi sahifa` |
| `▶` red | `Это последняя страница` | `Bu oxirgi sahifa` |
| `⏭` red | `Вы на последней странице` | `Oxirgi sahifadasiz` |

### 3.4. Card selection buttons

```
[1][2][3][4][5]
```

Blue (primary). Pressing → main message redrawn as contact card (see potential-main-card).
Card selection + pagination are visible on ALL screens (list, filter overlay, search overlay) — always when there are records. Empty list hides both rows.

---

## 4. Empty states

### 4.1. By filter category

| Category | RU | UZ |
|---|---|---|
| 🆕 | `🆕 Новых нет` | `🆕 Yangilari yo'q` |
| 💊🌙 | `🌙 Нет активных циклов` | `🌙 Faol sikllar yo'q` |
| 🤒🥼🧪 | `🧪 Нет активных анализов или лечения` | `🧪 Faol tahlillar yoki davolanish yo'q` |
| 🔖 | `🔖 Никто не в «Другое»` | `🔖 Hech kim «Boshqa» da emas` |
| ✈️💉 | `💉 Нет активных ДИФ или финалов` | `💉 Faol DIF yoki finallar yo'q` |
| 💤 | `💤 Никто не простаивает` | `💤 Hech kim bo'sh turmagan` |

### 4.2. Pipeline completely empty

```
📋 Потенциальные

Пока нет кандидаток.
Закончи обзвон — они появятся здесь.
```

### 4.3. Search with no results

`<b>«Ничего не найдено»</b>` / `<b>«Hech narsa topilmadi»</b>`.

---

## 5. Other buttons

### 5.1. Refresh

`[🔄 Обновить]` / `[🔄 Yangilash]` — 🔵 primary. Redraws with fresh data. **Resets filter, search and page** (returns to full list, page 1). Popup: `✅ Обновлено {HH:MM}` / `✅ Yangilandi {HH:MM}`.

**Why 🔄 Обновить resets everything:** refresh is the trainee's "start clean" button — it pulls the latest data AND drops any narrowing so she sees her whole list from the top, with no leftover filter hiding anyone.

**Why a just-made change sometimes isn't visible yet:** while the trainee pages or filters quickly, the rows are served from a short-lived cache (a few seconds old) for speed, while the filter-button counts are always live — so for a moment a count and the rows can disagree. `🔄 Обновить` and returning to the list from a card both pull fresh rows, so pressing 🔄 always shows the latest state.

### 5.2. Return from card

`[◀ К списку]` → list with the same filter, search, and page that were active before the card was opened (see §7). If the list is empty with those settings — full list, page 1.

---

## 6. Switching to Обзвон

Two tabs at the top: `[📞 Обзвон]` and `[💎 Потенциальные]`. Trainee can switch to Обзвон **only when on the list** (not inside a card).

**When allowed:** trainee sees the list (or filter, or search) → `📞 Обзвон` button is blue → pressing switches to the call screen.

**When blocked:** trainee opened a contact card (or subcard, or text input flow) → `📞 Обзвон` button is red → pressing shows popup:
- RU: `Сначала вернитесь на список`
- UZ: `Avval ro'yxatga qayting`

To switch — first press `[◀ К списку]` or `[◀ Назад]`, return to the list, then switch tab.

**Why switching is blocked inside a card:** a card may be mid-action — a half-entered reason, a calendar waiting for a date. Jumping to Обзвон then would abandon that work silently. Forcing a return to the list first makes the trainee finish or back out cleanly before she leaves the tab.

**If tab already active** (pressing 💎 when already on 💎) → popup:
- RU: `Эта вкладка уже активна`
- UZ: `Bu tab allaqachon faol`

---

## 7. What is saved between screens

Filter, search query, sub-filter, and page number **are saved** when the trainee opens a card and comes back — she returns to the same list state (see potential-list §1.10). This works for all ways of leaving the card: `[◀ К списку]`, archive, return to queue, fly to program, and tab switch back to потенциальные.

If the saved filter/search produces an empty list (e.g. the last contact in that filter was archived) — the bot clears everything and shows page 1 of the full list.

**Why the empty-list fallback exists:** acting on the last candidate in a filter (archiving her, say) would otherwise leave the trainee staring at a blank filtered screen and wondering if something broke. Clearing to the full first page instead always lands her on a screen with content.

**What resets everything:** `/start` and `[🔄 Обновить]` always clear filter, search, sub-filter, and return to page 1.

---

## Все строки (RU / UZ)

Complete bilingual reference of every on-screen string this skill can show, taken verbatim from the rendering code. Emoji-only buttons (numbers, arrows, category icons, colour dots) are identical in both languages and need no pair.

### Filter buttons & labels

| RU | UZ |
|---|---|
| `🎯 Фильтр` | `🎯 Filtr` |
| `◀ Назад` | `◀ Orqaga` |
| `🗑 Сбросить` | `🗑 Tashlab yuborish` |

### Filter popups

| RU | UZ |
|---|---|
| `Нет кандидаток в этой категории` | `Bu kategoriyada nomzod yo'q` |
| `Нечего сбрасывать` | `Tashlab yuborish uchun hech narsa yo'q` |
| `✅ Фильтр сброшен` | `✅ Filtr tashlab yuborildi` |

### Sub-filter popups

| RU | UZ |
|---|---|
| `Этот подфильтр уже выбран` | `Bu kichik filtr allaqachon tanlangan` |

### Search buttons & popups

| RU | UZ |
|---|---|
| `🔍 Поиск` | `🔍 Qidiruv` |
| `🔍 «{query}»` | `🔍 «{query}»` |
| `✅ Поиск сброшен` | `✅ Qidiruv tashlab yuborildi` |
| `⚠️ Поиск максимум 20 символов` | `⚠️ Qidiruv maksimum 20 belgi` |
| `Нечего сбрасывать` | `Tashlab yuborish uchun hech narsa yo'q` |
| `<b>«Ничего не найдено»</b>` | `<b>«Hech narsa topilmadi»</b>` |

### Pagination popups

| RU | UZ |
|---|---|
| `Вы на первой странице` | `Birinchi sahifadasiz` |
| `Это первая страница` | `Bu birinchi sahifa` |
| `Это последняя страница` | `Bu oxirgi sahifa` |
| `Вы на последней странице` | `Oxirgi sahifadasiz` |

### List headers

| RU | UZ |
|---|---|
| `📋 Потенциальные ({total})` | `📋 Potensial ({total})` |
| `📋 Потенциальные ({matched}/{total} • Фильтр: {filter_label})` | `📋 Potensial ({matched}/{total} • Filtr: {filter_label})` |
| `без имени` | `ismsiz` |

### Empty-state texts

| RU | UZ |
|---|---|
| `🆕 Новых нет` | `🆕 Yangilari yo'q` |
| `🌙 Нет активных циклов` | `🌙 Faol sikllar yo'q` |
| `🧪 Нет активных анализов или лечения` | `🧪 Faol tahlillar yoki davolanish yo'q` |
| `🔖 Никто не в «Другое»` | `🔖 Hech kim «Boshqa» da emas` |
| `💉 Нет активных ДИФ или финалов` | `💉 Faol DIF yoki finallar yo'q` |
| `💤 Никто не простаивает` | `💤 Hech kim bo'sh turmagan` |
| `📋 Список пуст` | `📋 Ro'yxat bo'sh` |
| `📋 Потенциальные\n\nПока нет кандидаток.\nЗакончи обзвон — они появятся здесь.` | `📋 Potensial\n\nHozircha nomzodlar yo'q.\nQo'ng'iroqlarni tugating — ular shu yerda paydo bo'ladi.` |

### Refresh

| RU | UZ |
|---|---|
| `🔄 Обновить` | `🔄 Yangilash` |
| `✅ Обновлено {HH:MM}` | `✅ Yangilandi {HH:MM}` |
