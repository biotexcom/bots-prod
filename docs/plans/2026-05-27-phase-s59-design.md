# Phase S59 — 6 bugfixes: doctor_1st auto-activation, idle after submission, doctor_2nd warn, coke extension overdue, sub-filter color on re-entry, content filter default block

## STRICT: Do NOT modify business specs during plan/execute — NO EXCEPTIONS
`docs/potential/`, `docs/call/`, `docs/webapp/` — **ABSOLUTELY DO NOT TOUCH during plan/execute steps. NOT A SINGLE FILE. NOT A SINGLE LINE.** Spec is already correct — the code was wrong.

## Execution order
1. **Bugfix 1** — Remove doctor_1st auto-activation (standalone, `analysis.py` line 308)
2. **Bugfix 2** — Idle rendering after analyses submission (depends on Bugfix 1, same file + state constructor)
3. **Bugfix 3** — Doctor 2nd `warn=False` (standalone, 3 render files)
4. **Bugfix 4** — Coke extension false overdue (standalone, `formatting.py` line 73)
5. **Bugfix 5** — Sub-filter color lost on re-entry (standalone, `filter_menu.py` line 130)
6. **Bugfix 6** — Content filter silently passes unregistered states (middleware default + cleanup)

---

## Bugfix 1: `ANALYSIS_SUBMITTED` auto-activates doctor_1st

### Problem

`ANALYSIS_SUBMITTED` in `compute_track_b` unconditionally sets `_doctor_1st_kind = TrackBStageKind.ACTIVE` (line 308 of `potential/services/track_state/analysis.py`). This violates three spec rules:

1. **track-b.md §2.3:** "No auto-transition — trainee decides when." After [🟢 Пришла], trainee must manually press [🥼 1-й врач] to schedule a doctor appointment.
2. **track-b.md §6:** "All 4 stages are independent. Closing one stage does NOT reset others."
3. **list.md §1.8:** "no active action = idle (💤). A candidate moves to 💤 when ALL her actions are closed or not started."

**Symptom 1 — general case:** After [🟢 Пришла] without scheduling a doctor, contact appears in 🥼 Doctor group instead of 💤 Idle.

**Symptom 2 — Наргиза (treatment active + stale doctor):** When [🟢 Пришла] fires AFTER doctor already prescribed treatment, line 308 overwrites `_doctor_1st_kind = CLOSED_SUCCESS` back to `ACTIVE`. Treatment yielding (`formatting.py:136-147`) replaces 🤒 line with stale 🥼 line. Main card unaffected — uses separate folds.

### Root cause

**File:** `potential/services/track_state/analysis.py`, line 308

### Fix

Remove line 308. No replacement.

**Before:**
```python
_analyses_kind = TrackBStageKind.CLOSED_SUCCESS
_doctor_1st_kind = TrackBStageKind.ACTIVE
```

**After:**
```python
_analyses_kind = TrackBStageKind.CLOSED_SUCCESS
```

### Effects

| Scenario | Before fix | After fix |
|---|---|---|
| [🟢 Пришла], no doctor, no other active stages | 🥼 Doctor group | 💤 Idle (spec-correct) |
| [🟢 Пришла], treatment already active (Наргиза) | 🥼 Doctor (treatment yielded to stale doctor) | 🤒 Treatment (spec-correct) |
| [🟢 Пришла], doctor explicitly scheduled via [🥼 1-й врач] | 🥼 Doctor group | 🥼 Doctor group (unchanged — `_doctor_1st_kind` already ACTIVE from `ACTION_SCHEDULED`) |
| Main card rendering | Unaffected (separate folds) | Unaffected |

### Consumer safety (all checked)

All consumers of `doctor_1st_kind` and `substage == "doctor_1st_waiting"` are guarded by `state.kind == ANALYSIS_ACTIVE` or `doctor_1st_kind == ACTIVE`. After the fix, `_derived_kind = EMPTY` and `doctor_1st_kind = EMPTY` → none of these branches are reached.

| File | Guard | Safe? |
|---|---|---|
| `filter_predicates.py:65` | `b.kind == ANALYSIS_ACTIVE` | Yes — kind=EMPTY |
| `filter_predicates.py:84` | `b.kind == ANALYSIS_ACTIVE` | Yes |
| `sort_key.py:99, 117` | `b.kind == ANALYSIS_ACTIVE` | Yes |
| `track_b_list_line.py:26` | `state.kind == ANALYSIS_ACTIVE` | Yes |
| `track_b_line.py:33` | `state.kind == ANALYSIS_ACTIVE` | Yes |
| `formatting.py:79` | `doctor_1st_kind == ACTIVE` | Yes — kind=EMPTY |
| `priority.py:32, 57` | `doctor_1st_kind == ACTIVE` | Yes |

### Files affected
| File | Change |
|---|---|
| `potential/services/track_state/analysis.py` | Remove line 308 |
| `test_analysis_s32.py:84` `test_doctor_1st_active_after_submit` | Change assertion from `ACTIVE` to `EMPTY` |

---

## Bugfix 2: Idle line shows `💤` instead of `💤 ✅ 🧪 {date}` after analyses submission

### Problem

After Bugfix 1, contact correctly lands in 💤 Idle when analyses are submitted without a doctor appointment. But `idle_line.py:80` checks `row.track_b.kind in _CLOSED` — the combined state's `kind = EMPTY` (default), not `CLOSED_SUCCESS`. Track B doesn't contribute to idle candidates. Contact shows just `💤` instead of `💤 ✅ 🧪 {date}` (spec list.md §1.7, line 199).

Additionally, `substage = "doctor_1st_waiting"` (line 311) would give idle icon `🥼` instead of `🧪` — wrong icon for the "analyses submitted" state.

### Root cause

**File:** `potential/services/track_state/analysis.py`, `ANALYSIS_SUBMITTED` state constructor (lines 310-322)

The state constructor sets `kind=EMPTY` (default) and `substage="doctor_1st_waiting"`. After Bugfix 1, these values propagate to the final state via the derived kind `else` branch. The idle line needs `kind=CLOSED_SUCCESS`, `substage="appointment"`, `closed_at`, and `closed_event_id` to render `💤 ✅ 🧪 {date}`.

### Fix

Modify the `ANALYSIS_SUBMITTED` state constructor.

**Before (lines 309-322):**
```python
if _treatment_kind != TrackBStageKind.ACTIVE:
    state = AnalysisTrackState(
        substage="doctor_1st_waiting",
        appointment_date=appointment_date,
        appointment_event_id=appointment_event_id,
        is_retake=is_retake,
        extension_count=extension_count,
        submitted_at=submitted_at,
        submitted_event_id=submitted_event_id,
        result_date=result_date,
        full_ru=state.full_ru,
        full_uz=state.full_uz,
        prev_close_reason=state.prev_close_reason,
    )
```

**After:**
```python
if _treatment_kind != TrackBStageKind.ACTIVE:
    state = AnalysisTrackState(
        kind=TrackStateKind.CLOSED_SUCCESS,
        substage="appointment",
        appointment_date=appointment_date,
        appointment_event_id=appointment_event_id,
        is_retake=is_retake,
        extension_count=extension_count,
        submitted_at=submitted_at,
        submitted_event_id=submitted_event_id,
        result_date=result_date,
        full_ru=state.full_ru,
        full_uz=state.full_uz,
        prev_close_reason=state.prev_close_reason,
        closed_at=submitted_at,
        closed_event_id=ev.id,
    )
```

Three changes:
1. **`kind=TrackStateKind.CLOSED_SUCCESS`** — idle_line picks up Track B (`kind in _CLOSED`)
2. **`substage="appointment"`** — idle_line gives `🧪` icon (not `🥼`)
3. **`closed_at=submitted_at`, `closed_event_id=ev.id`** — idle_line has date + tiebreaker

### Why `substage="appointment"`?

`idle_line.py:81-88` selects icon by substage:
- `"doctor_1st_waiting"` / `"doctor_1st"` → `🥼`
- `"donor_2nd_waiting"` / `"doctor_2nd"` → `🥼🥼`
- else → `🧪`

`"appointment"` falls through to `🧪`. Existing comment: `appointment → 🧪 Анализы (active or no_show closed)`.

### Effects

| Scenario | After Bugfix 1 only | After Bugfix 2 |
|---|---|---|
| Idle line for "analyses submitted, no doctor" | `💤` (no icon) | `💤 ✅ 🧪 {date}` (spec-correct) |
| Later `ACTION_SCHEDULED(kind=doctor_1st)` | state overwritten by scheduling → unaffected | Same |
| Later `ANALYSIS_RESULT` | state overwritten by verdict → unaffected | Same |
| Treatment active at submission time | `if _treatment_kind != ACTIVE` → state NOT overwritten → unaffected | Same |

### Files affected
| File | Change |
|---|---|
| `potential/services/track_state/analysis.py` | 3 field changes in ANALYSIS_SUBMITTED state constructor |
| Tests for idle rendering after ANALYSIS_SUBMITTED | New test: verify `💤 ✅ 🧪 {date}` |

---

## Bugfix 3: 🥼🥼 Doctor 2nd missing ⚠️ on overdue

### Problem

All render paths for 🥼🥼 Doctor 2nd use `warn=False`, suppressing ⚠️ in the overdue suffix. Per spec (list.md §1.5, track-b.md §5.4), overdue actions must show `⚠️ N дн. назад`.

### Fix

Change `warn=False` to `warn=True` in three files:

**1. `render/track_b_doctor_2nd_line.py:24`** (main card, separate fold)
```python
# before
fmt = format_date_with_relative("🥼🥼", state.scheduled_date, today, warn=False)
# after
fmt = format_date_with_relative("🥼🥼", state.scheduled_date, today, warn=True)
```

**2. `render/track_b_line.py:102`** (main card, combined fold)
```python
# before
fmt = format_date_with_relative("🥼🥼", state.donor_verdict_at, today, warn=False)
# after
fmt = format_date_with_relative("🥼🥼", state.donor_verdict_at, today, warn=True)
```

**3. `render/sub_donor_verdict.py:63`** (sub-card)
```python
# before
body = format_date_with_relative("🥼🥼", state.donor_verdict_at, now, warn=False)
# after
body = format_date_with_relative("🥼🥼", state.donor_verdict_at, now, warn=True)
```

### Files affected
| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/track_b_doctor_2nd_line.py` | `warn=False` → `warn=True` |
| `potential/features/potential_pipeline/render/track_b_line.py` | `warn=False` → `warn=True` |
| `potential/features/potential_pipeline/render/sub_donor_verdict.py` | `warn=False` → `warn=True` |
| Tests for 🥼🥼 overdue rendering | Update expected strings to include `⚠️` |

---

## Bugfix 4: Coke extension — false ⚠️ before name from day 22

### Problem

`_count_overdue_tracks` in `formatting.py:73` uses hardcoded `_COKE_TOTAL = 21` to check coke overdue. It does NOT account for extensions (`extension_count`). With one extension the actual course is 42 days, but the check fires from day 22.

**File:** `potential/features/potential_pipeline/render/formatting.py`, line 73

**Current code:**
```python
if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_day > _COKE_TOTAL:
    count += 1
```

`_COKE_TOTAL` is imported from `track_a_list_line.py:16` and equals `21` always.

Meanwhile the list line renderer (`track_a_list_line.py:23`) correctly uses:
```python
total = _COKE_TOTAL * (1 + coke.extension_count)
```

### Symptom

With one extension, days 22–42:
```
⚠️ Камила              ← false, 20 days of wrong triangle
   ↳ 💊 8 июн. 25/42    ← no ⚠️, correct
```

Trainee sees ⚠️ before name but no overdue in the action line — confusing.

### Fix

**File:** `potential/features/potential_pipeline/render/formatting.py`, line 73

**Before:**
```python
if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_day > _COKE_TOTAL:
    count += 1
```

**After:**
```python
if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_day > _COKE_TOTAL * (1 + row.coke.extension_count):
    count += 1
```

### Effects

| Scenario | Before fix | After fix |
|---|---|---|
| No extension, day 22+ | ⚠️ (correct) | ⚠️ (correct) |
| 1 extension, day 22–42 | ⚠️ (false) | No ⚠️ (correct) |
| 1 extension, day 43+ | ⚠️ (correct) | ⚠️ (correct) |

### Files affected
| File | Change |
|---|---|
| `potential/features/potential_pipeline/render/formatting.py` | Line 73: add `* (1 + row.coke.extension_count)` |
| Tests for coke overdue with extension | New test: verify no ⚠️ on day 25/42 with extension |

---

## Bugfix 5: Sub-filter color lost on filter re-entry

### Problem

When trainee navigates ◀ Назад from Level 2 (sub-filters) to Level 1 (categories), then re-enters the same category, the previously selected sub-filter shows as 🔵 blue instead of 🟢 green. Per spec §3.5: "◀ Назад never resets the filter. All active filters stay green."

### Root cause

**File:** `potential/features/potential_pipeline/handlers/filter_menu.py`, re-entry path (line 130)

The handler reads `current_sub` from Redis (line 117) and fetches data with it (line 123), but does NOT pass it to `fire_and_forget_filter_with_list`. The `sub_filter` parameter defaults to `None` → `build_filter_keyboard` renders all sub-filter buttons as 🔵 blue.

### Fix

Add `sub_filter=current_sub` to the `fire_and_forget_filter_with_list` call.

**File:** `potential/features/potential_pipeline/handlers/filter_menu.py`, line 130

**Before (lines 130-139):**
```python
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=list_text,
            active=active,
            counts=counts,
            data=page_data,
            sub_counts=page_data.sub_counts,
        )
```

**After:**
```python
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=list_text,
            active=active,
            counts=counts,
            data=page_data,
            sub_counts=page_data.sub_counts,
            sub_filter=current_sub,
        )
```

### Effects

| Scenario | Before fix | After fix |
|---|---|---|
| Re-entry with active sub-filter (e.g. 💊) | 💊🔵 (blue) | 💊🟢 (green, spec-correct) |
| Re-entry without sub-filter | All 🔵 blue | All 🔵 blue (unchanged) |
| First entry into category | All 🔵 blue | All 🔵 blue (unchanged) |

### Files affected
| File | Change |
|---|---|
| `potential/features/potential_pipeline/handlers/filter_menu.py` | Add `sub_filter=current_sub` at line 130 |
| Tests for filter re-entry with sub-filter | New test: verify 🟢 color preserved on re-entry |

---

## Bugfix 6: Content filter silently passes unregistered FSM states

### Problem

`ContentFilterMiddleware` has three branches (lines 93-104 of `content_filter.py`):
- `state=None` → block with `default_msg` ✅
- `state` set + rule found → check `content_type in allowed` ✅
- `state` set + no rule → **pass through** ← bug

The "pass through" default means any FSM state without an explicit `content_mw.register()` call silently ignores user messages. 20+ states are unregistered: `CardSG.viewing`, `ArchiveFlowSG.confirming`, `ProgramChoiceSG.picking`, and ~15 calendar states from compound flows.

### Fix — file 1: `libs/middleware/dialog/content_filter.py`, lines 97-99

**Before:**
```python
        rule = self._rules.get(current_state)
        if rule is None:
            return await handler(event, data)
```

**After:**
```python
        rule = self._rules.get(current_state)
        if rule is None:
            await self._block(event, self._default_msg)
            return None
```

Now any state without an explicit rule blocks with `default_msg` (`«👆 Используйте кнопки меню»`). Only states that explicitly ALLOW content need registration.

### Fix — file 2: `potential/features/potential_pipeline/handlers/__init__.py`

Remove `calendar_rule` definition + all 12 `calendar_rule` registrations — they block with `use_menu_buttons()` which is now the default behavior.

**Before (lines 253-268):**
```python
    calendar_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.use_menu_buttons(),
    )
    content_mw.register(_state_key(CokeFinishSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(PeriodStartedPickerSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(OtherCancelSG.waiting_cancel_date), calendar_rule)
    content_mw.register(_state_key(DifSkipSG.waiting_skip_date), calendar_rule)
    content_mw.register(_state_key(PeriodCancelSG.waiting_cancel_date), calendar_rule)
    content_mw.register(_state_key(DifEntrySG.waiting_date), calendar_rule)
    content_mw.register(_state_key(FlightEntrySG.waiting_date), calendar_rule)
    content_mw.register(_state_key(NotFlownSG.waiting_not_flown_date), calendar_rule)
    content_mw.register(_state_key(Doctor1stEntryPickerSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(Doctor2ndEntryPickerSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(VerdictRejectedSG.waiting_date), calendar_rule)
    content_mw.register(_state_key(AnalysesSubmitSG.waiting_date), calendar_rule)
```

**After:** delete these 16 lines entirely. Clean up unused imports (`CokeFinishSG`, `PeriodStartedPickerSG`, etc. — only those NOT used in `_TEXT_INPUT_GROUPS` or router creation).

### What stays registered (needed — different from default)

| Registration | Why |
|---|---|
| `text_rule` for all `waiting_input` | `allowed={"text"}` — permits text input |
| `block_rule` for all `waiting_llm_review` | `error_msg=translation_in_progress()` — different text |
| `SearchSG.waiting_query` with `text_rule` | `allowed={"text"}` — permits text input |
| `translation_rule` for `NormalizerLockSG` | `error_msg=translation_in_progress()` — different text |
| `call_bot/` `AddContactSG.waiting_phone` | `allowed={"text"}` — permits text input |
| `qa/` `QASg.waiting_question` | `allowed={"text"}` — permits text input |
| `qa/` `QASg.waiting_response` | `error_msg=translation_in_progress()` — different text |

### Effects

| Scenario | Before fix | After fix |
|---|---|---|
| Message on card (`CardSG.viewing`) | Silent | `«👆 Используйте кнопки меню»` + auto-delete |
| Message on calendar (compound flow) | Silent | `«👆 Используйте кнопки меню»` + auto-delete |
| Message on confirmation screen | Silent | `«👆 Используйте кнопки меню»` + auto-delete |
| Message on program choice | Silent | `«👆 Используйте кнопки меню»` + auto-delete |
| Message on text input state | Allows text | Allows text (unchanged) |
| Message on LLM review state | `«Перевод...»` | `«Перевод...»` (unchanged) |
| Message on list (`state=None`) | `«👆 Используйте кнопки меню»` | Same (unchanged) |
| Future new states without rule | Silent | Auto-blocked (no code needed) |

### Docstring update

`content_filter.py` class docstring (lines 35-40) — update the third bullet:

**Before:**
```
      - state is set, no rule    -> pass through (let dispatcher route normally)
```

**After:**
```
      - state is set, no rule    -> block with `default_msg` (same as state=None)
```

### Files affected
| File | Change |
|---|---|
| `libs/middleware/dialog/content_filter.py` | Lines 97-99: pass through → block; update docstring line 39 |
| `potential/.../handlers/__init__.py` | Delete lines 253-268 (`calendar_rule` + 12 registrations); clean up unused imports |
| `tests/libs/middleware/test_content_filter.py:52` | `test_state_with_no_rule_passes_through` → expect block, not pass-through |
| `tests/libs/middleware/test_content_filter_global.py:97` | `test_state_without_rule_passes_through` → expect block, not pass-through |

---

## Spec updates

None for any bugfix. The specs are already correct — the code was wrong.
