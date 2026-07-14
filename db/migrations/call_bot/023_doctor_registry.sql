-- ф4 conveyor-2-core §4.10: the doctor-side registry (who receives which
-- verdict duty, in which Telegram group, plus their nurses). Seeded by hand for
-- acceptance; the dispatch trigger reads a boot snapshot of these tables.
CREATE TABLE call_bot.doctor_groups (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tg_group_id  bigint NOT NULL UNIQUE,
    label        text NOT NULL,          -- 'doctor_1' | 'doctor_2' (StrEnum in code)
    is_active    boolean NOT NULL DEFAULT true,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_bot.doctor_partners (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name     text NOT NULL,
    medical_role  text NOT NULL,         -- 'gynecologist' | 'chief_doctor' | ...
    telegram_id   bigint NOT NULL UNIQUE,
    language      text NOT NULL DEFAULT 'ru',
    is_active     boolean NOT NULL DEFAULT true,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_bot.doctor_duties (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doctor_id   bigint NOT NULL
                REFERENCES call_bot.doctor_partners(id) ON DELETE CASCADE,
    duty        text NOT NULL,  -- 'surrogate_verdict' | 'donor_verdict' | 'verdict_override'
    group_id    bigint NOT NULL REFERENCES call_bot.doctor_groups(id),
    is_primary  boolean NOT NULL DEFAULT true,
    is_active   boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now()
);
-- ровно один активный primary на duty (§4.10)
CREATE UNIQUE INDEX idx_doctor_duties_one_primary
    ON call_bot.doctor_duties (duty) WHERE is_primary AND is_active;
CREATE INDEX idx_doctor_duties_doctor ON call_bot.doctor_duties (doctor_id);
CREATE INDEX idx_doctor_duties_group ON call_bot.doctor_duties (group_id);

CREATE TABLE call_bot.nurses (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name    text NOT NULL,
    telegram_id  bigint NOT NULL UNIQUE,
    language     text NOT NULL DEFAULT 'ru',
    is_active    boolean NOT NULL DEFAULT true,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_bot.doctor_nurse (
    doctor_id  bigint NOT NULL
               REFERENCES call_bot.doctor_partners(id) ON DELETE CASCADE,
    nurse_id   bigint NOT NULL REFERENCES call_bot.nurses(id) ON DELETE CASCADE,
    PRIMARY KEY (doctor_id, nurse_id)
);
CREATE INDEX idx_doctor_nurse_nurse ON call_bot.doctor_nurse (nurse_id);
