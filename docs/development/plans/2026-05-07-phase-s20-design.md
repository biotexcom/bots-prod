# Phase S20 — Card UX Polish

> **Status:** scoped — 16 items, ready for plan.

## Scope

UX improvements to the main card view (`main-card.md`). Unified track-line format, spacing, no text labels, simplified track ordering.

---

## 1. Blank line between medical data and phones

**Problem:** Phone line runs into medical data — no visual separation.

**Fix:** Add empty line between `🩸` line and `📞` line:
```
🩸 I(+)

📞 +998901234515 ⭐️📱
```

## 2. Unified card track-line format

**Problem:** Card track lines use text labels ("Месячные", "Анализы", "Лечение") that duplicate what the icon already communicates. Format is inconsistent with list view.

**Fix:** Remove text labels. Use icon + date + relative days — same style as list `↳` lines.

### Active tracks — icon + date + relative
| State | Format |
|---|---|
| Period future | `🌙 12 мая через 5 дн.` |
| Period today | `🌙 сегодня` |
| Period overdue | `🌙 5 мая ⚠️ 2 дн. назад` |
| Coke active | `💊 24 мая 5/21` |
| Coke last day | `💊 24 мая 21/21` |
| Coke overdue | `💊 24 мая 21/21 ⚠️ 4 дн. назад` |
| Analyses future | `🧪 20 мая через 13 дн.` |
| Analyses today | `🧪 сегодня` |
| Analyses overdue | `🧪 5 мая ⚠️ 2 дн. назад` |
| Doctor waiting | `🥼 15 мая 3 дн. назад` |
| Doctor 2 waiting | `🥼🥼 15 мая 3 дн. назад` |
| Treatment future | `🤒 12 мая через 5 дн.` |
| Treatment today | `🤒 сегодня` |
| Treatment overdue | `🤒 5 мая ⚠️ 2 дн. назад` |
| Other future | `🔖 30 мая через 23 дн.` |
| Other today | `🔖 сегодня` |
| Other overdue | `🔖 5 мая ⚠️ 2 дн. назад` |
| DIF future | `💉 14 мая через 7 дн.` |
| DIF today | `💉 сегодня` |
| DIF overdue | `💉 5 мая ⚠️ 2 дн. назад` |
| Flight future | `✈️ 25 мая через 18 дн.` |
| Flight today | `✈️ сегодня` |
| Flight overdue | `✈️ 5 мая ⚠️ 2 дн. назад` |

### Closed tracks — icon + date ONLY (no relative days)
| State | Format |
|---|---|
| Period success | `✅ 🌙 12 апр.` |
| Period cancelled | `❌ 🌙 12 апр.` |
| Coke success | `✅ 💊 15 апр. 21/21` |
| Coke stopped | `❌ 💊 15 апр.` |
| Analyses success | `✅ 🧪 20 апр.` |
| Analyses cancelled | `❌ 🧪 20 апр.` |
| Treatment success | `✅ 🤒 10 мая` |
| Treatment cancelled | `❌ 🤒 10 мая` |
| Doctor ok | `✅ 🥼 25 апр.` |
| Doctor rejected | `🔴 🥼 25 апр.` |
| Doctor 2 ok | `✅ 🥼🥼 28 апр.` |
| Doctor 2 rejected | `🔴 🥼🥼 28 апр.` |
| Other done | `✅ 🔖 20 апр.` |
| Other cancelled | `❌ 🔖 20 апр.` |
| DIF done | `✅ 💉 1 мая` |
| DIF cancelled | `❌ 💉 1 мая` |
| Flight cancelled | `❌ ✈️ 25 мая` |

**Note:** `✅ ✈️` never appears — flight done = `status = in_program`, contact leaves pipeline.

### Icon system
| Icon | Meaning |
|---|---|
| (no prefix) | Active / waiting |
| `⚠️` | Overdue (active track, needs action) |
| `✅` | Closed success |
| `❌` | Closed negative (cancelled / failed) |
| `🔴` | Doctor rejection ONLY |

### Relative days format (active tracks only)
- Future: `через N дн.` / `N k. keyin`
- Today: `сегодня` / `bugun`
- Overdue: `⚠️ N дн. назад` / `⚠️ N k. oldin`

Closed tracks: date only, no relative days. Abbreviated months same as S19 §6.

## 3. Remove `«short»` from card — keep only `<blockquote expandable>`

**Problem:** Card shows both `«short»` (25 chars) and `<blockquote expandable>` (full text) — redundant. Short text is now in the list (S19 §12), card should show full detail only.

**Fix:** Remove `«short»` line from card track rendering. Keep only `<blockquote expandable>` with `full_ru`/`full_uz` when present. Blockquote can appear under ANY track line that has `full_*` — both active and closed.

**Applies to ALL track lines on the main card** (Track A / B / C / D, both active and closed states).

## 4. Track ordering and substage visibility

**Problem:** Current fixed A→B→C→D ordering doesn't reflect chronological progression. Showing all substages creates too many lines.

### Rules

**Chronological order:** newest action at the bottom. Each new event appends to the bottom.

**One line per substage:** each track substage occupies one line showing its CURRENT state.

**Restart replaces:** when a track restarts (e.g. new analyses after cancellation), old line deleted, new line appears at bottom.

**Track B substage visibility:**
- If doctor approved WITHOUT treatment: only `🧪` + `🥼` visible (2 lines)
- If doctor prescribed treatment, then approved: `🧪` + `🤒` + `🥼` visible (3 lines)
- Treatment and doctor are BOTH visible when treatment happened — not replaced

**Max 8 lines** on the card.

### Example progression

**Start — period only:**
```
🌙 12 мая через 5 дн.
```

**Period done, coke started:**
```
✅ 🌙 12 апр.
💊 24 мая 5/21
```

**Coke + analyses parallel:**
```
✅ 🌙 12 апр.
💊 24 мая 5/21
🧪 20 мая через 13 дн.
```

**All done, waiting doctor:**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
🥼 25 апр. 3 дн. назад
```

**Doctor prescribed treatment (🥼 replaced by 🤒):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
🤒 10 мая через 5 дн.
```

**Treatment done, doctor approved (🤒 + 🥼 both visible):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
✅ 🤒 10 мая
✅ 🥼 25 мая
```

**Doctor ok WITHOUT treatment (no 🤒 line):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
✅ 🥼 25 апр.
```

**Golden path max (6 lines):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
✅ 🥼 25 апр.
✅ 💉 1 мая
✈️ 25 мая через 18 дн.
```

**Max with treatment (7 lines):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
✅ 🤒 10 мая
✅ 🥼 25 мая
✅ 💉 1 июн.
✈️ 10 июн. через 3 дн.
```

**Doctor rejection:**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
🔴 🥼 25 апр.
```

**Track C:**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🔖 20 апр.
🧪 1 мая через 5 дн.
```

## 5. Replace 🎉 with ✈️ for flight/final

**Problem:** `🎉` (final) and `✈️` (flight) are the same event — girl flies = she's in the program. Two separate icons confuse.

**Fix:** Remove `🎉` entirely. Use `✈️` for the flight/final event.
- `✈️ 25 мая через 18 дн.` — scheduled
- `✈️ сегодня` — today
- `✈️ 5 мая ⚠️ 2 дн. назад` — overdue
- `❌ ✈️ 25 мая` — cancelled
- `✅ ✈️` never shows — flight done = `status = in_program`, contact leaves pipeline

**Applies to both list (S19) and card (S20).** Update S19 design to replace `🎉` with `✈️` in list `↳` lines and filter menu (`[💉🎉]` → `[💉✈️]`).

## 6. Surrogate vs Donor program paths

Already implemented (Phase S15c1). S20 only changes visual format — logic stays.

**Surrogate (1 doctor + DIF):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
✅ 🥼 25 апр.
✅ 💉 1 мая
✈️ 25 мая через 18 дн.
```

**Donor (2 doctors, no DIF):**
```
✅ 🌙 12 апр.
✅ 💊 15 апр. 21/21
✅ 🧪 20 апр.
✅ 🥼 25 апр.
✅ 🥼🥼 28 апр.
✈️ 25 мая через 18 дн.
```

**Difference:** surrogate = `🥼` + `💉`, donor = `🥼` + `🥼🥼`. Both end with `✈️`.

## 7. Blank line between phones and program line

**Problem:** Phone block and program line run together — no visual separation.

**Fix:** Empty line between last phone and `🎯` line:
```
📞 +998901234515 ⭐️📱
  └ @anora_m

🎯 <b>Сурмама</b>
```

## 8. Remove coke counter from program line

**Problem:** Program line shows `🎯 <b>Сурмама</b> 5/21` — coke counter duplicates Track A line `💊 24 мая 5/21`.

**Fix:** Program line shows only type, no counter:
```
🎯 <b>Сурмама</b>
🎯 <b>Сурмама + донор</b>
```

Coke counter lives exclusively in the track line `💊 24 мая N/21`.

## 9. Dynamic Track A button: 🌙 Месячные ↔ 💊 Коки

**Problem:** Button always shows `🌙 Месячные` regardless of Track A state. After period comes, trainee needs to start coke — but button still says "Месячные".

**Fix:** Toggle button label based on Track A state:
- `EMPTY` / `WAITING_PERIOD` / `CLOSED_*` (period cycle) → `🌙 Месячные` / `🌙 Oylik`
- `COKE_ACTIVE` → `💊 Коки` / `💊 Koklar`
- After coke done/cancelled → back to `🌙 Месячные`

Same callback action (`CardAction.PERIOD`) — handler dispatches by state internally.

## 10. Dynamic Track D button: 💉 ДИФ → ✈️ Вылет

**Problem:** Button toggles between `💉 ДИФ` and `🎉 Финал`. Per §5 we removed `🎉` — replace with `✈️ Вылет`.

**Fix:** Toggle button label:
- DIF not done → `💉 ДИФ` / `💉 DIF`
- DIF done → `✈️ Вылет` / `✈️ Parvoz`

**Full toggle table:**

| Program | DIF status | Button |
|---|---|---|
| surrogate | not done | `💉 ДИФ` |
| surrogate | done | `✈️ Вылет` |
| surrogate_donor | — | `✈️ Вылет` (no DIF needed) |
| surrogate_donor → 2nd doctor rejected | downgrade → surrogate | `💉 ДИФ` |

## 11. Three-color button system

**Problem:** Currently buttons have only 2 states: default (blue) and danger (red) on doctor-rejected cards. Need green for active tracks and red for blocked actions.

**Fix:** Three colors for all track buttons:

| Color | Meaning |
|---|---|
| 🔵 Blue (`primary`) | Available — can click, track not active |
| 🟢 Green (`success`) | Active — track is running, can click to manage |
| 🔴 Red (`danger`) | Blocked — can click but shows popup with reason |

## 12. Button block rules (red + popup) — simplified

**Philosophy:** no hard limits for trainee — she knows what she's doing. Only block where medically/logically impossible. Analytics for owner handles the rest.

**Existing rules (keep as-is):**

| Rule | Buttons affected | Popup RU | Popup UZ |
|---|---|---|---|
| 1st doctor rejected (`🔴 🥼`) | ALL 4 track buttons 🔴 | ⚠️ Контакт получил отказ врача | ⚠️ Doktor rad etdi |
| Any track active | `[↩️]` / `[🗑]` 🔴 | ⚠️ Завершите активные действия | ⚠️ Faol harakatlarni yakunlang |
| Track A/B/D active | `[🔖]` 🔴 | ⚠️ Сначала отмени активные | ⚠️ Avval faollarni bekor qiling |
| Track C active | `[🌙]` / `[🧪]` / `[💉/✈️]` 🔴 | ⚠️ Сначала закрой "Другое" | ⚠️ Avval "Boshqa"ni yoping |
| 💉 ДИФ: doctor not approved | `[💉]` 🔴 | Сначала одобрение врача | Avval shifor ruxsati kerak |
| 💉 ДИФ: coke < 17 | `[💉]` 🔴 | Коки пить минимум 17 дней | Koklar kamida 17 kun |

**New rule (S20):**

| Rule | Buttons affected | Popup RU | Popup UZ |
|---|---|---|---|
| 🧪 Анализы: no active coke | `[🧪]` 🔴 | Сначала начните пить коки | Avval koklar ichishni boshlang |
| 🧪 Анализы: coke < 6 days | `[🧪]` 🔴 | Коки пить минимум 6 дней | Koklar kamida 6 kun |

**Exception:** after treatment completed (`✅ 🤒`) — analyses available immediately WITHOUT coke ≥ 6 check. Re-analyses after treatment bypass the coke-day gate (2nd/3rd round after treatment too).

**2nd doctor rejected = downgrade, NOT block.** `🔴 🥼🥼` downgrades `surrogate_donor → surrogate`, button changes `✈️ Вылет → 💉 ДИФ`. Already implemented in `compute_effective_program()`.

**Everything else: blue or green.** Trainee decides the order.

## 13. Green highlight for active tracks

**Problem:** No visual feedback on which tracks are currently running.

**Fix:** Active track buttons styled green (`success`):

| Track state | Button color |
|---|---|
| EMPTY | 🔵 Blue |
| WAITING_PERIOD | 🟢 Green (`🌙`) |
| COKE_ACTIVE | 🟢 Green (`💊`) |
| ANALYSIS_ACTIVE / DOCTOR_WAITING / TREATMENT_ACTIVE | 🟢 Green (`🧪`) |
| OTHER_ACTIVE | 🟢 Green (`🔖`) |
| DIF scheduled/rescheduled | 🟢 Green (`💉`) |
| Flight scheduled/rescheduled | 🟢 Green (`✈️`) |
| CLOSED_* | 🔵 Blue |

**Valid green combinations (max 2 green):**
```
[💊🟢] [🧪🟢]     — коки + анализы/лечение/врач
[💊🟢] [💉🟢]     — коки + ДИФ
```

## 14. Move ✏️ Изменить button to bottom row

**Problem:** Edit button (opens Mini App anketa form) is currently in the middle of the keyboard. Should be at the bottom next to "К списку" for easier access.

**Fix:** New keyboard layout:
```
[🌙 Месячные] [🧪 Анализы]
[🔖 Другое]   [💉 ДИФ]
[↩️ В обзвон]  [🗑 В архив]
[✏️ Изменить]  [◀ К списку]
```

`[✏️ Изменить]` left, `[◀ К списку]` right. Both always visible (no color logic — always default blue).

**IMPORTANT:** `[✏️ Изменить]` MUST be visible on ALL card modes — NORMAL, OTHER_ACTIVE, REJECTED, NOT_JOINED. Currently it's hidden in some modes. Fix: always render it in the bottom row regardless of card mode.

## 16. Remove drill mode

**Problem:** Drill mode (tap track line → 4-button keyboard swap) is redundant — all 4 track buttons are now always visible on the main card.

**Fix:** Remove drill mode entirely. Delete `DrillAction`, `CardDrillDown` callback, `_drill_btn()`, and the `if drill == "drill"` branch in `build_main_card_keyboard()`. Track lines become non-clickable text.

---

## Files affected (preliminary)

```
potential/features/potential_pipeline/
  render/track_a_line.py         — remove text labels, add relative days, closed = date only
  render/track_b_line.py         — remove text labels, add relative days, 🔴 for reject, closed = date only
  render/track_c_line.py         — remove text labels, add relative days, closed = date only
  render/track_d_line.py         — remove text labels, 🎉→✈️, add relative days, closed = date only
  render/main_card.py            — blank line before phones, blank line before program, chronological ordering, substage visibility
  render/header.py               — remove coke counter from program line
  templates/card.py              — remove text label strings, remove «short»
  templates/main_card.py         — add btn_coke(), btn_flight(); rename btn_final→btn_flight
  render/track_a_list_line.py    — 🎉→✈️ (S19 cross-update)
  render/track_d_list_line.py    — 🎉→✈️ (S19 cross-update)
potential/services/track_state/
  sort_key.py                    — update PriorityGroup if 🎉 removed
```

## 15. Fix dynamic Track B button label (bug)

**Problem:** Code has `_track_b_label()` that should change button text per substage, but button stays `🧪 Анализы` regardless. Also missing `donor_2nd` case.

**Fix:** Ensure button re-renders with correct label on every card render:

| Substage | Button |
|---|---|
| analyses / retake | `🧪 Анализы` / `🧪 Tahlillar` |
| doctor_1st_waiting | `🥼 1-й врач` / `🥼 1-shifor` |
| treatment | `🤒 Лечение` / `🤒 Davolash` |
| donor_2nd_waiting (add) | `🥼🥼 2-й врач` / `🥼🥼 2-shifor` |

Investigate why `_track_b_label()` isn't taking effect — likely substage not propagated to keyboard render, or keyboard cached from previous state.

---

## Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| PM-S20-1 | Removing text labels makes tracks unrecognizable for new trainee | Icons are consistent with list — trainee learns once |
| PM-S20-2 | `🔴` vs `❌` distinction unclear | Only doctors use `🔴` — all others use `❌`. Consistent rule |
| PM-S20-3 | Chronological ordering changes from current fixed A→B→C→D | Chronological is more natural — trainee sees the story of events |
| PM-S20-4 | Treatment + doctor both visible increases lines vs single-substage rule | Business clarity: trainee needs to see treatment happened before doctor approved |
| PM-S20-5 | `🎉→✈️` change affects S19 list too | S19 design updated in same commit — both views consistent |
| PM-S20-6 | Closed tracks without relative days lose temporal context | Date is sufficient for closed events — trainee sees "when" not "how long ago" |
| PM-S20-7 | Max 8 lines + blockquotes could exceed Telegram 4096 char limit | 8 short lines ≈ 400 chars + header ≈ 200 chars + blockquotes ≈ 1000 chars = ~1600 total — safe |
| PM-S20-8 | Three-color system requires `styled_button` for every button render | Already have `libs/telegram/colored_button.py` — extend usage |
| PM-S20-9 | Track D active blocking A/B/C may confuse trainee who wants to update period | Popup explains why. Cancelling DIF/flight unblocks |
| PM-S20-10 | 2nd doctor rejection downgrade not understood by trainee | Card shows `🔴 🥼🥼` with blockquote reason. Button changes from ✈️→💉 — visual signal |
