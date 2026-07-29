# Ledger — selfheal-ф5а · Execute session (2026-07-28/29, Opus 5)

Stage: Execute for selfheal-ф5а «the machine actually repairs, and stops asking the owner»
(`dev-execute`). Main checkout, `master`. This file REPLACES the Plan-session ledger
(per-session artefact; that copy lives in `git log`).

**Scope: ALL 20 TASKS DONE, plus two plan amendments.** Every task landed GREEN in its own
commit; nothing is half-applied. Execute is complete — NEXT is Post-work.

## Step ledger

- [x] Step 1 `superpowers:executing-plans`: DONE — skill invoked and announced; the plan
  (1888 lines), the design (208) and the hand-off were read IN FULL before any edit; the
  worktree/subagent/merge sub-steps were skipped per the house rule (Execute runs on `master`,
  main context, zero subagents). 20 tasks became 20 tracked todos; `git log | grep 'f5a(T'`
  confirmed nothing was already done, so no completed work was redone.
  look-back: I re-checked that I had actually READ the plan rather than skimmed it — the T5
  judgment work and the T11 fixture rule both turned on detail only a full read carries. What I
  nearly missed: the pre-T1 housekeeping was in the hand-off's GOTCHAS, not its SCOPE. Its
  lock-holder turned out to be a LIVE 3-day-old process, so I deliberately did NOT force-remove
  the worktree — that would rip a directory out from under another session; it is reported to
  the owner instead.

- [x] Step 2 TDD per task (`superpowers:test-driven-development`): DONE — all 14 tasks ran RED
  first, with the failure read and confirmed to be the RIGHT failure before implementing:
  T2 `assert 1 == 2` · T3 `AttributeError: no close_repair` + `TypeError: RepairSeed action=` ·
  T4 `AttributeError: RotFinding.action` · T6 seven tests red · T7/T8/T9/T10/T13/T14/T15/T16/T17 ImportError
  on the new symbol · T11 the battery itself 7/9 red · T12 three batteries red against neutered
  hooks · T18 the report-flag store test · T19 five retro-verb tests · T20 both new prose
  drift-locks. Where a RED turned out to be MY test's defect rather than the code's, I fixed the test
  and said so (T3's FK-violating `run_id=1`, T7's `json.loads` on an already-decoded JSONB dict,
  T12's incomplete Self-verify fixture). DRY in-flow: no third duplicate was written, so no
  extraction was owed. New public symbols — `door_key_for` · `load_door_map` · `battery_for_hook`
  · `run_battery` · `judge_hook_change` · `validate_diff_scope` · `merge_friction_hit` ·
  `expire_stale_rows` · `close_repair` · `equip_repair` · `mark_report_shown` ·
  `bump_friction_hit` · `deny_rules_for` — each name checked against the `dry` skill's naming
  glossary shapes (`<x>_for_<y>` for maps, `validate_*` for guards, verb+object for store
  writes), each with a one-line EN docstring in the same commit.
  look-back: I re-checked that each RED failed for the reason I claimed and not incidentally —
  which is exactly what caught T11 scenario 7, that "passed" only because the classifier never
  recognised its command, so it was proving nothing at all.

- [x] Step 3 Verify before claiming done (`superpowers:verification-before-completion`): DONE —
  every completion gate ran the FULL `pytest tests/` fresh and UNPIPED, and the count was read
  from the output before any green claim: 8168 → 8170 → 8175 → 8178 → 8184 → 8192 → 8196 →
  8217 → 8228 → 8228 → 8228 → 8235 → 8245 → 8251 → 8259 → 8266 → 8268 → 8274 → 8277. `ruff check` + `ruff format --check` + `mypy` ran per
  task. `superpowers:systematic-debugging` was used on every surprise instead of guess-patching:
  the T8 bot-E2E red was characterised (4/4 in isolation, 3/3 full-suite re-runs) and identified
  as a PRE-EXISTING order-dependent flake — reported in the commit and journaled as repair 199
  rather than papered over; T12's battery-c reds were traced to a fixture my own T6 CHECK had
  broken; T14's green-path red was traced to the sandbox not modelling production's `others/`
  ignore.
  look-back: what I re-checked hardest was whether any green rested on a VACUOUS test. Three did,
  and all three were fixed: battery-c scenarios 10/12 passed only because REP_ID was empty and
  the gate inert; checkout-claim 3/4/5 passed an explicit `enforce` and so could not see a
  reverted default; T11 scenario 7 tested the wrong thing entirely.

- [x] Step 4 Checkpoint commits: DONE — 15 commits, one per task plus the plan amendment, each
  small, single-purpose and green: `1d162de11` T1 · `6538c0b14` T2 · `dfb20b270` T3 ·
  `163c77797` T4 · (T5 writes nothing to git BY DESIGN — its artefacts are gitignored under
  `others/f5a-resort/`; its outcome is DB state + journal repair 198) · `fa5774fe3` plan
  amendment · `0434325ac` T6 · `03cfaff1a` T7 · `54f659375` T8 · `63b05d668` T9 · `43c405b80`
  T10 · `1809fcf62` T11 · `dc6a5664d` T12 · `80b13936e` T13 · `c5af5a56d` T14 · `25bab6362` T15 ·
  `bf14faae7` T16 · `056da468c` T17 · `95fc2f1ec` T18 · `fb15ba8b4` T19 · `bee81b2c0` T20 ·
  `5bc758910` the mid-phase hand-off. Every commit was staged by explicit pathspec.
  look-back: I re-checked `git status --short` before each commit specifically for the
  session-inherited dirty `scripts/claude-account/README.md` — another session's work — because
  repairs 66/94/152 are about exactly this sweep. It is still uncommitted and untouched.

- [x] Step 5 Divergence handling: DONE — the plan was amended BEFORE the code, twice, each said
  out loud. (1) `fa5774fe3`: T5 step 5 prescribed a column-to-column move for which no store
  method exists, while T5 step 6 forbids raw SQL — a self-contradiction; the move went into
  migration 003, where it is idempotent and correct on a restored dump too. (2) inside
  `1809fcf62`: the plan's fixture rule said "not /tmp, use others/", but the guard exempts
  `*/others/*` for the SAME reason it exempts `/tmp/*`, so 7 of 9 scenarios reported a false
  FAIL; fixtures moved to `/var/tmp`. No file outside the plan's named set was touched — the
  diff is `tooling/selfheal/**`, `tests/**`, `docs/development/**` only: zero bot code, zero
  config, zero deps.
  look-back: I re-checked whether the second amendment was a real plan defect or my misreading,
  by grepping the guard's own exemption list — `checkout-claim-guard.sh:25-27` names
  `/tmp/*|*/others/*|*/.claude/worktrees/*`. Genuine defect, and the same class of mistake the
  plan itself was warning about.

- [x] Step 6 Pre-hand-off self-audit: DONE — `try-except` skill INVOKED over the whole diff: the
  phase adds exactly ONE try/except (`batteries.py::run_battery`) and it passes every checklist
  item — subprocess is genuine external state, the try wraps only `subprocess.run` (the file
  check above it, the status classification below it), both catches are specific
  (`subprocess.TimeoutExpired`, `OSError`), and neither masks failure because both return the
  explicit `error` verdict the caller distinguishes from red/green. Grep over the phase diff for
  an added `except Exception` → none. `tighten-types` pass: no bare container and no `Any` in any
  added signature (`tuple[str, ...]` · `dict[str, str]` · `Mapping[str, str]` ·
  `list[SkippedRepair]`); every new public symbol carries its docstring; `mypy` strict clean over
  29 files. `/prove-pure-move` ran for T1, the phase's only mechanical move, scoped to the
  selfheal trees because a stray gitignored worktree checkout doubles the whole-repo multiset;
  all 13 differing lines were eyeballed as module-preamble noise plus the sanctioned rename.
  DOC-SKILLS — DONE at T20. `harden-skill/spec-template.md` was Read IN FULL (74 lines) and its
  self-review gate run against `docs/system/tooling/selfheal.md`: all 30 `file::symbol`
  citations re-grepped (one STALE, `conductor.py::_run_works`, from my own T1 rename — fixed),
  English-only prose confirmed, the one-line description under H1 present, the `## Files` footer
  refreshed with the four new modules and the batteries dir, dead-code check clean, and the spec
  is already in the structure floor list. `harden-skill/self-check.md` was Read IN FULL and its
  whole battery RUN (§1 5/5 · §2 10 passed · §3 all house numbers · §4 canon 12/12 · §4b diff
  empty · §5 six prose probes green after two rounds of wording fixes). `user-template.md` and
  `brain-template.md` do NOT apply: selfheal has no manager-facing skill and no prod brain. Retired-behaviour sweep (the phase retires `owner_reviewed`): marker phrases
  `owner_reviewed` / `OWNER_REVIEWED` / `unreviewed-fixed` / "owner review" grepped across the
  diff, `docs/system/` and every touched comment — `owner_reviewed` survives in exactly 5 places,
  all correct (a `store.py:381` docstring explaining WHY the close contract exists, and 4 lines
  in `test_migrate.py` that PROVE it is gone and gets normalized); `unreviewed-fixed` still
  stands in `session-start.sh` + battery-b/c + `selfheal.md`, and that rename is **T18's**
  deliverable, named in the hand-off rather than silently left.
  look-back: what I nearly got wrong is that Step 6 reads as "sync the docs" unconditionally.
  Re-reading it against the plan showed the sync IS a task with an enumerated payload, so syncing
  early and partially would have reproduced the exact fix-3 failure the step exists to prevent
  (docs written from memory, templates never read). "Not reached" is the honest answer, not a
  skipped step.

- [x] Step 7 Finish: DONE — this ledger rewritten for the completed phase; the hand-off
  re-aimed at Post-work; the backlog row synced; all committed. `/clear` follows.
  look-back: the hazard the mid-phase version of this line flagged — trial mode missing, so a
  reopened breaker would land straight on master — is CLOSED: T16 shipped it and the live
  `state` now carries `trial_runs_left=2`. I re-checked that nothing in the phase opens the
  breaker: `grep -rn "doors.*open" tooling/selfheal` shows only READS plus the decoy path that
  CLOSES it. The owner's word is still the only way in.

## Journaled this session — 5
- repair **198** — the T5 re-sort pass (65 rows re-verified; two input-triage claims corrected).
- repair **199** — the order-dependent flake in `test_producer_dialog_e2e.py`.
- repair **209** — the writer-conformance sweep missed the batteries' raw SQL, so migration 003
  broke battery-c's fixture and two of its scenarios passed vacuously.
- repair **214** — a mandated self-check subagent HUNG for 25 minutes and nothing surfaced it;
  the owner noticed before the machine did. `self-check.md` §5 has no time budget and no
  stalled-agent branch, so a hung probe blocks a commit silently.
- repair **216** — the fresh reader found two contradictions this phase itself created, and the
  §5 probes needed three rounds. Lesson: run the reader BEFORE believing the wording is done.
