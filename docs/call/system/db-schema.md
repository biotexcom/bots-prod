# System — db-schema (call_bot Postgres)

Engine-only — no manager twin. Source of truth: `db/migrations/call_bot/*.sql` + `.claude/rules/database.md`.

## call_bot.contacts

| Column | Type | Notes |
|---|---|---|
| `id` | bigint identity | PK |
| `name` | text | |
| `city`, `age`, `height`, `weight`, `children_count`, `cesarean_count`, `blood_type` | (per profile) | optional fields |
| `status` | text NOT NULL default `'new'` | CHECK in `('new','assigned','called','warm','hot','archived','blocked','in_program')`; `archived` is legacy-only since migration 015 (CHECK unchanged, no new rows) |
| `assigned_to` | bigint | trainee telegram_id (NULL = free). NO FK (see `project_orphaned_assigned_batch_bug` memory) |
| `assigned_at` | timestamptz | |
| `last_call_status` | text | last Unitalk state |
| `last_call_cause` | integer | Q.850 cause (analytics) |
| `disposition` | text | Disposition enum |
| `disposition_at` | timestamptz | |
| `disposition_by` | bigint | trainee who chose |
| `noanswer_streak` | integer NOT NULL default 0 | +1 on misses, reset on assign/ANSWER; dead metadata — no longer triggers archive (migration 015) |
| `source`, `ad_first_called_at` | (ad pipeline) | migrations 007, 009 |
| `pipeline_added_at` | timestamptz NULL | set in the same txn as the `added_to_pipeline` event |

Indexes: `idx_contacts_status_id (status, id)`; `idx_contacts_assigned_to (assigned_to) WHERE status='assigned'`; `idx_contacts_disposition_at (disposition, disposition_at) WHERE disposition IS NOT NULL`; partial pipeline index `(assigned_to, pipeline_added_at DESC) WHERE status IN ('hot','warm')`.

## call_bot.contacts_trash

Append-only graveyard. `trash_id bigint identity` PK (migration 012); `id` kept as the NON-UNIQUE original contact number; `last_call_status`, `last_call_cause`, `trashed_at`, `trash_reason`. Trash statuses: `rejected`, `wrong_gender`, `dead_number`, `not_exists`, `wrong_number`.

## call_bot.contact_phones / contact_phones_trash

See `system/contact-phones.md` (columns, trigger `check_phone_limit` max 5, FK re-point to `contacts_trash(trash_id)`, indexes incl. migration 011).

## call_bot.managers

Trainee/operator records: `telegram_id`, pseudonym, `unitalk_login`, `unitalk_password`, `sip_line`, active flag, ad-receiving flag (migration 008). See `system/telephony.md`.

## RPCs (functions)

`assign_batch`, `assign_priority_batch` (ad-priority), `mark_called_batch`, `apply_disposition`, `move_to_trash`, `replace_contact_phones`, plus triggers `set_updated_at`, `check_phone_limit`. Called as `SELECT call_bot.func($1, ...)` (asyncpg, no rpc helper).

## Migrations

`001_init` … `012_trash_surrogate_key`. Applied in filename order by `db/migrate.py` (composite PK `(namespace, filename)` in `applied_migrations`; advisory lock; never edit an applied file — ship a new one). Cross-link `system/batch-distribution.md`, `system/contact-phones.md`, `system/disposition.md`.
