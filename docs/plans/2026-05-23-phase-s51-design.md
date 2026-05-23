# Phase S51 — Status circles on sub-cards + filter priority fix

Two independent bugs in one phase.

## Bug 1: Status circles missing/incomplete on sub-cards

Add colored status circles (🟡/🟠/🟢/❌) to every sub-card that has a date. Currently only 3 sub-cards show circles (🧪 analyses waiting, 🥼 doctor 1st, 🤒 treatment). 5 sub-cards with dates are missing them. Additionally, the existing 3 sub-cards only support 🟡/🟠 — they need 🟢/❌ for repeat cycles.

## Bug 2: Filter shows contact in all matching filters instead of one

**Current behavior:** a contact with multiple active tracks (e.g. coke + treatment + flight) appears in ALL matching filters (Track A, Track B, Track D). `matches_filter` checks "is any track of this category active?"

**Expected behavior:** contact appears in exactly ONE filter — the one matching its highest-priority active track. Гавхар with flight(FINAL=1) + treatment(3) + coke(7) should appear only in Track D filter, not in Track A or Track B.

Same rule for sub-filters: within Track A, if both coke and period are active, contact appears only in the coke sub-filter (COKE=7 > WAITING_PERIOD=8). Within Track D, already correct (flight excludes DIF).

## Scope

**Bug 1:** Sub-cards only. List view, main card, filter menus, LLM/calendar flow screens are NOT affected.
**Bug 2:** `matches_filter` + `matches_sub_filter` in `filter_predicates.py` + call site in `list_service.py`.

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

---

## Bug 2 — Files affected

### `potential/services/track_state/filter_predicates.py`

**DELETE** individual predicates `_track_a`, `_track_b`, `_track_c`, `_track_d`, `_idle`, `_new`, `_PREDICATES` dict.

**ADD** priority-based mapping and rewrite `matches_filter`:

```python
_GROUP_TO_CATEGORY: dict[PriorityGroup, FilterCategory] = {
    PriorityGroup.FINAL: FilterCategory.TRACK_D,
    PriorityGroup.DIF: FilterCategory.TRACK_D,
    PriorityGroup.TREATMENT: FilterCategory.TRACK_B,
    PriorityGroup.DOCTOR_1ST: FilterCategory.TRACK_B,
    PriorityGroup.DOCTOR_2ND: FilterCategory.TRACK_B,
    PriorityGroup.ANALYSES: FilterCategory.TRACK_B,
    PriorityGroup.COKE: FilterCategory.TRACK_A,
    PriorityGroup.WAITING_PERIOD: FilterCategory.TRACK_A,
    PriorityGroup.OTHER: FilterCategory.TRACK_C,
}

def matches_filter(category: FilterCategory, row: CandidateRow) -> bool:
    if row.card_mode == CardMode.IN_PROGRAM:
        return False
    if category == FilterCategory.NEW:
        return row.priority_group == PriorityGroup.NEW
    if category == FilterCategory.IDLE:
        return row.priority_group == PriorityGroup.IDLE
    return _GROUP_TO_CATEGORY.get(row.priority_group) == category
```

Signature changes: old `(category, *, period, coke, track_b, ...)` → new `(category, row)`.

**FIX** `matches_sub_filter` for Track A — period sub-filter excludes contacts with active coke:

```python
# BEFORE
if sub == SubFilterKind.PERIOD:
    return row.period.kind == PeriodKind.WAITING

# AFTER
if sub == SubFilterKind.PERIOD:
    return row.period.kind == PeriodKind.WAITING and row.coke.kind != CokeKind.ACTIVE
```

Track B and Track D sub-filters already correct (Track B is single state machine, Track D already excludes DIF when flight active).

### `potential/services/list_service.py` (line 148-162)

**BEFORE:**
```python
filtered = [
    r for r in all_rows
    if matches_filter(
        filter_,
        period=r.period, coke=r.coke, track_b=r.track_b,
        track_c=r.track_c, track_d=r.track_d,
        final=r.final, mode=r.card_mode,
        is_fresh_cycle=r.is_fresh_cycle,
    )
]
```

**AFTER:**
```python
filtered = [r for r in all_rows if matches_filter(filter_, r)]
```

### Tests

- Update existing `matches_filter` tests: contact with multiple active tracks → appears in ONE filter only
- Add test: Гавхар scenario (coke+treatment+flight → only Track D)
- Add test: period sub-filter excludes contacts with active coke
- Update `compute_sub_counts` tests for new counts

---

## Bug 3: Idle row expandable hidden for positive closes

**Current behavior:** `build_idle_line` in `idle_line.py` (line 122) only renders `full_text` when `kind not in _POSITIVE`. Contacts closed with ✅ (success) never show expandable text in the list, even when `full_ru`/`full_uz` exists (e.g. "Экзамены.").

**Expected behavior:** expandable shown whenever `full_ru`/`full_uz` is non-empty, regardless of close outcome.

### File: `potential/features/potential_pipeline/render/idle_line.py`

**BEFORE (lines 121-123):**
```python
full_text = ""
if kind not in _POSITIVE:
    full_text = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
```

**AFTER:**
```python
full_text = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
```

`format_full_text_block` already returns `""` when both `full_ru` and `full_uz` are empty — no guard needed.

### Tests

- Add test: idle row with CLOSED_SUCCESS and non-empty `full_ru` → expandable present
- Update any existing test that asserts empty expandable for positive closes

---

## Bug 4: Sub-filter "Назад" resets filter instead of returning to main overlay

**Current behavior:** pressing "Назад" from a sub-filter (e.g. ✈️ within Track D) clears `sub_filter` from session and shows the Track D overlay with sub-filter options. User expects to return to the main category overlay (NEW/💊🌙/🤒🥼🧪/💉✈️/💤).

**Expected behavior:** "Назад" from sub-filter → main category overlay. `sub_filter` preserved in session so re-entering the category shows the previously selected sub-filter.

Affects ALL sub-filters: 💊/🌙 (Track A), 🤒/🥼/🧪/🥼🥼 (Track B), 💉/✈️ (Track D). One fix point.

### File: `potential/features/potential_pipeline/handlers/filter_menu.py` (lines 231-262)

**BEFORE:**
```python
if current_sub is not None:
    await session.save_ui_state(
        tid, page=ui["page"] or 1,
        filter_key=ui["filter"],
        opened_contact_id=ui["opened_contact_id"],
        search_query=None,
        sub_filter=None,           # ← resets sub_filter
    )
    # ... renders overlay with active=active (category sub-filter options)
```

**AFTER:**
```python
if current_sub is not None:
    # sub_filter preserved in session — NOT cleared
    counts = await counts_reader.compute_counts(tid)
    page_data = await list_fetcher.fetch_page(
        tid, filter_=None, page=ui["page"] or 1, counts=counts,
    )
    fire_and_forget_filter_with_list(
        bot=callback.bot, chat_id=tid, message_id=msg_id,
        list_text=build_list_text(page_data),
        active=None,              # ← main category overlay, not sub-filter overlay
        counts=counts, data=page_data,
    )
    return
```

### Tests

- Test: sub-filter active → Назад → renders main category overlay (active=None)
- Test: session retains sub_filter after Назад

---

## Bug 5: Analyses shows 🟢 instead of ❌ when doctor rejects

**Current behavior:** when doctor rejects (`analysis_result(verdict=rejected)`), the analyses stage on the card shows `🟢 🧪` (CLOSED_SUCCESS) because the lab submission was technically successful.

**Expected behavior:** `❌ 🧪` — the analyses stage should show ❌ because the action's purpose wasn't achieved (doctor rejected based on these results).

**Rule:** only actions closed **at the same time** as the rejection get ❌. Actions closed earlier (e.g. DIF injected weeks before) keep their original circle (🟢).

### File: `potential/features/potential_pipeline/render/track_b_analyses_line.py` (lines 35-43)

**BEFORE:**
```python
if state.kind == TrackBStageKind.CLOSED_SUCCESS:
    # ... renders 🟢 🧪
```

**AFTER:** check if Track B overall ended in rejection — if so, analyses stage gets ❌ instead of 🟢.

The exact implementation depends on whether the analyses stage state model already carries the overall Track B outcome. If not, the renderer needs access to the doctor verdict (e.g. via a new field `track_b_rejected: bool` on the stage state, or by passing the overall `track_b.kind` to the analyses line builder).

### Tests

- Test: analyses CLOSED_SUCCESS + doctor rejected → card shows `❌ 🧪`
- Test: analyses CLOSED_SUCCESS + doctor ok → card shows `🟢 🧪` (unchanged)

---

## NOT affected

- List view (`formatting.py`, track line builders) — no circles in list
- Main card (`build_all_track_lines`) — no circles on main card
- LLM/calendar flow screens — no circles
- Card rendering on main card body — no circles
- Filter promotion in `format_candidate_view` — becomes a no-op (contact already in its priority filter) but kept for safety
