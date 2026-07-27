# System — card modes

Technical reference for the four main-card modes. Source of truth:
`potential/services/track_state/card_mode.py::compute_card_mode` +
`finality.py::compute_finality`. Cross-links: `system/main-card.md` (keyboard per
mode), `system/events-catalog.md`.

## `compute_card_mode(events, tracks, final, *, block) → CardMode`

Called once per render. `tracks = (period, coke, track_c)`, `final =
compute_finality(events)`. `block` is the `ProgramAgeBlock` from
`compute_program_age_block` (fix-3 §4.5B) — the CARD service supplies it; the
LIST path leaves it `None` so AGE_STOP is card-only. First match wins:

| # | Condition | Mode |
|---|---|---|
| 1 | `final is not None and final.status == JOINED` | `IN_PROGRAM` |
| 2 | any `CONTACT_REJECTED` event present | `REJECTED` |
| 3 | `block is not None and block.full_stop` (PASSPORT age > 40) | `AGE_STOP` |
| 4 | `track_c.kind == OTHER_ACTIVE` | `OTHER_ACTIVE` |
| 5 | otherwise | `NORMAL` |

**Two-tier age (fix-3 §4.5B):** only a PASSPORT age > 40 (`full_stop`) fires
`AGE_STOP`. An ANKETA-only age > 40 (`soft_age_warning`, no passport DOB) stays
`NORMAL` and the main card renders a ⚠️ warning line
(`MainCardTemplates.line_anketa_age_unconfirmed`) — 🧪 stays open so a passport
can still confirm/deny the age. Tool gates keep the CURRENT severity (D2 — the
softening is render-only).

`CardMode` (`models/enums.py`): `NORMAL`, `OTHER_ACTIVE`, `REJECTED`,
`AGE_STOP`, `IN_PROGRAM`. There is no `NOT_JOINED` mode — after "did not fly" the
card stays `NORMAL` for a new cycle.

## What each mode changes

- **NORMAL** — full 10-button keyboard, standard three-colour rules (`system/main-card.md`).
- **OTHER_ACTIVE** — Track C exclusivity: every other action button red, Другое green (the colour rules read `track_c.kind == OTHER_ACTIVE` directly, so this is consistent with the mode).
- **REJECTED** — 1st-doctor rejection: all action buttons red, `[↩️ В обзвон]` blocked, `[🗑 В архив]` blue (see `system/terminal.md` / `system/track-b.md`).
- **AGE_STOP** (fix-3 §4.5C · fix-4 §4.6 · fix-5 F2-65) — passport age > 40: every dispatch-shaped button red (a click pops the explanation); the return/archive pair is `↩️ Return to calling` **danger** ALWAYS + `🗑 Archive` **primary** ALWAYS (Archive is the one intended exit — the keyboard builds its OWN pair, it does NOT call `_archive_callback_buttons`). Edit + back stay normal. **Guard == paint via the ONE frozenset `callbacks.py::AGE_STOP_BLOCKED_ACTIONS`:** `_blocking_popup` (the `_TRACK_ACTIONS` arms) AND the `↩️ В обзвон` (`RETURN_TO_QUEUE`) arm each pop from it (`RETURN_TO_QUEUE` is NOT a `_TRACK_ACTIONS` member, so `handlers/card.py` gives it its own AGE_STOP check FIRST — fix-4 closed the live gap where it opened the return flow); the keyboard danger paint (`render/main_card.py::_build_stop_grid`) derives from the SAME set, and `render/test_age_stop.py::test_age_stop_keyboard_paint_matches_guard_set` asserts danger == set ∩ present (only `PERIOD`/`ANALYSES` are guarded-but-button-less, for a cached pre-AGE_STOP keyboard). fix-5 T2 replaced the older `popup_age_stop(age)` on EVERY age door with the owner-authored `MainCardTemplates.popup_door_age_surrogate()` — RU «⚠️ Девушка старше 40, не может быть сурмамой» / UZ «⚠️ Qiz 40 yoshdan katta, surmama bo'la olmaydi»; `popup_age_stop` is deleted with its last caller.

## The door machine (fix-5 F2-65 T2)

A closed door NEVER removes a button. The card keeps its whole grid; every
action of the door's blocked set is painted red and its press only pops a toast
saying WHY. Both doors render through the ONE shared grid builder
`render/main_card.py::_build_stop_grid(card, edit_btn=…, back_btn=…, blocked=…)`,
so a new door supplies its blocked set and inherits identical paint.

| Door | Blocked set | Popup |
|---|---|---|
| Age | `callbacks.py::AGE_STOP_BLOCKED_ACTIONS` | `popup_door_age_surrogate()` |
| Full stop | `callbacks.py::STOP_BLOCKED_ACTIONS` | `handlers/card.py::_full_stop_popup` — routed by CAUSE, not by button |

The two sets have identical membership today but are deliberately SEPARATE: the
doors close for different reasons and must be free to diverge without silently
moving each other.

`_full_stop_popup` routes by `handlers/card.py::_stop_cause(gates)`:
a pre-entry stop keeps its shipped «до анализов» wording (`popup_for_cause`); a
real doctor reject quotes the doctor's OWN motivation
(`MainCardTemplates.popup_door_doctor_refused(reason)`, clipped to the 200-char
callback-answer transport limit — a card-level read of the folded verdict, never
a new event walk); a reject with no words recorded falls back to
`popup_door_full_stop()` — RU «⚠️ Работа с девушкой завершена — действие
недоступно» / UZ «⚠️ Qiz bilan ish yakunlangan — amal mavjud emas».

Because the card keeps every button, a press on a closed action is now the
NORMAL path rather than a stale-keyboard edge — each one logs `card_door_blocked`
(action + cause) at INFO, with `manager_id`/`contact_id` riding the contextvars.

Every door toast is a self-dismissing `callback.answer` toast, never a modal
alert (`middleware.md` §5, owner decision 2026-07-05).

## The age pin (fix-5 F2-65 §7 T3)

Her age is PINNED at process entry, not recomputed from today's clock: a girl who
passes the gate at 39 and turns 41 mid-cycle keeps her open process.
`services/track_state/age_pin.py::compute_age_pin(events, dob=…)` anchors on the
latest `SENT_TO_LAB` of the ACTIVE cycle and derives the age at THAT business
date (Tashkent, `timezone.md`). Because the pin derives from `dob`, the passport
belt needs no special case: no passport → no `dob` → no pin.
- **IN_PROGRAM** — she joined/flew: keyboard collapses to `[✏️ Изменить]` + `[◀ К списку]` + `[🔄 Передать]`; the list filter excludes her (`matches_filter` returns False for `IN_PROGRAM`, `system/list.md`).

## Finality (`compute_finality`)

Reverse-scans events for the most recent finalization; `_FINALIZATION_MAP`:
`CONTACT_JOINED_PROGRAM → JOINED`, `CONTACT_ARCHIVED → ARCHIVED`,
`CONTACT_RETURNED_TO_QUEUE → RETURNED_TO_QUEUE`, `CONTACT_REJECTED → REJECTED`,
`FLOWN → JOINED`. So BOTH `FLOWN` and `CONTACT_JOINED_PROGRAM` drive `IN_PROGRAM`.
`FinalState` also carries `reason_ru/uz` + `full_ru/uz` for the mode banner.

## Note on the streak-archive drift

The обзвон "5 misses → archived 2 months" intent is NOT a card-mode input here —
the Потенциальные dispositions reset the streak and never archive via that path,
and the recall is an обзвон-RPC concern. See `system/pipeline-overview.md` for the
full known-drift note; document the observed recall behaviour, not the intended
two-month archive.
