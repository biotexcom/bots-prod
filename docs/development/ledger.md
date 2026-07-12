# Ledger — dry-3 · Post-work session · 2026-07-12

## Step ledger
- [x] Step 0: DONE — verify-gate went RED honestly: first full run failed
  `test_producer_happy_path_sends_to_lab` (~1-in-8, order-dependent). Root-caused via
  15-run stress loop + deterministic 3-module repro: `libs/llm/mcp/registry.py::_REGISTRY`
  is process-global, tools register by import side-effect, `clear_registry()` in ~8 test
  modules poisoned every later test in the same xdist worker. Fixed in INFRA (never a
  weakened test): `rebuild_tool_registry()` + autouse `_tool_registry_guard`
  (tests/conftest.py) + 4-test drift-lock file — then 8/8 consecutive full runs green
  (6187 passed each). Anti-reward-hacking diff read: only test-line deletion in the phase
  diff is a constant REPLACED by a stricter one (test_reuse_verdict_gate_behaviour.py,
  +45/-1).
- [x] Step 1: DONE — ruff + ruff-format + mypy clean on all changed files (evidence:
  final run `ruff check` → 1 pre-existing PLR0913 in tests/conftest.py:258 (repo-wide
  standing debt, function untouched by this phase); `mypy` → "no issues in 31 files").
  Execute never ran ruff-format → formatted the phase's 17 files; other drifted files
  left alone.
- [x] Step 2: DONE — triggers assessed: /db-audit N/A (no SQL/repo/migration in diff),
  /mock-sync N/A (no bot.* call), /e2e N/A (no feature flow), /perf N/A (no hot path);
  spec/skill trigger FIRED (six skills edited at Execute) → their doc-sync was verified
  at Execute (README `68410b71`, dry SKILL `6edc950e`); /harden-skill × 6 DEFERRED to
  dry-3-fix (owner note in the seeded hand-off's proposals block).
- [x] Step 3: DONE — `tooling/dry/check.sh` → `== dry gate: GREEN ==`; delta read:
  0 new symbols, 0 card candidates (tooling/ out of index scope by design); probe
  cross-check: 0 new jscpd radar pairs this phase → NOTHING recorded in kpi (recording
  either value would fabricate a data point; observation row appended instead); hatch
  line `hatches: 0 (was 0, +0)` → no owner escalation; backlog `### dry` sweep: no such
  rows exist.
- [x] Step 4: DONE — /test-quality on the changed surface: 3 manual mutation proofs on
  the registry guard (A autouse-dropped / B module-unlisted / C body-never-repairs — all
  RED, re-proven after the Step-6 refactor); property tests N/A (state-restoration
  invariant, no input space); Execute's 10 mutation proofs stand (prior ledger, git
  `69226d08`).
- [x] Step 5: DONE — /audit: radon avg A(3.71), 5 C-rank report/render functions
  (recorded; C901 ratchet holds 52/52); vulture 0; bandit -ll 0; pip-audit "No known
  vulnerabilities"; gitleaks on the 22 phase commits → "no leaks found" (the 16
  working-tree hits are `.env`/`.env.test` — untracked + gitignored by design); one
  pre-mortem fragility in the new guard (hand-kept module list) closed with a
  source-grep drift-lock, mutation-proven.
- [x] Step 6: DONE — 6 orthogonal reviewers dispatched (code-reviewer, simplifier,
  silent-failure-hunter, type-design, comment-analyzer, pr-test-analyzer); every
  critical VERIFIED by own reproduction before acting: (1) dataclass-method blindness —
  measured 541/874 methods invisible; (2) blind scan wipes the 582-id baseline greenly;
  (3) hatch dead on decorated defs + --prune DELETES the source comment; (4) hatch delta
  structurally +0. Owner decision 2026-07-12: fire patches now, the rest → dry-3-fix.
  Fire patches shipped in `83ac52cf` (TDD, 8 RED tests first; both exploits re-run dead;
  delta prints honest +1 on fixture). Two own-work findings fixed the same way
  (xdist_group pair removed — inert under worksteal + barred by testing.md; inverted
  conftest comment corrected). Deferred findings → seed
  `docs/development/plans/2026-07-12-dry-3-fix-design.md`.
- [x] Step 7: DONE — final verify AFTER all fixes: `pytest tests/` → 6198 passed,
  1 xfailed; `tooling/dry/check.sh` → GREEN (new prune→check→shrink order live);
  ruff/format/mypy clean on changed files (PLR0913 pre-existing noted above).
- [x] Step 8: DONE — post-work fixes committed: `83ac52cf` (28 files, +481/-103).
- [x] Step 9: DONE — citation-sweep: `2026-07-11-dry-3.md` → hits in ledger.md (this
  rewrite) + backlog.md (row rewritten to dry-3-fix); `handoff/dry-3.md` → hit in
  backlog.md (same rewrite); zero hits in owner-governed files. Deleted the dry-3 plan +
  hand-off (`git rm`); BOTH dry-3 designs + research + review docs KEPT (referenced by
  the dry-3-fix backlog row; delete at dry-3-fix Post-work). Seeded
  `handoff/dry-3-fix.md` (NEXT: Design, no ticks) + backlog row; orphan sweep: every
  plans/ + handoff/ file reachable from a backlog row (dry-4 brief ← dry-4-research row;
  conveyor/WA/call-eval/console/selfopt/cost/CH docs ← their rows).
- process-observations: 2 rows appended this session (probe-KPI no-data branch;
  single-green-run blindness to order-dependent flakes).
