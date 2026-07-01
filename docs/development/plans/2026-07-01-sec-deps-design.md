# sec-deps — design

Phase: **SEC-DEPS**. Chore — bump the CVE-flagged pre-existing core dependencies surfaced by
`pip-audit`. **No behaviour change, no deploy.** First real doc exercising the Gemini reviewer
(dev-design §10). Phase-start commit: `8f0560b2`.

## 1. Problem

### Context
`pip-audit` reports **32 known vulnerabilities across 7 packages** in the current lock:
`aiohttp`, `starlette`, `idna`, `pygments`, `pytest`, `python-dotenv`, `pydantic-settings`.
None is a feature; all are dependency hygiene. The task is to bump each to (at least) its CVE-fix
version, keeping the suite green and the app booting, with **zero behaviour change**.

### Decision drivers
- **CVE clearance** — resolve as many of the 32 as the upstream pins allow.
- **Zero behaviour change** — a security chore must not alter bot behaviour; core-framework
  bumps (aiogram/fastapi) carry behaviour risk and mock-parity obligations → avoid.
- **Durability / regression-proofing** — a bumped transitive dep must not silently slide back
  to a vulnerable version on a future relock.
- **Incrementalism + rollback** — per the backlog: bump incrementally, keep per-package rollback
  cheap (compat surface: aiogram↔aiohttp, fastapi↔starlette, pytest-plugins).
- **Legibility** — a future reader must see *why* each floor exists (which CVE) and which
  residuals are deliberately accepted.

### Success criteria
- `pip-audit` reports **0 vulnerabilities except the documented aiohttp residual** (the ~10
  CVEs blocked by the `aiogram 3.27` `aiohttp<3.14` cap).
- `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/` (+ full `pytests tests/`)
  stays green; `/lint` clean; `create_app()` boots.
- Every bump is expressed as an explicit, commented floor (direct dep or `[tool.uv]`
  constraint) + the regenerated `uv.lock`, committed together.

### Out of scope
- **aiogram bump** (3.27→3.29) — would lift the `aiohttp<3.14` cap and fully clear aiohttp, but
  aiogram is the bot's core framework: bumping it is a behaviour-risk change requiring
  mock-parity + full E2E validation. Surfaced as a follow-up proposal (§7), not this phase.
- fastapi / mcp / claude-agent-sdk bumps — not needed (starlette 1.x resolves under the current
  pins; see §2).
- Any deploy. Any CI job creation (there is no CI test job today per `testing.md`).

## 2. Decision

This is a 7-package chore, not a design-space search — no weighted matrix. The single genuine
fork (aiohttp residual) was put to the owner, who deferred to my recommendation → **Variant A**
(stay in scope, do not bump aiogram). Rationale (residual applicability — corrected after the
Gemini review, §4.4): the ~10 residual CVEs are a **mix** of server-side (`aiohttp.web`, which
runs in our tree **only in `tests/mock_server/`**, never prod) and client-side (CookieJar,
cross-origin-redirect leakage, TLS-SNI). The client-side ones require untrusted endpoints /
attacker-controlled cookie jars, whereas our only aiohttp-client traffic is aiogram→the fixed,
trusted `api.telegram.org` — so practical exposure is **low** (not zero-by-category). Not worth
converting a safe chore into a core-framework behaviour risk; full clearance defers to the
aiogram bump (SEC-DEPS-2, §7).

### The constraint graph (ground truth, from installed `Requires-Dist` + uv resolver)
| Package | Now | Fix (min) | Parent cap | Reachable | Verdict |
|---|---|---|---|---|---|
| aiohttp | 3.13.3 | 3.13.4 / 3.14.x | `aiogram 3.27`: `aiohttp<3.14,>=3.9` | **3.13.5** | clears 11/21; ~10 (3.14.x-only) blocked by cap → residual |
| starlette | 0.52.1 | 1.3.1 | fastapi `>=0.46`, mcp `>=0.27`, sse-starlette `>=0.49.1` — **no upper cap** | **1.3.1** | clears all 6; resolves with **no fastapi/mcp bump** |
| idna | 3.11 | 3.15 | anyio/httpx/requests — unconstrained | **3.18** | clears |
| pygments | 2.19.2 | 2.20.0 | pytest/rich/lizard — unconstrained | **2.20.0** | clears |
| pydantic-settings | 2.13.1 | 2.14.2 | direct dep | **2.14.2** | clears |
| python-dotenv | 1.2.1 | 1.2.2 | direct (dev) + transitive — unconstrained | **1.2.2** | clears |
| pytest | 9.0.2 | 9.0.3 | direct (dev) — unconstrained | **9.1.1** | clears |

Empirically verified (no writes): a `uv lock --dry-run` over the full bump set resolves cleanly
in one pass (143 packages) — starlette 1.3.1 slots under the existing fastapi 0.135.1 / mcp
1.27.2 with **no forced upgrades**; aiohttp lands 3.13.5 under the aiogram cap.

### Mechanism — where each floor lives
- **Direct deps** (declared in `pyproject.toml`) → bump the floor in place:
  `pydantic-settings` (`[project].dependencies`), `pytest` + `python-dotenv`
  (`[dependency-groups].dev`).
- **Transitive-only deps** (not declared anywhere: aiohttp, starlette, idna, pygments) →
  a new `[tool.uv] constraint-dependencies` block of commented security floors. This is the
  regression-proof, self-documenting way to pin a transitive dep up: it constrains the resolver
  without adding a direct dependency, and the comment records the CVE rationale. **Verified**:
  uv accepts `[tool.uv] constraint-dependencies` and applies the floor (probe: `idna>=3.15` →
  resolved 3.18). *(Plan re-verifies exact key syntax against uv docs — context7.)*

Why constraints over lock-only: the committed `uv.lock` alone would hold today, but a fresh
full relock has nothing forcing the floor except the CVE fixes being latest — an explicit
commented constraint documents intent and makes the bump durable by construction.

### pytest minor float (noted, accepted)
Floor `pytest>=9.0.3` (the CVE fix) lets the resolver land **9.1.1** (a minor bump). Kept:
capping `<9.1` is artificial and the full suite is the gate for pytest-asyncio / pytest-xdist
compat. Rollback if it breaks: pin `pytest>=9.0.3,<9.1` (per-package rollback rule).

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | `[project].dependencies`: `pydantic-settings` `>=2.13.1`→`>=2.14.2` | `pyproject.toml` |
| 2 | `[dependency-groups].dev`: `pytest` `>=8.3.5`→`>=9.0.3`; `python-dotenv` `>=1.1.0`→`>=1.2.2` | `pyproject.toml` |
| 3 | New `[tool.uv]` with commented `constraint-dependencies` security floors: `aiohttp>=3.13.4`, `starlette>=1.3.1`, `idna>=3.15`, `pygments>=2.20.0` | `pyproject.toml` |
| 4 | Regenerate lock + sync: `uv lock` → `uv sync` (dev group incl.) | `uv.lock` |
| 5 | Verification gate (§4.5) — full suite + `/lint` + boot smoke; per-package rollback on any break | — (process) |
| 6 | Document the aiohttp residual (blocked by aiogram cap; test-only exposure) + propose follow-up `SEC-DEPS-2` (aiogram bump) | design §7, hand-off |

## 4. Detail

### 4.1 Direct floor bumps (changes 1–2)
Straightforward floor edits; all three have unconstrained parents (or are the top-level
declarant), so the resolver lands the CVE-fixed version. `pydantic-settings 2.14.2` clears
`GHSA-4xgf-cpjx-pc3j`; `python-dotenv 1.2.2` clears `CVE-2026-28684`; `pytest 9.0.3+` clears
`CVE-2025-71176`.

### 4.2 Transitive security floors (change 3)
Add to `pyproject.toml`:
```toml
[tool.uv]
# Security floors — CVE fixes for transitive-only deps (SEC-DEPS, pip-audit 2026-07-01).
# Not direct dependencies; pinned up here so a relock cannot slide back to a vulnerable version.
constraint-dependencies = [
    "aiohttp>=3.13.4",   # CVE-2026-22815/34513-34520/34525 (11 CVEs); capped <3.14 by aiogram 3.27 — resolver lands 3.13.5
    "starlette>=1.3.1",  # PYSEC-2026-161/248/249 + CVE-2026-48817/48818 (6 CVEs)
    "idna>=3.15",        # PYSEC-2026-215 — resolver lands 3.18
    "pygments>=2.20.0",  # CVE-2026-4539
]
```

### 4.3 starlette 0.52→1.3.1 — the one runtime risk (bounded, but real)
Major-version jump, so it gets the most scrutiny and is **first-to-revert** if the gate fails.
The risk is NOT eliminated by app-level import-counting — the Gemini review rightly flagged that
**fastapi is tightly coupled to starlette internals**, so a major starlette bump can break fastapi
regardless of our own imports. What we have are *bounding* factors + an *empirical* gate, not a
proof of safety:
- **Zero direct `starlette` imports** in `apps/`, `libs/`, `main.py`, `webapp/`, `tests/` — all
  web usage flows through fastapi 0.135.1's abstractions (`DishkaRoute`, `APIRouter`,
  `StaticFiles`, response models). This shrinks the *app-level* blast radius only; the
  fastapi↔starlette internal coupling is the real exposure.
- fastapi 0.135.1 pins `starlette>=0.46.0` with **no upper cap**, and mcp/sse-starlette likewise
  — the maintainers signal forward-compat with 1.x (not a guarantee).
- **The actual mitigation is the Execute gate (§4.5), not the import count**: the E2E harness
  (`e2e_bot`) boots the production `create_dp` + FastAPI app against `MockTelegramBot`;
  mock-server validators exercise HTTP/HTML/oversize paths (`testing.md` §18/§26); plus an
  explicit `create_app()` boot smoke + `GET /health` in the gate. Runtime safety is *proven by
  the green suite in Execute*, never asserted in Design.

If it breaks at runtime despite resolving: rollback = drop the `starlette` constraint (revert to
0.52.1), document all 6 starlette CVEs as residual pending an ecosystem/fastapi update, ship the
other six packages. (No 0.x remediation exists — fixes start at 1.0.1.)

### 4.4 aiohttp residual (accepted, documented — corrected per Gemini finding 3)
aiohttp → 3.13.5 (max under `aiogram 3.27`'s `aiohttp<3.14` cap) clears the 11 CVEs fixed in
3.13.4. The ~10 CVEs needing 3.14.0/3.14.1 remain. My initial "all server-side" claim was
**wrong** (verified against the actual CVE descriptions); they split two ways:
- **Server-side (`aiohttp.web`):** pipelined-request DoS (`CVE-2026-54273`), C-parser
  max_line_size bypass (`CVE-2026-54277`), multipart header injection (`CVE-2026-50269`),
  decompression memory (`CVE-2026-54278`), websocket-frame memory (`CVE-2026-54274`), payload
  cleanup (`CVE-2026-54280`). `aiohttp.web` runs in our tree **only in `tests/mock_server/`**
  (the mock Telegram server) — dev/test, never shipped → prod-nil.
- **Client-side:** `CookieJar.load()` untrusted-input RCE (`CVE-2026-34993`), cross-origin
  redirect cookie leak (`CVE-2026-47265`), DigestAuth cross-origin leak (`CVE-2026-54276`),
  host-only cookie downgrade (`CVE-2026-54279`), TLS server_hostname/SNI bypass
  (`PYSEC-2026-237`). Our **only** aiohttp-client traffic is aiogram→the fixed, trusted
  `api.telegram.org`: no loaded/untrusted `CookieJar`, no cross-origin redirects to attacker
  hosts, no `DigestAuthMiddleware`, and SNI-bypass needs an active MITM against a trusted pinned
  endpoint. So each client-side residual is **not reachable by our usage pattern** — low, not
  nil-by-category.

Net: practical residual exposure is low; full clearance requires the aiogram bump → follow-up
`SEC-DEPS-2` (§7).

### 4.5 Verification gate (change 5) — the completeness signal
After `uv lock && uv sync` (Execute), ALL must pass before commit:
1. `pip-audit` → only the documented aiohttp residual remains.
2. `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/` green, then full `pytest tests/`
   (cross-cutting bump). Test-PG container must be up (`compose.test.yaml`).
3. `/lint` (ruff + mypy) clean.
4. Boot smoke: `ENV=test uvicorn main:create_app --factory` starts; `GET /health` 200.
5. **Per-package rollback rule**: if a package breaks the gate, revert *only* that floor
   (direct edit or drop its constraint line), re-lock, re-verify; document it as residual. The
   other bumps ship.

## 5. Grill results

**Pre-mortem — "3 months later, this failed, why?"**
1. *starlette 1.x breaks a prod path the suite doesn't exercise.* → Mitigate: boot smoke +
   `/health` + E2E FastAPI coverage; zero direct starlette imports shrinks blast radius; rollback
   documented (§4.3). Accept residual runtime risk as bounded.
2. *pytest 9.1 breaks a plugin (xdist/asyncio) flakily.* → Mitigate: full suite is the gate;
   rollback = cap `<9.1`. (§2)
3. *A future relock slides a transitive dep back below the CVE fix.* → Mitigate: explicit
   commented `constraint-dependencies` floors make regression structurally impossible. (§4.2)
4. *`uv.lock` not committed → prod `uv sync` resolves differently.* → Mitigate: change 4 commits
   the lock alongside pyproject; single atomic commit.
5. *Residual aiohttp CVE becomes prod-relevant later (we start running an aiohttp server).* →
   Mitigate: documented; `SEC-DEPS-2` follow-up clears it via aiogram bump.
6. *deepeval (dev dep) also pulls aiohttp/pytest/python-dotenv — an upper cap could conflict
   with a new floor (Gemini finding 1).* → **Verified** against deepeval 4.0.7 `Requires-Dist`:
   its only relevant upper caps are `python-dotenv>=1.1.1,<2.0.0` and
   `pydantic-settings>=2.10.1,<3.0.0` — both satisfied by our floors (1.2.2, 2.14.2); `pytest`
   and `aiohttp` are uncapped by deepeval. **No conflict** (also why the dry-run resolved with
   deepeval in the dev group). deepeval + `gemini_eval` tests remain opt-in / dev-only.

**Red-team (hostile reviewer):** "You claim no behaviour change but bumped a major (starlette)."
→ True; that's why starlette gets the boot smoke + explicit rollback and is the one package I'd
revert first. "constraint-dependencies is obscure." → Verified it works + commented inline;
Plan re-checks syntax against uv docs.

**Inversion (what guarantees failure?):** bumping everything blind in one shot with no
per-package rollback, or forgetting the test-PG container so DB tests skip and hide breakage. →
Avoided: incremental floors, explicit rollback rule, gate step 2 requires the container up.

## 6. Self-review + Gemini cross-review
**Author self-review passed.** Checked: no duplication; the single bottleneck (starlette runtime)
is isolated with a rollback; version numbers cross-checked against `pip-audit` fix columns and the
uv dry-run resolution; §3 change list covers every one of the 7 packages + lock + gate + docs;
no contradictions between §2 mechanism and §4 detail; scope is one tight phase (no split needed);
the aiogram-residual assumption is grounded in the real `Requires-Dist` cap, not guessed.

**Gemini cross-review (dev-design §10) — verdict `approved_with_comments`.** 3 findings, all
verified by re-reading the evidence and all applied (none refuted, none needed owner input):
- *Finding 1 (deepeval caps unverified):* real gap → **verified**, no conflict — see §5.6.
- *Finding 3 (residual aiohttp "all server-side"):* my sub-claim was **wrong** → corrected §2 +
  §4.4 (residuals are a server/client mix; exposure low, not nil-by-category).
- *Finding 2 + disagreement (starlette major-bump runtime risk understated by "zero imports"):*
  valid → §4.3 reworded to make the Execute gate — not import-count — the mitigation.
Cost row appended to `docs/development/gemini-costs.csv`.

## 7. Out of scope / follow-ups
- **`SEC-DEPS-2` (owner-proposal, follow-up phase):** bump `aiogram 3.27→3.29` (lifts cap to
  `aiohttp<3.15`) to unlock `aiohttp→3.14.1` and clear the residual ~10 aiohttp CVEs. Behaviour
  risk on the core framework → its own Design→…→Post-work with mock-sync + full E2E. Only worth
  doing if the residual (currently test-only) ever gains prod relevance.
- No deploy this phase (owner authorizes deploys separately).
