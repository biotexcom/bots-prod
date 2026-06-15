---
name: qa-report
description: Use when the manager or owner asks about the 📊 Potential report — the report button on the assistant Home, the period picker, the .xlsx file, what every column / status / summary table means, how girls are sorted, the empty-period case, and asking for a custom period in words. The report renders in the manager's own language. The assistant tab itself is in qa-assistant.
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

The file name carries the period — a single month suffix (e.g. `2026-06`) or a typed date range suffix (e.g. `2026-06-01_15`), with the `.xlsx` extension.

## 4. The report renders in YOUR language

The whole file is built in the language of the manager who pressed the button: a Russian manager gets an all-Russian file, an Uzbek manager an all-Uzbek file — every column header, label, summary table AND the note text inside (the note is taken from what was typed, in the matching language). The exact Russian/Uzbek of every label is in §"All strings".

## 5. What is inside — the sheets

- **A summary sheet** — five small tables (see §6): the funnel, where girls stumble, who left and why, which ad channel converts, and the program split.
- **One sheet per manager** — every girl that manager had in the period, each with her full chain of steps, with a one-line summary at the top (how many girls, how many flew with the conversion %, how many overdue, how many idle, the average cycle length in days).

The window chooses WHICH girls appear; every girl always shows her full current chain, open and closed steps alike — never a trimmed history.

## 6. The detailed table — columns

Each girl's block has these columns (one meaning each). The first row of a girl carries her own fields (Girl / Source / Entry / Added / Program); a `↳` sub-row leaves them blank.

| Column | What it shows |
|---|---|
| Girl | full name; a `↳` on a sub-row; a 🛠 (broken data) or 💤 (idle) flag prepended |
| Source | where she came from (📞 Calling / 📣 Telegram ad / 💬 WhatsApp ad / `—`) |
| Entry | how she entered the pipeline (🟢 Wants the program / 💬 Thinking / ➕ Added manually / 🆕 No actions) |
| Added | the date she entered the pipeline |
| Program | 🤰 Surrogate / 🥚 Donor / 🤰🥚 Surrogate + donor / `—` not chosen |
| Action | the step (icon + word) — no dates, no notes here |
| Created | the date the manager created the step |
| Start | the course start date (💊 COC only) |
| Day | course progress, like `6/21` (💊 COC only) |
| Due | the date the step targets |
| Moved | how many times moved/extended (`1×`, `2×`) |
| Closed | the close date |
| Status | the same circle the card shows (see §7) |
| Full text | the note in full, exactly as typed — never shortened |

## 7. Status legend (same icons as the card)

| Status | Meaning |
|---|---|
| 🟡 | open, on time — the target date is today or later |
| 🟠 `N d` | open, overdue — the target date passed `N` days ago |
| 🟢 | closed well (period came, course finished, analyses submitted, treatment done, doctor approved, DIF done) and every pipeline exit |
| ❌ | closed negatively (cancelled, no-show, course stopped, not treated, DIF skipped, not flown) |
| 🔴 | a doctor rejected (1st or 2nd) — shown apart from ❌ |
| 🛠 | broken data — a saved value the bot can no longer read; the row is shown, not hidden |

On a reschedule the live status sits on the LAST `↳` row; the earlier row keeps its date with the status blank. Pipeline exits (🗑 / ↩️ / 🔄 / ✈️ flown) are always 🟢.

## 8. Order of girls (sorting)

The report answers "who is furthest along". Within each manager's sheet the order is:
1. 🛠 broken data — first, so the owner fixes it.
2. 🆕 fresh (entered, nothing assigned yet) — newest first.
3. Active girls — by the furthest stage they reached in the current cycle, even if that step is already closed (a girl whose 💉 DIF is done and who is now on 💊 COC still ranks at 💉). Within one stage, the most urgent open step decides — overdue first.
4. 💤 idle (all steps closed, nothing open, not gone) — below all active girls.
5. Exited — at the very bottom in four tiers: ✈️ flown → 🔄 reassigned → ↩️ returned to calling → 🗑 archived.

The rows inside one girl stay chronological (oldest step first); the order above ranks girls, never the rows inside a girl.

## 9. Idle, broken, re-entry

- **💤 Idle** — she finished a step and nothing new is assigned. Still in the pipeline, just waiting for the next step. Marked by 💤 next to the name.
- **🛠 Broken data** — a saved value can't be read; the report SHOWS her (the owner fixes it) with 🛠 next to the name, unlike the trainee list which hides her.
- **Re-entry** — a girl who left and came back starts fresh; only her current cycle is shown, with a "(re-entry)" tag on the Entry.

## 10. The five summary tables

Each cell = the number of DISTINCT girls who had that in the period (not an event count). Columns run in funnel order, with flight last.

1. **Funnel** — Manager · Entered · 🆕 · 🔖 · 🌙 · 💊 · 🧪 · 🤒 · 🥼 · 🥼🥼 · 💉 · ✈️ · 🛫 flew · Conv. How far each girl got; 🛫 counts a flight OR a program join; Conv. = 🛫 ÷ Entered.
2. **Step failures** — the negative closes per stage (🔖 cancelled · 🌙 refused · 💊 stopped · 🧪 no-show · 🤒 not treated · 🥼 reject · 🥼🥼 donor reject · 💉 skipped · ✈️ not flown). A failure is not an exit. 💊 stopped counts only manual/global stops — a course auto-closed because she moved on is progress, not a stumble.
3. **Exits → reason** — Manager · Left · 🗑 archive · ↩️ to calling · 🔄 reassigned. Left = archived OR returned to calling; reassignment is NOT a loss (she stays under another manager), shown apart.
4. **Source → conversion** — Source · Entered · 🛫 flew · Conv. for 📞 / 📣 / 💬 — which channel converts.
5. **Programs** — Manager · 🤰 · 🥚 · 🤰🥚 · — not chosen — the program split.

A 1st-doctor reject (🥼🔴) appears in BOTH "Step failures" and "Exits" (different tables, no double count). A 2nd-doctor (donor) reject (🥼🥼🔴) is in "Step failures" only — she stays a surrogate, so it is never an exit.

## 11. Empty period

If no girls fall in the chosen period, NO file is built — instead a short text appears: `For this period there are no girls`. The working message returns to Home.

## 12. A custom period in words

Instead of a button the manager can type the period in words (for example "for May" or "from the 1st to the 15th") under the assistant. The assistant understands the dates and either sends the same `.xlsx` file or answers a focused question about the data in words (only the overdue ones, only donors, one girl, compare managers). On the resting Home screen a bare date is ambiguous, so the assistant asks one short clarification first; on the picker screen a date is taken straight away. Typing a period uses the thinking model (the button does not).

## 13. If something goes wrong

- **Build failure** — the manager is never left in silence: a short `⚠️ Could not build the report, try again later` reply appears and the working message returns to Home.
- **Daily allowance used up** — only the typed-words path uses the thinking model; if its allowance is spent the «request limit» banner shows (see qa-assistant). The `📊 Report` BUTTON always works regardless.

## All strings (RU / UZ)

Every on-screen string of the report, in both languages — the file renders in the manager's language by taking the matching column.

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

**Picker title** (`<br>` = line break, `<b>` bold, `<i>` italic)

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

**Detailed-table column headers**

| Meaning | RU | UZ |
|---|---|---|
| Girl | `Девушка` | `Qiz` |
| Source | `Источник` | `Manba` |
| Entry | `Заявка` | `Ariza` |
| Added | `Добавлена` | `Qo'shilgan` |
| Program | `Программа` | `Dastur` |
| Action | `Действие` | `Harakat` |
| Created | `Создано` | `Yaratilgan` |
| Start | `Старт` | `Boshlanish` |
| Day | `День` | `Kun` |
| Due | `Срок` | `Muddat` |
| Moved | `Перенос` | `Ko'chirish` |
| Closed | `Закрыто` | `Yopilgan` |
| Status | `Статус` | `Holat` |
| Full text | `Полный текст` | `To'liq matn` |

**Entry / Source / Program labels**

| Meaning | RU | UZ |
|---|---|---|
| Wants the program | `🟢 Хочет в программу` | `🟢 Dasturga xohlaydi` |
| Thinking | `💬 Думает` | `💬 O'ylayapti` |
| Added manually | `➕ Добавлена вручную` | `➕ Qo'lda qo'shilgan` |
| No actions | `🆕 нет действий` | `🆕 harakat yo'q` |
| (re-entry) | `повторно` | `qayta` |
| Calling | `📞 Обзвон` | `📞 Obzvon` |
| Telegram ad | `📣 Реклама Telegram` | `📣 Reklama Telegram` |
| WhatsApp ad | `💬 Реклама WhatsApp` | `💬 Reklama WhatsApp` |
| Surrogate | `🤰 Сурмама` | `🤰 Surma'ma` |
| Donor | `🥚 Донор` | `🥚 Donor` |
| Surrogate + donor | `🤰🥚 Сурмама + донор` | `🤰🥚 Surma'ma + donor` |

**Action labels** (the icon is part of the label)

| Meaning | RU | UZ |
|---|---|---|
| Period | `🌙 Месячные` | `🌙 Hayz` |
| COC | `💊 КОК` | `💊 Koklar` |
| Analyses | `🧪 Анализы` | `🧪 Tahlillar` |
| Doctor 1 | `🥼 Врач 1` | `🥼 1-shifokor` |
| Treatment | `🤒 Лечение` | `🤒 Davolash` |
| Doctor 2 (donor) | `🥼🥼 Врач 2 (донор)` | `🥼🥼 2-shifokor (donor)` |
| Other | `🔖 Другое` | `🔖 Boshqa` |
| DIF injection | `💉 ДИФ-инъекция` | `💉 DIF in'ektsiya` |
| Flight | `✈️ Вылет` | `✈️ Parvoz` |
| (repeat) | `повтор` | `qayta` |
| (supplement) | `дополнение` | `qo'shimcha` |
| ↳ reschedule | `↳ перенос` | `↳ ko'chirish` |
| ↳ extension | `↳ продление` | `↳ uzaytirish` |
| Archive | `🗑 Архив` | `🗑 Arxiv` |
| To calling | `↩️ В обзвон` | `↩️ Obzvonga` |
| Reassigned | `🔄 Передана` | `🔄 O'tkazilgan` |
| overdue suffix | `д` | `kun` |

**Summary sheets + table headers**

| Meaning | RU | UZ |
|---|---|---|
| Summary sheet | `📊 Сводка` | `📊 Hisobot` |
| Failures sheet | `📊 Сбои` | `📊 Nosozliklar` |
| Exits sheet | `📊 Выход` | `📊 Chiqish` |
| Sources sheet | `📊 Источники` | `📊 Manbalar` |
| Programs sheet | `📊 Программы` | `📊 Dasturlar` |
| Manager | `Менеджер` | `Menejer` |
| Entered | `Зашло` | `Kirdi` |
| Left | `Ушло` | `Ketdi` |
| Conv. | `Конв.` | `Konv.` |
| Total | `Итого` | `Jami` |
| 🛫 flew | `🛫 улетели` | `🛫 uchib ketdi` |
| not chosen | `— не выбрана` | `— tanlanmagan` |

**Failure-table column headers**

| Meaning | RU | UZ |
|---|---|---|
| Other cancelled | `🔖 Отменено` | `🔖 Bekor qilindi` |
| Period refused | `🌙 Отказ` | `🌙 Rad etdi` |
| COC stopped | `💊 Перестала` | `💊 To'xtatdi` |
| Analyses no-show | `🧪 Не пришла` | `🧪 Kelmadi` |
| Not treated | `🤒 Не лечилась` | `🤒 Davolanmadi` |
| Doctor-1 reject | `🥼 Не подходит` | `🥼 Mos emas` |
| Doctor-2 reject | `🥼🥼 Не подходит (донор)` | `🥼🥼 Mos emas (donor)` |
| DIF skipped | `💉 Не уколола` | `💉 Ukol qilmadi` |
| Not flown | `✈️ Не улетела` | `✈️ Uchmadi` |

**Exit-table column headers**

| Meaning | RU | UZ |
|---|---|---|
| Archive (channel) | `🗑 архив` | `🗑 arxiv` |
| To calling (channel) | `↩️ в обзвон` | `↩️ obzvonga` |
| Reassigned (not a loss) | `🔄 передано (не потеря)` | `🔄 o'tkazildi (yo'qotish emas)` |

**Per-manager summary line words**

| Meaning | RU | UZ |
|---|---|---|
| girls | `девушек` | `qiz` |
| flew | `улетели` | `uchib ketdi` |
| overdue | `просрочено` | `muddati o'tgan` |
| idle | `простаивает` | `bo'sh turibdi` |
| average cycle | `средний цикл` | `o'rtacha sikl` |
| days | `дн.` | `kun` |
