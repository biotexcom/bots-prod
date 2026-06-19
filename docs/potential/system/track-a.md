# System — Track A (period + coke)

Technical twin of `potential-track-a`. Source of truth: `potential/` code.
Cross-links: `system/events-catalog.md`, `system/main-card.md`, `system/list.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| 🌙💊 submenu dispatch + `◀ Назад` | `handlers/track_a/dispatcher.py` |
| Period: waiting picker / started picker / reschedule / cancel | `handlers/track_a/period_waiting_picker.py`, `period_started_picker.py`, `period_reschedule_flow.py`, `period_cancel_flow.py` |
| Coke: start / finish / extend / stop | `handlers/track_a/coke_start_picker.py`, `coke_finish_picker.py`, `coke_extend_flow.py`, `coke_stop_flow.py` |
| Sub-card buttons | `handlers/track_a/sub_card_buttons.py` |
| Sub-card / menu renderers | `render/sub_period.py`, `sub_coke.py`, `sub_track_a_menu.py`, `track_a_line.py`, `track_a_list_line.py` |
| Period fold (live) | `services/track_state/period.py::compute_period` |
| Coke fold (live) | `services/track_state/period.py::compute_coke` |
| Models | `models/period_enums.py` (`PeriodKind`, `CokeKind`), `models/track_state.py` (`PeriodState`, `CokeState`) |
| Service | `services/period_service.py` |

## State machines (independent — S31)

`PeriodState.kind` = `PeriodKind`: EMPTY → WAITING → STARTED | CANCELLED. `CokeState.kind` = `CokeKind`: EMPTY → ACTIVE → FINISHED | STOPPED. The two fold from the same event list but ignore each other's events entirely (`compute_period` ignores coke events, `compute_coke` ignores period events). Any 4×4 combination is valid — the card draws both lines independently.

## Events (cross-check `system/events-catalog.md`)

**Period** (`compute_period`): `ACTION_SCHEDULED(kind=period_waiting, expected_date)` → WAITING; `ACTION_EXTENDED(previous_event_id, new_expected_date, full_*)` chained reschedule (`extension_count+1`); `ACTION_COMPLETED(reason_code=period_started, period_date)` → STARTED; `ACTION_CANCELLED(reason_code=period_cancelled, cancel_date, full_*)` → CANCELLED. `overdue_days` filled post-fold from `now`.

**Coke** (`compute_coke`): `ACTION_SCHEDULED(kind=coke_course, start_date)` → ACTIVE; `COKE_EXTENDED(full_*)` extends (`extension_count+1`; if no active coke, treats `start_date` as a fresh cycle); `ACTION_COMPLETED(reason_code=coke_course_finished, end_date)` → FINISHED; `ACTION_CANCELLED(reason_code=stopped_coke, stop_date)` → STOPPED. The STOPPED branch captures `CokeState.closed_auto_trigger = payload.get("auto_trigger")` — `"dif_injected"` for the DIF auto-stop (`dif_service.mark_dif_injected`), `None` for a manual stop or the 1st-doctor-rejection cascade (`global_stop_on_doctor_rejection`, whose `stopped_coke` payload carries no `auto_trigger`). `coke_day` filled post-fold; `coke_total_days = (closed_at - coke_start) + 1`. Counter denominator = 21 × (1 + `extension_count`). The 1-extension cap is enforced in the handler (`[📅 Продлить]` → danger after one extension).

## Flow shapes

- `[🟢 Начались]` / `[🟢 Готово]` — calendar only (pick the real date) → main card.
- `[📅 Перенести]` (period) / `[❌ Отказ]` (period) / `[❌ Перестала]` (coke) — compound text→calendar (LLM-tidied reason, then a date) — see `system/main-card.md` compound-flow notes.
- `[📅 Продлить]` (coke) — reason-only (LLM text, no calendar), writes `COKE_EXTENDED`.
- Sub-card `[◀ Назад]` → the 🌙💊 submenu (not the main card); submenu `[◀ Назад]` → main card.
- **Bug 3 — prompts.** Every text/calendar step's prompt comes from `templates/action_prompts.py::ActionPrompts` (terse bold) wired via `static_prompt(...)` into the configs / `show_stage2_calendar(title_text=...)`. The coke_start / period_waiting pickers render the per-action title inline in their `enter_*` (their `_title_text` is dead — `_NeverEntry`); coke_extend's text prompt renders in its `guard_extend_limit` entry handler.

## Notes

- The card uses the SPLIT folds `compute_period` + `compute_coke` (registered in `services/track_state/fold.py`).
- The coke-course length (21 days) is the single constant `common/constants.py::COKE_COURSE_DAYS`, consumed by `sort_key.py` and the track-A render lines.
- **DIF-stopped coke render (no DB migration).** A STOPPED coke renders as a success purely at render time, keyed on `closed_auto_trigger == "dif_injected"` — so historical DIF-stop events (which carry no payload reason) render correctly with no backfill. Card line (`render/track_a_line.py::build_coke_lines`): 🟢 `{date} {n}/{total}` + accordion `CokeStopTemplates.auto_stop_reason("dif_injected")` (same synthesized string in both `full_ru`/`full_uz` slots — `_t` is resolved at the manager's current language). Idle/list line (`render/idle_line.py`): the candidate is `TrackStateKind.CLOSED_SUCCESS` → status glyph `✅` (idle success convention) vs the card's `🟢` — both mean "success". A manual / doctor-rejection stop (`closed_auto_trigger is None`) keeps ❌ + the trainee's own reason.
