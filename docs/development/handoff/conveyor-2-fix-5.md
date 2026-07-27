# Hand-off — conveyor-2-fix-5 (manager card & four cases)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-5".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.5 fix-5 detail — TWO Execute tracks · §4.6 reconciliation · §4.7 riders R1–R3 — ONE design
serves all phases; fix-6 §4.5b is NEXT-next).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` (1958 lines, 17 tasks).

## Checklist
- [x] Design · commit `4890f272` — landed by the PARALLEL owner session (2026-07-26/27, range
  `9440015e..4890f272`), NOT by a cycle Design session. Ticked here on its commit evidence so
  the next session is not left thinking Design is still mid-flight (that exact confusion cost
  this session time — see NOT DONE).
- [x] Plan · commit `f38210cc`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-5 «manager card & four cases» — the manager-side card machine and DM surfaces, CODE ONLY
(brains untouched until fix-6): buttons never removed (red + toast, F2-65 door machine) · age
pinned at process entry · DM buttons ✅/◀ + always-writable (F2-37) · cancel while thinking ·
accordion parity + drift · bold verdict labels · blue-state list audit · F2-68 cases 1/3/4 +
the question accordion model (accordion-first, doctor AND lab) · the universal line law (a
row shows ONLY the current state) · role separation EXPLICIT: the ф6 donor-try node retires
(`record_donor_answer`/`EventDonorTrySink` — the brain-dialog half moves to fix-6), forwards
carry ALL cycle submissions (`donor_slice` retires), the queen sweep fires after ANY verdict
incl. `preliminary_approved`, scout asks carry her analyses when they exist.

## LOCKED decisions (inherited — never re-litigate)
- 5+1 phases · ONE design; brains change ONLY at fix-6 (§4.5b) and the Conveyor-5 polygon
  (case-bank carrier: `docs/development/conveyor-5-brain-case-bank.md`). Riders R1–R3.
- `_both_doctors_flight` retires HERE (deferred from fix-4 — reconciliation §4.6). **Plan
  narrowed it (clarify C2): only the RARE CHAIN retires, not the both-approved gate** — F2-67
  «УПРОЩЕНИЕ» names the chain, F2-68 case-4 п.6 keeps the gate.
- fix-4 shipped mechanisms fix-5 builds on: the shared `board_card` layout core, the F2-62
  twin-recreate (now failure-isolated per copy — post-work), `preliminary_approved`
  (F2-67; its composed summary is `__post_init__`-mandatory since post-work), the F2-68
  case-2 nine-state glyph grammar (owner-pinned — do not add glyphs). The bare-🧪
  topic-title collision (`preliminary_approved` vs a treatment-less `cure_first`
  both title as «🧪 Фамилия И.») is ACCEPTED — owner in chat 2026-07-27,
  «оставляем как есть», shown the rendered list — never re-raise it.
- Stage-model policy (owner 2026-07-27, `agent-models.md` table): phase-scoped Design on
  Opus 5 + ultracode · **Plan/Execute Opus 5 + xhigh** · Post-work on Fable. (Fast mode is
  GONE from the policy — owner 2026-07-27 `0fb8ae06`: it needs usage credits our org disables,
  so it never applied. Do not re-introduce it.)
- Plan decisions the executor inherits (full reasoning in the plan's clarify log §2):
  the blue-state audit covers doctor-1 / doctor-2 / analyses — treatment does NOT diverge ·
  the one-open-question belt becomes per-PERFORMER, not per girl · F2-37 is DM-only, groups
  keep what fix-2 shipped · the full-stop keyboard converges onto the SHIPPED `AGE_STOP`
  layout rather than inventing a new one.

## SCOPE of next step (Execute)
Implement the plan task by task, TDD, one commit per green task. Order is fixed by the plan's
§4 task graph: **T1 first** (the confirm-flow extraction both tracks build on), then Track A
(T2 doors → T3 age pin → T4/T5/T6/T7 in any order → T8 parity → T9 the line law), then Track B
(T10 question model → T11 one action line → T12 lab question / T13 case-1 / T16 verdict label
in any order; T14 role separation → T15 queen sweep), then **T17 knowledge sync LAST**.
Two Execute commits-tracks are pre-declared by the design — do not merge them into one blob.

## READ-FIRST
1. `docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` §0 (context briefing, the
   two-render-worlds map, the exact limits) and §1 (norms) — BEFORE any task.
2. Design §4.5 + §4.6 — §4.6 decides every conflict between ledger entries; do not re-derive it.
3. The plan's §3 RED evidence — it is the live proof of the phase's headline defect and the
   shape T9's first fixture must reproduce.
4. `.claude/rules/handlers-potential.md` §33/§34 (flow-cancel + `StateFilter`) — T1/T5 both ride
   it and it is source-grep drift-locked.

## GOTCHAS (inherited + found at Plan)
- `card_ops.edit_card_caption` returns True on a benign «message is not modified» — callers must
  NOT re-add a lost-twin recreate on that path (fix-4 post-work; tests pin it).
- Each `_recreate_copy`/`_recreate_card` degrades on its OWN (Telegram + asyncpg); the lab binds
  the fresh id BEFORE pinning. Do not "simplify" the guards away.
- The two grep-based drift-locks (`test_clock_freeze_drift`, `test_no_hardcoded_action_icons`)
  false-fire on PROSE naming their markers — reworded comments are the workaround; the Saturday
  run owns the real fix (selfheal repair 179).
- Rule-guard tests that read git state false-fire in WORKTREES — only a main-checkout run is a
  verdict (`dev-post-work` step-6 rule).
- `ruff format` on whole directories reformats inherited debt — format only files you changed.
- **NEW (Plan):** `tests/.../render/test_list_line_matches_priority_group.py` is a FALSE GREEN —
  it claims to pin «list == card» while the F2-24 defect is live, because its fixtures carry
  `scheduled_date` (the pre-conveyor data shape). T9 step 2 must turn it red BEFORE the fix;
  a green run there is not evidence until the conveyor-shaped rows are in it.
- **NEW (Plan):** the deleted list builders have a non-obvious importer —
  `render/formatting.py:170` uses `build_treatment_active_line` in the treatment-DEMOTION arm,
  not in the winner path. T9 step 4 enumerates it; do not discover it red.
- **NEW (Plan):** `libs/llm/mcp/registry.py:192` owns `all_tools`, not `apps/doctor/mcp_tools.py`
  (the T14 retirement test imports from there).
- **NEW (Plan):** the dev window between fix-5 and fix-6 runs NEW code with OLD brain texts —
  the doctor-1 brain will still name the deleted `record_donor_answer` tool. Design §4.5b
  declares this acceptable and dev-only. Do NOT patch the brain here.

## NOT DONE / residual (mandatory)
- **The Design stage was not run by a cycle session and its hand-off was never re-aimed.** This
  session found `NEXT: Design — ALREADY RUNNING in the parallel session` while the owner asked
  for the Plan; the design commits (`9440015e..4890f272`) prove Design closed, and the owner's
  instruction is the completion signal. I ticked Design on that evidence and annotated who did
  it. If the parallel session later wants to record something else there, this tick is the thing
  to reconcile.
- `brain_dialog.py` (985 lines) and `producer_dialog.py` (682) were NOT read end-to-end — their
  keyboards/states were greped instead. T5/T6 therefore carry executor notes naming the exact
  grep to run rather than a pinned line number for the keyboard-stripping path.
- Only T9's headline fixture and T15's structural asymmetry were probed live; T10's
  two-histories fixtures are NOT probe-proven red (they are new-behaviour assertions over an
  extended fold, not claims about existing behaviour). The plan states this in its §11 gate
  rather than implying every fixture was executed.
- The F2-67 residue («rejected never re-approved; the brain never dispatches — enforced by tool
  gating») is a CODE claim the design asserts without proof. Not assumed true: it is an explicit
  verify-and-close step (T14 step 7) that must answer with file:line evidence and add a
  drift-lock, or write the gate.
- Journaled to the selfheal DB this session: **0**. One estate observation was found (the global
  `python-testing-strategies` skill contradicts `.claude/rules/testing.md`) — it is a SHARED
  cross-project skill, outside this repo's doors, so it went to the owner as a proposal (plan
  §9) instead of a DB row. No other defect surfaced.
- The full suite was NOT run this session — Plan writes no production code. The only executions
  were the read-only RED probe and the path/cross-ref sweeps.

## Self-review (mandatory)
- **What I missed at first:** my initial reading of «`_both_doctors_flight` retires» would have
  retired the whole gate and silently opened the queen's flight before both doctors approved.
  F2-68 case-4 п.6 caught it on the re-read. Lesson recorded as clarify C2 — a design line that
  names a MECHANISM («the rare chain») must be read against the behaviour spec, not paraphrased.
- **What I did twice:** I read the list-side and card-side builders separately and only then
  saw they were the same rule twice. That duplication IS the finding (T9), but I spent a pass
  discovering what the design's own probe report already said («the manager-card concepts
  collide with live duplicate families»). Reading the probe report FIRST would have been faster.
- **What could be simpler:** the plan's §0.6 skill table has 18 rows because the skill demands
  a line per skill. Most rows are one clause. A shorter contract («list the READ ones + prove
  each SKIP») would carry the same evidence at half the width — proposed nowhere yet, noted here.
- **Where time leaked:** the session opened on a hand-off that said `NEXT: Design (in progress)`
  while the owner asked for the Plan, and on a checkout claimed by that still-live session. Both
  are coordination artefacts, not code — but they cost the first ~10 minutes. The hand-off tick
  above and this note are the repair.

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-24-conveyor-2-fix-5-plan.md` task by task, starting at T1.

## OUT of scope
Any `ai/**` brain edit (fix-6 + the Conveyor-5 polygon) · fix-6's case-bank application · the
«досдача»/re-take MECHANICS (Conveyors 3–4) · the Sonnet→Opus builder switch (F2-17,
Conveyor-5) · migrating potential-pipeline cards onto `libs.telegram.board_card` (recorded
non-reuse verdict) · the pre-existing repo-wide ruff/format debt · any deploy or merge to `main`.
