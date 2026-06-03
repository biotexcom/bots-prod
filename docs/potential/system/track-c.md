# System — Track C (Другое)

Technical twin of `potential-track-c`. Source of truth: `potential/` code.
Cross-links: `system/events-catalog.md`, `system/main-card.md` (exclusivity colours).

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| 🔖 dispatch | `handlers/track_c/dispatcher.py` |
| Entry text + reschedule + complete + cancel | `handlers/track_c/other_text_flow.py`, `other_reschedule_picker.py`, `other_complete.py`, `other_cancel_flow.py` |
| Sub-card buttons + states | `handlers/track_c/sub_card_buttons.py`, `states.py` |
| Renderers | `render/sub_other.py`, `track_c_line.py`, `track_c_list_line.py` |
| Fold | `services/track_state/other.py::compute_track_c` |
| Service | `services/other_service.py` |
| Templates | `templates/track_c.py` |
| Model | `models/track_state.py::OtherTrackState` |

## State + events

`OtherTrackState.kind` = `TrackStateKind`: EMPTY → OTHER_ACTIVE → CLOSED_SUCCESS | CLOSED_NEGATIVE. `compute_track_c`:
- `ACTION_SCHEDULED(kind=other, end_date, full_*)` → OTHER_ACTIVE (description carried as `description_ru/uz`).
- `ACTION_EXTENDED(previous_event_id, new_end_date, full_*)` → reschedule on the chain (`extension_count+1`).
- `ACTION_COMPLETED(reason_code=done, completion_date)` → CLOSED_SUCCESS.
- `ACTION_CANCELLED(reason_code=other_cancelled, cancel_date, full_*)` → CLOSED_NEGATIVE.
- Reopen-after-close: a new `ACTION_SCHEDULED(kind=other)` after a closed state opens a fresh cycle (last-event-wins). `overdue_days` filled post-fold.

Track C always carries an accordion (its description). On the card it renders FIRST (before A/B/D) — see `render/track_line.py::build_all_track_lines`.

## Exclusivity (where it is enforced)

Track C is exclusive — this is a **render/colour + popup** rule, not a fold rule (the fold itself is independent). On the main card (`render/main_card.py`):
- `compute_card_mode` returns `OTHER_ACTIVE` when `track_c.kind == OTHER_ACTIVE` (cross-link `system/card-modes.md`).
- Every other action button is danger when Track C is active (`_action_btn_style` / `compute_track_b_btn_style` check `track_c.kind == OTHER_ACTIVE` first).
- The Другое button itself is danger when `count_active_actions > 0` (`_compute_other_style`), green when OTHER_ACTIVE. An already-active coke course does not count toward the block in the manager rule — confirm against the button-style predicates when editing.

## Flow shapes

Entry = compound text→calendar (LLM-tidied reason, then end date). `[🟢 Готово]` = calendar only. `[📅 Перенести]` / `[❌ Отменить]` = compound text→calendar. Sub-card `[◀ Назад]` → main card (Track C has no submenu).

**Bug 3 — prompts.** Every text/calendar step's prompt comes from `templates/action_prompts.py::ActionPrompts` (terse bold) wired via `static_prompt(...)` into the configs / `show_stage2_calendar(title_text=...)`. The entry flow (`other_text_flow`) renders its stage-1 prompt inline in `enter_other_flow`; `[🟢 Готово]` (`other_complete`) renders its calendar title inline.
