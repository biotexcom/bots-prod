# JSONB & Full-Text Search

## Contents

- [JSONB Operators](#jsonb-operators)
- [JSONB Indexing](#jsonb-indexing)
- [JSONB Functions](#jsonb-functions)
- [When JSONB vs Normalized Tables](#when-jsonb-vs-normalized-tables)

## JSONB Operators

### Extraction

```sql
-> 'key'       -- get JSONB value (preserves type)
->> 'key'      -- get as text
#> '{a,b}'     -- extract at path (returns jsonb)
#>> '{a,b}'    -- extract at path (returns text)
-> 0           -- array index (0-based)
['a']['b']     -- subscript syntax (PG14+)
```

### Containment and existence

```sql
@>  -- left contains right?    '{"a":1,"b":2}' @> '{"b":2}'  → true
<@  -- left contained in right?
?   -- key exists at TOP level  '{"a":1}' ? 'a'  → true
?|  -- any key exists           '{"a":1}' ?| array['b','a']  → true
?&  -- all keys exist           '{"a":1,"b":2}' ?& array['a','b']  → true
```

**Note**: `?` only checks top level — `'{"foo":{"bar":"baz"}}'::jsonb ? 'bar'` is `false`.

### Mutation

```sql
||    -- merge objects / append arrays
- 'key'  -- delete key from object
- 1      -- delete array element by index
#- '{path}'  -- delete at path
```

### JSONPath (PG12+)

```sql
@?  -- does path return any item?
@@  -- path predicate check
```

## JSONB Indexing

### GIN default (`jsonb_ops`)

```sql
CREATE INDEX idx ON my_table USING GIN (data);
```

Supports: `@>`, `?`, `?|`, `?&`, `@?`, `@@`. Indexes every key and value. Larger but flexible.

### GIN path (`jsonb_path_ops`)

```sql
CREATE INDEX idx ON my_table USING GIN (data jsonb_path_ops);
```

Supports: `@>`, `@?`, `@@` **only** (NO `?`, `?|`, `?&`). 2-3x smaller index. Faster for containment queries.

### When to use which

| Query pattern | Index type |
|---------------|-----------|
| `data @> '{"status":"active"}'` | Either (path_ops is smaller) |
| `data ? 'email'` | jsonb_ops only |
| `data->>'name' = 'Alice'` | Expression B-tree |
| `(data->>'age')::int > 30` | Expression B-tree |

### Expression B-tree on specific JSONB path

```sql
CREATE INDEX idx ON users ((data->>'status'));
-- Query MUST exactly match: WHERE data->>'status' = 'active'

CREATE INDEX idx ON orders (((details->>'total')::numeric));
-- Query MUST match including cast: WHERE (details->>'total')::numeric > 100
```

### Partial GIN on specific key

```sql
CREATE INDEX idx ON my_table USING GIN ((data->'tags'));
-- Used by: WHERE data->'tags' ? 'python'
```

## JSONB Functions

```sql
jsonb_build_object('name', 'Alice', 'age', 30)  -- construct from pairs
jsonb_agg(jsonb_build_object('id', id, 'name', name))  -- aggregate to array
jsonb_each('{"a":1}')          -- expand to key-value rows (value as jsonb)
jsonb_each_text('{"a":1}')     -- expand to key-value rows (value as text)
jsonb_to_record('{"a":1}') AS x(a int)  -- convert to typed row
jsonb_to_recordset('[{...}]') AS x(...)  -- convert array to rows
jsonb_set('{"a":1}', '{a}', '42')  -- set value at path
jsonb_strip_nulls(obj)         -- remove null-valued keys (NOT array nulls)
jsonb_array_elements('[1,2]')  -- expand array to rows
jsonb_object_keys('{"a":1}')   -- top-level keys
jsonb_typeof(val)              -- type as text: string/number/boolean/null/array/object
```

## When JSONB vs Normalized Tables

**Use JSONB for:**
- Schema-less metadata (user preferences, feature flags)
- Variable attributes per row (product specs)
- Audit logs, event payloads (append-only)
- API response caching
- Rapid prototyping with evolving schema

**Use normalized tables for:**
- Fields in WHERE/JOIN/ORDER BY
- Fields needing FK constraints
- Fields needing UNIQUE constraints
- Range queries (dates, amounts)
- Frequently updated fields (JSONB update = full rewrite)

**Anti-pattern**: Using JSONB to avoid schema design. If you always query the same 3-5 keys, promote them to typed columns.

**Hybrid approach:**
```sql
CREATE TABLE contacts (
    id bigint PRIMARY KEY,
    name text NOT NULL,       -- always queried → typed column
    status text NOT NULL,     -- always filtered → typed column
    metadata jsonb DEFAULT '{}' -- variable data → JSONB
);
```
