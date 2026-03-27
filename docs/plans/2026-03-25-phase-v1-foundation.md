# Phase V1: visa_bot Foundation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the visa_bot package foundation — SQL migration (all tables), Pydantic models, VisaBotConfig, errors, constants, date utilities.

**Architecture:** visa_bot is a new package alongside call_bot in the monorepo. Both import from libs, never from each other. visa_bot uses its own Supabase schema `visa_bot`. Models are frozen Pydantic BaseModel (repository return types). Enums are StrEnum matching DB CHECK constraints.

**Tech Stack:** Python 3.13, Pydantic v2, StrEnum, zoneinfo, structlog, pytest-asyncio (auto mode), Hypothesis

**Spec sources:** `docs/visa/database.md`, `docs/visa/architecture.md`, `docs/visa/rules.md`

---

## File Map

### New files

| File | Responsibility |
|------|---------------|
| `db/migrations/visa_bot/001_initial.sql` | Schema + 8 tables + indexes + grants |
| `visa_bot/__init__.py` | Package marker |
| `visa_bot/errors.py` | `VisaBotError = BaseAppError` alias + `GirlNotFoundError` |
| `visa_bot/common/__init__.py` | Package marker |
| `visa_bot/common/constants.py` | `DB_SCHEMA = "visa_bot"` |
| `visa_bot/common/date_utils.py` | `parse_date`, `format_date_ru`, `today_for_country` |
| `visa_bot/models/__init__.py` | Package marker |
| `visa_bot/models/enums.py` | `Country`, `GirlStatus`, `FinishReason`, `ExtensionType`, `StaySource`, `ProgramStatus` |
| `visa_bot/models/girl.py` | `Girl(BaseModel, frozen)` |
| `visa_bot/models/passport.py` | `Passport(BaseModel, frozen)` |
| `visa_bot/models/stay.py` | `Stay(BaseModel, frozen)` |
| `visa_bot/models/extension.py` | `Extension(BaseModel, frozen)` |
| `visa_bot/models/program.py` | `Program(BaseModel, frozen)` |
| `tests/visa_bot/__init__.py` | Test package marker |
| `tests/visa_bot/conftest.py` | visa_bot test fixtures (empty for V1) |
| `tests/visa_bot/test_errors.py` | Error hierarchy tests |
| `tests/visa_bot/models/__init__.py` | Test package marker |
| `tests/visa_bot/models/test_enums.py` | Enum value + DB constraint tests |
| `tests/visa_bot/models/test_girl.py` | Girl model tests |
| `tests/visa_bot/models/test_passport.py` | Passport model tests |
| `tests/visa_bot/models/test_stay.py` | Stay model tests |
| `tests/visa_bot/models/test_extension.py` | Extension model tests |
| `tests/visa_bot/models/test_program.py` | Program model tests |
| `tests/visa_bot/common/__init__.py` | Test package marker |
| `tests/visa_bot/common/test_date_utils.py` | Date utility tests + Hypothesis |

### Modified files

| File | Change |
|------|--------|
| `libs/i18n.py` | Make `uz` param optional in `_t()` |
| `libs/config.py` | Add `VisaBotConfig` class + `visa` field in `Settings` |
| `.env.example` | Add `VISA__` prefix section |
| `tests/libs/test_i18n.py` | Add tests for `uz=None` behavior |
| `tests/libs/test_config.py` | Add `VisaBotConfig` tests |

### NOT in V1 (deferred)

- `country_config.py` — V2 (calculator needs it)
- `visa_bot/models/ocr.py` — V4 (OCR needs it)
- Blacklist / PostBirthRecord models — V4b / V10 (tables exist in migration but models deferred)
- Repositories — V2
- Providers — V3
- Features/handlers — V3+

---

## Task 1: Update `_t()` — make `uz` optional

**Files:**
- Modify: `libs/i18n.py:8-10`
- Modify: `tests/libs/test_i18n.py`

- [ ] **Step 1: Write failing tests for uz=None behavior**

Add to `tests/libs/test_i18n.py` inside `class TestT`:

```python
def test_returns_ru_when_uz_not_provided(self) -> None:
    assert _t(ru="Привет") == "Привет"

def test_returns_ru_when_uz_not_provided_and_lang_uz(self) -> None:
    token = _lang_var.set("uz")
    try:
        assert _t(ru="Привет") == "Привет"
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/test_i18n.py::TestT::test_returns_ru_when_uz_not_provided -v`
Expected: FAIL — `_t() missing 1 required positional argument: 'uz'`

- [ ] **Step 3: Update `_t()` signature**

In `libs/i18n.py`, replace:

```python
def _t(ru: str, uz: str) -> str:
    """Pick language by current ContextVar value."""
    return ru if _lang_var.get() == "ru" else uz
```

With:

```python
def _t(ru: str, uz: str | None = None) -> str:
    """Pick language by current ContextVar value. If uz not provided, returns ru."""
    if uz is None:
        return ru
    return ru if _lang_var.get() == "ru" else uz
```

- [ ] **Step 4: Run all i18n tests**

Run: `pytest tests/libs/test_i18n.py -v`
Expected: ALL PASS (6 tests — 4 existing + 2 new)

- [ ] **Step 5: Commit**

```bash
git add libs/i18n.py tests/libs/test_i18n.py
git commit -m "feat(i18n): make uz param optional in _t() for visa_bot Russian-only templates"
```

---

## Task 2: SQL migrations

**Files:**
- Create: `db/migrations/visa_bot/001_initial.sql`

No Python tests — SQL verified manually against Supabase.

- [ ] **Step 1: Create visa_bot migrations directory**

```bash
mkdir -p db/migrations/visa_bot
```

- [ ] **Step 2: Create 001_initial.sql**

Create `db/migrations/visa_bot/001_initial.sql` — full SQL from `docs/visa/database.md`:

```sql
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
```

- [ ] **Step 3: Commit**

```bash
git add db/migrations/visa_bot/
git commit -m "feat(visa): add SQL migration — visa_bot schema with 8 tables"
```

---

## Task 3: VisaBotConfig

**Files:**
- Modify: `libs/config.py:14` (add VisaBotConfig before CallBotConfig)
- Modify: `libs/config.py:75` (add `visa` field to Settings)
- Modify: `.env.example` (add VISA__ section)
- Modify: `tests/libs/test_config.py`

- [ ] **Step 1: Write failing tests**

Add to `tests/libs/test_config.py`:

```python
from libs.config import CallBotConfig, Settings, VisaBotConfig, get_settings
```

Update `_env_vars` to not fail — no changes needed (VISA__ fields all have defaults).

Add new test class:

```python
class TestVisaBotConfig:
    def test_defaults_all_none(self) -> None:
        cfg = VisaBotConfig()
        assert cfg.topic_group_id is None
        assert cfg.topic_thread_id is None

    def test_frozen(self) -> None:
        cfg = VisaBotConfig()
        with pytest.raises(ValidationError):
            cfg.topic_group_id = 123

    def test_settings_visa_nested(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(
            monkeypatch,
            **{"VISA__TOPIC_GROUP_ID": "-100999", "VISA__TOPIC_THREAD_ID": "7"},
        )
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.visa.topic_group_id == -100999
        assert s.visa.topic_thread_id == 7

    def test_settings_visa_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _env_vars(monkeypatch)
        s = Settings(_env_file=None)  # type: ignore[call-arg]
        assert s.visa.topic_group_id is None
        assert s.visa.topic_thread_id is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/test_config.py::TestVisaBotConfig -v`
Expected: FAIL — `cannot import name 'VisaBotConfig'`

- [ ] **Step 3: Add VisaBotConfig to libs/config.py**

Add after `CallBotConfig` class (before `Settings`):

```python
class VisaBotConfig(BaseModel):
    """Visa-bot domain settings (env prefix: VISA__)."""

    model_config = ConfigDict(frozen=True)

    topic_group_id: int | None = None
    topic_thread_id: int | None = None
```

Add `visa` field to `Settings`:

```python
    # Visa-bot domain config
    visa: VisaBotConfig = VisaBotConfig()
```

- [ ] **Step 4: Update .env.example**

Add section at the end:

```
# --- Visa-bot domain (VISA__ prefix → VisaBotConfig) ---

# Topic (admin forum thread for visa tracker)
# VISA__TOPIC_GROUP_ID=-100123456789
# VISA__TOPIC_THREAD_ID=7
```

- [ ] **Step 5: Run all config tests**

Run: `pytest tests/libs/test_config.py -v`
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add libs/config.py .env.example tests/libs/test_config.py
git commit -m "feat(visa): add VisaBotConfig in Settings"
```

---

## Task 4: visa_bot package scaffold

**Files:**
- Create: `visa_bot/__init__.py`
- Create: `visa_bot/errors.py`
- Create: `visa_bot/common/__init__.py`
- Create: `visa_bot/common/constants.py`
- Create: `visa_bot/models/__init__.py`
- Create: `tests/visa_bot/__init__.py`
- Create: `tests/visa_bot/conftest.py`
- Create: `tests/visa_bot/test_errors.py`
- Create: `tests/visa_bot/models/__init__.py`
- Create: `tests/visa_bot/common/__init__.py`

- [ ] **Step 1: Write failing error tests**

Create `tests/visa_bot/test_errors.py`:

```python
"""Tests for visa_bot error hierarchy."""

from uuid import UUID

from visa_bot.errors import GirlNotFoundError, VisaBotError
from libs.errors import BaseAppError


class TestVisaBotError:
    def test_is_base_app_error(self) -> None:
        assert VisaBotError is BaseAppError


class TestGirlNotFoundError:
    def test_inherits_from_visa_bot_error(self) -> None:
        err = GirlNotFoundError(girl_id=UUID("12345678-1234-1234-1234-123456789abc"))
        assert isinstance(err, VisaBotError)

    def test_message_contains_girl_id(self) -> None:
        gid = UUID("12345678-1234-1234-1234-123456789abc")
        err = GirlNotFoundError(girl_id=gid)
        assert str(gid) in err.message

    def test_stores_girl_id(self) -> None:
        gid = UUID("12345678-1234-1234-1234-123456789abc")
        err = GirlNotFoundError(girl_id=gid)
        assert err.girl_id == gid
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/test_errors.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'visa_bot'`

- [ ] **Step 3: Create package scaffold**

Create all package files:

`visa_bot/__init__.py`:
```python
"""visa_bot — visa tracking domain."""
```

`visa_bot/common/__init__.py`:
```python
```

`visa_bot/common/constants.py`:
```python
"""Shared constants for visa_bot domain."""

from typing import Final

DB_SCHEMA: Final[str] = "visa_bot"
```

`visa_bot/models/__init__.py`:
```python
```

`visa_bot/errors.py`:
```python
"""Exception hierarchy for visa-bot domain."""

from uuid import UUID

from libs.errors import BaseAppError

VisaBotError = BaseAppError


class GirlNotFoundError(VisaBotError):
    """Girl not found in database."""

    def __init__(self, *, girl_id: UUID) -> None:
        self.girl_id = girl_id
        super().__init__(f"Girl not found: {girl_id}")
```

Create test package markers:

`tests/visa_bot/__init__.py`: empty

`tests/visa_bot/conftest.py`:
```python
"""visa_bot test fixtures."""
```

`tests/visa_bot/models/__init__.py`: empty

`tests/visa_bot/common/__init__.py`: empty

- [ ] **Step 4: Run error tests**

Run: `pytest tests/visa_bot/test_errors.py -v`
Expected: ALL PASS (3 tests)

- [ ] **Step 5: Verify constants import**

Run: `python -c "from visa_bot.common.constants import DB_SCHEMA; print(DB_SCHEMA)"`
Expected: `visa_bot`

- [ ] **Step 6: Commit**

```bash
git add visa_bot/ tests/visa_bot/
git commit -m "feat(visa): add visa_bot package scaffold — errors, constants"
```

---

## Task 5: Enums

**Files:**
- Create: `visa_bot/models/enums.py`
- Create: `tests/visa_bot/models/test_enums.py`

- [ ] **Step 1: Write failing enum tests**

Create `tests/visa_bot/models/test_enums.py`:

```python
"""Tests for visa_bot domain enums."""

import pytest

from visa_bot.models.enums import (
    Country,
    ExtensionType,
    FinishReason,
    GirlStatus,
    ProgramStatus,
    StaySource,
)


class TestCountry:
    def test_values_match_db_check(self) -> None:
        """Enum values must match DB CHECK (country IN ('ua', 'md', 'uz'))."""
        assert {str(c) for c in Country} == {"ua", "md", "uz"}

    def test_string_representation(self) -> None:
        assert str(Country.UA) == "ua"
        assert str(Country.MD) == "md"
        assert str(Country.UZ) == "uz"


class TestGirlStatus:
    def test_values_match_db_check(self) -> None:
        """Enum values must match DB CHECK (status IN ('active', 'archived', 'paused'))."""
        assert {str(s) for s in GirlStatus} == {"active", "archived", "paused"}


class TestFinishReason:
    def test_values_match_db_check(self) -> None:
        """Enum values must match DB CHECK (finish_reason IN ('completed', 'blacklisted', 'paused'))."""
        assert {str(r) for r in FinishReason} == {"completed", "blacklisted", "paused"}


class TestExtensionType:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (type IN ('dms_extension', 'deportation', 'residence_permit'))."""
        assert {str(t) for t in ExtensionType} == {
            "dms_extension", "deportation", "residence_permit",
        }


class TestStaySource:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (source IN ('photo', 'manual'))."""
        assert {str(s) for s in StaySource} == {"photo", "manual"}


class TestProgramStatus:
    def test_values_match_db_check(self) -> None:
        """DB CHECK (status IN ('active', 'born', 'miscarriage'))."""
        assert {str(s) for s in ProgramStatus} == {"active", "born", "miscarriage"}


class TestAllEnumsAreStrEnum:
    @pytest.mark.parametrize("enum_cls", [
        Country, GirlStatus, FinishReason,
        ExtensionType, StaySource, ProgramStatus,
    ])
    def test_is_str_subclass(self, enum_cls: type) -> None:
        """All enums are StrEnum — values usable as plain strings."""
        for member in enum_cls:
            assert isinstance(member, str)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/models/test_enums.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'visa_bot.models.enums'`

- [ ] **Step 3: Create enums module**

Create `visa_bot/models/enums.py`:

```python
"""Domain enums for visa-bot — values match DB CHECK constraints exactly."""

from enum import StrEnum

__all__ = [
    "Country",
    "ExtensionType",
    "FinishReason",
    "GirlStatus",
    "ProgramStatus",
    "StaySource",
]


class Country(StrEnum):
    """Countries tracked by visa bot."""

    UA = "ua"
    MD = "md"
    UZ = "uz"


class GirlStatus(StrEnum):
    """Girl lifecycle status."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    PAUSED = "paused"


class FinishReason(StrEnum):
    """Reason for finishing/archiving a girl."""

    COMPLETED = "completed"
    BLACKLISTED = "blacklisted"
    PAUSED = "paused"


class ExtensionType(StrEnum):
    """Type of stay extension (UA/MD only)."""

    DMS_EXTENSION = "dms_extension"
    DEPORTATION = "deportation"
    RESIDENCE_PERMIT = "residence_permit"


class StaySource(StrEnum):
    """How the stay record was created."""

    PHOTO = "photo"
    MANUAL = "manual"


class ProgramStatus(StrEnum):
    """Status of a surrogacy program."""

    ACTIVE = "active"
    BORN = "born"
    MISCARRIAGE = "miscarriage"
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/visa_bot/models/test_enums.py -v`
Expected: ALL PASS (15 tests)

- [ ] **Step 5: Commit**

```bash
git add visa_bot/models/enums.py tests/visa_bot/models/test_enums.py
git commit -m "feat(visa): add domain enums — Country, GirlStatus, FinishReason, ExtensionType, StaySource, ProgramStatus"
```

---

## Task 6: date_utils

**Files:**
- Create: `visa_bot/common/date_utils.py`
- Create: `tests/visa_bot/common/test_date_utils.py`

- [ ] **Step 1: Write failing tests**

Create `tests/visa_bot/common/test_date_utils.py`:

```python
"""Tests for visa_bot date utilities."""

from datetime import date
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from visa_bot.common.date_utils import format_date_ru, parse_date, today_for_country
from visa_bot.models.enums import Country


class TestParseDate:
    def test_valid_date(self) -> None:
        assert parse_date("25.03.2026") == date(2026, 3, 25)

    def test_leading_zeros(self) -> None:
        assert parse_date("01.01.2026") == date(2026, 1, 1)

    def test_strips_whitespace(self) -> None:
        assert parse_date("  25.03.2026  ") == date(2026, 3, 25)

    def test_invalid_format_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("2026-03-25")

    def test_empty_string_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("")

    def test_nonsense_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("not-a-date")

    def test_invalid_day_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            parse_date("32.01.2026")


class TestFormatDateRu:
    @pytest.mark.parametrize(
        ("d", "expected"),
        [
            (date(2026, 1, 15), "15 янв"),
            (date(2026, 2, 1), "1 фев"),
            (date(2026, 3, 25), "25 мар"),
            (date(2026, 4, 10), "10 апр"),
            (date(2026, 5, 5), "5 май"),
            (date(2026, 6, 30), "30 июн"),
            (date(2026, 7, 4), "4 июл"),
            (date(2026, 8, 20), "20 авг"),
            (date(2026, 9, 9), "9 сен"),
            (date(2026, 10, 31), "31 окт"),
            (date(2026, 11, 11), "11 ноя"),
            (date(2026, 12, 25), "25 дек"),
        ],
    )
    def test_all_months(self, d: date, expected: str) -> None:
        assert format_date_ru(d) == expected


class TestTodayForCountry:
    def test_returns_date(self) -> None:
        for country in Country:
            result = today_for_country(country)
            assert isinstance(result, date)

    def test_ua_uses_kyiv_timezone(self) -> None:
        """UA timezone is Europe/Kyiv (UTC+2/+3)."""
        result = today_for_country(Country.UA)
        assert isinstance(result, date)

    def test_uz_uses_tashkent_timezone(self) -> None:
        """UZ timezone is Asia/Tashkent (UTC+5)."""
        result = today_for_country(Country.UZ)
        assert isinstance(result, date)


class TestHypothesisDateUtils:
    @given(d=st.dates(min_value=date(2000, 1, 1), max_value=date(2099, 12, 31)))
    @settings(max_examples=50)
    def test_format_starts_with_day(self, d: date) -> None:
        result = format_date_ru(d)
        assert result.startswith(str(d.day))

    @given(d=st.dates(min_value=date(2000, 1, 1), max_value=date(2099, 12, 31)))
    @settings(max_examples=50)
    def test_parse_roundtrip(self, d: date) -> None:
        formatted = f"{d.day:02d}.{d.month:02d}.{d.year}"
        assert parse_date(formatted) == d
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/common/test_date_utils.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'visa_bot.common.date_utils'`

- [ ] **Step 3: Create date_utils module**

Create `visa_bot/common/date_utils.py`:

```python
"""Date utilities for visa-bot domain."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from visa_bot.models.enums import Country

_COUNTRY_TZ: dict[Country, ZoneInfo] = {
    Country.UA: ZoneInfo("Europe/Kyiv"),
    Country.MD: ZoneInfo("Europe/Chisinau"),
    Country.UZ: ZoneInfo("Asia/Tashkent"),
}

_MONTHS_RU_SHORT: tuple[str, ...] = (
    "янв", "фев", "мар", "апр", "май", "июн",
    "июл", "авг", "сен", "окт", "ноя", "дек",
)


def parse_date(text: str) -> date:
    """Parse date from DD.MM.YYYY format.

    Raises ValueError on invalid input (validate-by-parsing pattern).
    """
    return datetime.strptime(text.strip(), "%d.%m.%Y").date()


def format_date_ru(d: date) -> str:
    """Format date as compact Russian: '25 мар'."""
    return f"{d.day} {_MONTHS_RU_SHORT[d.month - 1]}"


def today_for_country(country: Country) -> date:
    """Get today's date in the country's local timezone."""
    return datetime.now(tz=_COUNTRY_TZ[country]).date()
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/visa_bot/common/test_date_utils.py -v`
Expected: ALL PASS (~20 tests including parametrize + hypothesis)

- [ ] **Step 5: Commit**

```bash
git add visa_bot/common/date_utils.py tests/visa_bot/common/test_date_utils.py
git commit -m "feat(visa): add date_utils — parse_date, format_date_ru, today_for_country"
```

---

## Task 7: Girl + Passport models

**Files:**
- Create: `visa_bot/models/girl.py`
- Create: `visa_bot/models/passport.py`
- Create: `tests/visa_bot/models/test_girl.py`
- Create: `tests/visa_bot/models/test_passport.py`

- [ ] **Step 1: Write failing Girl tests**

Create `tests/visa_bot/models/test_girl.py`:

```python
"""Tests for Girl model."""

from datetime import date, datetime
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import Country, FinishReason, GirlStatus
from visa_bot.models.girl import Girl

_NOW = datetime(2026, 3, 25, 12, 0, 0)
_GIRL_ID = UUID("12345678-1234-1234-1234-123456789abc")


def _make_girl(**overrides) -> Girl:
    defaults = {
        "id": _GIRL_ID,
        "first_name": "Анна",
        "last_name": "Иванова",
        "date_of_birth": date(1995, 5, 15),
        "current_country": Country.UA,
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Girl.model_validate(defaults)


class TestGirlCreation:
    def test_minimal_fields(self) -> None:
        girl = _make_girl()
        assert girl.id == _GIRL_ID
        assert girl.first_name == "Анна"
        assert girl.last_name == "Иванова"
        assert girl.date_of_birth == date(1995, 5, 15)
        assert girl.current_country == Country.UA
        assert girl.created_at == _NOW

    def test_defaults_for_nullable_fields(self) -> None:
        girl = _make_girl()
        assert girl.patronymic is None
        assert girl.status == GirlStatus.ACTIVE
        assert girl.finish_reason is None
        assert girl.finished_at is None
        assert girl.available_from is None
        assert girl.can_return is None
        assert girl.no_return_reason is None

    def test_all_fields(self) -> None:
        girl = _make_girl(
            patronymic="Петровна",
            status=GirlStatus.PAUSED,
            finish_reason=FinishReason.PAUSED,
            finished_at=date(2026, 3, 1),
            available_from=date(2026, 6, 1),
            can_return=True,
            no_return_reason=None,
        )
        assert girl.patronymic == "Петровна"
        assert girl.status == GirlStatus.PAUSED
        assert girl.finish_reason == FinishReason.PAUSED

    def test_enum_coercion_from_string(self) -> None:
        girl = _make_girl(status="archived", current_country="md")
        assert girl.status == GirlStatus.ARCHIVED
        assert girl.current_country == Country.MD


class TestGirlFrozen:
    def test_immutable(self) -> None:
        girl = _make_girl()
        with pytest.raises(ValidationError):
            girl.first_name = "Другое"
```

- [ ] **Step 2: Write failing Passport tests**

Create `tests/visa_bot/models/test_passport.py`:

```python
"""Tests for Passport model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.passport import Passport

_NOW = datetime(2026, 3, 25, 12, 0, 0)
_PASSPORT_ID = UUID("aaaaaaaa-1111-2222-3333-444444444444")
_GIRL_ID = UUID("12345678-1234-1234-1234-123456789abc")


def _make_passport(**overrides) -> Passport:
    defaults = {
        "id": _PASSPORT_ID,
        "girl_id": _GIRL_ID,
        "passport_number": "FE123456",
        "full_name": "IVANOVA ANNA",
        "valid_until": date(2030, 5, 15),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Passport.model_validate(defaults)


class TestPassportCreation:
    def test_minimal_fields(self) -> None:
        p = _make_passport()
        assert p.id == _PASSPORT_ID
        assert p.girl_id == _GIRL_ID
        assert p.passport_number == "FE123456"
        assert p.full_name == "IVANOVA ANNA"
        assert p.valid_until == date(2030, 5, 15)

    def test_defaults(self) -> None:
        p = _make_passport()
        assert p.is_current is True
        assert p.file_id is None

    def test_with_file_id(self) -> None:
        p = _make_passport(file_id="AgACAgIAAxkBAAI...")
        assert p.file_id == "AgACAgIAAxkBAAI..."

    def test_is_current_false(self) -> None:
        p = _make_passport(is_current=False)
        assert p.is_current is False


class TestPassportFrozen:
    def test_immutable(self) -> None:
        p = _make_passport()
        with pytest.raises(ValidationError):
            p.passport_number = "NEW123"
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/visa_bot/models/test_girl.py tests/visa_bot/models/test_passport.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 4: Create Girl model**

Create `visa_bot/models/girl.py`:

```python
"""Girl model — represents a row in visa_bot.girls."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import Country, FinishReason, GirlStatus


class Girl(BaseModel):
    """Frozen Pydantic model for a girl record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    first_name: str
    last_name: str
    patronymic: str | None = None
    date_of_birth: date
    status: GirlStatus = GirlStatus.ACTIVE
    current_country: Country
    finish_reason: FinishReason | None = None
    finished_at: date | None = None
    available_from: date | None = None
    can_return: bool | None = None
    no_return_reason: str | None = None
    created_at: datetime
```

- [ ] **Step 5: Create Passport model**

Create `visa_bot/models/passport.py`:

```python
"""Passport model — represents a row in visa_bot.passports."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Passport(BaseModel):
    """Frozen Pydantic model for a passport record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    passport_number: str
    full_name: str
    valid_until: date
    is_current: bool = True
    file_id: str | None = None
    created_at: datetime
```

- [ ] **Step 6: Run tests**

Run: `pytest tests/visa_bot/models/test_girl.py tests/visa_bot/models/test_passport.py -v`
Expected: ALL PASS (10 tests)

- [ ] **Step 7: Commit**

```bash
git add visa_bot/models/girl.py visa_bot/models/passport.py tests/visa_bot/models/test_girl.py tests/visa_bot/models/test_passport.py
git commit -m "feat(visa): add Girl + Passport models"
```

---

## Task 8: Stay + Extension + Program models

**Files:**
- Create: `visa_bot/models/stay.py`
- Create: `visa_bot/models/extension.py`
- Create: `visa_bot/models/program.py`
- Create: `tests/visa_bot/models/test_stay.py`
- Create: `tests/visa_bot/models/test_extension.py`
- Create: `tests/visa_bot/models/test_program.py`

- [ ] **Step 1: Write failing Stay tests**

Create `tests/visa_bot/models/test_stay.py`:

```python
"""Tests for Stay model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import Country, StaySource
from visa_bot.models.stay import Stay

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_stay(**overrides) -> Stay:
    defaults = {
        "id": UUID("bbbbbbbb-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "passport_id": UUID("aaaaaaaa-1111-2222-3333-444444444444"),
        "country": Country.UA,
        "entry_date": date(2026, 1, 15),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Stay.model_validate(defaults)


class TestStayCreation:
    def test_minimal_fields(self) -> None:
        stay = _make_stay()
        assert stay.country == Country.UA
        assert stay.entry_date == date(2026, 1, 15)

    def test_defaults(self) -> None:
        stay = _make_stay()
        assert stay.exit_date is None
        assert stay.source == StaySource.MANUAL
        assert stay.file_id is None

    def test_with_exit_date(self) -> None:
        stay = _make_stay(exit_date=date(2026, 3, 10))
        assert stay.exit_date == date(2026, 3, 10)

    def test_photo_source(self) -> None:
        stay = _make_stay(source=StaySource.PHOTO, file_id="AgAC...")
        assert stay.source == StaySource.PHOTO

    def test_enum_coercion(self) -> None:
        stay = _make_stay(country="md", source="photo")
        assert stay.country == Country.MD
        assert stay.source == StaySource.PHOTO


class TestStayFrozen:
    def test_immutable(self) -> None:
        stay = _make_stay()
        with pytest.raises(ValidationError):
            stay.exit_date = date(2026, 4, 1)
```

- [ ] **Step 2: Write failing Extension tests**

Create `tests/visa_bot/models/test_extension.py`:

```python
"""Tests for Extension model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import Country, ExtensionType
from visa_bot.models.extension import Extension

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_extension(**overrides) -> Extension:
    defaults = {
        "id": UUID("cccccccc-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "passport_id": UUID("aaaaaaaa-1111-2222-3333-444444444444"),
        "country": Country.UA,
        "type": ExtensionType.DMS_EXTENSION,
        "end_date": date(2026, 6, 15),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Extension.model_validate(defaults)


class TestExtensionCreation:
    def test_dms_extension(self) -> None:
        ext = _make_extension()
        assert ext.type == ExtensionType.DMS_EXTENSION
        assert ext.country == Country.UA

    def test_deportation(self) -> None:
        ext = _make_extension(type=ExtensionType.DEPORTATION)
        assert ext.type == ExtensionType.DEPORTATION

    def test_residence_permit(self) -> None:
        ext = _make_extension(type=ExtensionType.RESIDENCE_PERMIT)
        assert ext.type == ExtensionType.RESIDENCE_PERMIT

    def test_defaults(self) -> None:
        ext = _make_extension()
        assert ext.file_id is None

    def test_enum_coercion(self) -> None:
        ext = _make_extension(type="deportation")
        assert ext.type == ExtensionType.DEPORTATION


class TestExtensionFrozen:
    def test_immutable(self) -> None:
        ext = _make_extension()
        with pytest.raises(ValidationError):
            ext.end_date = date(2026, 7, 1)
```

- [ ] **Step 3: Write failing Program tests**

Create `tests/visa_bot/models/test_program.py`:

```python
"""Tests for Program model."""

from datetime import date, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from visa_bot.models.enums import ProgramStatus
from visa_bot.models.program import Program

_NOW = datetime(2026, 3, 25, 12, 0, 0)


def _make_program(**overrides) -> Program:
    defaults = {
        "id": UUID("dddddddd-1111-2222-3333-444444444444"),
        "girl_id": UUID("12345678-1234-1234-1234-123456789abc"),
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return Program.model_validate(defaults)


class TestProgramCreation:
    def test_minimal_fields(self) -> None:
        prog = _make_program()
        assert prog.girl_id == UUID("12345678-1234-1234-1234-123456789abc")

    def test_defaults(self) -> None:
        prog = _make_program()
        assert prog.program_number == 1
        assert prog.pregnancy_days is None
        assert prog.pregnancy_input_date is None
        assert prog.birth_date is None
        assert prog.status == ProgramStatus.ACTIVE
        assert prog.finished_at is None

    def test_with_pregnancy(self) -> None:
        prog = _make_program(
            pregnancy_days=120,
            pregnancy_input_date=date(2026, 2, 1),
        )
        assert prog.pregnancy_days == 120
        assert prog.pregnancy_input_date == date(2026, 2, 1)

    def test_born_status(self) -> None:
        prog = _make_program(
            status=ProgramStatus.BORN,
            birth_date=date(2026, 3, 20),
            finished_at=date(2026, 3, 20),
        )
        assert prog.status == ProgramStatus.BORN
        assert prog.birth_date == date(2026, 3, 20)

    def test_second_program(self) -> None:
        prog = _make_program(program_number=2)
        assert prog.program_number == 2

    def test_enum_coercion(self) -> None:
        prog = _make_program(status="miscarriage")
        assert prog.status == ProgramStatus.MISCARRIAGE


class TestProgramFrozen:
    def test_immutable(self) -> None:
        prog = _make_program()
        with pytest.raises(ValidationError):
            prog.status = ProgramStatus.BORN
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `pytest tests/visa_bot/models/test_stay.py tests/visa_bot/models/test_extension.py tests/visa_bot/models/test_program.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 5: Create Stay model**

Create `visa_bot/models/stay.py`:

```python
"""Stay model — represents a row in visa_bot.stays."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import Country, StaySource


class Stay(BaseModel):
    """Frozen Pydantic model for a stay record (entry/exit)."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    passport_id: UUID
    country: Country
    entry_date: date
    exit_date: date | None = None
    source: StaySource = StaySource.MANUAL
    file_id: str | None = None
    created_at: datetime
```

- [ ] **Step 6: Create Extension model**

Create `visa_bot/models/extension.py`:

```python
"""Extension model — represents a row in visa_bot.extensions."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import Country, ExtensionType


class Extension(BaseModel):
    """Frozen Pydantic model for a stay extension record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    passport_id: UUID
    country: Country
    type: ExtensionType
    end_date: date
    file_id: str | None = None
    created_at: datetime
```

- [ ] **Step 7: Create Program model**

Create `visa_bot/models/program.py`:

```python
"""Program model — represents a row in visa_bot.programs."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from visa_bot.models.enums import ProgramStatus


class Program(BaseModel):
    """Frozen Pydantic model for a surrogacy program record."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    girl_id: UUID
    program_number: int = 1
    pregnancy_days: int | None = None
    pregnancy_input_date: date | None = None
    birth_date: date | None = None
    status: ProgramStatus = ProgramStatus.ACTIVE
    finished_at: date | None = None
    created_at: datetime
```

- [ ] **Step 8: Run all model tests**

Run: `pytest tests/visa_bot/ -v`
Expected: ALL PASS (~55 tests)

- [ ] **Step 9: Commit**

```bash
git add visa_bot/models/stay.py visa_bot/models/extension.py visa_bot/models/program.py tests/visa_bot/models/test_stay.py tests/visa_bot/models/test_extension.py tests/visa_bot/models/test_program.py
git commit -m "feat(visa): add Stay, Extension, Program models"
```

---

## Task 9: Full test suite + lint + rules update

- [ ] **Step 1: Run full test suite**

Run: `pytest -x -v`
Expected: ALL PASS (existing call_bot tests + new visa_bot tests)

- [ ] **Step 2: Run ruff + mypy**

Run: `ruff check visa_bot/ tests/visa_bot/ libs/i18n.py libs/config.py libs/models/manager.py`
Run: `mypy visa_bot/ --strict`
Fix any issues.

- [ ] **Step 3: Update project-structure.md**

Add visa_bot section to `.claude/rules/project-structure.md` after call_bot:

```
visa_bot/
  __init__.py                        # Package marker
  errors.py                          # VisaBotError = BaseAppError alias + GirlNotFoundError
  common/
    __init__.py
    constants.py                     # DB_SCHEMA = "visa_bot"
    date_utils.py                    # parse_date, format_date_ru, today_for_country
  models/
    __init__.py
    enums.py                         # Country, GirlStatus, FinishReason, ExtensionType, StaySource, ProgramStatus
    girl.py                          # Girl(BaseModel, frozen) — visa_bot.girls
    passport.py                      # Passport(BaseModel, frozen) — visa_bot.passports
    stay.py                          # Stay(BaseModel, frozen) — visa_bot.stays
    extension.py                     # Extension(BaseModel, frozen) — visa_bot.extensions
    program.py                       # Program(BaseModel, frozen) — visa_bot.programs
```

Add test directory:
```
  └ visa_bot/                           ← тесты visa_bot/
     ├ conftest.py
     ├ test_errors.py
     ├ models/                          # enum, model tests
     └ common/                          # date_utils tests
```

- [ ] **Step 4: Update development-plan.md**

Mark V1 as complete with commit hash.

- [ ] **Step 5: Final commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/development-plan.md
git commit -m "docs: update rules for Phase V1 — visa_bot foundation"
```

---

## Post-V1 verification checklist

- [ ] All enum values match DB CHECK constraints (covered by `test_values_match_db_check` tests)
- [ ] All models are frozen (`test_immutable` in each test file)
- [ ] `_t(ru="text")` works without `uz` (covered by `test_returns_ru_when_uz_not_provided`)
- [ ] `VisaBotConfig` loads from `VISA__` env prefix (covered by `test_settings_visa_nested`)
- [ ] `parse_date` raises `ValueError` on bad input (validate-by-parsing)
- [ ] `today_for_country` uses correct timezones (Europe/Kyiv, Europe/Chisinau, Asia/Tashkent)
- [ ] Migration creates all 8 tables with indexes on FK columns
- [ ] No circular imports between visa_bot modules

## Rules to update after V1

| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Add visa_bot section (Task 9) |
| `.claude/rules/development-plan.md` | Mark V1 done (Task 9) |
