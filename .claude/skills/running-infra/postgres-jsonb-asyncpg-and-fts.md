# JSONB through asyncpg, and full-text search

## Contents

- [asyncpg + JSONB](#asyncpg-jsonb)
- [Full-Text Search](#full-text-search)

## asyncpg + JSONB

Default returns `str`. Register codec for automatic `dict`/`list` conversion:

```python
async def _init_connection(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec(
        "jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog",
    )

pool = await asyncpg.create_pool(dsn, init=_init_connection)
```

For faster encoding, use `orjson`:
```python
import orjson
await conn.set_type_codec(
    "jsonb",
    encoder=lambda v: orjson.dumps(v).decode(),
    decoder=orjson.loads,
    schema="pg_catalog",
)
```

---

## Full-Text Search

### tsvector / tsquery

```sql
-- to_tsvector: text → searchable tokens (stemmed, stop words removed)
SELECT to_tsvector('english', 'The quick brown foxes');
-- → 'brown':3 'fox':4 'quick':2

-- to_tsquery: search query with boolean operators
SELECT to_tsquery('english', 'fox & dog');        -- AND
SELECT to_tsquery('english', 'fox | cat');        -- OR
SELECT to_tsquery('english', 'fox & !cat');       -- NOT
SELECT to_tsquery('english', 'quick <-> fox');    -- phrase (adjacent)
SELECT to_tsquery('english', 'post:*');           -- prefix match

-- plainto_tsquery: simple text → AND query (no special syntax)
SELECT plainto_tsquery('english', 'quick brown fox');
-- → 'quick' & 'brown' & 'fox'

-- websearch_to_tsquery: Google-like syntax (PG11+)
SELECT websearch_to_tsquery('english', '"quick fox" -lazy');
-- → 'quick' <-> 'fox' & !'lazi'

-- Match operator
SELECT * FROM articles WHERE to_tsvector('english', body) @@ to_tsquery('english', 'search');
```

### GIN Indexes for FTS

**Expression index:**
```sql
CREATE INDEX idx ON articles USING GIN (to_tsvector('english', body));
-- Query MUST use same config ('english') as index
```

**Generated column (recommended):**
```sql
ALTER TABLE articles ADD COLUMN search_vector tsvector
    GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(body, '')), 'B')
    ) STORED;

CREATE INDEX idx ON articles USING GIN (search_vector);
```

`STORED` is **mandatory** here: PG18 makes generated columns `VIRTUAL` by default, and a virtual
column cannot be indexed. Omit it and the GIN index creation fails.

### Ranking

```sql
SELECT title, ts_rank(search_vector, query) AS rank
FROM articles, to_tsquery('english', 'postgresql & search') query
WHERE search_vector @@ query
ORDER BY rank DESC LIMIT 20;
```

`ts_rank_cd()` considers proximity of matching lexemes (cover density ranking).

### Language configurations

- `'simple'` — no stemming, no stop words (identifiers, codes)
- `'english'` — English stemmer + stop words
- `'russian'` — Russian stemmer

### Trigram search (`pg_trgm`)

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Similarity (0.0 to 1.0)
SELECT similarity('word', 'words');  -- → 0.57

-- Fuzzy matching
CREATE INDEX idx ON contacts USING GIN (name gin_trgm_ops);
SELECT * FROM contacts WHERE name % 'Aleksander';  -- finds Alexander, Aleksandr, etc.

-- ILIKE with index support
SELECT * FROM contacts WHERE name ILIKE '%alex%';  -- uses trigram index!
```

### FTS vs Trigram

| Feature | Full-Text Search | pg_trgm |
|---------|-----------------|---------|
| Stemming | Yes | No |
| Typo tolerance | No | Yes |
| LIKE/ILIKE acceleration | No | Yes |
| Phrase search | Yes | No |
| Best for | Document search | Names, autocomplete |
