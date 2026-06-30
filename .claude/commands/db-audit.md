Database audit: indexes, query patterns, schema types, N+1 detection.

## Scope

Always scans:
- All migration files: `db/migrations/*/*.sql` (namespaced per project — `call_bot`, `lab`, `potential`, …)
- All repository files: `apps/*/repositories/*.py` (every project's repo layer — `call_bot`, `potential`, `lab`, …)

$ARGUMENTS — optional focus area (e.g., "indexes", "queries", "types"). If no argument — run full audit.

## Preparation

Read skill `~/.claude/skills/postgres-patterns/SKILL.md` and its key `references/` files (`schema-design.md`, `performance.md`, `queries.md`, `asyncpg-api.md`) as the checklist for this audit. This is the project's async-Postgres skill (local Postgres + asyncpg Pool — NOT Supabase).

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
- **String interpolation in queries** — f-strings or `.format()` in SQL → parameterized queries
- **Missing LIMIT** — unbounded SELECT that could return thousands of rows
- **OFFSET pagination** → keyset pagination (`WHERE id > last_id LIMIT N`)
- **SELECT \*** — fetching all columns when only a few needed

### 3. Index Coverage — cross-reference queries with schema

For each query in repositories:
- Extract WHERE conditions → verify matching index exists
- Extract ORDER BY → verify index covers the sort
- Extract JOIN conditions → verify both sides indexed
- Check composite index column order: equality columns first, range columns last
- Identify queries that would benefit from partial indexes (`WHERE status = 'x'` on a column with few distinct values)

### 4. Connection & Pooling

- Verify the asyncpg `Pool` is used (Dishka APP scope, `min=2`/`max=10`) — never a per-call direct `connect()`
- Check for connection leaks (acquired but not released — prefer `async with pool.acquire()`)
- Verify transaction scope is minimal (no external API calls inside transactions)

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

## Recommended Migrations

```sql
-- Migration: NNN_optimization.sql
-- Each recommended change as ready-to-run SQL
```
```

## Rules

1. Read the `postgres-patterns` skill + references FIRST — use as checklist
2. Read ALL migration files first to build schema picture, THEN read repositories
3. Cross-reference is critical — don't analyze queries without knowing indexes
4. Show report, DON'T apply fixes automatically
5. After report, ask: "Apply fixes?" — fixes = new migration file + repo changes
6. Generate ready-to-run migration SQL in the report
7. If no findings — say "No database issues found"
