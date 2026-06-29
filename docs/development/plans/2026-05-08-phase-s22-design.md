# Phase S22 — Search & Filter UX Polish

> **Status:** scoped — 17 items, ready for plan.

## Scope

UX improvements to search, filter, and list display in the potential pipeline list view. Three areas: search enhancements (§1–3), list display polish (§5–6), filter overhaul (§7–17).

---

## 1. Search button — three-state color logic

**Problem:** Search button is always blue or green. When trainee opens search but hasn't typed anything yet, the button should look inactive (not blue — blue means "click to open").

**Fix:** Three states:

| State | Color | Label |
|---|---|---|
| On list, search not opened | 🔵 blue (`primary`) | `🔍 Поиск` / `🔍 Qidiruv` |
| Inside search, no query yet | no color (`default`) | `🔍 Поиск` / `🔍 Qidiruv` |
| Query entered, search active | 🟢 green (`success`) | `🔍 «{query}»` |

## 2. Search results — pagination + card selection

**Problem:** Search results currently show the list but without pagination or clickable items. If search returns 25 records, trainee can't page through or open a card directly.

**Fix:** Search results reuse full list keyboard capabilities:
- **Pagination** — same `◀ ▶` buttons as main list (5 per page)
- **Card selection** — numbered items are clickable, open the card directly from search results
- Search query persists across pagination (page 2 still filtered by query)

## 3. Empty search results — custom text

**Problem:** When search returns 0 results, shows generic "Пока нет кандидаток. Закончи обзвон — они появятся здесь." — wrong context for search.

**Fix:** Bold search-specific text:
- RU: **«Ничего не найдено»**
- UZ: **«Hech narsa topilmadi»**

## 5. Header separator — shorten line

**Problem:** `┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈` wraps to a second line on mobile phones.

**Fix:** Reduce the number of `┈` characters so the line fits on one row on a phone screen.

## 6. Short descriptions — bold

**Problem:** Short text lines like `«билеты куплены, завтра»` are plain text — don't stand out visually.

**Fix:** Wrap `«short»` text in `<b>` tags:
- Before: `«билеты куплены, завтра»`
- After: **«билеты куплены, завтра»**

Applies to all list `↳` lines that have `short_ru`/`short_uz`.

## 7. Filter button Track D — `[💉🎉]` → `[✈️💉]`

**Problem:** Filter button shows `[💉🎉]` — `🎉` represents success/final but flight icon `✈️` is more accurate (success = she flew). Also, flight should have higher priority than DIF.

**Fix:** Two changes:
1. Icon swap: `🎉 → ✈️`
2. Reorder: flight first, DIF second → `[✈️💉]`

**Note:** Aligns with S20 §5 (`🎉 → ✈️` globally). S22 applies to filter menu button and reorders to match sort priority (flight > DIF).

## 8. Filter sort — group by matched track, sort by date

**Problem:** Currently sort is filter-agnostic — same priority-based order regardless of active filter. Result: contacts with the same matched track (e.g. all with active coke) are scattered across the list because their overall priority group differs.

**Fix:** When a filter is active, replace the global priority sort with **filter-aware grouping**:

### Sort rules (filter active)
1. **Group by matched filter icon** — first icon in filter button = first group. Example: `[💊🌙]` → coke group first, period group second.
2. **Within each group** — sort by date of the matched track (overdue → today → future ascending). No special treatment for dual-action contacts — they sort by date like everyone else.
3. **Tie-breaker** — same as base list (`-pipeline_added_at`, `-id`).

### Sort rules (no filter / search)
Unchanged — base priority hierarchy (NEW → FINAL → DIF → ANALYSES → TREATMENT → WAITING_PERIOD → COKE → OTHER → IDLE), within-group by days-to-event.

### Example: filter `[💊🌙]`

```
Группа 💊 (by coke date):
1. Нилуфар    — 💊 4 мая 21/21 ⚠️ 4 дн. назад
2. Феруза     — 💊 8 мая 21/21
3. Нигора     — 💊 23 мая 6/21 (+ 💉)
4. Севара     — 💊 22 мая 7/21

Группа 🌙 (by period date):
5. Мадина     — 🌙 28 апр. ⚠️ 10 дн. назад
6. Шахноза    — 🌙 сегодня
7. Зебинисо   — 🌙 11 мая через 3 дн. (+ 🧪)
8. Анора      — 🌙 13 мая через 5 дн.
9. Шохиста    — 🌙 16 мая через 8 дн. (+ 🤒)
```

## 9. Filter mode — matched track line first

**Problem:** In the unfiltered list, `↳` lines are ordered by overall priority. When a filter is active, the matched track should be visually prominent — shown first.

**Fix:** Two display modes for `↳` track lines:

**Unfiltered list + search:** track lines ordered by priority (as currently).
```
1. Нигора Каримова
   ↳ 💉 2 июн. через 25 дн.
      «ждём окончания коков»
   ↳ 💊 23 мая 6/21
```

**Filter active:** matched track line promoted to first position, rest below.
```
1. Нигора Каримова
   ↳ 💊 23 мая 6/21
   ↳ 💉 2 июн. через 25 дн.
      «ждём окончания коков»
```

Applies to ALL filter categories — `[💊🌙]`, `[🧪🥼🤒]`, `[🔖]`, `[💉✈️]`, `[🆕]`, `[💤]`.

## 10. Filter button `[🧪🥼🤒]` → `[🥼🤒🧪]` — icon reorder + sort priority

**Problem:** Current Track B filter button shows `[🥼🤒🧪]` but icon order doesn't reflect the actual priority trainee cares about. Doctor verdict is most important, then treatment, then analyses.

**Fix:** Reorder icons to `[🥼🤒🧪]` (doctor → treatment → analyses). This matches the business priority and determines the sort grouping order when this filter is active.

### Icon order and button label
- **Before:** `[🧪🥼🤒]`
- **After:** `[🥼🤒🧪]`

### Sort grouping when filter `[🥼🤒🧪]` is active

Three sub-groups, ordered by icon position in the button (left to right = top to bottom in the list):

| Group | Sub-track states | Sort within group |
|---|---|---|
| 🥼 Doctor (first) | `DOCTOR_1ST_WAITING`, `DONOR_2ND_WAITING` | by date ascending (overdue → today → future) |
| 🤒 Treatment (second) | `TREATMENT_ACTIVE` | by date ascending |
| 🧪 Analyses (third) | `ANALYSIS_ACTIVE` | by date ascending |

### Track line display (§9 rule applies)

**Filter active:** matched sub-track `↳` line promoted to first position.

```
Filter [🥼🤒🧪] active, doctor group:
1. Озода Шарипова
   ↳ 🥼 25 апр. 3 дн. назад      ← matched (doctor), first
   ↳ 💊 20 мая 15/21              ← other track, second

Filter [🥼🤒🧪] active, analyses group:
1. Камола Рустамова
   ↳ 🧪 10 мая через 2 дн.        ← matched (analyses), first
   ↳ 💊 23 мая 6/21               ← other track, second
```

### Full example: filter `[🥼🤒🧪]`, 6 contacts

```
Группа 🥼 (doctor, by date):
1. Озода       — 🥼 25 апр. ⚠️ 13 дн. назад
2. Малика      — 🥼🥼 2 мая ⚠️ 6 дн. назад

Группа 🤒 (treatment, by date):
3. Дилноза     — 🤒 5 мая ⚠️ 3 дн. назад
4. Наргиза     — 🤒 15 мая через 7 дн.

Группа 🧪 (analyses, by date):
5. Камола      — 🧪 10 мая через 2 дн.
6. Фатима      — 🧪 20 мая через 12 дн.
```

### Same principle applies to ALL multi-icon filter buttons

| Filter button | Icon order = group priority |
|---|---|
| `[💊🌙]` | 💊 coke first → 🌙 period second |
| `[🥼🤒🧪]` | 🥼 doctor first → 🤒 treatment second → 🧪 analyses third |
| `[✈️💉]` | ✈️ flight first → 💉 DIF second |
| `[🆕]` | single group — sort by `pipeline_added_at` (newest first) |
| `[🔖]` | single group — sort by other track date (overdue → today → future) |
| `[💤]` | single group — sort by `pipeline_added_at` (newest first) |

## 11. Full sort specification per filter

### Filter `[💊🌙]`
1. 💊 overdue (⚠️, oldest first)
2. 💊 today
3. 💊 future (nearest first)
4. 🌙 overdue (⚠️, oldest first)
5. 🌙 today
6. 🌙 future (nearest first)

Dual-action contacts (💊+💉, 💊+🧪, 🌙+🔖, etc.) sort by the matched track date — no special priority.

### Filter `[🥼🤒🧪]`
1. 🥼 doctor overdue (⚠️)
2. 🥼 doctor recent
3. 🤒 treatment overdue (⚠️)
4. 🤒 treatment today
5. 🤒 treatment future
6. 🧪 analyses overdue (⚠️)
7. 🧪 analyses today
8. 🧪 analyses future

Dual-action contacts (🥼+💊, 🤒+💊, 🧪+💊) sort by the matched sub-track date.

### Filter `[✈️💉]`
1. ✈️ flight overdue (⚠️)
2. ✈️ flight today
3. ✈️ flight future (nearest first)
4. 💉 DIF overdue (⚠️)
5. 💉 DIF today
6. 💉 DIF future (nearest first)

Dual-action contacts (✈️+💊, 💉+💊) sort by the matched track date.

### Filter `[🔖]`
1. 🔖 overdue (⚠️)
2. 🔖 today
3. 🔖 future (nearest first)

Single group. Track C blocks other tracks, so no dual-action contacts expected.

### Filter `[🆕]`
Single group, sorted by `pipeline_added_at` descending (newest first). No active tracks, no dates.

### Filter `[💤]`
Single group, sorted by `pipeline_added_at` descending (newest first). No active tracks.

## 12. Dual-action `↳` line priority — filter vs unfiltered

### Unfiltered list + search
Track lines ordered by **base priority** (higher priority track first):
```
FINAL(1) → DIF(2) → DONOR_VERDICT(3) → ANALYSES(4) → TREATMENT(5) → WAITING_PERIOD(6) → COKE(7) → OTHER(8)
```

Example (💊+💉+🧪, no filter):
```
1. Нигора Каримова
   ↳ 💉 2 июн. через 25 дн.    ← DIF (priority 2)
   ↳ 🧪 15 мая через 7 дн.     ← ANALYSES (priority 4)
   ↳ 💊 23 мая 6/21             ← COKE (priority 7)
```

### Filter active
Matched track **always first**. Remaining tracks keep base priority order among themselves.

Example (💊+💉+🧪, filter `[💊🌙]`):
```
1. Нигора Каримова
   ↳ 💊 23 мая 6/21             ← matched (coke) — FIRST
   ↳ 💉 2 июн. через 25 дн.    ← DIF (priority 2) — base order
   ↳ 🧪 15 мая через 7 дн.     ← ANALYSES (priority 4) — base order
```

Example (🥼+💊, filter `[🥼🤒🧪]`):
```
1. Озода Шарипова
   ↳ 🥼 25 апр. 3 дн. назад    ← matched (doctor) — FIRST
   ↳ 💊 20 мая 15/21            ← COKE — base order
```

Example (🧪+💊, filter `[🥼🤒🧪]`):
```
1. Камола Рустамова
   ↳ 🧪 10 мая через 2 дн.     ← matched (analyses) — FIRST
   ↳ 💊 23 мая 6/21             ← COKE — base order
```

Example (✈️+💊, filter `[✈️💉]`):
```
1. Гулноза Тураева
   ↳ ✈️ 25 мая через 17 дн.    ← matched (flight) — FIRST
   ↳ 💊 20 мая 12/21            ← COKE — base order
```

## 13. Filter results — pagination + card selection

**Problem:** When a filter is active, the keyboard shows only filter buttons + Назад/Сбросить. No way to paginate through results or open a card directly. Trainee must exit filter, find the contact in the main list, and open from there.

**Fix:** Add card selection and pagination rows to the filter keyboard. Filter buttons stay in place.

### Full keyboard layout (filter active, >5 results):
```
[1] [2] [3] [4] [5]         ← card selection (tap number → open card)
[⏮] [◀]  1/4  [▶] [⏭]     ← pagination
[🆕] [💊🌙] [🥼🤒🧪]       ← filter buttons (unchanged)
[🔖] [✈️💉] [💤]
[◀ Назад] [🗑 Сбросить]     ← actions (unchanged)
```

### Keyboard layout (filter active, ≤5 results):
```
[1] [2] [3]                  ← card selection (no pagination needed)
[🆕] [💊🌙] [🥼🤒🧪]
[🔖] [✈️💉] [💤]
[◀ Назад] [🗑 Сбросить]
```

### Behavior
- **Card selection** — numbered buttons match list items. Tap `[3]` → open card for item 3. Same callback as main list card open (`PotListOpen`).
- **Pagination** — same `◀ ▶ ⏮ ⏭` as main list. Filter persists across pages. Page counter shows `N/M` where M = total pages for filtered results.
- **Filter switch** — tapping another filter button resets to page 1 of the new filter.
- **Сбросить** — clears filter, returns to unfiltered list page 1.
- **Назад** — exits filter menu, returns to main list (same as current).

## 14. Two-level sub-filter for multi-icon buttons

**Problem:** Multi-icon filter buttons (`[💊🌙]`, `[🥼🤒🧪]`, `[✈️💉]`) filter by the whole category. Trainee may want to narrow down to one specific sub-track (only coke, not period).

**Fix:** Two-level drill-down for multi-icon buttons only.

### Level 1 — category filter (tap `[💊🌙]`)

Filters by both sub-tracks (💊 OR 🌙). Shows expanded sub-filter buttons:
```
[1] [2] [3] [4] [5]
[⏮] [◀]  1/4  [▶] [⏭]
[💊] [🌙]                     ← sub-filter buttons, all blue
[◀ Назад] [🗑 Сбросить]
```

### Level 2 — sub-filter (tap `[💊]`)

Filters by one sub-track only (only 💊). Selected button turns green:
```
[1] [2] [3] [4] [5]
[⏮] [◀]  1/4  [▶] [⏭]
[💊🟢] [🌙🔵]                ← 💊 green (active), 🌙 blue (tap to switch)
[◀ Назад] [🗑 Сбросить]
```

### Sub-filter layouts for each multi-icon button

| Level 1 button | Level 2 sub-buttons |
|---|---|
| `[💊🌙]` | `[💊]` `[🌙]` — two in a row |
| `[🥼🤒🧪]` | `[🥼]` `[🤒]` `[🧪]` — three in a row |
| `[✈️💉]` | `[✈️]` `[💉]` — two in a row |

Single-icon buttons (`[🆕]`, `[🔖]`, `[💤]`) have no Level 2 — they filter directly.

### Navigation

| Action | Result |
|---|---|
| Level 2 → **Назад** | Back to Level 1 (combined filter) |
| Level 1 → **Назад** | Back to main list with filter applied |
| Level 2 → **Назад** → **Назад** | Back to main list, sub-filter persists (e.g. only 💊, not 💊🌙) |
| Level 2 → tap other sub-button `[🌙]` | Switch sub-filter to 🌙 (💊 goes blue, 🌙 goes green) |
| Any level → **Сбросить** | Clear all filters, back to unfiltered list page 1 |

### Button colors at each level

**Level 1 (combined filter):**
- Sub-filter buttons: all 🔵 blue (no sub-filter selected)
- ◀ Назад: 🔵 blue
- 🗑 Сбросить: same logic as main filter menu (blue when filter active, red when no filter)

**Level 2 (sub-filter selected):**
- Selected sub-button: 🟢 green
- Other sub-buttons: 🔵 blue
- ◀ Назад: 🔵 blue
- 🗑 Сбросить: same logic (blue — filter is active)

### Popup on Сбросить
Same popup as main filter menu Сбросить.

## 15. Header counter reflects active filter/search

**Problem:** Header shows `N/M` count of total contacts. When filter or search is active, counter should show filtered count.

**Fix:** Header counter `Пт, 8 мая  4/34` — left number = filtered results count, right number = total. When no filter: `34/34`. When filter active: `4/34` (4 matched out of 34 total).

Applies to both filter and search results.

## 16. Pagination and card selection — everywhere

Card selection (`[1]-[5]`) and pagination (`[⏮][◀] N/M [▶][⏭]`) appear on ALL list views:

| View | Card selection | Pagination |
|---|---|---|
| Main list (no filter, no search) | ✅ already exists | ✅ already exists |
| Filter Level 1 (combined) | ✅ **new** | ✅ **new** |
| Filter Level 2 (sub-filter) | ✅ **new** | ✅ **new** |
| Search results | ✅ **new** (§2) | ✅ **new** (§2) |

## 17. Filter ↔ search mutual exclusion

**Problem:** Filter and search are already mutually exclusive (opening search clears filter). Need to define behavior consistently.

**Fix:**
- **Open search** → clears active filter (including sub-filter)
- **Open filter** → clears active search query
- **Return from card** → filter or search **preserved** (not cleared)
- **Contact removed** (→ обзвон / → архив / улетела) → filter/search preserved, list becomes shorter by one contact. If list becomes empty → show bold empty text:
  - Filter: RU: **«Фильтр пуст»** / UZ: **«Filtr bo'sh»**
  - Search: RU: **«Ничего не найдено»** / UZ: **«Hech narsa topilmadi»** (§3)

---

## Files affected (preliminary)

```
potential/features/potential_pipeline/
  render/search_view.py            — search button 3-state color, search keyboard with pagination + card selection
  render/list_view.py              — bold «short», filter-aware track line order, header counter N/M
  render/filter_view.py            — Level 1 + Level 2 keyboard layouts, sub-filter buttons, pagination + card selection
  handlers/search.py               — search pagination, card open from search
  handlers/filter.py               — sub-filter handlers (Level 2 pick, back, reset)
  handlers/list.py                 — preserve filter/search on card return, list shrink on contact removal
  templates/list.py                — empty search/filter text, separator length, filter icon labels
  templates/filter_menu.py         — icon reorder (💊🌙, 🥼🤒🧪, ✈️💉), sub-filter icon labels
  callbacks.py                     — sub-filter callbacks (PotSubFilterPick), search pagination callbacks
  states.py                        — sub-filter FSM state (if needed)
potential/services/
  list_service.py                  — filter-aware sort (group by matched track, sort by date)
  track_state/sort_key.py          — filter-specific sort key computation
  track_state/filter_predicates.py — sub-track predicates, track-to-filter mapping
potential/models/
  enums.py                         — SubFilterCategory enum (per-icon sub-filters)
libs/telegram/
  styled_button.py                 — ensure default (no color) style support
```

---

## 18. Empty filter — red button + popup

**Problem:** Trainee taps a filter button (Level 1 or Level 2) but there are 0 contacts in that category. Button should indicate this visually.

**Fix:** Any filter/sub-filter button with 0 matching contacts → 🔴 red. On click → popup:
- RU: «Нет кандидаток в этой категории»
- UZ: «Bu kategoriyada nomzod yo'q»

Applies to ALL levels:
- Level 1: `[🆕]`, `[💊🌙]`, `[🥼🤒🧪]`, `[🔖]`, `[✈️💉]`, `[💤]`
- Level 2: `[💊]`, `[🌙]`, `[🥼]`, `[🤒]`, `[🧪]`, `[✈️]`, `[💉]`

Counts computed on filter menu open (same `compute_counts` call). Sub-filter counts computed on Level 2 open.

**Applies to return from card too:** when trainee returns to list after removing a contact (archive/обзвон/улетела), counts are recomputed. If the active filter/sub-filter now has 0 contacts → its button turns 🔴.

**Search too:** if trainee returns and the active search query matches 0 contacts → search button `[🔍 «query»]` turns 🔴 + list text **«Ничего не найдено»** / **«Hech narsa topilmadi»**.

---

## Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| PM-S22-1 | Two-level filter adds complexity to already complex keyboard | Consistent UX pattern: Level 1 = category, Level 2 = sub-track. Single-icon buttons skip Level 2 |
| PM-S22-2 | Filter-aware sort changes familiar list order | Only when filter is active — unfiltered list unchanged |
| PM-S22-3 | Matched track promoted in `↳` lines may confuse if trainee doesn't realize filter is active | Filter indicator (green button) is visible at all times |
| PM-S22-4 | Sub-filter state in Redis adds storage overhead | One extra key per trainee — negligible |
| PM-S22-5 | Pagination + card selection + filter buttons + sub-filters = many keyboard rows | Max 5 rows on Level 2 (selection + pagination + sub-filters + actions). Acceptable on phone |
| PM-S22-6 | Contact removal while filter active may shift pagination unexpectedly | Re-fetch and re-render after removal — if page becomes empty, show previous page |
| PM-S22-7 | Header `4/34` count requires computing both filtered and total counts | Total is already known; filtered count is the `len(filtered)` — no extra query |
| PM-S22-8 | `🎉 → ✈️` change must be synced with S20 if both land in same release | S22 only touches filter button; S20 handles list/card `↳` lines. No conflict |

---

## §19. Максимальная скорость отклика (список + фильтры + поиск + пагинация)

Каждое действие trainee (фильтрация, поиск, пагинация, переход в карточку и обратно) должно ощущаться мгновенным. Бороться за каждую секунду.
**Принципы:**
- Fire-and-forget `edit_message` — handler не ждёт ответа от Telegram, `CallbackAnswerMiddleware(pre=True)` убирает спиннер мгновенно.
- DB-запросы параллельно через `asyncio.gather` где возможно (fetch contacts + compute counts одновременно).
- Кэширование filter counts в Redis с коротким TTL — не пересчитывать на каждый клик.
- Минимизация payload: не перестраивать клавиатуру если она не изменилась.
- Предзагрузка следующей/предыдущей страницы при пагинации.

### Redis pipeline для списка
Сейчас каждый клик делает 3+ отдельных Redis round-trip (`get_session`, `get_ui_state`, `get_filter`) по ~10ms каждый = ~30ms. С `redis.pipeline()` — один round-trip ~10ms. Выигрыш ~20ms на каждый клик.
**Файлы:** `RedisPotentialSession` — добавить метод `get_all_state(tid)` который читает session + ui_state + filter за один pipeline call.
