# Hand-off — selfheal-f6-passport-leg (the engine's passport leg)

**Backlog row:** `docs/development/backlog.md` → selfheal → "selfheal-f6-leg".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — the f6 row
line 358 + the Cycle policy line 363 + the D-mechanics; NO new design is written — owner-locked).
**Plan:** `docs/development/plans/2026-08-05-selfheal-f6-passport-leg-plan.md`

## Checklist
- [x] Design · bootstrap design, owner-approved 2026-07-21 (serves all nine phases)
- [x] Plan · commit `2ccad1830`
- [x] Execute · commit `7e997c790` (16 commits, `9f083dabf`..`7e997c790`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The SECOND half of bootstrap phase f6. The first half was done by hand (the 2026-08-04/05 pilot):
all 27 global skills audited, 14 passports stamped, the stale ones filed as `proposal` rows. This
phase taught the ENGINE to carry that work itself — so Saturday can re-audit skills whose passports
rot and fix stale-skill findings without a human session. Execute is COMPLETE: the home lane exists,
is wired into the conductor, and its queue is loaded.

## LOCKED decisions (owner + pilot facts — never re-litigate)
- A passport repair's SUCCESS is a DB stamp + findings rows, NO git commit. Shipped: a home repair
  records `status='fixed'` with `commit_sha IS NULL`, and `repair_fixer_made_no_commit` never sees it.
- Global skills live OUTSIDE the repo (`~/.claude/skills`); delivery and rollback are FILE BACKUPS.
- A content fix still faces a fresh zero-context verifier. Shipped: `build_verifier_launch` reused
  verbatim, judging a backup diff.
- A skill with stale claims gets NO passport stamp (owner 2026-08-04). Shipped: the CONDUCTOR decides
  from the findings array; a `clean` verdict carrying findings is treated as stale.
- The current-versions list is built DETERMINISTICALLY, never by an agent.
- Auditor/fixer prompts FORBID blanket claims that cover unverified lines.
- The machine never modifies `tooling/selfheal` itself (verify-the-verifier).
- The locked OUTCOME is honoured in a separate LANE, not inside `_attempt_repair` (plan §3 C1).
- Audits and content fixes are BOTH doors-gated; a read-only manual CLI exists for owner-driven audits.
- **OWNER 2026-08-05 — BOTH home-lane caps are his numbers**: `home_skill_repairs_per_run = 4`,
  `home_skill_budget_usd = 8.0`. They live in the OWNER-FROZEN block of `limits.py` with the date in
  the comment and their own drift-lock (`test_owner_set_home_lane_caps`). Changing either needs his word.
- **OWNER 2026-08-05 — TWO live audits were authorized and both are SPENT** (Task 7's, then the
  re-run that proved the rewritten prompt). Any further live audit needs his word again
  (`feedback_launch_word_is_single_use`).
- **NEW at Execute — the witness DETECTS a lease escape, it cannot UNDO one.** Only the leased skill is
  snapshotted, so an escaped write stays on disk for a human; the lane restores the skill, fails the
  attempt, logs ERROR and queues an URGENT row naming the paths. Undoing it would mean snapshotting the
  whole home estate per attempt — deliberately not done. Stated in the module docstring, the spec, and
  pinned by `test_a_write_outside_the_leased_skill_restores_and_opens_an_urgent_finding`.

## SCOPE of next step (Post-work)
Review the phase's 16 commits (`9f083dabf`..`7e997c790`) per `dev-post-work`: the reviewer fan-out over
the whole diff, then the merge chain. New files: `tooling/selfheal/versions.py` ·
`tooling/selfheal/home_files.py` · `tooling/selfheal/engine/home_estate.py` ·
`tooling/selfheal/seed_passport_findings.py` + five test modules. Edited: `engine/repair_queue.py` ·
`engine/limits.py` · `engine/conductor.py` · `engine/launchers.py` · `engine/worktrees.py` ·
`checker.py` · `tests/tooling/selfheal/conftest.py` · `tests/test_rule_guards_drift.py` ·
`docs/system/tooling/selfheal.md`. No DB migration, no rule edit, no new door.

## READ-FIRST
1. `docs/development/ledger.md` — this stage's step ledger; every claim carries its evidence.
2. `tooling/selfheal/engine/home_estate.py` — the lane, both branches, and the honest-limit docstring.
3. `docs/system/tooling/selfheal.md` §«The home lane» — the shipped spec, synced at Task 12.
4. The plan's §5 Task 7 step 5 — the four things a live audit must show; the first run failed the
   fourth, the re-run passed all four.
5. `tooling/selfheal/engine/launchers.py::_AUDIT_METHOD` — the prompt wording rewritten after that
   miss and then proven live (run 23). Its unit test pins the WORDS; only that run pins the behaviour.

## GOTCHAS
- **The Execute commits are NOT on `master`.** They live on `worktree-selfheal-f6-plan`; the main
  checkout is still claimed by live session `18d6ce63` (verified alive). See NOT DONE for the exact
  merge + cleanup commands.
- **`state.doors` is OPEN and the home queue is now LOADED (15 rows).** A `conductor --run-type manual`
  pass is therefore a PRODUCTION run that will spend money on real skills. To inspect wiring use the
  read-only `uv run python -m tooling.selfheal.engine.home_estate --list`.
- The lane takes 4 rows a run; `--list` currently shows 523, 525, 526, 527.
- **Three open rows exist for `python-testing-strategies`** (523 and 542 from the two live audits,
  532 from the clustering) carrying overlapping-but-not-identical claims: 523 has the first audit's 3,
  542 has the second audit's 4 (the same 3 plus the event_loop one), 532 has repair 508's event_loop
  note. The lease serialises them and the prescription explicitly permits an already-correct item, so
  a later row simply reports "already fixed" — correct, not a duplicate. If you want fewer paid
  sessions, close 523 and 532 as obsolete in favour of 542, which supersedes both; do not just delete
  them without reading all three.
- The GitHub releases API allows 60 unauthenticated requests/hour; the sheet makes 15 and is built ONCE
  per run, only when the home queue is non-empty.
- `--safe-mode` on the auditor would drop the context7 MCP tools it needs — the verifier uses it, the
  auditor must not.
- The audit's `verdict` word is NOT the gate: the conductor stamps only when the findings array is empty.
- Machine runs on the ruslan account: `CLAUDE_CONFIG_DIR=/root/.claude-accounts/ruslan/rundir`.
- **The suite runs as ROOT**, which ignores `chmod` bits — a permission-based test proves nothing here.
  Use a dangling symlink (or similar) to force a real filesystem failure.
- A raw tree walk (`rglob`/`os.walk`) in a test file trips
  `test_no_raw_tree_walk_outside_helper_or_grandfather` — use `tests.boundary_helpers.iter_repo_files`
  or avoid the walk (I used `shutil.rmtree`).
- Parked row 232 (docs/system translation) is NOT this phase — owner: it waits for f8/f9.

## NOT DONE / residual (mandatory)
- **The Execute commits are not on `master`.** From `/root/clinic-bot`, once the claim is free:
  `git merge --ff-only worktree-selfheal-f6-plan`, then
  `git worktree remove .claude/worktrees/selfheal-f6-plan` and
  `git branch -d worktree-selfheal-f6-plan`.
- ~~The rewritten audit prompt is NOT proven live.~~ **RESOLVED — the owner authorized the re-run and
  it PASSED all four criteria** (2026-08-05, run 23 / repair 541, $0.86, 29 turns). On the same skill
  the rewritten prompt found 4 findings instead of 3, and one of them IS the previously missed claim
  (`references/pytest-async.md:52-55`, «REMOVED in 0.25+») — pinned better than the pilot's own note,
  with the real removal version (pytest-asyncio 1.0.0, 2025-05-26) sourced to the changelog and the
  internal contradiction with SKILL.md flagged. No passport stamped, no blanket claim, every finding
  sourced. Journal repair 540 closed with that evidence; the corrections ride repair 542.
- **The lane has never run end-to-end against a REAL skill.** Every branch is proven on the `claude`
  shim, a real worktree and a real filesystem; the only live LLM evidence is the one audit above. The
  first real content fix will happen on a Saturday run or an owner-ordered manual pass.
- The first attempt of the first authorized live audit died on an upstream "API Error: Server error
  mid-response" (84s, zero output tokens, $0.17, no evidence produced). It was retried ONCE unchanged.
  If the owner considers a retry to have consumed a second authorization, say so — I judged an
  upstream 500 to mean the authorized audit had not happened yet. (Raised in chat; he then authorized
  the third run explicitly, so nothing is outstanding.) Live spend this phase: $1.61 over three audit
  sessions ($0.17 dead + $0.58 + $0.86).
- **The fact sheet degrades under a rate limit, and this phase saw it live.** The third audit's sheet
  read only 27 of 42 subjects: 15 GitHub rows came back `unknown — HTTP 403: rate-limited`, because
  three sheet builds in ~45 minutes exceeded GitHub's 60/hour unauthenticated cap. The degrade path
  behaved exactly as designed — explicit `unknown` rows, no crash, and the audit's findings were
  unaffected (none of them depended on a GitHub row). In production the sheet is built ONCE per run
  (15 GitHub calls), so this is an artifact of testing three times in an hour, not a production risk.
  Worth knowing before anyone runs several manual audits back to back.
- `tests/apps/lab/services/test_board_service.py::test_open_after_sweep_rebuilds_and_marks_restored`
  failed once in a full run and passed alone + on rerun with no code change. NOT diagnosed, NOT this
  phase's code (nothing under `apps/lab` was touched). Journaled: repair 539.
- The retroactive fresh-eyes review of the accumulated `tooling/selfheal` engine work + a full spec sync
  was PROPOSED to the owner 2026-08-05 but not ordered — still not part of this phase.
- `mypy tests/` sits at exactly the ceiling (27), not raised and not lowered.
- process-observations journaled this session: **2** (repair 539 — still open, the intermittent
  lab-board test; repair 540 — CLOSED, the audit-prompt recall gap, proven fixed by the re-run).

## Self-review (mandatory)
- **MISSED, then caught by the gate:** I wrote a raw `rglob` in a test and only the FULL-suite run
  found it (`test_no_raw_tree_walk_outside_helper_or_grandfather`). A per-file loop would have shipped
  it. Habit worth keeping: the canonical full run is not a formality at the end — it is the only place
  repo-wide drift guards fire.
- **MISSED, then caught:** I introduced a self-inflicted lie in the spec — adding `decoy` to the status
  list made the neighbouring sentence «the six statuses above» false. The retired-behaviour sweep is
  what caught it, and only because I grepped PROSE phrases, not just symbols. A symbol re-grep would
  have passed it clean.
- **DID TWICE:** I read `conductor.py`'s verify/land path twice — once to mirror it in the fix branch,
  once to move `_rerun_probe`/`_parse_verdict`. One pass noting "what does the repo lane own that the
  home lane needs" would have produced both answers at once.
- **SIMPLER:** `build_home_fixer_launch` started with a separate `skill_dir` parameter. Deriving it
  from `repair.artifact_path` removed an argument, satisfied PLR0913, AND made the lease structurally
  equal to the declared artifact — the smaller signature was also the safer one.
- **TIME LEAK:** ~15 minutes went into diagnosing the live audit's exit-1 by re-probing flags before I
  thought to read the SESSION TRANSCRIPT, which named the cause in one line ("API Error: Server error
  mid-response"). Next time a `claude -p` subprocess fails: read its transcript first, probe second.

## NEXT
Post-work — invoke `dev-post-work` → review the 16 Execute commits
(`9f083dabf`..`7e997c790`), then the merge chain. Session model per
`.claude/rules/agent-models.md`: Fable + ultracode (writer ≠ reviewer).

## OUT of scope
- f7–f9 (skills merge, specs migration, user-behavior reform) — later phases, same design.
- Hand-fixing skill contents by hand (live-session work under the owner's per-case "go").
- Repo skills (`.claude/skills/*`) — the home lane is scoped to out-of-repo skill artifacts.
- Any deploy; prod untouched.
