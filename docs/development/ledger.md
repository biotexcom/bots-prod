# Execute ledger — SEC-DEPS (CVE dependency bumps)

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan `2026-07-01-sec-deps.md` loaded + reviewed (no concerns); house rules override worktree/branch/merge (all work on `master`).
- [x] Step 2: DONE — 4-task plan executed (baseline → 4 pyproject edits + `uv lock`/`uv sync` → gate → commit). TDD framing per plan: no Python authored; the full suite is the regression oracle (RED baseline Task 1 → GREEN gate Task 3).
- [x] Step 3: DONE — completion gate: ruff clean; mypy 45/4 (same files, `grep ' error: '`); suite 5396 passed/1 xfailed/0 failed/0 skipped (== Task 1 baseline); pip-audit 11 aiohttp-only residual; boot smoke /health 200. Each claimed on fresh command output.
- [x] Step 4: DONE — checkpoint commits: `c2dc7874` (plan-doc deviation), `55ddfb01` (atomic pyproject+uv.lock).
- [x] Step 5: DONE — two divergences handled, not drifted: (a) `uv sync` removed 5 EXTRANEOUS venv pkgs (pyngrok/pdfplumber/pdfminer-six/pypdfium2/pillow) never in the lock, zero imports codebase-wide → harmless venv↔lock reconciliation, orthogonal to the bump; (b) full-uvicorn boot smoke env-blocked by unprovisioned local Bot API server (pre-existing, not the bump) → plan Task 3 step 5 amended (`c2dc7874`) + equivalent ASGI TestClient proof. No scope creep: only pyproject.toml + uv.lock changed in the codebase.
- [x] Step 6: DONE — `tighten-types`/`try-except` N/A (no Python authored — only TOML + generated lock); `/prove-pure-move` N/A (not a mechanical move); doc finalization / knowledge-sync N/A (dep bump = zero feature behaviour change). Suite re-confirmed green (5396) at the gate.
- [x] Step 7: DONE — this ledger written; hand-off set to `NEXT: Post-work` + backlog row updated; committed (pre-authorized).

## Baseline vs post-bump (regression evidence)
| Signal | Task 1 baseline | Task 3 post-bump | Verdict |
|---|---|---|---|
| pip-audit | 32 vulns / 7 pkgs | 11 vulns / 1 pkg (aiohttp only) | 21 cleared, 11 residual (aiogram-cap-blocked) |
| full suite | 5396 passed, 1 xfailed, 0 failed, 0 skipped | 5396 passed, 1 xfailed, 0 failed, 0 skipped | identical — no new failures/skips |
| mypy | 45 errors / 4 test files | 45 errors / same 4 files | unchanged |
| ruff | clean | clean | unchanged |
| boot | (n/a) | create_app() OK + /health 200 (ASGI TestClient) | starlette 1.3.1 serves |

Landed versions: aiohttp 3.13.5, starlette 1.3.1, idna 3.18, pygments 2.20.0, pydantic-settings 2.14.2, pytest 9.1.1, python-dotenv 1.2.2. No rollback needed.
