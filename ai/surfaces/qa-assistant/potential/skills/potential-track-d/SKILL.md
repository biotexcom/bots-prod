---
name: potential-track-d
description: Use when the manager asks about the 💉 injection step and the ✈️ flight step — how each is recorded, the dates and overdue marks, rescheduling, repeating a cycle, and the flight finale that ends her time in the pipeline.
---

# Track D — 💉 DIF + ✈️ Flight

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

Two independent actions on the main card. Each has its own button. Can do one without the other, both at once, or neither.

---

## 1. 💉 DIF — injection

**What DIF is (its role here):** DIF is a dated injection step the manager schedules for the candidate ahead of the flight, as part of preparing her for the program. The bot tracks it purely as a dated action — set a date, then mark it done (injected), rescheduled, or cancelled — independently of the flight (neither one chains into the other).

### Button on main card

`[💉 DIF]` — always visible.
- 🔵 blue — DIF not assigned or already done/cancelled (can start new cycle)
- 🟢 green — date assigned, waiting for injection
- 🔴 red — blocked (doctor rejected or 📝 Other active)

### What happens when pressed

If no date → calendar opens directly, pick a date → card shows `💉 20 May · in 6 days`

If date exists → DIF sub-card opens:

```
👩 Zulfiya
27 y.o.  📍 Samarkand region

🎯 Surrogate + donor

💉 20 May · in 6 days

[🟢 Injected]   [📅 Reschedule]
[◀ Back]        [❌ Cancel]
```
All four button labels are in the §"All strings" buttons table.

After a reschedule — expandable block ▶ with the reason below the DIF line.

If program not chosen — no `🎯` line.

### Sub-card buttons

`[🟢 Injected]` — calendar → pick injection date → card shows `🟢 💉 25 May`. Button `[💉 DIF]` becomes blue again — can schedule a new injection. **If a coke course is still active at that moment, it is automatically stopped by the injection** (the only automatic coke stop in Track D). That stopped coke is shown as a success: its Track A line becomes 🟢 💊 with the «Coke auto-stop reason» expandable, NOT a ❌ (see the track-a skill §3.5 / §4).

`[📅 Reschedule]` — type reason → pick new date → line updates with new date and expandable block.

`[❌ Cancel]` — type reason → pick cancel date → card shows `❌ 💉 23 May` + expandable. Button becomes blue again — can start over.

`[◀ Back]` — back to main card.

### How DIF looks on main card

| State | Display |
|---|---|
| Scheduled, on time | `🟡 💉 20 May · in 6 days` |
| Today | `🟡 💉 today` |
| Overdue | `🟠 💉 14 May ⚠️ 9 days ago` |
| Done | `🟢 💉 25 May` |
| Cancelled | `❌ 💉 12 May` + expandable |

### Repeat cycle

After done or cancelled — button is blue. Press → calendar → new cycle. Old line replaced.

On the sub-card of a repeat cycle, a circle before the icon:
- 🟢 — previous injection was done
- ❌ — previous was cancelled

---

## 2. ✈️ Flight — travel to program

### Button on main card

`[✈️ Flight]` — always visible.
- 🔵 blue — flight not assigned or didn't fly (can start new cycle)
- 🟢 green — date assigned, waiting for flight
- 🔴 red — blocked (doctor rejected or 📝 Other active)

### What happens when pressed

If no date → calendar opens directly, pick flight date → card shows `✈️ 25 May · in 18 days`

If date exists → flight sub-card opens:

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🟡 ✈️ 25 May · in 18 days

[🟢 Flew]      [📅 Reschedule]
[◀ Back]       [❌ Didn't fly]
```
All four button labels are in the §"All strings" buttons table.

After a reschedule — expandable block with the reason:

```
🟡 ✈️ 3 Jun · in 11 days
<blockquote expandable><reason></blockquote>
```

Overdue:
```
🟠 ✈️ 20 May ⚠️ 3 days ago
```

Without program (clean card, candidate flies directly):
```
👩 Lola
22 y.o.  📍 Bukhara region

✈️ 25 May · in 18 days

[🟢 Flew]      [📅 Reschedule]
[◀ Back]       [❌ Didn't fly]
```
No `🎯` line — program not yet chosen.

### Sub-card buttons

`[🟢 Flew]` — calendar → pick date → ✈️ "flew to program" popup (exact RU/UZ in the strings table) → screen switches to **list** with the same filter/search/page that was active before the card. If the list is empty — full list, page 1. Candidate disappears from list — she is now in the program. The flight does **not** touch the coke course — a coke that is still running keeps running (only a DIF injection, a manual ❌ Stopped, or a natural finish ends it).

`[📅 Reschedule]` — type reason → pick new date → line updates with expandable block.

`[❌ Didn't fly]` — type reason → pick date → card shows `❌ ✈️ 25 May` + expandable. The main card stays active with its full set of action buttons — can start over.

`[◀ Back]` — back to main card.

### How flight looks on main card

| State | Display |
|---|---|
| Scheduled, on time | `🟡 ✈️ 25 May · in 18 days` |
| Today | `🟡 ✈️ today` |
| Overdue | `🟠 ✈️ 20 May ⚠️ 3 days ago` |
| Didn't fly | `❌ ✈️ 25 May` + expandable |

After `🟢 Flew` the candidate is in the program — her card is no longer visible in the list.

### Repeat cycle

After `❌ Didn't fly` — button is blue. Press → calendar → new cycle. Old line replaced.

On the sub-card of a repeat cycle:
- ❌ — previous time didn't fly

### If the candidate returns to pipeline

If a candidate flew (🟢), then was returned to queue, then re-entered pipeline — the old line `🟢 ✈️ 25 May` from the previous cycle is visible on the card.

---

## 3. DIF and Flight are independent

- Can schedule flight without DIF
- Can do DIF without flight
- Both can be active simultaneously — both lines visible on card
- DIF does NOT auto-schedule flight — the two are never chained. The one automatic side-effect anywhere in Track D: marking an injection (`🟢 Injected`) done stops an active coke course at the same time, rendered as a success 🟢 on Track A (see §1). A flight (`🟢 Flew`) does NOT stop the coke.

**Why DIF and flight are separate manual steps:** the injection and the flight happen at different times and can each succeed, slip, or fail on their own — a flight may be booked before the injection is done, or the injection done while the flight is still being arranged. Keeping them independent (and never auto-chaining one into the other) lets the manager record exactly what is true for each, instead of the bot assuming the flight follows the injection.

**Why the flight is the finale:** flying out is the last step before she is enrolled, so `🟢 Flew` is what removes her from the list into the program — there is no separate "finale" screen. Once she has flown, her card is in the «in program» state: if it is ever reopened, only `[✏️ Edit]` / `[◀ To list]` / `[🔄 Transfer]` remain — no track actions. `❌ Didn't fly` is NOT terminal: the attempt failed, the card stays active, and a new flight can be scheduled (see potential-terminal).

---

## 4. Text input errors

If the text step (reschedule / cancel / didn't fly) fails, the flow returns to the sub-card with a bilingual error banner (e.g. a "server temporarily unavailable, try again in a couple of minutes" message). Nothing is saved — the manager re-enters. The full list of five possible messages is in the potential-llm-normalization skill.

---

## All strings (RU / UZ)

Verbatim from the bot's strings — Uzbek taken character-for-character, never invented.

### Buttons

| RU | UZ |
|---|---|
| `💉 ДИФ` | `💉 DIF` |
| `🟢 Уколола` | `🟢 Yuborildi` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `◀ Назад` | `◀ Orqaga` |
| `❌ Отменить` | `❌ Bekor qilish` |
| `✈️ Вылет` | `✈️ Parvoz` |
| `🟢 Улетела` | `🟢 Uchib ketdi` |
| `❌ Не улетела` | `❌ Uchib ketmadi` |

### Popups

| RU | UZ |
|---|---|
| `✈️ Улетела на программу` | `✈️ Dasturga uchib ketdi` |

(There is no 💉 "injection recorded" popup — it was removed from the code.)

### Per-action prompts (text step + calendar title)

Each step shows its own bold `«…»` line, not a generic «Enter text…» / «Pick a date». The confirm card (✅ Подтверждаю / ◀ Отмена + «Подтверждаешь?»; to correct, just write) is shared — see the potential-llm-normalization skill.

| Screen | RU | UZ |
|---|---|---|
| 💉 DIF entry — date | `«Когда укол ДИФ?»` | `«DIF ukoli qachon?»` |
| 🟢 Injected — date | `«Когда уколола?»` | `«Qachon qildi?»` |
| 📅 DIF reschedule — reason | `«Укажите причину переноса ДИФ»` | `«DIF ko'chirish sababini yozing»` |
| 📅 DIF reschedule — date | `«На какую дату перенести?»` | `«Qaysi sanaga ko'chiramiz?»` |
| ❌ DIF cancel — reason | `«Укажите причину, почему не укололи ДИФ»` | `«DIF nega qilinmaganini yozing»` |
| ❌ DIF cancel — date | `«Когда не уколола?»` | `«Qaysi kuni qilmadi?»` |
| ✈️ Flight entry — date | `«Когда вылет?»` | `«Parvoz qachon?»` |
| 🟢 Flew — date | `«Когда улетела?»` | `«Qachon uchib ketdi?»` |
| 📅 Flight reschedule — reason | `«Укажите причину переноса вылета»` | `«Parvozni ko'chirish sababini yozing»` |
| 📅 Flight reschedule — date | `«На какую дату перенести?»` | `«Qaysi sanaga ko'chiramiz?»` |
| ❌ Didn't fly — reason | `«Укажите причину, почему не улетела»` | `«Nega uchib ketmaganini yozing»` |
| ❌ Didn't fly — date | `«Когда не улетела?»` | `«Qaysi kuni uchmadi?»` |

### Card-line date formats

Months use short forms on card lines (`мая`→`may`, `июн.`→`iyn.`, etc.) and full forms in status headers; plus the relative suffix (`through N days` / `N days ago`) and "today".

| RU | UZ |
|---|---|
| `через 6 дн.` | `6 k. keyin` |
| `через 18 дн.` | `18 k. keyin` |
| `сегодня` | `bugun` |
| `⚠️ 9 дн. назад` | `⚠️ 9 k. oldin` |
| `⚠️ 3 дн. назад` | `⚠️ 3 k. oldin` |
| month short `мая` / full `мая` | `may` / `may` |
| month short `июн.` / full `июня` | `iyn.` / `iyun` |
