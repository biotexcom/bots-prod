# Batch updates, CTEs, window functions and SKIP LOCKED

## Contents

- [Batch UPDATE](#batch-update)
- [CTEs (WITH queries)](#ctes-with-queries)
- [Window Functions](#window-functions)
- [SKIP LOCKED](#skip-locked)

## Batch UPDATE

### UPDATE FROM UNNEST

```python
ids = [1, 2, 3]
names = ["Alice", "Bob", "Charlie"]
cities = ["Tashkent", "Moscow", "Almaty"]
await pool.execute(
    """UPDATE contacts AS c SET name = v.name, city = v.city
       FROM unnest($1::bigint[], $2::text[], $3::text[]) AS v(id, name, city)
       WHERE c.id = v.id""",
    ids, names, cities,
)
```

### Skip no-op updates

```sql
UPDATE contacts AS c SET disposition = v.disposition, updated_at = now()
FROM unnest($1::bigint[], $2::text[]) AS v(id, disposition)
WHERE c.id = v.id AND c.disposition IS DISTINCT FROM v.disposition;
```

## CTEs (WITH queries)

### Basic CTE

```sql
WITH active AS (
    SELECT id, name, manager_id FROM contacts WHERE status IS NULL
)
SELECT m.name AS manager, count(*) AS pending
FROM active JOIN managers m ON m.id = active.manager_id
GROUP BY m.name;
```

### MATERIALIZED vs NOT MATERIALIZED (PG12+)

Since PG12, CTEs referenced once are inlined by default (optimizer pushes predicates into them).

```sql
-- Force materialization (expensive CTE referenced multiple times)
WITH MATERIALIZED expensive AS (
    SELECT customer_id, count(*), sum(amount) FROM orders GROUP BY customer_id
)
SELECT * FROM expensive e1 JOIN expensive e2 ON ...;

-- Force inlining (override multi-reference materialization)
WITH NOT MATERIALIZED cte AS (...)
SELECT * FROM cte WHERE x = $1;
```

### Writable CTEs

```sql
-- Move rows between tables atomically
WITH moved AS (
    DELETE FROM contacts WHERE status = 'DEAD' RETURNING *
)
INSERT INTO contacts_trash (id, name, trash_reason)
SELECT id, name, 'DEAD_NUMBER' FROM moved;
```

### Recursive CTEs

```sql
WITH RECURSIVE tree AS (
    SELECT id, name, parent_id, 1 AS depth FROM employees WHERE parent_id IS NULL
    UNION ALL
    SELECT e.id, e.name, e.parent_id, t.depth + 1
    FROM employees e JOIN tree t ON e.parent_id = t.id
)
SELECT * FROM tree ORDER BY depth, name;
```

## Window Functions

### Common functions

```sql
SELECT name, city, calls_made,
    ROW_NUMBER() OVER (ORDER BY calls_made DESC) AS rank_num,
    RANK() OVER (ORDER BY calls_made DESC) AS rank_with_ties,
    LAG(calls_made, 1) OVER (ORDER BY created_at) AS prev_calls,
    SUM(calls_made) OVER (ORDER BY created_at) AS running_total
FROM contacts;
```

### Top-N per group

```sql
SELECT * FROM (
    SELECT name, city, calls_made,
        ROW_NUMBER() OVER (PARTITION BY city ORDER BY calls_made DESC) AS rn
    FROM contacts
) ranked WHERE rn <= 3;
```

### Named window

```sql
SELECT name, SUM(calls) OVER w, AVG(calls) OVER w, RANK() OVER w
FROM contacts
WINDOW w AS (PARTITION BY city ORDER BY calls DESC);
```

### Frame gotcha

With `ORDER BY`, default frame is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` — `LAST_VALUE()` only sees up to current row. Fix:

```sql
LAST_VALUE(name) OVER (ORDER BY calls ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)
```

## SKIP LOCKED

### Single-statement job claim

```sql
UPDATE job_queue SET status = 'running', worker_id = $1, started_at = now()
WHERE id = (
    SELECT id FROM job_queue WHERE status = 'pending'
    ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1
) RETURNING id, payload;
```

### Batch claim

```sql
UPDATE job_queue SET status = 'running', worker_id = $1
WHERE id = ANY(
    SELECT id FROM job_queue WHERE status = 'pending'
    ORDER BY priority DESC, created_at FOR UPDATE SKIP LOCKED LIMIT 10
) RETURNING id, payload;
```

**Critical index**: `CREATE INDEX idx ON job_queue (created_at) WHERE status = 'pending';`
