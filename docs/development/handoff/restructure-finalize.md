# Hand-off — restructure-finalize (deploy-readiness + test speedup)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: restructure-finalize".
**Design:** `docs/development/plans/2026-06-30-restructure-finalize-design.md` (READ FIRST — full spec: §3 17-item overview, §4 detail incl. fixture/compose/.env/rule text, §5 pre-mortem, §4.16 deploy gate).
**Plan:** `docs/development/plans/2026-06-30-restructure-finalize.md` (READ FIRST — zero-context TDD step-plan; 8 tasks, exact code/commands; `## Self-verify (gate — Plan)` block = PASS).

## Checklist
- [x] Design · commit `3e239eb9`
- [x] Plan · commit `e6a905d5`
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

## SCOPE of next step — what the EXECUTE session does
Implement `docs/development/plans/2026-06-30-restructure-finalize.md` task-by-task via `dev-execute` (main context, NO subagents). 8 tasks, each ending in an explicit gate; commit per green task (pre-authorized). Order: **T1** test-PG container + `.env.test` + pre-check → **T2 [ATOMIC, one commit]** per-worker template fixture + `test_pool` repoint + drop 7 fixture `run_migrations` + TRUNCATE + `loop_scope=session` + delete every `xdist_group` + `worksteal` → **T3** reliability gate (`-n16` ×5) + id-audit → **T4–6 [P]** `others/`+ignore files / `BASE_DIR` / packaging+deploy verify+runbook → **T7** §4.16 acceptance gate → **T8 [P]** owner-authorized `dev-setup.md` container block. The plan carries the exact code/compose/YAML/commands — follow it; do not re-derive.

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-06-30-restructure-finalize.md` — the step-plan (READ IN FULL; it has the exact fixture code, the marker-deletion recipe, and every gate).
2. `docs/development/plans/2026-06-30-restructure-finalize-design.md` — the spec behind it (§4 detail, §5 pre-mortem).
3. `.claude/rules/process.md` + the `dev-execute` skill — cycle + execute checklist (TDD, commit-per-task, EXECUTE-time `tighten-types`/`try-except` audits on the code you write).
4. **Bring the container up FIRST** — `docker compose -f deployment/dev/compose.test.yaml up -d --wait` exists only AFTER T1; until then the suite still runs on the native PG. From T2 on, every test run needs `:5433` up.

## GOTCHAS (incl. what Plan discovered)
- **Execute precondition (LOCKED #1):** start Execute only AFTER gemini-reviewer has fully landed. As the FIRST Execute step, re-run the §4.16 grep + `grep -rln 'xdist_group' tests/` (Plan counted **74** `call_bot_db` + **1** `xdist_group("db")` on `tests/libs/test_migrate.py`, both deleted in T2) — if gemini-reviewer added DB test modules/markers, fold them into T2 before running. Reference counts are current as of 2026-06-30 against the landed `apps/` layout.
- **Owner decision (2026-06-30): "go by the design" — NO deviations.** The broad `run_migrations` cleanup is NOT done: drop ONLY the **7** fixture-level calls T2 names; KEEP every migration-runner/assertion call (`test_migrate*`, `test_migration_*`, `test_data_migration`, `test_program_type_donor_migration`, `test_migrations_ad`) and every inline `run_migrations(test_pool)` — they are harmless idempotent no-ops on the pre-migrated clone (the advisory lock `77_000_001` is **per-database** → zero cross-worker contention; verified at Plan).
- **Atomicity** — T2's `xdist_group` deletion + per-worker fixture + `worksteal` are ONE commit; never split (races). Verify after: `grep -rn 'xdist_group' tests/` → zero; `grep -rn 'pytestmark = \[\s*\]' tests/` → zero.
- **Template rebuilds ONCE PER SESSION** (plan's fixture uses a `tmp_path_factory` shared marker, fresh each session + `pg_advisory_lock` race-gate) → a newly-added migration is auto-picked-up; NO "restart container after adding a migration" footgun. `-n0` (`worker_id=="master"`) always rebuilds fresh (no shared session dir) — handled explicitly in the fixture.
- **`CREATE … TEMPLATE` needs ZERO conns on the source** — the builder closes the template pool before any clone; the per-worker clone runs inside the advisory lock (serialized, fast).
- **TRUNCATE … CASCADE is FK-safe** — lab tables have NO FK path from `contacts` (lab_sends standalone; candidate_events' CASCADE FK dropped @005; `assigned_to` has no FK), so `cleanup_pg` cannot wipe lab data. `cleanup_lab` stays separate (DELETEs — unchanged).
- **Connection budget** — 16 × `test_pool` max 5 = 80 + transient admin/template/fresh-db pools « `max_connections=300`. If worker count > 16, recheck.
- **`asyncio_default_fixture_loop_scope="session"`** — if a red appears, suspect a stray `asyncio.run`/`new_event_loop()` in a fixture; the full-suite gate confirms.
- **NO CI test job exists** (`.github/workflows/deploy.yml` = build+deploy on push `main` only). Wire NOTHING for CI; the design's CI notes are hypothetical-future (the dev-setup block in T8 records the future `docker run --tmpfs` approach).
- **`BASE_DIR` → repo root** is behaviour-neutral (os.environ wins over `_env_file`; prod `.env` is dockerignored). Full-suite + `import main` gate (T5).
- **3 `owner_report` fails are PRE-EXISTING** (fail at `-n0`, ~1.5 s) — NOT a regression; don't fix, don't let them mask a new red.
- **Owner-governed edits** — T8 is the ONLY one (`dev-setup.md` + `testing.md` pointer, authorized 2026-06-30). `git diff --name-only` must show no other `.claude/**` / `CLAUDE.md` / settings change.

## NEXT
**Execute** — invoke `dev-execute` → implement `docs/development/plans/2026-06-30-restructure-finalize.md` task-by-task (commit per green task), then tick Execute here (+ final commit hash) and re-aim this hand-off at Post-work. **Precondition: gemini-reviewer fully landed** (re-grep first).

## OUT of scope
Bot behaviour change · the actual prod deploy + any server action (the runbook is written, not run) · the `apps/` move & gemini-reviewer builds (their own phases) · fixing the `owner_report` trio · general prod hardening/secrets/scaling · `UNLOGGED` tables · adopting testcontainers/pytest-postgresql wholesale.
