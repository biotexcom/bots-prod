-- Namespace-aware tracking: support multiple migration directories.
-- Existing rows backfilled to namespace='call_bot'.

ALTER TABLE call_bot.applied_migrations
    ADD COLUMN IF NOT EXISTS namespace text;

UPDATE call_bot.applied_migrations
SET namespace = 'call_bot'
WHERE namespace IS NULL;

ALTER TABLE call_bot.applied_migrations
    ALTER COLUMN namespace SET NOT NULL;

ALTER TABLE call_bot.applied_migrations
    DROP CONSTRAINT IF EXISTS applied_migrations_filename_key;

ALTER TABLE call_bot.applied_migrations
    DROP CONSTRAINT IF EXISTS applied_migrations_pkey;

ALTER TABLE call_bot.applied_migrations
    ADD CONSTRAINT applied_migrations_pkey PRIMARY KEY (namespace, filename);
