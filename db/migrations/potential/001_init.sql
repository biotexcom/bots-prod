-- Potential pipeline schema (consolidated from 001–008).
-- Applied fresh on first deploy; existing dev DBs must be recreated.

-- 1. Columns on call_bot.contacts
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS pipeline_added_at timestamptz,
    ADD COLUMN IF NOT EXISTS in_program_at timestamptz,
    ADD COLUMN IF NOT EXISTS program_type text
        CHECK (program_type IS NULL OR program_type IN ('surrogate', 'surrogate_donor'));

-- 2. Candidate events table
CREATE TABLE IF NOT EXISTS call_bot.candidate_events (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    -- No FK by design (mirrors call_bot/005 decision #2): the trash flow
    -- preserves contact ids and candidate_events is an append-only log that
    -- outlives its contact, so a cascade FK would wipe history on move_to_trash.
    -- On prod this CREATE TABLE is a no-op (table already exists, FK already
    -- dropped by 005); this only fixes the fresh-DB path.
    contact_id bigint NOT NULL,
    event_type text   NOT NULL,
    payload    jsonb  NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now(),
    created_by bigint
);

-- 3. Indexes
CREATE INDEX IF NOT EXISTS idx_events_contact_created_desc
    ON call_bot.candidate_events (contact_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_events_type
    ON call_bot.candidate_events (event_type);

CREATE INDEX IF NOT EXISTS idx_contacts_pipeline_active
    ON call_bot.contacts (assigned_to, pipeline_added_at DESC)
    WHERE status IN ('hot', 'warm');

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_joined_program
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_joined_program';

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_archived
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_archived';

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_not_joined_program
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_not_joined_program';

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_returned_to_queue
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_returned_to_queue';

CREATE INDEX IF NOT EXISTS idx_contacts_program_type
    ON call_bot.contacts (program_type)
    WHERE program_type IS NOT NULL;

-- Finalization lookup for assign_batch's NOT EXISTS (mirrors call_bot/005,
-- which skips this on a fresh DB because candidate_events does not exist yet
-- when it runs). Idempotent: no-op on any DB where 005 already created it.
CREATE INDEX IF NOT EXISTS idx_events_finalized
    ON call_bot.candidate_events (contact_id)
    WHERE event_type IN (
        'contact_archived',
        'contact_joined_program',
        'contact_not_joined_program'
    );

-- 4. Function: set_program_type (upsert version from 008)
CREATE OR REPLACE FUNCTION call_bot.set_program_type(
    p_contact_id bigint,
    p_program_type text
) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    IF p_program_type NOT IN ('surrogate', 'surrogate_donor') THEN
        RAISE EXCEPTION 'invalid program_type: %', p_program_type
            USING ERRCODE = 'check_violation';
    END IF;
    UPDATE call_bot.contacts
    SET program_type = p_program_type
    WHERE id = p_contact_id
        AND (program_type IS NULL OR program_type != p_program_type);
    RETURN FOUND;
END; $$;

-- 5. Data migration: existing wants_program / thinking / manually_added
--    contacts get an added_to_pipeline event so they appear in Потенциальные.
INSERT INTO call_bot.candidate_events
    (contact_id, event_type, payload, created_at, created_by)
SELECT
    c.id,
    'added_to_pipeline',
    jsonb_build_object(
        'disposition', c.disposition,
        'migrated_from_sheets', true
    ),
    coalesce(c.disposition_at, now()),
    c.assigned_to
FROM call_bot.contacts c
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.status NOT IN ('archived', 'in_program')
  AND NOT EXISTS (
      SELECT 1 FROM call_bot.candidate_events e
      WHERE e.contact_id = c.id AND e.event_type = 'added_to_pipeline'
  );

-- 6. Backfill contacts.pipeline_added_at for the same population.
UPDATE call_bot.contacts c
SET pipeline_added_at = coalesce(c.disposition_at, now())
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.status NOT IN ('archived', 'in_program')
  AND c.pipeline_added_at IS NULL;
