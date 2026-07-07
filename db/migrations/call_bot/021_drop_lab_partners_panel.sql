-- fix-2 §4.13: DROP the dead lab_partners.panel column. It was written only as
-- the default '' and never consumed — the board's checklist comes from the
-- LabProgram enum (panels.py), not this column.
--
-- Safe single-deploy (database.md #19 two-deploy rule NOT triggered): the
-- deployed prod predates lab_partners entirely (the medtrack big-bang is
-- unshipped), and the ONLY readers are LabPartner / LabConfig, both dropped in
-- this same change. A bad drop is fixed by a NEW forward migration, never edited.
ALTER TABLE call_bot.lab_partners DROP COLUMN IF EXISTS panel;
