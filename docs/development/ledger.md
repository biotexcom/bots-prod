# Ledger — selfheal-hook-shadow PLAN (2026-08-12)

Session: main context only; ZERO subagents (`process.md` forbids them for Plan work, and no
Plan exception exists). Plan doc:
`docs/development/plans/2026-08-12-selfheal-hook-shadow-plan.md`.
Design read in full: `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md`.

## Step ledger

- [x] Step 1 (Read everything): DONE — read IN FULL, by hand: the design doc; `CLAUDE.md`;
  `.claude/rules/process.md`; `docs/system/tooling/selfheal.md` (521 lines); the engine seams
  `hook_repair.py` · `batteries.py` · `worktrees.py` · `repair_queue.py` · `limits.py` ·
  `launchers.py` (1002) · `conductor.py` (1426) · `interlocks.py` · `store.py` (744) ·
  `retro.py` · `checker.py` (head) · `model.py` · `seed_estate.py` · `scheduler.py` (head);
  every one of the 12 decision hooks plus `lib-checkout-claim.sh`, `lib-config-sha.sh`,
  `session-start.sh`, `commit-ledger-gate.sh`; `.claude/settings.json` (the whole wiring);
  `manifest.json`; `battery-git-guards.sh` + `battery-checkout-claim.sh` in full and
  `battery-c.sh`'s structure; `tests/test_selfheal_guards.py` (671) ·
  `tests/test_hook_wiring_drift.py` · `tests/boundary_helpers.py` ·
  `tests/tooling/selfheal/conftest.py` · `test_migrate.py` · `test_model_sql_sync.py` ·
  `engine/test_limits.py` · `engine/test_hook_repair.py`; migrations 005/006/007 +
  `db/migrate.py`; `harden-skill/hooks.md` + `spec-template.md`. LIVE DB read via
  `psql -d selfheal`: the 11 `state` rows (doors=open, every per-kind door, trial_runs_left=0)
  and the three pilot rows 457/719/776 IN FULL including their verdict texts.
  look-back: I re-checked what I had NOT read before calling this done — `works.py`,
  `home_estate.py`, `decoys.py`, `janitor.py`, `miner.py` and `packages.py` were only
  grepped, not read; each was then proven irrelevant by a targeted grep for the status
  literals and lane predicates this phase moves, and that limit is stated rather than hidden.
- [x] Step 2 (Skill checklist + audit trail): DONE — audit trail written into the plan's §1.
  READ IN FULL: `python-idioms` · `error-handling-patterns` · `structured-logging` ·
  `python-testing-strategies` (the four always-read) · `python-layered-architecture` ·
  `python-design-patterns` · `async-python-patterns` · `postgres-patterns` · `test-quality`
  (the File-Map matches for a new module / new abstractions / async engine leg / a migration
  / real business logic) · `dry` SKILL.md + all 14 `cards-*.md` shards +
  `docs/system/dry-registry.md` · `harden-skill/hooks.md` + `spec-template.md`.
  SKIPPED with proof, each grep RUN not assumed: `telegram-features`,
  `mock-telegram-server`, `telegram-webapp`, `fastapi-patterns`, `redis-patterns` (the greps
  return hits, and every hit was classified as a skill NAME, a `versions.py` fact-sheet
  subject, prose inside a `seed_repairs.py` evidence string, or a gitignored
  `tooling/selfheal/backups/**` home-skill snapshot — never an import or a call);
  `docker-patterns`/`docker-networking-images` (no deployment artifact);
  `python-performance` (the one hot path is bash and was MEASURED, not reasoned about);
  every webapp/frontend skill (no frontend file); `tighten-types`/`try-except` (Execute-time
  audit skills by dev-plan §2's own words).
  look-back: my first draft wrote «grep empty» for the aiogram/redis skips; running the
  greps showed 20 and 124 hits. The claim was rewritten to classify the hits instead of
  waving them away — a skip proof that is false is worse than no skip proof.
- [x] Step 3 (Best solution + codebase study): DONE — External-API ledger has NO rows to
  fill: the phase adds no library, no SDK and no external API; every dependency is in-repo
  or a POSIX binary, and each was proven PRESENT on this machine 2026-08-12 (`timeout`,
  `flock`, `jq`, `sha256sum`, `stat`, `awk`, bash 5.3.9, `getconf PIPE_BUF /` = 4096,
  `git rev-parse --path-format=absolute --git-common-dir` verified to return the MAIN `.git`
  from both a checkout and a linked worktree via a throwaway repo). Deps verified · source:
  coreutils/util-linux/jq/git binaries · `command -v` + a live worktree probe on this host;
  Claude Code hook semantics (stdin JSON, exit 2 blocks, the 5 s wire timeout,
  `$CLAUDE_PROJECT_DIR`, the `systemMessage` stdout shape) · the repo's own working hooks +
  `.claude/settings.json` + `harden-skill/hooks.md`, never memory. CONSUMER-SHAPE PROBE for
  the one genuinely new surface (a sourced dispatcher lib re-executing its own hook): a full
  working prototype was built in the scratchpad and driven with real JSON payloads —
  agreement, declared divergence, undeclared divergence, timeout, skip-env and the `set -e`
  fall-through all exercised end to end. Reuse: composed `judge_hook_change`, `run_battery`,
  `restamp_config_manifest`, `validate_diff_scope`, `grant_roots`, `conflict_paths`,
  `SelfhealStore`, the `_FRESHNESS_LINE` block pattern and the `lib-checkout-claim.sh` estate
  pattern; built new only `lib-hook-shadow.sh`, `shadow_bundle.py`, `shadow.py`,
  `battery-shadow.sh`. Catalog ledger line written into §1 (14 shards named, symbol shards
  ruled out with their reason, the two nearest components named with why neither is reusable).
  look-back: the prototype is what turned two design assumptions into measurements — without
  running it I would have shipped the `$(dirname)` stanza (a 99 ms tax per Bash tool call)
  and the `&&`-without-`|| true` form (a gate that silently stops gating under `set -e`).
- [x] Step 4 (Re-review the design): DONE — 16 gaps found and closed in the plan's §3
  Clarify log, nothing left open. The load-bearing ones: the decision-hook set is 12 not 13
  (C1); the reroute must be gated on the manifest flag or the out-of-scope hooks become
  unrepairable (C2); a battery scenario asserting new behaviour would make
  `settle_landed_hook` revert the install and the weekly sweep open a red row, so every
  changed-behaviour scenario is a TAG PIN (C4); the design's own §4.11 battery probes are
  ALREADY GREEN and would park all three pilots as vacuous (C5); the write gate would block
  every shadow fixer on its first write (C6); the Saturday leg as placed would commit to
  master with the doors closed (C10). I did NOT return to Design: none of these contradicts
  a design DECISION — each is a detail the design left to Plan or a placement the design's
  own laws already decide.
  look-back: C4 and C5 are the two I nearly missed, and both surfaced only because I ran the
  batteries and traced `settle_landed_hook` against the enforce swap instead of reading the
  design's §4 as self-consistent. Re-reviewing a design means executing its claims, not
  re-reading them.
- [x] Step 5 (Write the plan): DONE — `superpowers:writing-plans` applied for task structure,
  bite-sized TDD steps and the No-Placeholders discipline; this cycle's overrides honoured
  (path `docs/development/plans/2026-08-12-selfheal-hook-shadow-plan.md`, no superpowers
  executor header, NO end-of-plan question — the Plan stage asks the owner nothing).
  17 tasks, each with exact files, interfaces, TDD steps, run commands, a Definition of Done
  and a rollback where it can break something live; Context briefing, Norms & Safeguards
  (9 numbered invariants, each mapped to the task step that realizes it), the Clarify log,
  the task graph, the spec-coverage map (22 rows, no orphan either way), the knowledge-sync
  task (T16 step 4, naming `spec-template.md` explicitly) and the test scope with a measured
  baseline. look-back: I checked the plan for placeholders by grepping my own draft for
  «TBD», «etc.», «handle errors» — none; the two prompt blocks and the two bash snippets are
  given verbatim rather than described.
- [x] Step 6 (Self-verify the written plan): DONE — the `## Self-verify (gate — Plan)` block
  is complete, every item PASS or N/A, all eight named gates present. Findings FOUND AND
  FIXED during the pass, all four by running the check instead of asserting it:
  (1) the LINT-FORECAST carried INVENTED ruff counters and an extraction justified by a cap
  breach that does not exist — replaced with measured numbers (`_run_workload` 34 st / 6 br,
  not 44 / 11) and the extraction's rationale corrected to the real one;
  (2) the BLAST-GREP claimed the size ratchets bind this phase — they scan
  `SCAN_ROOTS = ("apps","libs")` only (`tooling/dry/common/paths.py:6`) and reach NONE of its
  files, which is also why the 1426-line `conductor.py` is neither red nor allowlisted; the
  1000-line cap was restated as the house norm it actually is;
  (3) the DI blast-grep's «grep empty» was false — the two hits are prose inside
  `seed_repairs.py:228,292`, so the N/A verdict holds but its proof was rewritten;
  (4) the property-test sweep named 2 files where the grep returns 7, and one of the missed
  ones (`test_checker.py`) is a file T4 edits — both now carry their own step.
  PATH-PIN was swept mechanically (48 paths, zero missing) and all 10 cited guard-test names
  were resolved to their files; the ⚠️ warn-message claim was checked against
  `sanitize.find_invisible` (returns `()`).
  look-back: what I missed on the first pass was uniform in shape — I wrote evidence-shaped
  sentences without running the evidence. The fix was not more care but more commands; every
  number now in the plan came out of a terminal on 2026-08-12.
- [x] Step 7 (Test scope): DONE — `uv run pytest tests/` is the plan's one command
  (`testing.md` §1), plus the estate's own battery sweep after any hook edit. BASELINE
  MEASURED on the clean tree at HEAD `0a0520bd7` and written into the plan's §8 so no later
  session mistakes it for its own damage: 1 failed / 9851 passed / 7 skipped / 1 xfailed in
  80 s, the failure being the pre-existing `test_skill_size_drift` (dev-plan's own SKILL.md
  is 284 lines vs the 250 cap); `battery-b` red on scenario 4 while the other six batteries
  pass; `mypy tests/` at exactly 26 of a 26 ceiling, so this phase's test files have ZERO
  headroom. look-back: I nearly wrote «all 7 batteries green» from having run only two of
  them — running the remaining five is what found the battery-b rot.
- [x] Step 8 (Finish): DONE — the Self-verify block is present and complete; this ledger is
  written and `git add`ed into the finish commit; the hand-off is updated to `NEXT: Execute`
  via `dev-hand-off`; the backlog row is updated; the finish commit is pre-authorized.
  No rule, no `CLAUDE.md` and no skill file was edited this session (the §4.10 rule edits are
  Execute work, T16), so no zero-context wording reader is due — checked against the door
  contract before skipping it, exactly as the Design ledger did.
  look-back: two estate defects tripped over during the baseline run were journaled rather
  than walked past or silently fixed — repair 815 (dev-plan's SKILL.md over the house cap)
  and repair 817 (battery-b scenario 4 rotted when require-harden-marker gained its `form:`
  check, diagnosis proven both ways by probe). Neither was fixed on the spot: 815's target is
  the skill this very stage was executing, and a Plan session ships no code.
</content>
