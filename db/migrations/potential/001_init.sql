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
    contact_id bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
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

-- 5. Backfill pipeline_added_at from existing added_to_pipeline events
UPDATE call_bot.contacts c
   SET pipeline_added_at = sub.created_at
  FROM (
      SELECT contact_id, MIN(created_at) AS created_at
        FROM call_bot.candidate_events
       WHERE event_type = 'added_to_pipeline'
       GROUP BY contact_id
  ) sub
 WHERE c.id = sub.contact_id
   AND c.pipeline_added_at IS NULL;

-- 6. Seed added_to_pipeline events for contacts that have pipeline_added_at but no event
INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_at, created_by)
SELECT c.id, 'added_to_pipeline', '{"disposition": "wants_program"}'::jsonb,
       c.pipeline_added_at, c.assigned_to
  FROM call_bot.contacts c
 WHERE c.pipeline_added_at IS NOT NULL
   AND NOT EXISTS (
       SELECT 1 FROM call_bot.candidate_events ce
        WHERE ce.contact_id = c.id AND ce.event_type = 'added_to_pipeline'
   );
