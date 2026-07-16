-- f7 observer (design §4.8): every brain raise persists its fate — the
-- analytics + brain-improvement substrate for BOTH group surfaces (doctor +
-- lab), hence the conduit namespace (the llm_usage/brain_dialogs precedent).
-- No FK on contact_id BY DESIGN: analytics outlives the contact (llm_usage
-- precedent). No db enums: a new kind/fate/confidence = new text.
CREATE TABLE IF NOT EXISTS call_bot.observer_proposals (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contact_id    bigint,
  surface       text NOT NULL,         -- 'doctor_1st' | 'doctor_2nd' | 'lab'
  chat_id       bigint NOT NULL,
  thread_id     bigint,
  kind          text NOT NULL,         -- 'relay_out'|'verdict'|'repeat_entry'|'program_switch'|'clarify'
  confidence    text NOT NULL,         -- 'confident'|'unsure' (drove the confirm-button presence)
  summary       text NOT NULL,         -- human one-liner composed at propose time (HITL practice)
  payload       jsonb NOT NULL DEFAULT '{}',   -- outgoing text(s), file_nos, recipient, decision facts
  trigger_span  jsonb NOT NULL DEFAULT '{}',   -- observed message-id window (brain_fixture replay)
  brain_version text NOT NULL,         -- git sha of the brain rules at boot
  model         text NOT NULL,
  proposal_msg_id bigint,
  fate          text,                  -- NULL=pending | 'confirmed'|'edited_confirmed'|'cancelled'
                                       --   |'superseded'|'expired'
  fate_at       timestamptz,
  fate_actor_id bigint,
  fate_actor_role text,
  edit_diff     jsonb,
  superseded_by bigint REFERENCES call_bot.observer_proposals(id),
  wrong_role_presses int NOT NULL DEFAULT 0,
  effect_event_id bigint,              -- the produced candidate_events row (decisions)
  relay         jsonb,                 -- sent msg ids, recipient, sent_at, answered_at, answer msg id
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_observer_proposals_contact
  ON call_bot.observer_proposals (contact_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_observer_proposals_fate
  ON call_bot.observer_proposals (fate);
CREATE INDEX IF NOT EXISTS idx_observer_proposals_kind_fate
  ON call_bot.observer_proposals (kind, fate);
CREATE INDEX IF NOT EXISTS idx_observer_proposals_brain_version
  ON call_bot.observer_proposals (brain_version);
-- The hot latest_pending/pending_for_topic path: pending rows per topic.
CREATE INDEX IF NOT EXISTS idx_observer_proposals_pending_topic
  ON call_bot.observer_proposals (chat_id, thread_id) WHERE fate IS NULL;
-- FK columns get explicit indexes (database.md §1 — Postgres does not).
CREATE INDEX IF NOT EXISTS idx_observer_proposals_superseded_by
  ON call_bot.observer_proposals (superseded_by);
