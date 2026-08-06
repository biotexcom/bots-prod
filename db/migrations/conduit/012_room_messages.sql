-- lab-acceptance-queue T22: the append-only feed of everything said in a room.
--
-- This is the CONVERSATION, not a cache of it. Both rooms of a pair write here,
-- each line linked to its twin through `mirror_of`, so the whole two-language
-- exchange can be rebuilt from the database alone — which is the point: Telegram
-- is a surface, and a surface can be deleted.
--
-- APPEND-ONLY. An edit writes a NEW row pointing at what it `revises`, so the
-- older wording survives (the owner's history rule, queue §11 (7)). `deleted_at`
-- is the ONE permitted UPDATE: a deletion MARKS, it never erases the text.
--
-- Namespace `conduit`, not `call_bot`, because it FKs `call_bot.files` — created
-- by conduit/001 — and migrate.py runs conduit AFTER call_bot (clarify log C2).
CREATE TABLE IF NOT EXISTS call_bot.room_messages (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id             bigint NOT NULL REFERENCES call_bot.rooms(id),
    place               text   NOT NULL,          -- 'general' | 'girl_topic'
    contact_id          bigint NULL REFERENCES call_bot.contacts(id) ON DELETE SET NULL,
    send_id             bigint NULL,
    thread_id           bigint NULL,
    message_id          bigint NOT NULL,
    author_id           bigint NOT NULL,
    author_kind         text   NOT NULL,          -- human | bot_mirror | bot_own
    -- Resolved at WRITE time and frozen: a later role change must not rewrite
    -- who somebody WAS when they spoke (C18).
    speaker_role        text   NULL,
    lang                text   NOT NULL,
    text                text   NULL,
    -- A file is REFERENCED, never copied: the bytes already live in the archive.
    file_row_id         bigint NULL REFERENCES call_bot.files(id) ON DELETE SET NULL,
    telegram_file_id    text   NULL,
    reply_to_message_id bigint NULL,
    mirror_of           bigint NULL REFERENCES call_bot.room_messages(id),
    kind                text   NOT NULL,          -- message | edit | reaction | deletion_note
    revises             bigint NULL REFERENCES call_bot.room_messages(id),
    deleted_at          timestamptz NULL,
    created_at          timestamptz NOT NULL DEFAULT now()
);

-- The mirror's hot path: "which row is this chat message?"
CREATE INDEX IF NOT EXISTS idx_room_messages_room_message
    ON call_bot.room_messages (room_id, message_id);
-- Twin resolution walks this in both directions.
CREATE INDEX IF NOT EXISTS idx_room_messages_mirror_of
    ON call_bot.room_messages (mirror_of);
-- A girl's whole correspondence, newest first.
CREATE INDEX IF NOT EXISTS idx_room_messages_contact
    ON call_bot.room_messages (contact_id, created_at DESC);
-- One send's thread, in order.
CREATE INDEX IF NOT EXISTS idx_room_messages_send
    ON call_bot.room_messages (send_id, created_at);
-- Reconstruction of one room.
CREATE INDEX IF NOT EXISTS idx_room_messages_room
    ON call_bot.room_messages (room_id);
-- Edit chains.
CREATE INDEX IF NOT EXISTS idx_room_messages_revises
    ON call_bot.room_messages (revises);
