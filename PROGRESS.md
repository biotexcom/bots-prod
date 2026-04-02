# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–37 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563, 36aae96, bced9b0, 79e84eb, d532176, b98c984, a50fb05, d218e91, 3bc238c, 8600980, 0e34b49, 1a5a943)*

*(Phases 38–42 archived — see git history: 7be2bb0, 67a2019, Phase 40, eb7f6b3, f3c68f8)*

*(Phases 43–47 archived — see git history: 4e54e9c, 7f8f73c, 2d97f46, 626b5ea, b08c7e7)*

*(Phases 48–52 archived — see git history: 816a8c6, bcdfe6b, 7044755)*

*(Phases V1–V3, 49, 52 archived — see git history: 56d48f4..005af0d, bcdfe6b, 7044755, c4f8152..78ebdb3, b3f229c..4780b53)*

*(Phases V4a, 58 archived — see git history: 57504bc..46df6ad, 79399d9..89bfba4)*
*(Phases 59–61 archived — see git history: 72dee2e..378ec3a, 515f73d..efc9034, 5a9bfc1..f7f3619)*

## Phase 64: Google Sheets Disposition Sync (91c94fa)
**Date:** 2026-03-31
**Goal:** After disposition, append a row with contact data + call result to the trainee's personal Google Sheets spreadsheet.
### Created Files
| File | Purpose |
|------|---------|
| `libs/google_sheets/__init__.py` | Re-export GoogleSheetsClient |
| `libs/google_sheets/client.py` | GoogleSheetsClient — gspread + asyncio.to_thread, stamina retry on APIError. APP scope |
| `libs/google_sheets/call_report.py` | `build_row()`, `headers()`, `spreadsheet_title()` — 15-column row from primitives |
| `libs/providers/google_sheets.py` | GoogleSheetsProvider (APP: GoogleSheetsClient, yield) |
| `supabase/migrations/20260331113442_managers_spreadsheet_id.sql` | `ALTER TABLE public.managers ADD COLUMN spreadsheet_id text` |
| `db/migrations/libs/managers_spreadsheet_id.sql` | Documentation copy |
| `docs/call/trainee/sheets-sync.md` | Business rules spec (renamed from call-status-sheets.md) |
| `tests/libs/google_sheets/test_client.py` | GoogleSheetsClient unit tests (mocked gspread) |
| `tests/libs/google_sheets/test_call_report.py` | build_row + headers + spreadsheet_title tests |
### Changed Files
| File | What changed |
|------|-------------|
| `pyproject.toml` | +gspread dependency |
| `libs/config.py` | CallBotConfig: +google_credentials_path, +sheets_manager_email |
| `libs/models/manager.py` | Manager: +spreadsheet_id |
| `libs/repositories/protocols.py` | +ManagerSpreadsheetWriter protocol |
| `libs/repositories/manager_repo.py` | +update_spreadsheet_id() method |
| `libs/providers/manager.py` | +ManagerSpreadsheetWriter to AnyOf |
| `libs/providers/__init__.py` | +GoogleSheetsProvider in get_libs_providers() |
| `call_bot/features/trainee/handlers/disposition.py` | +sheets sync: create spreadsheet (await), append row (fire-and-forget) |
| `tests/call_bot/scenarios/test_manager_flow.py` | +GoogleSheetsClient + ManagerSpreadsheetWriter mocks |
| `tests/libs/providers/test_libs_providers.py` | Updated provider count 3→4, added GoogleSheetsProvider |
### How It Works
**Architecture:** No service layer — `GoogleSheetsClient` (APP scope) + `build_row()` module functions. Handler resolves all data while REQUEST scope alive, passes primitives to task.
**Key patterns:**
- **Create = await** — spreadsheet creation + sharing + header setup runs in handler (one-time, needs REQUEST-scoped ManagerSpreadsheetWriter)
- **Append = fire-and-forget** — `asyncio.create_task(sheets.append_row(...))` with `_pending: set[Task]` for GC protection
- **Row built from primitives** — handler calls `DispositionTemplates.selected_text()` and `ContactCardTemplates.call_result_text()`, passes ready strings to `build_row()`. `call_report.py` in libs/ never imports call_bot/
- **gspread sync → async** — every gspread call via `asyncio.to_thread()`. `setup_header` batches 3 calls in single `to_thread`
- **Specific exceptions** — `(ConnectionError, TimeoutError, gspread.exceptions.APIError)`, never bare Exception
- **No email → popup** — `callback.answer("Нет email", show_alert=True)` + `logger.error("sheets_no_email")` → TelegramErrorHandler sends to topic
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added libs/google_sheets/, libs/providers/google_sheets.py, tests/libs/google_sheets/ |
| `.claude/rules/dependency-injection.md` | Updated provider assembly: 7 protocols, +GoogleSheetsProvider |
| `.claude/rules/handlers.md` | Added rule #21: disposition sheets sync pattern |
### Migration
Applied to both test (plpqbgemyfpusdkcttjp) and prod (fwpjgiqcytjurpjjhdzx).
### Test Results
- 1392 passed, 0 failed
- New: 4 GoogleSheetsClient tests, 8 call_report tests
- Updated: 2 libs provider tests (count + types), scenario test MockHolder + MockProvider
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-03-31-phase64-google-sheets.md`
- Commit: 91c94fa

## Phase 66: Architecture Refactoring (e3bde91..03d2b44)
**Date:** 2026-03-31
**Goal:** Extract business logic from fat handlers into services, split render.py, apply performance and error handling fixes — pure refactoring, no behavior changes.
### New Files
| File | Purpose |
|------|---------|
| `call_bot/services/call_service.py` | CallService: call() + refresh() — extracted from card.py handlers |
| `call_bot/services/sheets_report_service.py` | SheetsReportService: report() — extracted from disposition.py |
| `call_bot/models/refresh_result.py` | RefreshResult frozen dataclass — refresh() return type |
| `call_bot/providers/call_service.py` | CallServiceProvider (REQUEST: CallService → ContactCaller + CallHistoryRefresher) |
| `call_bot/providers/sheets_report.py` | SheetsReportProvider (REQUEST: SheetsReportService → DispositionReporter) |
| `call_bot/features/trainee/render_card.py` | Card rendering (from render.py) |
| `call_bot/features/trainee/render_batch.py` | Batch rendering (from render.py) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/handlers/card.py` | on_call 8→3 deps, on_refresh 5→3 deps, deleted on_call_impl(), session→trainee_session |
| `call_bot/features/trainee/handlers/disposition.py` | 7→4 deps, sheets sync moved to SheetsReportService, session→trainee_session |
| `call_bot/features/trainee/handlers/batch.py` | session→trainee_session, import render_batch |
| `call_bot/features/trainee/handlers/start.py` | session→trainee_session |
| `call_bot/features/trainee/handlers/onboarding.py` | session→trainee_session |
| `call_bot/models/enums.py` | +CallError (moved from errors.py) |
| `call_bot/errors.py` | -CallError, +NoEmailError, WrongPhoneError PII removed |
| `call_bot/models/contact_trash.py` | cesarean_count: str→CesareanCount |
| `call_bot/services/protocols.py` | +ContactCaller, +CallHistoryRefresher, +DispositionReporter |
| `call_bot/services/trainee_card_service.py` | 3 sequential awaits → TaskGroup |
| `libs/google_sheets/client.py` | Spreadsheet cache (_get_spreadsheet) |
| `libs/middleware/feature/manager_access.py` | +_allowed TTLCache (60s) for Message |
| `libs/middleware/feature/topic_access.py` | +_allowed TTLCache (60s) |
| `libs/middleware/dispatcher/lang.py` | logger.info → logger.debug |
| `libs/common/schedule_delete.py` | name= on create_task |
| `libs/common/telegram_error_handler.py` | name= on create_task |
| `libs/ocr/textract_service.py` | Removed log before raise |
| `libs/ocr/gemini_service.py` | except Exception → except genai_errors.APIError |
| `call_bot/api/routes/unitalk.py` | Redis fail: 200→500 |
| `main.py` | uvloop.run() + eager_task_factory |
### Deleted Files
| File | Why |
|------|-----|
| `call_bot/features/trainee/render.py` | Split into render_card.py + render_batch.py |
### Key Decisions
- CallService owns both call() and refresh() — same deps (call_state, call_marker), same aggregate
- SheetsReportService imports from templates (presentation→service dep) — templates are pure string factories, acceptable tradeoff
- _allowed TTLCache only for Message in ManagerAccessMiddleware (CBQ already skips DB)
- Gemini SDK uses google.genai.errors.APIError, not google.api_core.exceptions
### Migration
`supabase/migrations/20260331194137_apply_disposition_single_update.sql` — single UPDATE instead of two. NOT YET APPLIED.
### Test Results
- 1415 passed, 0 failed
- New: 19 CallService tests, 5 SheetsReportService tests
- Ruff clean (Phase 66 files)
- Plan: `docs/plans/2026-03-31-phase66-implementation-plan.md`
- Commits: e3bde91..03d2b44

## Phase 70: Google Sheets Bugfix + UX (1f26528..b6bef5f)
**Date:** 2026-04-02
**Goal:** Move all Google Sheets operations to background tasks so disposition handler returns instantly, fix race condition between header and data rows, add "Таблица создана" notification.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/sheets_report_service.py` | Complete rewrite of `report()`: all Sheets API calls (create, share, header, append) moved to background `create_task`. First disposition: `asyncio.Lock` per telegram_id → create → save sid → share → header → append → notify. Subsequent: append only. `_pending: set[Task]` for GC protection. `_creation_locks: dict[int, Lock]` for race prevention |
| `call_bot/services/protocols.py` | `DispositionReporter.report()` gained `notify: Callable[[str], Awaitable[None]] | None = None` parameter |
| `call_bot/features/trainee/templates/disposition.py` | Added `sheets_created()` → `_t(ru="📊 Таблица создана", uz="📊 Jadval yaratildi")` |
| `call_bot/features/trainee/handlers/disposition.py` | Created `_notify()` callback: `bot.send_message` + `schedule_delete(3s)`, passed to `sheets_reporter.report()` |
| `.claude/rules/handlers.md` | Updated rule #21: documented background sheets sync pattern with Lock, notify callback |
| `docs/call/trainee/sheets-sync.md` | Updated spec: first disposition flow with background task steps (a–h) |
| `libs/middleware/feature/manager_access.py` | Docstring updated to reflect actual behavior (CBQ denied cache only, no DB) |
| `main.py` | Import fix: `ThrottleMiddleware` from direct path instead of re-export |
### How It Works
1. Handler calls `sheets_reporter.report(telegram_id, contact, call_state, disposition, notify=_notify)`
2. `report()` resolves manager, builds row data (while REQUEST scope alive)
3. If no `spreadsheet_id` → `_schedule_create_and_append()`: captures APP-scoped refs, launches `create_task`
4. Background task acquires `asyncio.Lock(telegram_id)`, re-checks `spreadsheet_id` (race guard)
5. Sequential: create → save sid → share trainee → share owner → header → append → notify
6. `_notify()` sends "📊 Таблица создана" message, auto-deleted after 3 seconds
7. If `spreadsheet_id` exists → `_schedule_append()`: fire-and-forget `append_row`
8. Handler returns immediately — no 4-sec blocking
### Test Results
- 1451 passed, 0 failed
- New: 3 mutation-killing tests (race_condition_recheck, no_owner_email, append_after_header)
- Total sheets tests: 12
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-04-02-phase70-sheets-bugfix-ux.md`
- Commits: 1f26528..b6bef5f

## Phase 71: Card UX — Section Headers + Start Flow (c2e65f3..c74111c)
**Date:** 2026-04-02
**Goal:** Fix UX issues found during manual testing: add section headers to card after disposition, rename disposition buttons, simplify /start to always show full onboarding, extract load_batch into BatchService, reduce refresh cooldown.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/render_card.py` | Disposition-selected branch prepends "📞 Результат звонка:" before result_text and "📋 Ваш выбор:" before selected_disposition |
| `call_bot/features/trainee/templates/contact_card.py` | Added `section_call_result()` and `section_your_choice()` bilingual template methods |
| `call_bot/features/trainee/templates/disposition.py` | Renamed: "Выключен / вне зоны" → "Абонент выключен", "Временно недоступен" → "Абонент недоступен", "Заблокирован" → "Номер заблокирован" |
| `call_bot/features/trainee/templates/batch_list.py` | Added `batch_no_free_contacts()` and `btn_refresh_batch()` for empty batch state |
| `call_bot/features/trainee/templates/onboarding.py` | Deleted `ready_prompt_returning()` — no more "Готовы продолжить?" shortcut |
| `call_bot/features/trainee/handlers/onboarding.py` | `send_onboarding()` always shows step 1 (removed `last_id` check) |
| `call_bot/features/trainee/handlers/batch.py` | `on_understood`: uses `batch_service.load_batch()` (3 DI deps instead of 4). Added `on_refresh_batch` handler. Empty batch shows "Свободных контактов нет" + 🔄 Обновить |
| `call_bot/services/batch_service.py` | Added `load_batch(telegram_id, last_contact_id)`: resume → calc_start → get_batch. New dep: `ManagerRoleReader` (6 total) |
| `call_bot/services/protocols.py` | Added `load_batch` to `BatchFetcher` protocol |
| `call_bot/providers/batch.py` | Added `ManagerRoleReader` to BatchService constructor |
| `call_bot/services/call_service.py` | Refresh cooldown: `< 15` → `< 5` |
| `call_bot/services/sheets_report_service.py` | Share dedup: skip owner share if `owner_email == email` |
| `call_bot/features/trainee/handlers/disposition.py` | Removed second `get_card_data` call — uses `copy.replace()` with disposition |
### How It Works
1. `/start` → delete old messages → always 3-step onboarding (Далее → Далее → Понятно)
2. After ✅ Понятно → `batch_service.load_batch(tid, last_id)` → resume or fetch new batch
3. If contacts exist → render batch with numbered buttons
4. If no contacts → "Свободных контактов нет" + 🔄 Обновить button
5. Click 🔄 → `on_refresh_batch` → retries `load_batch` → if found, replaces message with batch buttons
6. After call + disposition selected → card shows headers: "📞 Результат звонка:\n..." + "📋 Ваш выбор:\n..."
### Key Decisions
- Variant E for load_batch: `last_contact_id` as parameter (handler reads from Redis session), `ManagerRoleReader` in service (6 deps). No service-to-service calls
- Notify popup (callback.answer) SKIPPED — callback.answer already consumed by handler, background task can't use it
### Test Results
- 1465 passed, 0 failed
- New: 2 card render tests (headers), 3 disposition text tests, 4 load_batch tests, 2 start handler tests
- Updated: 16 scenario tests (get_batch → load_batch)
- Ruff clean, mypy clean (3 pre-existing warnings)
- Plan: `docs/plans/2026-04-02-phase71-card-ux.md`
- Commits: c2e65f3..c74111c

## Phase 72: Unitalk Webhook Lifecycle Logging + Potential Sheet (68dff5c..d81eeb7)
**Date:** 2026-04-02
**Goal:** Split webhook routes into separate files, log full payload for lifecycle events (CALL_START/TRANSFER/ANSWER), rename Sheet1 to "Результаты", add second sheet "Потенциальные" for wants_program/thinking dispositions.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/call_end.py` | `handle_call_end()` extracted from unitalk.py — all CALL_END business logic (`_parse_meta`, `_KNOWN_COMBOS`, store result, mark called, render card) |
| `tests/call_bot/models/test_unitalk_extra.py` | 2 tests: extra fields preserved in `model_dump()`, typed fields still work |
| `docs/plans/2026-04-02-phase72-webhook-lifecycle-sheets.md` | Implementation plan — 7 tasks |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/unitalk.py` | `CallData.model_config`: added `extra="allow"` — unknown fields from Unitalk preserved in `model_dump()`. Docstring: "CALL_END" → "all events" |
| `call_bot/api/routes/__init__.py` | Rewritten from empty package marker to router + dispatcher. `handle_webhook()` dispatches by `payload.event`: CALL_END → `handle_call_end()`, others → `logger.info("webhook_lifecycle", **payload.call.model_dump())`. `_verify_secret()` moved here |
| `api_main.py` | Import: `from call_bot.api.routes import unitalk` → `from call_bot.api.routes import router as unitalk_router` |
| `libs/google_sheets/call_report.py` | Added `RESULTS_SHEET_TITLE = "Результаты"`, `POTENTIAL_SHEET_TITLE = "Потенциальные"`, `potential_headers()` (12 bilingual columns), `build_potential_row()` (12-column row without Unitalk tech columns) |
| `libs/google_sheets/client.py` | `setup_header()`: added `sheet_title: str = ""` param — renames worksheet via `update_title()` when non-empty. Added `ensure_sheet(spreadsheet_id, sheet_title, headers)` — idempotent: checks `worksheets()`, creates if missing, adds header+freeze+bold+filter. Added `append_to_sheet(spreadsheet_id, sheet_title, row)` — appends to named sheet by title |
| `call_bot/services/sheets_report_service.py` | Added `_POTENTIAL_DISPOSITIONS: frozenset = {"wants_program", "thinking"}`. `report()`: after building main row, builds 12-column `p_row` via `build_potential_row()` when disposition qualifies. Existing spreadsheet: `_schedule_potential_append()` (fire-and-forget: `ensure_sheet` + `append_to_sheet`). New spreadsheet: `_append_potential()` helper inside `_schedule_create_and_append()`. `setup_header` now passes `sheet_title=RESULTS_SHEET_TITLE` |
| `tests/call_bot/api/test_unitalk.py` | Updated imports (`unitalk_routes`), patch paths (`call_end.render_card`, `call_end.logger`). Added `TestLifecycleEvents` (4 tests: CALL_START/TRANSFER/ANSWER return 200, extra fields logged) |
| `tests/libs/google_sheets/test_client.py` | Added `test_setup_header_renames_sheet`, `test_setup_header_no_rename_when_empty`, `TestEnsureSheet` (3 tests: creates when missing, skips when exists, append_to_sheet by title) |
| `tests/libs/google_sheets/test_call_report.py` | Added `TestConstants` (2 tests), `TestPotentialHeaders` (4 tests), `TestBuildPotentialRow` (4 tests) |
| `tests/call_bot/services/test_sheets_report_service.py` | Added `TestPotentialSheet` (6 tests: wants_program appends, thinking appends, rejected skips, first disposition creates, 12 columns verified, correct sheet title) |
### Deleted Files
| File | Why |
|------|-----|
| `call_bot/api/routes/unitalk.py` | Split into `__init__.py` (router) + `call_end.py` (handler) |
### How It Works
**Webhook dispatch:**
1. Unitalk sends POST to `/webhook/unitalk` with `X-Webhook-Secret`
2. `_verify_secret` validates header
3. `handle_webhook` dispatches by `payload.event`:
   - `CALL_END` → `handle_call_end()` (full business logic)
   - Others → `logger.info("webhook_lifecycle", **payload.call.model_dump(by_alias=True))` + 200
4. `CallData` has `extra="allow"` — fields not in our schema are preserved in dump
**Potential sheet (existing spreadsheet):**
1. Disposition handler calls `sheets_reporter.report(disposition="wants_program")`
2. Service checks `disposition in _POTENTIAL_DISPOSITIONS` → builds 12-column `p_row`
3. `_schedule_append()` fires main row to "Результаты" (sheet1)
4. `_schedule_potential_append()` fires background task: `ensure_sheet("Потенциальные")` → `append_to_sheet("Потенциальные", p_row)`
**Potential sheet (first disposition — new spreadsheet):**
1. `_schedule_create_and_append()` runs under `asyncio.Lock(telegram_id)`
2. Creates spreadsheet → saves ID → shares → `setup_header(sheet_title="Результаты")` → append main row
3. If `potential_row`: `_append_potential()` → `ensure_sheet` + `append_to_sheet`
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/unitalk-api.md` | Added webhook events table (CALL_END/START/TRANSFER/ANSWER), dispatch pattern |
| `.claude/rules/project-structure.md` | `unitalk.py` → `__init__.py` + `call_end.py`, `call_report.py` new exports |
| `docs/call/trainee/sheets-sync.md` | Added "Результаты" rename, "Потенциальные" sheet spec (12 columns, disposition filter) |
### Test Results
- 1173 passed, 0 failed
- New: 2 unitalk model, 4 lifecycle events, 5 client methods, 10 call_report, 6 sheets service potential = 27 new tests
- Updated: 35 tests (import paths, patch paths)
- Ruff clean, mypy clean
- Mutation analysis: 11 applied, 11 killed (1 survived → fixed with title assertion test)
- Audit: complexity A (3.0 avg), 0 dead code, 0 security, 0 type issues
- Plan: `docs/plans/2026-04-02-phase72-webhook-lifecycle-sheets.md`
- Commits: 68dff5c..d81eeb7 (8 commits)
