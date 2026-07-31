# System — database schema (Потенциальные)

Technical reference for the tables, columns and event structures the Потенциальные
pipeline uses. **This file is the source of truth** for the schema (verified
against `db/migrations/call_bot/*` + `db/migrations/potential/*`). The shared
`contacts` base table is also documented in `docs/system/apps/call/db-schema.md`;
event TYPES + payloads live in `system/events-catalog.md`; Redis state in
`system/redis-keys.md`.

## `call_bot.contacts` (shared base + pipeline columns)

The pipeline reads/writes one shared `contacts` row per girl. Base columns
(`db/migrations/call_bot/001_init.sql`): `id bigint PK`, `name text` (≤100),
`city text`, `age int`, `height int`, `weight int`, `children_count int`,
`cesarean_count int`, `blood_type text` (≤10), `status text` (check:
`new|assigned|called|warm|hot|archived|blocked|in_program`), `assigned_to bigint`,
`assigned_at timestamptz`, `last_call_status text`, `last_call_cause int`,
`disposition text`, `disposition_at timestamptz`, `disposition_by bigint`,
`noanswer_streak int`, `created_at`, `updated_at`.

Added for the pipeline:
- `available_from date` (`call_bot/006_callback_recycle.sql`) — the recall gate set to `today + 30d` by `[↩️ В обзвон]`; `assign_batch` only re-offers a HOT/WARM contact once `available_from` has passed (see `system/pipeline-overview.md` for the known recall drift).
- `pipeline_added_at timestamptz` (`potential/001_init.sql`) — set in the same transaction as `added_to_pipeline`; the list sort key, partial-indexed.
- `in_program_at timestamptz` — set when she joins the program.
- `program_type text` — `NULL | 'surrogate' | 'surrogate_donor'` (check-constrained); set once at program-choice time.

Pipeline-relevant columns the card reads: `age`, `name`, `city`, `height`,
`weight`, `children_count`, `cesarean_count`, `blood_type` (header + archive
auto-criteria); `status`, `assigned_to`, `pipeline_added_at` (visibility +
sort).

## `call_bot.candidate_events` (append-only event store)

`potential/001_init.sql`:

| Column | Type | Notes |
|---|---|---|
| `id` | `bigint GENERATED ALWAYS AS IDENTITY PK` | monotonic; ties broken within one txn |
| `contact_id` | `bigint NOT NULL` | **No FK by design** — the trash flow preserves ids and the log outlives the contact, so a cascade FK would wipe history on `move_to_trash` |
| `event_type` | `text NOT NULL` | the `EventType` value (`system/events-catalog.md`) |
| `payload` | `jsonb NOT NULL DEFAULT '{}'` | per-event keys; JSONB codec auto-registered in `libs/providers/infra.py::_init_connection` |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` | fold order is `(created_at, id)` |
| `created_by` | `bigint` | trainee telegram_id |

Indexes: `idx_events_contact_created_desc (contact_id, created_at DESC)`,
`idx_events_type (event_type)`, `idx_events_finalized (contact_id) WHERE
event_type IN (contact_archived, contact_joined_program,
contact_not_joined_program)`.

Partial UNIQUE indexes (one terminal event per contact — the dedup guard behind
the "already archived/joined/returned" toasts) — DROPPED by `potential/006_drop_one_per_life_locks.sql`
(owner 2026-07-30: a girl legitimately laps through the pipeline more than once). The
names were `idx_unique_contact_joined_program`,
`idx_unique_contact_archived`, `idx_unique_contact_not_joined_program`,
`idx_unique_contact_returned_to_queue`, each `(contact_id) WHERE event_type = …`. Their
job — refusing a stale-button double-tap — now lives in
`apps/potential/services/finalization_guard.py::ensure_no_terminal_since_last_entry`, which
refuses a terminal event that already happened since the girl's LAST `added_to_pipeline`.

## `call_bot.contacts_trash` (archive copy)

Base (`call_bot/001_init.sql`): same demographic columns as `contacts` plus
`trash_reason text NOT NULL`, `trashed_at timestamptz`, `trashed_by bigint`,
`last_call_status`, `last_call_cause`. Two structural migrations matter:
- `005_archive_preserve_id.sql` — dropped IDENTITY on `id` so `move_to_trash` copies the **original contact id** (no cascade on `candidate_events`, so history survives the copy + DELETE).
- `012_trash_surrogate_key.sql` — added a surrogate `trash_id bigint IDENTITY PRIMARY KEY`; `id` now holds the (non-unique) preserved contact number, indexed by `idx_contacts_trash_contact_number (id)`. This fixed the PK collision that broke trash inserts when a contact was trashed more than once.

The archive flow writes the `contact_archived` event AND calls `move_to_trash`
in one transaction (`services/archive_service.py`, see `system/terminal.md`).

## Functions / RPCs

- `call_bot.set_program_type(p_contact_id, p_program_type) → boolean` (`potential/001_init.sql`): validates the value (`check_violation` on bad input), updates only when the column differs, returns whether it changed.
- `call_bot.assign_batch` / `assign_priority_batch` — обзвон batch selection (recycle HOT/WARM via the `available_from` gate + `idx_events_finalized` NOT-EXISTS skip). Owned by the обзвон side; see `system/pipeline-overview.md`.
- `call_bot.move_to_trash`, `call_bot.apply_disposition`, `call_bot.mark_called_batch` — обзвон RPCs the pipeline calls at its edges.

## Migration facts

- Potential schema is consolidated into a single `db/migrations/potential/001_init.sql` (originally 001–008). Steps 5–6 of that file backfill `added_to_pipeline` events + `pipeline_added_at` for existing `wants_program`/`thinking`/`manually_added` contacts so they appear in Потенциальные on first deploy.
- Migrations are append-only and applied in filename order per namespace (`call_bot.applied_migrations`, composite PK `(namespace, filename)`); never edit an applied file (see `.claude/rules/database.md`).

## `call_bot.unfinished_confirms` (fix-2 §4.11, migration `potential/004`)

One row per ✅ whose card was already redrawn but whose background work has not
landed. Columns: `id` (identity PK) · `contact_id` bigint NOT NULL REFERENCES
`call_bot.contacts(id)` ON DELETE CASCADE · `manager_id` bigint · `facts` jsonb ·
`confirm_msg_id` bigint · `created_at` timestamptz DEFAULT now(). Indexed on
`contact_id` (Postgres indexes no FK by itself) and on `created_at` (the sweep
reads by age).

Written synchronously BEFORE the instant redraw and deleted when the work lands
(`producer_dialog.py`); `services/stale_confirms.py::page_stale_confirms` runs at
boot beside the migrations and pages anything older than 120 s — a process that
died mid-confirm left a card claiming something the database never got. There is
deliberately NO replay: the owner re-presses ✅ himself.
