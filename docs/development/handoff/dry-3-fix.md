# Hand-off — dry-3-fix (repair the dry-3 read-side + deferred review findings)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3-fix".
**Design:** `docs/development/plans/2026-07-12-dry-3-fix-design-v2.md` (buildable spec,
32 rows) + `2026-07-12-dry-3-fix-design.md` (SEED — findings authority) + the dry-3
pair: `2026-07-11-dry-3-design.md` (mechanism spec) and `2026-07-09-dry-3-design.md`
(§OWNER DECISIONS, binding).
**Plan:** `docs/development/plans/2026-07-12-dry-3-fix-plan.md` (READ FIRST at Execute —
19 TDD tasks, self-verify PASS, coverage map for all 32 design rows)

## Checklist
- [x] Design · commit `fb669a15`
- [x] Plan · commit `5157b185`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Fix the dry-3 read-side: the symbol catalog is blind to methods of every non-service
class (541 dataclass + 135 Protocol methods invisible), plus ~25 verified findings across
gate blindness, probe quality, type design, tooling-internal DRY, docs/language policy
and test gaps. Fire patches shipped in dry-3 (`83ac52cf`); design v2 §3 = the 32-row
inventory; the plan maps every row to one of 19 TDD tasks.

## LOCKED decisions
- dry-3 §OWNER DECISIONS (seed 2026-07-09) remain binding.
- Fire patches (`83ac52cf`) stand; the ONE authorized supersession: 7b loses `--prune`
  (design §2.4) — check-BEFORE-shrink essence PRESERVED; the order test updates in the
  same task (plan T8).
- Owner forks (chat 2026-07-12): Q1 engine = walk ALL non-excluded classes, pydantic
  validators excluded by decorator final segment; Q2 prune OUT of the gate, `--check`
  reds on dead hatches, auto-shrink STAYS; Q3 `tests/tooling/` added to `testing.md` §1
  (rules edit AUTHORIZED — applied-sync); Q4 `tooling/dry/common/` = `paths.py · git.py
  · ratchet.py · generated.py`, composition, NO ABC.
- Design APPROVED 2026-07-12; **skill edits №19/№20 and the baseline merge №2 are
  AUTHORIZED — Execute does NOT re-ask.** Skill-edit procedure: apply per design →
  skill-creator validation → `/harden-skill` at phase end (№31).
- Merge = delete `tooling/dry/symbols/baseline.json` + `--snapshot`, ONE commit,
  baseline only (~1224 ids; record the EXACT count — plan T2).
- Registry/FEATURES get the gate `--check` determinism tooth ONLY — NO
  committed-freshness suite locks (pre-mortem correction; only shards get the suite
  lock, W1-aligned).
- Plan-level (self-verified, do not re-derive): the T1→T2 transient red (below) is BY
  DESIGN; `SourceModule` Protocol uses callable ATTRIBUTES (module implementers);
  `Defect.DEAD_HATCH` prints via `_DEFECT_PROSE`, dead hatches are NOT `Violation`s
  (no Symbol) — plan Clarify log #1–#11 is the authority.

## SCOPE of next step
Execute session: implement the plan task-by-task (T1→T19, topological order stated in
the plan's Task graph; cut line T16+T18 only if the phase runs fat — recommendation: do
not cut). Every task: RED → minimal impl → GREEN → ruff+mypy on changed files → commit.
Suite-green invariant with ONE documented exception (T1's single red, restored by T2
committed back-to-back).

## READ-FIRST
1. `docs/development/plans/2026-07-12-dry-3-fix-plan.md` — WHOLE doc; Global
   constraints + Clarify log + your current task. It carries exact fixture bodies,
   translation strings, repoint site lists, commands + expected outputs.
2. Design v2 §4.<row> when a task needs its rationale (each task cites its № rows).
3. `tooling/dry/check.sh` + `tooling/dry/symbols/check_new_symbols.py` — the two files
   most tasks touch.

## GOTCHAS
- **T1→T2 transient:** after T1, `test_no_new_undocumented_public_symbols` is RED with
  ≈642 ids until T2's merge commit — commit them BACK-TO-BACK, nothing in between; T1's
  commit message declares the transient (template in the plan).
- **C-locale test env (T13):** `LC_ALL=C` alone is FALSE-GREEN on Python 3.13 (PEP 538
  coercion) — the test MUST set `PYTHONCOERCECLOCALE=0 PYTHONUTF8=0 LC_ALL=C LANG=C`
  (proven live at Plan).
- griffe traps (all hit already): `try_relative_path=False`; `filepath`, never
  `relative_filepath`; decorated symbols record the FIRST decorator line (header-span
  helper exists); `Decorator.callable_path` resolves aliases (proven: `fv` →
  `pydantic.field_validator`) — the fallback catches `griffe.NameResolutionError` only.
- The T1 suite lock changes the daily workflow: ANY new public symbol reds the suite
  until shard regen rides the same commit — deliberate (W1-aligned); red message
  carries the regen command.
- The merge MUST go delete + `--snapshot`, never `--shrink` (blind-scan floor reds a
  0-vs-nonempty shrink anyway).
- `_Pair` → `Pair` touches 4 files (2 source + 2 TEST files) — the design said "both
  import sites"; the live grep found the tests too (plan clarify #3).
- `build_registry --check` cannot be fixture-tree tested (grimp needs importable real
  packages) — pure-compare unit + check.sh wiring assert instead (plan clarify #7).
- №25/26/27 top-up tests are GREEN PINS of shipped behaviour, not RED-first TDD — the
  plan labels them explicitly (T16 Step 7); do not force a false RED.
- `xdist_group` is BANNED (testing.md §1/§19) and inert under `--dist worksteal`.
- The hook `require-selfverify.sh` blocks combined stage+commit while plans/ docs are
  dirty — stage and commit in SEPARATE Bash calls (this session hit it again).
- Scan roots exclude `tooling/` — the probe/index never see tooling symbols; №16's
  duplication counts came from direct grep (pasted in the plan), do not expect probe
  confirmation.
- kpi.json rides work commits when the probe ran (lockfile behaviour, dry-3 grill #5) —
  runs 2→6 already committed with the Plan (`5157b185`).

## NOT DONE / residual (mandatory)
- Execute/Post-work not run — this session produced the plan only.
- №2 merge size is an ESTIMATE (~1224 = 582 + ~642) until T1 lands — T2 records the
  exact `--snapshot` count as the review artifact.
- Ruff D1 count re-measured live this session: 1668 (matches the dry-3 spike) — T15's
  band test computes both sides live anyway.
- The plan's fixture/test code is UNRUN by definition (RED-first at Execute); the
  RED/GREEN claims for NEW code paths rest on the live probes listed in the plan's
  RED-FIXTURES gate line, not on executed pytest.
- process-observations rows appended this session: 0 (honest zero — no new rule/skill
  defect observed; the superpowers:writing-plans "subagent execution" header conflicts
  with the project's no-subagents rule, but the project rule simply overrides — noted
  in the plan header, not a repo defect).
- /harden-skill × 6 still deferred to phase end (№31, Post-work obligation in the plan).

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-12-dry-3-fix-plan.md` T1→T19 (checkpoint commits per
task; merge commit T2 is owner-pre-authorized).

## OUT of scope
- No cycle re-gating / CLAUDE.md edits; the ONLY rules edit is the authorized
  `testing.md` §1 line (№29, plan T19 — applied-sync in the Execute hand-off).
- No semantic-search probe source (dry-4 owns it); no `griffe dump` adoption (§7).
- No mass hand-written docstrings for merged ids; no prod `libs/` edits
  (`empty_registry` rejected, design §4.15).
- The WA/obzvon/conveyor backlogs — untouched.
