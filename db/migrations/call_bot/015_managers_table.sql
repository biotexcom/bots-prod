-- Phase 77a: call_bot.managers table (moved from public.managers)
-- 13 columns: identity → person → email block → unitalk block → meta

CREATE TABLE IF NOT EXISTS call_bot.managers (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telegram_id     bigint NOT NULL UNIQUE,
    pseudonym       text NOT NULL,
    real_name       text,
    email           text,
    email_password  text,
    spreadsheet_id  text,
    unitalk_login   text,
    unitalk_password text,
    sip_line        text,
    role            text NOT NULL DEFAULT 'trainee',
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- No separate index needed: UNIQUE on telegram_id already creates a B-tree index
