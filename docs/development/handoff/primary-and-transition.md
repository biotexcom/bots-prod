# Hand-off — primary-and-transition

**Backlog row:** `docs/development/backlog.md` → medtrack → "primary-and-transition".
**Design:** `docs/development/plans/2026-08-01-primary-and-transition-design.md` (the full spec).
**Plan:** `docs/development/plans/2026-08-01-primary-and-transition-plan.md` (READ FIRST — 14
TDD tasks, zero-context).

## Checklist
- [x] Design · commit `0a368ee5f`
- [x] Plan · commit `90715cd7f`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
One cycle has ONE set of PRIMARIES (the cycle's first panel). The manager owns the round —
reschedule, cancel, and the program itself — until the round's FIRST ACCEPTED analysis; from
that moment the program changes only by a doctor's authorization, and any later
transition/combination is a doctor-ordered top-up of the panel DIFF (carry-forward snapshot —
the lab collects only what is missing, in ANY lab). Entry into primaries is refused on standing
decisions (donor age · prior surrogate refusal · donor cross-verdict).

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
- **Plan-stage additions (all evidenced in the plan's Clarify log C1-C16, none re-openable
  without new evidence):** the mirror query widens to `('announced','arrived')` or change 4 is
  dead code (C1) · the lab belt runs inside ONE `apply_to_snapshot` so the "never re-cut a
  filled panel" promise is atomic (C2) · `is_surrogate_reject_event` is the single home of the
  reject rule, shared with `donor_switch_after_reject` (C3) · the supplement header derives
  from the verdict's own duty (C4) · an ordered top-up is `round_kind="primary"` for the
  RECEIVING doctor, following `_forward_locked`'s precedent (C6) · no `.claude/rules/*` file is
  edited by this phase, so the rules door is NOT opened (C7) · `PrimariesState` does NOT join
  `PotentialCardData` (C8) · `started` keys on `first_send_id`, never on the date (C11).

## SCOPE of next step
Execute the plan's 14 tasks in its dependency order (§5 graph), one commit per task, TDD per
task. Spine T1-T3 (milestone → hook → fold) · walls T4/T5 · lab belt T6 `[P]` · entry guard T7
· brain STATE T8 · top-up T9-T11 · locks T12 · brain rules T13 `[P]` · knowledge-sync T14 last.
Every file, interface signature, failing fixture, run command, expected failure text, DoD and
rollback is spelled out per task — do not re-derive them.

## READ-FIRST
1. `docs/development/plans/2026-08-01-primary-and-transition-plan.md` — IN FULL, before
   anything else. Its §1 briefing, §2 Norms and §4 Clarify log carry the decisions; §6 is the
   work.
2. The design's §4.3 and §4.7 — the two non-obvious mechanics (the `send_to_lab` program-lock
   closes the Review-[10] backdoor; `ordered_duty` overrides the program→duty mapping).
3. `apps/potential/mcp_producer_tools.py` — `_program_gate` (459) · `_run_send_to_lab` (525,
   the gate goes right after `_program_gate` at :597) · `_run_set_switch_program` (895, the
   came-gate at 935-946 this phase REPLACES) · `_resolve_plan_stamp` (484) ·
   `_run_reschedule_send` (1047, the payload block at 1127-1140).
4. `apps/lab/repositories/lab_repo.py::apply_to_snapshot` (405-438) — T6 depends on its exact
   contract (`mutate` MUST be pure; the UPDATE runs on both arms).
5. `apps/potential/services/doctor_dispatch.py` — `_dispatch_one_locked` (256) ·
   `_forward_locked` (480, the `round_kind="primary"` precedent at :518) · `_build_supplement`
   (579) · `_FORWARD_PENDING_SQL` (80-99, stays untouched).
6. `apps/potential/services/mirror.py::_rebuild_program` (176-217) — the query at :186 is the
   one-line change without which the lab belt is unreachable.

## GOTCHAS
- The MCP input_schema enums are advisory — every new gate refuses at runtime, never trusts the
  schema (shipped pattern, `mcp_producer_tools.py:541-544`).
- `send_to_lab` AUTO-PERSISTS a differing program after dispatch (Review [10], line 676) —
  without the T5 program-lock this is a program-switch backdoor past the wall.
- `_program_gate` is shared by `send_to_lab` / `set_switch_program` / `ask_doctor` — the new
  surrogate-rejected block lands in it and therefore also refuses formal surrogate re-asks
  (deliberate, f9 pre-entry precedent); `reschedule_send` is age-ONLY by design — do NOT route
  it through `_program_gate` (its docstring warns).
- `deliver_to_doctor` has NO program gate — that is the lift path (design G4); never "fix" it.
- The milestone must fire on EVERY accepted file (self-heal, G1) while writing at most ONE row
  per send (`_milestone_exists` key `(contact_id, event_type, payload->>'send_id')`).
- **The mirror repaint fires only on the NON-duplicate write** (`_write_milestone` returns
  before `_append` on a duplicate) — so the manager's card repaints once per round, not once
  per file. T1's third test pins it.
- **Panel numbers for the carry-forward DoDs** (probed 2026-08-01): surrogate 35 · donor 12 ·
  surrogate_donor 37; `surrogate_donor − surrogate = {amh, infection_smears, us_pelvis_afc}`,
  so a completed surrogate girl transitioning to the combined program arrives at 34/37 ticked
  with exactly THREE items to collect. `surrogate − surrogate_donor = {us_pelvis}` and
  `donor − surrogate_donor = {cbc}` — the union is NOT the combined panel.
- `merge_snapshot_for_program` DROPS a filled slot the new panel does not ask for (probed: a
  filled `cbc_esr` vanishes on a re-cut to donor). That is correct — but it means the
  carry-forward credit is bounded by the panel intersection, not by what she gave.
- **T6's existing tests use `AsyncMock(spec=LabRepository)`**, so `apply_to_snapshot` never
  runs the mutate unless the test sets
  `repo.apply_to_snapshot.side_effect = lambda sid, mutate: mutate(<snapshot>)[0]`. Every
  rebuild test must be rewritten to that shape — the old `set_snapshot` assertions no longer
  apply.
- A refused rebuild still bumps `lab_sends.last_activity_at` (the UPDATE runs on both arms of
  `apply_to_snapshot`) — accepted, cosmetic for the idle sweep.
- `is_retake` is True for EVERY post-close send, so an ordered top-up would default to
  `round_kind="secondary"`, which suppresses the anketa album (`delivery.py:326`) and chains
  replies to a round the receiving doctor never had. T11's duty-aware rule is what prevents it.
- The switch-vs-first-accept race (G2) is accepted as a seconds-class window — the mitigation
  is the LOUD divergent-rebuild refusal (ERROR page), not a lock across the lab_link seam.
- Legacy manual rounds (`ACTION_SCHEDULED(kind=analysis)`, no lab send) never flip the boundary
  (G9) — expected, close_send-only as today.
- `round_kind` "primary"/"secondary" (`libs/doctor_link`) and `is_retake` keep their meanings —
  the PRIMARY vocabulary lands as the new fold/state names + additive payload keys only.
- **Naming the new log events:** neither may end in `_started`/`_completed` or the repo-wide
  pairing guard (`test_flow_log_events_are_paired_started_completed`) goes red on an unpaired
  one-shot business event.
- **T13 must check `tests/libs/llm/test_brain_prose_duplication.py` BEFORE writing** — a
  sentence ≥12 words that is ≥0.90 similar to one in the OTHER brain bundle goes red. Reword;
  never allowlist.
- **T7 has the widest blast radius** (a shared gate). Run the FULL suite inside that task: a
  scenario fixture whose girl carries a rejecting d1 verdict and then dispatches a surrogate
  send will now refuse — fix the FIXTURE, never the gate.
- **`require-selfverify.sh` greps `^## Self-verify`** — a NUMBERED heading
  (`## 8. Self-verify …`) does not match and blocks the commit with a message that does not say
  why. Cost one cycle this session; journaled as selfheal repair 265.
- **Stage and commit in SEPARATE Bash calls** when a plan/design doc is involved — the same
  hook blocks a combined `git add … && git commit …`.

## NOT DONE / residual (mandatory)
- No code was written this stage — Plan produces the plan only. Nothing is verified green
  beyond the two behaviour-probe suites named in the plan's RED-FIXTURES line
  (`-k "came or implicit_switch"` → 4 passed; `-k rebuild` → 3 passed).
- Two test-file paths are deliberately NOT pinned: T7's effective-program test file and T11's
  dispatch test file. Each task carries the exact `ls`/`grep` command to locate it — guessing
  would have been worse than locating.
- `reschedule_send` still loses accepted fills on a post-arrival re-dispatch (cancel + create
  with an EMPTY panel, `mcp_producer_tools.py:1109-1118`; gated on age + reason only). PRE-
  EXISTING, unchanged, out of scope — block E owns the reschedule gates. Reported to the owner.
- A rescheduled send still loses its `verdict_event_id`/`plan_step` plan stamp (`:1127-1140`),
  so a rescheduled plan step renders as "not started". PRE-EXISTING; only `ordered_duty` is
  carried forward (T10). Reported to the owner.
- Spec/skill files NOT written — the deltas are enumerated in the plan's T14; the harden-skill
  template pass is Execute's finalize step per the knowledge-sync gate.
- Exact brain rule FILE paths ARE now pinned (T13:
  `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` and
  `ai/surfaces/doctor-operator/.claude/rules/1-observer.md`) — but the WORDING is described,
  not authored verbatim; T13 writes it.
- Selfheal observations journaled this session: **1** (repair 265 — `require-selfverify.sh`'s
  blocked-message does not name its `^## Self-verify` matcher).
- Checkout note: the first write was blocked by the claim guard (another live session held the
  checkout). The owner said that session had finished; the claim was taken over and journalled
  to `.git/checkout-claim-log.txt`. Master had moved `5403ffb36 → c7f089b69` meanwhile (two
  selfheal/tooling commits, files disjoint from this phase) — Execute should still `git log`
  before starting, in case that session lands more.

## Self-review (mandatory)
- **Missed → caught:** the first pass of the plan had T6 changing only `send_service.py`. The
  design's change 4 would then have been unreachable code, because
  `mirror._rebuild_program` selects `status = 'announced'` only. Found by reading the ONLY
  caller instead of trusting the design's file list — the same class of miss the plan now
  guards with a source-grep test. Lesson worth repeating at Execute: for every behaviour
  change, open the CALLER, not just the callee.
- **Did twice:** I read `mcp_producer_tools.py`'s gate region three times across the session
  (once per arm). A single early pass recording line numbers for all five regions would have
  been cheaper — the plan now carries those line numbers so Execute reads once.
- **Simpler:** T10's `duty_routing.py` started as three helpers scattered across two modules;
  collapsing them into one module with a derived inverse map (`DUTY_TO_DOCTOR`) removed a
  drift risk that would have needed its own drift-lock.
- **Time leak:** two blocked commits (the checkout claim, then the numbered Self-verify
  heading) cost ~15 minutes. The second is journaled (265); the first was the gate working
  correctly and is recorded above so Execute does not re-discover it.

## NEXT
Execute — invoke `dev-execute` → work commits per task, then update this hand-off with the
Execute hash and re-aim it at Post-work.

## OUT of scope
- Reschedule/cancel gates themselves (lab-topic-dialog block E — that phase consumes
  `compute_primaries`, never builds a twin).
- The stuck-round escape (girl abandons mid-panel post-boundary) — owner-deferred to the
  lab-topic-dialog design.
- Carry-forward on `reschedule_send` (the residual above) — block E's call.
- Пересдача of single items + external consultant (Conveyor-4); card renders of primaries
  state; money flows; identity-layer; any deploy.
