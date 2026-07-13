-- §4.20: every brain conversation, append-only, retention forever.
-- No FK on contact_id BY DESIGN: the archive outlives the contact (trash must
-- not touch history). No db enums: new surface/party/outcome/kind = new text.
CREATE TABLE IF NOT EXISTS call_bot.brain_dialogs (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  surface          text NOT NULL,
  party            text NOT NULL,
  contact_id       bigint,
  initiator_id     bigint NOT NULL,          -- telegram id; 0 = code/conveyor
  flow_run_id      text NOT NULL,
  conversation_id  bigint,                   -- §4.17 registry thread; NULL until ф4+
  started_at       timestamptz NOT NULL DEFAULT now(),
  ended_at         timestamptz,
  outcome          text,
  context          jsonb NOT NULL DEFAULT '{}'
);
-- UNIQUE (deviation from §4.20's plain index, O3): find-or-create anchor — a
-- restarted bot re-attaches to the same dialog instead of duplicating it.
CREATE UNIQUE INDEX IF NOT EXISTS uq_brain_dialogs_flow_run
  ON call_bot.brain_dialogs (flow_run_id);
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_contact
  ON call_bot.brain_dialogs (contact_id, started_at DESC)
  WHERE contact_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_surface
  ON call_bot.brain_dialogs (surface, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_brain_dialogs_outcome
  ON call_bot.brain_dialogs (outcome);

CREATE TABLE IF NOT EXISTS call_bot.brain_dialog_turns (
  id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  dialog_id  bigint NOT NULL
             REFERENCES call_bot.brain_dialogs(id) ON DELETE CASCADE,
  seq        int NOT NULL,
  at         timestamptz NOT NULL DEFAULT now(),
  actor      text NOT NULL,
  actor_id   bigint,
  kind       text NOT NULL,
  payload    jsonb NOT NULL DEFAULT '{}',
  UNIQUE (dialog_id, seq)
);
