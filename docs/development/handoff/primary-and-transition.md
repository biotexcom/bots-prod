# Hand-off — primary-and-transition

**Backlog row:** `docs/development/backlog.md` → medtrack → "primary-and-transition".
**Design:** `docs/development/plans/2026-08-01-primary-and-transition-design.md` (the full spec).
**Plan:** `docs/development/plans/2026-08-01-primary-and-transition-plan.md` (14 TDD tasks, plus
TWO Execute amendments — read them, they record where the plan was wrong).

## Checklist
- [x] Design · commit `0a368ee5f`
- [x] Plan · commit `90715cd7f`
- [x] Execute · commit `8642eda90` (the last of 17 — see the ledger for the per-task shas)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
One cycle has ONE set of PRIMARIES (the cycle's first panel). The manager owns the round —
reschedule, cancel, and the program itself — until the round's FIRST ACCEPTED analysis; from
that moment the program changes only by a doctor's authorization, and any later
transition/combination is a doctor-ordered top-up of the panel DIFF (carry-forward snapshot —
the lab collects only what is missing, in ANY lab). Entry into primaries is refused on standing
decisions (donor age · prior surrogate refusal · donor cross-verdict).

**All 14 tasks are SHIPPED and green.** This hand-off now briefs Post-work.

## LOCKED decisions
- Boundary = the round's FIRST ACCEPTED analysis (owner: «от первого принятого») — ONE
  definition for BOTH this phase's program wall and lab-topic-dialog block E's
  reschedule/cancel gates. Never re-litigate «uploaded vs accepted».
- D1: the boundary fact travels as a mirrored `candidate_events` milestone
  (`ANALYSIS_ACCEPTED`, idempotent per send, fired on EVERY accept) + the fold
  `compute_primaries` — never a live lab_link read in a gate path.
- D3: post-boundary, the manager-surface `set_switch_program` refuses regardless of
  `decided_by`; doctor switches ride the shipped `program_switched_by_doctor` only.
- D2: top-up send = carry-forward snapshot via the shipped `merge_snapshot_for_program`
  (design §4.6) — no explicit subset-panel machinery.
- D4: a collected round routes to the doctor named by its ORDER context (`ordered_duty` stamp:
  plan-step doctor / transition's added side), falling back to the program mapping (§4.7).
- Cycle scoping: `compute_primaries` resets on `ADDED_TO_PIPELINE`; standing doctor blocks do
  NOT reset — lifted only by a newer doctor ruling (latest-wins).
- Owner deferred the stuck-round escape («это потом не сейчас») — see OUT of scope.
- Plan-stage additions C1-C16 (all evidenced in the plan's Clarify log) — all IMPLEMENTED.
- **Execute-stage decisions (new, recorded in the two plan amendments):**
  - The phase adds NO `# noqa`. Where a ratchet fired, the code was EXTRACTED, never
    suppressed: `_program_locked`, `_stale_passport_note`, `_send_stamp`, `_carried_stamp` —
    four small pure helpers in `mcp_producer_tools.py`, zero behaviour change.
  - «Secondary» is about the RECEIVING doctor (C6): `is_retake` alone no longer decides it;
    a prior `SENT_TO_DOCTOR` for THAT duty is also required.
  - The manager-facing Russian vocabulary word for the first panel lives in the brain's
    `2-glossary.md`, NOT in the rule prose — operator brains are zero-Cyrillic-prose
    (`tests/apps/doctor/test_brain_contract.py::test_operator_brains_are_pure_english`).

## SCOPE of next step
Post-work on the shipped phase: the strict sequential quality gate (`dev-post-work`). Nothing
is left to implement. The review fan-out reads the whole `cf4118201..HEAD` diff — 53 files,
+2539/−289, 17 production `.py` + 15 test modules + docs/brains.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger. Its Step 5 lists the three
   plan/reality divergences and Step 6 the self-audit findings; a reviewer who reads it will not
   re-derive them.
2. The two plan amendments (search `AMENDED at Execute` in the plan) — they record the two
   ratchet misses and the four extractions that answer them.
3. `docs/system/apps/potential/track-b.md` → the NEW `## Primaries — the cycle's program
   authority` section. It is the single best summary of what shipped; the boundary table, the
   lift path, the entry guard and the top-up are all there with their symbols.
4. `apps/potential/services/track_state/primaries.py` (the whole file, ~95 lines) — the ONE fold
   every gate reads.
5. `apps/potential/services/doctor_dispatch.py::_dispatch_one_locked` (~256-345) — the densest
   change of the phase: routing override, duty-aware `round_kind`, the supplement.

## GOTCHAS
- **The full suite is `pytest tests/` → 8757 passed, 7 skipped, 1 xfailed** (measured 3×
  consecutively at `8642eda90`). Anything less than the full run misses cross-project drift-locks.
- **The `dry` symbol shards regenerate from docstrings.** Any Post-work edit to a public symbol's
  docstring must be followed by `uv run python -m tooling.dry.symbols.build_symbols`, or
  `tests/tooling/dry/test_build_symbols.py::test_committed_shards_match_code` goes red. The sha
  stamp line is EXCLUDED from the comparison, so a plain commit does not drift them — only real
  symbol/docstring changes do.
- **This phase runs in a WORKTREE** (`.claude/worktrees/primary-transition`, branch
  `worktree-primary-transition`), owner-approved because the selfheal conductor held the main
  checkout. The branch is NOT merged to master. Post-work must decide the merge (fast-forward
  preferred) and then `git worktree remove` — see NOT DONE.
- **Two tests were legitimately CHANGED, not green-chased**, and a reviewer should read them as
  behaviour decisions: `test_resolve_plan_stamp_maps_continuous_index_across_doctors` (the stamp
  gained `ordered_duty` by design) and `test_dispatch_one_retake_writes_secondary_round_kind`
  (C6 narrowed the rule, so the fixture gained the prior same-duty round).
- **The four lock tests in `test_doctor_dispatch.py` now use `_fake_fetchrow()`**, which answers
  BY QUERY, not by call order — they run two dispatches each, so a positional `side_effect` list
  runs out mid-test. Do not "simplify" it back to a single `return_value`.
- `_program_gate` is shared by `send_to_lab` / `set_switch_program` / `ask_doctor` — the new
  surrogate-rejected block therefore ALSO refuses formal surrogate re-asks (deliberate, the f9
  pre-entry precedent). `reschedule_send` is age-ONLY by design — do NOT route it through
  `_program_gate`.
- `deliver_to_doctor` has NO program gate — that is the lift path (design G4); never "fix" it.
- **Panel numbers** (probed): surrogate 35 · donor 12 · surrogate_donor 37;
  `surrogate_donor − surrogate = {amh, infection_smears, us_pelvis_afc}`, so a completed
  surrogate girl transitioning arrives 34/37 ticked. `merge_snapshot_for_program` DROPS a filled
  slot the new panel does not ask for — carry-forward credit is bounded by the panel
  INTERSECTION, not by what she gave.
- A refused rebuild still bumps `lab_sends.last_activity_at` (the UPDATE runs on both arms of
  `apply_to_snapshot`) — accepted, cosmetic for the idle sweep.
- **`require-selfverify.sh` greps `^## Self-verify`** — a NUMBERED heading does not match and
  blocks the commit with a message that does not say why (journaled as repair 265).
- **Stage and commit in SEPARATE Bash calls** when a plan/design doc is involved — the same hook
  blocks a combined `git add … && git commit …`.
- **Model-policy mismatch, owner's call (see NOT DONE):** `agent-models.md`'s brain-wording row
  wins over any other matching row and asks for Fable + ultracode; this Execute ran on Opus 5.

## NOT DONE / residual (mandatory)
- **The worktree branch is NOT merged into master, and the worktree is NOT removed.** Both are
  deliberate: merging is a Post-work/owner decision, and `dev-setup.md` requires the stray
  worktree be cleaned up once its work is accepted (`git worktree remove
  .claude/worktrees/primary-transition` + `git worktree prune`).
- **NOT deployed** — no deploy is in scope, and none was performed.
- `reschedule_send` still loses accepted fills on a post-arrival re-dispatch (cancel + create
  with an EMPTY panel; gated on age + reason only). PRE-EXISTING, unchanged, out of scope —
  block E owns the reschedule gates. T10 fixed only the two STAMP losses beside it
  (`ordered_duty` + the `verdict_event_id`/`plan_step` doctor-plan mark, the latter on the
  owner's «это чиним обязательно»).
- `tests/apps/potential/test_mcp_producer_ask_doctor.py:170` carries a mypy error
  (`"_Staging | None"` vs `"StagingStore | None"`). PROVEN pre-existing: stashing this phase's
  changes and re-running mypy on the untouched file reproduces it. Not mine, not touched, not
  fixed — flagged for Post-work's `/lint`.
- **One observed flake, NOT attributed and NOT fixed:**
  `tests/apps/potential/scenarios/test_producer_dialog_e2e.py::test_two_faces_arrive_as_one_album_with_a_trailing_keyboard`
  failed once in roughly four full-suite runs and passes in isolation; three consecutive clean
  full runs followed. I did not determine whether it pre-exists the phase.
- A SECOND flake WAS attributed and fixed in its own commit (`542060d58`) — see Self-review.
- The `agent-models.md` brain-wording row asks for Fable + ultracode on any stage authoring brain
  text that lands verbatim (T13 did). This session is Opus 5; the rule forbids self-switching, so
  the mismatch was surfaced in chat and the work proceeded. **T13's wording is unreviewed by the
  model the policy names** — a Fable re-read at Post-work would close it.
- Selfheal observations journaled this session: **2** — repair 300 (the plan's BLAST-GREP cannot
  see per-function ruff caps) and repair 301 (the doctor-tool drift-lock's dependence on import
  order).

## Self-review (mandatory)
- **Missed → caught:** the retired-behaviour sweep (Step 6) found THREE prose sites still telling
  a reader that only an ANNOUNCED send is re-cut — `mirror._push_lab`'s docstring,
  `lab-receive.md`, and two rows of the lab `logging-events.md` — all AFTER T14's symbol greps
  had gone green. The spec template says it in as many words: a symbol re-grep checks that NAMES
  exist, not what PROSE claims. Lesson for any phase that reverses a rule: the sweep is not
  optional cleanup, it is the only check that reads meaning.
- **Did twice:** I fought the same ratchet class twice (PLR0915 at T5, PLR0912 at T10) and only
  after the second one generalised the fix into "extract a named helper". Had I, at T5, asked
  "which OTHER long function will these tasks touch?", T10's detour would have been a
  five-minute edit instead of a second diagnosis + a second plan amendment.
- **Simpler:** `_carried_stamp` as a dict comprehension replaced a `for` + `if` that existed only
  to copy three keys — shorter, branch-free, and it took `_run_reschedule_send` back under the
  cap. The same shape would suit the other payload-copy sites in that file.
- **Time leak:** ~8 minutes lost to a hung `pytest -x` under xdist that produced ZERO output for
  2.5 minutes before I killed it. Running the same selection with `-n 0` gave the real failure in
  under a second. For a task whose tests are DB-backed and few, `-n 0` should be the first
  reflex, not the fallback.

## NEXT
Post-work — invoke `dev-post-work` → the strict sequential quality gate over
`cf4118201..HEAD`, then delete this hand-off + the plan + the backlog row and seed the next
phase (the design survives only if it has phases left).

## OUT of scope
- Reschedule/cancel gates themselves (lab-topic-dialog block E — that phase consumes
  `compute_primaries`, never builds a twin).
- The stuck-round escape (girl abandons mid-panel post-boundary) — owner-deferred.
- Carry-forward on `reschedule_send` (the residual above) — block E's call.
- Пересдача of single items + external consultant (Conveyor-4); card renders of primaries
  state; money flows; identity-layer; any deploy.
