# Phase 64: Google Sheets — Disposition → Table Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After disposition, fire-and-forget append a row to the trainee's personal Google Sheets spreadsheet with contact data + call result + disposition.

**Architecture:** `GoogleSheetsClient` (gspread + `to_thread`) in libs/ (APP scope). `SheetsSyncService` in call_bot/services/ (REQUEST scope). Handler creates fire-and-forget `asyncio.create_task` after disposition is applied to DB. Spreadsheet auto-created on first disposition, shared with trainee (reader) and manager (reader). Service Account owns all spreadsheets.

**Tech Stack:** Python 3.13, gspread, asyncio.to_thread, stamina retry, Dishka DI

**Spec:** `docs/call/trainee/call-status-sheets.md`

---

## File Map

### New files

| File | Responsibility |
|------|---------------|
| `libs/google_sheets.py` | `GoogleSheetsClient` — gspread wrapper with `to_thread`. APP scope |
| `call_bot/services/sheets_service.py` | `SheetsSyncService` — create spreadsheet, setup header, append row |
| `call_bot/services/protocols.py` | +`SheetsSyncer` protocol |
| `call_bot/providers/sheets.py` | DI: SheetsSyncService → SheetsSyncer |
| `libs/providers/google_sheets.py` | DI: GoogleSheetsClient (APP scope) |
| `call_bot/features/trainee/templates/sheets.py` | Column headers RU/UZ, spreadsheet title template |
| `supabase/migrations/YYYYMMDD_managers_spreadsheet_id.sql` | managers +spreadsheet_id |
| `db/migrations/libs/managers_spreadsheet_id.sql` | Documentation copy |
| `tests/libs/test_google_sheets.py` | GoogleSheetsClient unit tests (mocked gspread) |
| `tests/call_bot/services/test_sheets_service.py` | SheetsSyncService unit tests |

### Modified files

| File | What changes |
|------|-------------|
| `libs/config.py` | CallBotConfig: +google_credentials_path, +sheets_manager_email |
| `libs/models/manager.py` | Manager: +spreadsheet_id field |
| `libs/repositories/manager_repo.py` | +update_spreadsheet_id() method |
| `libs/repositories/protocols.py` | +ManagerSpreadsheetWriter protocol |
| `libs/providers/__init__.py` | Add GoogleSheetsProvider to get_libs_providers() |
| `libs/providers/manager.py` | Add ManagerSpreadsheetWriter to AnyOf |
| `call_bot/features/trainee/handlers/disposition.py` | +fire-and-forget sheets sync after apply_disposition |

---

## Task 1: Settings + Manager model + SQL migration

**Files:**
- Modify: `libs/config.py`
- Modify: `libs/models/manager.py`
- Create: `supabase/migrations/YYYYMMDD_managers_spreadsheet_id.sql`
- Create: `db/migrations/libs/managers_spreadsheet_id.sql`

- [ ] **Step 1: Add settings fields**

In `libs/config.py`, add to `CallBotConfig`:

```python
    # Google Sheets
    google_credentials_path: str = ""
    sheets_manager_email: str = ""
```

- [ ] **Step 2: Add spreadsheet_id to Manager model**

In `libs/models/manager.py`, add field after `created_at`:

```python
    spreadsheet_id: str | None = None
```

- [ ] **Step 3: Write SQL migration**

Run: `supabase migration new managers_spreadsheet_id`

SQL:
```sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS spreadsheet_id text;
```

Copy to `db/migrations/libs/managers_spreadsheet_id.sql`.

- [ ] **Step 4: Run tests**

Run: `pytest tests/libs/models/ tests/call_bot/models/ -x -v`

- [ ] **Step 5: Commit**

```
feat(phase64): Settings +sheets fields, Manager +spreadsheet_id, migration
```

---

## Task 2: Manager repo — update_spreadsheet_id + protocol

**Files:**
- Modify: `libs/repositories/manager_repo.py`
- Modify: `libs/repositories/protocols.py`
- Modify: `libs/providers/manager.py`

- [ ] **Step 1: Add ManagerSpreadsheetWriter protocol**

In `libs/repositories/protocols.py`:

```python
@runtime_checkable
class ManagerSpreadsheetWriter(Protocol):
    """SheetsSyncService — save spreadsheet_id after creation."""

    async def update_spreadsheet_id(self, manager_id: int, spreadsheet_id: str) -> None: ...
```

- [ ] **Step 2: Implement in ManagerRepository**

In `libs/repositories/manager_repo.py`:

```python
@_RETRY
async def update_spreadsheet_id(self, manager_id: int, spreadsheet_id: str) -> None:
    """Save spreadsheet_id for a manager."""
    await (
        self._client.table("managers")
        .update({"spreadsheet_id": spreadsheet_id})
        .eq("id", manager_id)
        .execute()
    )
    logger.info("manager_spreadsheet_updated", manager_id=manager_id)
```

- [ ] **Step 3: Add to ManagerProvider AnyOf**

In `libs/providers/manager.py`, add `ManagerSpreadsheetWriter` to imports and to the `AnyOf` type union.

- [ ] **Step 4: Run tests**

Run: `pytest tests/libs/ -x -v`

- [ ] **Step 5: Commit**

```
feat(phase64): ManagerSpreadsheetWriter protocol + repo method
```

---

## Task 3: GoogleSheetsClient

**Files:**
- Create: `libs/google_sheets.py`
- Create: `libs/providers/google_sheets.py`
- Modify: `libs/providers/__init__.py`
- Test: `tests/libs/test_google_sheets.py`

- [ ] **Step 1: Write GoogleSheetsClient tests**

```python
# tests/libs/test_google_sheets.py
"""Unit tests for GoogleSheetsClient (mocked gspread)."""

from unittest.mock import MagicMock, patch

import pytest

from libs.google_sheets import GoogleSheetsClient


@pytest.fixture
def mock_gc() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(mock_gc: MagicMock) -> GoogleSheetsClient:
    with patch("libs.google_sheets.gspread") as mock_gspread:
        mock_gspread.service_account.return_value = mock_gc
        return GoogleSheetsClient("/fake/path.json")


class TestGoogleSheetsClient:
    async def test_create_spreadsheet(self, client: GoogleSheetsClient, mock_gc: MagicMock) -> None:
        mock_sh = MagicMock()
        mock_sh.id = "sheet_123"
        mock_gc.create.return_value = mock_sh
        result = await client.create_spreadsheet("Test")
        assert result == "sheet_123"

    async def test_share(self, client: GoogleSheetsClient, mock_gc: MagicMock) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.share("sheet_123", "test@gmail.com", "reader")
        mock_sh.share.assert_called_once_with("test@gmail.com", perm_type="user", role="reader")

    async def test_append_row(self, client: GoogleSheetsClient, mock_gc: MagicMock) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.append_row("sheet_123", ["a", "b", "c"])
        mock_sh.sheet1.append_row.assert_called_once()

    async def test_setup_header(self, client: GoogleSheetsClient, mock_gc: MagicMock) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header("sheet_123", ["Col1", "Col2"])
        mock_sh.sheet1.append_row.assert_called_once()
        mock_sh.sheet1.freeze.assert_called_once_with(rows=1)
        mock_sh.sheet1.format.assert_called_once()
```

- [ ] **Step 2: Implement GoogleSheetsClient**

```python
# libs/google_sheets.py
"""Google Sheets client — gspread + asyncio.to_thread wrapper."""

import asyncio

import gspread
import structlog

logger = structlog.get_logger(__name__)


class GoogleSheetsClient:
    """Async wrapper over sync gspread. APP scope — one instance shared."""

    __slots__ = ("_gc",)

    def __init__(self, credentials_path: str) -> None:
        self._gc = gspread.service_account(filename=credentials_path)
        logger.info("google_sheets_client_initialized")

    async def create_spreadsheet(self, title: str) -> str:
        """Create new spreadsheet, return spreadsheet_id."""
        sh = await asyncio.to_thread(self._gc.create, title)
        logger.info("spreadsheet_created", spreadsheet_id=sh.id, title=title)
        return sh.id

    async def share(self, spreadsheet_id: str, email: str, role: str) -> None:
        """Share spreadsheet with email (reader/writer/owner)."""
        sh = await asyncio.to_thread(self._gc.open_by_key, spreadsheet_id)
        await asyncio.to_thread(sh.share, email, perm_type="user", role=role)
        logger.debug("spreadsheet_shared", spreadsheet_id=spreadsheet_id, email=email, role=role)

    async def setup_header(self, spreadsheet_id: str, headers: list[str]) -> None:
        """Write header row, freeze it, bold it."""
        sh = await asyncio.to_thread(self._gc.open_by_key, spreadsheet_id)
        ws = sh.sheet1
        await asyncio.to_thread(ws.append_row, headers, value_input_option="RAW")
        await asyncio.to_thread(ws.freeze, rows=1)
        await asyncio.to_thread(
            ws.format, "1:1", {"textFormat": {"bold": True}},
        )
        logger.debug("spreadsheet_header_setup", spreadsheet_id=spreadsheet_id)

    async def append_row(self, spreadsheet_id: str, row: list[str]) -> None:
        """Append data row to first sheet."""
        sh = await asyncio.to_thread(self._gc.open_by_key, spreadsheet_id)
        ws = sh.sheet1
        await asyncio.to_thread(ws.append_row, row, value_input_option="RAW")
        logger.debug("spreadsheet_row_appended", spreadsheet_id=spreadsheet_id)
```

- [ ] **Step 3: Create GoogleSheetsProvider**

```python
# libs/providers/google_sheets.py
"""DI provider for GoogleSheetsClient."""

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient


class GoogleSheetsProvider(Provider):
    @provide(scope=Scope.APP)
    def google_sheets_client(self, settings: Settings) -> GoogleSheetsClient:
        """Create GoogleSheetsClient from service account credentials."""
        return GoogleSheetsClient(settings.call.google_credentials_path)
```

- [ ] **Step 4: Register in get_libs_providers()**

In `libs/providers/__init__.py`, add import and include `GoogleSheetsProvider()` in the returned list.

- [ ] **Step 5: Run tests**

Run: `pytest tests/libs/test_google_sheets.py -x -v`

- [ ] **Step 6: Commit**

```
feat(phase64): GoogleSheetsClient — gspread + to_thread wrapper
```

---

## Task 4: Sheets templates (column headers RU/UZ)

**Files:**
- Create: `call_bot/features/trainee/templates/sheets.py`
- Modify: `call_bot/features/trainee/templates/__init__.py`

- [ ] **Step 1: Create SheetsTemplates**

```python
# call_bot/features/trainee/templates/sheets.py
"""Google Sheets templates — column headers and spreadsheet title."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class SheetsTemplates:
    """Templates for Google Sheets integration."""

    @staticmethod
    def spreadsheet_title(pseudonym: str) -> str:
        return _t(
            ru=f"Звонки — {pseudonym}",
            uz=f"Qo'ng'iroqlar — {pseudonym}",
        )

    @staticmethod
    def headers() -> list[str]:
        return [
            _t(ru="Дата", uz="Sana"),
            _t(ru="Время", uz="Vaqt"),
            _t(ru="Телефон", uz="Telefon"),
            _t(ru="Имя", uz="Ism"),
            _t(ru="Город", uz="Shahar"),
            _t(ru="Возраст", uz="Yosh"),
            _t(ru="Рост", uz="Bo'y"),
            _t(ru="Вес", uz="Vazn"),
            _t(ru="Дети", uz="Bolalar"),
            _t(ru="Кесарево", uz="Kesarevo"),
            _t(ru="Группа крови", uz="Qon guruhi"),
            _t(ru="Решение", uz="Qaror"),
            _t(ru="Длительность (сек)", uz="Davomiylik (sek)"),
            _t(ru="Unitalk код", uz="Unitalk kod"),
            _t(ru="Unitalk текст", uz="Unitalk matn"),
        ]

    @staticmethod
    def no_email_alert() -> str:
        return _t(
            ru="⚠️ Нет email — таблица не создана. Обратитесь к менеджеру",
            uz="⚠️ Email yo'q — jadval yaratilmadi. Menejerga murojaat qiling",
        )
```

- [ ] **Step 2: Re-export in templates __init__.py**

Add `SheetsTemplates` to imports and `__all__`.

- [ ] **Step 3: Commit**

```
feat(phase64): SheetsTemplates — column headers RU/UZ + spreadsheet title
```

---

## Task 5: SheetsSyncService

**Files:**
- Modify: `call_bot/services/protocols.py` (+SheetsSyncer)
- Create: `call_bot/services/sheets_service.py`
- Test: `tests/call_bot/services/test_sheets_service.py`

- [ ] **Step 1: Add SheetsSyncer protocol**

In `call_bot/services/protocols.py`:

```python
@runtime_checkable
class SheetsSyncer(Protocol):
    """Disposition handler — sync disposition to Google Sheets."""

    async def sync_disposition(
        self,
        contact: Contact,
        disposition: str,
        unitalk_state: str,
        cause: int | None,
        seconds_talk: int,
        telegram_id: int,
    ) -> None: ...
```

Add `Contact` to `TYPE_CHECKING` imports.

- [ ] **Step 2: Write service tests**

```python
# tests/call_bot/services/test_sheets_service.py
"""Unit tests for SheetsSyncService."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from call_bot.models.contact import Contact
from call_bot.services.sheets_service import SheetsSyncService
from libs.models.manager import Manager
from libs.models.enums import ManagerRole


def _make_manager(*, email: str | None = "test@gmail.com", spreadsheet_id: str | None = None) -> Manager:
    return Manager(
        id=1, telegram_id=100, name="Maria", real_name=None,
        email=email, password=None, sip_line=None,
        role=ManagerRole.TRAINEE, is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        spreadsheet_id=spreadsheet_id,
    )


def _make_contact() -> Contact:
    now = datetime.now(tz=UTC)
    return Contact(
        id=1, phone="+998901234567", name="Ivanova",
        city="Tashkent", age=28, height=168, weight=55,
        children_count=1, created_at=now, updated_at=now,
    )


@pytest.fixture
def mock_sheets() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_manager_reader() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_manager_writer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(mock_sheets, mock_manager_reader, mock_manager_writer) -> SheetsSyncService:
    return SheetsSyncService(
        sheets=mock_sheets,
        manager_reader=mock_manager_reader,
        manager_writer=mock_manager_writer,
        manager_email="owner@gmail.com",
    )


class TestSyncDisposition:
    async def test_creates_spreadsheet_on_first_call(
        self, service, mock_sheets, mock_manager_reader, mock_manager_writer,
    ) -> None:
        mock_manager_reader.get_by_telegram_id.return_value = _make_manager(spreadsheet_id=None)
        mock_sheets.create_spreadsheet.return_value = "new_sheet_id"
        await service.sync_disposition(
            contact=_make_contact(), disposition="no_answer",
            unitalk_state="NOANSWER", cause=16, seconds_talk=0, telegram_id=100,
        )
        mock_sheets.create_spreadsheet.assert_called_once()
        mock_sheets.share.assert_called()
        mock_sheets.setup_header.assert_called_once()
        mock_manager_writer.update_spreadsheet_id.assert_called_once_with(1, "new_sheet_id")
        mock_sheets.append_row.assert_called_once()

    async def test_appends_to_existing_spreadsheet(
        self, service, mock_sheets, mock_manager_reader,
    ) -> None:
        mock_manager_reader.get_by_telegram_id.return_value = _make_manager(spreadsheet_id="existing_id")
        await service.sync_disposition(
            contact=_make_contact(), disposition="wants_program",
            unitalk_state="ANSWER", cause=16, seconds_talk=42, telegram_id=100,
        )
        mock_sheets.create_spreadsheet.assert_not_called()
        mock_sheets.append_row.assert_called_once()

    async def test_skips_if_no_email(
        self, service, mock_sheets, mock_manager_reader,
    ) -> None:
        mock_manager_reader.get_by_telegram_id.return_value = _make_manager(email=None)
        await service.sync_disposition(
            contact=_make_contact(), disposition="no_answer",
            unitalk_state="NOANSWER", cause=16, seconds_talk=0, telegram_id=100,
        )
        mock_sheets.create_spreadsheet.assert_not_called()
        mock_sheets.append_row.assert_not_called()

    async def test_row_has_15_columns(
        self, service, mock_sheets, mock_manager_reader,
    ) -> None:
        mock_manager_reader.get_by_telegram_id.return_value = _make_manager(spreadsheet_id="id")
        await service.sync_disposition(
            contact=_make_contact(), disposition="no_answer",
            unitalk_state="NOANSWER", cause=16, seconds_talk=0, telegram_id=100,
        )
        row = mock_sheets.append_row.call_args.args[1]
        assert len(row) == 15
```

- [ ] **Step 3: Implement SheetsSyncService**

```python
# call_bot/services/sheets_service.py
"""Sheets sync service — write disposition rows to Google Sheets."""

from datetime import datetime, timezone

import stamina
import structlog

from call_bot.features.trainee.templates import ContactCardTemplates, DispositionTemplates
from call_bot.features.trainee.templates.sheets import SheetsTemplates
from call_bot.models.contact import Contact
from libs.google_sheets import GoogleSheetsClient
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter

logger = structlog.get_logger(__name__)


class SheetsSyncService:
    """Syncs disposition data to trainee's Google Sheets spreadsheet."""

    __slots__ = ("_manager_email", "_manager_reader", "_manager_writer", "_sheets")

    def __init__(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        manager_email: str,
    ) -> None:
        self._sheets = sheets
        self._manager_reader = manager_reader
        self._manager_writer = manager_writer
        self._manager_email = manager_email

    async def sync_disposition(
        self,
        contact: Contact,
        disposition: str,
        unitalk_state: str,
        cause: int | None,
        seconds_talk: int,
        telegram_id: int,
    ) -> None:
        """Sync disposition to Google Sheets. Fire-and-forget safe."""
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)
        if not manager:
            logger.warning("sheets_manager_not_found", telegram_id=telegram_id)
            return

        if not manager.email:
            logger.error("sheets_no_email", telegram_id=telegram_id, manager_id=manager.id)
            return

        spreadsheet_id = manager.spreadsheet_id

        # Create spreadsheet on first disposition
        if not spreadsheet_id:
            spreadsheet_id = await self._create_spreadsheet(manager.name, manager.email, manager.id)
            if not spreadsheet_id:
                return  # creation failed, logged inside

        # Append row
        row = self._build_row(contact, disposition, unitalk_state, cause, seconds_talk)
        try:
            await stamina.retry(
                self._sheets.append_row,
                on=(ConnectionError, TimeoutError, Exception),
                attempts=3,
                timeout=15,
            )(spreadsheet_id, row)
        except Exception:
            logger.warning("sheets_append_failed", spreadsheet_id=spreadsheet_id, contact_id=contact.id)

    async def _create_spreadsheet(self, pseudonym: str, email: str, manager_id: int) -> str | None:
        """Create spreadsheet, share, setup header. Returns spreadsheet_id or None."""
        try:
            title = SheetsTemplates.spreadsheet_title(pseudonym)
            spreadsheet_id = await stamina.retry(
                self._sheets.create_spreadsheet,
                on=(ConnectionError, TimeoutError, Exception),
                attempts=3,
                timeout=30,
            )(title)

            await self._sheets.share(spreadsheet_id, email, "reader")
            if self._manager_email:
                await self._sheets.share(spreadsheet_id, self._manager_email, "reader")
            await self._sheets.setup_header(spreadsheet_id, SheetsTemplates.headers())
            await self._manager_writer.update_spreadsheet_id(manager_id, spreadsheet_id)

            logger.info("sheets_spreadsheet_created", spreadsheet_id=spreadsheet_id, manager_id=manager_id)
            return spreadsheet_id
        except Exception:
            logger.error("sheets_create_failed", manager_id=manager_id)
            return None

    @staticmethod
    def _build_row(
        contact: Contact,
        disposition: str,
        unitalk_state: str,
        cause: int | None,
        seconds_talk: int,
    ) -> list[str]:
        """Build 15-column row for Google Sheets."""
        now = datetime.now(tz=timezone.utc)
        cause_str = str(cause) if cause is not None else ""
        unitalk_code = f"{unitalk_state}:{cause_str}" if cause is not None else unitalk_state

        return [
            now.strftime("%d.%m.%Y"),                           # 1. Дата
            now.strftime("%H:%M"),                               # 2. Время
            contact.phone,                                       # 3. Телефон
            contact.name or "",                                  # 4. Имя
            contact.city or "",                                  # 5. Город
            str(contact.age) if contact.age else "",             # 6. Возраст
            str(contact.height) if contact.height else "",       # 7. Рост
            str(contact.weight) if contact.weight else "",       # 8. Вес
            str(contact.children_count) if contact.children_count else "",  # 9. Дети
            str(contact.cesarean_count.value) if contact.cesarean_count else "",  # 10. Кесарево
            contact.blood_type or "",                            # 11. Группа крови
            DispositionTemplates.selected_text(disposition),     # 12. Решение
            str(seconds_talk),                                   # 13. Длительность
            unitalk_code,                                        # 14. Unitalk код
            ContactCardTemplates.call_result_text(               # 15. Unitalk текст
                unitalk_state=unitalk_state,
                seconds_talk=seconds_talk,
                cause=cause or 0,
            ),
        ]
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_sheets_service.py -x -v`

- [ ] **Step 5: Commit**

```
feat(phase64): SheetsSyncService — create spreadsheet + append disposition rows
```

---

## Task 6: Providers

**Files:**
- Create: `call_bot/providers/sheets.py`

- [ ] **Step 1: Create SheetsProvider**

```python
# call_bot/providers/sheets.py
"""DI provider for SheetsSyncService."""

from dishka import Provider, Scope, provide
from dishka.dependency_source import AnyOf

from call_bot.services.protocols import SheetsSyncer
from call_bot.services.sheets_service import SheetsSyncService
from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter


class SheetsProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def sheets_service(
        self,
        sheets: GoogleSheetsClient,
        manager_reader: ManagerAuthChecker,
        manager_writer: ManagerSpreadsheetWriter,
        settings: Settings,
    ) -> AnyOf[SheetsSyncService, SheetsSyncer]:
        return SheetsSyncService(
            sheets=sheets,
            manager_reader=manager_reader,
            manager_writer=manager_writer,
            manager_email=settings.call.sheets_manager_email,
        )
```

Auto-discovery via `call_bot/providers/__init__.py` — no changes needed.

- [ ] **Step 2: Run provider tests**

Run: `pytest tests/call_bot/providers/ -x -v`

- [ ] **Step 3: Commit**

```
feat(phase64): SheetsProvider — DI wiring for SheetsSyncService
```

---

## Task 7: Handler integration — fire-and-forget

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`

- [ ] **Step 1: Add sheets sync to disposition handler**

In `call_bot/features/trainee/handlers/disposition.py`:

Add at module level:
```python
import asyncio
from call_bot.features.trainee.templates.sheets import SheetsTemplates
from call_bot.services.protocols import SheetsSyncer
from libs.repositories.protocols import ManagerAuthChecker

_pending: set[asyncio.Task[None]] = set()
```

Add `sheets_syncer: FromDishka[SheetsSyncer]` and `manager_reader: FromDishka[ManagerAuthChecker]` to handler params.

After `apply_disposition()` and before `render_card()`, add:

```python
        # 2.5. Fire-and-forget: sync to Google Sheets
        manager = await manager_reader.get_by_telegram_id(telegram_id)
        if manager and not manager.email:
            await callback.answer(SheetsTemplates.no_email_alert(), show_alert=True)
        elif manager:
            task = asyncio.create_task(
                sheets_syncer.sync_disposition(
                    contact=data.contact,
                    disposition=disposition,
                    unitalk_state=state.result.value if state.result else "UNKNOWN",
                    cause=state.cause,
                    seconds_talk=state.seconds_talk,
                    telegram_id=telegram_id,
                ),
                name=f"sheets-{contact_id}",
            )
            _pending.add(task)
            task.add_done_callback(_pending.discard)
```

Note: `manager_reader` is already used in ManagerAccessMiddleware, but the handler doesn't receive it. We add it as a Dishka dependency. The extra DB call is cheap (stamina retry, cached connection pool).

- [ ] **Step 2: Run handler tests**

Run: `pytest tests/call_bot/features/trainee/ -x -v`
Existing tests should pass — SheetsSyncer is a new optional dependency. In test mocks, provide an AsyncMock for it.

- [ ] **Step 3: Update test mocks**

In `tests/call_bot/features/trainee/test_disposition_handler.py` and `tests/call_bot/scenarios/test_manager_flow.py`: add `SheetsSyncer` mock to MockHolder and _MockProvider.

- [ ] **Step 4: Run full test suite**

Run: `pytest tests/ -x -q`

- [ ] **Step 5: Commit**

```
feat(phase64): fire-and-forget sheets sync in disposition handler
```

---

## Task 8: Apply migration + final verification

- [ ] **Step 1: Apply to test DB**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

- [ ] **Step 2: Apply to prod DB**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
supabase db push --linked
```

- [ ] **Step 3: Install gspread**

```bash
pip install gspread
```

Add to `pyproject.toml` dependencies.

- [ ] **Step 4: Run full test suite**

Run: `pytest tests/ -x -q`

- [ ] **Step 5: Commit**

```
feat(phase64): apply migration + add gspread dependency
```

---

## Task 9: Post-implementation cycle

- [ ] **Step 1: /lint**
- [ ] **Step 2: /test**
- [ ] **Step 3: /commit**
- [ ] **Step 4: /progress**
- [ ] **Step 5: Update rules** — `project-structure.md`, `dependency-injection.md`

---

## Design Decisions

### 1. gspread + to_thread (not httpx + raw API)
gspread handles auth token refresh, API pagination, and error parsing. to_thread wraps each sync call without blocking event loop.

### 2. Fire-and-forget (not await)
Trainee doesn't care about Sheets write result. `create_task` + `_pending` set for GC protection. Same pattern as `schedule_delete`.

### 3. Email check in handler (not service)
The popup `callback.answer()` requires handler context. Service runs in fire-and-forget task — can't send popups. Handler checks email, shows alert if missing, only creates task if email exists.

### 4. stamina retry inside service (not on GoogleSheetsClient)
Client is a thin wrapper. Retry policy is business logic — service decides what to retry and what to give up on. Create failures → error to topic. Append failures → warning only.

### 5. GoogleSheetsClient in libs/ (not call_bot/)
Generic — could be used by visa_bot too. Provider in libs/providers/.

### 6. Spreadsheet creation lazy (not at add_trainee)
Create on first disposition, not when manager is registered. Avoids creating empty spreadsheets for trainees who never make calls.
