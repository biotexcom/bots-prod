# Phase 74: Enum Migration to Russian + Title Case

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate City/BloodType enums from Uzbek to Russian canonical values, convert CesareanCount from StrEnum to integer, add ru↔uz i18n display functions, tighten model types, normalize names to Title Case.

**Architecture:** DB stores Russian canonical values. Display language selected at runtime via `_lang_var` ContextVar (set by LangMiddleware). New `_city_display()` / `_blood_type_display()` functions in `libs/i18n.py` translate Russian→Uzbek when `_lang_var == "uz"`. CesareanCount becomes a plain integer column (0–5), no enum.

**Tech Stack:** Python 3.13, Supabase Postgres, structlog, Pydantic, pytest-asyncio, hypothesis

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `libs/i18n.py` | Add `_CITY_UZ`, `_BLOOD_TYPE_UZ` dicts + `_city_display()`, `_blood_type_display()` |
| Modify | `call_bot/models/enums.py` | City values → Russian, BloodType.UNKNOWN → "Не знаю", delete CesareanCount |
| Modify | `call_bot/models/contact.py` | `city: str → City`, `blood_type: str → BloodType`, `cesarean_count: CesareanCount → int` |
| Modify | `call_bot/models/contact_trash.py` | Same type changes as contact.py |
| Modify | `call_bot/features/trainee/templates/contact_card.py` | Use `_city_display()`, `_blood_type_display()` for localized display |
| Modify | `call_bot/features/trainee/render_card.py` | Remove `.value` for cesarean_count, pass int directly |
| Modify | `call_bot/services/sheets_report_service.py` | Use display functions for city/blood_type, int for cesarean |
| Modify | `call_bot/services/import_service.py` | City/BloodType accept Russian values, cesarean → int range, Title Case on name |
| Create | `supabase/migrations/20260404_enum_russian_migration.sql` | City+BloodType value migration, cesarean→int, name initcap |
| Create | `db/migrations/call_bot/enum_russian_migration.sql` | Documentation copy |
| Modify | `db/seeds/dev_data.sql` | Russian city values, Title Case names |
| Modify | `tests/conftest.py` | `cesarean_count: str → int`, `city: str` default to valid City value |
| Modify | `tests/strategies.py` | Update cesarean/blood_type strategies |
| Modify | `tests/call_bot/models/test_enums.py` | Update enum value assertions |
| Modify | `tests/call_bot/services/test_import_service.py` | Russian values, int cesarean |
| Modify | `tests/call_bot/services/test_import_service_hypothesis.py` | Update blood_type strategy |
| Modify | `tests/libs/google_sheets/test_call_report.py` | No code changes needed (already uses primitives) |
| Create | `docs/call/system/i18n-mapping.md` | Complete ru↔uz mapping table |
| Modify | `docs/webapp/edit-form.md` | CesareanCount is integer, City/BloodType display values |
| Modify | `.claude/rules/database.md` | Enum values updated |
| Modify | `.claude/rules/project-structure.md` | i18n mapping note |

---

### Task 1: i18n display functions

**Files:**
- Modify: `libs/i18n.py`
- Create: `tests/libs/test_i18n.py`

- [ ] **Step 1: Write failing tests for `_city_display`**

```python
"""Tests for i18n display functions."""

from libs.i18n import _city_display, _lang_var


class TestCityDisplay:
    def test_russian_returns_as_is(self):
        token = _lang_var.set("ru")
        try:
            assert _city_display("Ташкент") == "Ташкент"
        finally:
            _lang_var.reset(token)

    def test_uzbek_translates(self):
        token = _lang_var.set("uz")
        try:
            assert _city_display("Ташкент") == "Toshkent"
        finally:
            _lang_var.reset(token)

    def test_none_returns_none(self):
        assert _city_display(None) is None

    def test_unknown_city_returns_as_is(self):
        token = _lang_var.set("uz")
        try:
            assert _city_display("НеизвестныйГород") == "НеизвестныйГород"
        finally:
            _lang_var.reset(token)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/test_i18n.py -v`
Expected: ImportError — `_city_display` not defined

- [ ] **Step 3: Implement `_city_display` and `_blood_type_display`**

Add to `libs/i18n.py` after the existing functions:

```python
_CITY_UZ: dict[str, str] = {
    "Ташкент": "Toshkent",
    "Андижанская": "Andijon",
    "Бухарская": "Buxoro",
    "Джизакская": "Jizzax",
    "Кашкадарьинская": "Qashqadaryo",
    "Навоийская": "Navoiy",
    "Наманганская": "Namangan",
    "Самаркандская": "Samarqand",
    "Сурхандарьинская": "Surxondaryo",
    "Сырдарьинская": "Sirdaryo",
    "Ташкентская": "Toshkent v.",
    "Ферганская": "Farg'ona",
    "Хорезмская": "Xorazm",
    "Каракалпакстан": "Qoraqalpog'iston",
}

_BLOOD_TYPE_UZ: dict[str, str] = {
    "Не знаю": "Bilmayman",
}


def _city_display(city: str | None) -> str | None:
    """Translate city to display language. Russian stored, Uzbek on demand."""
    if city is None:
        return None
    if _lang_var.get() == "uz":
        return _CITY_UZ.get(city, city)
    return city


def _blood_type_display(blood_type: str | None) -> str | None:
    """Translate blood type to display language."""
    if blood_type is None:
        return None
    if _lang_var.get() == "uz":
        return _BLOOD_TYPE_UZ.get(blood_type, blood_type)
    return blood_type
```

- [ ] **Step 4: Add tests for `_blood_type_display`**

```python
class TestBloodTypeDisplay:
    def test_russian_returns_as_is(self):
        token = _lang_var.set("ru")
        try:
            assert _blood_type_display("Не знаю") == "Не знаю"
            assert _blood_type_display("II+") == "II+"
        finally:
            _lang_var.reset(token)

    def test_uzbek_translates_unknown(self):
        token = _lang_var.set("uz")
        try:
            assert _blood_type_display("Не знаю") == "Bilmayman"
        finally:
            _lang_var.reset(token)

    def test_uzbek_keeps_standard_values(self):
        token = _lang_var.set("uz")
        try:
            assert _blood_type_display("I+") == "I+"
            assert _blood_type_display("IV-") == "IV-"
        finally:
            _lang_var.reset(token)

    def test_none_returns_none(self):
        assert _blood_type_display(None) is None
```

- [ ] **Step 5: Run all i18n tests**

Run: `pytest tests/libs/test_i18n.py -v`
Expected: All PASS

- [ ] **Step 6: Commit**

```bash
git add libs/i18n.py tests/libs/test_i18n.py
git commit -m "feat(i18n): add city and blood type display functions for ru↔uz translation"
```

---

### Task 2: Update City enum to Russian values

**Files:**
- Modify: `call_bot/models/enums.py`
- Modify: `tests/call_bot/models/test_enums.py`

- [ ] **Step 1: Update test assertions for new City values**

In `tests/call_bot/models/test_enums.py`, find the `TestCity` class and update:

```python
def test_values(self):
    assert City.TASHKENT.value == "Ташкент"
    assert City.ANDIJAN.value == "Андижанская"
    assert City.BUKHARA.value == "Бухарская"
    assert City.JIZZAKH.value == "Джизакская"
    assert City.KASHKADARYA.value == "Кашкадарьинская"
    assert City.NAVOI.value == "Навоийская"
    assert City.NAMANGAN.value == "Наманганская"
    assert City.SAMARKAND.value == "Самаркандская"
    assert City.SURKHANDARYA.value == "Сурхандарьинская"
    assert City.SYRDARYA.value == "Сырдарьинская"
    assert City.TASHKENT_REGION.value == "Ташкентская"
    assert City.FERGANA.value == "Ферганская"
    assert City.KHOREZM.value == "Хорезмская"
    assert City.KARAKALPAKSTAN.value == "Каракалпакстан"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/models/test_enums.py::TestCity -v`
Expected: FAIL — values still Uzbek

- [ ] **Step 3: Update City enum values**

In `call_bot/models/enums.py`, replace the City class:

```python
class City(StrEnum):
    """Uzbekistan regions stored in contacts. DB stores Russian values."""

    TASHKENT = "Ташкент"
    ANDIJAN = "Андижанская"
    BUKHARA = "Бухарская"
    JIZZAKH = "Джизакская"
    KASHKADARYA = "Кашкадарьинская"
    NAVOI = "Навоийская"
    NAMANGAN = "Наманганская"
    SAMARKAND = "Самаркандская"
    SURKHANDARYA = "Сурхандарьинская"
    SYRDARYA = "Сырдарьинская"
    TASHKENT_REGION = "Ташкентская"
    FERGANA = "Ферганская"
    KHOREZM = "Хорезмская"
    KARAKALPAKSTAN = "Каракалпакстан"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/models/test_enums.py::TestCity -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/enums.py tests/call_bot/models/test_enums.py
git commit -m "feat(enums): migrate City values from Uzbek to Russian"
```

---

### Task 3: Update BloodType UNKNOWN + remove CesareanCount

**Files:**
- Modify: `call_bot/models/enums.py`
- Modify: `tests/call_bot/models/test_enums.py`

- [ ] **Step 1: Update BloodType test and remove CesareanCount tests**

In `tests/call_bot/models/test_enums.py`:
- Update BloodType test: `"bilmayman"` → `"Не знаю"` in the values set
- Remove the entire `TestCesareanCount` class
- Remove `CesareanCount` from the import at the top

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/models/test_enums.py -v`
Expected: BloodType test FAIL (still has `bilmayman`)

- [ ] **Step 3: Update BloodType and remove CesareanCount enum**

In `call_bot/models/enums.py`:

Change BloodType.UNKNOWN:
```python
UNKNOWN = "Не знаю"
```

Delete the entire `CesareanCount` class.

Remove `"CesareanCount"` from `__all__`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/models/test_enums.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/enums.py tests/call_bot/models/test_enums.py
git commit -m "feat(enums): BloodType UNKNOWN to Russian, remove CesareanCount enum"
```

---

### Task 4: Tighten model types

**Files:**
- Modify: `call_bot/models/contact.py`
- Modify: `call_bot/models/contact_trash.py`

- [ ] **Step 1: Update Contact model types**

In `call_bot/models/contact.py`:

Change import: remove `CesareanCount` from import, add `BloodType, City`:
```python
from call_bot.models.enums import BloodType, City, ContactStatus, Disposition
```

Change fields:
```python
city: City | None = None
cesarean_count: int | None = None
blood_type: BloodType | None = None
```

- [ ] **Step 2: Update ContactTrash model types**

In `call_bot/models/contact_trash.py`:

Change import: remove `CesareanCount`, add `BloodType, City`:
```python
from call_bot.models.enums import BloodType, City, TrashReason
```

Change fields:
```python
city: City | None = None
cesarean_count: int | None = None
blood_type: BloodType | None = None
```

- [ ] **Step 3: Run model tests**

Run: `pytest tests/call_bot/models/ -v`
Expected: PASS (Pydantic coerces string→enum automatically)

- [ ] **Step 4: Commit**

```bash
git add call_bot/models/contact.py call_bot/models/contact_trash.py
git commit -m "feat(models): tighten city→City, blood_type→BloodType, cesarean_count→int"
```

---

### Task 5: Update contact card template with i18n display

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`

- [ ] **Step 1: Add i18n imports and update display logic**

In `call_bot/features/trainee/templates/contact_card.py`, add import:
```python
from libs.i18n import _blood_type_display, _city_display, _t
```

In `contact_card()` method, update city and blood_type lines:

Replace:
```python
if city is not None:
    lines.append(f"\U0001f3d9 {city}")
```
With:
```python
if city is not None:
    lines.append(f"\U0001f3d9 {_city_display(city)}")
```

Replace:
```python
if blood_type is not None:
    label = _t(ru="Группа крови", uz="Qon guruhi")
    lines.append(f"\U0001fa78 {label}: {blood_type}")
```
With:
```python
if blood_type is not None:
    label = _t(ru="Группа крови", uz="Qon guruhi")
    lines.append(f"\U0001fa78 {label}: {_blood_type_display(blood_type)}")
```

- [ ] **Step 2: Run template tests**

Run: `pytest tests/call_bot/features/trainee/ -v -k "template or card"`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py
git commit -m "feat(templates): add i18n display for city and blood_type in contact card"
```

---

### Task 6: Update render_card.py for int cesarean_count

**Files:**
- Modify: `call_bot/features/trainee/render_card.py`

- [ ] **Step 1: Update cesarean_count formatting**

In `render_card.py`, `format_card_text()` function, replace:
```python
cesarean_count=(
    str(contact.cesarean_count.value) if contact.cesarean_count else None
),
```
With:
```python
cesarean_count=(
    str(contact.cesarean_count) if contact.cesarean_count is not None else None
),
```

Note: use `is not None` because `0` is a valid value (falsy but meaningful).

- [ ] **Step 2: Run render tests**

Run: `pytest tests/call_bot/features/trainee/ -v -k "render"`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add call_bot/features/trainee/render_card.py
git commit -m "fix(render): cesarean_count is now int, use is not None check"
```

---

### Task 7: Update sheets_report_service.py

**Files:**
- Modify: `call_bot/services/sheets_report_service.py`

- [ ] **Step 1: Add i18n imports**

Add to imports:
```python
from libs.i18n import _blood_type_display, _city_display
```

- [ ] **Step 2: Update cesarean_count formatting in `report()` method**

In the `build_row()` call, replace:
```python
cesarean_count=(
    str(contact.cesarean_count.value) if contact.cesarean_count else None
),
```
With:
```python
cesarean_count=(
    str(contact.cesarean_count) if contact.cesarean_count is not None else None
),
```

- [ ] **Step 3: Add i18n display for city and blood_type in `report()` method**

In the `build_row()` call, replace:
```python
city=contact.city,
```
With:
```python
city=_city_display(contact.city),
```

Replace:
```python
blood_type=contact.blood_type,
```
With:
```python
blood_type=_blood_type_display(contact.blood_type),
```

- [ ] **Step 4: Apply same changes in `build_potential_row()` call**

Same 3 replacements (cesarean_count, city, blood_type) in the `build_potential_row()` call inside `report()`.

- [ ] **Step 5: Run sheets tests**

Run: `pytest tests/call_bot/services/ -v -k "sheets"`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/sheets_report_service.py
git commit -m "feat(sheets): i18n display for city/blood_type, int cesarean_count"
```

---

### Task 8: Update import_service.py

**Files:**
- Modify: `call_bot/services/import_service.py`
- Modify: `tests/call_bot/services/test_import_service.py`
- Modify: `tests/call_bot/services/test_import_service_hypothesis.py`

- [ ] **Step 1: Update import validation tests**

In `tests/call_bot/services/test_import_service.py`:

1. Find the test that uses `city` value `"Toshkent"` and change to `"Ташкент"`
2. Find the test that uses cesarean_count `"ko'proq"` and change to test integer `"3"` (valid int in 0–5)
3. Add test for Title Case normalization:

```python
def test_name_normalized_to_title_case(self):
    """Name is auto-Title-Cased during import."""
    headers, rows = _parse_csv("phone,name\n+998901234567,МУХАББАТХОН АБДУРАХМАНОВА")
    result = _validate_rows(headers, rows)
    assert result[0]["name"] == "Мухаббатхон Абдурахманова"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_import_service.py -v`
Expected: FAIL — old values still in validator

- [ ] **Step 3: Update import_service validators**

In `call_bot/services/import_service.py`:

Remove `CesareanCount` from import:
```python
from call_bot.models.enums import BloodType, City
```

Update `_ENUM_VALIDATORS`:
```python
_ENUM_VALIDATORS: dict[str, frozenset[str]] = {
    "blood_type": frozenset(BloodType),
    "city": frozenset(City),
}
```

Add `cesarean_count` to `_INT_RANGES`:
```python
_INT_RANGES: dict[str, tuple[int, int]] = {
    "age": (0, 100),
    "height": (0, 250),
    "weight": (0, 300),
    "children_count": (0, 20),
    "cesarean_count": (0, 5),
}
```

Add Title Case normalization in `_validate_rows()`, after all field validation, before `result.append(record)`:
```python
if "name" in record and isinstance(record["name"], str):
    record["name"] = record["name"].title()
```

- [ ] **Step 4: Update hypothesis test**

In `tests/call_bot/services/test_import_service_hypothesis.py`, update the blood_type sampled_from list: replace `"bilmayman"` with `"Не знаю"`.

- [ ] **Step 5: Run import tests**

Run: `pytest tests/call_bot/services/test_import_service.py tests/call_bot/services/test_import_service_hypothesis.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/import_service.py tests/call_bot/services/test_import_service.py tests/call_bot/services/test_import_service_hypothesis.py
git commit -m "feat(import): Russian enum values, int cesarean_count, Title Case names"
```

---

### Task 9: Update test infrastructure

**Files:**
- Modify: `tests/conftest.py`
- Modify: `tests/strategies.py`

- [ ] **Step 1: Update `create_test_contact` signature**

In `tests/conftest.py`, change:
```python
city: str | None = "Moscow",
```
To:
```python
city: str | None = "Ташкент",
```

Change:
```python
cesarean_count: str | None = "0",
```
To:
```python
cesarean_count: int | None = 0,
```

- [ ] **Step 2: Update `create_test_contact` body**

Change the cesarean_count insert logic:
```python
if cesarean_count is not None:
    data["cesarean_count"] = cesarean_count
```
(No change needed — already passes the value directly. But the type annotation change matters for callers.)

- [ ] **Step 3: Update hypothesis strategies**

In `tests/strategies.py`, replace:
```python
cesarean_counts = st.sampled_from(["0", "1", "2", "ko'proq"]) | st.none()
```
With:
```python
cesarean_counts = st.integers(min_value=0, max_value=5) | st.none()
```

Replace blood_types to include the Russian "Не знаю":
```python
blood_types = (
    st.sampled_from(["I+", "I-", "II+", "II-", "III+", "III-", "IV+", "IV-", "Не знаю"])
    | st.none()
)
```

- [ ] **Step 4: Run hypothesis-based tests**

Run: `pytest tests/call_bot/models/test_contact_hypothesis.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add tests/conftest.py tests/strategies.py
git commit -m "test: update fixtures and strategies for Russian enums + int cesarean"
```

---

### Task 10: DB migration

**Files:**
- Create: `supabase/migrations/20260404_enum_russian_migration.sql`
- Create: `db/migrations/call_bot/enum_russian_migration.sql`

- [ ] **Step 1: Create migration file**

Run: `supabase migration new enum_russian_migration`

- [ ] **Step 2: Write migration SQL**

```sql
-- Phase 74: Migrate enums to Russian, cesarean to int, names to Title Case

-- 1. City: Uzbek → Russian (contacts)
UPDATE call_bot.contacts SET city = 'Ташкент' WHERE city = 'Toshkent';
UPDATE call_bot.contacts SET city = 'Андижанская' WHERE city = 'Andijon';
UPDATE call_bot.contacts SET city = 'Бухарская' WHERE city = 'Buxoro';
UPDATE call_bot.contacts SET city = 'Джизакская' WHERE city = 'Jizzax';
UPDATE call_bot.contacts SET city = 'Кашкадарьинская' WHERE city = 'Qashqadaryo';
UPDATE call_bot.contacts SET city = 'Навоийская' WHERE city = 'Navoiy';
UPDATE call_bot.contacts SET city = 'Наманганская' WHERE city = 'Namangan';
UPDATE call_bot.contacts SET city = 'Самаркандская' WHERE city = 'Samarqand';
UPDATE call_bot.contacts SET city = 'Сурхандарьинская' WHERE city = 'Surxondaryo';
UPDATE call_bot.contacts SET city = 'Сырдарьинская' WHERE city = 'Sirdaryo';
UPDATE call_bot.contacts SET city = 'Ташкентская' WHERE city = 'Toshkent v.';
UPDATE call_bot.contacts SET city = 'Ферганская' WHERE city = 'Farg''ona';
UPDATE call_bot.contacts SET city = 'Хорезмская' WHERE city = 'Xorazm';
UPDATE call_bot.contacts SET city = 'Каракалпакстан' WHERE city = 'Qoraqalpog''iston';

-- 1b. City: Uzbek → Russian (contacts_trash)
UPDATE call_bot.contacts_trash SET city = 'Ташкент' WHERE city = 'Toshkent';
UPDATE call_bot.contacts_trash SET city = 'Андижанская' WHERE city = 'Andijon';
UPDATE call_bot.contacts_trash SET city = 'Бухарская' WHERE city = 'Buxoro';
UPDATE call_bot.contacts_trash SET city = 'Джизакская' WHERE city = 'Jizzax';
UPDATE call_bot.contacts_trash SET city = 'Кашкадарьинская' WHERE city = 'Qashqadaryo';
UPDATE call_bot.contacts_trash SET city = 'Навоийская' WHERE city = 'Navoiy';
UPDATE call_bot.contacts_trash SET city = 'Наманганская' WHERE city = 'Namangan';
UPDATE call_bot.contacts_trash SET city = 'Самаркандская' WHERE city = 'Samarqand';
UPDATE call_bot.contacts_trash SET city = 'Сурхандарьинская' WHERE city = 'Surxondaryo';
UPDATE call_bot.contacts_trash SET city = 'Сырдарьинская' WHERE city = 'Sirdaryo';
UPDATE call_bot.contacts_trash SET city = 'Ташкентская' WHERE city = 'Toshkent v.';
UPDATE call_bot.contacts_trash SET city = 'Ферганская' WHERE city = 'Farg''ona';
UPDATE call_bot.contacts_trash SET city = 'Хорезмская' WHERE city = 'Xorazm';
UPDATE call_bot.contacts_trash SET city = 'Каракалпакстан' WHERE city = 'Qoraqalpog''iston';

-- 2. BloodType: bilmayman → Не знаю
UPDATE call_bot.contacts SET blood_type = 'Не знаю' WHERE blood_type = 'bilmayman';
UPDATE call_bot.contacts_trash SET blood_type = 'Не знаю' WHERE blood_type = 'bilmayman';

-- 3. CesareanCount: text → integer
-- Drop old text constraint
ALTER TABLE call_bot.contacts DROP CONSTRAINT IF EXISTS contacts_cesarean_count_check;

-- Convert text to integer (contacts)
ALTER TABLE call_bot.contacts
    ALTER COLUMN cesarean_count TYPE integer
    USING CASE
        WHEN cesarean_count IS NULL THEN NULL
        WHEN cesarean_count = 'ko''proq' THEN 3
        ELSE cesarean_count::integer
    END;

-- Add integer range constraint
ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_cesarean_count_check
    CHECK (cesarean_count IS NULL OR cesarean_count BETWEEN 0 AND 5);

-- Convert text to integer (contacts_trash)
ALTER TABLE call_bot.contacts_trash
    ALTER COLUMN cesarean_count TYPE integer
    USING CASE
        WHEN cesarean_count IS NULL THEN NULL
        WHEN cesarean_count = 'ko''proq' THEN 3
        ELSE cesarean_count::integer
    END;

-- 4. Names to Title Case
UPDATE call_bot.contacts SET name = initcap(name) WHERE name IS NOT NULL;
UPDATE call_bot.contacts_trash SET name = initcap(name) WHERE name IS NOT NULL;
```

- [ ] **Step 3: Copy to documentation directory**

```bash
cp supabase/migrations/20260404*_enum_russian_migration.sql db/migrations/call_bot/enum_russian_migration.sql
```

- [ ] **Step 4: Apply to test environment only**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

Prod migration happens at merge master → main (deploy). NOT during development.

- [ ] **Step 5: Re-link to prod (default)**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
```

- [ ] **Step 7: Commit**

```bash
git add supabase/migrations/ db/migrations/call_bot/
git commit -m "migrate: city→Russian, blood_type→Russian, cesarean→int, names→Title Case"
```

---

### Task 11: Update seed data

**Files:**
- Modify: `db/seeds/dev_data.sql`

- [ ] **Step 1: Update city values and names to Title Case**

Replace all Uzbek city values with Russian equivalents, and ensure names are Title Case:

```sql
INSERT INTO call_bot.contacts (phone, name, city, age, height, weight, children_count, status)
VALUES
    ('+998998861815', 'Зулайхо', 'Сырдарьинская', 37, 165, 55, 6, 'new'),
    ('+998998503457', 'Nargiza', 'Ташкент', 27, 165, 55, 0, 'new'),
    ('+998994261158', 'Каримова Дилноза', 'Сурхандарьинская', 31, 165, 55, 0, 'new'),
    ('+998935660912', 'Шахсанам Нематова', 'Ферганская', 29, 165, 55, 2, 'new'),
    ('+998990265655', 'Эргешова Гулбахар', 'Ташкент', 30, 165, 55, 3, 'new'),
    ('+998909504426', 'Нилюфар', 'Ташкент', 39, 165, 55, 20, 'new'),
    ('+998932208200', 'Артикова Халима', 'Ташкент', 39, 165, 55, 0, 'new'),
    ('+998995517642', 'Санобар Хайитова', 'Бухарская', 67, 165, 55, 2, 'new'),
    ('+998770113090', 'Дилшода Давранова', 'Сырдарьинская', 27, 165, 55, 1, 'new'),
    ('+998990790503', 'Дониёва Рано', 'Сурхандарьинская', 33, 165, 55, 5, 'new')
ON CONFLICT (phone) DO NOTHING;
```

- [ ] **Step 2: Commit**

```bash
git add db/seeds/dev_data.sql
git commit -m "fix(seeds): Russian city values + Title Case names"
```

---

### Task 12: Create i18n-mapping spec + update docs and rules

**Files:**
- Create: `docs/call/system/i18n-mapping.md`
- Modify: `docs/webapp/edit-form.md` (if needed)
- Modify: `.claude/rules/database.md`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Create i18n mapping spec**

Create `docs/call/system/i18n-mapping.md`:

```markdown
# i18n Mapping — Enum Display Values

DB stores Russian canonical values. Uzbek display via `_city_display()` / `_blood_type_display()` in `libs/i18n.py`.

## City (14 regions)

| Russian (DB) | Uzbek (display) |
|---|---|
| Ташкент | Toshkent |
| Андижанская | Andijon |
| Бухарская | Buxoro |
| Джизакская | Jizzax |
| Кашкадарьинская | Qashqadaryo |
| Навоийская | Navoiy |
| Наманганская | Namangan |
| Самаркандская | Samarqand |
| Сурхандарьинская | Surxondaryo |
| Сырдарьинская | Sirdaryo |
| Ташкентская | Toshkent v. |
| Ферганская | Farg'ona |
| Хорезмская | Xorazm |
| Каракалпакстан | Qoraqalpog'iston |

## BloodType

| Russian (DB) | Uzbek (display) |
|---|---|
| I+ | I+ |
| I- | I- |
| II+ | II+ |
| II- | II- |
| III+ | III+ |
| III- | III- |
| IV+ | IV+ |
| IV- | IV- |
| Не знаю | Bilmayman |

## CesareanCount

Stored as integer 0–5 in DB. No i18n needed — display is the number itself.

## Name

Auto Title Case on save: each word capitalized. Applied in:
- DB migration (Phase 74): `initcap(name)` on all existing records
- Import service: `str.title()` after parsing CSV
- API (Phase 75): `str.title()` on PUT request
```

- [ ] **Step 2: Update `.claude/rules/database.md`**

Add after the `last_call_cause` bullet:
```
- Enum values stored in Russian. City enum: 14 Russian region names. BloodType: standard values + "Не знаю". CesareanCount: integer 0–5 (no longer StrEnum). Uzbek display via `_city_display()`/`_blood_type_display()` in `libs/i18n.py`
```

- [ ] **Step 3: Update `.claude/rules/project-structure.md`**

In the `libs/i18n.py` entry, update description:
```
libs/i18n.py                        # _t(ru, uz), _plural_ru(), _plural_uz(), _city_display(), _blood_type_display() — ContextVar-based per-user language + enum display
```

- [ ] **Step 4: Commit**

```bash
git add docs/call/system/i18n-mapping.md .claude/rules/database.md .claude/rules/project-structure.md
git commit -m "docs: i18n mapping spec + update rules for Phase 74 enum migration"
```
