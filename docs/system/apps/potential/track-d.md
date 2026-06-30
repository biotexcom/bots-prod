# System — Track D (DIF + flight)

Technical twin of `potential-track-d`. Source of truth: `potential/` code.
Cross-links: `system/events-catalog.md`, `system/terminal.md` (flight finale),
`system/main-card.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| 💉 / ✈️ dispatch | `handlers/track_d/dispatcher.py` |
| DIF entry / done / reschedule / skip | `handlers/track_d/dif_entry_picker.py`, `dif_ok_picker.py`, `dif_reschedule_flow.py`, `dif_skip_flow.py` |
| Flight entry / flew / reschedule / not-flown | `handlers/track_d/flight_entry_picker.py`, `fly_ok_picker.py`, `flight_reschedule_flow.py`, `not_flown_flow.py` |
| Sub-card buttons + states | `handlers/track_d/sub_card_buttons.py`, `states.py` |
| Renderers | `render/sub_dif.py`, `sub_final_new.py`, `track_d_line.py`, `track_d_list_line.py` |
| Fold | `services/track_state/dif.py::compute_track_d` |
| Services | `services/dif_service.py`, `finale_service.py`, `services/track_state/finale_preconditions.py` |
| Model | `models/track_state.py::DifTrackState` (`DifPhase`, `FlightPhase`), `models/finale.py` |

## State + events (`compute_track_d`, last-event-wins)

`DifTrackState` holds two independent phases. DIF: `dif_phase` ∈ {rescheduled, injected, skipped}. Flight: `flight_phase` ∈ {rescheduled, flown, not_flown}.
- `DIF_RESCHEDULED(new_date)` → `dif_phase=rescheduled` (the "scheduled, waiting" state; the entry picker with no prior DIF also writes this).
- `DIF_INJECTED(date)` → injected; `DIF_SKIPPED(skip_date, full_*)` → skipped.
- `FLIGHT_RESCHEDULED(new_date)` → flight scheduled; `FLOWN` → flown (created_at date); `NOT_FLOWN(not_flown_date, full_*)` → not_flown.
- `CONTACT_NOT_JOINED_PROGRAM` also folds to `flight_phase=not_flown` (legacy finale).
- `dif_prev_close` / `flight_prev_close` carry the previous outcome for the repeat-cycle sub-card circle.

A track is "active/scheduled" only when its phase is `rescheduled` with a non-null date (`priority.py::is_d_active` / `is_d_flight`). `FLOWN` is folded here for rendering AND read by `compute_finality` (`FLOWN → JOINED`) — see `system/terminal.md`.

## Flow shapes

- No date assigned → `[💉 ДИФ]` / `[✈️ Вылет]` open the calendar directly (`dif_entry_picker` / `flight_entry_picker`) and write `DIF_RESCHEDULED` / `FLIGHT_RESCHEDULED` (NOT injected/flown).
- `[🟢 Уколола]` / `[🟢 Улетела]` → calendar only.
- `[📅 Перенести]` → compound text→calendar. `[❌ Отменить]` (DIF skip) / `[❌ Не улетела]` → compound text→calendar.
- `🟢 Улетела` is terminal (enrolls → `system/terminal.md`); `❌ Не улетела` is NOT terminal — the card stays active for a new cycle.
- **Bug 3 — prompts.** Every text/calendar step's prompt comes from `templates/action_prompts.py::ActionPrompts` (terse bold) wired via `static_prompt(...)` into the configs / `show_stage2_calendar(title_text=...)`. The four entry/ok pickers (`dif_entry`, `dif_ok`, `flight_entry`, `fly_ok`) render their per-action calendar title inline.

## Notes

- DIF and flight are fully independent — `compute_track_d` keeps two separate phase variables; the card draws each line on its own. Nothing auto-schedules the flight from the injection.
- **Coke auto-stop (DIF only).** `dif_service.mark_dif_injected(..., previous_coke_event_id)` still appends, in the same transaction as `DIF_INJECTED`, an `ACTION_CANCELLED(reason_code=stopped_coke, previous_event_id, auto_trigger="dif_injected")` when a coke is active — Track A then renders that stop 🟢 (see `system/track-a.md`). `mark_flown` NO LONGER stops the coke: it takes no `previous_coke_event_id`, writes only `FLOWN` + `mark_in_program_on_conn`, and its `flown_txn_started` log no longer carries the `auto_stop_coke` field (`FlownMarker` protocol + the `fly_ok_picker` caller dropped the param too). The 1st-doctor-rejection cascade (`global_stop_on_doctor_rejection`) is a separate `stopped_coke` writer with no `auto_trigger` (renders ❌).
- Reschedule internals (calendar re-append of the cancel row, fire-and-forget nav) are shared infra — see `system/main-card.md` Technical-only detail.
