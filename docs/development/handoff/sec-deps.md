# Hand-off — SEC-DEPS (CVE dependency bumps)

**Backlog row:** `docs/development/backlog.md` → infra → "SEC-DEPS".
**Design:** `docs/development/plans/2026-07-01-sec-deps-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet (this session is NEXT).

## Checklist
- [x] Design · commit `9325dc09`
- [ ] Plan · commit `<hash>`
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

## SCOPE of next step (Plan)
Write the zero-context TDD plan for the bump. Concrete change set (design §3):
1. `pyproject.toml [project].dependencies`: `pydantic-settings>=2.13.1` → `>=2.14.2`.
2. `pyproject.toml [dependency-groups].dev`: `pytest>=8.3.5`→`>=9.0.3`; `python-dotenv>=1.1.0`→`>=1.2.2`.
3. `pyproject.toml` NEW `[tool.uv] constraint-dependencies`: `aiohttp>=3.13.4`, `starlette>=1.3.1`,
   `idna>=3.15`, `pygments>=2.20.0` (each commented with its CVE).
4. `uv lock` → `uv sync` (regenerate + install the lock).
5. Verification gate (design §4.5): `pip-audit` (only aiohttp residual left) · full suite green
   (test-PG container up: `docker compose -f deployment/dev/compose.test.yaml up -d`) · `/lint` ·
   `create_app()` boot + `GET /health` 200 · per-package rollback rule.

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-07-01-sec-deps-design.md` — the full spec (§3 change table, §4 detail,
   §4.5 gate, §5 grill).
2. `.claude/rules/testing.md` §1 — the single-source test command + the test-PG container requirement.
3. **context7 FULL API sweep (per owner feedback):** confirm the exact `[tool.uv] constraint-dependencies`
   key + syntax in the CURRENT uv version — do NOT trust the design's probe as final; verify errors/edge
   cases too. Also confirm `uv lock` / `uv sync` invocation flags.

## GOTCHAS
- **`pip-audit` skips the `call-bot` package itself** ("Dependency not found on PyPI") — that line is
  NORMAL noise, not a finding.
- **aiohttp residual is EXPECTED to remain** after the bump (~10 CVEs needing 3.14.x, blocked by the
  aiogram cap). The gate's "pip-audit clean" means "clean EXCEPT the documented aiohttp residual" —
  don't chase it.
- **Test-PG container must be UP** or DB tests SKIP silently and hide a starlette/aiohttp breakage —
  the gate is false-green without it (design §5 inversion).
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
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-01-sec-deps.md` (TDD plan).

## OUT of scope
- aiogram bump (→ SEC-DEPS-2, a separate future phase). fastapi/mcp/claude-agent-sdk bumps. Any deploy.
  Any CI job. Any behaviour change.

## ⚠️ Owner — proposals (surfaced this Design session, NOT applied)
The Gemini reviewer (`libs/llm/gemini/*` + `dev-design §10`) is owner-governed — proposals only:
1. **Feed the reviewer real code, not a summary.** At Plan/Execute pass the actual `git diff` + key
   source excerpts (cheap) so its findings are grounded, not "please verify X".
2. **Honest blind-spot test.** On code stages, consider NOT handing it your own `self_review` verbatim
   (or a second independent-pass call) — this Design run showed 2/3 findings just echoed my self_review;
   the only real catch (aiohttp server/client mix) I had half-flagged myself. Net value this run ≈ one
   $0.07 fix. We don't yet know its true blind-spot-catching ability because the test wasn't independent.
3. **(Heavy, likely a SELFOPT sub-phase)** an agentic, read-only-FS Gemini reviewer that verifies claims
   itself — only if 1–2 prove insufficient. Trade-off: ×10–50 cost/latency + sandbox/security surface;
   Post-work already has agentic Claude review (`/pr-review-toolkit:review-pr`), so the cheap text-level
   cross-vendor niche may be the right scope for this tool.
