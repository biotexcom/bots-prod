# asyncpg error handling, Dishka DI, prepared statements and pool anti-patterns

## Contents

- [Error Handling](#error-handling)
- [Dishka DI Integration](#dishka-di-integration)
- [Prepared Statements](#prepared-statements)
- [Pool Anti-Patterns](#pool-anti-patterns)

## Error Handling

### Exception hierarchy (most common)

```
asyncpg.InterfaceError              — client-side API misuse
asyncpg.PostgresError               — all server-side errors
├── UniqueViolationError    (23505) — duplicate key
├── ForeignKeyViolationError(23503) — FK constraint
├── CheckViolationError     (23514) — CHECK constraint
├── NotNullViolationError   (23502) — NOT NULL constraint
├── SerializationError      (40001) — MUST retry transaction
├── DeadlockDetectedError   (40P01) — MUST retry transaction
├── PostgresConnectionError (08000) — connection lost
├── TooManyConnectionsError (53300) — server full
├── QueryCanceledError      (57014) — statement_timeout
├── UndefinedTableError     (42P01) — table doesn't exist
└── UndefinedColumnError    (42703) — column doesn't exist
asyncpg.OutdatedSchemaCacheError    — schema changed, retry query
```

### PostgresError attributes

```python
except asyncpg.UniqueViolationError as e:
    e.sqlstate          # "23505"
    e.message           # "duplicate key value violates..."
    e.detail            # "Key (email)=(dup@b.com) already exists."
    e.constraint_name   # "users_email_key"
    e.table_name        # "users"
    e.schema_name       # "call_bot"
```

### Retryable errors

```python
RETRYABLE = (
    asyncpg.SerializationError,          # 40001 — serialization failure
    asyncpg.DeadlockDetectedError,       # 40P01 — deadlock
    asyncpg.PostgresConnectionError,     # 08000 — connection lost
    asyncpg.InterfaceError,              # pool connection issues
)
```

### Repository error handling pattern

```python
async def insert_contact(self, name: str) -> int:
    try:
        return await self._pool.fetchval(
            "INSERT INTO contacts (name) VALUES ($1) RETURNING id", name,
        )
    except asyncpg.UniqueViolationError as e:
        raise DuplicateContactError(f"constraint={e.constraint_name}") from e
    except asyncpg.ForeignKeyViolationError as e:
        raise InvalidReferenceError(f"fk={e.constraint_name}") from e
```

## Dishka DI Integration

### APP-scope Pool provider

```python
from dishka import Provider, Scope, provide
from asyncpg import Pool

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

### REQUEST-scope Repository provider

```python
class ContactProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def get_repo(self, pool: Pool) -> AnyOf[ContactRepository, ContactReader, ContactWriter]:
        return ContactRepository(pool)
```

### Repository with Pool injection

```python
class ContactRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: Pool) -> None:
        self._pool = pool

    async def get_by_id(self, contact_id: int) -> Contact | None:
        row = await self._pool.fetchrow(
            "SELECT id, name, city FROM call_bot.contacts WHERE id = $1", contact_id,
        )
        return Contact(**dict(row)) if row else None
```

## Prepared Statements

asyncpg caches statements automatically (LRU, 100 per connection by default). Explicit `prepare()` is rarely needed.

```python
async with pool.acquire() as conn:
    stmt = await conn.prepare("SELECT * FROM users WHERE id = $1")
    row = await stmt.fetchrow(42)
    stmt.get_parameters()   # type info for $1
    stmt.get_attributes()   # result column info
```

Disable cache for PgBouncer transaction mode: `statement_cache_size=0`.

## Pool Anti-Patterns

- **Pool per request** — creates excess connections. One pool per process.
- **Not closing pool on shutdown** — connection leak. Always `close()` in `finally`/lifespan.
- **`acquire()` without `async with`** — connection leak on exception. Always use context manager.
- **Transactions on pool methods** — `pool.fetch()` acquires/releases per call. For transactions, `acquire()` first.
