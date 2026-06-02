---
name: potential-list
description: Use when the manager asks how the Потенциальные list reads — the one redrawn message, the row formats (new, active, idle), the action lines and their icons, the expandable note blocks, the overdue ⚠️ mark, and how a woman enters or leaves the list.
---

# Candidate list — trainee UI

> **!! STRICT RULE !!**
> This document describes ONLY what the trainee sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

Trainee sees the candidate list in the `💎 Потенциальные` tab. The screen always shows one message that is redrawn on every action (page change, filter, opening a card). Tabs at the top: `[📞 Обзвон] [· 💎 Потенциальные ·]`.

A contact is visible in the list when **all three** conditions are met:
1. Assigned to this trainee
2. Has an active status
3. Was added to the pipeline

**How a contact enters the list (3 ways):**
- Trainee presses `🟢 Хочет в программу` after a call → candidate appears as 🆕 (a "горячая" candidate)
- Trainee presses `💬 Думает` after a call → candidate appears as 🆕 (a "тёплая" candidate)
- Trainee adds a contact manually via Mini App (➕) → candidate appears as 🆕 (a "горячая" candidate)

In all three cases the candidate appears in the list **immediately** after the press, and **stays** there until she leaves by one of the ways below. A woman added manually through the Mini App goes **straight into `💎 Потенциальные`** — she does **not** appear in the `📞 Обзвон` call list.

**How a contact leaves the list (4 ways):**
- `🟢 Попала в программу` → joined the program, disappears from list
- `🗑 В архив` → moved to archive, disappears
- `↩️ В обзвон` → returned to call queue, disappears
- Reassignment to another trainee → disappears for this trainee

**How to open the list:** switch to `[💎 Потенциальные]` tab from Обзвон, or `/start` (recreates the main message).

---

## 1. List screen

```
<b>🗓 пт, 23 мая</b>  <b>5/28</b>
┈┈┈┈┈┈┈┈┈┈┈┈

1. <b>Дилнора</b> 🆕
2. <b>Зарема</b> 🆕
3. ⚠️ <b>Шахноза Х.</b>
   ↳ 🌙 12 мая через 5 дн.
   ▶ expandable block: перенесли из-за болезни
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
- No filter/search: shown = total (all contacts).
- With filter: shown = filtered count, total = all contacts.
- With search: shown = matched count, total = all contacts.

Weekdays — RU: пн/вт/ср/чт/пт/сб/вс. UZ: dush/sesh/chor/pay/juma/shan/yak.

### 1.2. Row format

**New (🆕):** `{N}. <b>{Name}</b> 🆕`
**With active action:** `{N}. <b>{Name}</b>` + `   ↳ {action line}` + blockquotes.
**Idle (💤):** `{N}. <b>{Name}</b>` + `   ↳ 💤 {✅/❌/🔴} {action icon} {date}`.
- Name in bold. No name: `без имени` / `ismsiz`.
- `⚠️` before name if any action is overdue (§1.9).
- **One `↳` line** — the highest-priority action (§2.1), with treatment yielding (§2.4). No second `↳` line.
- **Blockquotes** — `▶ expandable block:` for text entered by trainee:
  - Main action text → no icon prefix.
  - Treatment (🤒), if it yielded (§2.4) → with icon `🤒`.
  - Other secondary actions (not treatment) → NOT shown in blockquote.
  - If no text was entered → no blockquote.

**Example — two active actions (✈️ flight + 🤒 treatment):**
```
3. <b>Камила И.</b>
   ↳ ✈️ 25 мая через 18 дн.
   ▶ expandable block: перенесли на следующую неделю
   ▶ expandable block: 🤒 антибиотики 2 недели
```
✈️ flight (priority 1) > 🤒 treatment (priority 3) → flight in `↳`, treatment only in blockquote.

**Example — one action without text:**
```
4. <b>Гульнара К.</b>
   ↳ 💊 22 мая 5/21
```
No text entered → no blockquote.

### 1.3. Name abbreviation

| Full name | In list |
|---|---|
| `Дилнора` | `Дилнора` |
| `Гульнара Каримова` | `Гульнара К.` |
| `Камила Исраилова Болатовна` | `Камила И. Б.` |

One word → full. Two+ words → first in full, rest abbreviated to first letter + dot.
On the card — full name (see the main card).

### 1.4. Month abbreviations

Only in `↳` lines of the list. Header and card use full month names.

| RU | янв. | фев. | мар. | апр. | мая | июн. | июл. | авг. | сен. | окт. | ноя. | дек. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UZ | yan. | fev. | mar. | apr. | may | iyn. | iyl. | avg. | sen. | okt. | noy. | dek. |

`мая` / `may` — no dot (already short). Year added only if different from current.

### 1.5. Relative date format

All active `↳` lines use a single format:

| Condition | RU | UZ |
|---|---|---|
| target > today | `{icon} {date} через {N} дн.` | `{icon} {date} {N} k. keyin` |
| target == today | `{icon} сегодня` | `{icon} bugun` |
| target < today | `{icon} {date} ⚠️ {N} дн. назад` | `{icon} {date} ⚠️ {N} k. oldin` |

Closed actions do not appear in list `↳` — they are only visible in idle rows (§1.7) and on the card (see the main card).

### 1.6. Action line format catalog

**🌙 Period — waiting for period to come:**
`🌙 12 мая через 5 дн.` / `🌙 сегодня` / `🌙 5 мая ⚠️ 2 дн. назад`
Blockquote: if trainee entered text (after rescheduling).

**💊 Coke — course is active:**
`💊 22 мая 5/21` — current day / total course. With extension: `💊 22 мая 5/42`. Overdue: `💊 22 мая 21/21 ⚠️ 4 дн. назад`.
Counter: current day / total course length. Standard course = 21 days. With extension = 42 days. Same rule in list, card, and idle.
Blockquote: if trainee entered text (after extension).

**💊🌙 priority in list:** 💊 coke is shown before 🌙 period (if both active).

**🧪 Analyses — scheduled, not at doctor stage:**
`🧪 20 мая через 2 дн.` / `🧪 сегодня` / `🧪 20 мая ⚠️ 3 дн. назад`
Blockquote: only if was rescheduled.

**🥼 Doctor 1st — doctor appointment pending:**
`🥼 15 мая 3 дн. назад`
No blockquote.

**🤒 Treatment — ongoing:**
`🤒 12 мая через 5 дн.` / `🤒 сегодня` / `🤒 12 мая ⚠️ 2 дн. назад`
Blockquote: if trainee entered text.

**🥼🥼 Doctor 2nd — waiting for 2nd doctor verdict:**
`🥼🥼 28 мая через 10 дн.`
Blockquote: if donor text exists.

**🔖 Other (Другое) — active:**
`🔖 30 мая через 23 дн.` / `🔖 сегодня` / `🔖 30 мая ⚠️ 5 дн. назад`
Blockquote: always (task description).

**💉 DIF — scheduled:**
`💉 14 мая через 7 дн.`
Blockquote: if trainee entered text (after rescheduling).

**✈️ Flight — scheduled:**
`✈️ 25 мая через 18 дн.`
Blockquote: if trainee entered text (after rescheduling).

### 1.7. Idle row (💤)

Contact with no active actions (all completed or not started, not 🆕):

`💤 {outcome} {action} {date}` + optional blockquote + optional coke counter.

**Outcome icon** — outcome of the last closed action:
| Outcome | Icon | When |
|---|---|---|
| Closed successfully | ✅ | Period came, coke finished, analyses came, treatment done, other done, DIF done, doctor approved |
| Doctor (🥼/🥼🥼) rejected | 🔴 | 1st or 2nd doctor rejected the candidate. Not the same as ❌ |
| All other negative | ❌ | No-show, stopped coke, cancelled period/other, skipped DIF, didn't fly |

**Action icon** — icon of the most recently closed action (by close date desc). Same-date tiebreak: the action that the trainee closed **last** wins (most recent click).

**Coke counter** — always shown when icon is 💊: `{days taken}/{total course}`.
- Standard course: `16/21` (took 16 days out of 21).
- With 1 extension: `30/42` (took 30 days out of 42).
- Stopped before start: `0/21` (course was scheduled but not started).

**Expandable text (accordion ▶):** shown for ALL close outcomes — ✅ success, ❌ failure, 🔴 rejection. Text source: the last text entered for that action (close reason, extension note, reschedule note). For 🌙 period came and 💊 coke finished: if no close text exists, falls back to the most recent reschedule/extension text. For 🥼🥼 rejection: uses the donor rejection text. If no text at all — no accordion.

Examples (all 17 possible variants):
```
↳ 💤 ✅ 🌙 4 июн.                             ← period came
   ▶ expandable block: перенесли из-за командировки
↳ 💤 ❌ 🌙 12 апр.                             ← period cancelled
   ▶ expandable block: не хочет ждать
↳ 💤 ✅ 💊 15 мая 21/21                        ← coke finished, no extension → no accordion
↳ 💤 ✅ 💊 15 мая 28/42                        ← coke finished after extension
   ▶ expandable block: продлили на 7 дней
↳ 💤 ❌ 💊 5 мая 16/21                         ← coke stopped
   ▶ expandable block: тошнота
↳ 💤 ❌ 💊 5 мая 0/21                          ← coke stopped before start (0 days taken)
↳ 💤 ✅ 🧪 20 апр.                             ← analyses — candidate came → no accordion
↳ 💤 ❌ 🧪 20 апр.                             ← analyses — candidate no-show
   ▶ expandable block: не пришла на приём
↳ 💤 ✅ 🥼 25 апр.                             ← 1st doctor approved → no accordion
↳ 💤 🔴 🥼 25 апр.                             ← 1st doctor rejected
   ▶ expandable block: не подходит по весу
↳ 💤 ✅ 🤒 27 мая                              ← treatment completed
   ▶ expandable block: назначен приём препаратов
↳ 💤 ❌ 🤒 27 мая                              ← not treated
   ▶ expandable block: отказалась лечиться
↳ 💤 ✅ 🥼🥼 28 апр.                           ← 2nd doctor approved → no accordion
↳ 💤 🔴 🥼🥼 28 апр.                           ← 2nd doctor rejected
   ▶ expandable block: малый фолликулярный резерв
↳ 💤 ✅ 🔖 10 мая                              ← other done
   ▶ expandable block: массаж головы
↳ 💤 ❌ 🔖 10 мая                              ← other cancelled
   ▶ expandable block: массаж головы
↳ 💤 ✅ 💉 27 мая                              ← DIF done
   ▶ expandable block: пограничники не пропустили
↳ 💤 ❌ 💉 27 мая                              ← DIF skipped
   ▶ expandable block: аллергия на препарат
↳ 💤 ❌ ✈️ 27 мая                              ← didn't fly
   ▶ expandable block: отказалась лететь
```

### 1.8. Visibility in list — active vs idle

**Core rule: no active action = idle (💤).** A candidate moves to 💤 when ALL her actions are closed or not started. No exceptions — regardless of program type, number of closed actions, or how they closed (success, failure, rejection).

A candidate stays in the active list as long as **any** action is active:
- **🌙💊**: period is being waited for OR coke course is active
- **🧪🥼🤒**: any of these is active — analyses scheduled, doctor 1st pending, treatment ongoing. One action closing does NOT hide the candidate while another remains active.
- **🥼🥼**: doctor 2nd pending — only when the 2nd doctor appointment is **scheduled** (not just because the 1st doctor approved). Surrogacy+donor program: after 1st doctor approves, the candidate is idle until the trainee schedules the 2nd doctor.
- **🔖**: Другое is active
- **✈️💉**: DIF scheduled or flight scheduled

**Doctor rejection (global stop):** when the 1st doctor rejects, ALL active actions are closed at once. The candidate immediately becomes 💤. Treatment closed by rejection shows ❌ (not 🟢). Expandable texts are preserved — if an action had text before the rejection (reschedule note, extension note, treatment description), it stays visible in the closed state.

If 2+ actions active — one in `↳` line (highest priority, with treatment yielding §2.4). Treatment (🤒) when other actions exist is shown only in `▶ expandable block:` with icon. Other secondary actions (not treatment) are not shown.

### 1.9. When ⚠️ appears before the name

`⚠️` before name if there are **hidden** overdue actions — meaning overdue actions that are NOT shown in the `↳` main line. If the only overdue action is already visible in `↳` with its own `⚠️` suffix (e.g. `🧪 28 апр. ⚠️ 27 дн. назад`), the name does NOT get a duplicate `⚠️`.

Overdue conditions:

| Action | Overdue when |
|---|---|
| 🌙 Period | expected date in the past |
| 💊 Coke | course day > total course (21 without extension, 42 with extension) |
| 🧪 Analyses | appointment date in the past |
| 🥼 Doctor 1st | doctor appointment date in the past (when doctor stage is active) |
| 🤒 Treatment | treatment end date in the past |
| 🥼🥼 Doctor 2nd | donor verdict date in the past (when donor stage is active) |
| 🔖 Other | end date in the past |
| ✈️ Flight | flight date in the past |
| 💉 DIF | DIF date in the past |

### 1.10. Returning from card to list

Pressing «◀ Назад» or «◀ К списку» from the card returns the trainee to the **same list state** she left — same filter, same search, same sub-filter, same page. The trainee picks up exactly where she was before opening the card.

**Empty list fallback:** if the list would be empty with the saved filter or search (e.g. the archived contact was the last one in that filter) → the bot automatically clears filter/search and shows page 1 of the full list. The trainee sees a fresh full list instead of a blank screen.

**Same rule for all exits from card:**
- `[◀ К списку]` / `[◀ Назад]` — preserves filter/search/page
- `[🗑 В архив]` → `[✅ Да]` — preserves filter/search/page
- `[↩️ В обзвон]` → `[✅ Да]` — preserves filter/search/page
- `[🟢 Улетела]` → date pick — preserves filter/search/page
- Tab switch (обзвон → потенциальные, помощник → потенциальные) — preserves filter/search/page

**What still resets everything:** `/start` and `[🔄 Обновить]` always return to page 1, no filter, no search.

**Switching back to 💎 Потенциальные from another tab** brings the list to the **bottom of the
chat** as a fresh message (so it never ends up buried under leftover messages), and shows the
**latest data** — while keeping the same page/filter/search she left. Only `/start` and
`[🔄 Обновить]` reset to page 1.

---

## 2. Sorting and grouping

### 2.1. 11 priority groups (top to bottom)

| # | Group | Icon | Condition |
|---|---|---|---|
| 0 | New | 🆕 | Contact added to pipeline but trainee hasn't assigned anything yet (no period, no analyses, no other). First assignment removes 🆕. Re-adding (after return to queue) makes her 🆕 again. |
| 1 | Flight | ✈️ | Flight is scheduled |
| 2 | DIF | 💉 | DIF is scheduled |
| 3 | Doctor 2nd | 🥼🥼 | 2nd doctor appointment is scheduled (surrogacy+donor program only). Candidate is NOT in this group just because 1st doctor approved — only when the trainee actually schedules the 2nd doctor. |
| 4 | Doctor 1st | 🥼 | Doctor 1st appointment is pending |
| 5 | Treatment | 🤒 | Treatment is ongoing |
| 6 | Analyses | 🧪 | Analyses scheduled, not at doctor stage |
| 7 | Coke | 💊 | Coke course is active |
| 8 | Period | 🌙 | Waiting for period to come |
| 9 | Other | 🔖 | Другое is active |
| 10 | Idle | 💤 | All actions completed or not started |

One contact = one group (highest-priority active action, with treatment yielding §2.4). No group headers — the group is identified by the icon in the row.

### 2.2. Within-group sorting

- **Active actions** (🤒, 🥼, 🧪, 💊, 🌙, 🔖, 💉, ✈️): by date of the main action. Overdue first (oldest on top), then upcoming (today → tomorrow → in N days).
- **🆕 New**: by date added to pipeline desc (newest additions first).
- **💤 Idle**: by date added to pipeline desc. Close date does **not** affect position — whoever entered the pipeline more recently is higher.
- Tie-breaker for all: most recently added first.

### 2.3. Promotion with filter

Without filter — main action determined by base priority (§2.1) with treatment yielding (§2.4). With filter — the matched action becomes main (goes into `↳`), but treatment still yields even when filter matches 🤒🥼🧪:
```
Filter [💊🌙] + contact with 💊 coke + 🤒 treatment:
   ↳ 💊 23 мая 6/21                              ← coke main (treatment yields §2.4)
   ▶ expandable block: 🤒 антибиотики  ← treatment in blockquote

Same contact without filter:
   ↳ 💊 23 мая 6/21                              ← coke main (treatment yields)
   ▶ expandable block: 🤒 антибиотики
```

### 2.4. Treatment yielding

Treatment (🤒) has special behavior in the list — both for **rendering** and **position**:

**When treatment yields:** any other active action is present — **except** 🔖 Other. 🔖 is a background task and does not trigger treatment yielding. If 🤒 treatment + 🔖 other are the only active actions, treatment stays as main line.

This applies to actions from any group (🌙, 💊, 🧪, 🥼, 🥼🥼, ✈️, 💉) AND to actions alongside treatment within the same medical track (e.g. analyses retake + treatment = analyses becomes main).

**Rendering:**
- **Only** active action (or only + 🔖) → main line `↳ 🤒` as usual, blockquote with text (no icon).
- **Any** other active action present (not 🔖) → treatment drops out of main line, next highest-priority action becomes main. Treatment shown as `▶ expandable block: 🤒 {text}` after main action's blockquote (only if text exists).
- Other secondary actions (not treatment) are **not shown** in blockquote.

**Position (sorting):**
- **Only** active action (or only + 🔖) → contact positioned in Treatment group (3).
- **Any** other active action present (not 🔖) → treatment is ignored for group assignment. The next highest-priority action determines the group. Example: treatment + coke → positioned in Coke group (7), not Treatment (3).

**Sub-filter:** when treatment yields, the candidate appears in the winning action's sub-filter (e.g. 🧪), NOT in 🤒 sub-filter.

- Rule applies on all list screens (no filter, any filter, including 🤒🥼🧪).
- Card and ⚠️ are not affected.

**Treatment alone — main line (no yielding):**
```
1. <b>Саида</b>
   ↳ 🤒 3 июн. через 11 дн.
   ▶ expandable block: антибиотики 2 недели
```

**Treatment + coke (coke has no text):**
```
2. <b>Камила</b>
   ↳ 💊 8 июн. 5/21
   ▶ expandable block: 🤒 антибиотики 2 недели
```
Coke becomes main. Treatment in blockquote with 🤒 icon.

**Treatment + coke (coke has text after extension):**
```
3. <b>Камила</b>
   ↳ 💊 8 июн. 5/21
   ▶ expandable block: начала со 2го дня
   ▶ expandable block: 🤒 антибиотики 2 недели
```
Two blockquotes: coke's text (no icon), then treatment's text (🤒 icon).

**Treatment + flight (flight wins):**
```
4. <b>Гавхар</b>
   ↳ ✈️ 15 июн. через 23 дн.
   ▶ expandable block: 🤒 антибиотики 2 недели
```
✈️ (priority 1) > 🤒 (priority 3). Coke (if active) is invisible — not treatment, not shown.

**Treatment without text + coke — treatment invisible:**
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
Period is not treatment → not shown in blockquote. Only main action visible.

**Treatment overdue + coke — ⚠️ still works:**
```
7. ⚠️ <b>Матлюба</b>
   ↳ 💊 8 июн. 5/21
   ▶ expandable block: 🤒 воспаление
```
⚠️ because treatment is overdue. Treatment in blockquote (yielded).

**Treatment + analyses retake (both medical actions):**
```
8. <b>Наргиза</b>
   ↳ 🧪 22 мая ⚠️ 4 дн. назад
   ▶ expandable block: 🤒 препараты железа 30 дней
```
Analyses retake becomes main (priority 6). Treatment yields — same rule, even though both are medical actions in the same area.

**Treatment + 🔖 Other (no yielding):**
```
9. <b>Дилноза</b>
   ↳ 🤒 3 июн. через 11 дн.
   ▶ expandable block: антибиотики 2 недели
```
🔖 does not trigger treatment yielding. Treatment stays as main line.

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

| Button | Who appears here |
|---|---|
| `🆕` | Contacts just added to the pipeline (fresh cycle, no actions yet) |
| `💊🌙` | Contacts whose highest-priority active action is 🌙 period or 💊 coke |
| `🤒🥼🧪` | Contacts whose highest-priority active action is 🧪 analyses, 🥼 doctor, 🤒 treatment, or 🥼🥼 donor |
| `🔖` | Contacts whose highest-priority active action is 🔖 Другое |
| `✈️💉` | Contacts whose highest-priority active action is 💉 DIF or ✈️ flight |
| `💤` | No active actions, not new |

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

**Example:** contact has ✈️ flight + 🤒 treatment + 💊 coke active simultaneously → appears ONLY in `✈️💉` (flight has priority 1). She does NOT appear in `🤒🥼🧪` or `💊🌙`.

**Sub-filter exclusion for 💊🌙:** when both 💊 coke and 🌙 period are active, the 🌙 sub-filter excludes that contact (shows in 💊 sub-filter only, because coke has higher priority).

**Treatment yielding in sub-filter:** when 🤒 treatment + another action like 🧪 analyses are both active, the candidate appears in the other action's sub-filter (🧪), NOT in 🤒. Treatment yielding applies to sub-filters the same way it applies to the main list.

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
| `💊🌙` | `💊` coke, `🌙` period |
| `🤒🥼🧪` | `🤒` treatment, `🥼` doctor (1st or donor verdict), `🧪` analyses, `🥼🥼` donor |
| `✈️💉` | `✈️` flight, `💉` DIF |

Level 2 keyboard (example: 💊🌙, coke selected):
```
[1][2][3]
[⏮][◀] 1/2 [▶][⏭]
[💊🟢] [🌙🔵]
[◀ Назад] [🗑 Сбросить]
```

Single-icon categories (`🆕`, `🔖`, `💤`) have no sub-filters.

### 3.5. Back navigation — 3 levels

`[◀ Назад]` goes back one level. **Never resets the filter.** All active filters stay green.

| From | What `[◀ Назад]` does | What trainee sees |
|---|---|---|
| Level 2 (sub-filter screen) | Goes back to Level 1 | 6-category overlay. Active category button green. List stays filtered (by sub-filter if one was selected, or by category if not). |
| Level 1 (category screen) | Goes back to the list | Main list with filter still active. `🎯` button green. |
| No filter | Hides overlay | Main list without filter buttons |

`[🗑 Сбросить]` — the **only** way to clear a filter. At any level: removes all filters → main unfiltered list.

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
| `🤒🥼🧪` | 🥼🥼 donor → 🥼 doctor 1st → 🤒 treatment → 🧪 analyses |
| `✈️💉` | ✈️ flight → 💉 DIF |
| `🆕` / `🔖` / `💤` | single group |

Tie-breaker: most recently added first.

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

Blue (primary). Pressing → main message redrawn as contact card (see the main card).
Card selection + pagination are visible on ALL screens (list, filter overlay, search overlay) — always when there are records. Empty list hides both rows.

---

## 6. Empty states

### 6.1. By filter category

| Category | RU | UZ |
|---|---|---|
| 🆕 | `🆕 Новых нет` | `🆕 Yangilari yo'q` |
| 💊🌙 | `🌙 Нет активных циклов` | `🌙 Faol sikllar yo'q` |
| 🤒🥼🧪 | `🧪 Нет активных анализов или лечения` | `🧪 Faol tahlillar yoki davolanish yo'q` |
| 🔖 | `🔖 Никто не в «Другое»` | `🔖 Hech kim «Boshqa» da emas` |
| ✈️💉 | `💉 Нет активных ДИФ или финалов` | `💉 Faol DIF yoki finallar yo'q` |
| 💤 | `💤 Никто не простаивает` | `💤 Hech kim bo'sh turmagan` |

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

`[🔄 Обновить]` / `[🔄 Yangilash]` — 🔵 primary. Redraws with fresh data. **Resets filter, search and page** (returns to full list, page 1). Popup: `✅ Обновлено {HH:MM}` / `✅ Yangilandi {HH:MM}`.

### 7.2. Return from card

`[◀ К списку]` → list with the same filter, search, and page that were active before the card was opened (see §1.10). If the list is empty with those settings — full list, page 1.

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

---

## 9. What is saved between screens

Filter, search query, sub-filter, and page number **are saved** when the trainee opens a card and comes back — she returns to the same list state (see §1.10). This works for all ways of leaving the card: `[◀ К списку]`, archive, return to queue, fly to program, and tab switch back to потенциальные.

If the saved filter/search produces an empty list (e.g. the last contact in that filter was archived) — the bot clears everything and shows page 1 of the full list.

**What resets everything:** `/start` and `[🔄 Обновить]` always clear filter, search, sub-filter, and return to page 1.
