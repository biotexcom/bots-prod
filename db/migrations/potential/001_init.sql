-- Potential pipeline — event store + contacts denormalization.
-- Schema: call_bot (single DB, same as existing call_bot tables).

-- 1. Denormalized pipeline timestamp on contacts (see architecture §5.5).
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS pipeline_added_at timestamptz;

-- 2. Append-only event store. `GENERATED ALWAYS AS IDENTITY` preferred over
--    legacy `bigserial` (postgres-patterns skill §4 — modern SQL standard,
--    avoids sequence ownership confusion on rename/drop).
CREATE TABLE IF NOT EXISTS call_bot.candidate_events (
    id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id  bigint      NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    event_type  text        NOT NULL,
    payload     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint
);

-- 3. Indexes (architecture §5.5, §10.1).
CREATE INDEX IF NOT EXISTS idx_events_contact_created_desc
    ON call_bot.candidate_events (contact_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_events_type
    ON call_bot.candidate_events (event_type);

-- Partial index for active pipeline: status='hot'|'warm' already excludes
-- 'archived' and 'in_program' statuses (see contacts_status_check constraint
-- in 001_init.sql). No need for separate archived_at/in_program_at columns.
CREATE INDEX IF NOT EXISTS idx_contacts_pipeline_active
    ON call_bot.contacts (assigned_to, pipeline_added_at DESC)
    WHERE status IN ('hot', 'warm');

-- 4. Data migration: existing wants_program / thinking / manually_added
--    contacts get an added_to_pipeline event so they appear in Потенциальные
--    immediately after deploy. Idempotent: re-running the file does not
--    duplicate events.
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

-- 5. Backfill contacts.pipeline_added_at for the same population.
UPDATE call_bot.contacts c
SET pipeline_added_at = coalesce(c.disposition_at, now())
WHERE c.disposition IN ('wants_program', 'thinking', 'manually_added')
  AND c.assigned_to IS NOT NULL
  AND c.status NOT IN ('archived', 'in_program')
  AND c.pipeline_added_at IS NULL;
