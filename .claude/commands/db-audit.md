Database audit: indexes, query patterns, schema types, N+1 detection.

## Scope

Always scans:
- All migration files: `db/migrations/*/*.sql` (namespaced per project — `call_bot`, `lab`, `potential`, …). These hold the schema AND the PL/pgSQL functions where most write-logic lives (`assign_batch`, `move_to_trash`, `claim_due`, …) — audit the **function bodies** too (loops, `FOR UPDATE`, `SKIP LOCKED`), not just `CREATE TABLE`.
- All repository files: `apps/*/repositories/*.py` **and the shared repos** `libs/**/repo*.py` (e.g. `libs/ad_intake/repo.py`).
- Raw SQL **outside** the repo layer — find it with
  `grep -rnE "(SELECT|INSERT|UPDATE|DELETE) |FROM call_bot\.|ON CONFLICT|RETURNING" apps/*/services libs --include=*.py`.
  SQL in a `services/` file is BOTH an audit target AND a layering smell (queries belong in the repository layer per `python-layered-architecture`) — flag both.

$ARGUMENTS — optional focus area (e.g., "indexes", "queries", "types"). If no argument — run full audit.

## Preparation

Read TWO checklists first:
- `.claude/skills/running-infra/postgres.md` + its key parts (`postgres-schema-design.md`, `postgres-performance.md`, `postgres-queries.md`, `postgres-asyncpg-api.md`, `postgres-jsonb-fts.md`) — the project's async-Postgres knowledge (local Postgres + asyncpg Pool — NOT Supabase).
- Project rule `.claude/rules/database.md` — the project-SPECIFIC schema facts and conventions (`contact_phones` max-5 trigger, `candidate_events` append-only store, `pipeline_added_at` partial index, RPC call style, the `_ALLOWED_COLUMNS` dynamic-column whitelist, migration rules #18-20). Findings must respect these — they are the source of truth for "is this intentional?".

## Steps

Run sequentially:

### 1. Schema Audit — read all migration files

Check for:
- **Missing FK indexes** — Postgres does NOT auto-create indexes on foreign keys. Every FK column must have an index
- **Duplicate indexes** — UNIQUE constraint already creates an index; separate CREATE INDEX on same column is redundant
- **Wrong data types:**
  - `integer` → `bigint` (for IDs and counts that may grow)
  - `varchar(n)` → `text` (no performance difference in Postgres, varchar adds check overhead)
  - `timestamp` → `timestamptz` (always store with timezone)
  - `float`/`real` → `numeric` (for money/precise values)
- **Missing CHECK constraints** — bounded values without CHECK (e.g., count columns, status fields)
- **Missing NOT NULL** — columns that should never be null but lack constraint
- **Missing DEFAULT** — columns with obvious defaults (created_at, status)

### 2. Query Pattern Audit — read all repository files

Check for:
- **N+1 queries** — queries inside loops; should use JOIN or `= ANY(array[])`
- **Check-then-insert** — `get` then `insert` instead of `ON CONFLICT DO UPDATE` (UPSERT)
- **String interpolation in queries** — f-strings / `.format()` in SQL → use `$1` params. EXEMPT the project's sanctioned dynamic-COLUMN pattern: a column name interpolated AFTER validation against an `_ALLOWED_COLUMNS` / `*_SOURCES` frozenset whitelist is SAFE (values still bind via `$1`). Flag only un-whitelisted interpolation — don't false-positive the whitelist sites.
- **Missing LIMIT** — unbounded SELECT that could return thousands of rows
- **OFFSET pagination** → keyset pagination (`WHERE id > last_id LIMIT N`)
- **SELECT \*** — fetching all columns when only a few needed

### 3. Index Coverage — cross-reference queries with schema

For each query in repositories:
- Extract WHERE conditions → verify matching index exists
- Extract ORDER BY → verify index covers the sort
- Extract JOIN conditions → verify both sides indexed
- Check composite index column order: equality columns first, range columns last
- A composite index does NOT serve an equality probe on a NON-leading column (e.g. `idx(status, ts)` cannot satisfy `WHERE topic_thread_id = $1`) — verify the LEADING column matches the query's equality key
- Identify queries that would benefit from partial indexes (`WHERE status = 'x'` on a column with few distinct values)
- **JSONB** (`candidate_events.payload`, `lab_sends.snapshot`, …): a GIN index is needed ONLY when a query filters by containment/existence (`@>`, `?`, `?|`, `?&`). A column merely projected via `->>` or filtered on a sibling scalar column needs NO GIN — do NOT recommend one speculatively

### 4. Connection, Transactions & Concurrency

- Verify the asyncpg `Pool` is used (Dishka APP scope, `min=2`/`max=10`) — never a per-call direct `connect()`
- Check for connection leaks (acquired but not released — prefer `async with pool.acquire()`)
- Verify transaction scope is minimal (no external API / HTTP / Redis calls inside `conn.transaction()`)
- **Concurrency:** queue-like reads (claim N rows to process) MUST use `FOR UPDATE SKIP LOCKED`; cross-row critical sections use `pg_advisory_xact_lock`. Verify new queue / critical-section queries follow the existing pattern (`assign_batch`, `claim_due`, ad-assign)

### 5. Migration Safety (append-only history — `.claude/rules/database.md` #18-20)

- **Never edit an applied migration** — a recorded `NNN_*.sql` is immutable (composite PK `(namespace, filename)`); a fix ships as a NEW migration. Flag any diff to an already-numbered file
- **Backwards-read compatibility** — renaming/dropping a column needs TWO deploys (deployed code must read the new schema without crashing): read both old+new first, drop in a later migration. A migration that drops a column the still-running code reads is a defect
- **JSONB payload evolution** (`candidate_events.payload`) — adding a key is always safe; removing/renaming needs a graceful-fallback read period
- **Namespacing** — each migration lands in `db/migrations/{call_bot,lab,potential}/`; runner applies in filename order per namespace

## Report Format

```
## Schema Audit

**Missing FK indexes:** N
- table.column — referenced by FK, no index

**Duplicate indexes:** N
- table.column — UNIQUE already covers this

**Type issues:** N
- table.column: current_type → recommended_type (reason)

**Missing constraints:** N
- table.column — missing CHECK/NOT NULL/DEFAULT (reason)

## Query Patterns

**N+1 queries:** N
- file:line — description → fix

**UPSERT opportunities:** N
- file:line — check-then-insert → ON CONFLICT DO UPDATE

**Other issues:** N
- file:line — description → fix

## Index Coverage

**Missing indexes for queries:** N
- file:line query → needs index on table(columns)

**Partial index opportunities:** N
- table(column) WHERE condition — covers N% of queries

**JSONB containment without GIN:** N
- table.column — queried via `@>`/`?`, no GIN index

## Concurrency & Transactions

**Issues:** N
- file:line — missing SKIP LOCKED on queue read / external call inside transaction / leak → fix

## Migration Safety

**Issues:** N
- file — edited-after-applied / unsafe drop / un-namespaced → fix

## SQL outside the repository layer

**Service-layer SQL:** N
- file:line — query belongs in the repository layer (layering smell)

## Recommended Migrations

```sql
-- Migration: NNN_optimization.sql
-- Each recommended change as ready-to-run SQL
```
```

## Rules

1. Read the `postgres-patterns` skill + `.claude/rules/database.md` FIRST — use as the checklist
2. Read ALL migration files first to build the **cumulative** schema picture (an index added in a LATER migration still covers an FK from an earlier one), THEN read repositories + service/lib SQL
3. Cross-reference is critical — don't analyze queries without knowing indexes
4. Show report, DON'T apply fixes automatically
5. After report, ask: "Apply fixes?" — fixes = new migration file + repo changes
6. Generate ready-to-run migration SQL in the report
7. If no findings — say "No database issues found"
