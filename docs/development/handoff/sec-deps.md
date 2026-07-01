# Hand-off — SEC-DEPS (CVE dependency bumps)

**Backlog row:** `docs/development/backlog.md` → infra → "SEC-DEPS".
**Design:** `docs/development/plans/2026-07-01-sec-deps-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-01-sec-deps.md` (READ FIRST — the zero-context TDD plan).

## Checklist
- [x] Design · commit `9325dc09` (amended `d913a025`)
- [x] Plan · commit `239ca168`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Chore: bump the 7 CVE-flagged pre-existing deps from `pip-audit` (32 vulns) to their fix
versions, keep the suite green + the app booting, **zero behaviour change, no deploy**. Not a
feature. First real doc exercising the Gemini cross-vendor reviewer.

## LOCKED decisions
- **Variant A — do NOT bump aiogram.** Stay in scope; aiohttp caps at 3.13.5 under aiogram 3.27's
  `aiohttp<3.14`. Owner deferred the call → I chose A (residual aiohttp CVEs are low-applicability;
  full clearance is a separate behaviour-risk phase). Do not re-litigate.
- **Mechanism:** direct deps → bump floor in `pyproject.toml`; transitive-only (aiohttp, starlette,
  idna, pygments) → new `[tool.uv] constraint-dependencies` commented block. Verified uv accepts it.
- **starlette 0.52→1.3.1 is IN** (resolves under fastapi 0.135/mcp with no forced bump); it is the
  one runtime risk → **first-to-revert** if the Execute gate fails.
- **pytest floats to 9.1.1** (floor `>=9.0.3`); kept, suite is the gate; rollback = cap `<9.1`.

## SCOPE of next step (Execute)
Execute the 4-task plan (`docs/development/plans/2026-07-01-sec-deps.md`) — each task has exact
commands + expected output. In brief:
- **Task 1** — pin the RED baseline (container up; `pip-audit` 32/7; the 7 before-versions; ruff
  clean; mypy 45/4; **full-suite `passed/failed/skipped` summary line** = the regression baseline).
- **Task 2** — apply the bump: 3 direct-floor edits + the `[tool.uv] constraint-dependencies` block →
  plain `uv lock` (NO `--upgrade`; expect EXACTLY these 7 `Update` lines, nothing else) → `uv sync`.
- **Task 3** — GREEN gate: `pip-audit` → **11 aiohttp-only** residual · full suite no-NEW-failures
  **AND no-NEW-skips** (re-assert container up first) · mypy 45/4 same files · ruff clean · boot smoke
  `create_app()` + `GET /health` 200 · per-package rollback playbook (starlette first-to-revert).
- **Task 4** — assert branch == `master`, then atomic commit of `pyproject.toml` + `uv.lock`.

All 4 pyproject edits + the exact expected `uv lock` output are copy-paste-ready in the plan.
The full uv API sweep is DONE (plan's GROUND-TRUTH ledger) — Execute just runs it.

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-07-01-sec-deps.md` — the TDD plan (Global Constraints has the exact
   floors + expected landed versions; Tasks 1–4 have the commands; GROUND-TRUTH ledger has the uv facts).
2. `docs/development/plans/2026-07-01-sec-deps-design.md` — the full spec (§4.4 aiohttp residual, §4.5 gate).
3. `.claude/rules/testing.md` §1 — the single-source test command; full `pytest tests/` IS mandated
   for cross-cutting changes (a dep bump is one — do not let a reviewer talk you out of it).

## GOTCHAS
- **`pip-audit` skips the `call-bot` package itself** ("Dependency not found on PyPI") — that line is
  NORMAL noise, not a finding.
- **aiohttp residual = 11 CVEs, NOT 10** (design was off-by-one). Verified from the live `pip-audit`
  fix columns: **10** aiohttp CVEs are fixed by 3.13.4 (reachable), **11** need 3.14.0/3.14.1 (blocked
  by the aiogram cap → residual). The constraint comment now says "10 CVEs"; the post-bump gate
  expects `Found 11 known vulnerabilities in 1 package` (aiohttp only). Don't chase the residual.
- **Plan-verified (uv 0.11.25, real `uv lock --dry-run`):** the full bump set resolves in one pass,
  exit 0, moving **EXACTLY the 7 target packages** — no other adds/removes/downgrades/transitive
  drift. starlette 0.52→1.3.1 pulls no new/changed transitives. Use **plain `uv lock` — never
  `--upgrade`** (preferential resolution = minimal churn). A floor↔cap conflict fails LOUD
  (`No solution found`), never a silent downgrade — if you see that, rollback the offending floor.
- **mypy baseline = 45 errors in 4 TEST files** (test_slotting 34, test_lab_intake_service 8,
  test_config 2, test_claude_pools_di 1 — sum 45). Count with `mypy … | grep ' error: '` — a plain
  file grep counts the **3 `note:` lines too and shows 48** (this bit the Plan self-review; Gemini's
  T-arm caught it). The gate wants "same 45/4, no NEW errors" — NOT absolute zero.
- **Test-PG container must be UP AT THE GATE, not just at the start** — a drop between baseline and
  gate makes DB tests SKIP silently → FALSE green (design §5 inversion). The plan re-asserts
  container-up in Task 3 step 2 AND compares the `skipped` count, not only `failed`. `dev-pg-test-1`
  was Up/healthy this session.
- **Gemini A/B measurement done (owner asked):** two `gemini_review` calls, identical input, differing
  only in `self_review` (K=honest, T=withheld). T caught the mypy 48-vs-45 blind spot K missed; K's
  extra findings just echoed my self-review. 3 confirmed findings applied, 1 refuted. Full K-vs-T
  numbers are in the plan's "Gemini cross-review + A/B" section — owner decides if the withhold
  protocol becomes standard (see Owner-proposals below).
- **starlette is a MAJOR bump (0.52→1.x).** Zero direct starlette imports in our code, but fastapi is
  internally coupled to starlette (Gemini's valid point) — the boot smoke + E2E suite is the real proof,
  not the import count. If it breaks: drop the starlette constraint, ship the other six, document 6
  residual starlette CVEs (no 0.x fix exists).
- **deepeval caps checked:** `python-dotenv<2.0.0`, `pydantic-settings<3.0.0` — both satisfied by our
  floors; `pytest`/`aiohttp` uncapped by deepeval. No resolver conflict (why the dry-run was clean).
- **Commit the `uv.lock`** alongside pyproject in the SAME commit — a prod `uv sync` reads the lock.
- `pyproject.toml` IS editable by the cycle (only `.claude/rules/*`, `CLAUDE.md`, settings, hooks are
  read-only). No owner permission needed for the pyproject/uv.lock edits.

## NEXT
Execute — invoke `dev-execute` → apply the 4-task plan, commit `pyproject.toml` + `uv.lock`.

## OUT of scope
- aiogram bump (→ SEC-DEPS-2, a separate future phase). fastapi/mcp/claude-agent-sdk bumps. Any deploy.
  Any CI job. Any behaviour change.

## ⚠️ Owner — proposals (surfaced this Design session, NOT applied)
The Gemini reviewer (`libs/llm/gemini/*` + `dev-design §10`) is owner-governed — proposals only:
1. **Feed the reviewer real code, not a summary.** At Plan/Execute pass the actual `git diff` + key
   source excerpts (cheap) so its findings are grounded, not "please verify X".
2. **Honest blind-spot test — NOW RUN at Plan (owner-requested A/B).** Two `gemini_review` calls,
   identical `document`/`diff`/`rules`, differing ONLY in `self_review`: **K**=honest, **T**=withheld.
   **Result:** T surfaced **1 confirmed NEW finding K missed** — a real mypy 48-vs-45 arithmetic
   inconsistency my honest self-review AND the K arm (anchored on it) both overlooked. K's 2 extra
   confirmed findings just elaborated my own self-review's "re-confirm the baseline" seed (echo, not
   blind-spot). One finding ("full-suite run violates single-source") was REFUTED in both arms.
   **Takeaway:** withholding the self_review made Gemini re-derive facts instead of mirroring the
   author — it caught a genuine blind spot. Cost = 2×~$0.08. **Decision for owner:** make the
   withhold-self_review (or a 2nd independent-pass) protocol STANDARD for code stages? Evidence now
   points yes. (Full K-vs-T table: plan §"Gemini cross-review + A/B".)
3. **(Heavy, likely a SELFOPT sub-phase)** an agentic, read-only-FS Gemini reviewer that verifies claims
   itself — only if 1–2 prove insufficient. Trade-off: ×10–50 cost/latency + sandbox/security surface;
   Post-work already has agentic Claude review (`/pr-review-toolkit:review-pr`), so the cheap text-level
   cross-vendor niche may be the right scope for this tool.
