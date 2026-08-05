# Ledger — selfheal-f6-passport-leg · EXECUTE (2026-08-05)

Session model Opus 5 (1M context) — matches `agent-models.md` («Plan / Execute (code against ready
decisions) → Opus 5 + xhigh»); no mismatch to report. Ran in worktree
`.claude/worktrees/selfheal-f6-plan` (branch `worktree-selfheal-f6-plan`) because the main checkout
is still claimed by live session `18d6ce63` (PID 1736863 verified alive at session start) — the
worktree-isolation hook refuses any git command aimed at the shared checkout.

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the plan read IN FULL (1162 lines, two
  pages) plus the hand-off, then one todo per task (13 tasks, TaskCreate). Reviewed critically before
  starting: no blocking concerns — the one deliberate deviation (C1: a separate lane instead of
  `_attempt_repair`) is argued in the plan, and both spend steps are owner-authorized in the hand-off.
  `git log` checked for already-done work: the phase's only prior commits were Plan's own, so nothing
  was redone. Skipped the skill's worktree/subagent/merge sub-steps per house rules (already in a
  worktree; subagents forbidden at Execute; the Post-work chain owns merging).
  look-back: I re-checked whether the claiming session was actually alive rather than assuming a stale
  claim (`ps -p 1736863` → 2 days of uptime), because acting on a stale-claim assumption would have
  put two sessions in one index. I also confirmed the deferred External-API item (§4 B) BEFORE writing
  any retry code: httpx 0.28.1 exposes `httpx.TransportError` — the plan's one open ledger line, now
  closed.
- [x] Step 2: DONE — `superpowers:test-driven-development` invoked and followed for all 13 tasks: one
  failing test first, run, watched fail for the RIGHT reason, then minimal code, then the file green.
  Every RED is quoted in its commit. Domain skills read for the files touched — `try-except` and
  `tighten-types` at Step 6; `postgres-patterns`/`redis-patterns`/etc. were SKIPPED with the proof
  already recorded in the plan's §2 audit trail (no migration, no Redis in this tool). `context7` was
  not needed: no unfamiliar library entered the diff — the one new dependency surface (httpx/stamina)
  was probed live instead.
  DRY in-flow: no third duplicate was written. Two bodies were MOVED rather than copied when the
  second caller appeared — `rerun_probe` (conductor keeps a two-line delegate) and `parse_verdict`
  (now beside the `VERDICT_SCHEMA` it reads) — and the two prescription builders share one template.
  New public symbols carry one-line EN docstrings and were checked against the `dry` glossary
  (`is_home_skill` · `fetch_home_skill_repairs` · `build_fact_sheet` · `backup_skill` ·
  `home_estate_digest` · `changes_outside` · `run_home_skill_repairs` · `run_passport_audit` ·
  `run_home_content_fix` · `cluster_parked_findings` · `passport_audit_seed`).
  Repo-wide ratchet after the symbol-adding tasks: `tests/tooling/dry` + `test_rule_guards_drift.py`
  run at Task 9 → 673 passed.
  look-back: the RED I nearly accepted for the wrong reason was Task 4's «unreadable source» test — it
  passed on the FIRST run because this suite runs as ROOT and root ignores `chmod 0o000`. I replaced
  it with a dangling symlink, a failure root cannot bypass. Two more tests were fixed rather than the
  code when the code was right: the audit tests needed REAL skill dirs (the auditor's cwd IS the skill
  dir) and a REAL run row (`repairs.run_id` is a foreign key).
- [x] Step 3: DONE — every task's proving command run FRESH and FULL, unpiped, exit code read; done
  claimed only on that output. `superpowers:verification-before-completion` invoked. No proving command
  was read through a pipe. Failures went to root cause before any edit
  (`superpowers:systematic-debugging`): the live audit's exit-1 was diagnosed from the SESSION
  TRANSCRIPT — "API Error: Server error mid-response", an upstream 500, not my prompt or flags, which I
  proved by two cheap flag-isolation probes that both succeeded; the conductor's home-lane failure was
  root-caused to the witness digesting the REAL `~/.claude` because the conductor never passed its home
  dir (now `ConductorConfig.home_dir`, one value for the seeder and the witness).
  look-back: I checked that I was not editing a test to go green. Twice the test was genuinely wrong
  (root/chmod; a missing FK row) and I said so in the commit; once my assertion over-reached (I claimed
  a whole-estate restore after a lease escape, which the design cannot deliver) — I corrected the
  ASSERTION and wrote the limitation into the module docstring rather than quietly weakening the test.
  I also caught myself editing a fixture to contain the word the assertion wanted, and reverted it.
- [x] Step 4: DONE — 14 commits, one per green task plus a plan amendment, the self-audit cleanup and
  the gates. Every commit used an explicit pathspec of its own files; `git show --stat` read after the
  first commits to confirm nothing foreign rode along. New files were `git add`-ed then committed by
  pathspec.
  look-back: I verified the pathspec discipline actually held rather than trusting it — `git status`
  before each commit, and the two live-DB writes (the audit, the clustering) are DB rows, not files, so
  they could not ride a commit at all.
- [x] Step 5: DONE — two divergences found, and the PLAN was amended first, in its own commit, before
  the code: (a) `apache/kafka` publishes tags but no GitHub *releases* (`/releases/latest` is a
  permanent 404, proven by the live sheet), so its truth moved to endoflife.date — `67b6c4936`;
  (b) `build_home_fixer_launch`'s separate `skill_dir` parameter is gone, because 9 arguments trip
  ruff's PLR0913 and deriving the leased dir from the repair row makes the `--add-dir` lease
  structurally equal to the DECLARED artifact — amended in `39311dc08`. No file outside the plan's
  named set was touched except `docs/development/*` (the cycle's own deliverables).
  look-back: I asked whether each was really a plan defect or just my convenience. The kafka row is a
  fact the plan got wrong; the signature is a lint gate plus a safety improvement — both worth the
  amendment, neither worth silent drift.
- [x] Step 6: DONE — `try-except` and `tighten-types` run over the whole diff. `try-except` found one
  block worth narrowing (the fact sheet's parser LOOKUP moved out of its try — the only KeyError the
  block could raise by itself, and a missing kind is a bug to surface, not a subject to degrade); every
  other block was read and kept with its reason (filesystem `OSError`, `json.loads` as
  validation-as-parsing, the subprocess timeout, the deliberately best-effort escalation catch).
  `tighten-types` found `_stamp(outcome: object)` reading fields via `getattr(..., default)` — a
  silent-wrong-answer shape that would have recorded 0 tokens forever after a rename; it is
  `ClaudeOutcome` now. Suite re-run green, cleanups committed `5d6de2097`.
  NOT a mechanical-move phase, so `/prove-pure-move` does not apply.
  DOC SKILLS: `harden-skill/spec-template.md` READ IN FULL and its self-review gate run for
  `docs/system/tooling/selfheal.md` (Task 12, `d16d1e284`) — every cited symbol re-grepped, English-only
  verified, `## Files` footer + cross-links updated. `user-template.md` and `brain-template.md` do NOT
  apply: this phase ships no manager-facing surface and no prod brain (the machine has no Telegram
  surface and `ai/**` is untouched).
  RETIRED-BEHAVIOUR SWEEP: marker phrases listed and grepped across the diff, `docs/system/` and every
  touched file — `_GOVERNED_PREFIX` (0 hits outside the plan's own prose), `$10` as the run budget
  (0 hits left), `conductor::_parse_verdict` / `_rerun_probe` as implementations (both now delegates,
  0 stale prose), and «the six statuses» in the spec, which adding `decoy` had just made false → now
  «seven». 4 phrases swept, 1 hit fixed.
  look-back: the sweep is what caught the six/seven slip — I had introduced it MYSELF two edits
  earlier by adding `decoy` to the status list, which is exactly the class of thing a symbol-grep gate
  cannot see because the symbol was fine and only the prose counted wrong.
- [x] Step 7: DONE — all 13 tasks complete and the suite green. `uv run pytest tests/` → **9126 passed,
  7 skipped, 1 xfailed** (43.7s). `uv run mypy apps libs main.py` → Success, 661 files. `mypy tests/`
  → 27 errors, exactly the ceiling, not raised. `mypy tooling/selfheal` → Success, 35 files; ruff
  clean. `battery-c.sh` → ALL PASS. `home_estate --list` → the lane's next four rows, read-only.
  This ledger, the hand-off (`NEXT: Post-work`) and the backlog row are committed together.
  look-back: the full-suite gate earned its keep twice — it caught a raw `rglob` of mine that trips
  `test_no_raw_tree_walk_outside_helper_or_grandfather` (a per-file run would never have seen it), and
  it surfaced a lab-board failure that is NOT mine: it passes alone and on rerun, this phase touches
  nothing under `apps/lab`, and I recorded it as observed-once-not-reproducible rather than calling it
  a flake I had diagnosed.

## Post-close addendum (same stage) — the owner authorized the proof run

The owner read the 🟡 findings and said «запускай проверку переписанной инструкции». Two things came
out of it, both committed after the stage's own close:

- **A defect caught BEFORE spending** (`7e997c790`): the target skill had two open `skill_content_stale`
  rows, and `--audit` reused the first open home-lane row whatever its class — so the audit would have
  recorded its outcome on a fixer's work order and, on findings, closed that legitimate order
  `became_task`. `_ensure_audit_row` now reuses only a PASSPORT-class row. RED first, then 477 passed,
  both arms pinned.
- **The proof run PASSED all four criteria** (run 23 / repair 541, $0.86, 29 turns, 28 tool calls — up
  from 21 last time, consistent with an enumerate-then-check instruction). 4 findings instead of 3, and
  item 3 IS the previously missed `references/pytest-async.md:52-55` «REMOVED in 0.25+» — pinned better
  than the pilot's own note (real removal = pytest-asyncio 1.0.0, 2025-05-26, sourced to the changelog,
  plus the internal contradiction with SKILL.md). No passport stamped, no blanket claim, every finding
  carrying a live source. Journal repair 540 closed with that evidence.

look-back: I checked the row the CLI would attach to BEFORE running rather than after — the one habit
that turned a would-be corrupted work order into a pre-spend fix. What I got wrong earlier and would
do differently: the first version of `--audit` was written to "find any open row for this path", which
reads fine until you notice that a skill normally has BOTH kinds of row at once.

