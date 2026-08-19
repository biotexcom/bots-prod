# What's New — PostgreSQL 18 + recent asyncpg

## Contents

- [PostgreSQL 18 — developer-facing wins](#postgresql-18-developer-facing-wins)
- [asyncpg — changes since 0.29](#asyncpg-changes-since-029)

Version baseline for this skill. PostgreSQL 18.0 shipped 2025-09-25; 18.4 is the current
stable point release (July 2026). PG19 is in beta (Beta 1: 2026-06-04) — not for production.
This file collects the PG18 changes that alter the advice in the other reference files, plus
the asyncpg client changes since 0.29.

## PostgreSQL 18 — developer-facing wins

### `uuidv7()` / `uuidv4()` — native time-ordered UUIDs
```sql
CREATE TABLE events (
    id uuid PRIMARY KEY DEFAULT uuidv7(),   -- time-ordered: no B-tree fragmentation
    created_at timestamptz NOT NULL DEFAULT now()
);
```
`uuidv7()` embeds a millisecond timestamp, so new rows append to the right of the B-tree like
a serial does — you get UUID's global uniqueness without the write amplification of random
`uuidv4()`. `uuidv4()` is now a spelled-out alias for `gen_random_uuid()`. Prefer `bigint
GENERATED ALWAYS AS IDENTITY` for single-DB tables; reach for `uuidv7()` when IDs are generated
across services or must be unguessable. Pre-18 you emulated this with an extension — now it's core.

### Virtual generated columns are the DEFAULT
```sql
-- PG18: computed on READ, stored nowhere (zero write cost, zero disk)
ALTER TABLE orders ADD COLUMN total numeric GENERATED ALWAYS AS (qty * unit_price);

-- Must say STORED when something reads it through an index (e.g. FTS tsvector)
ALTER TABLE articles ADD COLUMN search_vector tsvector
    GENERATED ALWAYS AS (to_tsvector('english', body)) STORED;
```
Before PG18, `GENERATED ALWAYS AS (...)` implied `STORED`. Now the default is `VIRTUAL`.
Gotcha: **you cannot build a normal index on a virtual column** — index the underlying
expression, or make the column `STORED`. Any FTS / trigram / expression-index pattern that
relies on a generated column MUST keep the explicit `STORED`.

### `RETURNING` can see OLD and NEW
```sql
-- See the value you overwrote AND the value you wrote, in one round-trip
UPDATE accounts SET balance = balance - $2
WHERE id = $1
RETURNING old.balance AS was, new.balance AS now;

-- UPSERT: tell insert from update without the xmax hack
INSERT INTO contacts (phone, name) VALUES ($1, $2)
ON CONFLICT (phone) DO UPDATE SET name = EXCLUDED.name
RETURNING new.id, (old.phone IS NULL) AS was_inserted;
```
Works on INSERT (incl. `ON CONFLICT`), UPDATE, DELETE, MERGE. Replaces the `(xmax = 0)`
insert-vs-update trick (still valid, but `old`/`new` is clearer). Unqualified column names in
RETURNING keep their historic meaning (NEW for INSERT/UPDATE, OLD for DELETE).

### `NOT NULL ... NOT VALID` — add NOT NULL without a full-table scan
```sql
-- PG18: instant, validates lazily
ALTER TABLE orders ADD CONSTRAINT nn_status NOT NULL status NOT VALID;
ALTER TABLE orders VALIDATE CONSTRAINT nn_status;   -- ShareUpdateExclusiveLock, non-blocking
```
Pre-18 the safe path was the `CHECK (col IS NOT NULL) NOT VALID` → `VALIDATE` workaround
(still works). PG18 makes real `NOT NULL` constraints two-step and online.

### B-tree skip scan
A multicolumn index `(a, b)` can now serve `WHERE b = $1` (no `a` predicate) by skipping across
distinct `a` values instead of scanning the whole index. Payoff scales with how FEW distinct
leading-column values there are — so order composite indexes low-cardinality-first when you know
some queries will omit the leading column. It does NOT retire the leftmost-prefix rule: a
purpose-built index still wins; skip scan just salvages the case you forgot.

### Temporal / range constraints
```sql
-- No two rows share a room with overlapping validity periods
CREATE TABLE bookings (
    room_id bigint,
    during  tstzrange NOT NULL,
    PRIMARY KEY (room_id, during WITHOUT OVERLAPS)
);
-- FK can reference a period with range containment (not equality)
ALTER TABLE booking_lines ADD FOREIGN KEY (room_id, PERIOD during)
    REFERENCES bookings (room_id, PERIOD during);
```
Needs a GiST-indexable range/multirange type and the `btree_gist` extension for the scalar part.

### Asynchronous I/O (AIO)
`io_method` selects the read subsystem: `worker` (default, all platforms) or `io_uring`
(Linux 5.1+). Speeds sequential scans, bitmap heap scans, and VACUUM — up to ~3x on I/O-bound
scans. Inspect in-flight I/O via the new `pg_aios` view. Tuning knobs: `io_combine_limit`,
`io_max_combine_limit`, `io_workers`. Leave defaults unless a scan-heavy workload is I/O-bound.

### OAuth 2.0 authentication
`oauth` is now a `pg_hba.conf` method — bearer tokens from an external issuer instead of shared
long-lived passwords. Client connstrings carry `oauth_issuer` / `oauth_client_id` (interactive)
or `oauth_token` (apps). Relevant for managed / SSO fleets; local dev keeps `scram-sha-256`.

### `pg_upgrade` quality-of-life
Preserves planner statistics into the new cluster (no post-upgrade `ANALYZE` stall), `--jobs`
parallelizes pre-upgrade checks, and `--swap` exchanges directories instead of copying (fastest
cutover). See `postgres-docker.md` for the matching Docker-image data-directory change that
makes these upgrades work in containers.

### Data checksums ON by default
`initdb` enables data checksums by default in PG18 (was opt-in `--data-checksums`). Overhead is
typically <2%. Disable with `--no-data-checksums`. `pg_upgrade` refuses to run unless source and
target clusters AGREE on checksums — upgrading a pre-18 cluster (no checksums) into a fresh PG18
means either init the new cluster with `--no-data-checksums` or enable checksums on the old one first.

### MD5 password auth deprecated
`md5` in `pg_hba.conf` is formally deprecated in PG18 (removal targeted for a future release).
Use `scram-sha-256` everywhere. See `postgres-security.md`.

## asyncpg — changes since 0.29

| Version | Date | What changed |
|---------|------|--------------|
| 0.30.0 | 2024-10 | PostgreSQL 17 support; **ships type hints** (drop `asyncpg-stubs`); new **`fetchmany()`** (execute-many that RETURNS rows); `sslnegotiation` param (direct TLS, PG17+); GSSAPI/SSPI auth; builds on Cython 3 |
| 0.31.0 | 2025-11 | Python 3.14 support incl. **experimental free-threading / subinterpreters**; connection service-file support; faster type introspection; dropped Python 3.8 |

Supported range: Python 3.9–3.14, PostgreSQL 9.5–18.

### `fetchmany()` — executemany, but with RETURNING
```python
# Insert many rows AND get their generated ids back — impossible with executemany()
rows = await conn.fetchmany(
    "INSERT INTO contacts (name, city) VALUES ($1, $2) RETURNING id",
    [("Alice", "Tashkent"), ("Bob", "Moscow")],
)
ids = [r["id"] for r in rows]
```
`executemany()` still returns nothing — use it for fire-and-forget bulk DML. Reach for
`fetchmany()` when you need each statement's RETURNING output. For very large loads,
`copy_records_to_table()` is still fastest (but no RETURNING / ON CONFLICT).

### Type hints are built in
asyncpg 0.30+ ships inline type hints, so `Pool`, `Connection`, `Record` type-check without the
third-party `asyncpg-stubs` package. Remove `asyncpg-stubs` from dev deps if it's still pinned.
