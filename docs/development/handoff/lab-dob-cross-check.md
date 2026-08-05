# Hand-off — lab-dob-cross-check

**Backlog row:** `docs/development/backlog.md` → medtrack → "lab-dob-cross-check".
**Design:** `docs/development/plans/2026-08-05-lab-dob-cross-check-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-05-lab-dob-cross-check-plan.md` (READ SECOND — 15 TDD tasks; it is the executor's whole briefing).

## Checklist
- [x] Design · commit `3a6dc7c8f`
- [x] Plan · commit `c6dbfef2b`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Harden the shipped lab slot matcher against conflating two DIFFERENT girls whose names sit
within its one-edit-per-token forgiveness band: compare the patient's printed DATE OF BIRTH
when the form prints one (mismatch → its own verdict, worded by Claude), and — when no date is
printed — ask the lab ONE mix-up question per pack when the printed name also fits another
ARRIVED girl of the same lab.

## LOCKED decisions
- Exact full-date equality; a mismatch is `FileVerdict.REJECTED_WRONG_DOB` — its OWN value,
  never folded into `rejected_foreign` (the name DID match) — owner via queue §8.
- The verdict's wording and emoji are CLAUDE's — the fixed RU/UZ rejection strings are
  WITHDRAWN; no `_STATUS_LINES` entry; the new `BRAIN_WORDED_VERDICTS` set + the statement fork
  through the conductor.
- Reference DOB is read FRESH from `contacts.date_of_birth` at match time (self-heals after a
  passport fix); NO snapshot copy, NO `libs/lab_link` port change.
- No printed / unparseable date → today's name-only rule (neutral, literature-aligned).
- Second belt IN (owner 2026-08-05): sibling ambiguity against ARRIVED («нажато пришла»)
  same-lab sends only; ONE question per pack on the FIRST form; the worker answers in their
  OWN WORDS — no button, no confirm; «no mix-up» → the stashed tail re-runs with
  `disarm_sibling_belt=True` + the snapshot mark `mixup_cleared_names` (reset on
  carry-forward); «mixed up» → the tail is not counted, nothing written.
- Gemini reads EVERY file regardless — only the QUESTION is deduplicated, never the read.
- **Queue №8 is part of THIS phase** (owner 2026-08-05, reversing the design's out-of-scope
  line): the vision schema gets its strict core + free pocket, the prompt asks for the
  birthdate, the schema is wired into the lab read, and one real form is read live. Tasks
  T0a–T0c. There is no «Execute is gated on №8» any more.
- **NEW at Plan (Clarify log C1) —** `DobMismatch` lives in `apps/lab/services/slotting.py`,
  NOT in `slot_matcher.py` as design §4.3 says: `slot_matcher.py:29` already imports
  `SlottingInput` from `slotting.py`, so the design's placement is a circular import. The
  design's INTENT (a frozen fact carried on `SlottingInput`) is unchanged.
- **NEW at Plan (C2/C3) —** the `mixup_answer` FACTS line is parsed through a new optional
  `FateHookSeams.mixup_answer`, dispatched inside `build_reply_fate_hook` right after `facts`
  is parsed and BEFORE the fate-row write. Default `None` keeps the doctor surface
  byte-identical.
- **NEW at Plan (C5) —** `PendingGlanceFile` gains an additive `sibling_names: tuple[str, ...]
  = ()`. Non-empty marks the belt's own stash entry; it is also the source of
  `mixup_cleared_names`. No marker-string parsing anywhere.
- **NEW at Plan (C12) —** BOTH answer branches clear the belt's stash entries, not only
  «mixed up».

## SCOPE of next step
Execute stage: implement the plan's 15 tasks in order, TDD, one commit per green task. No
re-design — every open question is closed in the plan's Clarify log. The two things Execute
must decide nothing about but must SAY OUT LOUD at session start are in GOTCHAS below.

## READ-FIRST
1. The plan, in full — it carries the task graph, the blast-radius table (17 collisions with
   their owning task) and the spec-coverage map. Reading only the design will cost red runs.
2. The design, in full — the plan implements it and never restates its reasoning.
3. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §8 (the schema decision + the
   sequencing gate), §9 (the anchor rule), §11 (4) (the wording boundary).
4. `apps/lab/services/slot_matcher.py` + `apps/lab/services/slotting.py` — the two pure
   authorities; their split is card-locked (`.claude/skills/dry/cards-lab.md`).
5. `apps/lab/services/lab_intake_service.py` — `record` · `intake_file` · `_match_and_record` ·
   `_fork_exception` · `_stash_pending_file` · `_try_shortcut` · `_find_reusable_trail` ·
   `_reuse_known_file` · `_post_trail_outcome` · `_finalize_recorded` · `repaint_from_trail`.
6. `libs/flows/observer_proposals.py::FateHookSeams` / `build_reply_fate_hook` +
   `apps/lab/features/dialog/runner.py::_lab_observer_seam` — where the answer round wires in.
7. `apps/lab/features/board/intake_batch.py` — the per-send file-pack collector; the disarmed
   re-run is a SECOND entry into it, never a new task set.
8. `ai/surfaces/lab-operator/CLAUDE.md` — the four marker cases the brain delta joins.

## GOTCHAS
- **Queue №8 is INSIDE this phase now (owner 2026-08-05)** — tasks `T0a`/`T0b`/`T0c`, which run
  BEFORE T1. The design had put the vision prompt/schema out of scope; the owner folded it in
  because the phase cannot switch on without it. So `LAB_PERCEPTION_PROMPT` and
  `perception_schema_for` ARE this phase's to change, and there is no longer any «wait for №8»
  gate — T1 goes green in-phase.
- **The field list in queue §8 is INCOMPLETE — do not ship it as written.** A Gemini response
  schema is EXHAUSTIVE: any consumer field missing from it stops coming back. §8 names five
  fields; `slot_matcher.py` actually reads twelve (`doc_type` · `patient_name` · `form_date` ·
  `analyses[]` with its row shape · `conclusion_text` · `recommendation_text` ·
  `names_pathology` · `blood_group` · `afc_counts_present`, plus the new
  `patient_date_of_birth`). Dropping `conclusion_text`/`recommendation_text` kills ultrasound
  storage, `names_pathology` the finding flag, `blood_group` the ф3 hook,
  `afc_counts_present` the donor AFC seatbelt. The full list with its reasons is in the plan.
- **T0c is the highest-risk task of the phase.** Wiring the schema into the lab read is exactly
  what broke the lab live on 2026-08-04 (`field_count=0`, every file «unknown_whose»;
  `fe9a3c383` → reverted `2f5398eae`). It is NOT DONE on a green suite: queue §8 demands ONE
  live read of ONE real printed Uzbek form, because the 2026-08-04 break passed a green test
  that asserted «the schema was PASSED» — a claim about our call, not about the answer. Write
  that live result into this hand-off verbatim.
- **The Execute session's MODEL.** T13 authors brain wording that lands in
  `ai/surfaces/lab-operator/CLAUDE.md` VERBATIM. Per `.claude/rules/agent-models.md` that row
  runs on **Fable + ultracode** and WINS over the Plan/Execute Opus row. The `wrong_dob` case
  is already owner-drafted in design §4.6 and is copied either way; the `disputed_match`
  sibling flavour and the `mixup_answer` grammar are newly authored. Compare the session model
  against the table at start and tell the owner in ONE line — never self-switch.
- Adding `FileVerdict.REJECTED_WRONG_DOB` BREAKS four existing parametrized tests that
  enumerate `FileVerdict − SILENT_VERDICTS` and call `status_line` (KeyError). They are
  enumerated in the plan's blast-radius table and MUST be fixed in the same commit (T2), or
  the suite is red for everyone.
- `REJECTED_FOREIGN` has NO live producer today (since lab-one §4.12 the matcher escalates
  instead of setting `name_match=False`; both `SlottingInput` sites hardcode `True`) — its
  gate/template stay as defence in depth. Do not «wire it up», do not delete it (design §7).
- `test_the_silence_rule_lives_in_exactly_one_production_file` counts occurrences of the
  literal `SILENT_VERDICTS` in the service body (its `split("\nlogger = ")` strips the import
  block). `BRAIN_WORDED_VERDICTS` is a different name, so the count does not move — the test
  must stay green UNEDITED. Its second read, in `_find_reusable_trail`, answers a DIFFERENT
  question («may this outcome be COPIED») from `_post_trail_outcome`'s («should this file
  SPEAK») — the same distinction the shipped code already draws with `_ACCEPT_VERDICTS`.
- The reuse exclusion belongs at `_find_reusable_trail` (skip brain-worded trail entries), NOT
  inside `_reuse_known_file` — the copy-the-verdict logic there must never see a wrong-dob row
  (staleness after a passport fix, design §5.3).
- `mixup_cleared_names` is ROUND-scoped bookkeeping → it MUST join `carried_forward_snapshot`'s
  reset list (the snapshot module's standing comment says new bookkeeping fields join it; a
  miss silently carries a cleared twin into the next round).
- The once-per-pack check reads the per-topic `pending_files` FSM stash BEFORE forking the
  sibling question. **The deduplicated branch must still `mark_done(ctx.queue_id)`** — without
  it the second file's journal row stays `processing`, the poller reclaims it at the crash
  deadline, finds no trail, re-runs the intake and asks a SECOND question.
- The statement marker reason token is `wrong_dob` — a plain literal in the marker grammar,
  NOT a new `EscalationReason` member (so
  `test_the_four_escalation_reasons_are_byte_identical_to_the_enum` is unaffected).
- The eye returns ISO dates by contract; `_parse_form_date` (`[:10]`, ValueError→None) is the
  ONE parser. PROVEN at Plan: `"1989"` → None (year-only is «no date»), `""` / `"  "` /
  `"12.11.1989"` → None, `"1989-11-12T00:00:00"` → `date(1989, 11, 12)`.
- No conductor wired → the wrong-dob fork logs WARNING and moves on (the file IS recorded); do
  NOT copy `_fork_exception`'s park-and-page branch, which protects an UNDECIDED file.
- The disarmed re-run usually pays NO second Gemini read: `VisionPrefetchService.claim` does
  not consume its entry (15-minute TTL, 256-entry cap). Past the TTL it falls back to a live
  read — «only slower, never wrong».
- The disarmed re-run DOES journal a second queue row for the file (attempt 0, no
  `queue_row_id`). Deliberate — it is what makes the re-run crash-safe; the «one row per file»
  comment is scoped to the failure path.
- `libs/flows/observer_proposals.py` is at **954** of the 1000-line cap and T8 + T11 both edit
  it. Budgets are in the plan (≤18 and ≤20 added lines); if exceeded, move `PendingGlanceFile`
  + `TriggerSpan` into `observer_protocols.py` (whose docstring records that it exists for
  exactly this reason) — never a `# noqa`.
- ruff `max-args = 8` EXCLUDING `self` (probed live at Plan). Every new signature in the plan
  stays under it; no new `# noqa` of a ratcheted family is allowed (`test_noqa_counts_do_not_grow`).
- The state 052 form often has NO printed birthdate (corpus sample `712508.jpg` — handwritten
  birth year only); private printed reports carry the full field (`750285 (1).jpg`).
- ~1% visible false rejections on genuinely-hers dated forms is the ACCEPTED cost (measured:
  Lombardy 1.2% DOB discrepancy, day component 0.81%) — not a bug report.

## NOT DONE / residual (mandatory)
- Branch `worktree-lab-dob-design` (commits `3a6dc7c8f`, the Design hand-off commit,
  `c6dbfef2b` and this hand-off commit) is **NOT merged into master** — the main checkout was
  claimed by a parallel live session for both the Design and the Plan session, and the owner
  scoped this session to the worktree and said explicitly not to merge. Merge fast-forward
  into master + `git worktree remove` before the Execute session starts (Execute reads master).
- NO production file, test, spec or brain file was edited this session — by design; Execute
  applies every task.
- The plan's task list is NOT validated by running anything: no code was written, so «the
  suite is green» is NOT claimed for this stage. The only things RUN this session were
  read-only probes (the ruff `max-args` boundary, the vision-schema / parser / symbol-absence
  probe, the dry reuse probe) — each recorded in the ledger with its result.
- `docs/system/apps/lab/intake.md` was NOT read in full (740 lines) — only §2 and the section
  outline, which is the only part T14 edits. `python-design-patterns` was read to line 200 of
  469 (the phase adds no GoF pattern). Both stated in the plan's audit table and the ledger.
- Selfheal observations journaled this session: **1** — `repair 524`: the lab poller's repaint
  posts its outcome reply unanchored (`repaint_from_trail` passes `source_message_id=None`
  into the outcome seam although `QueueRow.source_message_id` is persisted for exactly that
  purpose, contradicting queue §9's anchor rule). Deliberately NOT fixed inside this phase —
  out of scope (plan Clarify C7).
- No rule or skill improvement was found worth proposing this stage — the process rules that
  bind Plan (`dev-plan`, `dev-hand-off`, `agent-models.md`) all applied cleanly. The one
  tension noticed — `dev-plan` §1/§4 say «ask the owner when unsure» while §5 and the owner's
  standing rule say the Plan stage asks him NOTHING — resolved in favour of the owner's rule
  (surface, do not ask), which is what both the plan and this hand-off do. Recorded here
  rather than proposed as an edit, because the resolution is already written down in §5.

## Self-review (mandatory)
- **MISSED, then caught by the gate:** I asserted in the plan's own PATH-PIN evidence line that
  `tests/apps/lab/features/board/test_intake_batch.py` did not exist. It does. The fix that
  works is mechanical — `ls` and `grep` your own evidence claims instead of re-reading them.
  Actionable habit: every «this path does / does not exist» line in a self-verify block gets a
  shell check, not a memory check.
- **MISSED, then recovered:** the deduplicated sibling fork silently dropped `mark_done`,
  which would have let the poller re-ask an answered question. Found only when I traced the
  queue row's lifecycle through `_fork_exception` a second time. Actionable habit: for any new
  early-return branch inside an existing function, re-walk what the ORIGINAL tail did and
  decide, line by line, which parts the new branch still owes.
- **SIMPLER:** reading `intake_batch.py`'s dry card («do NOT unify with `topic_turns`») turned
  a planned new fire-and-forget task set into a second entry point on the existing collector —
  the per-send lock, the strong-ref set and the E2E drain all came for free.
- **TIME LEAK:** I read `lab_intake_service.py` (1890 lines) in three passes before mapping its
  seams, when grepping the seven method names first would have told me which pages mattered.
  For a file over ~1000 lines: outline by grep, then read the spans.

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-08-05-lab-dob-cross-check-plan.md` T1…T15.

## OUT of scope
- The doctor conveyor; the two-rooms concept (queue §11) and its «second look».
- The identity layer; partial-date credit; DOB rescuing a weak name match.
- Retiring the currently-unreachable `REJECTED_FOREIGN` producer path.
- Anchoring the poller's repaint reply (`repair 524`) — journaled, not this phase's work.
