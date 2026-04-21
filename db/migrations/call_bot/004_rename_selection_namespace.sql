-- Phase S1b rename: selection → potential (pipeline package renamed to match
-- the feature's business name "Потенциальные"). Update tracking rows so the
-- runner sees existing selection migrations as already-applied under the new
-- namespace name.
--
-- Safe re-run: if both (selection, X) and (potential, X) exist, drop the
-- selection row. Otherwise just update the namespace.

DELETE FROM call_bot.applied_migrations s
WHERE s.namespace = 'selection'
  AND EXISTS (
      SELECT 1 FROM call_bot.applied_migrations p
      WHERE p.namespace = 'potential' AND p.filename = s.filename
  );

UPDATE call_bot.applied_migrations
SET namespace = 'potential'
WHERE namespace = 'selection';
