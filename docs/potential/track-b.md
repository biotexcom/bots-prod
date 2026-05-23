# Track B — 🧪 Analyses + 🥼 Doctor 1st + 🤒 Treatment + 🥼🥼 Doctor 2nd

> **Audience.** The reader is a manager (trainee) who works in a Telegram bot. She presses buttons, sees cards, popups and lists. She does NOT know about code, databases, Redis or FSM. When the AI bot answers questions based on this document:
> - Explain through what trainee SEES: buttons, screens, icons, texts.
> - Technical details in this file are for answer accuracy — trainee should never see them.
> - **Answer language = question language.** The manager may write in Russian, Uzbek, Kazakh, Ukrainian or any other language. The AI bot responds in the same language as the question.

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

Full header + ALL track lines. Only stage buttons + `[◀ Назад]`.

**Submenu button colors:**
- 🧪, 🥼, 🥼🥼: ACTIVE → green, not active → blue
- 🤒 Treatment: ACTIVE → green, **not active → red (danger)** — visual warning that treatment can only be started by doctor

Only 🤒 can be red in the submenu. Other three are always blue or green.

### 1.1. Anketa gate (8 required fields)

Before opening the submenu, the bot checks 8 fields: name, age, city, phone, height, weight, cesarean count, children count. Blood type NOT required.

Missing fields → popup: `⚠️ Заполните: <list>` / `⚠️ To'ldiring: <list>`. Button `[🧪🥼🤒]` on main card styled `danger` (red) when anketa incomplete.

### 1.2. Program choice (age ≤ 31)

When entering 🧪 from EMPTY/CLOSED AND age ≤ 31:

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
`[❓ Другое]` — keeps current program unchanged, goes straight to analyses calendar as retake (`is_retake=True`). Use when trainee wants retake without changing program.

Age > 31 → auto `surrogate`, no choice screen.

Program is written to DB only when the calendar date is saved (not on program choice click). Cancel → DB unchanged.

---

## 2. 🧪 Analyses — appointment and submission

### 2.1. Dispatch

| State | What happens |
|---|---|
| EMPTY | Program choice (if needed) → calendar (appointment date) |
| ACTIVE | Sub-card with action buttons |
| CLOSED_SUCCESS | Calendar → retake (`is_retake=True`) |
| CLOSED_NEGATIVE | Calendar → retake (`is_retake=True`) |

### 2.2. Analyses sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🧪 25 мая через 10 дн.

[🟢 Пришла]     [📅 Перенести]
[◀ Назад]       [❌ Не пришла]
```

With accordion (after reschedule): `<blockquote expandable>перенесли из-за болезни</blockquote>`
Overdue: `🧪 10 мая ⚠️ 5 дн. назад`

All buttons blue. No status circles on sub-card.

### 2.3. Analyses actions

**`[🟢 Пришла]` / `[🟢 Keldi]`** — calendar only.
Pick actual submission date → event `analysis_submitted` → main card. Analyses close as `🟢 🧪 25 мая`.

**What to do next:** trainee goes to submenu → presses `[🥼 1-й врач]` → schedules doctor appointment. No auto-transition — trainee decides when.

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage.
LLM text → calendar (new date) → event `action_extended` → main card.

**`[❌ Не пришла]` / `[❌ Kelmadi]`** — compound 2-stage.
LLM text (reason) → calendar (cancel date) → event `action_cancelled(reason_code=no_show)` → main card.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 2.4. Analyses track lines on main card

| State | Format |
|---|---|
| Future | `🟡 🧪 25 мая через 10 дн.` |
| Today | `🟡 🧪 сегодня` |
| Overdue | `🟠 🧪 10 мая ⚠️ 5 дн. назад` |
| Submitted | `🟢 🧪 25 мая` |
| No-show | `❌ 🧪 25 мая` + accordion |

### 2.5. Retake

After CLOSED (submitted or no-show) → pressing 🧪 opens calendar for a new cycle with `is_retake=True`. New cycle does NOT reset other stages (🥼, 🤒, 🥼🥼).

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
| CLOSED_SUCCESS | Calendar → new appointment |
| CLOSED_NEGATIVE | Calendar → new appointment |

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
Shows closed analyses line (if exists). Picks date → event `action_scheduled(kind=doctor_1st)` → main card.

### 3.2. Doctor 1st sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🥼 28 мая через 13 дн.

[🟢 Подходит]   [🤒 Лечение]
[📅 Перенести]  [🔴 Не подходит]
[◀ Назад]
```

5 buttons (2+2+1 layout). All blue. Overdue: `🥼 28 мая ⚠️ 3 дн. назад`

### 3.3. Doctor 1st actions — three outcomes

**`[🟢 Подходит]` / `[🟢 Mos keladi]`** — calendar only.
Pick verdict date → event `analysis_result(verdict=ok)` → main card. Doctor stage closes as success.

**`[🤒 Лечение]` / `[🤒 Davolanish]`** — compound 2-stage (THE ONLY auto-transition in the project).
LLM text (what doctor prescribed) → calendar (treatment end date) → **two events in one transaction:**
1. `analysis_result(verdict=treatment_needed)` → 🥼 closes ✅
2. `action_scheduled(kind=treatment)` → 🤒 opens as ACTIVE

Main card after: `🟢 🥼 28 мая` + `🟡 🤒 10 июн. через 13 дн.` + accordion.

If 🤒 already ACTIVE when trainee presses `[🤒 Лечение]` from 🥼 → text is MERGED (existing + new combined by LLM into one description).

**`[🔴 Не подходит]` / `[🔴 Mos kelmaydi]`** — compound 2-stage → **GLOBAL STOP.**
LLM text (reason) → calendar (rejection date) → two events atomically:
1. `analysis_result(verdict=rejected)`
2. `contact_rejected`

**GLOBAL STOP** closes ALL active tracks (period, coke, treatment, other, DIF, flight) in one transaction. Card enters REJECTED mode: all buttons red except `[🗑 В архив]` (blue).

**`[📅 Перенести]`** — compound 2-stage.
LLM text → calendar → event `action_extended` → main card.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 3.4. Doctor 1st track lines

| State | Format |
|---|---|
| Future | `🟡 🥼 28 мая через 13 дн.` |
| Overdue | `🟠 🥼 28 мая ⚠️ 3 дн. назад` |
| Verdict ok | `🟢 🥼 28 мая` |
| Rejected | `🔴 🥼 28 мая` + accordion |

### 3.5. Global stop — key rules

- Triggered ONLY by 🥼 1st doctor rejection. 🥼🥼 rejection does NOT trigger global stop.
- Closes: period(WAITING), coke(ACTIVE), treatment(ACTIVE), other(ACTIVE), DIF(rescheduled), flight(rescheduled).
- Card mode → REJECTED. All buttons red except archive (blue).
- `[↩️ В обзвон]` blocked with popup: `⚠️ Нельзя вернуть — врач запретил, только в архив`.

---

## 4. 🤒 Treatment — doctor-prescribed course

### 4.1. Dispatch

| State | What happens |
|---|---|
| EMPTY / CLOSED | Popup: `⚠️ Лечение назначает только врач` / `⚠️ Davolanishni faqat shifokor belgilaydi` |
| ACTIVE | Sub-card with action buttons |

**Treatment can ONLY be started by the doctor** (via `[🤒 Лечение]` on the 🥼 sub-card). Pressing `[🤒 Лечение]` directly from submenu shows popup — blocked.

### 4.2. Treatment sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

🤒 10 июн. через 13 дн.
<blockquote expandable>доксициклин 14 дней</blockquote>

[🟢 Готова]     [✏️ Изменить]
[◀ Назад]       [❌ Не лечится]
```

Treatment ALWAYS has accordion (doctor prescribed text). Overdue: `🤒 10 июн. ⚠️ 5 дн. назад`

### 4.3. Treatment actions

**`[🟢 Готова]` / `[🟢 Tayyor]`** — calendar only.
Pick completion date → event `action_completed(reason_code=treatment_completed)` → main card.
After completion, if retake needed → trainee presses 🧪 manually (no auto-transition).

**`[✏️ Изменить]` / `[✏️ O'zgartirish]`** — compound 2-stage.
LLM text (new description) → calendar (new end date) → event `action_extended` → main card.
⛔ Destructive: new text REPLACES old (not appends). Prompt: `«⛔ Лечение будет перезаписано»`.

**`[❌ Не лечится]` / `[❌ Davolanmayapti]`** — compound 2-stage.
LLM text (reason) → calendar → event `action_cancelled(reason_code=not_treated)` → main card.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 4.4. Treatment track lines

| State | Format |
|---|---|
| Future | `🟡 🤒 10 июн. через 13 дн.` + accordion |
| Today | `🟡 🤒 сегодня` + accordion |
| Overdue | `🟠 🤒 10 июн. ⚠️ 5 дн. назад` + accordion |
| Completed | `🟢 🤒 10 июн.` + accordion |
| Not treated | `❌ 🤒 10 июн.` + accordion |

---

## 5. 🥼🥼 Doctor 2nd — donor verdict

Only relevant for `Сурмама + донор` program. Determines if contact qualifies as surrogate AND donor.

### 5.1. Dispatch

| State | What happens |
|---|---|
| EMPTY | Calendar (appointment date) |
| ACTIVE | Sub-card: 3 action buttons |
| CLOSED_SUCCESS | Calendar → new appointment |
| CLOSED_NEGATIVE | Calendar → new appointment |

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
Picks date → event `action_scheduled(kind=donor_2nd)` → main card.

### 5.2. Doctor 2nd sub-card (ACTIVE)

```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама + донор

🥼🥼 2 июн. через 18 дн.

[🟢 Подходит]   [🔴 Не подходит]
[◀ Назад]       [📅 Перенести]
```

All buttons blue. 2×2 layout.

### 5.3. Doctor 2nd actions

**`[🟢 Подходит]` / `[🟢 Mos keladi]`** — calendar only.
Pick verdict date → event `analysis_donor_result(verdict=ok)` → main card. Program → `🎯 Сурмама + донор`.

**`[🔴 Не подходит]` / `[🔴 Mos kelmaydi]`** — compound 2-stage.
LLM text (reason) → calendar → event `analysis_donor_result(verdict=rejected)` → main card. Program downgrades to `🎯 Сурмама`.

**Important:** 🥼🥼 rejection does NOT trigger global stop. Contact continues normally as surrogate. All buttons stay in normal colors.

**`[📅 Перенести]`** — compound 2-stage.
LLM text → calendar → event `action_extended` → main card.

**`[◀ Назад]`** → submenu 🧪🥼🤒.

### 5.4. Doctor 2nd track lines

| State | Format |
|---|---|
| Future | `🟡 🥼🥼 2 июн. через 18 дн.` |
| Overdue | `🟠 🥼🥼 2 июн. ⚠️ 3 дн. назад` |
| Approved | `🟢 🥼🥼 2 июн.` |
| Rejected | `🔴 🥼🥼 2 июн.` + accordion |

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

## 7. Events summary

| Action | Event | Key payload |
|---|---|---|
| Schedule analyses | `action_scheduled` | `kind=analysis, appointment_date, is_retake` |
| Analyses submitted | `analysis_submitted` | `submitted_at` |
| Reschedule analyses | `action_extended` | `new_appointment_date, short_ru/uz, full_ru/uz` |
| No-show | `action_cancelled` | `reason_code=no_show, short_ru/uz, full_ru/uz` |
| Doctor 1st scheduled | `action_scheduled` | `kind=doctor_1st, appointment_date` |
| Verdict ok | `analysis_result` | `verdict=ok` |
| Verdict treatment | `analysis_result` + `action_scheduled` | `verdict=treatment_needed` + `kind=treatment, end_date, short_ru/uz, full_ru/uz` |
| Verdict rejected | `analysis_result` + `contact_rejected` | `verdict=rejected, short_ru/uz, full_ru/uz` → GLOBAL STOP |
| Treatment completed | `action_completed` | `reason_code=treatment_completed, completion_date` |
| Treatment changed | `action_extended` | `new_end_date, short_ru/uz, full_ru/uz` |
| Not treated | `action_cancelled` | `reason_code=not_treated, short_ru/uz, full_ru/uz` |
| Doctor 2nd scheduled | `action_scheduled` | `kind=donor_2nd, appointment_date` |
| Donor approved | `analysis_donor_result` | `verdict=ok, donor_expected_at` |
| Donor rejected | `analysis_donor_result` | `verdict=rejected, short_ru/uz, full_ru/uz` |

---

## 8. Navigation summary

| From | `[◀ Назад]` goes to |
|---|---|
| Any sub-card (🧪/🥼/🤒/🥼🥼) | Submenu 🧪🥼🤒 |
| Submenu 🧪🥼🤒 | Main card |
| Any flow `[◀ Отмена]` | Source sub-card |
| Entry calendar `[◀ Отмена]` for 🧪 | Program choice screen |
| LLM failure | Source sub-card + error banner |
