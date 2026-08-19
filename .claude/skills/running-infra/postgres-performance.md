# PostgreSQL Performance

## Contents

- [Index Types](#index-types)
- [Index Strategies](#index-strategies)
- [EXPLAIN ANALYZE](#explain-analyze)
- [Vacuum and Autovacuum](#vacuum-and-autovacuum)
- [Connection Pooling](#connection-pooling)
- [Numeric Thresholds](#numeric-thresholds)

## Index Types

| Type | Operators | Best for |
|------|-----------|----------|
| **B-tree** (default) | `=`, `<`, `>`, `BETWEEN`, `IN`, `IS NULL`, `LIKE 'prefix%'` | General purpose, PK, FK, sort |
| **GIN** | `@>`, `?`, `?|`, `?&`, `@@` | JSONB, arrays, full-text search |
| **GiST** | `@>`, `&&`, `<->`, exclusion | Geometric, ranges, K-NN, PostGIS |
| **BRIN** | `=`, `<`, `>` (correlated data) | Time-series, append-only (10-100x smaller than B-tree) |
| **Hash** | `=` only | Equality on high-cardinality columns (10-22% faster than B-tree for `=`) |

## Index Strategies

### Composite indexes — equality first, range last

```sql
-- GOOD: equality first, range last
CREATE INDEX idx ON orders (status, created_at);
-- Works for: WHERE status = 'pending' AND created_at > X

-- BAD: range first
CREATE INDEX idx ON orders (created_at, status);
-- Cannot efficiently use status after range scan
```

Leftmost prefix rule: index `(a, b, c)` serves queries on `(a)`, `(a, b)`, `(a, b, c)`. NOT `(b)` or `(c)` alone.

**PG18 B-tree skip scan** relaxes this: a query that omits the leading column can still use the
index by skipping across distinct leading-column values. It pays off in proportion to how few
distinct values that leading column has — so when some queries will omit it, put the
low-cardinality column first. Skip scan is a safety net, not a replacement: a query that always
filters on `b` is still best served by an index that leads with `b`.

### Partial indexes — index subset of rows

```sql
CREATE INDEX idx_active ON contacts (manager_id) WHERE is_active = true;
CREATE INDEX idx_pending ON orders (created_at) WHERE status = 'pending';
CREATE UNIQUE INDEX idx_email ON users (email) WHERE deleted_at IS NULL;
```

5-20x smaller than full index. Query WHERE must logically imply index predicate.

### Covering indexes (INCLUDE)

```sql
-- SELECT name, email FROM users WHERE user_id = $1
CREATE INDEX idx ON users (user_id) INCLUDE (name, email);
-- Result: Index Only Scan (no heap access)
```

INCLUDE columns are not searchable, just stored in leaf pages. 2-5x faster for covered queries.

### Expression indexes

```sql
CREATE INDEX idx ON users (lower(email));
-- Query MUST use exact same expression: WHERE lower(email) = $1

CREATE INDEX idx ON documents ((data->>'name'));
-- Query: WHERE data->>'name' = 'test'
```

### Missing FK index detection

```sql
SELECT conrelid::regclass AS table_name, a.attname AS fk_column
FROM pg_constraint c
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
WHERE c.contype = 'f'
  AND NOT EXISTS (
    SELECT 1 FROM pg_index i
    WHERE i.indrelid = c.conrelid AND a.attnum = ANY(i.indkey)
  );
```

### BRIN — only for correlated data

```sql
-- Check correlation first (must be > 0.9)
SELECT attname, correlation FROM pg_stats
WHERE tablename = 'events' AND attname = 'created_at';

CREATE INDEX idx ON events USING BRIN (created_at) WITH (pages_per_range = 32);
```

## EXPLAIN ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) SELECT ...;
```

### Red flags in output

| Red flag | Meaning | Fix |
|----------|---------|-----|
| `Seq Scan` on large table with selective WHERE | Missing index | Add index |
| `Rows Removed by Filter` high | Index doesn't cover filter | Composite/covering index |
| Estimated rows vs actual off by >10x | Stale statistics | `ANALYZE tablename` |
| `Sort Method: external merge Disk: NkB` | `work_mem` too low | Increase `work_mem` or add sorted index |
| `Nested Loop` with high `loops` count | Wrong join strategy | Add index, check stats |
| `Buffers: shared read >> hit` | Working set doesn't fit in cache | Increase `shared_buffers` |

### Scan types

| Type | Meaning | Good when |
|------|---------|-----------|
| Seq Scan | Full table scan | Small tables, >5-10% of rows selected |
| Index Scan | Traverse index, fetch heap | Selective queries, few rows |
| Index Only Scan | Index satisfies query alone | Best case (clean visibility map) |
| Bitmap Index Scan | Index builds bitmap, heap reads in order | Medium selectivity (1-10%) |

## Vacuum and Autovacuum

### Trigger formula

```
dead_tuples > autovacuum_vacuum_threshold + (scale_factor * reltuples)
```

Default: threshold=50, scale_factor=0.20. For a 10M row table: 2M dead tuples before vacuum. Too late.

### Tuning for busy tables

```sql
ALTER TABLE contacts SET (
    autovacuum_vacuum_scale_factor = 0,
    autovacuum_vacuum_threshold = 100000,
    autovacuum_analyze_scale_factor = 0,
    autovacuum_analyze_threshold = 50000
);
```

### Monitoring dead tuples

```sql
SELECT relname, n_dead_tup, n_live_tup,
    round(n_dead_tup::numeric / NULLIF(n_live_tup, 0) * 100, 2) AS dead_pct,
    last_autovacuum, last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC LIMIT 20;
```

Red flags: `dead_pct > 10%`, `last_autovacuum` is NULL or days ago on a busy table.

## Connection Pooling

### asyncpg pool vs PgBouncer

| Scenario | Use |
|----------|-----|
| Single Python process, local Postgres | asyncpg pool (no PgBouncer) |
| Multiple processes, shared DB | PgBouncer transaction mode |
| Need prepared statements | asyncpg pool directly |

### Pool sizing formula

```
pool_size = (CPU cores * 2) + effective_spindle_count
```

4-core SSD server: `(4 * 2) + 1 = 9`. Each PostgreSQL connection uses ~5-10 MB RAM.

### Key parameters

| Parameter | Recommendation |
|-----------|---------------|
| `shared_buffers` | 25% of RAM (max ~8GB, rely on OS cache beyond) |
| `effective_cache_size` | 75% of RAM |
| `work_mem` | 4-8MB (per-operation, watch `max_connections * work_mem < 25% RAM`) |
| `maintenance_work_mem` | 64-256MB (for VACUUM, CREATE INDEX) |
| `max_connections` | Match total pool max_size across all processes |
| `random_page_cost` | 1.1 for SSD (default 4.0 for HDD) |
| `io_method` (PG18) | `worker` (default) or `io_uring` on Linux 5.1+ — async reads for seq/bitmap scans + VACUUM, up to ~3x on I/O-bound scans. Leave default unless scan-bound; inspect in-flight I/O via `pg_aios` |

## Numeric Thresholds

| Metric | Value | Context |
|--------|-------|---------|
| Missing index penalty | 100-1000x | Seq scan vs index scan |
| Connection RAM | 5-10 MB each | Why pooling is critical |
| Partition threshold | >100M rows | When to consider partitioning |
| Batch insert sweet spot | ~1000 rows | Per INSERT statement |
| BRIN vs B-tree size | 10-100x smaller | For correlated time-series data |
| Covering index speedup | 2-5x | Index-only scan |
| idle_in_transaction_timeout | 30s | Kill idle-in-transaction sessions |
| statement_timeout | 30s | Safety net for runaway queries |
| pg_stat_statements threshold | >100ms mean | Worth investigating |
