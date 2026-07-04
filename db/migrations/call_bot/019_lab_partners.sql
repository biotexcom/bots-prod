-- Conveyor-1c §4.9: lab_partners registry split out of call_bot.managers
-- (foundation §9). The managers.lab_id COLUMN stays in place, dead — dropping
-- it is a post-big-bang cleanup migration (database.md §19).
CREATE TABLE IF NOT EXISTS call_bot.lab_partners (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text NOT NULL,
    address         text,
    language        text NOT NULL DEFAULT 'uz',
    group_id        bigint NOT NULL,
    board_topic_id  bigint NOT NULL,
    panel           text NOT NULL DEFAULT '',
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS call_bot.lab_partner_operators (
    lab_id       bigint NOT NULL REFERENCES call_bot.lab_partners(id) ON DELETE CASCADE,
    telegram_id  bigint NOT NULL,
    added_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (lab_id, telegram_id)
);
DELETE FROM call_bot.managers WHERE role = 'laboratory';   -- dev/LAB rows only; prod has none
