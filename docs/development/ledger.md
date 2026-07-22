# Ledger — selfheal-ф4 (Saturday) · Execute session (2026-07-22)

Stage: Execute. Plan: `docs/development/plans/2026-07-22-selfheal-f4-plan.md`.
Commit range: `2d2ccc09..2ac07b10` (13 commits — one per task, plus the self-audit).
(The Plan session's own ledger is in git history at `4253c1a9`.)

## Step ledger

- [x] Step 1 (start · `superpowers:executing-plans`): DONE — plan read end to end (877
  lines incl. Clarify 1–17 + Norms), hand-off GOTCHAS read, one todo per task T1–T13;
  `git log` checked for already-done work (none — Execute had not started; the newest
  ф4 commits were plan/hand-off/owner-word docs). House-rule overrides applied: no
  worktree, no subagents, all work on `master`.
  look-back: re-checked that the NEXT line really said Execute before writing any code —
  this session was opened asking for Post-work, and the hand-off disproved it. Did I call
  everything? The skill's worktree/subagent/merge sub-steps were deliberately skipped per
  the project's house rules, not forgotten.
- [x] Step 2 (per task · TDD): DONE — RED→GREEN→REFACTOR on all 13 tasks, RED observed
  live for each: T1 six `AttributeError`s · T2/T3/T5/T6 `ModuleNotFoundError` · T4
  `ImportError` · T7 renamed-symbol `AttributeError` + limits `AttributeError` · T10 the
  guard's 12 live offenders · T11 the exact 3 mypy errors at `:30/:77/:57`. T8's RED was
  observed POST-HOC (module moved aside → ImportError → restored) because its tests were
  written before the module but first run after it — stated here rather than claimed
  clean. Domain skills read per the plan's §2 list.
  look-back: what did I miss — the RED observation on T8 slipped and had to be
  reconstructed; cheap to fix, but the habit broke exactly once. Nothing was written to
  make a test pass: two test-side corrections were made (checker DB fixtures were
  newborn-in-grace; conductor "total silence" assertions predated a free
  `claude --version` call) and both were NARROWED to what the code actually guarantees,
  never weakened to accommodate the code.
- [x] Step 3 (verify before done): DONE — every task's proving command run FRESH and
  UNPIPED with exit codes read. Final gate: `uv run pytest tests/` → 7633 passed,
  1 xfailed, exit 0 · `uv run mypy tooling/selfheal/` → 26 files clean, exit 0 ·
  `ruff check` over the phase's changed `.py` files → clean, exit 0. Live smokes: T2
  journal insert→duplicate→delete against the real DB · T4 11 plugins, CLI 2.1.217, 191
  memory files · T9 a full no-LLM Saturday pass (run 2 `completed`: 144 estate rows, 12
  packages, 191 memories, 2 drift proposals, 73 sessions mined, 872 KB dump) · T10 live
  migration of 59 rows.
  look-back: `set -o pipefail` used on the final gate so a `| tail` could not report its
  own exit code (the `bb03c631` trap). Re-checked that every "green" claim in this ledger
  has its command output behind it.
- [x] Step 4 (checkpoint commits): DONE — one commit per task, `2d2ccc09` … `2ac07b10`.
  look-back: caught myself using `git add -u` on T7, which swept three UNRELATED dirty
  files (conveyor-5 case bank, dry-4 brief, kpi.json) into the commit. Found it by reading
  `git show --stat`, undone with `reset --soft` and re-committed clean as `2fad888f`, and
  journaled as repair 66 (same class as retro18-p8). Every later commit is path-scoped and
  those three files remain untouched in the working tree — they are not this phase's.
- [x] Step 5 (divergence / scope): DONE — three divergences, each handled openly, none
  silent. (a) The plan's 9-kwarg `record_package_update` breaks ruff's PLR0913 house cap;
  resolved with the codebase's own established `# noqa: PLR0913 — plan-pinned seam
  signature` idiom (precedent: `libs/doctor_link`, `libs/flows/observer_proposals.py`)
  rather than amending the plan. (b) The `claude_shim` fixture moved from
  `engine/conftest.py` up to the shared selfheal conftest so T4 could reuse it — test
  infra the plan implied but did not spell out. (c) `default_project_dirs()` gained an
  override argument: the conductor's miner leg scanned the REAL `~/.claude/projects`
  regardless of injected config, which made tests touch live data. Owner-governed edits
  (CLAUDE.md, `/process-retro`, dev-post-work, dev-hand-off, harden self-check) touched
  ONLY the lines design §I + Clarify 1/2 enumerate; listed as applied-sync in the
  hand-off's owner block.
  look-back: no file outside the plan's named set was touched except those three, and each
  is recorded here rather than left to be discovered in a diff.
- [x] Step 6 (pre-hand-off self-audit): DONE — `try-except` over the whole ф4 diff:
  narrowed `read_installed_plugins` (it caught `KeyError`/`TypeError` around its own shape
  access — real by-catch risk) and split the DB dump's `mkdir` from its `pg_dump` so each
  failure names itself; the conductor's three `except Exception` guards were KEPT
  deliberately (documented batch/close-out boundaries that log and continue).
  `tighten-types`: `artifacts.rot_speed` was a bare `str | None` against a closed CHECK
  set → now the `RotSpeedName` Literal with a narrowing read at the DB boundary. Both
  re-verified green (`2ac07b10`).
  DOC SKILLS INVOKED: `harden-skill/spec-template.md` — Read IN FULL, build procedure §1–6
  followed, self-review gate run (every cited `file·symbol` re-grepped by script → "ALL
  CITATIONS RESOLVE"; English-only checked programmatically; H1 + description line
  present) → synced `docs/system/tooling/selfheal.md` (NEW). `user-template.md` and
  `brain-template.md` are N/A with mechanical proof: ф4 changed no `apps/**` and no
  `ai/**` path in its commit range, so there is no manager-facing surface and no brain.
  `/prove-pure-move` N/A — a logic-changing phase, not a mechanical move.
  look-back: the spec is the one artifact with no test proving its content true, so I
  added two floor locks (`test_tooling_specs_present_and_substantive`,
  `test_selfheal_spec_carries_the_owner_section`) — the FEATURES index scans only
  `apps/`+`libs/`, so `docs/system/tooling/` would otherwise carry no guard at all.
- [x] Step 7 (finish): DONE — this ledger, then the hand-off set to `NEXT: Post-work`
  with the ф4 checklist ticked and the backlog row synced, committed together.
  look-back: re-checked the 13 task commits against the plan's task graph (all present,
  in dependency order); confirmed the three pre-existing dirty docs are still unstaged;
  confirmed `tooling/selfheal/backups/` is still gitignored and untracked after the live
  dump wrote into it.

## Evidence appendix

- **Timer (Clarify 16, verify-only):** `diff` of repo unit vs `/etc/systemd/system/` —
  EMPTY for both `.timer` and `.service`; `systemctl list-timers` → next run
  Sat 2026-07-25 00:02 UTC (= 03:00 Kyiv). The `--skip-retro` → `--skip-works` rename is
  safe: the installed ExecStart passes no skip flag.
- **Dead-file sweep:** `grep -rn process_retro_weekly tooling/ tests/` → empty;
  `test_no_references_to_dead_accumulators` green and RED-proven non-vacuous (a planted
  reference in `journal.py` made it fail; removed afterwards).
- **Live DB after the phase:** 59 `obs-md-*` rows migrated, repair 66 journaled from this
  session, run 2 `completed`, dump `selfheal-2026-07-22.sql.gz` written.
