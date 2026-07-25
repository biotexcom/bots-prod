# Hand-off — conveyor-2-fix-4 (doctor delivery & cards)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-4".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.4 fix-4 detail · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design serves all 5 phases).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md` (15
TDD tasks, full RED/GREEN steps, self-verify gate passed with 4 fixed
findings — read this file in full before Execute starts a single task).

## Checklist
- [x] Plan · commit `bcb9242d`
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

## SCOPE of next step (Execute)
Invoke `dev-execute`. Implement the plan's 15 tasks IN THE STATED DEPENDENCY ORDER
(§5's graph: T1→T2, T3→T4/T5, T11→T12→T13, {T10,T12}→T14, T6/T7/T8/T9 free-standing,
T15 last). Every task is TDD (RED command + expected outcome + GREEN change already
written in the plan) — Execute implements against ready tests, per rider R1, it does
not author new test shapes from scratch. Commit each GREEN task separately (the cycle's
own commits are pre-authorized).

## READ-FIRST
1. `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md` IN FULL — every task's
   "Interfaces" + "BLAST-GREP" note + "TDD steps" before touching that task's files;
   the plan's §1.1 architecture recap saves re-deriving facts already verified.
2. `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.4 (the 12 ledger
   items) + §4.6 (reconciliation) — the plan already resolved every ambiguity (§3
   Clarify log) but Execute should understand WHY, not just WHAT.
3. `others/acceptance/conveyor-2/conveyor-2-fix.md` §§F2-55-доп-2 (exact RU caption
   wording — the plan cites it, does not repeat every string verbatim in full) before
   writing Task 12/13's caption text.

## GOTCHAS (this session's findings — supersedes the fix-3-close seed below)
- **CORRECTION to a stale GOTCHA this hand-off carried from fix-3's close:** the
  previous line "the doctor's OWN eager-topic mechanism is real and unretired — its
  retirement is scoped to THIS phase" is WRONG — verified this session by reading the
  design doc + the full ledger in full: "eager topic" (F2-32) is a LAB-ONLY concept
  (`apps/lab/services/send_service.py::_maybe_eager_topic`, retired in fix-3). The
  doctor's `open_case_surface` docstring's use of the word "eager" describes a
  DIFFERENT, INTENTIONAL, BY-DESIGN behaviour (a dispatched case always gets its topic
  immediately — there is no lab-style "before arrival" gap on the doctor side to be
  lazy about). No ledger item, no design line, and no dry card names doctor-side
  "eager-topic retirement" as fix-4 scope. Do NOT plan or implement any such retirement
  — this was a misreading, now corrected (selfheal-worthy: the false GOTCHA is
  journaled in `docs/development/ledger.md`'s "Self-heal observation" section this
  session added, though the retirement claim itself was caught and fixed in-hand-off
  rather than needing a separate DB row).
- `libs/telegram/board_card.py::bold_card_header`'s docstring's "doctor wires it fix-4"
  note is TASK 2's job — confirmed still true, no other task changes `board_card.py`
  itself (Tasks 1-15 only CONSUME `bold_card_header`/`compose_card_body`, never edit
  their bodies).
- The plan's Task 2 found (during self-verify) that `board_caption` has 5 callers, not
  4 — `_question_caption` is explicitly EXCLUDED from the F2-60 layout rewrite and
  inlines the old one-line format instead. Do not "helpfully" fold it in during
  Execute — the plan's own BLAST-GREP note explains why that would change the
  question-stage card's byte shape.
- Task 11 (universal rename-on-delivery) is the plan's highest-blast-radius change —
  read its "Regression" step's own warning before touching `_deliver_one`: grep
  `tests/apps/doctor/` for `upload_path is None` FIRST to find every test relying on
  today's file_id-reuse shortcut.
- Task 3/Task 5's new verdict kind touches `compute_doctor_1st.py` AND
  `compute_doctor_2nd.py` — both files share an IDENTICAL guard-tuple shape
  (`kind_val not in (...)`) that is easy to update in only one file by mistake; the
  plan's Task 3 step 7 says "grep-verify both files share the identical guard shape
  before editing" — do that grep, do not assume symmetry from memory.
- `LabCancelReason` Literal precedent (`libs/lab_link`) — the doctor seam
  (`libs/doctor_link`) still has no equivalent closed set; none of fix-4's 12 items
  needed one (verified: no task in the plan required a new closed-string-set on the
  doctor_link Protocol) — this note from the fix-3 seed turned out to be N/A for
  fix-4, recorded here so Execute doesn't go looking for a use that isn't there.
- Lab watchman APP-scope lesson (fix-3 Post-work, reviewer-found) — N/A for fix-4:
  confirmed during Plan that no task in this phase introduces a new background/
  watchman surface (§1.2 async-python-patterns skill note in the plan) — carried
  forward only as a standing caution for whichever LATER phase adds one.

## NOT DONE / residual
- **F2-58 auto-crosscheck (Task 14): checks 4 (weight) and 5 (IUD/spiral removal)
  are NOT DONE** — verified this session via `grep -rln "weight\|вес"
  apps/potential/models/ apps/lab/models/` and the equivalent for `спираль\|iud`:
  no data source exists anywhere in the repo for either fact. Escalate to the owner
  at this phase's Post-work (or earlier, if Execute wants to ask sooner) whether a
  NEW data-capture path is wanted — out of this plan's scope as written (a plan
  cannot invent a data source the intake side never captures).
- **F2-58 check 1 (ФИО match) and the F2-55-доп-2 anketa digest are CONDITIONALLY
  NOT DONE** — the plan's Task 12/14 both instruct Execute to grep for the
  underlying structured data BEFORE writing the check/digest (exact commands in
  the plan); if the grep comes back empty, Execute documents that in ITS OWN
  hand-off update rather than fabricating output from ungrounded data (CLAUDE.md
  "Evidence or it didn't happen").
- **Task 10's round-kind/anketa-numbering tests are written as
  EXPECTED-TO-PASS regression proofs**, not standard TDD red/green pairs — the
  plan's own reasoning (fix-1's idempotency layer already closed the live bug) is
  a READ-ONLY analysis, not a guarantee; if Execute's actual pytest run disagrees,
  Task 10's Definition of Done requires fixing `_round_kind_for_send` in the same
  commit, per the plan's own explicit fallback instruction.
- The 18 pre-existing repo-wide ruff errors + the ~38-file `ruff format` drift
  outside conveyor-2 scope remain untouched (pre-existing debt, inherited from
  fix-3's own hand-off, still true — not re-verified this session, no reason to
  expect it changed).
- Plan-stage self-heal: `docs/development/ledger.md` from fix-3's Post-work was
  still present at this session's start (should arguably have been cleared) —
  overwritten with this phase's own ledger per dev-plan §8; a Tier-3 self-heal
  observation is recorded in the new ledger's own text proposing a
  `process.md`/`dev-post-work` fix, surfaced to the owner in this session's final
  chat message (not applied — outside this session's 1-on-the-spot repair budget).
- Journaled to the selfheal DB this session: **0** — the one estate-adjacent
  finding (the stale GOTCHA above) was corrected in-hand-off directly (a doc
  correction within the cycle's own pre-authorized `docs/development/**` scope),
  not a DB-journal-worthy defect per selfheal ruler's own distinction (an open
  door used, not a closed one journaled).

## Self-review (this session, fresh eyes on the Plan's own self-verify pass)
- What did I MISS on the first draft (caught only by re-reading with fresh eyes
  during §6's gate): 2 file:line citation errors (PATH-PIN) and 2 missed function
  call sites out of a signature change's real blast radius (BLAST-GREP) —
  `plan_hint_texts` has 3 callers not 2, and `board_caption`/`record_round`'s
  planned signature changes would have silently broken 5 and 9 existing callers
  respectively before the fix. All 4 are fixed in the committed plan, not left
  for Execute to discover the hard way.
- What did I do TWICE: the External-API ledger's `FSInputFile` verification (once
  as part of general research, once again explicitly for §4's ledger table) —
  acceptable duplication (the ledger table's own proof requirement is a distinct
  deliverable from the research pass, not wasted work).
- What could be SIMPLER: Task 11 (universal rename-on-delivery) is the plan's
  largest single task by blast radius; a future phase reviewing this work should
  consider whether it belongs as ITS OWN sub-phase rather than one task among 15 —
  not split here because the design's own 12-item framing keeps F2-55-доп-2 as one
  ledger entry and splitting further would fragment its own internal ordering
  (naming → format → UZI) unnecessarily.
- Where did TIME leak: the research phase (§1 of the plan) read board_service.py
  (1510 lines) and 6 dry-catalog shards in full, per the MANDATORY rules — this is
  the correct cost for a 12-item, no-subagent Plan stage, not leakage; no
  shortcut was available without violating "read everything in full."

## NEXT
Execute — invoke `dev-execute` →
`docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md` (15 tasks, dependency
order in §5).

## OUT of scope
- Phase fix-5 (backlog row); any `ai/**` brain edit (polygon-only — §6 of the plan
  confirms both case-bank duties are already discharged, zero new brain-facing text
  owed by this phase); the Sonnet→Opus builder switch (F2-17, Conveyor-5); DM
  surfaces (F2-37 is fix-5); manager-card work (fix-5); F2-58 checks 4/5 (no data
  source exists — see NOT DONE); the pre-existing repo-wide ruff/format debt.
