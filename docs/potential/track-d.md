---
name: potential-track-d
description: Use when the manager asks about the 💉 injection step and the ✈️ flight step — how each is recorded, the dates and overdue marks, rescheduling, repeating a cycle, and the flight finale that ends her time in the pipeline.
---

# Track D — 💉 DIF + ✈️ Flight

Two independent actions on the main card. Each has its own button. Can do one without the other, both at once, or neither.

---

## 1. 💉 DIF — injection

**What DIF is (its role here):** DIF is a dated injection step the trainee schedules for the candidate ahead of the flight, as part of preparing her for the program. The bot tracks it purely as a dated action — set a date, then mark it done (injected), rescheduled, or cancelled — independently of the flight (neither one chains into the other).

### Button on main card

`[💉 ДИФ]` / `[💉 DIF]` — always visible.
- 🔵 blue — DIF not assigned or already done/cancelled (can start new cycle)
- 🟢 green — date assigned, waiting for injection
- 🔴 red — blocked (doctor rejected or Другое active)

### What happens when pressed

If no date → calendar opens directly, pick a date → card shows `💉 20 мая через 6 дн.`

If date exists → DIF sub-card opens:

```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама + донор

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Text buttons (RU / UZ): `🟢 Уколола` / `🟢 Yuborildi` · `📅 Перенести` / `📅 Ko'chirish` · `◀ Назад` / `◀ Orqaga` · `❌ Отменить` / `❌ Bekor qilish`.

After a reschedule — expandable block ▶ with the reason below the DIF line.

If program not chosen — no `🎯` line.

### Sub-card buttons

`[🟢 Уколола]` — calendar → pick injection date → card shows `🟢 💉 25 мая`. Button `[💉 ДИФ]` becomes blue again — can schedule a new injection. **If a coke course is still active at that moment, it is automatically stopped by the injection** (the only automatic side-effect in Track D).

`[📅 Перенести]` — type reason → pick new date → line updates with new date and expandable block.

`[❌ Отменить]` — type reason → pick cancel date → card shows `❌ 💉 23 мая` + expandable. Button becomes blue again — can start over.

`[◀ Назад]` — back to main card.

### How DIF looks on main card

| State | Display |
|---|---|
| Scheduled, on time | `🟡 💉 20 мая через 6 дн.` |
| Today | `🟡 💉 сегодня` |
| Overdue | `🟠 💉 14 мая ⚠️ 9 дн. назад` |
| Done | `🟢 💉 25 мая` |
| Cancelled | `❌ 💉 12 мая` + expandable |

### Repeat cycle

After done or cancelled — button is blue. Press → calendar → new cycle. Old line replaced.

On the sub-card of a repeat cycle, a circle before the icon:
- 🟢 — previous injection was done
- ❌ — previous was cancelled

---

## 2. ✈️ Flight — travel to program

### Button on main card

`[✈️ Вылет]` / `[✈️ Parvoz]` — always visible.
- 🔵 blue — flight not assigned or didn't fly (can start new cycle)
- 🟢 green — date assigned, waiting for flight
- 🔴 red — blocked (doctor rejected or Другое active)

### What happens when pressed

If no date → calendar opens directly, pick flight date → card shows `✈️ 25 мая через 18 дн.`

If date exists → flight sub-card opens:

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🟡 ✈️ 25 мая через 18 дн.

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]
```
Text buttons (RU / UZ): `🟢 Улетела` / `🟢 Uchib ketdi` · `📅 Перенести` / `📅 Ko'chirish` · `◀ Назад` / `◀ Orqaga` · `❌ Не улетела` / `❌ Uchib ketmadi`.

After a reschedule — expandable block with the reason:

```
🟡 ✈️ 3 июн. через 11 дн.
<blockquote expandable>задержка документов</blockquote>
```

Overdue:
```
🟠 ✈️ 20 мая ⚠️ 3 дн. назад
```

Without program (clean card, candidate flies directly):
```
👩 Лола
22 лет  📍 Бухарская

✈️ 25 мая через 18 дн.

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]
```
No `🎯` line — program not yet chosen.

### Sub-card buttons

`[🟢 Улетела]` — calendar → pick date → popup `✈️ Улетела на программу` / `✈️ Dasturga uchib ketdi` → screen switches to **list** with the same filter/search/page that was active before the card. If the list is empty — full list, page 1. Candidate disappears from list — she is now in the program. **If a coke course is still active, it is automatically stopped when she flies out.**

`[📅 Перенести]` — type reason → pick new date → line updates with expandable block.

`[❌ Не улетела]` — type reason → pick date → card shows `❌ ✈️ 25 мая` + expandable. The main card stays active with its full set of action buttons — can start over.

`[◀ Назад]` — back to main card.

### How flight looks on main card

| State | Display |
|---|---|
| Scheduled, on time | `🟡 ✈️ 25 мая через 18 дн.` |
| Today | `🟡 ✈️ сегодня` |
| Overdue | `🟠 ✈️ 20 мая ⚠️ 3 дн. назад` |
| Didn't fly | `❌ ✈️ 25 мая` + expandable |

After `🟢 Улетела` the candidate is in the program — her card is no longer visible in the list.

### Repeat cycle

After `❌ Не улетела` — button is blue. Press → calendar → new cycle. Old line replaced.

On the sub-card of a repeat cycle:
- ❌ — previous time didn't fly

### If the candidate returns to pipeline

If a candidate flew (🟢), then was returned to queue, then re-entered pipeline — the old line `🟢 ✈️ 25 мая` from the previous cycle is visible on the card.

---

## 3. DIF and Flight are independent

- Can schedule flight without DIF
- Can do DIF without flight
- Both can be active simultaneously — both lines visible on card
- DIF does NOT auto-schedule flight — the two are never chained. The one automatic side-effect anywhere in Track D: marking an injection (`🟢 Уколола`) or a flight (`🟢 Улетела`) done stops an active coke course at the same time (see §1 / §2).

**Why DIF and flight are separate manual steps:** the injection and the flight happen at different times and can each succeed, slip, or fail on their own — a flight may be booked before the injection is done, or the injection done while the flight is still being arranged. Keeping them independent (and never auto-chaining one into the other) lets the trainee record exactly what is true for each, instead of the bot assuming the flight follows the injection.

**Why the flight is the finale:** flying out is the last step before she is enrolled, so `🟢 Улетела` is what removes her from the list into the program — there is no separate "финал" screen. Once she has flown, her card is in the «in program» state: if it is ever reopened, only `[✏️ Изменить]` / `[◀ К списку]` / `[🔄 Передать]` remain — no track actions. `❌ Не улетела` is NOT terminal: the attempt failed, the card stays active, and a new flight can be scheduled (see potential-terminal).

---

## 4. Text input errors

If the text step (reschedule / cancel / didn't fly) fails, the flow returns to the sub-card with a bilingual error message (e.g. `⚠️ Сервер временно недоступен. Попробуйте через пару минут.` / `⚠️ Server vaqtincha ishlamayapti. Bir necha daqiqadan keyin urinib ko'ring.`). Nothing is saved — the trainee re-enters. The full list of five possible messages is in the potential-llm-normalization skill.

---

## Все строки (RU / UZ)

Verbatim from code. Uzbek taken character-for-character from `_t(ru=…, uz=…)` in `templates/track_d.py`, `templates/main_card.py`, and the date forms in `render/weekday.py`.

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

(There is no «💉 Укол записан» / «Ukol yozildi» popup — it was removed from the code.)

### Card-line date formats

Months (`мая`, `июн.` etc.) come from `weekday.py`: full forms `_MONTH_RU/_MONTH_UZ`, short forms `_MONTH_SHORT_RU/_MONTH_SHORT_UZ`. The relative suffix and "today" come from `format_relative_suffix` / `format_date_with_relative`.

| RU | UZ |
|---|---|
| `через 6 дн.` | `6 k. keyin` |
| `через 18 дн.` | `18 k. keyin` |
| `сегодня` | `bugun` |
| `⚠️ 9 дн. назад` | `⚠️ 9 k. oldin` |
| `⚠️ 3 дн. назад` | `⚠️ 3 k. oldin` |
| month short `мая` / full `мая` | `may` / `may` |
| month short `июн.` / full `июня` | `iyn.` / `iyun` |
