# PostgreSQL + asyncpg Patterns

## Contents

- [CRITICAL](#critical)
- [HIGH](#high)
- [MEDIUM](#medium)
- [Detailed References](#detailed-references)

Comprehensive PostgreSQL patterns for Python async backend development with asyncpg. Direct asyncpg access (no ORM, no Supabase layer).

**Baseline (July 2026):** which PostgreSQL majors are current, supported or end-of-life is at https://www.postgresql.org/support/versioning/ — read it there rather than here. asyncpg 0.31+ (ships its own type hints since 0.30 — `asyncpg-stubs` no longer needed; Python 3.9–3.14, PostgreSQL 9.5–18). Examples assume PG18 + asyncpg 0.31 unless a lower version gate is noted. PG18-specific wins are called out inline and collected in `postgres-pg18-whats-new.md`.

For async Python patterns (TaskGroup, fire-and-forget, cancellation) -> `.claude/skills/writing-python/async.md`
For error handling (exception hierarchies, retry with stamina) -> `.claude/skills/writing-python/errors.md`
For Dishka DI integration (scopes, providers) -> `.claude/skills/writing-python/layers-dependency-injection.md`

## CRITICAL

### 1. NEVER interpolate SQL — always `$1` parameters
asyncpg sends query and parameters in separate protocol messages. SQL injection is structurally impossible with `$1` params.
```python
# SAFE
await pool.fetch("SELECT * FROM contacts WHERE id = $1", contact_id)
# VULNERABLE — never do this
await pool.fetch(f"SELECT * FROM contacts WHERE id = {contact_id}")
```
For dynamic identifiers (table/column names), use a whitelist — `$1` only works for values.
-> `postgres-security.md`

### 2. Index every WHERE, JOIN, and FK column
PostgreSQL does NOT auto-create indexes on foreign keys. Missing index = 100-1000x slower (seq scan vs index scan). Diagnostic query to find missing FK indexes in `postgres-performance.md`.

### 3. Pool as APP-scope singleton via Dishka
One `asyncpg.Pool` per process. Create in `InfraProvider` with `yield` for cleanup. Repositories inject `Pool`, not `Connection`.
```python
class InfraProvider(Provider):
    scope = Scope.APP

    @provide
    async def get_pool(self, settings: Settings) -> AsyncIterator[Pool]:
        pool = await asyncpg.create_pool(
            dsn=settings.database_url,
            min_size=2, max_size=10,
            command_timeout=60,
            init=_init_connection,
        )
        yield pool
        await pool.close()
```
-> `postgres-asyncpg-api.md`

### 4. Correct data types in schema
`bigint` not `int`, `text` not `varchar(n)`, `timestamptz` not `timestamp`, `numeric` not `float`, `boolean` not `varchar(5)`. Primary key: `bigint GENERATED ALWAYS AS IDENTITY`. Need a UUID PK? Use PG18's native `uuidv7()` (time-ordered, no B-tree fragmentation) — never random `uuidv4()` as a PK on a large table.
-> `postgres-schema-design.md`

### 5. N+1 prevention — JOIN or `= ANY(array[])`
Never query in a loop. `= ANY($1::bigint[])` for batch lookups (one parameter, cacheable plan). JOIN when you need related data for all rows.
-> `postgres-queries.md`

### 6. Short transactions — external calls OUTSIDE
HTTP/API calls, file I/O, Redis calls — all outside `async with conn.transaction()`. Lock held for milliseconds, not seconds.
-> `postgres-concurrency.md`

## HIGH

### 7. asyncpg CRUD method selection
| Method | Returns | Use when |
|--------|---------|----------|
| `pool.fetch()` | `list[Record]` | Multiple rows |
| `pool.fetchrow()` | `Record \| None` | Single row |
| `pool.fetchval()` | scalar | Single value (COUNT, function result) |
| `pool.execute()` | status string | DML/DDL without result |
| `pool.executemany()` | None | Same query, many param sets (no rows back) |
| `pool.fetchmany()` | `list[Record]` | Many param sets WITH RETURNING (asyncpg 0.30+) |
-> `postgres-asyncpg-api.md`

### 8. Register JSONB codec — default returns `str`
asyncpg returns JSON/JSONB as strings. Register codec via pool `init` callback:
```python
async def _init_connection(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
```
-> `postgres-asyncpg-api.md`

### 9. Batch inserts with unnest — not loop
`INSERT INTO t (a, b) SELECT * FROM unnest($1::text[], $2::int[])` — single round-trip, single parameter per column. `copy_records_to_table()` for bulk loads (>10K rows). Never INSERT in a loop.
-> `postgres-queries.md`

### 10. Keyset pagination — not OFFSET
`WHERE id > $1 ORDER BY id LIMIT $2` — constant performance regardless of page depth. OFFSET scans and discards rows, degrading linearly.
-> `postgres-queries.md`

### 11. UPSERT — not check-then-insert
`INSERT ... ON CONFLICT (col) DO UPDATE SET ...` — atomic, no race condition. `EXCLUDED` references proposed values. `ON CONFLICT DO NOTHING` for skip-duplicates.
-> `postgres-queries.md`

### 12. Composite index column order — equality first, range last
`(status, created_at)` works for `WHERE status = 'pending' AND created_at > X`. Reverse order wastes the index. Leftmost prefix rule still governs — but PG18 adds **B-tree skip scan**, so a query missing the leading column can now use the index when that leading column is low-cardinality (put low-cardinality columns first to maximize skipping). Don't rely on it as a substitute for the right index order.
-> `postgres-performance.md`

### 13. Catch specific asyncpg exceptions — not bare `except`
```python
except asyncpg.UniqueViolationError as e:  # 23505
    raise DuplicateError(f"constraint={e.constraint_name}") from e
except asyncpg.ForeignKeyViolationError as e:  # 23503
    raise InvalidReferenceError(f"fk={e.constraint_name}") from e
```
`PostgresError` has `.sqlstate`, `.constraint_name`, `.table_name`, `.detail`. Retry on `SerializationError` (40001) and `DeadlockDetectedError` (40P01).
-> `postgres-asyncpg-api.md`

### 14. Transactions via context manager
```python
async with pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute("UPDATE ...", ...)
        await conn.execute("UPDATE ...", ...)
```
Nested `conn.transaction()` creates savepoints automatically. Isolation via `conn.transaction(isolation="serializable")`.
-> `postgres-asyncpg-api.md`

### 15. Docker Postgres — healthcheck + named volume + shm_size
```yaml
postgres:
  image: postgres:18
  shm_size: 256mb
  healthcheck:
    test: ["CMD-SHELL", "pg_isready -U app -d mydb"]
    interval: 10s
    timeout: 5s
    retries: 5
    start_period: 30s
  volumes:
    - pgdata:/var/lib/postgresql        # PG18: mount the PARENT, not /data
```
`depends_on: postgres: condition: service_healthy` for app containers. `shm_size` = 1.5-2x `shared_buffers`.
**PG18 breaking change:** the official image moved `PGDATA` to a version-specific subdir (`/var/lib/postgresql/18/docker`). Mounting a volume at the old `/var/lib/postgresql/data` now writes data OUTSIDE the volume — silent data loss, `initdb` re-runs on every start. Mount the parent `/var/lib/postgresql` instead (or set `PGDATA` explicitly). Data checksums are ON by default in PG18 (`--data-checksums` is redundant).
-> `postgres-docker.md`

## MEDIUM

### 16. Partial indexes — index only relevant rows
`CREATE INDEX idx ON orders (created_at) WHERE status = 'pending'` — 5-20x smaller, faster to maintain. Query WHERE must logically imply index predicate.
-> `postgres-performance.md`

### 17. GIN for JSONB/arrays/FTS — B-tree for everything else
GIN supports `@>`, `?`, `?|`, `?&` on JSONB. `jsonb_path_ops` operator class: only `@>` but 2-3x smaller index. B-tree for equality/range/sort.
-> `postgres-performance.md`

### 18. SKIP LOCKED for job queues
`SELECT ... FOR UPDATE SKIP LOCKED LIMIT 1` — workers grab different rows without blocking. No deadlocks, no contention.
-> `postgres-concurrency.md`

### 19. Advisory locks for distributed mutex
`pg_advisory_xact_lock(key)` — transaction-scoped, auto-released. `pg_try_advisory_lock(key)` — non-blocking. Faster than table-based flags, no bloat.
-> `postgres-concurrency.md`

### 20. VACUUM tuning for busy tables
Default 20% scale factor = too late for large tables. Per-table override:
```sql
ALTER TABLE contacts SET (autovacuum_vacuum_scale_factor = 0, autovacuum_vacuum_threshold = 100000);
```
-> `postgres-reliability.md`

### 21. EXPLAIN ANALYZE for diagnosis
`EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) SELECT ...`. Red flags: Seq Scan on large table, Rows Removed by Filter, Sort external merge, high Buffers: shared read.
-> `postgres-performance.md`

### 22. pg_stat_statements for slow query detection
Top queries by `total_exec_time`, `mean_exec_time`, `calls`. Threshold: `mean_exec_time > 100ms`.
-> `postgres-reliability.md`

### 23. Test fixtures — cleanup in FK order or transaction rollback
DELETE-based: `DELETE FROM child; DELETE FROM parent;` in autouse fixture. Transaction-based: wrap each test in a transaction, rollback after.
-> `postgres-testing.md`

### 24. CREATE INDEX CONCURRENTLY for zero-downtime
Regular `CREATE INDEX` blocks writes. `CONCURRENTLY` allows reads and writes during build. Cannot run inside a transaction.
-> `postgres-reliability.md`

### 25. snake_case identifiers — no quoting needed
Unquoted identifiers fold to lowercase. Quoted `"camelCase"` requires quotes forever, breaks tools. Always `snake_case`.
-> `postgres-schema-design.md`

## Detailed References

- `postgres-asyncpg-api.md` — Pool, CRUD, transactions, types, exceptions, Dishka integration
- `postgres-performance.md` — Indexes, EXPLAIN, vacuum, connection pooling, pg_stat
- `postgres-schema-design.md` — Data types, constraints, partitioning, schemas, identifiers
- `postgres-queries.md` — N+1, pagination, upsert, batch insert, CTE, window functions
- `postgres-concurrency.md` — Row locks, advisory locks, isolation levels, deadlocks, SKIP LOCKED
- `postgres-security.md` — SQL injection prevention, roles, pg_hba.conf, SSL
- `postgres-jsonb-fts.md` — JSONB operators/functions/indexing, full-text search, trigram
- `postgres-reliability.md` — Backups, monitoring queries, migrations, replication
- `postgres-docker.md` — Docker image, volumes, healthcheck, init scripts, compose
- `postgres-testing.md` — Test pool fixture, cleanup, transaction rollback, Dishka test provider
- `postgres-pg18-whats-new.md` — PG18 feature roundup (uuidv7, virtual generated columns, skip scan, RETURNING OLD/NEW, NOT NULL NOT VALID, temporal constraints, async I/O, OAuth) + asyncpg 0.30/0.31 changes + upgrade gotchas
