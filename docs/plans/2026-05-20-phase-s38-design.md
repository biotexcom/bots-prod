# Phase S38 — 3 bugfixes: coke re-start guard + track_context + max-2 popup (design)

## Bug 1 — re-start guard blocks FINISHED/STOPPED

Manager cannot start a new coke course when cokes are FINISHED or STOPPED. Selecting a date in the calendar silently returns the same card — no new course created, no error shown.

## Root cause

`coke_start_picker.py:154` has a stale-state guard:

```python
# potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py:154
if card.coke.kind != CokeKind.EMPTY:
    logger.warning("coke_start_stale_state", ...)
    await state.clear()
    fire_and_forget_card_render(...)
    return
```

This guard was written before S35 (period+coke independence). In the old coupled model, coke could only start from EMPTY because `ACTION_SCHEDULED(period_waiting)` reset everything. After S35, manager can legitimately re-start coke from FINISHED or STOPPED state (e.g. girl completed one course, needs another).

The guard treats FINISHED and STOPPED as "stale" — same as ACTIVE. It silently re-renders the card and returns. Manager sees no change, no error.

## Why it's wrong

**The guard's intent is correct:** prevent double-start if another session already started coke while this manager was choosing a date. That race condition only exists for `CokeKind.ACTIVE` — someone else already started the course.

**But FINISHED and STOPPED are legitimate entry states.** The dispatch path in `card.py:561` correctly routes these to the picker (only ACTIVE goes to sub-card). The compute function `compute_coke` (period.py:426) correctly handles re-start — `ACTION_SCHEDULED(kind=coke_course)` resets all state to ACTIVE. The service `start_coke` (period_service.py:91) just writes the event. Only the picker guard blocks it.

**Period picker has no such guard** — `period_waiting_picker.py` works for all states (EMPTY, STARTED, CANCELLED). This is the correct pattern.

## Reproduction

1. Open a potential card where coke is FINISHED (🟢 💊) or STOPPED (❌ 💊).
2. Click 🌙💊 → submenu → 💊 Коки.
3. Calendar opens (dispatch is correct).
4. Pick any date.
5. Card re-renders unchanged. No new coke course. Log shows `coke_start_stale_state` warning.

## Fix

**File:** `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py`
**Line:** 154
**Change:** Replace `!= CokeKind.EMPTY` with `== CokeKind.ACTIVE`

### Before (line 154):
```python
if card.coke.kind != CokeKind.EMPTY:
```

### After:
```python
if card.coke.kind == CokeKind.ACTIVE:
```

This is a one-line change. The rest of the guard body (warning log, state.clear, re-render, return) stays identical — the stale-state protection for ACTIVE remains.

---

## Bug 2 — coke picker calendar shows no track lines (missing `track_context="coke"`)

### Symptom

When manager opens the coke calendar picker (💊 Коки → calendar), the screen shows only the header + «Выбери дату» — **no coke track line** above the calendar. Compare with period picker which correctly shows `🟢 🌙 {date}` + accordion.

### Root cause

`coke_start_picker.py` does NOT pass `track_context="coke"` in TWO places:

**Place 1 — `enter_coke_picker` (line 94):**
```python
# coke_start_picker.py:94
header_block = build_flow_screen_text(card=card)  # ← no track_context!
```
Should be:
```python
header_block = build_flow_screen_text(card=card, track_context="coke")
```

**Place 2 — `create_coke_start_router` (line 124):**
```python
# coke_start_picker.py:124
screen_builder=make_flow_screen_builder(),  # ← no track_context!
```
Should be:
```python
screen_builder=make_flow_screen_builder(track_context="coke"),
```

The `screen_builder` is used by the inner `create_date_picker_router` for month/year navigation — when manager clicks `<<` or `>>`, it re-renders the screen with the new calendar. Without `track_context`, it renders only the header.

### Evidence — period picker is correct

`period_waiting_picker.py` passes `track_context="period"` in both places:
- Line 97: `build_flow_screen_text(card=card, track_context="period")`
- Line 128: `make_flow_screen_builder(track_context="period")`

Coke picker should mirror this pattern with `track_context="coke"`.

### Fix

**File:** `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py`

**Line 94** — add `track_context="coke"`:
```python
# Before:
header_block = build_flow_screen_text(card=card)
# After:
header_block = build_flow_screen_text(card=card, track_context="coke")
```

**Line 124** — add `track_context="coke"`:
```python
# Before:
screen_builder=make_flow_screen_builder(),
# After:
screen_builder=make_flow_screen_builder(track_context="coke"),
```

### Result

Calendar screen for coke will show:
```
👩 Барно Азимова
28 лет  📍 Самаркандская

🟢 💊 20 мая 24/42
❝ Врач назначил лечение — подробности не уточнены. ❞

«Выбери дату»

       << Май 2026 >>
...
```

Instead of the current bare:
```
👩 Барно Азимова
28 лет  📍 Самаркандская

«Выбери дату»
```

---

## Bug 3 — max-2 active actions popup not removed (S36 leftover)

### Symptom

Manager has 2 active actions (e.g. 🌙 WAITING + 💊 ACTIVE). Clicks any **inactive** button (🧪🥼🤒, 💉 ДИФ, ✈️ Вылет) → popup: "⚠️ Уже идут 2 действия — сначала заверши одно". Cannot start a 3rd action.

S36 design explicitly said to remove this limit. Button colors were already fixed (S36 removed max-2 from `_action_btn_style` in `main_card.py`), but the popup guard in `card.py` was forgotten.

### How the blocking system works — full picture

`_blocking_popup(card, action)` in `card.py:78-89` runs 4 checks in order. First match wins:

```python
def _blocking_popup(card: PotentialCardData, action: CardAction) -> str | None:
    # Check 1: doctor rejected → ALL buttons blocked
    if _is_doctor_rejected(card):
        return MainCardTemplates.popup_doctor_rejected()

    # Check 2: clicking 🔖 Другое while ANY action active → blocked
    if action == CardAction.OTHER:
        if count_active_actions(card) > 0:
            return MainCardTemplates.popup_close_actions_for_other()
        return None

    # Check 3: 🔖 Другое is ACTIVE → all OTHER buttons blocked
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return MainCardTemplates.popup_close_other_first()

    # Check 4: ★ THIS IS THE BUG — max-2 limit ★
    if not _is_action_active(card, action) and count_active_actions(card) >= 2:
        return MainCardTemplates.popup_max_two_actions()

    return None
```

### What `count_active_actions` counts (main_card.py:164-181)

```python
def count_active_actions(card: PotentialCardData) -> int:
    count = 0
    if card.period.kind == PeriodKind.WAITING:     # 🌙 waiting for period
        count += 1
    if card.coke.kind == CokeKind.ACTIVE:           # 💊 coke course running
        count += 1
    if _is_track_bc_active(card.track_b):           # 🧪🥼🤒 any stage active
        count += 1
    if card.track_d.dif_phase == "rescheduled":     # 💉 DIF scheduled
        count += 1
    if card.track_d.flight_phase == "rescheduled":  # ✈️ Flight scheduled
        count += 1
    return count  # max possible = 5
```

### What STAYS after removing max-2 (checks 1, 2, 3)

| # | Rule | When | Popup text | Status |
|---|---|---|---|---|
| 1 | Doctor rejected | `doctor_1st.kind == CLOSED_NEGATIVE` | "⚠️ Врач отказал — действия заблокированы" | **KEEP** — all buttons RED, nothing works |
| 2 | 🔖 Другое mutual exclusion (inbound) | Clicking 🔖 while any action ACTIVE | "⚠️ Сначала закрой активные действия" | **KEEP** — 🔖 incompatible with other tracks |
| 3 | 🔖 Другое mutual exclusion (outbound) | 🔖 is ACTIVE, clicking any other button | "⚠️ Сначала закрой «Другое»" | **KEEP** — must close 🔖 first |
| 4 | **Max-2 limit** | **≥2 active, clicking inactive button** | **"⚠️ Уже идут 2 действия — сначала заверши одно"** | **DELETE** |

### Fix

**File:** `potential/features/potential_pipeline/handlers/card.py`
**Lines:** 87-88

Delete these two lines:
```python
    if not _is_action_active(card, action) and count_active_actions(card) >= 2:
        return MainCardTemplates.popup_max_two_actions()
```

The function becomes:
```python
def _blocking_popup(card: PotentialCardData, action: CardAction) -> str | None:
    if _is_doctor_rejected(card):
        return MainCardTemplates.popup_doctor_rejected()
    if action == CardAction.OTHER:
        if count_active_actions(card) > 0:
            return MainCardTemplates.popup_close_actions_for_other()
        return None
    if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return MainCardTemplates.popup_close_other_first()
    return None
```

### Keep `count_active_actions` function — still used

`count_active_actions` is still used by:
- Check 2 above: `if count_active_actions(card) > 0:` (🔖 Другое inbound block)
- `_compute_other_style` in `main_card.py:200`: 🔖 button RED when any action active

Do NOT delete the function. Only delete the max-2 check in `_blocking_popup`.

### Keep `popup_max_two_actions` template — dead code cleanup optional

`MainCardTemplates.popup_max_two_actions()` in `templates/main_card.py:287-291` becomes unused after removing the check. Can be deleted but not required — it's dead code, not a bug.

### Test changes

**File:** `tests/potential/features/potential_pipeline/test_card_handler_s23a.py`

Two existing tests need to change:

**1. `test_max_two_blocks_third` (line 129-137) — DELETE or INVERT.**

Currently asserts that 3rd action IS blocked:
```python
def test_max_two_blocks_third(self) -> None:
    card = _card(
        period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE),
    )
    popup = _blocking_popup(card, CardAction.DIF)
    assert popup is not None
    assert "2" in popup
```

Replace with test that 3rd action is ALLOWED:
```python
def test_no_max_two_limit(self) -> None:
    """S38: max-2 limit removed — 3rd action allowed."""
    card = _card(
        period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE),
    )
    assert _blocking_popup(card, CardAction.DIF) is None
```

**2. `test_max_two_allows_active_button` (line 139-145) — DELETE.**

This test verified that clicking an already-active button bypasses the max-2 limit. With no max-2 limit, the test is irrelevant. Delete it.

**3. Add new test — all 5 actions active, 6th still allowed:**
```python
def test_all_five_active_no_block(self) -> None:
    """S38: even with 5 active actions, no max-N popup."""
    card = _card(
        period=PeriodState(kind=PeriodKind.WAITING, expected=date(2026, 6, 1)),
        coke=CokeState(kind=CokeKind.ACTIVE, coke_start=date(2026, 5, 1)),
        track_b=AnalysisTrackState(kind=TrackStateKind.ANALYSIS_ACTIVE),
        track_d=DifTrackState(
            dif_phase="rescheduled", dif_date=date(2026, 6, 1),
            flight_phase="rescheduled", flight_date=date(2026, 7, 1),
        ),
    )
    # All 5 active, clicking any non-OTHER button should work
    assert _blocking_popup(card, CardAction.PERIOD) is None
```

**4. Keep existing tests for rules 1, 2, 3** — `test_doctor_rejected_blocks`, `test_other_active_blocks_actions`, `test_actions_active_blocks_other` stay unchanged.

**File:** `tests/potential/features/potential_pipeline/test_templates_s23a_popups.py`

`test_popup_max_two_actions_*` (lines 19-26) — template tests. Can stay (template still exists even if unused) or delete for cleanliness. Optional.

---

## Test plan

**File:** `tests/potential/features/potential_pipeline/handlers/track_a/test_coke_start_picker.py`

Current tests are structural only (router name, handler count, SG attribute). Add scenario tests:

1. **`test_start_coke_from_empty`** — coke EMPTY → pick date → `starter.start_coke` called → card re-renders with ACTIVE coke. (Happy path, should already work.)
2. **`test_start_coke_from_finished`** — coke FINISHED → pick date → `starter.start_coke` called → card re-renders with ACTIVE coke. (Currently broken — guard blocks.)
3. **`test_start_coke_from_stopped`** — coke STOPPED → pick date → `starter.start_coke` called → card re-renders with ACTIVE coke. (Currently broken — guard blocks.)
4. **`test_stale_guard_blocks_active`** — coke ACTIVE → pick date → `starter.start_coke` NOT called → card re-renders unchanged → log warning emitted. (Guard still works.)

### How to invoke `on_calendar_step` (it's a closure)

`on_calendar_step` is defined inside `create_coke_start_router()` — you can't import it directly. Two approaches:

**Option A — call through the router** (preferred, tests real wiring):
```python
router = create_coke_start_router()
# Build a fake CalendarCallback update, feed it through the router
# with mocked Dishka deps. See tests/mock_server/ for UpdateBuilder pattern.
```

**Option B — extract and call directly:**
```python
# The handler is at router.callback_query.handlers[0].callback
# Access it via router introspection if needed.
```

Option A is better — it tests that the handler is actually registered and reachable.

### Test setup pattern

Each test needs:
- `AsyncMock(spec=CardFetcher)` returning a `PotentialCardData` with the desired `coke.kind`
- `AsyncMock(spec=CokeStarter)` to verify `start_coke` was/wasn't called
- `FSMContext` with `CokeStartPickerSG.waiting_date` state and `data={"contact_id": X, "entry_thread_id": 0, "entry_msg_id": Y}`
- A `CalendarCallback` that triggers `selected=True` from `calendar.process_selection`

For `PotentialCardData` construction, see existing fixtures in `tests/potential/conftest.py` or `tests/potential/services/` — they build card data with specific track states.

5. **`test_enter_coke_picker_passes_track_context`** — call `enter_coke_picker()` with `card_fetcher` → mock `build_flow_screen_text` → assert called with `track_context="coke"`. (Bug 2 fix verification.)
6. **`test_screen_builder_passes_track_context`** — verify `make_flow_screen_builder(track_context="coke")` is used in `create_coke_start_router`. (Bug 2 fix verification.)

## Files affected

| File | Lines | Change |
|---|---|---|
| `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py` | 154 | Bug 1: `!= EMPTY` → `== ACTIVE` |
| `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py` | 94 | Bug 2: add `track_context="coke"` |
| `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py` | 124 | Bug 2: add `track_context="coke"` |
| `potential/features/potential_pipeline/handlers/card.py` | 87-88 | Bug 3: delete max-2 popup (2 lines) |
| `tests/potential/features/potential_pipeline/handlers/track_a/test_coke_start_picker.py` | — | Bug 1+2: add 6 tests |
| `tests/potential/features/potential_pipeline/test_card_handler_s23a.py` | 129-145 | Bug 3: rewrite max-2 tests |

## No other changes needed

- **Dispatch** (`card.py:561`) — already correct: ACTIVE → sub-card, everything else → picker.
- **Compute** (`period.py:426`) — already correct: `ACTION_SCHEDULED(coke_course)` resets to ACTIVE.
- **Service** (`period_service.py:91`) — already correct: writes event unconditionally.
- **Render** (`track_a_line.py`) — already correct: renders all CokeKind states independently.
- **`flow_screen.py`** — already correct: handles `track_context="coke"` at line 68-69.
- **`count_active_actions`** — keep: used by 🔖 Другое mutual exclusion + button color logic.
- **`_action_btn_style`** — already correct: S36 already removed max-2 from button colors.
- **`_compute_other_style`** — keep: 🔖 button RED when any action active (unrelated to max-2).
- **No DB changes.** No migration. No new events.
- **No bilingual strings.** No UI text changes. (popup text `popup_max_two_actions` becomes dead code — optional cleanup.)

## Spec sync

No spec changes needed — `docs/potential/` already describes coke as independent track (updated in S35).
