---
name: potential-main-card
description: Use for the look of the candidate card — the header (name, age, city, BMI, blood, caesarean, children, phones, program), the track lines with their colored circles, what each icon and date means, the closed-track formats, and the date rules.
---

# The candidate card — structure

> **!! STRICT RULE !!**
> This document describes ONLY what the trainee sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

This skill covers what the card **shows**. For the buttons and their colours see **potential-main-card-buttons**; for the sub-cards and flows opened from the card see **potential-main-card-subcards**. The card opens when a numbered button on the list is tapped (see **potential-list**).

```
<b>👩 Имя Фамилия</b>
NN лет  📍 Город
📏 170/60 (ИМТ 21)
🩸 II(+)  ✂️ 2  👶 1

📞+998901234567⭐💬📱
   @username
   +998900000002💬

🎯 <b>Сурмама</b>

🟢 🌙 12 апр.
🟡 💊 3 мая 5/21
🟡 🧪 20 мая через 13 дн.
```

## 1. Header (auto-hiding)

The header is built top to bottom; **any empty field is skipped**, and blank separator lines appear only between sections that are both present.

- **Name** — `<b>👩 Имя</b>`, bold. No name → `без имени` / `ismsiz`.
- **Age + city** — `NN лет  📍 Город` (two-space gap). RU `лет` / UZ `yosh`.
- **BMI line** — `📏 рост/вес (ИМТ NN)`. See potential-main-card-buttons for the over/under-weight marks.
- **Blood + caesarean + children** — `🩸 II(+)  ✂️ 2  👶 1`. Each part shows only when present (caesarean and children only when greater than 0).
- **(blank line)**
- **Phones** — the same clickable phone block as on the Обзвон card. The number row is `📞{номер}{значки}`; extra phones are indented without 📞. The markers, in order with no spaces: `⭐` primary, `💬` tap → WhatsApp chat, `📱` tap → Telegram chat. When a phone has a Telegram username, a clickable `@username` is shown on its own indented line under that number.
- **(blank line)**
- **Program** — `🎯 <b>Программа</b>` (bold), program type only.

**Why the header auto-hides empty fields:** a candidate's anketa is filled in over time, so early on many fields are blank. Hiding empty lines (instead of showing `—`) keeps the card short and readable, and the blank only when a value exists.

| Field | RU | UZ |
|---|---|---|
| Age suffix | `лет` | `yosh` |
| Program (surrogate) | `Сурмама` | `Surma'ma` |
| Program (surrogate + donor) | `Сурмама + донор` | `Surma'ma + donor` |
| No name | `без имени` | `ismsiz` |

## 2. Body — the track lines

Below the header, each active or closed step shows one line, in a fixed order: 🔖 Другое first, then Track A (🌙 / 💊), Track B (🧪 / 🥼 / 🤒 / 🥼🥼), Track D (💉 / ✈️) — NOT sorted by date. A line below which the trainee entered text gets an expandable block (tap to open).

```
{circle} {icon} {date} {suffix?}
▶ expandable block: {full text}
```

### 2.1. The four status circles

Every track line starts with a coloured circle:

| Circle | Meaning |
|---|---|
| 🟡 | Active / waiting, **on time** — the deadline has not passed |
| 🟠 | Active / waiting, **overdue** — the deadline has passed |
| 🟢 | Closed **successfully** (period came, coke finished, analyses taken, treatment done, injection done, flew, doctor approved) |
| ❌ | Closed **negatively** (period cancelled, coke stopped, no-show, not treated, Другое cancelled, injection skipped, did not fly) |
| 🔴 | **Doctor rejection only** (1st or 2nd doctor said "not suitable") — kept separate from ❌ |

**Why doctor rejection has its own 🔴:** a doctor's "not suitable" is not the same as an ordinary failed step — it changes what the trainee may do next (only archive). A distinct red circle makes that medical stop unmistakable at a glance.

The 🟢/❌-after-a-previous-cycle distinction (a repeat round following a success vs a failure) is shown only on the sub-cards — see potential-main-card-subcards. The main card shows 🟡/🟠 for active and 🟢/❌/🔴 for closed.

### 2.2. Active line formats

| State | Format |
|---|---|
| Period future / today / overdue | `🟡 🌙 12 мая через 5 дн.` / `🟡 🌙 сегодня` / `🟠 🌙 5 мая ⚠️ 2 дн. назад` |
| Coke active / overdue | `🟡 💊 3 мая 5/21` / `🟠 💊 3 мая 21/21 ⚠️ 4 дн. назад` |
| Analyses future | `🟡 🧪 20 мая через 13 дн.` |
| Doctor 1st / 2nd waiting | `🟠 🥼 15 мая 3 дн. назад` / `🟠 🥼🥼 15 мая 3 дн. назад` (no ⚠️) |
| Treatment future | `🟡 🤒 12 мая через 5 дн.` |
| Другое future | `🟡 🔖 30 мая через 23 дн.` |
| DIF future | `🟡 💉 14 мая через 7 дн.` |
| Flight future | `🟡 ✈️ 25 мая через 18 дн.` |

A waiting doctor visit shows the days-relative suffix WITHOUT the ⚠️ mark — it is informational, not treated as an overdue alarm.

### 2.3. Closed line formats (date only, no relative days)

| State | Format |
|---|---|
| Period came / cancelled | `🟢 🌙 12 апр.` / `❌ 🌙 12 апр.` |
| Coke finished / stopped | `🟢 💊 15 апр. 21/21` / `❌ 💊 15 апр. 16/21` |
| Analyses done / no-show | `🟢 🧪 20 апр.` / `❌ 🧪 20 апр.` |
| Treatment done / not treated | `🟢 🤒 10 мая` / `❌ 🤒 10 мая` |
| Doctor 1st approved / rejected | `🟢 🥼 25 апр.` / `🔴 🥼 25 апр.` |
| Doctor 2nd approved / rejected | `🟢 🥼🥼 28 апр.` / `🔴 🥼🥼 28 апр.` |
| Другое done / cancelled | `🟢 🔖 20 апр.` / `❌ 🔖 20 апр.` |
| DIF done / cancelled | `🟢 💉 1 мая` / `❌ 💉 1 мая` |
| Flight not flown | `❌ ✈️ 25 мая` |

### 2.4. Coke counter

The coke line always carries a counter `{день}/{всего}`. Standard course = 21 days; with one extension = 42. Examples: `🟢 💊 15 апр. 21/21` (finished standard), `🟢 💊 15 апр. 42/42` (finished after extension), `❌ 💊 5 мая 16/21` (stopped on day 16), `❌ 💊 5 мая 0/21` (stopped before the course began).

**Why the counter is always shown:** the coke course has a fixed length and the day-count is what tells the trainee how far along (or how overdue) it is — the date alone would not show that. Period and coke are shown as separate, independent lines; either can be active while the other is closed.

### 2.5. Expandable text

If the trainee entered text for a step (a reason, a reschedule note, a doctor's prescription), it appears as an expandable block (`▶`) below the line. Inside the block, **bold**, *italic*, `code`-style and heading lines render as styled text — the manager never sees raw `*`, `` ` `` or `#` symbols.

## 3. Donor program on the header

While a 2nd-doctor (donor) verdict is open or approved for a surrogate + donor candidate, the header shows `🎯 <b>Сурмама + донор</b>`. A donor rejection downgrades the header back to `🎯 <b>Сурмама</b>` — she stays an ordinary surrogate. (The donor verdict steps live in potential-track-b.)

## 4. Date format rules

- **Months are abbreviated** on the card lines (`апр.`, `мая`, `июн.`) — same list as in potential-list.
- **Active lines** carry a relative suffix: `через N дн.` / `N дн. назад` / `сегодня`.
- **A waiting doctor visit** shows the relative suffix WITHOUT ⚠️.
- **Closed lines** show the date only, no relative suffix.

## 5. Emoji palette

| Emoji | Meaning |
|---|---|
| 🌙 | Period (Track A) |
| 💊 | Coke course (Track A) |
| 🧪 | Analyses (Track B) |
| 🥼 / 🥼🥼 | 1st doctor / 2nd doctor (Track B) |
| 🤒 | Treatment (Track B) |
| 🔖 | Другое (Track C) |
| 💉 | DIF injection (Track D) |
| ✈️ | Flight / finale (Track D) |
| 🟡 / 🟠 | Active on time / overdue |
| 🟢 / ❌ | Closed success / closed negative |
| 🔴 | Doctor rejection only |
| ⚠️ | Overdue suffix on an active line |

## 6. The tab bar above the card

Above the card sits the pinned tab bar `[📞] [💎] [❓]` (Обзвон / Потенциальные / Помощник). While a card is open the Обзвон tab is blocked — the trainee must return to the list first (see potential-list-filters-search). Full tab behaviour is in the `call-tabs` skill.

## Все строки (RU / UZ)

Every on-screen string this card can show, verbatim from the rendering code. Emoji-only markers (🟡 🟠 🟢 ❌ 🔴 ⭐ 💬 📱 ⚠️ 💤 etc.), the program/track emojis, sample data (names, cities, illustrative dates), and pure-numeric tokens (the coke counter `5/21`, BMI numbers) are identical in both languages and need no pair.

**Header / program labels**

| RU | UZ |
|---|---|
| `без имени` (no name) | `ismsiz` |
| `лет` (age suffix) | `yosh` |
| `Сурмама` (program — surrogate) | `Surma'ma` |
| `Сурмама + донор` (program — surrogate + donor) | `Surma'ma + donor` |
| `📞 Телефоны:` | `📞 Telefonlar:` |
| `Дети: {N}` | `Bolalar: {N}` |
| ` (КС: {N})` (caesarean, appended to children) | ` (KS: {N})` |

**BMI line** — `📏 {рост}/{вес} (ИМТ {NN})`. The `ИМТ` label and over/under marks `❗⬆️` / `❗⬇️` are literal (same in both languages); only the weight-unit is a pair. NOTE: a later phase (Bug 9) will reformat this line — strings below are the CURRENT verbatim ones.

| RU | UZ |
|---|---|
| `кг` (weight unit in the over/under-weight delta) | `kg` |

**Track-line date forms** (built by the shared date renderer; the same forms appear on every track line)

| RU | UZ |
|---|---|
| `через {N} дн.` (future relative suffix) | `{N} k. keyin` |
| `⚠️ {N} дн. назад` (overdue suffix, with warn) | `⚠️ {N} k. oldin` |
| `{N} дн. назад` (overdue suffix, no warn — waiting doctor) | `{N} k. oldin` |
| `{emoji} сегодня` (deadline is today) | `{emoji} bugun` |

**Short month names** (used on the card lines, e.g. `12 апр.`)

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

**Empty-state track labels** (shown when a track has nothing assigned yet)

| RU | UZ |
|---|---|
| `⏳ Цикл/Коки — не назначено` | `⏳ Sikl/Koki — tayinlanmagan` |
| `🧪 Анализы — не назначено` | `🧪 Tahlillar — tayinlanmagan` |
