-- ф4 conveyor-2-core §4.10: the doctor work pair. One case per (girl, doctor);
-- an append-only per-case event log. Separate `doctor` namespace so the FKs to
-- call_bot.contacts + call_bot.doctor_partners resolve (both created earlier:
-- contacts in call_bot/001, doctor_partners in call_bot/023).
CREATE TABLE call_bot.doctor_cases (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id        bigint NOT NULL
                      REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    doctor_id         bigint NOT NULL REFERENCES call_bot.doctor_partners(id),
    topic_thread_id   bigint NULL,
    pending_question  boolean NOT NULL DEFAULT false,
    snapshot          jsonb NOT NULL DEFAULT '{}',
    created_at        timestamptz NOT NULL DEFAULT now(),
    last_activity_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (contact_id, doctor_id)
);
CREATE INDEX idx_doctor_cases_doctor ON call_bot.doctor_cases (doctor_id);
CREATE INDEX idx_doctor_cases_contact ON call_bot.doctor_cases (contact_id);
CREATE INDEX idx_doctor_cases_sweep ON call_bot.doctor_cases (last_activity_at)
    WHERE topic_thread_id IS NOT NULL AND NOT pending_question;

CREATE TABLE call_bot.doctor_case_events (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_id     bigint NOT NULL
                REFERENCES call_bot.doctor_cases(id) ON DELETE CASCADE,
    event_type  text NOT NULL,
    payload     jsonb NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint
);
CREATE INDEX idx_doctor_case_events_case
    ON call_bot.doctor_case_events (case_id, created_at);
CREATE INDEX idx_doctor_case_events_type ON call_bot.doctor_case_events (event_type);
