# Laboratory role + lab scoping (MED0 D7)

System reference for the `laboratory` manager role, the `managers.lab_id` scoping
column, the lab registry config, and the surface resolver.

## Files
- `libs/models/enums.py` — `ManagerRole.LABORATORY = "laboratory"`.
- `libs/models/manager.py` — `Manager.lab_id: int | None = None`.
- `db/migrations/call_bot/017_managers_lab_id.sql` — the column + partial index.
- `libs/lab_registry.py` — `LabConfig`, `LAB_REGISTRY`, `lab_surface_allowed`.

## The role
`ManagerRole.LABORATORY` — an EXTERNAL partner authorized on the bot with ZERO
manager powers, bounded to ONE lab via `managers.lab_id` + `TopicGroupGuard`. It
is the 5th role (OWNER / MANAGER / TRAINEE / ACCOUNTANT / LABORATORY).

## Migration 017 (backwards-read compatible)
`ALTER TABLE call_bot.managers ADD COLUMN IF NOT EXISTS lab_id bigint;` plus a
partial index `idx_managers_lab_id ON (lab_id) WHERE lab_id IS NOT NULL`. The add
is nullable → still-deployed code reads the new schema without crashing
(database.md #19); every non-lab manager's `lab_id` stays NULL. The fresh-DB
migration count is now 20 (17 call_bot + 2 potential + 1 lab — the LAB1
`lab_sends`/`lab_events` namespace).

## Lab registry = config, not a table
`LabConfig(lab_id, name, group_id, board_topic_id, panel)` is a frozen config row;
`LAB_REGISTRY: dict[int, LabConfig]` is empty in MED0. Adding a lab = a config row
here + a `laboratory`+`lab_id` manager row — NO migration. Multi-lab ready.

## Resolver
`lab_surface_allowed(manager, lab_id) -> bool`: an OWNER bypasses (returns True);
otherwise the manager must be a `LABORATORY` operator whose `lab_id` equals the
target lab. A `MANAGER` (or any non-lab role) is denied. This is the predicate the
lab group's `TopicGroupGuard` wires its `is_allowed` to (LAB1).

## MED0 boundary
The role, column, registry shape, and resolver ship; NO real lab is bound and no
group attaches the guard (LAB1 prerequisite).

## Tests
`tests/libs/test_lab_registry.py` (config shape + resolver matrix),
`tests/libs/models/test_manager.py` (lab_id default/round-trip),
`tests/call_bot/repositories/test_migration_017.py` (column present + nullable).
