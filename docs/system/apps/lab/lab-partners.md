# Lab partners — the DB registry + operator whitelist (1c §4.9)

Lab identity left `.env` and the `laboratory` manager role: a lab is a ROW in
`call_bot.lab_partners`; its operators are rows in
`call_bot.lab_partner_operators`. Adding a lab or an operator = an INSERT +
bot restart (the registry is a startup snapshot) — no migration, no deploy.

## Files
- `db/migrations/call_bot/019_lab_partners.sql` — both tables + the
  `DELETE FROM managers WHERE role='laboratory'` cleanup (dev/LAB rows only).
- `apps/lab/repositories/lab_partners_repo.py` — `LabPartner`,
  `LabPartnersRepository.active()` / `.is_operator(telegram_id, lab_id)`.
- `apps/lab/config.py` — `LabConfig` (in-project now; the libs registry module
  is deleted, drift-locked by `tests/apps/lab/test_lab_registry_extinct.py`) +
  `registry_from_partners(rows)`.
- `apps/lab/providers/lab.py::registry` — APP-scope async `yield`: reads
  `lab_partners` at startup → `dict[int, LabConfig]`. Empty table → empty
  registry → the lab router matches no chats (the old unbound behaviour).
- `apps/lab/features/board/__init__.py::_make_is_allowed` — the gate:
  whitelisted `(lab_id, telegram_id)` pair OR an ACTIVE `OWNER` manager row.
  `ManagerRole.LABORATORY` and `Manager.lab_id` are REMOVED (the
  `managers.lab_id` COLUMN stays in place, dead — a post-big-bang cleanup
  migration drops it, database.md §19).
- MCP: lab operators have NO managers row → `ToolContext.role` is `None`
  (surface-authenticated); role-gated QA tools stay invisible to them.
- Potential-side reader (boundary): `apps/potential/repositories/
  lab_partners_reader.py` reads the same table (see `docs/system/libs/lab-link.md`).

## Columns
`lab_partners`: `id` (identity PK) · `name` · `address` · `language`
(default `uz`) · `group_id` (forum supergroup) · `is_active` (registry filter) ·
`created_at`.
(fix-2 §4.13: the dead `panel` column was DROPPED in mig `call_bot/021` — the
board checklist comes from the `LabProgram` enum, not this column.)
(fix-2b §4.4: `board_topic_id` / `general_topic_id` were DROPPED in mig
`call_bot/022` — the board and the girl-less Q&A both live in the built-in
General topic (thread 1) since fix-2a; reads stopped in deploy 1 (`1c3a6229`),
the columns dropped in deploy 2 per database.md §19.)
`lab_partner_operators`: `(lab_id FK CASCADE, telegram_id)` composite PK.

## Seeding recipe (dev AND prod — no seed code exists, C4)
```sql
INSERT INTO call_bot.lab_partners
    (name, address, language, group_id)
VALUES ('Zilola', 'Ташкент, ул. …', 'uz', -1001234567890);

INSERT INTO call_bot.lab_partner_operators (lab_id, telegram_id)
VALUES ((SELECT id FROM call_bot.lab_partners WHERE name = 'Zilola'), 123456789);
```
Then restart the bot (the registry snapshot is read at startup). Deactivating
a lab = `UPDATE call_bot.lab_partners SET is_active = false WHERE id = …` +
restart; removing an operator = DELETE the whitelist row (takes effect on the
next gate check — no restart needed, the gate reads the DB per click).

## Tests
`tests/apps/lab/repositories/test_lab_partners_repo.py` ·
`tests/apps/lab/test_config.py` (row→config mapping) ·
`tests/apps/lab/features/board/test_operator_gate.py` (whitelist + owner
bypass matrix) · `tests/apps/lab/test_lab_registry_extinct.py` (drift-lock).
