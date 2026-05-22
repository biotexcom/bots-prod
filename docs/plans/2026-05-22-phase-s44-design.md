# Phase S44 — main card button reads per-stage computes instead of monolith (design)

## Goal

Fix: 🧪🥼🤒 button on the main card stays green forever after analyses close. Same stale-green applies to archive/return buttons and active_count (Другое blocking).

---

## Root cause

`_is_track_b_any_stage_active(track_b)` in `main_card.py:210-216` reads stage kinds from the **monolith** `compute_track_b` (`card.track_b.analyses_kind`, `.doctor_1st_kind`, `.treatment_kind`, `.doctor_2nd_kind`).

The monolith has **auto-transitions** that the per-stage computes do not:
- `ANALYSIS_SUBMITTED` → monolith sets `_doctor_1st_kind = ACTIVE` (analysis.py:291). Per-stage `compute_doctor_1st` stays EMPTY until explicit `ACTION_SCHEDULED(kind=doctor_1st)`.
- `ANALYSIS_RESULT(treatment_needed)` → monolith sets `_treatment_kind = ACTIVE` (analysis.py:186). Per-stage `compute_treatment` only activates on `ACTION_SCHEDULED(kind=treatment)`.
- New analysis cycle (`ACTION_SCHEDULED(kind=analysis)`) → monolith resets `_analyses_kind` and `_doctor_1st_kind` but **NOT** `_treatment_kind` and `_doctor_2nd_kind` (analysis.py:158-163, comment: `# S32: only reset analyses-chain state, NOT treatment/donor`). Per-stage computes reset ALL their state.

After S36, stages are independent. Each activates only on its own `ACTION_SCHEDULED`. The monolith's coupled auto-transitions create **stale ACTIVE kinds** that never clear.

## Repro scenario

1. Trainee schedules analyses → `_analyses_kind = ACTIVE` → 🧪🥼🤒 GREEN ✓
2. Trainee clicks "🟢 Сдала" → `ANALYSIS_SUBMITTED` → monolith: `_analyses_kind = CLOSED_SUCCESS`, **`_doctor_1st_kind = ACTIVE`** (auto-transition, line 291)
3. Per-stage `compute_doctor_1st`: still EMPTY (no `ACTION_SCHEDULED(kind=doctor_1st)` event)
4. `_is_track_b_any_stage_active(card.track_b)` → `ACTIVE in (..., doctor_1st_kind=ACTIVE, ...)` → **True**
5. 🧪🥼🤒 stays GREEN forever. Trainee never scheduled 🥼, but monolith thinks it's active.

Same pattern for `_treatment_kind` (stays ACTIVE across analysis cycles if treatment was never completed) and `_doctor_2nd_kind`.

## Impact — all downstream consumers

`_is_track_b_any_stage_active` is called by **3 functions**, all in `main_card.py`:

| Function | Line | Effect of stale ACTIVE |
|---|---|---|
| `compute_track_b_btn_style()` | 231 | 🧪🥼🤒 button stays green when it should be blue |
| `count_active_actions()` | 174 | active_count inflated → 🔖 Другое button stays red (blocked) when it shouldn't |
| `is_any_track_active()` | 241 | ↩️ В обзвон + 🗑 В архив buttons stay red when they should be blue |

## Fix

Replace monolith stage kinds with per-stage compute results in `_is_track_b_any_stage_active`.

### BEFORE (main_card.py:210-216)

```python
def _is_track_b_any_stage_active(track_b: AnalysisTrackState) -> bool:
    return TrackBStageKind.ACTIVE in (
        track_b.analyses_kind,
        track_b.doctor_1st_kind,
        track_b.treatment_kind,
        track_b.doctor_2nd_kind,
    )
```

### AFTER

```python
def _is_track_b_any_stage_active(card: PotentialCardData) -> bool:
    return TrackBStageKind.ACTIVE in (
        card.analyses.kind,
        card.doctor_1st.kind,
        card.treatment.kind,
        card.doctor_2nd.kind,
    )
```

### Call site updates (4 places)

**1. `count_active_actions` (line 174)**
```python
# BEFORE
if _is_track_b_any_stage_active(card.track_b):
# AFTER
if _is_track_b_any_stage_active(card):
```

**2. `compute_track_b_btn_style` (line 231)**
The function currently takes `track_b: AnalysisTrackState`. Change to take `card: PotentialCardData`:

```python
# BEFORE
def compute_track_b_btn_style(
    *,
    track_b: AnalysisTrackState,
    track_c: OtherTrackState,
    is_doctor_rejected: bool,
    anketa_incomplete: bool,
) -> ButtonStyle:
    ...
    if _is_track_b_any_stage_active(track_b):
        return "success"

# AFTER
def compute_track_b_btn_style(
    *,
    card: PotentialCardData,
    track_c: OtherTrackState,
    is_doctor_rejected: bool,
    anketa_incomplete: bool,
) -> ButtonStyle:
    ...
    if _is_track_b_any_stage_active(card):
        return "success"
```

And the call site (line 303-308):
```python
# BEFORE
style_b = compute_track_b_btn_style(
    track_b=card.track_b,
    track_c=card.track_c,
    is_doctor_rejected=_is_doctor_rejected(card),
    anketa_incomplete=anketa_incomplete,
)

# AFTER
style_b = compute_track_b_btn_style(
    card=card,
    track_c=card.track_c,
    is_doctor_rejected=_is_doctor_rejected(card),
    anketa_incomplete=anketa_incomplete,
)
```

**3. `is_any_track_active` (line 241)**
```python
# BEFORE
or _is_track_b_any_stage_active(card.track_b)
# AFTER
or _is_track_b_any_stage_active(card)
```

### Test updates

`tests/potential/features/potential_pipeline/render/test_main_card_archive_color.py` constructs `_card()` with `track_b=AnalysisTrackState(analyses_kind=TrackBStageKind.ACTIVE)` to test `is_any_track_active`. After the fix, `is_any_track_active` reads `card.analyses.kind` instead of `card.track_b.analyses_kind`. Tests that set only `track_b` stage kinds must ALSO set the corresponding per-stage fields.

Example fix for `test_track_b_active` (line 92-99):
```python
# BEFORE
def test_track_b_active(self) -> None:
    card = _card(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            analyses_kind=TrackBStageKind.ACTIVE,
        ),
    )
    assert is_any_track_active(card) is True

# AFTER — per-stage field drives the check
from potential.models.analyses_state import AnalysesState
def test_track_b_active(self) -> None:
    card = _card(
        analyses=AnalysesState(kind=TrackBStageKind.ACTIVE),
    )
    assert is_any_track_active(card) is True
```

`_card()` helper needs `analyses`, `treatment`, `doctor_2nd` optional params (it already has `doctor_1st`).

### New test — the actual bug scenario

```python
def test_monolith_stale_treatment_does_not_make_button_green(self) -> None:
    """S44: monolith treatment_kind=ACTIVE but per-stage treatment=EMPTY → not active."""
    card = _card(
        track_b=AnalysisTrackState(
            kind=TrackStateKind.ANALYSIS_ACTIVE,
            treatment_kind=TrackBStageKind.ACTIVE,  # stale monolith
        ),
        # card.treatment defaults to TreatmentState() → kind=EMPTY
    )
    assert is_any_track_active(card) is False
```

## Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/main_card.py` | `_is_track_b_any_stage_active` signature + body + 3 call sites + `compute_track_b_btn_style` signature + 1 call site |
| `tests/potential/features/potential_pipeline/render/test_main_card_archive_color.py` | Update `_card()` helper, update existing tests to set per-stage fields, add stale-monolith regression test |

---

## Bug 2 — Calendar cancel returns to submenu instead of program choice

### Problem

When trainee enters the analyses flow from Track B submenu:

```
Track B submenu → 🧪 Анализы → program choice screen → pick program → calendar → ◀ Отмена → ???
```

**Current:** ◀ Отмена on the calendar returns to **Track B submenu** (skips program choice).
**Expected:** ◀ Отмена returns to **program choice screen** (one step back).

This applies both when picking a program for the first time (`program_type=NULL`) and when re-selecting (`program_type` already set).

### Root cause

`analyses_picker.py:on_cancel` (line 226-243) calls `fire_and_forget_sub_track_b_menu_render` — renders the Track B submenu directly. Should call `enter_program_choice()` to return to the program choice screen.

No circular import risk: `program_choice.py` imports `enter_analyses_picker` from `analyses_picker.py` via **lazy import** inside a function body (line 131). So `analyses_picker.py` can safely import `enter_program_choice` at module level.

### BEFORE (`analyses_picker.py:221-243`)

```python
    @parent.callback_query(
        StateFilter(AnalysesPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_track_b_menu_render(
            bot,
            telegram_id,
            card=card,
            msg_id=entry_msg_id,
        )
```

### AFTER

```python
    @parent.callback_query(
        StateFilter(AnalysesPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        await enter_program_choice(
            cb,
            state,
            entity_id,
            card_fetcher=card_fetcher,
            program_type=card.contact.program_type,
            settings=settings,
        )
```

### Import changes (`analyses_picker.py`)

**Add:**
```python
from potential.features.potential_pipeline.handlers.track_b.program_choice import (
    enter_program_choice,
)
```

**Remove** (only used by old `on_cancel`):
```python
from potential.features.potential_pipeline.render.sub_track_b_menu import (
    fire_and_forget_sub_track_b_menu_render,
)
```

### DI param changes

- Remove: `bot: FromDishka[Bot]` — no longer needed (was only for `fire_and_forget_sub_track_b_menu_render`)
- Add: `settings: FromDishka[Settings]` — required by `enter_program_choice`

### FSM data note

`pending_program_type` from the previous pick stays in FSM data after `state.set_state(None)`. This is safe:
- If trainee picks a different program → `handle_program_choice_pick` overwrites `pending_program_type`
- If trainee clicks ◀ Назад from program choice → `handle_program_choice_back` calls `state.clear()` — clears everything
- `pending_program_type` is only consumed in `on_calendar_step` (SAVE handler) — never read by program choice screen

### Navigation after fix

```
Track B submenu → 🧪 → program choice (◀ Назад → submenu) ✓
program choice → pick → calendar (◀ Отмена → program choice) ✓  ← FIXED
program choice → pick → calendar → pick date → main card ✓
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/analyses_picker.py` | `on_cancel` body + imports + DI param swap (`bot` → `settings`) |

### Spec sync

Update `docs/potential/analyses-flow.md` — add: calendar cancel returns to program choice screen, not submenu.

---

## Bug 3 — Analyses reschedule stage 2 calendar shows plain text instead of card header

### Problem

Compound flow: sub-card 🧪 (ожидание) → 📅 Перенести → LLM text → **calendar**. The calendar screen shows a plain-text title instead of the full card header.

**Current (screenshot 4):**
```
✏️ Перенести анализы: «нет транспорта»
Новая дата:

       << Май 2026 >>
 ...
[◀ Отмена]
```

**Expected:**
```
🐣 Шоира Нуриллаева
24 лет 📍 Ферганская

🐣 Сурмама + донор

🟡 ✏️ сегодня
❝ нет транспорта ❞

«Выбери дату»

       << Май 2026 >>
 ...
[◀ Отмена]
```

### Root cause

`analyses_reschedule_flow.py:stage1_input` (line 100-122) manually builds the calendar with `SubAnalysesWaitingTemplates.picker_title_reschedule_with_preview(preview)` — a plain-text template `"✏️ Перенести анализы: «{preview}»\nНовая дата:"`.

Other compound flows (verdict_treatment S42, verdict_rejected S42) use `show_stage2_calendar()` from `flow_screen.py` which renders the full card header (name, city, program, track line with accordion, «Выбери дату»). This flow was never migrated.

### Reference — correct pattern (`verdict_rejected_flow.py:123-132`, fixed in S42)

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

### BEFORE (`analyses_reschedule_flow.py:100-122`)

```python
        await state.update_data(
            reason_short_ru=ctx.short_ru,
            reason_short_uz=ctx.short_uz,
            reason_full_ru=ctx.full_ru,
            reason_full_uz=ctx.full_uz,
        )
        await state.set_state(AnalysesRescheduleSG.waiting_new_date)
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append(
            [
                styled_button(
                    SubAnalysesWaitingTemplates.btn_cancel_step(),
                    FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    style="primary",
                ),
            ],
        )
        preview = ctx.short_uz if lang == "uz" else ctx.short_ru
        await edit_message(
            bot,
            chat_id=ctx.telegram_id,
            message_id=ctx.entry_msg_id,
            text=SubAnalysesWaitingTemplates.picker_title_reschedule_with_preview(
                preview
            ),
            reply_markup=kb,
        )
```

### AFTER

```python
        await state.update_data(
            reason_short_ru=ctx.short_ru,
            reason_short_uz=ctx.short_uz,
            reason_full_ru=ctx.full_ru,
            reason_full_uz=ctx.full_uz,
        )
        await state.set_state(AnalysesRescheduleSG.waiting_new_date)
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="analyses",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
        )
```

### Import changes (`analyses_reschedule_flow.py`)

**Add:**
```python
from potential.features.potential_pipeline.render.flow_screen import (
    show_stage2_calendar,
)
```

**Remove** (no longer used after the change — verify each before removing):
- `build_calendar` from `libs.flows.date_picker` — still used? No, only in stage1_input.
- `styled_button` from `libs.telegram.colored_button` — still used? No.
- `edit_message` from `libs.telegram.edit_message` — still used? No (LLM error path uses `fire_and_forget_sub_analyses_waiting_render`, SAVE path uses `fire_and_forget_card_render`).
- `SubAnalysesWaitingTemplates.picker_title_reschedule_with_preview` — still used? Check `btn_cancel_step()` usage in cancel handlers. `btn_cancel_step` is imported separately; `picker_title_reschedule_with_preview` is not used elsewhere.

### Note on `analyses_result_reschedule_flow.py`

Same pattern exists in `analyses_result_reschedule_flow.py:120-128` (`SubAnalysesResultTemplates.picker_title_reschedule_with_preview`). However, this flow is reached from `sub_analyses_result` — the OLD monolith doctor-waiting sub-card. After S36, this sub-card is effectively dead code: the submenu handler at `submenu_handler.py:184` requires `card.analyses.kind == ACTIVE AND track_b.submitted_at is not None`, which never occurs because `compute_analyses` returns `CLOSED_SUCCESS` after submission (not ACTIVE). The per-stage 🥼 doctor sub-card (`sub_doctor_1st.py`) has no 📅 Перенести button. No fix needed.

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_flow.py` | `stage1_input` calendar block → `show_stage2_calendar` + import cleanup |

---

## Bug 4 — Sub-card track lines missing status circle (🟡/🟠)

### Problem

All three ACTIVE sub-cards (🧪 analyses waiting, 🥼 doctor 1st, 🤒 treatment) render their track line WITHOUT `status_circle()`. The main card, submenu, and calendar screens all show the circle — only sub-cards are missing it.

**Sub-card (current — no circle):**
```
🐣 Шоира Нуриллаева
24 лет 📍 Ферганская

🐣 Сурмама + донор

✏️ 23 мая через 1 дн.          ← NO circle
❝ Не нашла машину ❞
```

**Submenu / main card (correct — has circle):**
```
🟡 ✏️ 23 мая через 1 дн.       ← 🟡 circle
❝ Не нашла машину ❞
```

**Expected sub-card:**
```
🐣 Шоира Нуриллаева
24 лет 📍 Ферганская

🐣 Сурмама + донор

🟡 ✏️ 23 мая через 1 дн.       ← circle added
❝ Не нашла машину ❞
```

### Root cause

Sub-cards build the track line body via `format_date_with_relative("🧪", date, now)` which returns `"🧪 23 мая через 1 дн."` — no circle prefix. The track line builders (`build_analyses_lines`, etc.) call `status_circle(date, today)` separately and prepend `{circle} ` to the formatted string. Sub-cards skip this step.

### Fix — 3 files, 1 line each + import

**File 1: `sub_analyses_waiting.py:50`**

```python
# BEFORE
body = format_date_with_relative("🧪", state.appointment_date, now)

# AFTER
circle = status_circle(state.appointment_date, now)
body = f"{circle} {format_date_with_relative('🧪', state.appointment_date, now)}"
```

Add import:
```python
from potential.features.potential_pipeline.render.track_line import status_circle
```

**File 2: `sub_doctor_1st.py:49`**

```python
# BEFORE
body = format_date_with_relative("🥼", d, now, warn=True)

# AFTER
circle = status_circle(d, now)
body = f"{circle} {format_date_with_relative('🥼', d, now, warn=True)}"
```

Add import:
```python
from potential.features.potential_pipeline.render.track_line import status_circle
```

**File 3: `sub_treatment.py:51`**

```python
# BEFORE
body = format_date_with_relative("🤒", state.treatment_end_date, now)

# AFTER
circle = status_circle(state.treatment_end_date, now)
body = f"{circle} {format_date_with_relative('🤒', state.treatment_end_date, now)}"
```

Add import:
```python
from potential.features.potential_pipeline.render.track_line import status_circle
```

### Circle logic reference (`track_line.py:19-20`)

```python
def status_circle(expected: date, today: date) -> str:
    return "🟡" if expected >= today else "🟠"
```

- `🟡` — on time or future (expected ≥ today)
- `🟠` — overdue (expected < today)

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/sub_analyses_waiting.py` | Add `status_circle` prefix to body line + import |
| `potential/features/potential_pipeline/render/sub_doctor_1st.py` | Add `status_circle` prefix to body line + import |
| `potential/features/potential_pipeline/render/sub_treatment.py` | Add `status_circle` prefix to body line + import |

---

## Bug 5 — Analyses reschedule accordion lost after 🟢 Сдала

### Problem

Trainee reschedules analyses with a reason ("Не нашла машину"). The accordion shows on the sub-card and main card. Then trainee clicks 🟢 Сдала → picks date → main card re-renders — **accordion text is gone**.

**Before 🟢 Сдала (correct):**
```
🟡 ✏️ 23 мая через 1 дн.
❝ Не нашла машину — приедет, как только найдёт. ❞
```

**After 🟢 Сдала (bug — text lost):**
```
🟢 ✏️ 23 мая
```

**Expected after 🟢 Сдала:**
```
🟢 ✏️ 23 мая
❝ Не нашла машину — приедет, как только найдёт. ❞
```

### Root cause — TWO missing pieces

**1. `compute_analyses.py:71-78`** — `ANALYSIS_SUBMITTED` handler creates `AnalysesState(CLOSED_SUCCESS)` WITHOUT preserving `full_ru`/`full_uz` from the prior state.

The S42 fix added `full_ru=state.full_ru, full_uz=state.full_uz` to the MONOLITH `compute_track_b` (analysis.py:302-303) but the per-stage `compute_analyses` was never updated.

```python
# CURRENT (compute_analyses.py:71-78) — full_ru/full_uz NOT preserved
state = AnalysesState(
    kind=TrackBStageKind.CLOSED_SUCCESS,
    appointment_date=state.appointment_date,
    extension_count=state.extension_count,
    is_retake=state.is_retake,
    submitted_at=submitted_at,
    closed_at=submitted_at,
)
```

**2. `track_b_analyses_line.py`** — `CLOSED_SUCCESS` renderer creates `TrackLine` WITHOUT `full_ru`/`full_uz`. Even if compute preserved the text, the renderer wouldn't output the accordion.

```python
# CURRENT — no full_ru/full_uz on TrackLine
return [TrackLine(sort_date=d, text=f"🟢 🧪 {fmt}")]
```

### Fix 1 — `compute_analyses.py:71-78`

```python
# BEFORE
state = AnalysesState(
    kind=TrackBStageKind.CLOSED_SUCCESS,
    appointment_date=state.appointment_date,
    extension_count=state.extension_count,
    is_retake=state.is_retake,
    submitted_at=submitted_at,
    closed_at=submitted_at,
)

# AFTER
state = AnalysesState(
    kind=TrackBStageKind.CLOSED_SUCCESS,
    appointment_date=state.appointment_date,
    extension_count=state.extension_count,
    is_retake=state.is_retake,
    submitted_at=submitted_at,
    closed_at=submitted_at,
    full_ru=state.full_ru,
    full_uz=state.full_uz,
)
```

### Fix 2 — `track_b_analyses_line.py`, CLOSED_SUCCESS branch

```python
# BEFORE
return [TrackLine(sort_date=d, text=f"🟢 🧪 {fmt}")]

# AFTER
return [TrackLine(sort_date=d, text=f"🟢 🧪 {fmt}", full_ru=state.full_ru, full_uz=state.full_uz)]
```

### Reference — S42 monolith fix (analysis.py:302-303)

```python
state = AnalysisTrackState(
    kind=TrackStateKind.ANALYSIS_ACTIVE,
    substage="doctor_1st_waiting",
    ...
    full_ru=state.full_ru,   # ← S42 fix
    full_uz=state.full_uz,   # ← S42 fix
)
```

The monolith was fixed but `compute_analyses` (per-stage, introduced in S36) was not. Since S36, track lines on the main card come from `build_analyses_lines(card.analyses)` — the per-stage path. The monolith fix has no effect on the rendered output.

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/compute_analyses.py` | Add `full_ru=state.full_ru, full_uz=state.full_uz` to CLOSED_SUCCESS constructor |
| `potential/features/potential_pipeline/render/track_b_analyses_line.py` | Add `full_ru=state.full_ru, full_uz=state.full_uz` to CLOSED_SUCCESS TrackLine |

---

## Bug 6 — New analysis cycle erases active doctor/treatment/doctor_2nd from card

### Problem

When trainee starts a new analysis cycle (🧪 → Другое → calendar → date picked), all ACTIVE doctor/treatment/doctor_2nd lines **disappear** from the card. Their state resets to EMPTY even though those stages are still ongoing.

**Before (doctor_1st ACTIVE + treatment ACTIVE):**
```
🟡 🧪 25 мая через 3 дн.
🟡 🥼 28 мая через 6 дн.
🟡 🤒 10 июн через 19 дн.
❝ Антибиотики 2 недели ❞
```

**Trainee clicks 🧪 → Другое → picks new date:**

**Current (bug — doctor + treatment GONE):**
```
🟡 🧪 5 июн через 14 дн.
```

**Expected (doctor + treatment preserved):**
```
🟡 🧪 5 июн через 14 дн.
🟡 🥼 28 мая через 6 дн.
🟡 🤒 10 июн через 19 дн.
❝ Антибиотики 2 недели ❞
```

### Root cause

All 3 per-stage computes reset to EMPTY when they see `ACTION_SCHEDULED(kind=analysis)`:

**`compute_doctor_1st.py:36-38`:**
```python
if kind == "analysis":
    state = Doctor1stState()
    active_event_id = None
```

**`compute_treatment.py:39-42`:**
```python
if kind == "analysis":
    state = TreatmentState()
    chain_ids = set()
    treatment_event_id = None
```

**`compute_doctor_2nd.py:39-41`:**
```python
if kind == "analysis":
    state = Doctor2ndState()
    active_event_id = None
```

This was carried over from the monolith's coupled pipeline model. After S36, stages are independent — each should reset only when its OWN `ACTION_SCHEDULED` fires, not when analysis fires.

### Correct behavior (S36 independence rule)

Each stage persists its LAST state until **the same stage** is re-scheduled:

| Stage | Resets on | NOT on |
|---|---|---|
| 🧪 analyses | `ACTION_SCHEDULED(kind=analysis)` | — (its own event) |
| 🥼 doctor_1st | `ACTION_SCHEDULED(kind=doctor_1st)` | `ACTION_SCHEDULED(kind=analysis)` |
| 🤒 treatment | `ACTION_SCHEDULED(kind=treatment)` | `ACTION_SCHEDULED(kind=analysis)` |
| 🥼🥼 doctor_2nd | `ACTION_SCHEDULED(kind=doctor_2nd)` | `ACTION_SCHEDULED(kind=analysis)` |

Old CLOSED states (🟢 🥼, 🟢 🤒) stay visible until that stage starts a new cycle. Active states stay active. New analysis cycle doesn't touch them.

### Fix — delete 3 blocks

**`compute_doctor_1st.py:36-38`** — delete entire block:
```python
            if kind == "analysis":
                state = Doctor1stState()
                active_event_id = None
```

**`compute_treatment.py:39-42`** — delete entire block:
```python
            if kind == "analysis":
                state = TreatmentState()
                chain_ids = set()
                treatment_event_id = None
```

**`compute_doctor_2nd.py:39-41`** — delete entire block:
```python
            if kind == "analysis":
                state = Doctor2ndState()
                active_event_id = None
```

After deletion, each function's `if et == EventType.ACTION_SCHEDULED:` block only handles its own `kind` (`doctor_1st`, `treatment`, `doctor_2nd` respectively).

### Test impact

Existing tests that assert reset-on-analysis behavior will need updating. These tests currently verify that a new analysis cycle resets doctor/treatment — after the fix, they should verify that doctor/treatment PERSIST across analysis cycles.

### Files affected

| File | Change |
|---|---|
| `potential/services/track_state/compute_doctor_1st.py` | Delete `if kind == "analysis"` block (3 lines) |
| `potential/services/track_state/compute_treatment.py` | Delete `if kind == "analysis"` block (4 lines) |
| `potential/services/track_state/compute_doctor_2nd.py` | Delete `if kind == "analysis"` block (3 lines) |
| `tests/potential/services/track_state/test_compute_doctor_1st.py` | Update reset-on-analysis tests → assert persistence |
| `tests/potential/services/track_state/test_compute_treatment.py` | Update reset-on-analysis tests → assert persistence |
| `tests/potential/services/track_state/test_compute_doctor_2nd.py` | Update reset-on-analysis tests → assert persistence |

---

## Summary — all bugs in S44

| Bug | Problem | Fix location |
|---|---|---|
| Bug 1 | 🧪🥼🤒 button stays green forever (monolith stale stage kinds) | `main_card.py` — `_is_track_b_any_stage_active` reads per-stage computes |
| Bug 2 | Calendar ◀ Отмена skips program choice screen | `analyses_picker.py` — `on_cancel` calls `enter_program_choice` instead of submenu render |
| Bug 3 | Analyses reschedule calendar shows plain text instead of card header | `analyses_reschedule_flow.py` — `stage1_input` uses `show_stage2_calendar` |
| Bug 4 | Sub-card track lines missing status circle (🟡/🟠) | 3 sub-card renders — add `status_circle()` prefix |
| Bug 5 | Analyses reschedule accordion lost after 🟢 Сдала | `compute_analyses` + `track_b_analyses_line` — preserve and render `full_ru`/`full_uz` on CLOSED_SUCCESS |
| Bug 6 | New analysis cycle erases active doctor/treatment/doctor_2nd | 3 per-stage computes — delete `if kind == "analysis": reset` blocks |
