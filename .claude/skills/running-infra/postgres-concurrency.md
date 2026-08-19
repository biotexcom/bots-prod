# PostgreSQL Concurrency & Locking

## Contents

- [Row-Level Locks](#row-level-locks)
- [Advisory Locks](#advisory-locks)
- [Isolation Levels](#isolation-levels)
- [Deadlock Prevention](#deadlock-prevention)
- [Optimistic Concurrency](#optimistic-concurrency)

## Row-Level Locks

| Lock mode | Blocks | Use when |
|-----------|--------|----------|
| `FOR UPDATE` | All other locks | DELETE or UPDATE of key/unique columns |
| `FOR NO KEY UPDATE` | FOR UPDATE, FOR NO KEY UPDATE, FOR SHARE | UPDATE of non-key columns (default for UPDATE) |
| `FOR SHARE` | FOR UPDATE, FOR NO KEY UPDATE | Read that must not change (ref integrity) |
| `FOR KEY SHARE` | FOR UPDATE only | FK check (acquired automatically by PG) |

```sql
-- Exclusive lock for update
SELECT * FROM contacts WHERE id = $1 FOR UPDATE;

-- Weaker lock (allows concurrent FK checks)
SELECT * FROM contacts WHERE id = $1 FOR NO KEY UPDATE;

-- Read lock (ensure row exists during calculation)
SELECT * FROM managers WHERE id = $1 FOR SHARE;
```

### Modifiers
- `NOWAIT` — fail immediately instead of waiting
- `SKIP LOCKED` — skip locked rows (job queues)

Locks released at transaction end (COMMIT/ROLLBACK) or savepoint rollback.

## Advisory Locks

Application-defined locks not tied to any table. In-memory, no WAL writes, no bloat.

| Function | Scope | Release |
|----------|-------|---------|
| `pg_advisory_lock(key)` | Session | Manual `pg_advisory_unlock(key)` or disconnect |
| `pg_advisory_xact_lock(key)` | Transaction | Auto at COMMIT/ROLLBACK |
| `pg_try_advisory_lock(key)` | Session | Returns `false` if already locked |
| `pg_try_advisory_xact_lock(key)` | Transaction | Returns `false` if already locked |

### Distributed mutex

```python
async with pool.acquire() as conn:
    async with conn.transaction():
        acquired = await conn.fetchval("SELECT pg_try_advisory_xact_lock($1)", lock_key)
        if not acquired:
            return  # another instance is processing
        await do_exclusive_work(conn)
    # lock auto-released at commit
```

### Per-entity exclusive processing

```sql
SELECT pg_advisory_xact_lock('contacts'::regclass::int, $1);
-- Now safe to read-modify-write this contact
UPDATE contacts SET calls_count = calls_count + 1 WHERE id = $1;
```

Two-key form: `pg_advisory_lock(namespace, entity_id)` — useful for (table_oid, row_id).

### Advantages over table-based flags
- Faster (in-memory)
- Auto-cleaned on session/transaction end
- No VACUUM needed
- No stale locks from crashed processes

## Isolation Levels

| Level | Non-repeatable Read | Phantom Read | Serialization Anomaly |
|-------|--------------------|--------------|-----------------------|
| READ COMMITTED (default) | Possible | Possible | Possible |
| REPEATABLE READ | No | No* | Possible |
| SERIALIZABLE | No | No | No |

*PG's REPEATABLE READ = Snapshot Isolation (stronger than SQL standard).

### READ COMMITTED (default)

Each statement sees a fresh snapshot. UPDATE/DELETE re-check conditions after lock wait.
```python
async with conn.transaction():  # default isolation
    ...
```

### REPEATABLE READ

All statements see same snapshot (as of transaction start). Write conflicts raise error.
```python
async with conn.transaction(isolation="repeatable_read"):
    ...
# asyncpg.SerializationError on write conflict
```

### SERIALIZABLE

Guarantees serial execution order. Uses predicate locks. Highest overhead.
```python
async with conn.transaction(isolation="serializable"):
    ...
# Must retry on asyncpg.SerializationError (40001)
```

### Retry pattern for serialization failures

```python
for attempt in range(MAX_RETRIES):
    async with pool.acquire() as conn:
        try:
            async with conn.transaction(isolation="serializable"):
                # ... all reads and writes ...
                return
        except asyncpg.SerializationError:
            if attempt == MAX_RETRIES - 1:
                raise
            continue  # retry ENTIRE transaction
```

**Key rules:**
- SQLSTATE `40001` = always retry the **complete** transaction (re-read everything)
- In REPEATABLE READ, only write transactions fail
- In SERIALIZABLE, even read-only transactions can fail if part of a dependency cycle

## Deadlock Prevention

### How deadlocks happen

```
Transaction A: locks row 1, then tries to lock row 2
Transaction B: locks row 2, then tries to lock row 1
→ DEADLOCK (detected after deadlock_timeout, one is aborted)
```

### Prevention patterns

**1. Consistent lock ordering (most important):**

```python
async def transfer(conn, id_a: int, id_b: int, amount: int):
    first, second = sorted([id_a, id_b])
    await conn.execute("SELECT 1 FROM accounts WHERE id = $1 FOR UPDATE", first)
    await conn.execute("SELECT 1 FROM accounts WHERE id = $1 FOR UPDATE", second)
    # ... safe to update both ...
```

**2. Single-statement operations (atomic lock acquisition):**

```sql
UPDATE accounts SET balance = CASE
    WHEN id = $1 THEN balance - $3
    WHEN id = $2 THEN balance + $3
END WHERE id IN ($1, $2);
```

**3. Short transactions** — external calls OUTSIDE transaction.

**4. SKIP LOCKED** — workers never block each other.

**5. Reduce lock scope** — `FOR NO KEY UPDATE` instead of `FOR UPDATE` when not changing key columns.

### Diagnostic

```sql
SELECT * FROM pg_stat_database WHERE deadlocks > 0;
```

Configure: `log_lock_waits = on`, `deadlock_timeout = '1s'`.

## Optimistic Concurrency

### Version column pattern

```sql
CREATE TABLE contacts (
    id bigint PRIMARY KEY,
    name text,
    version integer NOT NULL DEFAULT 1
);

-- Compare-and-swap
UPDATE contacts SET name = $2, version = version + 1
WHERE id = $1 AND version = $3
RETURNING version;
```

```python
result = await pool.fetchval(
    "UPDATE contacts SET name = $2, version = version + 1 WHERE id = $1 AND version = $3 RETURNING version",
    contact_id, new_name, expected_version,
)
if result is None:
    raise StaleDataError(f"Contact {contact_id} was modified concurrently")
```

### When to use which

| Approach | Best for |
|----------|----------|
| Optimistic (version column) | Low contention, long read-think-write cycles (web forms) |
| Pessimistic (`FOR UPDATE`) | High contention, short transactions |
| SKIP LOCKED | Queue/worker patterns |
