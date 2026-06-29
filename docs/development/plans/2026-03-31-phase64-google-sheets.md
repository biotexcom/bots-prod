# Phase 64: Google Sheets — Disposition → Table Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** After disposition, fire-and-forget append a row to the trainee's personal Google Sheets spreadsheet with contact data + call result + disposition.

**Architecture:** `GoogleSheetsClient` in `libs/google_sheets/client.py` (APP scope) wraps gspread with `to_thread`. `call_report.py` in same package builds rows from primitives. Handler resolves all data (manager, contact, templates) while REQUEST scope is alive, then passes primitives to APP-scoped `create_task`. No services, no protocols — client + functions.

**Tech Stack:** Python 3.13, gspread, asyncio.to_thread, stamina retry, Dishka DI

**Spec:** `docs/call/trainee/call-status-sheets.md`

---

## File Map

### New files

| File | Responsibility |
|------|---------------|
| `libs/google_sheets/__init__.py` | Re-export GoogleSheetsClient |
| `libs/google_sheets/client.py` | `GoogleSheetsClient` — gspread + to_thread. APP scope |
| `libs/google_sheets/call_report.py` | `build_row()`, `headers()`, `spreadsheet_title()` — row builder from primitives. No call_bot imports |
| `libs/providers/google_sheets.py` | DI: GoogleSheetsClient (APP scope, yield) |
| `supabase/migrations/YYYYMMDD_managers_spreadsheet_id.sql` | managers +spreadsheet_id |
| `db/migrations/libs/managers_spreadsheet_id.sql` | Documentation copy |
| `tests/libs/google_sheets/test_client.py` | GoogleSheetsClient unit tests (mocked gspread) |
| `tests/libs/google_sheets/test_call_report.py` | build_row + headers tests |

### Modified files

| File | What changes |
|------|-------------|
| `libs/config.py` | CallBotConfig: +google_credentials_path, +sheets_manager_email |
| `libs/models/manager.py` | Manager: +spreadsheet_id |
| `libs/repositories/manager_repo.py` | +update_spreadsheet_id() |
| `libs/repositories/protocols.py` | +ManagerSpreadsheetWriter |
| `libs/providers/__init__.py` | +GoogleSheetsProvider in get_libs_providers() |
| `libs/providers/manager.py` | +ManagerSpreadsheetWriter to AnyOf |
| `call_bot/features/trainee/handlers/disposition.py` | +fire-and-forget sheets sync (resolve data in handler, pass primitives to task) |
| `pyproject.toml` | +gspread dependency |

---

## Task 1: gspread dependency + Settings + Manager model + migration

**Files:**
- Modify: `pyproject.toml` — add `gspread` to dependencies
- Modify: `libs/config.py`
- Modify: `libs/models/manager.py`
- Create: migration

- [ ] **Step 1: Add gspread dependency**

```bash
pip install gspread
```

Add `"gspread"` to `[project.dependencies]` in `pyproject.toml`.

- [ ] **Step 2: Add settings fields**

In `libs/config.py`, add to `CallBotConfig`:

```python
    # Google Sheets
    google_credentials_path: str = ""
    sheets_manager_email: str = ""
```

- [ ] **Step 3: Add spreadsheet_id to Manager model**

In `libs/models/manager.py`, add field after `created_at`:

```python
    spreadsheet_id: str | None = None
```

- [ ] **Step 4: Write SQL migration**

Run: `supabase migration new managers_spreadsheet_id`

SQL:
```sql
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS spreadsheet_id text;
```

Copy to `db/migrations/libs/managers_spreadsheet_id.sql`.

- [ ] **Step 5: Run tests + commit**

Run: `pytest tests/libs/models/ -x -v`

```
feat(phase64): gspread dep + Settings +sheets fields + Manager +spreadsheet_id
```

---

## Task 2: Manager repo — update_spreadsheet_id + protocol

**Files:**
- Modify: `libs/repositories/protocols.py`
- Modify: `libs/repositories/manager_repo.py`
- Modify: `libs/providers/manager.py`

- [ ] **Step 1: Add ManagerSpreadsheetWriter protocol**

In `libs/repositories/protocols.py`:

```python
@runtime_checkable
class ManagerSpreadsheetWriter(Protocol):
    """GoogleSheetsClient — save spreadsheet_id after creation."""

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

In `libs/providers/manager.py`, add `ManagerSpreadsheetWriter` to imports and `AnyOf`.

- [ ] **Step 4: Run tests + commit**

Run: `pytest tests/libs/ -x -v`

```
feat(phase64): ManagerSpreadsheetWriter protocol + repo method
```

---

## Task 3: GoogleSheetsClient

**Files:**
- Create: `libs/google_sheets/__init__.py`
- Create: `libs/google_sheets/client.py`
- Create: `libs/providers/google_sheets.py`
- Modify: `libs/providers/__init__.py`
- Test: `tests/libs/google_sheets/test_client.py`

- [ ] **Step 1: Write tests**

```python
# tests/libs/google_sheets/__init__.py
# tests/libs/google_sheets/test_client.py
"""Unit tests for GoogleSheetsClient (mocked gspread)."""

from unittest.mock import MagicMock, patch

import pytest

from libs.google_sheets.client import GoogleSheetsClient


@pytest.fixture
def mock_gc() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(mock_gc: MagicMock) -> GoogleSheetsClient:
    with patch("libs.google_sheets.client.gspread") as mock_gspread:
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

    async def test_setup_header_single_to_thread(self, client: GoogleSheetsClient, mock_gc: MagicMock) -> None:
        """setup_header should batch all gspread calls in one to_thread."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header("sheet_123", ["Col1", "Col2"])
        # All gspread calls happen inside one sync function — verify effects
        mock_sh.sheet1.append_row.assert_called_once()
        mock_sh.sheet1.freeze.assert_called_once_with(rows=1)
        mock_sh.sheet1.format.assert_called_once()
```

- [ ] **Step 2: Implement GoogleSheetsClient**

```python
# libs/google_sheets/__init__.py
"""Google Sheets integration."""

from libs.google_sheets.client import GoogleSheetsClient

__all__ = ["GoogleSheetsClient"]
```

```python
# libs/google_sheets/client.py
"""Google Sheets client — gspread + asyncio.to_thread wrapper."""

from __future__ import annotations

import asyncio

import gspread
import gspread.exceptions
import stamina
import structlog

logger = structlog.get_logger(__name__)

_RETRY_ON = (ConnectionError, TimeoutError, gspread.exceptions.APIError)


class GoogleSheetsClient:
    """Async wrapper over sync gspread. APP scope — one instance shared."""

    __slots__ = ("_gc",)

    def __init__(self, credentials_path: str) -> None:
        self._gc = gspread.service_account(filename=credentials_path)
        logger.info("google_sheets_client_initialized")

    @stamina.retry(on=_RETRY_ON, attempts=3, timeout=30)
    async def create_spreadsheet(self, title: str) -> str:
        """Create new spreadsheet, return spreadsheet_id."""
        sh = await asyncio.to_thread(self._gc.create, title)
        logger.info("spreadsheet_created", spreadsheet_id=sh.id, title=title)
        return sh.id

    @stamina.retry(on=_RETRY_ON, attempts=3, timeout=15)
    async def share(self, spreadsheet_id: str, email: str, role: str) -> None:
        """Share spreadsheet with email (reader/writer/owner)."""
        sh = await asyncio.to_thread(self._gc.open_by_key, spreadsheet_id)
        await asyncio.to_thread(sh.share, email, perm_type="user", role=role)
        logger.debug("spreadsheet_shared", spreadsheet_id=spreadsheet_id, email=email, role=role)

    @stamina.retry(on=_RETRY_ON, attempts=3, timeout=15)
    async def setup_header(self, spreadsheet_id: str, headers: list[str]) -> None:
        """Write header row, freeze it, bold it. Single to_thread call."""
        sh = await asyncio.to_thread(self._gc.open_by_key, spreadsheet_id)
        ws = sh.sheet1

        def _setup(worksheet: gspread.Worksheet, hdr: list[str]) -> None:
            worksheet.append_row(hdr, value_input_option="RAW")
            worksheet.freeze(rows=1)
            worksheet.format("1:1", {"textFormat": {"bold": True}})

        await asyncio.to_thread(_setup, ws, headers)
        logger.debug("spreadsheet_header_setup", spreadsheet_id=spreadsheet_id)

    @stamina.retry(on=_RETRY_ON, attempts=3, timeout=15)
    async def append_row(self, spreadsheet_id: str, row: list[str]) -> None:
        """Append data row to first sheet."""
        sh = await asyncio.to_thread(self._gc.open_by_key, spreadsheet_id)
        ws = sh.sheet1
        await asyncio.to_thread(ws.append_row, row, value_input_option="RAW")
        logger.debug("spreadsheet_row_appended", spreadsheet_id=spreadsheet_id)
```

- [ ] **Step 3: Create provider**

```python
# libs/providers/google_sheets.py
"""DI provider for GoogleSheetsClient."""

from collections.abc import Iterator

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.google_sheets import GoogleSheetsClient


class GoogleSheetsProvider(Provider):
    @provide(scope=Scope.APP)
    def google_sheets_client(self, settings: Settings) -> Iterator[GoogleSheetsClient]:
        """Create GoogleSheetsClient. Yield for APP scope convention."""
        yield GoogleSheetsClient(settings.call.google_credentials_path)
```

- [ ] **Step 4: Register in get_libs_providers()**

In `libs/providers/__init__.py`, add `GoogleSheetsProvider` import and include in returned list.

- [ ] **Step 5: Run tests + commit**

Run: `pytest tests/libs/google_sheets/ -x -v`

```
feat(phase64): GoogleSheetsClient — gspread + to_thread, stamina retry on APIError
```

---

## Task 4: call_report — row builder + headers

**Files:**
- Create: `libs/google_sheets/call_report.py`
- Test: `tests/libs/google_sheets/test_call_report.py`

- [ ] **Step 1: Write tests**

```python
# tests/libs/google_sheets/test_call_report.py
"""Tests for call_report row builder."""

from libs.google_sheets.call_report import build_row, headers


class TestHeaders:
    def test_returns_15_columns(self) -> None:
        assert len(headers()) == 15

    def test_first_column_is_date(self) -> None:
        h = headers()
        assert h[0] in ("Дата", "Sana")


class TestBuildRow:
    def test_returns_15_elements(self) -> None:
        row = build_row(
            phone="+998901234567", name="Anna", city="Tashkent",
            age=28, height=168, weight=55, children_count=1,
            cesarean_count="0", blood_type="II+",
            disposition_text="🔔 Гудки", seconds_talk=0,
            unitalk_code="NOANSWER:16", unitalk_text="📵 Не берёт",
        )
        assert len(row) == 15

    def test_phone_in_row(self) -> None:
        row = build_row(
            phone="+998901234567", name=None, city=None,
            age=None, height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None,
            disposition_text="🔔 Гудки", seconds_talk=0,
            unitalk_code="NOANSWER:16", unitalk_text="📵 Не берёт",
        )
        assert row[2] == "+998901234567"

    def test_none_fields_become_empty_string(self) -> None:
        row = build_row(
            phone="+998901234567", name=None, city=None,
            age=None, height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None,
            disposition_text="🔔 Гудки", seconds_talk=0,
            unitalk_code="NOANSWER:16", unitalk_text="📵 Не берёт",
        )
        assert row[3] == ""  # name
        assert row[4] == ""  # city

    def test_zero_age_preserved(self) -> None:
        """age=0 should be '0', not empty string (truthiness bug check)."""
        row = build_row(
            phone="+998901234567", name=None, city=None,
            age=0, height=0, weight=0, children_count=0,
            cesarean_count=None, blood_type=None,
            disposition_text="🔔 Гудки", seconds_talk=0,
            unitalk_code="NOANSWER:16", unitalk_text="📵 Не берёт",
        )
        assert row[5] == "0"   # age
        assert row[6] == "0"   # height
        assert row[7] == "0"   # weight
        assert row[8] == "0"   # children_count
```

- [ ] **Step 2: Implement call_report**

```python
# libs/google_sheets/call_report.py
"""Call report row builder — 15-column row from primitives.

No imports from call_bot/ — all text rendering done in handler.
"""

from __future__ import annotations

from datetime import datetime, timezone

from libs.i18n import _t


def spreadsheet_title(pseudonym: str) -> str:
    """Spreadsheet title for a trainee."""
    return _t(ru=f"Звонки — {pseudonym}", uz=f"Qo'ng'iroqlar — {pseudonym}")


def headers() -> list[str]:
    """15 column headers in current language (RU/UZ)."""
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


def build_row(
    *,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    disposition_text: str,
    seconds_talk: int,
    unitalk_code: str,
    unitalk_text: str,
) -> list[str]:
    """Build 15-column row from primitives. No call_bot imports."""
    now = datetime.now(tz=timezone.utc)
    return [
        now.strftime("%d.%m.%Y"),
        now.strftime("%H:%M"),
        phone,
        name or "",
        city or "",
        str(age) if age is not None else "",
        str(height) if height is not None else "",
        str(weight) if weight is not None else "",
        str(children_count) if children_count is not None else "",
        cesarean_count or "",
        blood_type or "",
        disposition_text,
        str(seconds_talk),
        unitalk_code,
        unitalk_text,
    ]
```

- [ ] **Step 3: Run tests + commit**

Run: `pytest tests/libs/google_sheets/ -x -v`

```
feat(phase64): call_report — build_row + headers (15 columns, no call_bot imports)
```

---

## Task 5: Handler integration — fire-and-forget

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`

This is the key task. Handler resolves ALL data while REQUEST scope is alive, builds row from primitives, then creates fire-and-forget task using only APP-scoped GoogleSheetsClient.

- [ ] **Step 1: Modify disposition handler**

Add imports at top:
```python
import asyncio

import gspread.exceptions

from libs.google_sheets import GoogleSheetsClient
from libs.google_sheets.call_report import build_row, headers, spreadsheet_title
from libs.repositories.protocols import ManagerAuthChecker, ManagerSpreadsheetWriter
```

Add module-level:
```python
_pending: set[asyncio.Task[None]] = set()

_SHEETS_RETRY_ON = (ConnectionError, TimeoutError, gspread.exceptions.APIError)
```

Add helper function:
```python
async def _sync_to_sheets(
    sheets: GoogleSheetsClient,
    manager_writer: ManagerSpreadsheetWriter,
    *,
    spreadsheet_id: str | None,
    manager_id: int,
    manager_name: str,
    manager_email: str,
    manager_email_owner: str,
    row: list[str],
    header: list[str],
) -> None:
    """Fire-and-forget: create spreadsheet if needed, append row."""
    try:
        if not spreadsheet_id:
            spreadsheet_id = await sheets.create_spreadsheet(
                spreadsheet_title(manager_name),
            )
            await sheets.share(spreadsheet_id, manager_email, "reader")
            if manager_email_owner:
                await sheets.share(spreadsheet_id, manager_email_owner, "reader")
            await sheets.setup_header(spreadsheet_id, header)
            await manager_writer.update_spreadsheet_id(manager_id, spreadsheet_id)
            logger.info("sheets_created_for_manager", manager_id=manager_id, spreadsheet_id=spreadsheet_id)

        await sheets.append_row(spreadsheet_id, row)
    except _SHEETS_RETRY_ON:
        if not spreadsheet_id:
            logger.error("sheets_create_failed", manager_id=manager_id)
        else:
            logger.warning("sheets_append_failed", spreadsheet_id=spreadsheet_id)
```

**Wait — `manager_writer` is REQUEST-scoped!** We can't use it in fire-and-forget.

Fix: `update_spreadsheet_id` must happen INSIDE the handler (await it), not in the task. Only `append_row` is fire-and-forget.

Revised approach — two paths in handler:

```python
        # --- Sheets sync (after disposition applied) ---
        manager = await manager_reader.get_by_telegram_id(telegram_id)
        if manager and not manager.email:
            from call_bot.features.trainee.templates.sheets import SheetsTemplates
            await callback.answer(SheetsTemplates.no_email_alert(), show_alert=True)
        elif manager and manager.email:
            # Build row from primitives (while REQUEST scope alive)
            c = data.contact
            disposition_text = DispositionTemplates.selected_text(disposition)
            unitalk_text = ContactCardTemplates.call_result_text(
                unitalk_state=state.result.value if state.result else "UNKNOWN",
                seconds_talk=state.seconds_talk,
                cause=state.cause or 0,
            )
            unitalk_code = f"{state.result.value if state.result else 'UNKNOWN'}:{state.cause or ''}"

            row = build_row(
                phone=c.phone, name=c.name, city=c.city,
                age=c.age, height=c.height, weight=c.weight,
                children_count=c.children_count,
                cesarean_count=str(c.cesarean_count.value) if c.cesarean_count else None,
                blood_type=c.blood_type,
                disposition_text=disposition_text,
                seconds_talk=state.seconds_talk,
                unitalk_code=unitalk_code,
                unitalk_text=unitalk_text,
            )

            spreadsheet_id = manager.spreadsheet_id

            # Create spreadsheet if first time (await — one-time, ~1 sec)
            if not spreadsheet_id:
                try:
                    spreadsheet_id = await sheets.create_spreadsheet(
                        spreadsheet_title(manager.name),
                    )
                    await sheets.share(spreadsheet_id, manager.email, "reader")
                    if settings.call.sheets_manager_email:
                        await sheets.share(spreadsheet_id, settings.call.sheets_manager_email, "reader")
                    await sheets.setup_header(spreadsheet_id, headers())
                    await manager_writer.update_spreadsheet_id(manager.id, spreadsheet_id)
                except _SHEETS_RETRY_ON:
                    logger.error("sheets_create_failed", manager_id=manager.id)
                    spreadsheet_id = None

            # Append row — fire-and-forget (APP-scoped client only)
            if spreadsheet_id:
                task = asyncio.create_task(
                    sheets.append_row(spreadsheet_id, row),
                    name=f"sheets-{contact_id}",
                )
                _pending.add(task)
                task.add_done_callback(_pending.discard)
```

Add to handler signature:
```python
        sheets: FromDishka[GoogleSheetsClient],
        manager_reader: FromDishka[ManagerAuthChecker],
        manager_writer: FromDishka[ManagerSpreadsheetWriter],
        settings: FromDishka[Settings],
```

Key design:
- **Create spreadsheet** — `await` in handler (REQUEST scope alive, manager_writer works). One-time, ~1 sec.
- **Append row** — `create_task` fire-and-forget (only GoogleSheetsClient = APP scope). Every disposition.
- **Row built from primitives** — no templates in task, no REQUEST deps in task.
- **Specific exceptions** — `_SHEETS_RETRY_ON`, not bare `Exception`.
- **is not None** for age/height/weight/children_count — in `build_row()` already fixed.

- [ ] **Step 2: Update test mocks**

In handler test files and `test_manager_flow.py`: add `GoogleSheetsClient`, `ManagerSpreadsheetWriter`, `Settings` mocks to MockHolder/TestProvider.

- [ ] **Step 3: Run tests + commit**

Run: `pytest tests/ -x -q`

```
feat(phase64): fire-and-forget sheets sync — create await + append task
```

---

## Task 6: Apply migration + final verification

- [ ] **Step 1: Apply to test + prod**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp && supabase db push --linked
supabase link --project-ref fwpjgiqcytjurpjjhdzx && supabase db push --linked
```

- [ ] **Step 2: Run full test suite**

Run: `pytest tests/ -x -q`

- [ ] **Step 3: Commit**

```
feat(phase64): apply migration managers +spreadsheet_id
```

---

## Task 7: Update spec — business logic only

**Files:**
- Modify: `docs/call/trainee/call-status-sheets.md` — rename to `docs/call/trainee/sheets-sync.md`

- [ ] **Step 1: Rename and rewrite spec**

Rename `call-status-sheets.md` → `sheets-sync.md` (old name was from pre-Phase 62 when "call status" was a separate concept).

Remove all code (Python, SQL, architecture section). Keep only business rules:
- When we write (only on disposition)
- What we write (15 columns)
- Who sees the table (trainee reader, manager reader, robot owner)
- What happens when Sheets API down (retry, error to topic, data in DB)
- What happens when no email (popup, error to topic)
- Spreadsheet title and header language

Verify every business rule in the spec matches the implemented code.

- [ ] **Step 2: Commit**

```
docs: rename call-status-sheets → sheets-sync, remove code, keep business rules only
```

---

## Task 8: Post-implementation

- [ ] **Step 1: /lint**
- [ ] **Step 2: /test**
- [ ] **Step 3: /commit**
- [ ] **Step 4: /progress**
- [ ] **Step 5: Update rules** — `project-structure.md`

---

## Design Decisions

### 1. No service layer — client + functions
GoogleSheetsClient (APP scope) + `build_row()` / `headers()` module functions. No SheetsSyncService, no SheetsSyncer protocol. One consumer, one implementation — premature abstraction avoided.

### 2. Create = await, append = fire-and-forget
Spreadsheet creation (~1 sec, one-time per trainee) runs in handler while REQUEST scope alive — needs `manager_writer.update_spreadsheet_id()`. Append runs as `create_task` — only APP-scoped `GoogleSheetsClient`.

### 3. Row built from primitives in handler
Handler calls templates (`DispositionTemplates.selected_text()`, `ContactCardTemplates.call_result_text()`) and passes ready strings to `build_row()`. `call_report.py` in libs/ never imports call_bot/ — no layer violation.

### 4. Specific exceptions only
`_SHEETS_RETRY_ON = (ConnectionError, TimeoutError, gspread.exceptions.APIError)`. Never bare `Exception`. Bugs propagate, transient errors retry.

### 5. setup_header — single to_thread
Three gspread calls (append_row + freeze + format) batched into one sync function → one `to_thread()` call. Reduces 3 context switches to 1.

### 6. is not None for int fields
`str(age) if age is not None else ""` — preserves `age=0` as `"0"`. Truthiness check would write `""`.

### 7. GoogleSheetsProvider uses yield for APP scope
Project convention: all APP-scoped resources use `yield` in provider.

### 8. Folder structure for future reuse
`libs/google_sheets/client.py` — generic. `libs/google_sheets/call_report.py` — call_bot specific rows. Tomorrow `visa_report.py` uses same client, different columns.
