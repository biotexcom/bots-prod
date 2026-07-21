# selfheal ф1 «Core» — Implementation Plan

**Goal:** Build the selfheal machine's foundation: the `selfheal` Postgres database (6 tables,
seeded with the estate registry + the first repair queue + a metrics baseline mined from existing
session records), the sanitization/redaction choke point, the ф1 drift-lock guards, and the
prepared-for-one-owner-click hook batch + governed rule texts.

**Architecture:** All new code lives in `tooling/selfheal/` (a new package beside `tooling/dry/`,
importable as `tooling.selfheal.*` — same mechanism as `tooling.dry`, proven by
`tests/tooling/dry/test_common.py:10`). The DB is a SEPARATE database `selfheal` on the native
Postgres (unix socket, peer auth — probe: `psql -d bots_dev -tAc 'select 1'` → `1`), NEVER a
schema inside `bots_dev`, NEVER registered in the bot's `db/migrate.py::MIGRATION_NAMESPACES`
(`db/migrate.py:21` — bot-owned; adding selfheal there would run against the bot DB at startup).
Tests hit ONLY throwaway databases on the :5433 test container (`DATABASE_TEST_ADMIN_URL`,
mirror of `tests/libs/test_migrate_fresh_db.py:31-63`). Owner-governed artifacts (hooks, rules,
CLAUDE.md, `dev-hand-off` skill) are PREPARED in a staging directory and land only at the owner's
explicit click (Task 14).

**Tech stack:** Python 3.13 · asyncpg 0.31 (repo-pinned; JSONB codec via `set_type_codec` —
`libs/providers/infra.py:20`) · structlog · pytest-asyncio auto mode + xdist · bash hooks
(stdin JSON → exit code contract) · stdlib `unicodedata`/`hashlib`/`re` (no new dependencies).

**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` — read §3 items
A–E + J (ф1 slice), D25 (schema), D29 (C1/C2/C3), D27.3/D27.4, D28, D3, D26 (agent-models
content) BEFORE executing. This plan implements ONLY the ф1 slice of D30's map.

## Global constraints

- **English only** in every file, comment, commit, doc (owner rule; 3 Cyrillic homes untouched).
- **Owner-governed paths** (`.claude/rules/*`, `.claude/hooks/*`, `.claude/settings*.json`,
  `CLAUDE.md`, skills): the Execute session PREPARES content in staging; writing the real paths
  happens ONLY at Task 14 after the owner's explicit go, with the harden marker citing that
  authorization. Sole ф1 exception: `timezone.md` gains its UTC row via the standing
  «keep-in-sync» applied-sync exception (CLAUDE.md owner-governed §, second exception) — listed
  in the hand-off's «⚠️ Owner — proposals» block as «applied-sync: …».
- **DB isolation (D19):** production DB name `selfheal` on native PG (socket DSN
  `postgresql:///selfheal`); repo tests touch only `selfheal_test_*` throwaway DBs on :5433.
  Nothing in `tests/conftest.py` cleanup fixtures or `db/migrate.py` learns about selfheal.
- **All time UTC** (`timestamptz`, `datetime.now(UTC)`); machine-facing — no Tashkent conversion.
  `timezone.md` registry row ships in Task 1 (same change).
- **Numbers and ids only** in anything a hook injects into session context (D27.3) — never DB
  text.
- **Sanitize-at-write (D29-C2):** every text value entering the selfheal DB passes
  `sanitize_for_db()` (invisible-Unicode strip + secret/PII redaction) — enforced by routing all
  writes through `tooling.selfheal.store.SelfhealStore`.
- **Lint/typing:** `mypy --strict` clean (pyproject `[tool.mypy]` strict=true), ruff clean; all
  embedded snippets ≤88 cols; `tooling/**` has the `T201` (print) exemption
  (pyproject line ~105) — scripts may print verdicts.
- **Tree-walk rule (retro П1):** any repo-walking test MUST use
  `tests/boundary_helpers.py:52::iter_repo_files(*, suffix="", under="")` — a raw `rglob` in
  tests goes RED via the meta drift-lock.
- **Test scope:** tight per-task selection while iterating; full `pytest tests/` at each task's
  green claim is NOT required — one full run at Task 15 (and the dev-execute checkpoint cadence).
- **≤16 tasks** (this plan has 15).

## Skill audit trail (§2)

- READ IN FULL: `python-idioms` (line-level style for all new modules), `error-handling-patterns`
  (narrow catches, `raise from`, log-or-raise for scripts/store), `structured-logging`
  (event naming, `capture_logs` testing), `python-testing-strategies` (fixture/factory/AAA
  shapes; NOTE: its strict-mode+Supabase text contradicts this repo — `testing.md` §1 auto mode
  + local PG WINS, contradiction already journaled in the estate audit §1), `postgres-patterns`
  (schema types #4, identity PKs, partial/unique indexes #16, JSONB codec #8, specific asyncpg
  exceptions #13, advisory lock #19), `async-python-patterns` (asyncio.run scripts, TaskGroup
  not needed — sequential scripts; no fire-and-forget anywhere in ф1),
  `python-layered-architecture` (kept: plain layered split store/seeds/miner; Protocols not
  needed — single concrete store, no consumer variance).
- SKIPPED with proof: `telegram-features`/`mock-telegram-server`/`telegram-webapp` (ф1 touches
  zero aiogram/bot code — no handler, keyboard, FSM, webhook files in the file map),
  `redis-patterns` (zero Redis usage in file map), `fastapi-patterns` (no `api/` routes),
  `docker-patterns` + `docker-networking-images` (no compose/Dockerfile change; test container
  used as-is), `python-performance` (one-shot scripts over ≤1k rows / 866 files — no hot path),
  `test-quality` (its own "when NOT" excludes thin CRUD/scripts; property-testing need is covered
  by the independent-oracle rule below), `python-design-patterns` (no new class hierarchy — one
  concrete store class mirroring the existing `libs.llm.capture.repo` shape + pure functions),
  `webapp-*`/`ios-telegram-style`/`js-*`/`mobile-form-ux`/`vanilla-js-modern` (no frontend),
  `dev-ai-brain`/`dev-manager-skill`/`dev-system-spec` as AUTHORING skills (no brain/manager
  skill/spec ships in ф1 — spec deliberately deferred to ф4 by design D27.5).
- `dry` catalog: see REUSE-CATALOG line in the self-verify block.
- `context7`: N/A — no new third-party library (asyncpg/structlog/pytest already repo-pinned);
  the one NEW external surface is Claude Code hooks, verified against official docs (ledger).

## External-API verification ledger (§3)

1. **Claude Code hook events** — verified 2026-07-21 at `code.claude.com/docs/en/hooks`:
   - [x] `ConfigChange` EXISTS; matchers `user_settings` / `project_settings` /
     `local_settings` / `policy_settings` / `skills`; CAN block: exit 2 (or
     `{"decision":"block"}`) blocks the change taking effect (policy_settings unblockable).
   - [x] `PreCompact`: matchers `auto`|`manual`; input carries `session_id`,
     `transcript_path`, `cwd`, `hook_event_name` (the drafts also read `.trigger` — field
     verified present in the drafts' contract; treat as optional: `jq -r '.trigger // "auto"'`
     already defaults). Exit 0 = allow.
   - [x] `SessionStart`: matchers incl. `compact`; input has `source`; context injection output
     `{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"..."}}`.
   - [x] `cleanupPeriodDays` — verified at `code.claude.com/docs/en/settings`: default 30 days,
     session files deleted at startup past the cutoff. Oldest local dev record = 2026-06-27
     (probe `ls -t`) → backfill (Tasks 6–7) runs in the FIRST Execute half.
2. **Session record JSONL** (consumer-shape probes run 2026-07-21 on live files):
   - [x] Location: `~/.claude/projects/-root-clinic-bot*/…jsonl` — 866 files in the main dir,
     4 in this worktree's dir, reviewer/aux worktree dirs exist; `ai-surfaces-*` dirs are BOT
     runtime sessions (excluded from backfill).
   - [x] Record shape: assistant records carry top-level `"timestamp"` (ISO-8601 Z, probed:
     `2026-07-21T08:58:28.772Z`), `"type"`, `"message"` with `usage.output_tokens` /
     `input_tokens` / `cache_creation_input_tokens`, tool_use blocks with `name=="Skill"` and
     `input.skill` — exactly the surface `others/retro_speed_mine.py:20-76` (the working miner
     seed, ran in retro #3) already consumes. First line of a file may be a header record
     (keys `mode`/`sessionId`/`type`) — skip non-JSON/typeless lines as the seed does.
   - [x] Errors: `OSError` on unreadable file → skip file; `json.JSONDecodeError` per line →
     skip line (seed's proven policy). No retry (local disk).
3. **asyncpg 0.31** (repo-known surface; pins from live code):
   - [x] `create_pool(dsn=..., database=..., min_size, max_size, command_timeout, init=...)` +
     explicit-kwarg-overrides-DSN — `tests/libs/test_migrate_fresh_db.py:40-54`.
   - [x] `fetch/fetchrow/fetchval/execute` + `$1` params + `conn.transaction()` +
     `pg_advisory_lock` — `db/migrate.py:43-136`.
   - [x] JSONB codec: `conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads,
     schema="pg_catalog")` — `libs/providers/infra.py:20`.
   - [x] Errors: `asyncpg.PostgresError` base; specific `UniqueViolationError` for idempotency
     races (postgres-patterns #13). No stamina retry for local PG (`error-handling.md` §4
     category 1); scripts fail loud.
4. **stdlib `unicodedata`** (new-to-plan surface — runnable probe 2026-07-21):
   - [x] Category oracle probed: U+200B/200C/200D/FEFF/202E/2066/E0041/00AD → `Cf`;
     tab/newline → `Cc`. Estate scan probe over `.claude/**`+`ai/**`: currently CLEAN (zero
     invisible codepoints) → scanner guard is born green; non-vacuity via synthetic-file test.
5. **psql CLI in hooks** — probed: `psql -d bots_dev -tAc 'select 1'` → `1` (peer auth works
   for root on the socket); bare `psql` fails (no `root` DB) — hooks always pass `-d selfheal`
   and degrade with `2>/dev/null || exit 0`.
6. **git facts:** `.claude/settings.json` AND `.claude/settings.local.json` are both TRACKED
   (`git ls-files` probe) → the sha manifest covers both + `.claude/hooks/*.sh`, and is
   identical across worktrees. `.gitignore` has NO `docs/compact-snapshots` or
   `tooling/selfheal/backups` lines yet (probe — the Task 8 RED proof).

No unverifiable-at-Plan deferrals.

## Norms & safeguards

- Logging: every script/module logs via `structlog.get_logger(__name__)`; `setup_logging` from
  `libs.core.logging_config` (line 71) called in each `__main__`. Events snake_case with
  `*_started`/`*_completed` pairs per flow: `selfheal_migrate_*`, `estate_seed_*`,
  `repairs_seed_*`, `metrics_backfill_*`. Correlation field: `run_label` (a caller-passed string,
  e.g. `"f1-provision"`). These are LAB-local dev tools — NOT prod-reachable; no Telegram error
  handler (error topic wiring is a bot-process concern, `logging.md` §5 scope). Failures print +
  raise (exit non-zero) — loud by construction. The Bash-tool nesting caveat does not apply
  (no `claude` subprocesses anywhere in ф1).
- Errors: scripts validate inputs at top (fail fast), catch NOTHING broad; the store lets
  `asyncpg.PostgresError` propagate (repo raises, caller decides — `libs.llm.capture.repo`
  pattern). `raise X from e` everywhere a wrap happens.
- Types: `StrEnum` for every closed set (`World`, `Kind`, `FoundBy`, `RepairStatus`,
  `Provenance`, `RotSpeed`, `GreenTier`); frozen `slots=True` dataclasses for seeds/stats;
  `| None` for absence; zero `Any`.
- Naming (dry glossary): `sanitize_for_db` / `strip_invisible` / `find_invisible` (guard →
  `ensure_*`/`validate_*` shape not used — these TRANSFORM, verb chosen accordingly),
  `redact_secrets`, `redact_phones`, `enumerate_estate` (build a collection),
  `mine_session` (extract), `seed_*` scripts.
- DB naming deviations from D25 shorthand (documented here, used everywhere): D25 "class" →
  column `repair_class`; D25 "trigger" → `triggered_by`; D25 "at" → `recorded_at` (metrics) /
  `happened_at` (package_updates) — sidesteps PG keyword ambiguity (`AT TIME ZONE`, `TRIGGER`).
- Security: `$1` params everywhere (one exception: throwaway-test-DB names interpolated into
  DDL exactly as `tests/libs/test_migrate_fresh_db.py:27-43` already does — controlled internal
  constant, documented there); no secrets in code; redaction patterns live in `sanitize.py`.
- Invariants that must never break: bot's `run_migrations` untouched
  (`tests/libs/test_migrate_fresh_db.py:77` stays `applied == 47`); no new entries in
  `MIGRATION_NAMESPACES`; `optimizer/` untouched (absorbed only at ф4); nothing installed into
  `.claude/hooks`/`settings.json` before Task 14's owner click.

## Clarify log (all closed)

1. *Where do ф1 DB/scripts live if the engine home is ф3?* → `tooling/selfheal/` starts NOW
   (design §3-A assigns the DB to ф1 and D22 fixes the home name); ф3 adds the conductor into
   the same package. No relocation later.
2. *How do selfheal migrations run if not via `db/migrate.py`?* → Own tiny runner
   `tooling/selfheal/db/migrate.py` (single namespace, advisory lock, same file-order contract);
   the bot's runner stays ignorant of selfheal (D19 isolation).
3. *Postgres schema inside the DB?* → `public` (own database = isolation already); queries stay
   unqualified (`SELECT count(*) FROM repairs`), which keeps the hooks' psql one-liners short.
4. *Estate seed source — parse the audit markdown?* → No: the seed AUTO-ENUMERATES the estate
   from the filesystem at run time (globs below) and applies a small hand-transcribed overrides
   map (rot tiers, battery flags) taken from `others/audit/2026-07-18-estate.md`. The audit file
   is the Execute session's crib, not a runtime input (it is gitignored + main-checkout-only).
5. *ф1 seed scope* — dev world: rules, commands, hooks, project skills, global skills,
   CLAUDE.md; prod world: brains (`ai/**/CLAUDE.md` incl. `ai/mcp/document-reader/CLAUDE.md` —
   probed), prod rules (`ai/common/rules/*.md` + `ai/surfaces/*/.claude/rules/*.md`),
   user-behavior skills (`ai/surfaces/qa-assistant/*/skills/*/SKILL.md`). DEFERRED by design:
   packages + Claude CLI row + `kind=memory` rows → ф4 (design §3-H); `docs/system` specs →
   ф8 (their migration phase); mock-server row → ф4 (D24 is Saturday work).
6. *Lease unique-index on open repairs?* → NO at ф1: multiple open findings per artifact are
   legitimate (П2/П4/П5/П12/П15 all target `dev-plan`); the artifact LEASE is a ф3 engine
   mechanism (D30 map line ф3 "artifact leases"). ф1 adds only the `seed_key` idempotency index.
7. *`state.doors` initial value?* → `closed` with `reason='construction — machine not built'`
   (honest state: D27.2 says nothing autonomous runs mid-construction; reopening is owner-only,
   which matches how the trial will end).
8. *Which settings files does the sha manifest cover?* → tracked files only: `settings.json` +
   `settings.local.json` (both tracked — ledger #6) + sorted `.claude/hooks/*.sh`. The watchman
   hook registers for ConfigChange matcher `project_settings`; `local_settings` also tracked so
   add that matcher too. `policy_settings`/`user_settings`/`skills` out of ф1 scope (noted for
   the owner).
9. *Worktree-exemption removal "for machine sessions"* → mechanically indistinguishable from
   human worktree sessions, so the exemption line is removed ENTIRELY (conservative superset of
   D29-C1; a human worktree session repairing a gated path must run the harden pipeline anyway
   — `mkdir -p others/harden` works in worktrees).
10. *Hand-off self-review gate needs the dev-hand-off skill to describe the section* → the
    companion one-paragraph skill edit is part of the SAME owner click (else the gate creates
    П7-class friction: a gate demanding a section no skill defines).
11. *Backfill idempotency* → rerun-safe by `DELETE FROM metrics WHERE meta->>'source' =
    'backfill'` first; repair/artifact seeds are upserts (partial-unique keys).
12. *Redaction library?* → hand-rolled scoped regex + exact-match of local `.env`/`.env.test`
    values (strongest signal: redact what we KNOW is secret). `detect-secrets`-class scanners
    are repo-audit tools, wrong shape for a per-string choke point; not crypto/auth (vetted-lib
    rule not triggered). Phone PII: `+`-prefixed international + bare `998\d{9}` only —
    date-like digit runs deliberately NOT matched (false-positive guard); named-PII redaction is
    out of scope and recorded as a known limit in the module docstring.
13. *Where do prepared hooks/rules live pre-click?* → staging dir
    `docs/development/selfheal-f1-batch/` (committed, pre-authorized docs area; ephemeral
    — deleted at ф1 Post-work after install).
    **AMENDED at Execute T12 (2026-07-21):** the dir was planned under
    `docs/development/plans/`, but `require-selfverify.sh:27-28` treats EVERY
    `^docs/development/plans/.+\.md$` (minus `-design`/`-archive`) as a Plan doc, so the
    batch's `README.md` was blocked for "missing '## Self-verify' block" — a real gate
    collision, not a plan-quality finding. The batch therefore lives one level up, in
    `docs/development/selfheal-f1-batch/`: still the cycle's pre-authorized docs area,
    still deleted at Post-work, zero rule/hook change needed. Journaled as a
    process-observation (hook scope over-breadth, П7 family).
14. *П13/П14/П15 rows* → `status='waiting'`, `found_by='owner'`, `meta.covered_by` naming the
    construction that closes them (hand-off LOCKED decision).
15. *Does `psql` printing `doors=closed` violate "numbers and ids only"?* → No: the value is a
    CHECK-constrained enum from our own DB (not free text); D27.1 explicitly shows the line
    «machine stopped: 3 reverts». Free-text fields (`reason`) are NEVER printed.

## File map (created unless marked Modify)

```
tooling/selfheal/__init__.py
tooling/selfheal/model.py            # StrEnums + frozen dataclasses
tooling/selfheal/sanitize.py         # invisible-Unicode + secrets/PII (T2)
tooling/selfheal/store.py            # SelfhealStore — THE write choke point (T3)
tooling/selfheal/db/__init__.py
tooling/selfheal/db/migrate.py       # own runner (T1)
tooling/selfheal/db/migrations/001_init.sql
tooling/selfheal/seed_estate.py      # T4 (also seeds state.doors)
tooling/selfheal/seed_repairs.py     # T5 (K-remainder + П2–П15 data inside)
tooling/selfheal/miner.py            # mine_session() (T6)
tooling/selfheal/backfill_metrics.py # T6
tests/tooling/selfheal/__init__.py … test_migrate.py test_sanitize.py test_store.py
tests/tooling/selfheal/test_seed_estate.py test_seed_repairs.py test_miner.py
tests/test_selfheal_guards.py        # T8+T9+T10 drift-locks (one file, three tests)
docs/development/selfheal-f1-batch/   # T11–T13 staging (hooks, diffs, rules, batteries)
Modify: .gitignore (T8) · .claude/rules/timezone.md (T1, applied-sync)
Modify at T14 ONLY (owner click): .claude/hooks/* · .claude/settings.json ·
  .claude/rules/{selfheal,agent-models}.md · CLAUDE.md · .claude/skills/dev-hand-off/SKILL.md ·
  .claude/approved-config.sha256
```

Task order: T1→T2→T3→(T4,T5,T6)→T7 — the DB half runs FIRST (30-day record window). Then
T8/T9/T10 `[P]` (independent guards), T11→T12→T13 (staging), T14 (owner click), T15 (close).

---

### Task 1: Package skeleton, schema migration, selfheal migration runner

**Files:** Create `tooling/selfheal/{__init__.py,model.py}`,
`tooling/selfheal/db/{__init__.py,migrate.py,migrations/001_init.sql}`,
`tests/tooling/selfheal/{__init__.py,conftest.py,test_migrate.py}`.
Modify `.claude/rules/timezone.md` (one table row — applied-sync; the worktree write-gate
exemption at `require-harden-marker.sh:19` is still live during Execute, so the Edit passes).

**Interfaces produced:** `tooling.selfheal.model` — `World`, `Kind`, `FoundBy`, `RepairStatus`,
`Provenance`, `RotSpeed`, `GreenTier` (all `StrEnum`); `run_selfheal_migrations(pool) -> int`
(applied count); test fixture `selfheal_pool` (throwaway DB per test on :5433).

- [ ] **Step 1: failing test** — `tests/tooling/selfheal/conftest.py`:

```python
"""Throwaway selfheal test DB per test on the :5433 container.

Mirror of tests/libs/test_migrate_fresh_db.py:31-63 — a separate DATABASE is
the only clean isolation (never bots_test; never the native PG — D19).
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

_FRESH_DB = (
    f"selfheal_test_{os.environ.get('PYTEST_XDIST_WORKER', 'main')}"
)


async def _init_conn(conn: asyncpg.Connection) -> None:
    # 3-line twin of libs/providers/infra.py::_init_connection — private
    # symbol there; below the dry extraction floor here.
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog"
    )


@pytest_asyncio.fixture
async def selfheal_pool() -> AsyncIterator[asyncpg.Pool]:
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip("DATABASE_TEST_ADMIN_URL not set")
    admin = await asyncpg.connect(dsn=dsn)
    try:
        await admin.execute(
            f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)'
        )
        await admin.execute(f'CREATE DATABASE "{_FRESH_DB}"')
    finally:
        await admin.close()
    pool = await asyncpg.create_pool(
        dsn=dsn, database=_FRESH_DB, min_size=1, max_size=2,
        command_timeout=30, init=_init_conn,
    )
    assert pool is not None
    try:
        yield pool
    finally:
        await pool.close()
        admin = await asyncpg.connect(dsn=dsn)
        try:
            await admin.execute(
                f'DROP DATABASE IF EXISTS "{_FRESH_DB}" WITH (FORCE)'
            )
        finally:
            await admin.close()
```

`tests/tooling/selfheal/test_migrate.py`:

```python
from __future__ import annotations

import asyncpg

from tooling.selfheal.db.migrate import run_selfheal_migrations

_TABLES = (
    "artifacts", "repairs", "package_updates", "metrics", "runs", "state",
)


async def test_fresh_migrate_creates_six_tables(
    selfheal_pool: asyncpg.Pool,
) -> None:
    applied = await run_selfheal_migrations(selfheal_pool)
    assert applied == 1
    for table in _TABLES:
        exists = await selfheal_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = $1)", table,
        )
        assert exists is True, f"{table} missing"


async def test_migrate_is_idempotent(selfheal_pool: asyncpg.Pool) -> None:
    assert await run_selfheal_migrations(selfheal_pool) == 1
    assert await run_selfheal_migrations(selfheal_pool) == 0


async def test_repairs_status_check_rejects_unknown(
    selfheal_pool: asyncpg.Pool,
) -> None:
    await run_selfheal_migrations(selfheal_pool)
    import pytest

    with pytest.raises(asyncpg.CheckViolationError):
        await selfheal_pool.execute(
            "INSERT INTO repairs (found_by, status) VALUES ($1, $2)",
            "checker", "bogus",
        )
```

- [ ] **Step 2:** `pytest tests/tooling/selfheal/test_migrate.py -v` → FAIL
  (`ModuleNotFoundError: tooling.selfheal`).
- [ ] **Step 3: implement.** `tooling/selfheal/__init__.py`, `db/__init__.py`,
  `tests/tooling/selfheal/__init__.py`: empty. `tooling/selfheal/model.py`:

```python
"""selfheal vocabularies — closed sets as StrEnum (design D25).

Stored as text with CHECK constraints; a NEW member = enum member + a new
migration widening the CHECK (the machine may ship that via its own
pipeline once built). Open sets (runs.run_type, metrics.name) are plain
text by design — no enum here.
"""

from __future__ import annotations

from enum import StrEnum


class World(StrEnum):
    DEV = "dev"
    PROD = "prod"


class Kind(StrEnum):
    BRAIN = "brain"
    RULE = "rule"
    SKILL = "skill"
    COMMAND = "command"
    HOOK = "hook"
    PACKAGE = "package"
    MEMORY = "memory"


class FoundBy(StrEnum):
    COLLISION = "collision"
    SELF_REVIEW = "self_review"
    CHECKER = "checker"
    OWNER = "owner"


class RepairStatus(StrEnum):
    OPEN = "open"
    FIXED = "fixed"
    OWNER_REVIEWED = "owner_reviewed"
    REVERTED = "reverted"
    WAITING = "waiting"
    PROPOSAL = "proposal"


class Provenance(StrEnum):
    OWNER = "owner"
    OWN_SESSION = "own_session"
    THIRD_PARTY_TEXT = "third_party_text"


class RotSpeed(StrEnum):
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"


class GreenTier(StrEnum):
    FACT = "fact"
    MODEL_OPINION = "model_opinion"
```

`tooling/selfheal/db/migrations/001_init.sql` — the six D25 tables (column-name deviations per
Norms; every FK column indexed per `database.md` #1):

```sql
-- selfheal 001: six core tables (design D25). UTC end-to-end (timestamptz).
-- Stable core columns + jsonb meta; extension = new key, no migration.
CREATE TABLE artifacts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    path text NOT NULL,
    world text NOT NULL CHECK (world IN ('dev', 'prod')),
    kind text NOT NULL CHECK (kind IN
        ('brain', 'rule', 'skill', 'command', 'hook', 'package', 'memory')),
    category text,
    subject text,
    verified_version text,
    verified_at timestamptz,
    truth_sources jsonb NOT NULL DEFAULT '[]',
    rot_speed text CHECK (rot_speed IN ('fast', 'medium', 'slow')),
    rot_ttl_days integer,
    has_guard boolean NOT NULL DEFAULT false,
    has_battery boolean NOT NULL DEFAULT false,
    has_probe_bank boolean NOT NULL DEFAULT false,
    importance text NOT NULL DEFAULT 'normal'
        CHECK (importance IN ('critical', 'normal')),
    owner_pinned boolean NOT NULL DEFAULT false,
    invocations bigint NOT NULL DEFAULT 0,
    last_used_at timestamptz,
    valid_from timestamptz NOT NULL DEFAULT now(),
    invalid_at timestamptz,
    meta jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX idx_artifacts_live_path
    ON artifacts (path) WHERE invalid_at IS NULL;
CREATE INDEX idx_artifacts_kind ON artifacts (kind);

CREATE TABLE runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_type text NOT NULL,
    triggered_by text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running' CHECK (status IN
        ('running', 'completed', 'failed', 'timeout', 'budget_stop')),
    session_id text,
    planned integer,
    done integer,
    skipped integer,
    limit_hit text CHECK (limit_hit IN ('time', 'budget', 'attempts')),
    tokens bigint,
    cost_usd numeric,
    transcript_path text,
    meta jsonb NOT NULL DEFAULT '{}'
);

CREATE TABLE repairs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    artifact_id bigint REFERENCES artifacts (id),
    found_at timestamptz NOT NULL DEFAULT now(),
    found_by text NOT NULL CHECK (found_by IN
        ('collision', 'self_review', 'checker', 'owner')),
    repair_class text,
    provenance text NOT NULL DEFAULT 'own_session' CHECK (provenance IN
        ('owner', 'own_session', 'third_party_text')),
    red_evidence text,
    source_session jsonb,
    probe text,
    action text,
    commit_sha text,
    edits jsonb,
    attempts integer NOT NULL DEFAULT 0,
    verifier_model text,
    verdict text,
    green_tier text CHECK (green_tier IN ('fact', 'model_opinion')),
    provisional_until_uses integer,
    status text NOT NULL DEFAULT 'open' CHECK (status IN
        ('open', 'fixed', 'owner_reviewed', 'reverted', 'waiting',
         'proposal')),
    outcome text CHECK (outcome IN ('holding', 'recurred')),
    tokens bigint,
    cost_usd numeric,
    run_id bigint REFERENCES runs (id),
    meta jsonb NOT NULL DEFAULT '{}',
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_repairs_status ON repairs (status);
CREATE INDEX idx_repairs_artifact ON repairs (artifact_id);
CREATE INDEX idx_repairs_run ON repairs (run_id);
CREATE INDEX idx_repairs_found_at ON repairs (found_at);
CREATE UNIQUE INDEX idx_repairs_seed_key
    ON repairs ((meta ->> 'seed_key')) WHERE meta ? 'seed_key';

CREATE TABLE package_updates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    package text NOT NULL,
    from_version text,
    to_version text,
    from_sha text,
    to_sha text,
    verified_by text,
    outcome text CHECK (outcome IN ('held', 'rolled_back')),
    happened_at timestamptz NOT NULL DEFAULT now(),
    run_id bigint REFERENCES runs (id),
    meta jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_package_updates_run ON package_updates (run_id);
CREATE INDEX idx_package_updates_package ON package_updates (package);

CREATE TABLE metrics (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    scope text NOT NULL,
    name text NOT NULL,
    value numeric,
    meta jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_metrics_name_at ON metrics (name, recorded_at);

CREATE TABLE state (
    key text PRIMARY KEY,
    value text NOT NULL,
    reason text,
    changed_by text,
    changed_at timestamptz NOT NULL DEFAULT now(),
    meta jsonb NOT NULL DEFAULT '{}'
);
```

`tooling/selfheal/db/migrate.py`:

```python
"""selfheal migration runner — SEPARATE from the bot's db/migrate.py.

Single namespace, applies tooling/selfheal/db/migrations/*.sql in filename
order; tracking table public.applied_migrations in the selfheal DB itself;
advisory lock serializes concurrent callers (design D19: the bot runner
never learns about selfheal).
"""

from __future__ import annotations

from pathlib import Path

import asyncpg
import structlog

logger = structlog.get_logger(__name__)

_MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_LOCK_ID = 77_000_002  # distinct from db/migrate.py's 77_000_001

_CREATE_TRACKING = """\
CREATE TABLE IF NOT EXISTS applied_migrations (
    filename text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);
"""


async def run_selfheal_migrations(pool: asyncpg.Pool) -> int:
    """Apply unapplied migrations; return how many were applied."""
    applied_count = 0
    async with pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_ID)
        try:
            await conn.execute(_CREATE_TRACKING)
            rows = await conn.fetch("SELECT filename FROM applied_migrations")
            done = {r["filename"] for r in rows}
            files = sorted(
                f for f in _MIGRATIONS_DIR.iterdir()
                if f.suffix == ".sql" and f.name not in done
            )
            for sql_file in files:
                logger.info(
                    "selfheal_migrate_started", filename=sql_file.name
                )
                async with conn.transaction():
                    await conn.execute(sql_file.read_text(encoding="utf-8"))
                    await conn.execute(
                        "INSERT INTO applied_migrations (filename) "
                        "VALUES ($1)", sql_file.name,
                    )
                logger.info(
                    "selfheal_migrate_completed", filename=sql_file.name
                )
                applied_count += 1
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", _LOCK_ID)
    return applied_count
```

`timezone.md` — append to the Reference map table (applied-sync; cite in hand-off proposals):

```markdown
| selfheal machine (DB `selfheal`, seeds/backfill scripts, Saturday engine) | **UTC** | `timestamptz` end-to-end; scripts use `datetime.now(UTC)`; no Tashkent conversion | Machine-facing work, machine reports stay UTC (design D25) |
```

- [ ] **Step 4:** `pytest tests/tooling/selfheal/test_migrate.py -v` → 3 PASS (needs the :5433
  container up: `docker compose -f deployment/dev/compose.test.yaml up -d`, normally running).
- [ ] **Step 5:** `uv run ruff check tooling/selfheal tests/tooling/selfheal && uv run mypy
  tooling/selfheal` → clean. Commit:
  `git add tooling/selfheal tests/tooling/selfheal .claude/rules/timezone.md && git commit -m
  "feat(selfheal f1 T1): selfheal DB schema + own migration runner"`.

**DoD:** fresh throwaway DB migrates to 6 tables; second run applies 0; CHECK rejects bogus
status; bot suite untouched (`pytest tests/libs/test_migrate_fresh_db.py` still green,
`applied == 47`). **Risk/rollback:** pure addition — revert the commit.

---

### Task 2: Sanitization + redaction module

**Files:** Create `tooling/selfheal/sanitize.py`, `tests/tooling/selfheal/test_sanitize.py`.

**Interfaces produced:** `find_invisible(text) -> tuple[InvisibleHit, ...]`
(`InvisibleHit(offset: int, codepoint: str)` frozen slots dataclass, codepoint like `"U+200B"`),
`strip_invisible(text) -> str`, `redact_secrets(text) -> str`, `redact_phones(text) -> str`,
`sanitize_for_db(text) -> str` (composition of all three).

- [ ] **Step 1: failing test** (oracle INDEPENDENT of the module — П9 lesson; the
  `libs.core.uzbek_latin` card's property-test-vs-`unicodedata` precedent):

```python
from __future__ import annotations

import unicodedata

import pytest

from tooling.selfheal.sanitize import (
    find_invisible,
    redact_phones,
    redact_secrets,
    sanitize_for_db,
    strip_invisible,
)


@pytest.mark.parametrize(
    "cp", [0x200B, 0x200C, 0x200D, 0xFEFF, 0x202E, 0x2066, 0xE0041, 0x00AD],
)
def test_detects_format_codepoints(cp: int) -> None:
    # Independent oracle: every probed char IS category Cf per unicodedata.
    assert unicodedata.category(chr(cp)) == "Cf"
    hits = find_invisible(f"a{chr(cp)}b")
    assert [h.codepoint for h in hits] == [f"U+{cp:04X}"]
    assert strip_invisible(f"a{chr(cp)}b") == "ab"


def test_keeps_tab_newline_cr_and_plain_text() -> None:
    text = "line1\n\tline2\r\nПривет — ok"
    assert find_invisible(text) == ()
    assert strip_invisible(text) == text


def test_strips_other_control_chars() -> None:
    assert strip_invisible("a\x00b\x1bc") == "abc"


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-api03-" + "x" * 40,
        "123456789:" + "A" * 35,          # Telegram bot token shape
        "AKIA" + "Z" * 16,
        "ghp_" + "a" * 36,
    ],
)
def test_redacts_token_shapes(secret: str) -> None:
    out = redact_secrets(f"failed with {secret} here")
    assert secret not in out
    assert "[REDACTED]" in out


def test_redacts_env_values(tmp_path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text("MY_TOKEN=supersecretvalue123\nSHORT=ab\n")
    monkeypatch.setattr(
        "tooling.selfheal.sanitize._ENV_FILES", (env,)
    )
    out = redact_secrets("log said supersecretvalue123 leaked; ab stays")
    assert "supersecretvalue123" not in out
    assert "ab stays" in out  # <8-char values never redacted


@pytest.mark.parametrize(
    "text, expected",
    [
        ("call +998 90 123 45 67 now", "call [PHONE] now"),
        ("wa +79161234567.", "wa [PHONE]."),
        ("bare 998901234567 too", "bare [PHONE] too"),
        ("date 2026-07-21 10:30 stays", "date 2026-07-21 10:30 stays"),
        ("sha 4a236c4d stays", "sha 4a236c4d stays"),
    ],
)
def test_phone_redaction_spares_dates_and_shas(
    text: str, expected: str,
) -> None:
    assert redact_phones(text) == expected


def test_sanitize_for_db_composes() -> None:
    dirty = "tok sk-ant-api03-" + "y" * 40 + " ph +998901234567​"
    clean = sanitize_for_db(dirty)
    assert "​" not in clean
    assert "sk-ant" not in clean
    assert "[PHONE]" in clean
```

- [ ] **Step 2:** `pytest tests/tooling/selfheal/test_sanitize.py -v` → FAIL (ImportError).
- [ ] **Step 3: implement** `tooling/selfheal/sanitize.py`:

```python
"""Text hygiene at the selfheal DB-write choke point (design D29-C2).

- strip_invisible: removes invisible/trick Unicode (category Cf/Co, and Cc
  except tab/newline/CR) — the poisoned-text / invisible-payload defense.
- redact_secrets: exact local .env/.env.test values (len >= 8) + common
  token shapes -> [REDACTED].
- redact_phones: international +NN... numbers and bare 998-prefixed UZ
  numbers -> [PHONE]. KNOWN LIMIT: names/emails are not redacted; date-like
  digit runs are deliberately not matched; _ENV_FILES covers THIS checkout's
  .env/.env.test only — a worktree without .env redacts .env.test values
  only until the branch merges into the main checkout.
Every write path routes through sanitize_for_db (store.py enforces this).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

_ALLOWED_CC = frozenset("\t\n\r")
_REPO_ROOT = Path(__file__).resolve().parents[2]
_ENV_FILES: tuple[Path, ...] = (
    _REPO_ROOT / ".env",
    _REPO_ROOT / ".env.test",
)
_MIN_SECRET_LEN = 8

_TOKEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}"),
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),   # Telegram bot token
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(
        r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"
        r"\.[A-Za-z0-9_-]{10,}\b"
    ),
)
_PHONE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?<![\w+])\+\d[\d\s()-]{7,17}\d(?!\d)"),
    re.compile(r"(?<!\d)998\d{9}(?!\d)"),
)


@dataclass(frozen=True, slots=True)
class InvisibleHit:
    offset: int
    codepoint: str


def _is_invisible(ch: str) -> bool:
    if ch in _ALLOWED_CC:
        return False
    return unicodedata.category(ch) in ("Cf", "Co", "Cc")


def find_invisible(text: str) -> tuple[InvisibleHit, ...]:
    return tuple(
        InvisibleHit(offset=i, codepoint=f"U+{ord(ch):04X}")
        for i, ch in enumerate(text)
        if _is_invisible(ch)
    )


def strip_invisible(text: str) -> str:
    return "".join(ch for ch in text if not _is_invisible(ch))


def _env_values() -> frozenset[str]:
    values: set[str] = set()
    for path in _ENV_FILES:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            value = line.split("=", 1)[1].strip().strip("'\"")
            if len(value) >= _MIN_SECRET_LEN:
                values.add(value)
    return frozenset(values)


def redact_secrets(text: str) -> str:
    for value in sorted(_env_values(), key=len, reverse=True):
        text = text.replace(value, "[REDACTED]")
    for pattern in _TOKEN_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def redact_phones(text: str) -> str:
    for pattern in _PHONE_PATTERNS:
        text = pattern.sub("[PHONE]", text)
    return text


def sanitize_for_db(text: str) -> str:
    return redact_phones(redact_secrets(strip_invisible(text)))
```

- [ ] **Step 4:** `pytest tests/tooling/selfheal/test_sanitize.py -v` → all PASS. (If the
  `+998 90 123 45 67` case fails on the trailing-boundary lookarounds, fix the PATTERN, not the
  test — the test rows are the contract.)
- [ ] **Step 5:** ruff+mypy → clean. Commit `feat(selfheal f1 T2): sanitize/redact module`.

**DoD:** table rows above all green; date/sha strings survive untouched.
**Risk:** over-eager env-value matching (e.g. a value that is a common word) — mitigated by the
8-char floor; rollback = revert.

---

### Task 3: `SelfhealStore` — the DB-write choke point

**Files:** Create `tooling/selfheal/store.py`, `tests/tooling/selfheal/test_store.py`.

**Interfaces produced (consumed by T4–T7):**

```python
@dataclass(frozen=True, slots=True)
class ArtifactSeed:
    path: str
    world: World
    kind: Kind
    category: str | None = None
    subject: str | None = None
    rot_speed: RotSpeed | None = None
    verified_version: str | None = None
    verified_at: datetime | None = None
    has_guard: bool = False
    has_battery: bool = False
    importance: str = "normal"
    meta: dict[str, object] = field(default_factory=dict)

@dataclass(frozen=True, slots=True)
class RepairSeed:
    seed_key: str                      # idempotency key -> meta['seed_key']
    found_by: FoundBy
    repair_class: str
    red_evidence: str
    status: RepairStatus
    provenance: Provenance = Provenance.OWN_SESSION
    artifact_path: str | None = None   # resolved to artifact_id at insert
    meta: dict[str, object] = field(default_factory=dict)

class SelfhealStore:                    # __slots__ = ("_pool",)
    def __init__(self, pool: asyncpg.Pool) -> None: ...
    async def upsert_artifact(self, seed: ArtifactSeed) -> int
    async def insert_repair_seed(self, seed: RepairSeed) -> int | None
    async def insert_metric(self, *, scope: str, name: str,
                            value: float | None, recorded_at: datetime,
                            meta: dict[str, object]) -> None
    async def delete_metrics_by_source(self, source: str) -> int
    async def set_state(self, key: str, value: str, *, reason: str,
                        changed_by: str) -> None
    async def get_state(self, key: str) -> str | None
```

Behaviour contract: every `str` argument (and every str inside `meta`, one level deep) passes
`sanitize_for_db` before the SQL; `upsert_artifact` = `INSERT … ON CONFLICT (path) WHERE
invalid_at IS NULL DO UPDATE SET` (updates the passport fields, PRESERVES `invocations`/
`last_used_at`); `insert_repair_seed` = `ON CONFLICT ((meta->>'seed_key')) WHERE meta ?
'seed_key' DO NOTHING` implemented as insert + `UniqueViolationError` catch → returns None on
duplicate (asyncpg cannot name a partial expression index in `ON CONFLICT` reliably — catch is
the simple correct form, postgres-patterns #13); `artifact_path` resolves via
`SELECT id FROM artifacts WHERE path=$1 AND invalid_at IS NULL` (missing → `artifact_id NULL` +
`meta['unresolved_path']`); `set_state` = plain UPSERT `ON CONFLICT (key) DO UPDATE`. The repo
RAISES `asyncpg` errors except the seed-duplicate catch (capture.repo pattern — callers own
degrade policy).

- [ ] **Step 1: failing tests** (`tests/tooling/selfheal/test_store.py`; uses `selfheal_pool` +
  `run_selfheal_migrations` in a small `store` fixture) — cases, each a real test function with
  full asserts:
  1. `test_upsert_artifact_inserts_then_updates` — same path twice with changed
     `verified_version` → one live row, new version, same id.
  2. `test_upsert_preserves_usage_counters` — manual
     `UPDATE artifacts SET invocations=5` between two upserts → still 5.
  3. `test_insert_repair_seed_is_idempotent` — same `seed_key` twice → second returns None,
     `count(*)` == 1.
  4. `test_repair_seed_resolves_artifact_path` — seed an artifact, insert repair with its path
     → `artifact_id` set.
  5. `test_text_passes_choke_point` — `red_evidence="x​call +998901234567"` → stored row
     has no `​`, contains `[PHONE]`.
  6. `test_state_roundtrip_and_upsert` — set/get + overwrite updates value+reason.
- [ ] **Step 2:** run → FAIL (ImportError). **Step 3:** implement per the contract above.
- [ ] **Step 4:** `pytest tests/tooling/selfheal/test_store.py -v` → PASS. **Step 5:** ruff +
  mypy clean; commit `feat(selfheal f1 T3): SelfhealStore write choke point`.

**DoD:** the six tests green; grep shows no other module executes `INSERT` against selfheal
tables (choke-point holds). **Risk:** partial-unique upsert races — single-writer scripts at ф1,
races impossible; revert to roll back.

---

### Task 4: Estate seed (auto-enumerated registry + `state.doors`)

**Files:** Create `tooling/selfheal/seed_estate.py`, `tests/tooling/selfheal/test_seed_estate.py`.

**Interfaces produced:** `enumerate_estate(repo_root: Path, home: Path) -> tuple[ArtifactSeed,
...]` (pure, testable with tmp trees); `async seed_estate(pool, *, repo_root, home) -> int`
(rows upserted; also seeds `state.doors`); CLI `uv run python -m tooling.selfheal.seed_estate`.

Enumeration groups (paths repo-relative for repo files, absolute for `~/.claude` files):

| Group | Glob (relative to root) | world | kind | category |
|---|---|---|---|---|
| dev rules | `.claude/rules/*.md` | dev | rule | — |
| dev commands | `.claude/commands/*.md` | dev | command | — |
| dev hooks | `.claude/hooks/**/*.sh` | dev | hook | — |
| project skills | `.claude/skills/*/SKILL.md` (row path = skill DIR) | dev | skill | `process` for `dev-*`/`dry`/`harden-skill`, else `utility` |
| dev brain | `CLAUDE.md` | dev | brain | — |
| global skills | `<home>/skills/*/SKILL.md` (dirs WITH SKILL.md — auto-excludes the 13 `*-workspace` debris dirs + the broken symlink; row path = dir) | dev | skill | `knowledge` (overrides: `pre-mortem`, `tighten-types`, `try-except` → `utility`) |
| prod brains | `ai/**/CLAUDE.md` (probed: 4 surfaces + `ai/mcp/document-reader`) | prod | brain | — |
| prod rules | `ai/common/rules/*.md` + `ai/surfaces/*/.claude/rules/*.md` | prod | rule | — |
| user-behavior skills | `ai/surfaces/qa-assistant/*/skills/*/SKILL.md` (path = dir) | prod | skill | `user_behavior` |

Overrides map (hand-transcribed from `others/audit/2026-07-18-estate.md` §1/§5 — the Execute
session re-opens that file from the MAIN checkout to verify; the literal dict ships in code):
`_ROT: dict[str, RotSpeed]` — fast: `telegram-features`, `telegram-webapp`, `webapp-styles`,
`vanilla-js-modern`, `js-performance`, `mobile-form-ux`, `docker-patterns`, `postgres-patterns`;
medium: `ios-telegram-style`, `async-python-patterns`, `python-idioms`,
`python-design-patterns`, `structured-logging`, `redis-patterns`, `fastapi-patterns`,
`docker-networking-images`, `python-testing-strategies`, `webapp-testing`, `test-quality`,
`error-handling-patterns`, `python-performance`, `webapp-architecture`; slow the rest.
`postgres-patterns` additionally gets `verified_version="PG 18.4 / asyncpg 0.31"`,
`verified_at=2026-07-18T00:00:00Z` (the audit's only passport). `_BATTERY: frozenset[str]` —
hooks with a recorded battery (audit §5 YES rows): `require-harden-marker.sh`,
`require-selfcheck-stamp.sh`, `require-agent-model-tag.sh`,
`block-commit-on-reviewer-worktrees.sh`, `commit-ledger-gate.sh` → `has_battery=True`.
After artifact upserts: `set_state("doors", "closed", reason="construction — machine not yet
built (D27.2: reopen = owner after trial)", changed_by="f1-seed")`.

- [ ] **Step 1: failing tests** — build a tmp fixture tree in the test (`tmp_path` with
  `.claude/rules/a.md`, `.claude/skills/dev-plan/SKILL.md`, `.claude/skills/webapp-audit/
  SKILL.md`, `CLAUDE.md`, `ai/surfaces/x/CLAUDE.md`, `ai/surfaces/x/.claude/rules/r.md`,
  `ai/surfaces/qa-assistant/call/skills/s1/SKILL.md`, and a fake home with
  `skills/good/SKILL.md` + `skills/bad-workspace/` empty dir):
  1. `test_enumerates_all_groups` — asserts the exact expected `(path, world, kind, category)`
     tuples come back, debris dir absent.
  2. `test_rot_overrides_applied` — a fake-home `skills/telegram-features/SKILL.md` row gets
     `rot_speed=RotSpeed.FAST`.
  3. `test_seed_estate_idempotent_and_seeds_doors` (DB test) — run twice against
     `selfheal_pool` on the tmp tree: live-row count identical, `get_state("doors")=="closed"`.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement (pure enumerator + thin async CLI wrapper:
  `asyncio.run`, env `SELFHEAL_DATABASE_URL` default `postgresql:///selfheal`,
  `setup_logging()`, events `estate_seed_started`/`estate_seed_completed` with `rows=` count).
- [ ] **Step 4:** PASS. **Step 5:** ruff+mypy; commit
  `feat(selfheal f1 T4): estate registry seed`.

**DoD:** tmp-tree enumeration exact; DB idempotency proven; doors closed with construction
reason. **Risk:** glob drift vs real tree — covered live in Task 7's count check.

---

### Task 5: Repairs seed — K-remainder + retro П2–П15

**Files:** Create `tooling/selfheal/seed_repairs.py`, `tests/tooling/selfheal/test_seed_repairs.py`.

**Interfaces produced:** module-level `SEED_REPAIRS: tuple[RepairSeed, ...]` (the literal data)
+ `async seed_repairs(pool) -> int` + CLI `-m tooling.selfheal.seed_repairs`.

The FULL data (transcribe verbatim into `SEED_REPAIRS`; every `red_evidence` is self-contained
because both source files die later — `retro-reports/` at ф4, the audit is gitignored):

K-remainder rows (`found_by=CHECKER`, `provenance=OWN_SESSION`, source
`others/audit/rule-guards-report.md` 2026-07-20):

| seed_key | artifact_path | repair_class | status | red_evidence (condensed into the literal) |
|---|---|---|---|---|
| k-handlers-fsm-strategy | `.claude/rules/handlers.md` | rule_text_stale | open | §8 says `FSMStrategy.USER_IN_TOPIC`; reality `CHAT_TOPIC` (`main.py:146`, asserted by `tests/apps/call_bot/test_main.py:136`). One-word text fix; rules door (ф2). |
| k-security-csv-ghost | `.claude/rules/security.md` | rule_describes_absent_code | open | CRITICAL 1 CSV sanitization describes code that does not exist (`grep -rln "import csv\|to_csv\|\.csv" apps libs` → 0 hits). Delete or mark future-feature. |
| k-error-handling-universal-retry | `.claude/rules/error-handling.md` | rule_demotion_proposal | proposal | §4 «EVERY call MUST have retry» has no deterministic "external" signal; reword to guidance + keep `_EXTERNAL_RETRY_REGISTRY` ratchet (guards report §Demoted). |
| k-process-subagents-demote | `.claude/rules/process.md` | rule_demotion_proposal | proposal | «subagents FORBIDDEN for stage work» judgment-shaped, unenforceable by hook; demote to guidance. |
| k-logging-flow-enumeration | `.claude/rules/logging.md` | naked_promise | open | §13 per-project flow-enumeration tests exist only for lab; call_bot/potential/doctor/ad_telegram owe theirs (a flow emitting NO events is invisible to the pairing guard). |
| k-database-applied-migration | `.claude/rules/database.md` | naked_promise | open | never-edit-applied-migration unguarded (needs applied-set from a live DB). |
| k-devsetup-botapi-dir-match | `.claude/rules/dev-setup.md` | naked_promise | open | TG_BOT_API_DIR == LAB__BOT_API_WORK_DIR match invisible to repo guards (values in gitignored .env.test). |
| k-main-boot-order | `.claude/rules/main.md` | naked_promise | proposal | boot-order prose guard would pin implementation order — brittle; propose demote-or-design. |
| k-middleware-redis-ttl | `.claude/rules/middleware.md` | naked_promise | open | RedisStorage 7-day TTL unasserted vs prod provider; feasible via Dishka container boot introspection — own session. |
| k-handlers-potential-except-star | `.claude/rules/handlers-potential.md` | naked_promise | open | except*-unwrap path unguarded. |
| k-unpaired-log-events | — (meta.target `tests/test_rule_guards_drift.py`) | grandfathered_debt | open | 25 unpaired `*_started`/`*_completed` names grandfathered in the shrink-only allowlist — each needs its pair or a rename. |
| k-uz-test-missing-templates | — (meta.target 5 modules) | grandfathered_debt | open | trainee `archive.py`, lab `dialog/templates.py`, potential `doctor_1st_templates.py`, `track_d.py`, report `caption.py` lack UZ-branch tests. |
| k-board-service-message-import | — (meta.target `apps/doctor/services/board_service.py`) | grandfathered_debt | open | imports aiogram `Message` in a service (handlers.md CRITICAL 3), grandfathered. |
| k-lab-intake-container-get | — (meta.target `apps/lab/services/lab_intake_service.py`) | grandfathered_debt | open | fresh `container.get(BaseStorage)` added 75 min AFTER the DI guard shipped (f8c t7 `4a241b22` vs guard `e8b72e44`) — allowlisted; needs un-allowlisting fix. |

П rows (source `docs/development/retro-reports/2026-07-18.md`; П2–П12 `found_by=CHECKER`,
П13–П15 `found_by=OWNER`; all `provenance=OWN_SESSION`; unparked by owner 2026-07-21,
`d2d96b7d`). Each `red_evidence` = the proposal's §N title + its 1–2-sentence root cause + its
before/after direction, transcribed from the report (the Execute session copies the exact
wording from the §§ noted here — full text is in the report at
`docs/development/retro-reports/2026-07-18.md`, alive until ф4):

| seed_key | artifact_path | repair_class | status | source § |
|---|---|---|---|---|
| retro18-p2-settled-not-verified | `.claude/skills/dev-plan` | process_skill_edit | open | §2 (also edits dev-system-spec + dev-hand-off — `meta.also`) |
| retro18-p3-mypy-tests-ratchet | `.claude/rules/testing.md` | guard_addition | open | §3 (shrink-only mypy-on-tests ratchet + dev-execute claim scoping) |
| retro18-p4-provider-dep-blast | `.claude/skills/dev-plan` | process_skill_edit | open | §4 (BLAST-GREP container fan-out clause + DI §6 clarification) |
| retro18-p5-plan-self-consistency | `.claude/skills/dev-plan` | process_skill_edit | open | §5 (self-consistency bullet cluster + dev-design sibling) |
| retro18-p6-dry-gates-per-task | `.claude/skills/dry` | gate_timing | open | §6 (stale card → RED; per-task dry run after symbol-adding tasks) |
| retro18-p7-selfverify-false-match | `.claude/hooks/require-selfverify.sh` | hook_false_fire | open | §7 (heredoc/string-literal false-match + R4 line scope; hooks door = diff for owner) |
| retro18-p8-aux-session-signal | `.claude/hooks/session-start.sh` | hook_addition | open | §8 (aux session gets EnterWorktree signal when a cycle owns the checkout) |
| retro18-p9-brain-cyrillic-guard | `.claude/skills/dev-ai-brain` | guard_addition | open | §9 (brain-diff Cyrillic grep + independent-oracle rule for guard tests) |
| retro18-p10-complexity-gate | `.claude/skills/dry` | gate_gap | open | §10 (count actual C901/PLR09xx violations, not noqa literals) |
| retro18-p11-e2e-timeout-lock | `.claude/rules/testing.md` | naked_promise | open | §11 (drift-lock for `pytest.mark.timeout(30)` on scenario modules; 8 live violations) |
| retro18-p12-wiring-test-clause | `.claude/skills/dev-plan` | process_skill_edit | open | §12 (continuity/concurrency predicate owes one real-substrate wiring test) |
| retro18-p13-brain-skill-trigger | `.claude/skills/dev-ai-brain` | covered_by_construction | waiting | §13; `meta.covered_by="selfheal-ф2 harden reform (dev-ai-brain dissolves into harden; mechanical path trigger)"` |
| retro18-p14-right-size-testing | `.claude/skills/dev-execute` | covered_by_construction | waiting | §14; `meta.covered_by="selfheal D24 goal-function hypothesis (targeted test groups; trend-verified)"` |
| retro18-p15-first-pass-clean | `.claude/skills/dev-plan` | covered_by_construction | waiting | §15; `meta.covered_by="selfheal D24 goal-function hypothesis (plan-level typed signatures; trend-verified)"` |

- [ ] **Step 1: failing tests:** 1) `test_seed_data_shape` (pure): exactly **28 rows**
  (14 K + 14 П) with the status split open=22 / proposal=3 / waiting=3; all seed_keys unique;
  П13–П15 have `status==WAITING`, `found_by==OWNER`, and non-empty `meta["covered_by"]`;
  every `red_evidence` ≥ 60 chars (self-containment floor).
  2) `test_seed_repairs_idempotent` (DB): estate seed first, then repairs seed twice →
  `count(*) FROM repairs` == 28 both times; rows with `artifact_path='.claude/rules/
  handlers.md'` have non-NULL `artifact_id`.
- [ ] **Step 2:** FAIL → **Step 3:** implement (data literal + CLI wrapper, events
  `repairs_seed_started`/`_completed`). **Step 4:** PASS. **Step 5:** ruff+mypy; commit
  `feat(selfheal f1 T5): first repair queue — K-remainder + retro П2–П15`.

**DoD:** 29 idempotent rows, statuses/links as specified. **Risk:** none beyond data typos —
the shape test pins counts and statuses.

---

### Task 6: Metrics backfill miner

**Files:** Create `tooling/selfheal/miner.py`, `tooling/selfheal/backfill_metrics.py`,
`tests/tooling/selfheal/test_miner.py`.

**Interfaces produced:** `SessionStats(session_id, stage, output_tokens, fresh_input_tokens,
started_at, ended_at, skill_runs: tuple[tuple[str, int], ...])` frozen slots dataclass;
`mine_session(path: Path) -> SessionStats | None` (None when the file yields zero output
tokens); `async backfill(pool, project_dirs: Sequence[Path]) -> int` (metric rows inserted;
deletes prior `meta->>'source'='backfill'` rows first); CLI `-m tooling.selfheal.
backfill_metrics` defaulting to `~/.claude/projects/-root-clinic-bot` +
`~/.claude/projects/-root-clinic-bot--claude-worktrees-*` (ai-surfaces dirs EXCLUDED — bot
runtime, not dev work; ledger #2).

Mining logic = `others/retro_speed_mine.py:20-76` (--stats mode) adapted: stage attribution via
`STAGE_SKILLS` (dev-design/plan/execute/post-work → stage, else "other"); tokens summed over
assistant records (`output_tokens`, `input_tokens + cache_creation_input_tokens`);
`started_at`/`ended_at` from first/last top-level `"timestamp"` (ledger #2); per-line
`json.JSONDecodeError` → skip line, `OSError` → skip file. Inserted rows per session, all with
`recorded_at=ended_at`, `scope="session"`, `meta={"stage": …, "session_id": …, "source":
"backfill", "project_dir": …}`: `stage_output_tokens`, `stage_fresh_input_tokens`,
`stage_wall_seconds` (ended−started), plus one `skill_run` row per (skill, count) with
`meta["skill"]`.

- [ ] **Step 1: failing tests** on a synthetic JSONL written by the test (3 records: header
  line without type; one assistant record with usage {output:100, input:50, cache_creation:200}
  + a Skill tool_use `{"skill": "dev-plan"}` + timestamp T1; one assistant record usage
  {output:20, input:0, cache_creation:0} timestamp T2): 1) `test_mine_session_stats` — stage
  "Plan", output 120, fresh input 250, wall seconds == T2−T1, skill_runs (("dev-plan",1),).
  2) `test_mine_session_none_when_no_output` — file with only the header → None.
  3) `test_backfill_idempotent` (DB) — run twice over a dir with the synthetic file → same
  row count; `meta->>'source'='backfill'` on all.
- [ ] **Step 2:** FAIL → **Step 3:** implement. **Step 4:** PASS. **Step 5:** ruff+mypy;
  commit `feat(selfheal f1 T6): session-record metrics miner + backfill`.

**DoD:** synthetic-file numbers exact; rerun-safe. **Risk:** JSONL schema drift in future CLI
versions — backfill is one-shot at ф1; ф4's miner owns the living version.

---

### Task 7: Live provisioning — create the real DB, seed it, backfill it (EARLY)

**Files:** none new (runs T1–T6 artifacts). This is the hand-off's «backfill EARLY» step —
records older than ~30 days are deleted at CLI startup (ledger #1; oldest live record
2026-06-27).

- [ ] **Step 1:** `createdb selfheal` (if `permission denied`: `sudo -u postgres createdb -O
  root selfheal`). Verify: `psql -d selfheal -tAc 'select 1'` → `1`.
- [ ] **Step 2:** `uv run python - <<'EOF'` … one-off: `asyncpg.create_pool(dsn=
  "postgresql:///selfheal")` → `run_selfheal_migrations` → expect log
  `selfheal_migrate_completed 001_init.sql`, print applied=1.
- [ ] **Step 3:** `uv run python -m tooling.selfheal.seed_estate` → prints/logs row count.
  Sanity floor (from the audit's counts: 16 dev rules + 10 commands + 16 hooks + 13 project
  skills + 27 global skills + 1 CLAUDE.md + 5 prod brains + prod rules (7 common + surface
  rules) + ~32 user-behavior): expect `SELECT count(*) FROM artifacts` ≥ 120; record the exact
  number in the ledger.
- [ ] **Step 4:** `uv run python -m tooling.selfheal.seed_repairs` → 28 rows;
  `psql -d selfheal -tAc "select status, count(*) from repairs group by 1 order by 1"` →
  `open|22`, `proposal|3`, `waiting|3` (14 K rows: 11 open + 3 proposal; 14 П rows: 11 open
  П2–П12 + 3 waiting П13–П15 — matches Task 5's shape test).
- [ ] **Step 5:** `uv run python -m tooling.selfheal.backfill_metrics` → logs
  `metrics_backfill_completed sessions=N rows=M`; expect N ≥ 700 (866 files exist; some yield
  no output). Verify baseline:
  `psql -d selfheal -tAc "select name, count(*) from metrics group by 1"` — 3 stage_* names +
  skill_run present. Record N/M in the ledger.
- [ ] **Step 6:** `psql -d selfheal -tAc "select value from state where key='doors'"` →
  `closed`. Commit nothing (no repo change) — ledger records the evidence.

**DoD:** live DB exists, ≥120 artifacts, exactly 28 repairs (22/3/3), metrics baseline ≥700
sessions, doors=closed. **Risk:** native-PG permissions — fallback command given; rollback:
`dropdb selfheal` (safe — derived data, reseedable).

---

### Task 8: `[P]` gitignore lines + compact-snapshots guard

**Files:** Modify `.gitignore`; create `tests/test_selfheal_guards.py` (first test).

- [ ] **Step 1: failing test:**

```python
"""selfheal ф1 drift-locks (design §3-J): gitignore guard, invisible-Unicode
scanner, settings/hooks owner-sha lock."""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests.boundary_helpers import _REPO_ROOT


def test_compact_snapshots_dir_is_gitignored_and_untracked() -> None:
    gitignore = (_REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "docs/compact-snapshots/" in gitignore.splitlines()
    assert "tooling/selfheal/backups/" in gitignore.splitlines()
    tracked = subprocess.run(
        ["git", "ls-files", "docs/compact-snapshots"],
        cwd=_REPO_ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert tracked == "", f"tracked snapshot files: {tracked}"
```

  (If `_REPO_ROOT` is private-only, import the public accessor the helpers expose — check
  `tests/boundary_helpers.py` header at Execute; adjust import, not the assertion.)
- [ ] **Step 2:** run `pytest tests/test_selfheal_guards.py -v` → FAIL (lines absent — RED
  proven at Plan time by grep probe).
- [ ] **Step 3:** append to `.gitignore` (with the comment):

```
# selfheal (design D28/D19): session snapshots carry secrets/PII — never
# tracked; DB dumps are LAB-local restore points.
docs/compact-snapshots/
tooling/selfheal/backups/
```

- [ ] **Step 4:** PASS. **Step 5:** commit
  `feat(selfheal f1 T8): gitignore guard for compact-snapshots + backups`.

**DoD:** test green; `git check-ignore docs/compact-snapshots/x.jsonl` exits 0.

---

### Task 9: `[P]` invisible-Unicode scanner drift-lock

**Files:** Modify `tests/test_selfheal_guards.py` (second test).

- [ ] **Step 1: the test** (born GREEN — estate probed clean 2026-07-21; non-vacuity via
  synthetic file, the retry-registry guard precedent):

```python
def test_estate_has_no_invisible_unicode(tmp_path: Path) -> None:
    from tooling.selfheal.sanitize import find_invisible
    from tests.boundary_helpers import iter_repo_files

    # Non-vacuity: the detector fires on a poisoned synthetic file.
    poisoned = tmp_path / "x.md"
    poisoned.write_text("hello​world", encoding="utf-8")
    assert find_invisible(poisoned.read_text(encoding="utf-8"))

    offenders: list[str] = []
    for area in (".claude", "ai"):
        for path in iter_repo_files(under=area):
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue  # binary or unreadable — not an instruction file
            hits = find_invisible(text)
            if hits:
                offenders.append(
                    f"{path}: {sorted({h.codepoint for h in hits})}"
                )
    assert offenders == [], (
        "invisible/trick Unicode inside the instruction estate (D29-C2) — "
        "strip it or, for a PROVEN-legit emoji ZWJ sequence, extend the "
        f"sanitize allowlist with owner sign-off: {offenders}"
    )
```

- [ ] **Step 2:** run → PASS (green birth is expected; the tmp-file assert is the RED-power
  proof). **Step 3–4:** n/a. **Step 5:** commit
  `feat(selfheal f1 T9): invisible-Unicode estate scanner`.

**DoD:** green on live tree; deleting the `find_invisible` call makes the synthetic assert
fail (manually spot-check once). **Risk:** a future legit ZWJ emoji in a skill → documented
allowlist path in the failure message.

---

### Task 10: `[P]` settings/hooks owner-approved sha manifest + lock

**Files:** Create `.claude/approved-config.sha256` (NOT under a gated subpath — `.claude/` root
is outside `require-harden-marker.sh:18`'s pattern, verified: pattern gates only
`skills|commands|rules|hooks` subdirs, `CLAUDE.md`, `settings*.json`); modify
`tests/test_selfheal_guards.py` (third test).

Manifest = one hex line: sha256 over the concatenation of (repo-relative-path + NUL + content)
for the sorted tracked set: `.claude/settings.json`, `.claude/settings.local.json`,
`.claude/hooks/**/*.sh`.

- [ ] **Step 1: the test** (Python recomputation — INDEPENDENT of the bash lib Task 12 adds;
  two implementations, one contract):

```python
def _config_sha() -> str:
    import hashlib

    from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

    parts: list[bytes] = []
    files = [
        _REPO_ROOT / ".claude/settings.json",
        _REPO_ROOT / ".claude/settings.local.json",
        *iter_repo_files(suffix=".sh", under=".claude/hooks"),
    ]
    for path in sorted(set(files)):
        rel = path.relative_to(_REPO_ROOT).as_posix()
        parts.append(rel.encode() + b"\x00" + path.read_bytes())
    return hashlib.sha256(b"".join(parts)).hexdigest()


def test_settings_and_hooks_match_owner_approved_sha() -> None:
    from tests.boundary_helpers import _REPO_ROOT

    manifest = (
        _REPO_ROOT / ".claude/approved-config.sha256"
    ).read_text(encoding="utf-8").strip()
    assert manifest == _config_sha(), (
        "settings.json / settings.local.json / hooks changed without the "
        "owner's approval stamp (D29-C1). If the owner just approved a "
        "change: regenerate — bash .claude/hooks/lib-config-sha.sh > "
        ".claude/approved-config.sha256 (Task 12 ships the lib; until "
        "then use the Python helper in this file)."
    )
```

- [ ] **Step 2:** run → FAIL (manifest file absent — trivially red). **Step 3:** generate the
  manifest with a one-off `uv run python -c` invoking the same logic; write
  `.claude/approved-config.sha256`. **Step 4:** PASS. Negative probe (non-vacuity, recorded in
  ledger): append a space to a COPY of the hook set in tmp and recompute → different sha.
- [ ] **Step 5:** commit `feat(selfheal f1 T10): owner-approved config sha lock`.

**DoD:** lock green; manifest regeneration procedure named in the failure message. NOTE: Task
14's install CHANGES hooks+settings → regenerating the manifest is an explicit install step.

---

### Task 11: Hook batch staging A — compaction pair

**Files:** Create `docs/development/selfheal-f1-batch/{pre_compact_snapshot.sh,`
`session_start_compact_restore.sh,battery-compaction.sh}`.

Source drafts: `others/hooks-proposal/*.sh` in the MAIN checkout (`/root/clinic-bot/others/
hooks-proposal/` — this worktree has no `others/` copy of them; read them there). Rewrites
required by D28 (the drafts' `others/compaction-snapshots` + keep-10 are STALE — adversarial
review M9):
1. `dir="$CLAUDE_PROJECT_DIR/docs/compact-snapshots"` (fallback
   `dir="$(pwd)/docs/compact-snapshots"` when the var is unset) — BOTH scripts.
2. PER-SESSION retention (global keep-10 evicts parallel sessions' snapshots — D28): keep the
   3 newest of THIS session only:
   `ls -1t "$dir/${session}-"*.jsonl 2>/dev/null | tail -n +4 | xargs -r rm --`.
3. Keep: snapshot name `${session}-${ts}-${trigger}.jsonl`, pointer file
   `latest-${session}.path`, restore hook's `source == "compact"` guard, pointer-only
   additionalContext JSON (verbatim from the draft, path updated).

`battery-compaction.sh` — self-contained runner (tmp sandbox, fake stdin per the ledger's
PreCompact/SessionStart input shapes), scenarios each printing PASS/FAIL and exiting 1 on any
FAIL:
1. PreCompact with a real tmp transcript → snapshot file exists, pointer file points at it.
2. PreCompact with missing transcript → exit 0, no files.
3. Retention: pre-create 4 older snapshots for session A + 1 for session B → A keeps newest 3,
   B's untouched.
4. Restore with `source:"compact"` + valid pointer → stdout JSON contains
   `"hookEventName": "SessionStart"` and the snapshot path.
5. Restore with `source:"startup"` → exit 0, empty stdout.

- [ ] **Step 1:** write both scripts + battery. **Step 2:** `bash docs/development/plans/
  selfheal-f1-batch/battery-compaction.sh` → 5/5 PASS (scripts are stdin→fs/stdout — fully
  testable pre-install). **Step 3:** commit
  `feat(selfheal f1 T11): compaction hook pair staged + battery green`.

**DoD:** battery 5/5; scripts contain zero hardcoded `/root/clinic-bot` and zero
`others/compaction-snapshots`.

---

### Task 12: Hook batch staging B — numbers line, watchman, exemption removal, hand-off gate

**Files:** Create in `docs/development/selfheal-f1-batch/`:
`session-start.sh.new` (full replacement for `.claude/hooks/session-start.sh`),
`config-change-watchman.sh`, `lib-config-sha.sh`, `require-harden-marker.sh.diff`,
`dev-ledger-gate.sh.diff`, `settings.json.diff`, `dev-hand-off-skill.diff`, `install.sh`,
`battery-b.sh`, `README.md` (the owner's one-page click brief).

Content contracts (full text authored at Execute; every behavioural requirement is fixed HERE):
1. **`session-start.sh.new`** — current 4-line script (`date` echo) + selfheal numbers line,
   degrade-silent:

```bash
#!/bin/bash
DATE=$(date +%Y-%m-%d)
echo "Today: $DATE"
# selfheal numbers line (D27.3): NUMBERS AND ENUM VALUES ONLY — never DB
# free-text (reason/evidence are injection channels). Silent when DB absent.
if command -v psql >/dev/null 2>&1; then
  LINE=$(psql -d selfheal -tA -F' ' 2>/dev/null -c "SELECT
    (SELECT value FROM state WHERE key='doors'),
    (SELECT count(*) FROM repairs WHERE status='open'),
    (SELECT count(*) FROM repairs WHERE status='fixed')")
  if [ -n "$LINE" ]; then
    set -- $LINE
    echo "selfheal: doors=${1:-?} open=${2:-0} unreviewed-fixed=${3:-0}"
  fi
fi
exit 0
```

2. **`lib-config-sha.sh`** — bash twin of Task 10's `_config_sha()` (same file set, same
   `path\0content` concat, `sha256sum`); used by the watchman AND by the owner to regenerate
   the manifest. The pytest lock stays the independent oracle.
3. **`config-change-watchman.sh`** — stdin JSON; recompute via `lib-config-sha.sh`; compare to
   `.claude/approved-config.sha256`; mismatch → message naming D29-C1 + the regenerate command
   → `exit 2` (BLOCKS the change taking effect — ledger #1); match or missing manifest →
   exit 0.
4. **`require-harden-marker.sh.diff`** — delete line 19 (`… '(^|/)\.claude/worktrees/' && exit
   0`) + rewrite the header's exception comment (worktree exemption REMOVED, D29-C1; clarify
   log #9).
5. **`dev-ledger-gate.sh.diff`** — after the NOT-DONE block (`dev-ledger-gate.sh:31-43`), a
   same-shaped block: every staged added/modified `docs/development/handoff/*.md` must contain
   `^## Self-review` AND ≥1 non-blank line between that heading and the next `^## ` (awk
   section extract); else echo the D3 explanation + exit 2.
6. **`settings.json.diff`** — adds: `PreCompact` (matchers `auto` + `manual` →
   `pre_compact_snapshot.sh`), `SessionStart` matcher `compact` → restore hook (ADDITIVE — the
   existing untagged SessionStart entry block stays), `ConfigChange` (matchers
   `project_settings` + `local_settings` → watchman). All commands
   `"$CLAUDE_PROJECT_DIR"/.claude/hooks/<name>.sh`, `timeout: 5` — house format per
   `settings.json:5-127`.
7. **`dev-hand-off-skill.diff`** — one paragraph for `.claude/skills/dev-hand-off/SKILL.md`:
   the hand-off gains a mandatory `## Self-review` section (D3 ruler §9 pass: what did I miss ·
   what did I do twice · what could be simpler · where did time leak; ≥1 finding or `clean
   pass — <what was checked>`); gate-enforced by dev-ledger-gate.
8. **`install.sh`** — the owner's ONE click, idempotent, run from repo root: verify marker
   authorization reminder → copy hooks (compaction pair, watchman, lib) into `.claude/hooks/`
   + `chmod +x` → apply the two hook diffs → replace session-start.sh → apply settings diff
   (via `git apply` on the staged diffs) → apply `dev-hand-off-skill.diff` → write the D13
   rules/CLAUDE.md texts (Task 13 files) → regenerate
   `.claude/approved-config.sha256` via `lib-config-sha.sh` → run `battery-compaction.sh` +
   `battery-b.sh` → `pytest tests/test_selfheal_guards.py -q` → print a
   go/no-go summary. It STOPS on first failure (`set -euo pipefail`).
9. **`battery-b.sh`** scenarios (fake stdin, tmp git sandboxes):
   1. session-start with no selfheal DB env → prints only the date line, exit 0.
   2. session-start against the LIVE selfheal DB (Task 7 exists) → line matches
      `selfheal: doors=closed open=22 unreviewed-fixed=0`.
   3. watchman: sandbox manifest == computed → exit 0; content tweaked → exit 2 + message
      contains `approved-config`.
   3b. cross-implementation pin (REAL repo, read-only): `bash lib-config-sha.sh` output ==
      the committed `.claude/approved-config.sha256` (Task 10's Python-generated manifest) —
      catches any bash-vs-Python concat/sort divergence BEFORE the owner click instead of as
      a red pytest lock during Task 14. Byte contract: repo-relative POSIX path + NUL +
      file bytes, entries sorted with `LC_ALL=C` by path — both implementations.
   4. harden-marker post-diff: worktree-path edit (`…/.claude/worktrees/x/.claude/rules/y.md`)
      WITHOUT marker → exit 2 (the removed-exemption proof — this exact input exits 0 today);
      with marker → exit 0; `dry/` + `ai/surfaces/` exemptions still exit 0.
   5. ledger-gate post-diff: staged hand-off without `## Self-review` → exit 2; with heading
      but empty section → exit 2; with content → falls through to commit-ledger-gate.

- [ ] **Step 1:** author everything. **Step 2:** `bash …/battery-b.sh` — scenarios 1, 3, 4, 5
  run against the STAGED copies (batteries invoke the staged scripts/patched tmp copies, never
  the installed ones); scenario 2 marked `[post-install]`, skipped pre-click. Expect all
  runnable scenarios PASS. **Step 3:** commit
  `feat(selfheal f1 T12): hook batch staged (numbers line, watchman, gates) + batteries`.

**DoD:** batteries green on staged copies; `install.sh` dry-readable by the owner; nothing
under `.claude/` modified yet (`git status` proof in ledger). **Risk:** none until install —
staging is inert text.

---

### Task 13: Governed texts — `selfheal.md`, `agent-models.md`, CLAUDE.md block

**Files:** Create `docs/development/selfheal-f1-batch/{selfheal.rule.md,`
`agent-models.rule.md,claude-md-order-block.md}` (installed by Task 14 to
`.claude/rules/selfheal.md`, `.claude/rules/agent-models.md`, and as a CLAUDE.md insertion).

- [ ] **Step 1:** write `selfheal.rule.md` — the full §3-B content list, EXACTLY these
  sections (draft to polish at Execute against design D2/D18/D21/D24/D27):
  header + the order (3 lines) · the 10-principle ruler (D2 verbatim, condensed one line each) ·
  doors short map (skills OPEN · pure moves OPEN · dev rules+CLAUDE.md after the ф2 rules-gate ·
  prod brains per-surface probe bank, now propose-only · hooks/gates owner button ·
  settings.json owner button FOREVER) · circuit-breaker duty (query `state.doors` before ANY
  repair; ≥3 reverted/recurred in trailing 7 days OR a passed decoy → set doors=closed
  yourself; reopen = owner only) · in-the-moment tiers + budgets (D21: classify
  transient/avoidable/blocking FIRST; on-the-spot ≤5 min AND ≤3 files AND artifacts in hand;
  background helper in own worktree with machine-checkable done-condition; else journal;
  1 spot + 1 background per session; 2 attempts then demote; BOOKMARK-then-fix + re-anchor
  after; spot-fixed artifact = provisional until N clean uses) · goal function (D24, 3 lines:
  FASTER / NEVER WORSE — judges untouchable / MECHANISM metrics→improve→trend) · session-start
  line = numbers and ids only (D27.3) · closing line "this ruler is itself an artifact —
  improve it via the pipeline". Target ≈30 content lines.
- [ ] **Step 2:** write `agent-models.rule.md` — the CLAUDE.md «Agent model tiers» block
  VERBATIM (all 5 bullets incl. the `require-agent-model-tag.sh` visibility line) + one new
  bullet: «Repair-machine ladder (selfheal D26): attempt 1 = Sonnet fixer, hard repairs
  launched with `--advisor claude-opus-4-8` (consult BEFORE committing to an approach, never
  before-declaring-done); attempt 2 after a verifier rejection = Fable as MAIN, no advisor;
  then forced demotion to the DB queue. The verifier never gets an advisor.» Plus a header
  note: «CLAUDE.md carries a duplicate of the tiers until the ф5 rewrite drops it (design C).»
- [ ] **Step 3:** write `claude-md-order-block.md` — the 3-line D3 block, inserted after the
  «Development process» section:

```markdown
## Self-heal order — MANDATORY
Tripping over a broken instruction = an estate defect → repair it through an open door or
journal it to the selfheal DB — never walk past silently (doors + ruler:
`.claude/rules/selfheal.md`). After significant work: self-review with fresh eyes (ruler §9).
Never grade your own repair.
```

- [ ] **Step 4:** extend `install.sh` (Task 12) to copy/insert these three (rules → files;
  CLAUDE.md → insert block via a marker-anchored `python - <<EOF` splice, idempotent).
  Commit `feat(selfheal f1 T13): governed rule texts staged`.

**DoD:** three staged texts complete (no TBD), referenced by install.sh.

---

### Task 14: OWNER CLICK — install the batch ⚠️ human checkpoint

**Files (modified via install.sh only, after the go):** `.claude/hooks/*` (2 new + lib +
watchman + 2 patched + session-start replaced), `.claude/settings.json`,
`.claude/rules/{selfheal,agent-models}.md`, `CLAUDE.md`, `.claude/skills/dev-hand-off/SKILL.md`,
`.claude/approved-config.sha256`.

- [ ] **Step 1:** present to the owner (in-session, Russian): the batch README — what each of
  the 5 hook items + 3 texts does, one line each + the batteries' verdicts. WAIT for the
  explicit «ставь» (install). No go → the phase completes with the batch staged; hand-off
  records «batch prepared, click pending».
- [ ] **Step 2 (after go):** create the harden marker citing the authorization
  (`others/harden/marker.md`: target `.claude/hooks/* + rules + CLAUDE.md`, date, docs-fetch:
  `code.claude.com/docs/en/hooks` — verified 2026-07-21; authorization: owner click, this
  session) — `require-harden-marker.sh:24` requires the `docs-fetch:` line.
- [ ] **Step 3:** `bash docs/development/selfheal-f1-batch/install.sh` → expect: hooks
  installed, diffs applied, manifest regenerated, battery-compaction 5/5, battery-b ALL (incl.
  scenario 2 post-install), guards suite green.
- [ ] **Step 4:** `pytest tests/ -x -q` (FULL suite — settings/hook changes can only break
  guard tests; expect green) and `uv run ruff check . && uv run mypy apps libs tooling` clean.
- [ ] **Step 5:** commit
  `feat(selfheal f1 T14, owner-authorized): install ф1 hook batch + selfheal rules`.
  Remove the marker file.

**DoD:** a fresh `claude` session in this worktree prints the numbers line
(`selfheal: doors=closed open=22 unreviewed-fixed=0`); an unauthorized settings edit blocks
(watchman); a hand-off without `## Self-review` cannot commit. **Rollback:** one revert of the
T14 commit restores every governed file AND the old manifest coherently.
NOTE (self-inflicted gate): from this task on, EVERY hand-off commit — including THIS phase's
own Task 15 close — must carry a non-empty `## Self-review` section, or dev-ledger-gate blocks
it. Task 15's hand-off update adds the section (per the dev-hand-off skill paragraph installed
here).

---

### Task 15: Final verification + phase close prep

- [ ] **Step 1:** `pytest tests/` full → green (record counts); `/lint` → clean;
  `bash tooling/dry/check.sh` → no new RED (new tooling files are outside the cards' scoped
  paths — no card obligation; single-consumer infra, below the reuse ladder's 2nd-consumer
  bar).
- [ ] **Step 2:** knowledge-sync gate: N/A — no feature behaviour shipped for bot users; the
  machine's system spec is deliberately ф4 (design D27.5); no manager-skill/brain surface
  touched. Record exactly this sentence in the ledger.
- [ ] **Step 3:** update the hand-off via `dev-hand-off` (NEXT: Post-work; NOT-DONE lists:
  packages/memory/specs rows deferred to ф4/ф8 · named-PII redaction limit · watchman scope =
  project+local settings only · click pending if Task 14 blocked), update the backlog row,
  commit, `/clear`.

---

## Spec-coverage map

| Design requirement (ф1 slice) | Task(s) |
|---|---|
| §3-A DB, 6 tables per D25 | T1 |
| §3-A estate seed (audit-sourced) | T4, T7 |
| §3-A K-remainder seed rows | T5, T7 |
| §3-A metrics backfill (D27.4, early) | T6, T7 (ordered first half) |
| Hand-off LOCKED: П2–П15 unparked, П13–15 covered-by-construction | T5 |
| §3-B rule `selfheal.md` (full content list) | T13, T14 |
| §3-C rule `agent-models.md` (D26 rung) | T13, T14 |
| §3-D ф1 CLAUDE.md order block only | T13, T14 |
| §3-E session-start numbers line (D27.1/27.3) | T12, T14 |
| §3-E hand-off self-review gate (D3) + skill companion | T12, T14 |
| §3-E compaction pair + path fix (D28/M9) + per-session retention | T11, T14 |
| §3-E ConfigChange watchman (D29-C1) | T12, T14, verified ledger #1 |
| §3-E worktree-exemption removal (D29-C1) | T12, T14 |
| §3-J gitignore guard | T8 |
| §3-J invisible-Unicode scanner (D29-C2) | T9, detector T2 |
| §3-J settings/hooks owner-sha lock (D29-C1) | T10 |
| §3-J + D29-C2 sanitization/redaction at DB-write choke | T2, T3 |
| D19 DB safety (separate DB, :5433-only tests, no bot coupling) | T1 fixtures, Norms invariants |
| D25 UTC + timezone.md sync row | T1 |
| D27.2 doors initial state honest (construction) | T4 (clarify #7) |
| NOT ф2+ material (out of scope) | — excluded; see Out of scope |

Orphan check: every task serves a mapped requirement; no requirement of the ф1 slice lacks a
task.

## Out of scope (ф2+; listed to stop scope creep)

Harden reform/inserts/templates · rules-gate · per-repair write gate · ledger per-step
self-check · `tooling/selfheal/` conductor/limits/lock/leases/decoys · Saturday works, rot
checker, package mechanism, `kind=memory`/CLI/plugin rows, `/checkup`, records archive, dumps,
systemd · file-accumulator deaths/repointing · CLAUDE.md full rewrite + compact-instructions
section · specs migration · user-behavior reform · anything autonomous.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every ф1 design item maps to a task (coverage table); terminology
  matches the design (selfheal, doors, choke point) and the code (StrEnum text columns per the
  capture-model precedent); D25 column-name deviations documented in Norms.
- [x] COMPLETENESS: PASS — coverage map has no orphans; error paths per task (skip/raise
  policies in ledger #2, store raise policy, hook degrade paths); clarify log closed 1–15.
- [x] GRANULARITY: PASS — 15 tasks, each independently testable and rejectable; the one
  human checkpoint (T14) isolated; `[P]` only on T8/T9/T10 (independent guard files —
  same test FILE but disjoint tests; executor runs them sequentially if editing conflicts).
- [x] DEPENDENCY: PASS — T1→T2→T3→{T4,T5,T6}→T7 (DB half first per the 30-day window),
  guards and staging after, T14 after all staging, T15 last; no migration-rename/two-deploy
  concerns (new DB).
- [x] TESTABILITY: PASS — every task names exact test file, run command, and expected
  outcome; live-run task (T7) pins observable counts (≥120 artifacts, 28 repairs 22/3/3,
  ≥700 sessions, doors=closed).
- [x] FRESH-EXECUTOR: PASS — full DDL, full module code or exact behaviour contracts +
  section-by-section text specs; staging→click mechanics spelled out; count correction
  explicit.
- [x] SAFETY: PASS — T7 rollback `dropdb selfheal` (derived data); T14 single-commit revert
  incl. manifest; nothing touches prod; owner checkpoint before any governed write; bot DB
  and `db/migrate.py` untouched (invariants in Norms).
- [x] RELOCATIONS: N/A — no file is moved or renamed in ф1 (compaction drafts are COPIED from
  gitignored `others/` into staging; the originals stay; repo-wide grep for
  `others/hooks-proposal` shows only the design/hand-off citations, which stay valid).
- [x] OBSERVABILITY: PASS — every script pair-logs `*_started`/`*_completed` with counts +
  `run_label`; migrations log per-file; store is silent by design (library; callers log);
  hooks echo their verdicts (their observable IS stdout/stderr); LAB-local tools, not
  prod-reachable.
- [x] ERROR-SURFACING: PASS — no prod-reachable path and no waiting user in ф1 (scripts
  are owner-run on LAB, loud-fail by construction; Telegram error topic wiring is a bot-process
  concern and stays out — `logging.md` §5 scope note in Norms).
- [x] GROUND-TRUTH: PASS — external ledger filled (hooks docs incl. ConfigChange blocking,
  cleanupPeriodDays, JSONL shape probed on live records, asyncpg via live repo cites, unicodedata
  runnable probe, psql peer-auth probe, git-tracked settings probe); internal facts carry
  file:line (`db/migrate.py:21`, `test_migrate_fresh_db.py:31-63/77`,
  `boundary_helpers.py:52`, `require-harden-marker.sh:18-19/24`, `dev-ledger-gate.sh:31-43`,
  `infra.py:20`, `session-start.sh` full, `settings.json:5-127`, retro §§, guards report
  tables).
- [x] CROSS-REFS: PASS — task numbering final (T1–T15); internal pointers (clarify #7/#9/#15,
  ledger #1/#2/#6, Task 5↔Task 7 seed counts, T10↔T12 sha twins) each re-read against their
  targets after final numbering; the one inconsistency the pass caught (a 29-vs-28 seed-row
  count) was fixed at source in Tasks 5 and 7 (28 rows: 14 K + 14 П, split 22/3/3).
- [x] RED-FIXTURES: PASS — new-module tests are ImportError-red (exempt); the two
  non-exempt claims are PROVEN: gitignore guard red (grep probe: no `compact-snapshots`
  line exists — ledger #6) and sha-lock red (manifest file does not exist). Born-green
  scanner (T9) declared as such with an in-test non-vacuity assert; battery-b scenario 4
  pins today's live behaviour (worktree edit exits 0 pre-diff) as the flip proof.
- [x] PATH-PIN: PASS — every cited existing path probed this session (`ls`/grep: hooks dir
  listing, `ai/**/CLAUDE.md` find, `tests/test_rule_guards_drift.py`, memory dir, dry shards,
  `others/` seeds in main checkout, session-record dirs); all other paths marked created by
  their task in the file map.
- [x] BLAST-GREP: PASS — no DI/container change (zero providers touched); no bot migration
  added → `tests/libs/test_migrate_fresh_db.py:77` `applied == 47` untouched (invariant
  named); no ban-/scope-list additions; new drift-locks use `iter_repo_files` (the П1
  meta-drift-lock would RED raw walks — pinned in Norms); `check.sh`/SIZE ratchet unaffected
  (new files under caps, no noqa).
- [x] REUSE-CATALOG: PASS — cards read: `cards-libs.md`, `cards-lab.md`, `cards-libs-llm.md`,
  `cards-libs-flows.md` + `docs/system/dry-registry.md` outline + glossary (`dry` SKILL.md §3);
  `docs/system/dry-symbols/` has NO shard for `tooling/` (shards: ad_telegram, call_bot,
  doctor, lab, libs, potential, qa — none touched). Nearest components: `libs.core.uzbek_latin`
  (Cyrillic transliteration guard — different concern; its unicodedata-oracle TEST pattern is
  reused), `libs.llm.capture.repo` (raise-don't-degrade repo shape — followed),
  `db/migrate.py` (runner pattern — mirrored, not extended: bot-owned namespace dict must not
  learn selfheal, D19). Probe RE-RUN for plan-new concepts (sanitization, redaction, migration
  runner, seeds, backfill): `others/research/reuse-probe-f1-plan-2026-07-21.txt` (208 lines) —
  no estate-maintenance neighbour; duplicate families all in `apps/potential` handler bodies
  (unrelated). Design's probe report covers the rest
  (`others/research/reuse-probe-2026-07-21.txt`).
