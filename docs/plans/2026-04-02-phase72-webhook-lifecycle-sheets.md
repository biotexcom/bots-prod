# Phase 72: Unitalk Webhook Lifecycle Logging + Potential Sheet

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split webhook routes into separate files per event, log full payload for lifecycle events, rename Sheet1 to "Результаты", add second sheet "Потенциальные" for wants_program/thinking dispositions.

**Architecture:** Webhook routes split into dispatcher (`__init__.py`) + per-event handler modules. GoogleSheetsClient gets generic `ensure_sheet(sheet_title, headers)` and `append_to_sheet()` methods (no domain knowledge — title passed by caller). SheetsReportService gains potential-sheet logic — on `wants_program`/`thinking` disposition, appends a 12-column subset row to "Потенциальные" sheet (created on demand).

**Tech Stack:** FastAPI, Dishka, gspread, structlog, pytest

---

## File Map

### Create
| File | Purpose |
|------|---------|
| `call_bot/api/routes/call_end.py` | `handle_call_end()` — extracted from unitalk.py |

### Modify
| File | What changes |
|------|-------------|
| `call_bot/api/routes/__init__.py` | Router + dispatch + `_verify_secret` + lifecycle logging |
| `call_bot/models/unitalk.py` | `CallData`: add `extra="allow"` to capture all webhook fields |
| `api_main.py` | Update import: `from call_bot.api.routes import router` |
| `libs/google_sheets/client.py` | Add generic `ensure_sheet(title, headers)`, `append_to_sheet()`, rename sheet in `setup_header()` |
| `libs/google_sheets/call_report.py` | Add `potential_headers()`, `build_potential_row()`, constants |
| `call_bot/services/sheets_report_service.py` | Add potential sheet logic to `report()` and background tasks |
| `call_bot/services/protocols.py` | Update `DispositionReporter.report()` signature (no change needed — disposition already passed) |
| `tests/call_bot/api/test_unitalk.py` | Update imports + patch paths after split |
| `tests/libs/google_sheets/test_client.py` | Add tests for new methods |
| `tests/libs/google_sheets/test_call_report.py` | Add tests for potential functions |
| `tests/call_bot/services/test_sheets_report_service.py` | Add potential sheet tests |
| `.claude/rules/unitalk-api.md` | Document new webhook events |
| `.claude/rules/project-structure.md` | Add new files |

### Delete
| File | Why |
|------|-----|
| `call_bot/api/routes/unitalk.py` | Replaced by `__init__.py` (router) + `call_end.py` (handler) |

---

## Task 1: Add `extra="allow"` to CallData model

**Files:**
- Modify: `call_bot/models/unitalk.py:6-11`
- Test: `tests/call_bot/models/test_unitalk.py` (create if needed)

The spec requires logging ALL fields from Unitalk payloads. Currently `CallData` uses default `extra="ignore"` — fields not in the model are silently dropped. Adding `extra="allow"` stores extra fields and includes them in `model_dump()`.

- [ ] **Step 1: Write failing test**

```python
# tests/call_bot/models/test_unitalk_extra.py
from call_bot.models.unitalk import CallData


class TestCallDataExtraFields:
    def test_extra_fields_preserved_in_dump(self) -> None:
        """Extra fields from Unitalk should survive model_dump()."""
        data = CallData.model_validate({
            "id": 1,
            "from": "10884",
            "to": ["998901234567"],
            "secondsFullTime": 0,
            "secondsTalk": 0,
            "direction": "OUT",
            "newField": "surprise",
            "anotherField": 42,
        })
        dumped = data.model_dump(by_alias=True)
        assert dumped["newField"] == "surprise"
        assert dumped["anotherField"] == 42

    def test_known_fields_still_work(self) -> None:
        """Typed fields still parsed correctly with extra="allow"."""
        data = CallData.model_validate({
            "id": 1,
            "state": "ANSWER",
            "meta": "42:111",
            "from": "10884",
            "to": ["998901234567"],
            "secondsFullTime": 19,
            "secondsTalk": 9,
            "direction": "OUT",
            "cause": 16,
        })
        assert data.state == "ANSWER"
        assert data.seconds_talk == 9
        assert data.cause == 16
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/models/test_unitalk_extra.py -v`
Expected: FAIL — `KeyError: 'newField'` (extra fields dropped by default)

- [ ] **Step 3: Add `extra="allow"` to CallData**

In `call_bot/models/unitalk.py`, change the `CallData.model_config`:

```python
class CallData(BaseModel):
    """Call data from Unitalk webhook — all events."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="allow")
    # ... fields unchanged ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/models/test_unitalk_extra.py -v`
Expected: PASS

- [ ] **Step 5: Run existing tests to verify no regressions**

Run: `pytest tests/call_bot/api/test_unitalk.py tests/call_bot/models/ -v`
Expected: All PASS

---

## Task 2: Split webhook routes — extract call_end.py

**Files:**
- Create: `call_bot/api/routes/call_end.py`
- Modify: `call_bot/api/routes/__init__.py`
- Delete: `call_bot/api/routes/unitalk.py`
- Modify: `api_main.py`
- Modify: `tests/call_bot/api/test_unitalk.py`

This is a pure refactoring — no behavior changes. Extract CALL_END logic to `call_end.py`, move router + dispatch + lifecycle logging to `__init__.py`.

- [ ] **Step 1: Create `call_end.py` with extracted handler**

```python
# call_bot/api/routes/call_end.py
"""Unitalk CALL_END webhook handler — business logic."""

from __future__ import annotations

import httpx
import structlog
from aiogram import Bot
from fastapi import Response

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.protocols import ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)

_KNOWN_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("NOANSWER", 16),
        ("BUSY", 17),
        ("FAIL", 41),
        ("FAIL", 1),
        ("NOMONEY", 16),
        ("BUSYOUT", 16),
    }
)


def _parse_meta(meta: str) -> tuple[int, int] | None:
    """Parse 'contact_id:telegram_id' from Unitalk meta string."""
    parts = meta.split(":", 1)
    if len(parts) != 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    call_marker: ContactCallMarker,
) -> Response:
    """Process CALL_END event: store result, mark called, render card."""
    if not payload.call.meta or not payload.call.state:
        logger.warning(
            "webhook_incomplete",
            meta=payload.call.meta,
            state=payload.call.state,
        )
        return Response(status_code=200)

    ids = _parse_meta(payload.call.meta)
    if not ids:
        logger.warning("invalid_meta", meta=payload.call.meta)
        return Response(status_code=200)
    contact_id, telegram_id = ids

    cause = payload.call.cause

    logger.info(
        "webhook_call_end",
        contact_id=contact_id,
        telegram_id=telegram_id,
        unitalk_id=payload.call.id,
        unitalk_state=payload.call.state,
        seconds_talk=payload.call.seconds_talk,
        cause=cause,
    )

    try:
        await call_state.set_result(
            telegram_id=telegram_id,
            contact_id=contact_id,
            result=payload.call.state,
            seconds_talk=payload.call.seconds_talk,
            cause=cause,
        )
    except (ConnectionError, TimeoutError):
        logger.exception(
            "webhook_store_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
            unitalk_state=payload.call.state,
        )
        return Response(status_code=500)

    logger.info(
        "webhook_result_stored",
        contact_id=contact_id,
        unitalk_state=payload.call.state,
    )

    if payload.call.state not in {"NOMONEY", "BUSYOUT"}:
        try:
            await call_marker.mark_called(contact_id, payload.call.state)
        except (
            ConnectionError,
            TimeoutError,
            httpx.ConnectError,
            httpx.TimeoutException,
        ):
            logger.exception(
                "webhook_mark_called_failed",
                contact_id=contact_id,
                status=payload.call.state,
            )

    if cause is not None and (payload.call.state, cause) not in _KNOWN_COMBOS:
        logger.error(
            "unknown_call_combo",
            state=payload.call.state,
            cause=cause,
            contact_id=contact_id,
        )

    if payload.call.state == "NOMONEY":
        logger.error(
            "unitalk_nomoney",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if payload.call.state == "BUSYOUT":
        logger.warning(
            "unitalk_busyout",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )

    if cause is not None and (payload.call.state, cause) in {("FAIL", 1), ("FAIL", 41)}:
        logger.error(
            "dead_number_detected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            unitalk_state=payload.call.state,
            cause=cause,
        )

    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(bot, telegram_id, data, session)
    except* ContactNotFoundError:
        logger.warning(
            "webhook_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* Exception:
        logger.exception("webhook_render_failed", telegram_id=telegram_id)

    return Response(status_code=200)
```

- [ ] **Step 2: Rewrite `__init__.py` as router + dispatcher**

```python
# call_bot/api/routes/__init__.py
"""Unitalk webhook routes — single endpoint, dispatch by event."""

import hmac

import structlog
from aiogram import Bot
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from call_bot.api.routes.call_end import handle_call_end
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.protocols import ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)


async def _verify_secret(request: Request) -> None:
    """Dependency: reject requests with wrong/missing webhook secret."""
    settings: Settings = await request.state.dishka_container.get(Settings)
    secret = request.headers.get("X-Webhook-Secret", "")
    if not hmac.compare_digest(secret, settings.call.unitalk_webhook_secret):
        raise HTTPException(status_code=403)


@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_webhook(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    session: FromDishka[RedisTraineeSession],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    call_marker: FromDishka[ContactCallMarker],
) -> Response:
    """Dispatch Unitalk webhook by event type."""
    logger.info("webhook_received", webhook_event=payload.event)

    if payload.event == "CALL_END":
        return await handle_call_end(
            payload,
            call_state=call_state,
            session=session,
            card_fetcher=card_fetcher,
            bot=bot,
            call_marker=call_marker,
        )

    # Lifecycle events (CALL_START, CALL_TRANSFER, CALL_ANSWER, etc.)
    # Log full payload for observability — no business logic
    logger.info(
        "webhook_lifecycle",
        webhook_event=payload.event,
        **payload.call.model_dump(by_alias=True),
    )
    return Response(status_code=200)
```

- [ ] **Step 3: Update `api_main.py` import**

```python
# api_main.py — change:
#   from call_bot.api.routes import unitalk
#   app.include_router(unitalk.router)
# to:
from call_bot.api.routes import router as unitalk_router
# ...
app.include_router(unitalk_router)
```

- [ ] **Step 4: Delete `call_bot/api/routes/unitalk.py`**

```bash
rm call_bot/api/routes/unitalk.py
```

- [ ] **Step 5: Update test imports and patch paths**

In `tests/call_bot/api/test_unitalk.py`, apply these changes:

1. Import: `from call_bot.api.routes import unitalk` → `from call_bot.api import routes as unitalk_routes`
2. Router: `app.include_router(unitalk.router)` → `app.include_router(unitalk_routes.router)`
3. Render patch: `_RENDER = "call_bot.api.routes.unitalk.render_card"` → `_RENDER = "call_bot.api.routes.call_end.render_card"`
4. Logger patches: `"call_bot.api.routes.unitalk.logger"` → `"call_bot.api.routes.call_end.logger"` (for CALL_END-specific tests) and `"call_bot.api.routes.logger"` (for dispatch-level tests like `test_ignores_non_call_end_event`)

For `_parse_meta` tests:
```python
# Change from:
from call_bot.api.routes.unitalk import _parse_meta
# to:
from call_bot.api.routes.call_end import _parse_meta
```

- [ ] **Step 6: Run all tests to verify refactoring**

Run: `pytest tests/call_bot/api/ -v`
Expected: All PASS — pure refactoring, no behavior change

- [ ] **Step 7: Add test for lifecycle event logging**

```python
# In tests/call_bot/api/test_unitalk.py
class TestLifecycleEvents:
    def test_call_start_returns_200(self) -> None:
        cs = AsyncMock()
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200
        cs.set_result.assert_not_awaited()

    def test_call_start_extra_fields_logged(self) -> None:
        """Extra fields from CALL_START payload are preserved (extra='allow')."""
        payload = {
            "event": "CALL_START",
            "call": {
                "id": 999,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
                "customField": "value",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("call_bot.api.routes.logger") as mock_logger:
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            # Second call is the lifecycle log (fixed event name, event type as kwarg)
            lifecycle_calls = [
                c for c in mock_logger.info.call_args_list
                if c.args[0] == "webhook_lifecycle"
            ]
            assert len(lifecycle_calls) == 1
            assert lifecycle_calls[0].kwargs.get("webhook_event") == "CALL_START"
            assert lifecycle_calls[0].kwargs.get("customField") == "value"

    def test_call_transfer_returns_200(self) -> None:
        payload = {
            "event": "CALL_TRANSFER",
            "call": {
                "id": 888,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 5,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200

    def test_call_answer_returns_200(self) -> None:
        payload = {
            "event": "CALL_ANSWER",
            "call": {
                "id": 777,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 3,
                "secondsTalk": 0,
                "direction": "OUT",
            },
        }
        app = _make_app()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200
```

- [ ] **Step 8: Run new tests**

Run: `pytest tests/call_bot/api/test_unitalk.py::TestLifecycleEvents -v`
Expected: PASS

- [ ] **Step 9: Commit**

```bash
git add call_bot/api/routes/ api_main.py call_bot/models/unitalk.py tests/
git commit -m "refactor: split webhook routes, add lifecycle event logging (Phase 72)"
```

---

## Task 3: Rename Sheet1 to "Результаты"

**Files:**
- Modify: `libs/google_sheets/client.py:71-83`
- Modify: `libs/google_sheets/call_report.py` (add constant)
- Test: `tests/libs/google_sheets/test_client.py`

When creating a new spreadsheet, `setup_header()` should rename the default Sheet1 to "Результаты".

- [ ] **Step 1: Add sheet name constants to call_report.py**

```python
# libs/google_sheets/call_report.py — add at top (after imports, before functions)
RESULTS_SHEET_TITLE = "Результаты"
POTENTIAL_SHEET_TITLE = "Потенциальные"
```

- [ ] **Step 2: Write failing test**

```python
# In tests/libs/google_sheets/test_client.py — add to TestGoogleSheetsClient
    async def test_setup_header_renames_sheet(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        """setup_header renames the worksheet to the given title."""
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        await client.setup_header("sheet_123", ["Col1", "Col2"], sheet_title="Результаты")
        mock_sh.sheet1.update_title.assert_called_once_with("Результаты")
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/libs/google_sheets/test_client.py::TestGoogleSheetsClient::test_setup_header_renames_sheet -v`
Expected: FAIL — `setup_header() got an unexpected keyword argument 'sheet_title'`

- [ ] **Step 4: Add `sheet_title` parameter to `setup_header()`**

```python
# libs/google_sheets/client.py — modify setup_header
    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def setup_header(
        self,
        spreadsheet_id: str,
        headers: list[str],
        sheet_title: str = "",
    ) -> None:
        """Write header row, freeze it, bold it, add filter. Rename sheet if title given."""
        sh = await self._get_spreadsheet(spreadsheet_id)
        ws = sh.sheet1

        def _setup(worksheet: gspread.Worksheet, hdr: list[str], title: str) -> None:
            if title:
                worksheet.update_title(title)
            worksheet.append_row(hdr, value_input_option=ValueInputOption.raw)
            worksheet.freeze(rows=1)
            worksheet.format("1:1", {"textFormat": {"bold": True}})
            worksheet.set_basic_filter()

        await asyncio.to_thread(_setup, ws, headers, sheet_title)
        logger.debug("spreadsheet_header_setup", spreadsheet_id=spreadsheet_id)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/libs/google_sheets/test_client.py -v`
Expected: All PASS (new test + existing `test_setup_header_effects`)

- [ ] **Step 6: Pass `sheet_title` from SheetsReportService**

In `call_bot/services/sheets_report_service.py`, in `_schedule_create_and_append`, change:

```python
# Before:
await sheets.setup_header(new_sid, hdr)
# After:
from libs.google_sheets.call_report import RESULTS_SHEET_TITLE
# ... (import at top of file)
await sheets.setup_header(new_sid, hdr, sheet_title=RESULTS_SHEET_TITLE)
```

Add the import at the top of `sheets_report_service.py`:
```python
from libs.google_sheets.call_report import (
    RESULTS_SHEET_TITLE,
    build_row,
    headers,
    spreadsheet_title,
)
```

- [ ] **Step 7: Verify existing tests still pass**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py tests/libs/google_sheets/ -v`
Expected: All PASS

- [ ] **Step 8: Commit**

```bash
git add libs/google_sheets/ call_bot/services/sheets_report_service.py tests/
git commit -m "feat: rename Sheet1 to 'Результаты' on creation (Phase 72)"
```

---

## Task 4: Add potential sheet methods to GoogleSheetsClient

**Files:**
- Modify: `libs/google_sheets/client.py`
- Test: `tests/libs/google_sheets/test_client.py`

Two new generic methods: `ensure_sheet(sheet_title, headers)` (create named sheet if not exists + header) and `append_to_sheet()` (append to named sheet, not sheet1). `GoogleSheetsClient` stays domain-agnostic — the caller passes the title.

- [ ] **Step 1: Write failing tests**

```python
# In tests/libs/google_sheets/test_client.py — add new test class
class TestEnsureSheet:
    async def test_ensure_sheet_creates_when_missing(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        # Only "Результаты" exists
        mock_ws_results = MagicMock()
        mock_ws_results.title = "Результаты"
        mock_sh.worksheets.return_value = [mock_ws_results]
        mock_new_ws = MagicMock()
        mock_sh.add_worksheet.return_value = mock_new_ws

        await client.ensure_sheet("sheet_123", "Потенциальные", ["Col1", "Col2"])

        mock_sh.add_worksheet.assert_called_once()
        assert mock_sh.add_worksheet.call_args.kwargs["title"] == "Потенциальные"
        mock_new_ws.append_row.assert_called_once()
        mock_new_ws.freeze.assert_called_once_with(rows=1)

    async def test_ensure_sheet_skips_when_exists(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_ws_results = MagicMock()
        mock_ws_results.title = "Результаты"
        mock_ws_potential = MagicMock()
        mock_ws_potential.title = "Потенциальные"
        mock_sh.worksheets.return_value = [mock_ws_results, mock_ws_potential]

        await client.ensure_sheet("sheet_123", "Потенциальные", ["Col1", "Col2"])

        mock_sh.add_worksheet.assert_not_called()

    async def test_append_to_sheet_by_title(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_gc.open_by_key.return_value = mock_sh
        mock_ws = MagicMock()
        mock_sh.worksheet.return_value = mock_ws

        await client.append_to_sheet("sheet_123", "Потенциальные", ["a", "b"])

        mock_sh.worksheet.assert_called_once_with("Потенциальные")
        mock_ws.append_row.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/google_sheets/test_client.py::TestEnsureSheet -v`
Expected: FAIL — `GoogleSheetsClient has no attribute 'ensure_sheet'`

- [ ] **Step 3: Implement both methods**

Add to `libs/google_sheets/client.py`:

```python
    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def ensure_sheet(
        self,
        spreadsheet_id: str,
        sheet_title: str,
        headers: list[str],
    ) -> None:
        """Create a named sheet with headers if it doesn't exist. Domain-agnostic."""
        sh = await self._get_spreadsheet(spreadsheet_id)

        def _setup(title: str, hdr: list[str]) -> None:
            existing = [ws.title for ws in sh.worksheets()]
            if title in existing:
                return
            ws = sh.add_worksheet(
                title=title,
                rows=100,
                cols=len(hdr),
            )
            ws.append_row(hdr, value_input_option=ValueInputOption.raw)
            ws.freeze(rows=1)
            ws.format("1:1", {"textFormat": {"bold": True}})
            ws.set_basic_filter()

        await asyncio.to_thread(_setup, sheet_title, headers)
        logger.debug(
            "sheet_ensured",
            spreadsheet_id=spreadsheet_id,
            sheet_title=sheet_title,
        )

    @stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
    async def append_to_sheet(
        self,
        spreadsheet_id: str,
        sheet_title: str,
        row: list[str],
    ) -> None:
        """Append data row to a named sheet (not sheet1)."""
        sh = await self._get_spreadsheet(spreadsheet_id)

        def _append(title: str) -> None:
            ws = sh.worksheet(title)
            ws.append_row(row, value_input_option=ValueInputOption.raw)

        await asyncio.to_thread(_append, sheet_title)
        logger.debug(
            "potential_row_appended",
            spreadsheet_id=spreadsheet_id,
            sheet_title=sheet_title,
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/google_sheets/test_client.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add libs/google_sheets/client.py tests/libs/google_sheets/test_client.py
git commit -m "feat: add ensure_sheet + append_to_sheet to GoogleSheetsClient (Phase 72)"
```

---

## Task 5: Add potential row builder to call_report.py

**Files:**
- Modify: `libs/google_sheets/call_report.py`
- Test: `tests/libs/google_sheets/test_call_report.py`

The "Потенциальные" sheet has 12 columns — the first 12 of the main sheet (date, time, phone, name, city, age, height, weight, children, cesarean, blood_type, disposition). No call duration or Unitalk technical columns.

- [ ] **Step 1: Write failing tests**

```python
# In tests/libs/google_sheets/test_call_report.py — add new classes
from libs.google_sheets.call_report import (
    POTENTIAL_SHEET_TITLE,
    RESULTS_SHEET_TITLE,
    build_potential_row,
    potential_headers,
)


class TestConstants:
    def test_results_title(self) -> None:
        assert RESULTS_SHEET_TITLE == "Результаты"

    def test_potential_title(self) -> None:
        assert POTENTIAL_SHEET_TITLE == "Потенциальные"


class TestPotentialHeaders:
    def test_returns_12_columns(self) -> None:
        assert len(potential_headers()) == 12

    def test_first_column_is_date(self) -> None:
        h = potential_headers()
        assert h[0] in ("Дата", "Sana")

    def test_last_column_is_disposition(self) -> None:
        h = potential_headers()
        assert h[11] in ("Решение", "Qaror")

    def test_no_unitalk_columns(self) -> None:
        """Potential sheet doesn't include duration or Unitalk columns."""
        h = potential_headers()
        assert len(h) == 12
        for col in h:
            assert "Unitalk" not in col
            assert "Длительность" not in col
            assert "Davomiylik" not in col


class TestBuildPotentialRow:
    def test_returns_12_elements(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name="Anna",
            city="Tashkent",
            age=28,
            height=168,
            weight=55,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
            disposition_text="🟢 Хочет в программу",
        )
        assert len(row) == 12

    def test_phone_in_row(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🟢 Хочет в программу",
        )
        assert row[2] == "+998901234567"

    def test_disposition_is_last(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="🟢 Хочет в программу",
        )
        assert row[11] == "🟢 Хочет в программу"

    def test_none_fields_become_empty(self) -> None:
        row = build_potential_row(
            phone="+998901234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
            disposition_text="test",
        )
        assert row[3] == ""  # name
        assert row[4] == ""  # city
        assert row[10] == ""  # blood_type
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/google_sheets/test_call_report.py::TestPotentialHeaders -v`
Expected: FAIL — `cannot import name 'potential_headers'`

- [ ] **Step 3: Implement potential_headers and build_potential_row**

Add to `libs/google_sheets/call_report.py`:

```python
RESULTS_SHEET_TITLE = "Результаты"
POTENTIAL_SHEET_TITLE = "Потенциальные"


def potential_headers() -> list[str]:
    """12 column headers for the 'Потенциальные' sheet."""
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
    ]


def build_potential_row(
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
) -> list[str]:
    """Build 12-column row for 'Потенциальные' sheet. No call_bot imports."""
    now = now_kyiv()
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
    ]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/google_sheets/test_call_report.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add libs/google_sheets/call_report.py tests/libs/google_sheets/test_call_report.py
git commit -m "feat: add potential_headers + build_potential_row (Phase 72)"
```

---

## Task 6: Wire potential sheet into SheetsReportService

**Files:**
- Modify: `call_bot/services/sheets_report_service.py`
- Test: `tests/call_bot/services/test_sheets_report_service.py`

When disposition is `wants_program` or `thinking`, also append to the "Потенциальные" sheet.

- [ ] **Step 1: Write failing tests**

```python
# In tests/call_bot/services/test_sheets_report_service.py — add new class
class TestPotentialSheet:
    async def test_wants_program_appends_to_potential(
        self, service, mock_deps, contact, call_state, settings,
    ):
        """wants_program disposition → row appended to 'Потенциальные' sheet."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(123, contact, call_state, "wants_program")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        # Main sheet append
        mock_deps.sheets.append_row.assert_awaited_once()
        # Potential sheet
        mock_deps.sheets.ensure_sheet.assert_awaited_once()
        mock_deps.sheets.append_to_sheet.assert_awaited_once()
        assert mock_deps.sheets.append_to_sheet.call_args.args[0] == "existing_id"

    async def test_thinking_appends_to_potential(
        self, service, mock_deps, contact, call_state, settings,
    ):
        """thinking disposition → row appended to 'Потенциальные' sheet."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(123, contact, call_state, "thinking")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.ensure_sheet.assert_awaited_once()
        mock_deps.sheets.append_to_sheet.assert_awaited_once()

    async def test_rejected_skips_potential(
        self, service, mock_deps, contact, call_state, settings,
    ):
        """Non-potential disposition (rejected) → no potential sheet writes."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(123, contact, call_state, "rejected")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        mock_deps.sheets.append_row.assert_awaited_once()
        mock_deps.sheets.ensure_sheet.assert_not_awaited()
        mock_deps.sheets.append_to_sheet.assert_not_awaited()

    async def test_first_disposition_potential_created_with_spreadsheet(
        self, service, mock_deps, contact, call_state, settings,
    ):
        """First disposition + wants_program: potential sheet created alongside main."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = None
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.side_effect = [manager, manager]
        mock_deps.sheets.create_spreadsheet.return_value = "sheet_new"

        await service.report(123, contact, call_state, "wants_program")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        # Main sheet created + header + append
        mock_deps.sheets.create_spreadsheet.assert_awaited_once()
        mock_deps.sheets.setup_header.assert_awaited_once()
        mock_deps.sheets.append_row.assert_awaited_once()
        # Potential sheet also created
        mock_deps.sheets.ensure_sheet.assert_awaited_once()
        mock_deps.sheets.append_to_sheet.assert_awaited_once()

    async def test_potential_row_has_12_columns(
        self, service, mock_deps, contact, call_state, settings,
    ):
        """Potential row should have exactly 12 columns (no Unitalk tech cols)."""
        manager = AsyncMock()
        manager.email = "trainee@test.com"
        manager.name = "Trainee"
        manager.spreadsheet_id = "existing_id"
        manager.id = 5
        mock_deps.manager_reader.get_by_telegram_id.return_value = manager

        await service.report(123, contact, call_state, "wants_program")
        await asyncio.gather(
            *asyncio.all_tasks() - {asyncio.current_task()},
            return_exceptions=True,
        )

        potential_row = mock_deps.sheets.append_to_sheet.call_args.args[2]
        assert len(potential_row) == 12
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py::TestPotentialSheet -v`
Expected: FAIL — `ensure_sheet` never called

- [ ] **Step 3: Implement potential sheet logic in SheetsReportService**

Update imports at top of `call_bot/services/sheets_report_service.py`:

```python
from libs.google_sheets.call_report import (
    POTENTIAL_SHEET_TITLE,
    RESULTS_SHEET_TITLE,
    build_potential_row,
    build_row,
    headers,
    potential_headers,
    spreadsheet_title,
)
```

Add a module-level constant:

```python
_POTENTIAL_DISPOSITIONS: frozenset[str] = frozenset({"wants_program", "thinking"})
```

Modify `report()` — after building `row`, add potential row building:

```python
    async def report(
        self,
        telegram_id: int,
        contact: Contact,
        call_state: ContactState,
        disposition: str,
        notify: Callable[[str], Awaitable[None]] | None = None,
    ) -> None:
        # ... existing logic until row = build_row(...) ...

        # Build potential row if disposition qualifies
        p_row: list[str] | None = None
        if disposition in _POTENTIAL_DISPOSITIONS:
            p_row = build_potential_row(
                phone=contact.phone,
                name=contact.name,
                city=contact.city,
                age=contact.age,
                height=contact.height,
                weight=contact.weight,
                children_count=contact.children_count,
                cesarean_count=(
                    str(contact.cesarean_count.value)
                    if contact.cesarean_count
                    else None
                ),
                blood_type=contact.blood_type,
                disposition_text=disposition_text,
            )

        sid = manager.spreadsheet_id

        if not sid:
            self._schedule_create_and_append(
                telegram_id=telegram_id,
                manager_id=manager.id,
                email=manager.email,
                manager_name=manager.name,
                row=row,
                potential_row=p_row,
                notify=notify,
            )
        else:
            self._schedule_append(sid, contact.id, row)
            if p_row:
                self._schedule_potential_append(sid, contact.id, p_row)
```

Add `_schedule_potential_append()`:

```python
    def _schedule_potential_append(
        self, sid: str, contact_id: int, row: list[str],
    ) -> None:
        """Fire-and-forget: ensure potential sheet exists + append row."""
        sheets = self._sheets
        p_hdr = potential_headers()

        async def _task() -> None:
            try:
                await sheets.ensure_sheet(sid, POTENTIAL_SHEET_TITLE, p_hdr)
                await sheets.append_to_sheet(sid, POTENTIAL_SHEET_TITLE, row)
            except _SHEETS_RETRY_ON:
                logger.exception(
                    "potential_append_failed", contact_id=contact_id,
                )

        task = asyncio.create_task(
            _task(), name=f"potential-{contact_id}",
        )
        _pending.add(task)
        task.add_done_callback(_pending.discard)
```

Update `_schedule_create_and_append()` signature to accept `potential_row`:

```python
    def _schedule_create_and_append(
        self,
        *,
        telegram_id: int,
        manager_id: int,
        email: str,
        manager_name: str,
        row: list[str],
        potential_row: list[str] | None,
        notify: Callable[[str], Awaitable[None]] | None,
    ) -> None:
```

And inside the `_task()` of `_schedule_create_and_append`, after `await sheets.append_row(new_sid, row)`, add:

```python
                    if potential_row:
                        p_hdr = potential_headers()
                        await sheets.ensure_sheet(new_sid, POTENTIAL_SHEET_TITLE, p_hdr)
                        await sheets.append_to_sheet(
                            new_sid, POTENTIAL_SHEET_TITLE, potential_row,
                        )
```

Also, in the re-check branch (when `fresh.spreadsheet_id` exists), add:

```python
                    if fresh and fresh.spreadsheet_id:
                        await sheets.append_row(fresh.spreadsheet_id, row)
                        if potential_row:
                            p_hdr = potential_headers()
                            await sheets.ensure_sheet(
                                fresh.spreadsheet_id,
                                POTENTIAL_SHEET_TITLE,
                                p_hdr,
                            )
                            await sheets.append_to_sheet(
                                fresh.spreadsheet_id,
                                POTENTIAL_SHEET_TITLE,
                                potential_row,
                            )
                        return
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/services/test_sheets_report_service.py -v`
Expected: All PASS (existing + new)

- [ ] **Step 5: Run full test suite to verify no regressions**

Run: `pytest tests/call_bot/ tests/libs/ -v --timeout=30`
Expected: All PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/sheets_report_service.py tests/call_bot/services/test_sheets_report_service.py
git commit -m "feat: add 'Потенциальные' sheet for wants_program/thinking (Phase 72)"
```

---

## Task 7: Update rules and docs

**Files:**
- Modify: `.claude/rules/unitalk-api.md`
- Modify: `.claude/rules/project-structure.md`
- Modify: `docs/call/trainee/sheets-sync.md`

- [ ] **Step 1: Update unitalk-api.md**

Add new section after existing webhook section:

```markdown
## Webhook events
| Event | When | Our handler |
|-------|------|-------------|
| CALL_END | Call finished | `call_end.py` — store result, mark called, render card |
| CALL_START | Call initiated | Logging only — full payload logged |
| CALL_TRANSFER | Call transferred | Logging only — full payload logged |
| CALL_ANSWER | Call answered | Logging only — full payload logged |
All events share the same URL: `POST /webhook/unitalk`.
Dispatch in `call_bot/api/routes/__init__.py` by `payload.event`.
```

- [ ] **Step 2: Update project-structure.md**

Replace the `call_bot/api/` section:

```
  api/
    __init__.py
    routes/
      __init__.py              # POST /webhook/unitalk — dispatch by event, _verify_secret
      call_end.py              # handle_call_end() — CALL_END business logic (DishkaRoute)
```

Add to `libs/google_sheets/call_report.py` description:
```
    call_report.py                 # build_row(), build_potential_row(), headers(), potential_headers(), RESULTS_SHEET_TITLE, POTENTIAL_SHEET_TITLE
```

- [ ] **Step 3: Update sheets-sync.md spec**

Add section about "Потенциальные" sheet:

```markdown
## Второй лист "Потенциальные"
Создаётся автоматически при первом disposition `wants_program` или `thinking`.

### Колонки (12)
| # | RU | UZ | Источник |
|---|----|----|----------|
| 1 | Дата | Sana | момент disposition |
| 2 | Время | Vaqt | момент disposition |
| 3 | Телефон | Telefon | контакт |
| 4 | Имя | Ism | контакт |
| 5 | Город | Shahar | контакт |
| 6 | Возраст | Yosh | контакт |
| 7 | Рост | Bo'y | контакт |
| 8 | Вес | Vazn | контакт |
| 9 | Дети | Bolalar | контакт |
| 10 | Кесарево | Kesarevo | контакт |
| 11 | Группа крови | Qon guruhi | контакт |
| 12 | Решение | Qaror | текст disposition |

### Какие disposition записываются
- `wants_program` (🟢 Хочет в программу)
- `thinking` (💬 Интересно, думает)
Остальные disposition — только в основной лист "Результаты".

### Sheet1 переименован
При создании таблицы, Sheet1 → "Результаты" через `update_title()`.
```

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/ docs/call/trainee/sheets-sync.md
git commit -m "docs: update rules and specs for Phase 72"
```

---

## Manual Step: Configure Unitalk Webhooks

**Not automated — requires Unitalk admin panel:**

1. Log in to Unitalk admin panel
2. Go to webhook settings
3. Add webhooks for the same URL (`POST /webhook/unitalk`):
   - "Новый звонок" → event name `CALL_START`
   - "Звонок перенаправлен" → event name `CALL_TRANSFER`
   - "Ответ на звонок" → event name `CALL_ANSWER`
4. Use the same `X-Webhook-Secret` header as CALL_END
5. Verify: check logs for `webhook_lifecycle` events with `webhook_event=CALL_START` / `CALL_TRANSFER` / `CALL_ANSWER`

---

## Post-Implementation Checklist

After all tasks complete, run the mandatory post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — run all tests
3. `/test-quality` — hypothesis + mutation analysis
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md

## Pre-Mortem Concerns

1. **Spreadsheet cache + new sheet**: `_get_spreadsheet()` caches the `Spreadsheet` object. After creating the "Потенциальные" sheet via the API, the cached object should reflect the change (gspread's `add_worksheet` mutates the object). If cache is stale → `worksheet("Потенциальные")` fails. **Mitigation**: `ensure_sheet` uses the cached object for `worksheets()` check AND for `add_worksheet()`, so state is consistent.

2. **Language for sheet tabs**: Tab names "Результаты" and "Потенциальные" are fixed Russian constants. Headers inside are bilingual via `_t()`. This avoids the problem of finding a sheet by name when the language changes between sessions.

3. **Race condition on potential sheet creation**: Two concurrent dispositions (both wants_program) for the same spreadsheet could both try to create the "Потенциальные" sheet. `ensure_sheet` checks `worksheets()` before creating — but two concurrent calls could both pass the check. **Mitigation**: acceptable risk — gspread will raise an error on duplicate sheet name, caught by stamina retry. Second attempt will see the sheet exists.

4. **CallData extra="allow" + frozen**: With `extra="allow"` and `frozen=True`, extra fields are accessible via `model.__pydantic_extra__` but the model is still immutable. `model_dump()` includes them. No behavior change for typed fields.
