# Database (Supabase / Postgres)
Before writing SQL, schema, or queries, read the skill:
- `~/.claude/skills/postgres-patterns/SKILL.md` and relevant `references/` — asyncpg, Pool, indexes, queries, Docker, testing
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — legacy, visa_bot only (until migrated)
## Two backends
- **call_bot** — asyncpg Pool → local Postgres (call_bot schema). `db/setup_local.sql` for fresh setup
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
    - Also keep a copy in `db/migrations/call_bot/` or `db/migrations/libs/` for documentation
    - If `supabase db push --linked` fails with "Remote migration versions not found": run `supabase migration repair --status reverted <ids> --linked` then retry push
    - Apply to **test**: `supabase link --project-ref plpqbgemyfpusdkcttjp` → `supabase db push --linked`
    - **NEVER apply to prod during development.** Prod migration happens ONLY when merging master → main (deploy). During feature work on master — test DB only
    - Apply to **prod** (at merge to main): `supabase link --project-ref fwpjgiqcytjurpjjhdzx` → `supabase db push --linked`
    - **Re-link to prod** after test: `supabase link --project-ref fwpjgiqcytjurpjjhdzx`
15. **RPC functions** — add `SET search_path = call_bot, public` to function definition (Supabase pooler uses restricted search_path)
## Local Postgres setup (call_bot)
16. **`db/setup_local.sql`** — consolidated schema for fresh local dev/test. Run: `psql -d bots_dev -f db/setup_local.sql` + `psql -d bots_test -f db/setup_local.sql`
17. **call_bot.managers** — 13 columns (id, telegram_id, pseudonym, real_name, email, email_password, spreadsheet_id, unitalk_login, unitalk_password, sip_line, role, is_active, created_at). Migration: `db/migrations/call_bot/015_managers_table.sql`
