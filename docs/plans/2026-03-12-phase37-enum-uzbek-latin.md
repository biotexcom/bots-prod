# Phase 37: Enum Values → Uzbek Latin

**Date:** 2026-03-12
**Goal:** Replace Russian enum values (`city`, `blood_type`, `cesarean_count`) with Uzbek Latin equivalents. DB is empty (0 contacts) — no data migration needed, only CHECK constraint update.

## Context
- All contacts in DB have been cleared — no data to migrate
- `import_service.py` validates via `frozenset(BloodType)` / `frozenset(City)` / `frozenset(CesareanCount)` — automatically picks up new values
- `convert_csv.py` is a standalone script (not part of the bot runtime), updates are for correctness

## New Values

### City (short Uzbek Latin names)
| Python name | Old (Russian) | New (Uzbek Latin) |
|---|---|---|
| TASHKENT | Ташкент | Toshkent |
| ANDIJAN | Андижанская | Andijon |
| BUKHARA | Бухарская | Buxoro |
| JIZZAKH | Джизакская | Jizzax |
| KASHKADARYA | Кашкадарьинская | Qashqadaryo |
| NAVOI | Навоийская | Navoiy |
| NAMANGAN | Наманганская | Namangan |
| SAMARKAND | Самаркандская | Samarqand |
| SURKHANDARYA | Сурхандарьинская | Surxondaryo |
| SYRDARYA | Сырдарьинская | Sirdaryo |
| TASHKENT_REGION | Ташкентская | Toshkent v. |
| FERGANA | Ферганская | Farg'ona |
| KHOREZM | Хорезмская | Xorazm |
| KARAKALPAKSTAN | Каракалпакстан | Qoraqalpog'iston |

### BloodType
Only one change: `UNKNOWN = "не знаю"` → `UNKNOWN = "bilmayman"`
All other values (I+, I-, II+, II-, III+, III-, IV+, IV-) unchanged.

### CesareanCount
Only one change: `MORE = "больше"` → `MORE = "ko'proq"`
All other values (0, 1, 2) unchanged.

## Tasks

### Task A: Update `call_bot/models/enums.py`
Replace `.value` strings for all City members, BloodType.UNKNOWN, CesareanCount.MORE.
Add `# Русский: <old_value>` comments on each changed member for reference.

**Lines to change:**
- Line 26: `UNKNOWN = "не знаю"` → `UNKNOWN = "bilmayman"  # Русский: не знаю`
- Lines 32-45: All City values → Uzbek Latin (see table above)
- Line 54: `MORE = "больше"` → `MORE = "ko'proq"  # Русский: больше`

### Task B: DB migration — update CHECK constraint for `cesarean_count`
New migration files (both locations):
- `supabase/migrations/20260312100000_enum_uzbek_latin.sql`
- `db/migrations/012_enum_uzbek_latin.sql`

Content:
```sql
-- Phase 37: Replace Russian cesarean_count value with Uzbek Latin
-- DB is empty (0 contacts), no data migration needed

ALTER TABLE public.contacts
    DROP CONSTRAINT IF EXISTS contacts_cesarean_count_check;

ALTER TABLE public.contacts
    ADD CONSTRAINT contacts_cesarean_count_check
    CHECK (cesarean_count IS NULL OR cesarean_count IN ('0', '1', '2', 'ko''proq'));
```

**Note:** No CHECK exists for `city` or `blood_type` — only `char_length` checks (<=100, <=10). Those are length-only, no value enumeration. No change needed.

### Task C: Update `convert_csv.py`
**City mapping targets** (14 changes in `_CITY_RULES`):
- `"Ташкент"` → `"Toshkent"`
- `"Ташкентская"` → `"Toshkent v."`
- `"Андижанская"` → `"Andijon"`
- `"Бухарская"` → `"Buxoro"`
- `"Джизакская"` → `"Jizzax"`
- `"Кашкадарьинская"` → `"Qashqadaryo"`
- `"Навоийская"` → `"Navoiy"`
- `"Наманганская"` → `"Namangan"`
- `"Самаркандская"` → `"Samarqand"`
- `"Сурхандарьинская"` → `"Surxondaryo"`
- `"Сырдарьинская"` → `"Sirdaryo"`
- `"Ферганская"` → `"Farg'ona"`
- `"Хорезмская"` → `"Xorazm"`
- `"Каракалпакстан"` → `"Qoraqalpog'iston"`

**Blood type mapping target** (1 change in `_BLOOD_RULES`):
- Line 199: `"не знаю"` → `"bilmayman"`

### Task D: Regenerate `contacts_clean.csv` (optional)
Local untracked files only (not in git). Run if you plan to re-import from this CSV:
```bash
python convert_csv.py reprocess contacts_import.csv contacts_clean.csv
```

### Task E: Update tests

**`tests/models/test_enums.py`** (3 changes):
- Line 41: `"не знаю"` → `"bilmayman"` in BloodType values set
- Line 54: `City.TASHKENT.value == "Ташкент"` → `City.TASHKENT.value == "Toshkent"`
- Line 57: `City.KARAKALPAKSTAN.value == "Каракалпакстан"` → `City.KARAKALPAKSTAN.value == "Qoraqalpog'iston"`
- Line 63: `{"0", "1", "2", "больше"}` → `{"0", "1", "2", "ko'proq"}`

**`tests/strategies.py`** (1 change):
- Line 29: `"больше"` → `"ko'proq"` in cesarean_counts

**`tests/services/test_import_service.py`** (4 changes):
- Line 90: `Ташкент` → `Toshkent` in CSV string
- Line 130: `"Ташкент"` → `"Toshkent"` in valid city value
- Line 143: `"Ташкент"` → `"Toshkent"` in assertion
- Line 255: `"больше"` → `"ko'proq"` in cesarean test data
- Line 257: `"больше"` → `"ko'proq"` in cesarean assertion

**`tests/services/test_import_service_hypothesis.py`** (1 change):
- Line 127: `"не знаю"` → `"bilmayman"` in blood_type values list

### Files that auto-update (NO manual changes)
- `call_bot/services/import_service.py` — `frozenset(BloodType)` / `frozenset(City)` / `frozenset(CesareanCount)` — picks up new values automatically
- `call_bot/models/contact.py` — type annotation only (`city: str | None`)
- `call_bot/repositories/contact_repo.py` — no enum logic, passes strings to DB

## Execution Order
1. Task A: Update `enums.py`
2. Task B: DB migration
3. Task C: Update `convert_csv.py`
4. Task D: Regenerate CSV
5. Task E: Update tests
6. Post-work: `/lint` → `/test` → `/commit` → `/progress`

## Rules to Update After Implementation
- `.claude/rules/development-plan.md` — mark phase 37 DONE, bump current phase to 38

## Deployment: Apply Migration to BOTH Supabase Projects
Migration must be applied to **prod** and **test** Supabase projects:
```bash
# For each project:
supabase db push
```
If the test project is missed, integration tests inserting `cesarean_count = "ko'proq"` will fail with a CHECK constraint violation (old constraint still expects `"больше"`).

## Risk Assessment
- **Zero risk** — DB is empty, no data migration, no runtime behavior change (enum members keep same Python names, only `.value` strings change)
- `import_service.py` auto-validates via frozenset — old Russian values in CSV will be rejected (correct behavior)
- `convert_csv.py` mapping targets update ensures new CSV imports produce Uzbek Latin values
