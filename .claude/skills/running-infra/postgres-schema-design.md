# PostgreSQL Schema Design

## Contents

- [Data Types](#data-types)
- [Primary Keys](#primary-keys)
- [Constraints](#constraints)
- [Generated Columns](#generated-columns)
- [Schemas for Multi-Domain](#schemas-for-multi-domain)
- [Partitioning](#partitioning)
- [Identifiers](#identifiers)
- [Schema Migration Safety](#schema-migration-safety)

## Data Types

| Use | Correct | Incorrect | Why |
|-----|---------|-----------|-----|
| Integer ID | `bigint` | `int` | 9 quintillion vs 2.1 billion limit |
| Text fields | `text` | `varchar(n)` | Same performance, no artificial limit |
| Timestamps | `timestamptz` | `timestamp` | Always timezone-aware, no ambiguity |
| Money/decimals | `numeric(10,2)` | `float` | Exact decimal, no floating-point errors |
| True/false | `boolean` | `varchar(5)` | Type safety, 1 byte vs 6+ bytes |

## Primary Keys

**Recommended**: `bigint GENERATED ALWAYS AS IDENTITY`
```sql
CREATE TABLE contacts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
```

- Sequential, 8 bytes, SQL-standard
- `GENERATED ALWAYS` prevents manual ID insertion (use `OVERRIDING SYSTEM VALUE` if needed)
- Distributed / cross-service IDs → PG18 native `uuidv7()` (time-ordered, appends to the right
  of the B-tree like a serial, so no index fragmentation):
  ```sql
  CREATE TABLE events (id uuid PRIMARY KEY DEFAULT uuidv7());
  ```
  `uuidv4()` is now a spelled-out alias for `gen_random_uuid()`. Pre-18 needed an extension.
- Anti-pattern: random `uuidv4()` as PK on a large table (random insert position → B-tree
  fragmentation, cache misses, bloat). Use `uuidv7()` when you need a UUID; `bigint` identity otherwise.

## Constraints

```sql
-- NOT NULL
ALTER TABLE contacts ALTER COLUMN name SET NOT NULL;

-- UNIQUE
ALTER TABLE contacts ADD CONSTRAINT uq_email UNIQUE (email);

-- CHECK
ALTER TABLE contacts ADD CONSTRAINT chk_age CHECK (age >= 0 AND age <= 150);

-- FOREIGN KEY
ALTER TABLE contact_phones ADD CONSTRAINT fk_contact
    FOREIGN KEY (contact_id) REFERENCES contacts (id) ON DELETE CASCADE;

-- EXCLUSION (no overlapping ranges)
ALTER TABLE bookings ADD EXCLUDE USING GIST (room_id WITH =, during WITH &&);

-- TEMPORAL (PG18): period must not overlap for the same business key
CREATE TABLE bookings (
    room_id bigint,
    during  tstzrange NOT NULL,
    PRIMARY KEY (room_id, during WITHOUT OVERLAPS)   -- needs btree_gist for the scalar part
);
-- FK referencing a period by range containment (not equality)
ALTER TABLE booking_lines ADD FOREIGN KEY (room_id, PERIOD during)
    REFERENCES bookings (room_id, PERIOD during);
```

`WITHOUT OVERLAPS` / `PERIOD` (PG18) express valid-time uniqueness declaratively — cleaner than an
`EXCLUDE` constraint plus an application check.

**Always index FK columns** — PostgreSQL does NOT auto-create indexes on FKs. Unindexed FK = slow JOINs AND slow CASCADE deletes.

## Generated Columns

```sql
-- PG18: VIRTUAL by default — computed on read, zero storage, zero write cost
ALTER TABLE orders ADD COLUMN total numeric GENERATED ALWAYS AS (qty * unit_price);

-- STORED is required when an index must read the column (FTS tsvector, expression indexes)
ALTER TABLE articles ADD COLUMN search_vector tsvector
    GENERATED ALWAYS AS (to_tsvector('english', body)) STORED;
```

Pre-18, `GENERATED ALWAYS AS (...)` implied `STORED`; PG18 flipped the default to `VIRTUAL`.
You cannot index a virtual column — keep the explicit `STORED` on any generated column that
backs an index (see `postgres-jsonb-fts.md` for the FTS pattern).

## Schemas for Multi-Domain

```sql
CREATE SCHEMA IF NOT EXISTS call_bot;
CREATE SCHEMA IF NOT EXISTS visa_bot;

-- Set search_path for SQL functions
CREATE FUNCTION call_bot.assign_batch(...)
RETURNS SETOF bigint
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$ ... $$;
```

Schemas isolate domains in the same database. Each domain's tables, functions, and indexes live in their schema.

## Partitioning

Consider when table exceeds ~100M rows.

```sql
-- Range partitioning by date
CREATE TABLE events (
    id bigint GENERATED ALWAYS AS IDENTITY,
    created_at timestamptz NOT NULL,
    data jsonb
) PARTITION BY RANGE (created_at);

CREATE TABLE events_2025_01 PARTITION OF events
    FOR VALUES FROM ('2025-01-01') TO ('2025-02-01');
CREATE TABLE events_2025_02 PARTITION OF events
    FOR VALUES FROM ('2025-02-01') TO ('2025-03-01');

-- Drop old partition = instant (vs DELETE taking hours)
DROP TABLE events_2024_01;
```

Best for: time-series, audit logs, need to efficiently drop old data. Queries only scan relevant partitions.

## Identifiers

**Always `snake_case` without quotes.** Unquoted identifiers fold to lowercase automatically.

```sql
-- GOOD
CREATE TABLE contact_phones (contact_id bigint, phone text);

-- BAD: requires quotes forever, breaks tools/ORMs
CREATE TABLE "contactPhones" ("contactId" bigint, "Phone" text);
```

## Schema Migration Safety

### Safe operations (no/short locks)

```sql
-- Add nullable column (instant since PG11 with DEFAULT)
ALTER TABLE orders ADD COLUMN tracking_number text;
ALTER TABLE orders ADD COLUMN status text DEFAULT 'pending';

-- Create index without blocking writes
CREATE INDEX CONCURRENTLY idx_orders_status ON orders (status);

-- Add NOT NULL online (PG18): instant, validates lazily under a weak lock
ALTER TABLE orders ADD CONSTRAINT nn_status NOT NULL status NOT VALID;
ALTER TABLE orders VALIDATE CONSTRAINT nn_status;
-- Pre-18 fallback (still valid): CHECK (status IS NOT NULL) NOT VALID → VALIDATE

-- Add FK without scanning (two-step)
ALTER TABLE orders ADD CONSTRAINT fk_user
    FOREIGN KEY (user_id) REFERENCES users(id) NOT VALID;
ALTER TABLE orders VALIDATE CONSTRAINT fk_user;
```

### Unsafe operations (long locks on large tables)

- `CREATE INDEX` without `CONCURRENTLY` — blocks writes
- `ALTER TABLE ... SET NOT NULL` directly — scans entire table
- `ALTER TABLE ... ALTER COLUMN TYPE ...` — rewrites table
- Combining heavy DDL in one transaction

### Lock timeout for migrations

```sql
SET lock_timeout = '5s';
SET statement_timeout = '30s';
ALTER TABLE orders ADD COLUMN tracking text;
```

Without `lock_timeout`, a migration waiting for ACCESS EXCLUSIVE lock queues every subsequent query behind it.
