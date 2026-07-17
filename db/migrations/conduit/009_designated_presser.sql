-- f8a press protocol (design §4.1/§4.5): who is DESIGNATED to press each
-- proposal (the duty doctor for decisions, the author for a qa relay), and the
-- stashed category of the last FAILED press so the next press can re-toast it.
-- All additive (database.md §19) — legacy rows read NULL and fall back to the
-- resolve_press_actor gate.
ALTER TABLE call_bot.observer_proposals
  ADD COLUMN IF NOT EXISTS designated_presser_id   bigint,
  ADD COLUMN IF NOT EXISTS designated_presser_role text,
  ADD COLUMN IF NOT EXISTS designated_presser_name text,
  ADD COLUMN IF NOT EXISTS presser_criterion       text,
  ADD COLUMN IF NOT EXISTS presser_rationale       text,
  ADD COLUMN IF NOT EXISTS last_press_error        text;
