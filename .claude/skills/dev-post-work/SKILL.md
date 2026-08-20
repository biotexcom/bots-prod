---
name: dev-post-work
description: Run the Post-work stage — the strict sequential quality gate that finishes a phase. Invoke when the phase hand-off's NEXT says Post-work.
---

# Post-work — the quality gate (strict · sequential · blocking)

Runs in ONE clean session AFTER `/clear` from Execute. Subagents are FORBIDDEN everywhere
EXCEPT step 6.
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess.** Ground
every verdict in the actual command output + the PHASE's own diff + the relevant skill — never
model memory.
**The phase's diff = its own commit range** (Execute's checkpoint commits — take the sha list from
the hand-off / `git log`), NEVER `main..HEAD`: `main` is PROD (CLAUDE.md §Git workflow) and moves
only on deploy, so that range spans every undeployed phase — and `master` carries parallel
sessions' commits, so filter by the phase's shas, not by branch distance or time.

**MANDATORY — run EVERY step, in THIS order. Skipping, reordering, or parallelising any step is
a defect; do NOT deliberate WHETHER to run a step — only act:**
`0 verify-gate → 1 /lint → 2 conditional gates → 3 dry gate → 4 /test-quality → 5 /audit →
6 /pr-review-toolkit:review-pr + receiving-code-review → 7 final verify → 8 /commit → 9 close phase`
Each step is **BLOCKING**: do not advance until it is green / every finding is resolved.

## 0. Verify-gate (`superpowers:verification-before-completion`) — BLOCKING
- ONE green `pytest tests/` is NOT proof: the suite runs 16-worker parallel (`-n auto --dist
  worksteal`, testing.md §1) and is order-dependent — a module can pass in isolation every
  time and still flake ~1-in-8 in the full parallel run (repair 75: a process-global MCP tool
  registry poisoned by `clear_registry()` under worksteal reordering; a single "6186 passed"
  run hid it). Require BOTH: (a) two consecutive full runs, `pytest tests/ && pytest tests/`
  → 0 failures on EACH; (b) if any module has flaked at any point this phase (Execute or
  Post-work), an extra targeted re-run of that module alone, e.g. `pytest tests/apps/<path>`
  ×3 → 0 failures every time, before it counts as green. Red on any run = STOP, fix first.
- Anti-reward-hacking: read the test diff of the PHASE's commit range (preamble; e.g.
  `git show <sha> -- tests/` per Execute commit). New tests for new
  behaviour are expected; a WEAKENED or DELETED assertion that exists only to make code pass is a
  defect → STOP, fix the CODE, never the test.

## 1. `/lint` — BLOCKING
ruff on the changed files + mypy via the canonical `uv run mypy apps libs main.py` (the
maintained surface — testing.md's mypy scope one-liner; `tests/`/`tooling/` are excluded, not
re-judged per phase) → loop until both are clean.

## 2. Conditional gates — run EACH whose trigger the diff matches (MANDATORY when triggered)
- migrations / repo / SQL touched → `/db-audit`
- a `bot.*` call or aiogram update-type added / changed → `/mock-sync`
- a feature flow added / changed → `/e2e`
- a hot path touched → `/perf` (advisory: record findings, fix only the real ones)
- a feature spec/skill/brain touched this phase → re-verify the three doc artifact types against
  shipped code: run the self-review gate of `spec-template.md` / `user-template.md` /
  `brain-template.md` (`.claude/skills/harden-skill/`).
State which triggered and which did not — never skip silently.

## 3. Dry gate — BLOCKING
Run `tooling/dry/check.sh` (CWD-pinned wrapper): ast-grep scan (canary must hit) → ast-grep
rule-tests (`--skip-snapshot-tests`) → jscpd harness self-test → jscpd gate vs
`tooling/dry/baseline.json` (new-debt-only red; ratchet auto-shrink staged) → registry regen
(staged like `uv.lock`) → SIZE ratchet (`--shrink` then `--check`) → symbols index regen +
`--check` + W4 docstring ratchet (7a/7b) → cards freshness + feature index + KPI (7c–7e) →
do-or-drop sweep of backlog `### dry` rows older than 1 month (execute as a dedicated small
change or DELETE with «not worth it»). Unmigrated-site hits → fix before phase end or a `### dry`
row; cheap pure moves right here via `/prove-pure-move` (own commit).
Then, from the gate's output:
- Read the symbol-index DELTA it printed; mark card candidates in the hand-off (ledger evidence:
  `delta read: N new symbols, M card candidates`).
- Record the probe cross-check — new jscpd radar pairs vs this phase's probe report — via
  `uv run python -m tooling.dry.probe.kpi record hit|miss` (a miss is journaled:
  `uv run python -m tooling.selfheal.journal --trigger plan-blindspot --evidence "…"`).
  Zero new jscpd radar pairs this phase → record NEITHER hit nor miss (there is no sample to
  score); write «no new radar pairs» in the hand-off ledger instead.
- Hatch growth (the ratchet's `hatches: N (was P, +d)` line with d > 0) → a line in the
  hand-off's «⚠️ Owner — proposals» block.

## 4. `/test-quality` — BLOCKING
hypothesis property tests + manual mutation analysis on the changed services. A failing example
is fixed in PRODUCTION code, never by weakening the test.
**Applying a throwaway mutation to a file — the order is fixed, never the reverse.** FIRST commit
or `git stash` EVERY uncommitted change in the files you are about to mutate, THEN apply the
mutation, THEN run the test, THEN restore with `git checkout -- <files>`. That restore is the
reason: it reverts the WHOLE file to its committed state, not just the mutation, so any
uncommitted work of yours living in that file is destroyed with it (live: a selfheal-hook-shadow
Post-work mutation probe wiped that session's own uncommitted fixes to the mutated files, which
had to be re-applied by hand from context).

## 5. `/audit` — BLOCKING on high-confidence findings
complexity + dead code + bandit + `pip-audit` (dependency CVEs) + secret-scan + `/tighten-types` +
`/try-except` + `/pre-mortem`. BLOCK on high-confidence reachable issues (hardcoded secret, SQLi,
critical CVE); complexity / dead-code / advisory CVEs → fix or record WITH a reason.

## 6. `/pr-review-toolkit:review-pr` — subagents REQUIRED (the ONLY step that allows them)
Dispatch the orthogonal reviewers on the PHASE's commit range (preamble — never `main..HEAD`; give
each agent the explicit sha list) — code-reviewer · code-simplifier ·
silent-failure-hunter · type-design-analyzer · comment-analyzer · pr-test-analyzer — each owns
ONE dimension; do NOT average them into a vote. If subagents are UNAVAILABLE → SKIP this step and
REPORT it; NEVER fall back to a single-context self-review (confirmation bias).
Dispatch rules (retro-P13):
- BEFORE dispatch, commit any uncommitted step-1..5 fixes (pre-authorized; no-op when clean) —
  worktree agents branch from HEAD and would otherwise review stale files.
- Tell every reviewer its expected HEAD sha (the phase's last commit) and instruct it to
  fast-forward its own worktree to that sha BEFORE reviewing — a reviewer that starts on a
  worktree tip behind that sha judges code that no longer exists.
- Reviewers that WRITE or MUTATE files (code-simplifier applies edits; pr-test-analyzer /
  mutation probes break code to prove tests catch it) run with `isolation: "worktree"`, and any
  pytest they run exports `PG_TEST_NS=<agent-name>` (per-run test-DB namespace,
  `tests/conftest.py` — two concurrent suites otherwise DROP each other's `bots_test_gwN`
  databases). Read-only reviewers stay in the shared tree; NOBODY mutates the tree others are
  reading (proven: a mutating reviewer triggered a phantom «files are being rewritten» alarm and
  burned a reviewer's budget). Isolation unavailable → two waves: read-only first, mutators after.
  A MUTATING reviewer MUST commit its edits on its own worktree branch before it returns — the
  harness auto-removes the worktree the moment the agent completes, so an uncommitted diff is
  destroyed (live: both reviewer worktrees were cleaned before the orchestrator could
  cherry-pick, and the simplifier's diff had to be re-applied by hand from its prose report); the
  orchestrator then harvests by cherry-picking that commit, never by re-typing a report.
- Dispatch every reviewer with `model: "sonnet"` (Sonnet 5 ≈ 93–96% of Opus-tier on coding
  benchmarks at 40–60% less; diff review is terminal-workflow-shaped work where Sonnet leads).
  REVERT criterion: a Post-work whose step-6 finding yield collapses vs the scoreboard baseline
  (dry-3-fix: ~20 fixes from 6 agents) puts the bug-hunters back on the session model.
- **STALLED-REVIEWER branch.** Every dispatched reviewer carries an 18-minute deadline measured
  from its dispatch time — a hung reviewer is a silent coverage gap, not a slower one (repair
  214: the T20 self-check subagent ran 25 min before anyone noticed; the f7b step-6
  comment-analyzer sat at a 116-byte transcript with zero writes for 20 minutes and surfaced
  only because the owner asked, not because the stage caught it). CHECK, at the 18-minute mark,
  every reviewer still running: take the output-file path the dispatch returned (a symlink to
  the reviewer's own transcript) and `stat -c %Y <path>` — unchanged since dispatch (or since
  the previous check) = stalled. ACTION on a stall: `TaskStop` that reviewer's task id, then
  re-dispatch the SAME brief once; a second stall on the retry means drop it and continue with
  the reviewers that did report — never wait out a second full deadline. RECORD, in step 6's own
  summary (the ledger's Step 6 `look-back:` line, §9): name the killed reviewer and its
  unreviewed dimension (e.g. "type-design-analyzer stalled twice, dropped — type-design
  dimension not reviewed this phase") — a coverage gap must be visible there, never silently
  folded into "step 6 done".
- When a test failure is reported FROM a worktree run and the failing test reads git state
  (`tests/test_rule_guards_drift.py` and kin), re-run that exact test in the MAIN checkout
  before treating it as real: only the main-checkout result is a verdict (proven 2026-07-20 —
  a reviewer's worktree showed 5 rule-guard failures, "confirmed pre-existing" by an in-worktree
  A/B, that reproduced ZERO times in the main checkout).
Then process findings with `superpowers:receiving-code-review`: verify each against the codebase,
triage (fix / reasoned push-back / defer), implement one at a time and test each. No performative
agreement — push back with technical reasoning when a finding is wrong.
The moment a reviewer's findings are harvested, remove its worktree copy —
`git worktree remove --force .claude/worktrees/agent-<name>` then `git worktree prune`; by step 7
ZERO `agent-*` copies remain on disk. A leftover copy is a full second checkout of the repo:
repo-walking greps read its files and a mutating reviewer's edits sit inside it. The commit gate
(`block-commit-on-reviewer-worktrees.sh`) BLOCKS every commit while an `agent-*` copy remains —
never satisfy it by deleting blind: harvest the findings FIRST (the §9 never-silent-delete
principle).

## 7. Final verify (`superpowers:verification-before-completion`) — BLOCKING
After ALL fixes from steps 1-6: re-run `pytest tests/` → green; re-run `/lint` on the changed
files → clean. Any edit landed after step 3's shard regen — a fix, a `ruff format`, anything
that shifts line numbers → regenerate the dry symbol shards again, LAST
(`uv run python -m tooling.dry.symbols.build_symbols`, then `git checkout --` the shard files
whose only diff is the volatile `generated:` header line): the shards record `file:line`
numbers, so an edit after a regen re-reds the shard lock (`test_committed_shards_match_code`;
hit twice live 2026-08-06, repair 562). Claim the phase done ONLY on this fresh evidence.

## 8. `/commit`
Commit the post-work FIXES (the changes from steps 1-7) — English conventional message, files by
name, never `.env` / secrets. Nothing changed → no-op. (Execute already committed the green code
task-by-task; this commits only what Post-work repaired.)

## 9. Close the phase (`dev-hand-off` owns the format)
- Citation sweep BEFORE deleting (retro P5, 2026-07-04): for EACH file about to be deleted,
  `grep -rn "<filename>"` across `docs/ .claude/ ai/ apps/ libs/` — repoint every hit (usually to
  git log or the successor spec) in the same commit; a hit inside an owner-governed file →
  owner-proposal, never silent (proven: DI §15 cited the deleted 1a design and rotted).
  Record the evidence in the Step 9 ledger line as `citation-sweep: <files> → <hits repointed>` —
  `dev-ledger-gate.sh` BLOCKS any commit deleting plan/hand-off docs without it.
- DELETE the finished phase's plan + its hand-off file + its backlog row. The DESIGN is deleted
  only when its LAST phase finishes (a design shared by several phases survives until all are
  done); `git log` is the archive — no files kept for completed work.
- Feature retired this phase → DELETE its `docs/system/` spec (citation sweep applies) —
  FEATURES.md drops the row on regen.
- Orphan sweep (per `process.md`): any file in `docs/development/plans/` or `handoff/` with NO
  backlog row referencing it → DELETE (its phase finished). A design / plan still referenced by a
  pending row (incl. a multi-phase design) is NOT an orphan.
- Worktree-branch sweep (BRANCHES only — the DIRECTORIES were already removed at §6, enforced by
  the commit gate): `worktree-agent-*` branches fully MERGED into master
  (`git branch --merged master`) → delete (the work already lives in master). UNMERGED ones →
  a line in the hand-off's «⚠️ Owner — proposals» block — never silent-delete (the branch is the
  only reference to that code; proven: three 2026-03 visa branches sat invisible for 3.5 months).
- If a NEXT / continuation phase exists → SEED its hand-off (invoke `dev-hand-off`, `NEXT:` = its
  first undone stage) from its design + backlog row. If none → create nothing.
- **Step ledger (BLOCKING) — write `docs/development/ledger.md`:** a `## Step ledger`, one line per step
  0–9 — `- [x] Step N: DONE — <evidence>` or `- [skip] Step N: SKIPPED — <reason>` (no `- [ ]`
  left); `git add docs/development/ledger.md` (do NOT delete it in this commit, or the gate can't
  read it — its disposal is the dedicated step below, AFTER this commit lands).
  Every step line ALSO carries `look-back: <what did I re-check — did I call everything, what
  did I miss>` (D26; the ledger gate blocks a step without it).
- Commit these deletions + the seed + the ledger as a SEPARATE docs commit (pre-authorized — never
  ask) — blocked until the ledger is complete (a hook enforces it — accountability, not truthfulness).
- **Dispose of the ledger (BLOCKING, its OWN commit, AFTER the docs commit above has landed):**
  `git rm docs/development/ledger.md` and commit that deletion alone (pre-authorized — never
  ask) — it must be a separate LATER commit because `dev-ledger-gate.sh` reads the ledger file
  during the docs commit itself, so deleting it in that same commit would erase the evidence the
  gate is checking as it checks it. Skipping this step is why a stale ledger from the finished
  phase was still sitting on disk when the next phase's Plan session opened (repair 178).
- Do NOT deploy — deployment is a separate, owner-authorised step.
- Then `/clear` — the next phase starts in a fresh session.
