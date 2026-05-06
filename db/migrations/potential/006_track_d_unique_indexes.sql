-- 006_track_d_unique_indexes.sql
-- Phase S16a: partial unique indexes prevent double-write on dif_injected
-- and flown (PM-S16-4). DifService catches UniqueViolationError → DifEventAlreadyExists.

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_dif_injected
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'dif_injected';

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_flown
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'flown';
