-- 1г C3: the lab's «❓ Общие вопросы» topic — persisted so a message in
-- thread X reverse-resolves as "general" after any Redis flush. Additive.
ALTER TABLE call_bot.lab_partners
    ADD COLUMN IF NOT EXISTS general_topic_id bigint;
