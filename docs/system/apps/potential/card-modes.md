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
- **AGE_STOP** (fix-3 §4.5C · fix-4 §4.6) — passport age > 40: every dispatch-shaped button red (a click pops the 🔴 explanation, `MainCardTemplates.popup_age_stop`); the return/archive pair is `↩️ Return to calling` **danger** ALWAYS + `🗑 Archive` **primary** ALWAYS (Archive is the one intended exit — the keyboard builds its OWN pair, it does NOT call `_archive_callback_buttons`). Edit + back stay normal. **Guard == paint via the ONE frozenset `callbacks.py::AGE_STOP_BLOCKED_ACTIONS`:** `_blocking_popup` (the `_TRACK_ACTIONS` arms) AND the `↩️ В обзвон` (`RETURN_TO_QUEUE`) arm each pop `popup_age_stop` from it (`RETURN_TO_QUEUE` is NOT a `_TRACK_ACTIONS` member, so `handlers/card.py` gives it its own AGE_STOP check FIRST — fix-4 closed the live gap where it opened the return flow); the keyboard danger paint (`render/main_card.py::_stop_style`) derives from the SAME set, and `render/test_age_stop.py::test_age_stop_keyboard_paint_matches_guard_set` asserts danger == set ∩ present (only `PERIOD`/`ANALYSES` are guarded-but-button-less, for a cached pre-AGE_STOP keyboard). The popup text is a single sentence — RU «🔴 По паспорту ей N — программы доступны до 40.» / UZ «🔴 Pasport bo'yicha u N yoshda — dasturlar 40 yoshgacha.» (fix-4 §4.10; the ✏️/архив hint dropped).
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
