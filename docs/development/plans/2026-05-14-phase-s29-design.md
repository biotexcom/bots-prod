# Phase S29 — Track C bug fixes + flow screen accordion for all tracks

## Summary table

| # | What's broken | Scope |
|---|---|---|
| 1-4 | Flow screens (LLM + calendar) have no track line for Track C | Track C handlers + `flow_screen.py` |
| 5 | «Перенести» reason not shown on main card | Track C fold |
| 6 | «Отменить» has no calendar — date = today | Track C cancel flow + fold + service |
| 7 | «Готово» close date = today instead of calendar date | Track C fold |
| 8 | «Готово» loses accordion — `full_ru/full_uz` not carried into CLOSED_SUCCESS | Track C fold |
| 9 | Flow screens show track line but NO accordion | ALL tracks (A, C, D) — `build_flow_screen_text`. Track B out of scope |
| 10 | Calendar after LLM shows OLD description instead of the one just entered | ALL compound flows (A, C, D) — `show_stage2_calendar`. Track B out of scope |
| 11 | Creating new "Другое" after closing fails — popup "Статус изменился" | `card_mode.py:33` — `!= EMPTY` should be `== OTHER_ACTIVE` |
| 12 | WAITING_COKE blocks "Другое" but should not — it's not an active action | `main_card.py` exclusivity check |
| 13 | Track D (ДИФ): entry flow redesign + flow screens missing track line | DIF handlers + `flow_screen.py` + dispatcher |

---

## Entry flow — creating "Другое" from scratch (reference — NO changes needed)

This flow already works correctly. Shown here for context — all other flows reference this as baseline.

**Шаг 1 — Главная карточка (все треки пустые):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент
...

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[🔖 Другое]** →

**Шаг 2 — LLM text input (track EMPTY — нет track line):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🎯 Сурмама

«Введите текст…»
[◀ Отмена]
```
Пишет "пьёт витамины" → LLM →

**Шаг 3 — Календарь (track EMPTY — нет track line):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»
📅 < Май 2026 >
...
[◀ Отмена]
```
Выбирает 18 мая →

**Шаг 4 — Главная карточка (Track C = OTHER_ACTIVE):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент
...

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Шаг 5 — Нажимает [🔖 Другое] при OTHER_ACTIVE → sub-card:**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

[🟢 Готово]   [📅 Перенести]
[◀ Назад]     [❌ Отменить]
```

---

## Bugs #1-4 + #9 + #10: Flow screens have no track line and no accordion

### Root cause
Three separate bugs, all in `flow_screen.py` and Track C handlers:
- **#1-4**: Track C handlers don't pass `track_context="other"`, and `flow_screen.py` doesn't handle `"other"`
- **#9**: `build_flow_screen_text` renders only `tl.text` for track lines — does NOT render `<blockquote expandable>` accordion (affects ALL tracks: A, B, C)
- **#10**: In compound flows (LLM → calendar), calendar fetches card from DB which still has OLD `full_ru/full_uz` (new event not written yet). Calendar shows OLD description

### Which Track C flows need track context

| Flow | File | Track state at entry | Change? |
|---|---|---|---|
| Entry (создание) | `other_text_flow.py` | EMPTY or CLOSED | **No** — no useful line |
| 📅 Перенести | `other_reschedule_picker.py` | OTHER_ACTIVE | **Yes** |
| ❌ Отменить | `other_cancel_flow.py` | OTHER_ACTIVE | **Yes** |
| 🟢 Готово | `other_complete.py` | OTHER_ACTIVE | **Yes** |

### Full flow examples showing ALL three bugs together

**📅 Перенести — current (bugs #1-4, #9, #10):**
```
LLM экран:                          Календарь:
👩 Айгуль Каримова                  👩 Айгуль Каримова
28 лет  📍 Ташкент                  28 лет  📍 Ташкент

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```
Нет track line, нет accordion — trainee теряет контекст.

**📅 Перенести — expected (after fix):**
```
LLM экран:                          Календарь:
👩 Айгуль Каримова                  👩 Айгуль Каримова
28 лет  📍 Ташкент                  28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.           🟡 🔖 18 мая через 4 дн.
«пьёт витамины»                     «ещё не закончила курс»  ← НОВОЕ!

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```
LLM показывает текущее описание. Календарь показывает НОВОЕ описание (из LLM, ещё не записано в DB).

**❌ Отменить — expected (after fix, includes bug #6 calendar):**
```
LLM экран:                          Календарь:
👩 Айгуль Каримова                  👩 Айгуль Каримова
28 лет  📍 Ташкент                  28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.           🟡 🔖 18 мая через 4 дн.
«пьёт витамины»                     «передумала, не хочет»  ← НОВОЕ!

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```

**🟢 Готово — expected (no LLM, only calendar):**
```
Календарь:
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
«пьёт витамины»                     ← текущее (нет LLM перед)

«Выбери дату»
📅 ...
[◀ Отмена]
```

**Track A — Перенести месячные — expected (same fix applies):**
```
LLM экран:                          Календарь:
👩 Зулфия                           👩 Зулфия
27 лет  📍 Самаркандская            27 лет  📍 Самаркандская

🟡 🌙 18 мая через 4 дн.           🟡 🌙 18 мая через 4 дн.
«ждём начала»                        «врач сказал подождать» ← НОВОЕ!

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```

**Track A — Перестала (coke stop) — expected:**
```
LLM экран:                          Календарь:
👩 Зулфия                           👩 Зулфия
27 лет  📍 Самаркандская            27 лет  📍 Самаркандская

🟡 💊 3 июня 10/21                  🟡 💊 3 июня 10/21
«начала пить коки»                   «отказывается» ← НОВОЕ!

«Введите текст…»                   «Выбери дату»
[◀ Отмена]                          📅 ...
                                    [◀ Отмена]
```

### Track line variants

**Track C (all flows enter from OTHER_ACTIVE):**
- `🟡 🔖 18 мая через 4 дн.` — on time
- `🟡 🔖 сегодня` — today
- `🟠 🔖 10 мая ⚠️ 4 дн. назад` — overdue

**Track A period (WAITING_PERIOD):**
- `🟡 🌙 18 мая через 4 дн.` — on time
- `🟠 🌙 10 мая ⚠️ 4 дн. назад` — overdue

**Track A coke (COKE_ACTIVE):**
- `🟡 💊 3 июня 10/21` — on time
- `🟠 💊 3 июня 23/21 ⚠️ 2 дн. назад` — overdue

### Solution (bugs #1-4, #9, #10 together)
1. `flow_screen.py` — add `"other"` branch in `build_flow_screen_text`: call `build_track_c_lines`
2. `flow_screen.py` — for ALL branches (`"period"`, `"coke"`, `"other"`): render `format_full_text_block(full_ru=tl.full_ru, full_uz=tl.full_uz)` after each `TrackLine`, same as `_build_card_body` in `main_card.py`
3. `show_stage2_calendar` — accept optional `full_ru_override` / `full_uz_override`. When provided, render override text instead of track state's text
4. `other_reschedule_picker.py` — pass `track_context="other"` in `make_flow_screen_builder()` (line 62) and `show_stage2_calendar()` (line 100) + pass LLM result as override
5. `other_cancel_flow.py` — pass `track_context="other"` + LLM result override (after bug #6 rewrite)
6. `other_complete.py` — pass `track_context="other"` in `build_flow_screen_text()` (line 94)
7. `period_reschedule_flow.py` — pass LLM result as override to `show_stage2_calendar()`
8. `coke_stop_flow.py` — pass LLM result as override to `show_stage2_calendar()`

---

## Bug #5: «Перенести» reason not displayed on main card

### Problem
After "📅 Перенести" flow, the main card accordion still shows the **original description** instead of the **reschedule reason**. The fold's `ACTION_EXTENDED` handler (line 115-120 in `other.py`) only updates `end_date`, `overdue_days`, and `extension_count`. It does NOT update `full_ru/full_uz` from the event payload.

Track A had the same bug — fixed in S28 (bugs #2 and #8).

### Full flow — "Перенести"

**Шаг 1 — Главная карточка:**
```
🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>
```
→ [🔖 Другое] → sub-card → [📅 Перенести] →

**Шаг 2 — LLM (текущее описание в accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

«Введите текст…»
[◀ Отмена]
```
Пишет "ещё не закончила курс" → LLM →

**Шаг 3 — Календарь (НОВОЕ описание из LLM в accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>ещё не закончила курс</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 25 мая →

**Шаг 4 — Главная карточка (accordion обновлён):**
```
🟡 🔖 25 мая через 11 дн.
<blockquote expandable>ещё не закончила курс</blockquote>
```

### Current (bug) — шаг 4 без фикса:
```
🟡 🔖 25 мая через 11 дн.
<blockquote expandable>пьёт витамины</blockquote>
```

### Solution
In `other.py`, the `ACTION_EXTENDED` handler must read `full_ru` and `full_uz` from the event payload and update them in the state via `replace()`.

---

## Bug #6: «Отменить» has no calendar

### Problem
"❌ Отменить" is a one-step flow (text input → LLM → done). No calendar to pick the actual cancellation date. Fold uses `ev.created_at.date()` as `closed_at`. Manager may be recording a cancellation that happened days ago.

Track A "Перестала" (`coke_stop_flow.py`) IS a compound 2-stage flow (text + calendar).

### Full flow — "Отменить" (expected after fix)

**Шаг 1 — Главная карточка:**
```
🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>
```
→ [🔖 Другое] → sub-card → [❌ Отменить] →

**Шаг 2 — LLM (текущее описание в accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

«Введите текст…»
[◀ Отмена]
```
Пишет "передумала, не хочет" → LLM →

**Шаг 3 — Календарь (НОВОЕ описание из LLM в accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>передумала, не хочет</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 12 мая →

**Шаг 4 — Главная карточка (дата из календаря + причина отмены):**
```
❌ 🔖 12 мая
<blockquote expandable>передумала, не хочет</blockquote>
```

### Solution
1. Convert `other_cancel_flow.py` from one-step to compound 2-stage (text + calendar), same pattern as `coke_stop_flow.py`
2. `OtherCanceller.cancel_other(...)` — add `cancel_date: date` param, save as `payload.cancel_date`
3. Fold (`other.py` line 150) — read `cancel_date` from payload for `closed_at`. Fallback to `ev.created_at.date()` for old events (backwards compat)
4. Add `waiting_cancel_date` state to `OtherCancelSG` in `states.py`
5. Register `waiting_cancel_date` in `ContentFilterMiddleware`

---

## Bugs #7 + #8: «Готово» close date wrong + loses accordion

### Problem (bug #7)
"🟢 Готово" opens a calendar, the manager picks a date (e.g. May 16), but the fold uses `ev.created_at.date()` (line 126 in `other.py`) as `closed_at` instead of `completion_date` from the event payload. Same bug as S28 #5 was for coke. The handler already saves `completion_date` in the payload (`other_service.py` line 84-85), but the fold ignores it.

### Problem (bug #8)
Fold for `ACTION_COMPLETED` (line 127-136 in `other.py`) creates `OtherTrackState(kind=CLOSED_SUCCESS, ...)` WITHOUT passing `full_ru/full_uz`. They default to `""`. The accordion disappears after closing.

### Full flow — "Готово" (expected after fix)

**Шаг 1 — Главная карточка:**
```
🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>
```
→ [🔖 Другое] → sub-card → [🟢 Готово] →

**Шаг 2 — Календарь (текущее описание в accordion):**
```
👩 Айгуль Каримова
28 лет  📍 Ташкент

🟡 🔖 18 мая через 4 дн.
<blockquote expandable>пьёт витамины</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 16 мая →

**Шаг 3 — Главная карточка (дата из календаря + описание сохранено):**
```
🟢 🔖 16 мая
<blockquote expandable>пьёт витамины</blockquote>
```

### Current (bugs) — шаг 3 без фикса:
```
🟢 🔖 14 мая
```
Две проблемы: дата = сегодня (14 мая) вместо 16 мая из календаря, accordion пустой.

### Solution
- Bug #7: Fold (`other.py` line 126) — read `completion_date` from payload. Fallback to `ev.created_at.date()` for old events
- Bug #8: Pass `full_ru=state.full_ru, full_uz=state.full_uz` into the `OtherTrackState` constructor for `CLOSED_SUCCESS`. This carries forward whatever description was current at close time (original or last reschedule reason)

---

## Bug #11: Creating new "Другое" after closing fails — "Статус изменился"

### Problem
After closing Track C (via "Готово" → CLOSED_SUCCESS or "Отменить" → CLOSED_NEGATIVE), trainee presses [🔖 Другое] to create a new cycle. The entry flow starts (LLM text input works), but on stage 2 (calendar date pick) the save is BLOCKED with popup "Статус изменился, начни заново". The card re-renders with the OLD closed state. New "Другое" is never created.

### Reproduction (from user's screenshots)
1. Card has `❌ 🔖 14 мая` with accordion "Не может участвовать — учёба до конца лета."
2. Press [🔖 Другое] → LLM text input opens → type new text → "Подождите, обрабатываю..."
3. Calendar opens → pick date → popup "Статус изменился, начни заново"
4. Card re-renders unchanged: still shows `❌ 🔖 14 мая` with old accordion

### Root cause
`potential/services/track_state/card_mode.py` line 33-34:
```
if tracks[2].kind != TrackStateKind.EMPTY:
    return CardMode.OTHER_ACTIVE
```

The check `!= EMPTY` matches ALL non-empty Track C states: `OTHER_ACTIVE`, `CLOSED_SUCCESS`, `CLOSED_NEGATIVE`. So when Track C is CLOSED, `compute_card_mode` still returns `CardMode.OTHER_ACTIVE`.

Then in `other_end_date_picker.py` line 108 (entry flow stage 2):
```
if card.mode != CardMode.NORMAL:
    callback_answer.text = MainCardTemplates.popup_state_changed_refresh()
```

Card mode = `OTHER_ACTIVE` (because Track C is CLOSED, not EMPTY) → `!= NORMAL` → guard fires → save blocked → card stays unchanged.

### Full flow — expected after fix

**Шаг 1 — Главная карточка (CLOSED_NEGATIVE):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

❌ 🔖 14 мая
<blockquote expandable>Не может участвовать — учёба до конца лета.</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
...
```
Нажимает **[🔖 Другое]** → entry flow →

**Шаг 2 — LLM text input:**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

«Введите текст…»
[◀ Отмена]
```
Пишет "кредит" → LLM →

**Шаг 3 — Календарь:**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 30 мая →

**Шаг 4 — Главная карточка (НОВЫЙ Track C = OTHER_ACTIVE):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 🔖 30 мая через 16 дн.
<blockquote expandable>кредит</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
...
```

Старый `❌ 🔖 14 мая` заменён новым `🟡 🔖 30 мая`. Fold при новом `ACTION_SCHEDULED(kind=other)` сбрасывает всё.

### Solution
In `potential/services/track_state/card_mode.py` line 33, change the condition from `!= EMPTY` to `== OTHER_ACTIVE`:
```
if tracks[2].kind == TrackStateKind.OTHER_ACTIVE:
    return CardMode.OTHER_ACTIVE
```

CLOSED Track C states fall through to `return CardMode.NORMAL`. Button styling/exclusivity still work — they check `track_c.kind` directly, not `card.mode`.

---

## Bug #12: WAITING_COKE blocks "Другое" but should not

### Problem
When Track A is in WAITING_COKE state (period started, coke not yet started), pressing [🔖 Другое] shows popup "⚠️ Сначала закрой активные действия". But WAITING_COKE is NOT an active action — the trainee just confirmed period started and hasn't started coke yet. There's nothing to "close".

### Current — WAITING_COKE blocks "Другое":
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟢 🌙 14 мая

[💊 Коки]      [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]      ← кнопка красная (danger)
...

→ нажимает [🔖 Другое] → popup "⚠️ Сначала закрой активные действия"
```

### Expected — WAITING_COKE does NOT block "Другое":
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟢 🌙 14 мая

[💊 Коки]      [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]      ← кнопка синяя (primary)
...

→ нажимает [🔖 Другое] → entry flow открывается нормально
```

### New exclusivity rule
"Другое" блокируется ТОЛЬКО когда есть активное действие:
- **Блокирует**: WAITING_PERIOD, COKE_ACTIVE, ANALYSIS_ACTIVE, TREATMENT_ACTIVE, WAITING_DONOR_VERDICT, DIF rescheduled, Flight rescheduled
- **НЕ блокирует**: WAITING_COKE — это переходное состояние, не активное действие

### Solution
Exclude `TrackStateKind.WAITING_COKE` from the "active" check in `main_card.py`:
- Change `_is_track_abc_active` to: `track.kind not in {EMPTY, CLOSED_SUCCESS, CLOSED_NEGATIVE, WAITING_COKE}`
- Update `_compute_other_style` — [🔖 Другое] button = `"primary"` (blue) when only WAITING_COKE present, not `"danger"` (red)

---

## Bug #13: Track D (ДИФ) — entry flow redesign + flow screens missing track line

### Current behavior (broken)
When DIF is not assigned, clicking [💉 ДИФ] opens a sub-card with 4 buttons. Trainee then clicks [📅 Перенести] to pick a date. Two unnecessary clicks.

### New behavior — by analogy with Другое/Месячные

**ДИФ не назначен → click [💉 ДИФ] → сразу календарь (no sub-card, no LLM):**

**Шаг 1 — Главная карточка (ДИФ не назначен):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Календарь (сразу, без sub-card и без LLM):**

Без программы:
```
👩 Зулфия
27 лет  📍 Самаркандская

«Выбери дату»
📅 < Май 2026 >
...
[◀ Отмена]
```

С программой Сурмама:
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

«Выбери дату»
📅 < Май 2026 >
...
[◀ Отмена]
```

С программой Сурмама + донор:
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама + донор

«Выбери дату»
📅 < Май 2026 >
...
[◀ Отмена]
```

Выбирает 20 мая →

**Шаг 3 — Главная карточка (ДИФ назначен):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 20 мая через 6 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### ДИФ назначен → sub-card → 🟢 Уколола

**Шаг 1 — Главная карточка (ДИФ назначен):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 20 мая через 6 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Sub-card ДИФ:**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Нажимает **[🟢 Уколола]** →

**Шаг 3 — Календарь (с track line — фикс):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 18 мая →

**Шаг 4 — Главная карточка (ДИФ сделан):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟢 💉 18 мая

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

Баг: шаг 3 сейчас без track line (нет `track_context="dif"` в `dif_ok_picker.py:165`).

### ДИФ назначен → sub-card → 📅 Перенести

**Шаг 1 — Главная карточка (ДИФ назначен, первый раз, без текста):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 20 мая через 6 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Sub-card ДИФ (без accordion — текста нет):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Нажимает **[📅 Перенести]** →

**Шаг 3 — LLM (без accordion — текста ещё нет):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.

«Введите текст…»
[◀ Отмена]
```
Пишет "перенесли на следующую неделю" → LLM →

**Шаг 4 — Календарь (НОВОЕ описание из LLM — accordion появился):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 27 мая →

**Шаг 5 — Главная карточка (дата + accordion обновлены):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### ДИФ после переноса → sub-card → 🟢 Уколола

**Шаг 1 — Главная карточка (ДИФ перенесён, с accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Sub-card ДИФ (с accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Нажимает **[🟢 Уколола]** →

**Шаг 3 — Календарь (с track line + accordion):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 25 мая →

**Шаг 4 — Главная карточка (ДИФ сделан, accordion сохранён):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟢 💉 25 мая
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### ДИФ после переноса → sub-card → 📅 повторный Перенести

**Шаг 1 — Главная карточка (ДИФ перенесён, с accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Sub-card ДИФ (с accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Нажимает **[📅 Перенести]** →

**Шаг 3 — LLM (с accordion — текст ЕСТЬ после первого переноса):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Введите текст…»
[◀ Отмена]
```
Пишет "врач заболел" → LLM →

**Шаг 4 — Календарь (НОВОЕ описание из LLM):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 27 мая через 13 дн.
<blockquote expandable>врач заболел</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 3 июня →

**Шаг 5 — Главная карточка (дата + accordion обновлены):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 3 июня через 20 дн.
<blockquote expandable>врач заболел</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### ДИФ → sub-card → ❌ Отменить БЕЗ переноса (текста нет)

**Шаг 1 — Главная карточка:**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 20 мая через 6 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Sub-card (без accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Нажимает **[❌ Отменить]** →

**Шаг 3 — LLM (без accordion):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.

«Введите текст…»
[◀ Отмена]
```
Пишет "отказалась от укола" → LLM →

**Шаг 4 — Календарь (НОВОЕ описание из LLM):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.
<blockquote expandable>отказалась от укола</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 12 мая →

**Шаг 5 — Главная карточка (ДИФ пропущен):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

❌ 💉 12 мая
<blockquote expandable>отказалась от укола</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### ДИФ → sub-card → ❌ Отменить ПОСЛЕ переноса (текст есть)

**Шаг 1 — Главная карточка:**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** →

**Шаг 2 — Sub-card (с accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская

🎯 Сурмама

💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```
Нажимает **[❌ Отменить]** →

**Шаг 3 — LLM (с accordion):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Введите текст…»
[◀ Отмена]
```
Пишет "отказалась от укола" → LLM →

**Шаг 4 — Календарь (НОВОЕ описание из LLM):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 27 мая через 13 дн.
<blockquote expandable>отказалась от укола</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 12 мая →

**Шаг 5 — Главная карточка (ДИФ пропущен, НОВЫЙ accordion):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

❌ 💉 12 мая
<blockquote expandable>отказалась от укола</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

### ДИФ после закрытия → [💉 ДИФ] → новый цикл

**После "🟢 Уколола" (dif_phase=injected):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟢 💉 25 мая
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** → сразу календарь (по аналогии с Другое CLOSED → entry flow):
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 10 июня → главная карточка (новый ДИФ назначен, старый заменён):
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 10 июня через 27 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**После "❌ Отменить" (dif_phase=skipped):**
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

❌ 💉 12 мая
<blockquote expandable>отказалась от укола</blockquote>

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```
Нажимает **[💉 ДИФ]** → сразу календарь:
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```
Выбирает 10 июня → главная карточка (новый ДИФ назначен, старый заменён):
```
👩 Зулфия — просрочка месячных
27 лет  📍 Самаркандская
...

🟡 💉 10 июня через 27 дн.

[🌙 Месячные]  [🧪 Анализы]
[🔖 Другое]    [💉 ДИФ]
[✈️ Вылет]     [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

В обоих случаях: ДИФ закрыт → [💉 ДИФ] → сразу календарь → новый ДИФ назначен, старый заменён.

### ДИФ — технические изменения (аналоги Track C багов)

**Dispatcher (новый файл):** Track D сейчас НЕ имеет `dispatcher.py`. Нужно создать по аналогии с `track_c/dispatcher.py`:
- `dif_phase is None` or `injected` or `skipped` → сразу календарь (entry flow, без sub-card)
- `dif_phase == "rescheduled"` → sub-card

**Fold баги** в `potential/services/track_state/dif.py` (проверено по коду):
- DIF_RESCHEDULED (line 50-56) — `full_ru/full_uz` уже читаются из payload ✅. Без изменений.
- DIF_INJECTED (line 58-64) — **`dif_full_ru = ""`, `dif_full_uz = ""`** ❌ обнуляет accordion. Должен сохранять текущие значения: `dif_full_ru = dif_full_ru` (carry forward). Аналог Track C bug #8.
- DIF_SKIPPED (line 66-72) — **`dif_date = ev.created_at.date()`** ❌ дата = сегодня. Сейчас `dif_skip_flow` не имеет календаря, поэтому дата не попадает в payload. После добавления календаря (см. выше) handler запишет `skip_date` в payload, fold должен читать оттуда: `dif_date = date.fromisoformat(str(p["skip_date"]))`. Fallback на `ev.created_at.date()` для старых событий. `full_ru/full_uz` уже читаются из payload ✅.

**`dif_skip_flow.py` → compound 2-stage (аналог Track C #6):**
Currently one-step (LLM text → done). Must become compound: LLM text → calendar → done. Same pattern as `coke_stop_flow.py`. Service `mark_dif_skipped()` must accept `skip_date: date` param.

**Flow screens (аналоги Track C #1-4):**
- `flow_screen.py` — add `"dif"` branch in `build_flow_screen_text`: call `_build_dif_line`, render track line + accordion
- `dif_reschedule_flow.py` — pass `track_context="dif"` in `make_flow_screen_builder()` (line 56) and `show_stage2_calendar()` (line 98) + pass LLM result override
- `dif_skip_flow.py` — pass `track_context="dif"` in `make_flow_screen_builder()` (line 52) + pass LLM result override to new calendar
- `dif_ok_picker.py` — pass `track_context="dif"` in `build_flow_screen_text()` (line 165)

**Re-assignment after close:** DIF fold uses last-event-wins. New `DIF_RESCHEDULED` after `injected`/`skipped` replaces the old state automatically. No fold changes needed for re-assignment — only the dispatcher + entry flow.

---

## Scope exclusions
- **Полёт (✈️ Вылет)** — out of scope for S29. Same bugs exist but will be fixed in a separate phase.
- **Track B (🧪 Анализы / 🤒 Лечение)** — out of scope for S29. Bugs #9 and #10 apply to Track B too but Track B has many substages and will be addressed separately.

---

## Files affected

### Track C (Другое)
| File | What |
|---|---|
| `potential/features/potential_pipeline/handlers/track_c/other_reschedule_picker.py` | `track_context="other"` ×2; pass LLM result to stage-2 calendar |
| `potential/features/potential_pipeline/handlers/track_c/other_cancel_flow.py` | Rewrite: one-step → compound 2-stage + `track_context="other"` + pass LLM result to stage-2 |
| `potential/features/potential_pipeline/handlers/track_c/other_complete.py` | `track_context="other"` ×1 |
| `potential/features/potential_pipeline/handlers/track_c/states.py` | Add `waiting_cancel_date` state to `OtherCancelSG` |
| `potential/services/track_state/other.py` | Fold: `ACTION_EXTENDED` reads `full_ru/full_uz`; `ACTION_COMPLETED` reads `completion_date` + carries `full_ru/full_uz`; `ACTION_CANCELLED` reads `cancel_date` |
| `potential/services/other_service.py` | `cancel_other()` accepts `cancel_date` param |
| `potential/services/protocols.py` | `OtherCanceller.cancel_other()` signature: add `cancel_date: date` |
| `potential/features/potential_pipeline/handlers/track_c/other_text_flow.py` | **No change** (entry flow, track EMPTY) |

### Track D (ДИФ)
| File | What |
|---|---|
| `potential/features/potential_pipeline/handlers/track_d/dispatcher.py` | **New file**: route by `dif_phase` — None/injected/skipped → calendar entry; rescheduled → sub-card |
| `potential/features/potential_pipeline/handlers/track_d/dif_reschedule_flow.py` | `track_context="dif"` ×2; pass LLM result to stage-2 calendar |
| `potential/features/potential_pipeline/handlers/track_d/dif_skip_flow.py` | Rewrite: one-step → compound 2-stage + `track_context="dif"` + pass LLM result to stage-2 |
| `potential/features/potential_pipeline/handlers/track_d/dif_ok_picker.py` | `track_context="dif"` ×1 |
| `potential/features/potential_pipeline/handlers/track_d/states.py` | Add `waiting_skip_date` state to `DifSkipSG` |
| `potential/services/track_state/dif.py` | Fold: DIF_RESCHEDULED carries `full_ru/full_uz`; DIF_INJECTED reads date from payload + carries `full_ru/full_uz`; DIF_SKIPPED reads date from payload + carries `full_ru/full_uz` |
| `potential/services/dif_service.py` | `mark_dif_skipped()` accepts `skip_date: date` param |
| `potential/services/protocols.py` | `DifSkipper` signature: add `skip_date: date` |

### Track A (Месячные/Коки) — accordion override only
| File | What |
|---|---|
| `potential/features/potential_pipeline/handlers/track_a/period_reschedule_flow.py` | Pass LLM result to stage-2 calendar |
| `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py` | Pass LLM result to stage-2 calendar |

### Shared
| File | What |
|---|---|
| `potential/features/potential_pipeline/render/flow_screen.py` | Add `"other"` + `"dif"` branches; render accordion for ALL tracks (A, C, D); accept `full_*_override` for stage-2 |
| `potential/services/track_state/card_mode.py` | Fix: `!= EMPTY` → `== OTHER_ACTIVE` (one-line) |
| `potential/features/potential_pipeline/render/main_card.py` | Exclude WAITING_COKE from active check + update button style |

---

## Spec sync (MANDATORY — подробно, как работает каждая кнопка)
Update `docs/potential/` — подробно описать каждую кнопку каждого трека (Track C + Track D ДИФ): что происходит при нажатии, какие экраны, какие данные. Новый человек должен прочитать спек и понять ВСЁ без чтения кода:
- ALL flow screens (LLM + calendar) show track line WITH accordion, same as main card and sub-card
- If LLM produces new text, the next calendar shows the NEW text in accordion
- One-step flows without calendar go straight to main card with new text
- «Перенести» updates accordion to show reschedule reason (Track C + Track D)
- «Отменить» is 2-stage flow (text + calendar), date from calendar, accordion shows cancel reason (Track C + Track D)
- «Готово»/«Уколола» date from calendar, accordion preserved from current state (Track C + Track D)
- After closing Track C/D, trainee can re-create — old closed state is replaced
- ДИФ not assigned → [💉 ДИФ] → сразу календарь (no sub-card, no LLM)
- WAITING_COKE does not block "Другое" — only truly active actions block it
- Полёт and Track B out of scope — separate phase
