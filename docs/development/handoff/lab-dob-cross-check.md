# Hand-off — lab-dob-cross-check

**Backlog row:** `docs/development/backlog.md` → medtrack → "lab-dob-cross-check".
**Design:** `docs/development/plans/2026-08-05-lab-dob-cross-check-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `3a6dc7c8f`
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Harden the shipped lab slot matcher against conflating two DIFFERENT girls whose names
sit within its one-edit-per-token forgiveness band: compare the patient's printed DATE
OF BIRTH when the form prints one (mismatch → its own rejection verdict, worded by
Claude), and — when no date is printed — ask the lab ONE mix-up question per pack when
the printed name also fits another arrived girl of the same lab.

## LOCKED decisions
- Exact full-date equality; a mismatch is `FileVerdict.REJECTED_WRONG_DOB` — its OWN
  value, never folded into `rejected_foreign` (the name DID match) — owner via queue §8.
- The verdict's wording and emoji are CLAUDE's — the fixed strings «⛔ Boshqa tug'ilgan
  sana» / «⛔ Другая дата рождения» are WITHDRAWN; no `_STATUS_LINES` entry; the new
  `BRAIN_WORDED_VERDICTS` set + the statement fork through the conductor.
- Reference DOB is read FRESH from `contacts.date_of_birth` at match time (self-heals
  after a passport fix); NO snapshot copy, NO `libs/lab_link` port change.
- No printed / unparseable date → today's name-only rule (neutral, literature-aligned).
- Second belt IN (owner 2026-08-05): sibling ambiguity against ARRIVED («нажато
  пришла») same-lab sends only; ONE question per pack on the FIRST бланк; the worker
  answers in their OWN WORDS — no button, no confirm («если перепутала — не
  засчитываем»); «no mix-up» → the stashed tail re-runs with `disarm_sibling_belt=True`
  + the snapshot mark `mixup_cleared_names` (reset on carry-forward); «mixed up» → the
  tail is not counted, nothing written.
- Gemini reads EVERY file regardless — only the QUESTION is deduplicated, never the read.
- Execute is GATED on lab-queue №8 (the vision schema must declare
  `patient_date_of_birth`); the `DOB_FIELD` tri-sync guard test enforces it mechanically
  (RED until №8 lands).

## SCOPE of next step
Plan stage: turn the design's §3/§4 into the TDD task list (estimated 13–15 tasks, one
Execute session — estimate given to the owner 2026-08-05). No code in Plan. The plan
must sequence the tri-sync guard first and respect the №8 gate.

## READ-FIRST
1. The design doc (full) — every §4 subsection maps to 1–2 tasks.
2. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §8 (the schema decision +
   sequencing), §9 (anchor rule context), §11 (4) (the wording boundary).
3. `apps/lab/services/slot_matcher.py` + `apps/lab/services/slotting.py` — the two
   authorities being extended; their split is card-locked (dry `cards-lab.md`).
4. `apps/lab/services/lab_intake_service.py` — `record` / `_fork_exception` /
   `_find_reusable_trail` / `_reuse_known_file` / `_post_trail_outcome` /
   `repaint_from_trail` (the seams §4.5/§4.6a wire into).
5. `apps/lab/features/board/templates.py` + `tests/apps/lab/features/board/test_templates.py`
   — the pinned sets the phase extends (do NOT widen `SILENT_VERDICTS`).
6. `ai/surfaces/lab-operator/CLAUDE.md` — the four marker cases the brain delta joins.
7. `libs/flows/observer_proposals.py::FateHookSeams` + `apps/lab/features/dialog/runner.py`
   — where the `mixup_answer` FACTS line will be parsed.

## GOTCHAS
- `REJECTED_FOREIGN` has NO live producer today (since lab-one §4.12 the matcher
  escalates instead of setting `name_match=False`; both `SlottingInput` sites hardcode
  `True`) — its gate/template stay as defense-in-depth. Do not «wire it up», do not
  delete it (design §7).
- `test_the_silent_set_is_exactly_the_two_accepted_verdicts` PINS `SILENT_VERDICTS` —
  the new verdict goes into the SEPARATE `BRAIN_WORDED_VERDICTS`, never into SILENT.
- The silence rule's source drift-lock (`test_the_silence_rule_lives_in_exactly_one_production_file`)
  forbids re-testing verdicts at call sites — the brain-worded branch must live INSIDE
  `_post_trail_outcome`.
- The reuse exclusion belongs at `_find_reusable_trail` (skip brain-worded trail
  entries), not inside `_reuse_known_file` — the copy-the-verdict logic there must never
  see a wrong-dob row (staleness after a passport fix, design §5.3).
- `mixup_cleared_names` is ROUND-scoped bookkeeping → it MUST join
  `carried_forward_snapshot`'s reset list (the snapshot module's standing comment says
  new bookkeeping fields join it; a miss silently carries a cleared twin into the next
  round).
- The once-per-pack check reads the per-topic `pending_files` FSM stash in the intake
  service BEFORE forking the sibling question — the stash is written by
  `_stash_pending_file` already; no new storage.
- The statement marker reason token is `wrong_dob` — a plain literal in the marker
  grammar, NOT a new `EscalationReason` member (the code decided; nothing is pending).
- The eye returns ISO dates by contract; `_parse_form_date` (`[:10]`, ValueError→None)
  is the ONE parser — empty/garbage/absent are a single «no date» case.
- No conductor wired → the wrong-dob fork logs WARNING and moves on (the file is
  recorded); do NOT copy `_fork_exception`'s park-and-error branch there.
- The state 052 бланк often has NO printed birthdate (corpus sample `712508.jpg` —
  handwritten birth year only) — year-only is «no date», by design; private printed
  reports carry the full field (`750285 (1).jpg`).
- ~1% visible false rejections on genuinely-hers dated forms is the ACCEPTED cost
  (measured: Lombardy 1.2% DOB discrepancy, day component 0.81%) — not a bug report.

## NOT DONE / residual (mandatory)
- Branch `worktree-lab-dob-design` (commits `3a6dc7c8f` + this hand-off commit) is NOT
  merged into master — the main checkout was claimed by a parallel live session for the
  whole Design session. Merge fast-forward into master + `git worktree remove` before
  the Plan session starts (Plan reads master).
- No production file, spec, or brain file was edited — by design; Execute applies
  §4.6 / §4.6a / §4.9.
- The `pre-mortem` skill file was not loaded at the Grill step — its design-grill
  framing was applied directly (11 findings, design §5); recorded in the ledger.
- Selfheal observations journaled this session: 0 — honest zero. The one candidate
  (`REJECTED_FOREIGN` producer-less) is a deliberate defense-in-depth belt, recorded in
  design §7, not an instruction-estate defect.

## Self-review (mandatory)
- MISSED, then recovered: the escalation-RESOLUTION loop (question → answer → outcome)
  was traced only after the owner asked «что потом» — it reshaped the belt into the
  answer round (§4.6a). Actionable habit: at Design, trace every question's full loop
  to its outcome BEFORE presenting the overview.
- TWICE: the sample brain message was given untranslated once and had to be re-given
  with a literal RU translation — translate samples unprompted.
- SIMPLER: the owner's words-not-button ruling deleted a whole press-override
  sub-design — presenting the honest dead-end early saved building it.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-lab-dob-cross-check-plan.md`.

## OUT of scope
- Queue №8's schema/prompt work and its prompt-vs-schema guard (only the `DOB_FIELD`
  tri-sync half is this phase's).
- The doctor conveyor; the two-rooms concept (queue §11) and its «second look».
- The identity layer; partial-date credit; DOB rescuing a weak name match.
