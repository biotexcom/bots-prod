# Vacuum tuning, migrations and replication basics

## Vacuum Tuning

### Per-table override for busy tables

```sql
ALTER TABLE contacts SET (
    autovacuum_vacuum_scale_factor = 0,
    autovacuum_vacuum_threshold = 100000,
    autovacuum_analyze_scale_factor = 0,
    autovacuum_analyze_threshold = 50000
);
```

### Dead tuple monitoring

```sql
SELECT relname, n_dead_tup, n_live_tup,
    round(n_dead_tup::numeric / NULLIF(n_live_tup, 0) * 100, 2) AS dead_pct,
    last_autovacuum
FROM pg_stat_user_tables WHERE n_dead_tup > 10000
ORDER BY n_dead_tup DESC;
```

## Migrations

### Applied_migrations tracking

```sql
CREATE TABLE IF NOT EXISTS applied_migrations (
    id serial PRIMARY KEY,
    filename text NOT NULL UNIQUE,
    applied_at timestamptz NOT NULL DEFAULT now()
);
```

### Zero-downtime patterns

| Operation | Safe approach |
|-----------|--------------|
| Add column | `ALTER TABLE ADD COLUMN col text` (instant with DEFAULT since PG11) |
| Create index | `CREATE INDEX CONCURRENTLY` (no write lock) |
| Add NOT NULL | PG18: `ADD CONSTRAINT nn NOT NULL col NOT VALID` → `VALIDATE CONSTRAINT` (online). Pre-18: `ADD CONSTRAINT CHECK (col IS NOT NULL) NOT VALID` → `VALIDATE` |
| Add FK | Two-step: `ADD CONSTRAINT FK ... NOT VALID` → `VALIDATE CONSTRAINT` |

### Lock timeout

```sql
SET lock_timeout = '5s';
SET statement_timeout = '30s';
ALTER TABLE orders ADD COLUMN tracking text;
```

### Anti-patterns
- `CREATE INDEX` without `CONCURRENTLY` on production
- `ALTER TABLE SET NOT NULL` directly on large table (use the PG18 `NOT NULL ... NOT VALID` two-step)
- Combining heavy DDL in one transaction
- Not testing migrations against production-sized data

### Major-version upgrades (pg_upgrade, PG18)

PG18 `pg_upgrade` preserves planner statistics into the new cluster (no post-upgrade `ANALYZE`
stall), adds `--jobs` to parallelize pre-upgrade checks, and `--swap` to exchange directories
instead of copying (fastest cutover). Caveat: source and target clusters must AGREE on data
checksums — PG18 enables checksums by default, so upgrading a pre-18 cluster (no checksums) needs
either `initdb --no-data-checksums` on the new cluster or checksums enabled on the old one first.
In Docker this interacts with the image's version-specific data directory — see `postgres-docker.md`.

## Replication Basics

### Streaming replication (read replicas)

```bash
pg_basebackup -h primary -U replicator -D /data -Fp -Xs -P -R
```

Primary config: `wal_level = replica`, `max_wal_senders = 10`.

### Logical replication (selective sync)

```sql
-- Publisher
CREATE PUBLICATION my_pub FOR TABLE users, orders;

-- Subscriber
CREATE SUBSCRIPTION my_sub
    CONNECTION 'host=primary dbname=mydb user=replicator'
    PUBLICATION my_pub;
```

Use cases: table-level replication across PG versions, data warehouse sync.
