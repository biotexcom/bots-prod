# Database (Postgres)
## Backend
- **call_bot + potential** — single asyncpg Pool → local Postgres (`call_bot` schema). `run_migrations(pool)` at startup applies SQL files from `db/migrations/{call_bot,potential}/` (namespaced).
## Project-specific asyncpg patterns
- Pool in Dishka APP scope (`InfraProvider.get_pool`, yield + close).
- `Contact.model_validate(dict(row))` for asyncpg Record → Pydantic model conversion.
- RPC calls: `SELECT call_bot.func($1, $2)` (no `.rpc()` helper).
- No `@stamina.retry` for local-Postgres repos (asyncpg Pool handles reconnection).
- Dynamic SQL: `_ALLOWED_COLUMNS: frozenset[str]` whitelist + validate before f-string column names.
## CRITICAL
1. **Indexes on all WHERE/JOIN/FK columns** — Postgres does NOT auto-create indexes on foreign keys.
2. **Connection pooling** — asyncpg Pool (min=2, max=10).
3. **Data types** — `bigint` not `int`, `text` not `varchar(n)`, `timestamptz` not `timestamp`, `numeric` not `float`.
4. **Enum values stored in Russian.** City enum: 14 Russian region names. BloodType: standard values + "Не знаю". CesareanCount: integer 0–5. Uzbek display via `_city_display()` / `_blood_type_display()` in `libs/core/i18n.py`.
5. **`contact_phones` table** — exclusive phone storage for contacts (no phone column on contacts). `country_code` ISO 3166 alpha-2. Max 5 per contact (trigger). Atomic replace via `replace_contact_phones` RPC. Trash copy via `move_to_trash` RPC.
6. **`last_call_cause` (`integer`, nullable)** in `contacts` and `contacts_trash` — SIP cause code (Q.850) for analytics. Saved alongside `last_call_status` in `mark_called`.
## HIGH
7. **N+1** — use JOIN or `= ANY(array[])`, never queries in a loop.
8. **Keyset pagination** — `WHERE id > last_id LIMIT N`, not OFFSET.
9. **UPSERT** — `ON CONFLICT DO UPDATE`, not check-then-insert.
10. **Short transactions** — external API calls OUTSIDE the transaction.
11. **Batch inserts** — single INSERT with multiple VALUES rows (or UNNEST for asyncpg).
## MEDIUM
12. **Composite indexes** — equality columns first, range columns last.
13. **SKIP LOCKED** for job/task queues to avoid contention.
14. **snake_case identifiers** — no mixed case, no quoting needed.
## Migrations
15. **`db/migrations/{call_bot,potential}/`** — SQL files applied in filename order by `db/migrate.py`. Composite PK `(namespace, filename)` in `call_bot.applied_migrations`.
16. **Adding a migration** — drop `NNN_description.sql` in the matching namespace dir. Runner applies at startup in a transaction; advisory lock prevents races.
17. **Local setup** — `createdb bots_dev`, `createdb bots_test` once, then run the bot — `run_migrations` applies `001_init.sql` automatically.
18. **Guidance (no mechanical guard) — never edit an applied migration.** Binding rule with no mechanical guard behind it: the applied-set lives only in a live DB, so no repo-only test can read it to catch a violation. Only add new `NNN_*.sql`. Editing a file already recorded in `applied_migrations` does NOT re-run; production drift will silently diverge from local. If a previous migration is wrong, ship a NEW migration that fixes it.
19. **Backwards-read compatibility** — schema migrations MUST let the still-deployed code read the new schema without crashing. Renaming or dropping a column requires TWO deploys: first deploy reads BOTH old and new, then a later migration drops the old. Never both in one deploy.
20. **JSONB payload evolution** (`candidate_events.payload`) — adding a key is always safe (old readers ignore unknown keys). Removing or renaming a key requires a graceful-fallback period in the reader (read both old and new key names) followed by a separate cleanup phase.
## Project-specific tables
18. **`candidate_events`** — append-only event store for the potential pipeline. Columns: `id bigint generated`, `contact_id bigint REFERENCES contacts(id) ON DELETE CASCADE`, `event_type text`, `payload jsonb`, `created_at timestamptz`, `created_by bigint` (trainee telegram_id). Indexes: `(contact_id, created_at DESC)`, `event_type`, `reason_code`, `created_by`. JSONB codec auto-registered per `libs/providers/infra.py::_init_connection`.
19. **`contacts.pipeline_added_at`** — denormalized `timestamptz NULL` populated in the same transaction as `added_to_pipeline` event. Enables list sort without JOIN. Partial index `(assigned_to, pipeline_added_at DESC) WHERE status IN ('hot','warm')`. Finalization status is event-derived via `compute_card_mode`, not stored as columns.
