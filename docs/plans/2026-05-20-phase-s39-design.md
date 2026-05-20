# Phase S39 — S36 handler migration (design)

## Goal

Implement the handler-level changes from S36 design. S36 execution covered models + compute + render. Handlers were NOT touched. This phase finishes the job.

**Source of truth for card mockups, rendering specs, button layouts:** `docs/plans/2026-05-19-phase-s36-design.md`.
**This file contains exact before/after code for every change.**

## What S36 already did (working, don't touch)

- 4 models: `AnalysesState`, `TreatmentState`, `Doctor1stState`, `Doctor2ndState`
- 4 compute functions: `compute_analyses`, `compute_treatment`, `compute_doctor_1st`, `compute_doctor_2nd`
- 4 render functions: `build_analyses_lines`, `build_treatment_lines`, `build_doctor_1st_lines`, `build_doctor_2nd_lines`
- FLOWN event rendering, treatment button color, doctor visibility rule, treatment accordion persistence
- Service methods: `save_doctor_1st_appointment()`, `save_doctor_2nd_appointment()` in `analysis_service.py:515-561`

---

## Change 1 — Program choice: always shown + header + BLUE + ❓ Другое

### 1a. `callbacks.py:329-338` — add OTHER

```python
# BEFORE:
class ProgramChoiceAction(StrEnum):
    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"
    BACK = "back"

# AFTER:
class ProgramChoiceAction(StrEnum):
    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"
    OTHER = "other"
    BACK = "back"
```

### 1b. `templates/analysis_templates.py` — add btn_other

```python
# In ProgramChoiceTemplates class, after btn_back (line ~720):
@staticmethod
def btn_other() -> str:
    return _t(ru="❓ Другое", uz="❓ Boshqa")
```

### 1c. `program_choice.py:52-78` — `_build_keyboard` with styled_button + conditional ❓ Другое

```python
# BEFORE (lines 52-78):
def _build_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=ProgramChoiceTemplates.btn_surrogate(),
                    callback_data=ProgramChoice(action=ProgramChoiceAction.SURROGATE).pack(),
                ),
                InlineKeyboardButton(
                    text=ProgramChoiceTemplates.btn_surrogate_donor(),
                    callback_data=ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=ProgramChoiceTemplates.btn_back(),
                    callback_data=ProgramChoice(action=ProgramChoiceAction.BACK).pack(),
                ),
            ],
        ],
    )

# AFTER:
def _build_keyboard(program_type: str | None = None) -> InlineKeyboardMarkup:
    row1 = [
        styled_button(
            ProgramChoiceTemplates.btn_surrogate(),
            ProgramChoice(action=ProgramChoiceAction.SURROGATE).pack(),
            style="primary",
        ),
        styled_button(
            ProgramChoiceTemplates.btn_surrogate_donor(),
            ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR).pack(),
            style="primary",
        ),
    ]
    row2 = [
        styled_button(
            ProgramChoiceTemplates.btn_back(),
            ProgramChoice(action=ProgramChoiceAction.BACK).pack(),
            style="primary",
        ),
    ]
    if program_type is not None:
        row2.append(
            styled_button(
                ProgramChoiceTemplates.btn_other(),
                ProgramChoice(action=ProgramChoiceAction.OTHER).pack(),
                style="primary",
            ),
        )
    return InlineKeyboardMarkup(inline_keyboard=[row1, row2])
```

Add import: `from libs.telegram.colored_button import styled_button`

### 1d. `program_choice.py:81-105` — `enter_program_choice` with card_fetcher + header

```python
# BEFORE (lines 81-105):
async def enter_program_choice(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    edit_message: Callable[..., Awaitable[None]] = _edit_message_default,
    settings: FromDishka[Settings],
) -> None:
    ...
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=ProgramChoiceTemplates.screen_title(),
        reply_markup=_build_keyboard(),
    )

# AFTER:
async def enter_program_choice(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    card_fetcher: CardFetcher,
    program_type: str | None = None,
    edit_message: Callable[..., Awaitable[None]] = _edit_message_default,
    settings: FromDishka[Settings],
) -> None:
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None
    card = await card_fetcher.fetch_card(
        contact_id=contact_id,
        telegram_id=callback.from_user.id,
    )
    header = build_flow_screen_text(card=card)
    text = f"{header}\n\n{ProgramChoiceTemplates.screen_title()}"
    await state.update_data(contact_id=contact_id)
    await state.set_state(ProgramChoiceSG.picking)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=_build_keyboard(program_type),
    )
    logger.info(
        "program_choice_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
        program_type=program_type,
    )
```

Add imports: `from potential.features.potential_pipeline.render.flow_screen import build_flow_screen_text` and `from potential.services.protocols import CardFetcher`.

### 1e. `program_choice.py` — add OTHER handler

```python
# Add after handle_program_choice_pick (around line 164):
async def handle_program_choice_other(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    assert callback.from_user is not None
    data = await state.get_data()
    contact_id = data.get("contact_id")
    if contact_id is None:
        logger.warning("program_choice_other_no_contact_id", telegram_id=callback.from_user.id)
        return
    logger.info("program_choice_other", telegram_id=callback.from_user.id, contact_id=contact_id)
    await _default_enter_picker(callback, state, int(contact_id), True)
```

### 1f. `program_choice.py:205-243` — `create_program_choice_router` add OTHER route

```python
# BEFORE (line 208-209):
    @parent.callback_query(
        ProgramChoice.filter(F.action != ProgramChoiceAction.BACK),
    )

# AFTER — split into explicit SURROGATE/SURROGATE_DONOR filter + separate OTHER handler:
    @parent.callback_query(
        ProgramChoice.filter(F.action.in_({ProgramChoiceAction.SURROGATE, ProgramChoiceAction.SURROGATE_DONOR})),
    )
    @inject
    async def on_pick(...):  # unchanged body
        ...

    @parent.callback_query(
        ProgramChoice.filter(F.action == ProgramChoiceAction.OTHER),
    )
    async def on_other(callback: CallbackQuery, state: FSMContext) -> None:
        await handle_program_choice_other(callback, state)

    @parent.callback_query(
        ProgramChoice.filter(F.action == ProgramChoiceAction.BACK),
    )
    # unchanged
```

### 1g. `dispatcher.py:123-141` — always show for age ≤ 31

```python
# BEFORE (lines 123-141):
        if contact.program_type is None:
            if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
                logger.info("track_b_dispatch_program_choice", ...)
                await enter_program_choice(
                    callback, state, contact_id, settings=settings
                )
                return
            await program_type_setter.set_program_type(
                contact_id=contact_id,
                telegram_id=telegram_id,
                program_type=ProgramType.SURROGATE.value,
            )

# AFTER:
        if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
            logger.info("track_b_dispatch_program_choice", ...)
            await enter_program_choice(
                callback, state, contact_id,
                card_fetcher=card_fetcher,
                program_type=contact.program_type,
                settings=settings,
            )
            return
        if contact.program_type is None:
            await program_type_setter.set_program_type(
                contact_id=contact_id,
                telegram_id=telegram_id,
                program_type=ProgramType.SURROGATE.value,
            )
```

### 1h. `submenu_handler.py:152-169` — same change for submenu analyses dispatch

```python
# BEFORE (lines 152-169):
            if contact.program_type is None:
                if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
                    ...
                    await enter_program_choice(cb, state, contact_id, settings=settings)
                    return
                await program_type_setter.set_program_type(...)
            ...
            await enter_analyses_picker(cb, state, contact_id, False)

# AFTER:
            if contact.age is not None and contact.age <= _DONOR_AGE_MAX_INCLUSIVE:
                ...
                await enter_program_choice(
                    cb, state, contact_id,
                    card_fetcher=card_fetcher,
                    program_type=contact.program_type,
                    settings=settings,
                )
                return
            if contact.program_type is None:
                await program_type_setter.set_program_type(...)
            ...
            await enter_analyses_picker(cb, state, contact_id, False)
```

### Visual result — 3 variants (user-confirmed)

**NULL:** 3 buttons (Сурмама, Сурмама+донор, Назад). No ❓ Другое. No 🎯 line.
**"surrogate":** 4 buttons (+❓ Другое). 🎯 Сурмама visible.
**"surrogate_donor":** 4 buttons (+❓ Другое). 🎯 Сурмама + донор visible.

See S36 design §"Program choice screen" for full mockups.

---

## Change 2 — 🥼 1-й врач: own calendar picker

### 2a. `protocols.py` — add Doctor1stScheduler protocol

```python
class Doctor1stScheduler(Protocol):
    async def save_doctor_1st_appointment(
        self, *, contact_id: int, telegram_id: int, scheduled_date: date,
    ) -> int: ...
```

Service method already exists: `analysis_service.py:515-537`. Wire via `AnyOf` in provider.

### 2b. New file: `handlers/track_b/doctor_1st_entry_picker.py`

Mirror `coke_start_picker.py` pattern. Key differences:
- SG: `Doctor1stEntryPickerSG.waiting_date`
- Guard: `if card.doctor_1st.kind == TrackBStageKind.ACTIVE:` (stale guard — someone already scheduled)
- Service call: `await scheduler.save_doctor_1st_appointment(contact_id=..., telegram_id=..., scheduled_date=chosen.date())`
- track_context: `make_flow_screen_builder(track_context="doctor_1st")` — NOT yet supported. Either add `"doctor_1st"` to `flow_screen.py:80` or use no track_context (just header). Check what `build_track_b_lines` renders for this context.
- Entry function: `enter_doctor_1st_picker(callback, state, contact_id, card_fetcher=...)`

### 2c. `submenu_handler.py:241-252` — replace analyses redirect

```python
# BEFORE (lines 241-252):
        if track_b.doctor_1st_kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.handlers.track_b.analyses_picker import (
                enter_analyses_picker,
            )
            await enter_analyses_picker(cb, state, contact_id, False)
            ...
            return

# AFTER:
        if track_b.doctor_1st_kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.handlers.track_b.doctor_1st_entry_picker import (
                enter_doctor_1st_picker,
            )
            await enter_doctor_1st_picker(cb, state, contact_id, card_fetcher=card_fetcher)
            logger.info("submenu_doctor_1st_picker", telegram_id=telegram_id, contact_id=contact_id)
            return
```

---

## Change 3 — 🥼🥼 2-й врач: own calendar picker

### 3a. `protocols.py` — add Doctor2ndScheduler protocol

```python
class Doctor2ndScheduler(Protocol):
    async def save_doctor_2nd_appointment(
        self, *, contact_id: int, telegram_id: int, scheduled_date: date,
    ) -> int: ...
```

Service method already exists: `analysis_service.py:539-561`.

### 3b. New file: `handlers/track_b/doctor_2nd_entry_picker.py`

Same pattern as doctor_1st_entry_picker. Key differences:
- SG: `Doctor2ndEntryPickerSG.waiting_date`
- Guard: `if card.doctor_2nd.kind == TrackBStageKind.ACTIVE:`
- Service call: `await scheduler.save_doctor_2nd_appointment(...)`
- track_context: `"doctor_2nd"` or header-only

### 3c. `submenu_handler.py:412-423` — replace analyses redirect

```python
# BEFORE (lines 412-423):
        if track_b.doctor_2nd_kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.handlers.track_b.analyses_picker import (
                enter_analyses_picker,
            )
            await enter_analyses_picker(cb, state, contact_id, False)
            ...
            return

# AFTER:
        if track_b.doctor_2nd_kind in _ENTRY_KINDS:
            from potential.features.potential_pipeline.handlers.track_b.doctor_2nd_entry_picker import (
                enter_doctor_2nd_picker,
            )
            await enter_doctor_2nd_picker(cb, state, contact_id, card_fetcher=card_fetcher)
            logger.info("submenu_doctor_2nd_picker", telegram_id=telegram_id, contact_id=contact_id)
            return
```

---

## Change 4 — 🤒 Лечение: RED popup when not active

### 4a. `submenu_handler.py:328-355` — replace analyses redirect with popup

```python
# BEFORE (lines 328-355):
        if track_b.treatment_kind in _ENTRY_KINDS:
            from ... import enter_analyses_picker, handle_analyses_entry, enter_program_choice
            await handle_analyses_entry(
                cb, state, contact_id=contact_id, callback_answer=callback_answer,
                card_fetcher=card_fetcher, enter_analyses_picker=enter_analyses_picker,
                enter_program_choice=enter_program_choice,
                program_type_setter=program_type_setter, settings=settings,
            )
            ...
            return

# AFTER:
        if track_b.treatment_kind in _ENTRY_KINDS:
            callback_answer.text = MainCardTemplates.popup_treatment_doctor_only()
            logger.info("submenu_treatment_blocked", telegram_id=telegram_id, contact_id=contact_id)
            return
```

### 4b. `templates/main_card.py` — add treatment popup template

```python
@staticmethod
def popup_treatment_doctor_only() -> str:
    return _t(
        ru="Лечение назначает только врач",
        uz="Davolashni faqat shifor belgilaydi",
    )
```

---

## Change 5 — Max-2 popup removal

**If S38 executes first, this is already done.** If not:

```python
# card.py:87-88 — DELETE these 2 lines:
    if not _is_action_active(card, action) and count_active_actions(card) >= 2:
        return MainCardTemplates.popup_max_two_actions()
```

See S38 design for full details and test changes.

---

## Change 6 — LLM MERGE MODE

### 6a. `llm_normalizer.py` — add rule 9 to `_SYSTEM_PROMPT_FULL`

```python
# Add after rule 8 in _SYSTEM_PROMPT_FULL (around line 130):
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

### 6b. `verdict_treatment_flow.py` — format merge input when treatment already ACTIVE

In the text-input handler's `_on_input` callback, check if treatment is already ACTIVE. If yes, format:
```python
user_text = f"---EXISTING---\n{current_full_ru}\n---NEW---\n{raw_input}"
```

If treatment not yet active (first prescription), send plain `raw_input` as before.

The handler needs access to `card.treatment.full_ru` — either pass via FSM data or fetch card inside the handler.

---

## Change 7 — Treatment ✏️ Изменить (replaces 📅 Продлить)

### 7a. `render/sub_treatment.py` — replace button label

```python
# BEFORE:
TrackBSubAction.TREATMENT_PROLONG → "📅 Продлить" / "📅 Uzaytirish"

# AFTER:
TrackBSubAction.TREATMENT_EDIT → "✏️ Изменить" / "✏️ O'zgartirish"
```

Or keep the same enum value and change only the label. Semantics: plain OVERWRITE (NOT merge).

### 7b. `treatment_prolong_flow.py` — change to plain overwrite

**Current:** compound flow (text → calendar) writes `ACTION_EXTENDED` with addition text appended.
**After:** compound flow (text → calendar) writes `ACTION_EXTENDED` with full new description **overwriting** the old one. LLM normalize as plain text (no merge mode).

The flow structure stays the same (text input → LLM normalize → calendar → save). Only the semantics change — the normalized text replaces `full_ru`/`full_uz` entirely.

---

## Change 8 — CardData `track_b` consumer migration

### 8a. Goal

Replace all reads of `card.track_b.analyses_kind`, `card.track_b.doctor_1st_kind`, etc. with reads from the 4 new independent fields: `card.analyses.kind`, `card.doctor_1st.kind`, etc.

### 8b. Consumers to migrate

Run: `grep -rn "track_b\." potential/features/potential_pipeline/ potential/services/` to get full list. Key files:
- `submenu_handler.py` — reads `track_b.analyses_kind`, `track_b.doctor_1st_kind`, `track_b.treatment_kind`, `track_b.doctor_2nd_kind`
- `render/sub_track_b_menu.py` — reads `track_b.*_kind` for button styles
- `render/main_card.py` — `_is_track_b_any_stage_active`, `_is_track_bc_active`
- `card.py` — `_is_doctor_rejected` checks `track_b.kind == CLOSED_NEGATIVE`
- `services/card_service.py` — still builds `track_b` alongside 4 new fields
- `services/list_service.py`, `services/filter_counts_service.py` — read `track_b.*_kind`

### 8c. Strategy

Keep `track_b` field on `CardData` for now (backward compat for list/filter services). Migrate **handler and render** consumers to use the 4 new fields. Remove `track_b` entirely when all consumers are migrated.

---

## Change 9 — Sub-card buttons ALL BLUE (S36 design §"Button color rule — GLOBAL")

S36 design line 148-150:
> ALL sub-card buttons (🟢 Сдала, 📅 Перенести, ❌ Не пришла, 🟢 Подходит, 🤒 Лечение, ❌ Не подходит, 🟢 Готова, ✏️ Изменить, ❌ Не лечится, ◀ Назад, ◀ Отмена) are ALWAYS **BLUE (primary)**. No green, no red on sub-card buttons.

Check all sub-card render files:
- `render/sub_analyses_waiting.py` — buttons must use `styled_button(..., style="primary")`
- `render/sub_analyses_result.py` — same
- `render/sub_treatment.py` — same

If any button uses plain `InlineKeyboardButton` or non-primary style, change to `styled_button(..., style="primary")`.

---

## Change 10 — GLOBAL STOP wiring (S36 design §"GLOBAL STOP")

**Current:** `global_stop_on_doctor_rejection()` exists in `analysis_service.py:563` but is NOT called from any handler. The ❌ Не подходит handler (`verdict_rejected_flow.py` or similar) only writes `ANALYSIS_RESULT(rejected)` + `CONTACT_REJECTED`. It does NOT close other tracks (🌙, 💊, 🤒, 💉, ✈️, 🔖).

**S36 says (lines 235-257):** ❌ Не подходит must call `global_stop_on_doctor_rejection()` which force-closes ALL active tracks in one transaction.

Wire the existing service method to the ❌ Не подходит handler. The handler's SAVE callback must call `global_stop_on_doctor_rejection()` instead of (or in addition to) the current `record_verdict_rejected()`.

---

## Change 11 — `_is_doctor_rejected` migration (S36 design line 257)

**Current** (`card.py` or `main_card.py`):
```python
def _is_doctor_rejected(card: PotentialCardData) -> bool:
    return card.track_b.kind == TrackStateKind.CLOSED_NEGATIVE and card.track_b.substage == "doctor_1st"
```

**After:**
```python
def _is_doctor_rejected(card: PotentialCardData) -> bool:
    return card.doctor_1st.kind == TrackBStageKind.CLOSED_NEGATIVE
```

No `substage` in the new `Doctor1stState` model. Direct check on the independent field.

---

## Auto-transitions audit

| # | Location | What | Verdict |
|---|---|---|---|
| 1 | `analysis_service.py:264` | Doctor "treatment_needed" → treatment ACTIVE | **KEEP** |
| 2 | `analysis_service.py:323` | Doctor ❌ → CONTACT_REJECTED | **KEEP** |
| 3 | `analysis_service.py:575` | Global stop | **KEEP** |
| 4 | `submenu_handler.py:339` | 🤒 EMPTY → analyses | **REMOVE** (Change 4) |
| 5 | `submenu_handler.py:246` | 🥼 EMPTY → analyses | **REMOVE** (Change 2) |
| 6 | `submenu_handler.py:417` | 🥼🥼 EMPTY → analyses | **REMOVE** (Change 3) |
| 7 | `program_choice.py:163` | Program picked → analyses | **KEEP** |
| 8 | `dispatcher.py:136` + `submenu_handler.py:162` | Age > 31 implicit → picker | **REMOVE** (Change 1g/1h) |

## Spec sync

Update `docs/potential/analyses-flow.md` and `docs/potential/treatment-flow.md`.
