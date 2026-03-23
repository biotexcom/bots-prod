# Phase 50: OCR Generic Refactor

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `libs/ocr/` generic so both call_bot and visa_bot can use it with their own prompts and result models.

**Architecture:** Split OCR into two layers: generic toolkit in `libs/ocr/` (Textract raw text extraction + Gemini structured extraction with any Pydantic schema) and domain-specific recognizers in each bot (`call_bot/services/passport_ocr.py`). Migrate from `google-generativeai` to `google-genai` SDK for native async and structured JSON output.

**Tech Stack:** google-genai SDK, Pydantic BaseModel (structured output schema), stamina (retry), structlog, Dishka DI, pytest

---

## Current State

- `libs/ocr/gemini_service.py` — hardcoded passport prompt, manual JSON parsing, `google-generativeai` SDK via `asyncio.to_thread()`
- `libs/ocr/ocr_pipeline.py` — download → preprocess → Textract → Gemini (all 4 steps in one class)
- `libs/ocr/models.py` — `PassportOcrResult` frozen dataclass (call_bot-specific)
- `libs/ocr/templates.py` — bilingual (ru/uz) OCR error messages
- `call_bot/providers/ocr.py` — `OcrProvider` wires `OcrPipeline` as `PassportRecognizer`
- `call_bot/services/protocols.py` — `PassportRecognizer` protocol returns `PassportOcrResult`
- `call_bot/features/topic/handlers/add_trainee/get_passport.py` — handler uses `PassportRecognizer`

## Design Decisions

1. **GeminiService approach B** — prompt-focused API: `extract[T: BaseModel](prompt, raw_text, schema: type[T]) -> T`. SDK details stay inside GeminiService, recognizers only pass prompt + text + Pydantic class.
2. **Gemini fills `error` field** — prompt instructs Gemini: "if text is unreadable or not a passport, set `error` to the reason in Russian". Recognizer checks `if result.error:` → raises `OcrExtractionError(result.error)`.
3. **`google-genai` SDK** — native async via `client.aio.models.generate_content()`, structured output via `response_json_schema=schema`. No more `asyncio.to_thread()`, no manual JSON parsing, no markdown fence stripping.
4. **`OcrPipeline`** — becomes `get_raw_text(file_id, bot) -> str` (download → preprocess → Textract only). Keeps class form for Dishka DI.
5. **Templates Russian-only** — OCR used only in topic handlers (Russian-speaking managers). Remove `_t(ru, uz)`, plain Russian strings. `unreadable_photo(reason)` takes reason from Gemini.
6. **`libs/ocr/models.py` deleted** — each bot defines its own result model. `call_bot/models/ocr.py` has `CallPassportResult(BaseModel)`.

## File Map

### Delete
| File | Reason |
|------|--------|
| `libs/ocr/models.py` | Each bot defines own model |

### Create
| File | Purpose |
|------|---------|
| `call_bot/models/ocr.py` | `CallPassportResult(BaseModel)` with `error: str \| None` |
| `call_bot/services/passport_ocr.py` | `CallPassportRecognizer` — call_bot-specific prompt + extraction |

### Modify
| File | What changes |
|------|-------------|
| `libs/ocr/gemini_service.py` | Rewrite: `google-genai` SDK, generic `extract[T]()`, native async |
| `libs/ocr/ocr_pipeline.py` | Remove Gemini dep, rename `recognize()` → `get_raw_text()` |
| `libs/ocr/templates.py` | Russian-only, `unreadable_photo(reason)` param, improved `service_unavailable` |
| `libs/ocr/__init__.py` | Update docstring |
| `call_bot/services/protocols.py` | `PassportRecognizer.recognize()` returns `CallPassportResult` |
| `call_bot/providers/ocr.py` | Wire `CallPassportRecognizer` instead of `OcrPipeline` as `PassportRecognizer` |
| `call_bot/features/topic/handlers/add_trainee/get_passport.py` | Use `OcrTemplates.unreadable_photo(reason=exc.message)` |
| `call_bot/features/topic/templates/get_passport.py` | Remove unused `send_photo()` if present |
| `pyproject.toml` | Replace `google-generativeai` with `google-genai` |
| `tests/libs/ocr/test_gemini_service.py` | Rewrite for new SDK + generic extract |
| `tests/libs/ocr/test_ocr_pipeline.py` | Update: no Gemini, test `get_raw_text()` |
| `tests/libs/ocr/test_ocr_models.py` | Delete (model moves to call_bot) |
| `tests/libs/ocr/test_ocr_models_hypothesis.py` | Delete (model moves to call_bot) |

### Create (tests)
| File | Purpose |
|------|---------|
| `tests/call_bot/models/test_ocr_models.py` | Tests for `CallPassportResult` |
| `tests/call_bot/services/test_passport_ocr.py` | Tests for `CallPassportRecognizer` |

---

## Task 1: Update dependency — google-generativeai → google-genai

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Replace dependency in pyproject.toml**

In `pyproject.toml`, replace `"google-generativeai>=0.8.0"` with `"google-genai>=1.0.0"`.

- [ ] **Step 2: Install new dependency**

Run: `pip install -e ".[dev]"` or `uv sync`
Expected: `google-genai` installed, `google-generativeai` removed.

- [ ] **Step 3: Verify import works**

Run: `python -c "from google import genai; print(genai.__version__)"`
Expected: prints version, no import error.

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "chore: replace google-generativeai with google-genai SDK"
```

---

## Task 2: Create CallPassportResult model in call_bot

**Files:**
- Create: `call_bot/models/ocr.py`
- Create: `tests/call_bot/models/test_ocr_models.py`

- [ ] **Step 1: Write failing tests for CallPassportResult**

```python
# tests/call_bot/models/test_ocr_models.py
"""Tests for CallPassportResult model."""

import pytest
from call_bot.models.ocr import CallPassportResult


class TestCallPassportResult:
    def test_full_name_all_parts(self) -> None:
        result = CallPassportResult(last_name="Ivanov", first_name="Ivan", middle_name="Ivanovich")
        assert result.full_name() == "Ivanov Ivan Ivanovich"

    def test_full_name_no_middle(self) -> None:
        result = CallPassportResult(last_name="Karimov", first_name="Alisher")
        assert result.full_name() == "Karimov Alisher"

    def test_full_name_all_none(self) -> None:
        result = CallPassportResult()
        assert result.full_name() == ""

    def test_frozen(self) -> None:
        result = CallPassportResult(last_name="A", first_name="B")
        with pytest.raises(Exception):
            result.last_name = "X"  # type: ignore[misc]

    def test_error_field(self) -> None:
        result = CallPassportResult(error="фото размытое")
        assert result.error == "фото размытое"
        assert result.full_name() == ""

    def test_defaults_all_none(self) -> None:
        result = CallPassportResult()
        assert result.last_name is None
        assert result.first_name is None
        assert result.middle_name is None
        assert result.error is None

    def test_json_roundtrip(self) -> None:
        result = CallPassportResult(last_name="Ivanov", first_name="Ivan", error=None)
        json_str = result.model_dump_json()
        restored = CallPassportResult.model_validate_json(json_str)
        assert restored == result

    def test_json_schema_has_error_field(self) -> None:
        schema = CallPassportResult.model_json_schema()
        assert "error" in schema["properties"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/models/test_ocr_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.models.ocr'`

- [ ] **Step 3: Implement CallPassportResult**

```python
# call_bot/models/ocr.py
"""Call-bot OCR result models."""

from pydantic import BaseModel, ConfigDict


class CallPassportResult(BaseModel):
    """Passport name extraction result. Used as Gemini structured output schema."""

    model_config = ConfigDict(frozen=True)

    last_name: str | None = None
    first_name: str | None = None
    middle_name: str | None = None
    error: str | None = None

    def full_name(self) -> str:
        """Join non-None name parts: 'Ivanov Ivan Ivanovich'."""
        parts = (self.last_name, self.first_name, self.middle_name)
        return " ".join(s for p in parts if p and (s := p.strip()))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/models/test_ocr_models.py -v`
Expected: 8 passed.

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/ocr.py tests/call_bot/models/test_ocr_models.py
git commit -m "feat: add CallPassportResult model for OCR structured output"
```

---

## Task 3: Rewrite GeminiService — google-genai SDK + generic extract

**Files:**
- Modify: `libs/ocr/gemini_service.py`
- Modify: `tests/libs/ocr/test_gemini_service.py`

- [ ] **Step 1: Write failing tests for new GeminiService**

```python
# tests/libs/ocr/test_gemini_service.py
"""Tests for GeminiService with google-genai SDK."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import BaseModel, ConfigDict

from libs.ocr.errors import OcrApiError
from libs.ocr.gemini_service import GeminiService


class FakeResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    name: str | None = None
    error: str | None = None


def _make_service(*, response_text: str | None = None, side_effect: Exception | None = None) -> GeminiService:
    """Create GeminiService with mocked google-genai client."""
    service = GeminiService(api_key="fake", model_name="gemini-2.0-flash")
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = response_text or ""
    if side_effect:
        mock_client.aio.models.generate_content = AsyncMock(side_effect=side_effect)
    else:
        mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
    object.__setattr__(service, "_client", mock_client)
    return service


class TestGeminiExtract:
    async def test_extract_valid_json(self) -> None:
        service = _make_service(response_text='{"name": "Ivan", "error": null}')
        result = await service.extract(prompt="Extract name", raw_text="IVAN", schema=FakeResult)
        assert isinstance(result, FakeResult)
        assert result.name == "Ivan"
        assert result.error is None

    async def test_extract_with_error_field(self) -> None:
        service = _make_service(response_text='{"name": null, "error": "unreadable"}')
        result = await service.extract(prompt="Extract name", raw_text="???", schema=FakeResult)
        assert result.error == "unreadable"
        assert result.name is None

    async def test_extract_api_error_raises_ocr_api_error(self) -> None:
        service = _make_service(side_effect=RuntimeError("API down"))
        with pytest.raises(OcrApiError, match="Gemini API error"):
            await service.extract(prompt="p", raw_text="t", schema=FakeResult)

    async def test_extract_connection_error_propagates(self) -> None:
        service = _make_service(side_effect=ConnectionError("timeout"))
        with pytest.raises(ConnectionError):
            await service.extract(prompt="p", raw_text="t", schema=FakeResult)

    async def test_extract_passes_schema_to_config(self) -> None:
        service = _make_service(response_text='{"name": "X", "error": null}')
        await service.extract(prompt="p", raw_text="t", schema=FakeResult)
        mock_client = service._client  # type: ignore[attr-defined]
        call_kwargs = mock_client.aio.models.generate_content.call_args
        config = call_kwargs.kwargs["config"]
        assert config.response_mime_type == "application/json"
        assert config.response_json_schema == FakeResult

    async def test_extract_builds_contents_from_prompt_and_text(self) -> None:
        service = _make_service(response_text='{"name": "X", "error": null}')
        await service.extract(prompt="My prompt", raw_text="OCR output", schema=FakeResult)
        mock_client = service._client  # type: ignore[attr-defined]
        call_kwargs = mock_client.aio.models.generate_content.call_args
        contents = call_kwargs.kwargs["contents"]
        assert "My prompt" in contents
        assert "OCR output" in contents
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/ocr/test_gemini_service.py -v`
Expected: FAIL — old GeminiService has no `extract()` method.

- [ ] **Step 3: Implement new GeminiService**

```python
# libs/ocr/gemini_service.py
"""GeminiService — structured extraction via Gemini API."""

from __future__ import annotations

import asyncio

import stamina
import structlog
from google import genai
from google.genai import types
from pydantic import BaseModel

from libs.ocr.errors import OcrApiError

logger = structlog.get_logger(__name__)


class GeminiService:
    """Generic structured extraction: prompt + raw text → Pydantic model."""

    __slots__ = ("_client", "_model_name", "_semaphore")

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash") -> None:
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name
        self._semaphore = asyncio.Semaphore(5)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=15)
    async def extract[T: BaseModel](
        self, prompt: str, raw_text: str, schema: type[T]
    ) -> T:
        """Send prompt + raw text to Gemini, return validated Pydantic model."""
        contents = f"{prompt}\n\nOCR text:\n{raw_text}"
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema,
        )
        async with self._semaphore:
            try:
                response = await self._client.aio.models.generate_content(
                    model=self._model_name,
                    contents=contents,
                    config=config,
                )
            except Exception as exc:
                if isinstance(exc, (ConnectionError, TimeoutError)):
                    raise
                logger.error("gemini_api_error", error=str(exc))
                raise OcrApiError(f"Gemini API error: {exc}") from exc

        logger.info("gemini_response", length=len(response.text))
        return schema.model_validate_json(response.text)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/ocr/test_gemini_service.py -v`
Expected: 6 passed.

- [ ] **Step 5: Commit**

```bash
git add libs/ocr/gemini_service.py tests/libs/ocr/test_gemini_service.py
git commit -m "feat: rewrite GeminiService — google-genai SDK + generic extract[T]"
```

---

## Task 4: Refactor OcrPipeline — get_raw_text() only

**Files:**
- Modify: `libs/ocr/ocr_pipeline.py`
- Modify: `tests/libs/ocr/test_ocr_pipeline.py`

- [ ] **Step 1: Write failing tests for get_raw_text()**

```python
# tests/libs/ocr/test_ocr_pipeline.py
"""Tests for OcrPipeline.get_raw_text()."""

import io
from unittest.mock import AsyncMock, patch

import pytest

from libs.ocr.errors import OcrApiError
from libs.ocr.ocr_pipeline import OcrPipeline

_FAKE_BYTES = b"fake_image_bytes"


def _make_bot(image_bytes: bytes = _FAKE_BYTES) -> AsyncMock:
    bot = AsyncMock()
    bot.download.return_value = io.BytesIO(image_bytes)
    return bot


def _make_pipeline(raw_text: str = "IVANOV IVAN") -> OcrPipeline:
    textract = AsyncMock()
    textract.recognize.return_value = raw_text
    return OcrPipeline(textract)


class TestOcrPipelineGetRawText:
    async def test_returns_raw_text(self) -> None:
        pipeline = _make_pipeline(raw_text="IVANOV IVAN")
        bot = _make_bot()
        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES):
            result = await pipeline.get_raw_text("file123", bot)
        assert result == "IVANOV IVAN"

    async def test_downloads_file_from_bot(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot()
        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES):
            await pipeline.get_raw_text("file123", bot)
        bot.download.assert_awaited_once_with("file123")

    async def test_passes_preprocessed_bytes_to_textract(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot(b"real_bytes")
        with patch("libs.ocr.ocr_pipeline._preprocess", return_value=b"processed"):
            await pipeline.get_raw_text("file123", bot)
        pipeline._textract.recognize.assert_awaited_once_with(b"processed")  # type: ignore[attr-defined]

    async def test_textract_error_propagates(self) -> None:
        pipeline = _make_pipeline()
        pipeline._textract.recognize.side_effect = OcrApiError("API down")  # type: ignore[attr-defined]
        bot = _make_bot()
        with (
            patch("libs.ocr.ocr_pipeline._preprocess", return_value=_FAKE_BYTES),
            pytest.raises(OcrApiError, match="API down"),
        ):
            await pipeline.get_raw_text("file123", bot)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/ocr/test_ocr_pipeline.py -v`
Expected: FAIL — `OcrPipeline` has no `get_raw_text()` method.

- [ ] **Step 3: Implement OcrPipeline.get_raw_text()**

```python
# libs/ocr/ocr_pipeline.py
"""OcrPipeline — download → preprocess → Textract raw text."""

from __future__ import annotations

import asyncio
import io
from typing import TYPE_CHECKING

import structlog
from PIL import Image

from libs.ocr.textract_service import TextractService

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

_MAX_SIDE = 2000


def _preprocess(image_bytes: bytes) -> bytes:
    """Resize image if larger than _MAX_SIDE pixels. Runs in thread."""
    img = Image.open(io.BytesIO(image_bytes))
    w, h = img.size
    if w <= _MAX_SIDE and h <= _MAX_SIDE:
        return image_bytes

    ratio = min(_MAX_SIDE / w, _MAX_SIDE / h)
    new_size = (int(w * ratio), int(h * ratio))
    img = img.resize(new_size, Image.Resampling.LANCZOS)  # type: ignore[assignment]
    logger.info("image_resized", original=(w, h), new=new_size)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class OcrPipeline:
    """Download image from Telegram → preprocess → Textract → raw text."""

    __slots__ = ("_textract",)

    def __init__(self, textract: TextractService) -> None:
        self._textract = textract

    async def get_raw_text(self, file_id: str, bot: Bot) -> str:
        """Full pipeline: download → preprocess → recognize → raw text."""
        buf = await bot.download(file_id)
        assert buf is not None
        image_bytes = buf.read()
        logger.info("image_downloaded", file_id=file_id, size=len(image_bytes))

        processed = await asyncio.to_thread(_preprocess, image_bytes)
        raw_text = await self._textract.recognize(processed)
        logger.info("raw_text_extracted", length=len(raw_text))
        return raw_text
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/ocr/test_ocr_pipeline.py -v`
Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add libs/ocr/ocr_pipeline.py tests/libs/ocr/test_ocr_pipeline.py
git commit -m "refactor: OcrPipeline → get_raw_text() only, remove Gemini dep"
```

---

## Task 5: Update OcrTemplates — Russian only + reason param

**Files:**
- Modify: `libs/ocr/templates.py`

- [ ] **Step 1: Update templates**

```python
# libs/ocr/templates.py
"""OCR templates — Russian only (used in topic handlers by managers)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OcrTemplates:
    """OCR error messages for topic handlers."""

    @staticmethod
    def service_unavailable() -> str:
        return "❌ Сервис распознавания временно недоступен, попробуйте через 2 минуты"

    @staticmethod
    def unreadable_photo(reason: str) -> str:
        return f"⚠️ Не удалось распознать: {reason}"
```

- [ ] **Step 2: Commit**

```bash
git add libs/ocr/templates.py
git commit -m "refactor: OcrTemplates — Russian only, unreadable_photo takes reason"
```

---

## Task 6: Create CallPassportRecognizer service

**Files:**
- Create: `call_bot/services/passport_ocr.py`
- Create: `tests/call_bot/services/test_passport_ocr.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/call_bot/services/test_passport_ocr.py
"""Tests for CallPassportRecognizer."""

from unittest.mock import AsyncMock

import pytest

from call_bot.models.ocr import CallPassportResult
from call_bot.services.passport_ocr import CallPassportRecognizer
from libs.ocr.errors import OcrApiError, OcrExtractionError


def _make_recognizer(
    *,
    raw_text: str = "IVANOV IVAN",
    extract_result: CallPassportResult | None = None,
    extract_side_effect: Exception | None = None,
) -> CallPassportRecognizer:
    pipeline = AsyncMock()
    pipeline.get_raw_text.return_value = raw_text
    gemini = AsyncMock()
    if extract_side_effect:
        gemini.extract.side_effect = extract_side_effect
    else:
        gemini.extract.return_value = extract_result or CallPassportResult(
            last_name="Ivanov", first_name="Ivan"
        )
    return CallPassportRecognizer(pipeline=pipeline, gemini=gemini)


class TestCallPassportRecognizer:
    async def test_recognize_success(self) -> None:
        recognizer = _make_recognizer()
        bot = AsyncMock()
        result = await recognizer.recognize("file123", bot)
        assert result.full_name() == "Ivanov Ivan"
        assert result.error is None

    async def test_recognize_passes_file_id_to_pipeline(self) -> None:
        recognizer = _make_recognizer()
        bot = AsyncMock()
        await recognizer.recognize("file123", bot)
        recognizer._pipeline.get_raw_text.assert_awaited_once_with("file123", bot)  # type: ignore[attr-defined]

    async def test_recognize_passes_prompt_and_schema_to_gemini(self) -> None:
        recognizer = _make_recognizer()
        bot = AsyncMock()
        await recognizer.recognize("file123", bot)
        call_kwargs = recognizer._gemini.extract.call_args.kwargs  # type: ignore[attr-defined]
        assert "prompt" in call_kwargs or len(recognizer._gemini.extract.call_args.args) > 0  # type: ignore[attr-defined]
        assert call_kwargs.get("schema") == CallPassportResult

    async def test_recognize_error_field_raises_extraction_error(self) -> None:
        recognizer = _make_recognizer(
            extract_result=CallPassportResult(error="фото размытое")
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="фото размытое"):
            await recognizer.recognize("file123", bot)

    async def test_recognize_empty_name_raises_extraction_error(self) -> None:
        recognizer = _make_recognizer(
            extract_result=CallPassportResult()
        )
        bot = AsyncMock()
        with pytest.raises(OcrExtractionError, match="Имя не найдено"):
            await recognizer.recognize("file123", bot)

    async def test_recognize_pipeline_error_propagates(self) -> None:
        pipeline = AsyncMock()
        pipeline.get_raw_text.side_effect = OcrApiError("Textract down")
        gemini = AsyncMock()
        recognizer = CallPassportRecognizer(pipeline=pipeline, gemini=gemini)
        bot = AsyncMock()
        with pytest.raises(OcrApiError, match="Textract down"):
            await recognizer.recognize("file123", bot)

    async def test_recognize_gemini_error_propagates(self) -> None:
        recognizer = _make_recognizer(extract_side_effect=OcrApiError("Gemini down"))
        bot = AsyncMock()
        with pytest.raises(OcrApiError, match="Gemini down"):
            await recognizer.recognize("file123", bot)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_passport_ocr.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.services.passport_ocr'`

- [ ] **Step 3: Implement CallPassportRecognizer**

```python
# call_bot/services/passport_ocr.py
"""CallPassportRecognizer — call_bot-specific passport OCR."""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from call_bot.models.ocr import CallPassportResult
from libs.ocr.errors import OcrExtractionError
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)

_PROMPT = """\
Extract the person's name from this passport OCR text.
Return JSON with fields: last_name, first_name, middle_name, error.
If a field cannot be determined, set it to null.
If the text is unreadable or not a passport, set error to the reason in Russian.
"""


class CallPassportRecognizer:
    """Passport name extraction: OcrPipeline (raw text) + Gemini (structured)."""

    __slots__ = ("_gemini", "_pipeline")

    def __init__(self, pipeline: OcrPipeline, gemini: GeminiService) -> None:
        self._pipeline = pipeline
        self._gemini = gemini

    async def recognize(self, file_id: str, bot: Bot) -> CallPassportResult:
        """Full OCR: download → preprocess → Textract → Gemini → result."""
        raw_text = await self._pipeline.get_raw_text(file_id, bot)

        result = await self._gemini.extract(
            prompt=_PROMPT,
            raw_text=raw_text,
            schema=CallPassportResult,
        )
        logger.info(
            "passport_extracted",
            full_name=result.full_name(),
            has_error=result.error is not None,
        )

        if result.error:
            raise OcrExtractionError(result.error)
        if not result.full_name():
            raise OcrExtractionError("Имя не найдено в тексте")
        return result
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/services/test_passport_ocr.py -v`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/passport_ocr.py tests/call_bot/services/test_passport_ocr.py
git commit -m "feat: add CallPassportRecognizer — call_bot-specific passport OCR"
```

---

## Task 7: Update protocol, provider, handler, scenario tests, delete old model

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/providers/ocr.py`
- Modify: `call_bot/features/topic/handlers/add_trainee/get_passport.py`
- Modify: `tests/call_bot/scenarios/test_topic_flow.py` (15 `PassportOcrResult` references — convert to `CallPassportResult` with keyword args)
- Delete: `libs/ocr/models.py`
- Delete: `tests/libs/ocr/test_ocr_models.py`
- Delete: `tests/libs/ocr/test_ocr_models_hypothesis.py`
- Modify: `libs/ocr/__init__.py`

**IMPORTANT:** Old `PassportOcrResult` is a frozen dataclass (positional args). New `CallPassportResult` is a Pydantic BaseModel. All positional constructions like `PassportOcrResult("Ivanov", "Ivan", None)` must use keyword args: `CallPassportResult(last_name="Ivanov", first_name="Ivan")`.

- [ ] **Step 1: Update PassportRecognizer protocol**

In `call_bot/services/protocols.py`, change the import and return type:

Replace:
```python
from libs.ocr.models import PassportOcrResult
```
with:
```python
from call_bot.models.ocr import CallPassportResult
```

Replace the protocol method signature:
```python
@runtime_checkable
class PassportRecognizer(Protocol):
    """OCR pipeline — recognize passport photo."""

    async def recognize(self, file_id: str, bot: Bot) -> CallPassportResult: ...
```

- [ ] **Step 2: Update OcrProvider**

```python
# call_bot/providers/ocr.py
"""OcrProvider — APP-scoped OCR services."""

import boto3
from dishka import AnyOf, Provider, Scope, provide

from call_bot.services.passport_ocr import CallPassportRecognizer
from call_bot.services.protocols import PassportRecognizer
from libs.config import Settings
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from libs.ocr.textract_service import TextractService


class OcrProvider(Provider):
    """Provides OCR pipeline components (APP scope)."""

    scope = Scope.APP

    @provide
    def textract_service(self, settings: Settings) -> TextractService:
        client = boto3.client(
            "textract",
            aws_access_key_id=settings.call.aws_textract_access_key_id,
            aws_secret_access_key=settings.call.aws_textract_secret_access_key,
            region_name=settings.call.aws_textract_region_name,
        )
        return TextractService(client)

    @provide
    def gemini_service(self, settings: Settings) -> GeminiService:
        return GeminiService(api_key=settings.call.gemini_api_key)

    @provide
    def ocr_pipeline(self, textract: TextractService) -> OcrPipeline:
        return OcrPipeline(textract)

    @provide
    def passport_recognizer(
        self, pipeline: OcrPipeline, gemini: GeminiService
    ) -> AnyOf[CallPassportRecognizer, PassportRecognizer]:
        return CallPassportRecognizer(pipeline=pipeline, gemini=gemini)
```

- [ ] **Step 3: Update get_passport.py handler**

In `call_bot/features/topic/handlers/add_trainee/get_passport.py`, update the error handling to pass `reason`:

Replace:
```python
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.unreadable_photo(),
            message_thread_id=message.message_thread_id,
        )
```
with:
```python
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.unreadable_photo(reason=exc.message),
            message_thread_id=message.message_thread_id,
        )
```

Note: need to capture the exception as `exc`:
```python
    except OcrExtractionError as exc:
        logger.warning("ocr_extraction_failed", file_id=file_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.unreadable_photo(reason=exc.message),
            message_thread_id=message.message_thread_id,
        )
        return
```

Also update the result usage — `result.full_name()` works the same (method name unchanged).

- [ ] **Step 4: Update scenario tests**

In `tests/call_bot/scenarios/test_topic_flow.py`, replace all `PassportOcrResult` references:

1. Replace all `from libs.ocr.models import PassportOcrResult` with `from call_bot.models.ocr import CallPassportResult`
2. Replace all positional constructions with keyword args:
   - `PassportOcrResult("Ivanov", "Ivan", None)` → `CallPassportResult(last_name="Ivanov", first_name="Ivan")`
   - `PassportOcrResult("Ivanov", "Ivan", "Ivanovich")` → `CallPassportResult(last_name="Ivanov", first_name="Ivan", middle_name="Ivanovich")`
3. Replace return type annotations: `PassportOcrResult` → `CallPassportResult`

- [ ] **Step 5: Delete old model files**

```bash
rm libs/ocr/models.py
rm tests/libs/ocr/test_ocr_models.py
rm tests/libs/ocr/test_ocr_models_hypothesis.py
```

- [ ] **Step 6: Update libs/ocr/__init__.py docstring**

```python
# libs/ocr/__init__.py
"""OCR toolkit — Textract raw text extraction + Gemini structured extraction."""
```

- [ ] **Step 7: Run full test suite**

Run: `pytest tests/libs/ocr/ tests/call_bot/services/test_passport_ocr.py tests/call_bot/models/test_ocr_models.py tests/call_bot/features/topic/ tests/call_bot/scenarios/ -v`
Expected: all pass (no references to old `PassportOcrResult` or `libs.ocr.models`).

- [ ] **Step 8: Run linter + type checker**

Run: `ruff check libs/ocr/ call_bot/services/ call_bot/providers/ call_bot/models/ocr.py call_bot/features/topic/handlers/add_trainee/get_passport.py`
Run: `mypy libs/ocr/ call_bot/services/ call_bot/providers/ call_bot/models/ocr.py`
Expected: clean.

- [ ] **Step 9: Commit**

```bash
git add -A
git commit -m "refactor: wire CallPassportRecognizer, delete libs/ocr/models.py"
```

---

## Task 8: Update strategies.py + remaining test references

**Files:**
- Modify: `tests/strategies.py` (if `ocr_name_parts` referenced `PassportOcrResult`)
- Grep for any remaining `PassportOcrResult` or `libs.ocr.models` imports

- [ ] **Step 1: Find remaining references**

Run: `grep -rn "PassportOcrResult\|libs\.ocr\.models\|from libs.ocr.models" --include="*.py"`
Fix any remaining references — replace with `CallPassportResult` from `call_bot.models.ocr`.

- [ ] **Step 2: Check strategies.py**

The `ocr_name_parts` strategy in `tests/strategies.py` is generic (generates `str | None`) — it should still work. If it references `PassportOcrResult`, update to `CallPassportResult`.

- [ ] **Step 3: Run full test suite**

Run: `pytest -x`
Expected: all tests pass.

- [ ] **Step 4: Commit if any changes**

```bash
git add -A
git commit -m "fix: update remaining PassportOcrResult references"
```

---

## Task 9: Update rules files

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 1: Update project-structure.md**

In `libs/ocr/` section:
- Remove `models.py` line
- Update `gemini_service.py` description: `GeminiService — generic extract[T: BaseModel](prompt, raw_text, schema) → T, google-genai SDK`
- Update `ocr_pipeline.py` description: `OcrPipeline — download → preprocess (Pillow) → Textract → raw text`
- Update `templates.py` description: `OcrTemplates — Russian-only OCR error messages`

In `call_bot/` section:
- Add `models/ocr.py` — `CallPassportResult(BaseModel) — passport extraction result with error field`
- Add `services/passport_ocr.py` — `CallPassportRecognizer — call_bot-specific prompt + extraction`

In `tests/` section:
- Add `call_bot/models/test_ocr_models.py`
- Add `call_bot/services/test_passport_ocr.py`
- Remove `libs/ocr/test_ocr_models.py` and `test_ocr_models_hypothesis.py`

- [ ] **Step 2: Update development-plan.md**

Mark Phase 50 as complete with commit hash. Remove the Phase 50 description body, keep one-line reference.

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/development-plan.md
git commit -m "docs: update rules for Phase 50 OCR refactor"
```

---

## Post-Implementation Checklist

After all tasks complete, run the full verification cycle:

1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — full test suite
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit if needed
6. `/progress` — update PROGRESS.md
