# База данных (Supabase)

```
girls
├ id: uuid PK
├ first_name: text
├ last_name: text
├ patronymic: text (nullable)
├ date_of_birth: date
├ status: enum (active / archived)
├ current_country: enum (ua / md / uz)
├ created_at: timestamptz

passports
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_number: text
├ full_name: text (как в паспорте)
├ valid_until: date
├ is_current: boolean
├ created_at: timestamptz

stays
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_id: uuid FK → passports
├ country: enum (ua / md / uz)
├ entry_date: date
├ exit_date: date (nullable, NULL = в стране)
├ source: enum (photo / manual)
├ created_at: timestamptz

extensions
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_id: uuid FK → passports
├ country: enum (ua / md)
├ type: enum (dms_extension / deportation)
├ end_date: date (включительно)
├ days_granted: int
├ created_at: timestamptz

programs
├ id: uuid PK
├ girl_id: uuid FK → girls
├ passport_id: uuid FK → passports
├ program_number: int (1, 2...)
├ pregnancy_days: int (nullable)
├ pregnancy_input_date: date (nullable)
├ finished_at: date (nullable)
├ created_at: timestamptz
```

## Связи

- girls → passports (1:N, один текущий `is_current = true`)
- girls → stays (1:N, каждый stay привязан к паспорту)
- girls → extensions (1:N, привязаны к паспорту)
- girls → programs (1:N, обычно 1–2, привязаны к паспорту)

---

## Схема (три источника)

```
public schema (libs)     — managers (общая таблица для обоих ботов)
call_bot schema          — contacts (домен обзвона)
visa_bot schema          — girls, passports, stays, extensions, programs (домен виз)
```

### Таблица managers (public schema — общая)

```
managers (public schema — shared между ботами)
├ id: bigint PK
├ telegram_id: bigint UNIQUE
├ name: text
├ real_name: text (nullable)
├ role: enum (owner / manager / operator)
├ is_active: boolean
├ chat_id: bigint (nullable)     ← для алертов в личку
├ created_at: timestamptz
```

### SQL миграции visa_bot

```sql
-- db/migrations/visa_bot/001_initial.sql

BEGIN;

CREATE SCHEMA IF NOT EXISTS visa_bot;
GRANT USAGE ON SCHEMA visa_bot TO postgres, anon, authenticated, service_role;

CREATE TABLE IF NOT EXISTS visa_bot.girls (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    first_name      text NOT NULL,
    last_name       text NOT NULL,
    patronymic      text,
    date_of_birth   date NOT NULL,
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    current_country text NOT NULL DEFAULT 'uz' CHECK (current_country IN ('ua', 'md', 'uz')),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS visa_bot.passports (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_number text NOT NULL,
    full_name       text NOT NULL,
    valid_until     date NOT NULL,
    is_current      boolean NOT NULL DEFAULT true,
    file_id         text,           -- telegram file_id фото паспорта (nullable — ручной ввод)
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
    file_id         text,           -- telegram file_id фото штампа (nullable — ручной ввод)
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_stays_girl_id ON visa_bot.stays(girl_id);
CREATE INDEX idx_stays_country_dates ON visa_bot.stays(girl_id, country, entry_date);

CREATE TABLE IF NOT EXISTS visa_bot.extensions (
    id              uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id         uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id     uuid NOT NULL REFERENCES visa_bot.passports(id),
    country         text NOT NULL CHECK (country IN ('ua', 'md')),
    type            text NOT NULL CHECK (type IN ('dms_extension', 'deportation')),
    end_date        date NOT NULL,
    days_granted    integer NOT NULL,
    file_id         text,           -- telegram file_id фото документа (nullable)
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_extensions_girl_id ON visa_bot.extensions(girl_id);

CREATE TABLE IF NOT EXISTS visa_bot.programs (
    id                   uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    girl_id              uuid NOT NULL REFERENCES visa_bot.girls(id) ON DELETE CASCADE,
    passport_id          uuid NOT NULL REFERENCES visa_bot.passports(id),
    program_number       integer NOT NULL DEFAULT 1,
    pregnancy_days       integer,
    pregnancy_input_date date,
    finished_at          date,
    created_at           timestamptz NOT NULL DEFAULT now()
    -- БЕЗ file_id — беременность вводится вручную (количество дней)
);
CREATE INDEX idx_programs_girl_id ON visa_bot.programs(girl_id);

GRANT ALL ON ALL TABLES IN SCHEMA visa_bot TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA visa_bot TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA visa_bot GRANT ALL ON TABLES TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA visa_bot GRANT ALL ON SEQUENCES TO anon, authenticated, service_role;

COMMIT;
```

```sql
-- db/migrations/visa_bot/002_managers_chat_id.sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS chat_id bigint;
```

### file_id — что где хранится

```
passports.file_id   — 1 фото на паспорт. У девушки N паспортов → N фото
stays.file_id       — 1 фото на въезд/выезд. Может совпадать если два штампа на одном скане
extensions.file_id  — 1 фото на продление ДМС или выдворение
programs            — БЕЗ file_id (ручной ввод дней беременности)
```

**Зачем file_id в самих таблицах а не в отдельной таблице:** нет лишнего JOIN, нет неоднозначного linked_id, `passport.file_id` — сразу ясно это фото ЭТОГО паспорта. Nullable потому что ручной ввод дат = без фото.

**Как поднять файл потом:**

```python
passport = await passport_repo.get_current(girl_id)
if passport.file_id:
    await bot.send_document(chat_id, document=passport.file_id)
```

### Если БД уже создана без file_id — миграция

```sql
-- db/migrations/visa_bot/003_add_file_ids.sql
ALTER TABLE visa_bot.passports ADD COLUMN IF NOT EXISTS file_id text;
ALTER TABLE visa_bot.stays ADD COLUMN IF NOT EXISTS file_id text;
ALTER TABLE visa_bot.extensions ADD COLUMN IF NOT EXISTS file_id text;
```
