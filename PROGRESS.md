
## Phase 76a + W11: Webapp Error Reporting (869bcfa..0a31fb4)
**Date:** 2026-04-06
**Goal:** Add POST /api/webapp/error endpoint for frontend error reporting to Telegram, plus frontend JS reporter with deduplication.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/webapp/error.py` | POST /api/webapp/error endpoint. Auth via `get_telegram_user`. Rate limit: 10/min per user via `TTLCache[int, int](maxsize=10_000, ttl=60)`. Logs `logger.error("webapp_error", message=..., stack=..., url=..., user_id=..., contact_id=...)` — TelegramErrorHandler auto-forwards to error topic |
| `webapp/src/api/error.js` | `reportError(message, stack)` — fire-and-forget POST via `apiCall("/error")`. 5-second dedup (same message), `void apiCall(...).catch()` with `console.warn` in dev mode. Parses `contact_id` from URL params at module load. `_resetForTest()` for test isolation |
| `tests/call_bot/api/webapp/test_error.py` | 8 tests: valid payload, minimal payload, 401 no auth, 422 missing message, logger.error kwargs, None optional fields, rate limit 10/min, per-user rate limit isolation |
| `webapp/tests/error-reporter.test.js` | 6 tests: POST payload, null stack, dedup, different messages, no-throw on failure, URL inclusion |
| `docs/call/system/error-reporting.md` | Business spec: backend TelegramErrorHandler, webapp error endpoint, frontend reporter |
| `docs/plans/2026-04-06-phase76a-webapp-error-endpoint.md` | Backend implementation plan (3 tasks) |
| `docs/plans/2026-04-06-webapp-w11-error-reporter.md` | Frontend implementation plan (3 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/api/routes/webapp/schemas.py` | Added `ErrorReportRequest(BaseModel)`: `message` (str, max 2000), `stack` (str\|None, max 10000), `url` (str\|None, max 2000), `contact_id` (int\|None) |
| `call_bot/api/routes/webapp/__init__.py` | Registered `error_router` alongside existing `form_router` |
| `webapp/app.js` | Replaced console-only error listeners with `reportError()` calls. Extracts `message`/`stack` from `ErrorEvent` and `PromiseRejectionEvent` with null-safe fallbacks |
| `tests/call_bot/api/webapp/test_schemas.py` | Added `TestErrorReportRequest` class (5 tests) |
| `.claude/rules/project-structure.md` | Added `error.py` and `test_error.py` to file map |
| `.claude/rules/handlers.md` | Added item #25 documenting webapp error endpoint |
| `.claude/rules/webapp.md` | Added `error.js` and `error-reporter.test.js` to project structure |
| `.claude/rules/development-plan.md` | Split Phase 76a (backend only) from W11 (frontend) |
| `.claude/rules/webapp-dev-plan.md` | Added W11 phase for frontend error reporting |
### How It Works
1. Frontend JS error occurs (uncaught exception or unhandled rejection)
2. `window.onerror`/`unhandledrejection` listener in `app.js` extracts message + stack
3. Calls `reportError(message, stack)` from `error.js`
4. `reportError` checks 5-second dedup (same message → skip), then POSTs to `/api/webapp/error` via `apiCall` (includes `tma` auth header automatically)
5. Backend validates Telegram initData, checks per-user rate limit (TTLCache, 10/min)
6. `logger.error("webapp_error", ...)` emits structured log
7. TelegramErrorHandler (attached to root logger) picks up ERROR level, formats HTML, sends to Telegram error forum topic
### Key Decisions
- No service layer — endpoint IS a logger, extracting a service for one `logger.error()` call would be unnecessary abstraction
- `DishkaRoute` on error router for consistency with form.py, even though no `FromDishka` deps
- No `ConfigDict(frozen=True)` on `ErrorReportRequest` — Pydantic needs mutation during validation
- `void apiCall(...).catch()` with `console.warn(IS_DEV)` — fire-and-forget but visible in dev
- `_rate_limit.clear()` autouse fixture in `TestErrorRateLimit` — prevents test state leakage across non-xdist runs
### Test Results
- Python: 8 tests pass (with and without xdist)
- JS: 6 tests pass (node:test), 315 total webapp tests pass
- Ruff clean, mypy clean (new files only)
- Plan: `docs/plans/2026-04-06-phase76a-webapp-error-endpoint.md` + `docs/plans/2026-04-06-webapp-w11-error-reporter.md`

## Phase 75b: Bot Code Migration to contact_phones + DROP contacts.phone (7a583b0..a2ace38)
**Date:** 2026-04-04
**Goal:** Migrate all bot code from `Contact.phone` (single string) to `contact_phones` table (multi-phone), then DROP the `phone` column from `contacts` and `contacts_trash`.
### Created Files
| File | Purpose |
|------|---------|
| `supabase/migrations/20260404150032_drop_contacts_phone.sql` | `idx_contact_phones_phone`, DROP phone from contacts + contacts_trash, update move_to_trash RPC |
| `db/migrations/call_bot/drop_contacts_phone.sql` | Documentation copy |
| `docs/plans/2026-04-04-phase75b-bot-phone-migration.md` | Implementation plan (6 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/contact.py` | Removed `phone: str` field — Contact no longer has phone |
| `call_bot/models/contact_trash.py` | Removed `phone: str` field |
| `call_bot/models/contact_phone.py` | Added `primary_phone(phones) -> str` helper — extracts primary, falls back to first, logs error on empty |
| `call_bot/models/card_data.py` | Added `phones: list[ContactPhone] = field(default_factory=list)` |
| `call_bot/services/trainee_card_service.py` | Added `_phone_reader: ContactPhoneReader` dep, fetches phones in parallel (4th task in TaskGroup) |
| `call_bot/providers/trainee_card.py` | Added `phone_reader: ContactPhoneReader` parameter |
| `call_bot/features/trainee/templates/contact_card.py` | `contact_card()`: replaced `phone: str` param with `phones: list[ContactPhone]`, renders primary + secondary phones |
| `call_bot/features/trainee/render_card.py` | `format_card_text()`: added `phones` kwarg, passes to template; `render_card()`: passes `data.phones` |
| `call_bot/features/trainee/handlers/card.py` | `on_call`: uses `primary_phone(data.phones)` instead of `data.contact.phone` |
| `call_bot/features/trainee/handlers/disposition.py` | Passes `primary_phone=primary_phone(data.phones)` to `sheets_reporter.report()` |
| `call_bot/services/sheets_report_service.py` | `report()`: added `primary_phone: str` kwarg, replaced `contact.phone` references |
| `call_bot/services/protocols.py` | `DispositionReporter.report()`: added `primary_phone: str` kwarg |
| `call_bot/services/import_service.py` | 3 deps (`_phone_checker`, `_writer`, `_phone_writer`). `_dedup_and_insert()`: inserts contacts (without phone), gets IDs, then inserts phones into contact_phones. Added orphan-contact logging on phone insert failure + count mismatch check |
| `call_bot/repositories/contact_repo.py` | `bulk_insert()` returns `list[int]` (IDs) instead of `int` (count). Removed `get_existing_phones()` |
| `call_bot/repositories/contact_phone_repo.py` | Added `get_existing_phones()` + `bulk_insert_phones()` with chunking and `@_RETRY` |
| `call_bot/repositories/protocols.py` | Added `ContactPhoneBulkWriter`. Updated `ContactBulkWriter.bulk_insert` return type to `list[int]` |
| `call_bot/providers/contact.py` | Removed `ContactPhoneChecker` from AnyOf |
| `call_bot/providers/contact_phone.py` | Added `ContactPhoneChecker` + `ContactPhoneBulkWriter` to AnyOf |
| `call_bot/providers/import_.py` | 3 deps: `phone_checker`, `writer`, `phone_writer` |
### How It Works
**Card rendering:** `TraineeCardService.get_card_data()` fetches contact, call_state, msg_id, and phones in parallel via TaskGroup (4 tasks). `CardData.phones` carries the phone list. `render_card()` passes `phones=data.phones` to `format_card_text()`, which passes to template. Template shows primary phone first, then secondary phones indented.
**Call initiation:** `on_call` handler calls `primary_phone(data.phones)` to get the primary phone string, passes it to `contact_caller.call()`. The `CallService.call()` signature (`phone: str`) is unchanged.
**Sheets report:** `on_disposition` handler passes `primary_phone=primary_phone(data.phones)` to `sheets_reporter.report()`. The report method uses this instead of `contact.phone`.
**CSV import:** `ImportService._dedup_and_insert()` splits contact/phone data: contact fields go to `contacts` table (bulk_insert returns IDs), phones go to `contact_phones` (bulk_insert_phones links via contact_id). Dedup now checks `contact_phones.phone` instead of `contacts.phone`.
### Key Decisions
- `primary_phone()` returns `""` on empty list + logs error (not ValueError) — prevents crashing card rendering for all contacts if one has corrupted data
- Two-step insert in import (contacts then phones) — non-atomic but acceptable for admin CSV import. Orphan contacts logged with IDs on phone insert failure
- `idx_contact_phones_phone` added for dedup query performance
- Tasks 1-4 executed atomically per task so codebase compiles after each
### Migration
Applied to test (plpqbgemyfpusdkcttjp). Prod at merge master→main.
### Test Results
- 1590 passed, 0 failed
- New: 3 `primary_phone()` tests (primary, fallback, empty)
- Updated: ~30 test files (removed `phone` from `_make_contact()`, added `phones` to CardData)
- Ruff clean, mypy clean (pre-existing Supabase SDK typing issues only)
- Plan: `docs/plans/2026-04-04-phase75b-bot-phone-migration.md`
- Commits: 7a583b0..a2ace38

## Phase 76: Bot–Webapp Integration (82af0e6..c362097)
**Date:** 2026-04-06
**Goal:** Enable contact editing during calls via ✏️ inline button that opens the Mini App. CALL_ANSWER webhook triggers the button; PUT /form re-renders card after save.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/call_answer.py` | `handle_call_answer()` — CALL_ANSWER webhook: parse meta, `set_answered()`, re-render card with ✏️ button. Returns 500 on Redis failure (retry), 200 on render failure (best-effort) |
| `call_bot/api/routes/webhook_utils.py` | `parse_meta(meta) → (contact_id, telegram_id) | None` — shared between call_end + call_answer |
| `tests/call_bot/api/test_webhook_utils.py` | 7 tests: 5 unit + 2 hypothesis (roundtrip + never-crashes) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/call_state.py` | Added `answered: bool = False` — tracks CALL_ANSWER received |
| `call_bot/models/render_flags.py` | Added `show_edit: bool = False` to `CardFlags` |
| `call_bot/repositories/redis_call_state.py` | Added `set_answered()` method. `set_calling` resets `answered=False`. `set_result`/`set_error` preserve `answered` from existing blob. `get_state`/`get_batch_states` read `answered` field |
| `call_bot/features/trainee/render_card.py` | `format_card_text`: sets `show_edit=call_state.answered` for CALLING and DONE+disposition states. `build_card_keyboard`: accepts `webapp_url`, adds `WebAppInfo` button when `show_edit=True` and `webapp_url` set. `render_card`: accepts `*, webapp_url=""` kwarg |
| `call_bot/features/trainee/templates/contact_card.py` | Added `btn_edit()` → `_t(ru="✏️ Изменить", uz="✏️ O'zgartirish")` |
| `call_bot/features/trainee/handlers/card.py` | `on_contact`, `on_call`, `on_refresh` — added `settings: FromDishka[Settings]`, pass `webapp_url=settings.call.webapp_url` to `render_card` |
| `call_bot/features/trainee/handlers/disposition.py` | `on_disposition` — added `settings: FromDishka[Settings]`, pass `webapp_url` to `render_card` |
| `call_bot/api/routes/__init__.py` | Added `settings: FromDishka[Settings]` to `handle_webhook`, CALL_ANSWER dispatch before CALL_END, pass `settings` to both handlers |
| `call_bot/api/routes/call_end.py` | Removed `_parse_meta` (moved to webhook_utils). Added `settings: Settings` param, pass `webapp_url` to `render_card` |
| `call_bot/api/routes/webapp/form.py` | `update_form`: added 4 DI deps (card_fetcher, bot, session, settings), calls `_try_rerender_card` after save. `_try_rerender_card`: best-effort re-render with 10s timeout |
| `libs/config.py` | Added `webapp_url: str = ""` to `CallBotConfig` |
| `api_main.py` | Added `StaticFiles(directory="webapp", html=True)` mount at `/webapp` |
### How It Works
**CALL_ANSWER flow:** Unitalk sends CALL_ANSWER webhook → `handle_call_answer()` parses meta → `call_state.set_answered(telegram_id, contact_id)` stores `answered=True` in Redis → `card_fetcher.get_card_data()` + `render_card(webapp_url=...)` re-renders card with ✏️ button (WebAppInfo inline button).
**Edit button visibility:** `format_card_text()` sets `show_edit=call_state.answered` in two states: CALLING (during call) and DONE+disposition-selected (after choosing result). Hidden during disposition button selection and for non-ANSWER results.
**Mini App save flow:** Trainee edits contact → Mini App sends PUT /api/webapp/form/{id} → `update_form` saves → `_try_rerender_card` re-renders card with updated data (best-effort).
**CALL_END during edit:** Webhook re-renders card (disposition buttons). PUT re-render shows updated data + disposition. Both safe via `_edit_or_send` graceful fallback.
### Bugs Found and Fixed (PR Review)
- **CRITICAL:** `set_result()` silently dropped `answered` field — edit button disappeared after CALL_END. Fixed by adding `"answered": existing.get("answered", False)` to `set_result` and `set_error` data dicts
- **HIGH:** CALL_ANSWER returned 200 on Redis failure — violated webhook retry rule. Fixed: return 500 so Unitalk retries
- **HIGH:** `on_disposition` didn't pass `webapp_url` to `render_card` — edit button missing after disposition. Fixed: added `settings: FromDishka[Settings]`
### Key Decisions
- `answered` flag is informational — CALL_ANSWER store failure returns 500 (retryable), but render failure returns 200 (best-effort)
- `except*` required because `get_card_data()` uses `asyncio.TaskGroup` internally (wraps exceptions in `ExceptionGroup`)
- `webapp_url=""` default makes all changes backward compatible — no edit button without config
### Test Results
- 191 new/updated tests pass across 7 test files
- Hypothesis property tests for `parse_meta` (roundtrip + never-crashes)
- Mutation analysis found 2 gaps (disposition+answered=False, show_edit=False+webapp_url), both fixed
- Plan: `docs/plans/2026-04-06-phase76-bot-webapp-integration.md`
- Commits: 82af0e6..c362097
