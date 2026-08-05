# Ledger — selfheal-f6-passport-leg · PLAN (2026-08-05)

Session model Opus 5 (1M context) — matches `agent-models.md` («Plan / Execute (code against ready
decisions) → Opus 5 + xhigh»); stated at session start, no mismatch to report. Ran in worktree
`.claude/worktrees/selfheal-f6-plan` (branch `worktree-selfheal-f6-plan`) because the main checkout
is claimed by live session `18d6ce63` — the session-start MANDATORY line ordered it.

## Step ledger

- [x] Step 1: DONE — read in full, no skimming: `CLAUDE.md` · `.claude/rules/process.md` (auto-loaded)
  · the bootstrap design (430 lines, both pages) · the hand-off · the engine sources
  `conductor.py` (1059) `store.py` (683) `launchers.py` (620) `works.py` (415) `worktrees.py` (373)
  `repair_queue.py` (290) `checker.py` (376) `packages.py` (618) `retro.py` (235) `decoys.py` (211)
  `hook_repair.py` (263) `claude_proc.py` (175) `interlocks.py` (161) `model.py` (74) `limits.py` (50)
  `seed_estate.py` (261) · the shipped spec `docs/system/tooling/selfheal.md` (363) · both gate hooks
  (`selfheal-write-gate.sh`, `require-harden-marker.sh`) · `tests/tooling/selfheal/conftest.py` ·
  `tests/boundary_helpers.py` · the live DB (artifact/passport/proposal counts).
  look-back: I re-checked that I had read the LANDING path end to end (queue → split → worktree →
  fixer → verifier → cherry-pick) before claiming git cannot carry these rows; I had NOT read
  `decoys.py` on the first pass and went back for it — it changed the plan (the lane must honour
  `decoy_ids` and restore instead of keeping).
- [x] Step 2: DONE — audit trail written into the plan §1. READ IN FULL: `python-idioms`,
  `error-handling-patterns`, `structured-logging`, `python-testing-strategies` (the four always-apply),
  plus the File-Map matches `python-layered-architecture`, `python-design-patterns`,
  `async-python-patterns`, `test-quality`, and `dry/SKILL.md`. SKIPPED WITH PROOF: `postgres-patterns`
  (no migration; two WHERE predicates), `redis-patterns` (2 string-literal hits, no `import redis`),
  `fastapi-patterns` (no HTTP surface), `telegram-features` (no bot code), `python-performance`
  (widest loop = 579 files once per attempt), `docker-patterns`/`docker-networking-images` (no
  deployment change), the six webapp/mock skills (no such file touched).
  look-back: my first `redis-patterns` skip line claimed «0 hits» from reasoning; re-running the grep
  showed 2 (both literals) and I rewrote the proof. That is the one class of error this step exists to
  catch, and it caught it.
- [x] Step 3: DONE — External-API ledger filled and PROVEN (plan §4): **Claude Code CLI 2.1.222**
  (`claude --version`; `--add-dir`/`--json-schema`/`--max-budget-usd`/`--safe-mode` in `--help`; the
  nested audit schema run LIVE → `is_error:false`, `total_cost_usd 0.1818`) · **permission-rule path
  syntax** (official docs `code.claude.com/docs/en/permissions.md`, fetched today: `//abs`, `~/home`,
  `/settings-source`, `Edit(...)` covers every editing tool, the arbitrary-subprocess limit) ·
  **httpx** (constructor/call/error classes/no native retry) · **stamina** (`@stamina.retry` form +
  the autouse testing fixture) · **five version sources**, each probed live with `curl | jq`
  (pypi 3.30.0/0.31.0 · npm 2.5.7 · github v3.30.0/v8.1.0 · endoflife 3.14.6 / 18.4 · telegram
  «Bot API 10.2»). Catalog check + reuse-probe re-run recorded in the same section.
  look-back: I asked myself which of these I would otherwise have taken from memory — the endoflife
  v1-vs-legacy endpoint and the `//abs` deny syntax were both about to be guessed, and both turned out
  to have traps (`/root/...` is NOT an absolute pattern). One line stays deferred by design (the
  installed httpx exception name) and is flagged in the plan and the hand-off, not silently defaulted.
- [x] Step 4: DONE — design re-review for completeness. The f6 design row is ONE line by
  construction (owner-locked: no new design for ф6–ф9), so the hand-off's seven LOCKED decisions ARE
  this phase's spec; every one is mapped to a task in the plan's §6 coverage map, and both of the
  questions the design left open (how passport rows meet the vacuous-probe pre-start; how a sweep
  avoids starving repo repairs) are answered there explicitly. No design defect found → no return to
  Design.
  look-back: I checked whether any locked decision was being quietly re-litigated rather than
  implemented — one was at risk (the "no commit" rule read as a call-site requirement), so instead of
  bending it I recorded the deviation in the open, with its argument, as Clarify C1 and a new LOCKED
  line in the hand-off.
- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-08-05-selfheal-f6-passport-leg-plan.md` (1143 lines after the Step 6
  fixes, 13 tasks, commit `2ccad1830`), structured per `superpowers:writing-plans` as this cycle
  overrides it: context
  briefing · norms · clarify log (12 entries, none open) · external-API ledger · task graph with `[P]`
  marks · per-task files/interfaces/TDD steps/DoD/risk · a knowledge-sync task naming its template
  (`spec-template.md`) · spec-coverage map. No end-of-plan question (the Plan stage asks nothing).
  look-back: I re-checked the two shift-left items easiest to skip — TYPING (every new value has its
  strict form named: three `Literal` aliases, eight frozen dataclasses, two `frozenset`s) and
  MIGRATIONS (none needed, stated with the reason). Both are in the plan, not left to the executor.
- [x] Step 6: DONE — self-verify gate run with fresh eyes, ONE todo per item; the
  `## Self-verify (gate — Plan)` block is in the plan with every item PASS or N/A, including the eight
  named gates. It found real defects and I fixed them: a dangerous Task 13 step (a real
  `conductor --run-type manual` pass would have launched live fixers, `doors=open`), three claims
  written from reasoning instead of a run, an off-by-one file citation, a duplicated `BackupOutcome`
  name, a stale `tools/…` file line, and a missing home for the shared `rerun_probe`. RED-FIXTURES:
  three fixtures proven red by probe (the live DB queue probe, the two marker probes), one by
  zero-hit grep, the rest exempt as new-module ImportErrors.
  look-back: the item I nearly rubber-stamped was CROSS-REFS — I ran the actual
  `grep -oE "Task [0-9]+|§[0-9]+|C[0-9]+"` sweep rather than trusting the numbering, which is the only
  reason I can claim it. PATH-PIN was verified by having opened every cited file this session.
- [x] Step 7: DONE — test scope stated in the plan: per-task `uv run pytest <file> -q` for the edit
  loop, and the ONE canonical `uv run pytest tests/` at Task 13 (`testing.md` §1), plus `/lint` and
  `bash tooling/selfheal/batteries/battery-c.sh` (Task 5 edits marker behaviour that battery judges).
  No suite was run at Plan — nothing was implemented this stage, so there is nothing to claim green.
  look-back: I checked that I was not implying any code is green: every DoD in the plan is future
  tense, and the only things executed this session were read-only probes plus one throwaway test-DB
  probe that dropped its own database.
- [x] Step 8: DONE — plan committed `2ccad1830`; this ledger + the hand-off + the backlog row are
  committed together after it. Hand-off updated per `dev-hand-off`: Plan ticked with its real work
  hash, SCOPE/READ-FIRST/GOTCHAS/NEXT re-aimed at Execute, two new LOCKED decisions appended, NOT
  DONE and Self-review refreshed, journaled count stated (1 — repair 520, the marker-gate gap).
  Backlog row Status set to «Plan DONE `2ccad1830` → NEXT: Execute», and its section header corrected:
  it still said the trial was pending with `doors=closed` / `trial_runs_left=2`, while live `state`
  reads `doors=open`, `trial_runs_left=0` (owner opened it 2026-08-01; run 20 spent the last trial run
  2026-08-04).
  Post-close addendum, same stage: the owner answered all three 🟡 findings in chat and every word was
  written back into the plan + hand-off — `home_skill_repairs_per_run=4` and, after a second exchange,
  `home_skill_budget_usd=8.0` are BOTH his numbers now (so they move into the owner-frozen block of
  `limits.py` with their own drift-lock, not beside the engineering works caps), and Task 7's single
  live audit is authorized SINGLE-USE with the four things it must show named explicitly. No 🟡 left
  open at stage close.
  look-back: I verified the hash existed before writing it (commit first, read `git log -1`, then
  tick) — the integrity rule easiest to violate by writing the tick first. On the addendum I checked
  what he actually said versus what I had bundled into one finding: he spoke to the COUNT, not to the
  nightly cap, so I recorded only the half he decided instead of borrowing his approval for both.
  What I could NOT do is merge to master: the main checkout is claimed by another live session, so all
  three commits sit on `worktree-selfheal-f6-plan` and the hand-off's NOT DONE carries the exact merge
  + cleanup commands.
