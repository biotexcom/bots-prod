# Phase 73: last_call_cause + call button after disposition + FAIL/41 fix + Sheets improvements

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Save SIP cause code for analytics, add call button after certain dispositions, fix FAIL/41 display text, and improve Google Sheets (bilingual names, column trimming, emoji-only potential sheet).

**Architecture:** Four independent sub-features touching DB, card rendering, templates, and Sheets client. No new services — changes in existing layers (repo, render, templates, client). Migration adds `last_call_cause` column + updates 3 RPCs. Card rendering adds disposition-based call button logic. Sheets client gains auto-migration for old spreadsheets.

**Tech Stack:** Supabase (Postgres migration), aiogram (card rendering), gspread (Sheets client), structlog, stamina, pytest

---

## File Map

| File | Action | Purpose |
|------|--------|---------|
| `supabase/migrations/20260403_last_call_cause.sql` | Create | Migration: add column + update RPCs |
| `db/migrations/call_bot/last_call_cause.sql` | Create | Documentation copy of migration |
| `call_bot/repositories/protocols.py` | Modify | `ContactCallMarker.mark_called` + `mark_called_batch` — add `cause` param |
| `call_bot/repositories/contact_repo.py` | Modify | `mark_called` + `mark_called_batch` — pass cause to DB |
| `call_bot/api/routes/call_end.py` | Modify | Pass `cause` to `mark_called` |
| `call_bot/services/call_service.py` | Modify | Pass `cause` to `mark_called` in `refresh()` |
| `call_bot/services/batch_service.py` | Modify | Pass `cause` to `mark_called_batch` in `reconcile()` |
| `call_bot/features/trainee/templates/contact_card.py` | Modify | Add `call_result_dropped()` for FAIL/41, update `_RESULT_BY_COMBO` |
| `call_bot/features/trainee/render_card.py` | Modify | Add `_CALL_AFTER_DISPOSITIONS`, show call button after certain dispositions |
| `call_bot/features/trainee/templates/disposition.py` | Modify | Add `sheets_potential_icon()` — emoji-only for potential sheet |
| `libs/google_sheets/call_report.py` | Modify | Constants → `_t()` functions, `build_potential_row` takes `disposition_icon` |
| `libs/google_sheets/client.py` | Modify | `setup_header` — resize cols; `append_row` — auto-migrate old sheets |
| `call_bot/services/sheets_report_service.py` | Modify | Use new bilingual sheet names + emoji-only for potential |
| `docs/call/trainee/call.md` | Modify | FAIL/41 text, call button after disposition |
| `docs/call/trainee/contact-funnel.md` | Modify | Add "call after" column to disposition table |
| `docs/call/system/sip-cause-codes.md` | Modify | Split FAIL/1 vs FAIL/41 |
| `docs/call/trainee/sheets-sync.md` | Modify | Bilingual sheet names, emoji-only potential |

---

### Task 1: DB migration — `last_call_cause` column

**Files:**
- Create: `supabase/migrations/20260403_last_call_cause.sql`
- Create: `db/migrations/call_bot/last_call_cause.sql`

- [ ] **Step 1: Write migration SQL**

```sql
-- Phase 73: Add last_call_cause for analytics (state+cause vs disposition)

-- 1. Add column to contacts
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS last_call_cause integer;

-- 2. Add column to contacts_trash
ALTER TABLE call_bot.contacts_trash
    ADD COLUMN IF NOT EXISTS last_call_cause integer;

-- 3. Update mark_called — save cause alongside status
CREATE OR REPLACE FUNCTION call_bot.mark_called_batch(
    p_ids bigint[],
    p_statuses text[],
    p_causes integer[] DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF array_length(p_ids, 1) IS DISTINCT FROM array_length(p_statuses, 1) THEN
        RAISE EXCEPTION 'p_ids and p_statuses must have the same length';
    END IF;

    IF p_causes IS NOT NULL THEN
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status,
            last_call_cause = v.cause
        FROM unnest(p_ids, p_statuses, p_causes) AS v(id, status, cause)
        WHERE c.id = v.id;
    ELSE
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status
        FROM unnest(p_ids, p_statuses) AS v(id, status)
        WHERE c.id = v.id;
    END IF;
END;
$$;

-- 4. Update move_to_trash — copy last_call_cause to trash
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        phone, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause
    ) VALUES (
        v_contact.phone, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause
    );

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
```

Save this to both `supabase/migrations/20260403_last_call_cause.sql` and `db/migrations/call_bot/last_call_cause.sql`.

- [ ] **Step 2: Apply migration to test**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

- [ ] **Step 3: Apply migration to prod**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
supabase db push --linked
```

- [ ] **Step 4: Re-link to prod**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
```

---

### Task 2: Update `mark_called` — repo + protocol + callers

**Files:**
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/repositories/contact_repo.py`
- Modify: `call_bot/api/routes/call_end.py`
- Modify: `call_bot/services/call_service.py`
- Modify: `call_bot/services/batch_service.py`
- Test: `tests/call_bot/repositories/test_contact_repo.py`

- [ ] **Step 1: Write failing test for `mark_called` with cause**

In `tests/call_bot/repositories/test_contact_repo.py`, add:

```python
async def test_mark_called_saves_cause(supabase, cleanup_db):
    """mark_called should save both last_call_status and last_call_cause."""
    # Insert test contact
    await supabase.schema("call_bot").table("contacts").insert(
        {"phone": "+998900000001", "status": "assigned", "assigned_to": 111}
    ).execute()
    resp = await supabase.schema("call_bot").table("contacts").select("id").eq(
        "phone", "+998900000001"
    ).execute()
    cid = resp.data[0]["id"]

    repo = ContactRepository(supabase)
    await repo.mark_called(cid, "NOANSWER", cause=16)

    row = await supabase.schema("call_bot").table("contacts").select(
        "last_call_status, last_call_cause"
    ).eq("id", cid).execute()
    assert row.data[0]["last_call_status"] == "NOANSWER"
    assert row.data[0]["last_call_cause"] == 16
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/repositories/test_contact_repo.py::test_mark_called_saves_cause -v
```

Expected: FAIL — `mark_called()` doesn't accept `cause` yet.

- [ ] **Step 3: Update protocol**

In `call_bot/repositories/protocols.py`, change `ContactCallMarker`:

```python
@runtime_checkable
class ContactCallMarker(Protocol):
    """Webhook/card/refresh — mark contact as called."""

    async def mark_called(
        self, contact_id: int, last_call_status: str, *, cause: int | None = None
    ) -> None: ...
    async def mark_called_batch(
        self, updates: list[tuple[int, str, int | None]]
    ) -> None: ...
```

- [ ] **Step 4: Update `ContactRepository.mark_called`**

In `call_bot/repositories/contact_repo.py`:

```python
@_RETRY
async def mark_called(
    self, contact_id: int, last_call_status: str, *, cause: int | None = None
) -> None:
    """Mark single contact as called."""
    data: dict[str, object] = {
        "status": "called",
        "last_call_status": last_call_status,
    }
    if cause is not None:
        data["last_call_cause"] = cause
    await self._table().update(data).eq("id", contact_id).execute()
    logger.debug(
        "contact_marked_called",
        contact_id=contact_id,
        status=last_call_status,
        cause=cause,
    )
```

- [ ] **Step 5: Update `ContactRepository.mark_called_batch`**

```python
@_RETRY
async def mark_called_batch(self, updates: list[tuple[int, str, int | None]]) -> None:
    """Mark multiple contacts as called via single RPC call."""
    if not updates:
        return
    ids = [cid for cid, _, _ in updates]
    statuses = [status for _, status, _ in updates]
    causes = [cause for _, _, cause in updates]
    await (
        self._client.schema(DB_SCHEMA)
        .rpc(
            "mark_called_batch",
            {"p_ids": ids, "p_statuses": statuses, "p_causes": causes},
        )
        .execute()
    )
    logger.debug("contacts_marked_called_batch", count=len(updates))
```

- [ ] **Step 6: Run test — verify it passes**

```bash
pytest tests/call_bot/repositories/test_contact_repo.py::test_mark_called_saves_cause -v
```

- [ ] **Step 7: Update callers — webhook `call_end.py`**

In `call_bot/api/routes/call_end.py`, line ~110:

```python
# Before:
await call_marker.mark_called(contact_id, payload.call.state)
# After:
await call_marker.mark_called(contact_id, payload.call.state, cause=cause)
```

- [ ] **Step 8: Update callers — `call_service.py` refresh**

In `call_bot/services/call_service.py`, line ~189:

```python
# Before:
await self._call_marker.mark_called(contact_id, final.state)
# After:
await self._call_marker.mark_called(contact_id, final.state, cause=final.cause)
```

- [ ] **Step 9: Update callers — `batch_service.py` reconcile**

In `call_bot/services/batch_service.py`, `reconcile()` method, change tuple construction:

```python
# Before:
updates: list[tuple[int, str]] = []
for cid in assigned_ids:
    state = states.get(cid, _DEFAULT_STATE)
    if state.result is not None and state.result not in SYSTEM_ERRORS:
        updates.append((cid, state.result.value))
    elif state.before_call_error == CallError.WRONG_PHONE:
        updates.append((cid, "WRONG_PHONE"))

# After:
updates: list[tuple[int, str, int | None]] = []
for cid in assigned_ids:
    state = states.get(cid, _DEFAULT_STATE)
    if state.result is not None and state.result not in SYSTEM_ERRORS:
        updates.append((cid, state.result.value, state.cause))
    elif state.before_call_error == CallError.WRONG_PHONE:
        updates.append((cid, "WRONG_PHONE", None))
```

- [ ] **Step 10: Run all tests**

```bash
pytest tests/call_bot/ -x -v
```

Fix any broken test mocks that depend on `mark_called` / `mark_called_batch` tuple shape.

- [ ] **Step 11: Commit**

```bash
git add -A && git commit -m "feat: add last_call_cause to contacts + update mark_called"
```

---

### Task 3: FAIL/41 text fix

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Test: `tests/call_bot/features/trainee/test_card_templates.py` (or wherever card template tests live)

- [ ] **Step 1: Write failing test**

```python
def test_call_result_text_fail_41_shows_dropped():
    """FAIL/41 should show 'Звонок оборвался', not 'Неверный номер'."""
    text = ContactCardTemplates.call_result_text(
        unitalk_state="FAIL", seconds_talk=0, cause=41,
    )
    assert "оборвался" in text or "uzildi" in text
    assert "Неверный" not in text
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/features/trainee/ -k "fail_41" -v
```

Expected: FAIL — currently FAIL/41 returns `call_result_fail()` which has "Неверный номер".

- [ ] **Step 3: Add `call_result_dropped()` template + update combo map**

In `call_bot/features/trainee/templates/contact_card.py`:

Add new method:

```python
@staticmethod
def call_result_dropped() -> str:
    return _t(
        ru="💔 Звонок оборвался",
        uz="💔 Qo'ng'iroq uzildi",
    )
```

Update `_RESULT_BY_COMBO`:

```python
_RESULT_BY_COMBO: dict[tuple[str, int], _ResultFn] = {
    ("ANSWER", 16): lambda sec: ContactCardTemplates.call_result_reached(
        seconds_talk=sec,
    ),
    ("NOANSWER", 16): lambda _: ContactCardTemplates.call_result_no_answer(),
    ("BUSY", 17): lambda _: ContactCardTemplates.call_result_busy(),
    ("FAIL", 41): lambda _: ContactCardTemplates.call_result_dropped(),
    ("FAIL", 1): lambda _: ContactCardTemplates.call_result_dead_number(),
    ("NOMONEY", 16): lambda _: ContactCardTemplates.call_result_nomoney(),
    ("BUSYOUT", 16): lambda _: ContactCardTemplates.call_result_busyout(),
}
```

Also delete the now-unused `call_result_fail()` method (was only used for FAIL/41).

- [ ] **Step 4: Run test — verify it passes**

```bash
pytest tests/call_bot/features/trainee/ -k "fail_41" -v
```

- [ ] **Step 5: Run all card template tests**

```bash
pytest tests/call_bot/features/trainee/ -v
```

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "fix: FAIL/41 shows 'Звонок оборвался' instead of 'Неверный номер'"
```

---

### Task 4: Call button after disposition

**Files:**
- Modify: `call_bot/features/trainee/render_card.py`
- Test: `tests/call_bot/features/trainee/test_render_card.py`

- [ ] **Step 1: Write failing test**

```python
from call_bot.models.enums import Disposition

def test_call_button_shown_after_no_answer_disposition():
    """After no_answer disposition, call button should appear."""
    contact = make_contact(disposition=Disposition.NO_ANSWER)
    state = ContactState(result=CallResult.NOANSWER, seconds_talk=0, cause=16)
    _, flags = format_card_text(contact, state, disposition=Disposition.NO_ANSWER)
    assert flags.show_call is True
    assert flags.show_back is True

def test_call_button_hidden_after_wants_program_disposition():
    """After wants_program disposition, call button should NOT appear."""
    contact = make_contact(disposition=Disposition.WANTS_PROGRAM)
    state = ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16)
    _, flags = format_card_text(contact, state, disposition=Disposition.WANTS_PROGRAM)
    assert flags.show_call is False
    assert flags.show_back is True
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/call_bot/features/trainee/test_render_card.py -k "disposition" -v
```

- [ ] **Step 3: Add `_CALL_AFTER_DISPOSITIONS` + update logic**

In `call_bot/features/trainee/render_card.py`:

```python
_CALL_AFTER_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.NOT_TALKED,
        Disposition.NO_AUDIO,
        Disposition.NO_ANSWER,
        Disposition.BUSY,
    }
)
```

Update the `disposition is not None` branch in `format_card_text()`:

```python
# Disposition already selected -> show selected + back (+ call for certain dispositions)
if disposition is not None:
    header_result = ContactCardTemplates.section_call_result()
    header_choice = ContactCardTemplates.section_your_choice()
    return card_text, CardFlags(
        has_result=True,
        result_text=f"{header_result}\n{result_text}",
        selected_disposition=f"{header_choice}\n{DispositionTemplates.selected_text(disposition)}",
        show_back=True,
        show_call=disposition in _CALL_AFTER_DISPOSITIONS,
    )
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
pytest tests/call_bot/features/trainee/test_render_card.py -v
```

- [ ] **Step 5: Add parametrized test for all 13 dispositions**

```python
import pytest

@pytest.mark.parametrize(
    "disposition,expect_call",
    [
        (Disposition.NOT_TALKED, True),
        (Disposition.NO_AUDIO, True),
        (Disposition.NO_ANSWER, True),
        (Disposition.BUSY, True),
        (Disposition.PHONE_OFF, False),
        (Disposition.UNAVAILABLE, False),
        (Disposition.BLOCKED, False),
        (Disposition.REJECTED, False),
        (Disposition.WRONG_GENDER, False),
        (Disposition.NOT_EXISTS, False),
        (Disposition.WRONG_NUMBER, False),
        (Disposition.WANTS_PROGRAM, False),
        (Disposition.THINKING, False),
    ],
)
def test_call_button_after_disposition(disposition, expect_call):
    """Verify call button visibility for each disposition."""
    result = CallResult.ANSWER if disposition in ANSWER_DISPOSITIONS else CallResult.NOANSWER
    cause = 16 if result != CallResult.BUSY else 17
    state = ContactState(result=result, seconds_talk=0, cause=cause)
    contact = make_contact(disposition=disposition)
    _, flags = format_card_text(contact, state, disposition=disposition)
    assert flags.show_call is expect_call
```

- [ ] **Step 6: Run full test suite**

```bash
pytest tests/call_bot/features/trainee/ -v
```

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "feat: show call button after not_talked/no_audio/no_answer/busy disposition"
```

---

### Task 5: Google Sheets — bilingual names + column trimming + auto-migration

**Files:**
- Modify: `libs/google_sheets/call_report.py`
- Modify: `libs/google_sheets/client.py`
- Modify: `call_bot/services/sheets_report_service.py`
- Test: `tests/libs/google_sheets/test_call_report.py`
- Test: `tests/libs/google_sheets/test_client.py`

- [ ] **Step 1: Write failing test for bilingual sheet titles**

In `tests/libs/google_sheets/test_call_report.py`:

```python
from libs.i18n import _lang_var

def test_results_sheet_title_russian():
    _lang_var.set("ru")
    assert results_sheet_title() == "Результаты"

def test_results_sheet_title_uzbek():
    _lang_var.set("uz")
    assert results_sheet_title() == "Natijalar"

def test_potential_sheet_title_russian():
    _lang_var.set("ru")
    assert potential_sheet_title() == "Потенциальные"

def test_potential_sheet_title_uzbek():
    _lang_var.set("uz")
    assert potential_sheet_title() == "Potentsial"
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
pytest tests/libs/google_sheets/test_call_report.py -k "sheet_title" -v
```

- [ ] **Step 3: Convert constants to bilingual functions**

In `libs/google_sheets/call_report.py`, replace:

```python
RESULTS_SHEET_TITLE = "Результаты"
POTENTIAL_SHEET_TITLE = "Потенциальные"
```

With:

```python
def results_sheet_title() -> str:
    """Bilingual results sheet name."""
    return _t(ru="Результаты", uz="Natijalar")


def potential_sheet_title() -> str:
    """Bilingual potential sheet name."""
    return _t(ru="Потенциальные", uz="Potentsial")
```

- [ ] **Step 4: Update all imports**

In `call_bot/services/sheets_report_service.py`, change:

```python
# Before:
from libs.google_sheets.call_report import (
    POTENTIAL_SHEET_TITLE,
    RESULTS_SHEET_TITLE,
    ...
)

# After:
from libs.google_sheets.call_report import (
    potential_sheet_title,
    results_sheet_title,
    ...
)
```

Replace all usages:
- `RESULTS_SHEET_TITLE` → `results_sheet_title()`
- `POTENTIAL_SHEET_TITLE` → `potential_sheet_title()`

- [ ] **Step 5: Run tests — verify bilingual titles pass**

```bash
pytest tests/libs/google_sheets/test_call_report.py -v
```

- [ ] **Step 6: Write failing test for `setup_header` column trimming**

In `tests/libs/google_sheets/test_client.py`:

```python
def test_setup_header_trims_columns(mock_gc):
    """setup_header should resize worksheet to match header count."""
    client = GoogleSheetsClient.__new__(GoogleSheetsClient)
    client._gc = mock_gc
    client._spreadsheets = {}

    ws = MagicMock()
    sh = MagicMock()
    sh.sheet1 = ws
    mock_gc.open_by_key.return_value = sh

    headers = ["A", "B", "C", "D", "E"]
    asyncio.run(client.setup_header("sid", headers, sheet_title="Test"))

    ws.resize.assert_called_once_with(cols=5)
```

- [ ] **Step 7: Add `resize(cols=len(hdr))` to `setup_header`**

In `libs/google_sheets/client.py`, modify `_setup()` inside `setup_header`:

```python
def _setup(worksheet: gspread.Worksheet, hdr: list[str], title: str) -> None:
    if title:
        worksheet.update_title(title)
    worksheet.append_row(hdr, value_input_option=ValueInputOption.raw)
    worksheet.freeze(rows=1)
    worksheet.format("1:1", {"textFormat": {"bold": True}})
    worksheet.set_basic_filter()
    worksheet.resize(cols=len(hdr))
```

- [ ] **Step 8: Write failing test for auto-migration in `append_row`**

```python
def test_append_row_migrates_old_sheet_name(mock_gc):
    """append_row should rename 'Лист1' to expected title and trim columns."""
    client = GoogleSheetsClient.__new__(GoogleSheetsClient)
    client._gc = mock_gc
    client._spreadsheets = {}

    ws = MagicMock()
    ws.title = "Лист1"
    ws.col_count = 26
    sh = MagicMock()
    sh.sheet1 = ws
    mock_gc.open_by_key.return_value = sh

    asyncio.run(client.append_row("sid", ["data"], expected_title="Результаты", expected_cols=15))

    ws.update_title.assert_called_once_with("Результаты")
    ws.resize.assert_called_once_with(cols=15)
```

- [ ] **Step 9: Add auto-migration to `append_row`**

In `libs/google_sheets/client.py`, modify `append_row`:

```python
@stamina.retry(on=_RETRY_ON, attempts=5, timeout=75)
async def append_row(
    self,
    spreadsheet_id: str,
    row: list[str],
    *,
    expected_title: str = "",
    expected_cols: int = 0,
) -> None:
    """Append data row to first sheet. Auto-migrates old sheet names."""
    sh = await self._get_spreadsheet(spreadsheet_id)
    ws = sh.sheet1

    def _append(
        worksheet: gspread.Worksheet,
    ) -> None:
        # Auto-migrate: rename "Лист1"/"Sheet1" and trim columns
        if expected_title and worksheet.title in {"Лист1", "Sheet1"}:
            old_title = worksheet.title
            worksheet.update_title(expected_title)
            if expected_cols:
                worksheet.resize(cols=expected_cols)
            logger.info(
                "sheet_migrated",
                spreadsheet_id=spreadsheet_id,
                old_title=old_title,
                new_title=expected_title,
            )
        worksheet.append_row(row, value_input_option=ValueInputOption.raw)

    await self._with_evict(
        spreadsheet_id,
        lambda: asyncio.to_thread(_append, ws),
    )
    logger.debug("spreadsheet_row_appended", spreadsheet_id=spreadsheet_id)
```

- [ ] **Step 10: Update `sheets_report_service.py` to pass `expected_title` and `expected_cols`**

In `_schedule_append`:

```python
async def _task() -> None:
    try:
        await self._sheets.append_row(
            sid,
            row,
            expected_title=results_sheet_title(),
            expected_cols=len(headers()),
        )
    except _SHEETS_RETRY_ON:
        logger.exception("sheets_append_failed", contact_id=contact_id)
```

And in `_schedule_create_and_append`, the `append_row` call inside the lock:

```python
await sheets.append_row(
    new_sid,
    row,
    expected_title=results_sheet_title(),
    expected_cols=len(hdr),
)
```

Also in the re-check branch:

```python
await sheets.append_row(
    fresh.spreadsheet_id,
    row,
    expected_title=results_sheet_title(),
    expected_cols=len(hdr),
)
```

- [ ] **Step 11: Run all Sheets tests**

```bash
pytest tests/libs/google_sheets/ tests/call_bot/services/test_sheets_report_service.py -v
```

- [ ] **Step 12: Commit**

```bash
git add -A && git commit -m "feat: bilingual sheet names + column trimming + auto-migration for old spreadsheets"
```

---

### Task 6: Google Sheets — emoji-only potential disposition

**Files:**
- Modify: `call_bot/features/trainee/templates/disposition.py`
- Modify: `libs/google_sheets/call_report.py`
- Modify: `call_bot/services/sheets_report_service.py`
- Test: `tests/call_bot/features/trainee/test_disposition_templates.py`
- Test: `tests/libs/google_sheets/test_call_report.py`

- [ ] **Step 1: Write failing test for `sheets_potential_icon`**

```python
def test_sheets_potential_icon_wants_program():
    assert DispositionTemplates.sheets_potential_icon("wants_program") == "🟢"

def test_sheets_potential_icon_thinking():
    assert DispositionTemplates.sheets_potential_icon("thinking") == "💬"

def test_sheets_potential_icon_unknown_returns_fallback():
    assert DispositionTemplates.sheets_potential_icon("rejected") == "❓"
```

- [ ] **Step 2: Run test — verify it fails**

```bash
pytest tests/call_bot/features/trainee/ -k "sheets_potential" -v
```

- [ ] **Step 3: Add `sheets_potential_icon` to `DispositionTemplates`**

In `call_bot/features/trainee/templates/disposition.py`:

```python
@staticmethod
def sheets_potential_icon(disposition: str) -> str:
    """Emoji-only for Google Sheets 'Потенциальные' Qaror column."""
    return _SHEETS_POTENTIAL_ICON.get(disposition, "❓")
```

And at module level:

```python
_SHEETS_POTENTIAL_ICON: dict[str, str] = {
    "wants_program": "🟢",
    "thinking": "💬",
}
```

- [ ] **Step 4: Run test — verify it passes**

```bash
pytest tests/call_bot/features/trainee/ -k "sheets_potential" -v
```

- [ ] **Step 5: Update `sheets_report_service.py` to use emoji for potential row**

In `call_bot/services/sheets_report_service.py`, in the `report()` method, change the `p_row` construction:

```python
# Before:
p_row: list[str] | None = None
if disposition in _POTENTIAL_DISPOSITIONS:
    p_row = build_potential_row(
        ...,
        disposition_text=disposition_text,
    )

# After:
p_row: list[str] | None = None
if disposition in _POTENTIAL_DISPOSITIONS:
    p_icon = DispositionTemplates.sheets_potential_icon(disposition)
    p_row = build_potential_row(
        ...,
        disposition_text=p_icon,
    )
```

- [ ] **Step 6: Run all Sheets tests**

```bash
pytest tests/call_bot/services/test_sheets_report_service.py tests/libs/google_sheets/ -v
```

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "feat: emoji-only disposition in potential Google Sheets"
```

---

### Task 7: Update specs and rules

**Files:**
- Modify: `docs/call/trainee/call.md`
- Modify: `docs/call/trainee/contact-funnel.md`
- Modify: `docs/call/system/sip-cause-codes.md`
- Modify: `docs/call/trainee/sheets-sync.md`
- Modify: `.claude/rules/database.md`
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/handlers.md`

- [ ] **Step 1: Update `docs/call/system/sip-cause-codes.md`**

Split FAIL/1 vs FAIL/41 in the results table:

| # | state | cause | Текст RU | Текст UZ | 📞 | ... |
|---|-------|-------|----------|----------|-----|-----|
| 4 | FAIL | 41 | 💔 Звонок оборвался | 💔 Qo'ng'iroq uzildi | Нет | ... |
| 5 | FAIL | 1 | ❌ Номер не существует или не обслуживается | ❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi | Нет | ... |

Update rule 6: "FAIL/41 = звонок оборвался — временный сбой сети (Temporary Failure). Кнопка 📞 не показывается (пока нет данных — ждём `last_call_cause` аналитику)."

- [ ] **Step 2: Update `docs/call/trainee/call.md`**

1. Fix FAIL/41 row to show "💔 Звонок оборвался"
2. Add "call after disposition" rules: after disposition selected, 📞 shown for `not_talked`, `no_audio`, `no_answer`, `busy`

- [ ] **Step 3: Update `docs/call/trainee/contact-funnel.md`**

Add "📞 после" column to the disposition summary table:

| Disposition | ... | 📞 после |
|---|---|---|
| `wants_program` | ... | Нет |
| `thinking` | ... | Нет |
| `not_talked` | ... | Да |
| `no_audio` | ... | Да |
| `no_answer` | ... | Да |
| `busy` | ... | Да |
| `phone_off` | ... | Нет |
| ... | ... | Нет |

- [ ] **Step 4: Update `docs/call/trainee/sheets-sync.md`**

1. Sheet names: "Результаты" / "Natijalar", "Потенциальные" / "Potentsial"
2. Potential Qaror column: emoji only (🟢, 💬)
3. Auto-migration: old "Лист1" renamed on next append

- [ ] **Step 5: Update `.claude/rules/database.md`**

Add: "`last_call_cause` (`integer`, nullable) in `contacts` and `contacts_trash` — SIP cause code for analytics"

- [ ] **Step 6: Update `.claude/rules/project-structure.md`**

No new files — only modifications.

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "docs: Phase 73 specs — FAIL/41 text, call after disposition, sheets improvements"
```

---

## Known Risks & Mitigations

### 1. Breaking change: `mark_called_batch` tuple shape
`list[tuple[int, str]]` → `list[tuple[int, str, int | None]]` — NOT backward-compatible at Python level. All callers (only `batch_service.py:reconcile`) must update simultaneously.

**Mitigation:** DB migration (Task 1) deploys FIRST — RPC `p_causes DEFAULT NULL` accepts old code without third param. Then code deploys (Task 2) — all callers updated in one task. Task 2 Step 10 explicitly fixes broken test mocks.

### 2. Deleted method: `call_result_fail()`
`call_result_fail()` in `contact_card.py` is replaced by `call_result_dropped()` for FAIL/41. The old method is deleted (YAGNI — no other callers).

**Mitigation:** Before deleting, verify no other code references `call_result_fail` (grep). The `_RESULT_BY_COMBO` dict was its ONLY consumer.

### 3. `append_row` signature change (backward-compatible)
New keyword-only params `expected_title: str = ""`, `expected_cols: int = 0`. Default values mean existing callers without these params work unchanged — no migration check runs (empty string is falsy).

**Mitigation:** None needed — fully backward-compatible. Tests for existing `append_row` behavior pass without changes.

---

## Self-Review Checklist

1. **Spec coverage:**
   - ✅ `last_call_cause` added to both tables + `mark_called` + `mark_called_batch` + `move_to_trash`
   - ✅ Call button after disposition — 4 show, 9 hide
   - ✅ FAIL/41 text fix — `💔 Звонок оборвался`
   - ✅ Bilingual sheet names — `_t()` functions
   - ✅ Column trimming — `resize(cols=len(hdr))` in `setup_header`
   - ✅ Auto-migration — `append_row` renames "Лист1"
   - ✅ Emoji-only potential — `sheets_potential_icon()`
   - ✅ Specs updated

2. **Placeholder scan:** No TBD/TODO. All code shown. All commands given.

3. **Type consistency:**
   - `mark_called(contact_id, status, *, cause=None)` — consistent in protocol, repo, callers
   - `mark_called_batch(updates: list[tuple[int, str, int | None]])` — consistent everywhere
   - `results_sheet_title()` / `potential_sheet_title()` — function calls, not constants
   - `sheets_potential_icon(disposition)` → `str` — used in service for potential row
