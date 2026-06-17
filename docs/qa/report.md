---
name: qa-report
description: Use when the manager or owner asks about the 📊 Potential report — the report button on the assistant Home, the period picker, the .xlsx file, what every column / status / summary table means, how girls are sorted, the empty-period case, and asking for a custom period in words. The report renders in the manager's own language. The assistant tab itself is in qa-assistant.
---

# The Potential report — 📊 button

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

This skill covers the **📊 Potential report** — the button, the period picker, the Excel file, and what every part of it means. For the assistant tab itself (asking questions, the thinking animation, memory, error banners) see **qa-assistant**. For what the underlying steps mean (period, COC, analyses, doctor, DIF, flight) see **potential-pipeline-guide** and the **potential-track-a/b/c/d** skills.

## 1. Where it lives

On the ❓ assistant Home there is one inline button below the welcome text — `📊 Report` (the welcome text itself is in qa-assistant). Pressing it builds the report directly. Owner and managers all see the same button and the same report — everyone sees everyone's girls.

**Why the button costs nothing and is always available:** the report is built by the bot itself, not by the thinking model, so pressing `📊 Report` never spends the daily allowance and keeps working even on a day when the assistant's question-answering is out of allowance. Typing a period in words (§12) is the only path that uses the thinking model.

**Why everyone sees everyone's girls:** the report is a management overview, not a personal worklist. Showing every manager's girls in one file lets the owner compare load and progress across the team and reassign where needed; hiding other managers' rows would defeat the whole point of an overview.

## 2. The period picker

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

All buttons are blue. `◀ Back` returns the message to the Home welcome. After a period is chosen the message also returns to Home.

**Why the same message is edited and not a new one is sent:** the assistant keeps exactly one working message on screen, so the manager is never left scrolling past stale "choose a period" prompts. Home → picker → Home all happen in place, and there is no dead-end "done" screen to escape from.

## 3. The file is a separate message

When a period is chosen the working message briefly shows `⏳ Building the report…`, then the report arrives as a **separate document message** — an Excel `.xlsx` file with a short caption like `📊 Report for this month is ready`. The working message then returns to the Home welcome.

**Why the file comes as its own message and not in the working message:** a text message cannot be turned into a file, so the document is always sent below as a new message while the working message stays put and returns to Home. The brief `⏳ Building…` line is there because the file takes a second or two to assemble — the manager sees that something is happening instead of a frozen screen.

The file name carries the period — a single month suffix (e.g. `2026-06`) or a typed date range suffix (e.g. `2026-06-01_15`), with the `.xlsx` extension.

## 4. The report renders in YOUR language

The whole file is built in the language of the manager who pressed the button: a Russian manager gets an all-Russian file, an Uzbek manager an all-Uzbek file — every column header, label, summary table AND the note text inside (the note is taken from what was typed, in the matching language). The exact Russian/Uzbek of every label is in §"All strings".

**Why the file follows the manager's language:** the report is read by the same person who uses the bot, so it must speak their language end to end, exactly like the buttons and screens do. The notes were already saved in both languages when they were written, so an Uzbek manager reads Uzbek notes and a Russian manager reads Russian ones — nothing is machine-translated on the spot.

## 5. What is inside — the sheets

- **A summary sheet** — five small tables (see §10): the funnel, where girls stumble, who left and why, which ad channel converts, and the program split.
- **One sheet per manager** — every girl that manager had in the period, each with her full chain of steps.

**Why one sheet per manager plus the summary:** the summary answers "how is the team doing" at a glance, while each manager's own sheet is the detail she works from. Splitting them keeps the overview readable and lets each manager find her girls without scrolling through everyone else's.

## 6. The detailed table — columns

Each girl's block starts with a **№** (her number on the sheet) and carries her own fields on the first row (Girl / Source / Entry / Added / Program); a `↳` sub-row leaves them blank. The **№** and the **Girl** name are **bold** (normal size); on the summary sheet the **Manager** column is bold too — so the eye finds the girl quickly. In **Full text** only the words the note marked as important are bold (the rest is plain). On a redo/change step the qualifier word is **bold**: a `↳` reschedule/extension bolds its word, and a repeat/supplement action shows the word on a **new line** under the step (e.g. «Doctor 1 / *repeat*») rather than in brackets. A clear line runs **above each girl** so one girl's chain is separated from the next, and any row whose step was **created or closed today** is shaded **light green** so the manager spots what moved today. **Empty cells are left blank** (no `—` filler).

| Column | What it shows |
|---|---|
| № | the girl's number on this sheet (bold; only on her first row) |
| Girl | full name (bold); a `↳` on a sub-row |
| Source | where she came from (📞 Calling / 📣 Telegram ad / 💬 WhatsApp ad / blank) |
| Entry | how she entered the pipeline (🟢 Wants the program / 💬 Thinking / ➕ Added manually / 🆕 No actions) |
| Added | the date she entered the pipeline |
| Program | 🤰 Surrogate / 🥚 Donor / 🤰🥚 Surrogate + donor / blank if not chosen — always blank for a 🗑 archived girl (her program is not kept after she is archived) |
| Action | the step (icon + word) — no dates, no notes here; bold on a redo/change step |
| Created | the date the manager created the step |
| Start | the course start date (💊 COC only) |
| Day | course progress, like `6/21` (💊 COC only) |
| Due | the date the step targets |
| Moved | how many times moved/extended (`1×`, `2×`) |
| Closed | the close date |
| Status | the same circle the card shows (see §7) |
| Full text | the note in full, exactly as typed — never shortened; marked words in bold |

**Why a girl always shows her full chain, even closed steps:** the report filters which GIRLS appear by the period, never which steps. Hiding a step that closed before the window would create fake gaps — a program with no analyses, a "(repeat)" doctor with no first visit — so every girl's whole current-cycle chain is shown, open and closed alike.

## 7. Status legend (same icons as the card)

| Status | Meaning |
|---|---|
| 🟡 | open, on time — the target date is today or later |
| 🟠 `N d` | open, overdue — the target date passed `N` days ago |
| 🟢 | closed well (period came, course finished, analyses submitted, treatment done, doctor approved, DIF done) and every pipeline exit |
| ❌ | closed negatively (cancelled, no-show, course stopped, not treated, DIF skipped, not flown) |
| 🔴 | a doctor rejected (1st or 2nd) — shown apart from ❌ |

On a reschedule the live status sits on the LAST `↳` row; the earlier row keeps its date with the status blank. Pipeline exits (🗑 / ↩️ / 🔄 / ✈️ flown) are always 🟢.

**Why a doctor rejection has its own 🔴 apart from ❌:** a doctor rejection changes what the manager may do next (a 1st-doctor reject stops everything; a 2nd-doctor donor reject only drops the donor part), so it must read differently from an ordinary negative close at a glance. **Why exits are always 🟢:** an exit is a completed terminal step, not a failure — even an archive is "done", so it is never marked ❌.

## 8. Order of girls (sorting)

The report opens with the wins, then the girls in work (by how far they got), then the ones who left. Within each manager's sheet the order is:
1. ✈️ flown (joined the program) — at the very top, the successes first.
2. Everyone in the pipeline — by the **furthest stage** they reached in the current cycle, even if that step is already closed (a girl whose 💉 DIF is done and who is now on 💊 COC still ranks at 💉). Within one stage: the active girls first — most overdue on top, then the nearest due date (exactly the order of the Potential list in the bot) — and a 💤 idle girl at the **bottom of her own stage** (she keeps her place by furthest stage, she does not drop to the bottom of the sheet).
3. 🆕 fresh (entered, nothing assigned yet) — newest first.
4. Exited — at the very bottom, in two blocks: ↩️ returned to calling, then 🗑 archived. Inside each block the same furthest-stage rule applies — the girl who got the furthest before leaving sits on top (the one who left at the doctor outranks the one who left at the period), newest exit breaking ties. A 🔄 reassigned girl is not a bottom exit — she shows as an ordinary active girl under her NEW manager.

The rows inside one girl stay chronological (oldest step first); the order above ranks girls, never the rows inside a girl.

**Why flown sits at the top and not the bottom:** the report is the owner's scoreboard — the girls who joined the program are the result the whole pipeline works toward, so they lead the sheet. **Why furthest-stage and not just the open step:** closing a step is progress, not a demotion — a girl whose DIF is done and who is now only on a coke course is further along than one still at analyses, so she ranks by the furthest point she reached even when that point is already closed. **Why idle drops only inside its stage:** she did reach that far, so she stays among her peers at that stage; she is just placed under the girls who still have an open step there. **Why exits are ranked the same way:** how far a girl got before leaving is the useful signal — a girl lost at the doctor is a bigger miss than one lost at the first period, so the furthest-reached exits lead each exit block.

## 9. Idle and re-entry

- **💤 Idle** — she finished a step and nothing new is assigned yet. **Still in the pipeline**, just waiting for the next step. Marked by 💤 in front of her name. A girl who LEFT (returned to calling / archived) or joined the program also has no open step, but she is gone, not waiting — so she gets **no 💤**.
- **Re-entry** — a girl who left and came back starts fresh; only her current cycle is shown, with a "(re-entry)" tag on the Entry.

**Why a 💤 mark and not a separate row:** idle is just "waiting for the next step", so a small flag on the name is enough — it keeps her one block tight and lets her sort by her real stage instead of inventing an extra line.

## 10. The five summary tables

Each cell = the number of DISTINCT girls who had that in the period (not an event count). Columns run in funnel order, with flight last.

1. **Funnel** — Manager · Entered · 🆕 · 🔖 · 🌙 · 💊 · 🧪 · 🤒 · 🥼 · 🥼🥼 · 💉 · ✈️ · 🛫 flew · Conv. How far each girl got; 🛫 counts a flight OR a program join; Conv. = 🛫 ÷ Entered.
2. **Step failures** — the negative closes per stage (🔖 cancelled · 🌙 refused · 💊 stopped · 🧪 no-show · 🤒 not treated · 🥼 reject · 🥼🥼 donor reject · 💉 skipped · ✈️ not flown). A failure is not an exit.
3. **Exits → reason** — Manager · Left · 🗑 archive · ↩️ to calling · 🔄 reassigned. Left = archived OR returned to calling; reassignment is shown apart.
4. **Source → conversion** — Source · Entered · 🛫 flew · Conv. for 📞 / 📣 / 💬 — which channel converts.
5. **Programs** — Manager · 🤰 · 🥚 · 🤰🥚 · — not chosen — the program split.

A 1st-doctor reject (🥼🔴) appears in BOTH "Step failures" and "Exits" (different tables, no double count). A 2nd-doctor (donor) reject (🥼🥼🔴) is in "Step failures" only — she stays a surrogate, so it is never an exit.

**Why each cell counts distinct girls, not events:** the question is "how many girls reached this step", not "how many times it happened". A girl who submitted analyses twice is still one girl at the analyses stage, so she counts once — counting events would inflate the funnel and mislead the owner.

**Why flight is the LAST column and the order follows the funnel:** the columns are read left-to-right as the journey from entry to the flight, so the eye follows a girl's progress naturally and a drop-off between two stages is visible as a gap. Putting flight last makes "how many actually flew" the end of the line, right before the conversion %.

**Why reassignment is shown but not counted as a loss:** a reassigned girl did not leave the program — she just moved to another manager and still appears on that manager's sheet. Counting her as "Left" would double-count her against the team and make a healthy hand-off look like a loss, so she is shown for transparency but kept out of the Left total. **Why a course auto-stopped on progress is not a failure:** when a girl moves on to the injection or the flight, the bot closes her pill course because the pills are no longer needed — that is progress, so it never counts in "💊 stopped", which is only manual or doctor-forced stops.

## 11. Empty period

If no girls fall in the chosen period, NO file is built — instead a short text appears: `For this period there are no girls`. The working message returns to Home.

**Why a short text and not an empty file:** an empty spreadsheet looks like a broken report. A one-line "there are no girls" is unmistakable and saves the manager from opening a file with nothing in it.

## 12. A custom period in words

Instead of a button the manager can type the period in words (for example "for May" or "from the 1st to the 15th") under the assistant. The assistant understands the dates and either sends the same `.xlsx` file or answers a focused question about the data in words (only the overdue ones, only donors, one girl, compare managers). On the resting Home screen a bare date is ambiguous, so the assistant asks one short clarification first; on the picker screen a date is taken straight away. Typing a period uses the thinking model.

When the assistant sends the file this way, the file arrives as **ONE message** — the document with its own caption confirming the period — and nothing else. There is no extra text bubble after it; the caption is the whole answer.

When the manager instead asks a **question about the data** (for example "who is overdue at Sabina's", "how is Kamola doing", "where is Lola"), the assistant answers **in words, precisely, in the manager's language**, reading the very same data the file is built from, and **offers** to send the file as well. It never pushes a data question off to "open the file" — it answers it. If the question is about something the file does not hold (a phone number, age, height, weight, city), the assistant says what it knows and points to the girl's card or the file instead of guessing. "Nobody entered in that period" is a valid answer, not a failure.

A **counting question** — "how many girls are at the flight stage now", "how many are idle", "how many did Aynura have this month", "compare the managers", "across how many managers" — is answered **instantly with the numbers**, never by sending the file. Each girl currently in the pipeline counts in exactly one current state — 🆕 new · 🌙 month · 💊 COC · 🧪 analyses · 🤒 treatment · 🥼 doctor 1 · 🥼🥼 doctor 2 · 💉 DIF · ✈️ flight · 🔖 other · 💤 idle (a girl who has left — flown, returned, archived, rejected — is no longer counted as "at" any stage). The assistant also has the same per-manager funnel numbers for any past period (entered, each stage, flew, conversion). A cross-manager total is the sum of the per-manager numbers. A manager who simply has no girls is a valid "0", not "manager not found": the assistant always knows the full list of active managers and matches the typed name (even when typed in a different alphabet) to the right one before answering.

**Why a bare date is clarified on Home but taken straight on the picker:** on the picker the manager has already said "I want a report", so a date can only mean a report window. On the Home screen a lone date could mean many things, so the assistant asks one short question before spending the thinking allowance on the wrong thing.

**Why the file is a single message on this path:** the caption already names the period and invites the next question, so a second text bubble under the file would only repeat what the caption says — the manager reads one clean message, not two.

## 13. If something goes wrong

- **Build failure** — the manager is never left in silence: a short `⚠️ Could not build the report, try again later` reply appears and the working message returns to Home.
- **Daily allowance used up** — only the typed-words path uses the thinking model; if its allowance is spent the «request limit» banner shows (see qa-assistant). The `📊 Report` BUTTON always works regardless.

**Why a failure still gets a reply:** leaving the manager staring at "⏳ Building…" that never finishes is the one thing the report must never do. On any failure it replies with a short "try again later" and returns the screen to Home, so the manager always knows where they stand.

## 14. The owner's Home stays pinned and the chat tidies itself

For the owner — who lives entirely on the ❓ assistant — pressing /start pins the Home message to the top of the chat, so it stays in reach no matter how many reports and answers pile up below. The next /start replaces and re-pins a fresh Home. About an hour after the owner stops using the chat, the assistant quietly clears away the old reports and answers, keeping only the pinned Home — so the next visit opens on a clean screen. A chat still in active use is never cleared mid-conversation, and an already-empty chat is left alone.

**Why pin + tidy:** the owner reads the whole team's reports here, so the chat fills fast. Pinning keeps the entry point one tap away, and the hour-of-quiet cleanup means the owner never returns to a wall of stale files — but only after they have clearly stopped, never while they are still reading.

## All strings (RU / UZ)

Complete verbatim reference of every on-screen string the report can show, in both languages — the file renders in the manager's language by taking the matching column. Uzbek is taken letter-for-letter from the rendering code (the medical/action words match the card and list).

**Buttons**

| RU | UZ |
|---|---|
| `📊 Отчёт по Потенциальным` | `📊 Potensial bo'yicha hisobot` |
| `Сегодня` | `Bugun` |
| `Вчера` | `Kecha` |
| `7 дней` | `7 kun` |
| `14 дней` | `14 kun` |
| `Этот месяц` | `Shu oy` |
| `Прошлый месяц` | `O'tgan oy` |
| `◀ Назад` | `◀ Orqaga` |

**Picker title** (`<br>` = line break, `<b>` bold, `<i>` italic)

| RU | UZ |
|---|---|
| `📊 <b>Отчёт по Потенциальным</b><br><br>За какой период собрать?<br><i>другой период — напишите словами</i>` | `📊 <b>Potensial bo'yicha hisobot</b><br><br>Qaysi davr uchun yig'amiz?<br><i>boshqa davr — so'z bilan yozing</i>` |

**Progress / empty / caption / clarify / failure** (the caption's period slot is filled from the phrases in the next table)

| RU | UZ |
|---|---|
| `⏳ Собираю отчёт…` | `⏳ Hisobot yig'ilmoqda…` |
| `За этот период девушек нет` | `Bu davr uchun qizlar yo'q` |
| `📊 Отчёт за {период} готов` | `📊 {davr} uchun hisobot tayyor` |
| `📊 Отчёт за {период} готов! Если нужен другой период или есть вопросы по данным — спрашивайте.` | `📊 {davr} uchun hisobot tayyor! Boshqa davr kerak bo'lsa yoki ma'lumotlar bo'yicha savollar bo'lsa — so'rang.` |
| `Собрать отчёт по Потенциальным за этот период?` | `Shu davr uchun Potensial bo'yicha hisobot yig'aymi?` |
| `⚠️ Не получилось собрать отчёт, попробуйте позже.` | `⚠️ Hisobotni yig'ib bo'lmadi, keyinroq urinib ko'ring.` |

**Caption period phrases** (these fill the period slot of the caption above)

| RU | UZ |
|---|---|
| `сегодня` | `bugun` |
| `вчера` | `kecha` |
| `7 дней` | `7 kun` |
| `14 дней` | `14 kun` |
| `этот месяц` | `shu oy` |
| `прошлый месяц` | `o'tgan oy` |

**Detailed-table column headers** (in column order: Girl … Full text)

| RU | UZ |
|---|---|
| `Девушка` | `Qiz` |
| `Источник` | `Manba` |
| `Заявка` | `Ariza` |
| `Добавлена` | `Qo'shilgan` |
| `Программа` | `Dastur` |
| `Действие` | `Harakat` |
| `Создано` | `Yaratilgan` |
| `Старт` | `Boshlanish` |
| `День` | `Kun` |
| `Срок` | `Muddat` |
| `Перенос` | `Ko'chirish` |
| `Закрыто` | `Yopilgan` |
| `Статус` | `Holat` |
| `Полный текст` | `To'liq matn` |

**Entry / Source / Program labels** (icon + word)

| RU | UZ |
|---|---|
| `🟢 Хочет в программу` | `🟢 Dasturga xohlaydi` |
| `💬 Думает` | `💬 O'ylayapti` |
| `➕ Добавлена вручную` | `➕ Qo'lda qo'shilgan` |
| `🆕 нет действий` | `🆕 harakat yo'q` |
| `повторно` | `qayta` |
| `📞 Обзвон` | `📞 Obzvon` |
| `📣 Реклама Telegram` | `📣 Reklama Telegram` |
| `💬 Реклама WhatsApp` | `💬 Reklama WhatsApp` |
| `🤰 Сурмама` | `🤰 Surma'ma` |
| `🥚 Донор` | `🥚 Donor` |
| `🤰🥚 Сурмама + донор` | `🤰🥚 Surma'ma + donor` |

**Action labels** (icon + word; a "(repeat)" / "(supplement)" suffix is appended — the RU/UZ of those two words is in this table)

| RU | UZ |
|---|---|
| `🌙 Месячные` | `🌙 Hayz` |
| `💊 КОК` | `💊 Koklar` |
| `🧪 Анализы` | `🧪 Tahlillar` |
| `🥼 Врач 1` | `🥼 1-shifokor` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🥼🥼 Врач 2 (донор)` | `🥼🥼 2-shifokor (donor)` |
| `🔖 Другое` | `🔖 Boshqa` |
| `💉 ДИФ-инъекция` | `💉 DIF in'ektsiya` |
| `✈️ Вылет` | `✈️ Parvoz` |
| `повтор` | `qayta` |
| `дополнение` | `qo'shimcha` |
| `↳ перенос` | `↳ ko'chirish` |
| `↳ продление` | `↳ uzaytirish` |
| `🗑 Архив` | `🗑 Arxiv` |
| `↩️ В обзвон` | `↩️ Obzvonga` |
| `🔄 Передана` | `🔄 O'tkazilgan` |
| `д` (overdue suffix, e.g. `🟠 2 д`) | `kun` |

**Summary sheets + table headers**

| RU | UZ |
|---|---|
| `📊 Сводка` | `📊 Hisobot` |
| `📊 Сбои` | `📊 Nosozliklar` |
| `📊 Выход` | `📊 Chiqish` |
| `📊 Источники` | `📊 Manbalar` |
| `📊 Программы` | `📊 Dasturlar` |
| `Менеджер` | `Menejer` |
| `Зашло` | `Kirdi` |
| `Ушло` | `Ketdi` |
| `Конв.` | `Konv.` |
| `Итого` | `Jami` |
| `🛫 улетели` | `🛫 uchib ketdi` |
| `— не выбрана` | `— tanlanmagan` |

**Failure-table column headers**

| RU | UZ |
|---|---|
| `🔖 Отменено` | `🔖 Bekor qilindi` |
| `🌙 Отказ` | `🌙 Rad etdi` |
| `💊 Перестала` | `💊 To'xtatdi` |
| `🧪 Не пришла` | `🧪 Kelmadi` |
| `🤒 Не лечилась` | `🤒 Davolanmadi` |
| `🥼 Не подходит` | `🥼 Mos emas` |
| `🥼🥼 Не подходит (донор)` | `🥼🥼 Mos emas (donor)` |
| `💉 Не уколола` | `💉 Ukol qilmadi` |
| `✈️ Не улетела` | `✈️ Uchmadi` |

**Exit-table column headers**

| RU | UZ |
|---|---|
| `🗑 архив` | `🗑 arxiv` |
| `↩️ в обзвон` | `↩️ obzvonga` |
| `🔄 передано (не потеря)` | `🔄 o'tkazildi (yo'qotish emas)` |
