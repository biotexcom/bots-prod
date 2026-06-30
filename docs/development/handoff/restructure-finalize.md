# Hand-off — restructure-finalize (deploy-readiness + test speedup)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: restructure-finalize".
**Design:** `docs/development/plans/2026-06-30-restructure-finalize-design.md` (READ FIRST — full spec: §3 17-item overview, §4 detail incl. fixture/compose/.env/rule text, §5 pre-mortem, §4.16 deploy gate).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `3e239eb9`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The LAST phase of the 5-step repo restructure (libs → apps → docs → ai → gemini → **this**). Two work-streams in one phase: **W1** make the test suite fast + reliable by giving every xdist worker its own Postgres (cloned from a migrated template) on a dedicated tmpfs container, deleting the `xdist_group` that pins 74 DB modules to one core (measured 32.5 s / 404 % CPU → target ~9 s); **W2** finalize deploy-readiness for **only the refactor delta** (paths→`apps.<proj>`, `ai/**` ships as files, `deployment/prod|dev` split, `pyproject` packages, `BASE_DIR`) + tree hygiene (`others/`, ignore files). **No bot behaviour change. No deploy** — merge to `master` only.

## LOCKED decisions (never re-litigate)
- **Runs LAST**, after `apps/` move + gemini-reviewer have fully landed — Execute must not start before then (paths assume the `apps/` layout on disk).
- **D1 = dedicated disposable test-PG container** (variant 2): `deployment/dev/compose.test.yaml`, postgres:17, data on **tmpfs**, `fsync/synchronous_commit/full_page_writes=off`, `max_connections=300`, `:5433`. NOT the native systemd PG (it keeps serving `bots_dev`).
- **Container lifecycle:** on LAB it stays up forever (`restart: unless-stopped`, up once); CI runs it per-job; no per-session up/down. Documented in `.claude/rules/dev-setup.md` (owner-authorized edit — design §4.18).
- **Isolation primitive = template-clone + `TRUNCATE … RESTART IDENTITY`**, NOT rollback-per-test (the bot uses its own Dishka `asyncpg.Pool` → a test-side rollback can't undo its writes).
- **Distribution:** delete `xdist_group("call_bot_db")` from all 74 modules + `--dist loadgroup → worksteal`, **atomically** with the per-worker-DB fixture (removing the group before isolated DBs exist = instant races).
- **`others/`** (gitignored) holds only `contacts/other.csv` today; Hypothesis DB redirected to `others/.hypothesis/`; caches deleted not moved.
- **Deploy scope = the 5-phase refactor delta ONLY** — no prod hardening/secrets/scaling. "Minimal" = minimal change, FULL verification (§4.16 is the exhaustive gate).
- `pyproject` `packages` already set to `["apps","libs"]` by owner (2026-06-30) → W2 #12 is verify-only.

## SCOPE of next step — what the PLAN session must WRITE
Write the zero-context TDD step-plan `docs/development/plans/2026-06-30-restructure-finalize.md` (via `dev-plan` / `superpowers:writing-plans`). It must task, each as a RED→GREEN step with exact files + commands:
1. **`deployment/dev/compose.test.yaml`** (design §4.6) + `.env.test` add `DATABASE_TEST_URL`/`DATABASE_TEST_ADMIN_URL` → `:5433`.
2. **Per-worker DB template fixture** in `tests/conftest.py` (design §4.1): `_ensure_template_built` (advisory-lock + EXISTS gate, migrate once into `bots_test_template`, close all conns), `worker_db_url` clone/drop per `worker_id` (handle `"master"` for `-n0`), pool reads it (§4.2). Drop the now-redundant `run_migrations(test_pool)` calls in the scenario/lab conftests.
3. **`delete_call_bot_data` → `TRUNCATE … RESTART IDENTITY CASCADE`** (§4.4), keep EXISTS guard.
4. **Delete `xdist_group("call_bot_db")`** across the 74 modules (grep the exact list at Plan: `grep -rl 'call_bot_db' tests/`) + `pyproject` `addopts`: `loadgroup → worksteal` + add `asyncio_default_fixture_loop_scope = "session"` (§4.3/§4.5).
5. **Conftest pre-check** that skips DB tests with a clear message if `:5433` is down (§4.6).
6. **Reliability gate** — full suite green at `-n16` ×≥5; record the 3 `owner_report` fails as pre-existing (§4.8).
7. **W2 tree/config** — `others/` + move `contacts/other.csv` + Hypothesis-DB redirect + delete caches (§4.9); `.gitignore`/`.dockerignore` (§4.10–11); `BASE_DIR` → `parents[2]` (§4.13); verify `pyproject` packages (§4.12).
8. **W2 deploy verify** — Dockerfile `COPY apps/` + no build-script phase + compose paths (§4.14); write `deployment/CLEANUP-ON-DEPLOY.md` (§4.15); the §4.16 cross-phase checklist as the acceptance.
9. **Owner-governed rule edit** — add the §4.18 verbatim block to `.claude/rules/dev-setup.md` + pointer in `testing.md` (authorized 2026-06-30).
10. **Skill audit trail** (read/skip with proof per `dev-plan`). Re-grep all reference counts against the landed `apps/` layout (the 74-count + import sites may shift).

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-06-30-restructure-finalize-design.md` — the spec; §4 has the exact code/compose/.env/rule text to turn into steps.
2. `.claude/rules/process.md` + the `dev-plan` skill — current cycle + plan checklist.
3. `tests/conftest.py` (session pool, `cleanup_pg`, helpers) + `tests/apps/{call_bot,potential,lab}/scenarios/conftest.py` + `tests/apps/lab/conftest.py` (the `run_migrations` call sites that move into the template) — under the LANDED `apps/` layout.
4. `.claude/rules/testing.md` (xdist_group / cleanup_pg / e2e contracts) + `.claude/rules/database.md` (pool min/max) + `.claude/rules/dev-setup.md` (where the container runbook goes).

## GOTCHAS
- **Atomicity** — the `xdist_group` deletion and the per-worker-DB fixture ship in the SAME step; never split (races).
- **`CREATE … TEMPLATE` fails if any connection is open on the template** — the builder must close its migrate/admin conns before any worker clones.
- **Connection budget** — 16 × pool-max + e2e/admin must stay under `max_connections=300`; if a worker count > 16 is chosen, recheck.
- **`-n0` debugging** must keep working → `worker_id=="master"` → plain `bots_test`.
- **`asyncio_default_fixture_loop_scope="session"`** — audit for stray `asyncio.run`/`new_event_loop()` in fixtures before flipping; full-suite gate.
- **CI tmpfs** — GitHub Actions `services:` can't cleanly tmpfs-mount; run `pg-test` as an explicit `docker run --tmpfs` step (or accept durability-off-without-tmpfs in CI). CI cores 2–4 → smaller parallel win, tmpfs multiplier still applies.
- **3 `owner_report` fails are PRE-EXISTING** (fail at `-n0`, 1.5 s) — NOT this phase's regression; do not fix here, do not let them mask a real new failure.
- **Apps-move must be fully landed** — if any `from call_bot…` still resolves at root, the fixture imports will break; the §4.16 grep is the guard.

## NEXT
**Plan** — invoke `dev-plan` (`superpowers:writing-plans`) → write `docs/development/plans/2026-06-30-restructure-finalize.md` per the SCOPE above, self-verify, then tick Plan here (+ commit hash) and re-aim this hand-off at Execute.

## OUT of scope
Bot behaviour change · the actual prod deploy + any server action (the runbook is written, not run) · the `apps/` move & gemini-reviewer builds (their own phases) · fixing the `owner_report` trio · general prod hardening/secrets/scaling · `UNLOGGED` tables · adopting testcontainers/pytest-postgresql wholesale.
