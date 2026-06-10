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
📋 Anketa
📞+998901234567⭐💬📣
   @username
   +998900000002💬
👤 Imya Familiya
🏙 Tashkent region
🎂 Age: 27
📏 Height: 170 cm
⚖️ Weight: 60 kg
📊 BMI: 20.8
👶 Children: 1
🏥 Caesarean: 2
🩸 Blood: III+

🎯 <b>Surrogate</b>

🟢 🌙 12 Apr
🟡 💊 3 May 5/21
🟡 🧪 20 May · in 13 days
```

## 1. Header — the anketa block (auto-hiding)

The header is the **same label-per-line anketa block as the Call card** (one shared format — see the call-bot calling skill). It is built top to bottom; **any field whose value is missing is skipped entirely** (a value of `0` for children/caesarean IS shown — only a truly empty field is hidden).

Order, top to bottom:
- **Title** — the literal anketa-title line (see the §1.1 table / §"All strings").
- **Phones** — the clickable phone block, on **top** of the anketa. The number row is `📞{number}{markers}`; extra phones are indented without 📞. Markers, in order with no spaces: `⭐` primary, `💬` tap → WhatsApp chat, `📣` tap → Telegram chat. The same `📣`/`💬` icons are used across the bot for a channel — both "reachable on this channel" here and "lead came from this channel's ad" on the call list. A Telegram username shows as a clickable `@username` on its own indented line.
- **Name** — `👤 Name` (no longer bold; was `👩 Name`).
- **City** — `🏙 City`.
- **Age** — `🎂 Age: NN`.
- **Height** — `📏 Height: NN cm`.
- **Weight** — `⚖️ Weight: NN kg`.
- **BMI** — its **own** line `📊 BMI: NN` (no longer folded into the height line). When she is under- or over-weight the line carries a delta: `📊 BMI: 15.6 ⬆️ +7 kg` (needs to gain) or `📊 BMI: 40.0 ⬇️ −16 kg` (needs to lose). No `!` mark. In the normal range only `📊 BMI: NN` is shown.
- **Children** — `👶 Children: N` (shown even when `0`).
- **Caesarean** — `🏥 Caesarean: N` (shown even when `0`).
- **Blood** — `🩸 Blood: III+`. The blood type now shows in the **stored short form** (`III+`, `II−`, …), the same as the Call card — previously the potential card showed it as `III(+)`.
- **(blank line)**
- **Program** — `🎯 <b>Program</b>` (bold), program type only.

**Why the header is the shared anketa block:** the Call card and the candidate card describe the same girl, so showing her data two different ways was a needless inconsistency. Unifying them on one label-per-line block (with a standalone BMI line) means a field looks identical wherever the trainee sees it, and a fix to the format lands on both cards at once.

| Field | RU | UZ |
|---|---|---|
| Title | `📋 Анкета` | `📋 Anketa` |
| Name label | `👤` | `👤` |
| City label | `🏙` | `🏙` |
| Age | `🎂 Возраст: {N}` | `🎂 Yosh: {N}` |
| Height | `📏 Рост: {N} см` | `📏 Bo'y: {N} sm` |
| Weight | `⚖️ Вес: {N} кг` | `⚖️ Vazn: {N} kg` |
| Children | `👶 Детей: {N}` | `👶 Bolalar: {N}` |
| Caesarean | `🏥 Кесарево: {N}` | `🏥 Kesarevo: {N}` |
| Blood | `🩸 Группа крови: {value}` | `🩸 Qon guruhi: {value}` |
| Program (surrogate) | `Сурмама` | `Surma'ma` |
| Program (surrogate + donor) | `Сурмама + донор` | `Surma'ma + donor` |

## 2. Body — the track lines

Below the header, each active or closed step shows one line, in a fixed order: 🔖 Other first, then Track A (🌙 / 💊), Track B (🧪 / 🥼 / 🤒 / 🥼🥼), Track D (💉 / ✈️) — NOT sorted by date. A line below which the trainee entered text gets an expandable block (tap to open).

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
| ❌ | Closed **negatively** (period cancelled, coke stopped, no-show, not treated, Other cancelled, injection skipped, did not fly) |
| 🔴 | **Doctor rejection only** (1st or 2nd doctor said "not suitable") — kept separate from ❌ |

**Why doctor rejection has its own 🔴:** a doctor's "not suitable" is not the same as an ordinary failed step — it changes what the trainee may do next (only archive). A distinct red circle makes that medical stop unmistakable at a glance.

The 🟢/❌-after-a-previous-cycle distinction (a repeat round following a success vs a failure) is shown only on the sub-cards — see potential-main-card-subcards. The main card shows 🟡/🟠 for active and 🟢/❌/🔴 for closed.

### 2.2. Active line formats

| State | Format |
|---|---|
| Period future / today / overdue | `🟡 🌙 12 May · in 5 days` / `🟡 🌙 today` / `🟠 🌙 5 May ⚠️ 2 days ago` |
| Coke active / overdue | `🟡 💊 3 May 5/21` / `🟠 💊 3 May 21/21 ⚠️ 4 days ago` |
| Analyses future | `🟡 🧪 20 May · in 13 days` |
| Doctor 1st / 2nd waiting | `🟠 🥼 15 May 3 days ago` / `🟠 🥼🥼 15 May 3 days ago` (no ⚠️) |
| Treatment future | `🟡 🤒 12 May · in 5 days` |
| Other future | `🟡 🔖 30 May · in 23 days` |
| DIF future | `🟡 💉 14 May · in 7 days` |
| Flight future | `🟡 ✈️ 25 May · in 18 days` |

A waiting doctor visit shows the days-relative suffix WITHOUT the ⚠️ mark — it is informational, not treated as an overdue alarm.

### 2.3. Closed line formats (date only, no relative days)

| State | Format |
|---|---|
| Period came / cancelled | `🟢 🌙 12 Apr` / `❌ 🌙 12 Apr` |
| Coke finished / stopped | `🟢 💊 15 Apr 21/21` / `❌ 💊 15 Apr 16/21` |
| Analyses done / no-show | `🟢 🧪 20 Apr` / `❌ 🧪 20 Apr` |
| Treatment done / not treated | `🟢 🤒 10 May` / `❌ 🤒 10 May` |
| Doctor 1st approved / rejected | `🟢 🥼 25 Apr` / `🔴 🥼 25 Apr` |
| Doctor 2nd approved / rejected | `🟢 🥼🥼 28 Apr` / `🔴 🥼🥼 28 Apr` |
| Other done / cancelled | `🟢 🔖 20 Apr` / `❌ 🔖 20 Apr` |
| DIF done / cancelled | `🟢 💉 1 May` / `❌ 💉 1 May` |
| Flight not flown | `❌ ✈️ 25 May` |

### 2.4. Coke counter

The coke line always carries a counter `{day}/{total}`. Standard course = 21 days; with one extension = 42. Examples: `🟢 💊 15 Apr 21/21` (finished standard), `🟢 💊 15 Apr 42/42` (finished after extension), `❌ 💊 5 May 16/21` (stopped on day 16), `❌ 💊 5 May 0/21` (stopped before the course began).

**Why the counter is always shown:** the coke course has a fixed length and the day-count is what tells the trainee how far along (or how overdue) it is — the date alone would not show that. Period and coke are shown as separate, independent lines; either can be active while the other is closed.

### 2.5. Expandable text

If the trainee entered text for a step (a reason, a reschedule note, a doctor's prescription), it appears as an expandable block (`▶`) below the line. Inside the block, **bold**, *italic*, `code`-style and heading lines render as styled text — the manager never sees raw `*`, `` ` `` or `#` symbols.

## 3. Donor program on the header

While a 2nd-doctor (donor) verdict is open or approved for a surrogate + donor candidate, the header shows `🎯 <b>Surrogate + donor</b>`. A donor rejection downgrades the header back to `🎯 <b>Surrogate</b>` — she stays an ordinary surrogate. (The donor verdict steps live in potential-track-b.)

## 4. Date format rules

- **Months are abbreviated** on the card lines (`Apr`, `May`, `Jun`) — same list as in potential-list.
- **Active lines** carry a relative suffix: `in N days` / `N days ago` / `today`.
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
| 🔖 | Other (Track C) |
| 💉 | DIF injection (Track D) |
| ✈️ | Flight / finale (Track D) |
| 🟡 / 🟠 | Active on time / overdue |
| 🟢 / ❌ | Closed success / closed negative |
| 🔴 | Doctor rejection only |
| ⚠️ | Overdue suffix on an active line |

## 6. The tab bar above the card

Above the card sits the pinned tab bar `[📞] [💎] [❓]` (Call / Potential / Assistant). While a card is open the Call tab is blocked — the trainee must return to the list first (see potential-list-filters-search). Full tab behaviour is in the `call-tabs` skill.

## Все строки (RU / UZ)

Every on-screen string this card can show, verbatim from the rendering code. Emoji-only markers (🟡 🟠 🟢 ❌ 🔴 ⭐ 💬 📣 ⚠️ 💤 etc.), the program/track emojis, sample data (names, cities, illustrative dates), and pure-numeric tokens (the coke counter `5/21`, BMI numbers) are identical in both languages and need no pair.

**Header — anketa block labels** (shared with the Call card; label-per-line)

| RU | UZ |
|---|---|
| `📋 Анкета` (title) | `📋 Anketa` |
| `🎂 Возраст: {N}` | `🎂 Yosh: {N}` |
| `📏 Рост: {N} см` | `📏 Bo'y: {N} sm` |
| `⚖️ Вес: {N} кг` | `⚖️ Vazn: {N} kg` |
| `👶 Детей: {N}` | `👶 Bolalar: {N}` |
| `🏥 Кесарево: {N}` | `🏥 Kesarevo: {N}` |
| `🩸 Группа крови: {value}` | `🩸 Qon guruhi: {value}` |
| `Сурмама` (program — surrogate) | `Surma'ma` |
| `Сурмама + донор` (program — surrogate + donor) | `Surma'ma + donor` |

The name line is `👤 {name}` and the city line is `🏙 {city}` — emoji + a runtime value, no language pair. `{value}` for blood is the stored short form (`III+`, `II−`, `Не знаю` / `Bilmayman`).

**BMI line** — its own line `📊 ИМТ: {NN}`. The `ИМТ` label is literal (same in both languages). Out of the normal range it appends a delta with the weight-unit pair below; no `!` mark. Forms: `📊 ИМТ: {NN} ⬆️ +{N} кг` (under-weight, needs to gain) / `📊 ИМТ: {NN} ⬇️ −{N} кг` (over-weight, needs to lose).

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

**Short month names** (used on the card lines; the RU short form is the on-screen text, the UZ column is its verbatim pair, e.g. `12 апр.` → `12 apr.`)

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
