# PostgreSQL Query Patterns

## Contents

- [N+1 Prevention](#n1-prevention)
- [Keyset Pagination](#keyset-pagination)
- [UPSERT](#upsert)
- [Batch Inserts](#batch-inserts)

## N+1 Prevention

### JOIN — related data for all rows

```sql
SELECT c.id, c.name, p.phone, p.country_code
FROM contacts c
JOIN contact_phones p ON p.contact_id = c.id
WHERE c.manager_id = $1;
```

Drawback: duplicates parent rows (one per child). Client must deduplicate.

### `= ANY(array[])` — batch lookup by IDs

```sql
SELECT * FROM contact_phones WHERE contact_id = ANY($1::bigint[]);
```

One parameter regardless of array size. Cacheable plan. Best when you already have a list of IDs.

### Preserve array ordering with UNNEST

```sql
SELECT c.*
FROM unnest($1::bigint[]) WITH ORDINALITY AS t(id, ord)
JOIN contacts c ON c.id = t.id
ORDER BY t.ord;
```

### Anti-pattern: query in a loop

```python
# BAD: N+1 — 101 round-trips for 100 contacts
for contact in contacts:
    phones = await pool.fetch("SELECT * FROM phones WHERE contact_id = $1", contact.id)
```

## Keyset Pagination

```sql
-- First page
SELECT * FROM contacts ORDER BY id LIMIT 20;

-- Next pages (use last row's id as cursor)
SELECT * FROM contacts WHERE id > $1 ORDER BY id LIMIT 20;
```

Constant performance regardless of depth. OFFSET scans and discards rows, degrading linearly.

### Composite keyset (multi-column sort)

```sql
SELECT * FROM contacts
WHERE (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Requires composite index: `CREATE INDEX idx ON contacts (created_at DESC, id DESC)`.

### Limitations
- Cannot jump to arbitrary page N
- Sort key should be immutable between pages
- Client must track cursor (last seen values)

## UPSERT

### Basic — insert or update

```sql
INSERT INTO managers (telegram_id, name, role)
VALUES ($1, $2, $3)
ON CONFLICT (telegram_id)
DO UPDATE SET name = EXCLUDED.name, role = EXCLUDED.role;
```

`EXCLUDED` = pseudo-table with proposed INSERT values.

### Skip duplicates

```sql
INSERT INTO contacts (phone, name) VALUES ($1, $2)
ON CONFLICT (phone) DO NOTHING
RETURNING id;
-- Returns empty if conflict, returns id if inserted
```

### Conditional update (only if changed)

```sql
INSERT INTO contacts (id, name, city) VALUES ($1, $2, $3)
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, city = EXCLUDED.city
WHERE contacts.name IS DISTINCT FROM EXCLUDED.name
   OR contacts.city IS DISTINCT FROM EXCLUDED.city;
```

### Distinguish insert vs update

```sql
-- PG18: old/new aliases — clearer than the xmax trick
INSERT INTO contacts (phone, name) VALUES ($1, $2)
ON CONFLICT (phone) DO UPDATE SET name = EXCLUDED.name
RETURNING new.id, (old.phone IS NULL) AS inserted;
-- old.* is NULL for a fresh insert, populated for an update

-- Pre-18 (still valid): system column xmax
INSERT INTO contacts (phone, name) VALUES ($1, $2)
ON CONFLICT (phone) DO UPDATE SET name = EXCLUDED.name
RETURNING id, (xmax = 0) AS inserted;
-- xmax = 0 means new row (inserted), xmax != 0 means updated
```

### RETURNING old and new values (PG18)

```sql
-- See the overwritten value AND the written value in one round-trip
UPDATE accounts SET balance = balance - $2
WHERE id = $1
RETURNING old.balance AS was, new.balance AS now;
```

`old`/`new` aliases work on INSERT (incl. `ON CONFLICT`), UPDATE, DELETE, and MERGE. Unqualified
columns in RETURNING keep their historic meaning (NEW for INSERT/UPDATE, OLD for DELETE).

## Batch Inserts

### UNNEST — recommended for asyncpg

```python
names = ["Alice", "Bob", "Charlie"]
cities = ["Tashkent", "Moscow", "Almaty"]
await pool.execute(
    "INSERT INTO contacts (name, city) SELECT * FROM unnest($1::text[], $2::text[])",
    names, cities,
)
```

Single round-trip, one parameter per column (no 32K parameter limit). Supports RETURNING.

### Batch UPSERT with UNNEST

```sql
INSERT INTO contacts (phone, name, city)
SELECT * FROM unnest($1::text[], $2::text[], $3::text[])
ON CONFLICT (phone) DO UPDATE SET name = EXCLUDED.name, city = EXCLUDED.city;
```

### copy_records_to_table — fastest for bulk loads

```python
await conn.copy_records_to_table(
    "contacts", records=[("Alice", "Tashkent"), ("Bob", "Moscow")],
    columns=["name", "city"], schema_name="call_bot",
)
```

~5x faster than executemany. Cannot use RETURNING, ON CONFLICT, or DEFAULT.
