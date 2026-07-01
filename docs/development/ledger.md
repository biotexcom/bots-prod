# sec-deps — Design stage ledger

## Step ledger
- [x] Step 1: DONE — Triage → NON-TRIVIAL (real compat decisions: aiohttp `<3.14` aiogram cap + starlette 0.52→1.x major). Not a mechanical one-liner.
- [x] Step 2: DONE — Appetite = a few hours (dependency-hygiene chore, no behaviour change).
- [x] Step 3: DONE — Discover, local + deterministic (no external agents; stated why: the uv resolver + `Requires-Dist` answer feasibility exactly, runtime is verified in Execute not researchable). Evidence: `pip-audit` (32 vulns/7 pkgs), `uv tree --invert` parent graph, installed `Requires-Dist` caps (aiogram `aiohttp<3.14`, fastapi `starlette>=0.46` uncapped), `uv lock --dry-run` full-set resolution (clean, 143 pkgs), `[tool.uv] constraint-dependencies` live probe (works), zero-direct-`starlette`-import grep, aiohttp-only-in-`tests/mock_server/` grep, latest-aiogram PyPI check (3.29 lifts cap to `<3.15`).
- [x] Step 4: DONE — Define = doc §1 (context/drivers/success/out-of-scope).
- [x] Step 5: DONE — Clarify: the one fork (aiohttp residual, Variant A vs B) put to owner; owner deferred → chose **A** (stay in scope) with rationale (residuals low-applicability; aiogram bump = behaviour risk → SEC-DEPS-2).
- [skip] Step 6: SKIPPED — Brainstorm (solution generation) N/A: a 7-package CVE bump has no solution-space to explore; the mechanism is dictated by the constraint graph, not chosen among alternatives.
- [skip] Step 7: SKIPPED — Weighted matrix N/A: not ≥3 options × ≥4 criteria; single fork resolved in §5/Step 5.
- [x] Step 8: DONE — Grill = doc §5 (pre-mortem 6 causes + red-team + inversion), each risk mitigated/accepted/deferred.
- [x] Step 9: DONE — Doc written: `docs/development/plans/2026-07-01-sec-deps-design.md`.
- [x] Step 10: DONE — Self-review passed + Gemini cross-review run (verdict `approved_with_comments`; 3 findings verified by evidence, all applied — 1 real factual fix to §2/§4.4, 2 wording/verification; cost row in `gemini-costs.csv`).
- [x] Step 11: DONE — Owner approved; this ledger + hand-off (`sec-deps.md`, `NEXT: Plan`) + backlog row (committed in `7e6d3ef5` by the parallel Post-work session's shared-file commit) synced; design committed (pre-authorized). Shared-worktree note: the concurrent restructure-finalize Post-work swept my backlog edit into its commit — no loss; my design doc + hand-off committed separately here.
