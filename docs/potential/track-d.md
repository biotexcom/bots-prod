# Track D — 💉 DIF + ✈️ Flight

> **Audience.** The reader is a manager (trainee) who works in a Telegram bot. She presses buttons, sees cards, popups and lists. She does NOT know about code, databases, Redis or FSM. When the AI bot answers questions based on this document:
> - Explain through what trainee SEES: buttons, screens, icons, texts.
> - Technical details in this file are for answer accuracy — trainee should never see them.
> - **Answer language = question language.** The manager may write in Russian, Uzbek, Kazakh, Ukrainian or any other language. The AI bot responds in the same language as the question.

Track D has two independent phases: DIF injection (💉) and flight to clinic (✈️). Each has its own button on the main card. No prerequisites — both are always available (since S23a).

---

## 1. 💉 DIF — injection scheduling

### 1.1. Entry from main card

Button `[💉 ДИФ]` on the main card. Dispatch by current DIF state:

| DIF state | What happens |
|---|---|
| Not assigned (no dif_phase) | Calendar opens directly — pick injection date |
| Injected (dif_phase = injected) | Calendar opens directly — start new cycle |
| Skipped (dif_phase = skipped) | Calendar opens directly — start new cycle |
| Rescheduled (dif_phase = rescheduled) | Sub-card opens with action buttons |

### 1.2. DIF sub-card

When DIF is rescheduled (date assigned, waiting for action):

**First assignment (no accordion, program = Сурмама + донор):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама + донор

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```

**After reschedule (with accordion, program = Сурмама):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```

**Overdue (date passed):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама + донор

💉 14 мая ⚠️ 9 дн. назад

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```

**Program not yet chosen:**
```
👩 Лола
22 лет  📍 Бухарская

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
No `🎯` line — program type not set yet.

All buttons blue (`primary`). Sub-cards do NOT show status circles (🟡/🟠) — those appear only on the main card.

### 1.3. DIF actions

**`[🟢 Уколола]` / `[🟢 Yuborildi]`** — calendar only.
Pick actual injection date → event `dif_injected` → main card.
Popup: `💉 Укол записан`.

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage flow.
Stage 1: LLM text input (reason) → Stage 2: calendar (new date) → event `dif_rescheduled` → main card.
Cancel on either stage → back to DIF sub-card.

**`[❌ Отменить]` / `[❌ Bekor qilish]`** — compound 2-stage flow.
Stage 1: LLM text input (reason) → Stage 2: calendar (skip date) → event `dif_skipped` → main card.
Cancel on either stage → back to DIF sub-card.

**`[◀ Назад]` / `[◀ Orqaga]`** — back to main card.

### 1.4. Entry calendar (first assignment)

When DIF is not assigned (or was injected/skipped), pressing `[💉 ДИФ]` opens calendar directly — no sub-card:

```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама + донор

«Выбери дату»
📅 ...
[◀ Отмена]
```

No track line shown (DIF not active yet). Program type from contact (Сурмама or Сурмама + донор). Picks date → event `dif_rescheduled` → main card with DIF line.

### 1.5. DIF on the main card

| State | Format |
|---|---|
| On time | `🟡 💉 20 мая через 6 дн.` |
| Today | `🟡 💉 сегодня` |
| Overdue | `🟠 💉 14 мая ⚠️ 9 дн. назад` |
| Done | `🟢 💉 25 мая` |
| Skipped | `❌ 💉 12 мая` |

With accordion (after reschedule): `<blockquote expandable>перенесли на следующую неделю</blockquote>`

### 1.6. DIF events

**`dif_rescheduled`** (assign / reschedule):
```json
{"new_date": "2026-05-20", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "..."}
```

**`dif_injected`** (done):
```json
{"date": "2026-05-18"}
```

**`dif_skipped`** (cancel):
```json
{"skip_date": "2026-05-12", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "..."}
```

### 1.7. DIF fold rules

- Last event wins. New `dif_rescheduled` after injected/skipped replaces old state.
- `dif_injected` carries forward `full_ru`/`full_uz` from prior rescheduled state.
- `dif_skipped` reads `full_ru`/`full_uz` from its own payload.
- Repeated DIF_INJECTED allowed (no unique index — new cycles).

---

## 2. ✈️ Flight — travel to clinic

### 2.1. Entry from main card

Button `[✈️ Вылет]` on the main card. Dispatch by current flight state:

| Flight state | What happens |
|---|---|
| Not assigned (no flight_phase) | Calendar opens directly — pick flight date |
| Not flown (flight_phase = not_flown) | Calendar opens directly — new cycle |
| Rescheduled (flight_phase = rescheduled) | Sub-card opens with action buttons |

### 2.2. Flight sub-card

When flight is rescheduled (date assigned, waiting):

```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

✈️ 25 мая через 18 дн.
<blockquote expandable>задержка документов</blockquote>

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]
```

All buttons blue (`primary`). Accordion appears only after reschedule with LLM text.

**Without accordion (first assignment, program Сурмама):**
```
👩 Камила
25 лет  📍 Ташкентская

🎯 Сурмама

✈️ 25 мая через 18 дн.

[🟢 Улетела]   [📅 Перенести]
[◀ Назад]      [❌ Не улетела]
```

Sub-cards do NOT show status circles (🟡/🟠) — those appear only on the main card.

### 2.3. Entry calendar (first assignment)

When flight is not assigned (or was not_flown), pressing `[✈️ Вылет]` opens calendar directly:

```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```

No track line shown. Picks date → event `flight_rescheduled` → main card with flight line.

### 2.4. Flight actions

**`[🟢 Улетела]` / `[🟢 Uchib ketdi]`** — calendar only.
Pick flight date → event `flown` → popup `✈️ Улетела на программу` → **list screen** (contact disappears).
This is a **terminal success** — contact gets status `in_program` and leaves the list. Same result as `🟢 Попала в программу` in the Final flow.

**`[📅 Перенести]` / `[📅 Ko'chirish]`** — compound 2-stage flow.
Stage 1: LLM text input (reason) → Stage 2: calendar (new date) → event `flight_rescheduled` → main card.
Cancel on either stage → back to Flight sub-card.

**`[❌ Не улетела]` / `[❌ Uchib ketmadi]`** — compound 2-stage flow.
Stage 1: LLM text input (reason) → Stage 2: calendar (not-flown date) → event `not_flown` → main card.
Cancel on either stage → back to Flight sub-card.
After `not_flown` the card stays NORMAL with all 9 buttons — trainee can start a new cycle.

**`[◀ Назад]` / `[◀ Orqaga]`** — back to main card.

### 2.5. Flight on the main card

| State | Format |
|---|---|
| On time | `🟡 ✈️ 25 мая через 18 дн.` |
| Today | `🟡 ✈️ сегодня` |
| Overdue | `🟠 ✈️ 20 мая ⚠️ 3 дн. назад` |
| Not flown | `❌ ✈️ 25 мая` |

With accordion (after reschedule): `<blockquote expandable>задержка документов</blockquote>`
Note: `flown` contacts have status IN_PROGRAM and are not visible on the card.

### 2.6. Flight events

**`flight_rescheduled`** (assign / reschedule):
```json
{"new_date": "2026-06-15", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "..."}
```

**`flown`** (terminal success — contact enrolled):
```json
{"date": "2026-06-10", "previous_coke_event_id": 30}
```
Triggers `status = in_program`. Contact leaves the list.

**`not_flown`** (didn't fly):
```json
{"not_flown_date": "2026-06-10", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "..."}
```

### 2.7. Flight fold rules

- Last event wins. New `flight_rescheduled` after `not_flown` starts a new cycle.
- Repeated FLOWN allowed (no unique index).
- `flown` is the only event that triggers terminal IN_PROGRAM status from Track D.

---

## 3. DIF and Flight are independent

DIF and Flight are separate phases in Track D, but they are fully independent:
- Trainee can schedule Flight without DIF.
- Trainee can do DIF without Flight.
- Both can be active simultaneously.
- DIF injection does NOT auto-schedule Flight.
- The main card shows both lines independently when both are rescheduled.

---

## 4. What trainee sees after each action

### 4.1. DIF results

**After `[🟢 Уколола]` + date picked:**
Main card. DIF line changes to closed-success:
```
🟢 💉 25 мая
<blockquote expandable>перенесли на следующую неделю</blockquote>
```
Accordion carries forward from prior rescheduled state. If no prior text — no accordion.
Button `[💉 ДИФ]` stays blue — pressing it opens calendar for a **new cycle**.

**After `[📅 Перенести]` + text + date:**
Main card. DIF line updates to new date with new accordion:
```
🟡 💉 3 июн. через 11 дн.
<blockquote expandable>не успела приехать на укол</blockquote>
```
Old text replaced. Button `[💉 ДИФ]` stays green (rescheduled = active).

**After `[❌ Отменить]` + text + date:**
Main card. DIF line changes to closed-negative:
```
❌ 💉 23 мая
<blockquote expandable>отказалась от укола</blockquote>
```
Button `[💉 ДИФ]` becomes blue — pressing it opens calendar for a **new cycle**.

### 4.2. Flight results

**After `[🟢 Улетела]` + date picked:**
Popup `✈️ Улетела на программу` → **list screen**. Contact disappears from the list (status = IN_PROGRAM). Trainee cannot see her card anymore.

**After `[📅 Перенести]` + text + date:**
Main card. Flight line updates:
```
🟡 ✈️ 20 июн. через 28 дн.
<blockquote expandable>задержка документов</blockquote>
```
Button `[✈️ Вылет]` stays green.

**After `[❌ Не улетела]` + text + date:**
Main card. Flight line changes to closed-negative:
```
❌ ✈️ 25 мая
<blockquote expandable>муж запретил в последний момент</blockquote>
```
Card stays NORMAL with **all 9 buttons**. Trainee can start a new cycle — press `[✈️ Вылет]` again (blue, opens calendar for new date).

### 4.3. Re-entry after closed DIF or Flight

When DIF was injected/skipped or Flight was not_flown, pressing the button starts a **new cycle** — old state is replaced:

**DIF was injected → press `[💉 ДИФ]` again:**
Calendar opens directly (same as first assignment). After date pick → new `dif_rescheduled` event. Main card now shows:
```
🟡 💉 10 июн. через 18 дн.
```
Previous `🟢 💉 25 мая` line disappears — last event wins.

**DIF was skipped → press `[💉 ДИФ]` again:**
Same — calendar opens, new cycle starts. Previous `❌ 💉 23 мая` replaced by new rescheduled line.

**Flight was not_flown → press `[✈️ Вылет]` again:**
Calendar opens directly. After date pick → new `flight_rescheduled` event:
```
🟡 ✈️ 15 июл. через 23 дн.
```
Previous `❌ ✈️ 25 мая` replaced.

**Key rule:** last event always wins. New cycle replaces old state completely. Old accordion text is gone — new cycle starts clean.

---

## 5. Compound flow screens

All reschedule/cancel/not-flown flows are 2-stage: text input → calendar. Here's what trainee sees at each stage.

**Stage 1 — text input (example: DIF reschedule):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

💉 20 мая через 6 дн.

«Введите текст…»
[◀ Отмена]
```
Trainee types reason in chat → bot deletes message → LLM processes → confirmation screen.

**Stage 2 — calendar (after LLM confirmed):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

💉 20 мая через 6 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
New accordion from LLM appears. Trainee picks date → event saved → main card.

**Cancel on either stage** → `[◀ Отмена]` / `[◀ Bekor qilish]` → back to sub-card. No event written. FSM data preserved (trainee can re-enter).

---

## 6. LLM error handling

If LLM fails during text input (reschedule/cancel/not-flown), trainee returns to the sub-card with an error banner:
- 🔴 Transient error → `Попробуйте через минуту`
- 🚫 System error → `Попробуйте позже`
- ⚠️ Content error → `Перефразируйте текст`

No event is written. Trainee can re-enter the flow.
