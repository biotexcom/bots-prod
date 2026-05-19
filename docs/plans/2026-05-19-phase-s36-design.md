# Phase S36 — Track B full split into 4 independent entities (design)

## Goal
Split Track B into 4 fully independent entities — like Period (🌙) and Coke (💊) after S35.
Each entity gets its own model, compute function, and render function.
Treatment (🤒) always shows `<blockquote expandable>` with description.

## Scope — full split (models + compute + render)

**4 new models** (replace monolithic `AnalysisTrackState`):
- `AnalysesState` — appointment_date, extension_count, is_retake, submitted_at, result_date, etc.
- `TreatmentState` — treatment_end_date, description_ru/uz, short_ru/uz, full_ru/uz, extension_count, etc.
- `Doctor1stState` — **scheduled_date** (NEW: own calendar), closed_at, verdict, closed_reason_ru/uz, full_ru/uz, etc.
- `Doctor2ndState` — **scheduled_date** (NEW: own calendar), donor_verdict_at, closed_at, verdict, donor_short/full_ru/uz, etc.

**4 compute functions** (replace monolithic `compute_track_b`):
- `compute_analyses(events, now)` → `AnalysesState`
- `compute_treatment(events, now)` → `TreatmentState`
- `compute_doctor_1st(events, now)` → `Doctor1stState`
- `compute_doctor_2nd(events, now, program_type)` → `Doctor2ndState`

**4 render functions** (replace monolithic `build_track_b_lines`):
- `build_analyses_lines(state, today)` → `list[TrackLine]`
- `build_treatment_lines(state, today)` → `list[TrackLine]`
- `build_doctor_1st_lines(state, today)` → `list[TrackLine]`
- `build_doctor_2nd_lines(state, today)` → `list[TrackLine]`

**CardData** — `track_b: AnalysisTrackState` → 4 fields: `analyses`, `treatment`, `doctor_1st`, `doctor_2nd`.

**Visual fixes (side effect of split):**
- Treatment (🤒) accordion persists in ALL states including CLOSED_SUCCESS. Currently CLOSED_SUCCESS has no accordion.
- Treatment line visible in doctor_2nd closed_success path (currently missing when substage=doctor_2nd).

**Remove max-2 active actions limit:**
- `main_card.py:205` — delete `if active_count >= 2: return "danger"`. Unlimited active actions allowed.
- `card.py:87` — delete `if not _is_action_active(card, action) and count_active_actions(card) >= 2: return popup_max_two_actions()`. No popup for active limit.
- `count_active_actions` function can stay (used by OTHER logic) but no longer gates non-OTHER buttons.
- **Keep OTHER (🔖) mutual exclusion rule:** if 🔖 Другое ACTIVE → all other buttons RED with popup. If any other action ACTIVE → 🔖 RED with popup. This is unchanged.

**No changes:**
- Program logic (`compute_effective_program`, donor gating) — unchanged.
- Submenu keyboard layout — unchanged.
- Extensions: 🧪 and 🤒 have reschedule flows, 🥼 and 🥼🥼 do not.

**Exception — Treatment (🤒) depends on Doctor 1st (🥼):**
- 🧪, 🥼, 🥼🥼 are fully independent. 🤒 is NOT — only doctor can activate it.
- Before doctor prescribes treatment → 🤒 button **RED (danger)** with popup: "Менеджер не может сам назначить лечение".
- Doctor verdict=`treatment_needed` → treatment becomes ACTIVE automatically (the only automatic transition).
- Treatment finished/cancelled → button goes back to **RED** with popup. Trainee cannot self-start new treatment.
- Treatment ✏️ Изменить (from treatment sub-card) → plain **OVERWRITE**. Manager writes full new description, old replaced.
- Treatment 🤒 Лечение (from doctor sub-card, when treatment already ACTIVE) → **LLM MERGE** via `---EXISTING---` + `---NEW---`. LLM combines old + new into one description.
- Treatment CLOSED_SUCCESS → expandable shows treatment description (preserved).
- Treatment CLOSED_NEGATIVE → expandable shows cancel reason (overwrites treatment description).


---

## Program choice screen — ALWAYS shown on 🧪 click

Current: program choice shown only when `contact.program_type is None`.
After S36: shown EVERY time 🧪 is clicked. 4 buttons, 2 rows, all BLUE.

### Variant 1 — program_type = NULL (new girl, first time)

```
👩 Дурдона Хасанова
23 лет  📍 Наманганская

«<b>Выбери программу</b>»

┌──────────────┬──────────────────┐
│ 👶 Сурмама    │ 🥚 Сурмама + донор│
├──────────────┼──────────────────┤
│ ◀ Назад      │ ❓ Другое         │
└──────────────┴──────────────────┘
```
No 🎯 line — program not set yet. ❓ Другое → stays NULL, goes to date picker.

### Variant 2 — program_type = "surrogate"

```
👩 Дурдона Хасанова
23 лет  📍 Наманганская

🎯 Сурмама

«<b>Выбери программу</b>»

┌──────────────┬──────────────────┐
│ 👶 Сурмама    │ 🥚 Сурмама + донор│
├──────────────┼──────────────────┤
│ ◀ Назад      │ ❓ Другое         │
└──────────────┴──────────────────┘
```
🎯 Сурмама visible. ❓ Другое → stays "surrogate".

### Variant 3 — program_type = "surrogate_donor"

```
👩 Дурдона Хасанова
23 лет  📍 Наманганская

🎯 Сурмама + донор

«<b>Выбери программу</b>»

┌──────────────┬──────────────────┐
│ 👶 Сурмама    │ 🥚 Сурмама + донор│
├──────────────┼──────────────────┤
│ ◀ Назад      │ ❓ Другое         │
└──────────────┴──────────────────┘
```
🎯 Сурмама + донор visible. ❓ Другое → stays "surrogate_donor".

### Button behavior

- 👶 Сурмама → set `program_type = "surrogate"` → go to date picker
- 🥚 Сурмама + донор → set `program_type = "surrogate_donor"` → go to date picker
- ❓ Другое → program_type unchanged (keep current) → go to date picker
- ◀ Назад → back to submenu

Re-selection: if girl was `surrogate_donor` and selects `Сурмама` → program_type overwritten to `surrogate`. And vice versa.

## Fix: FLOWN must render as 🟢 ✈️ on card

**Problem:** `compute_dif` (dif.py:6) explicitly skips `FLOWN` — it's treated as finalization only (`compute_finality`). If a girl flew successfully and then returned from обзвон, her card shows no ✈️ line at all.

**Fix:** Add `FLOWN` handling to `compute_dif`:
- File: `potential/services/track_state/dif.py` — add `EventType.FLOWN` to the fold. Set `flight_phase = "flown"`, `flight_date = ev.created_at.date()`.
- File: `potential/models/track_state.py` — add `"flown"` to `FlightPhase` Literal.
- File: `potential/features/potential_pipeline/render/track_d_line.py` — add `"flown"` case to `build_flight_line`:
  ```
  if state.flight_phase == "flown":
      return TrackLine(
          sort_date=state.flight_date,
          text=f"🟢 ✈️ {format_day_month_short(state.flight_date, today=today)}",
      )
  ```

**Result:** after return from обзвон, card shows:
```
🟢 🧪 15 мая
🟢 🥼 20 мая
🟢 💉 10 июн
🟢 ✈️ 25 июн
```

## Button color rule — GLOBAL for ALL sub-cards

ALL sub-card buttons (🟢 Сдала, 📅 Перенести, ❌ Не пришла, 🟢 Подходит, 🤒 Лечение, ❌ Не подходит, 🟢 Готова, ✏️ Изменить, ❌ Не лечится, ◀ Назад, ◀ Отмена) are ALWAYS **BLUE (primary)**. No green, no red on sub-card buttons. Color only on submenu buttons and main card buttons.

## Submenu button colors and popups

Initial state (all EMPTY):
```
┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │  ← both BLUE (primary)
├──────────────┼──────────────┤
│ 🤒 Лечение   │ 🥼🥼 2-й врач│  ← 🤒 RED (danger), 🥼🥼 BLUE
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
- 🧪 — BLUE. Always clickable.
- 🥼 — BLUE. Always clickable.
- 🤒 — **RED (danger)** when not active. Popup: `_t(ru="Лечение назначает только врач", uz="Davolashni faqat shifor belgilaydi")`. Becomes GREEN only when doctor prescribes treatment (verdict=`treatment_needed`). Returns to RED after treatment finished/cancelled.
- 🥼🥼 — BLUE. Always clickable.

Button style logic (replaces current `_stage_btn_style`):
| Stage | EMPTY | ACTIVE | CLOSED_SUCCESS | CLOSED_NEGATIVE |
|---|---|---|---|---|
| 🧪 | primary | success | primary | primary |
| 🤒 | **danger** | success | **danger** | **danger** |
| 🥼 | primary | success | primary | primary |
| 🥼🥼 | primary | success | primary | primary |

## What changes on the card — visual scope
Only Track B lines change. Everything else untouched (header, program line, Track A/C/D, buttons).
Fixed render order: 🧪 → 🤒 → 🥼 → 🥼🥼. Treatment line only appears if treatment was scheduled.

## Treatment accordion rule
🤒 — accordion in ALL states (ACTIVE, CLOSED_SUCCESS, CLOSED_NEGATIVE) when description exists.
🧪 — accordion on reschedule (ACTIVE with extension) and on cancel (CLOSED_NEGATIVE). Overwritten each time (latest reason only).
🥼 — accordion ONLY on rejection (CLOSED_NEGATIVE, 🔴 with `full_ru`/`full_uz`).
🥼🥼 — accordion ONLY on rejection (CLOSED_NEGATIVE, 🔴 with `donor_full_ru`/`donor_full_uz`).

### Doctor line visibility rule

🥼 line **hides** ONLY when ALL THREE conditions are true:
1. `doctor_1st_kind == CLOSED_SUCCESS` (doctor gave a verdict)
2. `treatment_kind == ACTIVE` (treatment is still running)
3. Doctor verdict was 🤒 Лечение (not 🟢 Подходит)

In ALL other cases, 🥼 line renders normally. Key: if doctor said 🟢 Подходит while treatment is ACTIVE, 🥼 is VISIBLE (both show).

| treatment_kind | doctor verdict | 🥼 visible? | 🤒 visible? |
|---|---|---|---|
| EMPTY | 🟢 Подходит | ✅ `🟢 🥼` | ❌ |
| EMPTY | ❌ Не подходит | ✅ `🔴 🥼` | ❌ |
| ACTIVE | 🟢 Подходит | ✅ `🟢 🥼` | ✅ `🟡 🤒` (both visible — doctor approved but treatment still running) |
| ACTIVE | 🤒 Лечение (edit) | ❌ hidden | ✅ `🟡 🤒` (doctor inside treatment) |
| ACTIVE | ❌ Не подходит | ✅ `🔴 🥼` | ✅ `🟢 🤒` (treatment auto-closed) |
| CLOSED_SUCCESS | 🟢 Подходит | ✅ `🟢 🥼` | ✅ `🟢 🤒` (both done) |
| CLOSED_NEGATIVE | 🟢 Подходит | ✅ `🟢 🥼` | ✅ `❌ 🤒` (both visible) |

**Rule:** `build_doctor_1st_lines` returns empty ONLY when `doctor_1st_kind == CLOSED_SUCCESS AND treatment_kind == ACTIVE AND doctor verdict was 🤒 Лечение`. In all other cases, 🥼 renders normally.

### 🟢 Подходит — three card states depending on treatment

**Case A — 🟢 Подходит, treatment EMPTY (no treatment)**
```
🟢 🧪 25 мая
🟢 🥼 10 июн
```
🥼 visible. No 🤒 line. 🧪🥼🤒 BLUE.

**Case B — 🟢 Подходит, treatment ACTIVE (still running)**
```
🟢 🧪 12 июн
🟡 🤒 24 июн через 6 дн.
▼ Антибиотики 2 недели от инфекции
🟢 🥼 18 июн
```
Both visible. Doctor approved but treatment still running. Order: 🤒 before 🥼. 🧪🥼🤒 GREEN.

**Case C — 🟢 Подходит, treatment CLOSED_SUCCESS (finished)**
```
🟢 🧪 12 июн
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июл
```
Both visible. Both done. Treatment expandable persists. 🧪🥼🤒 BLUE.

## ⚠️ GLOBAL STOP — doctor ❌ Не подходит closes EVERYTHING ⚠️

When doctor_1st verdict = ❌ Не подходит, ALL active tracks are force-closed in ONE transaction:
- 🌙 Period WAITING → CANCELLED (force-closed)
- 💊 Coke ACTIVE → STOPPED (force-closed)
- 🤒 Treatment ACTIVE → CLOSED_SUCCESS (force-closed)
- 💉 DIF rescheduled → closed
- ✈️ Flight rescheduled → closed
- 🔖 Other ACTIVE → closed

This is NOT optional. Doctor rejection means the girl cannot continue in the program. Every running action stops immediately. Events written for each closed track (audit trail).

After global stop: all track lines show closed state (🟢 or ❌). No active tracks remain. Card is in "rejected" mode:

**FULL BLOCK — nothing works except archive/edit/back:**
- 🌙💊, 🧪🥼🤒, 🔖 Другое, 💉 ДИФ, ✈️ Вылет, ↩️ В обзвон — ALL **RED + popup** `"⚠️ Врач отказал — действия заблокированы"`. Clicking any of these shows popup and does NOTHING.
- 🗑 В архив — **BLUE**, works. Manager can archive.
- ✏️ Изменить — **BLUE**, works. Manager can edit contact info.
- ◀ К списку — **BLUE**, works. Manager can go back to list.

Manager's only meaningful choices: archive (🗑) or go back to list (◀).

**Code change:** current `_is_doctor_rejected` checks `track_b.kind == CLOSED_NEGATIVE and track_b.substage == "doctor_1st"`. After S36 split, replace with `doctor_1st.kind == TrackBStageKind.CLOSED_NEGATIVE`. No `substage` in the new model.

### LLM prompt change — MERGE MODE for treatment editing

Add rule 9 to `_SYSTEM_PROMPT_FULL` in `potential/services/llm_normalizer.py`:

```
  9. MERGE MODE — when the user message contains TWO sections separated
     by "---EXISTING---" and "---NEW---", you are merging an existing
     treatment description with a new doctor's addition. Combine both
     into ONE coherent description:
     - Keep ALL medical details from BOTH texts
     - If the new text adds a drug/procedure, append it to the existing list
     - If the new text changes a dosage/duration, use the new value
     - "short_*" reflects the COMBINED treatment (not just the new part)
     - "full_*" is ONE merged description, not two separate blocks
```

Handler sends: `"---EXISTING---\n{current_full_ru}\n---NEW---\n{manager_input}"` when treatment is already ACTIVE and doctor clicks 🤒 Лечение. For first-time treatment (no existing), sends plain text as before.

## 🧪 Analyses sub-card buttons

```
┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
All BLUE.
- 🟢 Сдала → calendar (when submitted) → analyses CLOSED_SUCCESS → main card.
- 📅 Перенести → LLM (reason) → calendar (new date) → analyses updated. Expandable **overwritten** with latest reason (not accumulated).
- ❌ Не пришла → LLM (reason) → calendar (when) → analyses CLOSED_NEGATIVE → main card. Expandable overwritten with cancel reason.
- ◀ Назад → back to submenu.

Re-entry: after CLOSED_SUCCESS or CLOSED_NEGATIVE, clicking 🧪 in submenu → program choice → calendar → new cycle. Old 🧪 line + expandable **disappear** (cycle reset).

## 🥼 Doctor 1st sub-card buttons

```
┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
All BLUE. No 📅 Перенести — doctor is waiting for verdict, not an appointment. Overdue shows on card (`🟠 🥼 ⚠️ N дн. назад`).
- 🟢 Подходит → calendar (when) → doctor_1st CLOSED_SUCCESS → main card. Treatment untouched.
- 🤒 Лечение → LLM (description, or LLM merge if treatment ACTIVE) → calendar (end date) → doctor_1st CLOSED_SUCCESS + treatment ACTIVE. 🥼 line hides (treatment ACTIVE). The ONE automatic transition.
- ❌ Не подходит → LLM (reason) → calendar (when) → **GLOBAL STOP** (all active tracks force-closed) → main card. All buttons RED except 🗑/✏️/◀.
- ◀ Назад → back to submenu.

## 🤒 Treatment sub-card buttons

```
┌──────────────┬──────────────┐
│ 🟢 Готова     │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не лечится │
└──────────────┴──────────────┘
```
All BLUE. Replaces old `📅 Продлить` with `✏️ Изменить`.
- 🟢 Готова → treatment CLOSED_SUCCESS → main card. Button 🤒 back to RED in submenu.
- ✏️ Изменить → LLM (plain normalize, NOT merge) → calendar (new end date) → treatment description **overwritten**. Manager writes full new description.
- ❌ Не лечится → LLM (cancel reason) → treatment CLOSED_NEGATIVE → main card. Button 🤒 back to RED.
- ◀ Назад → back to submenu.


---

## Rendering spec

| Stage | Kind | Circle | Emoji | Date field | Accordion | Notes |
|---|---|---|---|---|---|---|
| 🧪 | EMPTY | — | — | — | — | No line |
| 🧪 | ACTIVE (fresh) | `status_circle(appointment_date)` | 🧪 | `appointment_date` | ❌ | `format_date_with_relative` |
| 🧪 | ACTIVE (after reschedule) | `status_circle(appointment_date)` | 🧪 | `appointment_date` | ✅ `full_ru/uz` | Reschedule reason (overwritten each time) |
| 🧪 | CLOSED_SUCCESS | 🟢 | 🧪 | `closed_at` | ❌ | Date from 🟢 Сдала calendar |
| 🧪 | CLOSED_NEGATIVE (no_show) | ❌ | 🧪 | `appointment_date` | ✅ `full_ru/uz` | Cancel reason |
| 🤒 | EMPTY | — | — | — | — | No line (treatment never scheduled) |
| 🤒 | ACTIVE | `status_circle(treatment_end_date)` | 🤒 | `treatment_end_date` | ✅ `full_ru/uz` | `format_date_with_relative` |
| 🤒 | CLOSED_SUCCESS | 🟢 | 🤒 | `treatment_end_date` | ✅ `full_ru/uz` | **NEW: accordion persists** |
| 🤒 | CLOSED_NEGATIVE (not_treated) | ❌ | 🤒 | `closed_at` | ✅ `full_ru/uz` | Cancel reason |
| 🥼 | EMPTY | — | — | — | — | No line |
| 🥼 | ACTIVE | `status_circle(scheduled_date)` | 🥼 | `scheduled_date` | ❌ | NEW: own calendar date. `format_date_with_relative(warn=False)` |
| 🥼 | CLOSED_SUCCESS (ok) | 🟢 | 🥼 | `closed_at` | ❌ | |
| 🥼 | CLOSED_NEGATIVE (rejected) | 🔴 | 🥼 | `closed_at` | ✅ `full_ru/uz` | Doctor reject reason |
| 🥼🥼 | EMPTY | — | — | — | — | No line. Only for `surrogate_donor` |
| 🥼🥼 | ACTIVE | `status_circle(scheduled_date)` | 🥼🥼 | `scheduled_date` | ❌ | NEW: own calendar date. `format_date_with_relative(warn=False)` |
| 🥼🥼 | CLOSED_SUCCESS | 🟢 | 🥼🥼 | `closed_at` | ❌ | |
| 🥼🥼 | CLOSED_NEGATIVE (rejected) | 🔴 | 🥼🥼 | `closed_at` | ✅ `donor_full_ru/uz` | Donor reject. `compute_effective_program` downgrades to `surrogate` |


---

## Main card states

### Screen 1 — analyses done + treatment ACTIVE (end_date=1 июн, today=18 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🧪 15 мая
🟡 🤒 1 июн через 14 дн.
▼ Пить антибиотики 2 недели

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🟢 🧪 — analyses submitted successfully. 🟡 🤒 — treatment active, end_date in future.
Accordion on 🤒 with treatment description. No 🥼 line — doctor not scheduled yet.

### Screen 2 — analyses done + treatment CLOSED_SUCCESS + doctor 1st WAITING (doctor_date=10 июн, today=6 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🧪 15 мая
🟢 🤒 1 июн
▼ Пить антибиотики 2 недели
🟡 🥼 10 июн через 4 дн.

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🟢 🧪 — analyses done. 🟢 🤒 — treatment completed, accordion persists with description.
🟡 🥼 — waiting for 1st doctor, date in future.

### Screen 3 — analyses CLOSED_NEGATIVE no_show (today=20 мая)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

❌ 🧪 15 мая
▼ Не пришла на сдачу анализов

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
❌ 🧪 — analyses cancelled (no_show). Accordion with cancel reason.
No other Track B lines — treatment/doctor never reached.

### Screen 4 — analyses done + treatment CLOSED_NEGATIVE not_treated (today=10 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🧪 15 мая
❌ 🤒 5 июн
▼ Бросила лечение, побочные эффекты

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🟢 🧪 — analyses done. ❌ 🤒 — treatment cancelled (not_treated). Accordion with cancel reason.
No 🥼 line — doctor never reached.

### Screen 5 — treatment done + doctor 1st rejected (today=15 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🧪 15 мая
🟢 🤒 1 июн
▼ Пить антибиотики 2 недели
🔴 🥼 10 июн
▼ ИМТ слишком высокий

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
Two accordions stacked: 🤒 treatment description + 🥼 doctor rejection reason.

### Screen 6 — no treatment + doctor 1st rejected (today=15 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🧪 15 мая
🔴 🥼 10 июн
▼ ИМТ слишком высокий

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
No treatment line — verdict=ok, went straight to doctor. Doctor rejected with accordion.

### Screen 7 — full chain surrogate_donor with treatment (all success, today=30 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама + донор

🟢 🧪 15 мая
🟢 🤒 1 июн
▼ Пить антибиотики 2 недели
🟢 🥼 10 июн
🟢 🥼🥼 25 июн

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
All 4 stages closed successfully. Treatment accordion persists.
**Visual fix vs current:** currently `_build_closed_success_lines(substage=doctor_2nd)` does NOT render 🤒 line. After S36, treatment line always visible if treatment was scheduled.

### Screen 8 — donor rejected + program downgrade (today=30 июн)

```
Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

🎯 Сурмама

🟢 🧪 15 мая
🟢 🥼 10 июн
🔴 🥼🥼 25 июн
▼ Донорский материал не подходит

┌──────────────┬──────────────┐
│ 🌙💊         │ 🧪🥼🤒      │
├──────────────┼──────────────┤
│ 🔖 Другое    │ 💉 ДИФ      │
├──────────────┼──────────────┤
│ ✈️ Вылет     │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
├──────────────┴──────────────┤
│        ◀ К списку           │
└─────────────────────────────┘
```
🔴 🥼🥼 — donor rejected. Accordion with rejection reason.
Program downgraded: `compute_effective_program` returns `"surrogate"` → header shows `🎯 Сурмама` (not `Сурмама + донор`).
No 🤒 line — treatment was not scheduled in this path (verdict=ok → straight to doctor).


---

## 🧪 Analyses flow — happy path (schedule → wait → done)

Context: period STARTED (🌙 10 мая), coke ACTIVE 14/21. program_type=NULL. today=18 мая.

### Flow screen 1 — Main card (Track B EMPTY)

```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🟢 🌙 10 мая
🟡 💊 1 июн 14/21

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
No 🎯 (program_type=NULL). 🧪🥼🤒 BLUE. Manager clicks 🧪🥼🤒 →

### Flow screen 2 — Submenu 🧪🥼🤒

```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🟢 🌙 10 мая
🟡 💊 1 июн 14/21

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🤒 RED (danger). Manager clicks 🧪 Анализы →

### Flow screen 3 — Program choice

```
👩 Каримова Саида
29 лет  📍 Ташкент

«Выбери программу»

┌──────────────┬──────────────────┐
│ 👶 Сурмама    │ 🥚 Сурмама + донор│
├──────────────┼──────────────────┤
│ ◀ Назад      │ ❓ Другое         │
└──────────────┴──────────────────┘
```
Manager clicks 👶 Сурмама → program_type = "surrogate" →

### Flow screen 4 — Calendar

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Май 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
               1   2   3   4
  5   6   7   8   9  10  11
 12  13  14  15  16  17 [18]
 19  20  21  22  23  24  25
 26  27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Manager picks 25 мая →

### Flow screen 5 — Main card (analyses ACTIVE)

```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 25 мая через 7 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
🧪🥼🤒 GREEN (analyses ACTIVE). Manager clicks 🧪🥼🤒 → submenu → 🧪 →

### Flow screen 6 — Sub-card «Ждём анализы» (today=25 мая)

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня

┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
Manager clicks 🟢 Сдала →

### Flow screen 7 — Sub-card after 🟢 Сдала: main card (ACTIVE) → submenu → sub-card → calendar → main card (done)

**7a — Main card (analyses ACTIVE, today=25 мая)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 25 мая сегодня

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**7b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 25 мая сегодня

┌──────────────┬──────────────┐
│ 🧪 Анализы 🟢│ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🧪 Анализы →

**7c — Sub-card «Ждём анализы»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня

┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
Manager clicks 🟢 Сдала →

**7d — Calendar «Когда сдала?»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня

«Выбери дату»

       << Май 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
               1   2   3   4
  5   6   7   8   9  10  11
 12  13  14  15  16  17 [18]
 19  20  21  22  23  24  25
 26  27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Manager picks 25 мая →

**7e — Main card (analyses CLOSED_SUCCESS)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟢 🧪 25 мая

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`🟢 🧪 25 мая` — done. 🧪🥼🤒 BLUE. No 🥼 line — no auto-transition. Full independence.

### Flow screen 8 — Reschedule + then done: main → submenu → sub-card → LLM → calendar → main (rescheduled) → ... → done

Context: analyses ACTIVE, appointment=25 мая, today=25 мая. Manager decides to reschedule.

**8a — Main card (today=25 мая)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 25 мая сегодня

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**8b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 25 мая сегодня

┌──────────────┬──────────────┐
│ 🧪 Анализы 🟢│ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🧪 →

**8c — Sub-card**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня

┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
Manager clicks 📅 Перенести →

**8d — LLM text input**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Заболела, перенесла на неделю» → LLM normalizes →

**8e — Calendar (new date)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
  8   9  10  11  12  13  14
 15  16  17  18  19  20  21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 1 июня →

**8f — Main card (rescheduled, today=25 мая)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 1 июн через 7 дн.
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Expandable on 🧪 line. Now today=1 июня, manager navigates to sub-card again →

**8g — Submenu (today=1 июн)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│ 🧪 Анализы 🟢│ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🧪 →

**8h — Sub-card (today=1 июн)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
Manager clicks 🟢 Сдала →

**8i — Calendar «Когда сдала?»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
 [1]  2   3   4   5   6   7
  8   9  10  11  12  13  14
 15  16  17  18  19  20  21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 1 июня →

**8j — Main card (done)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟢 🧪 1 июн
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`🟢 🧪 1 июн` + expandable persists after completion. 🧪🥼🤒 BLUE.

### Flow screen 9 — Double reschedule: second reschedule overwrites expandable

Context: first reschedule already done (reason «Заболела»), appointment=1 июн, today=1 июн. Manager reschedules again.

**9a — Main card (after first reschedule, today=1 июн)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**9b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│ 🧪 Анализы 🟢│ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🧪 →

**9c — Sub-card**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
Manager clicks 📅 Перенести →

**9d — LLM text input**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Ещё не выздоровела» → LLM →

**9e — Calendar**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Ещё не выздоровела

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
 [8]  9  10  11  12  13  14
 15  16  17  18  19  20  21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Expandable **overwritten** with latest reason. Picks 8 июня →

**9f — Main card (two reschedules, only latest reason visible)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 8 июн через 7 дн.
▼ Ещё не выздоровела

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Expandable = only latest reason «Ещё не выздоровела». Previous «Заболела» overwritten. Same as period behavior.

### Flow screen 10 — Reschedule + no_show: LLM cancel overwrites reschedule expandable

Context: after first reschedule (reason «Заболела»), appointment=1 июн, today=1 июн. Girl didn't show up.

**10a — Main card (today=1 июн, after reschedule)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**10b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│ 🧪 Анализы 🟢│ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🧪 →

**10c — Sub-card**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

┌──────────────┬──────────────┐
│ 🟢 Сдала     │ 📅 Перенести │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не пришла  │
└──────────────┴──────────────┘
```
Manager clicks ❌ Не пришла →

**10d — LLM text input (cancel reason)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🧪 сегодня
▼ Заболела, перенесла на неделю

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Не пришла, перестала отвечать» → LLM →

**10e — Main card (analyses CLOSED_NEGATIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
❌ 🧪 1 июн
▼ Не пришла, перестала отвечать

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`❌ 🧪 1 июн` — analyses cancelled (no_show). Expandable overwritten with cancel reason (reschedule reason gone). 🧪🥼🤒 BLUE.

### Flow screen 11 — Re-entry after CLOSED_SUCCESS or CLOSED_NEGATIVE: new cycle resets everything

After either `🟢 🧪` (done) or `❌ 🧪` (no_show), manager clicks 🧪 in submenu → analyses_kind is CLOSED_*, which is `_ENTRY_KINDS` → program choice → calendar → new cycle.

New `ACTION_SCHEDULED(kind=analysis)` resets the cycle in compute. Old 🧪 line **disappears**, expandable **disappears**. Fresh `🟡 🧪` with new date, no expandable.

**11a — After CLOSED_SUCCESS: main card before re-entry**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟢 🧪 25 мая

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 → submenu (🧪 BLUE) → 🧪 → program choice (❓ Другое) → calendar → picks 10 июня →

**11b — Main card after new cycle**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 10 июн через 10 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Old `🟢 🧪 25 мая` gone. New cycle: `🟡 🧪 10 июн`. No expandable. 🧪🥼🤒 GREEN.

**11c — After CLOSED_NEGATIVE: main card before re-entry**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
❌ 🧪 1 июн
▼ Не пришла, перестала отвечать

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 → submenu (🧪 BLUE) → 🧪 → program choice (❓ Другое) → calendar → picks 10 июня →

**11d — Main card after new cycle (identical to 11b)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 14/21
🟡 🧪 10 июн через 10 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Old `❌ 🧪` + expandable gone. New clean cycle. Identical result regardless of previous outcome.


---

## 🥼 Doctor 1st flow — happy path (schedule → wait → ✅ Подходит)

Context: continues after analyses done. period STARTED, coke ACTIVE, analyses CLOSED_SUCCESS. today=26 мая.

### Flow screen 12 — Schedule doctor → wait → approved

**12a — Main card (analyses done, doctor EMPTY)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**12b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🥼 BLUE (EMPTY). Manager clicks 🥼 →

**12c — Calendar (doctor appointment date)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
  8   9 [10] 11  12  13  14
 15  16  17  18  19  20  21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 10 июня →

**12d — Main card (doctor_1st ACTIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🟡 🥼 10 июн через 15 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
🧪🥼🤒 GREEN (doctor_1st ACTIVE). Now today=10 июня. Manager clicks 🧪🥼🤒 →

**12e — Submenu (today=10 июн)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🟡 🥼 сегодня

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач🟢│
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🥼 GREEN. Manager clicks 🥼 →

**12f — Sub-card «Ждём врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
Manager clicks 🟢 Подходит →

**12g — Main card (doctor_1st CLOSED_SUCCESS)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`🟢 🥼 10 июн` — doctor approved. 🧪🥼🤒 BLUE. No expandable. Treatment not prescribed (🤒 stays RED in submenu).

### Flow screen 13 — Doctor prescribes treatment (🤒 Лечение): the ONE automatic transition

Context: doctor_1st ACTIVE, today=10 июн. Doctor prescribes treatment.

**13a — Main card (doctor_1st ACTIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🟡 🥼 сегодня

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**13b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🟡 🥼 сегодня

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач🟢│
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🥼 →

**13c — Sub-card «Ждём врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
Manager clicks 🤒 Лечение →

**13d — LLM text input (treatment description)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Антибиотики 2 недели от инфекции» → LLM →

**13e — Calendar (treatment end date)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня
▼ Антибиотики 2 недели от инфекции

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
  8   9  10  11  12  13  14
 15  16  17  18  19  20  21
 22  23 [24] 25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 24 июня →

**13f — Main card (doctor CLOSED_SUCCESS + treatment ACTIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🟡 🤒 24 июн через 14 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
🥼 line HIDDEN — doctor prescribed treatment, treatment ACTIVE. Only 🤒 visible. 🧪🥼🤒 GREEN (treatment ACTIVE). In submenu 🤒 now GREEN.

### Flow screen 14 — Doctor 2nd visit with treatment ACTIVE → 🟢 Подходит (treatment untouched)

Context: doctor_1st CLOSED_SUCCESS (10 июн), treatment ACTIVE (24 июн). Manager schedules new doctor visit. today=15 июн.

**14a — Main card**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 9 дн.
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**14b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 9 дн.
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🟢│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🥼 BLUE (CLOSED). Manager clicks 🥼 → calendar → picks 18 июня →

**14c — Main card (new doctor ACTIVE, today=15 июн)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 9 дн.
▼ Антибиотики 2 недели от инфекции
🟡 🥼 18 июн через 3 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Now today=18 июн → submenu → 🥼 →

**14d — Sub-card «Ждём врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
Manager clicks 🟢 Подходит →

**14e — Main card (doctor approved, treatment untouched)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 6 дн.
▼ Антибиотики 2 недели от инфекции
🟢 🥼 18 июн

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`🟢 🥼 18 июн` — doctor approved. Treatment untouched: `🟡 🤒 24 июн` still ACTIVE with expandable. 🧪🥼🤒 GREEN.

### Flow screen 15 — Doctor 2nd visit with treatment ACTIVE → 🤒 Лечение (edit existing treatment via LLM merge)

Context: doctor_1st CLOSED (10 июн), treatment ACTIVE (24 июн, «Антибиотики 2 недели от инфекции»). Manager schedules new doctor. today=15 июн.

**15a — Main card**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 9 дн.
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**15b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 9 дн.
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🟢│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🥼 BLUE. Manager clicks 🥼 → calendar → 18 июня →

**15c — Main card (new doctor ACTIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 24 июн через 9 дн.
▼ Антибиотики 2 недели от инфекции
🟡 🥼 18 июн через 3 дн.

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
today=18 июн → submenu → 🥼 →

**15d — Sub-card «Ждём врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
Manager clicks 🤒 Лечение →

**15e — LLM text input (current treatment visible)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🤒 24 июн через 6 дн.
▼ Антибиотики 2 недели от инфекции

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Manager sees current treatment. Types: «Ещё таблетки от воспаления» → LLM receives manager input + existing expandable text, merges into one description →

**15f — Calendar (LLM merged description)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟡 🤒 24 июн через 6 дн.
▼ Антибиотики 2 недели от инфекции + таблетки от воспаления

«Выбери дату»

       << Июл 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
        1   2   3   4   5
  6   7   8   9 [10] 11  12
 13  14  15  16  17  18  19
 20  21  22  23  24  25  26
 27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Expandable already updated by LLM — one merged text. Picks 10 июля →

**15g — Main card (treatment edited by doctor)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟡 🤒 10 июл через 22 дн.
▼ Антибиотики 2 недели от инфекции + таблетки от воспаления
🟢 🥼 18 июн

┌──────────────┬──────────────┐
│  🌙💊  🟢   │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
One expandable — LLM merged old + new into one text. Date shifted to 10 июля. `short_ru` = LLM short. `🟢 🥼 18 июн` — doctor closed. 🧪🥼🤒 GREEN (treatment ACTIVE).
Event store: `ACTION_EXTENDED` with merged `full_ru`. Previous `ACTION_SCHEDULED(kind=treatment)` preserved forever.

### Flow screen 16 — ❌ Не подходит WITHOUT treatment (with calendar)

Context: doctor_1st ACTIVE, treatment EMPTY. today=10 июн.

**16a — Sub-card «Ждём врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
Manager clicks ❌ Не подходит →

**16b — LLM text input**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «ИМТ 36, не подходит» → LLM →

**16c — Calendar (when was the appointment)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня
▼ ИМТ 36, не подходит

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
  8   9 [10] 11  12  13  14
 15  16  17  18  19  20  21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 10 июня →

**16d — Main card (doctor rejected, ALL buttons RED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 25 мая
🔴 🥼 10 июн
▼ ИМТ 36, не подходит

┌──────────────┬──────────────┐
│  🌙💊  🔴   │  🧪🥼🤒 🔴  │
├──────────────┼──────────────┤
│ 🔖 Другое 🔴│  💉 ДИФ  🔴 │
├──────────────┼──────────────┤
│ ✈️ Вылет 🔴 │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Doctor rejected → global stop: all active tracks auto-closed (period, coke, treatment, dif, flight). Button colors after reject:

```
┌──────────────┬──────────────┐
│  🌙💊  🔴   │  🧪🥼🤒 🔴  │
├──────────────┼──────────────┤
│ 🔖 Другое 🔴│  💉 ДИФ  🔴 │
├──────────────┼──────────────┤
│ ✈️ Вылет 🔴 │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон🔴│  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
↩️ В обзвон RED (doctor rejected). 🗑 В архив BLUE. ✏️ Изменить BLUE. ◀ К списку BLUE. All track buttons RED with popup.

### Flow screen 17 — ❌ Не подходит WITH treatment ACTIVE (treatment auto-closes)

Context: doctor_1st ACTIVE (new visit, 18 июн), treatment ACTIVE (24 июн, «Антибиотики 2 недели»). today=18 июн.

**17a — Sub-card «Ждём врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ 🤒 Лечение   │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не подходит│
└──────────────┴──────────────┘
```
Manager clicks ❌ Не подходит →

**17b — LLM text input**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «ИМТ 36, не подходит» → LLM →

**17c — Calendar**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🥼 сегодня
▼ ИМТ 36, не подходит

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
  8   9  10  11  12  13  14
 15  16  17 [18] 19  20  21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 18 июня →

**17d — Main card (doctor rejected + treatment auto-closed, ALL RED)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 1 июн 15/21
🟢 🧪 12 июн
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🔴 🥼 18 июн
▼ ИМТ 36, не подходит

┌──────────────┬──────────────┐
│  🌙💊  🔴   │  🧪🥼🤒 🔴  │
├──────────────┼──────────────┤
│ 🔖 Другое 🔴│  💉 ДИФ  🔴 │
├──────────────┼──────────────┤
│ ✈️ Вылет 🔴 │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Doctor rejected → global stop: all active tracks auto-closed. Button colors:

```
┌──────────────┬──────────────┐
│  🌙💊  🔴   │  🧪🥼🤒 🔴  │
├──────────────┼──────────────┤
│ 🔖 Другое 🔴│  💉 ДИФ  🔴 │
├──────────────┼──────────────┤
│ ✈️ Вылет 🔴 │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон🔴│  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
↩️ RED. 🗑 BLUE. ✏️ BLUE. ◀ BLUE. Treatment auto-closed (`🟢 🤒 24 июн`). Two expandables: 🤒 description + 🥼 rejection. In submenu 🤒 back to RED.

---

### Flow screen 18 — Treatment 🟢 Готова (happy path)

Context: treatment ACTIVE (🟡 🤒 24 июн, «Антибиотики 2 недели от инфекции»), doctor hidden (prescribed treatment). today=24 июн.

**18a — Main card (treatment ACTIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 сегодня
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
🥼 hidden (doctor prescribed treatment, treatment ACTIVE). 🧪🥼🤒 GREEN. Manager clicks 🧪🥼🤒 →

**18b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 сегодня
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🟢│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🤒 GREEN. Manager clicks 🤒 →

**18c — Treatment sub-card**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 сегодня
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│ 🟢 Готова     │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не лечится │
└──────────────┴──────────────┘
```
Manager clicks 🟢 Готова →

**18d — Main card (treatment CLOSED_SUCCESS, doctor visible again)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Treatment CLOSED → `🟢 🤒 24 июн` with expandable. Doctor now **visible** (treatment no longer ACTIVE) → `🟢 🥼 10 июн`. 🧪🥼🤒 BLUE. In submenu 🤒 RED (only doctor can prescribe).

### Flow screen 19 — Treatment ✏️ Изменить (overwrite description + new date)

Context: treatment ACTIVE (🟡 🤒 24 июн, «Антибиотики 2 недели от инфекции»). today=20 июн.

**Note:** ✏️ Изменить from treatment sub-card = plain **overwrite** (NOT LLM merge). Manager writes the full new description. Old expandable replaced. LLM merge (`---EXISTING---` + `---NEW---`) is ONLY used when doctor clicks 🤒 Лечение from doctor sub-card (Flow 15).

**19a — Main card**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**19b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🟢│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🤒 →

**19c — Treatment sub-card**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│ 🟢 Готова     │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не лечится │
└──────────────┴──────────────┘
```
Manager clicks ✏️ Изменить →

**19d — LLM text input (current treatment visible)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Кальций 3 месяца» → LLM normalizes (plain, NOT merge) →

**19e — Calendar (new date)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 24 июн через 4 дн.
▼ Кальций 3 месяца

«Выбери дату»

       << Сен 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
     1   2   3   4   5   6
  7   8   9  10  11  12  13
 14  15  16  17  18  19 [20]
 21  22  23  24  25  26  27
 28  29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Expandable updated with new description. Picks 20 сентября →

**19f — Main card (treatment updated)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 20 сен через 92 дн.
▼ Кальций 3 месяца

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Description overwritten: «Кальций 3 месяца». Date shifted to 20 сентября. 🥼 hidden (treatment ACTIVE). Event: `ACTION_EXTENDED` in DB. Previous description preserved in older events.

### Flow screen 20 — Treatment ❌ Не лечится (cancel with calendar)

Context: treatment ACTIVE (🟡 🤒 24 июн, «Антибиотики 2 недели от инфекции»). today=20 июн.

**20a — Main card**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**20b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟡 🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🟢│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🤒 →

**20c — Treatment sub-card**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

┌──────────────┬──────────────┐
│ 🟢 Готова     │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не лечится │
└──────────────┴──────────────┘
```
Manager clicks ❌ Не лечится →

**20d — LLM text input (cancel reason)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 24 июн через 4 дн.
▼ Антибиотики 2 недели от инфекции

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Бросила таблетки, побочные эффекты» → LLM →

**20e — Calendar (when stopped)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🤒 24 июн через 4 дн.
▼ Бросила таблетки, побочные эффекты

«Выбери дату»

       << Июн 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
  1   2   3   4   5   6   7
  8   9  10  11  12  13  14
 15  16  17  18  19 [20] 21
 22  23  24  25  26  27  28
 29  30

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 20 июня →

**20f — Main card (treatment CLOSED_NEGATIVE, doctor visible)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
❌ 🤒 20 июн
▼ Бросила таблетки, побочные эффекты
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`❌ 🤒 20 июн` — treatment cancelled. Expandable with cancel reason. Doctor **visible** (treatment no longer ACTIVE) → `🟢 🥼 10 июн`. 🧪🥼🤒 BLUE. In submenu 🤒 RED.


---

---

## 🥼🥼 Doctor 2nd flow — only for surrogate_donor

### 🥼🥼 Sub-card buttons

```
┌──────────────┬──────────────┐
│ 🟢 Подходит  │ ❌ Не подходит│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
All BLUE. No 🤒 Лечение, no 📅 Перенести — doctor is waiting for verdict, not an appointment.
- 🟢 Подходит → calendar (when) → doctor_2nd CLOSED_SUCCESS → main card.
- ❌ Не подходит → LLM (reason) → calendar (date) → GLOBAL STOP + `compute_effective_program` downgrade `surrogate_donor` → `surrogate`.
- ◀ Назад → back to submenu.

### Flow screen 21 — Doctor 2nd happy path: schedule → 🟢 Подходит → calendar

Context: surrogate_donor, all prior stages done (🧪, 🤒, 🥼). today=15 июл.

**21a — Main card**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама + донор

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Manager clicks 🧪🥼🤒 →

**21b — Submenu**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама + донор

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение 🔴│ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
🥼🥼 BLUE (EMPTY). Manager clicks 🥼🥼 → calendar → picks 20 июля →

**21c — Main card (doctor_2nd ACTIVE)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама + донор

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн
🟡 🥼🥼 20 июл через 5 дн.

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒 🟢  │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
🧪🥼🤒 GREEN (doctor_2nd ACTIVE). today=20 июл → submenu → 🥼🥼 →

**21d — Sub-card «Ждём 2-го врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама + донор

🥼🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ ❌ Не подходит│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks 🟢 Подходит →

**21e — Calendar (when was the appointment)**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама + донор

🥼🥼 сегодня

«Выбери дату»

       << Июл 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
        1   2   3   4   5
  6   7   8   9  10  11  12
 13  14  15  16  17  18  19
[20] 21  22  23  24  25  26
 27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 20 июля →

**21f — Main card (doctor_2nd CLOSED_SUCCESS — full chain complete)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама + донор

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн
🟢 🥼🥼 20 июл

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
Full chain complete: 🧪 → 🤒 → 🥼 → 🥼🥼 all 🟢. Program stays `Сурмама + донор`. 🧪🥼🤒 BLUE.

### Doctor 2nd 🟢 Подходит — program upgrade to surrogate_donor

When doctor_2nd says 🟢 Подходит, `program_type` is set to `"surrogate_donor"` regardless of current value:
- `NULL` → `surrogate_donor` (🎯 line appears: `🎯 Сурмама + донор`)
- `surrogate` → `surrogate_donor` (🎯 changes: `Сурмама` → `Сурмама + донор`)
- `surrogate_donor` → stays `surrogate_donor` (no change)

This is a DB write (`set_program_type`), not just a visual change. Persisted on contact.

### Flow screen 22 — Doctor 2nd ❌ Не подходит (downgrade only, NO global stop)

Context: surrogate_donor, doctor_2nd ACTIVE. today=20 июл.

**Unlike doctor_1st rejection, doctor_2nd rejection does NOT trigger GLOBAL STOP.** Only downgrades program visually. All other tracks continue. No buttons blocked.

**22a — Sub-card «Ждём 2-го врача»**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама + донор

🥼🥼 сегодня

┌──────────────┬──────────────┐
│ 🟢 Подходит  │ ❌ Не подходит│
├──────────────┴──────────────┤
│        ◀ Назад              │
└─────────────────────────────┘
```
Manager clicks ❌ Не подходит →

**22b — LLM text input**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама + донор

🥼🥼 сегодня

«Введите текст...»

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Types: «Донорский материал не подходит» → LLM →

**22c — Calendar**
```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама + донор

🥼🥼 сегодня
▼ Донорский материал не подходит

«Выбери дату»

       << Июл 2026 >>
 Пн  Вт  Ср  Чт  Пт  Сб  Вс
        1   2   3   4   5
  6   7   8   9  10  11  12
 13  14  15  16  17  18  19
[20] 21  22  23  24  25  26
 27  28  29  30  31

┌────────────────────────────┐
│        ◀ Отмена            │
└────────────────────────────┘
```
Picks 20 июля →

**22d — Main card (doctor_2nd rejected, program downgraded)**
```
👩 Каримова Саида
29 лет  📍 Ташкент
🍌 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901234567 (@saida_k)

🎯 Сурмама

🟢 🌙 10 мая
🟢 💊 1 июн 21/21
🟢 🧪 25 мая
🟢 🤒 24 июн
▼ Антибиотики 2 недели от инфекции
🟢 🥼 10 июн
🔴 🥼🥼 20 июл
▼ Донорский материал не подходит

┌──────────────┬──────────────┐
│  🌙💊       │  🧪🥼🤒     │
├──────────────┼──────────────┤
│ 🔖 Другое   │  💉 ДИФ     │
├──────────────┼──────────────┤
│ ✈️ Вылет    │ ✏️ Изменить │
├──────────────┼──────────────┤
│ ↩️ В обзвон │  🗑 В архив  │
├──────────────┴──────────────┤
│       ◀ К списку           │
└────────────────────────────┘
```
`🔴 🥼🥼 20 июл` with expandable. Program downgraded: `🎯 Сурмама` (was `Сурмама + донор`). **NO GLOBAL STOP** — all other tracks untouched. All buttons BLUE (no blocking). Girl continues as `Сурмама`.

