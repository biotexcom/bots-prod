# Design — Potential list resilience + idle-line tie-break (2 bugs)

**Date:** 2026-06-05
**Project:** potential
**Status:** scoped (design only — no code yet)
**Origin:** surfaced by the 6-agent PR review during the post-work of the
«list = card / unify track B» phase (see
[[project_potential_list_unify_track_b_executed]]). Two findings were deferred
out of that phase because they are pre-existing / latent, not regressions, and
fixing them pre-deploy was riskier than the findings. This doc scopes both for
their own bugfix phase.

Both bugs live in the **Потенциальные** list/idle rendering. **Обзвон is not
touched.**

---

## Bug №1 — one corrupt-date contact bricks the WHOLE list

### Symptom (manager-facing)
When a trainee opens the Потенциальные **list**, ONE contact whose stored
stage-date is malformed makes the **entire list fail to render** — the trainee
sees nothing (error / empty), not just a missing row. Out of 200 contacts, a
single poisoned one hides all the others. The same shared computation also backs
the **filter counts** and the **card**, so the same poisoned contact can also
break the counters and (if it were reachable) its own card.

### Root cause (system)
The list is built by folding every contact's events in one all-or-nothing
comprehension:
- `potential/services/list_service.py` (`fetch_page`) loops over ALL contact
  rows and calls `_build_candidate_row` → `fold_card_states`
  (`potential/services/track_state/fold.py`).
- `fold_card_states` runs the per-stage folds
  (`compute_analyses` / `compute_treatment` / `compute_doctor_1st` /
  `compute_doctor_2nd` / `compute_period` / `compute_coke` / `compute_track_c` /
  `compute_track_d`).
- Those folds read dates directly from the event payload, two unsafe ways:
  - `parse_iso_date(str(p["appointment_date"]))` etc.
    (`potential/services/track_state/analysis.py::parse_iso_date` →
    `date.fromisoformat(raw.split("T",1)[0])`) raises **`ValueError`** on a
    malformed/empty date string.
  - direct `p["end_date"]` / `p["appointment_date"]` / `p["scheduled_date"]`
    subscription raises **`KeyError`** when a required key is absent.
- Neither is caught at the per-contact boundary, so the exception escapes the
  list comprehension and the **whole `fetch_page` fails**.

The same `fold_card_states` is shared by `filter_counts_service.py` and
`card_service.py` (good DRY), which is exactly why the blast radius is wide and
easy to forget.

### Evidence — currently NOT firing (verified 2026-06-05)
Checked both databases for malformed / missing stage dates across all
date-bearing payload keys (`appointment_date`, `new_appointment_date`,
`submitted_at`, `end_date`, `new_end_date`, `scheduled_date`, `start_date`,
`expected_date`, `period_date`, `cancel_date`, `stop_date`, `dif_date`,
`flight_date`):

| DB | candidate_events | malformed dates | missing required key |
|---|---|---|---|
| **prod** (`bots-prod-postgres-1`, db `bots`) | 459 | **0** | **0** |
| **dev** (`bots_dev`) | 942 | **0** | **0** |

So the docstring claim in `analysis.py` ("corrupt payloads are still in
production DB") is **stale / no longer true**. The bug is **latent** — it does
NOT trigger today. This is a defensive ("seatbelt") fix, not an active-fire fix.
**Priority: LOW.** Justification to do it anyway: the failure mode is the worst
possible (a trainee's entire list goes dark), the trigger is plausible in the
future (any new date-writing handler bug, a manual data edit, a migration), and
the fix is tiny and in ONE place.

### Approaches considered
- **(A) Per-contact guard at the build boundary (CHOSEN).** Wrap the single
  `_build_candidate_row` call per contact in a narrow `except (ValueError,
  KeyError)`; on failure, **skip that one row** and `logger.exception(
  "candidate_fold_failed", contact_id=...)` at ERROR (so it reaches the Telegram
  error topic for repair). One bad contact can no longer hide the other 199.
  Mirror the same guard in `filter_counts_service` so list and counts stay
  consistent (a skipped contact is absent from both).
- **(B) Make `parse_iso_date` tolerant (return None / sentinel).** Rejected —
  it would make a contact render **silently with a wrong/empty date** instead of
  being surfaced for repair. Hides corruption; violates "no silent failure".
- **(C) Show a degraded ⚠️ placeholder row instead of skipping.** Rejected for
  now — the card for that contact would also fail to fold, so a visible-but-
  unopenable row is more confusing than helpful. Skipping + a loud ERROR log
  (which carries `contact_id` for targeted data repair) is cleaner. Revisit only
  if real corruption appears and managers need to see the orphan.

### Chosen behaviour
- **List:** a contact whose fold raises `ValueError`/`KeyError` is **skipped**
  (absent from the list), everyone else renders normally.
- **Counts:** same contact skipped from the filter counts (list ↔ counts stay
  consistent).
- **Card:** out of scope — if the contact is skipped from the list it is
  unreachable; no card-level guard added in this phase (defense-in-depth on the
  card can be a later follow-up if real corruption ever appears).
- **Log:** `logger.exception("candidate_fold_failed", contact_id=<id>)` at ERROR
  → forwarded to the Telegram error topic so the owner/dev repairs the specific
  contact's data. Narrow `except (ValueError, KeyError)` only — never
  `except Exception` (would hide real bugs).
- **Data:** NOT changed. Both DBs are already clean; no migration / cleanup
  needed. If corruption ever appears, the ERROR log names the contact for a
  targeted manual fix.

### File map (Bug №1)
- `potential/services/list_service.py` — wrap per-contact build in a small
  `_safe_build` helper (narrow except + ERROR log + skip).
- `potential/services/filter_counts_service.py` — same per-contact guard so
  counts match the list.
- `potential/services/track_state/analysis.py` — fix the stale docstring claim
  ("corrupt payloads are still in production DB" → reflect that data is clean
  and this is a defensive guard); optionally have `parse_iso_date` raise a
  domain `InvalidPayloadDateError` carrying context — DECIDE IN PLAN
  (default: keep `ValueError`, catch at the boundary; do not over-engineer).
- Tests: a contact with a malformed date and one with a missing key → assert the
  list still renders the other contacts + the bad one is skipped + an ERROR is
  logged with the right `contact_id`. Same for counts.

---

## Bug №2 — 💤 idle line can show the wrong stage on a same-day tie

### Symptom (manager-facing)
On a contact whose stages are all finished (the **💤 idle line** in the list),
the line shows the **most recently closed** stage as `💤 <status> <icon> <date>`.
If **two stages closed on the very same calendar day**, the line may show the
**wrong stage's icon** (and its expandable note). The **date is always correct**
(both tied stages share that date); only the **icon/note** can be the wrong
stage's. Cosmetic, rare (needs two same-day closures), pre-existing.

### Root cause (system)
`potential/features/potential_pipeline/render/idle_line.py::build_idle_line`
collects one closed candidate per stage box and picks the winner:
`candidates.sort(key=lambda c: (c.close_date, c.event_id), reverse=True)`.

The tie-break `event_id` is drawn **inconsistently**:
- coke / period / track_c (other) / track_d (dif, flight) feed the **closing**
  event id (`closed_event_id` / the inject/skip/not_flown event id).
- the 4 Track-B stages (analyses / treatment / doctor_1st / doctor_2nd) feed the
  **opening** event id (`appointment_event_id` / `scheduled_event_id`), because
  those state types only store the opening id — see below.

Comparing one stage's *closing* id against another's *opening* id on a same-date
tie is apples-to-oranges, so "last closed wins" is not honored — the winner is
effectively arbitrary in that rare case.

### Why it's not a one-liner
The Track-B state types currently store **only the opening event id**, no
closing id:
- `potential/models/analyses_state.py` — `appointment_event_id: int | None`
- `potential/models/treatment_state.py` — `scheduled_event_id: int | None`
- `potential/models/doctor_1st_state.py` — `scheduled_event_id: int | None`
- `potential/models/doctor_2nd_state.py` — `scheduled_event_id: int | None`

(coke/period/other/dif already carry a non-null `closed_event_id: int = 0` or an
equivalent close-time id.)

So an honest "use the closing id everywhere" fix requires **adding a closing id
to the 4 Track-B states and setting it in the 4 folds at the close transition**.

### Approaches considered
- **(A) Add `closed_event_id` to the 4 Track-B states; set it in the 4 folds at
  close; sort the idle line by it uniformly (CHOSEN).** Makes the tie-break an
  honest "last actually-closed wins" for every stage and removes the
  opening-vs-closing inconsistency. Also drops the `or 0` coalescing at the idle
  call sites (the field becomes a consistent non-null `int = 0`). Aligns with the
  type-design review's recommendation (one consistently-named non-null close id
  across the family).
- **(B) On a same-date tie, break by a fixed stage-priority order instead of an
  id.** Rejected — changes the semantics from "most recent" to "most important",
  a different product decision, and still needs a defined order.
- **(C) Leave as-is, document only.** Acceptable given it's rare cosmetic; listed
  so the trade-off is explicit. Chosen NOT to leave it because the owner asked to
  fix it and (A) also tidies the inconsistent sentinel the type review flagged.

### Chosen behaviour
- The 💤 idle line always shows the stage that **actually closed last**; on a
  same-day tie the winner is decided by the **closing** event id of every stage
  (uniform), not a mix of opening/closing ids.
- No visible change in the common case (single most-recent close). Only the rare
  same-day-double-close case changes — and only to show the correct stage.

### File map (Bug №2)
- `potential/models/{analyses_state,treatment_state,doctor_1st_state,doctor_2nd_state}.py`
  — add `closed_event_id: int = 0`.
- `potential/services/track_state/{compute_analyses,compute_treatment,compute_doctor_1st,compute_doctor_2nd}.py`
  — set `closed_event_id=ev.id` on each stage's close transition (CLOSED_SUCCESS
  / CLOSED_NEGATIVE).
- `potential/features/potential_pipeline/render/idle_line.py` — feed
  `<stage>.closed_event_id` (not the opening id) into `_IdleCandidate.event_id`
  for the 4 Track-B stages; drop the now-unnecessary `or 0`.
- Tests: two stages closed on the SAME date with known event ids → assert the
  one with the higher CLOSING id wins the 💤 line (icon + note). Add cases for
  each Track-B stage. (This is the exact scenario the current code gets wrong.)

---

## Manager-facing spec draft (for the FINAL spec-sync task)
The shipped behaviour belongs in the existing Потенциальные **list** spec, not a
new feature file (one feature = one file; this is list behaviour). Updates to
make at Execute's final task:
- `docs/potential/list.md` (manager) — add, in plain prose: (1) if a contact's
  data is damaged it is temporarily hidden from the list and the system flags it
  for the owner to fix (no crash, the rest of the list works); (2) the 💤
  "finished" line always shows the most recently completed step. NO code /
  field / DB names. RU/UZ table only if any NEW on-screen string is added (this
  phase adds none — skip/hide and tie-break are invisible mechanics, so likely
  no new strings; confirm at finalize).
- `docs/potential/system/list.md` (system) — record both mechanics technically:
  the per-contact fold guard (skip + ERROR log + `contact_id`) and the uniform
  `closed_event_id` idle tie-break, with the file map above and the invariants
  (list ↔ counts consistency; idle winner = last-closed by closing id).

No new manager-facing strings are expected → the assistant Skill regeneration
(`setup_qa_assistant.sh`) needs only the refreshed prose. Confirm at finalize.

## Testing strategy
- Bug №1: unit + integration on `list_service` / `filter_counts_service` — bad
  contact (malformed date; missing key) is skipped, others render, ERROR logged
  with `contact_id`. Narrow-except assertion (a real bug like `TypeError` must
  still propagate — guard must NOT swallow it).
- Bug №2: unit on `build_idle_line` + the 4 folds — same-day double close, higher
  closing id wins; per-stage. Mutation-check the new tie-break (flip the sort id
  source → test must fail).
- Full gate `pytest tests/call_bot tests/libs tests/potential` green before
  deploy.

## Pre-mortem / risks
- Bug №1 guard must be **narrow** (`ValueError`, `KeyError` only). A broad
  `except Exception` would hide genuine logic bugs in the folds — explicitly
  forbidden.
- Bug №1: skipping a contact makes it invisible. Mitigated by the ERROR log
  naming `contact_id` so it is repaired, not silently lost forever. Acceptable
  because data is currently clean (zero occurrences) — this is a guard, not a
  routine path.
- Bug №2: adding `closed_event_id` touches 4 models + 4 folds — many tests
  construct these states; expect mechanical test updates (default `int = 0` keeps
  existing constructions valid). Watch the doctor_2nd close transition (its close
  is the donor verdict whose `previous_event_id` must match the doctor_2nd
  SCHEDULE id — see the prior phase's gotcha) — set `closed_event_id` to the
  verdict event id, not the schedule id.
- Both are LOW priority (latent / rare-cosmetic). If schedule pressure appears,
  Bug №1 (catastrophic failure mode) outranks Bug №2 (rare cosmetic).

## Decisions still open (resolve in Plan)
- Bug №1: keep `ValueError` + boundary catch, or introduce
  `InvalidPayloadDateError` with context? Default: keep simple, catch at
  boundary.
- Confirm zero new on-screen strings (so no RU/UZ table churn).
