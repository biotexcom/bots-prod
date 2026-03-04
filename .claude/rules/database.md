# Database (Supabase / Postgres)
Before writing SQL, schema, or queries, read the skill:
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` and relevant `references/`
## CRITICAL
1. **Indexes on all WHERE/JOIN/FK columns** — Postgres does NOT auto-create indexes on foreign keys
2. **Connection pooling** — use Supabase pooler (transaction/session mode), never direct connections
3. **Data types** — `bigint` not `int`, `text` not `varchar(n)`, `timestamptz` not `timestamp`, `numeric` not `float`
## HIGH
4. **RLS performance** — wrap in `(select auth.uid())`, not bare `auth.uid()` call
5. **N+1** — use JOIN or `= ANY(array[])`, never queries in a loop
6. **Keyset pagination** — `WHERE id > last_id LIMIT N`, not OFFSET
7. **UPSERT** — `ON CONFLICT DO UPDATE`, not check-then-insert
8. **Short transactions** — external API calls OUTSIDE the transaction
9. **Batch inserts** — single INSERT with multiple VALUES rows
## MEDIUM
10. **Composite indexes** — equality columns first, range columns last
11. **SKIP LOCKED** — for job/task queues to avoid contention
12. **snake_case identifiers** — no mixed case, no quoting needed
