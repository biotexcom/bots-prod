# Ledger — selfheal-engine-hardening EXECUTE (2026-08-11)

Plan doc: `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md` (commit `23371372b`,
owner ruling `a29a8a99e`).
Design: `docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md` (commit `ee25a8030`).
Session: interactive, main context only. ONE subagent dispatch, the sanctioned zero-context
rule-wording reader at T14 (`process.md` EXCEPTIONS) — no other agent touched this phase's work.
Commits: `8f5ebd21f` … `ed5715af6` (16 commits, one per task plus the two door-contract rule
commits and the self-audit cleanup).

## Step ledger

- [x] Step 1 (executing-plans — load + review + todos): DONE — plan read IN FULL (1476 lines,
  two reads), design §1–§7 read in full, then the code each task lands in: `conductor.py`,
  `store.py`, `claude_proc.py`, `interlocks.py`, `repair_queue.py`, `launchers.py`,
  `home_estate.py`, `worktrees.py`, `checker.py`, `retro.py`, `tests/tooling/selfheal/conftest.py`.
  16 todos created, one per task, worked in the plan's dependency order. `git log` checked
  first — no task was already done. look-back: I re-checked the plan's §5 task graph before
  each commit, and the one place I deviated from the ORDER (running T15's spec sync while the
  T14 wording reader was still out) touched a disjoint file set on purpose; nothing else was
  reordered.
- [x] Step 2 (TDD per task): DONE — every task ran RED → GREEN → refactor. The reds were real,
  not assumed: migration 007 failed on `column "heartbeat_at" does not exist`; the janitor and
  scheduler and preflight tests failed on ImportError (new modules, exempt); `is_env_death`'s
  truth table failed on ImportError; the spawn-death conductor tests failed with the row
  demoted at `attempts == 2` (today's behaviour); the catch-up stamp failed at `stamped == 2`;
  leg B failed on ImportError then on doors staying `open`; the citation test failed with
  `('.claude/approved-config.sh',)` extracted from the live ruler line. DRY: no third duplicate
  written. look-back: the one place I nearly wrote a twin was the env-death bookkeeping — see
  the twin-check line under Step 4.
- [x] Step 3 (verification before completion): DONE — every task's proving command run FRESH
  and unpiped, exit code read. Two failures were root-caused instead of patched: 20 conductor
  tests deferring after T4 (the shim's failure modes were killing the PROBE, not the fixer →
  the shim gained `CLAUDE_SHIM_PREFLIGHT`), and the `tests/` mypy ratchet (measured on the
  PRE-PHASE commit in a scratch worktree to prove 2 of the errors predate this phase).
  look-back: I never edited a test to go green; the two tests whose EXPECTATION changed
  (`test_owner_foreign_live_claim_skips_the_repair_loop`, the migration count) changed because
  the behaviour they assert changed by design, and each says so in a comment.
- [x] Step 4 (checkpoint commits): DONE — one commit per task, always with an explicit
  pathspec, `git status --short` read before each. radar: 0 pair(s) — last run over the
  phase's 37 changed files (jscpd 4.0.5 via `tooling/dry/check.sh`'s pin, `tooling/*` +
  `tests/*` instead of the skill snippet's `apps/*` + `libs/*`, which this phase does not
  touch at all). No pair to resolve, and nothing pre-existing was moved.
  TWIN CHECK — one trigger fired: T6's home-lane env-death bookkeeping is the same six lines
  T5 wrote for the repo lane (a sibling born INSIDE this phase, invisible to the design's
  reuse probe by construction). EXTRACTED before T6's commit into
  `tooling/selfheal/engine/env_deaths.py::note_env_death`, taking the four values both context
  shapes already carry. Other tasks: no `grep -rn "def <name>"` hit outside their own module.
  look-back: the radar's blind spot is real here — `minTokens: 100` cannot see a six-line
  twin, so the grep trigger, not the radar, is what caught the one that mattered.
- [x] Step 5 (divergence): DONE — three plan amendments, each written INTO the plan doc before
  the code, each with its reason: (a) `build_preflight_launch`/`run_preflight` drop the
  planned `limits` parameter (no honest use — speculative); (b) `_front_gates` drops the
  planned `store` parameter (unused; every write is in `_defer_run`); (c) the rejection reason
  rides on `repair.verdict_reason` instead of a `rejection_reason=` parameter, because the
  planned signature pushed three functions to 9 arguments, one over the house PLR0913 cap that
  is fixed by extraction and never by `# noqa`. No design change was needed. look-back: each
  amendment is a SIGNATURE, not a behaviour — the plan's guarantees all shipped as written.
- [x] Step 6 (self-audit + docs): DONE — `tighten-types` over the four new modules (one change:
  `_ReadyQueue`'s attributes to class-body annotations) and `try-except` over those plus
  `interlocks.py` (no change: every block is one external call with narrow types, or a
  documented batch-boundary catch that logs and continues — the finding is recorded in the
  cleanup commit `ed5715af6`). Doc skills invoked: `harden-skill/spec-template.md` READ IN FULL
  → `docs/system/tooling/selfheal.md` synced (T15) and its self-review gate run — all 13
  `file::symbol` citations re-grepped, prose English-only, `## Files` footer updated.
  `user-template.md` / `brain-template.md`: NOT applicable — this phase ships no
  manager-facing surface and no prod brain. RETIRED-BEHAVIOUR SWEEP, phrases listed and
  grepped across the diff + `docs/system/` + `.claude/rules/`: `batch_by_nonoverlap` (0 hits
  outside `docs/development/**`), "barrier wave"/"in batches"/"per-batch" (0 in the selfheal
  estate), "doors are closed" as a claim about TODAY (2 hits, both fixed: the spec's opening
  and its sample numbers line), the conductor module docstring's pre-front-gate order (fixed),
  "Run-scoped" report wording (0 left). look-back: the docstring was the hit I would have
  missed by grepping docs only — the sweep has to include the code's own prose.
- [x] Step 7 (finish): DONE — full suite `uv run pytest tests/` → **9841 passed, 1 failed**
  (`test_skill_size_drift.py::test_skill_and_command_files_within_house_cap`, RED before this
  phase started and NOT caused by it: `.claude/skills/dev-plan/SKILL.md` is 284 lines against
  the 250 cap, and was 284 at the pre-phase commit `a29a8a99e`; the line that pushed it over
  came from the machine's own repair 729 in `00251eed3`). Queued as launchable repair 809 with
  a `cmd:` probe rather than fixed here — it is another artifact's repair, Tier 3 by the
  ruler's own budget. `mypy apps libs main.py` → Success (683 files). `mypy tests/` → 26
  (ceiling re-baselined DOWN from 27 in `45a3e1543`). ruff clean over all 32 changed Python
  files. Size ratchets green. Live read-only sanity: 32 zombie run rows still waiting for the
  janitor's first real run, 0 malformed metas, `doors=open`. look-back: the honest report is
  that the tree is NOT fully green — one pre-existing red remains, named here, queued in the
  DB and carried into the owner's findings table rather than quietly rounded to "all green".

## Numbers re-measured at Execute (they aged since Plan)

| What | Plan | Execute | Note |
|---|---|---|---|
| zombie `running` rows | 32 | 32 | reaped at the next REAL run, never from the suite |
| catch-up set (the T9 WHERE) | 77 | **75** | the plan's 77 counted two rows that were already reported — invisible behind their malformed meta until T12 repaired it |
| `session-start.sh` unreported-fixed | 71 | **70** | same cause |
| leg B: reverts + countable recurrences | 0 + 1 | 0 + 1 | computes 1 — well under the trip threshold of 3 |
| malformed metas | 5 | **0** | T12 repaired all five into single objects, every key preserved |
| phantom drift rows | 3 (550, 551, 784) | closed | each verified with the FIXED regex before its close |

## Journal rows opened this session

- **805** — the T12 data-op itself (three phantom rows closed, five metas repaired).
- **806** — the `tests/` mypy ratchet was already red before this phase; the detection gap
  (nothing runs the ratchets before Post-work) is unfixed.
- **807** — the T14 rule edits, their four guards and the wording reader's eight fixed findings.
- **809** — `.claude/skills/dev-plan/SKILL.md` over the 250-line cap since repair 729 (open,
  launchable, with a `cmd:` probe).
