---
name: potential-list-sorting
description: Use when the manager asks why a candidate sits where she does in the list — the priority groups (🆕, ✈️, 💉, 🥼🥼, 🥼, 🤒, 🧪, 💊, 🌙, 🔖, 💤), the order inside a group, how a filter promotes the matched action, and why treatment yields to other actions.
---

# Candidate list — sorting and grouping

> **!! STRICT RULE !!**
> This document describes ONLY what the trainee sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

This skill explains the ORDER of the list. For how each row reads see **potential-list**; for the 🎯 filter and 🔍 search controls see **potential-list-filters-search**.

The list is sorted top to bottom by urgency: the candidate who needs attention soonest is on top. There are no group headers — the icon on each row tells the trainee which group it belongs to.

---

## 1. The 11 priority groups (top to bottom)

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

One contact = one group (highest-priority active action, with treatment yielding §4). No group headers — the group is identified by the icon in the row.

**Why this exact order:** the groups run from the steps closest to the goal (a scheduled flight is the last step before enrolment, so ✈️ is on top) down to the earliest and least time-critical (🌙 period, 🔖 other), with 🆕 above everything because a brand-new candidate has had no attention at all, and 💤 idle at the very bottom because she is waiting on the trainee, not on a deadline. Sorting by stage rather than by date keeps the most advanced candidates — the ones closest to flying — from being buried under earlier-stage work.

**Why 🆕 returns when she re-enters:** a woman who was returned to calling and then re-enters the pipeline starts a fresh cycle with nothing assigned, so she is genuinely new work again — the 🆕 group surfaces her so the trainee restarts her properly.

## 2. Within-group sorting

- **Active actions** (🤒, 🥼, 🧪, 💊, 🌙, 🔖, 💉, ✈️): by date of the main action. Overdue first (oldest on top), then upcoming (today → tomorrow → in N days).
- **🆕 New**: by date added to pipeline desc (newest additions first).
- **💤 Idle**: by date added to pipeline desc. Close date does **not** affect position — whoever entered the pipeline more recently is higher.
- Tie-breaker for all: most recently added first.

**Why overdue rises to the top inside a group:** within one stage the most pressing case is the one already past its date, and the longer it has been overdue the more pressing it is — so the oldest overdue sits highest, then today's, then the future ones. This makes the top of each group the trainee's true "do first" list.

## 3. Promotion with filter

Without filter — main action determined by base priority (§1) with treatment yielding (§4). With filter — the matched action becomes main (goes into `↳`), but treatment still yields even when filter matches 🤒🥼🧪:
```
Filter [💊🌙] + contact with 💊 coke + 🤒 treatment:
   ↳ 💊 23 мая 6/21                              ← coke main (treatment yields §4)
   ▶ expandable block: 🤒 антибиотики  ← treatment in blockquote

Same contact without filter:
   ↳ 💊 23 мая 6/21                              ← coke main (treatment yields)
   ▶ expandable block: 🤒 антибиотики
```

**Why the filter promotes the matched action:** when the trainee filters for, say, coke, she is working on coke right now — so the row should lead with the coke line even if another action would normally outrank it. The list adapts the `↳` line to the task she chose, instead of forcing her to read past a higher-priority action she is not focused on.

## 4. Treatment yielding

Treatment (🤒) has special behavior in the list — both for **rendering** and **position**:

**When treatment yields:** any other active action is present — **except** 🔖 Other. 🔖 is a background task and does not trigger treatment yielding. If 🤒 treatment + 🔖 other are the only active actions, treatment stays as main line.

This applies to actions from any group (🌙, 💊, 🧪, 🥼, 🥼🥼, ✈️, 💉) AND to actions alongside treatment within the same medical track (e.g. analyses retake + treatment = analyses becomes main).

**Rendering:**
- **Only** active action (or only + 🔖) → main line `↳ 🤒` as usual, blockquote with text (no icon).
- **Any** other active action present (not 🔖) → treatment drops out of main line, next highest-priority action becomes main. Treatment shown as `▶ expandable block: 🤒 {text}` after main action's blockquote (only if text exists).
- Other secondary actions (not treatment) are **not shown** in blockquote.

**Position (sorting):**
- **Only** active action (or only + 🔖) → contact positioned in Treatment group (5).
- **Any** other active action present (not 🔖) → treatment is ignored for group assignment. The next highest-priority action determines the group. Example: treatment + coke → positioned in Coke group (7), not Treatment (5).

**Sub-filter:** when treatment yields, the candidate appears in the winning action's sub-filter (e.g. 🧪), NOT in 🤒 sub-filter.

- Rule applies on all list screens (no filter, any filter, including 🤒🥼🧪).
- Card and ⚠️ are not affected.

**Why treatment yields to everything except 🔖:** treatment usually runs in parallel with whatever else the girl is doing — she keeps taking her course while she waits for analyses, a doctor, a flight. The thing the trainee must act on is that *other* action with its own deadline; the treatment is ongoing background. So the row leads with the other action and keeps treatment as a labelled note. 🔖 Другое is the one exception because it is itself a pure "waiting" reason that blocks everything else — there is nothing to yield to.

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
✈️ (top priority) > 🤒. Coke (if active) is invisible — not treatment, not shown.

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
Analyses retake becomes main. Treatment yields — same rule, even though both are medical actions in the same area.

**Treatment + 🔖 Other (no yielding):**
```
9. <b>Дилноза</b>
   ↳ 🤒 3 июн. через 11 дн.
   ▶ expandable block: антибиотики 2 недели
```
🔖 does not trigger treatment yielding. Treatment stays as main line.
