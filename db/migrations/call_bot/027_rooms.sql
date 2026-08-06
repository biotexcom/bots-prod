-- lab-acceptance-queue T21: a room is one single-language Telegram supergroup.
-- A laboratory owns a PAIR of them (uz + ru) and every line written in one is
-- mirrored into the other, so the operator and the manager each read their own
-- language while looking at one conversation.
--
-- `owner_kind` is 'lab' today and 'doctor' later — the doctor surface adopts the
-- same shape without a second table (design §2.3). It carries no FK for exactly
-- that reason: the target table depends on the kind.
--
-- Lives in the call_bot namespace because it references nothing: `db/migrate.py`
-- applies call_bot FIRST, so the conduit and lab tables that FK to `rooms` in
-- 012 can rely on it already existing (clarify log C2).
CREATE TABLE IF NOT EXISTS call_bot.rooms (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_kind  text   NOT NULL,
    owner_id    bigint NULL,
    language    text   NOT NULL,
    group_id    bigint NOT NULL UNIQUE,
    invite_link text   NULL,
    is_active   boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- The registry's only read pattern: every active room of one owner.
-- `group_id` needs no index of its own — UNIQUE already builds one.
CREATE INDEX IF NOT EXISTS idx_rooms_owner ON call_bot.rooms (owner_kind, owner_id);
