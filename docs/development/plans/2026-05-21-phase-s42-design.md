# Phase S42 — Track B button color + analyses flow bugs (design)

## Goal

Fix 2 bugs: (1) Track B button stays green after treatment completes, (2) analyses scheduling flow writes program_type to DB before calendar SAVE and renders calendar without card header.

---

## Bug 1 — `treatment_kind` stuck ACTIVE in `compute_track_b`

### Root cause

Two missing pieces in `potential/services/track_state/analysis.py`:

1. **Filter**: `_TRACK_B_CANCEL_REASONS` (line 74) contains only `NO_SHOW` and `NOT_TREATED`. `TREATMENT_COMPLETED` is missing → `_is_track_b()` rejects `ACTION_CANCELLED(treatment_completed)` events before they reach the fold loop.
2. **Handler**: The `ACTION_CANCELLED` block (line 361) handles `no_show` and `not_treated` but has no branch for `treatment_completed` → even if the event passed the filter, `_treatment_kind` would stay `ACTIVE`.

Without both fixes the bug persists. Fix 2 without fix 1 is dead code.

## Affected flows

- **Normal treatment completion** (`analysis_service.py:241`): treatment done → manager clicks "Лечение завершено" → `ACTION_CANCELLED(treatment_completed)` → not processed by `compute_track_b` → `_treatment_kind` stays `ACTIVE`.
- **GLOBAL STOP** (`analysis_service.py:672-681`): doctor rejection force-closes active treatment with the same `treatment_completed` event → also not processed. Button is already `"danger"` via `is_doctor_rejected` priority in `compute_track_b_btn_style`, so the visual bug is masked. But `_treatment_kind` is still incorrect internally.

## BEFORE / AFTER

**BEFORE:** analysis → submitted → treatment_needed → treatment scheduled → treatment completed → new analysis scheduled → Track B button **green** (wrong: `_treatment_kind == ACTIVE`).

**AFTER:** …→ treatment completed → `_treatment_kind = CLOSED_SUCCESS` → new analysis scheduled → Track B button color determined by new analysis state (blue if waiting, green if active).

## Bug — exact location and fix

### Fix 1: event filter (`analysis.py:74`)

**BEFORE:**
```python
_TRACK_B_CANCEL_REASONS: Final[frozenset[str]] = frozenset(
    {ReasonCode.NO_SHOW.value, ReasonCode.NOT_TREATED.value},
)
```

**AFTER:**
```python
_TRACK_B_CANCEL_REASONS: Final[frozenset[str]] = frozenset(
    {
        ReasonCode.NO_SHOW.value,
        ReasonCode.NOT_TREATED.value,
        ReasonCode.TREATMENT_COMPLETED.value,
    },
)
```

### Fix 2: cancel handler (`analysis.py`, `ACTION_CANCELLED` block, after the `not_treated` branch)

**Template:** follow `not_treated` handler (line 386-403) but with `CLOSED_SUCCESS`.

**AFTER (new elif):**
```python
elif rc == ReasonCode.TREATMENT_COMPLETED.value and treatment_event_id is not None:
    _treatment_kind = TrackBStageKind.CLOSED_SUCCESS
    treatment_chain_ids = set()
    treatment_event_id = None
```

No change to `state` — the next event (`ACTION_SCHEDULED(kind=analysis)` or `CONTACT_REJECTED`) sets the appropriate overall state. `compute_treatment.py` already handles `treatment_completed` correctly (line 99-121) — this fix only touches `compute_track_b`.

## Reference: parallel in compute_treatment.py

`compute_treatment.py:99-121` handles `treatment_completed` correctly:
- Sets `kind = TrackBStageKind.CLOSED_SUCCESS`
- Clears `chain_ids` and `treatment_event_id`
- Reads `completion_date` from payload

The fix in `compute_track_b` mirrors this behavior for the `_treatment_kind` field.

## Test

Event chain: `ACTION_SCHEDULED(analysis)` → `ANALYSIS_SUBMITTED` → `ANALYSIS_RESULT(treatment_needed)` → `ACTION_SCHEDULED(treatment)` → `ACTION_CANCELLED(treatment_completed)`.

Assert: `track_b.treatment_kind == TrackBStageKind.CLOSED_SUCCESS`.

Secondary: append `ACTION_SCHEDULED(analysis, is_retake=True)` after. Assert: `track_b.analyses_kind == ACTIVE`, `track_b.treatment_kind == CLOSED_SUCCESS`.

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/analysis.py` | Add `TREATMENT_COMPLETED` to filter + add handler |
| `tests/potential/services/track_state/test_analysis.py` | New test for treatment_completed transition |

---

## Bug 2 — analyses calendar: early DB write + missing header

### Problem

When trainee picks a program (Сурмама / Сурмама + донор) and enters the analyses calendar:
1. `program_type` writes to DB **immediately** on selection — before the calendar SAVE. If trainee cancels, the program_type is already changed.
2. Calendar renders **without card header** — only shows "✏️ Назначить анализы / В какой день она придёт?" instead of subcard header + track lines + "«Выбери дату»".

Both caused by `handle_program_choice_pick` (`program_choice.py:145-178`):
- Line 166: `setter.set_program_type()` called immediately (should be deferred to SAVE)
- Line 178: `enter_analyses_picker(callback, state, int(contact_id), False)` — no `card`, no `program_type`

### Reference: correct behavior (doctor_1st_entry_picker)

`enter_doctor_1st_picker` (`doctor_1st_entry_picker.py:54-100`):
- Always fetches card (line 64)
- Builds header via `build_flow_screen_text(card=card, track_context="doctor_1st")` (line 87)
- Calendar shows: subcard header + program + track lines + "«Выбери дату»"

### BEFORE / AFTER

**BEFORE (Сурмама selected, first time):**
```
✏️ Назначить анализы
В какой день она придёт?

[календарь]
[◀ Отмена]
```
Program_type already written to DB. Cancel leaves orphan change.

**AFTER:**
```
🐣 Барно Азимова
28 лет 📍 Самаркандская

🐣 Сурмама

«Выбери дату»

[календарь]
[◀ Отмена]
```
Program_type in FSM only. Cancel → FSM cleared, DB unchanged. SAVE → write program_type + appointment together.

### Fix — `program_choice.py:handle_program_choice_pick`

**BEFORE:**
```python
program_type = _ACTION_TO_PROGRAM[callback_data.action]
updated = await setter.set_program_type(
    contact_id=int(contact_id),
    telegram_id=telegram_id,
    program_type=program_type,
)
await enter_analyses_picker(callback, state, int(contact_id), False)
```

**AFTER:**
```python
program_type = _ACTION_TO_PROGRAM[callback_data.action]
await state.update_data(pending_program_type=program_type)
card = await card_fetcher.fetch_card(
    contact_id=int(contact_id),
    telegram_id=telegram_id,
)
await enter_analyses_picker(
    callback, state, int(contact_id), False,
    card=card, program_type=program_type,
)
```

Add `card_fetcher: CardFetcher` to `handle_program_choice_pick` params + `FromDishka[CardFetcher]` to `on_pick` router handler. Remove `setter` param (no longer needed here).

### Fix — `analyses_picker.py:enter_analyses_picker`

Add `program_type: str | None = None` parameter. Pass to `build_flow_screen_text`:

**BEFORE:**
```python
header = build_flow_screen_text(card=card, track_context="analyses")
```

**AFTER:**
```python
header = build_flow_screen_text(
    card=card, track_context="analyses", program_type=program_type,
)
```

### Fix — `analyses_picker.py:on_calendar_step` (SAVE handler)

Add `setter: FromDishka[ProgramTypeSetter]` dependency. Read pending program_type from FSM, write to DB before appointment:

**AFTER (insert before `saver.save_analyses_appointment`):**
```python
pending_pt = data.get("pending_program_type")
if pending_pt is not None:
    await setter.set_program_type(
        contact_id=entity_id,
        telegram_id=telegram_id,
        program_type=pending_pt,
    )
```

### Fix — `analyses_picker.py:on_cancel`

No change. `state.set_state(None)` preserves FSM data but `fire_and_forget_sub_track_b_menu_render` fetches card from DB — shows original program_type.

### Test

1. Pick "Сурмама + донор" → cancel calendar → assert `contact.program_type` unchanged in DB.
2. Pick "Сурмама" → select date → assert `contact.program_type == "surrogate"` AND analyses appointment created.
3. Calendar header contains subcard header with selected program_type.

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/program_choice.py` | Remove DB write, store in FSM, fetch card, pass to picker |
| `potential/features/potential_pipeline/handlers/track_b/analyses_picker.py` | Add `program_type` param, write program_type in SAVE handler |
| `tests/potential/features/potential_pipeline/handlers/track_b/test_program_choice.py` | Update tests for deferred write |
| `tests/potential/features/potential_pipeline/handlers/track_b/test_analyses_picker.py` | Test header rendering + program_type persistence |

---

## Bug 3 — `appointment_event_id` lost when treatment scheduled

### Problem

Clicking "🟢 Сдала" on the analyses waiting sub-card does nothing. The handler (`analyses_submit.py:89`) finds `card.track_b.appointment_event_id == None` and silently returns.

Reproduced on contact_id=24 with real data.

### Root cause

`analysis.py:184-197` — the `TREATMENT_ACTIVE` state constructor does not pass `appointment_event_id`:

```python
state = AnalysisTrackState(
    kind=TrackStateKind.TREATMENT_ACTIVE,
    appointment_date=appointment_date,
    # appointment_event_id NOT passed → defaults to None
    treatment_end_date=treatment_end_date,
    treatment_event_id=treatment_event_id,
    ...
)
```

The local variable `appointment_event_id` still holds the correct value from `ACTION_SCHEDULED(analysis)`, but it's not included in the new state. Every subsequent state inherits `None`.

### BEFORE / AFTER

**Event flow:**
```
503: ACTION_SCHEDULED(analysis) → appointment_event_id = 503
506: ACTION_SCHEDULED(treatment) → state = TREATMENT_ACTIVE, appointment_event_id = None ← BUG
```

**BEFORE:** "🟢 Сдала" → handler reads `track_b.appointment_event_id == None` → silent return → nothing happens.

**AFTER:** "🟢 Сдала" → handler reads `track_b.appointment_event_id == 503` → calendar opens → trainee picks date → analyses submitted → main card.

### Fix

`analysis.py:184`, add one line to the `TREATMENT_ACTIVE` constructor:

**BEFORE:**
```python
state = AnalysisTrackState(
    kind=TrackStateKind.TREATMENT_ACTIVE,
    appointment_date=appointment_date,
    treatment_end_date=treatment_end_date,
```

**AFTER:**
```python
state = AnalysisTrackState(
    kind=TrackStateKind.TREATMENT_ACTIVE,
    appointment_date=appointment_date,
    appointment_event_id=appointment_event_id,
    treatment_end_date=treatment_end_date,
```

### Test

Event chain: `ACTION_SCHEDULED(analysis)` → `ANALYSIS_RESULT(treatment_needed)` → `ACTION_SCHEDULED(treatment)`.

Assert: `track_b.appointment_event_id == analysis_event_id` (not None).

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/analysis.py` | Add `appointment_event_id` to TREATMENT_ACTIVE constructor |
| `tests/potential/services/track_state/test_analysis.py` | Test appointment_event_id preserved through treatment |

---

## Bug 4 — program_type missing from subcard headers

### Problem

8 sub-card renders call `build_subcard_header(card)` without `program_type`. Result: program line (e.g. "🐣 Сурмама") never shown on sub-cards, even when the contact has a program_type set.

3 sub-cards already pass it correctly (`sub_dif`, `sub_donor_verdict`, `sub_final_new`). Flow screens (`flow_screen.py`) also pass it correctly via `compute_effective_program`.

### BEFORE / AFTER

**BEFORE:**
```
🐣 Барно Азимова
28 лет 📍 Самаркандская

✏️ 14 мая ⚠️ 7 дн. назад
```

**AFTER:**
```
🐣 Барно Азимова
28 лет 📍 Самаркандская

🐣 Сурмама

✏️ 14 мая ⚠️ 7 дн. назад
```

If program_type is None — nothing changes (no program line shown).

### Fix

Each of the 8 files: `build_subcard_header(card)` → `build_subcard_header(card, program_type=compute_effective_program(card.contact, card.events))`. Add import of `compute_effective_program` where missing.

| File | Line |
|---|---|
| `potential/features/potential_pipeline/render/sub_analyses_waiting.py` | 49 |
| `potential/features/potential_pipeline/render/sub_analyses_result.py` | 45 |
| `potential/features/potential_pipeline/render/sub_doctor_1st.py` | 42 |
| `potential/features/potential_pipeline/render/sub_treatment.py` | 55 |
| `potential/features/potential_pipeline/render/sub_period.py` | 45 |
| `potential/features/potential_pipeline/render/sub_coke.py` | 45 |
| `potential/features/potential_pipeline/render/sub_other.py` | 52 |
| `potential/features/potential_pipeline/render/sub_finale.py` | 46 |

### Test

Any sub-card render with a contact that has `program_type` set → header contains program line.

---

## Bug 5 — reschedule expandable text lost after "Сдала"

### Problem

When analyses appointment was rescheduled (ACTION_EXTENDED with full_ru/full_uz), the expandable text shows on the sub-card but disappears from the main card after clicking "🟢 Сдала".

Sub-card shows: `🟢 🧪 14 мая` + `❝ Причина не установлена. ❞`
Main card after submit shows: `🟢 🧪 14 мая` without expandable.

### Root cause — 3 missing `full_ru`/`full_uz` propagations

**1. `analysis.py:207-220`** — ACTION_EXTENDED analysis handler doesn't store text:

```python
state = AnalysisTrackState(
    kind=TrackStateKind.ANALYSIS_ACTIVE,
    substage=...,
    appointment_date=appointment_date,
    appointment_event_id=appointment_event_id,
    # full_ru/full_uz NOT passed
)
```

**Fix:** add to constructor:
```python
    full_ru=str(p.get("full_ru", "")),
    full_uz=str(p.get("full_uz", "")),
```

**2. `analysis.py:283-293`** — ANALYSIS_SUBMITTED handler doesn't preserve text from prior state:

```python
state = AnalysisTrackState(
    kind=TrackStateKind.ANALYSIS_ACTIVE,
    substage="doctor_1st_waiting",
    ...
    # full_ru/full_uz NOT preserved
)
```

**Fix:** add to constructor:
```python
    full_ru=state.full_ru,
    full_uz=state.full_uz,
```

**3. `track_b_line.py:46`** — doctor_1st_waiting renderer doesn't output expandable:

```python
lines.append(_analyses_done_line(state.appointment_date, today))  # no full_ru
```

**Fix:** replace with inline TrackLine that includes expandable:
```python
lines.append(TrackLine(
    sort_date=state.appointment_date,
    text=f"🟢 🧪 {format_day_month_short(state.appointment_date, today=today)}",
    full_ru=state.full_ru,
    full_uz=state.full_uz,
))
```

Note: `_analyses_done_line` stays unchanged — other callers (closed_success, closed_negative, treatment_active) don't need expandable on the analyses done line.

### BEFORE / AFTER

**BEFORE (main card after "Сдала" 22 июня, appointment was rescheduled):**
```
🟢 🧪 14 мая
🟡 🥼 22 июн.
```

**AFTER:**
```
🟢 🧪 14 мая
❝ Причина не установлена. ❞
🟡 🥼 22 июн.
```

### Test

Event chain: `ACTION_SCHEDULED(analysis)` → `ACTION_EXTENDED(full_ru="Перенос: болезнь")` → `ANALYSIS_SUBMITTED`.

Assert: `track_b.full_ru == "Перенос: болезнь"`.
Assert: main card track line for analyses_done includes expandable block.

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/analysis.py` | Store full_ru/full_uz in ACTION_EXTENDED + preserve in ANALYSIS_SUBMITTED |
| `potential/features/potential_pipeline/render/track_b_line.py` | Output expandable on doctor_1st_waiting analyses_done line |
| `tests/potential/services/track_state/test_analysis.py` | Test full_ru preserved through extension → submission |

---

## Bug 6 — verdict_treatment_flow: wrong track_context + missing dynamic prompt

### Problem 1: wrong track lines

`verdict_treatment_flow.py:75` passes `track_context="analyses"` → flow screen shows analyses track line (🧪) instead of treatment (🤒).

**Fix:** `track_context="analyses"` → `track_context="treatment"`. One line.

### Problem 2: static prompt when supplementing treatment

When treatment already exists and trainee clicks "Лечение" again to supplement it, the prompt shows generic **«Введите текст...»**. Should show **«⚠️ Дополни текущее лечение...»** so the manager understands the text will be appended, not replaced.

Currently `prompt_text=flow_prompt_text_input` is static — same text regardless of treatment state.

**Fix:** add optional `dynamic_prompt: AsyncScreenBuilder | None` field to `TextInputLLMConfig`. In the entry handler (`libs/flows/text_input_llm.py`), if `dynamic_prompt` is set, call it (has container access → can fetch card) and use its result instead of `prompt_text`. Then in `verdict_treatment_flow.py`, pass a `dynamic_prompt` that checks `card.treatment.kind == ACTIVE` → returns bilingual **«⚠️ Дополни текущее лечение...»** / **«⚠️ Joriy davolashni to'ldiring...»**.

### BEFORE / AFTER

**BEFORE (treatment exists):**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟢 ✏️ 22 мая            ← wrong emoji (analyses)

«Введите текст...»      ← generic prompt
```

**AFTER:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟡 🤒 сегодня            ← correct emoji (treatment)
❝ existing treatment ❞

«⚠️ Дополни текущее лечение...»
```

**AFTER LLM input (no treatment yet):**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟡 🥼 сегодня

«Введите текст...»
```

**AFTER LLM input (treatment exists):**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟡 🥼 сегодня
❝ 1. Высокий ТТГ...
2. Через месяц — сдать ТТГ ❞

«⚠️ Дополни текущее лечение...»
```

### Problem 3: stage 2 calendar missing track line + entered text

Same as bug 9 pattern. `verdict_treatment_flow.py:135-141`: `show_stage2_calendar` called without `track_context` and `full_ru_override`.

**BEFORE (calendar after entering treatment text):**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

«Выбери дату»
```

**AFTER (no previous treatment):**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟡 🥼 сегодня
❝ Хламидиоз, доксициклин... ❞

«Выбери дату»
```

**AFTER (previous treatment exists — all merged in one expandable):**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟡 🥼 сегодня
❝ 1. Высокий ТТГ...
2. Через месяц — сдать ТТГ
3. Хламидиоз, доксициклин... ❞

«Выбери дату»
```

**Fix** (`verdict_treatment_flow.py:135-141`):

**BEFORE:**
```python
await show_stage2_calendar(
    bot=bot,
    ctx=ctx,
    cancel_label=FlowPrompts.calendar_cancel_label(),
    card_fetcher=card_fetcher,
    lang=_lang_var.get(),
)
```

**AFTER:**
```python
await show_stage2_calendar(
    bot=bot,
    ctx=ctx,
    cancel_label=FlowPrompts.calendar_cancel_label(),
    card_fetcher=card_fetcher,
    lang=_lang_var.get(),
    track_context="doctor_1st",
    full_ru_override=ctx.full_ru,
    full_uz_override=ctx.full_uz,
)
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py` | `track_context="treatment"` → `"doctor_1st"` on LLM screen (line 75) + add 3 params to `show_stage2_calendar` (line 135) + `dynamic_prompt` for supplement mode |
| `libs/flows/text_input_llm.py` | Add `dynamic_prompt` field to `TextInputLLMConfig` + conditional in entry handler |
| `potential/features/potential_pipeline/templates/doctor_1st_templates.py` | New bilingual prompt `«⚠️ Дополни текущее лечение...»` |

---

## Bug 7 — verdict_ok calendar missing doctor_1st track line

### Problem

After clicking "🟢 Подходит" on doctor_1st sub-card, calendar screen shows no track line — only header + «Выбери дату».

### Root cause

`verdict_ok.py:94`: `build_flow_screen_text(card=card)` — no `track_context` → no track line rendered.

### BEFORE / AFTER

**BEFORE:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

«Выбери дату»
```

**AFTER:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🥼 сегодня

«Выбери дату»
```

### Fix

`verdict_ok.py:94`:

**BEFORE:**
```python
header = build_flow_screen_text(card=card)
```

**AFTER:**
```python
header = build_flow_screen_text(card=card, track_context="doctor_1st")
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/verdict_ok.py` | Add `track_context="doctor_1st"` |

---

## Bug 8 — verdict_rejected_flow wrong track_context

### Problem

After clicking "🔴 Не подходит" on doctor_1st sub-card, LLM input screen shows analyses track line (`🟢 ✏️ 22 мая`) instead of doctor_1st.

### Root cause

`verdict_rejected_flow.py:68`: `track_context="analyses"` — should be `"doctor_1st"`.

### BEFORE / AFTER

**BEFORE:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟢 ✏️ 22 мая              ← analyses

«Введите текст...»
```

**AFTER:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🥼 сегодня                 ← doctor_1st

«Введите текст...»
```

### Fix

`verdict_rejected_flow.py:68`:

**BEFORE:**
```python
screen_builder=make_flow_screen_builder(track_context="analyses"),
```

**AFTER:**
```python
screen_builder=make_flow_screen_builder(track_context="doctor_1st"),
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py` | `track_context="doctor_1st"` |

---

## Bug 9 — verdict_rejected stage 2 calendar missing track line + entered text

### Problem

After entering rejection reason ("Камни в почках") and transitioning to calendar, the screen shows only header + «Выбери дату» without doctor_1st track line or the entered text.

### Root cause

`verdict_rejected_flow.py:123-129`: `show_stage2_calendar` called without `track_context` and without `full_ru_override`/`full_uz_override`.

### BEFORE / AFTER

**BEFORE:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

«Выбери дату»
```

**AFTER:**
```
🐣 Дурдона Хасанова
23 лет 📍 Наманганская

🐣 Сурмама + донор

🟡 🥼 сегодня
❝ Камни в почках. ❞

«Выбери дату»
```

### Fix

`verdict_rejected_flow.py:123-129`:

**BEFORE:**
```python
await show_stage2_calendar(
    bot=bot,
    ctx=ctx,
    cancel_label=FlowPrompts.calendar_cancel_label(),
    card_fetcher=card_fetcher,
    lang=_lang_var.get(),
)
```

**AFTER:**
```python
await show_stage2_calendar(
    bot=bot,
    ctx=ctx,
    cancel_label=FlowPrompts.calendar_cancel_label(),
    card_fetcher=card_fetcher,
    lang=_lang_var.get(),
    track_context="doctor_1st",
    full_ru_override=ctx.full_ru,
    full_uz_override=ctx.full_uz,
)
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py` | Add 3 params to `show_stage2_calendar` call |

---

## Bug 10 — "В архив" button danger after doctor rejection

### Problem

After doctor rejects, ALL buttons are danger (red) including "В архив". Manager needs to archive the contact but "В архив" looks blocked.

### Root cause

`main_card.py:247-267`: `_archive_callback_buttons` checks `is_any_track_active(card)` → True (tracks still active, partly due to bug 1) → both "В обзвон" and "В архив" become danger.

No special case for doctor rejection.

### Fix

`main_card.py:251` — add `_is_doctor_rejected` check before `is_any_track_active`:

**BEFORE:**
```python
def _archive_callback_buttons(card):
    if is_any_track_active(card):
        return (... both danger ...)
    return (... both primary ...)
```

**AFTER:**
```python
def _archive_callback_buttons(card):
    if _is_doctor_rejected(card):
        return (
            styled_button(
                MainCardTemplates.btn_return_to_queue(),
                PotCard(action=CardAction.RETURN_TO_QUEUE).pack(),
                style="danger",
            ),
            _btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE),
        )
    if is_any_track_active(card):
        return (... both danger ...)
    return (... both primary ...)
```

"В обзвон" stays danger (blocked). "В архив" becomes primary (blue, actionable).

### Files affected

| File | Change |
|---|---|
| `main_card.py` | Add `_is_doctor_rejected` branch in `_archive_callback_buttons` |

---

## Bug 11 — doctor_1st/doctor_2nd events not tracked in compute_track_b chain

### Problem

After doctor rejection, track lines still show active states (🟡/🟠) instead of closed (🟢). `compute_track_b` diverges from per-stage computes:

| Field | compute_track_b (wrong) | per-stage (correct) |
|---|---|---|
| treatment_kind | active | closed_success |
| doctor_1st_kind | active | closed_negative |

### Root cause

`ANALYSIS_RESULT` events reference `doctor_1st_scheduled` via `previous_event_id`:
```
498: ANALYSIS_RESULT prev=497 (doctor_1st) → NOT in analysis_chain_ids → SKIPPED
515: ANALYSIS_RESULT prev=514 (doctor_1st) → SKIPPED (rejected!)
```

`compute_track_b` ACTION_SCHEDULED has no handler for `kind == "doctor_1st"` or `kind == "doctor_2nd"`. These events pass the `_TRACK_B_SCHEDULED_KINDS` filter but fall through the fold loop without adding to `analysis_chain_ids`.

Result: ALL doctor verdicts (ok, treatment_needed, rejected) are silently skipped in the monolith.

### Fix

`analysis.py`, ACTION_SCHEDULED block, add after the `treatment` handler:

```python
elif kind == "doctor_1st":
    analysis_chain_ids.add(ev.id)
elif kind == "doctor_2nd":
    analysis_chain_ids.add(ev.id)
```

This lets `ANALYSIS_RESULT` events match via `previous_event_id` and process verdicts (ok → CLOSED_SUCCESS, rejected → CLOSED_NEGATIVE, treatment_needed → state update).

Combined with bug 1 fix (treatment_completed filter), all track states will match per-stage computes after GLOBAL STOP.

### Test

Reproduce with contact 26 event chain. After fix:
- `track_b.doctor_1st_kind == CLOSED_NEGATIVE`
- `track_b.treatment_kind == CLOSED_SUCCESS` (with bug 1 fix)
- `track_b.kind == closed_negative`

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/analysis.py` | Add doctor_1st/doctor_2nd to analysis_chain_ids in ACTION_SCHEDULED |
| `tests/potential/services/track_state/test_analysis.py` | Test doctor verdict processing in monolith |

---

## Bug 12 — "В обзвон" shows wrong popup after doctor rejection

### Problem

After doctor rejection, clicking "В обзвон" shows "⚠️ Завершите активные действия" instead of "⚠️ Врач отказал — действия заблокированы".

### Root cause

`card.py:387`: `is_any_track_active(card)` checked BEFORE `card.mode == CardMode.REJECTED` (line 395). Due to bug 11, tracks still appear active → "Завершите активные действия" popup → REJECTED check at line 395 never reached.

### Fix

`card.py:387` — insert `_is_doctor_rejected` check before `is_any_track_active`:

**BEFORE:**
```python
if is_any_track_active(card):
    callback_answer.text = MainCardTemplates.popup_active_tracks_block_action()
    return
if card.mode == CardMode.REJECTED:
    ...
```

**AFTER:**
```python
if _is_doctor_rejected(card):
    callback_answer.text = MainCardTemplates.popup_doctor_rejected()
    return
if is_any_track_active(card):
    callback_answer.text = MainCardTemplates.popup_active_tracks_block_action()
    return
if card.mode == CardMode.REJECTED:
    ...
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/card.py` | Add `_is_doctor_rejected` guard before `is_any_track_active` in RETURN_TO_QUEUE |

---

## Bug 13 — popup "Лечение назначает только врач" missing ⚠️

### Problem

Blocking popup on treatment button missing ⚠️ prefix. All other blocking popups have it.

### Fix

`potential/features/potential_pipeline/templates/track_b_menu.py:33-34`:

**BEFORE:**
```python
ru="Лечение назначает только врач",
uz="Davolashni faqat shifor belgilaydi",
```

**AFTER:**
```python
ru="⚠️ Лечение назначает только врач",
uz="⚠️ Davolashni faqat shifor belgilaydi",
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/templates/track_b_menu.py` | Add ⚠️ to popup text |

---

## Bug 14 — treatment_prolong prompt "Введите текст" → "⛔ Лечение будет перезаписано"

### Problem

Treatment prolong flow (`treatment_prolong_flow.py`) uses generic **«Введите текст...»** prompt. Since prolong OVERWRITES treatment text completely (not appends), manager needs to know this is destructive.

### Fix

`treatment_prolong_flow.py` — replace `flow_prompt_text_input` with custom static prompt:

```python
async def _prolong_prompt(tid: int, eid: int, lang: str) -> str:
    return _t(
        ru="<b>«⛔ Лечение будет перезаписано»</b>",
        uz="<b>«⛔ Davolash qayta yoziladi»</b>",
    )
```

Line 64: `prompt_text=flow_prompt_text_input` → `prompt_text=_prolong_prompt`.

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py` | Custom `_prolong_prompt` function + use in config |
