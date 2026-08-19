# PostgreSQL Security

## Contents

- [SQL Injection Prevention](#sql-injection-prevention)
- [Roles and Permissions](#roles-and-permissions)
- [pg_hba.conf](#pg-hbaconf)
- [SSL Connections](#ssl-connections)
- [Row-Level Security (RLS)](#row-level-security-rls)

## SQL Injection Prevention

### The golden rule: NEVER interpolate — always `$1` parameters

asyncpg sends query and parameters in **separate protocol messages**. SQL injection is structurally impossible with parameterized queries.

```python
# SAFE — parameters sent separately
await pool.fetch("SELECT * FROM contacts WHERE id = $1", contact_id)
await pool.fetch("SELECT * FROM contacts WHERE id = ANY($1::bigint[])", ids)
await pool.execute(
    "INSERT INTO contacts (name, city) VALUES ($1, $2)", name, city,
)

# VULNERABLE — never do any of these
await pool.fetch(f"SELECT * FROM contacts WHERE id = {contact_id}")
await pool.fetch("SELECT * FROM contacts WHERE id = " + str(contact_id))
await pool.fetch("SELECT * FROM contacts WHERE id = %s" % contact_id)
await pool.fetch("SELECT * FROM contacts WHERE id = {}".format(contact_id))
```

### Dynamic identifiers (table/column names)

`$1` only works for **values**, not identifiers. For dynamic table/column names, use a whitelist:

```python
_ALLOWED_SORT_COLUMNS = frozenset({"name", "city", "created_at", "last_call_status"})

def _validate_column(column: str) -> str:
    if column not in _ALLOWED_SORT_COLUMNS:
        raise ValueError(f"Invalid sort column: {column}")
    return column

# Safe — value is from the whitelist, not user input
col = _validate_column(user_requested_column)
await pool.fetch(f"SELECT * FROM contacts ORDER BY {col}")
```

### Dynamic schema with whitelist

```python
_ALLOWED_SCHEMAS = frozenset({"call_bot", "visa_bot", "public"})

def _build_query(schema: str) -> str:
    if schema not in _ALLOWED_SCHEMAS:
        raise ValueError(f"Invalid schema: {schema}")
    return f"SELECT * FROM {schema}.contacts WHERE id = $1"
```

## Roles and Permissions

### Principle of least privilege

```sql
-- Application role (LOGIN = can connect)
CREATE ROLE app_user LOGIN PASSWORD 'strong_password';

-- Grant schema access
GRANT USAGE ON SCHEMA call_bot TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA call_bot TO app_user;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA call_bot TO app_user;

-- Apply to future tables (created by migration role)
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA call_bot
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_user;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA call_bot
    GRANT USAGE ON SEQUENCES TO app_user;

-- Revoke public schema defaults
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON DATABASE mydb FROM PUBLIC;
```

### Function permissions

```sql
-- SECURITY DEFINER runs as function owner (elevated privileges)
CREATE FUNCTION call_bot.assign_batch(p_manager_id bigint, p_batch_size int, p_offset int)
RETURNS SETOF bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = call_bot, public
AS $$ ... $$;

GRANT EXECUTE ON FUNCTION call_bot.assign_batch(bigint, int, int) TO app_user;
REVOKE EXECUTE ON FUNCTION call_bot.assign_batch(bigint, int, int) FROM PUBLIC;
```

## pg_hba.conf

### Authentication methods

| Method | Description | Use |
|--------|-------------|-----|
| `trust` | No password | Local dev ONLY. Never production |
| `peer` | OS username = PG role | Unix socket (local dev, init scripts) |
| `scram-sha-256` | SCRAM hashed password | **Recommended for all password auth** |
| `md5` | MD5 hashed | **Deprecated in PG18** (removal targeted for a future release) — migrate to `scram-sha-256` |
| `oauth` | OAuth 2.0 bearer token (PG18) | SSO / managed fleets — no shared long-lived passwords; client uses `oauth_issuer`/`oauth_client_id` or `oauth_token` |
| `cert` | Client SSL certificate | High-security environments |
| `reject` | Always deny | Explicitly block specific users/networks |

### Development configuration

```
# TYPE    DATABASE    USER    ADDRESS         METHOD
local     all         all                     trust
host      all         all     127.0.0.1/32    trust
host      all         all     ::1/128         trust
```

### Production configuration

```
# TYPE    DATABASE    USER          ADDRESS         METHOD
local     all         postgres                      peer
host      all         postgres      0.0.0.0/0       reject
hostssl   mydb        app_user      172.20.0.0/16   scram-sha-256
host      mydb        app_migrator  127.0.0.1/32    scram-sha-256
host      all         all           0.0.0.0/0       reject
```

### Docker configuration

```
# TYPE    DATABASE    USER    ADDRESS         METHOD
local     all         all                     trust
host      all         all     172.16.0.0/12   scram-sha-256
host      all         all     0.0.0.0/0       reject
```

## SSL Connections

| sslmode | Encrypts? | Verifies Cert? | Use |
|---------|-----------|---------------|-----|
| `disable` | No | No | Never in production |
| `prefer` | If available | No | Default, not secure (MITM possible) |
| `require` | Yes | No | Encrypted, no identity verification |
| `verify-ca` | Yes | Yes | Ensures cert from trusted CA |
| `verify-full` | Yes | Yes + hostname | **Most secure** |

### When SSL matters
- **Same Docker network**: SSL optional (traffic within virtual network)
- **Same host (localhost)**: Unnecessary
- **Cross-network / Internet**: Always `sslmode=verify-full` minimum
- **Managed cloud**: Always `sslmode=require` or higher

### asyncpg with SSL

```python
# Docker internal — no SSL
pool = await asyncpg.create_pool(dsn=dsn, ssl=False)

# Managed Postgres — require encryption
pool = await asyncpg.create_pool(dsn=dsn, ssl="require")

# Verify CA
import ssl
ctx = ssl.create_default_context(cafile="/path/to/ca.crt")
pool = await asyncpg.create_pool(dsn=dsn, ssl=ctx)
```

## Row-Level Security (RLS)

### Performance: the `(SELECT ...)` wrapper

```sql
-- BAD: function called per-row (1M rows = 1M calls)
CREATE POLICY bad ON contacts
    USING (manager_id = current_setting('app.manager_id')::bigint);

-- GOOD: subselect evaluated once, result reused
CREATE POLICY good ON contacts
    USING (manager_id = (SELECT current_setting('app.manager_id')::bigint));
```

### When RLS vs application-level auth

| Use RLS | Use application-level |
|---------|----------------------|
| Multi-tenant shared tables | Single-tenant app |
| Defense-in-depth required | App already filters queries |
| Multiple apps access same DB | Performance critical |
