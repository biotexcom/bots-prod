# System — pipeline overview (entry, re-entry, event fold)

Cross-cutting technical reference for how a contact enters, moves through, and
re-enters the Потенциальные pipeline. Source of truth: `potential/` + `call_bot/`
code. Cross-links: `system/events-catalog.md`, `system/db-schema.md`,
`system/list.md`, `system/card-modes.md`, `system/terminal.md`.

## The wired entry points (design known-drift item — confirmed)

A contact enters the pipeline through `PipelineEntryService.record_on_conn`
(`call_bot/services/pipeline_entry.py`), which writes the `added_to_pipeline`
event AND the `contacts.pipeline_added_at` marker **in the caller's
transaction** — so a `hot`/`warm` status without the denormalized marker can
never happen again (the bug that motivated the service). There are **two** wired
callers, tagged by `source`:

| Entry | Caller | `source` | Disposition values |
|---|---|---|---|
| Call-flow disposition (🟢 Хочет в программу / 💬 Думает) | `call_bot/.../disposition.py` → `disposition_service.py::_apply_pipeline_disposition` | `disposition` | `wants_program` (hot) / `thinking` (warm) |
| Mini-App add-contact (➕) | webapp create-contact path | `webapp` | `manually_added` (hot) |

So the manager spec's "3 ways" (🟢 / 💬 / ➕) map to **2 code entry points** — the disposition path covers both 🟢 and 💬. `_apply_pipeline_disposition` runs status + pipeline event + marker in ONE transaction with `reset_streak=True`, `increment_streak=False`.

## `pipeline_added_at`

`timestamptz NULL` on `contacts`, set in the same transaction as the
`added_to_pipeline` event. It is the list sort key for the 🆕 and 💤 groups
(newest first) and lets the list query avoid a JOIN. Partial index
`(assigned_to, pipeline_added_at DESC) WHERE status IN ('hot','warm')`. See
`system/db-schema.md`.

## Visibility predicate

A contact appears in a trainee's list when all three hold: assigned to her, an
active status (`hot`/`warm`, not `in_program`/`archived`), and `pipeline_added_at`
set. Enforced by the list reader's SQL + `matches_filter` excluding `IN_PROGRAM`
(`system/list.md`).

## Fresh cycle / re-entry

`compute_is_fresh_cycle` (`services/track_state/fresh_cycle.py`): a contact is
"fresh" (🆕) when the most recent `added_to_pipeline` is followed by NO track
action — only lifecycle events (`ADDED_TO_PIPELINE`, `CONTACT_RETURNED_TO_QUEUE`,
`CONTACT_ARCHIVED`, `CONTACT_JOINED_PROGRAM`, `CONTACT_NOT_JOINED_PROGRAM`,
`CONTACT_REJECTED`) keep it fresh; any other event clears it. So a woman returned
to the queue and re-added (a new `added_to_pipeline`) comes back as 🆕 with her
full history preserved.

## Event fold overview

Every card / list row is rebuilt from the append-only `candidate_events` log
(`fold_card_states`, `services/track_state/fold.py`): `compute_period`,
`compute_coke`, the four per-stage Track B folds (`compute_analyses`,
`compute_doctor_1st`, `compute_doctor_2nd`, `compute_treatment`), `compute_track_c`,
`compute_track_d`, `compute_finality`, then `compute_card_mode`. The same four boxes
feed both the card and the list. Events
are read ascending by `(created_at, id)`
— out-of-order input would corrupt the fold. The single source for every event
type + payload is `system/events-catalog.md`.

## Known-drift: the streak-based auto-archive is effectively a no-op

The обзвон "5 missed calls → archived" intent is NOT realised as a lasting
pipeline exit. The Потенциальные dispositions (`wants_program` / `thinking`) are
`ANSWER_DISPOSITIONS` → they `reset_streak=True` and never reach the
`apply_disposition` RPC's archive branch (`disposition_service.py` comment). On
the обзвон side the long-pause recall branch (the old "archived ~2 months") was
dropped in an earlier migration, so a contact the system "archived" via streak
re-enters the calling queue again after the short cooldown rather than staying
out for two months. This behaviour lives in the обзвон `apply_disposition` /
`assign_batch` SQL RPCs (outside the Потенциальные code) and is documented here
as **observed/known, not the intended design** — it is an unfixed обзвон bug, not
a Потенциальные feature. Do not document the "archived 2 months" intent as real.

## Notes

- `libs/repositories/batch_cleanup.py` is the maintenance sweep over pipeline rows; it does not change the entry semantics above. (Promoted out of `potential/services/` when call_bot became its second consumer — PLACE rule 2.)
- Transfer (`system/transfer.md`) changes ownership only — it is not an entry or exit.
