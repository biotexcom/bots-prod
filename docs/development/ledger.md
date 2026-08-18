# Ledger — selfheal-f7a, Plan stage (2026-08-18)

## Step ledger

- [x] Step 1: DONE — read in full: `CLAUDE.md`, `.claude/rules/process.md`, the
  f7a design, the f7b sibling design, `.claude/rules/selfheal.md`,
  `docs/system/tooling/selfheal.md` (the sections this phase changes),
  `tooling/selfheal/{checker.py,seed_estate.py,model.py}`, the artifact regions
  of `store.py`, `engine/{repair_queue.py,home_estate.py,launchers.py,limits.py}`,
  `tests/test_skill_size_drift.py`, `tests/tooling/selfheal/{test_seed_estate,
  test_checker,test_migrate,test_model_sql_sync}.py`, `tests/boundary_helpers.py`,
  `tests/tooling/selfheal/conftest.py`, the battery manifest and
  `battery-info.sh`.
  look-back: I re-read `enumerate_estate` against itself rather than only
  against the design — that is what surfaced the THIRD skill loop (prod
  `ai/surfaces/qa-assistant/**`), which the first draft's "both loops" wording
  would have silently left ambiguous. What I did NOT read in full: `conductor.py`
  (only `_run_home_lane` and its neighbours) and `home_estate.py`'s content-fix
  half — neither is touched by any task, and both are named in the plan's
  read-first list for the executor.
- [x] Step 2: DONE — skill audit trail written into the plan §1. READ IN FULL:
  `python-idioms`, `error-handling-patterns`, `structured-logging`,
  `python-testing-strategies` (the four always-read), plus `postgres-patterns`
  (File Map row «SQL / migrations»); READ for topic: `python-layered-architecture`
  (placement of the new `tooling/skills/` tree), `test-quality` (the guards are
  the phase's product). SKIPPED with proof, each with the grep that proves the
  topic absent: every telegram/webapp skill, `redis-patterns`, `fastapi-patterns`,
  `docker-*`, `async-python-patterns`, `python-performance`,
  `mock-telegram-server`.
  look-back: I checked the skills' own reference files rather than assuming the
  SKILL.md was the whole surface, and read only the references the phase touches.
  I did not read `tighten-types` / `try-except` — correct: `dev-plan` §2 names
  them EXECUTE-time audit skills, not plan-reading ones.
- [x] Step 3: DONE — External-API ledger filled (plan §4) for all five surfaces,
  each proven live this session: the `claude` CLI stream shape and its
  `system/init` skills array (two real `claude -p` runs, JSONL captured to the
  scratchpad), the CLI's isolation flags (`claude --help`: `--bare` needs an API
  key we do not have, `--safe-mode` disables skills), asyncpg/PG18 nullable
  self-FK + the FK-index rule (`postgres-patterns` CRITICAL 2/4 plus migrations
  006/008 as in-repo precedent), the jsonb codec contract (`conftest._init_conn`),
  pytest-asyncio auto mode (`pyproject.toml`). Reuse: the `dry` skill's
  zone-scope carve-out was invoked by name and its condition met — the probe
  (`reuse_probe … --area tooling`) returned `families in your area: 0`, recorded
  verbatim in the plan.
  look-back: the biggest win of this step was the live probe, which contradicted
  what I would otherwise have assumed — a bank question asked INSIDE this repo
  makes the session run the dev-cycle spine instead of routing to a skill, so
  the runner needs an isolated harness. Without running it, T12 would have
  shipped a measurement of the wrong thing. What I deferred: the exact `Skill`
  tool-call input key — flagged as unverifiable-at-Plan with a named probe step,
  not guessed.
- [x] Step 4: DONE — design re-reviewed for completeness; four gaps closed in the
  plan rather than left for the executor: the audit stampede the part registry
  would cause (§C3's clock rule), the prod skill loop (§C15), the battery that
  the A6 hook edit reds (§C10), and the fact that two of the three guards have
  no live data and would ship vacuously green (§C11). No gap required returning
  to Design — each is an implementation decision the design left open.
  look-back: I asked "what did we miss" per DoD item, not per section, which is
  what caught the command-TTL interaction (a command carrying a passport would
  have been TTL-audited against vendor docs — the exact thing A5 says proves
  nothing). Not re-reviewed: the feature's user-facing spec — there is none,
  this phase has no user surface.
- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-plan.md`
  (~2,050 lines): context briefing with a measured baseline table, norms,
  fifteen-entry clarify log, the external-API ledger, a topological task graph,
  twenty TDD tasks each with files/interfaces/steps/DoD/rollback, and a
  spec-coverage map with no orphans either way.
  look-back: `superpowers:writing-plans` was applied for task structure and the
  no-placeholder discipline only, per `dev-plan` §5's overrides — the save path
  is the cycle's, there is no executor header, and the plan asks the owner
  nothing. I did NOT invent a task for anything the design does not ask for
  (`has_probe_bank` stayed a noted non-goal).
- [x] Step 6: DONE — the nineteen-item gate ran against the finished plan, one
  todo per item, and it CAUGHT things: a stale `§3`→`§4` pointer, a false RED
  claim in T5 (the drift-lock is green on both sides — the unit case is the real
  red), four tasks wrongly marked `[P]` that all edit
  `tests/test_skill_size_drift.py`, T5 needing to sit under T3, two Python lines
  over 88 columns, and — the most expensive miss — `test_migrate.py:23`'s
  `_MIGRATION_FILES = 8`, which T1 must bump or two tests go red. Every claimed
  RED was then RUN against live code (parent_id absent, `parent_path` TypeError,
  0 part seeds, `writing-python` → utility, `is_home_skill` False, the anchor
  regex blind, 20,241 hook bytes, `store.py:181`'s bare overwrite).
  look-back: I nearly signed off a BLAST-GREP line asserting "the migration count
  is not pinned anywhere" — running the grep instead of trusting the sentence is
  what turned it into a task step. The gate's own hook conditions were checked
  mechanically afterwards (heading form, zero unchecked boxes, all eight named
  gates present).
- [x] Step 7: DONE — test scope stated in the plan as the canonical
  `uv run pytest tests/`, with the tight-loop subsets named per task and the
  test-PG container prerequisite recorded in §1's constraints.
  look-back: no enumerated directory subset is offered as "the" command
  anywhere in the plan — `testing.md` §1 bans that, and I checked the plan text
  for it.
- [x] Step 8: DONE — this ledger, then the hand-off update (`dev-hand-off`), the
  backlog row, and the finish commit.
  look-back: the ledger is staged in the same commit as the plan, and the
  hand-off's NEXT is set to Execute. Nothing in this stage asked the owner
  anything, which is the Plan stage's rule.
