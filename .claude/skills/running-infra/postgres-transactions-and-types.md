# asyncpg transactions, bulk operations and type mapping

## Transactions

### Basic transaction

```python
async with pool.acquire() as conn:
    async with conn.transaction():
        await conn.execute("INSERT INTO t VALUES ($1)", 1)
        await conn.execute("INSERT INTO t VALUES ($1)", 2)
    # COMMIT on success, ROLLBACK on exception
```

### Isolation levels

```python
async with conn.transaction(isolation="read_committed"):   # default
    ...
async with conn.transaction(isolation="repeatable_read"):
    ...
async with conn.transaction(isolation="serializable"):      # requires retry on 40001
    ...
async with conn.transaction(readonly=True):                 # read-only
    ...
```

### Nested transactions (savepoints)

```python
async with conn.transaction():          # BEGIN
    await conn.execute("INSERT ...")
    try:
        async with conn.transaction():  # SAVEPOINT
            await conn.execute("INSERT ...")
            raise ValueError("oops")
    except ValueError:
        pass                            # ROLLBACK TO SAVEPOINT — only inner rolled back
    await conn.execute("INSERT ...")
# COMMIT — first and third inserts committed
```

### Serializable retry pattern

```python
for attempt in range(3):
    async with pool.acquire() as conn:
        try:
            async with conn.transaction(isolation="serializable"):
                # ... all reads and writes ...
                return
        except asyncpg.SerializationError:
            continue  # MUST retry ENTIRE transaction
raise RuntimeError("serialization failed after 3 retries")
```

## Bulk Operations

### copy_records_to_table — fastest bulk insert

```python
async with pool.acquire() as conn:
    await conn.copy_records_to_table(
        "contacts",
        records=[("Alice", "Tashkent"), ("Bob", "Moscow")],
        columns=["name", "city"],
        schema_name="call_bot",
    )
```

~5x faster than `executemany()` for large batches. Cannot use RETURNING, ON CONFLICT, or DEFAULT.

### Performance hierarchy

| Method | Speed | Use case |
|--------|-------|----------|
| `copy_records_to_table` | Fastest | Bulk load, no RETURNING needed |
| `execute` + UNNEST | ~2x executemany | Batch insert/upsert with RETURNING |
| `executemany` | Baseline | Moderate batches, simple API |
| Loop of `execute` | Slowest | Never do this |

## Type Mapping

| PostgreSQL | Python | Notes |
|-----------|--------|-------|
| `bool` | `bool` | |
| `smallint/integer/bigint` | `int` | |
| `float/double` | `float` | |
| `numeric/decimal` | `Decimal` | |
| `text/varchar/char` | `str` | |
| `bytea` | `bytes` | |
| `date` | `datetime.date` | |
| `timestamp` | `datetime.datetime` | Offset-naive |
| `timestamptz` | `datetime.datetime` | Offset-aware (UTC) |
| `interval` | `datetime.timedelta` | |
| `uuid` | `uuid.UUID` | |
| `json/jsonb` | **`str`** | Must register codec for dict! |
| `array` | `list` | Nested arrays = nested lists |
| `enum` | `str` | Enum label |
| `inet/cidr` | `ipaddress.*` | |
