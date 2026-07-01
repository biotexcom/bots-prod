# restructure-finalize — Implementation Plan

> **For the executor:** run this with the project's `dev-execute` skill (main context, NO
> subagents — see `.claude/rules/process.md`). Each task is a RED→GREEN cycle with an
> explicit gate; commit at every green task (pre-authorized). Steps use `- [ ]` checkboxes.

**Goal:** Make the test suite fast + race-free by giving every xdist worker its own
Postgres (cloned from a migrated template on a disposable tmpfs container), then finalize
deploy-readiness for the 5-phase restructure delta — with **zero bot-behaviour change and no
deploy** (lands on `master` only).

**Architecture:** A throwaway `postgres:17` container (`deployment/dev/compose.test.yaml`,
tmpfs + durability-off, `:5433`) holds a migrated **template** DB built once per session; each
worker clones its own `bots_test_<worker_id>` from it via `CREATE DATABASE … TEMPLATE` and
cleans between tests with `TRUNCATE … RESTART IDENTITY CASCADE`. With per-worker DBs the
`xdist_group("call_bot_db")` that pinned 74 modules to one core is deleted and `--dist` flips
to `worksteal`. W2 is mechanical tree/config hygiene + verification.

**Tech Stack:** Python 3.13, asyncpg, pytest-asyncio (auto mode), pytest-xdist (`worker_id`
fixture, `--dist worksteal`), Docker Compose, PostgreSQL 17.

## Global Constraints
- **No bot behaviour change. No deploy. No merge to `main`.** Everything lands on `master`.
- **Owner-governed files are READ-ONLY** except the ONE authorized edit in Task 8
  (`.claude/rules/dev-setup.md` + a pointer line in `testing.md`) — authorized 2026-06-30 per
  design §4.18. Touch no other `.claude/rules/*`, `CLAUDE.md`, hooks, or settings.
- **Atomicity (design §4.3 GOTCHA):** the `xdist_group` deletion ships in the SAME commit as
  the per-worker-DB fixture + `worksteal`. Never split — removing the group while DBs are still
  shared = instant races.
- **Test command (single source — `testing.md` §1):**
  `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/` for the fast subset; full
  `pytest tests/` for this phase (cross-cutting). Parallel default `-n auto` (= 16 on LAB).
- **The 3 `tests/apps/qa/scenarios/test_owner_report_e2e.py` failures are PRE-EXISTING**
  (fail at `-n0`, ~1.5 s) — NOT this phase's regression; do not fix, do not let them mask a new
  red (design §4.8 / §5).
- **Line length ≤ 88 cols** (ruff); `mypy --strict` clean; no `Any`.

---

## Context briefing

**Read FIRST (in full):**
- `docs/development/plans/2026-06-30-restructure-finalize-design.md` — the spec. §4 has the
  exact compose/.env/fixture/rule text; §4.16 is the deploy gate; §5 is the pre-mortem.
- `.claude/rules/testing.md` (xdist, cleanup_pg, e2e contracts), `.claude/rules/database.md`
  (pool min/max, migrations), `.claude/rules/dev-setup.md` (where the container runbook goes).
- `db/migrate.py` (`run_migrations`, advisory lock `77_000_001`), `tests/conftest.py`
  (`test_pool`, `delete_call_bot_data`, `cleanup_pg`), `tests/mock_server/e2e_harness.py`
  (`build_e2e_bot(test_pool, …)`), `libs/core/config.py` (`BASE_DIR`/`REPO_ROOT`).

**Landed-layout facts (re-grepped 2026-06-30 against the on-disk `apps/` tree):**
- `apps/<proj>/` + `tests/apps/<proj>/` are landed; no root `call_bot/…` dirs remain.
- **74** test modules carry `xdist_group("call_bot_db")`; **+1** module (`tests/libs/
  test_migrate.py`) carries a separate `xdist_group("db")`. After this phase
  `grep -rn 'xdist_group' tests/` must return **zero**.
- `run_migrations` is called at **~49 sites**. The migration-runner / migration-assertion tests
  MUST keep theirs — `tests/libs/test_migrate.py`, `tests/libs/test_migrate_fresh_db.py`,
  `tests/apps/**/test_migration_*.py`, `tests/apps/potential/test_data_migration.py`,
  `tests/apps/potential/repositories/test_program_type_donor_migration.py`,
  `tests/apps/ad_telegram/repositories/test_migrations_ad.py` (the call IS the system under
  test, and they pass against a pre-migrated clone because they assert *schema invariants* or
  re-execute SQL files directly). Only the **7 fixture-level** calls named in Task 2 are dropped
  (design §4.2). All other inline calls are left as harmless idempotent no-ops (per-database
  advisory lock → zero cross-worker contention; verified safe).
- `db/migrate.py` applies **21** migrations across 3 namespaces (call_bot 17 + potential 2 + lab
  2). The template build runs ALL → every worker clone has the full schema.
- FK facts (gate TRUNCATE CASCADE): `candidate_events`' CASCADE FK to `contacts` was **dropped**
  by `005_archive_preserve_id.sql`; `contact_phones`/`contact_phones_trash` cascade off
  contacts/contacts_trash; `assigned_to` has **no** FK; **lab tables have NO FK path from
  `contacts`** (lab_sends is standalone) → `cleanup_pg`'s TRUNCATE cannot touch lab data.
- `pyproject.toml`: `[tool.hatch.build.targets.wheel] packages = ["apps","libs"]` already set
  by owner (verify-only). `asyncio_default_fixture_loop_scope = "function"`,
  `addopts = "-n auto --dist loadgroup …"`.
- `.env.test`: `DATABASE_TEST_URL=postgresql:///bots_test` (peer-auth socket → must become
  `:5433` TCP).
- `libs/core/config.py`: `BASE_DIR = …parent.parent` resolves to `libs/`; a correct
  `REPO_ROOT = …parents[2]` already exists.
- `deployment/prod/Dockerfile` is already ai-era-correct (`COPY . .`, smoke
  `python -Ic "import apps.call_bot"`, no build-script phase).
- **There is NO CI test job** — `.github/workflows/deploy.yml` only builds + deploys on push to
  `main`. The design's "CI runs tests" notes (§4.6–4.8) describe a *hypothetical future* CI; this
  phase wires **nothing for CI** (out of scope) and targets the LAB. Captured in the Clarify log.

**§2 Skill audit trail (read / skip with proof):**
- `postgres-patterns` — **READ**. Grounds the test-pool fixture, FK-order cleanup vs
  transaction-rollback (its testing.md explicitly notes rollback "cannot test code that uses
  `pool.fetch()` (acquires its own connection outside the test transaction)" → confirms the
  design's forced template-clone choice, since the bot uses its own Dishka pool), advisory locks,
  `$1` params, pool sizing.
- `docker-patterns` + `docker-networking-images` — **READ**. Ground `compose.test.yaml`:
  postgres healthcheck (`pg_isready`), tmpfs, ports, `restart`, durability flags.
- `async-python-patterns` — **READ**. Session-loop fixtures, `asyncpg.connect`/`close` lifecycle,
  no stray `asyncio.run`/`new_event_loop()` before flipping `loop_scope="session"`.
- `python-testing-strategies` — **READ**. This IS test infra (pytest-asyncio, xdist, fixtures,
  cleanup).
- `python-idioms` — **READ**. Every new line (fixtures, TRUNCATE helper) idiomatic, guard
  clauses, pathlib.
- `error-handling-patterns` — **READ**. The new fixture's connect/close paths use narrow
  excepts; connection-refused → `pytest.skip` (not a swallowed error).
- `structured-logging` — **SKIP**. logging.md's 100% behavioural-capture mandate applies to
  production bot **flows/handlers**; this phase adds only test fixtures + compose + tooling +
  one config constant — no new production code path / flow / handler. `run_migrations` (prod)
  already logs and is unchanged.
- `python-layered-architecture`, `python-design-patterns` — **SKIP**. No new production module,
  layer, abstraction, or class hierarchy.
- `telegram-features`, `fastapi-patterns`, `redis-patterns` — **SKIP**. No bot handlers / API
  routes touched; `fakeredis` is already per-test function-scoped (`FakeServer()` constructed
  inside each `build_e2e_bot`/harness — design §5 red-team confirms no module-level shared
  server) so no Redis-isolation change is needed.
- `test-quality`, `python-performance` — **SKIP**. No business logic added (test-infra is
  test-quality's explicit "when NOT"); the perf win here is structural test wall-time, not a hot
  code path.
- `context7` — pytest-xdist `worker_id` fixture (returns `"gw0".."gwN"`, `"master"` at `-n0`)
  and `--dist worksteal` are stable, documented xdist ≥ 3.x features (pinned `pytest-xdist>=3.5.0`
  in `pyproject`); `CREATE DATABASE … TEMPLATE` / `DROP DATABASE … WITH (FORCE)` are standard
  PG 13+ DDL. No version-sensitive surface — no live lookup required.

**Out of scope:** bot behaviour change · the prod deploy + any server action (the runbook is
written, not run) · the `apps/` move & gemini-reviewer builds · fixing the `owner_report` trio ·
prod hardening/secrets/scaling · `UNLOGGED` tables · adopting `testcontainers`/`pytest-postgresql`
wholesale (we roll the ~45-line fixture — strictly less code than wiring a plugin) · any CI test
job (none exists).

---

## Norms & Safeguards
- **DDL identifiers** (`bots_test_<worker>`, template name) are controlled internal constants
  (alnum + underscore) — safe to interpolate into `CREATE/DROP DATABASE` (which cannot take `$1`
  for db names). Never interpolate user/test data into SQL; values always use `$1` (postgres
  rule #1).
- **Template build is single-gated** — `pg_advisory_lock(_TEMPLATE_LOCK)` on the admin
  connection serializes the 16 workers; the builder closes ALL template connections before
  releasing (else `CREATE … TEMPLATE` fails with "source database is being accessed").
- **`-n0` must keep working** — `worker_id == "master"` → plain `bots_test`.
- **Connection budget** — `max_connections=300`; 16 workers × `test_pool` max 5 = 80, + transient
  admin/template/fresh-db pools → comfortable margin (the #1 flake source if left at default 100).
- **No silent skip masking** — the connection pre-check `pytest.skip`s with an explicit
  "bring up compose.test.yaml on :5433" message; it never swallows a real error.
- **Invariant that must never break:** every worker DB arrives fully migrated (clone of the
  template) before any test touches `test_pool`; `cleanup_pg`/`cleanup_lab` run before AND after
  each test.

---

## Clarify log (all resolved — nothing open)
1. **Drop the ~45 redundant `run_migrations` calls?** → **No** (owner: "go by the design").
   Design §4.2 names only the 7 fixture-level calls → drop exactly those (Task 2). The rest are
   harmless idempotent no-ops on a pre-migrated clone (the advisory lock is per-database; the
   reliability gate at `-n16` would expose any contention). Migration-runner/assertion tests keep
   theirs (system under test).
2. **TRUNCATE table set — derive-from-schema or explicit list?** (design §4.4 "Plan picks") →
   **Explicit list**, matching the current `delete_call_bot_data` cleanup contract (drift-locked
   by existing repo tests), with a single `contacts`-exists guard replacing the per-table guard
   (the template guarantees the full schema, so one guard suffices).
3. **CASCADE safe?** → Yes (FK facts above) — `cleanup_pg` cannot wipe lab data.
4. **`xdist_group("db")` on `test_migrate.py`?** → Remove it too (same rationale; `worksteal`
   ignores groups regardless). +1 beyond the design's 74, within the "no groups" intent.
5. **CI?** → No CI test job exists; wire nothing for CI. The dev-setup runbook (Task 8) notes
   that a *future* CI test job would run the container as an explicit `docker run --tmpfs` step.
6. **Worker count?** (design §4.7) → Keep `-n auto`; record a one-off `-n auto` vs light
   oversubscribe measurement as a NOTE in dev-setup (Task 3), not a config change.
7. **BASE_DIR change safe for prod/tests?** → Yes — env vars (os.environ, preloaded by conftest
   `load_dotenv(override=True)`) take precedence over `_env_file`; prod's `.env` is dockerignored
   (absent in the image) so `env_file` stays a no-op there. Full-suite + `import main` gate.

---

## Task graph
- **Task 1** — Test-PG container + `.env.test` + connection pre-check. *(no isolation yet; old
  groups + `run_migrations` still build `bots_test` on `:5433` → suite stays green)*
- **Task 2** — **[ATOMIC KEYSTONE]** per-worker template fixture + `test_pool` repoint + drop 7
  fixture `run_migrations` + TRUNCATE + `loop_scope="session"` + delete every `xdist_group` +
  `worksteal`. Depends on Task 1.
- **Task 3** — Reliability gate (`-n16` ×5) + `owner_report`-trio record + `RESTART IDENTITY`
  id-stability audit + worker-count note. Depends on Task 2.
- **Task 4 [P]** — W2 tree hygiene: `others/` + move `contacts/other.csv` + Hypothesis redirect +
  delete caches + `.gitignore`/`.dockerignore`.
- **Task 5 [P]** — W2 `BASE_DIR` → repo root.
- **Task 6 [P]** — W2 `pyproject` packaging verify + deployment-simplification verify +
  `CLEANUP-ON-DEPLOY.md` runbook.
- **Task 7** — §4.16 cross-phase deploy-readiness acceptance gate. Depends on Tasks 1–6.
- **Task 8 [P]** — Owner-authorized rule edit: `dev-setup.md` container block + `testing.md`
  pointer.

(`[P]` = independent of the W1 chain; may be done in any order relative to Tasks 1–3, but Task 7
is the final gate after all others.)

---

### Task 1: Disposable test-PG container + `.env.test` + connection pre-check

**Files:**
- Create: `deployment/dev/compose.test.yaml`
- Modify: `.env.test` (DATABASE_TEST_URL + new DATABASE_TEST_ADMIN_URL)
- Modify: `tests/conftest.py` (connection pre-check helper — used by Task 2's fixture)

**Interfaces:**
- Produces: a Postgres on `localhost:5433` (`test:test`, db `bots_test`, admin db `postgres`);
  env vars `DATABASE_TEST_URL`, `DATABASE_TEST_ADMIN_URL`.

- [ ] **Step 1: Write `deployment/dev/compose.test.yaml`**

```yaml
# Disposable, tuned Postgres for the TEST SUITE ONLY (per-worker DBs).
# NOT the native systemd Postgres — that one keeps serving `bots_dev` for the
# locally-run bot. Data lives in tmpfs and durability is off: safe because this
# instance is throwaway by design (lost on restart; the template rebuilds in 1-2s).
# Bring up ONCE, leave running:
#   docker compose -f deployment/dev/compose.test.yaml up -d --wait
services:
  pg-test:
    image: postgres:17
    environment:
      POSTGRES_USER: test
      POSTGRES_PASSWORD: test
      POSTGRES_DB: bots_test
    tmpfs:
      - /var/lib/postgresql/data
    restart: unless-stopped
    command:
      - postgres
      - -c
      - fsync=off
      - -c
      - synchronous_commit=off
      - -c
      - full_page_writes=off
      - -c
      - wal_level=minimal
      - -c
      - max_wal_senders=0
      - -c
      - autovacuum=off
      - -c
      - max_connections=300
      - -c
      - shared_buffers=512MB
    ports:
      - "5433:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test -d bots_test"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
```

- [ ] **Step 2: Bring the container up + verify readiness**

Run:
```bash
docker compose -f deployment/dev/compose.test.yaml up -d --wait
docker exec "$(docker compose -f deployment/dev/compose.test.yaml ps -q pg-test)" \
  pg_isready -U test -d bots_test
```
Expected: `up -d --wait` returns 0 (healthy); `pg_isready` prints `… accepting connections`.

- [ ] **Step 3: Point `.env.test` at `:5433`**

In `.env.test` replace the single line
`DATABASE_TEST_URL=postgresql:///bots_test` with:
```
DATABASE_TEST_URL=postgresql://test:test@localhost:5433/bots_test
DATABASE_TEST_ADMIN_URL=postgresql://test:test@localhost:5433/postgres
```
(Leave `DATABASE_URL=postgresql:///bots_dev` untouched — the bot's dev DB stays on the native PG.)

- [ ] **Step 4: Add the connection pre-check helper to `tests/conftest.py`**

Add near the top of the asyncpg section (after the imports). This is consumed by Task 2's
fixture; on its own it changes nothing yet.
```python
def _require_admin_dsn() -> str:
    """Admin DSN for the :5433 test container; skip cleanly if it is down."""
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip(
            "DATABASE_TEST_ADMIN_URL not set — bring up deployment/dev/compose.test.yaml"
        )
    return dsn
```

- [ ] **Step 5: Verify the existing suite still passes on `:5433` (isolation NOT changed yet)**

The current `test_pool` still reads `DATABASE_TEST_URL` (now `:5433`) and the existing
`run_migrations` calls build `bots_test`'s schema there; groups still pin to one worker.
Run: `pytest tests/apps/call_bot/repositories/ -q`
Expected: PASS (proves container + env wiring work before any isolation change).

- [ ] **Step 6: Commit**

```bash
# NOTE (Execute 2026-07-01): `.env.test` is gitignored (local secrets-mirror) →
# it is edited on disk but NOT committed; only the two tracked files are staged.
git add deployment/dev/compose.test.yaml tests/conftest.py
git commit -m "test(restructure-finalize): disposable tmpfs test-PG container on :5433 + .env.test wiring"
```

**Definition of Done:** `docker compose -f deployment/dev/compose.test.yaml up -d --wait`
yields a healthy PG on `:5433`; `pytest tests/apps/call_bot/repositories/` green against it;
`.env.test` carries both `DATABASE_TEST_URL` and `DATABASE_TEST_ADMIN_URL`.
**Risk/rollback:** container only; `… down -v` + revert the commit fully reverts. Native PG
untouched.

---

### Task 2: [ATOMIC KEYSTONE] per-worker template DBs + drop groups + worksteal + TRUNCATE + session loop

> One commit. The five mechanical sub-changes (fixture, drop-7-calls, TRUNCATE, loop scope,
> delete-groups+worksteal) MUST land together — removing the group while DBs are shared races.

**Files:**
- Modify: `tests/conftest.py` (add `worker_db_url` + `_ensure_template_built`; repoint
  `test_pool`; `delete_call_bot_data` → TRUNCATE)
- Modify: `pyproject.toml` (`asyncio_default_fixture_loop_scope`, `--dist`)
- Modify (drop fixture `run_migrations`): `tests/apps/call_bot/scenarios/conftest.py`,
  `tests/apps/potential/scenarios/conftest.py`, `tests/apps/lab/scenarios/conftest.py`,
  `tests/apps/qa/scenarios/conftest.py`, `tests/apps/ad_telegram/scenarios/conftest.py`,
  `tests/apps/lab/conftest.py`, `tests/apps/potential/repositories/conftest.py`
- Modify (delete marker): the **74** `xdist_group("call_bot_db")` modules + `tests/libs/
  test_migrate.py` (`xdist_group("db")`)

**Interfaces:**
- Consumes: `DATABASE_TEST_ADMIN_URL` / `_require_admin_dsn()` (Task 1), `db.migrate.run_migrations`,
  `libs.providers.infra._init_connection`, pytest-xdist's `worker_id` fixture.
- Produces: session fixtures `worker_db_url: str` and `test_pool: asyncpg.Pool` (now per-worker);
  `delete_call_bot_data(pool)` truncating in one statement.

- [ ] **Step 1 (RED): add the per-worker template fixtures to `tests/conftest.py`**

Insert above the existing `test_pool` fixture. The template is rebuilt **once per test
session** (a `tmp_path_factory`-shared marker file is fresh each session) so a newly-added
migration is always picked up — no stale-template drift; the `pg_advisory_lock` serializes the
rebuild across the 16 workers so exactly one builds.
```python
_TEMPLATE_DB = "bots_test_template"
_TEMPLATE_LOCK = 77_000_777  # distinct from db/migrate.py's 77_000_001


async def _build_template(admin: asyncpg.Connection, admin_dsn: str) -> None:
    """(Re)build the migrated template DB from scratch — picks up new migrations."""
    from db.migrate import run_migrations

    await admin.execute(f'DROP DATABASE IF EXISTS "{_TEMPLATE_DB}" WITH (FORCE)')
    await admin.execute(f'CREATE DATABASE "{_TEMPLATE_DB}"')
    tmpl_dsn = f"{admin_dsn.rsplit('/', 1)[0]}/{_TEMPLATE_DB}"
    tmpl_pool = await asyncpg.create_pool(
        dsn=tmpl_dsn, min_size=1, max_size=2, init=_init_connection
    )
    try:
        await run_migrations(tmpl_pool)
    finally:
        await tmpl_pool.close()  # CREATE … TEMPLATE needs ZERO conns on the source


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def worker_db_url(
    worker_id: str, tmp_path_factory: pytest.TempPathFactory
) -> AsyncIterator[str]:
    """Each xdist worker gets its own DB cloned from a per-session migrated template."""
    admin_dsn = _require_admin_dsn()
    # Shared across all workers of THIS session; absent next session → rebuild.
    marker = tmp_path_factory.getbasetemp().parent / "pg_template_built"
    try:
        admin = await asyncpg.connect(admin_dsn)
    except (OSError, asyncpg.PostgresError):
        pytest.skip("test-PG :5433 is down — bring up deployment/dev/compose.test.yaml")
    db = "bots_test" if worker_id == "master" else f"bots_test_{worker_id}"
    try:
        await admin.execute("SELECT pg_advisory_lock($1)", _TEMPLATE_LOCK)
        try:
            # master (-n0): no shared session dir → always rebuild fresh.
            # xdist workers: build once per session, gated by the shared marker.
            if worker_id == "master" or not marker.exists():
                await _build_template(admin, admin_dsn)
                if worker_id != "master":
                    marker.write_text("ok")
            await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
            await admin.execute(f'CREATE DATABASE "{db}" TEMPLATE "{_TEMPLATE_DB}"')
        finally:
            await admin.execute("SELECT pg_advisory_unlock($1)", _TEMPLATE_LOCK)
    finally:
        await admin.close()
    yield f"{admin_dsn.rsplit('/', 1)[0]}/{db}"
    admin = await asyncpg.connect(admin_dsn)
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
    finally:
        await admin.close()
```
Note: the per-worker clone (`DROP`+`CREATE … TEMPLATE`) runs while the advisory lock is held —
fine, it is fast (template is an empty migrated schema) and keeps the build+first-clone race-free.

- [ ] **Step 2: repoint `test_pool` at the worker DSN**

Replace the existing `test_pool` body with:
```python
@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_pool(worker_db_url: str) -> AsyncIterator[asyncpg.Pool]:
    """Session-wide asyncpg pool bound to THIS worker's cloned DB."""
    pool = await asyncpg.create_pool(
        dsn=worker_db_url,
        min_size=2,
        max_size=5,
        command_timeout=10,
        init=_init_connection,
    )
    yield pool
    await pool.close()
```
(`worker_id` is provided by pytest-xdist automatically; no import needed.)

- [ ] **Step 3: `delete_call_bot_data` → single TRUNCATE**

Replace the existing `delete_call_bot_data` body with:
```python
async def delete_call_bot_data(pool: asyncpg.Pool) -> None:
    """Truncate all call_bot/potential test tables (FK-safe, id-resetting)."""
    async with pool.acquire() as conn:
        ready = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'call_bot' AND table_name = 'contacts')"
        )
        if not ready:
            return
        await conn.execute(
            "TRUNCATE call_bot.candidate_events, call_bot.contact_phones_trash, "
            "call_bot.contact_phones, call_bot.contacts_trash, call_bot.contacts, "
            "call_bot.managers RESTART IDENTITY CASCADE"
        )
```

- [ ] **Step 4: drop the 7 fixture-level `run_migrations` calls**

In each of these files remove ONLY the `await run_migrations(test_pool)` line inside the
fixture (the worker DB arrives pre-migrated via the clone). Then remove the now-unused
`from db.migrate import run_migrations` import IF nothing else in the file uses it (ruff F401
will flag it — Step 8 cleans up).
- `tests/apps/call_bot/scenarios/conftest.py` — in `e2e_bot`
- `tests/apps/potential/scenarios/conftest.py` — in `e2e_bot`
- `tests/apps/lab/scenarios/conftest.py` — in `lab_e2e_bot`
- `tests/apps/qa/scenarios/conftest.py` — in `e2e_bot`
- `tests/apps/ad_telegram/scenarios/conftest.py` — in `ad_e2e_bot`
- `tests/apps/potential/repositories/conftest.py` — in `pg_pool` (keep the fixture; it just
  returns `test_pool` after `cleanup_pg`)
- `tests/apps/lab/conftest.py` — delete the entire `_apply_lab_migrations` autouse fixture
  (the template already carries the `lab` namespace; nothing else depends on it). Keep
  `make_lab_send`, `db_pool`, `cleanup_lab`.

- [x] **Step 5: flip pytest config** — **DESIGN §4.5 DIVERGENCE (Execute 2026-07-01):**

In `pyproject.toml` `[tool.pytest.ini_options]`:
- `--dist loadgroup` → `--dist worksteal` ✅ (done)
- ~~`asyncio_default_fixture_loop_scope = "function"` → `"session"`~~ **REVERTED — kept
  `"function"`.** The full-suite gate (exactly the check design §4.5 promised — "audit
  fixtures … full-suite gate confirms") proved the global flip is **wrong**: flipping the
  *default* fixture loop scope to `session` binds every function-scoped async fixture that
  sets up loop-bound mock state (`MockBot` in `tests/libs/topics/`, the ad_telegram intake
  fixtures, lab_board mock-server fixtures — **40 tests**) to the session loop, while the
  TEST still runs on a function loop (`asyncio_default_test_loop_scope` unchanged). The mock
  session patch is then bound to the wrong loop → real `AiohttpSession` calls escape to
  `api.telegram.org` and time out (`TelegramNetworkError`, ~61 s each).

  The flip is **not needed** for DB isolation: `worker_db_url`/`test_pool` declare
  `scope="session", loop_scope="session"` **explicitly** (they never rely on the default), and
  every DB test opts into the session loop via its own `pytest.mark.asyncio(loop_scope="session")`
  (repo/E2E conftest `pytestmark`). So design §3 #5's INTENT (session pool ↔ loop alignment) is
  fully met by the explicit per-fixture scope; only its chosen MECHANISM (the global default
  flip) was unsound. There is also no v1.0 deprecation to "kill" — the key was already SET (to
  `"function"`). Evidence: full suite `5393 passed, 3 owner_report pre-existing fails, 15.68 s`
  with `"function"`; `40 failed … 196 s` with `"session"`.

- [ ] **Step 6: delete every `xdist_group` marker**

```bash
# Remove the dedicated marker line everywhere (multi-line list form keeps its
# asyncio sibling; standalone-assignment form is removed whole).
grep -rl 'xdist_group(' tests/ | while IFS= read -r f; do
  sed -i '/xdist_group(/d' "$f"
done
# Remove the lone explanatory comment that names the group:
grep -rn 'call_bot_db' tests/
#   → edit the single remaining hit (a comment) out by hand.
```
Then verify NO marker and no dangling empty list survived:
```bash
grep -rn 'xdist_group' tests/            # expect: (zero)
grep -rn 'pytestmark = \[\s*\]' tests/   # expect: (zero) — fix any empty list by hand
```

- [ ] **Step 7 (GREEN): run the full suite in parallel**

Run: `pytest tests/ -p no:randomly -q`  *(default `-n auto --dist worksteal`)*
Expected: GREEN except the 3 known `tests/apps/qa/scenarios/test_owner_report_e2e.py`
pre-existing failures. If anything ELSE is red, it is a regression of this task — fix before
committing (common causes: a `loop_scope` stray-loop fixture → make it session-safe; a file left
with an empty `pytestmark = []`; a missed `run_migrations` import F401).

- [ ] **Step 8: lint the touched test files + `-n0` smoke**

```bash
ruff check --fix tests/                 # drops newly-unused `import pytest`/run_migrations
ruff check tests/ && mypy tests/conftest.py
pytest tests/apps/call_bot/repositories/test_contact_repo.py -n0 -q   # master DB path works
```
Expected: ruff/mypy clean; `-n0` run green (proves `worker_id=="master"` → `bots_test`).

- [ ] **Step 9: Commit (atomic)**

```bash
git add -A
git commit -m "test(restructure-finalize): per-worker template DBs + drop xdist groups + worksteal + TRUNCATE + session loop"
```

**Definition of Done:** `grep -rn 'xdist_group' tests/` → zero; full `pytest tests/` green
(minus the `owner_report` trio) at `-n auto`; `-n0` green; ruff+mypy clean. Each worker runs on
its own `bots_test_<gwN>` (confirm once: `docker exec … psql -U test -l` lists `bots_test_gw0…`
during a run).
**Risk/rollback:** `git revert` the single commit restores the shared-DB model wholesale.
Highest-risk task — its DoD IS the gate.

---

### Task 3: Reliability gate + id-stability audit + worker-count note

**Files:** none (verification) — a NOTE is added to `dev-setup.md` in Task 8.

- [ ] **Step 1: 5× green at `-n16`**

```bash
for i in 1 2 3 4 5; do echo "=== run $i ==="; pytest tests/ -n16 -q || break; done
```
Expected: every run green except the `owner_report` trio; **no NEW flake** across the 5 runs.
Record the wall-time of run 1 vs the historical 32.5 s baseline.

- [ ] **Step 2: confirm the `owner_report` trio is pre-existing (not a new race)**

```bash
pytest tests/apps/qa/scenarios/test_owner_report_e2e.py -n0 -q
```
Expected: the same 3 failures at `-n0` (~1.5 s) → pre-existing-broken, NOT this phase's
regression. Note this verbatim for the hand-off.

- [ ] **Step 3: `RESTART IDENTITY` id-stability audit**

```bash
grep -rnE 'assert .*\bid\b ?== ?[0-9]+|== 1\b' tests/apps tests/libs | grep -iv 'telegram_id\|lab_id\|topic\|chat\|message_id\|user_id' | head -40
```
For each hit, confirm the test creates its row(s) within the test (so `RESTART IDENTITY`
resetting sequences to 1 per-test HELPS, never hurts) — none should assert an absolute id that
depended on cross-test sequence drift. The full-suite green in Step 1 is the proof; this grep is
the belt-and-braces check. Record "audited, no id-stability regressions" for the hand-off.

- [ ] **Step 4: one-off worker-count + importtime measurement (informational)**

```bash
pytest tests/ -n auto -q   # 16 physical
pytest tests/ -n 24   -q   # light oversubscribe (DB-bound tests wait on PG)
python -X importtime -c "import tests.conftest" 2>&1 | sort -k2 -rn | head -15
```
Keep `-n auto` as the committed default; record the faster option (if material) as a one-line
note for Task 8's dev-setup block. Do NOT over-tune — single-digit-seconds territory.

**Definition of Done:** 5 consecutive `-n16` green runs (minus the trio), wall-time materially
below 32.5 s, id-audit clean, measurements recorded for the hand-off + Task 8 note.
**Risk/rollback:** measurement only.

---

### Task 4 [P]: W2 tree hygiene — `others/`, Hypothesis redirect, ignore files

**Files:**
- Create: `others/` (gitignored, holds `other.csv`)
- Move: `contacts/other.csv` → `others/other.csv`; remove the empty `contacts/` dir
- Modify: `tests/conftest.py` (Hypothesis DB → `others/.hypothesis`)
- Modify: `.gitignore`, `.dockerignore`

- [ ] **Step 1: park the untracked PII CSV + drop the empty dir**

```bash
mkdir -p others
git mv -k contacts/other.csv others/other.csv 2>/dev/null || mv contacts/other.csv others/other.csv
rmdir contacts
```
(`contacts/other.csv` is gitignored, so a plain `mv` is correct; `rmdir` only succeeds if empty
— confirming nothing else lived there.)

- [ ] **Step 2: redirect the Hypothesis example DB into `others/`**

At the TOP of `tests/conftest.py` (after the `.env.test` load block, before the heavy imports
is fine — these are light), add:
```python
from hypothesis import settings as _hyp_settings  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402

_hyp_settings.register_profile(
    "default", database=DirectoryBasedExampleDatabase("others/.hypothesis")
)
_hyp_settings.load_profile("default")
```

> **Execute enhancement (2026-07-01):** `settings.database` redirects ONLY the example/replay
> DB — Hypothesis ALSO writes `unicode_data/` + `constants/` caches to its *home* dir at CWD,
> so a root `.hypothesis/` still reappeared (verified). To actually meet this task's DoD ("NOT
> a root `.hypothesis/`") the home dir is redirected too via
> `os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY", <others/.hypothesis>)` set BEFORE
> `import hypothesis`; both paths are anchored to the repo root (`Path(__file__).parent.parent`)
> for CWD-independence. `import os` moved to the top of the file to support this. Verified: a
> falsifying `@given` run writes example + constants under `others/.hypothesis`, root stays
> pristine.

- [ ] **Step 3: delete regenerable root caches**

```bash
rm -rf __pycache__ .hypothesis .pytest_cache .mypy_cache .ruff_cache
find . -path ./.venv -prune -o -name '*.pyc' -print -delete
```
(All already gitignored / regenerable; `.venv` preserved.)

- [ ] **Step 4: `.gitignore` — add `others/`, drop the moot `contacts`**

In `.gitignore`: add a line `others/`; remove the standalone `contacts` line (the dir is gone).
Keep `.hypothesis/`, the cache entries, `.env*`, secrets.

- [ ] **Step 5: `.dockerignore` — add `others`, re-verify `apps/` correctness**

In `.dockerignore`: add `others` under the PII section (never bake local artifacts). Confirm
`tests`, `scripts`, `contacts`, `.env*`, caches are excluded and `ai/**` still ships (the
existing NOTE block is correct under `apps/` — no project-path lines need changing).

- [ ] **Step 6: verify clean tree + Hypothesis lands in `others/`**

```bash
git status --porcelain                       # only the tracked changes; no stray junk
pytest tests/libs -q -k "hypothesis or property" || pytest tests/libs -q
ls others/.hypothesis 2>/dev/null && echo "hypothesis DB redirected OK"
git check-ignore others/ && echo "others/ ignored OK"
```
Expected: a property test run creates `others/.hypothesis/` (NOT a root `.hypothesis/`);
`others/` is git-ignored.

- [ ] **Step 7: Commit**

```bash
git add .gitignore .dockerignore tests/conftest.py
git commit -m "chore(restructure-finalize): others/ parking lot + Hypothesis-DB redirect + ignore-file finalize"
```

**Definition of Done:** root carries no `contacts/`, no stray caches; `others/other.csv` exists
and is git-ignored; a property test writes to `others/.hypothesis/`; ignore files final for the
`apps/` layout.
**Risk/rollback:** `other.csv` is non-code data (grep-confirmed unreferenced); revert + `mv`
back if needed.

---

### Task 5 [P]: W2 `BASE_DIR` → repo root — ✅ ALREADY DONE (commit `a593e3ac`)

> **Execute divergence note (2026-07-01):** this task landed EARLY during the
> gemini-reviewer post-work session (commit `a593e3ac` "fix(config): load .env from
> REPO_ROOT, not the libs/ BASE_DIR quirk"). The fix went further than the plan intended:
> `BASE_DIR` was **removed entirely** (not repointed) and every use switched to the
> pre-existing `REPO_ROOT = Path(__file__).resolve().parents[2]`. Verified at Execute:
> `grep -rn BASE_DIR --include=*.py .` (excl. `.venv`) → zero hits; `env_file=REPO_ROOT/".env"`
> (line 66) and the test branch `Settings(_env_file=REPO_ROOT/".env.test")` (line 155) both
> resolve to the repo root. Design item #13 is satisfied. **No code action in this session** —
> steps below are the original plan, retained for the record.

**Files:** ~~Modify `libs/core/config.py:11-15`~~ (done in `a593e3ac`)

- [x] **Step 1: point `BASE_DIR` at the repo root** — done via `a593e3ac` (superseded: `BASE_DIR` dropped, all uses on `REPO_ROOT`)

Change line 11 from `BASE_DIR = Path(__file__).resolve().parent.parent` to:
```python
BASE_DIR = Path(__file__).resolve().parents[2]
```
Update the comment block (lines 12-15) to read:
```python
# Repository root (dev `/root/clinic-bot`, prod `/app`). `parents[2]` from
# `libs/core/config.py` = the repo root, where `.env` / `.env.test` and the
# tracked `ai/` brain tree live. (Pre-2026-06-30 BASE_DIR resolved to `libs/`,
# so `env_file` silently no-op'd; fixed here.) REPO_ROOT below is the same path.
```

- [ ] **Step 2: verify boot + full suite unaffected**

```bash
python -Ic "import main" && echo "import main OK"
ENV=test python -Ic "from libs.core.config import get_settings; s=get_settings(); print(s.debug)"
pytest tests/ -q
```
Expected: `import main` OK; settings still load (os.environ wins over `_env_file`; `debug=True`
in test); full suite green (minus the `owner_report` trio).

- [ ] **Step 3: Commit**

```bash
git add libs/core/config.py
git commit -m "fix(restructure-finalize): BASE_DIR resolves to repo root (env_file no longer silently ignored)"
```

**Definition of Done:** `BASE_DIR == repo root`; `import main` OK; suite green; prod unaffected
(`.env` dockerignored → `env_file` stays a no-op in the image, vars come from compose).
**Risk/rollback:** one-line revert.

---

### Task 6 [P]: W2 packaging verify + deployment verify + cleanup runbook

**Files:**
- Verify (no edit expected): `pyproject.toml`, `deployment/prod/Dockerfile`,
  `deployment/prod/compose.yaml`, `deployment/dev/compose.dev.yaml`
- Create: `deployment/CLEANUP-ON-DEPLOY.md`

- [ ] **Step 1: packaging verify (design §4.12 — verify-only)**

```bash
grep -n 'packages' pyproject.toml          # expect: packages = ["apps", "libs"]
uv build 2>&1 | tail -5                     # wheel builds
python -Ic "import apps.call_bot, apps.potential, apps.lab, apps.qa, apps.ad_telegram, libs" \
  && echo "all apps.<proj> + libs import OK"
```
Expected: packages already `["apps","libs"]`; wheel builds; every project imports. (If the wheel
omits a project, that is a real gap — STOP and raise; not expected.)

- [ ] **Step 2: deployment-simplification verify (design §4.14)**

```bash
grep -n 'COPY\|import apps.call_bot' deployment/prod/Dockerfile   # COPY . . + apps smoke
grep -niE 'scripts/|brain|setup.*\.sh|build.*\.sh' deployment/prod/Dockerfile  # expect: zero build-script phase
grep -n 'context\|file:' .github/workflows/deploy.yml            # context=. , file=deployment/prod/Dockerfile
grep -rn 'migrate_to_local_bot_api' docs/ deployment/            # the one referenced runbook stays
grep -n 'scripts' .dockerignore                                  # scripts excluded from image
```
Expected: Dockerfile already `apps`-correct with no build-script phase; CI builds with
context=`.`; `scripts/migrate_to_local_bot_api.md` referenced (×4) and `.dockerignore`d.
Record findings; make NO change unless a stale `call_bot`/build-script reference is actually
found (none expected).

- [ ] **Step 3: write `deployment/CLEANUP-ON-DEPLOY.md` (NOT executed)**

```markdown
# Cleanup-on-deploy runbook (restructure delta) — NOT yet executed

One-time host actions for the FIRST deploy of the restructured image (`apps.<proj>` layout,
`ai/**` shipped as committed files, no build-script phase). This phase WROTE this list; it ran
nothing. Run on the prod host during the next *separately-authorized* deploy.

## On the prod host (`/opt/bots-prod`)
- [ ] Pull the new image; `docker compose up -d` recreates only changed containers.
- [ ] Remove stale build artifacts from the OLD image era, if present in any bind mount:
      `/app/scripts` brain-setup outputs, old `qa-assistant/` / `potential-normalizer/`
      assembled bundles (brains now ship inside the image at `/app/ai/**`).
- [ ] Clear the SDK auto-memory volume per the claude-sdk-memory deploy note:
      `docker compose exec api rm -rf /app/.claude/projects` (then it rebuilds clean;
      `cleanupPeriodDays: 7` keeps it bounded).
- [ ] Confirm no container references a pre-`apps/` import path:
      `docker compose exec api python -Ic "import main"` succeeds.
- [ ] `docker image prune -f` to drop superseded layers.

## Do NOT
- Touch prod secrets, scaling, or DB data — out of this phase's scope.
- Apply the test container's durability-off flags to the prod Postgres.
```

- [ ] **Step 4: Commit**

```bash
git add deployment/CLEANUP-ON-DEPLOY.md
git commit -m "docs(restructure-finalize): packaging+deployment verify + cleanup-on-deploy runbook"
```

**Definition of Done:** packaging + Dockerfile + compose verified `apps`-correct with no
build-script phase; the runbook exists and is explicitly un-executed.
**Risk/rollback:** verify + new doc only.

---

### Task 7: §4.16 cross-phase deploy-readiness acceptance gate

**Files:** none (acceptance) — fix-forward only if a line fails.

- [ ] **Step 1: run the exhaustive gate, in order**

```bash
# 1) boot wiring
python -Ic "import main" && echo "1 OK"
# 2) prod image builds (repo-root context) incl. the in-image apps smoke
docker build -f deployment/prod/Dockerfile -t restructure-finalize-smoke . && echo "2 OK"
# 3) full suite green on the new infra
pytest tests/ -q   # minus the owner_report trio
# 4) NO stale top-level project imports survived the move (outside apps/)
grep -rn "^from \(call_bot\|potential\|lab\|qa\|ad_telegram\)\b" --include=*.py . \
  | grep -v '/apps/' | grep -v '/\.venv/' ; echo "4 done (expect no real hits)"
# 5) build phase truly gone from deployment
grep -rniE 'scripts/.*\.sh|brain.*build|setup.*brain' deployment/ ; echo "5 done (expect zero)"
# 6) lint/type clean
ruff check . && mypy . | tail -3
```
Expected: lines 1, 2, 3, 6 pass; lines 4 and 5 emit no real hits (the grep is anchored to
`^from <proj>` so `from apps.<proj>` is not matched; a `.venv` hit is filtered).

- [x] **Step 2: record the gate result** — **GATE PASSED (Execute 2026-07-01):**
  1. `import main` → **OK**.
  2. `docker build -f deployment/prod/Dockerfile -t restructure-finalize-smoke .` → **exit 0**
     (1.54 GB; the in-image `import apps.call_bot` smoke at Dockerfile:83 passed — a failure
     would abort the build).
  3. Full `pytest tests/` → **5393 passed, 3 owner_report pre-existing fails, 1 xfailed** (17.27 s).
  4. Stale top-level `from <proj>` imports outside `apps/` → **zero**.
  5. Build-script phase in `deployment/**` → **zero**.
  6. `ruff check .` → **clean**. `mypy .` → **45 errors in 4 test files, ALL PRE-EXISTING**
     (`test_lab_intake_service.py`, `test_slotting.py`, `test_claude_pools_di.py`,
     `test_config.py`) — identical 45/4 at the phase-start commit `a593e3ac` (verified via a
     scratch worktree); the phase adds **zero** new mypy errors and my only overlap with those
     files was a one-line `xdist_group` marker deletion (no type impact). The design's §4.16
     "mypy clean" premise assumed a clean whole-repo baseline that never held for these
     long-standing test-file `no-untyped-def` gaps; the project's real discipline is
     mypy-on-changed (`/lint`), and every file THIS phase authored/changed is mypy-clean
     (Task 2 Step 8 + Task 4). Fixing the 45 is out of scope (unrelated test files, no behaviour
     change) → surfaced as an owner proposal in the hand-off.

**Definition of Done:** every numbered line of §4.16 passes — the 5-phase refactor stack is
deploy-safe to keep on `master` (the actual deploy stays a later authorized step).
**Risk/rollback:** read-only gate; `docker rmi restructure-finalize-smoke` after.

---

### Task 8 [P]: Owner-authorized rule edit — test-DB container runbook

> The ONLY owner-governed edit in this phase, authorized 2026-06-30 (design §4.18). It touches
> NO dev-cycle route, hook, or setting.

**Files:**
- Modify: `.claude/rules/dev-setup.md` (append the block under "Running locally")
- Modify: `.claude/rules/testing.md` (one-line pointer in §1)

- [ ] **Step 1: append the verbatim block to `.claude/rules/dev-setup.md`**

Under the "Running locally" section, add the design §4.18 block (verbatim), plus the worker-count
note from Task 3 Step 4 appended as a final line if material:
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
message (it never auto-starts Docker from pytest). There is no CI test job today; a future
CI test job would run pg-test as an explicit `docker run --tmpfs …` step (GitHub Actions
`services:` cannot cleanly tmpfs-mount).
```

- [ ] **Step 2: add the pointer in `.claude/rules/testing.md` §1**

After the "Run (SINGLE SOURCE …)" sentence in §1, add one line:
```
DB tests need the dedicated test-PG container — `docker compose -f deployment/dev/compose.test.yaml up -d` once; see `dev-setup.md` «Test database».
```

- [ ] **Step 3: verify no other owner-governed file changed**

```bash
git diff --name-only | grep -E '\.claude/(rules|hooks)/|CLAUDE.md|settings' 
# expect ONLY: .claude/rules/dev-setup.md  .claude/rules/testing.md
```

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/dev-setup.md .claude/rules/testing.md
git commit -m "docs(restructure-finalize): owner-authorized test-DB container runbook in dev-setup + testing pointer"
```

**Definition of Done:** the runbook block is in `dev-setup.md`; `testing.md` §1 points to it;
`git diff --name-only` confirms no other owner-governed file touched.
**Risk/rollback:** docs only; revert the commit.

---

## Spec-coverage map (design §3 items → task)
| Design item | Task |
|---|---|
| #1 DB-per-worker from template | Task 2 |
| #2 pools read worker DSN | Task 2 (`test_pool` ← `worker_db_url`; harnesses inherit) |
| #3 delete `xdist_group` + worksteal | Task 2 (+`"db"` group, Clarify #4) |
| #4 TRUNCATE … RESTART IDENTITY | Task 2 |
| #5 `loop_scope="session"` | Task 2 |
| #6 dedicated tuned test PG + `.env.test` | Task 1 |
| #7 worker count + importtime | Task 3 Step 4 |
| #8 reliability gate + owner_report record | Task 3 |
| #9 leftover sweep / `others/` | Task 4 |
| #10 `.gitignore` final | Task 4 |
| #11 `.dockerignore` final | Task 4 |
| #12 packaging verify | Task 6 Step 1 |
| #13 `BASE_DIR` fix | Task 5 |
| #14 deployment-simplification verify | Task 6 Step 2 |
| #15 server-cleanup runbook | Task 6 Step 3 |
| #16 cross-phase deploy checklist | Task 7 |
| #17 owner-authorized rule/runbook text | Task 8 |

(No orphan tasks; every task maps to ≥1 design item.)

## Relocation path-grep (design moved/renamed files)
- `contacts/other.csv` → `others/other.csv`: grep-confirmed referenced by **no code/test**;
  `.gitignore` line `contacts` removed, `others/` added; `.dockerignore` gains `others` (Task 4).
- New `deployment/dev/compose.test.yaml` and `deployment/CLEANUP-ON-DEPLOY.md`: net-new, no
  inbound references to repoint.
- No source file is moved/renamed (the `apps/` move is its own, already-landed phase) — so no
  import repoints. Stale docstring paths in `tests/mock_server/e2e_harness.py`
  (`tests/potential/scenarios/…`) are cosmetic leftovers from the apps move; OPTIONAL to refresh,
  not required by this phase (noted, not a task).

---

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every design §3 item (#1–#17) maps to a task (coverage map); fixture
  names (`worker_db_url`, `_ensure_template_built`, `delete_call_bot_data`), DSN env names, and
  the TRUNCATE table list match the design §4 + the actual code read at Plan.
- [x] COMPLETENESS: PASS — no orphan requirement/task; every branch covered: `-n0` master path
  (Task 2 Step 8), CASCADE/lab-safety (FK facts + Clarify #3), pre-migration guard (Task 2 Step 3),
  connection-down skip (Task 2 Step 1), `owner_report` trio carve-out (Task 3 Step 2), id-stability
  (Task 3 Step 3), CI-absent (Clarify #5), BASE_DIR prod/test safety (Clarify #7). Clarify log has
  nothing open.
- [x] GRANULARITY: PASS — each task ends in an independently testable, reviewer-rejectable gate;
  Task 2 is intentionally one commit (design §4.3 atomicity) but its sub-steps are checkboxed.
- [x] DEPENDENCY: PASS — topological order: 1 → 2 → 3; 4/5/6/8 are `[P]`; 7 is the final gate
  after all. No two-deploy migration (no schema change ships).
- [x] TESTABILITY: PASS — each task states exact run command + expected output; the keystone's
  test IS the parallel full-suite green + zero `xdist_group` grep.
- [x] FRESH-EXECUTOR: PASS — exact paths, full code/compose/YAML, exact shell commands, the
  marker-deletion recipe with post-verification; no "TBD"/"handle errors"/"similar to".
- [x] SAFETY: PASS — every task has a one-revert rollback; Task 2 (highest risk) is a single
  atomic commit; no irreversible action (the prod runbook is written, not run); no deploy/no main.
- [x] RELOCATIONS: PASS — the only moved path (`other.csv`) was grepped repo-wide (unreferenced),
  its `.gitignore`/`.dockerignore` repoints are tasked; no source move → no import repoints.

## Suggested skill/rule improvements (for the owner — propose only)
- None blocking. Minor: the global `postgres-patterns/references/testing.md` still shows
  `pytestmark = pytest.mark.xdist_group("db")` as THE way to parallelize DB tests — after this
  phase the project's pattern is per-worker DBs + `worksteal`. That skill is shared across
  projects, so this is just an FYI, not an edit request.
