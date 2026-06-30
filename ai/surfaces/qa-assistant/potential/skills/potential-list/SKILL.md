---
name: potential-list
description: Use when the manager asks how to read the 💎 Potential list — the one redrawn message, the header, the row formats (new, active, idle), the action lines and their icons, the expandable note blocks, the overdue ⚠️ mark, and how a woman enters or leaves the list.
---

# Candidate list — reading the list

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

This skill covers **how a list row reads**. For why a candidate sits where she does (sorting, the priority groups, treatment yielding) see **potential-list-sorting**. For the controls — 🎯 filter, 🔍 search, pagination, empty states, switching to 📞 Calling (the call queue) — see **potential-list-filters-search**. For what opens when a row is tapped see **potential-main-card**.

The manager sees the candidate list in the 💎 Potential tab. The screen always shows **one message** that is redrawn on every action (page change, filter, opening a card). Tabs at the top: `[📞 Calling] [· 💎 Potential ·]` — the call queue and the Potential list.

**Why one redrawn message and not a stream:** the list must always show the freshest state and never leave stale copies the manager could act on by mistake. A single message that is rewritten in place means there is exactly one source of truth on screen — no scrolling through old lists, no acting on an outdated row.

A contact is visible in the list when **all three** conditions are met:
1. Assigned to this manager
2. Has an active status
3. Was added to the pipeline

All three are required together: a woman assigned but not yet moved into 💎 Potential, or one whose status is no longer active, simply does not appear — this keeps each manager's list to exactly her own live candidates.

**How a contact enters the list (3 ways):**
- Manager presses 🟢 "wants in the program" after a call → candidate appears as 🆕 (a "hot" candidate)
- Manager presses 💬 "thinking" after a call → candidate appears as 🆕 (a "warm" candidate)
- Manager adds a contact manually via Mini App (➕) → candidate appears as 🆕 (a "hot" candidate)

In all three cases the candidate appears in the list **immediately** after the press, and **stays** there until she leaves by one of the ways below. A woman added manually through the Mini App goes **straight into the 💎 Potential list** — she does **not** appear in the 📞 call queue.

**How a contact leaves the list (4 ways):**
- 🟢 "joined the program" → joined the program, disappears from list
- 🗑 archive → moved to archive, disappears
- ↩️ back to call queue → returned to call queue, disappears
- Reassignment to another manager → disappears for this manager

**How to open the list:** switch to the 💎 Potential tab from the 📞 call queue, or `/start` (recreates the main message).

---

## 1. List screen

```
<b>🗓 Fri, 23 May</b>  <b>5/28</b>
┈┈┈┈┈┈┈┈┈┈┈┈

1. <b>Dilnora</b> 🆕
2. <b>Zarema</b> 🆕
3. ⚠️🤰🥚 <b>Shakhnoza Khamidova</b>
   ↳ 🌙 12 May · in 5 days
   ▶ expandable block: rescheduled due to illness
4. 🤰 <b>Gulnara Karimova</b>
   ↳ 💊 22 May 5/21
5. 🥚 <b>Kamila Israilova</b>
   ↳ 🧪 20 May · in 2 days

[1][2][3][4][5]
[⏮][◀] 1/6 [🧪 ▶][⏭]
[🎯 Filter] [🔄 Refresh]
[🔍 Search]
```
The 🎯/🔄/🔍 control-button labels are tabled in the potential-list-filters-search skill. The numbered card buttons `[1]…[5]` and the `[⏮][◀] … [▶][⏭]` pager are emoji/number-only. The row lines (`🌙 12 May · in 5 days`, etc.) render in the manager's language using the date format in §1.5 and the month names in §1.4.

### 1.1. Header

`<b>🗓 {weekday}, {day} {month}</b>  <b>{shown}/{total}</b>` + separator `┈` × 12.
- No filter/search: shown = total (all contacts).
- With filter: shown = filtered count, total = all contacts.
- With search: shown = matched count, total = all contacts.

Weekday short names — see the §"All strings" header table.

**Why two numbers `shown/total`:** when a filter or search is on, the manager must see both how many match right now AND how many candidates she has in total, so she never thinks a filter "lost" anyone — the total stays in view.

### 1.2. Row format

**New (🆕):** `{N}. <b>{Name}</b> 🆕`
**With active action:** `{N}. {⚠️}{program icon} <b>{Name}</b>` + `   ↳ {action line}` + blockquotes.
**Idle (💤):** `{N}. {program icon} <b>{Name}</b>` + `   ↳ 💤 {✅/❌/🔴} {action icon} {date}`.
- Name in bold. No name: the "no name" placeholder (§"All strings" row-labels table).
- `⚠️` before name if any action is overdue (§1.9).
- **Program icon before the name** — 🤰 surrogate, 🤰🥚 surrogate + donor, 🥚 donor (matching the card 🎯 line; a rejected donor shows the downgraded surrogate icon). The overdue `⚠️` comes FIRST, the program icon is glued straight to it (no space between the two icons), then ONE space before the name. No icon when the program is not chosen, AND no icon on a 🆕 row — even a re-entered girl who still remembers an old program shows `Name 🆕` without it; the icon returns once 🆕 disappears.
- **One `↳` line** — the highest-priority action (see potential-list-sorting), with treatment yielding. No second `↳` line.
- **Blockquotes** — `▶ expandable block:` for text entered by manager:
  - Main action text → no icon prefix.
  - Treatment (🤒), if it yielded → with icon `🤒`.
  - Other secondary actions (not treatment) → NOT shown in blockquote.
  - If no text was entered → no blockquote.
  - **Bold emphasis renders as bold:** the active-stage note block now renders the same `**bold**` emphasis the bot writes on the card (e.g. a normalized note with an emphasized phrase), instead of showing the raw `**…**` markers. The candidate's name above is still shown verbatim — only the note body is formatted.

**Why only one `↳` line:** a row must stay glanceable in a list of many candidates. Showing every active action would make rows tall and noisy, so the row commits to the single most urgent action; the rest is reachable on the card. Treatment is the one exception that may also appear as a labelled blockquote, because its written details (drugs, duration) matter even when another action is more urgent.

**Example — two active actions (✈️ flight + 🤒 treatment):**
```
3. <b>Kamila Israilova</b>
   ↳ ✈️ 25 May · in 18 days
   ▶ expandable block: rescheduled to next week
   ▶ expandable block: 🤒 antibiotics for 2 weeks
```
✈️ flight (top priority) wins the `↳`; treatment shows only in a blockquote with its 🤒 icon.

**Example — one action without text:**
```
4. <b>Gulnara Karimova</b>
   ↳ 💊 22 May 5/21
```
No text entered → no blockquote.

### 1.3. Name shown in full

The list shows the candidate's **full name** exactly as stored, only with surrounding spaces trimmed. There is no abbreviation — `Gulnara Karimova` stays `Gulnara Karimova`, not `Gulnara K.`.

If the name is empty → the "no name" placeholder (§"All strings" row-labels table).

**Why the full name and not initials:** an earlier version shortened multi-word names to first-name + initials to save row width, but that made two candidates with the same first name almost indistinguishable at a glance. The list now always shows the whole name; the card shows the same full name (see potential-main-card).

### 1.4. Month abbreviations

Only in `↳` lines of the list. Header and card use full month names. The twelve RU/UZ short forms are in the §"All strings" month table. May is the only month with no dot (already short). Year added only if different from current.

### 1.5. Relative date format

All active `↳` lines use a single format — `{icon} {date} + in N days`, `{icon} + today`, or `{icon} {date} + ⚠️ N days ago`; the exact RU/UZ forms are in the §"All strings" relative-date table.

Closed actions do not appear in list `↳` — they are only visible in idle rows (§1.7) and on the card (see potential-main-card).

**Why both an exact date and a relative count:** the date tells the manager *when*, the "in N days" / "N days ago" count tells her *how urgent* at a glance. The ⚠️ on a past date makes a missed deadline impossible to overlook while scanning.

### 1.6. Action line format catalog

**🌙 Period — waiting for period to come:**
`🌙 12 May · in 5 days` / `🌙 today` / `🌙 5 May · ⚠️ 2 days ago`
Blockquote: if manager entered text (after rescheduling).

**💊 Coke — course is active:**
`💊 22 May 5/21` — current day / total course. With extension: `💊 22 May 5/42`. Overdue: `💊 22 May 21/21 · ⚠️ 4 days ago`.
Counter: current day / total course length. Standard course = 21 days. With extension = 42 days. Same rule in list, card, and idle.
Blockquote: if manager entered text (after extension).

**💊🌙 priority in list:** 💊 coke is shown before 🌙 period (if both active).

**🧪 Analyses — scheduled, not at doctor stage:**
`🧪 20 May · in 2 days` / `🧪 today` / `🧪 20 May · ⚠️ 3 days ago`
Blockquote: only if was rescheduled.

**🥼 Doctor 1st — doctor appointment pending:**
`🥼 15 May · 3 days ago`
No blockquote.

**🤒 Treatment — ongoing:**
`🤒 12 May · in 5 days` / `🤒 today` / `🤒 12 May · ⚠️ 2 days ago`
Blockquote: if manager entered text.

**🥼🥼 Doctor 2nd — waiting for 2nd doctor verdict:**
`🥼🥼 28 May · in 10 days`
Blockquote: if donor text exists.

**🔖 Other — active:**
`🔖 30 May · in 23 days` / `🔖 today` / `🔖 30 May · ⚠️ 5 days ago`
Blockquote: always (task description).

**💉 DIF — scheduled:**
`💉 14 May · in 7 days`
Blockquote: if manager entered text (after rescheduling).

**✈️ Flight — scheduled:**
`✈️ 25 May · in 18 days`
Blockquote: if manager entered text (after rescheduling).

### 1.7. Idle row (💤)

Contact with no active actions (all completed or not started, not 🆕):

`💤 {outcome} {action} {date}` + optional blockquote + optional coke counter.

**Outcome icon** — outcome of the last closed action:
| Outcome | Icon | When |
|---|---|---|
| Closed successfully | ✅ | Period came, coke finished, coke auto-stopped by a DIF injection, analyses came, treatment done, other done, DIF done, doctor approved |
| Doctor (🥼/🥼🥼) rejected | 🔴 | 1st or 2nd doctor rejected the candidate. Not the same as ❌ |
| All other negative | ❌ | No-show, manually stopped coke, cancelled period/other, skipped DIF, didn't fly |

**Why a 💤 row still shows an icon and outcome:** an idle candidate is waiting for the manager's next decision, so the row must remind her of the LAST thing that happened — was the last step a success, a failure, or a doctor's rejection — without opening the card. The 🔴 doctor rejection is kept distinct from the ordinary ❌ because it changes what the manager may do next (only archive is allowed).

**Action icon** — icon of the most recently closed action (by close date desc). Same-date tiebreak: the action that the manager closed **last** wins (most recent click).

**Coke counter** — always shown when icon is 💊: `{days taken}/{total course}`.
- Standard course: `16/21` (took 16 days out of 21).
- With 1 extension: `30/42` (took 30 days out of 42).
- Stopped before start: `0/21` (course was scheduled but not started).

**Expandable text (accordion ▶):** shown for ALL close outcomes — ✅ success, ❌ failure, 🔴 rejection. Text source: the last text entered for that action (close reason, extension note, reschedule note). For 🌙 period came and 💊 coke finished: if no close text exists, falls back to the most recent reschedule/extension text. For a 💊 coke auto-stopped by a DIF injection: the synthesized «Coke auto-stop reason» (track-a §8), not a manager-typed reason. For 🥼🥼 rejection: uses the donor rejection text. If no text at all — no accordion.

Examples (all 18 possible variants):
```
↳ 💤 ✅ 🌙 4 Jun                              ← period came
   ▶ expandable block: rescheduled due to a work trip
↳ 💤 ❌ 🌙 12 Apr                             ← period cancelled
   ▶ expandable block: does not want to wait
↳ 💤 ✅ 💊 15 May 21/21                        ← coke finished, no extension → no accordion
↳ 💤 ✅ 💊 15 May 28/42                        ← coke finished after extension
   ▶ expandable block: extended by 7 days
↳ 💤 ❌ 💊 5 May 16/21                         ← coke stopped manually
   ▶ expandable block: nausea
↳ 💤 ✅ 💊 10 May 10/21                        ← coke auto-stopped by a DIF injection (success)
   ▶ expandable block: «Coke auto-stop reason» (synthesized, see track-a §8)
↳ 💤 ❌ 💊 5 May 0/21                          ← coke stopped before start (0 days taken)
↳ 💤 ✅ 🧪 20 Apr                             ← analyses — candidate came → no accordion
↳ 💤 ❌ 🧪 20 Apr                             ← analyses — candidate no-show
   ▶ expandable block: did not show up for the appointment
↳ 💤 ✅ 🥼 25 Apr                             ← 1st doctor approved → no accordion
↳ 💤 🔴 🥼 25 Apr                             ← 1st doctor rejected
   ▶ expandable block: unsuitable by weight
↳ 💤 ✅ 🤒 27 May                              ← treatment completed
   ▶ expandable block: medication course prescribed
↳ 💤 ❌ 🤒 27 May                              ← not treated
   ▶ expandable block: refused treatment
↳ 💤 ✅ 🥼🥼 28 Apr                           ← 2nd doctor approved → no accordion
↳ 💤 🔴 🥼🥼 28 Apr                           ← 2nd doctor rejected
   ▶ expandable block: low follicular reserve
↳ 💤 ✅ 🔖 10 May                              ← other done
   ▶ expandable block: head massage
↳ 💤 ❌ 🔖 10 May                              ← other cancelled
   ▶ expandable block: head massage
↳ 💤 ✅ 💉 27 May                              ← DIF done
   ▶ expandable block: border guards did not let her through
↳ 💤 ❌ 💉 27 May                              ← DIF skipped
   ▶ expandable block: allergy to the medication
↳ 💤 ❌ ✈️ 27 May                              ← didn't fly
   ▶ expandable block: refused to fly
```

### 1.8. Visibility in list — active vs idle

**Core rule: no active action = idle (💤).** A candidate moves to 💤 when ALL her actions are closed or not started. No exceptions — regardless of program type, number of closed actions, or how they closed (success, failure, rejection).

A candidate stays in the active list as long as **any** action is active:
- **🌙💊**: period is being waited for OR coke course is active
- **🧪🥼🤒**: any of these is active — analyses scheduled, doctor 1st pending, treatment ongoing. One action closing does NOT hide the candidate while another remains active.
- **🥼🥼**: doctor 2nd pending — only when the 2nd doctor appointment is **scheduled** (not just because the 1st doctor approved). Surrogacy+donor program: after 1st doctor approves, the candidate is idle until the manager schedules the 2nd doctor.
- **🔖**: Other is active
- **✈️💉**: DIF scheduled or flight scheduled

**Why idle is its own state and not "done":** an idle candidate has not left the pipeline — she is simply between steps and waiting for the manager to assign the next one. Keeping her visible (instead of hiding her like an enrolled or archived woman) is what stops candidates from being forgotten between steps.

**Doctor rejection (global stop):** when the 1st doctor rejects, ALL active actions are closed at once. The candidate immediately becomes 💤. Treatment closed by rejection shows ❌ (not 🟢). Expandable texts are preserved — if an action had text before the rejection (reschedule note, extension note, treatment description), it stays visible in the closed state.

If 2+ actions active — one in `↳` line (highest priority, with treatment yielding). Treatment (🤒) when other actions exist is shown only in `▶ expandable block:` with icon. Other secondary actions (not treatment) are not shown.

### 1.8a. A woman with damaged saved data is temporarily hidden

If one woman's saved data is damaged (for example a stored date that the bot can no longer read), she is temporarily hidden from the list instead of breaking the whole list. The rest of the list — and the filter counters — stay correct. The owner is notified so the data can be fixed by hand, and the woman reappears in the list once it is repaired.

**Why hide one row instead of failing the whole list:** before, a single damaged record could make the entire list fail to open, leaving the manager with a blank screen and every other woman invisible. Hiding just the one broken row keeps everyone else reachable while the owner repairs the data.

### 1.9. When ⚠️ appears before the name

`⚠️` before name if there are **hidden** overdue actions — meaning overdue actions that are NOT shown in the `↳` main line. If the only overdue action is already visible in `↳` with its own `⚠️` suffix (e.g. `🧪 28 Apr · ⚠️ 27 days ago`), the name does NOT get a duplicate `⚠️`.

**Why only for hidden overdue actions:** the ⚠️ before the name exists to warn about overdue work the manager can't see in the single `↳` line. If the overdue action is already on screen with its own ⚠️, a second mark by the name would be noise — so it is suppressed to keep the warning meaningful.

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

Pressing ◀ Back / ◀ To list from the card returns the manager to the **same list state** she left — same filter, same search, same sub-filter, same page. The manager picks up exactly where she was before opening the card.

**Why the exact state is restored:** a manager working through a filtered page of candidates would lose her place if every card return reset the list. Restoring filter, search, sub-filter and page lets her open a card, act, and come straight back to the same row she was on. (Full rules for saved state and what resets it are in potential-list-filters-search.)

**Empty list fallback:** if the list would be empty with the saved filter or search (e.g. the archived contact was the last one in that filter) → the bot automatically clears filter/search and shows page 1 of the full list. The manager sees a fresh full list instead of a blank screen.

**Same rule for all exits from card:**
- [◀ To list] / [◀ Back] — preserves filter/search/page
- [🗑 Archive] → [✅ Yes] — preserves filter/search/page
- [↩️ Back to calls] → [✅ Yes] — preserves filter/search/page
- [🟢 Flew out] → date pick — preserves filter/search/page
- Tab switch (📞 calls → 💎 Potential, assistant → 💎 Potential) — preserves filter/search/page

**What still resets everything:** `/start` and [🔄 Refresh] always return to page 1, no filter, no search.

**Switching back to the 💎 Potential tab from another tab** brings the list to the **bottom of the chat** as a fresh message (so it never ends up buried under leftover messages), and shows the **latest data** — while keeping the same page/filter/search she left. Only `/start` and [🔄 Refresh] reset to page 1.

---

## All strings (RU / UZ)

Complete verbatim reference of every on-screen string this screen can show. Uzbek is taken letter-for-letter from the rendering code; dates and relative counters come from the calendar.

**Header**

| RU | UZ |
|---|---|
| `🗓 Пн, {день} января` | `🗓 Dush, {день} yanvar` |
| `🗓 Вт, {день} февраля` | `🗓 Sesh, {день} fevral` |
| `🗓 Ср, {день} марта` | `🗓 Chor, {день} mart` |
| `🗓 Чт, {день} апреля` | `🗓 Pay, {день} aprel` |
| `🗓 Пт, {день} мая` | `🗓 Juma, {день} may` |
| `🗓 Сб, {день} июня` | `🗓 Shan, {день} iyun` |
| `🗓 Вс, {день} июля` | `🗓 Yak, {день} iyul` |
| `📋 Потенциальные ({total})` | `📋 Potensial ({total})` |
| `📋 Потенциальные ({shown}/{total} • Фильтр: {filter})` | `📋 Potensial ({shown}/{total} • Filtr: {filter})` |

(Full weekday set — RU: `Пн`/`Вт`/`Ср`/`Чт`/`Пт`/`Сб`/`Вс`; UZ: `Dush`/`Sesh`/`Chor`/`Pay`/`Juma`/`Shan`/`Yak`. Full month names in the header — RU: `января`…`декабря`; UZ: `yanvar`…`dekabr`.)

**Row labels**

| RU | UZ |
|---|---|
| `без имени` | `ismsiz` |
| `💤` | `💤` |

**Relative-date forms** (in `↳` lines)

| RU | UZ |
|---|---|
| `{icon} {дата} через {N} дн.` | `{icon} {дата} {N} k. keyin` |
| `{icon} сегодня` | `{icon} bugun` |
| `⚠️ {N} дн. назад` | `⚠️ {N} k. oldin` |
| `{N} дн. назад` (без ⚠️) | `{N} k. oldin` (без ⚠️) |

CRITICAL: future = `{N} k. keyin`, overdue = `⚠️ {N} k. oldin` — NOT `kundan keyin`.

**Month abbreviations** (only in `↳` lines)

| RU | UZ |
|---|---|
| `янв.` | `yan.` |
| `фев.` | `fev.` |
| `мар.` | `mar.` |
| `апр.` | `apr.` |
| `мая` | `may` |
| `июн.` | `iyn.` |
| `июл.` | `iyl.` |
| `авг.` | `avg.` |
| `сен.` | `sen.` |
| `окт.` | `okt.` |
| `ноя.` | `noy.` |
| `дек.` | `dek.` |

`мая` / `may` — no dot (already short). Year added only if different from the current year.

**Empty / placeholder**

| RU | UZ |
|---|---|
| `📋 Потенциальные\n\nПока нет кандидаток.\nЗакончи обзвон — они появятся здесь.` | `📋 Potensial\n\nHozircha nomzodlar yo'q.\nQo'ng'iroqlarni tugating — ular shu yerda paydo bo'ladi.` |
| `<b>«Ничего не найдено»</b>` | `<b>«Hech narsa topilmadi»</b>` |
