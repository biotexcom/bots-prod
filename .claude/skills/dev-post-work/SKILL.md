---
name: dev-post-work
description: Run the Post-work stage — the strict sequential quality gate that finishes a phase. Invoke when the phase hand-off's NEXT says Post-work.
---

# Post-work — the quality gate (strict · sequential · blocking)

Runs in ONE clean session AFTER `/clear` from Execute. Subagents are FORBIDDEN everywhere
EXCEPT step 5.
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess.** Ground
every verdict in the actual command output + the `main..HEAD` diff + the relevant skill — never
model memory.

**MANDATORY — run EVERY step, in THIS order. Skipping, reordering, or parallelising any step is
a defect; do NOT deliberate WHETHER to run a step — only act:**
`0 verify-gate → 1 /lint → 2 conditional gates → 3 /test-quality → 4 /audit →
5 /pr-review-toolkit:review-pr + receiving-code-review → 6 final verify → 7 /commit → 8 close phase`
Each step is **BLOCKING**: do not advance until it is green / every finding is resolved.

## 0. Verify-gate (`superpowers:verification-before-completion`) — BLOCKING
- Run the FULL suite `pytest tests/` → require 0 failures (drift-locks included). Red = STOP, fix first.
- Anti-reward-hacking: read the test diff `git diff main..HEAD -- tests/`. New tests for new
  behaviour are expected; a WEAKENED or DELETED assertion that exists only to make code pass is a
  defect → STOP, fix the CODE, never the test.

## 1. `/lint` — BLOCKING
ruff + mypy on the changed files → loop until both are clean.

## 2. Conditional gates — run EACH whose trigger the diff matches (MANDATORY when triggered)
- migrations / repo / SQL touched → `/db-audit`
- a `bot.*` call or aiogram update-type added / changed → `/mock-sync`
- a feature flow added / changed → `/e2e`
- a hot path touched → `/perf` (advisory: record findings, fix only the real ones)
- a feature spec/skill/brain touched this phase → re-verify the three doc artifact types against
  shipped code: run the self-review gate of `dev-system-spec` / `dev-manager-skill` / `dev-ai-brain`.
State which triggered and which did not — never skip silently.

## 3. `/test-quality` — BLOCKING
hypothesis property tests + manual mutation analysis on the changed services. A failing example
is fixed in PRODUCTION code, never by weakening the test.

## 4. `/audit` — BLOCKING on high-confidence findings
complexity + dead code + bandit + `pip-audit` (dependency CVEs) + secret-scan + `tighten-types` +
`try-except` + pre-mortem. BLOCK on high-confidence reachable issues (hardcoded secret, SQLi,
critical CVE); complexity / dead-code / advisory CVEs → fix or record WITH a reason.

## 5. `/pr-review-toolkit:review-pr` — subagents REQUIRED (the ONLY step that allows them)
Dispatch the orthogonal reviewers on the `main..HEAD` diff — code-reviewer · code-simplifier ·
silent-failure-hunter · type-design-analyzer · comment-analyzer · pr-test-analyzer — each owns
ONE dimension; do NOT average them into a vote. If subagents are UNAVAILABLE → SKIP this step and
REPORT it; NEVER fall back to a single-context self-review (confirmation bias).
Then process findings with `superpowers:receiving-code-review`: verify each against the codebase,
triage (fix / reasoned push-back / defer), implement one at a time and test each. No performative
agreement — push back with technical reasoning when a finding is wrong.

## 6. Final verify (`superpowers:verification-before-completion`) — BLOCKING
After ALL fixes from steps 1-5: re-run `pytest tests/` → green; re-run `/lint` on the changed
files → clean. Claim the phase done ONLY on this fresh evidence.

## 7. `/commit`
Commit the post-work FIXES (the changes from steps 1-6) — English conventional message, files by
name, never `.env` / secrets. Nothing changed → no-op. (Execute already committed the green code
task-by-task; this commits only what Post-work repaired.)

## 8. Close the phase (`dev-hand-off` owns the format)
- Citation sweep BEFORE deleting (retro P5, 2026-07-04): for EACH file about to be deleted,
  `grep -rn "<filename>"` across `docs/ .claude/ ai/ apps/ libs/` — repoint every hit (usually to
  git log or the successor spec) in the same commit; a hit inside an owner-governed file →
  owner-proposal, never silent (proven: DI §15 cited the deleted 1a design and rotted).
  Record the evidence in the Step 8 ledger line as `citation-sweep: <files> → <hits repointed>` —
  `dev-ledger-gate.sh` BLOCKS any commit deleting plan/hand-off docs without it.
- DELETE the finished phase's plan + its hand-off file + its backlog row. The DESIGN is deleted
  only when its LAST phase finishes (a design shared by several phases survives until all are
  done); `git log` is the archive — no files kept for completed work.
- Orphan sweep (per `process.md`): any file in `docs/development/plans/` or `handoff/` with NO
  backlog row referencing it → DELETE (its phase finished). A design / plan still referenced by a
  pending row (incl. a multi-phase design) is NOT an orphan.
- If a NEXT / continuation phase exists → SEED its hand-off (invoke `dev-hand-off`, `NEXT:` = its
  first undone stage) from its design + backlog row. If none → create nothing.
- **Step ledger (BLOCKING) — write `docs/development/ledger.md`:** a `## Step ledger`, one line per step
  0–8 — `- [x] Step N: DONE — <evidence>` or `- [skip] Step N: SKIPPED — <reason>` (no `- [ ]`
  left); `git add docs/development/ledger.md` (do NOT delete it in this commit, or the gate can't read it).
- Commit these deletions + the seed + the ledger as a SEPARATE docs commit (pre-authorized — never
  ask) — blocked until the ledger is complete (a hook enforces it — accountability, not truthfulness).
- Do NOT deploy — deployment is a separate, owner-authorised step.
- Then `/clear` — the next phase starts in a fresh session.
