# Phase 30: OCR Passport + Add Trainee by Photo — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add trainee via passport photo with OCR recognition, universal ContentFilterMiddleware, and bilingual topic templates.

**Architecture:** Multi-step FSM flow (get_id → get_passport → get_pseudonym → get_email) in topic feature. OCR pipeline in `libs/ocr/` (Textract → Gemini). Universal ContentFilterMiddleware in `libs/middleware/` with two modes (block-all, FSM-rules). Topic templates split into per-handler files, all bilingual via `_t(ru, uz)`.

**Tech Stack:** aiogram FSM, AWS Textract (boto3), Google Gemini (google-generativeai), Pillow (image resize), email-validator, Dishka DI, structlog.

**Design doc:** `docs/plans/2026-03-07-phase30-ocr-passport-design.md`

---

### Task 1: Foundation — Model, States, Dependencies

**Files:**
- Modify: `call_bot/models/manager.py`
- Modify: `call_bot/features/topic/states.py`
- Modify: `pyproject.toml`

**Step 1: Add `email` field to Manager model**

```python
# call_bot/models/manager.py — add after real_name field
email: str | None = None
```

**Step 2: Add new FSM states to TopicSG**

```python
# call_bot/features/topic/states.py
class TopicSG(StatesGroup):
    waiting_csv = State()
    waiting_manager_id = State()
    waiting_passport_photo = State()
    waiting_pseudonym = State()
    waiting_email = State()
```

**Step 3: Add dependencies to pyproject.toml**

Add to `[project] dependencies`:
```
"email-validator>=2.0.0",
"boto3>=1.35.0",
"google-generativeai>=0.8.0",
"Pillow>=11.0.0",
```

Add to `[dependency-groups] dev`:
```
"types-boto3>=1.35.0",
"types-Pillow>=11.0.0",
```

**Step 4: Install dependencies**

Run: `uv sync`

**Step 5: Verify existing tests still pass**

Run: `pytest tests/ -x -q --timeout=30`
Expected: all pass (no breaking changes)

**Step 6: Commit**

```
feat: add email field, new FSM states, OCR dependencies (Phase 30 foundation)
```

---

### Task 2: OCR Library — Models, Errors, Templates

**Files:**
- Create: `libs/ocr/__init__.py`
- Create: `libs/ocr/models.py`
- Create: `libs/ocr/errors.py`
- Create: `libs/ocr/templates.py`
- Test: `tests/ocr/test_ocr_models.py`

**Step 1: Create `libs/ocr/__init__.py`**

```python
"""OCR pipeline — passport recognition via Textract + Gemini."""
```

**Step 2: Create `libs/ocr/models.py`**

```python
"""OCR result models."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PassportOcrResult:
    """Extracted name fields from passport image."""

    last_name: str | None
    first_name: str | None
    middle_name: str | None  # may be None for Uzbek passports

    def full_name(self) -> str:
        """Join non-None parts: 'Ivanov Ivan Ivanovich'."""
        return " ".join(
            p for p in (self.last_name, self.first_name, self.middle_name) if p
        )
```

**Step 3: Create `libs/ocr/errors.py`**

```python
"""OCR error hierarchy."""

from call_bot.errors import CallBotError


class OcrError(CallBotError):
    """Base OCR error."""


class OcrApiError(OcrError):
    """Textract/Gemini API failure (network, auth, timeout)."""


class OcrExtractionError(OcrError):
    """Cannot extract name from OCR text (bad photo quality)."""
```

**Step 4: Create `libs/ocr/templates.py`**

```python
"""OCR templates — reusable across projects."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class OcrTemplates:
    """Bilingual OCR error messages."""

    @staticmethod
    def service_unavailable() -> str:
        return _t(
            ru="Сервис распознавания временно недоступен, попробуйте позже",
            uz="Tanib olish xizmati vaqtincha ishlamayapti, keyinroq urinib ko'ring",
        )

    @staticmethod
    def unreadable_photo() -> str:
        return _t(
            ru="Не удалось распознать данные, отправьте фото лучшего качества",
            uz="Ma'lumotlarni aniqlab bo'lmadi, sifatliroq surat yuboring",
        )
```

**Step 5: Write tests for PassportOcrResult**

```python
# tests/ocr/test_ocr_models.py
"""Tests for OCR models."""

import pytest

from libs.ocr.models import PassportOcrResult


class TestPassportOcrResult:
    def test_full_name_all_parts(self) -> None:
        result = PassportOcrResult("Ivanov", "Ivan", "Ivanovich")
        assert result.full_name() == "Ivanov Ivan Ivanovich"

    def test_full_name_no_middle(self) -> None:
        result = PassportOcrResult("Karimov", "Alisher", None)
        assert result.full_name() == "Karimov Alisher"

    def test_full_name_all_none(self) -> None:
        result = PassportOcrResult(None, None, None)
        assert result.full_name() == ""

    def test_frozen(self) -> None:
        result = PassportOcrResult("A", "B", "C")
        with pytest.raises(AttributeError):
            result.last_name = "X"  # type: ignore[misc]
```

**Step 6: Run tests**

Run: `pytest tests/ocr/test_ocr_models.py -v`
Expected: 4 PASS

**Step 7: Commit**

```
feat: add OCR library — models, errors, templates (libs/ocr/)
```

---

### Task 3: OCR Services — TextractService + GeminiService

**Files:**
- Create: `libs/ocr/textract_service.py`
- Create: `libs/ocr/gemini_service.py`
- Test: `tests/ocr/test_textract_service.py`
- Test: `tests/ocr/test_gemini_service.py`

**Step 1: Create `libs/ocr/textract_service.py`**

```python
"""TextractService — AWS Textract document text detection."""

import asyncio

import stamina
import structlog
from botocore.exceptions import ClientError

from libs.ocr.errors import OcrApiError

logger = structlog.get_logger(__name__)


class TextractService:
    """Extract raw text from image via AWS Textract."""

    __slots__ = ("_client",)

    def __init__(self, client: "boto3.client") -> None:  # type: ignore[name-defined]
        self._client = client

    @stamina.retry(on=(ClientError, TimeoutError), attempts=3, timeout=15)
    async def recognize(self, image_bytes: bytes) -> str:
        """Detect text in image. Returns raw text string."""
        try:
            response = await asyncio.to_thread(
                self._client.detect_document_text,
                Document={"Bytes": image_bytes},
            )
        except ClientError as exc:
            logger.error("textract_api_error", error=str(exc))
            raise OcrApiError(f"Textract API error: {exc}") from exc

        blocks = response.get("Blocks", [])
        lines = [
            b["Text"] for b in blocks if b["BlockType"] == "LINE" and "Text" in b
        ]
        raw_text = "\n".join(lines)
        logger.info("textract_recognized", line_count=len(lines))
        return raw_text
```

**Step 2: Write tests for TextractService**

```python
# tests/ocr/test_textract_service.py
"""Tests for TextractService."""

from unittest.mock import MagicMock, patch

import pytest
import pytest_asyncio

from libs.ocr.errors import OcrApiError
from libs.ocr.textract_service import TextractService


@pytest_asyncio.fixture
async def mock_client() -> MagicMock:
    return MagicMock()


@pytest_asyncio.fixture
async def service(mock_client: MagicMock) -> TextractService:
    return TextractService(mock_client)


@pytest.mark.asyncio(loop_scope="session")
class TestTextractService:
    async def test_recognize_extracts_lines(
        self, service: TextractService, mock_client: MagicMock
    ) -> None:
        mock_client.detect_document_text.return_value = {
            "Blocks": [
                {"BlockType": "LINE", "Text": "IVANOV"},
                {"BlockType": "LINE", "Text": "IVAN"},
                {"BlockType": "WORD", "Text": "ignored"},
            ]
        }
        result = await service.recognize(b"fake_image")
        assert result == "IVANOV\nIVAN"

    async def test_recognize_empty_blocks(
        self, service: TextractService, mock_client: MagicMock
    ) -> None:
        mock_client.detect_document_text.return_value = {"Blocks": []}
        result = await service.recognize(b"fake_image")
        assert result == ""

    async def test_recognize_client_error_raises_ocr_api_error(
        self, service: TextractService, mock_client: MagicMock
    ) -> None:
        from botocore.exceptions import ClientError

        mock_client.detect_document_text.side_effect = ClientError(
            {"Error": {"Code": "500", "Message": "fail"}}, "detect"
        )
        with pytest.raises(OcrApiError, match="Textract API error"):
            await service.recognize(b"fake_image")
```

**Step 3: Run tests**

Run: `pytest tests/ocr/test_textract_service.py -v`
Expected: 3 PASS

**Step 4: Create `libs/ocr/gemini_service.py`**

```python
"""GeminiService — validate/structure raw OCR text via Gemini."""

import asyncio
import json

import stamina
import structlog

from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.models import PassportOcrResult

logger = structlog.get_logger(__name__)

_PROMPT = """Extract the person's name from this passport OCR text.
Return ONLY a JSON object with these fields:
{"last_name": "...", "first_name": "...", "middle_name": "..."}

If a field cannot be determined, set it to null.
If you cannot find any name at all, return {"last_name": null, "first_name": null, "middle_name": null}.

OCR text:
{text}"""


class GeminiService:
    """Extract structured name from raw OCR text via Gemini."""

    __slots__ = ("_api_key", "_model_name", "_client", "_semaphore")

    def __init__(self, api_key: str, model_name: str = "gemini-2.0-flash") -> None:
        self._api_key = api_key
        self._model_name = model_name
        self._client: object | None = None
        self._semaphore = asyncio.Semaphore(5)

    def _get_client(self) -> object:
        """Lazy client initialization."""
        if self._client is None:
            import google.generativeai as genai

            genai.configure(api_key=self._api_key)
            self._client = genai.GenerativeModel(self._model_name)
        return self._client

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=15)
    async def extract_name(self, raw_text: str) -> PassportOcrResult:
        """Send raw OCR text to Gemini, parse JSON response."""
        async with self._semaphore:
            try:
                model = self._get_client()
                response = await asyncio.to_thread(
                    model.generate_content,  # type: ignore[union-attr]
                    _PROMPT.format(text=raw_text),
                )
            except Exception as exc:
                if isinstance(exc, (ConnectionError, TimeoutError)):
                    raise
                logger.error("gemini_api_error", error=str(exc))
                raise OcrApiError(f"Gemini API error: {exc}") from exc

            text = response.text.strip()  # type: ignore[union-attr]
            logger.info("gemini_response", raw_response=text[:200])

            # Strip markdown code fence if present
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text[3:]
                text = text.rsplit("```", 1)[0].strip()

            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                logger.warning("gemini_invalid_json", raw_response=text[:200])
                raise OcrExtractionError(
                    "Gemini returned invalid JSON"
                ) from exc

            result = PassportOcrResult(
                last_name=data.get("last_name"),
                first_name=data.get("first_name"),
                middle_name=data.get("middle_name"),
            )

            if not result.full_name():
                raise OcrExtractionError("No name fields extracted")

            logger.info("gemini_extracted", full_name=result.full_name())
            return result
```

**Step 5: Write tests for GeminiService**

```python
# tests/ocr/test_gemini_service.py
"""Tests for GeminiService."""

from unittest.mock import MagicMock, patch

import pytest

from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.gemini_service import GeminiService
from libs.ocr.models import PassportOcrResult


def _mock_response(text: str) -> MagicMock:
    resp = MagicMock()
    resp.text = text
    return resp


@pytest.mark.asyncio(loop_scope="session")
class TestGeminiService:
    async def test_extract_name_valid_json(self) -> None:
        service = GeminiService(api_key="fake")
        response = _mock_response(
            '{"last_name": "Ivanov", "first_name": "Ivan", "middle_name": "Ivanovich"}'
        )
        with patch.object(service, "_get_client") as mock_client:
            mock_model = MagicMock()
            mock_model.generate_content.return_value = response
            mock_client.return_value = mock_model

            result = await service.extract_name("IVANOV IVAN")

        assert result == PassportOcrResult("Ivanov", "Ivan", "Ivanovich")

    async def test_extract_name_strips_code_fence(self) -> None:
        service = GeminiService(api_key="fake")
        response = _mock_response(
            '```json\n{"last_name": "Karimov", "first_name": "Ali", "middle_name": null}\n```'
        )
        with patch.object(service, "_get_client") as mock_client:
            mock_model = MagicMock()
            mock_model.generate_content.return_value = response
            mock_client.return_value = mock_model

            result = await service.extract_name("KARIMOV ALI")

        assert result == PassportOcrResult("Karimov", "Ali", None)

    async def test_extract_name_invalid_json_raises_extraction_error(self) -> None:
        service = GeminiService(api_key="fake")
        response = _mock_response("I cannot parse this text")
        with patch.object(service, "_get_client") as mock_client:
            mock_model = MagicMock()
            mock_model.generate_content.return_value = response
            mock_client.return_value = mock_model

            with pytest.raises(OcrExtractionError, match="invalid JSON"):
                await service.extract_name("garbage")

    async def test_extract_name_all_null_raises_extraction_error(self) -> None:
        service = GeminiService(api_key="fake")
        response = _mock_response(
            '{"last_name": null, "first_name": null, "middle_name": null}'
        )
        with patch.object(service, "_get_client") as mock_client:
            mock_model = MagicMock()
            mock_model.generate_content.return_value = response
            mock_client.return_value = mock_model

            with pytest.raises(OcrExtractionError, match="No name fields"):
                await service.extract_name("unreadable")

    async def test_extract_name_api_error_raises_ocr_api_error(self) -> None:
        service = GeminiService(api_key="fake")
        with patch.object(service, "_get_client") as mock_client:
            mock_model = MagicMock()
            mock_model.generate_content.side_effect = RuntimeError("API down")
            mock_client.return_value = mock_model

            with pytest.raises(OcrApiError, match="Gemini API error"):
                await service.extract_name("text")
```

**Step 6: Run tests**

Run: `pytest tests/ocr/ -v`
Expected: all PASS

**Step 7: Commit**

```
feat: add TextractService + GeminiService with tests (libs/ocr/)
```

---

### Task 4: OcrPipeline — Orchestrator

**Files:**
- Create: `libs/ocr/ocr_pipeline.py`
- Test: `tests/ocr/test_ocr_pipeline.py`

**Step 1: Create `libs/ocr/ocr_pipeline.py`**

```python
"""OcrPipeline — orchestrates download → preprocess → Textract → Gemini."""

import asyncio
import io

import structlog
from PIL import Image

from libs.ocr.gemini_service import GeminiService
from libs.ocr.models import PassportOcrResult
from libs.ocr.textract_service import TextractService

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
    img = img.resize(new_size, Image.LANCZOS)
    logger.info("image_resized", original=(w, h), new=new_size)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


class OcrPipeline:
    """Download image from Telegram → preprocess → Textract → Gemini."""

    __slots__ = ("_textract", "_gemini")

    def __init__(
        self, textract: TextractService, gemini: GeminiService
    ) -> None:
        self._textract = textract
        self._gemini = gemini

    async def recognize(self, file_id: str, bot: object) -> PassportOcrResult:
        """Full OCR pipeline: download → preprocess → recognize → extract."""
        # Download from Telegram
        buf = await bot.download(file_id)  # type: ignore[union-attr]
        assert buf is not None
        image_bytes = buf.read()
        logger.info("image_downloaded", file_id=file_id, size=len(image_bytes))

        # Preprocess (resize in thread to avoid blocking)
        processed = await asyncio.to_thread(_preprocess, image_bytes)

        # Textract: image → raw text
        raw_text = await self._textract.recognize(processed)

        # Gemini: raw text → structured name
        result = await self._gemini.extract_name(raw_text)
        logger.info("ocr_pipeline_complete", full_name=result.full_name())
        return result
```

**Step 2: Write tests for OcrPipeline**

```python
# tests/ocr/test_ocr_pipeline.py
"""Tests for OcrPipeline."""

import io
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.models import PassportOcrResult
from libs.ocr.ocr_pipeline import OcrPipeline


def _make_bot(image_bytes: bytes = b"fake_image") -> AsyncMock:
    bot = AsyncMock()
    bot.download.return_value = io.BytesIO(image_bytes)
    return bot


def _make_pipeline(
    raw_text: str = "IVANOV IVAN",
    ocr_result: PassportOcrResult | None = None,
) -> OcrPipeline:
    textract = AsyncMock()
    textract.recognize.return_value = raw_text
    gemini = AsyncMock()
    gemini.extract_name.return_value = ocr_result or PassportOcrResult(
        "Ivanov", "Ivan", None
    )
    return OcrPipeline(textract, gemini)


@pytest.mark.asyncio(loop_scope="session")
class TestOcrPipeline:
    async def test_recognize_success(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot()

        result = await pipeline.recognize("file123", bot)

        assert result.full_name() == "Ivanov Ivan"
        bot.download.assert_awaited_once_with("file123")

    async def test_recognize_passes_bytes_to_textract(self) -> None:
        pipeline = _make_pipeline()
        bot = _make_bot(b"real_bytes")

        await pipeline.recognize("file123", bot)

        pipeline._textract.recognize.assert_awaited_once()  # type: ignore[union-attr]
        call_args = pipeline._textract.recognize.call_args[0][0]  # type: ignore[union-attr]
        assert isinstance(call_args, bytes)

    async def test_recognize_textract_error_propagates(self) -> None:
        pipeline = _make_pipeline()
        pipeline._textract.recognize.side_effect = OcrApiError("API down")  # type: ignore[union-attr]
        bot = _make_bot()

        with pytest.raises(OcrApiError, match="API down"):
            await pipeline.recognize("file123", bot)

    async def test_recognize_gemini_error_propagates(self) -> None:
        pipeline = _make_pipeline()
        pipeline._gemini.extract_name.side_effect = OcrExtractionError("bad")  # type: ignore[union-attr]
        bot = _make_bot()

        with pytest.raises(OcrExtractionError, match="bad"):
            await pipeline.recognize("file123", bot)
```

**Step 3: Run tests**

Run: `pytest tests/ocr/ -v`
Expected: all PASS

**Step 4: Commit**

```
feat: add OcrPipeline orchestrator with tests
```

---

### Task 5: ContentFilterMiddleware — Universal Two-Mode

**Files:**
- Create: `libs/middleware/__init__.py`
- Create: `libs/middleware/content_filter.py`
- Modify: `call_bot/features/trainee/middleware/content_filter.py` (delete, replace with import)
- Modify: `call_bot/features/trainee/__init__.py` (update import)
- Test: `tests/middleware/test_content_filter.py`

**Step 1: Create `libs/middleware/__init__.py`**

```python
"""Shared middleware library."""
```

**Step 2: Create `libs/middleware/content_filter.py`**

```python
"""ContentFilterMiddleware — universal two-mode content filter.

Two modes:
- Block ALL (rules=None): blocks every message (trainee dialog sub-router)
- FSM rules (rules={...}): checks FSM state, applies matching content rule
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from aiogram import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, TelegramObject

from call_bot.common.schedule_delete import schedule_delete


@dataclass(frozen=True, slots=True)
class ContentRule:
    """Rule for a specific FSM state."""

    allowed: frozenset[str]
    error_msg: str


class ContentFilterMiddleware(BaseMiddleware):
    """Block messages based on content type.

    - rules=None → block ALL messages (trainee mode)
    - rules={state: ContentRule} → FSM-based filtering (topic mode)
    """

    __slots__ = ("_default_msg", "_rules")

    def __init__(
        self,
        default_msg: str,
        rules: dict[str, ContentRule] | None = None,
    ) -> None:
        self._default_msg = default_msg
        self._rules = rules
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        # Block ALL mode
        if self._rules is None:
            await self._block(event, self._default_msg)
            return None

        # FSM rules mode
        state: FSMContext = data["state"]
        current_state = await state.get_state()

        # No FSM state → block with default message
        if current_state is None:
            await self._block(event, self._default_msg)
            return None

        # No rule for this state → pass through
        rule = self._rules.get(current_state)
        if rule is None:
            return await handler(event, data)

        # Check content type
        if event.content_type in rule.allowed:
            return await handler(event, data)

        # Wrong content type → block with rule's error message
        await self._block(event, rule.error_msg)
        return None

    @staticmethod
    async def _block(event: Message, msg: str) -> None:
        """Reply with error and schedule_delete both messages."""
        reply = await event.answer(msg)
        assert event.bot is not None
        schedule_delete(
            event.bot,
            event.chat.id,
            [event.message_id, reply.message_id],
        )
```

**Step 3: Update trainee content_filter.py to re-export from libs**

Replace `call_bot/features/trainee/middleware/content_filter.py` content:

```python
"""ContentFilterMiddleware — re-export from shared libs."""

from libs.middleware.content_filter import ContentFilterMiddleware

__all__ = ["ContentFilterMiddleware"]
```

**Step 4: Write tests for ContentFilterMiddleware**

```python
# tests/middleware/test_content_filter.py
"""Tests for universal ContentFilterMiddleware."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from libs.middleware.content_filter import ContentFilterMiddleware, ContentRule


def _make_message(content_type: str = "text") -> MagicMock:
    msg = MagicMock()
    msg.content_type = content_type
    msg.chat.id = 123
    msg.message_id = 456
    msg.bot = MagicMock()
    msg.answer = AsyncMock(return_value=MagicMock(message_id=789))
    return msg


def _make_state(state_value: str | None = None) -> MagicMock:
    state = MagicMock()
    state.get_state = AsyncMock(return_value=state_value)
    return state


@pytest.mark.asyncio(loop_scope="session")
class TestBlockAllMode:
    """rules=None → block every message."""

    async def test_blocks_message(self) -> None:
        mw = ContentFilterMiddleware(default_msg="blocked")
        handler = AsyncMock()
        msg = _make_message()
        with patch("libs.middleware.content_filter.schedule_delete"):
            result = await mw(handler, msg, {})
        assert result is None
        handler.assert_not_awaited()
        msg.answer.assert_awaited_once_with("blocked")

    async def test_passes_callback_query(self) -> None:
        mw = ContentFilterMiddleware(default_msg="blocked")
        handler = AsyncMock(return_value="ok")
        cbq = MagicMock(spec=[])  # Not a Message
        result = await mw(handler, cbq, {})
        assert result == "ok"
        handler.assert_awaited_once()


@pytest.mark.asyncio(loop_scope="session")
class TestFsmRulesMode:
    """rules={...} → FSM-based filtering."""

    async def test_no_state_blocks_with_default(self) -> None:
        rules = {"SomeState:step": ContentRule(frozenset({"text"}), "wrong")}
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock()
        msg = _make_message()
        state = _make_state(None)
        with patch("libs.middleware.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})
        assert result is None
        msg.answer.assert_awaited_once_with("use buttons")

    async def test_state_with_no_rule_passes_through(self) -> None:
        rules = {"SomeState:step": ContentRule(frozenset({"text"}), "wrong")}
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock(return_value="ok")
        msg = _make_message()
        state = _make_state("OtherState:step")
        result = await mw(handler, msg, {"state": state})
        assert result == "ok"

    async def test_allowed_content_type_passes(self) -> None:
        rules = {
            "TopicSG:waiting_csv": ContentRule(frozenset({"document"}), "send csv")
        }
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock(return_value="ok")
        msg = _make_message(content_type="document")
        state = _make_state("TopicSG:waiting_csv")
        result = await mw(handler, msg, {"state": state})
        assert result == "ok"

    async def test_wrong_content_type_blocks(self) -> None:
        rules = {
            "TopicSG:waiting_csv": ContentRule(frozenset({"document"}), "send csv")
        }
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock()
        msg = _make_message(content_type="text")
        state = _make_state("TopicSG:waiting_csv")
        with patch("libs.middleware.content_filter.schedule_delete"):
            result = await mw(handler, msg, {"state": state})
        assert result is None
        msg.answer.assert_awaited_once_with("send csv")

    async def test_photo_allowed_in_passport_state(self) -> None:
        rules = {
            "TopicSG:waiting_passport_photo": ContentRule(
                frozenset({"photo", "document"}), "send photo"
            )
        }
        mw = ContentFilterMiddleware(default_msg="use buttons", rules=rules)
        handler = AsyncMock(return_value="ok")
        msg = _make_message(content_type="photo")
        state = _make_state("TopicSG:waiting_passport_photo")
        result = await mw(handler, msg, {"state": state})
        assert result == "ok"
```

**Step 5: Run tests**

Run: `pytest tests/middleware/test_content_filter.py -v`
Expected: 7 PASS

**Step 6: Verify trainee tests still pass**

Run: `pytest tests/ -x -q --timeout=30`
Expected: all pass

**Step 7: Commit**

```
feat: universal ContentFilterMiddleware with two modes (libs/middleware/)
```

---

### Task 6: Topic Templates Split + Bilingual

**Files:**
- Delete: `call_bot/features/topic/templates.py` (file → directory)
- Create: `call_bot/features/topic/templates/__init__.py`
- Create: `call_bot/features/topic/templates/menu.py`
- Create: `call_bot/features/topic/templates/upload.py`
- Create: `call_bot/features/topic/templates/clear.py`
- Create: `call_bot/features/topic/templates/get_id.py`
- Create: `call_bot/features/topic/templates/get_passport.py`
- Create: `call_bot/features/topic/templates/get_pseudonym.py`
- Create: `call_bot/features/topic/templates/get_email.py`
- Create: `call_bot/features/topic/templates/trainee_list.py`
- Modify: all existing topic handler imports
- Test: `tests/templates/test_topic_templates.py`

**Implementation notes:**
- Delete `templates.py` file, create `templates/` directory with same module path
- All methods converted to bilingual via `_t(ru=..., uz=...)`
- `__init__.py` re-exports all classes for backwards-compatible imports
- Update all existing handlers/middleware to import specific template classes
- Existing `TopicTemplates` references → specific class names (MenuTemplates, UploadTemplates, etc.)

**Files to update imports in:**
- `call_bot/features/topic/menu.py` → `MenuTemplates`
- `call_bot/features/topic/handlers/upload.py` → `UploadTemplates`
- `call_bot/features/topic/handlers/clear.py` → `ClearTemplates`
- `call_bot/features/topic/handlers/add_trainee.py` → `GetIdTemplates` (will be rewritten in Task 8)
- `call_bot/features/topic/handlers/trainee_list.py` → `TraineeListTemplates`
- `call_bot/features/topic/middleware/topic_access.py` → `MenuTemplates`
- `call_bot/features/topic/provide_menu.py` (if it imports templates)

**Step 1:** Delete old `templates.py`, create `templates/` directory with all split files. Each file has `@dataclass(frozen=True, slots=True)` class with `@staticmethod` methods using `_t(ru, uz)`.

**Step 2:** Create `templates/__init__.py` with re-exports:
```python
from call_bot.features.topic.templates.clear import ClearTemplates
from call_bot.features.topic.templates.get_email import GetEmailTemplates
from call_bot.features.topic.templates.get_id import GetIdTemplates
from call_bot.features.topic.templates.get_passport import GetPassportTemplates
from call_bot.features.topic.templates.get_pseudonym import GetPseudonymTemplates
from call_bot.features.topic.templates.menu import MenuTemplates
from call_bot.features.topic.templates.trainee_list import TraineeListTemplates
from call_bot.features.topic.templates.upload import UploadTemplates

__all__ = [
    "ClearTemplates",
    "GetEmailTemplates",
    "GetIdTemplates",
    "GetPassportTemplates",
    "GetPseudonymTemplates",
    "MenuTemplates",
    "TraineeListTemplates",
    "UploadTemplates",
]
```

**Step 3:** Update all existing handler/middleware imports.

**Step 4:** Write template tests (verify bilingual + content).

**Step 5:** Run full test suite.

Run: `pytest tests/ -x -q --timeout=30`
Expected: all pass

**Step 6: Commit**

```
refactor: split TopicTemplates into per-handler bilingual template files
```

---

### Task 7: Config + Protocol + DI

**Files:**
- Modify: `call_bot/config.py`
- Modify: `call_bot/services/protocols.py`
- Create: `call_bot/providers/ocr.py`

**Step 1: Add OCR config fields**

```python
# call_bot/config.py — add after error_topic_id
# OCR services (AWS Textract + Google Gemini)
gemini_api_key: str = ""
aws_access_key_id: str = ""
aws_secret_access_key: str = ""
aws_region: str = "us-east-1"
```

**Step 2: Add PassportRecognizer protocol**

```python
# call_bot/services/protocols.py — add at end
if TYPE_CHECKING:
    from aiogram import Bot
    from libs.ocr.models import PassportOcrResult

@runtime_checkable
class PassportRecognizer(Protocol):
    """OCR pipeline — recognize passport photo."""

    async def recognize(self, file_id: str, bot: "Bot") -> "PassportOcrResult": ...
```

**Step 3: Create OcrProvider**

```python
# call_bot/providers/ocr.py
"""OcrProvider — APP-scoped OCR services."""

import boto3
from dishka import AnyOf, Provider, Scope, provide

from call_bot.config import Settings
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from libs.ocr.textract_service import TextractService
from call_bot.services.protocols import PassportRecognizer


class OcrProvider(Provider):
    """Provides OCR pipeline components (APP scope)."""

    scope = Scope.APP

    @provide
    def textract_service(self, settings: Settings) -> TextractService:
        client = boto3.client(
            "textract",
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
            region_name=settings.aws_region,
        )
        return TextractService(client)

    @provide
    def gemini_service(self, settings: Settings) -> GeminiService:
        return GeminiService(api_key=settings.gemini_api_key)

    @provide
    def ocr_pipeline(
        self, textract: TextractService, gemini: GeminiService
    ) -> AnyOf[OcrPipeline, PassportRecognizer]:
        return OcrPipeline(textract, gemini)
```

**Step 4: Verify provider auto-discovery works**

Run: `python -c "from call_bot.providers import get_all_providers; print([type(p).__name__ for p in get_all_providers()])"`
Expected: includes `OcrProvider`

**Step 5: Commit**

```
feat: add OCR config, PassportRecognizer protocol, OcrProvider
```

---

### Task 8: Add Trainee Handlers — Multi-Step Flow

**Files:**
- Delete: `call_bot/features/topic/handlers/add_trainee.py` (single file → directory)
- Create: `call_bot/features/topic/handlers/add_trainee/__init__.py`
- Create: `call_bot/features/topic/handlers/add_trainee/get_id.py`
- Create: `call_bot/features/topic/handlers/add_trainee/get_passport.py`
- Create: `call_bot/features/topic/handlers/add_trainee/get_pseudonym.py`
- Create: `call_bot/features/topic/handlers/add_trainee/get_email.py`
- Modify: `call_bot/features/topic/handlers/__init__.py` (update import)
- Test: `tests/features/topic/test_add_trainee_get_id.py`
- Test: `tests/features/topic/test_add_trainee_get_passport.py`
- Test: `tests/features/topic/test_add_trainee_get_pseudonym.py`
- Test: `tests/features/topic/test_add_trainee_get_email.py`

**Step 1: Create handler directory**

`call_bot/features/topic/handlers/add_trainee/__init__.py`:
```python
"""Add trainee flow — multi-step FSM handlers."""

from aiogram import Router

from call_bot.features.topic.handlers.add_trainee.get_email import (
    create_router as create_email_router,
)
from call_bot.features.topic.handlers.add_trainee.get_id import (
    create_router as create_id_router,
)
from call_bot.features.topic.handlers.add_trainee.get_passport import (
    create_router as create_passport_router,
)
from call_bot.features.topic.handlers.add_trainee.get_pseudonym import (
    create_router as create_pseudonym_router,
)


def create_router() -> Router:
    """Create add-trainee router with all step sub-routers."""
    router = Router(name="topic_add_trainee")
    router.include_router(create_id_router())
    router.include_router(create_passport_router())
    router.include_router(create_pseudonym_router())
    router.include_router(create_email_router())
    return router
```

**Step 2: Create get_id.py (step 1)**

```python
"""Step 1: Get Telegram ID for new trainee."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetIdTemplates

logger = structlog.get_logger(__name__)

_MAX_ID_LENGTH = 15


def create_router() -> Router:
    """Create get-id sub-router."""
    router = Router(name="topic_get_id")

    @router.callback_query(TopicMenuCallback.filter(F.action == "add_manager"))
    async def on_add_manager(callback: CallbackQuery, state: FSMContext) -> None:
        """Ask owner to enter trainee's Telegram ID."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            msg.chat.id,
            GetIdTemplates.enter_manager_id(),
            message_thread_id=msg.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_manager_id)
        await callback.answer()

    @router.message(TopicSG.waiting_manager_id)
    async def on_manager_id_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate Telegram ID format, proceed to passport photo."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()
        if not text.isdigit() or len(text) > _MAX_ID_LENGTH:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetIdTemplates.invalid_manager_id(),
                message_thread_id=message.message_thread_id,
            )
            return

        telegram_id = int(text)
        await state.update_data(telegram_id=telegram_id)
        logger.info("trainee_id_entered", telegram_id=telegram_id)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetIdTemplates.ask_passport_photo(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_passport_photo)

    return router
```

**Step 3: Create get_passport.py (step 2)**

```python
"""Step 2: Get passport photo, run OCR pipeline."""

import traceback

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.config import Settings
from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetPassportTemplates, GetPseudonymTemplates
from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.templates import OcrTemplates
from call_bot.services.protocols import PassportRecognizer

logger = structlog.get_logger(__name__)


async def _notify_error_topic(
    bot: object, settings: Settings, error_text: str
) -> None:
    """Send technical error to error topic (best-effort)."""
    if not settings.error_topic_id or not settings.owner_group_id:
        return
    import contextlib

    with contextlib.suppress(Exception):
        await bot.send_message(  # type: ignore[union-attr]
            settings.owner_group_id,
            f"OCR error:\n\n{error_text[:4000]}",
            message_thread_id=settings.error_topic_id,
        )


def create_router() -> Router:
    """Create get-passport sub-router."""
    router = Router(name="topic_get_passport")

    @router.message(TopicSG.waiting_passport_photo, F.photo)
    @inject
    async def on_photo_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportRecognizer],
        settings: FromDishka[Settings],
    ) -> None:
        """Process compressed photo from Telegram."""
        assert message.photo is not None
        assert message.bot is not None
        file_id = message.photo[-1].file_id
        await _process_passport(message, state, ocr, settings, file_id)

    @router.message(TopicSG.waiting_passport_photo, F.document)
    @inject
    async def on_document_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportRecognizer],
        settings: FromDishka[Settings],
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
                GetPassportTemplates.invalid_document_type(),
                message_thread_id=message.message_thread_id,
            )
            return

        file_id = message.document.file_id
        await _process_passport(message, state, ocr, settings, file_id)

    return router


async def _process_passport(
    message: Message,
    state: FSMContext,
    ocr: PassportRecognizer,
    settings: Settings,
    file_id: str,
) -> None:
    """Common passport processing: OCR → show result → next step."""
    assert message.bot is not None
    tracker = FSMMessageTracker(state)
    await tracker.track(message.message_id)

    # Show "processing" message
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPassportTemplates.processing_photo(),
        message_thread_id=message.message_thread_id,
    )

    try:
        result = await ocr.recognize(file_id, message.bot)
    except OcrApiError:
        logger.error("ocr_api_error", file_id=file_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.service_unavailable(),
            message_thread_id=message.message_thread_id,
        )
        tb = traceback.format_exc()
        await _notify_error_topic(message.bot, settings, tb)
        return
    except OcrExtractionError:
        logger.warning("ocr_extraction_failed", file_id=file_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.unreadable_photo(),
            message_thread_id=message.message_thread_id,
        )
        return

    full_name = result.full_name()
    await state.update_data(real_name=full_name)
    logger.info("passport_recognized", full_name=full_name)

    # Show extracted name + ask for pseudonym
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPassportTemplates.passport_result(name=full_name),
        message_thread_id=message.message_thread_id,
    )
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPseudonymTemplates.ask_pseudonym(),
        message_thread_id=message.message_thread_id,
    )
    await state.set_state(TopicSG.waiting_pseudonym)
```

**Step 4: Create get_pseudonym.py (step 3)**

```python
"""Step 3: Get pseudonym (display name) for trainee."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetEmailTemplates, GetPseudonymTemplates

logger = structlog.get_logger(__name__)

_MIN_LENGTH = 3
_MAX_LENGTH = 50


def create_router() -> Router:
    """Create get-pseudonym sub-router."""
    router = Router(name="topic_get_pseudonym")

    @router.message(TopicSG.waiting_pseudonym)
    async def on_pseudonym_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate pseudonym length, proceed to email."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()
        if len(text) < _MIN_LENGTH or len(text) > _MAX_LENGTH:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetPseudonymTemplates.invalid_pseudonym(),
                message_thread_id=message.message_thread_id,
            )
            return

        await state.update_data(pseudonym=text)
        logger.info("pseudonym_entered", pseudonym=text)

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetEmailTemplates.ask_email(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_email)

    return router
```

**Step 5: Create get_email.py (step 4 — final)**

```python
"""Step 4: Get email, validate, save trainee."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject
from email_validator import EmailNotValidError, validate_email

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetEmailTemplates
from call_bot.repositories.protocols import ManagerBulkWriter

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create get-email sub-router."""
    router = Router(name="topic_get_email")

    @router.message(TopicSG.waiting_email)
    @inject
    async def on_email_entered(
        message: Message,
        state: FSMContext,
        manager_writer: FromDishka[ManagerBulkWriter],
    ) -> None:
        """Validate email, read all FSM data, upsert manager."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()

        try:
            result = validate_email(text, check_deliverability=False)
            email = result.normalized
        except EmailNotValidError:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetEmailTemplates.invalid_email(),
                message_thread_id=message.message_thread_id,
            )
            return

        # Read all collected data from FSM
        data = await state.get_data()
        telegram_id = data["telegram_id"]
        real_name = data["real_name"]
        pseudonym = data["pseudonym"]

        # Upsert manager
        await manager_writer.upsert(
            {
                "telegram_id": telegram_id,
                "name": pseudonym,
                "real_name": real_name,
                "email": email,
                "role": "trainee",
                "is_active": True,
            }
        )

        logger.info(
            "trainee_saved",
            telegram_id=telegram_id,
            pseudonym=pseudonym,
        )

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetEmailTemplates.trainee_saved(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(None)

    return router
```

**Step 6: Update `handlers/__init__.py`**

The import for `create_add_trainee_router` stays the same path (`call_bot.features.topic.handlers.add_trainee`), just now points to directory `__init__.py` instead of file.

**Step 7: Write handler tests**

Write unit tests for each handler:
- `test_add_trainee_get_id.py`: valid ID → stores + next state, invalid format → error, too long → error
- `test_add_trainee_get_passport.py`: photo success → stores real_name + next state, OcrApiError → error + error topic, OcrExtractionError → error, non-image document → error
- `test_add_trainee_get_pseudonym.py`: valid → stores + next state, too short → error, too long → error
- `test_add_trainee_get_email.py`: valid email → upsert + saved message + state=None, invalid email → error

**Step 8: Run tests**

Run: `pytest tests/features/topic/ -v`
Expected: all PASS

**Step 9: Commit**

```
feat: add multi-step add_trainee flow (get_id → get_passport → get_pseudonym → get_email)
```

---

### Task 9: Topic Setup Wiring — ContentFilterMiddleware + Router

**Files:**
- Modify: `call_bot/features/topic/__init__.py`
- Modify: `call_bot/features/topic/handlers/upload.py` (remove catch-all handler)

**Step 1: Wire ContentFilterMiddleware with FSM rules in topic setup**

```python
# call_bot/features/topic/__init__.py
"""Topic feature — owner menu in forum topic."""

from aiogram import Router

from call_bot.features.topic.handlers import register_all
from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import (
    GetEmailTemplates,
    GetIdTemplates,
    GetPassportTemplates,
    GetPseudonymTemplates,
    MenuTemplates,
    UploadTemplates,
)
from libs.middleware.content_filter import ContentFilterMiddleware, ContentRule


def setup() -> Router:
    """Create router with topic handlers, access + content filter middleware."""
    router = Router(name="topic")
    router.message.outer_middleware(TopicAccessMiddleware())
    router.callback_query.outer_middleware(TopicAccessMiddleware())

    # Content filter: FSM-based rules for each waiting state
    content_rules = {
        TopicSG.waiting_csv.state: ContentRule(
            frozenset({"document"}), UploadTemplates.send_csv_file()
        ),
        TopicSG.waiting_manager_id.state: ContentRule(
            frozenset({"text"}), GetIdTemplates.send_text()
        ),
        TopicSG.waiting_passport_photo.state: ContentRule(
            frozenset({"photo", "document"}), GetPassportTemplates.send_photo()
        ),
        TopicSG.waiting_pseudonym.state: ContentRule(
            frozenset({"text"}), GetPseudonymTemplates.send_text()
        ),
        TopicSG.waiting_email.state: ContentRule(
            frozenset({"text"}), GetEmailTemplates.send_text()
        ),
    }
    content_mw = ContentFilterMiddleware(
        default_msg=MenuTemplates.use_menu_buttons(),
        rules=content_rules,
    )
    router.message.outer_middleware(content_mw)

    register_all(router)
    return router
```

**Note:** ContentFilterMiddleware error messages for each state need corresponding `@staticmethod` methods in template classes:
- `UploadTemplates.send_csv_file()` — "Send a .csv file"
- `GetIdTemplates.send_text()` — "Enter text"
- `GetPassportTemplates.send_photo()` — "Send a photo"
- `GetPseudonymTemplates.send_text()` — "Enter text"
- `GetEmailTemplates.send_text()` — "Enter text"
- `MenuTemplates.use_menu_buttons()` — "Use menu buttons"

**Step 2: Remove `on_non_csv_in_upload` from upload.py**

Delete the catch-all handler at the bottom of `create_router()` in `upload.py` (lines ~107-118). ContentFilterMiddleware now handles wrong content type.

**Step 3: Run full test suite**

Run: `pytest tests/ -x -q --timeout=30`
Expected: all pass

**Step 4: Commit**

```
feat: wire ContentFilterMiddleware with FSM rules in topic setup
```

---

### Task 10: Integration Tests + Cleanup

**Files:**
- Create: `tests/features/topic/test_add_trainee_integration.py`
- Modify: `.claude/rules/project-structure.md`

**Step 1: Write integration test for full add-trainee flow**

Test the complete flow using MockTelegramBot:
1. Click "Add manager" button → bot asks for Telegram ID
2. Send "123456789" → bot asks for passport photo
3. Send photo → OCR pipeline mocked → bot shows FIO + asks pseudonym
4. Send "TestName" → bot asks for email
5. Send "test@example.com" → bot confirms "Trainee saved"
6. Verify manager upserted in mock

**Step 2: Write integration test for OCR error recovery**

1. Send photo → OcrApiError → bot shows "Service unavailable" + error topic notified
2. Send another photo → success → flow continues

**Step 3: Write integration test for ContentFilterMiddleware**

1. In `waiting_passport_photo` state, send text → blocked + auto-deleted
2. In `waiting_email` state, send photo → blocked + auto-deleted
3. No FSM state, send random text → blocked with default message

**Step 4: Run full test suite + /lint**

Run: `pytest tests/ -x -q --timeout=30`
Run: `/lint`
Expected: all pass, no lint errors

**Step 5: Update project-structure.md**

Add:
- `libs/ocr/` — models, errors, templates, textract, gemini, pipeline
- `libs/middleware/` — ContentFilterMiddleware
- `call_bot/providers/ocr.py` — OcrProvider
- `call_bot/features/topic/handlers/add_trainee/` — multi-step handler directory
- `call_bot/features/topic/templates/` — per-handler template files

**Step 6: Commit**

```
feat: add integration tests, update project structure (Phase 30 complete)
```

---

### Post-Implementation: Full Cycle

After all tasks complete, run the mandatory post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
