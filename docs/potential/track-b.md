---
name: potential-track-b
description: Use when the manager asks about the medical stages — 🧪 analyses, 🥼 first doctor, 🤒 treatment, and 🥼🥼 second doctor — how each is opened, its sub-card, the verdicts, the treatment course, the donor path, and what blocks each one.
---

# Track B — 🧪 Analyses + 🥼 Doctor 1st + 🤒 Treatment + 🥼🥼 Doctor 2nd

Track B has 4 independent stages. Each has its own button in the submenu, its own state, its own sub-card. Trainee can activate any stage in any order — no prerequisites between stages.

---

## 1. Submenu 🧪🥼🤒

Main card button `[🧪🥼🤒]` → validates anketa → shows submenu:

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🟡 🧪 25 мая через 10 дн.
🟢 🥼 28 мая

[🧪 Анализы]   [🥼 1-й врач]
[🤒 Лечение]   [🥼🥼 2-й врач]
[◀ Назад]
```
Text buttons (RU / UZ): `🧪 Анализы` / `🧪 Tahlillar` · `🥼 1-й врач` / `🥼 1-shifokor` · `🤒 Лечение` / `🤒 Davolash` · `🥼🥼 2-й врач` / `🥼🥼 2-shifokor` · `◀ Назад` / `◀ Orqaga`.

Full header + ALL track lines. Only stage buttons + `[◀ Назад]`.

**Submenu button colors:**
- 🧪, 🥼: ACTIVE → green, not active → blue
- 🤒 Treatment: ACTIVE → green, **not active → red (danger)** — visual warning that treatment can only be started by doctor
- 🥼🥼 Doctor 2nd: ACTIVE → green, not active + **age > 31 → red (danger)**, not active + age ≤ 31 → blue

🤒 is always red when not active. 🥼🥼 is red when not active AND contact is over 31 (donor not possible). If the trainee presses red 🥼🥼 → popup: `⚠️ Девушка старше 31, не может быть донором`.

### 1.1. Anketa gate (8 required fields)

Before opening the submenu, the bot checks 8 fields: name, age, city, phone, height, weight, cesarean count, children count. Blood type NOT required.

Missing fields → popup: `⚠️ Заполните: <список>` / `⚠️ To'ldiring: <ro'yxat>`. The `[🧪🥼🤒]` button on the main card is red while the anketa is incomplete.
When the trainee fills the missing fields through the form (✏️) and saves → the card refreshes by itself → `[🧪🥼🤒]` turns blue once all 8 fields are present.

**Why the medical track is gated on a complete anketa:** the doctor needs the girl's full data (age, height, weight, caesareans, children) to judge suitability, and the program choice that follows depends on her age. Letting analyses start with a half-empty card would send the doctor incomplete information, so the bot blocks the whole medical track until the anketa is complete and shows the red button as an early warning before the popup.

### 1.2. Program choice (all contacts with known age)

When entering 🧪 from EMPTY/CLOSED AND age is known → program choice screen is always shown.

**First time (program not yet chosen) — 3 buttons:**
```
👩 Камила
25 лет  📍 Ташкентская

Выбери программу

[👶 Сурмама]
[🥚 Сурмама + донор]
[◀ Назад]
```

**Repeat entry (program already chosen) — 4 buttons with `[❓ Другое]`:**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

Выбери программу

[👶 Сурмама]
[🥚 Сурмама + донор]
[❓ Другое]
[◀ Назад]
```
Buttons (RU / UZ): `👶 Сурмама` / `👶 Surrogat ona` · `🥚 Сурмама + донор` / `🥚 Surrogat ona + donor` · `❓ Другое` / `❓ Boshqa` · `◀ Назад` / `◀ Orqaga`. (Note: on the card header the program shows as `🎯 Сурмама` / `🎯 Surma'ma` — a different word from the choice button.)
`[❓ Другое]` — keeps the current program unchanged and goes straight to the analyses calendar as a repeat round. Use when the trainee wants another round of analyses without changing the program.

**Why a program-choice screen at all:** the very first analyses appointment is also where the program (surrogate, or surrogate + donor) is decided, because the donor path needs a second doctor later. On a repeat round the program is already set, so `[❓ Другое]` lets the trainee skip the question and go straight to the new date.

**Age > 31 — donor blocked:** `[🥚 Сурмама + донор]` styled `danger` (red). If pressed → popup: `⚠️ Девушка старше 31, не может быть донором` / `⚠️ Qiz 31 yoshdan katta, donor bo'la olmaydi`. Only `[👶 Сурмама]` can be selected.

Program is written to DB only when the calendar date is saved (not on program choice click). Cancel → DB unchanged.

---

## 2. 🧪 Analyses — appointment and submission

### 2.1. Dispatch

| State | What happens |
|---|---|
| EMPTY | Program choice (if needed) → calendar (appointment date) |
| ACTIVE | Sub-card with action buttons |
| Closed successfully | Calendar → a repeat round of analyses |
| Closed with a negative outcome | Calendar → a repeat round of analyses |

### 2.2. Analyses sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🧪 25 мая через 10 дн.

[🟢 Сдала]      [📅 Перенести]
[◀ Назад]       [❌ Не пришла]
```
Text buttons (RU / UZ): `🟢 Сдала` / `🟢 Topshirdi` · `📅 Перенести` / `📅 Ko'chirish` · `◀ Назад` / `◀ Orqaga` · `❌ Не пришла` / `❌ Kelmadi`.

With accordion (after reschedule): `▶ expandable block: перенесли из-за болезни`
Overdue: `🧪 10 мая ⚠️ 5 дн. назад`

All buttons blue. No status circles on sub-card.

### 2.3. Analyses actions

**`[🟢 Сдала]` / `[🟢 Topshirdi]`** — calendar only.
Pick actual submission date → main card. Analyses close as `🟢 🧪 25 мая`.

**What to do next:** trainee goes to submenu → presses `[🥼 1-й врач]` → schedules doctor appointment. No auto-transition — trainee decides when.

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage.
LLM text → calendar (new date) → main card.

**`[❌ Не пришла]` / `[❌ Kelmadi]`** — compound 2-stage.
LLM text (reason) → calendar (cancel date) → main card.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 2.4. Analyses track lines on main card

| State | RU | UZ |
|---|---|---|
| Future | `🟡 🧪 25 мая через 10 дн.` | `🟡 🧪 25 may 10 k. keyin` |
| Today | `🟡 🧪 сегодня` | `🟡 🧪 bugun` |
| Overdue | `🟠 🧪 10 мая ⚠️ 5 дн. назад` | `🟠 🧪 10 may ⚠️ 5 k. oldin` |
| Submitted | `🟢 🧪 25 мая` | `🟢 🧪 25 may` |
| No-show | `❌ 🧪 25 мая` + accordion | `❌ 🧪 25 may` + accordion |

### 2.5. Retake

After the analyses close (submitted or no-show) → pressing 🧪 opens a calendar for a new round. The new round does NOT reset the other stages (🥼, 🤒, 🥼🥼).

**Why a repeat round leaves the other stages alone:** a girl often re-takes analyses while her doctor visit or treatment is still in progress (a bad result, a missing test). Resetting the other stages on every repeat would erase that live work, so each stage closes and reopens on its own.

### 2.6. Navigation

- `[◀ Назад]` on sub-card → submenu 🧪🥼🤒
- `[◀ Отмена]` on entry calendar → program choice screen (not submenu)
- Reschedules unlimited

---

## 3. 🥼 Doctor 1st — medical verdict

### 3.1. Dispatch

| State | What happens |
|---|---|
| EMPTY | Calendar (appointment date) |
| ACTIVE | Sub-card: 4 action buttons |
| closed successfully | Calendar → new appointment |
| closed with negative outcome | Calendar → new appointment |

Trainee CAN press 🥼 without 🧪 being complete — full independence.

**Entry calendar (first appointment):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🟢 🧪 25 мая

«Выбери дату»
📅 ...
[◀ Отмена]
```
Shows closed analyses line (if exists). Picks date → main card.

### 3.2. Doctor 1st sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🥼 28 мая через 13 дн.

[🟢 Подходит]   [🤒 Лечение]
[◀ Назад]       [🔴 Не подходит]
```
Text buttons (RU / UZ): `🟢 Подходит` / `🟢 Mos keladi` · `🤒 Лечение` / `🤒 Davolash` · `◀ Назад` / `◀ Orqaga` · `🔴 Не подходит` / `🔴 Mos emas`.

4 buttons (2+2 layout). All blue. There is no «перенести» on the doctor sub-card. Overdue: `🥼 28 мая ⚠️ 3 дн. назад`

### 3.3. Doctor 1st actions — three outcomes

**`[🟢 Подходит]` / `[🟢 Mos keladi]`** — calendar only.
Pick verdict date → main card. Doctor stage closes as success.

**`[🤒 Лечение]` / `[🤒 Davolash]`** — compound 2-stage (the ONLY place in the whole pipeline where one action opens another by itself).
LLM text (what the doctor prescribed) → calendar (treatment end date) → in one step the doctor visit closes as a success AND a treatment opens, active, with the prescribed text.

Main card after: the 🤒 treatment line is now active (its format is in §4.4) and the 🥼 doctor line is **hidden** — the 🤒 line already represents the doctor's "needs treatment" verdict, so a separate 🟢 🥼 line would duplicate it. The 🥼 line reappears only once the treatment closes (done or not-treated). After a plain "suitable" verdict (no treatment) the 🟢 🥼 line stays visible at all times.

If a treatment is already active when the trainee presses `[🤒 Лечение]` from 🥼 → the new text is MERGED with the existing treatment description into one note.

**Why this is the only automatic chain:** elsewhere every step is a separate manual click (the bot never decides the next action for the manager). The one exception is a doctor prescribing treatment: medically, "needs treatment" and "treatment started" are the same moment, so the bot records both at once instead of making the trainee re-open the card to start treatment.

**`[🔴 Не подходит]` / `[🔴 Mos emas]`** — compound 2-stage → **GLOBAL STOP.**
LLM text (reason) → calendar (rejection date) → the doctor visit closes as a rejection AND the candidate is marked rejected.

**GLOBAL STOP** closes ALL active actions at once — period, coke, treatment, Другое, DIF, flight — in a single step. The card then shows every action button red except `[🗑 В архив]` (blue), and `[↩️ В обзвон]` is blocked.

**Why a 1st-doctor rejection stops everything:** if the doctor says she is not suitable, nothing else in the pipeline makes sense any more — there is no point waiting on her period, her coke course, or a flight. Closing every action in one step prevents a half-stopped candidate with stray active deadlines, and the only sensible next move (archive) is the one button left blue.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 3.4. Doctor 1st track lines

| State | RU | UZ |
|---|---|---|
| Future | `🟡 🥼 28 мая через 13 дн.` | `🟡 🥼 28 may 13 k. keyin` |
| Overdue | `🟠 🥼 28 мая ⚠️ 3 дн. назад` | `🟠 🥼 28 may ⚠️ 3 k. oldin` |
| Verdict ok | `🟢 🥼 28 мая` | `🟢 🥼 28 may` |
| Rejected | `🔴 🥼 28 мая` + accordion | `🔴 🥼 28 may` + accordion |

### 3.5. Global stop — key rules

- Triggered ONLY by a 🥼 1st doctor rejection. A 🥼🥼 2nd doctor rejection does NOT stop everything (see §5).
- Closes every action that is still active: an awaited period, an active coke course, an active treatment, an active Другое, and a DIF or flight that was rescheduled (still pending a moved date). A DIF or flight that was only just scheduled (never moved) is not auto-closed.
- The card switches to the doctor-rejected state: all action buttons red, only `[🗑 В архив]` blue.
- `[↩️ В обзвон]` is blocked with popup: `⚠️ Нельзя вернуть — врач запретил, только в архив` / `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga`.

**Why Return is blocked but Archive stays open:** a doctor's "not suitable" is a medical no — sending her back to the calling queue to be phoned again would waste the next trainee's time. Archive is the correct, permanent exit, so it is the one terminal button kept available.

---

## 4. 🤒 Treatment — doctor-prescribed course

### 4.1. Dispatch

| State | What happens |
|---|---|
| EMPTY / CLOSED | Popup: `⚠️ Лечение назначает только врач` / `⚠️ Davolanishni faqat shifokor belgilaydi` |
| ACTIVE | Sub-card with action buttons |

**Treatment can ONLY be started by the doctor** (via `[🤒 Лечение]` on the 🥼 sub-card). Pressing `[🤒 Лечение]` directly from the submenu shows the popup — blocked.

**Why treatment cannot be started from the submenu:** treatment is always a doctor's prescription, never the trainee's own decision. Forcing it to begin only from the doctor verdict keeps the card honest — a treatment line always means a real medical instruction, never a note the trainee invented.

### 4.2. Treatment sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🤒 10 июн. через 13 дн.
▶ expandable block: доксициклин 14 дней

[🟢 Готова]     [✏️ Изменить]
[◀ Назад]       [❌ Не лечится]
```
Text buttons (RU / UZ): `🟢 Готова` / `🟢 Tayyor` · `✏️ Изменить` / `✏️ O'zgartirish` · `◀ Назад` / `◀ Orqaga` · `❌ Не лечится` / `❌ Davolanmayapti`.

Treatment ALWAYS has accordion (doctor prescribed text). Overdue: `🤒 10 июн. ⚠️ 5 дн. назад`

### 4.3. Treatment actions

**`[🟢 Готова]` / `[🟢 Tayyor]`** — calendar only.
Pick completion date → main card.
After completion, if retake needed → trainee presses 🧪 manually (no auto-transition).

**`[✏️ Изменить]` / `[✏️ O'zgartirish]`** — compound 2-stage.
LLM text (new description) → calendar (new end date) → main card.
⛔ Destructive: new text REPLACES old (not appends). Prompt: `«⛔ Лечение будет перезаписано»`.

**`[❌ Не лечится]` / `[❌ Davolanmayapti]`** — compound 2-stage.
LLM text (reason) → calendar → main card.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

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

Only relevant for `Сурмама + донор` program. Determines if contact qualifies as surrogate AND donor.

### 5.1. Dispatch

| State | What happens |
|---|---|
| EMPTY | Calendar (appointment date) |
| ACTIVE | Sub-card: 3 action buttons |
| closed successfully | Calendar → new appointment |
| closed with negative outcome | Calendar → new appointment |

Trainee can press 🥼🥼 at any time — full independence.

**Entry calendar:**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама + донор

«Выбери дату»
📅 ...
[◀ Отмена]
```
Picks date → main card.

### 5.2. Doctor 2nd sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама + донор

🥼🥼 2 июн. через 18 дн.

[🟢 Подходит]   [❌ Не подходит]
[◀ Назад]
```
Text buttons (RU / UZ): `🟢 Подходит` / `🟢 Mos keladi` · `❌ Не подходит` / `❌ Mos emas` · `◀ Назад` / `◀ Orqaga`.

All buttons blue. 3 buttons (2+1 layout). There is no «перенести» on the donor sub-card. (Note: the reject button is `❌`, while the closed line on the card shows `🔴 🥼🥼` — see §5.4.)

### 5.3. Doctor 2nd actions

**`[🟢 Подходит]` / `[🟢 Mos keladi]`** — calendar only.
Pick verdict date → main card. Program → `🎯 Сурмама + донор`.

**`[❌ Не подходит]` / `[❌ Mos emas]`** — compound 2-stage.
LLM text (reason) → calendar → main card. Program downgrades to `🎯 Сурмама`.

**Important:** a 🥼🥼 rejection does NOT trigger a global stop. The candidate continues normally as a surrogate. All buttons stay in their normal colours.

**Why the 2nd doctor is donor-only and age-gated, and why its rejection is harmless:** the 2nd doctor decides one thing only — whether she can also be an egg donor, which is possible only up to a certain age. A "no" there means she simply stays an ordinary surrogate; nothing about her surrogate path changes. That is the opposite of a 1st-doctor rejection (§3.5), which ends everything — so the 2nd verdict never stops the pipeline.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 5.4. Doctor 2nd track lines

| State | RU | UZ |
|---|---|---|
| Future | `🟡 🥼🥼 2 июн. через 18 дн.` | `🟡 🥼🥼 2 iyn. 18 k. keyin` |
| Overdue | `🟠 🥼🥼 2 июн. ⚠️ 3 дн. назад` | `🟠 🥼🥼 2 iyn. ⚠️ 3 k. oldin` |
| Approved | `🟢 🥼🥼 2 июн.` | `🟢 🥼🥼 2 iyn.` |
| Rejected | `🔴 🥼🥼 2 июн.` + accordion | `🔴 🥼🥼 2 iyn.` + accordion |

### 5.5. Program dynamics

| 🥼🥼 outcome | Program becomes | Regardless of previous |
|---|---|---|
| 🟢 Approved | `🎯 Сурмама + донор` | Even if was `Сурмама` or not set |
| 🔴 Rejected | `🎯 Сурмама` | Even if was `Сурмама + донор` |

The 2nd doctor verdict OVERWRITES the program type. If program was not yet chosen (NULL) → becomes `Сурмама + донор` or `Сурмама` based on the verdict.

---

## 6. All 4 stages are independent

- Trainee can activate any stage in any order
- 🧪 without 🥼 → valid
- 🥼 without 🧪 → valid
- 🤒 ONLY through 🥼 (doctor prescribes)
- 🥼🥼 at any time → valid
- All 4 can be active simultaneously
- Closing one stage does NOT reset others

---

---

## 8. Navigation summary

| From | `[◀ Назад]` goes to |
|---|---|
| Any sub-card (🧪/🥼/🤒/🥼🥼) | Submenu 🧪🥼🤒 |
| Submenu 🧪🥼🤒 | Main card |
| Any flow `[◀ Отмена]` | Source sub-card |
| Entry calendar `[◀ Отмена]` for 🧪 | Program choice screen |
| Entry calendar `[◀ Отмена]` for 🥼 / 🥼🥼 | Submenu 🧪🥼🤒 (no sub-card exists for an empty stage yet) |
| LLM failure | Source sub-card + error banner |

---

## Все строки (RU / UZ)

Complete bilingual reference — every on-screen string Track B can show, verbatim from the rendering code. Emoji-only buttons and sample data (names, cities, dates) carry no pair. The date-format card lines are already paired in §2.4 / §3.4 / §4.4 / §5.4; only the building blocks (months, relative suffixes) are listed here.

### Submenu 🧪🥼🤒 buttons

| RU | UZ |
|---|---|
| `🧪 Анализы` | `🧪 Tahlillar` |
| `🥼 1-й врач` | `🥼 1-shifokor` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🥼🥼 2-й врач` | `🥼🥼 2-shifokor` |
| `◀ Назад` | `◀ Orqaga` |

### Program-choice screen

| RU | UZ |
|---|---|
| `«Выбери программу»` | `«Dasturni tanlang»` |
| `👶 Сурмама` | `👶 Surrogat ona` |
| `🥚 Сурмама + донор` | `🥚 Surrogat ona + donor` |
| `❓ Другое` | `❓ Boshqa` |
| `◀ Назад` | `◀ Orqaga` |

### 🧪 Analyses sub-card buttons (active)

| RU | UZ |
|---|---|
| `🟢 Сдала` | `🟢 Topshirdi` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `❌ Не пришла` | `❌ Kelmadi` |
| `◀ Назад` | `◀ Orqaga` |

### 🧪 Analyses result sub-card (submitted, awaiting verdict)

| RU | UZ |
|---|---|
| `🟢 Готова` | `🟢 Tayyor` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🔴 Не подходит` | `🔴 Mos emas` |
| `📅 Перенести` | `📅 Ko'chirish` |
| `◀ Назад` | `◀ Orqaga` |

### 🥼 Doctor 1st sub-card buttons (active — no «📅 Перенести»)

| RU | UZ |
|---|---|
| `🟢 Подходит` | `🟢 Mos keladi` |
| `🤒 Лечение` | `🤒 Davolash` |
| `🔴 Не подходит` | `🔴 Mos emas` |
| `◀ Назад` | `◀ Orqaga` |

`«⚠️ Дополни текущее лечение»` / `«⚠️ Joriy davolashni to'ldiring»` — shown when 🤒 Лечение merges into an already-active treatment.

### 🤒 Treatment sub-card buttons (active)

| RU | UZ |
|---|---|
| `🟢 Готова` | `🟢 Tayyor` |
| `✏️ Изменить` | `✏️ O'zgartirish` |
| `❌ Не лечится` | `❌ Davolanmayapti` |
| `◀ Назад` | `◀ Orqaga` |

### 🥼🥼 Doctor 2nd / donor sub-card buttons (active — no «📅 Перенести»; reject is `❌`, not 🔴)

| RU | UZ |
|---|---|
| `🟢 Подходит` | `🟢 Mos keladi` |
| `❌ Не подходит` | `❌ Mos emas` |
| `◀ Назад` | `◀ Orqaga` |

### Confirm / flow buttons (text-input + calendar steps)

| RU | UZ |
|---|---|
| `✅ Сохранить` | `✅ Saqlash` |
| `✏️ Исправить` | `✏️ To'g'irlash` |
| `◀ Отмена` | `◀ Bekor qilish` |

### Popups

| RU | UZ |
|---|---|
| `⚠️ Лечение назначает только врач` | `⚠️ Davolashni faqat shifokor belgilaydi` |
| `⚠️ Девушка старше 31, не может быть донором` | `⚠️ Qiz 31 yoshdan katta, donor bo'la olmaydi` |
| `⚠️ Заполни анкету полностью` | `⚠️ Anketani to'liq to'ldir` |
| `⚠️ Заполните: <список>` | `⚠️ To'ldiring: <ro'yxat>` |
| `⚠️ Врач отказал — действия заблокированы` | `⚠️ Shifokor rad etdi — harakatlar bloklangan` |
| `⚠️ Нельзя вернуть — врач запретил, только в архив` | `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga` |

Anketa-gate field labels (substituted into `⚠️ Заполните: …`): `телефон`/`telefon` · `имя`/`ism` · `возраст`/`yosh` · `область`/`viloyat` · `рост`/`bo'y` · `вес`/`vazn` · `кесарево`/`kesarevo` · `дети`/`bolalar`.

### Prompts — 🧪 Analyses

| RU | UZ |
|---|---|
| `🧪 Назначить анализы\nВ какой день она придёт?` | `🧪 Tahlillarni tayinlash\nQaysi kunda keladi?` |
| `🧪 Пересдача анализов\nВ какой день она придёт?` | `🧪 Tahlillarni qayta topshirish\nQaysi kunda keladi?` |
| `🧪 Перенести анализы\nВ какой новый день она придёт?` | `🧪 Tahlillarni ko'chirish\nYangi kunda qachon keladi?` |
| `🧪 Сдала анализы\nКогда ждём результат?` | `🧪 Tahlillar topshirdi\nNatijani qachon kutamiz?` |
| `❌ Не пришла на анализы\n\nНапиши причину` | `❌ Tahlilga kelmadi\n\nSababini yozing` |
| `❌ Не пришла на анализы\n\nНапиши своими словами как правильно` | `❌ Tahlilga kelmadi\n\nO'z so'zlaringiz bilan to'g'ri yozing` |

### Prompts — 🤒 Treatment (start / prolong / cancel)

| RU | UZ |
|---|---|
| `🤒 Лечение\n\nЧто лечим? Напиши что сказал врач` | `🤒 Davolash\n\nNimani davolaymiz? Shifokor aytganini yozing` |
| `🤒 Лечение\n\nНапиши своими словами как правильно` | `🤒 Davolash\n\nO'z so'zlaringiz bilan to'g'ri yozing` |
| `🤒 Продлить лечение\n\nСейчас: "…"\n\nЧто добавляем?` | `🤒 Davolanishni uzaytirish\n\nHozir: "…"\n\nNima qo'shamiz?` |
| `🤒 Продлить лечение\n\nНапиши своими словами как правильно` | `🤒 Davolanishni uzaytirish\n\nO'z so'zlaringiz bilan to'g'ri yozing` |
| `❌ Не лечилась\n\nНапиши причину` | `❌ Davolanmagan\n\nSababini yozing` |
| `❌ Не лечилась\n\nНапиши своими словами как правильно` | `❌ Davolanmagan\n\nO'z so'zlaringiz bilan to'g'ri yozing` |

### Prompts — 🥼 Doctor verdict (rejected) + 🥼🥼 donor

| RU | UZ |
|---|---|
| `🔴 Не подходит\n\nЧто сказал врач? Напиши причину` | `🔴 Mos emas\n\nShifokor nima dedi? Sababini yozing` |
| `🔴 Не подходит\n\nНапиши своими словами как правильно` | `🔴 Mos emas\n\nO'z so'zlaringiz bilan to'g'ri yozing` |
| `Выбери дату ответа 2-го врача:` | `2-shifokor javob beradigan sanani tanlang:` |

### Calendar-step titles (compound flows, with text preview)

| RU | UZ |
|---|---|
| `🧪 Перенести анализы: «…»\nНовая дата:` | `🧪 Tahlillarni ko'chirish: «…»\nYangi sana:` |
| `🧪 Перенести результат: «…»\nНовая дата:` | `🧪 Natijani ko'chirish: «…»\nYangi sana:` |
| `🤒 Лечение: "…"\n\nДо какой даты лечится?` | `🤒 Davolash: "…"\n\nQaysi kungacha davolanadi?` |
| `🤒 Перенести лечение: «…»\nНовая дата:` | `🤒 Davolanishni ko'chirish: «…»\nYangi sana:` |
| `🤒 Продлить лечение\nДополнение: "…"\n\nДо какой новой даты?` | `🤒 Davolanishni uzaytirish\nQo'shimcha: "…"\n\nYangi qaysi kungacha?` |

### Confirm-screen body (LLM "так правильно?")

| RU | UZ |
|---|---|
| `Ты написала: …\nИсправил: …\n\nТак правильно?` | `Yozdingiz: …\nTo'g'irladim: …\n\nShunday to'g'rimi?` |
| `Твой текст: "…"\n\n⚠️ Не получилось обработать автоматически — проверь и подтверди.` | `Matningiz: "…"\n\n⚠️ Avtomatik qayta ishlab bo'lmadi — tekshiring va tasdiqlang.` |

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
| `... (полная история в [📜 История])` | `... (to'liq tarix [📜 Tarix] da)` |

### Card-line date formats (building blocks)

The full per-state card lines are tabled in §2.4 / §3.4 / §4.4 / §5.4. Their date pieces come from these maps:

| Piece | RU | UZ |
|---|---|---|
| In N days | `через N дн.` | `N k. keyin` |
| N days overdue | `⚠️ N дн. назад` | `⚠️ N k. oldin` |
| Today | `сегодня` | `bugun` |

Short month names (`{day} {month}`): `янв./фев./мар./апр./мая/июн./июл./авг./сен./окт./ноя./дек.` (RU) ↔ `yan./fev./mar./apr./may/iyn./iyl./avg./sen./okt./noy./dek.` (UZ). Full month names (status headers): `января … декабря` (RU) ↔ `yanvar … dekabr` (UZ).
