# Phase S1a — Google Sheets Demontage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove all Google Sheets integration from call_bot (service, provider, protocol, dependency, column, env vars, pyproject dep). Leave `add_trainee` flow and all other DB columns (`email`, `email_password`, `unitalk_*`, `sip_line`) untouched. After this phase the codebase has zero Google Sheets references; managers table has 12 columns; selection pipeline (Phase S1b) builds on a clean base.

**Architecture:** Pure deletion work — no new abstractions introduced. Order is leaf-first: handler call sites → service → provider → protocol → error class → libs package → Dishka wiring → model+repo field → settings+env → dependency → DB migration → specs/rules. Each task keeps `pytest tests/call_bot/ tests/libs/` green and commits atomically.

**Tech Stack:** Python 3.13+, asyncpg, Dishka, FastAPI, aiogram, pytest. No new tooling.

**Constraint (user-confirmed):** `add_trainee` flow (6 steps: get_id → get_passport → get_pseudonym → get_email → get_password → get_sip) is NOT modified by this phase. The stub's "5 → 3" is obsolete — add_trainee stays as-is.

---

### Task 1: Remove `sheets_reporter` from disposition handler + tests

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Modify: `tests/call_bot/features/trainee/test_disposition_handler.py`

- [ ] **Step 1: Delete `TestOnReportDone` class + `_make_done_task` + dead imports from test**

In `tests/call_bot/features/trainee/test_disposition_handler.py` remove:
- Line 5: `import asyncio`
- Line 7: change to `from unittest.mock import AsyncMock` (drop `MagicMock`, `patch`)
- Line 12: `from call_bot.errors import ContactNotFoundError, NoEmailError` → `from call_bot.errors import ContactNotFoundError`
- Lines 269-359: entire `_make_done_task` function + `TestOnReportDone` class

- [ ] **Step 2: Run the test file — confirm only `TestOnDisposition` remains and still green**

```bash
pytest tests/call_bot/features/trainee/test_disposition_handler.py -v
```

Expected: 7 tests pass (was 12), no `TestOnReportDone` in output.

- [ ] **Step 3: Simplify `disposition.py` — drop sheets plumbing**

Replace the full body of `call_bot/features/trainee/handlers/disposition.py` with:

```python
"""Disposition handler — on_disposition callback."""

from __future__ import annotations

from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import fire_and_forget_render
from call_bot.services.protocols import CardDataFetcher, DispositionApplier
from libs.config import Settings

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
        card_fetcher: FromDishka[CardDataFetcher],
        settings: FromDishka[Settings],
    ) -> None:
        """Handle disposition button click."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        assert callback_data.value is not None

        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id
        disposition = callback_data.value

        _not_found = False
        try:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except* ContactNotFoundError:
            _not_found = True
        if _not_found:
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

        patched_contact = replace(data.contact, disposition=disposition)
        fresh_data = replace(data, contact=patched_contact)

        fire_and_forget_render(
            callback.bot,
            telegram_id,
            fresh_data,
            webapp_url=settings.call.webapp_url,
        )

    return router
```

Dropped: `asyncio`, `NoEmailError`, `DispositionReporter`, `primary_phone`, `schedule_delete` imports; `_pending_reports` module var; `_on_report_done`; `sheets_reporter` FromDishka param; `_notify` nested callable; `asyncio.create_task(sheets_reporter.report(...))` block.

- [ ] **Step 4: Run full call_bot + libs test suite**

```bash
pytest tests/call_bot/ tests/libs/
```

Expected: all pass. Count should decrease by 5 (removed `TestOnReportDone`).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py tests/call_bot/features/trainee/test_disposition_handler.py
git commit -m "refactor(s1a): drop sheets_reporter from disposition handler"
```

---

### Task 2: Remove `sheets_reporter` from webapp contact endpoint + tests

**Files:**
- Modify: `call_bot/api/routes/webapp/contact.py`
- Modify: `tests/call_bot/api/webapp/test_contact.py`

- [ ] **Step 1: Simplify `tests/call_bot/api/webapp/test_contact.py`**

- Line 22: `from call_bot.services.protocols import (...)` — drop `DispositionReporter`
- Lines 52-61: `_MockContactProvider.__init__` — drop `reporter` param + `self._reporter`
- Lines 71-73: remove `disposition_reporter` `@provide` method
- Lines 96-117: `_make_app` — drop `reporter` param + pass-through
- Lines 122-139: `test_creates_contact_returns_id` — drop `reporter = ...` + `reporter=reporter` kwarg
- Lines 194-240: delete `test_fires_background_sheets_report` + `test_report_uses_primary_phone_not_first` in full

- [ ] **Step 2: Run test file — confirm 5 tests pass (was 7)**

```bash
pytest tests/call_bot/api/webapp/test_contact.py -v
```

- [ ] **Step 3: Simplify `call_bot/api/routes/webapp/contact.py`**

Replace the full file with:

```python
"""Webapp contact creation endpoint — POST /api/webapp/contact."""

from __future__ import annotations

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException

from call_bot.api.routes.webapp.auth import get_telegram_user
from call_bot.api.routes.webapp.schemas import (
    ContactCreateRequest,
    TelegramUser,
)
from call_bot.errors import PhoneValidationError
from call_bot.services.contact_form_service import PhoneUpdate
from call_bot.services.protocols import ContactCreator

logger = structlog.get_logger(__name__)

router = APIRouter(route_class=DishkaRoute)

_get_user = Depends(get_telegram_user)


@router.post("/contact")
async def create_contact(
    body: ContactCreateRequest,
    user: TelegramUser = _get_user,
    contact_creator: FromDishka[ContactCreator] = ...,  # type: ignore[assignment]
) -> dict[str, int]:
    """Create a new contact assigned to the authenticated trainee."""
    phone_updates = [
        PhoneUpdate(
            phone=p.phone,
            country_code=p.country_code,
            is_primary=p.is_primary,
            has_telegram=p.has_telegram,
            telegram_username=p.telegram_username,
            has_whatsapp=p.has_whatsapp,
        )
        for p in body.phones
    ]
    try:
        contact_id = await contact_creator.create_contact(
            telegram_id=user.id,
            name=body.name,
            city=body.city,
            age=body.age,
            height=body.height,
            weight=body.weight,
            children_count=body.children_count,
            cesarean_count=body.cesarean_count,
            blood_type=body.blood_type,
            phones=phone_updates,
        )
    except PhoneValidationError as e:
        raise HTTPException(status_code=422, detail=e.message) from None

    logger.info("contact_created", contact_id=contact_id, user_id=user.id)
    return {"contact_id": contact_id}
```

Dropped: `asyncio`, `NoEmailError`, `DispositionReporter`, `_lang_var` imports; `_pending_reports`; `_on_report_done`; `sheets_reporter` DI; `primary` phone lookup; `asyncio.create_task(sheets_reporter.report_manual_add(...))` block.

- [ ] **Step 4: Run suite**

```bash
pytest tests/call_bot/ tests/libs/
```

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/webapp/contact.py tests/call_bot/api/webapp/test_contact.py
git commit -m "refactor(s1a): drop sheets_reporter from webapp contact endpoint"
```

---

### Task 3: Delete `SheetsReportService` + its provider + dedicated tests

**Files:**
- Delete: `call_bot/services/sheets_report_service.py`
- Delete: `call_bot/providers/sheets_report.py`
- Delete: `tests/call_bot/services/test_sheets_report_service.py`
- Delete: `tests/call_bot/providers/test_sheets_report_provider.py`

- [ ] **Step 1: Delete the four files**

```bash
rm call_bot/services/sheets_report_service.py
rm call_bot/providers/sheets_report.py
rm tests/call_bot/services/test_sheets_report_service.py
rm tests/call_bot/providers/test_sheets_report_provider.py
```

The auto-discovery in `call_bot/providers/__init__.py` scans the directory — deleting the provider file is sufficient. No manual unregister.

- [ ] **Step 2: Grep sanity — confirm no remaining references**

```bash
grep -rn "SheetsReportService\|SheetsReportProvider\|sheets_report_service\|sheets_report" --include="*.py" .
```

Expected: zero matches.

- [ ] **Step 3: Run suite**

```bash
pytest tests/call_bot/ tests/libs/
```

Expected: pass, total test count drops by the number of tests in the two deleted test files.

- [ ] **Step 4: Commit**

```bash
git commit -am "refactor(s1a): delete SheetsReportService + provider"
```

---

### Task 4: Remove `DispositionReporter` protocol + `NoEmailError`

**Files:**
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/errors.py`

- [ ] **Step 1: Edit `call_bot/services/protocols.py`**

Remove the entire `DispositionReporter` protocol block (currently lines 135–163):

```python
@runtime_checkable
class DispositionReporter(Protocol):
    """After disposition — write result row to Google Sheets."""

    async def report(...) -> None: ...
    async def report_manual_add(...) -> None: ...
```

Do **not** delete the `Callable`, `Awaitable` imports unless they are now unused — confirm via grep inside the file. They ARE used elsewhere (form reader/writer signatures) — leave them.

- [ ] **Step 2: Edit `call_bot/errors.py`**

- Remove `"NoEmailError",` line from `__all__`
- Delete the `NoEmailError` class (currently lines 86–91)

- [ ] **Step 3: Grep sanity**

```bash
grep -rn "DispositionReporter\|NoEmailError" --include="*.py" .
```

Expected: zero matches (everything was already removed in Tasks 1–3).

- [ ] **Step 4: Run suite + commit**

```bash
pytest tests/call_bot/ tests/libs/
git commit -am "refactor(s1a): remove DispositionReporter protocol + NoEmailError"
```

---

### Task 5: Delete `libs/google_sheets/` package + provider + tests + unwire from main.py

**Files:**
- Delete: `libs/google_sheets/__init__.py`, `libs/google_sheets/client.py`, `libs/google_sheets/call_report.py`
- Delete: `libs/providers/google_sheets.py`
- Delete (entire directory): `tests/libs/google_sheets/`
- Modify: `libs/providers/__init__.py`
- Modify: `main.py`

- [ ] **Step 1: Delete the library + its tests**

```bash
rm -rf libs/google_sheets/
rm libs/providers/google_sheets.py
rm -rf tests/libs/google_sheets/
```

- [ ] **Step 2: Update `libs/providers/__init__.py`**

Replace file content with:

```python
"""Shared infrastructure providers for all bots."""

from dishka import Provider

from libs.providers.infra import InfraProvider
from libs.providers.ocr import OcrInfraProvider


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots."""
    return [
        InfraProvider(),
        OcrInfraProvider(),
    ]
```

- [ ] **Step 3: Update `main.py`**

In `main.py`:
- Delete line 35: `from libs.google_sheets import GoogleSheetsClient`
- Delete line 73: `await container.get(GoogleSheetsClient)` (the startup warm-up call)

- [ ] **Step 4: Grep sanity**

```bash
grep -rn "libs.google_sheets\|GoogleSheetsClient\|GoogleSheetsProvider" --include="*.py" .
grep -rn "gspread\|google_auth_oauthlib\|google.auth" --include="*.py" .
```

Expected: zero matches (first grep), zero matches (second grep — these are library imports only used by the now-deleted `client.py`).

- [ ] **Step 5: Run suite + commit**

```bash
pytest tests/call_bot/ tests/libs/
git add libs/ main.py
git rm -r libs/google_sheets tests/libs/google_sheets libs/providers/google_sheets.py
git commit -m "refactor(s1a): delete libs/google_sheets package"
```

---

### Task 6: Remove `ManagerSpreadsheetWriter` + `spreadsheet_id` from Manager + repo

**Files:**
- Modify: `libs/repositories/protocols.py`
- Modify: `libs/models/manager.py`
- Modify: `call_bot/repositories/manager_repo.py`
- Modify: `call_bot/providers/manager.py`
- Modify: `tests/libs/repositories/` (manager repo tests) + `tests/libs/models/` (Manager model tests)

- [ ] **Step 1: `libs/repositories/protocols.py` — remove `ManagerSpreadsheetWriter`**

Delete the `ManagerSpreadsheetWriter` protocol block (currently lines 52–60).

- [ ] **Step 2: `libs/models/manager.py` — remove `spreadsheet_id` field**

Delete line 24: `spreadsheet_id: str | None = None`. Resulting model has 12 fields.

- [ ] **Step 3: `call_bot/repositories/manager_repo.py` — clean columns + method**

- In `_ALLOWED_COLUMNS` (lines 21–25): remove `"spreadsheet_id",`
- Delete `update_spreadsheet_id` method entirely (lines 98–103)

- [ ] **Step 4: `call_bot/providers/manager.py` — drop `ManagerSpreadsheetWriter` from AnyOf**

Replace file content with:

```python
"""Manager DI provider — asyncpg Pool-based, auto-discovered."""

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from libs.repositories.protocols import (
    ManagerActiveWriter,
    ManagerAuthChecker,
    ManagerBulkDeleter,
    ManagerBulkWriter,
    ManagerListReader,
    ManagerRoleReader,
)


class ManagerProvider(Provider):
    """REQUEST scope: ManagerRepository exposed as concrete + protocols."""

    scope = Scope.REQUEST

    @provide
    def manager_repo(
        self,
        pool: asyncpg.Pool,
    ) -> AnyOf[
        ManagerRepository,
        ManagerAuthChecker,
        ManagerRoleReader,
        ManagerListReader,
        ManagerActiveWriter,
        ManagerBulkWriter,
        ManagerBulkDeleter,
    ]:
        return ManagerRepository(pool)
```

- [ ] **Step 5: Update tests**

Before editing, enumerate:

```bash
grep -rn "spreadsheet_id\|ManagerSpreadsheetWriter\|update_spreadsheet_id" tests/ --include="*.py"
```

For each hit:
- Test files constructing `Manager(...)`/`Manager.model_validate({...})` with `spreadsheet_id=...` → drop the kwarg
- Test file for `update_spreadsheet_id` method → delete the test
- DB repo tests inserting via raw SQL with `spreadsheet_id` column → drop the column from the INSERT

Run after each fix:

```bash
pytest tests/call_bot/ tests/libs/
```

- [ ] **Step 6: Commit**

```bash
git commit -am "refactor(s1a): drop spreadsheet_id from Manager model + repo + protocol"
```

---

### Task 7: Clean settings + env + pyproject deps

**Files:**
- Modify: `libs/config.py`
- Modify: `.env.example`
- Modify: `pyproject.toml`
- User-manual: `.env`, `.env.test` (document in task — not committed)

- [ ] **Step 1: `libs/config.py` — remove 6 Sheets fields + validator guard**

In the `Settings` class (lines 81–87), delete:

```python
# Google Sheets (Service Account) — shared by all bots
google_service_account_path: str = ""
sheets_manager_email: str = ""
sheets_folder_id: str = ""
# Google OAuth2 — for creating spreadsheets (service account has quota=0)
google_oauth_client_id: str = ""
google_oauth_client_secret: str = ""
google_oauth_refresh_token: str = ""
```

In `_check_prod_required` (inside the `required` dict, ~line 115): remove the line:

```python
"google_service_account_path": self.google_service_account_path,
```

- [ ] **Step 2: `.env.example` — remove Google Sheets section**

Delete lines 35–38:

```
# Google Sheets (Service Account)
# GOOGLE_SERVICE_ACCOUNT_PATH=/path/to/service_account.json
# SHEETS_MANAGER_EMAIL=manager@gmail.com
# SHEETS_FOLDER_ID=your-google-drive-folder-id
```

- [ ] **Step 3: `pyproject.toml` — remove dependencies**

In `[project].dependencies` (lines 10–34), remove:
- Line 28: `"gspread>=6.2.0",`
- Line 29: `"google-auth-oauthlib>=1.2.0",`

Keep `google-genai` (used by Gemini OCR), `boto3` (Textract).

- [ ] **Step 4: Re-lock dependencies**

```bash
uv lock
```

This rewrites `uv.lock` — `gspread`, `google-auth`, `google-auth-oauthlib`, `oauth2client`, and transitively-unused packages drop out.

- [ ] **Step 5: Run full call_bot + libs suite**

```bash
pytest tests/call_bot/ tests/libs/
```

Expected: pass. If a config-dependent test fails, fix the test (likely a test that hard-codes the now-removed field).

- [ ] **Step 6: Document user-side cleanup + commit**

User manually removes `GOOGLE_SERVICE_ACCOUNT_PATH`, `SHEETS_MANAGER_EMAIL`, `SHEETS_FOLDER_ID`, `GOOGLE_OAUTH_*` keys from local `.env` and `.env.test` after this commit lands — Pydantic's `extra="ignore"` means stale keys don't break runtime, but cleaning up keeps the files minimal. Server `.env` (AWS mirror) cleaned at deploy time.

```bash
git add libs/config.py .env.example pyproject.toml uv.lock
git commit -m "refactor(s1a): drop Sheets settings + gspread dependency"
```

---

### Task 8: Migration `002_remove_sheets.sql`

**Files:**
- Create: `db/migrations/call_bot/002_remove_sheets.sql`
- Modify: `tests/libs/test_migrate.py` (add regression test)

- [ ] **Step 1: Write the failing test**

In `tests/libs/test_migrate.py` add:

```python
async def test_migration_002_drops_spreadsheet_id(test_pool: asyncpg.Pool) -> None:
    """002_remove_sheets drops managers.spreadsheet_id; idempotent."""
    await run_migrations(test_pool)

    # Column must not exist post-migration
    has_col = await test_pool.fetchval(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.columns "
        "  WHERE table_schema = 'call_bot' "
        "    AND table_name = 'managers' "
        "    AND column_name = 'spreadsheet_id'"
        ")"
    )
    assert has_col is False

    # Idempotent: second run does not error
    await run_migrations(test_pool)
```

Use the existing `test_pool` fixture pattern from other migrate tests in the file. The module is already marked `pytestmark = pytest.mark.xdist_group("db")` — confirm before adding.

- [ ] **Step 2: Run — expect FAIL**

```bash
pytest tests/libs/test_migrate.py::test_migration_002_drops_spreadsheet_id -v
```

Expected: `AssertionError` (column still exists; 002 not written yet).

- [ ] **Step 3: Write `002_remove_sheets.sql`**

Create `db/migrations/call_bot/002_remove_sheets.sql`:

```sql
-- 002_remove_sheets.sql
-- Phase S1a: Google Sheets demontage.
-- Drop managers.spreadsheet_id — no longer used after Sheets reporting removal.
-- Idempotent via IF EXISTS. DROP COLUMN is fast on this small table
-- (≤ dozens of rows) — ACCESS EXCLUSIVE lock acquired for milliseconds.

ALTER TABLE call_bot.managers DROP COLUMN IF EXISTS spreadsheet_id;
```

- [ ] **Step 4: Run — expect PASS**

```bash
pytest tests/libs/test_migrate.py::test_migration_002_drops_spreadsheet_id -v
```

- [ ] **Step 5: Full suite**

```bash
pytest tests/call_bot/ tests/libs/
```

- [ ] **Step 6: Commit**

```bash
git add db/migrations/call_bot/002_remove_sheets.sql tests/libs/test_migrate.py
git commit -m "feat(s1a): migration 002 drops managers.spreadsheet_id"
```

**⚠ Rollback note (read before deploying this migration to prod):**

`DROP COLUMN` is data-destructive. Production `call_bot.managers.spreadsheet_id` currently holds spreadsheet IDs for existing trainees. After this migration runs on prod, those IDs are permanently gone from the DB (the spreadsheets themselves stay in Google Drive under the owner's account — just no longer tracked by the app). This is intentional for Phase S1a, but means **code rollback alone cannot restore the pre-S1a state on prod.** If rollback is needed after Task 8 ships:

1. `git revert` the code commits (restores old code but not the DB column)
2. Write a one-off recovery migration re-adding `spreadsheet_id text` column (empty values — IDs are lost)
3. Restore IDs from last DB backup if needed

Pre-deploy: verify the latest automated pg_dump backup is fresh (< 24h) before Task 10's `git merge master → main` push.

---

### Task 9: Update specs + rules

**Files:**
- Modify: `docs/call/rules.md`, `docs/call/trainee/*.md`, `docs/call/topic/*.md` (grep first)
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/database.md`
- Modify: `.claude/rules/dependency-injection.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/development-plan.md` (mark Phase S1a DONE)

- [ ] **Step 1: Enumerate spec files referencing Sheets**

```bash
grep -rln "Google Sheets\|spreadsheet\|таблиц\|Результаты\|Потенциальные\|sheets_reporter" docs/call/
```

For each file, replace Sheets references with "данные в БД, отчёты owner через SQL" (or remove the section outright if the whole paragraph was about Sheets).

- [ ] **Step 2: `.claude/rules/project-structure.md`**

Remove from the file tree:
- `libs/google_sheets/` block (3 files)
- `libs/providers/google_sheets.py` line
- `call_bot/services/sheets_report_service.py` line
- `call_bot/providers/sheets_report.py` line
- `GoogleSheetsProvider`, `SheetsReportProvider` entries
- `tests/libs/google_sheets/` entry
- Note under `tests/call_bot/providers/`/`tests/call_bot/services/` — update count if list explicit

Leave `add_trainee` section unchanged (6 files including `get_sip.py`).

- [ ] **Step 3: `.claude/rules/database.md`**

Update the `call_bot.managers` description under rule 20: `13 columns` → `12 columns`, and remove `spreadsheet_id` from the column list. Leave reference to `001_init.sql` unchanged; add bullet: "Migration `002_remove_sheets.sql` drops legacy `spreadsheet_id`."

- [ ] **Step 4: `.claude/rules/dependency-injection.md`**

- Remove bullet 13b (`SheetsReportProvider` — REQUEST scope)
- Remove `GoogleSheetsProvider` mention from the bullet about `libs/providers/`
- Update §6: the two-level provider assembly summary — drop `GoogleSheetsProvider (APP: GoogleSheetsClient)` from `libs/providers/` list; drop `ManagerSpreadsheetWriter` from the `ManagerProvider` protocol list (count goes from 7 to 6)

- [ ] **Step 5: `.claude/rules/handlers.md`**

- §21 "Disposition sheets sync" — delete the entire rule
- §26 "POST /api/webapp/contact" — rewrite: drop the "Background fire-and-forget: `report_manual_add()` writes to Потенциальные sheet" sentence and the icon reference; keep the "creates contact with `status=assigned`, `disposition=manually_added`" part; add brief note "Selection pipeline (Phase S1b) will replace the prior Sheets report"

- [ ] **Step 6: `.claude/rules/development-plan.md` — mark Phase S1a done**

Under the existing `#### Phase S1a: Call_bot — Google Sheets demontage + add_trainee 5→3 [DEPLOYABLE]` heading (currently line 112) — rename to `#### Phase S1a: Call_bot — Google Sheets demontage ✅ DONE (<short-sha>)`. Leave the section in place inside the `### selection` block — it belongs there as the first shipped selection-prereq phase.

Rewrite the stub body to reflect actual scope (not the pre-execution plan): replace the old "Simplify add_trainee flow 5 → 3 steps" bullet with a one-liner "**add_trainee flow: unchanged** — 6 steps preserved (Sheets removal does not affect trainee onboarding)". Keep the list of what was deleted/modified for history.

- [ ] **Step 7: Verify specs match code (rule 1.1)**

```bash
grep -rn "SheetsReport\|google_sheets\|spreadsheet_id\|NoEmailError\|DispositionReporter" docs/ .claude/rules/ CLAUDE.md
```

Expected: only historical references (PROGRESS.md line mentions of prior phases are fine).

- [ ] **Step 8: Commit**

```bash
git commit -am "docs(s1a): sync specs + rules with Sheets removal"
```

---

### Task 10: Post-work sequence (mandatory per CLAUDE.md)

- [ ] **Step 1: Full suite (not just call_bot)**

```bash
pytest tests/
```

- [ ] **Step 2: Run `/lint`** — ruff + mypy + PyCharm diagnostics, fix all issues. Expect some ruff errors for unused imports in touched files — clean up.

- [ ] **Step 3: Run `/test-quality`** — hypothesis + manual mutation analysis on touched code (disposition.py, webapp/contact.py, manager_repo.py, config.py, migrate.py).

- [ ] **Step 4: Run `/audit`** — complexity, dead code, security, typing, error handling.

- [ ] **Step 5: Run `/pr-review-toolkit:review-pr`** — multi-agent diff review.

- [ ] **Step 6: Run `/commit`** — final commit of any fixes from audit passes.

- [ ] **Step 7: Run `/progress`** — append Phase S1a entry to `PROGRESS.md`.

---

## Test scope reminder

Per `.claude/rules/development-plan.md` §3.1b:
- During work: `pytest tests/call_bot/ tests/libs/` (~15s)
- Before merge to main: `pytest tests/` (~50s)
- Never run `tests/visa_bot/` while doing call_bot work

## Deploy (after Task 10)

Per development-plan.md deploy strategy: Phase S1a is **`[DEPLOYABLE]`**. After all post-work passes on `master`:

```bash
git checkout main
git merge master
git push origin main
```

CI/CD picks up, rebuilds image, deploys. Migration 002 applies at startup, drops `spreadsheet_id` from prod `call_bot.managers`. Any in-flight spreadsheets stay accessible to users via Google Drive UI — we no longer update them.

---

## Out of scope (explicit)

- `add_trainee` flow — 6 steps preserved (get_id, get_passport, get_pseudonym, get_email, get_password, get_sip, upsert)
- `managers.email`, `managers.email_password`, `managers.unitalk_login`, `managers.unitalk_password`, `managers.sip_line` — all stay
- `google-genai`, `boto3` deps — stay (Gemini OCR + Textract)
- `libs/i18n._lang_var` — stays (still used by trainee card templates)
- `docs/selection/` — no changes (architecture already specced)
- `CLAUDE.md` — no changes (Sheets not mentioned)
