-- lab-acceptance-queue T23: one send's surfaces, PER ROOM.
--
-- A send used to own exactly one card and one topic, and their ids lived on
-- `lab_sends` itself. With a lab holding a PAIR of rooms, a send owns a card and
-- a topic in EACH of them, so the ids move out to their own row per (send, room).
--
-- `lab_sends.board_message_id` and `.topic_thread_id` are retired to
-- backwards-read: no writer after the cutover, dropped by a LATER migration
-- (`database.md` §19 two-deploy).
--
-- Namespace `lab`, not `call_bot`, because it FKs `lab_sends` — created by
-- lab/001 — and migrate.py runs lab AFTER call_bot, so `rooms` (call_bot/027)
-- also already exists (clarify log C2).
CREATE TABLE IF NOT EXISTS call_bot.room_send_surfaces (
    send_id           bigint NOT NULL REFERENCES call_bot.lab_sends(id) ON DELETE CASCADE,
    room_id           bigint NOT NULL REFERENCES call_bot.rooms(id),
    thread_id         bigint NULL,
    board_message_id  bigint NULL,
    header_message_id bigint NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    -- One row per (send, room): the primary key is what makes `ensure_send_surface`
    -- idempotent, so a retry updates instead of posting a second card.
    PRIMARY KEY (send_id, room_id)
);

-- Every surface in one room (a room-wide sweep or repaint).
CREATE INDEX IF NOT EXISTS idx_room_send_surfaces_room
    ON call_bot.room_send_surfaces (room_id);
-- Which send a topic belongs to, when an update arrives in a thread.
CREATE INDEX IF NOT EXISTS idx_room_send_surfaces_thread
    ON call_bot.room_send_surfaces (room_id, thread_id);
