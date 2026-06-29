# Phase S46 — Revert S43 emoji context indicators on flow prompts (design)

## Goal

Undo phase S43 (`bc17b64`). Remove track-specific emoji prefixes from all «Введите текст…» and «Выбери дату» prompts. Restore the generic `flow_prompt_text_input` and `FlowPrompts.date_picker()` everywhere.

---

## What S43 added (and S46 must remove)

### 1. `libs/templates/flows.py` — 10 new `date_picker_*` methods + 10 new `flow_prompt_*` functions

**Added methods on `FlowPrompts`:**

| Method | Emoji | S46 action |
|---|---|---|
| `date_picker_analyses()` | 🧪 | delete |
| `date_picker_doctor()` | 🥼 | delete |
| `date_picker_doctor_2nd()` | 🥼🥼 | delete |
| `date_picker_doctor_rejected()` | 🔴 🥼 | delete |
| `date_picker_treatment()` | 🤒 | delete |
| `date_picker_period()` | 🌙 | delete |
| `date_picker_coke()` | 💊 | delete |
| `date_picker_other()` | 📋 | delete |
| `date_picker_dif()` | 💉 | delete |
| `date_picker_flight()` | ✈️ | delete |

**Added top-level functions:**

| Function | Emoji | S46 action |
|---|---|---|
| `flow_prompt_analyses` | 🧪 | delete |
| `flow_prompt_doctor_rejected` | 🔴 🥼 | delete |
| `flow_prompt_treatment` | 🤒 | delete |
| `flow_prompt_period` | 🌙 | delete |
| `flow_prompt_coke` | 💊 | delete |
| `flow_prompt_other` | 📋 | delete |
| `flow_prompt_dif` | 💉 | delete |
| `flow_prompt_flight` | ✈️ | delete |
| `flow_prompt_archive` | 📦 | delete |
| `flow_prompt_return_queue` | ↩️ | delete |

Restore `__all__` to `["FlowPrompts", "flow_prompt_text_input"]`.

### 2. Handler files — 2 types of changes across 37 files

**Type A: `prompt_text=` swap (text input flows)**
S43 changed `prompt_text=flow_prompt_text_input` → `prompt_text=flow_prompt_<track>`.
S46 reverts all back to `prompt_text=flow_prompt_text_input`.
Import line changes: `from libs.templates.flows import FlowPrompts, flow_prompt_<track>` → `from libs.templates.flows import FlowPrompts, flow_prompt_text_input`.

**Type B: `date_prompt=` / inline date picker text swap**
S43 changed `FlowPrompts.date_picker()` → `FlowPrompts.date_picker_<track>()` in inline f-strings.
S43 added `date_prompt=FlowPrompts.date_picker_<track>()` param to `show_stage2_calendar()` calls.
S46 reverts all `date_picker_<track>()` → `date_picker()` and removes `date_prompt=` params.

**Emoji in `_prolong_prompt` (treatment_prolong_flow.py:55-59):**
S43 added 🤒 emoji to the destructive prompt text. S46 removes it:
```python
# BEFORE (S43)
ru="<b>«🤒 ⛔ Лечение будет перезаписано»</b>"
# AFTER (S46)
ru="<b>«⛔ Лечение будет перезаписано»</b>"
```

### 3. `flow_screen.py` — `date_prompt` parameter

S43 added `date_prompt: str | None = None` parameter to `show_stage2_calendar()` and changed the text line to `date_prompt or FlowPrompts.date_picker()`.
S46 removes the parameter and reverts to hardcoded `FlowPrompts.date_picker()`.

### 4. Tests

**`tests/libs/templates/test_flows.py`** — S43 added parametrized tests for all track-specific prompt functions. S46 deletes these tests.

**`tests/.../test_unified_prompt_drift.py`** — S43 changed from enforcing `flow_prompt_text_input` to enforcing per-track prompts. S46 reverts to enforcing `flow_prompt_text_input` everywhere.

### 5. Spec doc

**`docs/potential/potential-pipeline.md`** — S43 added 16 lines about emoji indicators. S46 removes them.

---

## Files affected (complete list)

| # | File | Change type |
|---|---|---|
| 1 | `libs/templates/flows.py` | Delete 20 functions/methods, restore `__all__` |
| 2 | `potential/.../render/flow_screen.py` | Remove `date_prompt` param |
| 3 | `potential/.../archive/archive_flow.py` | Type A: prompt_text revert |
| 4 | `potential/.../callback/return_flow.py` | Type A: prompt_text revert |
| 5 | `potential/.../finale/joined_handler.py` | Type B: date_picker revert |
| 6 | `potential/.../finale/not_joined_flow.py` | Type A + B |
| 7 | `potential/.../track_a/coke_extend_flow.py` | Type A + B |
| 8 | `potential/.../track_a/coke_finish_picker.py` | Type B: date_picker revert |
| 9 | `potential/.../track_a/coke_start_picker.py` | Type B: date_picker revert |
| 10 | `potential/.../track_a/coke_stop_flow.py` | Type A + B |
| 11 | `potential/.../track_a/period_cancel_flow.py` | Type A + B |
| 12 | `potential/.../track_a/period_reschedule_flow.py` | Type A + B |
| 13 | `potential/.../track_a/period_started_picker.py` | Type B: date_picker revert |
| 14 | `potential/.../track_a/period_waiting_picker.py` | Type B: date_picker revert |
| 15 | `potential/.../track_b/analyses_cancel_flow.py` | Type A + B |
| 16 | `potential/.../track_b/analyses_picker.py` | Type B: date_picker revert |
| 17 | `potential/.../track_b/analyses_reschedule_flow.py` | Type A + B |
| 18 | `potential/.../track_b/analyses_submit.py` | Type B: date_picker revert |
| 19 | `potential/.../track_b/doctor_1st_entry_picker.py` | Type B: date_picker revert |
| 20 | `potential/.../track_b/doctor_2nd_entry_picker.py` | Type B: date_picker revert |
| 21 | `potential/.../track_b/donor_verdict_ok.py` | Type B: date_picker revert |
| 22 | `potential/.../track_b/donor_verdict_rejected_flow.py` | Type A + B |
| 23 | `potential/.../track_b/treatment_cancel_flow.py` | Type A + B |
| 24 | `potential/.../track_b/treatment_done_picker.py` | Type B: date_picker revert |
| 25 | `potential/.../track_b/treatment_prolong_flow.py` | Type B + emoji in `_prolong_prompt` |
| 26 | `potential/.../track_b/verdict_ok.py` | Type B: date_picker revert |
| 27 | `potential/.../track_b/verdict_rejected_flow.py` | Type A + B |
| 28 | `potential/.../track_b/verdict_treatment_flow.py` | Type A + B (2 date_prompt sites) |
| 29 | `potential/.../track_c/other_cancel_flow.py` | Type A + B |
| 30 | `potential/.../track_c/other_complete.py` | Type B: date_picker revert |
| 31 | `potential/.../track_c/other_reschedule_picker.py` | Type A + B |
| 32 | `potential/.../track_c/other_text_flow.py` | Type A + B |
| 33 | `potential/.../track_d/dif_entry_picker.py` | Type B: date_picker revert |
| 34 | `potential/.../track_d/dif_ok_picker.py` | Type B: date_picker revert |
| 35 | `potential/.../track_d/dif_reschedule_flow.py` | Type A + B |
| 36 | `potential/.../track_d/dif_skip_flow.py` | Type A + B |
| 37 | `potential/.../track_d/flight_entry_picker.py` | Type B: date_picker revert |
| 38 | `potential/.../track_d/flight_reschedule_flow.py` | Type A + B |
| 39 | `potential/.../track_d/fly_ok_picker.py` | Type B: date_picker revert |
| 40 | `potential/.../track_d/not_flown_flow.py` | Type A + B |
| 41 | `tests/libs/templates/test_flows.py` | Delete S43 tests |
| 42 | `tests/.../test_unified_prompt_drift.py` | Revert to enforce generic prompts |
| 43 | `docs/potential/potential-pipeline.md` | Remove emoji indicator section |

## Conflicts with S44/S45

S44 and S45 touched some of the same files after S43. The S46 revert must account for these:
- `treatment_prolong_flow.py` — S45 added `track_context` + `full_*_override` params (keep those, only remove `date_prompt`)
- `analyses_reschedule_flow.py` — S44 changed this file (keep S44 changes, only remove emoji parts)
- `donor_verdict_rejected_flow.py` — S45 swapped field read (keep that, only remove emoji parts)

## Spec sync

Remove S43 section from `docs/potential/potential-pipeline.md`.

---

## Bug 2 — CONTACT_REJECTED priority in archive/return neg event display

### Problem

When 🥼 1-й врач rejects → GLOBAL STOP fires → creates events in this order:
1. `ANALYSIS_RESULT(verdict=rejected)` — doctor verdict
2. `CONTACT_REJECTED` — the rejection itself (with `short_ru: "Камни в почках"`)
3. `ACTION_CANCELLED(period_cancelled)` — GLOBAL STOP consequence
4. `ACTION_CANCELLED(stopped_coke)` — GLOBAL STOP consequence
5. ... more ACTION_CANCELLED

`find_last_negative_event` iterates reversed → finds `ACTION_CANCELLED(period_cancelled)` → renders `❌ 🌙 22 мая «Месячные ещё не начались»`.

Should render `🔴 🥼 22 мая «Камни в почках»` — doctor rejection is the root cause.

Same bug in `build_negative_event_suggestion` — the "Готовая" button suggestion shows coke/period text instead of doctor rejection text.

### Root cause

Both functions in `potential/services/history_suggestion.py` use "last negative event wins" without priority. `CONTACT_REJECTED` should always win over `ACTION_CANCELLED` because it's the cause, not the consequence.

### Fix — 2 functions in `history_suggestion.py`

**`find_last_negative_event` (line 175-187)**

BEFORE:
```python
def find_last_negative_event(
    events: Iterable[CandidateEvent],
) -> CandidateEvent | None:
    events_list = list(events)
    for ev in reversed(events_list):
        if _is_negative_event(ev):
            return ev
    return None
```

AFTER:
```python
def find_last_negative_event(
    events: Iterable[CandidateEvent],
) -> CandidateEvent | None:
    events_list = list(events)
    rejection: CandidateEvent | None = None
    last_neg: CandidateEvent | None = None
    for ev in reversed(events_list):
        if not _is_negative_event(ev):
            continue
        if last_neg is None:
            last_neg = ev
        if ev.event_type == EventType.CONTACT_REJECTED:
            rejection = ev
            break
    return rejection or last_neg
```

**`build_negative_event_suggestion` (line 147-159)**

BEFORE:
```python
def build_negative_event_suggestion(
    events: Iterable[CandidateEvent],
) -> Suggestion | None:
    events_list = list(events)
    for ev in reversed(events_list):
        if _is_negative_event(ev):
            return _negative_suggestion_from_payload(ev.payload)
    return None
```

AFTER:
```python
def build_negative_event_suggestion(
    events: Iterable[CandidateEvent],
) -> Suggestion | None:
    ev = find_last_negative_event(events)
    if ev is None:
        return None
    return _negative_suggestion_from_payload(ev.payload)
```

### Files affected

| File | Change |
|---|---|
| `potential/services/history_suggestion.py` | Priority logic in `find_last_negative_event`, refactor `build_negative_event_suggestion` to reuse it |
| `tests/potential/services/test_history_suggestion.py` | Tests for CONTACT_REJECTED priority |

### Affected screens

Both functions are used in 3 places:
- Archive preconfirm (enter_archive_flow, line 244)
- Archive confirmation (line 410, 470)
- Return-to-queue flow (return_flow.py, line 206, 304, 357)

---

## Bug 3 — Cancel events from GLOBAL STOP have no `short_ru`/`short_uz` in payload

### Problem

`render_neg_event_line` calls `_resolve_short_text` which reads only `short_ru`/`short_uz` from the event payload. But GLOBAL STOP cancel events only write `full_ru`/`full_uz`:

| GLOBAL STOP event | Has `short_ru`/`short_uz`? | Has `full_ru`/`full_uz`? |
|---|---|---|
| `CONTACT_REJECTED` | yes | yes |
| `ACTION_CANCELLED(period_cancelled)` | **no** | yes (from `card.period.full_ru`) |
| `ACTION_CANCELLED(stopped_coke)` | **no** | yes (from `card.coke.full_ru`) |
| `ACTION_CANCELLED(treatment_completed)` | **no** | **no** (no text at all) |
| `ACTION_CANCELLED(other_cancelled)` | **no** | yes (from `card.track_c.full_ru`) |
| `DIF_SKIPPED` | **no** | yes |
| `NOT_FLOWN` | **no** | yes |

Result: even if Bug 2 fix is bypassed and a cancel event is displayed, its description is always empty.

Same problem in `_negative_suggestion_from_payload` — the "Готовая" button label reads `short_ru` which is empty.

Note: `full_ru`/`full_uz` are only populated when the track had a reschedule/extension. If the track was just started without any reschedule, both `short_*` and `full_*` are empty — no text to show, and that's correct.

### Fix — 2 functions

**1. `neg_event_line.py:73-77` — `_resolve_short_text`**

BEFORE:
```python
def _resolve_short_text(ev: CandidateEvent, *, lang: str) -> str:
    p = ev.payload
    if lang == "uz":
        return str(p.get("short_uz", "")) or str(p.get("short_ru", ""))
    return str(p.get("short_ru", "")) or str(p.get("short_uz", ""))
```

AFTER:
```python
def _resolve_short_text(ev: CandidateEvent, *, lang: str) -> str:
    p = ev.payload
    if lang == "uz":
        return (
            str(p.get("short_uz", ""))
            or str(p.get("short_ru", ""))
            or str(p.get("full_uz", ""))
            or str(p.get("full_ru", ""))
        )
    return (
        str(p.get("short_ru", ""))
        or str(p.get("short_uz", ""))
        or str(p.get("full_ru", ""))
        or str(p.get("full_uz", ""))
    )
```

**2. `history_suggestion.py:162-172` — `_negative_suggestion_from_payload`**

BEFORE:
```python
def _negative_suggestion_from_payload(payload: dict[str, Any]) -> Suggestion:
    short_ru = _coalesce_str(payload.get("short_ru"))
    short_uz = _coalesce_str(payload.get("short_uz"))
    lang = _lang_var.get()
    label_text = short_uz if lang == "uz" else short_ru
    return Suggestion(
        code=_NEGATIVE_SUGGESTION_CODE,
        label=label_text,
        reason_ru=short_ru,
        reason_uz=short_uz,
    )
```

AFTER:
```python
def _negative_suggestion_from_payload(payload: dict[str, Any]) -> Suggestion:
    short_ru = _coalesce_str(payload.get("short_ru")) or _coalesce_str(payload.get("full_ru"))
    short_uz = _coalesce_str(payload.get("short_uz")) or _coalesce_str(payload.get("full_uz"))
    lang = _lang_var.get()
    label_text = short_uz if lang == "uz" else short_ru
    return Suggestion(
        code=_NEGATIVE_SUGGESTION_CODE,
        label=label_text,
        reason_ru=short_ru,
        reason_uz=short_uz,
    )
```

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/neg_event_line.py` | `_resolve_short_text` fallback to `full_ru`/`full_uz` |
| `potential/services/history_suggestion.py` | `_negative_suggestion_from_payload` fallback to `full_ru`/`full_uz` |

### Affected screens

Same as Bug 2 — all archive and return-to-queue screens that display neg event text.

---

## Bug 4 — Archive buttons are gray instead of blue (primary)

### Problem

Active (clickable) buttons on the archive preconfirm and confirmation screens use plain `InlineKeyboardButton` which renders gray in Telegram. They should be `styled_button(..., style="primary")` (blue) to match the rest of the bot.

### Fix — 2 keyboards in `archive_flow.py`

**1. Preconfirm keyboard — `_btn` helper (line 161-167)**

BEFORE:
```python
def _btn(reason: ArchiveReason, label: str) -> InlineKeyboardButton:
    cond_key = _REASON_CONDITIONS.get(reason)
    is_blue = cond_key is None or conditions.get(cond_key, False)
    cb_data = ArchiveReasonCb(reason=reason).pack()
    if is_blue:
        return InlineKeyboardButton(text=label, callback_data=cb_data)
    return styled_button(label, cb_data, style="danger")
```

AFTER:
```python
def _btn(reason: ArchiveReason, label: str) -> InlineKeyboardButton:
    cond_key = _REASON_CONDITIONS.get(reason)
    is_active = cond_key is None or conditions.get(cond_key, False)
    cb_data = ArchiveReasonCb(reason=reason).pack()
    if is_active:
        return styled_button(label, cb_data, style="primary")
    return styled_button(label, cb_data, style="danger")
```

**2. Confirmation keyboard — `_build_confirmation_keyboard` (line 348-367)**

BEFORE:
```python
def _build_confirmation_keyboard() -> InlineKeyboardMarkup:
    t = ArchiveFlowTemplates
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t.btn_confirm_yes(),
                    callback_data=ArchiveConfirmCb(
                        action=ArchiveConfirmAction.YES,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=t.btn_confirm_no(),
                    callback_data=ArchiveConfirmCb(
                        action=ArchiveConfirmAction.NO,
                    ).pack(),
                ),
            ],
        ],
    )
```

AFTER:
```python
def _build_confirmation_keyboard() -> InlineKeyboardMarkup:
    t = ArchiveFlowTemplates
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                styled_button(
                    t.btn_confirm_yes(),
                    ArchiveConfirmCb(
                        action=ArchiveConfirmAction.YES,
                    ).pack(),
                    style="primary",
                ),
                styled_button(
                    t.btn_confirm_no(),
                    ArchiveConfirmCb(
                        action=ArchiveConfirmAction.NO,
                    ).pack(),
                    style="danger",
                ),
            ],
        ],
    )
```

Note: «❌ Нет» gets `danger` (red) because it cancels the archive action — consistent with cancel/destructive button patterns in the bot.

### Files affected

| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/archive/archive_flow.py` | `_btn` → `styled_button(primary)`, `_build_confirmation_keyboard` → `styled_button(primary/danger)` |
| `potential/features/potential_pipeline/handlers/callback/return_flow.py` | Same pattern — preconfirm + confirmation keyboards |

### Same bugs in return_flow.py (↩️ В обзвон)

`return_flow.py` has the same 2 gray-button problems:

**1. Preconfirm keyboard — `build_return_preconfirm_keyboard` (line 130-154)**

BEFORE:
```python
def build_return_preconfirm_keyboard(
    *,
    has_negative_event: bool,
) -> InlineKeyboardMarkup:
    t = CallbackFlowTemplates
    ready_cb = ReturnReasonCb(reason=ReturnReason.READY).pack()
    label = t.label_ready_reason()
    if has_negative_event:
        ready_btn = InlineKeyboardButton(text=label, callback_data=ready_cb)
    else:
        ready_btn = styled_button(label, ready_cb, style="danger")
    custom_btn = InlineKeyboardButton(
        text=t.label_custom_reason(),
        callback_data=ReturnReasonCb(reason=ReturnReason.CUSTOM).pack(),
    )
    back_btn = InlineKeyboardButton(
        text=t.btn_cancel_label(),
        callback_data=ReturnReasonCb(reason=ReturnReason.BACK).pack(),
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [ready_btn, custom_btn],
            [back_btn],
        ],
    )
```

AFTER:
```python
def build_return_preconfirm_keyboard(
    *,
    has_negative_event: bool,
) -> InlineKeyboardMarkup:
    t = CallbackFlowTemplates
    ready_cb = ReturnReasonCb(reason=ReturnReason.READY).pack()
    label = t.label_ready_reason()
    if has_negative_event:
        ready_btn = styled_button(label, ready_cb, style="primary")
    else:
        ready_btn = styled_button(label, ready_cb, style="danger")
    custom_btn = styled_button(
        t.label_custom_reason(),
        ReturnReasonCb(reason=ReturnReason.CUSTOM).pack(),
        style="primary",
    )
    back_btn = InlineKeyboardButton(
        text=t.btn_cancel_label(),
        callback_data=ReturnReasonCb(reason=ReturnReason.BACK).pack(),
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [ready_btn, custom_btn],
            [back_btn],
        ],
    )
```

**2. Confirmation keyboard — `_build_return_confirmation_keyboard` (line 245-263)**

BEFORE:
```python
return InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text=t.btn_confirm_yes(),
                callback_data=ReturnConfirmCb(
                    action=ReturnConfirmAction.YES,
                ).pack(),
            ),
            InlineKeyboardButton(
                text=t.btn_confirm_no(),
                callback_data=ReturnConfirmCb(
                    action=ReturnConfirmAction.NO,
                ).pack(),
            ),
        ],
    ],
)
```

AFTER:
```python
return InlineKeyboardMarkup(
    inline_keyboard=[
        [
            styled_button(
                t.btn_confirm_yes(),
                ReturnConfirmCb(
                    action=ReturnConfirmAction.YES,
                ).pack(),
                style="primary",
            ),
            styled_button(
                t.btn_confirm_no(),
                ReturnConfirmCb(
                    action=ReturnConfirmAction.NO,
                ).pack(),
                style="danger",
            ),
        ],
    ],
)
```

Note: Bug 2 (CONTACT_REJECTED priority) and Bug 3 (short_ru fallback) are fixed automatically — return_flow uses the same `find_last_negative_event` + `render_neg_event_line` functions.
