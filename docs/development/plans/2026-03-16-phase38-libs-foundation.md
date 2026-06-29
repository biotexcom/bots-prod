# Phase 38: Libs Foundation — Extract Base Errors, Utilities, Lifecycle, Logging

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract 5 pure-utility modules from `call_bot/` into `libs/`, fixing the `libs → call_bot` cyclic dependency and preparing the monorepo foundation.

**Architecture:** Move bottom-of-the-dependency-tree modules that have zero domain logic. `libs/errors.py` fixes the critical cycle (`libs/ocr/errors.py → call_bot.errors`). The other 4 modules are pure moves with import updates. `call_bot/errors.py` retains domain-specific errors and re-exports base classes for backward compatibility (no mass import rewrites needed).

**Tech Stack:** Python 3.13+, structlog, aiogram, pytest, pytest-asyncio

---

## File Structure

### New files
| File | Purpose |
|------|---------|
| `libs/errors.py` | `BaseAppError` → `UserError` / `InfraError` — shared base hierarchy |
| `libs/common/__init__.py` | Package init (empty) |
| `libs/common/schedule_delete.py` | Fire-and-forget message deletion (moved from `call_bot/common/`) |
| `libs/common/message_tracker.py` | FSMMessageTracker — bulk + named message tracking (moved from `call_bot/features/topic/services/`) |
| `libs/lifecycle.py` | `LifecycleHook` + `LifecycleManager` (moved from `call_bot/`) |
| `libs/logging_config.py` | `setup_logging(json_logs, noisy_loggers)` (moved from `call_bot/`, + param) |
| `tests/libs/__init__.py` | Test package init |
| `tests/libs/test_errors.py` | Tests for `BaseAppError` hierarchy in libs |
| `tests/libs/common/__init__.py` | Test package init |
| `tests/libs/common/test_schedule_delete.py` | Tests for moved schedule_delete |
| `tests/libs/common/test_message_tracker.py` | Tests for moved message_tracker |
| `tests/libs/test_lifecycle.py` | Tests for moved lifecycle |
| `tests/libs/test_logging_config.py` | Tests for moved logging_config (+ noisy_loggers param) |

### Modified files
| File | Change |
|------|--------|
| `call_bot/errors.py` | Remove `CallBotError`, `UserError`, `InfraError` classes → import from `libs.errors` + alias `CallBotError = BaseAppError` |
| `libs/ocr/errors.py` | `from call_bot.errors` → `from libs.errors` (fixes cyclic dep) |
| `libs/middleware/content_filter.py` | `from call_bot.common.schedule_delete` → `from libs.common.schedule_delete` |
| `call_bot/features/topic/middleware/topic_access.py` | `from call_bot.common.schedule_delete` → `from libs.common.schedule_delete` |
| `call_bot/features/topic/handlers/upload.py` | `from call_bot.features.topic.services.message_tracker` → `from libs.common.message_tracker` |
| `call_bot/features/topic/handlers/clear.py` | same import update |
| `call_bot/features/topic/handlers/monitor.py` | same import update |
| `call_bot/features/topic/handlers/trainee_list.py` | same import update |
| `call_bot/features/topic/handlers/add_trainee/get_id.py` | same import update |
| `call_bot/features/topic/handlers/add_trainee/get_passport.py` | same import update |
| `call_bot/features/topic/handlers/add_trainee/get_pseudonym.py` | same import update |
| `call_bot/features/topic/handlers/add_trainee/get_email.py` | same import update |
| `call_bot/features/topic/handlers/add_trainee/get_password.py` | same import update |
| `libs/lifecycle.py` | Remove `from call_bot.config import Settings` → use `Any` for settings param |
| `main.py` | `from call_bot.lifecycle` → `from libs.lifecycle`; `from call_bot.logging_config` → `from libs.logging_config` |
| `call_bot/prod/hooks.py` | `from call_bot.lifecycle` → `from libs.lifecycle` |
| `call_bot/dev/hooks.py` | `from call_bot.lifecycle` → `from libs.lifecycle` |

### Deleted files
| File | Reason |
|------|--------|
| `call_bot/common/schedule_delete.py` | Moved to `libs/common/schedule_delete.py` |
| `call_bot/features/topic/services/message_tracker.py` | Moved to `libs/common/message_tracker.py` |
| `call_bot/features/topic/services/__init__.py` | Directory becomes empty |
| `call_bot/lifecycle.py` | Moved to `libs/lifecycle.py` |
| `call_bot/logging_config.py` | Moved to `libs/logging_config.py` |
| `tests/common/test_schedule_delete.py` | Replaced by `tests/libs/common/test_schedule_delete.py` |
| `tests/features/topic/test_message_tracker.py` | Replaced by `tests/libs/common/test_message_tracker.py` |
| `tests/features/topic/services/test_message_tracker.py` | Replaced by `tests/libs/common/test_message_tracker.py` |
| `tests/test_lifecycle.py` | Replaced by `tests/libs/test_lifecycle.py` |
| `tests/test_logging_config.py` | Replaced by `tests/libs/test_logging_config.py` |
| `tests/test_errors.py` | Replaced by `tests/libs/test_errors.py` (updated hierarchy tests) |

### Rules to update after implementation
| File | Change |
|------|--------|
| `.claude/rules/error-handling.md` | Update hierarchy diagram: `BaseAppError` at root, `CallBotError = BaseAppError` alias |
| `.claude/rules/project-structure.md` | Add `libs/errors.py`, `libs/common/`, `libs/lifecycle.py`, `libs/logging_config.py`; remove old paths |

---

## Chunk 1: libs/errors.py — Base Error Hierarchy

### Task A: Create `libs/errors.py` with base hierarchy

**Files:**
- Create: `libs/errors.py`
- Create: `tests/libs/__init__.py`
- Create: `tests/libs/test_errors.py`

- [ ] **Step 1: Write tests for `BaseAppError` hierarchy**

```python
# tests/libs/test_errors.py
"""Tests for libs base error hierarchy."""

from libs.errors import BaseAppError, InfraError, UserError


class TestBaseAppError:
    def test_is_exception(self) -> None:
        assert issubclass(BaseAppError, Exception)

    def test_message_attribute(self) -> None:
        err = BaseAppError("something broke")
        assert err.message == "something broke"
        assert str(err) == "something broke"

    def test_default_message_empty(self) -> None:
        err = BaseAppError()
        assert err.message == ""


class TestUserError:
    def test_is_base_app_error(self) -> None:
        assert issubclass(UserError, BaseAppError)

    def test_catchable_as_base(self) -> None:
        with __import__("pytest").raises(BaseAppError):
            raise UserError("bad input")


class TestInfraError:
    def test_is_base_app_error(self) -> None:
        assert issubclass(InfraError, BaseAppError)

    def test_catchable_as_base(self) -> None:
        with __import__("pytest").raises(BaseAppError):
            raise InfraError("service down")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/libs/test_errors.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.errors'`

- [ ] **Step 3: Create `libs/errors.py`**

```python
# libs/errors.py
"""Base error hierarchy for all bots in the monorepo."""


class BaseAppError(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str = "") -> None:
        self.message = message
        super().__init__(message)


class UserError(BaseAppError):
    """User mistake — handler should reply and return."""


class InfraError(BaseAppError):
    """External service failure — handler should reply, then raise or notify."""
```

Create empty `tests/libs/__init__.py`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/libs/test_errors.py -v`
Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add libs/errors.py tests/libs/__init__.py tests/libs/test_errors.py
git commit -m "feat: add libs/errors.py with BaseAppError hierarchy"
```

---

### Task B: Rewire `call_bot/errors.py` to inherit from `libs.errors`

**Files:**
- Modify: `call_bot/errors.py`
- Modify: `libs/ocr/errors.py`
- Move: `tests/test_errors.py` → `tests/libs/test_errors.py` (merge)

- [ ] **Step 1: Update `call_bot/errors.py` — import base from libs, alias `CallBotError`**

Replace the top of `call_bot/errors.py`. Remove `CallBotError`, `UserError`, `InfraError` class definitions. Import from libs and create alias:

```python
# call_bot/errors.py
"""Exception hierarchy for call-bot project."""

from enum import StrEnum
from typing import Any

from libs.errors import BaseAppError, InfraError, UserError

# Backward-compat alias — existing code uses CallBotError as base
CallBotError = BaseAppError

# Re-export for existing imports
__all__ = [
    "BaseAppError",
    "CallBotError",
    "UserError",
    "InfraError",
    "CallError",
    "ContactNotFoundError",
    "BatchExhaustedError",
    "ImportValidationError",
    "UnitalkError",
    "SipNotFoundError",
    "SipNotReadyError",
    "WrongPhoneError",
]
# ... domain-specific errors remain unchanged below ...
```

Keep `CallError(StrEnum)` and all domain-specific error classes (`ContactNotFoundError`, `BatchExhaustedError`, `ImportValidationError`, `UnitalkError`, `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`) exactly as they are — they already inherit from `UserError`/`InfraError`/`CallBotError` which now resolve to `libs.errors` classes.

- [ ] **Step 2: Fix `libs/ocr/errors.py` — switch import from `call_bot.errors` to `libs.errors`**

```python
# libs/ocr/errors.py
"""OCR error hierarchy."""

from libs.errors import InfraError, UserError


class OcrApiError(InfraError):
    """Textract/Gemini API failure (network, auth, timeout)."""


class OcrExtractionError(UserError):
    """Cannot extract name from OCR text (bad photo quality)."""
```

- [ ] **Step 3: Merge error tests into `tests/libs/test_errors.py`**

Move content from `tests/test_errors.py` into `tests/libs/test_errors.py`. Update imports: `CallBotError` still comes from `call_bot.errors` (backward compat). `BaseAppError` from `libs.errors`. Add test that `CallBotError is BaseAppError`.

The full merged test file:

```python
# tests/libs/test_errors.py
"""Tests for error hierarchy — libs base + call_bot domain."""

import pytest

from libs.errors import BaseAppError, InfraError, UserError
from libs.ocr.errors import OcrApiError, OcrExtractionError

from call_bot.errors import (
    BatchExhaustedError,
    CallBotError,
    ContactNotFoundError,
    ImportValidationError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)


class TestBaseAppError:
    def test_is_exception(self) -> None:
        assert issubclass(BaseAppError, Exception)

    def test_message_attribute(self) -> None:
        err = BaseAppError("something broke")
        assert err.message == "something broke"
        assert str(err) == "something broke"

    def test_default_message_empty(self) -> None:
        err = BaseAppError()
        assert err.message == ""


class TestCallBotErrorAlias:
    def test_is_base_app_error(self) -> None:
        assert CallBotError is BaseAppError

    def test_domain_errors_catchable_as_call_bot_error(self) -> None:
        with pytest.raises(CallBotError):
            raise ContactNotFoundError(contact_id=1)


class TestUserErrorHierarchy:
    def test_user_error_is_base_app_error(self) -> None:
        assert issubclass(UserError, BaseAppError)

    def test_wrong_phone_is_user_error(self) -> None:
        assert issubclass(WrongPhoneError, UserError)

    def test_batch_exhausted_is_user_error(self) -> None:
        assert issubclass(BatchExhaustedError, UserError)

    def test_import_validation_is_user_error(self) -> None:
        assert issubclass(ImportValidationError, UserError)

    def test_ocr_extraction_is_user_error(self) -> None:
        assert issubclass(OcrExtractionError, UserError)


class TestInfraErrorHierarchy:
    def test_infra_error_is_base_app_error(self) -> None:
        assert issubclass(InfraError, BaseAppError)

    def test_unitalk_error_is_infra_error(self) -> None:
        assert issubclass(UnitalkError, InfraError)

    def test_sip_not_found_is_infra_error(self) -> None:
        assert issubclass(SipNotFoundError, InfraError)

    def test_sip_not_ready_is_infra_error(self) -> None:
        assert issubclass(SipNotReadyError, InfraError)

    def test_ocr_api_is_infra_error(self) -> None:
        assert issubclass(OcrApiError, InfraError)


class TestContactNotFoundError:
    def test_stores_contact_id(self) -> None:
        err = ContactNotFoundError(contact_id=42)
        assert err.contact_id == 42
        assert "42" in str(err)

    def test_is_catchable_as_base(self) -> None:
        with pytest.raises(BaseAppError):
            raise ContactNotFoundError(contact_id=1)


class TestBatchExhaustedError:
    def test_message(self) -> None:
        err = BatchExhaustedError()
        assert str(err) != ""

    def test_is_catchable_as_base(self) -> None:
        with pytest.raises(BaseAppError):
            raise BatchExhaustedError()


class TestImportValidationError:
    def test_stores_details(self) -> None:
        err = ImportValidationError(
            message="bad csv", row=5, details={"field": "phone"}
        )
        assert err.row == 5
        assert err.details == {"field": "phone"}
        assert "bad csv" in str(err)

    def test_defaults(self) -> None:
        err = ImportValidationError(message="fail")
        assert err.row is None
        assert err.details == {}


class TestUnitalkErrorHierarchy:
    def test_unitalk_error_is_base_app_error(self) -> None:
        err = UnitalkError("test")
        assert isinstance(err, BaseAppError)

    def test_sip_not_found_error(self) -> None:
        err = SipNotFoundError(sip="10001")
        assert isinstance(err, UnitalkError)
        assert err.sip == "10001"
        assert "10001" in err.message

    def test_sip_not_ready_error(self) -> None:
        err = SipNotReadyError(sip="10001")
        assert isinstance(err, UnitalkError)
        assert err.sip == "10001"
        assert "10001" in err.message

    def test_wrong_phone_error(self) -> None:
        err = WrongPhoneError(phone="+998901234567")
        assert isinstance(err, UserError)
        assert err.phone == "+998901234567"
        assert "+998901234567" in err.message
```

- [ ] **Step 4: Delete old `tests/test_errors.py`**

```bash
rm tests/test_errors.py
```

**Note:** `tests/test_errors_hypothesis.py` stays unchanged — it imports domain errors from `call_bot.errors` which still re-exports everything via the backward-compat alias. No import updates needed.

- [ ] **Step 5: Run full test suite to verify nothing broke**

Run: `python -m pytest -x -q`
Expected: all tests pass. The key verification:
- `issubclass(CallBotError, BaseAppError)` → True (they're the same class)
- `isinstance(UnitalkError("x"), BaseAppError)` → True
- `isinstance(OcrApiError("x"), InfraError)` → True (no longer imports from call_bot)

- [ ] **Step 6: Commit**

```bash
git add libs/errors.py libs/ocr/errors.py call_bot/errors.py tests/libs/test_errors.py
git rm tests/test_errors.py
git commit -m "refactor: extract BaseAppError hierarchy to libs/errors.py, fix libs→call_bot cycle"
```

---

## Chunk 2: libs/common/ — schedule_delete + message_tracker

### Task C: Move `schedule_delete` to `libs/common/`

**Files:**
- Create: `libs/common/__init__.py`
- Create: `libs/common/schedule_delete.py` (move from `call_bot/common/schedule_delete.py`)
- Create: `tests/libs/common/__init__.py`
- Create: `tests/libs/common/test_schedule_delete.py` (move from `tests/common/test_schedule_delete.py`)
- Modify: `libs/middleware/content_filter.py` (update import)
- Modify: `call_bot/features/topic/middleware/topic_access.py` (update import)
- Delete: `call_bot/common/schedule_delete.py`
- Delete: `tests/common/test_schedule_delete.py`

- [ ] **Step 1: Create `libs/common/__init__.py` (empty) and move `schedule_delete.py`**

Copy `call_bot/common/schedule_delete.py` → `libs/common/schedule_delete.py` **verbatim** (no code changes — the module has zero imports from `call_bot`).

Create empty `libs/common/__init__.py`.

- [ ] **Step 2: Move test file**

Copy `tests/common/test_schedule_delete.py` → `tests/libs/common/test_schedule_delete.py`.
Create empty `tests/libs/common/__init__.py`.
Update the import:

```python
# was: from call_bot.common.schedule_delete import schedule_delete
from libs.common.schedule_delete import schedule_delete
```

- [ ] **Step 3: Update 2 source imports**

In `libs/middleware/content_filter.py:17`:
```python
# was: from call_bot.common.schedule_delete import schedule_delete
from libs.common.schedule_delete import schedule_delete
```

In `call_bot/features/topic/middleware/topic_access.py:13`:
```python
# was: from call_bot.common.schedule_delete import schedule_delete
from libs.common.schedule_delete import schedule_delete
```

- [ ] **Step 4: Delete old files**

```bash
rm call_bot/common/schedule_delete.py
rm tests/common/test_schedule_delete.py
```

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/libs/common/test_schedule_delete.py -v`
Expected: 3 PASSED

Run: `python -m pytest -x -q`
Expected: full suite passes

- [ ] **Step 6: Commit**

```bash
git add libs/common/__init__.py libs/common/schedule_delete.py
git add tests/libs/common/__init__.py tests/libs/common/test_schedule_delete.py
git add libs/middleware/content_filter.py call_bot/features/topic/middleware/topic_access.py
git rm call_bot/common/schedule_delete.py tests/common/test_schedule_delete.py
git commit -m "refactor: move schedule_delete to libs/common/"
```

---

### Task D: Move `message_tracker` to `libs/common/`

**Files:**
- Create: `libs/common/message_tracker.py` (move from `call_bot/features/topic/services/message_tracker.py`)
- Create: `tests/libs/common/test_message_tracker.py` (merge 2 test files)
- Modify: 9 handler files (update import)
- Delete: `call_bot/features/topic/services/message_tracker.py`
- Delete: `call_bot/features/topic/services/__init__.py` (dir becomes empty)
- Delete: `tests/features/topic/test_message_tracker.py`
- Delete: `tests/features/topic/services/test_message_tracker.py`

- [ ] **Step 1: Move `message_tracker.py` to `libs/common/`**

Copy `call_bot/features/topic/services/message_tracker.py` → `libs/common/message_tracker.py` **verbatim** (no code changes — module has zero imports from `call_bot`).

- [ ] **Step 2: Merge and move 2 test files into `tests/libs/common/test_message_tracker.py`**

Merge content from both:
- `tests/features/topic/test_message_tracker.py` (bulk: track, send_and_track, clear_all — 7 tests)
- `tests/features/topic/services/test_message_tracker.py` (named: track_named, get_named, delete_named — 6 tests)

Into one file. Update the import:

```python
# was: from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from libs.common.message_tracker import FSMMessageTracker
```

Keep both fixture definitions — use the more specific one (`FSMContext` spec vs plain `AsyncMock`). Merge into a single clean test file with all 13 tests.

- [ ] **Step 3: Update 9 handler imports**

All 9 files use the same import line. In each file, change:

```python
# was: from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from libs.common.message_tracker import FSMMessageTracker
```

Files to update:
1. `call_bot/features/topic/handlers/upload.py`
2. `call_bot/features/topic/handlers/clear.py`
3. `call_bot/features/topic/handlers/monitor.py`
4. `call_bot/features/topic/handlers/trainee_list.py`
5. `call_bot/features/topic/handlers/add_trainee/get_id.py`
6. `call_bot/features/topic/handlers/add_trainee/get_passport.py`
7. `call_bot/features/topic/handlers/add_trainee/get_pseudonym.py`
8. `call_bot/features/topic/handlers/add_trainee/get_email.py`
9. `call_bot/features/topic/handlers/add_trainee/get_password.py`

- [ ] **Step 4: Delete old files and empty directory**

```bash
rm call_bot/features/topic/services/message_tracker.py
rm call_bot/features/topic/services/__init__.py
rmdir call_bot/features/topic/services
rm tests/features/topic/test_message_tracker.py
rm tests/features/topic/services/test_message_tracker.py
rm tests/features/topic/services/__init__.py 2>/dev/null || true
rmdir tests/features/topic/services 2>/dev/null || true
```

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/libs/common/test_message_tracker.py -v`
Expected: 13 PASSED

Run: `python -m pytest -x -q`
Expected: full suite passes

- [ ] **Step 6: Commit**

```bash
git add libs/common/message_tracker.py tests/libs/common/test_message_tracker.py
git add call_bot/features/topic/handlers/upload.py call_bot/features/topic/handlers/clear.py
git add call_bot/features/topic/handlers/monitor.py call_bot/features/topic/handlers/trainee_list.py
git add call_bot/features/topic/handlers/add_trainee/get_id.py
git add call_bot/features/topic/handlers/add_trainee/get_passport.py
git add call_bot/features/topic/handlers/add_trainee/get_pseudonym.py
git add call_bot/features/topic/handlers/add_trainee/get_email.py
git add call_bot/features/topic/handlers/add_trainee/get_password.py
git rm call_bot/features/topic/services/message_tracker.py
git rm call_bot/features/topic/services/__init__.py
git rm tests/features/topic/test_message_tracker.py
git rm tests/features/topic/services/test_message_tracker.py
git rm tests/features/topic/services/__init__.py 2>/dev/null || true
git commit -m "refactor: move FSMMessageTracker to libs/common/"
```

---

## Chunk 3: libs/lifecycle.py + libs/logging_config.py

### Task E: Move `lifecycle.py` to `libs/`

**Files:**
- Create: `libs/lifecycle.py` (move from `call_bot/lifecycle.py`, decouple from Settings)
- Create: `tests/libs/test_lifecycle.py` (move from `tests/test_lifecycle.py`)
- Modify: `main.py` (update import)
- Modify: `call_bot/prod/hooks.py` (update import)
- Modify: `call_bot/dev/hooks.py` (update import)
- Delete: `call_bot/lifecycle.py`
- Delete: `tests/test_lifecycle.py`

- [ ] **Step 1: Create `libs/lifecycle.py` — decouple from `call_bot.config.Settings`**

The current `lifecycle.py` has `if TYPE_CHECKING: from call_bot.config import Settings` — this is a `libs → call_bot` violation. Replace `Settings` with `Any` since the base class just passes settings through to hooks:

```python
# libs/lifecycle.py
"""Lifecycle hook infrastructure — startup/shutdown in deterministic order."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import structlog

if TYPE_CHECKING:
    from aiogram import Bot

logger = structlog.get_logger(__name__)


class LifecycleHook:
    """Base class for startup/shutdown hooks. Override what you need."""

    async def on_startup(self, bot: Bot, settings: Any) -> None:
        """Called during bot startup. No-op by default."""

    async def on_shutdown(self, bot: Bot, settings: Any) -> None:
        """Called during bot shutdown. No-op by default."""


class LifecycleManager:
    """Runs hooks in registration order (startup) / reversed order (shutdown)."""

    __slots__ = ("_hooks",)

    def __init__(self) -> None:
        self._hooks: list[LifecycleHook] = []

    def register(self, hook: LifecycleHook) -> None:
        self._hooks.append(hook)

    async def startup(self, bot: Bot, settings: Any) -> None:
        for hook in self._hooks:
            logger.info("lifecycle_startup", hook=type(hook).__name__)
            await hook.on_startup(bot, settings)

    async def shutdown(self, bot: Bot, settings: Any) -> None:
        for hook in reversed(self._hooks):
            try:
                logger.info("lifecycle_shutdown", hook=type(hook).__name__)
                await hook.on_shutdown(bot, settings)
            except Exception:
                logger.exception("lifecycle_shutdown_error", hook=type(hook).__name__)
```

Note: `Bot` stays under `TYPE_CHECKING` (matches original pattern). Only `Settings` is replaced with `Any` — Phase 40 will restore the type when `Settings` moves to `libs/config.py`.

- [ ] **Step 2: Move test file**

Copy `tests/test_lifecycle.py` → `tests/libs/test_lifecycle.py`.
Update import:

```python
# was: from call_bot.lifecycle import LifecycleHook, LifecycleManager
from libs.lifecycle import LifecycleHook, LifecycleManager
```

Tests use `MagicMock()` for both `bot` and `settings` — no changes needed to test bodies.

- [ ] **Step 3: Update 3 source imports**

In `main.py:17`:
```python
# was: from call_bot.lifecycle import LifecycleManager
from libs.lifecycle import LifecycleManager
```

In `call_bot/prod/hooks.py:11`:
```python
# was: from call_bot.lifecycle import LifecycleHook
from libs.lifecycle import LifecycleHook
```

In `call_bot/dev/hooks.py:9`:
```python
# was: from call_bot.lifecycle import LifecycleHook
from libs.lifecycle import LifecycleHook
```

- [ ] **Step 4: Delete old files**

```bash
rm call_bot/lifecycle.py
rm tests/test_lifecycle.py
```

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/libs/test_lifecycle.py -v`
Expected: 7 PASSED (2 hook no-op + 3 manager order + 1 empty + 1 error resilience)

Run: `python -m pytest -x -q`
Expected: full suite passes

- [ ] **Step 6: Commit**

```bash
git add libs/lifecycle.py tests/libs/test_lifecycle.py
git add main.py call_bot/prod/hooks.py call_bot/dev/hooks.py
git rm call_bot/lifecycle.py tests/test_lifecycle.py
git commit -m "refactor: move lifecycle hooks to libs/"
```

---

### Task F: Move `logging_config.py` to `libs/` + add `noisy_loggers` param

**Files:**
- Create: `libs/logging_config.py` (move from `call_bot/logging_config.py`, add param)
- Create: `tests/libs/test_logging_config.py` (move from `tests/test_logging_config.py`, add test)
- Modify: `main.py` (update import)
- Delete: `call_bot/logging_config.py`
- Delete: `tests/test_logging_config.py`

- [ ] **Step 1: Write test for new `noisy_loggers` parameter**

Add one new test to the existing test suite (will go in `tests/libs/test_logging_config.py`):

```python
def test_custom_noisy_loggers_suppressed(self) -> None:
    setup_logging(json_logs=False, noisy_loggers=("my.noisy.lib",))
    assert logging.getLogger("my.noisy.lib").level == logging.WARNING
    # Default noisy loggers should NOT be suppressed when custom list provided
    # (they're replaced, not merged)
```

- [ ] **Step 2: Create `libs/logging_config.py` — add `noisy_loggers` param**

```python
# libs/logging_config.py
"""structlog configuration — shared across all bots."""

import logging
import sys

import structlog

_DEFAULT_NOISY: tuple[str, ...] = ("httpx", "aiogram.event", "hpack")


def setup_logging(
    *,
    json_logs: bool,
    noisy_loggers: tuple[str, ...] = _DEFAULT_NOISY,
) -> None:
    """Configure structlog and suppress noisy stdlib loggers.

    Args:
        json_logs: True for JSON output (production), False for console (dev).
        noisy_loggers: Logger names to set to WARNING level.
    """
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
    ]

    if json_logs:
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )

    for name in noisy_loggers:
        logging.getLogger(name).setLevel(logging.WARNING)
```

- [ ] **Step 3: Move test file + add new test**

Copy `tests/test_logging_config.py` → `tests/libs/test_logging_config.py`.
Update import:

```python
# was: from call_bot.logging_config import setup_logging
from libs.logging_config import setup_logging
```

Add the new test for custom `noisy_loggers` parameter at the end of `TestSetupLogging`:

```python
def test_custom_noisy_loggers_suppressed(self) -> None:
    setup_logging(json_logs=False, noisy_loggers=("my.noisy.lib",))
    assert logging.getLogger("my.noisy.lib").level == logging.WARNING
```

- [ ] **Step 4: Update `main.py` import**

In `main.py:18`:
```python
# was: from call_bot.logging_config import setup_logging
from libs.logging_config import setup_logging
```

- [ ] **Step 5: Delete old files**

```bash
rm call_bot/logging_config.py
rm tests/test_logging_config.py
```

- [ ] **Step 6: Run tests**

Run: `python -m pytest tests/libs/test_logging_config.py -v`
Expected: 14 PASSED (13 existing + 1 new)

Run: `python -m pytest -x -q`
Expected: full suite passes

- [ ] **Step 7: Commit**

```bash
git add libs/logging_config.py tests/libs/test_logging_config.py main.py
git rm call_bot/logging_config.py tests/test_logging_config.py
git commit -m "refactor: move logging_config to libs/, add noisy_loggers param"
```

---

## Chunk 4: Post-work — Lint, Full Tests, Rules Update

### Task G: Lint + full test suite

- [ ] **Step 1: Run `/lint`**

Run: `ruff check . --fix && ruff format . && python -m mypy call_bot/ libs/ tests/`
Fix any issues.

- [ ] **Step 2: Run `/test`**

Run: `python -m pytest -x -q`
Expected: all tests pass (count should remain ~944, minus any removed duplicates)

- [ ] **Step 3: Run `/test-quality`**

Manual mutation analysis on the one new piece of logic — `noisy_loggers` parameter:
1. Mutant: remove `noisy_loggers` default → test catches (existing tests call without param)
2. Mutant: skip `setLevel` loop → test catches (`test_noisy_loggers_suppressed`)
3. Mutant: change `WARNING` to `ERROR` → test catches (asserts `== WARNING`)

- [ ] **Step 4: Run `/audit`**

Run: `ruff check . && python -m mypy call_bot/ libs/ && radon cc call_bot/ libs/ -a -nc`

---

### Task H: Update rules

- [ ] **Step 1: Update `.claude/rules/error-handling.md`**

Update the hierarchy diagram:
```
BaseAppError (libs/errors.py)
├── UserError (libs/errors.py) — user mistake → reply → return
│   ├── OcrExtractionError (libs/ocr/errors.py)
│   ├── WrongPhoneError (call_bot/errors.py)
│   ├── BatchExhaustedError (call_bot/errors.py)
│   └── ImportValidationError (call_bot/errors.py)
├── InfraError (libs/errors.py) — infra down → reply → raise/notify
│   ├── OcrApiError (libs/ocr/errors.py)
│   └── UnitalkError (call_bot/errors.py) → SipNotFoundError, SipNotReadyError
└── ContactNotFoundError (call_bot/errors.py)
```
Add note: `CallBotError = BaseAppError` (alias in `call_bot/errors.py` for backward compat).

- [ ] **Step 2: Update `.claude/rules/project-structure.md`**

Add to `libs/` section:
```
libs/
  errors.py                       # BaseAppError → UserError / InfraError — shared base hierarchy
  lifecycle.py                    # LifecycleHook + LifecycleManager — startup/shutdown hooks
  logging_config.py               # setup_logging(json_logs, noisy_loggers) — structlog config
  common/
    __init__.py
    schedule_delete.py            # fire-and-forget message deletion
    message_tracker.py            # FSMMessageTracker — bulk + named message ID tracking
```

Remove from `call_bot/` section: `lifecycle.py`, `logging_config.py`, `common/schedule_delete.py`.
Update `features/topic/` section: remove `services/message_tracker.py`.

- [ ] **Step 3: Update `.claude/rules/development-plan.md`**

Mark Phase 38 as current, update status.

- [ ] **Step 4: Commit rules update**

```bash
git add .claude/rules/error-handling.md .claude/rules/project-structure.md .claude/rules/development-plan.md
git commit -m "docs: update rules for Phase 38 libs extraction"
```

---

### Task I: Final commit + progress

- [ ] **Step 1: Run `/progress` — update PROGRESS.md**

Document Phase 38: created files, changed files, how it works, test results.

- [ ] **Step 2: Final commit**

```bash
git add PROGRESS.md
git commit -m "docs: update PROGRESS.md for Phase 38"
```

---

## Dependency Graph

```
Task A (libs/errors.py)
  └── Task B (rewire call_bot/errors.py + libs/ocr/errors.py)

Task C (libs/common/schedule_delete.py)  ← needs libs/common/__init__.py
  └── Task D (libs/common/message_tracker.py)  ← reuses libs/common/

Task E (libs/lifecycle.py)     ← independent
Task F (libs/logging_config.py)  ← independent

Tasks G, H, I ← after all of A–F
```

**Parallelizable:** A+C+E+F are independent (after A creates `tests/libs/__init__.py`).
**Sequential:** A→B (errors needs base first), C→D (both need `libs/common/`), G→H→I (post-work).

---

## Risk Notes

1. **Backward compat via `CallBotError = BaseAppError`** — all 24 files importing from `call_bot.errors` continue to work unchanged. Only 2 files need import updates (libs-internal).
2. **`lifecycle.py` Settings → Any** — temporary loss of type safety. Phase 40 moves `Settings` to `libs/config.py`, at which point we restore the type annotation.
3. **No runtime behavior changes** — all modules are moved/aliased, not rewritten. Test count stays the same (minus removed duplicates, plus 1 new `noisy_loggers` test).
4. **`call_bot/common/__init__.py` stays** — other files still live there (`notify_error.py`, `bg.py`, `constants.py`, `active_pollers.py`). Don't delete the package.
