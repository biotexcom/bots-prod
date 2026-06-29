# Phase 85: Sheets Daily BasicFilter by Date — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace FilterView with BasicFilter for auto-filtering the Результаты sheet by today's date. FilterView requires manual selection; BasicFilter applies automatically when the spreadsheet is opened.

**Architecture:** `GoogleSheetsClient` gains one new method `update_basic_filter_date()` that uses `setBasicFilter` Sheets API request via `batch_update()`. The three FilterView methods (`create_filter_view`, `update_filter_view_date`, `find_filter_view`) are deleted. `_try_update_filter()` in `sheets_report_service.py` is simplified to a single API call with no filter view ID tracking. The `_filter_view_ids` module-level dict is removed; `_last_filter_date` stays.

**Tech Stack:** Python 3.13, gspread, asyncio, pytest

---

## File Structure

### Modified files
| File | What changes |
|------|-------------|
| `libs/google_sheets/client.py` | Delete `find_filter_view()`, `create_filter_view()`, `update_filter_view_date()`. Add `update_basic_filter_date()`. Remove `from libs.i18n import _t` (no longer needed) |
| `call_bot/services/sheets_report_service.py` | Delete `_filter_view_ids` dict. Simplify `_try_update_filter()` to single `update_basic_filter_date()` call. Remove filter view creation block from `_schedule_create_and_append()` |
| `tests/libs/google_sheets/test_client.py` | Replace `TestFilterView` class: delete 2 FilterView tests, add 1 BasicFilter test |
| `docs/call/trainee/sheets-sync.md` | Replace FilterView section with BasicFilter description |

---

### Task 1: Add `update_basic_filter_date()` to GoogleSheetsClient

**Files:**
- Modify: `libs/google_sheets/client.py:248-381`
- Test: `tests/libs/google_sheets/test_client.py:271-311`

- [ ] **Step 1: Write failing test for `update_basic_filter_date`**

Replace the entire `TestFilterView` class in `tests/libs/google_sheets/test_client.py` with:

```python
class TestBasicFilter:
    async def test_update_basic_filter_date_calls_batch_update(
        self,
        client: GoogleSheetsClient,
        mock_gc: MagicMock,
    ) -> None:
        mock_sh = MagicMock()
        mock_sh.sheet1.id = 0
        mock_gc.open_by_key.return_value = mock_sh

        await client.update_basic_filter_date("sid123", date="15.04.2026")

        mock_sh.batch_update.assert_called_once()
        body = mock_sh.batch_update.call_args[0][0]
        req = body["requests"][0]["setBasicFilter"]
        assert req["filter"]["range"]["sheetId"] == 0
        criteria = req["filter"]["criteria"]["0"]
        assert criteria["condition"]["type"] == "TEXT_EQ"
        assert criteria["condition"]["values"][0]["userEnteredValue"] == "15.04.2026"
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/libs/google_sheets/test_client.py -k "TestBasicFilter" -v
```

Expected: FAIL — `update_basic_filter_date` does not exist.

- [ ] **Step 3: Delete three FilterView methods and add `update_basic_filter_date`**

In `libs/google_sheets/client.py`:

Delete the `from libs.i18n import _t` import (line 18).

Delete the entire `find_filter_view()` method (lines 248-280).

Delete the entire `create_filter_view()` method (lines 282-334).

Delete the entire `update_filter_view_date()` method (lines 336-381).

Add new method at the end of the class:

```python
@stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
async def update_basic_filter_date(
    self,
    spreadsheet_id: str,
    *,
    date: str,
) -> None:
    """Update BasicFilter on sheet1 to show only the given date in column A.

    BasicFilter is created by set_basic_filter() in setup_header().
    This method replaces its criteria to filter by today's date.
    """
    sh = await self._get_spreadsheet(spreadsheet_id)
    ws = sh.sheet1

    def _update(spreadsheet: gspread.Spreadsheet, sheet_id: int) -> None:
        body = {
            "requests": [
                {
                    "setBasicFilter": {
                        "filter": {
                            "range": {
                                "sheetId": sheet_id,
                                "startRowIndex": 0,
                            },
                            "criteria": {
                                "0": {
                                    "condition": {
                                        "type": "TEXT_EQ",
                                        "values": [
                                            {"userEnteredValue": date},
                                        ],
                                    },
                                },
                            },
                        },
                    },
                }
            ],
        }
        spreadsheet.batch_update(body)

    await self._with_evict(
        spreadsheet_id,
        lambda: asyncio.to_thread(_update, sh, ws.id),
    )
    logger.debug(
        "basic_filter_date_updated",
        spreadsheet_id=spreadsheet_id,
        date=date,
    )
```

- [ ] **Step 4: Run test — verify it passes**

```bash
pytest tests/libs/google_sheets/test_client.py -k "TestBasicFilter" -v
```

Expected: PASS.

- [ ] **Step 5: Run full client tests**

```bash
pytest tests/libs/google_sheets/test_client.py -v
```

Expected: all passing (old FilterView tests deleted, new BasicFilter test passes).

---

### Task 2: Simplify `_try_update_filter()` and remove filter view code from service

**Files:**
- Modify: `call_bot/services/sheets_report_service.py:51-52,332-345,373-420`

- [ ] **Step 1: Remove `_filter_view_ids` dict**

In `call_bot/services/sheets_report_service.py`, delete line 52:

```python
_filter_view_ids: dict[str, int] = {}
```

Keep `_last_filter_date: dict[int, str] = {}` (still needed).

- [ ] **Step 2: Remove filter view creation block from `_schedule_create_and_append`**

In `_schedule_create_and_append`, delete the entire block between `setup_header()` and `append_row()` (lines 332-345):

```python
                    # Create daily filter view (best-effort)
                    today = now_kyiv().strftime("%d.%m.%Y")
                    try:
                        fv_id = await sheets.create_filter_view(
                            new_sid,
                            date=today,
                        )
                        _filter_view_ids[new_sid] = fv_id
                        _last_filter_date[telegram_id] = today
                    except Exception:
                        logger.exception(
                            "filter_view_create_failed",
                            spreadsheet_id=new_sid,
                        )
```

The `setup_header()` call already creates BasicFilter via `set_basic_filter()`. The date filtering will happen on the first `_try_update_filter()` call after the spreadsheet is created.

- [ ] **Step 3: Replace `_try_update_filter()` with simplified version**

Replace the entire `_try_update_filter` function with:

```python
async def _try_update_filter(
    sheets: GoogleSheetsClient,
    sid: str,
    telegram_id: int,
) -> None:
    """Update BasicFilter date if the day changed. Best-effort."""
    today = now_kyiv().strftime("%d.%m.%Y")
    if _last_filter_date.get(telegram_id) == today:
        return
    try:
        await sheets.update_basic_filter_date(sid, date=today)
        _last_filter_date[telegram_id] = today
        logger.info(
            "basic_filter_date_updated",
            spreadsheet_id=sid,
            telegram_id=telegram_id,
            date=today,
        )
    except Exception:
        logger.exception(
            "basic_filter_update_failed",
            spreadsheet_id=sid,
            telegram_id=telegram_id,
        )
```

- [ ] **Step 4: Run full test suite**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing. Existing sheets report tests still work because `_try_update_filter` with empty `_last_filter_date` makes one API call then caches — same behavior from the test perspective.

---

### Task 3: Update spec + commit

**Files:**
- Modify: `docs/call/trainee/sheets-sync.md`

- [ ] **Step 1: Update sheets-sync.md**

Replace the "Daily Filter View" section at the end of `docs/call/trainee/sheets-sync.md` with:

```markdown
## Daily BasicFilter
При каждом disposition автоматически обновляется BasicFilter на листе "Результаты" — фильтрует колонку "Дата" по сегодняшнему дню. При открытии таблицы видны только строки за сегодня. Чтобы увидеть все — снять фильтр в заголовке колонки "Дата".
- Первый звонок за день → `update_basic_filter_date(sid, date=today)` → `setBasicFilter` API → фильтр обновлён
- Последующие звонки → дата в кэше → API не вызывается
- После рестарта/деплоя → кэш пустой → первый звонок обновит фильтр
- BasicFilter уже создан `set_basic_filter()` в `setup_header()` при создании таблицы. Не нужен отдельный шаг создания
```

- [ ] **Step 2: Run ruff**

```bash
ruff check --fix libs/google_sheets/client.py call_bot/services/sheets_report_service.py
ruff format libs/google_sheets/client.py call_bot/services/sheets_report_service.py
```

- [ ] **Step 3: Run full test suite**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing.

- [ ] **Step 4: Commit**

```bash
git add libs/google_sheets/client.py call_bot/services/sheets_report_service.py \
  tests/libs/google_sheets/test_client.py docs/call/trainee/sheets-sync.md
git commit -m "refactor(phase85): replace FilterView with BasicFilter for daily date filter

BasicFilter auto-applies when spreadsheet is opened (no manual selection).
Deleted 3 FilterView methods, added 1 update_basic_filter_date() method.
Simplified _try_update_filter() — one API call, no filter view ID tracking.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

## Self-Review

**1. Spec coverage:**
- ✅ `update_basic_filter_date()` new method (Task 1)
- ✅ Remove FilterView methods (Task 1)
- ✅ Remove `_filter_view_ids` (Task 2)
- ✅ Simplify `_try_update_filter()` (Task 2)
- ✅ Remove filter view creation from `_schedule_create_and_append` (Task 2)
- ✅ Update spec (Task 3)

**2. Placeholder scan:** No TBD/TODO. All code shown.

**3. Type consistency:**
- `update_basic_filter_date(spreadsheet_id, *, date) -> None` — consistent in client, test, and service caller
- `_last_filter_date: dict[int, str]` — unchanged, still used
- `_filter_view_ids` — fully removed from all locations
