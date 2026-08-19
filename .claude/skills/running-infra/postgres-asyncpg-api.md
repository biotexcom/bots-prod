# asyncpg API Reference

## Contents

- [Pool Creation and Lifecycle](#pool-creation-and-lifecycle)
- [CRUD Operations](#crud-operations)

Baseline: asyncpg 0.31 (Python 3.9–3.14, PostgreSQL 9.5–18). Since 0.30 asyncpg ships inline
type hints — `Pool` / `Connection` / `Record` type-check without the `asyncpg-stubs` package
(drop it from dev deps if pinned). See `postgres-pg18-whats-new.md` for the full client changelog.

## Pool Creation and Lifecycle

```python
import asyncpg
import json

pool = await asyncpg.create_pool(
    dsn="postgresql://user:pass@localhost:5432/mydb",
    min_size=2,          # pre-created connections (0 = fully lazy)
    max_size=10,         # hard ceiling
    max_queries=50000,   # queries per connection before replacement
    max_inactive_connection_lifetime=300,  # seconds before idle close (0 = disable)
    command_timeout=60,  # per-query timeout in seconds
    init=_init_connection,  # called once per new connection (codec registration)
    # statement_cache_size=0,  # set to 0 ONLY for PgBouncer transaction mode
)

# Always close on shutdown
await pool.close()       # graceful: waits for connections to release
# pool.terminate()       # immediate: kills all connections
```

### Pool `init` callback — JSONB codec registration

```python
async def _init_connection(conn: asyncpg.Connection) -> None:
    """Called once when each connection is first created."""
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog",
    )
    await conn.set_type_codec(
        "json", encoder=json.dumps, decoder=json.loads, schema="pg_catalog",
    )
```

Without this, JSONB columns return `str` (not `dict`/`list`).

### Pool sizing guidelines

| Workload | min_size | max_size |
|----------|----------|----------|
| Low-traffic bot | 2 | 5-10 |
| Web API (moderate) | 5 | 20 |
| Background worker | 1-2 | 5 |
| Testing | 1-2 | 5 |

**Critical**: `sum(max_size across all processes) <= max_connections` (default 100).

## CRUD Operations

### Pool shortcut methods

Pool methods acquire/release a connection automatically:

```python
# Multiple rows
rows = await pool.fetch("SELECT * FROM contacts WHERE manager_id = $1", mgr_id)

# Single row (or None)
row = await pool.fetchrow("SELECT * FROM contacts WHERE id = $1", contact_id)

# Single value (column=0 by default)
count = await pool.fetchval("SELECT count(*) FROM contacts WHERE active = true")

# DML/DDL — returns status string ("INSERT 0 1", "UPDATE 3", etc.)
status = await pool.execute(
    "UPDATE contacts SET status = $1 WHERE id = $2", "called", contact_id,
)

# Same query, many param sets — runs in one implicit transaction, returns nothing
await pool.executemany(
    "INSERT INTO contacts (name, city) VALUES ($1, $2)",
    [("Alice", "Tashkent"), ("Bob", "Moscow")],
)

# Same, but RETURN each statement's rows (asyncpg 0.30+) — use when you need RETURNING
rows = await pool.fetchmany(
    "INSERT INTO contacts (name, city) VALUES ($1, $2) RETURNING id",
    [("Alice", "Tashkent"), ("Bob", "Moscow")],
)
ids = [r["id"] for r in rows]
```

`executemany()` returns `None`; reach for `fetchmany()` (asyncpg 0.30+) whenever the batch needs
RETURNING output. For very large loads `copy_records_to_table()` is still fastest (no RETURNING).

### Explicit connection acquisition

Use when you need multiple operations on the same connection (transactions, prepared statements):

```python
async with pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute("UPDATE accounts SET balance = balance - $1 WHERE id = $2", 100, from_id)
        await conn.execute("UPDATE accounts SET balance = balance + $1 WHERE id = $2", 100, to_id)
```

### Parameter binding

asyncpg uses PostgreSQL native positional parameters `$1`, `$2`, etc.:

```python
# Single parameter
row = await pool.fetchrow("SELECT * FROM users WHERE id = $1", user_id)

# Multiple parameters
row = await pool.fetchrow(
    "SELECT * FROM users WHERE name = $1 AND age > $2", name, min_age,
)

# Array parameter (= ANY for batch lookups)
rows = await pool.fetch(
    "SELECT * FROM users WHERE id = ANY($1::bigint[])", [1, 2, 3],
)

# INSERT RETURNING
row = await pool.fetchrow(
    "INSERT INTO users (name, email) VALUES ($1, $2) RETURNING id, created_at",
    name, email,
)

# Calling SQL functions
result = await pool.fetchval("SELECT call_bot.assign_batch($1, $2, $3)", mgr_id, offset, size)
```

### Record API

`asyncpg.Record` is a read-only tuple/dict hybrid (C implementation):

```python
row = await pool.fetchrow("SELECT id, name, age FROM users WHERE id = $1", 1)

row["name"]           # "Alice" — access by name
row[0]                # 1 — access by index
row.get("email", None)  # safe access with default
dict(row)             # {"id": 1, "name": "Alice", "age": 30}
len(row)              # 3
"name" in row         # True

# Iteration
for key in row.keys(): ...
for val in row.values(): ...
for key, val in row.items(): ...
```

### Record to Pydantic model

```python
row = await pool.fetchrow("SELECT id, name, city FROM contacts WHERE id = $1", cid)
if row:
    contact = Contact(**dict(row))

# Multiple rows
rows = await pool.fetch("SELECT id, name, city FROM contacts")
contacts = [Contact(**dict(r)) for r in rows]
```
