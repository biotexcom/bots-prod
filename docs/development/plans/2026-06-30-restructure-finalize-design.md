# restructure-finalize — design (repo restructure, final phase)

**Status:** Design — awaiting owner sign-off (2026-06-30).
**Sequence:** LAST phase of the restructure chain — runs **AFTER `apps/` move + gemini-reviewer land**.
Order: `libs/` reorg ✓ → `apps/` move → `docs/`+process-rules ✓ → `ai/` brain-bundles ✓ → gemini-reviewer → **this (finalize)**.
**Scope:** two cohesive work-streams in one final phase (owner choice A, 2026-06-30):
**W1 — test speed + reliability** (the engineered, researched core) and **W2 — deploy-readiness finalization**
(leftover sweep, `others/`, ignore-file + packaging + `BASE_DIR` fixes, deployment simplification verify, server-cleanup runbook, cross-phase deploy audit).
**No bot behaviour change. No deploy** — everything lands on `master` (`git merge`), the actual prod deploy is a later, separately-authorized step.

**Prod-readiness is scoped to EXACTLY the delta of the 5 restructure phases — nothing else.** Those phases are: (1) `libs/` reorg, (2) `apps/` move, (3) `docs/`+process-rules reorg, (4) `ai/` brain bundles, (5) gemini-reviewer. The only prod-relevant changes they introduced are: import paths now `apps.<proj>` / relocated `libs/` ; `ai/**` ships as committed files (the old setup-script build phase is gone); `deployment/` split into `prod/`+`dev/`; `pyproject` packages → `["apps","libs"]`; `BASE_DIR`. We verify **only** that this refactor delta builds + boots — we do NOT touch unrelated prod config, secrets, scaling, or hardening. This is a refactor-finalization, not a prod-hardening pass.

> All paths below assume the **post-`apps/`-move** layout (`apps/<proj>/`, `tests/apps/<proj>/`,
> `deployment/prod|dev/`). Exact reference counts are re-grepped at Plan against the landed layout.

---

## 1. Problem

**Context.** The restructure (libs → apps → docs → ai → gemini) leaves the repo *structurally* clean but not yet
*deploy-clean*: untracked leftovers (`contacts/other.csv`, regenerable caches) clutter the tree, a few owner-governed
deploy knobs are stale or wrong (`pyproject` wheel-packages missing `lab`/`ad_telegram`; `BASE_DIR` points at `libs/`
after libs-reorg), the Docker/compose split is mid-simplification (`ai/` now ships as committed files, no build-script
phase), and there is no written runbook for what to clean on the eventual deploy. Separately, the test suite is
**structurally under-parallelized**: 74 `@call_bot_db` modules are pinned to one xdist worker, so a 16-core box runs at
~4 effective cores (measured: 32.5 s wall, 404 % CPU).

**Decision drivers.**
- **Deploy confidence** — after this phase the restructured repo must build + boot cleanly (`import main`, `docker build`, full suite green) with zero stale knobs.
- **Test speed** — minimize wall-clock to the honest floor without buying flakiness.
- **Reliability** — parallelism must *remove* races (isolated DBs), never add them.
- **No behaviour change / no deploy** — pure tooling + tree hygiene; deploy stays a later authorized step.
- **Owner-governed discipline** — rule/`CLAUDE.md`/skill edits only within the authorized restructure scope.

**Success criteria.**
- Full `pytest tests/` green and **≈10 s (reliably < 15 s)** on the 16-core LAB, repeatably at `-n16` (no new flakes across ≥5 runs).
- `import main` OK · `docker build` (prod) OK incl. `import apps.<proj>` smoke · `mypy`/`ruff` clean.
- Tree carries no untracked clutter; `.gitignore`/`.dockerignore`/`pyproject`/`BASE_DIR` all correct for the `apps/` layout.
- A written, un-executed server-cleanup runbook exists for the future deploy.

**Out of scope.** Any bot behaviour change · the actual prod deploy · `apps/` move itself (its own phase) · gemini-reviewer build · fixing the 3 pre-existing `qa/owner_report` failures (separate known bug — see §5).

---

## 2. Decision

Two streams, one phase (owner choice A). The only non-obvious decision was the **test-Postgres strategy (D1)** — decided **variant 2** (dedicated disposable tuned PG), and the **isolation primitive**, forced by a hard constraint.

**D1 — test Postgres: dedicated disposable tuned instance (chosen).** A throwaway `postgres:17` with data-dir on **tmpfs** and durability off (`fsync/synchronous_commit/full_page_writes=off`) under `deployment/dev/compose.test.yaml`, used by both LAB and CI. Rejected the minimal "tune the native PG" variant because the native LAB Postgres also holds `bots_dev` — durability-off flags must never touch it. The disposable instance is safe (lost on restart, by design) and stacks the I/O multiplier on top of parallelism.

**Isolation primitive — template-clone + TRUNCATE, NOT rollback-per-test (forced).** The code-under-test acquires connections from its **own** Dishka-managed `asyncpg.Pool` — a *different* connection than any test-opened transaction — so the classic "wrap each test in a transaction and ROLLBACK" trick cannot undo the bot's writes (and async SQLAlchemy's `after_transaction_end` hook doesn't exist; we're on raw asyncpg anyway). Realistic primitive: **one database per worker, cloned from a pre-migrated template**, with per-test `TRUNCATE … RESTART IDENTITY` for intra-worker isolation. This is the central design constraint; everything in W1 follows from it.

**Distribution — `worksteal` + delete `xdist_group`.** Once every worker has its own DB, the `xdist_group("call_bot_db")` that pinned DB tests to one worker is obsolete → delete it and switch `--dist loadgroup` → `worksteal` (idle workers steal queued tests; balances uneven DB-test durations better than load/loadscope). `worksteal` does not honor group scheduling — fine, the whole point is to have no groups.

(No weighted matrix: W2 items are mechanical; W1's two forks each had one dominant constraint — durability-safety for D1, own-pool-async for the primitive.)

---

## 3. Changes — overview (numbered; the completeness gate — owner-approved 2026-06-30)

### W1 — test speed + reliability
| № | What changes | Files |
|---|---|---|
| 1 | **DB-per-worker from a migrated template** — build `bots_test_template` once (`run_migrations`), clone `bots_test_<worker_id>` per worker via `CREATE DATABASE … TEMPLATE`, `DROP … WITH (FORCE)` on teardown; handle `worker_id=="master"` (`-n0`); single-builder gate (advisory lock / file lock) | `tests/conftest.py`; `tests/apps/{call_bot,potential,lab}/scenarios/conftest.py`; `tests/apps/lab/conftest.py` |
| 2 | **Pools read the worker DSN** — `test_pool` + scenario/e2e pools build DSN from `worker_id` (not fixed `DATABASE_TEST_URL`); size `pool.max` under the connection budget | `tests/conftest.py`; scenario conftests; `tests/mock_server/e2e_harness.py` |
| 3 | **Delete `xdist_group("call_bot_db")`** (74 modules) + `--dist loadgroup` → **`worksteal`** | 74 `tests/apps/**` modules; `pyproject.toml` `addopts` |
| 4 | **Per-test isolation → `TRUNCATE … RESTART IDENTITY`** (keep FK-safe order; derive table list to stay drift-proof); runs in parallel now | `tests/conftest.py` (`delete_call_bot_data` → truncate) |
| 5 | **`asyncio_default_fixture_loop_scope = "session"`** — kills v1.0 deprecation, aligns session pool/loop | `pyproject.toml` |
| 6 | **Dedicated tuned test Postgres** (D1 v2) — `compose.test.yaml`: tmpfs data-dir, `fsync/synchronous_commit/full_page_writes=off`, `autovacuum=off`, **`max_connections≈300`**, `:5433` | `deployment/dev/compose.test.yaml` (new); `.env.test` (`DATABASE_TEST_URL` + `DATABASE_TEST_ADMIN_URL` → `:5433`) |
| 7 | **Worker-count + startup tune** — measure `-n auto` vs `-n logical`/light oversubscribe on LAB (keep `auto` in CI); one-off `-X importtime` audit of heavy conftest imports | `pyproject.toml` (LAB note only); conftest imports if a hotspot found |
| 8 | **Reliability gate** — full suite green at `-n16` ×≥5; document the 3 `qa/owner_report` fails as pre-existing-broken (fail at `-n0` too), not a race | doc only (`dev-setup.md` test section) |

### W2 — deploy-readiness finalization (post-`apps/`)
| № | What changes | Files |
|---|---|---|
| 9 | **Untracked-leftover sweep** — new gitignored `others/`; `git`-untracked-but-keep data → `others/` (`contacts/other.csv`, code-unreferenced → move not delete); delete regenerable junk (root `__pycache__/`, stray `*.pyc`); remove now-empty `contacts/` | tree; `others/` (new, gitignored) |
| 10 | **`.gitignore` final** — add `others/`; verify `contacts`→drop or keep, `.hypothesis`, caches; remove stale entries | `.gitignore` |
| 11 | **`.dockerignore` final audit** — already ai-era-correct; re-verify under `apps/` (project paths, add `others`, `scripts` stays excluded) | `.dockerignore` |
| 12 | **`pyproject` packaging** — was `["call_bot","libs","potential","qa"]` (**missing `lab`+`ad_telegram`**); owner already set `packages = ["apps","libs"]` (2026-06-30) → this item now just **verifies** editable + wheel resolve `apps.<proj>`/`libs` | `pyproject.toml` (verify only) |
| 13 | **`BASE_DIR` fix** — `libs/core/config.py` `BASE_DIR` resolves to `libs/`; point to repo root; conscious (changes which local `.env` loads; prod unaffected — `.env` is dockerignored) | `libs/core/config.py` |
| 14 | **Deployment-simplification verify** — Dockerfile `COPY apps/`, prod/dev compose paths, no build-script phase (`ai/` ships as files); confirm `scripts/migrate_to_local_bot_api.md` stays (referenced ×4) but excluded from image | `deployment/prod/Dockerfile`, `deployment/{prod,dev}/compose*.yaml` |
| 15 | **Server-cleanup runbook** (NOT executed) — what to remove on the future deploy: stale `/app/scripts` build artifacts, old brain-setup dirs, `/app/.claude/projects` (per claude-sdk-memory note), any pre-`apps/` paths | `deployment/CLEANUP-ON-DEPLOY.md` (new) |
| 16 | **Cross-phase deploy-readiness checklist** — after libs+apps+ai+this: `import main` · `docker build` smoke · full suite green · no stale `from <proj>` imports | checklist in this design's §4.16 + acceptance |
| 17 | **Document the always-on test-DB container in the rules** (owner-authorized) — how to bring up / leave running / kill for good + "always running, bothers nobody" | `.claude/rules/dev-setup.md` (runbook) + one-line pointer in `.claude/rules/testing.md` |

---

## 4. Detail

### W1 — test speed

#### 4.1 DB-per-worker template fixture (the keystone)
Session-scoped, in root `tests/conftest.py`. Pattern (from research, adapted to our `run_migrations` + asyncpg + peer/`:5433` auth):

```python
ADMIN_DSN  = os.environ["DATABASE_TEST_ADMIN_URL"]   # → .../postgres on :5433
TEMPLATE_DB = "bots_test_template"

@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def worker_db_url(worker_id: str) -> AsyncIterator[str]:
    # 1) single builder migrates the template (advisory lock + EXISTS gate)
    await _ensure_template_built(ADMIN_DSN, TEMPLATE_DB)   # run_migrations into template, ONCE
    # 2) each worker clones its own DB from the template (ms-fast file copy)
    db = "bots_test" if worker_id == "master" else f"bots_test_{worker_id}"
    admin = await asyncpg.connect(ADMIN_DSN)
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{db}" TEMPLATE "{TEMPLATE_DB}"')
    finally:
        await admin.close()
    yield ADMIN_DSN.rsplit("/", 1)[0] + f"/{db}"
    admin = await asyncpg.connect(ADMIN_DSN)
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
    finally:
        await admin.close()
```

- **`_ensure_template_built`** — `pg_advisory_lock(<const>)` on the admin connection, then `EXISTS` check; the first worker runs `run_migrations` into the template and **closes every connection to it** (else `CREATE … TEMPLATE` fails with "source database is being accessed"); others find it built and skip. Idempotent across the whole `-n16` session.
- **`worker_id=="master"`** keeps `-n0` (single-process debugging) working against plain `bots_test`.
- **`DROP … WITH (FORCE)`** (PG 13+) terminates stragglers so teardown never hangs.

#### 4.2 Pools read the worker DSN
`test_pool` (and the scenario/e2e session pools) depend on `worker_db_url` instead of reading `DATABASE_TEST_URL` directly. `pool max_size` chosen so **`workers × max_size + e2e/admin ≤ max_connections`** (see 4.6). The scenario conftests currently call `run_migrations(test_pool)` — that responsibility moves into the template build (4.1); the per-worker DB arrives already-migrated via the clone, so those calls are dropped.

#### 4.3 Delete the group, switch to worksteal
Remove `pytestmark = pytest.mark.xdist_group("call_bot_db")` (and the inline marker in E2E module-marker lists) from the 74 modules. `pyproject` `addopts`: `--dist loadgroup` → `--dist worksteal`. **Atomicity rule:** the group is removed in the *same* change that introduces per-worker DBs — removing it earlier would unleash races on the shared schema. (The E2E `loop_scope="session"` + `timeout(30)` markers stay.)

#### 4.4 TRUNCATE isolation
`delete_call_bot_data` → `TRUNCATE <tables> RESTART IDENTITY CASCADE` in one statement (faster than N DELETEs, resets sequences so id-stable tests hold). Keep the `information_schema` EXISTS guard for pre-migration safety. To stay drift-proof, derive the table set from the `call_bot` schema (or keep the explicit list under the existing cleanup contract) — Plan picks; either way it runs per-worker, in parallel.

#### 4.5 Loop scope
`asyncio_default_fixture_loop_scope = "session"` so the session pool and tests share one loop (a function-scoped loop would close under the session pool → "Event loop is closed"). Audit fixtures for stray `asyncio.run` / `new_event_loop()` before flipping; full-suite gate confirms.

#### 4.6 Dedicated tuned test Postgres (D1 v2)
`deployment/dev/compose.test.yaml`:
```yaml
services:
  pg-test:
    image: postgres:17
    environment: { POSTGRES_USER: test, POSTGRES_PASSWORD: test, POSTGRES_DB: bots_test }
    tmpfs: [ /var/lib/postgresql/data ]          # data dir in RAM
    restart: unless-stopped                      # survives LAB reboots; up once, leave it
    command: >
      postgres -c fsync=off -c synchronous_commit=off -c full_page_writes=off
               -c wal_level=minimal -c max_wal_senders=0 -c autovacuum=off
               -c max_connections=300 -c shared_buffers=512MB
    ports: ["5433:5432"]
```

**Container lifecycle (decided 2026-06-30).** On **LAB it stays up indefinitely** — separate port/process from the bot + native PG, data in tmpfs (auto-clears on restart, template rebuilds in 1–2 s), a few hundred MB RAM. Bring it up **once** (`docker compose -f deployment/dev/compose.test.yaml up -d`); `restart: unless-stopped` survives reboots; `… down` only if reclaiming RAM. No per-session up/down ritual (each `down` would just force a template rebuild for no gain). The native systemd Postgres is untouched — it keeps serving `bots_dev` for the locally-run bot; only `pytest` points at `:5433`. In **CI** the container is job-scoped (up at job start, down at end) automatically. A session-scoped conftest pre-check skips with a clear "bring up `compose.test.yaml`" message if `:5433` is down (no auto-start from pytest — keeps the test/docker coupling simple).
`.env.test`: `DATABASE_TEST_URL=postgresql://test:test@localhost:5433/bots_test`, add `DATABASE_TEST_ADMIN_URL=postgresql://test:test@localhost:5433/postgres`. **Connection budget:** 16 × pool-max(10) = 160 + e2e/admin → `max_connections=300` is the safety margin (the single most likely flake source if left at default 100). Local dev + CI bring it up before tests; a conftest pre-check skips with a clear "run `compose.test.yaml` up" message if `:5433` is down (ergonomics — documented in `dev-setup.md`).

**CI caveat (flag for Plan):** GitHub Actions `services:` containers don't expose a clean tmpfs mount; in CI run `pg-test` as an explicit `docker run --tmpfs …` step (or accept durability-off-without-tmpfs — still a win). CI cores are 2–4, so the parallelism share is smaller there; the durability multiplier still applies.

#### 4.7 Worker count + startup
On LAB, measure `-n auto` (=16 physical) vs `-n logical`/light oversubscribe (DB-bound tests wait on PG, so ~20–24 can edge out 16) — bounded by `max_connections`. Keep `-n auto` in CI. One-off `python -X importtime` to catch a pathological top-level conftest import (e.g. eagerly importing the full Dishka container / anthropic) and push it into a fixture. This is single-digit-seconds territory — do the audit once, don't over-tune.

#### 4.8 Reliability gate
Full suite green at `-n16`, ≥5 consecutive runs, no flakes. Record that `tests/apps/qa/scenarios/test_owner_report_e2e.py` (3 tests) **fails at `-n0` in 1.5 s** → pre-existing-broken, not a parallelism race; left for its own bug (not blamed on this phase, not fixed here).

### W2 — deploy-readiness (post-`apps/`)

#### 4.9–4.11 Leftover sweep + ignore files
`others/` (gitignored + dockerignored) is the parking lot for keep-but-untracked, non-code local artifacts — one-off data dumps, import CSVs, manual SQL, scratch exports — so they never litter the root nor risk being committed/baked into the image. **Today it holds exactly one file:** `contacts/other.csv` (13 KB real PII import data, **referenced by no code/test** — grep-confirmed) → `git`-less move to `others/`; then remove the now-empty `contacts/`. The folder is *not* pre-populated beyond that — `git ls-files --others` is otherwise empty (everything else untracked is caches or `.env` secrets, left as-is). Caches (`.hypothesis/`, `.mypy_cache`, `.pytest_cache`, root `__pycache__/`, stray `*.pyc`, `.ruff_cache`) are deleted, not moved (already ignored, regenerable — `.hypothesis/` is the Hypothesis example/replay cache, rebuilt on the next test run).

**Keep the root pristine — redirect the Hypothesis DB into `others/`.** Hypothesis creates `.hypothesis/` at CWD (repo root) whenever a property test runs. Configure it once in `tests/conftest.py` to write under the already-ignored `others/`:
```python
from hypothesis import settings
from hypothesis.database import DirectoryBasedExampleDatabase
settings.register_profile("default", database=DirectoryBasedExampleDatabase("others/.hypothesis"))
settings.load_profile("default")
```
So the example/replay DB lands at `others/.hypothesis/` and never reappears at root; delete the old root `.hypothesis/`. (Optional, offered: the same root-cleanup can be done for `pytest` (`cache_dir`), `mypy` (`cache_dir`), and `ruff` (`cache-dir`) by pointing each under `others/` — not required; `__pycache__` is per-package and stays.) Regenerable junk (root `__pycache__/`, stray `*.pyc`, caches) → delete (already ignored, never tracked). `.gitignore`: add `others/`, drop the now-moot `contacts` line, keep cache/`.hypothesis` entries. `.dockerignore`: already ai-era-correct (scripts excluded, `ai/**` ships); re-verify project paths read `apps/`, add `others`.

#### 4.12 Packaging
The old `packages` list omitted `lab` + `ad_telegram` (a latent gap — those projects weren't in the wheel). Owner already set `packages = ["apps", "libs"]` (2026-06-30), so this item is now **verify-only**: confirm `uv` editable install + a wheel build resolve `apps.<proj>` and `libs` once the `apps/` tree exists on disk.

#### 4.13 BASE_DIR
`libs/core/config.py`: `BASE_DIR` currently `parents[1]` → resolves to `libs/` (since config moved to `libs/core/` in libs-reorg). Point at repo root (`parents[2]`). Conscious behaviour note: a *local* non-test run would then load `repo/.env` (today none loads); prod unaffected (`.env` dockerignored, never in image); tests unaffected (`conftest` preloads `.env.test` into `os.environ`). Done deliberately, with a full-suite + `import main` gate.

#### 4.14 Deployment-simplification verify (refactor delta only)
"Minimal" here = **minimal change, full coverage**: touch only what the 5 phases made stale, but verify every one of those exhaustively. Concretely, confirm in `deployment/prod/Dockerfile` + `deployment/{prod,dev}/compose*.yaml`:
- `COPY apps/ …` (was `COPY call_bot …`) and the image smoke `python -Ic "import apps.call_bot"` (was `import call_bot`);
- **no setup-script build phase** anywhere (`ai/**` is committed and copied as-is — grep the Dockerfile for any `scripts/`-run / brain-build step and confirm it's gone);
- compose `build:` context = repo root (Dockerfile moved under `deployment/prod/`), volume + `backup/*.sh` paths point at `deployment/prod/`;
- `scripts/` keeps its one **referenced** runbook (`migrate_to_local_bot_api.md`, cited by `docs/system/apps/lab/intake.md` ×2 + `deployment/.../compose.yaml` ×2) and stays `.dockerignore`d — not deleted, not in the image.
Nothing outside this list is changed (no new prod env, secrets, scaling, or hardening — out of scope).

#### 4.15 Server-cleanup runbook (not executed)
`deployment/CLEANUP-ON-DEPLOY.md` — a checklist for the *future* authorized deploy: remove stale `/app/scripts` build artifacts, any pre-`apps/` import paths baked in old images, old brain-setup dirs, and `/app/.claude/projects` (per the claude-sdk-memory deploy note). Written only — **this phase performs no deploy and no server action.**

#### 4.16 Cross-phase deploy-readiness checklist (the "nothing forgotten" gate)
The exhaustive final gate that the whole 5-phase refactor stack is shippable — run, in order:
1. `python -Ic "import main"` succeeds (boot wiring resolves under `apps.<proj>` / relocated `libs/`).
2. `docker build -f deployment/prod/Dockerfile .` (repo-root context) succeeds, incl. the `import apps.<proj>` smoke inside the image.
3. Full `pytest tests/` green on the new test-container infra.
4. `grep -rn "from \(call_bot\|potential\|lab\|qa\|ad_telegram\)" --include=*.py .` outside `apps/` returns **zero** (no stale top-level imports survived the move).
5. `grep` for any `ai/`-build / setup-script invocation in `deployment/**` returns zero (build phase truly gone).
6. `mypy` + `ruff` clean.
If every line passes, the refactor is deploy-safe to merge into `main` — the actual deploy stays a later authorized step (§4.15 runbook).

#### 4.18 Test-DB container — rule/runbook text (owner-authorized rule edit)
`.claude/rules/testing.md` + `.claude/rules/dev-setup.md` are owner-governed; the owner **authorized this specific edit on 2026-06-30**. Execute adds this verbatim block to `dev-setup.md` (under "Running locally"), plus a one-line pointer from `testing.md` §1:

```
## Test database — dedicated per-worker Postgres container (always-on)
Tests run against a SEPARATE disposable Postgres in Docker — NOT the native systemd
Postgres (that one still serves `bots_dev` for the locally-run bot). The test container
is tuned for speed (data in tmpfs, durability off) and gives each xdist worker its own
database, so the suite uses all cores with zero cross-test races.

Bring it up ONCE — it then stays running across sessions and reboots:
    docker compose -f deployment/dev/compose.test.yaml up -d

Run tests as usual (nothing to start per run):
    pytest tests/...
It listens on :5433; `.env.test` points DATABASE_TEST_URL + DATABASE_TEST_ADMIN_URL there.

It is SAFE to leave running forever: separate port/process from the bot and the native
PG, ~a few hundred MB RAM, data auto-clears on restart (the template rebuilds in 1-2 s).
No per-run, per-session, or per-reboot action is needed — it bothers nobody.

Kill it for good (only if you want the RAM back):
    docker compose -f deployment/dev/compose.test.yaml down

If it is down, the suite skips the DB tests with a clear "bring up compose.test.yaml"
message (it never auto-starts Docker from pytest). In CI it is started/stopped per job
automatically.
```

This is the only owner-governed file edit in W2 (the rest are tree/config/code). It does **not** change the dev-cycle route, hooks, or settings.

---

## 5. Grill results (pre-mortem / red-team)

**Pre-mortem — "3 months later the test-speedup failed/flaked, why?"**
1. **Template build race** — two workers migrate the template at once → "source DB being accessed" / double-migrate. → *Mitigate:* advisory-lock + `EXISTS` gate; builder closes all template connections before any clone (4.1).
2. **Connection exhaustion** — 16 × pool-max + e2e + admin > `max_connections` → `FATAL: too many clients`, random reds. → *Mitigate:* `max_connections=300` + budget the pool max (4.6); single most likely flake — gated explicitly.
3. **tmpfs OOM** — DB copies in RAM exceed tmpfs → `ENOSPC`. → *Mitigate:* data is empty schema (TRUNCATE keeps it tiny); size the tmpfs; `autovacuum=off` fine for short-lived DBs.
4. **`-n0` debugging breaks** — `worker_id=="master"` unhandled. → *Mitigate:* explicit master→`bots_test` branch (4.1).
5. **Session-loop change breaks fixtures** — "Event loop is closed". → *Mitigate:* audit stray loops; E2E already session-scoped; full-suite gate (4.5).
6. **`CREATE … TEMPLATE` fails** — a connection left open on the template. → *Mitigate:* close migrate/admin conns before cloning (4.1).
7. **Intra-worker bleed** — cleanup list drifts when a new table is added → cross-test leak inside a worker. → *Mitigate:* derive table set from schema or keep the drift-locked list (4.4).
8. **Group removed before per-worker DBs exist** — instant race city. → *Mitigate:* atomic change — group deletion ships with the fixture (4.3).
9. **CI divergence** — no clean tmpfs in GH services. → *Mitigate:* explicit `docker run --tmpfs` step or durability-off-only in CI; flagged for Plan (4.6).

**Red-team.** *Dev runs one file locally* → must work at `-n0` (master DB) and skip cleanly if `:5433` is down (clear message). *Hardcoded `id==1` asserts* → `RESTART IDENTITY` preserves them per-test; audit at Plan. *`fakeredis`* is already function-scoped per test (process-local) → no cross-worker change needed; confirm no module-level shared `FakeServer()`.

**Inversion (what guarantees failure).** Removing the group while still sharing one DB. Forbidden — coupled atomically (4.3). Applying durability-off flags to the native `bots_dev` PG. Forbidden — D1 v2 uses a *separate* disposable instance only.

---

## 6. Self-review

Reviewed for: duplication (W1/W2 disjoint — DB/test infra vs tree/packaging; no overlap) · bottlenecks (the connection budget is the one contention point — gated in 4.6/§5#2) · ambiguity (D1 + isolation primitive resolved with the owner; CI-tmpfs + worker-count left as *measured* Plan items, not open design questions) · contradictions (none — `scripts/` stays because referenced; `contacts.csv` moves because unreferenced) · scope (cohesive "finalize" theme; W1 is the only heavy build, W2 is mechanical audit — not a monolith of independent features) · edge cases (`-n0`, CI, template race, OOM, loop scope all covered in §5) · unproven assumptions (the ~10 s target is an *estimate* from 143 CPU-s ÷ cores — explicitly measured at Execute, not asserted). Passed.

---

## 7. Out of scope
Bot behaviour change · the actual prod deploy + any server action (runbook is written, not run) · the `apps/` move and gemini-reviewer builds (their own phases) · fixing the 3 pre-existing `qa/owner_report` failures (separate bug) · migrating tables to `UNLOGGED` (tmpfs already makes WAL RAM-speed; not worth rewriting migrations) · adopting `testcontainers`/`pytest-postgresql` wholesale (roll the ~40-line per-worker fixture; a `pytest-postgresql` spike is allowed at Plan only if it's strictly less code).
