BEGIN;

CREATE SCHEMA IF NOT EXISTS visa_bot;
GRANT USAGE ON SCHEMA visa_bot TO postgres, anon, authenticated, service_role;

CREATE TABLE IF NOT EXISTS visa_bot.girls (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    first_name      text NOT NULL,
    last_name       text NOT NULL,
    patronymic      text,
    date_of_birth   date NOT NULL,
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived', 'paused')),
    current_country text NOT NULL DEFAULT 'uz' CHECK (current_country IN ('ua', 'md', 'uz')),
    finish_reason    text CHECK (finish_reason IN ('completed', 'blacklisted', 'paused')),
    finished_at      date,
    available_from   date,
    can_return       boolean,
    no_return_reason text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS visa_bot.passports (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_number text NOT NULL,
    full_name       text NOT NULL,
    valid_until     date NOT NULL,
    is_current      boolean NOT NULL DEFAULT true,
    file_id         text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_passports_girl_id ON visa_bot.passports(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.stays (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id     uuid NOT NULL REFERENCES visa_bot.passports(id),
    country         text NOT NULL CHECK (country IN ('ua', 'md', 'uz')),
    entry_date      date NOT NULL,
    exit_date       date,
    source          text NOT NULL DEFAULT 'manual' CHECK (source IN ('photo', 'manual')),
    file_id         text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_stays_girl_id ON visa_bot.stays(girl_id);
CREATE INDEX idx_stays_country_dates ON visa_bot.stays(girl_id, country, entry_date);

CREATE TABLE IF NOT EXISTS visa_bot.extensions (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id     uuid NOT NULL REFERENCES visa_bot.passports(id),
    country         text NOT NULL DEFAULT 'ua' CHECK (country = 'ua'),
    type            text NOT NULL CHECK (type IN ('dms_extension', 'deportation', 'residence_permit')),
    end_date        date NOT NULL,
    file_id         text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_extensions_girl_id ON visa_bot.extensions(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.programs (
    id                   uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id              uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    program_number       integer NOT NULL DEFAULT 1,
    pregnancy_days       integer,
    pregnancy_input_date date,
    birth_date           date,
    status               text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'born', 'miscarriage')),
    finished_at          date,
    created_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_programs_girl_id ON visa_bot.programs(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.blacklist (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    reason          text NOT NULL,
    removed_at      date,
    remove_reason   text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_blacklist_girl_id ON visa_bot.blacklist(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.post_birth_records (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    program_id      uuid NOT NULL REFERENCES visa_bot.programs(id),
    birth_date      date NOT NULL,
    cesarean        boolean NOT NULL,
    can_return      boolean NOT NULL,
    available_from  date,
    no_return_reason text,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_post_birth_girl_id ON visa_bot.post_birth_records(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.post_birth_phones (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    post_birth_id   uuid NOT NULL REFERENCES visa_bot.post_birth_records(id) ON DELETE CASCADE,
    phone           text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_post_birth_phones_record ON visa_bot.post_birth_phones(post_birth_id);

GRANT ALL ON ALL TABLES IN SCHEMA visa_bot TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA visa_bot TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA visa_bot GRANT ALL ON TABLES TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA visa_bot GRANT ALL ON SEQUENCES TO anon, authenticated, service_role;

COMMIT;
