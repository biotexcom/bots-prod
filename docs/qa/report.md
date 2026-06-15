---
name: qa-report
description: Use when the manager or owner asks about the 📊 Potential report — the report button on the assistant Home, the period picker, the .xlsx file that arrives, the empty-period case, asking for a custom period in words, and what the report contains. The assistant tab itself is in qa-assistant.
---

# The Potential report — 📊 button

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## 1. Where it lives

On the ❓ assistant Home there is one inline button below the welcome text — `📊 Report` (the welcome text itself is in qa-assistant). Pressing it does NOT cost anything and does NOT use the thinking model — it builds the report directly. Owner and managers all see the same button and the same report (everyone sees everyone's girls — full transparency).

## 2. Picking a period

Pressing `📊 Report` edits the SAME message in place into a period picker — a bold title, the question "for which period?", a hint that another period can be typed in words, and six period buttons plus a back button:

```
📊 Potential report

For which period to build it?
(another period — type it in words)

[ Today ]      [ Yesterday ]
[ 7 days ]     [ 14 days ]
[ This month ] [ Last month ]
[ ◀ Back ]
```

All buttons are blue. `◀ Back` returns the message to the Home welcome. After a period is chosen the message also returns to Home — there is no dead-end screen to escape from.

## 3. Building and the file

When a period is chosen the message briefly shows `⏳ Building the report…`, then the report arrives as a **separate document message** — an Excel `.xlsx` file with a short caption like `📊 Report for this month is ready`. (A file cannot be edited into a text message, so it always comes as its own new message below.) The working message then returns to the Home welcome.

The file name carries the period — a single month (for example a `2026-06` suffix) or a typed date range (a `2026-06-01_15` suffix), with the `.xlsx` extension.

## 4. What is inside

- **A summary sheet** — per-manager tables: how far each girl got (the funnel), where girls stumble, who left and why, which ad channel converts, and the program split (surrogate / donor / both).
- **One sheet per manager** — every girl that manager had in the period, each with her full chain of steps, dates and outcomes, plus a one-line summary at the top (how many girls, how many flew, how many overdue, how many idle, average cycle length).

The window chooses WHICH girls appear; every girl always shows her full current chain. Statuses use the same 🟡 🟠 🟢 ❌ 🔴 icons as the cards.

## 5. Empty period

If no girls fall in the chosen period, NO file is built — instead a short text appears: `For this period there are no girls`. The working message returns to Home.

## 6. A custom period in words

Instead of a button the manager can type the period in words (for example "for May" or "from the 1st to the 15th") under the assistant. The assistant understands the dates and either sends the same `.xlsx` file or answers a focused question about the data in words (only the overdue ones, only donors, one girl, compare managers). On the resting Home screen a bare date is ambiguous, so the assistant asks one short clarification first; on the picker screen a date is taken straight away. Typing a period uses the thinking model (the button does not).

## 7. If something goes wrong

- **Build failure** — if the report cannot be built, the manager is never left in silence: a short `⚠️ Could not build the report, try again later` reply appears and the working message returns to Home.
- **Daily allowance used up** — only the typed-words path uses the thinking model; if its allowance is spent the «request limit» banner shows (see qa-assistant). The `📊 Report` BUTTON always works regardless.

## All strings (RU / UZ)

**Buttons**

| Meaning | RU | UZ |
|---|---|---|
| Report button (Home) | `📊 Отчёт по Потенциальным` | `📊 Potensial bo'yicha hisobot` |
| Today | `Сегодня` | `Bugun` |
| Yesterday | `Вчера` | `Kecha` |
| 7 days | `7 дней` | `7 kun` |
| 14 days | `14 дней` | `14 kun` |
| This month | `Этот месяц` | `Shu oy` |
| Last month | `Прошлый месяц` | `O'tgan oy` |
| Back | `◀ Назад` | `◀ Orqaga` |

**Picker title** (`<br>` = line break, `<b>…</b>` bold, `<i>…</i>` italic)

| RU | UZ |
|---|---|
| `📊 <b>Отчёт по Потенциальным</b><br><br>За какой период собрать?<br><i>другой период — напишите словами</i>` | `📊 <b>Potensial bo'yicha hisobot</b><br><br>Qaysi davr uchun yig'amiz?<br><i>boshqa davr — so'z bilan yozing</i>` |

**Progress / empty / caption / clarify / failure**

| Meaning | RU | UZ |
|---|---|---|
| Building | `⏳ Собираю отчёт…` | `⏳ Hisobot yig'ilmoqda…` |
| Empty period | `За этот период девушек нет` | `Bu davr uchun qizlar yo'q` |
| File caption | `📊 Отчёт за {период} готов` | `📊 {davr} uchun hisobot tayyor` |
| Clarify (bare date on Home) | `Собрать отчёт по Потенциальным за этот период?` | `Shu davr uchun Potensial bo'yicha hisobot yig'aymi?` |
| Build failure | `⚠️ Не получилось собрать отчёт, попробуйте позже.` | `⚠️ Hisobotni yig'ib bo'lmadi, keyinroq urinib ko'ring.` |

**Caption period phrases** (substituted into `{период}` / `{davr}`)

| Meaning | RU | UZ |
|---|---|---|
| today | `сегодня` | `bugun` |
| yesterday | `вчера` | `kecha` |
| 7 days | `7 дней` | `7 kun` |
| 14 days | `14 дней` | `14 kun` |
| this month | `этот месяц` | `shu oy` |
| last month | `прошлый месяц` | `o'tgan oy` |
