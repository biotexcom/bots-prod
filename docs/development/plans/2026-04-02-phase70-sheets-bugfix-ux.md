# Phase 70: Google Sheets Bugfix + UX — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move all Google Sheets operations (spreadsheet creation, sharing, header, row append) to background tasks so the disposition handler returns instantly, fix the race condition between header and data rows, and add a "Таблица создана" notification on first creation.

**Architecture:** `SheetsReportService.report()` collects all data synchronously (while REQUEST scope and `_lang_var` are alive), then launches ONE sequential background task via `asyncio.create_task()`. First disposition: create → save sid → share → header → append (under `asyncio.Lock` per telegram_id). Subsequent: just append. Handler passes a `notify: Callable[[str], Awaitable[None]] | None` callback for Telegram notifications — service never imports aiogram.

**Tech Stack:** asyncio (Lock, create_task), structlog, gspread, stamina, aiogram (handler only)

---

### Task 1: Add `sheets_created()` template + update DispositionReporter protocol

**Files:**
- Modify: `call_bot/features/trainee/templates/disposition.py`
- Modify: `call_bot/services/protocols.py`

- [ ] **Step 1: Add template method**

In `call_bot/features/trainee/templates/disposition.py`, add after the `no_email_alert()` method:

```python
@staticmethod
def sheets_created() -> str:
    return _t(ru="📊 Таблица создана", uz="📊 Jadval yaratildi")
```

- [ ] **Step 2: Update DispositionReporter protocol**

In `call_bot/services/protocols.py`, update the `DispositionReporter` protocol. Add the import at the top:

```python
from collections.abc import Awaitable, Callable
```

Update the protocol method signature:

```python
@runtime_checkable
class DispositionReporter(Protocol):
    """After disposition — write result row to Google Sheets."""

    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
        notify: Callable[[str], Awaitable[None]] | None = None,
    ) -> None: ...
```

- [ ] **Step 3: Run type check**

Run: `python -m mypy call_bot/services/protocols.py call_bot/features/trainee/templates/disposition.py --no-error-summary`
Expected: no new errors (existing type stubs may show unrelated warnings)

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/templates/disposition.py call_bot/services/protocols.py
git commit -m "feat(sheets): add sheets_created template + notify param to DispositionReporter"
```

---

### Task 2: Rewrite SheetsReportService — background-only operations

**Files:**
- Modify: `call_bot/services/sheets_report_service.py`

This is the main change. The entire `report()` method is rewritten. All Sheets API calls move into background tasks. First-disposition creation is sequential inside `asyncio.Lock`.

- [ ] **Step 1: Write failing test — first disposition runs in background**

In `tests/call_bot/services/test_sheets_report_service.py`, add this test to `TestSheetsReportServiceReport`:

```python
async def test_first_disposition_does_not_await_create(
    self,
    service,
    mock_deps,
    contact,
    call_state,
    settings,
):
    """report() returns immediately — create_spreadsheet runs in background."""
    manager = AsyncMock()
    manager.email = "trainee@test.com"
    manager.name = "Trainee"
    manager.spreadsheet_id = None
    manager.id = 5
    mock_deps.manager_reader.get_by_telegram_id.return_value = manager
    mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

    await service.report(123, contact, call_state, "wants_program")

    # create_spreadsheet NOT called yet (runs in background task)
    mock_deps.sheets.create_spreadsheet.assert_not_awaited()

    # Drain background tasks
    await asyncio.gather(
        *asyncio.all_tasks() - {asyncio.current_task()},
        return_exceptions=True,
    )

    # NOW it was called
    mock_deps.sheets.create_spreadsheet.assert_awaited_once()
```

- [ ] **Step 2: Write failing test — sequential order in background task**

```python
async def test_first_disposition_sequential_order(
    self,
    service,
    mock_deps,
    contact,
    call_state,
    settings,
):
    """Background task runs: create → save → share → header → append."""
    manager = AsyncMock()
    manager.email = "trainee@test.com"
    manager.name = "Trainee"
    manager.spreadsheet_id = None
    manager.id = 5
    mock_deps.manager_reader.get_by_telegram_id.side_effect = [
        manager,  # initial call in report()
        manager,  # re-check inside lock
    ]
    mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

    call_order: list[str] = []
    mock_deps.sheets.create_spreadsheet.side_effect = (
        lambda *a, **kw: call_order.append("create") or "sheet_abc"
    )
    mock_deps.sheets.share.side_effect = lambda *a, **kw: call_order.append("share")
    mock_deps.sheets.setup_header.side_effect = (
        lambda *a, **kw: call_order.append("header")
    )
    mock_deps.sheets.append_row.side_effect = (
        lambda *a, **kw: call_order.append("append")
    )
    mock_deps.manager_writer.update_spreadsheet_id.side_effect = (
        lambda *a, **kw: call_order.append("save_sid")
    )

    await service.report(123, contact, call_state, "wants_program")
    await asyncio.gather(
        *asyncio.all_tasks() - {asyncio.current_task()},
        return_exceptions=True,
    )

    assert call_order[0] == "create"
    assert call_order[1] == "save_sid"
    assert "header" in call_order
    assert "append" in call_order
    # header BEFORE append
    assert call_order.index("header") < call_order.index("append")
```

- [ ] **Step 3: Write failing test — notify callback called on first creation**

```python
async def test_first_disposition_calls_notify(
    self,
    service,
    mock_deps,
    contact,
    call_state,
    settings,
):
    """Background task calls notify after successful creation."""
    manager = AsyncMock()
    manager.email = "trainee@test.com"
    manager.name = "Trainee"
    manager.spreadsheet_id = None
    manager.id = 5
    mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
    mock_deps.sheets.create_spreadsheet.return_value = "sheet_abc"

    notify = AsyncMock()

    await service.report(
        123, contact, call_state, "wants_program", notify=notify,
    )
    await asyncio.gather(
        *asyncio.all_tasks() - {asyncio.current_task()},
        return_exceptions=True,
    )

    notify.assert_awaited_once()
```

- [ ] **Step 4: Write failing test — existing spreadsheet, no notify**

```python
async def test_existing_spreadsheet_no_notify(
    self,
    service,
    mock_deps,
    contact,
    call_state,
):
    """Existing spreadsheet — append only, no notify."""
    manager = AsyncMock()
    manager.email = "trainee@test.com"
    manager.spreadsheet_id = "existing_id"
    manager.id = 5
    mock_deps.manager_reader.get_by_telegram_id.return_value = manager

    notify = AsyncMock()

    await service.report(
        123, contact, call_state, "wants_program", notify=notify,
    )
    await asyncio.gather(
        *asyncio.all_tasks() - {asyncio.current_task()},
        return_exceptions=True,
    )

    notify.assert_not_awaited()
    mock_deps.sheets.append_row.assert_awaited_once()
```

- [ ] **Step 5: Write failing test — sheets error in background logged**

```python
async def test_background_sheets_error_logged(
    self,
    service,
    mock_deps,
    contact,
    call_state,
    settings,
):
    """Sheets API error in background → logged, not raised."""
    manager = AsyncMock()
    manager.email = "trainee@test.com"
    manager.name = "Trainee"
    manager.spreadsheet_id = None
    manager.id = 5
    mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
    mock_deps.sheets.create_spreadsheet.side_effect = ConnectionError("timeout")

    # Should NOT raise — error is in background task
    await service.report(123, contact, call_state, "wants_program")
    await asyncio.gather(
        *asyncio.all_tasks() - {asyncio.current_task()},
        return_exceptions=True,
    )

    # create was attempted
    mock_deps.sheets.create_spreadsheet.assert_awaited_once()
    # append was NOT called (create failed)
    mock_deps.sheets.append_row.assert_not_awaited()
```

- [ ] **Step 6: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py -v`
Expected: new tests FAIL (old behavior: create is awaited synchronously)

- [ ] **Step 7: Implement new report() method**

Replace the entire `report()` method in `call_bot/services/sheets_report_service.py`:

```python
"""SheetsReportService — Google Sheets disposition sync."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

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
_creation_locks: dict[int, asyncio.Lock] = {}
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
        notify: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        """Write row to Sheets. Raises NoEmailError if email not set.

        All Sheets API calls run in a background task — handler returns
        immediately.  First disposition creates the spreadsheet under
        ``asyncio.Lock`` to prevent double creation.
        """
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)

        if manager is None or not manager.email:
            raise NoEmailError(
                manager_id=manager.id if manager else 0,
            )

        # Build row while REQUEST scope alive + _lang_var set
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
            self._schedule_create_and_append(
                telegram_id=telegram_id,
                manager_id=manager.id,
                email=manager.email,
                manager_name=manager.name,
                row=row,
                notify=notify,
            )
        else:
            self._schedule_append(sid, contact.id, row)

    def _schedule_append(
        self, sid: str, contact_id: int, row: list[str],
    ) -> None:
        """Fire-and-forget: append row to existing spreadsheet."""
        task = asyncio.create_task(
            self._sheets.append_row(sid, row),
            name=f"sheets-{contact_id}",
        )
        _pending.add(task)
        task.add_done_callback(_pending.discard)

    def _schedule_create_and_append(
        self,
        *,
        telegram_id: int,
        manager_id: int,
        email: str,
        manager_name: str,
        row: list[str],
        notify: Callable[[str], Awaitable[None]] | None,
    ) -> None:
        """Fire-and-forget: create spreadsheet → share → header → append."""
        # Capture APP-scoped refs + primitives for the closure
        sheets = self._sheets
        mgr_reader = self._manager_reader
        mgr_writer = self._manager_writer
        owner_email = self._settings.sheets_manager_email
        folder_id = self._settings.sheets_folder_id
        title = spreadsheet_title(manager_name)
        hdr = headers()

        async def _task() -> None:
            lock = _creation_locks.setdefault(telegram_id, asyncio.Lock())
            async with lock:
                try:
                    # Re-check: another task may have created while waiting
                    fresh = await mgr_reader.get_by_telegram_id(telegram_id)
                    if fresh and fresh.spreadsheet_id:
                        await sheets.append_row(fresh.spreadsheet_id, row)
                        return

                    new_sid = await sheets.create_spreadsheet(
                        title, folder_id=folder_id,
                    )
                    await mgr_writer.update_spreadsheet_id(manager_id, new_sid)
                    logger.info(
                        "sheets_created_for_manager",
                        manager_id=manager_id,
                        spreadsheet_id=new_sid,
                    )
                    await sheets.share(new_sid, email, "reader")
                    if owner_email:
                        await sheets.share(new_sid, owner_email, "reader")
                    await sheets.setup_header(new_sid, hdr)
                    await sheets.append_row(new_sid, row)

                    if notify:
                        try:
                            await notify(DispositionTemplates.sheets_created())
                        except Exception:
                            logger.warning(
                                "sheets_notify_failed", manager_id=manager_id,
                            )
                except _SHEETS_RETRY_ON:
                    logger.exception(
                        "sheets_create_failed", manager_id=manager_id,
                    )
                finally:
                    _creation_locks.pop(telegram_id, None)

        task = asyncio.create_task(
            _task(), name=f"sheets-create-{telegram_id}",
        )
        _pending.add(task)
        task.add_done_callback(_pending.discard)
```

- [ ] **Step 8: Run tests to verify they pass**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py -v`
Expected: all tests PASS

- [ ] **Step 9: Update existing tests that may break**

The existing tests `test_creates_spreadsheet_on_first_call` and `test_shares_with_owner_email` need their `manager_reader.get_by_telegram_id` to return the manager twice (initial call + re-check inside lock). Update `side_effect` from `return_value` to `side_effect=[manager, manager]`. The rest of the test logic (drain tasks + assertions) stays the same.

- [ ] **Step 10: Run full test suite**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py -v`
Expected: all tests PASS

- [ ] **Step 11: Commit**

```bash
git add call_bot/services/sheets_report_service.py tests/call_bot/services/test_sheets_report_service.py
git commit -m "feat(sheets): move all Sheets ops to background tasks, fix header/data race"
```

---

### Task 3: Update disposition handler — pass notify callback

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`

- [ ] **Step 1: Update handler to create notify callback and pass it**

In `call_bot/features/trainee/handlers/disposition.py`, add import:

```python
from libs.common.schedule_delete import schedule_delete
```

Inside `on_disposition`, after the `sheets_reporter.report()` call, replace:

```python
        try:
            await sheets_reporter.report(
                telegram_id=telegram_id,
                contact=data.contact,
                call_state=data.call_state,
                disposition=disposition,
            )
        except NoEmailError:
            await callback.answer(
                DispositionTemplates.no_email_alert(),
                show_alert=False,
            )
            logger.error("sheets_no_email", telegram_id=telegram_id)
```

With:

```python
        bot = callback.bot

        async def _notify(text: str) -> None:
            assert bot is not None
            msg = await bot.send_message(telegram_id, text)
            schedule_delete(bot, telegram_id, [msg.message_id], delay=3.0)

        try:
            await sheets_reporter.report(
                telegram_id=telegram_id,
                contact=data.contact,
                call_state=data.call_state,
                disposition=disposition,
                notify=_notify,
            )
        except NoEmailError:
            await callback.answer(
                DispositionTemplates.no_email_alert(),
                show_alert=False,
            )
            logger.error("sheets_no_email", telegram_id=telegram_id)
```

- [ ] **Step 2: Run type check**

Run: `python -m mypy call_bot/features/trainee/handlers/disposition.py --no-error-summary`
Expected: no new errors

- [ ] **Step 3: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py
git commit -m "feat(sheets): pass notify callback from disposition handler"
```

---

### Task 4: Update rules and spec docs

**Files:**
- Modify: `.claude/rules/handlers.md` (rule #21)
- Modify: `docs/call/trainee/sheets-sync.md`

- [ ] **Step 1: Update handlers.md rule #21**

Replace rule #21 in `.claude/rules/handlers.md`:

```
21. **Disposition sheets sync** — after `apply_disposition()`, handler resolves manager + builds row from primitives (while REQUEST scope alive). Spreadsheet creation = await (one-time, uses REQUEST-scoped `ManagerSpreadsheetWriter`). Row append = `create_task` fire-and-forget (only APP-scoped `GoogleSheetsClient`). `_pending: set[Task]` for GC protection. No email → popup + error log. Sheets API down → error/warning log, disposition still saved in DB
```

With:

```
21. **Disposition sheets sync** — after `apply_disposition()`, service resolves manager + builds row (while REQUEST scope + `_lang_var` alive). ALL Sheets ops run in background `create_task`: first disposition → `asyncio.Lock` per telegram_id → create → save sid → share → header → append → notify "Таблица создана" (via handler callback). Subsequent → append only (silent). `_pending: set[Task]` for GC protection. Handler passes `notify: Callable[[str], Awaitable[None]]` (sends message + schedule_delete). No email → popup + error log. Sheets API down → error/warning log, disposition still saved in DB
```

- [ ] **Step 2: Update sheets-sync.md spec**

In `docs/call/trainee/sheets-sync.md`, update the "Первый disposition" section under "## Флоу":

Replace:

```
### Первый disposition (таблицы ещё нет)
1. Девушка нажала disposition кнопку
2. Disposition применяется в БД (основное, ждём)
3. Проверяем spreadsheet_id — пусто
4. Проверяем email — если нет → popup "Нет email" + error в топик → return
5. Создать таблицу → spreadsheet_id
6. Share девушке (reader)
7. Share менеджеру (reader, если email настроен)
8. Записать шапку (row 1, freeze, bold)
9. Сохранить spreadsheet_id в БД
10. Append row с данными
11. Рендер карточки (не ждём Sheets)
```

With:

```
### Первый disposition (таблицы ещё нет)
1. Девушка нажала disposition кнопку
2. Disposition применяется в БД (основное, ждём)
3. Проверяем spreadsheet_id — пусто
4. Проверяем email — если нет → popup "Нет email" + error в топик → return
5. Собираем данные для строки (пока REQUEST scope жив)
6. Запускаем background task (handler возвращается мгновенно)
7. Рендер карточки (параллельно с background)
8. Background task (последовательно, под asyncio.Lock по telegram_id):
   a. Re-check spreadsheet_id (другой task мог создать)
   b. Создать таблицу → spreadsheet_id
   c. Сохранить spreadsheet_id в БД
   d. Share девушке (reader)
   e. Share менеджеру (reader, если email настроен)
   f. Записать шапку (row 1, freeze, bold)
   g. Append row с данными
   h. Уведомление "📊 Таблица создана" (сообщение, удаляется через 3 сек)
```

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/handlers.md docs/call/trainee/sheets-sync.md
git commit -m "docs: update handlers rule #21 + sheets-sync spec for Phase 70"
```

---

## Self-Review Checklist

**Spec coverage:**
- [x] Background spreadsheet creation (items 1-2 from Phase 70 description)
- [x] Race condition header vs data fix (sequential in one task)
- [x] Notification "Таблица создана" (notify callback)
- [x] No notification for "Запись добавлена" (user decision: silent)
- [x] Rules update: handlers.md #21
- [x] Spec update: sheets-sync.md

**Placeholder scan:** No TBD, TODO, or vague instructions. All code shown in full.

**Type consistency:** `notify: Callable[[str], Awaitable[None]] | None` — same signature in protocol, service, and handler. `_SHEETS_RETRY_ON` tuple reused from existing code.

**Error handling:** `NoEmailError` still raised synchronously (before background task). Sheets API errors caught by `except _SHEETS_RETRY_ON` inside background task → `logger.exception()` → TelegramErrorHandler sends to error topic. Notify failure caught by `except Exception` → `logger.warning()` (non-critical).

**Try-except scope:** Only Sheets API calls in try block. `notify()` has its own separate try/except to avoid notify failure blocking the sheets operations.
