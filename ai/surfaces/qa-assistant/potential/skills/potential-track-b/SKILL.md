---
name: potential-track-b
description: Use when the manager asks about the medical stages — 🧪 analyses, 🥼 first doctor, 🤒 treatment, and 🥼🥼 second doctor — how each is opened, its sub-card, the verdicts, the treatment course, the donor path, what blocks each one, and the 💬 messages from the lab or the doctor — the unread badge, the inbox items under the sub-card, replying to the doctor or asking him a question.
---

# Track B — 🧪 Analyses + 🥼 Doctor 1st + 🤒 Treatment + 🥼🥼 Doctor 2nd
> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

Track B has 4 independent stages. Each has its own button in the submenu, its own state, its own sub-card. Manager can activate any stage in any order — no prerequisites between stages.

---

## 1. Submenu 🧪🥼🤒
Main card button `[🧪🥼🤒]` → validates anketa → shows submenu:

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🟡 🧪 25 May · in 10 days
🟢 🥼 28 May

[🧪 Analyses]   [🥼 Doctor 1st]
[🤒 Treatment]  [🥼🥼 Doctor 2nd]
[◀ Back]
```
Full header + ALL track lines. Only stage buttons + `[◀ Back]`.

**Submenu button colors:**
- 🧪, 🥼: ACTIVE → green, not active → blue
- 🤒 Treatment: ACTIVE → green, **not active → red (danger)** — visual warning that treatment can only be started by doctor
- 🥼🥼 Doctor 2nd: ACTIVE → green; not active + **donor closed for her → red (danger)**; otherwise blue

🤒 is always red when not active. 🥼🥼 is red when not active AND donor is closed for her — over 31, or the 2nd doctor already rejected her. Pressing red 🥼🥼 → the popup matching the cause (over-31, or "doctor declined — cannot be a donor"; exact texts in the strings table). The why: warn EARLY, before a pointless visit is scheduled, and stay honest about the real reason instead of blaming her age.

### 1.1. Anketa gate (8 required fields)
Before opening the submenu, the bot checks 8 fields: name, age, city, phone, height, weight, cesarean count, children count. Blood type NOT required.

Missing fields → a "fill in: <list>" popup (exact text in the strings table); `[🧪🥼🤒]` stays red while the anketa is incomplete, and turns blue by itself once the form (✏️) is saved with all 8 fields present.

**Why the medical track is gated on a complete anketa:** the doctor needs the girl's full data to judge suitability, and the program choice depends on her age — a half-empty card would send the doctor incomplete information, so the whole medical track stays blocked (red button = the early warning) until the anketa is complete.

### 1.2. Producer dialog — sending to the lab (no buttons)
The program-choice screen and the analyses calendar are GONE. Entering 🧪 from
EMPTY or a CLOSED round opens a FREE-TEXT dialog with the assistant: the
manager writes what to do in her own words; the assistant asks for whatever is
missing and sends the girl to the lab itself.

**Entry screen** — the card message is edited in place: the girl's header,
the bold invitation line (strings table below), a single standard ◀ back.

**What the manager can send:** text, or a passport photo/scan. Anything else
gets the "send text or a passport photo" reply (strings table); both her
message and the reply disappear after a few seconds.

**What the assistant collects** (in ONE message, never an interrogation):
- the **program** — surrogate / donor / surrogate+donor, in text; the latest
  statement wins. Donor programs are blocked by age (over 31 — the assistant
  explains; the system enforces);
- the **passport** — a photo/scan; every field is read back for checking. A
  passport read less than ~2 months ago is REUSED — only the date is asked;
- the **appointment date** — when she goes to the lab (a relative day works);
- the lab, when several are active (asks by name).
Marks in its questions: `❓` = must answer (the flow waits), `💬` = optional
(may ignore), `⚠️` = it contradicts the girl's history.

**Same person found:** after reading a passport the assistant searches for an
existing girl with the same passport №, birth date or phone (archive
included). An exact match links automatically (mentioned on the confirm); a
partial match becomes a "same girl?" question and links only after a "yes".

**The confirm:** everything it is about to do, each fact on its own line, with
the standard confirm / edit / cancel buttons (see "All strings"). Edit reopens
typing (the manager writes the correction); cancel closes the dialog back to
the submenu. On confirm the assistant saves the passport, dispatches to the
lab (her card appears on the lab board) and the whole dialog collapses into a
fresh main card. The grey flash (toast) on ✅ says what the assistant is
DOING, in its own words; the refreshed card is the sign everything completed.

**A note for the lab:** optional — a single 💬 offer the manager may answer or ignore;
it never blocks the send. If she writes one, the lab sees it on the girl's card as a 📝 line.

**If something goes wrong** (the model fails, or the confirm did not actually
dispatch): the "could not process" banner (strings table) with edit + cancel —
typing again continues the same dialog; developers are notified automatically.

**Age > 31 — donor blocked** and **2nd-doctor rejection — donor blocked**
still hold: the system refuses a donor program and the assistant explains why
(the old red-button popups now arrive as the assistant's words).

### 1.3. Producer dialog strings
| What | RU | UZ |
|---|---|---|
| Entry invitation (bold) | `«Напиши, что сделать, или задай мне вопрос»` | `«Nima qilish kerakligini yozing yoki savol bering»` |
| Wrong content type | `Отправьте текст или фото/скан паспорта` | `Matn yoki pasport foto/skanini yuboring` |
| Could-not-process banner | `Не получилось обработать. Попробуйте ещё раз или отмените.` | `Qayta ishlab boʻlmadi. Yana urinib koʻring yoki bekor qiling.` |
| ✅-press toast (assistant-worded per action; this is the code FALLBACK when it gave none) | `⏳ Выполняю…` | `⏳ Bajaryapman…` |
| Saved but screen stale (rare: everything saved, only the screen refresh broke — reopen the card, do NOT re-confirm) | `✅ Сохранено, но экран не обновился — откройте карточку заново.` | `✅ Saqlandi, lekin ekran yangilanmadi — kartochkani qaytadan oching.` |

## 2. 🧪 Analyses — dispatched to a partner lab (Conveyor-1d)

### 2.1. One entry for every state
Pressing 🧪 ALWAYS opens the assistant dialog (§1.2) — there is no separate
sub-card any more. EMPTY and closed states start a (repeat) dispatch; when a
send is ACTIVE the manager conducts it in the same dialog by writing what she
wants:
| She writes | What happens |
|---|---|
| a new date («перенеси на 15-е») | the send is rescheduled — the lab's topic moves too |
| a close («она передумала») | the send closes with the reason (kept on the card forever) |
| a question for the lab | translated to Uzbek and delivered into the lab's topic |
| «что там у неё?» | the assistant answers from the girl's history — nothing is sent |

The assistant shows a confirm card before anything commits; ✅ executes it.
If the girl is over 40, dispatch/reschedule refuse: programs are unavailable
at her age (the card turns to the age-stop mode).

### 2.2. What the lab reports back (no manager action needed)
| Lab milestone | Main-card 🧪 line | List |
|---|---|---|
| she came | `🔵 🧪 25 мая сдаёт анализы` / `сдаёт анализы» → «ждём результат N дн.` (RU) · `tahlil topshiryapti` / `natijani kutyapmiz N kun` (UZ) | — |
| results collected | `🟢 🧪 25 мая` + expandable block with every deviation (`↑`/`↓` vs the printed norm) or «✅ Отклонений не обнаружено — все показатели в норме» / «✅ Og'ishlar topilmadi — barcha ko'rsatkichlar normada» | `💤 ✅ 🧪` |
| she did not come | `🔴 🧪` + «Лаборатория: девушка не пришла» / «Laboratoriya: qiz kelmadi» — an unresolved flag | `💤 🔴 🧪` |

A 🔴 no-show stays red until the manager resolves it in the dialog
(reschedule → the round continues; close with a reason → a standard ❌).

### 2.3. 💬 Messages from the lab and the doctor
When the lab or the doctor writes about a girl, a 💬 badge appears: after her
name in the list and on the card's `🧪🥼🤒 💬n` button (lab + doctor unread
combined); in the submenu the 🧪 button shows 💬 for lab unread, the 🥼
1st-doctor button `💬n` for doctor unread — a partner's question must never
sit invisible, so the badge follows the girl until someone reads it. Opening
the doctor stage (or analyses) also shows the unread messages as INBOX items
under the sub-card — sender's name, the message, and (when it answers the
manager's own question) that question quoted back. Two buttons per item:
`Reply` opens the dialog seeded with that question — the confirmed answer
lands in the doctor's group quoting his message; `Read` marks just that item
as seen and removes it (the manager decides per item what needs an answer).
She can also ASK the doctor from the same dialog — the assistant confirms the text and
delivers it signed with her name; the doctor may likewise DM her back signed with his name.
The **lab** does the same for a general question it handles for everyone (not about one girl
on a card): its answer comes back as a signed DM, so it is never lost for want of a card.

| RU | UZ |
|---|---|
| `💬 есть ответ лаборатории — спроси меня` | `💬 laboratoriya javobi bor — mendan so'rang` |
| `Ответить` | `Javob berish` |
| `Прочитано` | `O'qildi` |

### 2.4. Identity check
When a dispatched passport matches another card, the assistant confronts the
manager with the match (photo, phones, card number). If she answers "wait,
I'll check" the main card shows a pending line until it is resolved.

| RU | UZ |
|---|---|
| `⚠️ жду ответа: та же ли девушка` | `⚠️ javob kutyapman: o'sha qizmi` |

### 2.5. Retake
A repeat round is just a new dispatch through the same dialog — the assistant
sees the closed round in history. The new round does NOT reset the other
stages (🥼, 🤒, 🥼🥼): a girl often re-takes analyses while her doctor visit
or treatment is still in progress; each stage closes and reopens on its own.

---

## 3. 🥼 Doctor 1st — medical verdict
### 3.1. Dispatch
| State | What happens |
|---|---|
| EMPTY | Calendar (appointment date) |
| ACTIVE | Sub-card: 4 action buttons |
| closed successfully | Calendar → new appointment |
| closed with negative outcome | Calendar → new appointment |

Manager CAN press 🥼 without 🧪 being complete — full independence.

**Entry calendar (first appointment):**
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🟢 🧪 25 May

«When do you expect the doctor's answer?»
📅 ...
[◀ Cancel]
```
Shows closed analyses line (if exists). The calendar carries its own bold question (see the per-action prompts table). Picks date → main card.

### 3.2. Doctor 1st sub-card (ACTIVE)
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🥼 28 May · in 13 days

[🟢 Suitable]    [🤒 Treatment]
[📅 Reschedule]  [🔴 Not suitable]
[◀ Back]
```
5 buttons (2+2+1 layout). All blue. Overdue: `🥼 28 May · ⚠️ 3 days ago`

### 3.3. Doctor 1st actions
**🟢 Suitable** — calendar only.
Pick verdict date → main card. Doctor stage closes as success.

**🤒 Treatment** — compound 2-stage (the ONLY place in the whole pipeline where one action opens another by itself).
LLM text (what the doctor prescribed) → calendar (treatment end date) → in one step the doctor visit closes as a success AND a treatment opens, active, with the prescribed text.

Main card after: the 🤒 treatment line is now active (its format is in §4.4) and the 🥼 doctor line is **hidden** — the 🤒 line already represents the doctor's "needs treatment" verdict, so a separate 🟢 🥼 line would duplicate it. The 🥼 line reappears only once the treatment closes (done or not-treated). After a plain "suitable" verdict (no treatment) the 🟢 🥼 line stays visible at all times.

If a treatment is already active when the manager presses `[🤒 Treatment]` from 🥼 → the new text is MERGED with the existing treatment description into one note.

**Why this is the only automatic chain:** elsewhere every step is a separate manual click. Medically, "needs treatment" and "treatment started" are the same moment, so the bot records both at once instead of making the manager re-open the card.

**📅 Reschedule** — compound 2-stage, exactly like every other reschedule.
LLM text (why the visit moved) → calendar (new date) → main card. Works any number of times; each reschedule replaces the previous reason, and the 🥼 line — card AND list — shows it in the expandable quote. Available only while the visit still waits for a verdict.

**🔴 Not suitable** — compound 2-stage → **GLOBAL STOP.**
LLM text (reason) → calendar (rejection date) → the doctor visit closes as a rejection AND the candidate is marked rejected.

**GLOBAL STOP** closes ALL active actions at once — period, coke, treatment, Other, DIF, flight — in a single step. The card then shows every action button red except `[🗑 Archive]` (blue), and `[↩️ To calling]` is blocked.

**Why a 1st-doctor rejection stops everything:** if the doctor says she is not suitable, nothing else in the pipeline makes sense any more — there is no point waiting on her period, her coke course, or a flight. Closing every action in one step prevents a half-stopped candidate with stray active deadlines, and the only sensible next move (archive) is the one button left blue.

**◀ Back** → submenu 🧪🥼🤒.

### 3.4. Doctor 1st track lines
| State | RU | UZ |
|---|---|---|
| Future | `🟡 🥼 28 мая через 13 дн.` | `🟡 🥼 28 may 13 k. keyin` |
| Overdue | `🟠 🥼 28 мая ⚠️ 3 дн. назад` | `🟠 🥼 28 may ⚠️ 3 k. oldin` |
| Verdict ok | `🟢 🥼 28 мая` | `🟢 🥼 28 may` |
| Rejected | `🔴 🥼 28 мая` + accordion | `🔴 🥼 28 may` + accordion |

### 3.5. Global stop — key rules
- Triggered ONLY by a 🥼 1st doctor rejection. A 🥼🥼 2nd doctor rejection does NOT stop everything (see §5).
- Closes every action that is still active: an awaited period, an active coke course, an active treatment, an active Other, and a DIF or flight that was rescheduled (still pending a moved date). A DIF or flight that was only just scheduled (never moved) is not auto-closed.
- The card switches to the doctor-rejected state: all action buttons red, only `[🗑 Archive]` blue.
- `[↩️ To calling]` is blocked with the "can't return — doctor forbade, archive only" popup (exact text in the strings table).

**Why Return is blocked but Archive stays open:** a doctor's "not suitable" is a medical no — sending her back to the calling queue to be phoned again would waste the next manager's time. Archive is the correct, permanent exit, so it is the one terminal button kept available.

---

## 4. 🤒 Treatment — doctor-prescribed course
### 4.1. Dispatch
| State | What happens |
|---|---|
| EMPTY / CLOSED | The "treatment is prescribed only by the doctor" popup (§"All strings" popups table) |
| ACTIVE | Sub-card with action buttons |

**Treatment can ONLY be started by the doctor** (via `[🤒 Treatment]` on the 🥼 sub-card). Pressing `[🤒 Treatment]` directly from the submenu shows the popup — blocked.

**Why treatment cannot be started from the submenu:** treatment is always a doctor's prescription, never the manager's own decision. Forcing it to begin only from the doctor verdict keeps the card honest — a treatment line always means a real medical instruction, never a note the manager invented.

### 4.2. Treatment sub-card (ACTIVE)
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

🤒 10 Jun · in 13 days
▶ expandable block: <prescription>

[🟢 Ready]      [✏️ Edit]
[◀ Back]        [❌ Not treating]
```
Treatment ALWAYS has accordion (doctor prescribed text). Overdue: `🤒 10 Jun · ⚠️ 5 days ago`

### 4.3. Treatment actions
**🟢 Ready** — calendar only.
Pick completion date → main card.
After completion, if retake needed → manager presses 🧪 manually (no auto-transition).

**✏️ Edit** — compound 2-stage.
LLM text (what changed) → calendar (new end date) → main card. The bot now receives the CURRENT treatment text and edits it — it is no longer destructive. The manager describes only the change ("extend by one more month", "remove the pills"), and the bot returns the FULL resulting treatment, keeping every detail she did not touch. A pure reschedule keeps the composition unchanged; an ambiguous removal ("remove the pills" when there are two drugs) is met with a ❓ asking which one. The prompt asks what changed (strings table), not the whole prescription again.

**❌ Not treating** — compound 2-stage.
LLM text (why she dropped treatment) → calendar (**«When did she drop treatment?»**) → main card. The treatment line closes as `❌ 🤒` on the **picked** date — the day she actually stopped, not the day the button was pressed.

**◀ Back** → submenu 🧪🥼🤒.

### 4.4. Treatment track lines
| State | RU | UZ |
|---|---|---|
| Future | `🟡 🤒 10 июн. через 13 дн.` + accordion | `🟡 🤒 10 iyn. 13 k. keyin` + accordion |
| Today | `🟡 🤒 сегодня` + accordion | `🟡 🤒 bugun` + accordion |
| Overdue | `🟠 🤒 10 июн. ⚠️ 5 дн. назад` + accordion | `🟠 🤒 10 iyn. ⚠️ 5 k. oldin` + accordion |
| Completed | `🟢 🤒 10 июн.` + accordion | `🟢 🤒 10 iyn.` + accordion |
| Not treated | `❌ 🤒 10 июн.` + accordion | `❌ 🤒 10 iyn.` + accordion |

---

## 5. 🥼🥼 Doctor 2nd — donor verdict
Relevant for any donor-containing program (`Surrogate + donor` or a pure `Donor`). Determines if the contact qualifies as an egg donor.

### 5.1. Dispatch
| State | What happens |
|---|---|
| EMPTY | Calendar (appointment date) |
| ACTIVE | Sub-card: 3 action buttons |
| closed successfully | Calendar → new appointment |
| closed with negative outcome | Calendar → new appointment |

Manager can press 🥼🥼 at any time — full independence.

**Entry calendar:**
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate + donor

«When do you expect the 2nd doctor's answer?»
📅 ...
[◀ Cancel]
```
Picks date → main card.

### 5.2. Doctor 2nd sub-card (ACTIVE)
```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate + donor

🥼🥼 2 Jun · in 18 days

[🟢 Suitable]   [📅 Reschedule]
[◀ Back]        [❌ Not suitable]
```
All buttons blue. 4 buttons (2+2 layout). (Note: the reject button is `❌`, while the closed line on the card shows `🔴 🥼🥼` — see §5.4.)

### 5.3. Doctor 2nd actions
**🟢 Suitable** — calendar only.
Pick verdict date → main card. Program → `🎯 Surrogate + donor` — except a pure Donor, who stays `🎯 Donor` (full table in §5.5).

**❌ Not suitable** — compound 2-stage.
LLM text (reason) → calendar → main card. Program downgrades to `🎯 Surrogate`.

**📅 Reschedule** — compound 2-stage, same as the 1st doctor: LLM text (reason) → calendar (new date) → main card. Unlimited repeats, reason replaced each time, the 🥼🥼 line (card AND list) shows it in the expandable quote after a reschedule. Available only while the visit awaits the verdict.

**Important:** a 🥼🥼 rejection does NOT trigger a global stop. The candidate continues normally as a surrogate. All buttons stay in their normal colours.

**Why the 2nd doctor is donor-only and age-gated, and why its rejection is harmless:** the 2nd doctor decides one thing only — whether she can also be an egg donor, which is possible only up to a certain age. A "no" there means she simply stays an ordinary surrogate; nothing about her surrogate path changes. That is the opposite of a 1st-doctor rejection (§3.5), which ends everything — so the 2nd verdict never stops the pipeline.

**◀ Back** → submenu 🧪🥼🤒.

### 5.4. Doctor 2nd track lines
| State | RU | UZ |
|---|---|---|
| Future | `🟡 🥼🥼 2 июн. через 18 дн.` | `🟡 🥼🥼 2 iyn. 18 k. keyin` |
| Overdue | `🟠 🥼🥼 2 июн. ⚠️ 3 дн. назад` | `🟠 🥼🥼 2 iyn. ⚠️ 3 k. oldin` |
| Approved | `🟢 🥼🥼 2 июн.` | `🟢 🥼🥼 2 iyn.` |
| Rejected | `🔴 🥼🥼 2 июн.` + accordion | `🔴 🥼🥼 2 iyn.` + accordion |

### 5.5. Program dynamics
| Program before | 🟢 Approved | 🔴 Rejected |
|---|---|---|
| Surrogate | Surrogate + donor | Surrogate |
| Surrogate + donor | Surrogate + donor | Surrogate |
| Donor | Donor (stays) | Surrogate |
| not chosen | Surrogate + donor | Surrogate |

An approval gives `🎯 Surrogate + donor` — EXCEPT a pure Donor, who stays a Donor. A rejection ALWAYS gives `🎯 Surrogate` (even a pure Donor — she can take the surrogate path). A rejection downgrades only the displayed program; nothing else stops, and a later approval restores the donor program. If the program was not yet chosen (not set), the verdict sets it directly.

---

## 6. All 4 stages are independent
- Manager can activate any stage in any order
- 🧪 without 🥼 → valid
- 🥼 without 🧪 → valid
- 🤒 ONLY through 🥼 (doctor prescribes)
- 🥼🥼 at any time → valid
- All 4 can be active simultaneously
- Closing one stage does NOT reset others

## 7. The automatic conveyor blue 🥼 line
When analyses are fully collected the bot AUTOMATICALLY sends the girl to her doctor,
shows a blue 🥼 "waiting for the conclusion" line, and blocks closing until his verdict.
Full explanation + strings: the `potential-track-b-conveyor` skill.

---

## 8. Navigation summary
| From | `[◀ Back]` goes to |
|---|---|
| Any sub-card (🧪/🥼/🤒/🥼🥼) | Submenu 🧪🥼🤒 |
| Submenu 🧪🥼🤒 | Main card |
| Any flow `[◀ Cancel]` | Source sub-card |
| Entry calendar `[◀ Cancel]` for 🧪 | Program choice screen |
| Entry calendar `[◀ Cancel]` for 🥼 / 🥼🥼 | Submenu 🧪🥼🤒 (no sub-card exists for an empty stage yet) |
| LLM failure | Source sub-card + error banner |

---

## All strings (RU / UZ)
Complete bilingual reference — every on-screen string Track B can show, verbatim from the rendering code. Emoji-only buttons and sample data (names, cities, dates) carry no pair. The date-format card lines are already paired in §2.4 / §3.4 / §4.4 / §5.4; only the building blocks (months, relative suffixes) are listed here.

### Buttons
| RU | UZ |
|---|---|
| `🧪 Анализы` | `🧪 Tahlillar` |
| `🥼 1-й врач` | `🥼 1-shifokor` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🥼🥼 2-й врач` | `🥼🥼 2-shifokor` |
| `◀ Назад` | `◀ Orqaga` |
| `🤰 Сурмама` | `🤰 Surrogat ona` |
| `👑 Сурмама + донор` | `👑 Surma'ma + donor` |
| `🥚 Донор` | `🥚 Donor` |
| `❓ Другое` | `❓ Boshqa` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Не пришла` | `❌ Kelmadi` |
| `🟢 Подходит` | `🟢 Mos keladi` |
| `🔴 Не подходит` | `🔴 Mos emas` |
| `❌ Не подходит` (donor) | `❌ Mos emas` |
| `🟢 Готова` | `🟢 Tayyor` |
| `✏️ Изменить` | `✏️ O'zgartirish` |
| `❌ Не лечится` | `❌ Davolanmayapti` |

### Confirm / flow buttons (text-input + calendar steps)
| RU | UZ |
|---|---|
| `✅ Подтверждаю` | `✅ Tasdiqlayman` |
| `✏️ Исправить` | `✏️ Tuzatish` |
| `◀ Отмена` | `◀ Bekor qilish` |

### Popups
| RU | UZ |
|---|---|
| `⚠️ Лечение назначает только врач` | `⚠️ Davolashni faqat shifokor belgilaydi` |
| `⚠️ Девушка старше 31, не может быть донором` | `⚠️ Qiz 31 yoshdan katta, donor bo'la olmaydi` |
| `⚠️ Врач отказал — не может быть донором` | `⚠️ Shifokor rad etdi — donor bo'la olmaydi` |
| `⚠️ Заполни анкету полностью` | `⚠️ Anketani to'liq to'ldir` |
| `⚠️ Заполните: <список>` | `⚠️ To'ldiring: <ro'yxat>` |
| `⚠️ Врач отказал — действия заблокированы` | `⚠️ Shifokor rad etdi — harakatlar bloklangan` |
| `⚠️ Нельзя вернуть — врач запретил, только в архив` | `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga` |

Anketa-gate field labels (substituted into `⚠️ Заполните: …`): `телефон`/`telefon` · `имя`/`ism` · `возраст`/`yosh` · `область`/`viloyat` · `рост`/`bo'y` · `вес`/`vazn` · `кесарево`/`kesarevo` · `дети`/`bolalar`.

### Per-action prompts (text step + calendar title)
Each step shows its own bold `«…»` line, not a generic «Enter text…» / «Pick a date». The confirm card (✅ Подтверждаю / ✏️ Исправить / ◀ Отмена + «Подтверждаешь?») is shared across all flows — see the potential-llm-normalization skill.

| Screen | RU | UZ |
|---|---|---|
| 🧪 Appointment — date | `«В какой день придёт на анализы?»` | `«Qaysi kuni tahlilga keladi?»` |
| 🟢 Submitted — date | `«Когда сдала анализы?»` | `«Tahlillarni qachon topshirdi?»` |
| 📅 Analyses reschedule — reason | `«Укажите причину переноса анализов»` | `«Tahlillarni ko'chirish sababini yozing»` |
| 📅 Analyses reschedule — date | `«На какую дату перенести?»` | `«Qaysi sanaga ko'chiramiz?»` |
| ❌ No-show — reason | `«Укажите причину, почему не пришла»` | `«Nega kelmaganini yozing»` |
| ❌ No-show — date | `«Не пришла в какой день?»` | `«Qaysi kuni kelmadi?»` |
| 🥼 Doctor 1st — date | `«Когда ждёшь ответ врача?»` | `«Shifokor javobini qachon kutamiz?»` |
| 🟢 Suitable — date | `«Когда врач одобрил?»` | `«Shifokor qachon tasdiqladi?»` |
| 🤒 Treatment (first) — text | `«Опишите лечение»` | `«Davolashni yozing»` |
| 🤒 Treatment (add to active) — text | `«🔁 Что добавил врач к текущему лечению?»` | `«🔁 Shifokor joriy davolashga nima qo'shdi?»` |
| 🤒 Treatment — end date | `«До какой даты лечение?»` | `«Qaysi sanagacha davolanadi?»` |
| 🟢 Treatment done — date | `«Когда закончила лечение?»` | `«Davolanishni qachon tugatdi?»` |
| 🔴 Not suitable — reason | `«Укажите причину отказа»` | `«Rad etish sababini yozing»` |
| 🔴 Not suitable — date | `«Дата отказа»` | `«Rad etish sanasi»` |
| ✏️ Edit treatment — text | `«Опишите, что изменилось в лечении»` | `«Davolanishda nima o'zgarganini yozing»` |
| ✏️ Edit treatment — end date | `«До какой даты лечение?»` | `«Qaysi sanagacha davolanadi?»` |
| ❌ Not treating — reason | `«Почему не лечилась?»` | `«Nega davolanmadi?»` |
| ❌ Not treating — date | `«Когда бросила лечение?»` | `«Davolanishni qachon tashladi?»` |
| 🥼🥼 Doctor 2nd — date | `«Когда ждёшь ответ 2-го врача?»` | `«2-shifokor javobini qachon kutamiz?»` |
| 🟢 Donor suitable — date | `«Когда врач одобрил?»` | `«Shifokor qachon tasdiqladi?»` |
| ❌ Donor not suitable — reason | `«Укажите причину отказа»` | `«Rad etish sababini yozing»` |
| ❌ Donor not suitable — date | `«Дата отказа»` | `«Rad etish sanasi»` |
| 📅 Doctor 1st reschedule — reason | `«Укажите причину переноса врача»` | `«Shifokorni ko'chirish sababini yozing»` |
| 📅 Doctor 1st reschedule — date | `«На какую дату перенести?»` | `«Qaysi sanaga ko'chiramiz?»` |
| 📅 Doctor 2nd reschedule — reason | `«Укажите причину переноса 2-го врача»` | `«2-shifokorni ko'chirish sababini yozing»` |
| 📅 Doctor 2nd reschedule — date | `«На какую дату перенести?»` | `«Qaysi sanaga ko'chiramiz?»` |

### Sub-card / status header bodies (active stages)
| RU | UZ |
|---|---|
| `🧪 Статус: придёт на анализы …` | `🧪 Holat: tahlilga keladi …` |
| `🧪 Статус: придёт на пересдачу …` | `🧪 Holat: qayta topshirishga keladi …` |
| `(перенесено N)` | `(ko'chirildi N)` |
| `🧪 Анализы: сдала …` | `🧪 Tahlillar: topshirgan …` |
| `🧪 Пересдала анализы …` | `🧪 Qayta topshirgan …` |
| `🤒 Лечится до … "…"` | `🤒 Davolanmoqda … gacha "…"` |
| `🤒 Лечится до … (продлено N) "…"` | `🤒 Davolanmoqda … gacha (uzaytirildi N) "…"` |
| `🥼🥼 2-й врач …` | `🥼🥼 2-shifokor …` |
| `🔴 Не подходит\nПричина: "…"\nДата: …` (rejected banner) | `🔴 Mos emas\nSababi: "…"\nSana: …` |

### Card-line date formats
The per-state card lines (with their dates) are tabled in §2.4 / §3.4 / §4.4 / §5.4. Building blocks: `через N дн.`/`N k. keyin` · `⚠️ N дн. назад`/`⚠️ N k. oldin` · `сегодня`/`bugun`; short months `мая`→`may`, `июн.`→`iyn.`, etc. (full forms `января … декабря`/`yanvar … dekabr` in status headers).
