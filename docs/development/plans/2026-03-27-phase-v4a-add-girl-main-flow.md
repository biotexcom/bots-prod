# Phase V4a: Add Girl — Main Flow

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** OCR passport photo (Textract → Gemini), create girl + passport in DB. Happy path only — no duplicate detection (V4b).

**Architecture:** OCR infra (Textract, Gemini, pipeline) moves to shared libs provider so both call_bot and visa_bot can use it. Visa-specific `VisaPassportRecognizer` has its own prompt and `PassportOcrResult` model. `AddGirlService` orchestrates two repo calls (create girl + passport). Handler follows existing call_bot topic handler pattern: callback entry → FSM state → photo → OCR → create → edit message.

**Tech Stack:** aiogram 3.x, Dishka DI, structlog, stamina retry, Pydantic, pytest-asyncio, MockTelegramBot

**Spec:** `docs/visa/girls/add-girl.md` (main flow section only)

---

## File Structure

### New files

| File | Purpose |
|------|---------|
| `libs/providers/ocr.py` | Shared OCR infra provider (APP: TextractService, GeminiService, OcrPipeline) |
| `visa_bot/models/ocr.py` | `PassportOcrResult(BaseModel)` — Gemini structured output for visa passport |
| `visa_bot/services/passport_ocr.py` | `VisaPassportRecognizer` — visa-specific prompt + validation |
| `visa_bot/services/protocols.py` | `PassportPhotoRecognizer` + `GirlCreator` protocols |
| `visa_bot/models/add_girl_result.py` | `AddGirlResult(frozen dataclass)` — service result |
| `visa_bot/services/add_girl_service.py` | `AddGirlService` — create girl + passport |
| `visa_bot/features/topic/templates/add_girl.py` | `AddGirlTemplates` — all user-facing texts |
| `visa_bot/features/topic/handlers/add_girl/__init__.py` | `create_router()` — assembles sub-routers |
| `visa_bot/features/topic/handlers/add_girl/photo.py` | Callback entry + photo + OCR + create girl |
| *(V4b)* `visa_bot/features/topic/handlers/add_girl/duplicate_confirm.py` | V4b: "Да/Нет" callback по ФИО+ДР (уровень 2) |
| *(V4b)* `visa_bot/features/topic/handlers/add_girl/blacklist_restore.py` | V4b: "Да/Нет" callback ЧС |
| *(V4b)* `visa_bot/features/topic/handlers/add_girl/restore_reason.py` | V4b: текстовый ввод причины восстановления из ЧС |
| `visa_bot/providers/ocr.py` | `VisaOcrProvider` (APP: VisaPassportRecognizer) |
| `visa_bot/providers/add_girl.py` | `AddGirlProvider` (REQUEST: AddGirlService) |
| `tests/visa_bot/models/test_ocr.py` | PassportOcrResult tests |
| `tests/visa_bot/services/test_passport_ocr.py` | VisaPassportRecognizer tests |
| `tests/visa_bot/services/test_add_girl_service.py` | AddGirlService tests |
| `tests/visa_bot/features/topic/test_add_girl_templates.py` | Template tests |
| `tests/visa_bot/features/topic/test_add_girl_handler.py` | Handler tests with MockTelegramBot |
| `tests/libs/providers/test_ocr_provider.py` | Shared OCR provider tests |

### Modified files

| File | What changes |
|------|-------------|
| `libs/config.py` | Move OCR config (gemini_api_key, aws_textract_*) from CallBotConfig to Settings root |
| `libs/providers/__init__.py` | Include OcrInfraProvider in `get_libs_providers()` |
| `call_bot/providers/ocr.py` | Remove TextractService/GeminiService/OcrPipeline provides (now from libs); only CallPassportRecognizer |
| `visa_bot/common/date_utils.py` | Add `format_date_full_ru(d: date) -> str` ("29 Июл 1990") |
| `visa_bot/features/topic/states.py` | Add `waiting_passport_photo` FSM state |
| `visa_bot/features/topic/__init__.py` | Add ContentFilter rule for `waiting_passport_photo` |
| `visa_bot/features/topic/handlers/__init__.py` | Include add_girl sub-router |
| `visa_bot/features/topic/templates/__init__.py` | Re-export AddGirlTemplates |
| `.env.example` | Move OCR env vars from `CALL__` section to root |

### Rules update after implementation

| File | What changes |
|------|-------------|
| `.claude/rules/project-structure.md` | Add visa_bot/models/add_girl_result.py, services/protocols.py, passport_ocr.py, add_girl_service.py, models/ocr.py, providers/ocr.py, providers/add_girl.py, handlers/add_girl/ (\_\_init\_\_.py + photo.py), templates/add_girl.py; add libs/providers/ocr.py |
| `.claude/rules/dependency-injection.md` | Add note about OcrInfraProvider in libs (shared between domains) |
| `.claude/rules/development-plan.md` | Mark V4a as done |

---

## Task 1: Move OCR config to shared Settings

OCR infrastructure (Textract + Gemini) is shared between call_bot and visa_bot. Config must be at root Settings level, not nested in CallBotConfig.

**Files:**
- Modify: `libs/config.py`
- Modify: `call_bot/providers/ocr.py`
- Modify: `.env.example`

- [ ] **Step 1: Update libs/config.py — move OCR fields to Settings**

```python
# In CallBotConfig: REMOVE these 4 fields:
#   gemini_api_key: str = ""
#   aws_textract_access_key_id: str = ""
#   aws_textract_secret_access_key: str = ""
#   aws_textract_region_name: str = "us-east-1"

# In Settings: ADD these 4 fields (after redis_url):
    # OCR services (AWS Textract + Google Gemini) — shared by all bots
    gemini_api_key: str = ""
    aws_textract_access_key_id: str = ""
    aws_textract_secret_access_key: str = ""
    aws_textract_region_name: str = ""
```

- [ ] **Step 2: Update call_bot/providers/ocr.py — read from settings root**

Change `settings.call.aws_textract_access_key_id` → `settings.aws_textract_access_key_id` etc., and `settings.call.gemini_api_key` → `settings.gemini_api_key`.

- [ ] **Step 3: Update .env.example**

Move the 4 OCR env vars from `CALL__` section to root section (between Redis and Error topic):

```
# OCR services (AWS Textract + Google Gemini) — shared by all bots
# AWS_TEXTRACT_ACCESS_KEY_ID=your-access-key
# AWS_TEXTRACT_SECRET_ACCESS_KEY=your-secret-key
# AWS_TEXTRACT_REGION_NAME=eu-central-1
# GEMINI_API_KEY=your-gemini-key
```

Remove the old `CALL__AWS_*` and `CALL__GEMINI_*` lines.

- [ ] **Step 4: Run existing tests**

Run: `pytest tests/call_bot/providers/ tests/libs/providers/ -v`
Expected: All pass (config fields are empty strings by default, tests use `.env.test`)

- [ ] **Step 5: Update .env.test**

Rename OCR vars in `.env.test`: `CALL__GEMINI_API_KEY` → `GEMINI_API_KEY`, `CALL__AWS_TEXTRACT_ACCESS_KEY_ID` → `AWS_TEXTRACT_ACCESS_KEY_ID`, `CALL__AWS_TEXTRACT_SECRET_ACCESS_KEY` → `AWS_TEXTRACT_SECRET_ACCESS_KEY`, `CALL__AWS_TEXTRACT_REGION_NAME` → `AWS_TEXTRACT_REGION_NAME`. Also update `.env` on the dev machine if it exists.

- [ ] **Step 6: Commit**

```bash
git add libs/config.py call_bot/providers/ocr.py .env.example
git commit -m "refactor: move OCR config to shared Settings (prep for visa OCR)"
```

---

## Task 2: Extract shared OCR provider to libs

TextractService, GeminiService, OcrPipeline are shared infrastructure — both domains use them. Extract to libs provider. call_bot's OcrProvider keeps only CallPassportRecognizer.

**Files:**
- Create: `libs/providers/ocr.py`
- Modify: `libs/providers/__init__.py`
- Modify: `call_bot/providers/ocr.py`

- [ ] **Step 1: Create libs/providers/ocr.py**

```python
"""OcrInfraProvider — shared OCR infrastructure (APP scope)."""

import boto3
from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from libs.ocr.textract_service import TextractService


class OcrInfraProvider(Provider):
    """Provides shared OCR pipeline components (APP scope)."""

    scope = Scope.APP

    @provide
    def textract_service(self, settings: Settings) -> TextractService:
        client = boto3.client(
            "textract",
            aws_access_key_id=settings.aws_textract_access_key_id,
            aws_secret_access_key=settings.aws_textract_secret_access_key,
            region_name=settings.aws_textract_region_name,
        )
        return TextractService(client)

    @provide
    def gemini_service(self, settings: Settings) -> GeminiService:
        return GeminiService(api_key=settings.gemini_api_key)

    @provide
    def ocr_pipeline(self, textract: TextractService) -> OcrPipeline:
        return OcrPipeline(textract)
```

- [ ] **Step 2: Simplify call_bot/providers/ocr.py**

```python
"""OcrProvider — call_bot passport recognizer."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.services.passport_ocr import CallPassportRecognizer
from call_bot.services.protocols import PassportRecognizer
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline


class OcrProvider(Provider):
    """Provides call_bot passport recognizer (APP scope)."""

    scope = Scope.APP

    @provide
    def passport_recognizer(
        self, pipeline: OcrPipeline, gemini: GeminiService
    ) -> AnyOf[CallPassportRecognizer, PassportRecognizer]:
        return CallPassportRecognizer(pipeline=pipeline, gemini=gemini)
```

- [ ] **Step 3: Update libs/providers/__init__.py**

```python
"""Shared infrastructure providers for all bots."""

from dishka import Provider

from libs.providers.infra import InfraProvider
from libs.providers.manager import ManagerProvider
from libs.providers.ocr import OcrInfraProvider


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots."""
    return [InfraProvider(), ManagerProvider(), OcrInfraProvider()]
```

- [ ] **Step 4: Run full test suite**

Run: `pytest tests/ -x -q`
Expected: All existing tests pass (OcrPipeline, GeminiService, TextractService now from libs provider instead of call_bot provider — same types, no behavior change)

- [ ] **Step 5: Commit**

```bash
git add libs/providers/ocr.py libs/providers/__init__.py call_bot/providers/ocr.py
git commit -m "refactor: extract shared OCR provider to libs"
```

---

## Task 3: Date formatting utility

Add `format_date_full_ru` for displaying dates like "29 Июл 1990" in card text.

**Files:**
- Modify: `visa_bot/common/date_utils.py`
- Test: `tests/visa_bot/common/test_date_utils.py`

- [ ] **Step 1: Write the failing test**

```python
# In tests/visa_bot/common/test_date_utils.py — add to existing tests
from datetime import date
from visa_bot.common.date_utils import format_date_full_ru

@pytest.mark.parametrize(
    ("d", "expected"),
    [
        (date(1990, 7, 29), "29 Июл 1990"),
        (date(2034, 1, 16), "16 Янв 2034"),
        (date(2026, 12, 1), "1 Дек 2026"),
        (date(2000, 3, 5), "5 Мар 2000"),
    ],
)
def test_format_date_full_ru(d: date, expected: str) -> None:
    assert format_date_full_ru(d) == expected
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/visa_bot/common/test_date_utils.py::test_format_date_full_ru -v`
Expected: ImportError (function not defined)

- [ ] **Step 3: Implement format_date_full_ru**

Add to `visa_bot/common/date_utils.py`:

```python
_MONTHS_RU_SHORT_CAPITALIZED: tuple[str, ...] = (
    "Янв", "Фев", "Мар", "Апр", "Май", "Июн",
    "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек",
)


def format_date_full_ru(d: date) -> str:
    """Format date as full Russian: '29 Июл 1990'."""
    return f"{d.day} {_MONTHS_RU_SHORT_CAPITALIZED[d.month - 1]} {d.year}"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/visa_bot/common/test_date_utils.py -v`
Expected: All pass

- [ ] **Step 5: Commit**

```bash
git add visa_bot/common/date_utils.py tests/visa_bot/common/test_date_utils.py
git commit -m "feat(visa): add format_date_full_ru for passport card display"
```

---

## Task 4: PassportOcrResult model

Pydantic model for Gemini structured output. Raw strings for dates (parsed downstream).

**Files:**
- Create: `visa_bot/models/ocr.py`
- Test: `tests/visa_bot/models/test_ocr.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/visa_bot/models/test_ocr.py
from visa_bot.models.ocr import PassportOcrResult


class TestPassportOcrResult:
    def test_full_name_all_parts(self) -> None:
        r = PassportOcrResult(
            last_name="Мирзакаримова",
            first_name="Дильноза",
            middle_name="Азадбековна",
        )
        assert r.full_name() == "Мирзакаримова Дильноза Азадбековна"

    def test_full_name_no_middle(self) -> None:
        r = PassportOcrResult(last_name="Kim", first_name="Anna")
        assert r.full_name() == "Kim Anna"

    def test_full_name_empty(self) -> None:
        r = PassportOcrResult()
        assert r.full_name() == ""

    def test_has_required_fields_all_present(self) -> None:
        r = PassportOcrResult(
            last_name="Test",
            first_name="User",
            date_of_birth="01.01.1990",
            passport_number="FA123456",
            valid_until="01.01.2030",
        )
        assert r.has_required_fields()

    def test_has_required_fields_missing_name(self) -> None:
        r = PassportOcrResult(
            date_of_birth="01.01.1990",
            passport_number="FA123456",
            valid_until="01.01.2030",
        )
        assert not r.has_required_fields()

    def test_has_required_fields_missing_passport(self) -> None:
        r = PassportOcrResult(last_name="A", first_name="B")
        assert not r.has_required_fields()

    def test_frozen(self) -> None:
        r = PassportOcrResult(last_name="A")
        with pytest.raises(Exception):  # noqa: B017
            r.last_name = "B"  # type: ignore[misc]

    def test_from_json(self) -> None:
        raw = '{"last_name": "Kim", "first_name": "Anna", "passport_number": "FA123"}'
        r = PassportOcrResult.model_validate_json(raw)
        assert r.last_name == "Kim"
        assert r.passport_number == "FA123"
        assert r.error is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/visa_bot/models/test_ocr.py -v`
Expected: ImportError

- [ ] **Step 3: Implement PassportOcrResult**

```python
# visa_bot/models/ocr.py
"""Passport OCR result — Gemini structured output for visa passport."""

from pydantic import BaseModel, ConfigDict


class PassportOcrResult(BaseModel):
    """Raw OCR extraction from passport photo.

    Dates are strings (DD.MM.YYYY) — parsed downstream by the recognizer.
    """

    model_config = ConfigDict(frozen=True)

    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    date_of_birth: str | None = None
    passport_number: str | None = None
    valid_until: str | None = None
    error: str | None = None

    def full_name(self) -> str:
        """Join non-None name parts with spaces."""
        return " ".join(
            part for part in (self.last_name, self.first_name, self.middle_name) if part
        )

    def has_required_fields(self) -> bool:
        """Check that all fields needed for girl creation are present."""
        return bool(
            self.last_name
            and self.first_name
            and self.date_of_birth
            and self.passport_number
            and self.valid_until
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/visa_bot/models/test_ocr.py -v`
Expected: All pass

- [ ] **Step 5: Commit**

```bash
git add visa_bot/models/ocr.py tests/visa_bot/models/test_ocr.py
git commit -m "feat(visa): add PassportOcrResult model for OCR extraction"
```

---

## Task 5: VisaPassportRecognizer service + protocol

Visa-specific OCR service: custom prompt for passport data extraction, date validation, required field checks.

**Files:**
- Create: `visa_bot/services/passport_ocr.py`
- Create: `visa_bot/services/protocols.py`
- Test: `tests/visa_bot/services/test_passport_ocr.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/visa_bot/services/test_passport_ocr.py
from unittest.mock import AsyncMock

import pytest

from libs.ocr.errors import OcrExtractionError
from visa_bot.models.ocr import PassportOcrResult
from visa_bot.services.passport_ocr import VisaPassportRecognizer


@pytest.fixture
def pipeline() -> AsyncMock:
    mock = AsyncMock()
    mock.get_raw_text.return_value = "PASSPORT TEXT"
    return mock


@pytest.fixture
def gemini() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def recognizer(pipeline: AsyncMock, gemini: AsyncMock) -> VisaPassportRecognizer:
    return VisaPassportRecognizer(pipeline=pipeline, gemini=gemini)


class TestVisaPassportRecognizer:
    async def test_success_all_fields(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Мирзакаримова",
            first_name="Дильноза",
            middle_name="Азадбековна",
            date_of_birth="29.07.1990",
            passport_number="FA9011248",
            valid_until="16.01.2034",
        )
        bot = AsyncMock()
        result = await recognizer.recognize("file123", bot)
        assert result.last_name == "Мирзакаримова"
        assert result.passport_number == "FA9011248"

    async def test_gemini_error_field_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            error="Фото размыто, текст нечитаемый"
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="Фото размыто"):
            await recognizer.recognize("file123", bot)

    async def test_missing_required_fields_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Kim", first_name="Anna"
            # missing date_of_birth, passport_number, valid_until
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="Не удалось распознать"):
            await recognizer.recognize("file123", bot)

    async def test_invalid_date_of_birth_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Kim",
            first_name="Anna",
            date_of_birth="not-a-date",
            passport_number="FA123",
            valid_until="01.01.2030",
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="дату рождения"):
            await recognizer.recognize("file123", bot)

    async def test_invalid_valid_until_raises(
        self, recognizer: VisaPassportRecognizer, gemini: AsyncMock
    ) -> None:
        gemini.extract.return_value = PassportOcrResult(
            last_name="Kim",
            first_name="Anna",
            date_of_birth="01.01.1990",
            passport_number="FA123",
            valid_until="invalid",
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="срок действия"):
            await recognizer.recognize("file123", bot)

    async def test_protocol_compliance(self) -> None:
        from visa_bot.services.protocols import PassportPhotoRecognizer
        assert isinstance(VisaPassportRecognizer(AsyncMock(), AsyncMock()), PassportPhotoRecognizer)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/services/test_passport_ocr.py -v`
Expected: ImportError

- [ ] **Step 3: Create visa_bot/services/protocols.py**

```python
"""Service protocols for visa_bot domain."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from aiogram import Bot

from visa_bot.models.ocr import PassportOcrResult


@runtime_checkable
class PassportPhotoRecognizer(Protocol):
    """Recognizes passport data from a photo."""

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult: ...
```

- [ ] **Step 4: Implement VisaPassportRecognizer**

```python
# visa_bot/services/passport_ocr.py
"""VisaPassportRecognizer — visa-specific passport OCR."""

from __future__ import annotations

import structlog
from aiogram import Bot

from libs.ocr.errors import OcrExtractionError
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from visa_bot.common.date_utils import parse_date
from visa_bot.models.ocr import PassportOcrResult

logger = structlog.get_logger(__name__)

_PROMPT = """\
Extract data from this foreign passport (загранпаспорт) OCR text.
Return JSON with fields: last_name, first_name, middle_name, date_of_birth, \
passport_number, valid_until, error.
- date_of_birth and valid_until: use DD.MM.YYYY format.
- If a field cannot be determined, set it to null.
- If the text is unreadable or not a passport, set error to the specific reason \
in Russian: which field is unreadable and why (glare, finger, cropped, blurry).
"""


class VisaPassportRecognizer:
    """Passport data extraction: OcrPipeline (raw text) + Gemini (structured)."""

    __slots__ = ("_gemini", "_pipeline")

    def __init__(self, pipeline: OcrPipeline, gemini: GeminiService) -> None:
        self._pipeline = pipeline
        self._gemini = gemini

    async def recognize(self, file_id: str, bot: Bot) -> PassportOcrResult:
        """Full OCR: download → preprocess → Textract → Gemini → validated result."""
        raw_text = await self._pipeline.get_raw_text(file_id, bot)

        result = await self._gemini.extract(
            prompt=_PROMPT,
            raw_text=raw_text,
            schema=PassportOcrResult,
        )
        logger.info(
            "visa_passport_extracted",
            has_error=result.error is not None,
            has_all_fields=result.has_required_fields(),
        )

        if result.error:
            raise OcrExtractionError(result.error)
        if not result.has_required_fields():
            raise OcrExtractionError(
                "Не удалось распознать все данные паспорта. "
                "Убедитесь, что фото чёткое и вся страница видна."
            )
        self._validate_dates(result)
        return result

    @staticmethod
    def _validate_dates(result: PassportOcrResult) -> None:
        """Validate date strings are parseable."""
        assert result.date_of_birth is not None
        assert result.valid_until is not None
        try:
            parse_date(result.date_of_birth)
        except ValueError:
            raise OcrExtractionError(
                f"Не удалось распознать дату рождения: {result.date_of_birth}"
            ) from None
        try:
            parse_date(result.valid_until)
        except ValueError:
            raise OcrExtractionError(
                f"Не удалось распознать срок действия паспорта: {result.valid_until}"
            ) from None
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/visa_bot/services/test_passport_ocr.py -v`
Expected: All pass

- [ ] **Step 6: Commit**

```bash
git add visa_bot/services/protocols.py visa_bot/services/passport_ocr.py tests/visa_bot/services/test_passport_ocr.py
git commit -m "feat(visa): add VisaPassportRecognizer service"
```

---

## Task 6: AddGirlService + result

Service that creates a girl + passport from OCR data. Two repo calls in one service.

**Files:**
- Create: `visa_bot/services/add_girl_service.py`
- Modify: `visa_bot/services/protocols.py`
- Test: `tests/visa_bot/services/test_add_girl_service.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/visa_bot/services/test_add_girl_service.py
from datetime import date, datetime, UTC
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from visa_bot.models.enums import Country, GirlStatus
from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport
from visa_bot.models.add_girl_result import AddGirlResult, AddGirlService


def _make_girl(**overrides) -> Girl:
    defaults = {
        "id": uuid4(),
        "first_name": "Дильноза",
        "last_name": "Мирзакаримова",
        "patronymic": "Азадбековна",
        "date_of_birth": date(1990, 7, 29),
        "status": GirlStatus.ACTIVE,
        "current_country": Country.UZ,
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    return Girl(**(defaults | overrides))


def _make_passport(girl_id, **overrides) -> Passport:
    defaults = {
        "id": uuid4(),
        "girl_id": girl_id,
        "passport_number": "FA9011248",
        "full_name": "MIRZAKARIMOVA DILNOZA",
        "valid_until": date(2034, 1, 16),
        "is_current": True,
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    return Passport(**(defaults | overrides))


@pytest.fixture
def girls_writer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def passport_writer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(girls_writer: AsyncMock, passport_writer: AsyncMock) -> AddGirlService:
    return AddGirlService(girls=girls_writer, passports=passport_writer)


class TestAddGirlService:
    async def test_create_girl_and_passport(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        passport = _make_passport(girl.id)
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = passport

        result = await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        assert isinstance(result, AddGirlResult)
        assert result.girl == girl
        assert result.passport == passport
        girls_writer.create.assert_awaited_once()
        passport_writer.create.assert_awaited_once()

    async def test_create_passes_correct_girl_fields(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        girls_writer.create.assert_awaited_once_with(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            status="active",
            current_country="uz",
        )

    async def test_create_passes_correct_passport_fields(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic=None,
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        passport_writer.create.assert_awaited_once_with(
            girl_id=girl.id,
            passport_number="FA9011248",
            full_name="Мирзакаримова Дильноза",
            valid_until=date(2034, 1, 16),
            is_current=True,
            file_id="AgACAgIAAxk",
        )

    async def test_full_name_includes_patronymic_when_present(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        call_kwargs = passport_writer.create.call_args.kwargs
        assert call_kwargs["full_name"] == "Мирзакаримова Дильноза Азадбековна"

    async def test_result_is_frozen(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        result = await service.create_girl(
            first_name="Test",
            last_name="User",
            patronymic=None,
            date_of_birth=date(1990, 1, 1),
            passport_number="FA123",
            valid_until=date(2030, 1, 1),
            file_id="file",
        )

        with pytest.raises(AttributeError):
            result.girl = girl  # type: ignore[misc]

    async def test_protocol_compliance(self) -> None:
        from visa_bot.services.protocols import GirlCreator
        svc = AddGirlService(girls=AsyncMock(), passports=AsyncMock())
        assert isinstance(svc, GirlCreator)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/services/test_add_girl_service.py -v`
Expected: ImportError

- [ ] **Step 3: Add GirlCreator protocol to protocols.py**

Append to `visa_bot/services/protocols.py`:

```python
from datetime import date

from visa_bot.models.add_girl_result import AddGirlResult


@runtime_checkable
class GirlCreator(Protocol):
    """Creates a new girl with passport from OCR data."""

    async def create_girl(
        self,
        *,
        first_name: str,
        last_name: str,
        patronymic: str | None,
        date_of_birth: date,
        passport_number: str,
        valid_until: date,
        file_id: str,
    ) -> AddGirlResult: ...
```

- [ ] **Step 4: Implement AddGirlService**

First, create `visa_bot/models/add_girl_result.py`:

```python
# visa_bot/models/add_girl_result.py
"""Service result for girl creation."""

from dataclasses import dataclass

from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport


@dataclass(frozen=True, slots=True)
class AddGirlResult:
    """Result of creating a new girl with passport."""

    girl: Girl
    passport: Passport
```

Then, create `visa_bot/services/add_girl_service.py`:

```python
# visa_bot/services/add_girl_service.py
"""AddGirlService — creates a new girl + passport from OCR data."""

from __future__ import annotations

from datetime import date

import structlog

from visa_bot.models.add_girl_result import AddGirlResult
from visa_bot.repositories.protocols import GirlWriter, PassportWriter

logger = structlog.get_logger(__name__)


class AddGirlService:
    """Creates a girl + passport in DB."""

    __slots__ = ("_girls", "_passports")

    def __init__(self, girls: GirlWriter, passports: PassportWriter) -> None:
        self._girls = girls
        self._passports = passports

    async def create_girl(
        self,
        *,
        first_name: str,
        last_name: str,
        patronymic: str | None,
        date_of_birth: date,
        passport_number: str,
        valid_until: date,
        file_id: str,
    ) -> AddGirlResult:
        """Create a new girl and her passport."""
        girl = await self._girls.create(
            first_name=first_name,
            last_name=last_name,
            patronymic=patronymic,
            date_of_birth=date_of_birth,
            status="active",
            current_country="uz",
        )
        full_name = " ".join(
            part for part in (last_name, first_name, patronymic) if part
        )
        passport = await self._passports.create(
            girl_id=girl.id,
            passport_number=passport_number,
            full_name=full_name,
            valid_until=valid_until,
            is_current=True,
            file_id=file_id,
        )
        logger.info("girl_created", girl_id=str(girl.id))
        return AddGirlResult(girl=girl, passport=passport)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/visa_bot/services/test_add_girl_service.py -v`
Expected: All pass

- [ ] **Step 6: Commit**

```bash
git add visa_bot/services/add_girl_service.py visa_bot/services/protocols.py tests/visa_bot/services/test_add_girl_service.py
git commit -m "feat(visa): add AddGirlService for girl + passport creation"
```

---

## Task 7: AddGirlTemplates

All user-facing texts for the add girl flow. Russian only (topic handler).

**Files:**
- Create: `visa_bot/features/topic/templates/add_girl.py`
- Modify: `visa_bot/features/topic/templates/__init__.py`
- Test: `tests/visa_bot/features/topic/test_add_girl_templates.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/visa_bot/features/topic/test_add_girl_templates.py
from datetime import date

from visa_bot.features.topic.templates.add_girl import AddGirlTemplates


class TestAddGirlTemplates:
    def test_ask_passport_photo(self) -> None:
        text = AddGirlTemplates.ask_passport_photo()
        assert "📸" in text
        assert "паспорт" in text.lower()

    def test_processing_photo(self) -> None:
        text = AddGirlTemplates.processing_photo()
        assert "⏳" in text

    def test_girl_added(self) -> None:
        text = AddGirlTemplates.girl_added(
            full_name="Мирзакаримова Дильноза Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
        )
        assert "✅" in text
        assert "Мирзакаримова Дильноза Азадбековна" in text
        assert "29 Июл 1990" in text
        assert "FA9011248" in text
        assert "16 Янв 2034" in text

    def test_ocr_error(self) -> None:
        text = AddGirlTemplates.ocr_error("Фото размыто")
        assert "❌" in text
        assert "Фото размыто" in text

    def test_service_unavailable(self) -> None:
        text = AddGirlTemplates.service_unavailable()
        assert "⚠️" in text

    def test_invalid_document(self) -> None:
        text = AddGirlTemplates.invalid_document()
        assert "фото" in text.lower() or "изображение" in text.lower()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/features/topic/test_add_girl_templates.py -v`
Expected: ImportError

- [ ] **Step 3: Implement AddGirlTemplates**

```python
# visa_bot/features/topic/templates/add_girl.py
"""Templates for add girl flow — Russian only."""

from dataclasses import dataclass
from datetime import date

from libs.i18n import _t
from visa_bot.common.date_utils import format_date_full_ru


@dataclass(frozen=True, slots=True)
class AddGirlTemplates:
    """User-facing texts for adding a girl via passport photo."""

    @staticmethod
    def ask_passport_photo() -> str:
        return _t(ru="📸 Загрузите фото первой страницы загранпаспорта")

    @staticmethod
    def processing_photo() -> str:
        return _t(ru="⏳ Обрабатываю фото...")

    @staticmethod
    def girl_added(
        *,
        full_name: str,
        date_of_birth: date,
        passport_number: str,
        valid_until: date,
    ) -> str:
        return _t(
            ru=(
                f"✅ Девушка добавлена:\n"
                f"{full_name}\n"
                f"Дата рождения: {format_date_full_ru(date_of_birth)}\n"
                f"Паспорт: {passport_number}\n"
                f"Действителен до: {format_date_full_ru(valid_until)}"
            ),
        )

    @staticmethod
    def ocr_error(reason: str) -> str:
        return _t(ru=f"❌ Не удалось распознать паспорт:\n{reason}")

    @staticmethod
    def service_unavailable() -> str:
        return _t(
            ru="⚠️ Сервис распознавания временно недоступен.\nПопробуйте через 2 минуты."
        )

    @staticmethod
    def invalid_document() -> str:
        return _t(ru="❌ Отправьте фото или изображение")
```

- [ ] **Step 4: Update visa_bot/features/topic/templates/__init__.py**

Add re-export:

```python
from visa_bot.features.topic.templates.add_girl import AddGirlTemplates
from visa_bot.features.topic.templates.menu import MenuTemplates

__all__ = ["AddGirlTemplates", "MenuTemplates"]
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/visa_bot/features/topic/test_add_girl_templates.py -v`
Expected: All pass

- [ ] **Step 6: Commit**

```bash
git add visa_bot/features/topic/templates/add_girl.py visa_bot/features/topic/templates/__init__.py tests/visa_bot/features/topic/test_add_girl_templates.py
git commit -m "feat(visa): add AddGirlTemplates for add girl flow"
```

---

## Task 8: FSM states + ContentFilter rule

Add `waiting_passport_photo` FSM state and ContentFilterMiddleware rule.

**Files:**
- Modify: `visa_bot/features/topic/states.py`
- Modify: `visa_bot/features/topic/__init__.py`

- [ ] **Step 1: Update states.py**

```python
"""FSM states for visa_bot topic handlers."""

from aiogram.fsm.state import State, StatesGroup


class VisaTopicSG(StatesGroup):
    """Visa topic FSM states."""

    waiting_passport_photo = State()
```

- [ ] **Step 2: Update __init__.py — add ContentFilter rule**

In `visa_bot/features/topic/__init__.py`, change the ContentFilterMiddleware to include a rule for the new state:

```python
from libs.middleware import ContentFilterMiddleware, ContentRule
from visa_bot.features.topic.states import VisaTopicSG
from visa_bot.features.topic.templates import AddGirlTemplates

# ... inside setup():

    # 2. ContentFilterMiddleware — FSM rules mode
    content_mw = ContentFilterMiddleware(
        default_msg=TopicTemplates.use_menu_buttons(),
        rules={
            VisaTopicSG.waiting_passport_photo.state: ContentRule(
                frozenset({"photo", "document"}),
                AddGirlTemplates.invalid_document(),
            ),
        },
    )
```

- [ ] **Step 3: Run existing tests**

Run: `pytest tests/visa_bot/features/topic/ -v`
Expected: All pass (existing clear/setup tests still work)

- [ ] **Step 4: Commit**

```bash
git add visa_bot/features/topic/states.py visa_bot/features/topic/__init__.py
git commit -m "feat(visa): add waiting_passport_photo FSM state + content filter rule"
```

---

## Task 9: Providers (OCR + AddGirl)

Dishka providers for VisaPassportRecognizer (APP) and AddGirlService (REQUEST).

**Files:**
- Create: `visa_bot/providers/ocr.py`
- Create: `visa_bot/providers/add_girl.py`
- Test: `tests/visa_bot/providers/test_add_girl_provider.py` (add to existing provider tests)

- [ ] **Step 1: Create visa_bot/providers/ocr.py**

```python
"""VisaOcrProvider — visa passport recognizer."""

from dishka import AnyOf, Provider, Scope, provide

from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from visa_bot.services.passport_ocr import VisaPassportRecognizer
from visa_bot.services.protocols import PassportPhotoRecognizer


class VisaOcrProvider(Provider):
    """Provides visa passport recognizer (APP scope)."""

    scope = Scope.APP

    @provide
    def passport_recognizer(
        self, pipeline: OcrPipeline, gemini: GeminiService
    ) -> AnyOf[VisaPassportRecognizer, PassportPhotoRecognizer]:
        return VisaPassportRecognizer(pipeline=pipeline, gemini=gemini)
```

- [ ] **Step 2: Create visa_bot/providers/add_girl.py**

```python
"""AddGirlProvider — girl creation service."""

from dishka import AnyOf, Provider, Scope, provide

from visa_bot.repositories.protocols import GirlWriter, PassportWriter
from visa_bot.services.add_girl_service import AddGirlService
from visa_bot.services.protocols import GirlCreator


class AddGirlProvider(Provider):
    """Provides AddGirlService (REQUEST scope)."""

    scope = Scope.REQUEST

    @provide
    def add_girl_service(
        self, girls: GirlWriter, passports: PassportWriter
    ) -> AnyOf[AddGirlService, GirlCreator]:
        return AddGirlService(girls=girls, passports=passports)
```

- [ ] **Step 3: Write provider compliance test**

Add to existing `tests/visa_bot/providers/` or create new file:

```python
# tests/visa_bot/providers/test_add_girl_provider.py
from visa_bot.services.add_girl_service import AddGirlService
from visa_bot.services.protocols import GirlCreator, PassportPhotoRecognizer
from visa_bot.services.passport_ocr import VisaPassportRecognizer


class TestProviderCompliance:
    def test_add_girl_service_satisfies_protocol(self) -> None:
        assert issubclass(AddGirlService, GirlCreator)

    def test_recognizer_satisfies_protocol(self) -> None:
        assert issubclass(VisaPassportRecognizer, PassportPhotoRecognizer)
```

- [ ] **Step 4: Run tests and verify auto-discovery finds new providers**

Run: `pytest tests/visa_bot/providers/ -v`
Expected: All pass

Verify auto-discovery:
```python
# Quick check — run in Python
from visa_bot.providers import get_all_providers
providers = get_all_providers()
names = [type(p).__name__ for p in providers]
assert "VisaOcrProvider" in names
assert "AddGirlProvider" in names
```

- [ ] **Step 5: Commit**

```bash
git add visa_bot/providers/ocr.py visa_bot/providers/add_girl.py tests/visa_bot/providers/test_add_girl_provider.py
git commit -m "feat(visa): add OCR + AddGirl providers"
```

---

## Task 10: Handler — add_girl.py

The main handler: callback entry point → send "upload photo" → receive photo → OCR → create girl → edit message with result.

**Files:**
- Create: `visa_bot/features/topic/handlers/add_girl/__init__.py`
- Create: `visa_bot/features/topic/handlers/add_girl/photo.py`
- Modify: `visa_bot/features/topic/handlers/__init__.py`
- Modify: `tests/visa_bot/features/topic/conftest.py`
- Test: `tests/visa_bot/features/topic/test_add_girl_handler.py`

- [ ] **Step 1: Update test conftest — add OCR + AddGirl mocks**

In `tests/visa_bot/features/topic/conftest.py`, extend `VisaMockHolder` and `_VisaMockProvider`:

```python
from visa_bot.services.protocols import GirlCreator, PassportPhotoRecognizer

class VisaMockHolder:
    def __init__(self) -> None:
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_auth.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_TG_ID else None
        )
        self.ocr: AsyncMock = AsyncMock(spec=PassportPhotoRecognizer)
        self.girl_creator: AsyncMock = AsyncMock(spec=GirlCreator)


class _VisaMockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: VisaMockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth

    @provide
    def ocr(self) -> PassportPhotoRecognizer:
        return self._holder.ocr

    @provide
    def girl_creator(self) -> GirlCreator:
        return self._holder.girl_creator
```

- [ ] **Step 2: Write handler tests**

```python
# tests/visa_bot/features/topic/test_add_girl_handler.py
from datetime import date, datetime, UTC
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
import pytest_asyncio
from aiogram import Dispatcher

from libs.ocr.errors import OcrApiError, OcrExtractionError
from tests.mock_server import MockTelegramBot
from tests.visa_bot.features.topic.conftest import (
    OWNER_TG_ID,
    VisaMockHolder,
    visa_bot_kwargs,
)
from visa_bot.features.topic.callbacks import VisaMenuAction
from visa_bot.features.topic.templates import AddGirlTemplates
from visa_bot.models.enums import Country, GirlStatus
from visa_bot.models.girl import Girl
from visa_bot.models.ocr import PassportOcrResult
from visa_bot.models.passport import Passport
from visa_bot.models.add_girl_result import AddGirlResult


def _ocr_result(**overrides) -> PassportOcrResult:
    defaults = {
        "last_name": "Мирзакаримова",
        "first_name": "Дильноза",
        "middle_name": "Азадбековна",
        "date_of_birth": "29.07.1990",
        "passport_number": "FA9011248",
        "valid_until": "16.01.2034",
    }
    return PassportOcrResult(**(defaults | overrides))


def _girl_result() -> AddGirlResult:
    girl_id = uuid4()
    return AddGirlResult(
        girl=Girl(
            id=girl_id,
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            status=GirlStatus.ACTIVE,
            current_country=Country.UZ,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
        passport=Passport(
            id=uuid4(),
            girl_id=girl_id,
            passport_number="FA9011248",
            full_name="Мирзакаримова Дильноза Азадбековна",
            valid_until=date(2034, 1, 16),
            is_current=True,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        ),
    )


class TestAddGirlCallback:
    async def test_add_girl_button_asks_for_photo(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        last = bot.get_last_bot_message()
        assert last is not None
        assert "📸" in last.text


class TestAddGirlPhoto:
    async def test_photo_success_creates_girl(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        visa_holder.ocr.recognize.return_value = _ocr_result()
        visa_holder.girl_creator.create_girl.return_value = _girl_result()

        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        await bot.send_photo()

        last = bot.get_last_bot_message()
        assert last is not None
        assert "✅" in last.text
        assert "Мирзакаримова" in last.text
        visa_holder.girl_creator.create_girl.assert_awaited_once()

    async def test_ocr_extraction_error_shows_reason(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        visa_holder.ocr.recognize.side_effect = OcrExtractionError(
            "Фото размыто, текст нечитаемый"
        )

        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        await bot.send_photo()

        last = bot.get_last_bot_message()
        assert last is not None
        assert "❌" in last.text
        assert "Фото размыто" in last.text
        visa_holder.girl_creator.create_girl.assert_not_awaited()

    async def test_ocr_api_error_shows_unavailable(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        visa_holder.ocr.recognize.side_effect = OcrApiError("Textract down")

        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        await bot.send_photo()

        last = bot.get_last_bot_message()
        assert last is not None
        assert "⚠️" in last.text

    async def test_document_image_accepted(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        visa_holder.ocr.recognize.return_value = _ocr_result()
        visa_holder.girl_creator.create_girl.return_value = _girl_result()

        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        await bot.send_document(mime_type="image/jpeg")

        last = bot.get_last_bot_message()
        assert last is not None
        assert "✅" in last.text

    async def test_document_non_image_rejected(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        await bot.send_document(mime_type="application/pdf")

        last = bot.get_last_bot_message()
        assert last is not None
        assert "фото" in last.text.lower() or "изображение" in last.text.lower()
        visa_holder.ocr.recognize.assert_not_awaited()

    async def test_stays_in_state_after_ocr_error(
        self, visa_dp: Dispatcher, visa_holder: VisaMockHolder
    ) -> None:
        """After OCR error, user can send another photo."""
        visa_holder.ocr.recognize.side_effect = [
            OcrExtractionError("Размыто"),
            _ocr_result(),
        ]
        visa_holder.girl_creator.create_girl.return_value = _girl_result()

        bot = MockTelegramBot(visa_dp, user_id=OWNER_TG_ID, **visa_bot_kwargs())
        await bot.click_button(
            callback_data=f"visa_menu:{VisaMenuAction.ADD_GIRL}",
        )
        await bot.send_photo()  # first attempt — error
        await bot.send_photo()  # second attempt — success

        last = bot.get_last_bot_message()
        assert last is not None
        assert "✅" in last.text
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/visa_bot/features/topic/test_add_girl_handler.py -v`
Expected: ImportError (handler not yet created)

- [ ] **Step 4: Implement the handler**

First, create `visa_bot/features/topic/handlers/add_girl/__init__.py`:

```python
# visa_bot/features/topic/handlers/add_girl/__init__.py
"""Add girl flow — assembles sub-routers."""

from aiogram import Router

from visa_bot.features.topic.handlers.add_girl.photo import create_router as create_photo_router


def create_router() -> Router:
    """Create add-girl parent router with sub-routers."""
    router = Router(name="visa_add_girl")
    router.include_router(create_photo_router())
    # V4b: router.include_router(create_duplicate_confirm_router())
    # V4b: router.include_router(create_blacklist_restore_router())
    # V4b: router.include_router(create_restore_reason_router())
    return router
```

Then, create `visa_bot/features/topic/handlers/add_girl/photo.py`:

```python
# visa_bot/features/topic/handlers/add_girl/photo.py
"""Callback entry + passport photo processing via OCR."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from dishka.integrations.aiogram import FromDishka, inject

from libs.common.message_tracker import FSMMessageTracker
from libs.ocr.errors import OcrApiError, OcrExtractionError
from visa_bot.common.date_utils import parse_date
from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.states import VisaTopicSG
from visa_bot.features.topic.templates import AddGirlTemplates
from visa_bot.services.protocols import GirlCreator, PassportPhotoRecognizer

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create photo sub-router for add-girl flow."""
    router = Router(name="visa_add_girl_photo")

    @router.callback_query(
        VisaTopicMenuCallback.filter(F.action == VisaMenuAction.ADD_GIRL)
    )
    async def on_add_girl(callback: CallbackQuery, state: FSMContext) -> None:
        """Menu button → ask for passport photo."""
        assert callback.message is not None
        assert callback.bot is not None
        await callback.answer()
        await state.set_state(VisaTopicSG.waiting_passport_photo)

        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            callback.message.chat.id,
            AddGirlTemplates.ask_passport_photo(),
            message_thread_id=callback.message.message_thread_id,
        )

    @router.message(VisaTopicSG.waiting_passport_photo, F.photo)
    @inject
    async def on_photo_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportPhotoRecognizer],
        creator: FromDishka[GirlCreator],
    ) -> None:
        """Process compressed photo from Telegram."""
        assert message.photo is not None
        assert message.bot is not None
        file_id = message.photo[-1].file_id
        await _process_passport(message, state, ocr, creator, file_id)

    @router.message(VisaTopicSG.waiting_passport_photo, F.document)
    @inject
    async def on_document_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportPhotoRecognizer],
        creator: FromDishka[GirlCreator],
    ) -> None:
        """Process uncompressed document (must be image/*)."""
        assert message.document is not None
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        mime = message.document.mime_type or ""
        if not mime.startswith("image/"):
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                AddGirlTemplates.invalid_document(),
                message_thread_id=message.message_thread_id,
            )
            return

        file_id = message.document.file_id
        await _process_passport(message, state, ocr, creator, file_id)

    return router


async def _process_passport(
    message: Message,
    state: FSMContext,
    ocr: PassportPhotoRecognizer,
    creator: GirlCreator,
    file_id: str,
) -> None:
    """Common passport processing: OCR → create girl → show result."""
    assert message.bot is not None
    bot = message.bot
    chat_id = message.chat.id
    thread_id = message.message_thread_id

    tracker = FSMMessageTracker(state)
    await tracker.track(message.message_id)

    processing_msg_id = await tracker.send_and_track(
        bot, chat_id, AddGirlTemplates.processing_photo(), message_thread_id=thread_id
    )

    try:
        ocr_result = await ocr.recognize(file_id, bot)
    except OcrApiError:
        await _safe_edit(
            bot, chat_id, processing_msg_id,
            AddGirlTemplates.service_unavailable(),
            message_thread_id=thread_id,
        )
        raise
    except OcrExtractionError as exc:
        logger.warning("visa_ocr_extraction_failed", file_id=file_id)
        await _safe_edit(
            bot, chat_id, processing_msg_id,
            AddGirlTemplates.ocr_error(exc.message),
            message_thread_id=thread_id,
        )
        return

    # Parse dates (validated by recognizer — guaranteed not to fail)
    assert ocr_result.date_of_birth is not None
    assert ocr_result.valid_until is not None
    date_of_birth = parse_date(ocr_result.date_of_birth)
    valid_until = parse_date(ocr_result.valid_until)

    # Recognizer guarantees required fields are non-None
    assert ocr_result.first_name is not None
    assert ocr_result.last_name is not None
    assert ocr_result.passport_number is not None

    result = await creator.create_girl(
        first_name=ocr_result.first_name,
        last_name=ocr_result.last_name,
        patronymic=ocr_result.middle_name,
        date_of_birth=date_of_birth,
        passport_number=ocr_result.passport_number,
        valid_until=valid_until,
        file_id=file_id,
    )

    await _safe_edit(
        bot, chat_id, processing_msg_id,
        AddGirlTemplates.girl_added(
            full_name=ocr_result.full_name(),
            date_of_birth=date_of_birth,
            passport_number=result.passport.passport_number,
            valid_until=valid_until,
        ),
        message_thread_id=thread_id,
    )
    await state.set_state(None)
    logger.info("visa_girl_added", girl_id=str(result.girl.id))


async def _safe_edit(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    *,
    message_thread_id: int | None = None,
) -> None:
    """Edit message, fallback to send_message if edit fails."""
    try:
        await bot.edit_message_text(text, chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return
        logger.warning("edit_failed", chat_id=chat_id, error=str(e))
        await bot.send_message(chat_id, text, message_thread_id=message_thread_id)
    except TelegramNotFound:
        logger.warning("message_not_found", chat_id=chat_id)
        await bot.send_message(chat_id, text, message_thread_id=message_thread_id)
```

- [ ] **Step 5: Update handler registration**

In `visa_bot/features/topic/handlers/__init__.py`:

```python
"""Register all visa topic sub-routers."""

from aiogram import Router

from libs.common.clear_handler import create_clear_router
from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.handlers.add_girl import create_router as create_add_girl_router


def register_all(router: Router) -> None:
    """Include all visa topic sub-routers."""
    # Add girl sub-router (before clear — order doesn't matter for callbacks,
    # but keep logical ordering)
    router.include_router(create_add_girl_router())

    router.include_router(
        create_clear_router(
            name="visa_topic_clear",
            callback_cls=VisaTopicMenuCallback,
            action_value=VisaMenuAction.CLEAR,
            log_event="visa_messages_cleared",
        )
    )
```

- [ ] **Step 6: Run handler tests**

Run: `pytest tests/visa_bot/features/topic/test_add_girl_handler.py -v`
Expected: All pass

- [ ] **Step 7: Run full visa_bot test suite**

Run: `pytest tests/visa_bot/ -v`
Expected: All pass

- [ ] **Step 8: Commit**

```bash
git add visa_bot/features/topic/handlers/add_girl/ visa_bot/features/topic/handlers/__init__.py tests/visa_bot/features/topic/conftest.py tests/visa_bot/features/topic/test_add_girl_handler.py
git commit -m "feat(visa): add girl handler — callback + photo + OCR + create"
```

---

## Task 11: Rules update

Update project documentation to reflect new files and structure.

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/development-plan.md`
- Modify: `.claude/rules/dependency-injection.md`

- [ ] **Step 1: Update project-structure.md**

Add under `visa_bot/`:
```
  models/
    ocr.py                           # PassportOcrResult(BaseModel) — Gemini structured output
  services/
    protocols.py                     # PassportPhotoRecognizer, GirlCreator protocols
    passport_ocr.py                  # VisaPassportRecognizer — visa-specific prompt + validation
    add_girl_service.py              # AddGirlService + AddGirlResult — create girl + passport
  providers/
    ocr.py                           # VisaOcrProvider (APP: VisaPassportRecognizer)
    add_girl.py                      # AddGirlProvider (REQUEST: AddGirlService → GirlCreator)
  features/
    topic/
      templates/
        add_girl.py                  # AddGirlTemplates — passport photo + result texts
      handlers/
        add_girl.py                  # callback entry + photo handler → OCR → create girl
```

Add under `libs/`:
```
  providers/
    ocr.py                           # OcrInfraProvider (APP: TextractService, GeminiService, OcrPipeline)
```

- [ ] **Step 2: Update dependency-injection.md**

Add rule about shared OCR provider:
```
13. **OcrInfraProvider in libs** — TextractService, GeminiService, OcrPipeline at APP scope in `libs/providers/ocr.py`. Domain-specific recognizers (CallPassportRecognizer, VisaPassportRecognizer) in their respective domain providers, injecting the shared OcrPipeline + GeminiService
```

- [ ] **Step 3: Update development-plan.md**

Mark V4a as done with commit range reference.

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/dependency-injection.md .claude/rules/development-plan.md
git commit -m "docs: update rules for V4a (add girl, shared OCR provider)"
```

---

## Post-implementation checklist

After all tasks are complete, run the full cycle:

1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — full test suite
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit if needed
6. `/progress` — update PROGRESS.md
