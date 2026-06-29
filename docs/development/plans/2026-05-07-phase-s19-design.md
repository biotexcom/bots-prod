# Phase S19 — List View UX Polish

> **Status:** scoped — 12 items, ready for plan.

## Scope

Small UX improvements to the potential pipeline list view (`potential-list-ui.md`). No new features, no DB changes — purely template/render fixes + priority reorder.

---

## 1. Pagination popup texts

**Problem:** Current popups on red pagination buttons are terse (e.g. "Назад нет"). Spec §2.2 defines better texts that were never wired into code.

**Fix:** Implement the spec-defined popups:

| Button | RU | UZ |
|---|---|---|
| `⏮` red | Вы на первой странице | Birinchi sahifadasiz |
| `◀` red | Это первая страница | Bu birinchi sahifa |
| `▶` red | Это последняя страница | Bu oxirgi sahifa |
| `⏭` red | Вы на последней странице | Oxirgi sahifadasiz |

## 2. Bold list header + progress counter + separator

**Problem:** Header line `🗓 чт, 7 мая · 39 в работе` blends with the list body — not visually distinct as a heading. Total count alone doesn't show pagination progress.

**Fix:** Bold date + progress counter `shown/total`, two-space separator (no `·`), separator line below:
```
<b>🗓 чт, 7 мая</b>  <b>5/39</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

**Progress counter by page (5 per page):**
- Page 1: `5/39`
- Page 2: `10/39`
- Page 7: `35/39`
- Page 8 (last, 4 items): `39/39`

Formula: `min(page * page_size, total) / total`.

With active filter (filter reduces total):
```
<b>🗓 чт, 7 мая</b>  <b>5/12</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

## 3. Bold names in list

**Problem:** Contact names in list should be bold for scannability.

**Fix:** Ensure `<b>` tags on names (already in spec §1.2 but verify code matches):
```
1. <b>Мафтуна Азимова</b>
   ↳ 🎉 8 мая через 1 дн.
```

## 4. Relative days in `↳` track lines

**Problem:** S18a switched to absolute-only dates in `↳` lines. Trainee has no quick sense of urgency without mental math.

**Fix:** Append relative suffix on **active** `↳` lines only. Closed/idle lines = date only (see §5). Separator: **space** (no `·`). Days abbreviated: `дн.` / `k.`

**Future (> 0 days):**
```
↳ 🎉 8 мая через 1 дн.
↳ 💉 12 мая через 5 дн.
```

**Today (0 days):**
```
↳ 🎉 сегодня
```

**Overdue (< 0 days):**
```
↳ 💉 5 мая ⚠️ 2 дн. назад
↳ 🌙 1 мая ⚠️ 6 дн. назад
```

Applies to ALL tracks (A/B/C/D) in `↳` format. `⚠️` icon only on overdue lines.

**Bilingual:**

| Case | RU | UZ |
|---|---|---|
| Future | через N дн. | N k. keyin |
| Today | сегодня | bugun |
| Overdue | ⚠️ N дн. назад | ⚠️ N k. oldin |

No plural forms needed — `дн.` and `k.` are invariant abbreviations.

## 5. Idle lines — date only, no relative days

**Problem:** Consistent with S20 card rule: closed/idle = date only, no "N дн. назад".

**Fix:** Idle `↳` lines show only date (abbreviated month), no relative suffix:
```
↳ 💤 ✅ 🧪 23 мар.
↳ 💤 ❌ 💉 22 апр.
↳ 💤 ✅ 💉 17 апр.
↳ 💤 ❌ ✈️ 7 апр.
```

Same rule as S20 §2 closed tracks — trainee sees "when", not "how long ago".

## 6. Abbreviated months

**Problem:** Long month names (e.g. `сентября` = 8 chars) push `↳` lines past phone screen width.

**Fix:** Use 3-letter abbreviations with dot in all `↳` lines:

| Full | Abbr. | Full | Abbr. |
|---|---|---|---|
| января | янв. | июля | июл. |
| февраля | фев. | августа | авг. |
| марта | мар. | сентября | сен. |
| апреля | апр. | октября | окт. |
| мая | мая | ноября | ноя. |
| июня | июн. | декабря | дек. |

`мая` stays as-is (already 3 chars). Abbreviations apply only to `↳` lines in the list — main card header keeps full month names.

**UZ months:** same pattern — `yan.`, `fev.`, `mar.`, `apr.`, `may`, `iyn.`, `iyl.`, `avg.`, `sen.`, `okt.`, `noy.`, `dek.`

## 7. NEW contacts first in priority hierarchy

**Problem:** S18a hierarchy puts FINAL and DIF before NEW. New contacts need immediate attention — they should be first.

**Fix:** Move NEW to position 1:

**Before (S18a):**
```
FINAL → DIF → NEW → DONOR_VERDICT → ANALYSES → TREATMENT → WAITING_PERIOD → COKE → OTHER → IDLE
```

**After (S19):**
```
NEW → FINAL → DIF → DONOR_VERDICT → ANALYSES → TREATMENT → WAITING_PERIOD → COKE → OTHER → IDLE
```

Update `PriorityGroup` enum ordering in `potential/services/track_state/sort_key.py`.

## 8. Coke progress counter in `↳` lines

**Problem:** Coke `↳` line shows only start date — trainee can't see what day of the 21-day course the contact is on.

**Fix:** Add `N/21` counter after date. When course is overdue (finished but not marked done), show `21/21` + `⚠️ N дн. назад`.

**Active (in course):**
```
↳ 💊 24 мая 5/21
↳ 💊 24 мая 21/21
```

**Overdue (course ended N days ago):**
```
↳ 💊 24 мая 21/21 ⚠️ 4 дн. назад
```

UZ: `⚠️ 4 k. oldin`.

## 9. Pagination persists with filter/search

**Problem:** S18b filter overlay replaces keyboard with icon grid — pagination disappears. Multi-page filtered results are unreachable.

**Fix:** Filter and search do NOT remove pagination. After selecting a filter or entering a search query, the list re-renders with full keyboard: number buttons (blue/red) + page navigation + filter/search/refresh row. Same layout as unfiltered list.

## 10. Header with filter/search — unified format

**Problem:** Need to show filtered/searched count in header without adding clutter.

**Fix:** Same `shown/total` format everywhere. `total` = count after filter/search. No filter icon in header.

**Without filter:**
```
<b>🗓 чт, 7 мая</b>  <b>5/39</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

**With filter (12 matches):**
```
<b>🗓 чт, 7 мая</b>  <b>5/12</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

**With search (3 matches):**
```
<b>🗓 чт, 7 мая</b>  <b>3/3</b>
┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈┈
```

## 11. Refresh popup without `·`

**Problem:** Current refresh popup `✅ Обновлено · 17:42` has unnecessary `·` separator.

**Fix:** `✅ Обновлено 17:42` (space only). UZ: `✅ Yangilandi 17:42`.

## 12. `«short»` text in list `↳` lines

**Problem:** S18 design §2.3 deliberately hid `«short»` from list for compactness. But trainee can't tell what a treatment or Track C is about without opening the card.

**Fix:** Reverse the S18 decision. Show `«short»` as a second line under `↳` when the event has `short_ru`/`short_uz`.

**Tracks with `«short»`:**
```
4. Нигора Каримова
   ↳ 🤒 12 мая через 5 дн.
      «антибиотики»
   ↳ 💊 22 мая 5/21

9. Камила Бахтиёровна
   ↳ 🔖 30 мая через 23 дн.
      «ГВ»

15. Зарина Умарова
   ↳ 💉 14 мая через 7 дн.
      «Ташкент-Москва»
```

**Two shorts (rare — treatment + DIF rescheduled):**
```
4. Нигора Каримова
   ↳ 🤒 12 мая через 5 дн.
      «антибиотики»
   ↳ 💉 20 мая через 13 дн.
      «Ташкент-Москва»
```

**Idle with `«short»`:**
```
↳ 💤 ❌ 🤒 23 мар. 45 дн. назад
   «не лечилась»

↳ 💤 ❌ 🔖 10 апр. 27 дн. назад
   «муж против»
```

**Tracks WITHOUT `«short»` (no second line):**
- `🌙` period — no free text input
- `💊` coke — no free text input
- `🧪` analyses — no free text input (date only)
- `🆕` new — no events at all
- `💤 ✅` idle success — no reason text

**Rule:** `«short»` line appears ONLY when `short_ru`/`short_uz` is non-empty in the source event. 6-space indent to align under the `↳` content. `«guillemets»` wrapping (same as main card).

---

## Files affected (preliminary)

```
potential/features/potential_pipeline/
  templates/list.py              — header bold + progress counter + separator, popup texts
  render/list_view.py            — bold names, relative suffix, month abbr, progress counter
  render/track_a_list_line.py    — relative suffix + month abbr + coke N/21 for ↳
  render/track_b_list_line.py    — relative suffix + month abbr + «short» for ↳
  render/track_c_list_line.py    — relative suffix + month abbr + «short» for ↳
  render/track_d_list_line.py    — relative suffix + month abbr + «short» for ↳
  render/idle_line.py            — relative suffix + month abbr + «short» for ↳
  handlers/list.py               — popup texts on red buttons, filter/search pagination
  handlers/filter.py             — filter selection keeps pagination keyboard
potential/services/track_state/
  sort_key.py                    — PriorityGroup reorder (NEW first)
libs/i18n.py                     — month abbreviation helper
```

---

## Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| PM-S19-1 | Longest `↳` line on narrow phones | `↳ 💤 ❌ 🧪 23 сен. 145 дн. назад` ≈ 36 effective chars — fits standard phones |
| PM-S19-2 | `⚠️` emoji width differs across devices (double-width on some) | Test on iOS + Android. Fallback: drop `⚠️` if broken |
| PM-S19-3 | Bold names already in spec but not in code | Grep for `<b>` in list render — fix if missing |
| PM-S19-4 | Abbreviated months confuse trainee unfamiliar with `сен.` / `ноя.` | Standard Russian abbreviations — universally understood |
| PM-S19-5 | Month abbr in main card header accidentally affected | Scope explicitly limited to `↳` list lines only |
| PM-S19-6 | Progress counter `5/39` looks like a fraction or date | Context (after date + before list) makes it clear. Alternative: `(5 из 39)` — but longer |
| PM-S19-7 | NEW first hides urgent FINAL/DIF contacts below fold | FINAL/DIF are rare (≤5 total typically); NEW contacts need immediate first contact — business priority |
| PM-S19-8 | Separator `┈` not monospace on all devices | Unicode box-drawing chars render consistently in Telegram. Test on iOS/Android |
| PM-S19-9 | Filter keyboard losing pagination breaks multi-page filtered views | §9 ensures pagination always present — filter selection returns to list keyboard |
| PM-S19-10 | `shown/total` counter ambiguous when filter active (5/12 vs 5/39) | Trainee knows filter is active via green filter button — counter reflects filtered set |
| PM-S19-11 | `«short»` adds extra lines → fewer contacts visible per page (5 per page with 2-3 line contacts) | 5 per page is already compact. Worst case (2 shorts per contact) = ~20 lines — within Telegram's 4096 char limit |
| PM-S19-12 | Coke `N/21` format collides with `через N дн.` suffix from §4 | Coke has its own format (§8) — no relative suffix, just `N/21` + overdue warning. Explicitly excluded from §4 |
