# PostgreSQL Reliability & Monitoring

## Contents

- [Backups](#backups)
- [Monitoring Queries](#monitoring-queries)

## Backups

### pg_dump (logical backup)

```bash
# Custom format (compressed, supports parallel restore, selective restore)
pg_dump -Fc -Z 6 -h localhost -U postgres -d mydb -f backup_$(date +%F).dump

# Specific schema only
pg_dump -Fc -d mydb -n call_bot -f call_bot_$(date +%F).dump

# Parallel dump for large DBs (directory format, 4 workers)
pg_dump -Fd -j 4 -Z 6 -d large_db -f backup_dir/

# Schema only (for version control)
pg_dump -d mydb --schema-only -f schema.sql
```

### pg_restore

```bash
# Restore custom format
pg_restore -d mydb backup.dump

# Restore to fresh database
createdb newdb && pg_restore -d newdb backup.dump

# Parallel restore
pg_restore -Fd -j 4 -d mydb backup_dir/

# Restore specific table
pg_restore -d mydb -t users backup.dump

# List contents of backup
pg_restore -l backup.dump
```

### Backup rotation script

```bash
#!/bin/bash
BACKUP_DIR="/backups/postgres"
KEEP_DAYS=7
DB_NAME="callbot"
TIMESTAMP=$(date +%F_%H%M%S)

pg_dump -Fc -Z 6 -h localhost -U app -d "$DB_NAME" \
    > "$BACKUP_DIR/${DB_NAME}_${TIMESTAMP}.dump"

# Verify not empty
[ ! -s "$BACKUP_DIR/${DB_NAME}_${TIMESTAMP}.dump" ] && exit 1

# Rotate
find "$BACKUP_DIR" -name "*.dump" -mtime +$KEEP_DAYS -delete
```

Cron: `0 3 * * * /opt/scripts/pg_backup.sh >> /var/log/pg_backup.log 2>&1`

### Always test restores

```bash
createdb restore_test
pg_restore -d restore_test backup.dump
psql -d restore_test -c "SELECT count(*) FROM contacts;"
dropdb restore_test
```

## Monitoring Queries

### pg_stat_activity — active connections

```sql
-- Long-running queries (> 5 minutes)
SELECT pid, now() - query_start AS duration, usename, query
FROM pg_stat_activity
WHERE state = 'active' AND now() - query_start > interval '5 minutes'
ORDER BY duration DESC;

-- Idle in transaction (holding locks, blocking vacuum)
SELECT pid, usename, state, now() - xact_start AS txn_duration, query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
  AND now() - xact_start > interval '5 minutes';

-- Connection counts by state
SELECT state, count(*) FROM pg_stat_activity GROUP BY state ORDER BY count DESC;
```

### pg_stat_user_tables — table health

```sql
-- Seq scan vs index scan ratio
SELECT relname, seq_scan, idx_scan,
    CASE WHEN seq_scan + idx_scan > 0
         THEN round(100.0 * idx_scan / (seq_scan + idx_scan), 1)
         ELSE 0 END AS idx_scan_pct,
    n_live_tup, n_dead_tup,
    last_autovacuum, last_autoanalyze
FROM pg_stat_user_tables ORDER BY n_dead_tup DESC;
```

Red flag: `seq_scan >> idx_scan` on a large table with selective queries.

### pg_stat_statements — slow queries

```sql
-- Top 10 by total time (most impactful)
SELECT queryid, calls,
    round(total_exec_time::numeric, 2) AS total_ms,
    round(mean_exec_time::numeric, 2) AS mean_ms,
    rows, query
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 10;

-- Top 10 by mean time (slowest individual)
SELECT queryid, calls,
    round(mean_exec_time::numeric, 2) AS mean_ms,
    round(max_exec_time::numeric, 2) AS max_ms,
    query
FROM pg_stat_statements WHERE calls > 10
ORDER BY mean_exec_time DESC LIMIT 10;

-- Reset (do after deployments)
SELECT pg_stat_statements_reset();
```

Setup: `shared_preload_libraries = 'pg_stat_statements'` + `compute_query_id = on` + `track_io_timing = on`.

### Blocking queries

```sql
SELECT blocked.pid AS blocked_pid, blocked.query AS blocked_query,
       blocking.pid AS blocking_pid, blocking.query AS blocking_query
FROM pg_stat_activity blocked
JOIN pg_locks bl ON bl.pid = blocked.pid AND NOT bl.granted
JOIN pg_locks bk ON bk.locktype = bl.locktype
  AND bk.database IS NOT DISTINCT FROM bl.database
  AND bk.relation IS NOT DISTINCT FROM bl.relation
  AND bk.pid != bl.pid
JOIN pg_stat_activity blocking ON blocking.pid = bk.pid;
```

### Unused indexes

```sql
SELECT relname AS table, indexrelname AS index,
    pg_size_pretty(pg_relation_size(i.indexrelid)) AS size, idx_scan
FROM pg_stat_user_indexes i
JOIN pg_index USING (indexrelid)
WHERE idx_scan = 0 AND NOT indisunique
ORDER BY pg_relation_size(i.indexrelid) DESC;
```

### Terminate problematic queries

```sql
SELECT pg_cancel_backend(pid);     -- graceful (SIGINT)
SELECT pg_terminate_backend(pid);  -- forceful (SIGTERM)
```
