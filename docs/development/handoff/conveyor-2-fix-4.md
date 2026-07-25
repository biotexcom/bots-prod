# Hand-off — conveyor-2-fix-4 (doctor delivery & cards)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-4".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.4 fix-4 detail · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design serves all 5 phases).
**Plan:** — not written yet.

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-4 «doctor delivery & cards» — 12 items (design §4.4): F2-11 persist dispatch date per
round + question-card ask date (additive snapshot fields; read, never derive); F2-64 anketa
joins the numbered evidence list (reject-by-anketa possible) + fix the false «round 1
(secondary)» mark; F2-55-доп-2 full delivery format (batches ≤10 renamed files — names =
panel positions, ONE naming source for checklist+files+summaries; summary under the LAST
batch; UZI one album: 5 PDFs + video AS DOCUMENT last, fresh bytes from GCS — mandatory
path; full UZI text as the video caption; anketa album + hard-facts digest; deviations
variant: ⚠️ lines first with value+norm, no double-listing; space separator, no dots);
F2-56 delivery side (no video → not collected → never dispatched); F2-57 name-style sweep
in doctor+lab texts; F2-58 auto-crosscheck (8 corpus-backed checks: per-file at intake —
fix-3 carries those seams; cross-doc at package assembly HERE; output = ⚠️ first lines);
F2-59 doctor side (verdict message never pinned; stored brain-composed texts render on
cards); F2-60 doctor card layout + the redraw-loses-verdict bug (any repaint composes the
FULL caption from state); F2-62 twin cards (board+pinned topic copy) always sync — a lost
copy is RECREATED + error-paged, never skipped (check the lab `_sync_cards` «benign»
branch for the same rule); F2-67 verdict vocabulary: «предварительно подходит» member
(exists ONLY on incomplete panels) + F2-68 case-2 standards: topic-title glyph grammar
(🔵/🟢/🟢🤒/🟢🧪/🟢🤒🧪/🤒/🧪/🤒🧪/🔴), in-topic message order, verdict not pinned; F2-08
plan hints grouped by TYPE, doctor labels dropped (attribution lives in the brain).
Case-bank duties: delivery summary voice (groups, never comma walls — entry exists);
verdict vocabulary pin («предварительно подходит») so the FACTS drift-lock guards it.

## LOCKED decisions (inherited — never re-litigate)
- 5 phases · ONE design; belt escalation contract; brains change ONLY at the Conveyor-5
  polygon (the case bank `docs/development/conveyor-5-brain-case-bank.md` is the carrier).
  Riders R1–R3 (Plan on Fable carries ALL tests+texts verbatim · contradiction sweep before
  touching any brain/rule · live belt map).
- Reconciliation (§4.6) rows that bind fix-4: F2-67 vs F2-68 — F2-68 главнее (doctor's
  answer → accordion, not a DM message; «предварительно подходит» only on incomplete
  panels); each doctor owns HIS treatment (`_both_doctors_flight` rare chain retires at
  fix-5, not here).
- fix-2 mechanism in force (F2-53): ONE blue «Подтвердить»; strip-not-delete; lift/restore
  touches ONLY `KEYBOARD_KINDS` rows. Do not re-open.
- fix-3 shipped mechanisms fix-4 builds on: `libs/telegram/board_card.py` is the SHARED
  card-layout core (F2-60's doctor half wires it HERE — the lab half + `bold_card_header`/
  `compose_card_body` landed fix-3); lab topics are lazy-only (3 triggers via
  `board_service.open_topic`); lab board posts are backgrounded with a */2-min watchman
  (`lab_send_watchman.py`, APP-scoped — the DoctorDispatchProvider precedent).
- `donor_answer`/`LAB_OPERATOR` are engine-added but BRAIN-named only at the polygon.

## SCOPE of next step (Plan)
Invoke `dev-plan`. Read the design §4.0 + §4.4 + §4.6 + §4.7 IN FULL, then plan the 12
items as TDD tasks. Rider R1: the plan carries ALL tests + user-facing texts verbatim.
Doctor-side files center on `apps/doctor/` (board render, delivery, dispatch) +
`apps/potential/services/doctor_dispatch.py` + `libs/doctor_link` — study reuse via the
`dry` skill BEFORE authoring (the fix-3 lab precedents are the templates: watchman,
card-layout core, lazy topics).

## READ-FIRST
1. `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.4 (the 12 items) + §4.0
   (repo-wide standards every phase enforces) + §4.6 (reconciliation rows binding fix-4).
2. `docs/system/apps/doctor/` specs + `docs/system/apps/lab/general-board.md` (the fix-3
   shipped state fix-4 mirrors: card layout core, twin-card sync rule, watchman pattern).
3. `.claude/skills/dry/cards-libs-telegram.md` — `board_card` card ("doctor wires it
   fix-4"); `cards-lab.md` for the lab-side precedents.

## GOTCHAS (inherited from fix-3 close, 2026-07-25)
- `libs/telegram/board_card.py::bold_card_header`'s docstring documents the doctor
  dispatch-date wiring as fix-4 work — today ONLY lab calls the layout core.
- The doctor's OWN eager-topic mechanism is real and unretired — its retirement is scoped
  to THIS phase per `cards-libs-telegram.md`; do not confuse with lab's F2-32 (done).
- `LabCancelReason` Literal now types the potential→lab cancel seam (`libs/lab_link`) —
  the doctor seam (`libs/doctor_link`) has no such closed set yet; F2-58/F2-59 work
  touching it should follow the same H4 pattern.
- Lab watchman scope lesson (fix-3 Post-work, reviewer-found): a service holding
  page-once/dedup state MUST be APP-scoped or the state dies with the request container —
  `scheduled_jobs` opens a fresh request context per tick. Check any new doctor-side
  sweep/watchman for the same trap; the container test
  (`test_lab_send_watchman_page_state_survives_across_sweeps`) is the template.

## NOT DONE / residual (inherited into this phase's scope or parked)
- F2-21 residue (fix-2): the ✅ confirm path builds `BrainTurnDeps` without `group_sender`
  for the DOCTOR (five-dep cap) — slot: THIS phase. Doctor fallback string RENDER — THIS
  phase by design.
- `post_group_confirm`'s multi-message album post has NO partial-failure idempotency
  (fix-2 Post-work test-analyzer finding, deferred): album posted + carrier send fails →
  conductor retry re-posts the same album (visual dup, no data loss). Slot: THIS phase
  (owns delivery formats); `architecture.md`'s idempotent-posting pattern is the template.
- `LabRepository.mark_came`/`mark_no_show` UPDATE status unconditionally (no
  `WHERE status='announced'` guard) — a stale press on an undeleted card can flip a
  CANCELLED row back to ARRIVED (fix-3 Post-work reviewer finding; the stale-card window
  itself was closed by the best-effort tombstone strip, so reachability is now edge-of-edge).
  Lifecycle-guard hardening slot: fix-4 or fix-5, planner's call.
- The 18 pre-existing repo-wide ruff errors (`tests/test_hook_wiring_drift.py`) + the
  ~38-file `ruff format` drift outside conveyor-2 scope remain untouched (pre-existing debt).
- 5 stale dry cards predate fix-2 (topic_turns, delivered_refs, claim_guard, vision.prompt,
  bare_capture) — report-only earlier-phases' debt (fix-3's own 3 were restamped `2bedf626`).
- fix-3 Post-work journaled 0 selfheal observations — every estate defect found (stale
  specs, stale cards, missing registry rows) was fixed in-stage per Post-work's own mandate.

## Self-review (seed — carried from the fix-3 Post-work session)
- The fix-3 Post-work reviewer fan-out found 2 critical bugs (watchman DI scope, unguarded
  lazy topic-open) that five sequential quality gates had NOT caught — the fan-out step
  earns its cost; do not skip it at this phase's Post-work either.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md`
(the design already exists — ONE design, 5 phases; fix-4 goes straight to Plan).

## OUT of scope
- Phases fix-5 (backlog row); any `ai/**` brain edit (polygon-only); the Sonnet→Opus
  builder switch (F2-17, Conveyor-5); DM surfaces (F2-37 is fix-5); manager-card work
  (fix-5); the pre-existing repo-wide ruff/format debt.
