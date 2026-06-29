# Phase 66: Architecture Refactoring — TDD Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extract business logic from fat handlers into services, split render.py, apply performance and error handling fixes — without changing any business behavior.

**Architecture:** Extract CallService (call + refresh) and SheetsReportService (sheets sync) from handlers. Split render.py into render_card.py + render_batch.py. Handler deps drop from 8→3, 5→3, 7→4. Performance: TaskGroup for parallel I/O, TTLCache for middleware, uvloop + eager_task_factory. Error handling: narrow except types, fix log+raise, webhook 500 on failure.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka DI, Redis, Supabase, gspread, uvloop, structlog, stamina

---

## File Structure

### New Files (9)

| File | Responsibility |
|------|---------------|
| `call_bot/models/refresh_result.py` | RefreshResult frozen dataclass — refresh() return type |
| `call_bot/services/call_service.py` | CallService: call() + refresh() — extracted from card.py handlers |
| `call_bot/services/sheets_report_service.py` | SheetsReportService: report() — extracted from disposition.py |
| `call_bot/providers/call_service.py` | DI: CallService → ContactCaller + CallHistoryRefresher |
| `call_bot/providers/sheets_report.py` | DI: SheetsReportService → DispositionReporter |
| `call_bot/features/trainee/render_card.py` | Card rendering (renamed from render.py, batch removed) |
| `call_bot/features/trainee/render_batch.py` | Batch rendering (extracted from render.py) |
| `tests/call_bot/services/test_call_service.py` | CallService unit tests |
| `tests/call_bot/services/test_sheets_report_service.py` | SheetsReportService unit tests |

### Modified Files (20)

| File | What Changes |
|------|-------------|
| `call_bot/errors.py` | Remove `CallError(StrEnum)`, add `NoEmailError(UserError)` |
| `call_bot/models/enums.py` | Add `CallError(StrEnum)` (moved from errors.py) |
| `call_bot/models/call_state.py` | Import CallError from `models.enums` |
| `call_bot/models/contact_trash.py` | `cesarean_count: str \| None` → `CesareanCount \| None` |
| `call_bot/repositories/redis_call_state.py` | Import CallError from `models.enums` |
| `call_bot/services/batch_service.py` | Import CallError from `models.enums` |
| `call_bot/services/protocols.py` | Add 3 protocols: ContactCaller, CallHistoryRefresher, DispositionReporter |
| `call_bot/services/trainee_card_service.py` | 3 sequential awaits → TaskGroup |
| `call_bot/features/trainee/handlers/card.py` | on_call: 8→3 deps, on_refresh: 5→3 deps. Remove `on_call_impl()` |
| `call_bot/features/trainee/handlers/disposition.py` | 7→4 deps. Remove sheets sync logic |
| `call_bot/features/trainee/handlers/batch.py` | Import from render_batch, session→trainee_session |
| `call_bot/features/trainee/handlers/start.py` | session→trainee_session |
| `call_bot/features/trainee/handlers/onboarding.py` | session→trainee_session |
| `call_bot/api/routes/unitalk.py` | Import from render_card, webhook Redis fail → 500 |
| `libs/google_sheets/client.py` | LRU cache for open_by_key() |
| `libs/middleware/feature/manager_access.py` | Add `_allowed` TTLCache |
| `libs/middleware/feature/topic_access.py` | Add `_allowed` TTLCache |
| `libs/middleware/dispatcher/lang.py` | logger.info → logger.debug |
| `libs/ocr/textract_service.py` | Remove logger.error before raise |
| `libs/ocr/gemini_service.py` | Narrow `except Exception` to specific types, remove logger.error |
| `libs/common/schedule_delete.py` | Add `name=` to create_task |
| `libs/common/telegram_error_handler.py` | Add `name=` to create_task |
| `call_bot/features/topic/handlers/trainee_list.py` | gather → TaskGroup |
| `main.py` | uvloop.run() + eager_task_factory |

### Deleted Files (1)

| File | Why |
|------|-----|
| `call_bot/features/trainee/render.py` | Split into render_card.py + render_batch.py |

### Test Files Updated

| File | What Changes |
|------|-------------|
| `tests/call_bot/features/trainee/test_render.py` | Split → test_render_card.py + test_render_batch.py, update imports |
| `tests/call_bot/features/trainee/test_render_disposition.py` | Update imports (render→render_card) |

---

### Task 1: Foundation — Models, Errors, Protocols

**Files:**
- Modify: `call_bot/models/enums.py`
- Modify: `call_bot/errors.py`
- Modify: `call_bot/models/call_state.py`
- Modify: `call_bot/repositories/redis_call_state.py`
- Modify: `call_bot/services/batch_service.py`
- Modify: `call_bot/models/contact_trash.py`
- Create: `call_bot/models/refresh_result.py`
- Modify: `call_bot/services/protocols.py`

- [ ] **Step 1: Move CallError to models/enums.py**

Add `CallError` to `call_bot/models/enums.py` (after `SipCause` class):

```python
class CallError(StrEnum):
    """SIP call error types for card display."""

    SIP_NOT_FOUND = "sip_not_found"
    SIP_BUSY = "sip_busy"
    WRONG_PHONE = "wrong_phone"
    API_DOWN = "api_down"
```

Add `"CallError"` to `__all__` list.

- [ ] **Step 2: Remove CallError from errors.py, add NoEmailError**

In `call_bot/errors.py`:
- Delete the entire `class CallError(StrEnum)` block (lines 28-35)
- Remove `"CallError"` from `__all__`
- Add `"NoEmailError"` to `__all__`
- Add at the bottom:

```python
class NoEmailError(UserError):
    """Manager has no email — cannot sync to Sheets."""

    def __init__(self, *, manager_id: int) -> None:
        self.manager_id = manager_id
        super().__init__(f"Manager {manager_id} has no email")
```

- [ ] **Step 3: Update CallError imports in 3 files**

`call_bot/models/call_state.py` — change line 6:
```python
# Before:
from call_bot.errors import CallError
# After:
from call_bot.models.enums import CallError
```

`call_bot/repositories/redis_call_state.py` — change line 10:
```python
# Before:
from call_bot.errors import CallError
# After:
from call_bot.models.enums import CallError
```

`call_bot/services/batch_service.py` — change line 8:
```python
# Before:
from call_bot.errors import BatchExhaustedError, CallError
# After:
from call_bot.errors import BatchExhaustedError
from call_bot.models.enums import CallError
```

- [ ] **Step 4: Fix ContactTrash.cesarean_count type**

In `call_bot/models/contact_trash.py`:
- Add import: `from call_bot.models.enums import CesareanCount` (next to existing `TrashReason` import)
- Change line 22: `cesarean_count: str | None = None` → `cesarean_count: CesareanCount | None = None`

- [ ] **Step 5: Create RefreshResult model**

Create `call_bot/models/refresh_result.py`:

```python
"""RefreshResult — return type for CallService.refresh()."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RefreshResult:
    """Result of checking call status via History API.

    Exactly one flag is True (or all False for "not in CALLING state").
    """

    too_early: bool = False
    still_calling: bool = False
    api_error: bool = False
    state_changed: bool = False
```

- [ ] **Step 6: Add 3 new protocols to services/protocols.py**

In `call_bot/services/protocols.py`, add to TYPE_CHECKING imports (file has `from __future__ import annotations` so all annotations are strings — safe for `@runtime_checkable` which checks method names, not signatures):

```python
    from call_bot.models.call_state import ContactState
    from call_bot.models.contact import Contact
    from call_bot.models.refresh_result import RefreshResult
```

Add 3 protocols at the bottom of the file:

```python
@runtime_checkable
class ContactCaller(Protocol):
    """Contact card — initiate phone call."""

    async def call(
        self, telegram_id: int, contact_id: int, phone: str,
    ) -> ContactState: ...


@runtime_checkable
class CallHistoryRefresher(Protocol):
    """Contact card — check call result via History API."""

    async def refresh(
        self, telegram_id: int, contact_id: int,
    ) -> RefreshResult: ...


@runtime_checkable
class DispositionReporter(Protocol):
    """After disposition — write result row to Google Sheets."""

    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
    ) -> None: ...
```

- [ ] **Step 7: Verify all imports resolve**

Run: `python -c "from call_bot.models.enums import CallError; from call_bot.models.refresh_result import RefreshResult; from call_bot.errors import NoEmailError; from call_bot.services.protocols import ContactCaller, CallHistoryRefresher, DispositionReporter; print('OK')"`

Expected: `OK`

- [ ] **Step 8: Run existing tests**

Run: `pytest tests/call_bot/models/ tests/call_bot/repositories/ -x -q`

Expected: all pass (import changes are backward-compatible for existing tests that still import via old paths — CallError is removed from errors.py so tests importing from there will fail; fix in next step if needed)

- [ ] **Step 9: Fix any test imports for CallError**

Search for tests importing `CallError` from `call_bot.errors`:
`grep -r "from call_bot.errors import.*CallError" tests/`

Update each found file to import from `call_bot.models.enums` instead.

- [ ] **Step 10: Commit foundation**

```bash
git add call_bot/models/enums.py call_bot/models/refresh_result.py call_bot/models/call_state.py call_bot/models/contact_trash.py call_bot/errors.py call_bot/repositories/redis_call_state.py call_bot/services/batch_service.py call_bot/services/protocols.py tests/
git commit -m "refactor(phase66): foundation — CallError move, RefreshResult, NoEmailError, 3 protocols"
```

---

### Task 2: CallService — TDD

**Files:**
- Create: `tests/call_bot/services/test_call_service.py`
- Create: `call_bot/services/call_service.py`

- [ ] **Step 1: Write failing tests for CallService.call()**

Create `tests/call_bot/services/test_call_service.py`:

```python
"""Tests for CallService — call initiation + history refresh."""

from __future__ import annotations

import time
from unittest.mock import AsyncMock, patch

import pytest

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallError
from call_bot.models.refresh_result import RefreshResult
from call_bot.services.call_service import CallService


@pytest.fixture
def mock_deps():
    """Create all mock dependencies for CallService."""

    class Deps:
        call_initiator = AsyncMock()
        call_history = AsyncMock()
        call_state = AsyncMock()
        call_marker = AsyncMock()
        disposition_writer = AsyncMock()
        manager_reader = AsyncMock()

    deps = Deps()
    # Default: manager has SIP line
    manager = AsyncMock()
    manager.sip_line = "10884"
    deps.manager_reader.get_by_telegram_id.return_value = manager
    return deps


@pytest.fixture
def settings():
    """Minimal settings mock with call.sip_line."""
    s = AsyncMock()
    s.call.sip_line = "99999"
    return s


@pytest.fixture
def service(mock_deps, settings):
    return CallService(
        call_initiator=mock_deps.call_initiator,
        call_history=mock_deps.call_history,
        call_state=mock_deps.call_state,
        call_marker=mock_deps.call_marker,
        disposition_writer=mock_deps.disposition_writer,
        manager_reader=mock_deps.manager_reader,
        settings=settings,
    )


class TestCallServiceCall:
    async def test_successful_call(self, service, mock_deps):
        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567",
        )

        assert result.started_at is not None
        assert result.phone == "+998901234567"
        assert result.before_call_error is None
        mock_deps.call_state.set_calling.assert_awaited_once()

    async def test_uses_manager_sip_line(self, service, mock_deps):
        await service.call(telegram_id=123, contact_id=456, phone="+998901234567")

        mock_deps.call_initiator.direct_call.assert_awaited_once()
        call_kwargs = mock_deps.call_initiator.direct_call.call_args.kwargs
        assert call_kwargs["sip"] == "10884"

    async def test_fallback_to_settings_sip_line(self, service, mock_deps):
        manager = AsyncMock()
        manager.sip_line = None
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.call(telegram_id=123, contact_id=456, phone="+998901234567")

        call_kwargs = mock_deps.call_initiator.direct_call.call_args.kwargs
        assert call_kwargs["sip"] == "99999"

    async def test_no_manager_uses_settings_sip(self, service, mock_deps):
        mock_deps.manager_reader.get_by_telegram_id.return_value = None

        await service.call(telegram_id=123, contact_id=456, phone="+998901234567")

        call_kwargs = mock_deps.call_initiator.direct_call.call_args.kwargs
        assert call_kwargs["sip"] == "99999"

    async def test_sip_not_found_error(self, service, mock_deps):
        mock_deps.call_initiator.direct_call.side_effect = SipNotFoundError(
            sip="10884",
        )

        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567",
        )

        assert result.before_call_error == CallError.SIP_NOT_FOUND
        mock_deps.call_state.set_error.assert_awaited_once()

    async def test_sip_not_ready_error(self, service, mock_deps):
        mock_deps.call_initiator.direct_call.side_effect = SipNotReadyError(
            sip="10884",
        )

        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567",
        )

        assert result.before_call_error == CallError.SIP_BUSY

    async def test_wrong_phone_moves_to_trash(self, service, mock_deps):
        mock_deps.call_initiator.direct_call.side_effect = WrongPhoneError(
            phone="+1",
        )

        result = await service.call(
            telegram_id=123, contact_id=456, phone="+1",
        )

        assert result.before_call_error == CallError.WRONG_PHONE
        mock_deps.disposition_writer.move_to_trash.assert_awaited_once_with(
            456, trash_reason="dead_number", trashed_by=0,
        )

    async def test_unitalk_error(self, service, mock_deps):
        mock_deps.call_initiator.direct_call.side_effect = UnitalkError("down")

        result = await service.call(
            telegram_id=123, contact_id=456, phone="+998901234567",
        )

        assert result.before_call_error == CallError.API_DOWN

    async def test_meta_format(self, service, mock_deps):
        await service.call(telegram_id=123, contact_id=456, phone="+998901234567")

        call_kwargs = mock_deps.call_initiator.direct_call.call_args.kwargs
        assert call_kwargs["meta"] == "456:123"

    async def test_sets_lang_from_contextvar(self, service, mock_deps):
        with patch("call_bot.services.call_service._lang_var") as mock_lang:
            mock_lang.get.return_value = "uz"
            await service.call(
                telegram_id=123, contact_id=456, phone="+998901234567",
            )

        call_kwargs = mock_deps.call_state.set_calling.call_args.kwargs
        assert call_kwargs["lang"] == "uz"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_call_service.py -x -q`

Expected: `ModuleNotFoundError: No module named 'call_bot.services.call_service'`

- [ ] **Step 3: Implement CallService.call()**

Create `call_bot/services/call_service.py`:

```python
"""CallService — call initiation + history refresh."""

import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import structlog

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallError
from call_bot.models.refresh_result import RefreshResult
from call_bot.repositories.protocols import ContactCallMarker, ContactDispositionWriter
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.services.protocols import CallHistoryReader, CallInitiator
from libs.config import Settings
from libs.i18n import _lang_var
from libs.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)

_KYIV = ZoneInfo("Europe/Kyiv")


class CallService:
    """Call initiation and history refresh logic."""

    __slots__ = (
        "_call_history",
        "_call_initiator",
        "_call_marker",
        "_call_state",
        "_disposition_writer",
        "_manager_reader",
        "_settings",
    )

    def __init__(
        self,
        call_initiator: CallInitiator,
        call_history: CallHistoryReader,
        call_state: RedisCallState,
        call_marker: ContactCallMarker,
        disposition_writer: ContactDispositionWriter,
        manager_reader: ManagerAuthChecker,
        settings: Settings,
    ) -> None:
        self._call_initiator = call_initiator
        self._call_history = call_history
        self._call_state = call_state
        self._call_marker = call_marker
        self._disposition_writer = disposition_writer
        self._manager_reader = manager_reader
        self._settings = settings

    async def call(
        self,
        telegram_id: int,
        contact_id: int,
        phone: str,
    ) -> ContactState:
        """Initiate call. Returns ContactState (CALLING or ERROR)."""
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)
        trainee_sip = manager.sip_line if manager else None
        sip_line = trainee_sip or self._settings.call.sip_line

        if sip_line is None:
            logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
            await self._call_state.set_error(
                telegram_id, contact_id, CallError.SIP_NOT_FOUND,
            )
            return ContactState(before_call_error=CallError.SIP_NOT_FOUND)

        try:
            await self._call_initiator.direct_call(
                sip=sip_line,
                number=phone,
                meta=f"{contact_id}:{telegram_id}",
            )
        except SipNotFoundError:
            logger.error("call_error", contact_id=contact_id, reason="sip_not_found")
            error = CallError.SIP_NOT_FOUND
        except SipNotReadyError:
            logger.warning(
                "call_error", contact_id=contact_id, reason="sip_not_ready",
            )
            error = CallError.SIP_BUSY
        except WrongPhoneError:
            logger.error("call_error_wrong_phone", contact_id=contact_id)
            error = CallError.WRONG_PHONE
        except UnitalkError as exc:
            logger.error(
                "unitalk_call_failed", contact_id=contact_id, error=str(exc),
            )
            error = CallError.API_DOWN
        else:
            error = None

        if error is not None:
            if error == CallError.WRONG_PHONE:
                await self._disposition_writer.move_to_trash(
                    contact_id, trash_reason="dead_number", trashed_by=0,
                )
            await self._call_state.set_error(telegram_id, contact_id, error)
            return ContactState(before_call_error=error)

        now = time.time()
        lang = _lang_var.get()
        await self._call_state.set_calling(
            telegram_id, contact_id, phone, now, lang=lang,
        )
        logger.info("call_initiated", contact_id=contact_id, telegram_id=telegram_id)
        return ContactState(started_at=now, phone=phone)

    async def refresh(
        self,
        telegram_id: int,
        contact_id: int,
    ) -> RefreshResult:
        """Check call result via History API. Returns RefreshResult."""
        state = await self._call_state.get_state(telegram_id, contact_id)

        if state.started_at is None or state.result is not None:
            return RefreshResult()

        now = time.time()
        if now - state.started_at < 15:
            return RefreshResult(too_early=True)

        phone = state.phone
        if not phone:
            logger.error("refresh_no_phone", contact_id=contact_id)
            return RefreshResult()

        started_kyiv = datetime.fromtimestamp(state.started_at, tz=_KYIV)
        date_from = (started_kyiv - timedelta(minutes=5)).strftime(
            "%Y-%m-%d %H:%M:%S",
        )
        now_kyiv = datetime.now(tz=_KYIV)
        date_to = (now_kyiv + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")

        try:
            entries = await self._call_history.get_call_history(
                phone=phone, date_from=date_from, date_to=date_to,
            )
        except (UnitalkError, httpx.HTTPStatusError):
            logger.exception("history_check_failed", contact_id=contact_id)
            return RefreshResult(api_error=True)

        phone_stripped = phone.lstrip("+")
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        if final is not None:
            assert final.state is not None
            await self._call_state.set_result(
                telegram_id,
                contact_id,
                final.state,
                final.seconds_talk,
                cause=final.cause,
            )
            if final.state not in {"NOMONEY", "BUSYOUT"}:
                await self._call_marker.mark_called(contact_id, final.state)
            logger.info(
                "refresh_result_found",
                contact_id=contact_id,
                state=final.state,
                cause=final.cause,
            )
            return RefreshResult(state_changed=True)

        if my_entries:
            return RefreshResult(still_calling=True)

        await self._call_state.clear_calling(telegram_id, contact_id)
        logger.warning("call_lost", contact_id=contact_id)
        return RefreshResult(state_changed=True)
```

- [ ] **Step 4: Run call() tests**

Run: `pytest tests/call_bot/services/test_call_service.py::TestCallServiceCall -x -v`

Expected: all pass

- [ ] **Step 5: Write failing tests for CallService.refresh()**

Add to `tests/call_bot/services/test_call_service.py`:

```python
class TestCallServiceRefresh:
    async def test_not_calling_returns_empty(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState()

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result == RefreshResult()

    async def test_already_has_result_returns_empty(self, service, mock_deps):
        from call_bot.models.enums import CallResult

        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=1.0, result=CallResult.ANSWER,
        )

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result == RefreshResult()

    async def test_too_early(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 5, phone="+998901234567",
        )

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result.too_early is True

    async def test_no_phone(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60,
        )

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result == RefreshResult()

    async def test_api_error(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60, phone="+998901234567",
        )
        mock_deps.call_history.get_call_history.side_effect = UnitalkError("down")

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result.api_error is True

    async def test_result_found(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60, phone="+998901234567",
        )
        entry = AsyncMock()
        entry.state = "ANSWER"
        entry.seconds_full_time = 30
        entry.seconds_talk = 15
        entry.cause = 16
        entry.to = ["998901234567"]
        mock_deps.call_history.get_call_history.return_value = [entry]

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result.state_changed is True
        mock_deps.call_state.set_result.assert_awaited_once()
        mock_deps.call_marker.mark_called.assert_awaited_once_with(456, "ANSWER")

    async def test_nomoney_skips_mark_called(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60, phone="+998901234567",
        )
        entry = AsyncMock()
        entry.state = "NOMONEY"
        entry.seconds_full_time = 5
        entry.seconds_talk = 0
        entry.cause = 16
        entry.to = ["998901234567"]
        mock_deps.call_history.get_call_history.return_value = [entry]

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result.state_changed is True
        mock_deps.call_marker.mark_called.assert_not_awaited()

    async def test_still_calling(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60, phone="+998901234567",
        )
        entry = AsyncMock()
        entry.state = None
        entry.seconds_full_time = 0
        entry.to = ["998901234567"]
        mock_deps.call_history.get_call_history.return_value = [entry]

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result.still_calling is True

    async def test_call_lost(self, service, mock_deps):
        mock_deps.call_state.get_state.return_value = ContactState(
            started_at=time.time() - 60, phone="+998901234567",
        )
        mock_deps.call_history.get_call_history.return_value = []

        result = await service.refresh(telegram_id=123, contact_id=456)

        assert result.state_changed is True
        mock_deps.call_state.clear_calling.assert_awaited_once()
```

- [ ] **Step 6: Run all CallService tests**

Run: `pytest tests/call_bot/services/test_call_service.py -x -v`

Expected: all pass

- [ ] **Step 7: Commit CallService**

```bash
git add call_bot/services/call_service.py tests/call_bot/services/test_call_service.py
git commit -m "feat(phase66): CallService — call() + refresh() extracted from card.py"
```

---

### Task 3: SheetsReportService — TDD

**Files:**
- Create: `tests/call_bot/services/test_sheets_report_service.py`
- Create: `call_bot/services/sheets_report_service.py`

- [ ] **Step 1: Write failing tests**

Create `tests/call_bot/services/test_sheets_report_service.py`:

```python
"""Tests for SheetsReportService."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from call_bot.errors import NoEmailError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.services.sheets_report_service import SheetsReportService


@pytest.fixture
def mock_deps():
    class Deps:
        sheets = AsyncMock()
        manager_reader = AsyncMock()
        manager_writer = AsyncMock()

    return Deps()


@pytest.fixture
def settings():
    s = AsyncMock()
    s.sheets_folder_id = "folder_123"
    s.sheets_manager_email = "owner@example.com"
    return s


@pytest.fixture
def contact():
    from call_bot.models.contact import Contact
    from datetime import datetime, UTC

    return Contact(
        id=1,
        phone="+998901234567",
        name="Test",
        city="Tashkent",
        age=25,
        height=165,
        weight=55,
        children_count=1,
        cesarean_count=None,
        blood_type=None,
        created_at=datetime.now(tz=UTC),
        updated_at=datetime.now(tz=UTC),
    )


@pytest.fixture
def call_state():
    return ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16)


@pytest.fixture
def service(mock_deps, settings):
    return SheetsReportService(
        sheets=mock_deps.sheets,
        manager_reader=mock_deps.manager_reader,
        manager_writer=mock_deps.manager_writer,
        settings=settings,
    )


class TestSheetsReportServiceReport:
    async def test_no_manager_raises_no_email(self, service, mock_deps, contact, call_state):
        mock_deps.manager_reader.get_by_telegram_id.return_value = None

        with pytest.raises(NoEmailError):
            await service.report(123, contact, call_state, "wants_program")

    async def test_manager_without_email_raises_no_email(
        self, service, mock_deps, contact, call_state,
    ):
        manager = AsyncMock()
        manager.email = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        with pytest.raises(NoEmailError):
            await service.report(123, contact, call_state, "wants_program")

    async def test_creates_spreadsheet_on_first_call(
        self, service, mock_deps, contact, call_state, settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(123, contact, call_state, "wants_program")

        mock_deps.sheets.create_spreadsheet.assert_awaited_once()
        mock_deps.sheets.share.assert_awaited()
        mock_deps.sheets.setup_header.assert_awaited_once()
        mock_deps.manager_writer.update_spreadsheet_id.assert_awaited_once_with(
            5, "sheet_abc",
        )

    async def test_existing_spreadsheet_skips_create(
        self, service, mock_deps, contact, call_state,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(123, contact, call_state, "wants_program")

        mock_deps.sheets.create_spreadsheet.assert_not_awaited()

    async def test_shares_with_owner_email(
        self, service, mock_deps, contact, call_state, settings,
    ):
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

        await service.report(123, contact, call_state, "wants_program")

        share_calls = mock_deps.sheets.share.call_args_list
        emails = [c.args[1] for c in share_calls]
        assert "trainee@test.com" in emails
        assert "owner@example.com" in emails
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py -x -q`

Expected: `ModuleNotFoundError`

- [ ] **Step 3: Implement SheetsReportService**

Create `call_bot/services/sheets_report_service.py`:

```python
"""SheetsReportService — Google Sheets disposition sync."""

from __future__ import annotations

import asyncio

import gspread.exceptions
import structlog

from call_bot.errors import NoEmailError
from call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.google_sheets.call_report import build_row, headers, spreadsheet_title
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()
_SHEETS_RETRY_ON = (ConnectionError, TimeoutError, gspread.exceptions.APIError)


class SheetsReportService:
    """Write disposition result to manager's personal Google Sheets."""

    __slots__ = ("_manager_reader", "_manager_writer", "_settings", "_sheets")

    def __init__(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> None:
        self._sheets = sheets
        self._manager_reader = manager_reader
        self._manager_writer = manager_writer
        self._settings = settings

    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
    ) -> None:
        """Write row to Sheets. Raises NoEmailError if email not set."""
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)

        if manager is None or not manager.email:
            raise NoEmailError(
                manager_id=manager.id if manager else 0,
            )

        disposition_text = DispositionTemplates.selected_text(disposition)
        unitalk_text = ContactCardTemplates.call_result_text(
            unitalk_state=call_state.result.value if call_state.result else "UNKNOWN",
            seconds_talk=call_state.seconds_talk,
            cause=call_state.cause or 0,
        )
        result_val = call_state.result.value if call_state.result else "UNKNOWN"
        unitalk_code = f"{result_val}:{call_state.cause or ''}"

        row = build_row(
            phone=contact.phone,
            name=contact.name,
            city=contact.city,
            age=contact.age,
            height=contact.height,
            weight=contact.weight,
            children_count=contact.children_count,
            cesarean_count=(
                str(contact.cesarean_count.value) if contact.cesarean_count else None
            ),
            blood_type=contact.blood_type,
            disposition_text=disposition_text,
            seconds_talk=call_state.seconds_talk,
            unitalk_code=unitalk_code,
            unitalk_text=unitalk_text,
        )

        sid = manager.spreadsheet_id

        if not sid:
            try:
                sid = await self._sheets.create_spreadsheet(
                    spreadsheet_title(manager.name),
                    folder_id=self._settings.sheets_folder_id,
                )
                await self._sheets.share(sid, manager.email, "reader")
                owner_email = self._settings.sheets_manager_email
                if owner_email:
                    await self._sheets.share(sid, owner_email, "reader")
                await self._sheets.setup_header(sid, headers())
                await self._manager_writer.update_spreadsheet_id(manager.id, sid)
                logger.info(
                    "sheets_created_for_manager",
                    manager_id=manager.id,
                    spreadsheet_id=sid,
                )
            except _SHEETS_RETRY_ON:
                logger.exception("sheets_create_failed", manager_id=manager.id)
                sid = None

        if sid:
            task = asyncio.create_task(
                self._sheets.append_row(sid, row),
                name=f"sheets-{contact.id}",
            )
            _pending.add(task)
            task.add_done_callback(_pending.discard)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py -x -v`

Expected: all pass

- [ ] **Step 5: Commit SheetsReportService**

```bash
git add call_bot/services/sheets_report_service.py tests/call_bot/services/test_sheets_report_service.py
git commit -m "feat(phase66): SheetsReportService — extracted from disposition.py"
```

---

### Task 4: Providers

**Files:**
- Create: `call_bot/providers/call_service.py`
- Create: `call_bot/providers/sheets_report.py`

- [ ] **Step 1: Create CallServiceProvider**

Create `call_bot/providers/call_service.py`:

```python
"""DI provider for CallService."""

from dishka import Provider, Scope, provide
from dishka.dependency_source import AnyOf

from call_bot.repositories.protocols import ContactCallMarker, ContactDispositionWriter
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.services.call_service import CallService
from call_bot.services.protocols import (
    CallHistoryReader,
    CallHistoryRefresher,
    CallInitiator,
    ContactCaller,
)
from libs.config import Settings
from libs.repositories.protocols import ManagerAuthChecker


class CallServiceProvider(Provider):
    """REQUEST scope: CallService → ContactCaller + CallHistoryRefresher."""

    scope = Scope.REQUEST

    @provide
    def call_service(
        self,
        call_initiator: CallInitiator,
        call_history: CallHistoryReader,
        call_state: RedisCallState,
        call_marker: ContactCallMarker,
        disposition_writer: ContactDispositionWriter,
        manager_reader: ManagerAuthChecker,
        settings: Settings,
    ) -> AnyOf[CallService, ContactCaller, CallHistoryRefresher]:
        return CallService(
            call_initiator=call_initiator,
            call_history=call_history,
            call_state=call_state,
            call_marker=call_marker,
            disposition_writer=disposition_writer,
            manager_reader=manager_reader,
            settings=settings,
        )
```

- [ ] **Step 2: Create SheetsReportProvider**

Create `call_bot/providers/sheets_report.py`:

```python
"""DI provider for SheetsReportService."""

from dishka import Provider, Scope, provide
from dishka.dependency_source import AnyOf

from call_bot.services.protocols import DispositionReporter
from call_bot.services.sheets_report_service import SheetsReportService
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter


class SheetsReportProvider(Provider):
    """REQUEST scope: SheetsReportService → DispositionReporter."""

    scope = Scope.REQUEST

    @provide
    def sheets_reporter(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> AnyOf[SheetsReportService, DispositionReporter]:
        return SheetsReportService(
            sheets=sheets,
            manager_reader=manager_reader,
            manager_writer=manager_writer,
            settings=settings,
        )
```

- [ ] **Step 3: Verify providers are auto-discovered**

Run: `python -c "from call_bot.providers import get_all_providers; providers = get_all_providers(); names = [type(p).__name__ for p in providers]; print(names); assert 'CallServiceProvider' in names; assert 'SheetsReportProvider' in names; print('OK')"`

Expected: provider list includes both new providers, prints `OK`

- [ ] **Step 4: Commit providers**

```bash
git add call_bot/providers/call_service.py call_bot/providers/sheets_report.py
git commit -m "feat(phase66): providers for CallService + SheetsReportService"
```

---

### Task 5: Render Split

**Files:**
- Create: `call_bot/features/trainee/render_card.py` (from render.py)
- Create: `call_bot/features/trainee/render_batch.py` (extracted from render.py)
- Delete: `call_bot/features/trainee/render.py`

- [ ] **Step 1: Create render_card.py**

Copy `call_bot/features/trainee/render.py` to `call_bot/features/trainee/render_card.py`.

Then in `render_card.py`:
1. Remove batch functions: `_is_processed`, `contact_button_style`, `format_batch_text`, `build_batch_keyboard`, `render_batch_list`
2. Remove `BatchListTemplates` from imports
3. Remove `BatchFlags` from imports
4. Remove `_DEFAULT_STATE` (used only by batch)
5. Change `format_card_text` signature from keyword-only params to model params:

```python
def format_card_text(
    contact: Contact,
    call_state: ContactState,
    disposition: Disposition | None = None,
) -> tuple[str, CardFlags]:
    """Build card text and UI flags from contact + call state."""
    card_text = ContactCardTemplates.contact_card(
        phone=contact.phone,
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=(
            str(contact.cesarean_count.value) if contact.cesarean_count else None
        ),
        blood_type=contact.blood_type,
    )

    # DONE states (result is set)
    if call_state.result is not None:
        result_text = ContactCardTemplates.call_result_text(
            unitalk_state=call_state.result.value,
            seconds_talk=call_state.seconds_talk,
            cause=call_state.cause,  # type: ignore[arg-type]
        )

        if disposition is not None:
            return card_text, CardFlags(
                has_result=True,
                result_text=result_text,
                selected_disposition=DispositionTemplates.selected_text(disposition),
                show_back=True,
            )

        if call_state.result not in SYSTEM_ERRORS:
            is_answer = call_state.result == CallResult.ANSWER
            return card_text, CardFlags(
                has_result=True,
                result_text=result_text,
                show_disposition=True,
                disposition_type="answer" if is_answer else "not_reached",
                show_back=False,
            )

        return card_text, CardFlags(
            has_result=True,
            result_text=result_text,
            show_call=_show_call_after_result(call_state.result.value, call_state.cause),  # type: ignore[arg-type]
        )

    # ERROR state (before_call_error set, no result yet)
    if call_state.before_call_error is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.call_error_text(
                call_state.before_call_error.value,
            ),
            show_call=call_state.before_call_error != CallError.WRONG_PHONE,
        )

    # CALLING state (started_at set, waiting for result)
    if call_state.started_at is not None:
        return card_text, CardFlags(
            is_calling=True,
            show_back=False,
            calling_text=ContactCardTemplates.call_in_progress(),
        )

    # INITIAL state — show call button
    return card_text, CardFlags(show_call=True)
```

6. Update `render_card()` to use simplified call:

```python
async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
) -> None:
    """Render contact card. Requires pre-fetched CardData."""
    if data.msg_id is None:
        return

    text, flags = format_card_text(data.contact, data.call_state, data.contact.disposition)

    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    full_text = "\n\n".join(parts)

    kb = build_card_keyboard(data.contact.id, flags)
    await _edit_or_send(bot, telegram_id, data.msg_id, full_text, kb, session)
```

7. Add `Contact` import: `from call_bot.models.contact import Contact`
8. Update enums import to include `CallError`, `Disposition`: `from call_bot.models.enums import CallError, SYSTEM_ERRORS, CallResult, Disposition` (CallError moved from `call_bot.errors` in Task 1)
9. Remove old CallError import: delete `from call_bot.errors import CallError`

- [ ] **Step 2: Create render_batch.py**

Create `call_bot/features/trainee/render_batch.py`:

```python
"""Batch list rendering — pure presentation functions."""

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import _edit_or_send
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.enums import SYSTEM_ERRORS, CallError, CallResult
from call_bot.models.render_flags import BatchFlags
from call_bot.repositories.redis_session import RedisTraineeSession

_DEFAULT_STATE = ContactState()


def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made."""
    if state.before_call_error == CallError.WRONG_PHONE:
        return True
    if state.result is None:
        return False
    return state.result not in SYSTEM_ERRORS


def contact_button_style(state: ContactState) -> str:
    """Map ContactState to Telegram button style."""
    if state.result is not None:
        if state.result in SYSTEM_ERRORS:
            return "primary"
        return "success" if state.result == CallResult.ANSWER else "danger"
    if state.before_call_error == CallError.WRONG_PHONE:
        return "danger"
    return "primary"


def format_batch_text(
    batch: list[int],
    states: dict[int, ContactState],
) -> tuple[str, BatchFlags]:
    """Build batch list header text and flags."""
    processed = sum(
        1 for cid in batch if _is_processed(states.get(cid, _DEFAULT_STATE))
    )
    all_processed = processed == len(batch)
    header = BatchListTemplates.batch_header(count=len(batch), processed=processed)
    return header, BatchFlags(
        count=len(batch),
        is_empty=False,
        all_processed=all_processed,
    )


def build_batch_keyboard(
    batch: list[int],
    states: dict[int, ContactState],
    all_processed: bool,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for batch list with colored buttons."""
    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(batch), 5):
        row = [
            InlineKeyboardButton(
                text=str(j),
                callback_data=TraineeAction(action="contact", contact_id=cid).pack(),
                style=contact_button_style(states.get(cid, _DEFAULT_STATE)),
            )
            for j, cid in enumerate(batch[i : i + 5], i + 1)
        ]
        rows.append(row)

    if all_processed:
        rows.append(
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_new_batch(),
                    callback_data=TraineeAction(action="new_batch").pack(),
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    session: RedisTraineeSession,
) -> None:
    """Render batch list. Requires pre-fetched data."""
    if not batch:
        text = BatchListTemplates.batch_empty()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
    else:
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(batch, states, flags.all_processed)
    await _edit_or_send(bot, telegram_id, msg_id, text, kb, session)
```

- [ ] **Step 3: Delete render.py**

```bash
rm call_bot/features/trainee/render.py
```

- [ ] **Step 4: Update all imports — source files**

`call_bot/features/trainee/handlers/card.py` line 23:
```python
# Before:
from call_bot.features.trainee.render import render_card
# After:
from call_bot.features.trainee.render_card import render_card
```

`call_bot/features/trainee/handlers/disposition.py` line 16:
```python
# Before:
from call_bot.features.trainee.render import render_card
# After:
from call_bot.features.trainee.render_card import render_card
```

`call_bot/features/trainee/handlers/batch.py` line 13:
```python
# Before:
from call_bot.features.trainee.render import render_batch_list
# After:
from call_bot.features.trainee.render_batch import render_batch_list
```

`call_bot/api/routes/unitalk.py` line 11:
```python
# Before:
from call_bot.features.trainee.render import render_card
# After:
from call_bot.features.trainee.render_card import render_card
```

- [ ] **Step 5: Update test imports**

In `tests/call_bot/features/trainee/test_render.py`:
- Replace all `from call_bot.features.trainee.render import` with the correct module:
  - Card functions (`format_card_text`, `build_card_keyboard`, `_edit_or_send`, `render_card`) → `from call_bot.features.trainee.render_card import`
  - Batch functions (`_is_processed`, `contact_button_style`, `format_batch_text`, `build_batch_keyboard`, `render_batch_list`) → `from call_bot.features.trainee.render_batch import`
- Update `format_card_text` calls: change from keyword arguments to positional (Contact, ContactState, disposition):
  - Create a `Contact` fixture/factory for tests
  - Replace `format_card_text(phone=..., name=..., state=..., ...)` with `format_card_text(contact, call_state, disposition)`

In `tests/call_bot/features/trainee/test_render_disposition.py`:
- Replace `from call_bot.features.trainee.render import` → `from call_bot.features.trainee.render_card import`
- Update `format_card_text` calls same as above

- [ ] **Step 6: Run tests to verify split**

Run: `pytest tests/call_bot/features/trainee/test_render.py tests/call_bot/features/trainee/test_render_disposition.py -x -v`

Expected: all pass

- [ ] **Step 7: Commit render split**

```bash
git add call_bot/features/trainee/render_card.py call_bot/features/trainee/render_batch.py call_bot/features/trainee/handlers/ call_bot/api/routes/unitalk.py tests/call_bot/features/trainee/
git rm call_bot/features/trainee/render.py
git commit -m "refactor(phase66): split render.py → render_card.py + render_batch.py"
```

---

### Task 6: Thin Handlers + Session Rename

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/handlers/onboarding.py`

- [ ] **Step 1: Thin card.py — on_call**

Replace `on_call` handler in `card.py`:

```python
    @router.callback_query(TraineeAction.filter(F.action == "call"))
    @inject
    async def on_call(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        contact_caller: FromDishka[ContactCaller],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Initiate call for contact."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        new_state = await contact_caller.call(
            telegram_id, contact_id, data.contact.phone,
        )

        await render_card(
            callback.bot,
            telegram_id,
            replace(data, call_state=new_state),
            trainee_session,
        )
        if new_state.started_at is not None:
            await callback.answer(ContactCardTemplates.call_initiated())
        else:
            await callback.answer()
```

- [ ] **Step 2: Thin card.py — on_refresh**

Replace `on_refresh` handler:

```python
    @router.callback_query(TraineeAction.filter(F.action == "refresh"))
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        history_refresher: FromDishka[CallHistoryRefresher],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Refresh call status — manual History API check."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        result = await history_refresher.refresh(telegram_id, contact_id)

        if result.too_early:
            await callback.answer(
                ContactCardTemplates.refresh_too_early(), show_alert=True,
            )
            return
        if result.still_calling:
            await callback.answer(
                ContactCardTemplates.refresh_still_calling(), show_alert=True,
            )
            return
        if result.api_error:
            await callback.answer(
                ContactCardTemplates.refresh_api_error(), show_alert=True,
            )
            return

        if result.state_changed:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            await render_card(callback.bot, telegram_id, data, trainee_session)
        await callback.answer()
```

- [ ] **Step 3: Clean up card.py imports**

Update card.py imports — remove unused, add new:

```python
"""Card handlers — on_contact, on_call, on_refresh."""

from copy import replace

from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import render_card
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CallHistoryRefresher,
    CardDataFetcher,
    ContactCaller,
)
from libs.i18n import _lang_var
```

Remove: `time`, `datetime`, `timedelta`, `ZoneInfo`, `httpx`, `structlog`, `CallError`, `SipNotFoundError`, `SipNotReadyError`, `UnitalkError`, `WrongPhoneError`, `ContactState`, `ContactCallMarker`, `ContactDispositionWriter`, `RedisCallState`, `CallHistoryReader`, `CallInitiator`, `Settings`, `ManagerAuthChecker`, `logger`.

Delete `on_call_impl()` function entirely.
Delete `_KYIV` constant.

- [ ] **Step 4: Rename session → trainee_session in on_contact**

In card.py `on_contact`:
```python
    # Before:
    session: FromDishka[RedisTraineeSession],
    ...
    await render_card(callback.bot, telegram_id, data, session)
    # After:
    trainee_session: FromDishka[RedisTraineeSession],
    ...
    await render_card(callback.bot, telegram_id, data, trainee_session)
```

- [ ] **Step 5: Thin disposition.py**

Replace entire `disposition.py` content:

```python
"""Disposition handler — on_disposition callback."""

from __future__ import annotations

from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError, NoEmailError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import render_card
from call_bot.features.trainee.templates import (
    ContactCardTemplates,
    DispositionTemplates,
)
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CardDataFetcher,
    DispositionApplier,
    DispositionReporter,
)

logger = structlog.get_logger(__name__)


def create_disposition_router() -> Router:
    """Create disposition handler router."""
    router = Router(name="trainee_disposition")

    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        disposition_service: FromDishka[DispositionApplier],
        sheets_reporter: FromDishka[DispositionReporter],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Handle disposition button click."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        assert callback_data.value is not None

        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id
        disposition = callback_data.value

        try:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            await callback.answer(
                ContactCardTemplates.contact_not_found(), show_alert=True,
            )
            return

        state = data.call_state

        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
        )

        try:
            await sheets_reporter.report(
                telegram_id=telegram_id,
                contact=data.contact,
                call_state=data.call_state,
                disposition=disposition,
            )
        except NoEmailError:
            await callback.answer(
                DispositionTemplates.no_email_alert(), show_alert=True,
            )
            logger.error("sheets_no_email", telegram_id=telegram_id)

        try:
            fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            patched_contact = replace(data.contact, disposition=disposition)
            fresh_data = replace(data, contact=patched_contact)

        await render_card(callback.bot, telegram_id, fresh_data, trainee_session)
        await callback.answer()

    return router
```

- [ ] **Step 6: Rename session → trainee_session in batch.py, start.py, onboarding.py**

In `batch.py`: rename all `session:` params → `trainee_session:` and all usages of `session.` → `trainee_session.` in `on_understood`, `on_back`, `on_new_batch`.

In `start.py`: rename `session:` → `trainee_session:` in `cmd_start` and update `send_onboarding` call:
```python
await send_onboarding(message, telegram_id, trainee_session)
```

In `onboarding.py`: rename `session:` → `trainee_session:` in `send_onboarding` signature + body, and in `on_next_step` handler:
```python
async def send_onboarding(
    message: Message,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
) -> None:
    ...
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    ...
    await trainee_session.save_onboarding_step(telegram_id, 1)
    ...
    await trainee_session.save_msg_id(telegram_id, msg.message_id)
```

```python
    async def on_next_step(
        callback: CallbackQuery,
        trainee_session: FromDishka[RedisTraineeSession],
    ) -> None:
        ...
        step = await trainee_session.get_onboarding_step(telegram_id)
        ...
        await trainee_session.save_onboarding_step(telegram_id, 2)
        ...
        await trainee_session.save_msg_id(telegram_id, msg.message_id)
        await trainee_session.save_onboarding_step(telegram_id, 3)
```

- [ ] **Step 7: Run all trainee tests**

Run: `pytest tests/call_bot/features/trainee/ -x -v`

Expected: all pass (handler tests may need mock updates — see Step 8)

- [ ] **Step 8: Fix handler test mocks if needed**

If handler tests fail because they mock old DI deps (e.g. `CallInitiator` directly instead of `ContactCaller`):
- Update `MockHolder`/`TestProvider` to provide `ContactCaller`, `CallHistoryRefresher`, `DispositionReporter` instead of raw deps
- The service tests (Task 2-3) cover the extracted logic; handler tests only verify parse→call→render

- [ ] **Step 9: Run full test suite**

Run: `pytest tests/ -x -q`

Expected: all pass

- [ ] **Step 10: Commit thin handlers**

```bash
git add call_bot/features/trainee/handlers/
git commit -m "refactor(phase66): thin handlers — card 8→3, disposition 7→4, session rename"
```

---

### Task 7: Performance Optimizations

**Files:**
- Modify: `call_bot/services/trainee_card_service.py`
- Modify: `libs/google_sheets/client.py`
- Modify: `libs/middleware/feature/manager_access.py`
- Modify: `libs/middleware/feature/topic_access.py`
- Modify: `libs/middleware/dispatcher/lang.py`
- Modify: `libs/common/schedule_delete.py`
- Modify: `libs/common/telegram_error_handler.py`
- Modify: `call_bot/features/topic/handlers/trainee_list.py`
- Modify: `main.py`

- [ ] **Step 1: TraineeCardService — TaskGroup**

Replace sequential awaits in `trainee_card_service.py`:

```python
"""TraineeCardService — collects card display data from 3 sources."""

import asyncio

from call_bot.models.card_data import CardData
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession


class TraineeCardService:
    """Collects card data from Contact repo + RedisCallState + RedisTraineeSession."""

    __slots__ = ("_call_state", "_reader", "_session")

    def __init__(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
    ) -> None:
        self._session = session
        self._call_state = call_state
        self._reader = reader

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        """Fetch contact, call state, and msg_id in parallel."""
        async with asyncio.TaskGroup() as tg:
            contact_task = tg.create_task(self._reader.get_by_id(contact_id))
            state_task = tg.create_task(
                self._call_state.get_state(telegram_id, contact_id),
            )
            msg_id_task = tg.create_task(self._session.get_msg_id(telegram_id))
        return CardData(
            contact=contact_task.result(),
            call_state=state_task.result(),
            msg_id=msg_id_task.result(),
        )
```

- [ ] **Step 2: GoogleSheetsClient — spreadsheet cache**

In `libs/google_sheets/client.py`:

Add to `__init__`:
```python
    __slots__ = ("_gc", "_spreadsheets")

    def __init__(
        self, credentials_path: str, authorized_user_path: str,
    ) -> None:
        self._gc = gspread.oauth(
            credentials_filename=credentials_path,
            authorized_user_filename=authorized_user_path,
        )
        self._spreadsheets: dict[str, gspread.Spreadsheet] = {}
        logger.info("google_sheets_client_initialized")
```

Add helper method:
```python
    async def _get_spreadsheet(self, spreadsheet_id: str) -> gspread.Spreadsheet:
        """Get spreadsheet, cached by ID."""
        if spreadsheet_id not in self._spreadsheets:
            self._spreadsheets[spreadsheet_id] = await asyncio.to_thread(
                self._gc.open_by_key, spreadsheet_id,
            )
        return self._spreadsheets[spreadsheet_id]
```

Replace `open_by_key` calls in `share()`, `setup_header()`, `append_row()`:
```python
    # In share():
    sh = await self._get_spreadsheet(spreadsheet_id)
    # In setup_header():
    sh = await self._get_spreadsheet(spreadsheet_id)
    # In append_row():
    sh = await self._get_spreadsheet(spreadsheet_id)
```

- [ ] **Step 3: ManagerAccessMiddleware — allowed TTLCache**

In `libs/middleware/feature/manager_access.py`:

Add to `__slots__`:
```python
    __slots__ = (
        "_allowed",
        "_allowed_roles",
        "_data_key",
        "_deactivated_text",
        "_denied",
        "_no_access_text",
    )
```

Add to `__init__`:
```python
        self._allowed: TTLCache[int, Any] = TTLCache(maxsize=1_000, ttl=60)
```

(Import `Any` from `typing` is already there.)

Update `__call__` — after DB lookup succeeds, cache the manager:
```python
        # After:
        # manager = await reader.get_by_telegram_id(user_id)
        # ... permission checks ...
        # data[self._data_key] = manager
        self._allowed[user_id] = manager
        data[self._data_key] = manager
        return await handler(event, data)
```

Add early return at the top of the Message branch (after chat type check, before container):
```python
        if user_id in self._allowed:
            data[self._data_key] = self._allowed[user_id]
            return await handler(event, data)
```

CallbackQuery path is unchanged — it already skips DB lookup (checks only `_denied` cache).

- [ ] **Step 4: TopicAccessMiddleware — allowed TTLCache**

In `libs/middleware/feature/topic_access.py`:

Add to `__slots__`:
```python
    __slots__ = (
        "_allowed",
        "_allowed_roles",
        "_denied",
        "_group_id",
        "_no_access_text",
        "_thread_id",
    )
```

Add to `__init__`:
```python
        self._allowed: TTLCache[int, None] = TTLCache(maxsize=1_000, ttl=60)
```

Add check before DB lookup:
```python
        if user_id in self._allowed:
            return await handler(event, data)
```

After successful permission check, cache:
```python
        if not is_allowed:
            ...
        else:
            self._allowed[user_id] = None

        return await handler(event, data)
```

- [ ] **Step 5: LangMiddleware — debug level**

In `libs/middleware/dispatcher/lang.py` line 42:
```python
        # Before:
        logger.info(
        # After:
        logger.debug(
```

- [ ] **Step 6: Task names — schedule_delete + telegram_error_handler**

In `libs/common/schedule_delete.py` line 42:
```python
    # Before:
    task = asyncio.create_task(_delete_after(bot, chat_id, message_ids, delay))
    # After:
    task = asyncio.create_task(
        _delete_after(bot, chat_id, message_ids, delay),
        name=f"delete-{chat_id}",
    )
```

In `libs/common/telegram_error_handler.py` line 27:
```python
    # Before:
    task = asyncio.create_task(self._send(record))
    # After:
    task = asyncio.create_task(self._send(record), name="tg-error-send")
```

- [ ] **Step 7: gather → TaskGroup in trainee_list.py**

In `call_bot/features/topic/handlers/trainee_list.py` (around line 193):
```python
    # Before:
    if intent_ids:
        await asyncio.gather(
            *(
                storage.set_data(
                    StorageKey(
                        bot_id=bot_id,
                        chat_id=telegram_id,
                        user_id=telegram_id,
                        destiny=f"aiogd:context:{intent_id}",
                    ),
                    data={},
                )
                for intent_id in intent_ids
            )
        )

    # After:
    if intent_ids:
        async with asyncio.TaskGroup() as tg:
            for intent_id in intent_ids:
                tg.create_task(
                    storage.set_data(
                        StorageKey(
                            bot_id=bot_id,
                            chat_id=telegram_id,
                            user_id=telegram_id,
                            destiny=f"aiogd:context:{intent_id}",
                        ),
                        data={},
                    )
                )
```

- [ ] **Step 8: uvloop + eager_task_factory in main.py**

In `main.py`:

Add at the top of `main()`:
```python
async def main() -> None:
    """Initialize and start the bot (polling only, webhook API is separate)."""
    loop = asyncio.get_running_loop()
    loop.set_task_factory(asyncio.eager_task_factory)

    settings = get_settings()
    ...
```

Replace the `if __name__` block at the bottom:
```python
if __name__ == "__main__":
    import uvloop

    uvloop.run(main())
```

- [ ] **Step 9: Run full test suite**

Run: `pytest tests/ -x -q`

Expected: all pass

- [ ] **Step 10: Commit performance**

```bash
git add call_bot/services/trainee_card_service.py libs/google_sheets/client.py libs/middleware/ libs/common/ call_bot/features/topic/handlers/trainee_list.py main.py
git commit -m "perf(phase66): TaskGroup, TTLCache, uvloop, eager_task_factory, task names"
```

---

### Task 8: Error Handling Fixes

**Files:**
- Modify: `libs/ocr/textract_service.py`
- Modify: `libs/ocr/gemini_service.py`
- Modify: `call_bot/api/routes/unitalk.py`
- Modify: `call_bot/errors.py`

- [ ] **Step 1: OCR textract — remove log before raise**

In `libs/ocr/textract_service.py` lines 36-38:
```python
        # Before:
        except ClientError as exc:
            logger.error("textract_api_error", error=str(exc))
            raise OcrApiError(f"Textract API error: {exc}") from exc

        # After:
        except ClientError as exc:
            raise OcrApiError(f"Textract API error: {exc}") from exc
```

- [ ] **Step 2: OCR gemini — narrow except + remove log**

In `libs/ocr/gemini_service.py` lines 45-49:
```python
        # Before:
            except Exception as exc:
                if isinstance(exc, (ConnectionError, TimeoutError)):
                    raise
                logger.error("gemini_api_error", error=str(exc))
                raise OcrApiError(f"Gemini API error: {exc}") from exc

        # After:
            except (ConnectionError, TimeoutError):
                raise
            except google.api_core.exceptions.GoogleAPIError as exc:
                raise OcrApiError(f"Gemini API error: {exc}") from exc
```

Add import at top:
```python
import google.api_core.exceptions
```

- [ ] **Step 3: Webhook — return 500 on Redis failure**

In `call_bot/api/routes/unitalk.py` line 113:
```python
    # Before:
        return Response(status_code=200)
    # After:
        return Response(status_code=500)
```

- [ ] **Step 4: WrongPhoneError — remove PII from message**

In `call_bot/errors.py` line 91:
```python
    # Before:
    def __init__(self, *, phone: str) -> None:
        self.phone = phone
        super().__init__(f"Wrong phone: {phone}")

    # After:
    def __init__(self, *, phone: str) -> None:
        self.phone = phone
        super().__init__("Wrong phone format")
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/libs/ocr/ tests/call_bot/api/ tests/call_bot/models/ -x -v`

Expected: all pass

- [ ] **Step 6: Commit error handling**

```bash
git add libs/ocr/ call_bot/api/routes/unitalk.py call_bot/errors.py
git commit -m "fix(phase66): error handling — narrow except, remove PII, webhook 500"
```

---

### Task 9: DB Optimization — apply_disposition Single UPDATE

**Files:**
- Modify: `db/migrations/call_bot/contact_funnel.sql` (documentation copy)
- Create: `supabase/migrations/YYYYMMDDHHMMSS_apply_disposition_single_update.sql`

- [ ] **Step 1: Write migration SQL**

Create migration: `supabase migration new apply_disposition_single_update`

Write the migration to replace the two-UPDATE pattern with a single UPDATE:

```sql
-- Replace apply_disposition function with single-UPDATE version.
-- Before: two UPDATEs when auto-archive triggered (streak >= 5).
-- After: one UPDATE with CASE expressions.

CREATE OR REPLACE FUNCTION call_bot.apply_disposition(
    p_contact_id bigint,
    p_status text,
    p_disposition text,
    p_disposition_by bigint,
    p_increment_streak boolean DEFAULT false,
    p_reset_streak boolean DEFAULT false
)
RETURNS TABLE(new_noanswer_streak int, new_status text) AS $$
DECLARE
    v_new_streak int;
    v_final_status text;
BEGIN
    UPDATE call_bot.contacts
    SET
        noanswer_streak = CASE
            WHEN p_reset_streak THEN 0
            WHEN p_increment_streak THEN noanswer_streak + 1
            ELSE noanswer_streak
        END,
        status = CASE
            WHEN p_increment_streak AND noanswer_streak + 1 >= 5 THEN 'archived'
            ELSE p_status
        END,
        disposition = p_disposition,
        disposition_at = now(),
        disposition_by = p_disposition_by
    WHERE id = p_contact_id
    RETURNING contacts.noanswer_streak, contacts.status
    INTO v_new_streak, v_final_status;

    RETURN QUERY SELECT v_new_streak, v_final_status;
END;
$$ LANGUAGE plpgsql
SET search_path = call_bot, public;
```

**IMPORTANT — verify before applying:**
1. Read current `db/migrations/call_bot/contact_funnel.sql` to verify the function signature matches
2. The migration changes the return type to `RETURNS TABLE(new_noanswer_streak int, new_status text)`. If the current function returns a different type (e.g. just `int`), the `disposition_service.py` RPC call (`await self._client.rpc("apply_disposition", ...)`) must also be updated to handle the new return shape
3. Run the existing disposition tests BEFORE deploying to verify nothing breaks

- [ ] **Step 2: Update documentation copy**

Update `db/migrations/call_bot/contact_funnel.sql` to match the new function body.

- [ ] **Step 3: Apply to test, then prod**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
supabase link --project-ref fwpjgiqcytjurpjjhdzx
supabase db push --linked
```

Re-link to prod after:
```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
```

- [ ] **Step 4: Run DB tests**

Run: `pytest tests/call_bot/repositories/ -x -v --dist no`

Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add supabase/migrations/ db/migrations/call_bot/
git commit -m "perf(phase66): apply_disposition — single UPDATE instead of two"
```

---

### Task 10: Rules & Docs Update

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/architecture.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/error-handling.md`
- Modify: `.claude/rules/dependency-injection.md`
- Modify: `.claude/rules/performance.md`
- Modify: `.claude/rules/development-plan.md`

- [ ] **Step 1: Update project-structure.md**

In the file tree:
- Add under `services/`:
  - `call_service.py            # CallService: call() + refresh() — extracted from card.py`
  - `sheets_report_service.py   # SheetsReportService: report() — extracted from disposition.py`
- Add under `models/`:
  - `refresh_result.py          # RefreshResult(frozen dataclass) — refresh() return type`
- Add under `providers/`:
  - `call_service.py            # CallServiceProvider (REQUEST: CallService → ContactCaller + CallHistoryRefresher)`
  - `sheets_report.py           # SheetsReportProvider (REQUEST: SheetsReportService → DispositionReporter)`
- Change under `features/trainee/`:
  - `render.py` → remove
  - Add `render_card.py         # Card rendering: format_card_text, build_card_keyboard, render_card, _edit_or_send`
  - Add `render_batch.py        # Batch rendering: format_batch_text, build_batch_keyboard, render_batch_list`

- [ ] **Step 2: Update architecture.md**

Add to section #11 (ISP protocols):
```
ContactCaller, CallHistoryRefresher, DispositionReporter in `services/protocols.py`
```

- [ ] **Step 3: Update handlers.md**

Update #2 "Max 5 DI deps per handler":
```
on_call: 3 deps (ContactCaller, CardDataFetcher, RedisTraineeSession)
on_refresh: 3 deps (CallHistoryRefresher, CardDataFetcher, RedisTraineeSession)
on_disposition: 4 deps (DispositionApplier, DispositionReporter, CardDataFetcher, RedisTraineeSession)
```

Update #5 "Descriptive DI parameter names":
```
trainee_session not session, contact_caller not caller, history_refresher not refresher, sheets_reporter not reporter
```

- [ ] **Step 4: Update error-handling.md**

Add `NoEmailError` to the hierarchy:
```
├── UserError (libs/errors.py)
│   ├── ...
│   ├── NoEmailError (call_bot/errors.py)
```

- [ ] **Step 5: Update dependency-injection.md**

Add entry for CallServiceProvider and SheetsReportProvider:
```
**CallServiceProvider** — REQUEST scope: CallService → `AnyOf[CallService, ContactCaller, CallHistoryRefresher]`. 7 deps: CallInitiator, CallHistoryReader, RedisCallState, ContactCallMarker, ContactDispositionWriter, ManagerAuthChecker, Settings
**SheetsReportProvider** — REQUEST scope: SheetsReportService → `AnyOf[SheetsReportService, DispositionReporter]`. 4 deps: GoogleSheetsClient, ManagerAuthChecker, ManagerSpreadsheetWriter, Settings
```

- [ ] **Step 6: Update spec files in docs/call/trainee/**

Update these spec files to reflect new file structure:
- `docs/call/trainee/call.md` — add call_service.py, render.py→render_card.py
- `docs/call/trainee/call-refresh.md` — add call_service.py
- `docs/call/trainee/contact-funnel.md` — update if mentions disposition handler
- `docs/call/trainee/sheets-sync.md` — sheets sync now in sheets_report_service.py
- `docs/call/trainee/batch-list.md` — render.py→render_batch.py

- [ ] **Step 7: Update development-plan.md**

Mark Phase 66 complete with commit range. Collapse description to one line.

- [ ] **Step 8: Update PROGRESS.md**

Add Phase 66 entry with changed files table, key decisions, test results.

- [ ] **Step 9: Commit docs**

```bash
git add .claude/rules/ PROGRESS.md docs/
git commit -m "docs: Phase 66 complete — rules, specs, PROGRESS.md"
```

---

## Deferred: assign_batch EXPLAIN ANALYZE (8g)

Not a code change — investigative. Run after Phase 66 when data volume grows:

```bash
EXPLAIN ANALYZE SELECT * FROM call_bot.assign_batch(123, 10, 0);
```

If Seq Scan or slow on `status IN ('blocked', 'archived') AND disposition_at < ...`:
```sql
CREATE INDEX idx_contacts_status_disposition_at
    ON call_bot.contacts (status, disposition_at)
    WHERE status IN ('blocked', 'archived');
```

Current volume is low — defer until 10K+ contacts.

---

## Post-Implementation Checklist

After all tasks complete, run the mandatory post-work cycle:

```bash
# 1. Lint
ruff check . --fix && ruff format . && mypy . --strict

# 2. Tests
pytest tests/ -x -v

# 3. Test quality
# Manual mutation analysis on new service tests

# 4. Audit
# Run /audit skill

# 5. Migrations — apply to BOTH test AND prod (Task 9)
# supabase link --project-ref plpqbgemyfpusdkcttjp && supabase db push --linked   # test
# supabase link --project-ref fwpjgiqcytjurpjjhdzx && supabase db push --linked   # prod
# supabase link --project-ref fwpjgiqcytjurpjjhdzx                                # re-link to prod

# 6. Final commit (if lint/test fixes needed)

# 7. Update PROGRESS.md
```
