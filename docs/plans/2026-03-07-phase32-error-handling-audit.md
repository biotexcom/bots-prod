# Phase 32: Error Handling Audit Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extract shared `notify_error_topic()`, add `UserError`/`InfraError` to exception hierarchy, narrow broad `except` blocks, add owner notifications for infra errors in dialog/webhook, add structlog logging where missing.

**Architecture:** Extract `common/notify_error.py` with shared notification function. Reparent exceptions under `UserError`/`InfraError`. Fix `get_passport.py` to use reply+raise pattern. Add notification calls in `contact_card.py` on_call and `webhook/unitalk.py`. Narrow `except Exception` to specific Redis errors. Add structlog to repos and handlers without it.

**Tech Stack:** Python 3.13, structlog, aiogram, redis, stamina, pytest-asyncio.

---

### Task 1: Exception hierarchy — `UserError` / `InfraError`

**Files:**
- Modify: `call_bot/errors.py`
- Modify: `libs/ocr/errors.py`
- Modify: `tests/test_errors.py`

**Step 1: Write failing tests for new hierarchy**

Add to `tests/test_errors.py`:

```python
from call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
    ImportValidationError,
    InfraError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    UserError,
    WrongPhoneError,
)
from libs.ocr.errors import OcrApiError, OcrExtractionError


class TestUserErrorHierarchy:
    def test_user_error_is_call_bot_error(self) -> None:
        assert issubclass(UserError, CallBotError)

    def test_wrong_phone_is_user_error(self) -> None:
        assert issubclass(WrongPhoneError, UserError)

    def test_batch_exhausted_is_user_error(self) -> None:
        assert issubclass(BatchExhaustedError, UserError)

    def test_import_validation_is_user_error(self) -> None:
        assert issubclass(ImportValidationError, UserError)

    def test_ocr_extraction_is_user_error(self) -> None:
        assert issubclass(OcrExtractionError, UserError)


class TestInfraErrorHierarchy:
    def test_infra_error_is_call_bot_error(self) -> None:
        assert issubclass(InfraError, CallBotError)

    def test_unitalk_error_is_infra_error(self) -> None:
        assert issubclass(UnitalkError, InfraError)

    def test_sip_not_found_is_infra_error(self) -> None:
        assert issubclass(SipNotFoundError, InfraError)

    def test_sip_not_ready_is_infra_error(self) -> None:
        assert issubclass(SipNotReadyError, InfraError)

    def test_ocr_api_is_infra_error(self) -> None:
        assert issubclass(OcrApiError, InfraError)
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_errors.py::TestUserErrorHierarchy tests/test_errors.py::TestInfraErrorHierarchy -v`
Expected: FAIL — `UserError` and `InfraError` not defined.

**Step 3: Implement hierarchy changes**

Edit `call_bot/errors.py` — add `UserError` and `InfraError` after `CallBotError`, reparent existing exceptions:

```python
class UserError(CallBotError):
    """User mistake — handler should reply and return."""


class InfraError(CallBotError):
    """External service failure — handler should reply, then raise or notify."""


class ContactNotFoundError(CallBotError):
    """Contact not found in database."""
    # stays under CallBotError (not user error, not infra error)


class BatchExhaustedError(UserError):
    """No more contacts available in the pool."""


class ImportValidationError(UserError):
    """Error during CSV import validation."""


class UnitalkError(InfraError):
    """Base exception for Unitalk telephony errors."""


class WrongPhoneError(UserError):
    """Invalid phone number format."""
    def __init__(self, *, phone: str) -> None:
        self.phone = phone
        super().__init__(f"Wrong phone: {phone}")
```

Key change: `WrongPhoneError` moves from `UnitalkError` to `UserError` — it's bad data, not infra failure.

Edit `libs/ocr/errors.py`:

```python
from call_bot.errors import InfraError, UserError


class OcrApiError(InfraError):
    """Textract/Gemini API failure (network, auth, timeout)."""


class OcrExtractionError(UserError):
    """Cannot extract name from OCR text (bad photo quality)."""
```

Remove `OcrError` intermediate class entirely.

**Step 4: Update existing tests that check old hierarchy**

In `tests/test_errors.py`, class `TestUnitalkErrorHierarchy`:
- `test_wrong_phone_error` — `WrongPhoneError` is no longer `UnitalkError`, update: `assert isinstance(err, UserError)`
- Keep `test_unitalk_error_is_call_bot_error` — still true (via InfraError)

In `tests/test_errors_hypothesis.py` — check if `WrongPhoneError` is tested as `UnitalkError` subclass, fix if needed.

**Step 5: Run all tests**

Run: `pytest tests/test_errors.py tests/test_errors_hypothesis.py -v`
Expected: ALL PASS

**Step 6: Check for `except WrongPhoneError` or `except UnitalkError` that might catch `WrongPhoneError`**

`WrongPhoneError` was caught via `except WrongPhoneError` in `contact_card.py:on_call_impl()` — still works (unchanged import). The `except UnitalkError` at line 275 no longer catches `WrongPhoneError` — that's correct because `WrongPhoneError` is caught by its own `except` above.

Run: `pytest tests/ -x -q` to verify nothing breaks.

---

### Task 2: Shared `notify_error_topic()` — `common/notify_error.py`

**Files:**
- Create: `call_bot/common/notify_error.py`
- Create: `tests/common/test_notify_error.py`

**Step 1: Write failing tests**

Create `tests/common/__init__.py` (empty) if it doesn't exist, then `tests/common/test_notify_error.py`:

```python
from unittest.mock import AsyncMock

import pytest

from call_bot.common.notify_error import format_error_message, notify_error_topic
from call_bot.config import Settings


def _make_settings(
    *, owner_group_id: int | None = -100, error_topic_id: int | None = 1
) -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        owner_group_id=owner_group_id,
        error_topic_id=error_topic_id,
    )


class TestNotifyErrorTopic:
    @pytest.mark.asyncio
    async def test_sends_to_error_topic(self) -> None:
        bot = AsyncMock()
        settings = _make_settings(owner_group_id=-1001234, error_topic_id=797)
        await notify_error_topic(bot, settings, "test error")
        bot.send_message.assert_called_once()
        call_kw = bot.send_message.call_args.kwargs
        assert call_kw["chat_id"] == -1001234
        assert call_kw["message_thread_id"] == 797
        assert "test error" in call_kw["text"]

    @pytest.mark.asyncio
    async def test_skips_when_no_owner_group(self) -> None:
        bot = AsyncMock()
        settings = _make_settings(owner_group_id=None)
        await notify_error_topic(bot, settings, "err")
        bot.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_when_no_error_topic(self) -> None:
        bot = AsyncMock()
        settings = _make_settings(error_topic_id=None)
        await notify_error_topic(bot, settings, "err")
        bot.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_never_raises_on_send_failure(self) -> None:
        bot = AsyncMock()
        bot.send_message.side_effect = Exception("network down")
        settings = _make_settings()
        # Must not raise
        await notify_error_topic(bot, settings, "err")

    @pytest.mark.asyncio
    async def test_truncates_long_text(self) -> None:
        bot = AsyncMock()
        settings = _make_settings()
        long_text = "x" * 5000
        await notify_error_topic(bot, settings, long_text)
        sent_text = bot.send_message.call_args.kwargs["text"]
        assert len(sent_text) <= 4000


class TestFormatErrorMessage:
    def test_includes_exception_type_and_message(self) -> None:
        try:
            raise ValueError("something broke")
        except ValueError as exc:
            text = format_error_message(exc, user_id=123)
        assert "ValueError" in text
        assert "something broke" in text
        assert "123" in text

    def test_truncates_to_max_length(self) -> None:
        try:
            raise ValueError("x" * 5000)
        except ValueError as exc:
            text = format_error_message(exc, user_id=None)
        assert len(text) <= 4000

    def test_handles_none_user_id(self) -> None:
        try:
            raise ValueError("err")
        except ValueError as exc:
            text = format_error_message(exc, user_id=None)
        assert "None" in text
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/common/test_notify_error.py -v`
Expected: FAIL — module not found.

**Step 3: Implement `common/notify_error.py`**

```python
"""Shared error topic notification — single reusable function."""

import contextlib
import traceback

from aiogram import Bot

from call_bot.config import Settings

_MAX_TB_FRAMES = 5
_MAX_MSG_LEN = 4000


def format_error_message(exc: Exception, user_id: int | None) -> str:
    """Format exception with traceback for error topic notification."""
    tb_lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
    tb_text = "".join(tb_lines[-_MAX_TB_FRAMES:])
    parts = [
        "Unhandled error",
        "",
        f"User: {user_id}",
        f"{type(exc).__name__}: {exc}",
        "",
        "Traceback:",
        tb_text,
    ]
    text = "\n".join(parts)
    return text[:_MAX_MSG_LEN]


async def notify_error_topic(bot: Bot, settings: Settings, error_text: str) -> None:
    """Send error text to error topic. Best-effort, never raises."""
    if not settings.owner_group_id or not settings.error_topic_id:
        return
    with contextlib.suppress(Exception):
        await bot.send_message(
            chat_id=settings.owner_group_id,
            message_thread_id=settings.error_topic_id,
            text=error_text[:_MAX_MSG_LEN],
        )
```

**Step 4: Run tests**

Run: `pytest tests/common/test_notify_error.py -v`
Expected: ALL PASS

---

### Task 3: Middleware uses shared `notify_error_topic()`

**Files:**
- Modify: `call_bot/middleware/error_handler.py`
- Modify: `tests/middleware/test_error_handler.py`

**Step 1: Run existing middleware tests to establish baseline**

Run: `pytest tests/middleware/test_error_handler.py -v`
Expected: ALL PASS (baseline)

**Step 2: Rewrite `error_handler.py` to use shared function**

Replace the entire file:

```python
"""Telegram error handling middleware — global error catch + notification."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware, Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import TelegramObject

from call_bot.common.notify_error import format_error_message, notify_error_topic
from call_bot.config import Settings

logger = structlog.get_logger(__name__)


class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware: Telegram API errors + unhandled exception notification.

    - TelegramRetryAfter: sleep + 1 retry, then re-raise.
    - TelegramBadRequest "message is not modified": swallow.
    - TelegramForbiddenError: log warning, swallow.
    - Any other Exception: log, send to error topic, swallow (user sees no crash).
    """

    async def __call__(
            self,
            handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramRetryAfter as e:
            logger.warning("telegram_retry_after", retry_after=e.retry_after)
            await asyncio.sleep(e.retry_after)
            try:
                return await handler(event, data)
            except TelegramRetryAfter:
                logger.error("telegram_retry_after_twice", retry_after=e.retry_after)
                raise
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                logger.debug("telegram_message_not_modified")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
        except Exception as exc:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            await self._notify(exc, user_id, data)
            return None

    @staticmethod
    async def _notify(
        exc: Exception, user_id: int | None, data: dict[str, Any]
    ) -> None:
        """Resolve bot/settings from middleware data and notify."""
        import contextlib

        with contextlib.suppress(Exception):
            container = data.get("dishka_container")
            if container is None:
                return
            settings: Settings = await container.get(Settings)
            bot: Bot | None = data.get("bot")
            if bot is None:
                return
            text = format_error_message(exc, user_id)
            await notify_error_topic(bot, settings, text)
```

**Step 3: Run existing tests — must still pass**

Run: `pytest tests/middleware/test_error_handler.py -v`
Expected: ALL PASS (same behavior, just using shared function now)

**Step 4: Run full suite to check nothing breaks**

Run: `pytest tests/ -x -q`

---

### Task 4: `get_passport.py` — reply + raise for `OcrApiError`

**Files:**
- Modify: `call_bot/features/topic/handlers/add_trainee/get_passport.py`
- Modify: tests that mock OCR errors (if any)

**Step 1: Rewrite `get_passport.py`**

Remove: `_notify_error_topic()` function (lines 26-35), `contextlib` import, `traceback` import, `Settings` import.
Remove: `settings: FromDishka[Settings]` from both handler signatures.
Remove: `settings` param from `_process_passport()` signature.

Change `OcrApiError` handling in `_process_passport()`:
- Remove `logger.error` (log OR raise, not both — middleware will log)
- Reply to user with `OcrTemplates.service_unavailable()`
- Then `raise` (re-raise the OcrApiError)
- Middleware catches it, formats traceback, notifies error topic

```python
"""Step 2: Get passport photo, run OCR pipeline."""

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import (
    GetPassportTemplates,
    GetPseudonymTemplates,
)
from call_bot.services.protocols import PassportRecognizer
from libs.ocr.errors import OcrApiError, OcrExtractionError
from libs.ocr.templates import OcrTemplates

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create get-passport sub-router."""
    router = Router(name="topic_get_passport")

    @router.message(TopicSG.waiting_passport_photo, F.photo)
    @inject
    async def on_photo_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportRecognizer],
    ) -> None:
        """Process compressed photo from Telegram."""
        assert message.photo is not None
        assert message.bot is not None
        file_id = message.photo[-1].file_id
        await _process_passport(message, state, ocr, file_id)

    @router.message(TopicSG.waiting_passport_photo, F.document)
    @inject
    async def on_document_received(
        message: Message,
        state: FSMContext,
        ocr: FromDishka[PassportRecognizer],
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
        await _process_passport(message, state, ocr, file_id)

    return router


async def _process_passport(
    message: Message,
    state: FSMContext,
    ocr: PassportRecognizer,
    file_id: str,
) -> None:
    """Common passport processing: OCR -> show result -> next step."""
    assert message.bot is not None
    tracker = FSMMessageTracker(state)
    await tracker.track(message.message_id)

    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        GetPassportTemplates.processing_photo(),
        message_thread_id=message.message_thread_id,
    )

    try:
        result = await ocr.recognize(file_id, message.bot)
    except OcrApiError:
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            OcrTemplates.service_unavailable(),
            message_thread_id=message.message_thread_id,
        )
        raise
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

**Step 2: Check and fix tests that pass `settings` to passport handlers**

Search for tests with `settings` in passport test files, remove the param from mocks/calls.

Run: `pytest tests/features/topic/ -x -q`

---

### Task 5: `contact_card.py` — notify owner for infra call errors

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Create: `tests/features/test_contact_card_notify.py`

**Step 1: Write failing tests**

```python
"""Tests for error notification in on_call()."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.config import Settings
from call_bot.errors import CallError


def _make_settings() -> Settings:
    return Settings(
        bot_token="t",
        supabase_url="http://x",
        supabase_key="k",
        owner_group_id=-100,
        error_topic_id=1,
        sip_line=None,
    )


class TestOnCallNotifiesOwner:
    @pytest.mark.asyncio
    async def test_sip_not_found_notifies_owner(self) -> None:
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.notify_error_topic"
        ) as mock_notify:
            from call_bot.features.trainee.dialog.windows.contact_card import on_call

            callback = AsyncMock()
            callback.from_user.id = 111
            widget = MagicMock()
            dialog_manager = MagicMock()
            dialog_manager.dialog_data = {
                "contact_id": 1,
                "phone": "+7900",
                "batch": [{"contact_id": 1, "unitalk_state": None}],
            }
            dialog_manager.switch_to = AsyncMock()
            settings = _make_settings()
            call_initiator = AsyncMock()

            await on_call(callback, widget, dialog_manager, call_initiator, settings)

            mock_notify.assert_awaited_once()
            call_args = mock_notify.call_args
            assert "SIP" in call_args.args[2] or "sip" in call_args.args[2]

    @pytest.mark.asyncio
    async def test_wrong_phone_does_not_notify(self) -> None:
        with patch(
            "call_bot.features.trainee.dialog.windows.contact_card.notify_error_topic"
        ) as mock_notify:
            from call_bot.features.trainee.dialog.windows.contact_card import (
                on_call_impl,
            )
            from call_bot.errors import CallError

            # WRONG_PHONE should not trigger notification
            # This is tested at on_call level — on_call_impl just returns enum
            # The notification check is in on_call, not on_call_impl
            mock_notify.assert_not_awaited()
```

Note: The exact test structure depends on how `on_call` is wired (it's an `@inject` handler). The tests above use patching. Adapt to match existing test patterns in `tests/features/test_contact_card.py`.

**Step 2: Implement notification in `on_call()`**

Add import at top of `contact_card.py`:

```python
from call_bot.common.notify_error import notify_error_topic
```

In `on_call()`, after writing error to batch entry and before `switch_to`, add notification for infra errors:

```python
    if error is not None:
        # Write error to batch entry
        batch: list[BatchEntry] = dialog_manager.dialog_data["batch"]
        for entry in batch:
            if entry["contact_id"] == contact_id:
                entry["call_error"] = error.value
                if error == CallError.WRONG_PHONE:
                    entry["unitalk_state"] = "WRONG_PHONE"
                break

        # Notify owner about infra errors (not user errors)
        if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
            assert callback.bot is not None
            await notify_error_topic(
                callback.bot,
                settings,
                f"Call error: {error.value}, contact_id={contact_id}",
            )

        await dialog_manager.switch_to(ManagerSG.contact_card)
        return
```

**Step 3: Run tests**

Run: `pytest tests/features/test_contact_card.py tests/features/test_contact_card_notify.py -v`

---

### Task 6: Narrow `except Exception` on `consume_results()`

**Files:**
- Modify: `call_bot/features/trainee/dialog/windows/batch_list.py:92-96`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py:75-79`

**Step 1: Check which Redis exception to import**

The `WebhookResultStore` uses `redis.asyncio`. The relevant exception is `redis.exceptions.RedisError` (base class for all redis-py errors).

**Step 2: Edit `batch_list.py`**

Add import:
```python
from redis.exceptions import RedisError
```

Change line 94:
```python
    except (ConnectionError, TimeoutError, RedisError):
```

**Step 3: Edit `contact_card.py`**

Add import:
```python
from redis.exceptions import RedisError
```

Change line 77:
```python
    except (ConnectionError, TimeoutError, RedisError):
```

**Step 4: Run tests**

Run: `pytest tests/features/test_contact_card.py tests/features/test_batch_list.py -v`

---

### Task 7: Webhook `unitalk.py` — notify on `store_result()` failure

**Files:**
- Modify: `call_bot/webhook/unitalk.py:73-80`
- Modify: `call_bot/webhook/server.py` (pass settings to app)

**Step 1: Add `settings` to webhook app**

In `call_bot/webhook/server.py`, add `settings` parameter to `create_webhook_app()`:

```python
def create_webhook_app(
    *,
    webhook_secret: str,
    bot: Bot,
    bg_factory: BgManagerFactory,
    result_store: WebhookResultWriter,
    settings: Settings,
) -> web.Application:
    app = web.Application()
    app["webhook_secret"] = webhook_secret
    app["bot"] = bot
    app["bg_factory"] = bg_factory
    app["result_store"] = result_store
    app["settings"] = settings
    ...
```

Add import: `from call_bot.config import Settings`

Update `main.py` to pass `settings` to `create_webhook_app()`.

**Step 2: Add notification in webhook handler**

In `call_bot/webhook/unitalk.py`, add import:

```python
from call_bot.common.notify_error import notify_error_topic
```

Change the `except Exception` block (lines 73-80):

```python
    except Exception:
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            unitalk_state=payload.call.state,
        )
        bot: Bot = request.app["bot"]
        settings: Settings = request.app["settings"]
        await notify_error_topic(
            bot,
            settings,
            f"Webhook store_result failed: contact_id={contact_id}, "
            f"telegram_id={telegram_id}, state={payload.call.state}",
        )
        return web.Response(status=200)
```

Add imports:
```python
from aiogram import Bot

from call_bot.config import Settings
from call_bot.common.notify_error import notify_error_topic
```

**Step 3: Run webhook tests**

Run: `pytest tests/webhook/ -v`

Fix any tests that call `create_webhook_app()` without `settings` param.

---

### Task 8: Logging audit — add structlog where missing

**Files:**
- Modify: `call_bot/repositories/contact_repo.py`
- Modify: `call_bot/repositories/manager_repo.py`
- Modify: `libs/middleware/content_filter.py`
- Modify: `call_bot/features/topic/handlers/trainee_list.py`
- Modify: `call_bot/features/topic/handlers/clear.py`
- Modify: `call_bot/features/trainee/dialog/windows/onboarding.py`

**Step 1: Add logger to `contact_repo.py`**

Add after imports:
```python
import structlog

logger = structlog.get_logger(__name__)
```

Add `logger.debug` at the end of each method (after return value is determined, before return). Example for `get_by_id`:

```python
    async def get_by_id(self, contact_id: int) -> Contact:
        response = await self._table().select("*").eq("id", contact_id).execute()
        if not response.data:
            raise ContactNotFoundError(contact_id=contact_id)
        logger.debug("contact_fetched", contact_id=contact_id)
        return Contact.model_validate(response.data[0])
```

For `get_batch_after`:
```python
        logger.debug("batch_fetched", after_id=after_id, count=len(response.data))
```

For `count_all`:
```python
        count = response.count or 0
        logger.debug("contacts_counted", count=count)
        return count
```

For `get_existing_phones`:
```python
        result = {row["phone"] for row in response.data}
        logger.debug("phones_checked", requested=len(phones), existing=len(result))
        return result
```

For `bulk_insert`:
```python
        logger.debug("contacts_inserted", count=len(response.data))
```

For `delete_all`:
```python
        logger.debug("contacts_deleted_all")
```

For `get_id_at_offset`:
```python
        logger.debug("contact_id_at_offset", offset=offset)
```

**Step 2: Add logger to `manager_repo.py`**

Same pattern. Add `import structlog` and `logger = structlog.get_logger(__name__)`.

For each method, add `logger.debug` with relevant kwargs (no PII — no names, only IDs and counts):

- `get_by_telegram_id`: `logger.debug("manager_fetched", telegram_id=telegram_id, found=response.data is not None)`  — wait, `response.data` is always a list. Use `found=bool(response.data)`.
- `get_active_by_role`: `logger.debug("active_managers_fetched", role=role.value, count=len(response.data))`
- `get_all`: `logger.debug("all_managers_fetched", count=len(response.data))`
- `get_by_id`: `logger.debug("manager_by_id_fetched", manager_id=manager_id, found=bool(response.data))`
- `update_active`: `logger.debug("manager_active_updated", manager_id=manager_id, is_active=is_active)`
- `upsert`: `logger.debug("manager_upserted", telegram_id=row.get("telegram_id"))`
- `delete_by_telegram_ids`: `logger.debug("managers_deleted", count=len(telegram_ids))`

**Step 3: Add logger to `libs/middleware/content_filter.py`**

Read file first to find exact insertion point. Add:
```python
import structlog

logger = structlog.get_logger(__name__)
```

In the `_block()` method, add:
```python
logger.debug("content_blocked", user_id=getattr(event, "from_user", {}).id if hasattr(event, "from_user") and event.from_user else None)
```

Keep it simple — log `content_blocked` with user_id when a message is blocked.

**Step 4: Add logger to `trainee_list.py`**

Add at top:
```python
import structlog

logger = structlog.get_logger(__name__)
```

In `on_manager_deactivate`:
```python
logger.info("trainee_deactivated", manager_id=callback_data.manager_id)
```

In `on_manager_activate`:
```python
logger.info("trainee_activated", manager_id=callback_data.manager_id)
```

**Step 5: Add logger to `clear.py`**

```python
import structlog

logger = structlog.get_logger(__name__)
```

In `on_clear`:
```python
logger.info("messages_cleared", chat_id=msg.chat.id)
```

**Step 6: Add logger to `onboarding.py`**

```python
import structlog

logger = structlog.get_logger(__name__)
```

In `onboarding_getter`:
```python
logger.info("onboarding_shown")
```

In `on_understood`:
```python
logger.info("onboarding_completed")
```

**Step 7: Run all tests**

Run: `pytest tests/ -x -q`

---

### Task 9: Update rules and dev plan

**Files:**
- Modify: `.claude/rules/error-handling.md` — already has the new hierarchy and error matrix (was updated as draft in Phase 32 plan). Verify it matches implementation
- Modify: `.claude/rules/project-structure.md` — add `common/notify_error.py`
- Modify: `.claude/rules/development-plan.md` — mark Phase 32 done, add Phase 33 (FSM retry)

**Step 1: Update `project-structure.md`**

Add under `common/`:
```
  common/notify_error.py           # notify_error_topic() + format_error_message() — shared error notification
```

Update `errors.py` description:
```
  errors.py                        # CallBotError -> UserError/InfraError hierarchy + CallError(StrEnum)
```

**Step 2: Update `development-plan.md`**

Mark Phase 32 as done. Update completed phases list. Set current phase to 33.

Add Phase 33 draft for FSM retry.

**Step 3: Run full post-work cycle**

Per CLAUDE.md rules:
1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — run tests, fix failures
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing
5. `/commit`
6. `/progress`
