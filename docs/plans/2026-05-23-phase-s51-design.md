# Phase S51 — Status circles on all sub-cards

## Summary

Add colored status circles (🟡/🟠/🟢/❌) to every sub-card that has a date. Currently only 3 sub-cards show circles (🧪 analyses waiting, 🥼 doctor 1st, 🤒 treatment). 5 sub-cards with dates are missing them. Additionally, the existing 3 sub-cards only support 🟡/🟠 — they need 🟢/❌ for repeat cycles.

## Scope

**Sub-cards only.** List view, main card, filter menus, and LLM/calendar flow screens are NOT affected.

## Circle colors

| Color | Meaning | Condition |
|---|---|---|
| 🟡 | On time, first cycle | `expected >= today` AND no previous close |
| 🟠 | Overdue, first cycle | `expected < today` AND no previous close |
| 🟢 | New cycle after successful completion | Previous cycle closed with success reason |
| ❌ | New cycle after cancellation | Previous cycle closed with cancel reason |

When 🟢/❌ applies, the date-based 🟡/🟠 logic is overridden — the circle shows the "how we got here" color regardless of whether the date is past or future.

## Success/cancel reason mapping

| Sub-card | Success reason → 🟢 | Cancel reason → ❌ |
|---|---|---|
| 🌙 Месячные | `period_started` | `period_cancelled` |
| 💊 Коке | `coke_course_finished` | `stopped_coke` |
| 🧪 Анализы | `is_retake=True` (retake after ok or no-show) | — (no-show closes, retake reopens with 🟢) |
| 🤒 Лечение | treatment completed | treatment cancelled |
| 🔖 Другое | `done` | `other_cancelled` |
| 💉 ДИФ | `DIF_INJECTED` | `DIF_SKIPPED` |
| ✈️ Вылет | `FLOWN` | `NOT_FLOWN` |

Sub-cards without dates (🧪 analyses result, 🥼🥼 donor verdict, 🏁 finale) — no circle (no date to display).

## Visual format

Circle appears before the track line on the sub-card body:

```
🟡 🌙 28 мая через 5 дн.          ← first cycle, on time
🟠 💊 8 мая 21/21 ⚠️ 4 дн. назад  ← first cycle, overdue
🟢 💉 14 июн. через 22 дн.        ← new DIF after previous injected
❌ 🔖 30 мая через 7 дн.           ← new other after previous cancelled
```

## Files affected

### Production code

**`potential/models/track_state.py`** — add `prev_close_reason: str | None = None` field to:
- `PeriodState` (line ~42)
- `CokeState` (line ~84)
- `AnalysisTrackState` (line ~100) — analyses/doctor/treatment share this model
- `OtherTrackState`
- `DifTrackState` — two fields: `dif_prev_close: str | None = None`, `flight_prev_close: str | None = None`

**`potential/services/track_state/period.py`** — in the fold loop, when `ACTION_SCHEDULED(kind=period_waiting)` reopens after a closed state, save the previous `closed_reason_code` into `prev_close_reason`.

**`potential/services/track_state/other.py`** — same pattern: when `ACTION_SCHEDULED(kind=other)` reopens after closed, save previous reason.

**`potential/services/track_state/dif.py`** — when `DIF_RESCHEDULED` follows `DIF_INJECTED`/`DIF_SKIPPED`, save into `dif_prev_close`. Same for `FLIGHT_RESCHEDULED` after `FLOWN`/`NOT_FLOWN` → `flight_prev_close`.

**`potential/services/track_state/analysis.py`** — when analysis reopens (retake, new treatment), save previous close reason.

**`potential/features/potential_pipeline/render/track_line.py`** — expand `status_circle`:
```python
def status_circle(
    expected: date, today: date, prev_close: str | None = None
) -> str:
    if prev_close is not None:
        return "🟢" if prev_close in _SUCCESS_REASONS else "❌"
    return "🟡" if expected >= today else "🟠"
```

**5 sub-cards — add circle** (2-3 lines each):
- `sub_period.py` — import `status_circle`, call with `state.prev_close_reason`
- `sub_coke.py` — import `status_circle`, call with `state.prev_close_reason`
- `sub_other.py` — import `status_circle`, call with `state.prev_close_reason`
- `sub_dif.py` — import `status_circle`, call with `dif_prev_close`
- `sub_final_new.py` — import `status_circle`, call with `flight_prev_close`

**3 sub-cards — pass prev_close to existing `status_circle` call:**
- `sub_analyses_waiting.py:51` — add `state.prev_close_reason`
- `sub_doctor_1st.py:50` — add `state.prev_close_reason`
- `sub_treatment.py:52` — add `state.prev_close_reason`

### Tests

- Unit tests for expanded `status_circle` (4 colors)
- Unit tests for each compute function: verify `prev_close_reason` is set on reopen
- Existing sub-card render tests: verify circle prefix in output text

### Spec sync

- Update sub-card specs in `docs/potential/` to document circle behavior

## NOT affected

- List view (`formatting.py`, track line builders) — no circles in list
- Main card (`build_all_track_lines`) — no circles on main card
- Filter menus — no circles
- LLM/calendar flow screens — no circles
- Card rendering on main card body — no circles
