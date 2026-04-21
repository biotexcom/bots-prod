# Database (Supabase / Postgres)
Before writing SQL, schema, or queries, read the skill:
- `~/.claude/skills/postgres-patterns/SKILL.md` and relevant `references/` — asyncpg, Pool, indexes, queries, Docker, testing
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — legacy, visa_bot only (until migrated)
## Two backends
- **call_bot** — asyncpg Pool → local Postgres (call_bot schema). `run_migrations(pool)` at startup applies SQL files from `db/migrations/call_bot/`
- **visa_bot** — Supabase AsyncClient → remote Postgres (visa_bot schema). Supabase CLI for migrations
## asyncpg patterns (call_bot)
- Pool in Dishka APP scope (`InfraProvider.get_pool`, yield + close)
- `pool.fetch/fetchrow/fetchval/execute` with `$1` positional params
- `Contact.model_validate(dict(row))` for asyncpg Record → Pydantic model
- RPC calls: `SELECT call_bot.func($1, $2)` (not `.rpc()`)
- `= ANY($1::bigint[])` for batch lookups
- UNNEST for batch inserts: `INSERT ... SELECT * FROM unnest($1::text[], $2::int[], ...)`
- No `@stamina.retry` for local Postgres repos (asyncpg Pool handles reconnection)
- Dynamic SQL: `_ALLOWED_COLUMNS: frozenset[str]` whitelist + validate before f-string column names
## CRITICAL
1. **Indexes on all WHERE/JOIN/FK columns** — Postgres does NOT auto-create indexes on foreign keys
2. **Connection pooling** — asyncpg Pool for call_bot (min=2, max=10), Supabase pooler for visa_bot
3. **Data types** — `bigint` not `int`, `text` not `varchar(n)`, `timestamptz` not `timestamp`, `numeric` not `float`
- `last_call_cause` (`integer`, nullable) in `contacts` and `contacts_trash` — SIP cause code (Q.850) for analytics. Saved alongside `last_call_status` in `mark_called`. Copied to trash in `move_to_trash`
- Enum values stored in Russian. City enum: 14 Russian region names. BloodType: standard values + "Не знаю". CesareanCount: integer 0–5 (no longer StrEnum). Uzbek display via `_city_display()`/`_blood_type_display()` in `libs/i18n.py`
- `contact_phones` table — exclusive phone storage for contacts (no phone column on contacts). country_code stores ISO 3166 alpha-2 (UZ, RU, KZ, etc.). Max 5 per contact (trigger). Atomic replace via `replace_contact_phones` RPC. Trash copy via `move_to_trash` RPC (copies from contact_phones to contact_phones_trash). Index: `idx_contact_phones_phone` on phone for duplicate checking
## HIGH
4. **RLS performance** — wrap in `(select auth.uid())`, not bare `auth.uid()` call (visa_bot only)
5. **N+1** — use JOIN or `= ANY(array[])`, never queries in a loop
6. **Keyset pagination** — `WHERE id > last_id LIMIT N`, not OFFSET
7. **UPSERT** — `ON CONFLICT DO UPDATE`, not check-then-insert
8. **Short transactions** — external API calls OUTSIDE the transaction
9. **Batch inserts** — single INSERT with multiple VALUES rows (or UNNEST for asyncpg)
## MEDIUM
10. **Composite indexes** — equality columns first, range columns last
11. **SKIP LOCKED** — for job/task queues to avoid contention
12. **snake_case identifiers** — no mixed case, no quoting needed
## Migrations (Supabase CLI) — visa_bot only
13. **ALWAYS apply to BOTH test AND prod** — never skip one. Test first, then prod
14. **Workflow:**
    - `supabase migration new <name>` — creates timestamped file in `supabase/migrations/`
    - Write SQL (no `BEGIN`/`COMMIT` — supabase wraps automatically)
    - If `supabase db push --linked` fails with "Remote migration versions not found": run `supabase migration repair --status reverted <ids> --linked` then retry push
    - Apply to **test**: `supabase link --project-ref plpqbgemyfpusdkcttjp` → `supabase db push --linked`
    - **NEVER apply to prod during development.** Prod migration happens ONLY when merging master → main (deploy). During feature work on master — test DB only
    - Apply to **prod** (at merge to main): `supabase link --project-ref fwpjgiqcytjurpjjhdzx` → `supabase db push --linked`
    - **Re-link to prod** after test: `supabase link --project-ref fwpjgiqcytjurpjjhdzx`
15. **RPC functions** — add `SET search_path = call_bot, public` to function definition (Supabase pooler uses restricted search_path)
## Migrations (call_bot — automatic runner)
16. **`db/migrations/call_bot/`** — SQL files applied in filename order by `db/migrate.py`
17. **Adding a migration** — create `db/migrations/call_bot/NNN_description.sql`, deploy. Runner applies at startup
18. **`run_migrations(pool)`** — creates `applied_migrations` tracking table, applies new files in transaction, advisory lock kept for safety — single process after Phase 79 webhook merge, but lock prevents races if a second process is ever added
## Local Postgres setup (call_bot)
19. **Local Postgres setup** — create databases once (`createdb bots_dev`, `createdb bots_test`), then run the bot — `run_migrations` applies `001_init.sql` automatically. No manual SQL needed
20. **call_bot.managers** — 12 columns (id, telegram_id, pseudonym, real_name, email, email_password, unitalk_login, unitalk_password, sip_line, role, is_active, created_at). Migrations: `db/migrations/call_bot/001_init.sql` (initial schema; historically included `spreadsheet_id`), `002_remove_sheets.sql` (drops `spreadsheet_id` — Phase S1a)
21. **Docker Postgres** — `postgres:17`, named volume `pgdata`, `DATABASE_URL=postgresql://bots:password@postgres:5432/bots`. Bot/API `depends_on: postgres (service_healthy)`. Memory tuned: `shared_buffers=128MB`, `effective_cache_size=384MB`, `max_connections=50`
22. **Docker Redis** — `redis:7-alpine`, named volume `redis-data`, AOF+RDB hybrid persistence, `maxmemory 256mb`, `noeviction` policy, `REDIS_URL=redis://redis:6379/0`. Bot/API `depends_on: redis (service_healthy)`. Connection hardened: `socket_timeout=5`, `socket_connect_timeout=10`, `socket_keepalive=True`, `health_check_interval=30`
## Namespaced migrations (Phase S1b)
23. **MIGRATION_NAMESPACES** — `db/migrate.py` scans every directory in `MIGRATION_NAMESPACES: dict[str, Path]`. Currently `{"call_bot": .../call_bot, "potential": .../potential}`. Tracking table `call_bot.applied_migrations` got composite PK `(namespace, filename)` via migration `003_applied_migrations_namespace.sql`. Runner detects pre-003 state (no namespace column) and backfills on first run
24. **candidate_events** — append-only event store for potential pipeline (`db/migrations/potential/001_init.sql`). Columns: `id bigint GENERATED ALWAYS AS IDENTITY`, `contact_id bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE`, `event_type text NOT NULL`, `payload jsonb NOT NULL DEFAULT '{}'`, `created_at timestamptz NOT NULL DEFAULT now()`, `created_by bigint` (trainee telegram_id). Indexes: `idx_events_contact_created_desc (contact_id, created_at DESC)`, `idx_events_type (event_type)`. JSONB codec auto-registered per `libs/providers/infra.py::_init_connection`
25. **contacts.pipeline_added_at** — denormalized `timestamptz NULL` column populated in the same transaction as `added_to_pipeline` event (architecture §5.5). Enables list sort without JOIN to candidate_events. Partial index `idx_contacts_pipeline_active ON contacts (assigned_to, pipeline_added_at DESC) WHERE status IN ('hot','warm')` — no archived/in_program columns needed (status enum excludes them)
26. **Potential data migration (one-shot idempotent)** — `001_init.sql` §4-§5 backfill: inserts `added_to_pipeline` events for all existing `wants_program/thinking/manually_added` contacts with `assigned_to IS NOT NULL` and non-archived/non-in_program status (using `NOT EXISTS` guard), plus `UPDATE contacts SET pipeline_added_at = coalesce(disposition_at, now())` with `IS NULL` guard
