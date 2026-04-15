
## Phase 85: Sheets Daily BasicFilter by Date (79fbe00)
**Date:** 2026-04-15
**Goal:** Replace FilterView with BasicFilter for auto-filtering Результаты sheet by today's date. FilterView required manual selection; BasicFilter applies automatically when spreadsheet is opened.
### Changed Files
| File | What changed |
|------|-------------|
| `libs/google_sheets/client.py` | Deleted `find_filter_view()`, `create_filter_view()`, `update_filter_view_date()` (3 methods, ~135 lines). Added `update_basic_filter_date()` — uses `setBasicFilter` Sheets API via `batch_update()`, sets criteria on column 0 (Date) to `TEXT_EQ` with date string. Removed `from libs.i18n import _t` import |
| `call_bot/services/sheets_report_service.py` | Deleted `_filter_view_ids: dict[str, int]` module-level dict. Removed filter view creation block from `_schedule_create_and_append()` (12 lines). Simplified `_try_update_filter()` from 35 to 15 lines — single `update_basic_filter_date()` call, no filter view ID tracking |
| `docs/call/trainee/sheets-sync.md` | Replaced "Daily Filter View" section with "Daily BasicFilter" |
### How It Works
1. `setup_header()` creates BasicFilter on all columns via `set_basic_filter()` (existing, unchanged)
2. First disposition of the day → `_try_update_filter()` → `_last_filter_date[telegram_id] != today` → calls `update_basic_filter_date(sid, date=today)`
3. `setBasicFilter` API sets criteria: column A = today's date → spreadsheet auto-filters on open
4. Subsequent dispositions same day → `_last_filter_date` cache hit → no API call
5. After restart → cache empty → first disposition recreates filter
### Key Decisions
- BasicFilter replaces FilterView — auto-applies (no manual selection needed)
- `setBasicFilter` creates or replaces the filter (idempotent) — no need to track IDs
- Removed `_filter_view_ids` dict entirely — no state to lose on restart
- No duplicate filter views accumulate (BasicFilter is one per sheet, always replaced)
### Test Results
- 1417 tests pass, 0 failures
- 1 new BasicFilter test (replaces 2 deleted FilterView tests)
- Complexity: all A-rank

## Phase 84: Add Contact via Mini App + Sheets Daily Filter (8c75cd3)
**Date:** 2026-04-14
**Goal:** Allow trainees to create new contacts from the Mini App. POST endpoint creates contact with `manually_added` disposition, background task writes to Потенциальные sheet. Batch list gets WebAppInfo button. Google Sheets gains daily Filter View.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/webapp/contact.py` | POST `/api/webapp/contact` endpoint. Auth via `get_telegram_user`. Creates contact via `ContactCreator` service protocol. Fires background `report_manual_add()` via `DispositionReporter`. `_pending_reports` set + `_on_report_done` callback (distinguishes `NoEmailError` from infra errors) |
| `tests/call_bot/api/webapp/test_contact.py` | 7 tests: success (200 + contact_id), 401 auth, 422 missing name, 422 empty phones, 422 phone validation, background report fires, primary phone selection |
| `docs/call/trainee/add-contact.md` | Business spec: flow, POST endpoint, validation, disposition, Sheets sync, batch behavior |
| `docs/plans/2026-04-14-phase84-add-contact-sheets-filter.md` | Implementation plan: 8 tasks with TDD steps |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Added `MANUALLY_ADDED = "manually_added"` to `Disposition`, `NON_CALL_DISPOSITIONS` frozenset |
| `call_bot/features/trainee/templates/disposition.py` | Added `"manually_added": "➕"` to `_SHEETS_POTENTIAL_ICON` |
| `call_bot/services/sheets_report_service.py` | Added `"manually_added"` to `_POTENTIAL_DISPOSITIONS`. Added `report_manual_add()` — writes only to Потенциальные (no Результаты). Added `_last_filter_date`/`_filter_view_ids` module-level caches. Added filter view creation in `_schedule_create_and_append`. Added `_try_update_filter()` for daily date updates. `_schedule_append` gains `telegram_id` kwarg for filter updates |
| `call_bot/services/protocols.py` | Added `ContactCreator` service protocol. Extended `DispositionReporter` with `report_manual_add()` method |
| `call_bot/repositories/contact_repo.py` | Added `create_contact()` — INSERT with status=assigned, disposition=manually_added, assigned_to=telegram_id |
| `call_bot/repositories/protocols.py` | Added `ContactCreator` repo protocol |
| `call_bot/services/contact_form_service.py` | Added `create_contact()` — validates phones, calls repo, inserts phones. Added `contact_creator` optional dependency. RuntimeError if dependency missing |
| `call_bot/providers/contact.py` | Added `ContactCreator` to REQUEST-scope AnyOf |
| `call_bot/providers/contact_form.py` | Added `RepoContactCreator` dep injection, `ServiceContactCreator` to AnyOf output |
| `call_bot/api/routes/webapp/__init__.py` | Included `contact_router` |
| `call_bot/api/routes/webapp/schemas.py` | Added `ContactCreateRequest` (name required, phones min_length=1). Extracted `_validate_name_text()` shared helper (DRY) |
| `call_bot/features/trainee/render_batch.py` | Added `webapp_url` kwarg to `build_batch_keyboard`, `render_batch_list`, `fire_and_forget_batch_render`. WebAppInfo button with `?mode=create` |
| `call_bot/features/trainee/templates/batch_list.py` | Added `btn_add_contact()` — bilingual "➕ Добавить анкету" / "➕ Anketa qo'shish" |
| `call_bot/features/trainee/handlers/batch.py` | All 4 handlers (`on_understood`, `on_back`, `on_new_batch`, `on_refresh_batch`) gain `settings: FromDishka[Settings]`, pass `webapp_url` |
| `libs/google_sheets/client.py` | Added `create_filter_view()` — gspread `batch_update` with `addFilterView` request, returns `filter_view_id`. Added `update_filter_view_date()` — `updateFilterView` with new date criteria. Added `from libs.i18n import _t` for bilingual filter title |
### How It Works
1. Trainee taps "➕ Добавить анкету" in batch list → Mini App opens with `?mode=create`
2. Fills form (name required + at least one phone) → taps MainButton
3. Frontend calls `POST /api/webapp/contact` with `tma` auth header
4. Endpoint validates via `ContactCreateRequest` schema → calls `ContactCreator.create_contact()`
5. Service validates phones → repo INSERTs into contacts (status=assigned, disposition=manually_added) → inserts phones
6. Endpoint returns `{ "contact_id": N }` immediately (~10ms)
7. Background task fires `report_manual_add()` → finds manager → builds potential row with ➕ → `ensure_sheet` + `append_to_sheet`
8. On first spreadsheet creation, `create_filter_view()` sets up "Сегодня"/"Bugun" filter on Date column
9. On subsequent dispositions, `_try_update_filter()` checks if day changed → updates filter view date
### Key Decisions
- Contact does NOT appear in current Redis batch — trainee sees it on next "🔄 Новый список"
- `report_manual_add()` writes only to Потенциальные — no Результаты row (no call happened)
- If no spreadsheet exists yet, `report_manual_add()` logs error (not warning) — TelegramErrorHandler sends to error topic
- Filter view IDs cached in module-level dict, lost on restart — next spreadsheet creation restores
- Name validation extracted to `_validate_name_text()` shared by `FormUpdateRequest` and `ContactCreateRequest`
- `assert` replaced with explicit `RuntimeError` for missing `ContactCreator` dependency (survives `-O` flag)
### Test Results
- 1418 tests pass, 0 failures
- 7 new endpoint tests, 4 new service tests, 2 new repo tests, 3 new render tests, 2 new sheets client tests, 1 new enum test
- Manual mutation: 8/9 killed (1 acceptable: GC protection set.add)
- Complexity: all new code A-B range, no C+ functions

## Phase 82c: Background Sheets Report in Disposition Handler (e000aad)
**Date:** 2026-04-13
**Goal:** Move `sheets_reporter.report()` from blocking `await` to background `create_task()` in disposition handler. Handler responds instantly (~0ms vs ~500ms+). Errors handled in background done callback.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/handlers/disposition.py` | Removed `@flags.callback_answer(pre=False)` decorator and `callback_answer: CallbackAnswer` parameter. Replaced `await sheets_reporter.report(...)` with `create_task(sheets_reporter.report(...))` + `_pending_reports` set + `_on_report_done` callback. Removed `try/except NoEmailError` block (errors go to background). Removed duplicate `logger.info("disposition_selected")` (service already logs it). Added `_pending_reports: set[asyncio.Task[None]]` module-level set for GC protection. Added `_on_report_done()` callback: discards task, logs `NoEmailError` as `sheets_no_email`, logs unexpected errors with `exc_info` |
| `tests/call_bot/features/trainee/test_disposition_handler.py` | Added `TestOnReportDone` class with 5 tests: `test_discards_task_from_set`, `test_logs_no_email_error`, `test_logs_unexpected_error`, `test_ignores_cancelled`, `test_no_log_on_success`. Added `_make_done_task()` factory for mock Task objects |
| `docs/call/trainee/sheets-sync.md` | Updated "Email девушки не заполнен" section: removed popup mention, now error goes only to manager topic |
| `docs/plans/2026-04-13-phase82c-background-sheets-report.md` | Implementation plan: 3 tasks, Dishka scope safety analysis, ContextVar propagation analysis |
| `.claude/rules/development-plan.md` | Replaced completed Phase 82b description with Phase 82c. Removed old Phase 82 (disposition buttons rework) from pending |
### How It Works
1. Trainee clicks disposition button → `on_disposition` handler fires
2. Handler fetches card data, applies disposition via `disposition_service.apply_disposition()`
3. Handler creates background task: `create_task(sheets_reporter.report(...))` with `name=f"report-{telegram_id}"`
4. Task added to `_pending_reports` set (GC protection), `_on_report_done` attached as done callback
5. Handler patches contact data locally and fires `fire_and_forget_render()` — returns instantly
6. Background task runs `report()`: manager lookup → row building (uses `_lang_var` ContextVar, auto-copied by `create_task`) → schedule Sheets API calls
7. On completion, `_on_report_done` removes task from set. On `NoEmailError` → `logger.error("sheets_no_email")` → TelegramErrorHandler → error topic. On other errors → `logger.error("background_report_failed", exc_info=exc)`
### Key Decisions
- Dishka REQUEST scope safety: `SheetsReportService` is non-yield provider — no cleanup on scope close. Service + deps survive via Python reference counting. Pool is APP-scoped
- `_lang_var` ContextVar: `create_task()` copies context automatically — bilingual row building works without changes
- No popup for `NoEmailError`: user sees disposition applied + card re-rendered. Manager sees error in topic. Acceptable tradeoff for instant response
- Removed `ContactCardTemplates.contact_not_found()` popup on `ContactNotFoundError` — `CallbackAnswerMiddleware(pre=True)` auto-answers empty. Rare edge case
### Test Results
- 1397 tests pass, 0 failures
- 5 new tests for `_on_report_done`, 9/9 manual mutations killed
- Complexity: `_on_report_done` A(4), `on_disposition` A(4), average A(2.5)

## Phase 82b: Webhook Refactoring + Transcriber Retry (44a2eb1)
**Date:** 2026-04-11
**Goal:** Extract CALL_START to separate handler, split `call_end.py` complexity (C13→B7), add stamina retry to transcriber.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/call_start.py` | `handle_call_start()` — logs lifecycle, publishes CALL_START event for recorder via `publish_call_event()` |
| `docs/plans/2026-04-11-phase82b-webhook-refactor-plan.md` | Implementation plan (4 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/api/routes/__init__.py` | Pure dispatcher: CALL_START dispatched to `handle_call_start()` like CALL_ANSWER/CALL_END. Removed `parse_meta`/`publish_call_event` imports |
| `call_bot/api/routes/call_end.py` | Extracted `_check_alerts(state, cause, contact_id, telegram_id)` — 4 alert checks (unknown combo, NOMONEY, BUSYOUT, dead number). Extracted `_render_card_best_effort(...)` — try/except* render with contact_id in error log. `handle_call_end` now calls both functions |
| `unitalk_recorder/transcriber.py` | Added `@stamina.retry(on=(httpx.ConnectError, httpx.TimeoutException), attempts=3, timeout=60)` to `transcribe()`. Added `httpx` + `stamina` imports |
| `unitalk_recorder/requirements.txt` | Added `stamina>=24.2` |
| `tests/call_bot/api/test_unitalk.py` | Fixed logger patch `call_bot.api.routes.logger` → `call_bot.api.routes.call_start.logger`. Added `test_call_start_with_meta_returns_200` |
### How It Works
1. `handle_webhook` in `__init__.py` dispatches by event: CALL_ANSWER → `call_answer.py`, CALL_END → `call_end.py`, CALL_START → `call_start.py`, others → lifecycle log
2. `call_start.py` logs full payload, parses meta, publishes event for recorder if meta valid
3. `call_end.py`: `handle_call_end()` → store result → publish → mark called → `_check_alerts()` → `_render_card_best_effort()`
4. Transcriber retries 3 times with exponential backoff on network errors (1s→2s→4s), 60s total timeout
### Key Decisions
- Alerting stays in handler (webhook-specific logging, not business logic) — per python-layered-architecture common-violations #7
- `_check_alerts` is a plain function, not a class — per python-design-patterns "function before class"
- `contact_id` added to `webhook_render_failed` log — PR review finding from Phase 82
### Test Results
- 1392 tests pass, 0 failures
- Complexity: `handle_call_end` C(13) → B(7), `_check_alerts` B(7), `_render_card_best_effort` A(1), `handle_webhook` B(6) → A(4)

## Phase 82: Audio Recorder — Redis Pub/Sub + SSE + Recorder Client (0d423b4)
**Date:** 2026-04-11
**Goal:** Record carrier auto-replies on trainee machines to build 3-way mapping (transcription × state/cause × disposition). Server publishes call events via Redis pub/sub, SSE endpoint streams them to external clients, standalone recorder captures Chrome audio.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/call_events.py` | `publish_call_event()` — fire-and-forget Redis pub/sub publish for CALL_START/CALL_ANSWER/CALL_END. `_event_stream()` — async generator subscribing to `call_events:{telegram_id}` channel, yields SSE events + 30s heartbeat. `stream_call_events()` — GET `/api/call-events/{telegram_id}` with HMAC auth via `X-SSE-Secret` header |
| `tests/call_bot/api/test_call_event_publish.py` | 4 tests: pub/sub publish for CALL_END (with state/cause), CALL_START (without), CALL_ANSWER, error swallowing on Redis failure |
| `tests/call_bot/api/test_call_events.py` | 4 tests: SSE auth rejects missing/wrong/empty secret, rejects when sse_secret unconfigured (empty default guard) |
| `unitalk_recorder/recorder.py` | Standalone SSE client + `parecord` subprocess manager. `Recorder` class with start/stop/discard/timeout. `handle_event()` dispatches CALL_START→record, CALL_ANSWER→discard, CALL_END→transcribe+save. Auto-reconnect on connection loss |
| `unitalk_recorder/transcriber.py` | ElevenLabs Scribe API wrapper — `transcribe(wav_path)` returns original language text |
| `unitalk_recorder/analyze.py` | 3-way mapping analysis — loads JSON recordings, fetches dispositions from Postgres via asyncpg, groups by (state, cause), counts transcription frequencies, outputs mapping table |
| `unitalk_recorder/config.py` | Per-machine settings: SERVER_URL, SSE_SECRET, TELEGRAM_ID, ELEVENLABS_API_KEY, RECORDINGS_DIR |
| `unitalk_recorder/install.sh` | Setup script: installs parecord + pip deps, prompts for config values, installs systemd service |
| `unitalk_recorder/call-recorder.service` | systemd unit with `Restart=on-failure`, template instance `call-recorder@username` |
| `unitalk_recorder/requirements.txt` | httpx, httpx-sse, elevenlabs |
| `docs/plans/2026-04-11-phase82-audio-recorder-design.md` | Design spec: architecture (SSE bridge), data flow, storage, analysis approach |
| `docs/plans/2026-04-11-phase82-audio-recorder-plan.md` | Implementation plan: 9 tasks with TDD steps |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/api/routes/__init__.py` | Added `FromDishka[Redis]` to `handle_webhook`, passes `redis=redis` to `handle_call_end` and `handle_call_answer`. For CALL_START lifecycle events with valid meta: parses meta via `parse_meta()`, publishes `publish_call_event(redis, event="CALL_START", ...)` |
| `call_bot/api/routes/call_end.py` | Added `redis: Redis` param to `handle_call_end()`. After `set_result()` succeeds: `publish_call_event(redis, event="CALL_END", state=..., cause=...)` |
| `call_bot/api/routes/call_answer.py` | Added `redis: Redis` param to `handle_call_answer()`. After `set_answered()` succeeds: `publish_call_event(redis, event="CALL_ANSWER", ...)` |
| `libs/config.py` | Added `sse_secret: str = ""` to `CallBotConfig` |
| `main.py` | Import + include `call_events_router` after `unitalk_router` |
| `.env.example` | Added `CALL__SSE_SECRET` |
| `.github/workflows/deploy.yml` | Added `CALL__SSE_SECRET=${{ secrets.CALL__SSE_SECRET }}` to .env heredoc |
| `.claude/rules/project-structure.md` | Added `call_events.py` to webhook routes, added `unitalk_recorder/` section |
| `tests/call_bot/api/test_unitalk.py` | Added `FakeRedis` import, added `redis()` provider method to `_MockProvider` returning `FakeRedis(decode_responses=True)` at APP scope — existing webhook tests now satisfy `FromDishka[Redis]` dependency |
### How It Works
1. Unitalk sends webhook (CALL_START/CALL_ANSWER/CALL_END) → FastAPI handler processes normally (RedisCallState, render card)
2. After processing, handler calls `publish_call_event()` → `redis.publish("call_events:{telegram_id}", json)` — fire-and-forget, failure logged but doesn't break webhook
3. SSE endpoint `GET /api/call-events/{telegram_id}` subscribes to Redis pub/sub channel, streams events to connected clients with 30s keepalive heartbeat
4. Recorder client on trainee machine connects to SSE via HTTPS, receives events in real-time
5. CALL_START → `parecord` starts recording Chrome audio output (monitor sink, 16kHz mono)
6. CALL_ANSWER → stop recording, delete wav (contact answered — not IVR)
7. CALL_END without ANSWER → stop recording → ElevenLabs Scribe transcription → save JSON metadata (contact_id, state, cause, transcription) → delete wav
8. `analyze.py` reads all JSON files, groups by (state, cause), fetches dispositions from Postgres, outputs 3-way mapping table
### Bugs Found and Fixed
- **Auth bypass with empty secret:** `hmac.compare_digest("", "")` returns `True`. If `CALL__SSE_SECRET` not set (default `""`), SSE endpoint was completely open. Fixed: guard `if not expected: raise 403` before compare
- **CancelledError swallowed:** `_event_stream` caught `CancelledError` without re-raising — violated async rule 8. Fixed: added `raise` after logging
- **Subscribe outside try:** `pubsub.subscribe()` was before `try` block — failure leaked pubsub connection. Fixed: moved inside try
- **Publish warning missing traceback:** `logger.warning()` without `exc_info=True` — lost tracebacks. Fixed: added `exc_info=True`
- **Finally block could raise:** Redis cleanup in `finally` could itself fail if Redis is down, hiding original error. Fixed: wrapped in try/except
### Key Decisions
- SSE over polling/WebSocket: real-time delivery (<100ms), works through NAT/firewalls, built-in reconnect
- Redis pub/sub over Streams: fire-and-forget acceptable, no persistence needed, zero storage overhead
- Standalone `unitalk_recorder/` (not part of main app): runs on trainee machines with own dependencies, deployed via SSH+systemd
- Delete wav after transcription, keep only JSON (~30 KB/day/machine vs 240 MB/day)
- Only original language transcription (no translation) — operators speak Uzbek/Russian
### Test Results
- 1391 tests pass, 0 failures
- 8 new tests (4 pub/sub publish, 4 SSE auth)
- Manual mutation score: 7/8 (87.5%) — 1 survived mutation is defensive broadening (acceptable)

## Phase 82: Instant Callback Response + Background Render (b83dc94)
**Date:** 2026-04-10
**Goal:** Make inline buttons feel instant by auto-answering callbacks via `CallbackAnswerMiddleware`, rendering cards/batches as fire-and-forget background tasks, and parallelizing I/O in `on_understood`.
### Created Files
| File | Purpose |
|------|---------|
| `tests/call_bot/features/trainee/test_callback_answer_middleware.py` | 2 tests: middleware registered in `dp.callback_query`, ordered before `ThrottleMiddleware` |
| `tests/call_bot/features/trainee/test_background_render.py` | 5 tests: `fire_and_forget_render` tracking in `_pending` set, descriptive task names, exception logging without crash; same for batch variant |
| `docs/plans/2026-04-10-phase82-instant-callback.md` | Implementation plan (9 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | Added `CallbackAnswerMiddleware(pre=True)` to `create_dp()` before `ThrottleMiddleware` — auto-answers all callback queries instantly |
| `call_bot/features/trainee/handlers/card.py` | Added `@flags.callback_answer(pre=False)` + `CallbackAnswer` param to `on_contact`, `on_call`, `on_refresh`. Replaced `await callback.answer(text)` → `callback_answer.text = text`. Replaced `await render_card()` → `fire_and_forget_render()` |
| `call_bot/features/trainee/handlers/batch.py` | `on_understood`: parallelized `edit_reply_markup` + `load_batch` via `asyncio.TaskGroup` with `_safe_remove_keyboard` wrapper (`contextlib.suppress(TelegramAPIError)`). `on_back`: replaced `await render_batch_list()` → `fire_and_forget_batch_render()`. `on_new_batch`/`on_refresh_batch`: added `@flags.callback_answer(pre=False)` + `CallbackAnswer`. Removed bare `callback.answer()` from `on_understood`/`on_back` (middleware handles) |
| `call_bot/features/trainee/handlers/disposition.py` | Added `@flags.callback_answer(pre=False)` + `CallbackAnswer`. Fixed `except ContactNotFoundError` → `except* ContactNotFoundError` (bug: `get_card_data()` uses TaskGroup → wraps in ExceptionGroup). Replaced `await render_card()` → `fire_and_forget_render()` |
| `call_bot/features/trainee/handlers/onboarding.py` | Removed bare `await callback.answer()` from `on_next_step` (middleware handles) |
| `call_bot/features/trainee/render_card.py` | Added `_pending_renders: set[Task]`, `_on_render_done()` callback (logs with `exc_info=`), `fire_and_forget_render()`, `drain_pending_renders()` |
| `call_bot/features/trainee/render_batch.py` | Added `_pending_batch_renders: set[Task]`, `_on_batch_render_done()`, `fire_and_forget_batch_render()`, `drain_pending_batch_renders()` |
| `tests/mock_server/client.py` | `click_button()` now calls `drain_pending_renders()` + `drain_pending_batch_renders()` after `feed_update` — ensures background renders complete before test assertions |
| `.claude/rules/handlers.md` | Added rules 12 (callback answer pattern) and 13 (background render pattern) |
| `.claude/rules/middleware.md` | Added rule 15 documenting `CallbackAnswerMiddleware` |
| `.claude/rules/main.md` | Added step 6 documenting `CallbackAnswerMiddleware` registration in boot order |
### How It Works
1. `CallbackAnswerMiddleware(pre=True)` registered in `create_dp()` — answers ALL callback queries before handler runs (removes Telegram "thinking" spinner)
2. Handlers with dynamic text (error popups, status messages) use `@flags.callback_answer(pre=False)` — middleware defers answer until handler sets `callback_answer.text`
3. `fire_and_forget_render()` creates `asyncio.Task` for `render_card()`, tracked in `_pending_renders` set with `add_done_callback` for cleanup + error logging via `exc_info=`
4. `on_understood` runs `edit_reply_markup` + `load_batch` in parallel via `asyncio.TaskGroup` — saves ~100ms (Telegram API + Postgres overlap)
5. `_safe_remove_keyboard` wraps `edit_reply_markup` with `suppress(TelegramAPIError)` — keyboard removal is cosmetic, must not cancel `load_batch` in TaskGroup
### Bugs Found and Fixed
- `disposition.py` used `except ContactNotFoundError` but `get_card_data()` internally uses `TaskGroup` → exception wrapped in `ExceptionGroup` → bare `except` never caught it. Fixed to `except* ContactNotFoundError`
### Key Decisions
- `on_understood` keeps `await` render (not fire-and-forget) because it uses `send_message` and needs `msg_id` back for Redis
- `on_new_batch`/`on_refresh_batch` keep `await render_batch_list()` — sequential state flow requires completion before handler returns
- `sheets_reporter.report()` stays awaited in `on_disposition` — may raise `NoEmailError` which sets `callback_answer.text`
### Test Results
- 1383 tests pass, 0 failures
- 7 new tests (2 middleware registration, 5 background render lifecycle)
- Manual mutation score: 8/10 (80%) — 2 survived mutations are defensive patterns (error logging, error suppression)

## Phase 81: Webapp Data Embedding — Dynamic HTML Endpoint (71d11d2)
**Date:** 2026-04-10
**Goal:** Eliminate 100-300ms API round-trip by embedding form data as JSON in the HTML response. Server renders `webapp/index.html` with `<script id="__DATA__">` containing contact data — JS uses it instantly instead of fetching via separate API call.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/api/routes/webapp/page.py` | `GET /webapp` endpoint — reads HTML template at module level, embeds JSON per request. Graceful degradation on error. XSS-safe `</` escaping |
| `tests/call_bot/api/webapp/test_page.py` | 11 tests: valid/missing/invalid contact_id, fallback on error, mount order, XSS safety |
| `docs/plans/2026-04-10-phase81-webapp-data-embedding.md` | Implementation plan (6 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/protocols.py` | Added `PageDataReader` protocol — `get_page_data(contact_id)` without auth check (ISP: separate from `FormReader` which requires `telegram_id`) |
| `call_bot/services/contact_form_service.py` | Added `get_page_data()` method — same as `get_form()` minus access check |
| `call_bot/providers/contact_form.py` | Added `PageDataReader` to `AnyOf` return type |
| `main.py` | Import + include `webapp_page_router` before `StaticFiles("/webapp")` mount |
| `.claude/rules/main.md` | Documented mount order (CRITICAL) + page.py route |
| `.claude/rules/project-structure.md` | Added `page.py`, `PageDataReader` to file map |
### How It Works
1. Module-level: read `webapp/index.html` once, validate `<!--__DATA__-->` marker exists
2. `GET /webapp?contact_id=42` → `PageDataReader.get_page_data(42)` → `FormData`
3. Serialize via `FormResponse.model_dump_json()` (same schema as API endpoint)
4. Escape `</` → `<\/` (prevent `</script>` XSS), inject into HTML template
5. Frontend: `document.getElementById("__DATA__")` → `JSON.parse()` → `mountForm()` directly (skip skeleton + API fetch)
6. Fallback: missing contact_id, ContactNotFoundError, or any exception → plain HTML → frontend falls back to API fetch
### Key Decisions
- `PageDataReader` protocol (not `FormReader`) — `FormReader.get_form()` requires `telegram_id` for access check, page endpoint has no auth
- `except Exception` with `logger.exception()` for graceful degradation — Mini App page must always load (200), never 500
- Module-level HTML read — one file read at import, reused for all requests
- `</` → `<\/` escaping — standard JSON-in-HTML-script-tag safety pattern
### Test Results
- 1376 tests pass, 0 failures
- 4/4 manual mutations killed (negative contact_id, XSS escaping, broad except, template return)

## Phase 77c: Postgres + Redis Backups, Data Migration, CI/CD (2bb5bac..0dcdd03)
**Date:** 2026-04-08
**Goal:** Add automated Postgres backups with rotation, one-time data migration scripts (Supabase → local Postgres, Upstash Redis → local Docker Redis), update CI/CD pipeline for local infrastructure, set up GitHub Secrets.
### Created Files
| File | Purpose |
|------|---------|
| `deployment/call-bot/backup/backup.sh` | Daily pg_dump in custom format (`-Fc`) to `/opt/bots-prod/backups/`, 7-day rotation via `find -mtime +7 -delete`, `pg_restore --list` validation for dump integrity. Runs via host cron at 03:00 |
| `deployment/call-bot/backup/restore-test.sh` | Restore verification: creates temp DB `bots_restore_test`, restores latest dump, shows row counts, cleanup via `trap EXIT` (no orphan DBs on failure) |
| `scripts/migrate_supabase.sh` | One-time Supabase → Postgres migration. 5 steps: (1) add temp `phone` column, (2) load `call_bot_data.sql` with `--single-transaction`, (3) extract phones to `contact_phones` in `BEGIN/COMMIT`, (4) load managers via `sed` extraction + staging table (`name→pseudonym`, `password→email_password`), (5) reset sequences. All steps use `ON_ERROR_STOP=1`. Row count verification after contacts and managers |
| `scripts/migrate_redis.sh` | One-time Upstash → Docker Redis migration. Embedded Python: `SCAN` source → type-aware copy (string/hash/list/set/zset) → target. Per-key `try/except`, TTL preservation, TTL=-2 skip (expired keys). Exits non-zero on any errors |
| `scripts/data/` | Data dump files (`.gitignore`d — contain PII). Generated locally via `supabase db dump --linked --schema call_bot --data-only` and `--schema public` |
| `docs/plans/2026-04-08-phase77c-plan.md` | Implementation plan (7 tasks) + deploy runbook |
### Changed Files
| File | What changed |
|------|-------------|
| `.github/workflows/deploy.yml` | Added `DATABASE_URL=postgresql://bots:PASSWORD@postgres:5432/bots` and `POSTGRES_PASSWORD` to .env generation. Changed `REDIS_URL` from `${{ secrets.REDIS_URL }}` (Upstash) to hardcoded `redis://redis:6379/0`. Added `DOCKER_GID` runtime detection (`stat -c '%g' /var/run/docker.sock`). Removed `rm -f oauth_credentials.json authorized_user.json` (one-time cleanup done). Removed `CALL__SIP_LINE` (dead since Phase 77b). Added watchdog + backup files to SCP copy list. Added `docker compose build watchdog`. Added backup cron setup (idempotent `crontab` update). Updated Required GitHub Secrets comments |
| `main.py` | Kept `drop_pending_updates=True` — needed for first polling→webhook switch. Will remove after first successful deploy |
| `.dockerignore` | Added `scripts` exclusion — migration scripts not needed in production image |
| `.env.example` | Added `DATABASE_URL` and `POSTGRES_PASSWORD` entries with Docker/local-dev examples |
| `.gitignore` | Added `scripts/data/` — dump files contain PII (phones, names, passwords) |
### How It Works
1. **Backup flow:** Host cron (03:00 daily) → `backup.sh` → `docker compose exec -T postgres pg_dump --schema=call_bot -Fc` → write to host → validate via `pg_restore --list` → rotate files older than 7 days
2. **Supabase migration:** Run on server after deploy. Supabase prod has `contacts.phone` column (phone migrations never applied to prod). Script adds temp `phone` column to local schema, loads dump, extracts phones to `contact_phones` table, loads managers from `public.managers` with column renaming (`name→pseudonym`, `password→email_password`), resets identity sequences
3. **Redis migration:** Run on server. Connects to both Upstash (source) and Docker Redis (target) from inside the API container. SCAN → type-detect → copy with TTL preservation. Per-key error handling prevents single failure from aborting migration
4. **CI/CD:** deploy.yml generates `.env` with local Postgres/Redis URLs instead of cloud service URLs. Cron and backup scripts deployed automatically. Watchdog image built on server
### GitHub Secrets Changes
| Action | Secret | Why |
|--------|--------|-----|
| Added | `POSTGRES_PASSWORD` | Local Postgres password |
| Added | `TELEGRAM_WEBHOOK_SECRET` | Missing — required for webhook validation |
| Added | `SHEETS_MANAGER_EMAIL` | Missing — referenced in deploy.yml but never created |
| Added | `GOOGLE_SERVICE_ACCOUNT_JSON` | Service account key JSON (from Phase 80) |
| Deleted | `SIP_LINE` | Removed from config in Phase 77b |
| Deleted | `GOOGLE_AUTHORIZED_USER_JSON` | Replaced by service account in Phase 80 |
| Deleted | `GOOGLE_OAUTH_CREDENTIALS_JSON` | Replaced by service account in Phase 80 |
### Key Decisions
- Bash scripts over Python for migration — `supabase db dump` produces SQL, direct load into psql is simpler than parsing in Python
- `ON_ERROR_STOP=1` + `--single-transaction` for psql — prevents partial data load on errors
- Data dumps in `.gitignore` not git — contain real PII (phone numbers, emails, plaintext passwords of managers)
- `sed` for managers extraction from public dump — fragile but acceptable for one-time use with row count verification
- `drop_pending_updates=True` kept — first webhook deploy, remove after verification
### Post-deploy Steps (manual)
1. `scp -r scripts/ bots-prod:/opt/bots-prod/scripts/`
2. `./scripts/migrate_supabase.sh`
3. `SOURCE_REDIS_URL="rediss://..." ./scripts/migrate_redis.sh`
4. Verify bot responds, run `backup.sh` + `restore-test.sh`
### Test Results
- 1363 tests pass, 0 failures (main.py change only — removed/restored 3 lines)
- Ruff clean, mypy clean (pre-existing only)
- Plan: `docs/plans/2026-04-08-phase77c-plan.md`
- Commits: 2bb5bac..0dcdd03

## Phase 78: Docker Redis Service + Connection Hardening (7bfe958)
**Date:** 2026-04-07
**Goal:** Add Redis as a Docker Compose service with persistence and security hardening. Harden Redis client connection with timeouts/keepalive. Remove stamina retry from Redis repositories (local Docker Redis doesn't need it). Fix pre-existing bug where webhook handlers caught wrong exception types for Redis errors.
### Created Files
| File | Purpose |
|------|---------|
| `docs/plans/2026-04-07-phase78-plan.md` | Implementation plan (7 tasks) |
| `docs/plans/2026-04-07-phase78-redis-docker-design.md` | Design document — Redis Docker architecture, persistence, security decisions |
### Changed Files
| File | What changed |
|------|-------------|
| `deployment/call-bot/compose.yaml` | Added `redis:7-alpine` service: `user: "999:999"` (avoids cap_drop:ALL issue), `read_only: true`, AOF+RDB hybrid persistence (`aof-use-rdb-preamble`), `maxmemory 256mb`, `noeviction` policy, `tcp-keepalive 300`, healthcheck `redis-cli ping`, 512M memory limit, `backend` network only. Added `redis-data:` volume. Added `depends_on: redis (service_healthy)` to bot and api. Updated watchdog `WATCH_CONTAINERS` to include redis |
| `libs/providers/infra.py` | Hardened `redis()` provider: added `socket_timeout=5`, `socket_connect_timeout=10`, `socket_keepalive=True`, `health_check_interval=30`. Added `await client.ping()` for startup verification. Added `redis_client_created`/`redis_client_closed` structured logs (matching asyncpg pattern). Updated docstring |
| `call_bot/repositories/redis_session.py` | Removed `import stamina` and all 11 `@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)` decorators. Replaced `self._redis.delete()` → `self._redis.unlink()` in `reset()` method (non-blocking for large keys) |
| `call_bot/repositories/redis_call_state.py` | Removed `import stamina` and all 9 `@stamina.retry` decorators. Replaced `self._redis.delete()` → `self._redis.unlink()` in `reset()` method. Kept `delete()` in `clear_calling` (tiny flag key) and `_save_raw` pipeline (flag management) |
| `call_bot/api/routes/call_end.py` | **Bug fix:** Changed `except (ConnectionError, TimeoutError)` → `except RedisError` for `set_result` guard. Changed `except (ConnectionError, TimeoutError, httpx.ConnectError, httpx.TimeoutException)` → `except (asyncpg.PostgresError, asyncpg.InterfaceError, RedisError, httpx.ConnectError, httpx.TimeoutException)` for `mark_called` guard. Added `import asyncpg` and `from redis.exceptions import RedisError` |
| `call_bot/api/routes/call_answer.py` | **Bug fix:** Changed `except (ConnectionError, TimeoutError)` → `except RedisError` for `set_answered` guard. Changed `except* (ConnectionError, TimeoutError, asyncio.TimeoutError)` → `except* (RedisError, asyncio.TimeoutError)` in render guard. Added `from redis.exceptions import RedisError` |
| `call_bot/api/routes/webapp/form.py` | **Bug fix:** Changed `except* (ConnectionError, TimeoutError, asyncio.TimeoutError)` → `except* (RedisError, asyncio.TimeoutError)` in `_try_rerender_card`. Added `from redis.exceptions import RedisError` |
| `main.py` | Removed misleading `logger.info("redis_connected")` line — Redis.from_url is lazy (no actual connection). Now `infra.py` does proper `ping()` + log at provider creation |
| `tests/call_bot/api/test_unitalk.py` | Updated 3 tests: `ConnectionError("Redis down")` → `redis.exceptions.ConnectionError("Redis down")`, `ConnectionError("DB down")` → `asyncpg.InterfaceError("DB down")`. Added `import asyncpg, redis.exceptions` |
| `.env.example` | Changed `REDIS_URL` default from `redis://localhost:6379/0` to `redis://redis:6379/0` (Docker). Added comment with localhost alternative for dev |
| `.claude/rules/database.md` | Added item 22: Docker Redis configuration reference |
| `.claude/rules/error-handling.md` | Replaced two Redis stamina bullet points with single "Redis (local Docker) — no stamina needed" note |
| `.claude/rules/main.md` | Added "Environment files" section documenting .env/.env.test/.env.example |
| `.claude/rules/development-plan.md` | Updated Phase 78 description. Added redis-patterns skill to pre-planning checklist |
| `CLAUDE.md` | Added "Environment files" section |
### How It Works
1. **Docker Compose** — Redis starts on `backend` network (internal, no external access). Bot/API wait via `depends_on: redis (service_healthy)`. Healthcheck: `redis-cli ping` every 10s
2. **Connection** — `InfraProvider.redis()` creates client with timeouts and keepalive. `ping()` verifies connection at startup. Structured logs on create/close
3. **No retry needed** — Local Docker Redis on bridge network. redis-py handles reconnection. Same rationale as asyncpg in Phase 77a. Webhook handlers keep explicit `try/except RedisError` at HTTP boundary for 500 response
4. **Persistence** — AOF with `everysec` fsync + RDB preamble. RDB snapshot every 60s if 1000+ changes. Named volume `redis-data`
5. **Security** — `cap_drop: ALL`, `read_only: true`, `no-new-privileges:true`, `user: "999:999"` (runs as redis user, no root)
### Bugs Found and Fixed
- **CRITICAL (pre-existing):** Webhook handlers (`call_end.py`, `call_answer.py`, `form.py`) caught `builtins.ConnectionError`/`TimeoutError` but redis-py raises `redis.exceptions.ConnectionError`/`TimeoutError` — completely different class hierarchy. The `except` guards were dead code for actual Redis failures. Fixed to catch `redis.exceptions.RedisError`
- **HIGH (pre-existing):** `mark_called` guard in `call_end.py` caught `builtins.ConnectionError` for asyncpg errors. asyncpg raises `asyncpg.PostgresError`/`InterfaceError`. Fixed
- **Redis `cap_drop: ALL` crash** — Redis Alpine entrypoint uses `gosu` to switch from root to redis user, requires `SETUID`/`SETGID` caps. Fixed with `user: "999:999"` to skip the user switch entirely
### Key Decisions
- `user: "999:999"` over `cap_add: SETUID, SETGID` — cleaner than adding caps back. Redis doesn't need root at all. UID 999 is the redis user in Alpine
- `unlink()` only in `reset()` methods (large session/call-state hashes). `delete()` kept for tiny flag keys in pipeline and `clear_calling`
- `RedisError` (base class) in webhook guards — catches all redis-py failures, not just connection/timeout
### Test Results
- 1345 tests pass, 0 failures
- 3 webhook tests updated to use correct exception types
- Ruff clean, mypy clean (pre-existing redis-py stub issues only)
- Docker Compose smoke test: Redis starts healthy, PONG response, maxmemory-policy=noeviction confirmed
- Plan: `docs/plans/2026-04-07-phase78-plan.md`
- Design: `docs/plans/2026-04-07-phase78-redis-docker-design.md`
- Commit: 7bfe958

## Phase 77b: Docker Postgres + Migration Runner + Watchdog (f640a5f)
**Date:** 2026-04-07
**Goal:** Add Postgres container to Docker Compose, automatic migration runner at startup, watchdog container for crash alerts. Clean up dead sip_line config and Supabase test fixtures.
### Created Files
| File | Purpose |
|------|---------|
| `db/__init__.py` | Package marker (enables `from db.migrate import run_migrations`) |
| `db/migrate.py` | Migration runner: `run_migrations(pool)` — acquires advisory lock (`pg_advisory_lock(77_000_001)`), creates `call_bot.applied_migrations` tracking table, applies unapplied `.sql` files from `db/migrations/call_bot/` in sorted filename order, each in own transaction. Explicit `pg_advisory_unlock` in finally block. Logs failed filename before re-raising |
| `db/migrations/call_bot/001_init.sql` | Consolidated call_bot schema (from `setup_local.sql`): 5 tables, 6 indexes, 2 triggers, 5 RPC functions. Idempotent (`IF NOT EXISTS`, `CREATE OR REPLACE`) |
| `deployment/call-bot/watchdog/watchdog.py` | Docker event listener: streams `/events` from Docker socket, filters `die`/`oom` for watched containers, sends HTML alerts to Telegram error topic via `urllib.request`. Auto-reconnects on socket failure. `html.escape()` on container names. Logs JSON parse failures |
| `deployment/call-bot/watchdog/Dockerfile` | `python:3.13-slim-bookworm`, non-root user (uid 1001), zero pip packages |
| `tests/libs/test_migrate.py` | 5 integration tests: tracking table creation, 001_init.sql applied, idempotency, filename order, all 5 tables exist |
| `docs/plans/2026-04-07-phase77b-plan.md` | Implementation plan (8 tasks) |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | Added `run_migrations(pool)` after container creation, before `create_dp()`. Wrapped in try/except for structured `migrations_failed_bot_cannot_start` log. Reused `pool` in debug seed block (removed duplicate `container.get(asyncpg.Pool)`) |
| `api_main.py` | Added `run_migrations(pool)` in `lifespan()` before bot setup. Wrapped startup in try/except — on failure, closes container before re-raising (prevents resource leak). `container` extracted to local variable for reuse |
| `deployment/call-bot/compose.yaml` | Added `postgres:17` service (backend network, `pgdata` volume, healthcheck, journald logging, memory tuning: `shared_buffers=128MB`, `effective_cache_size=384MB`, `max_connections=50`). Added `watchdog` service. Bot/API: `depends_on: postgres (service_healthy)`, `init: true`, dual networks (`web` + `backend`). API: `stop_grace_period: 30s`. Network isolation: `backend` is `internal: true`. Postgres caps: `CHOWN`, `SETUID`, `SETGID`, `DAC_OVERRIDE`, `FOWNER`. Watchdog: `group_add: "${DOCKER_GID}"` for socket access |
| `deployment/call-bot/Dockerfile` | Pinned both stages to `python:${PYTHON_VERSION}-slim-bookworm` |
| `.dockerignore` | Removed `db` and `supabase` exclusions — migration runner files must be in Docker image |
| `libs/config.py` | Removed `sip_line: str \| None = None` from `CallBotConfig`. Changed `database_url: str \| None = None` to `database_url: str` (required) |
| `libs/providers/infra.py` | Removed 3-line `database_url` None check (Pydantic validates required field) |
| `call_bot/services/call_service.py` | Removed `Settings` dependency. Replaced `trainee_sip or self._settings.call.sip_line` with `manager.sip_line if manager else None`. Removed `_settings` from `__slots__` |
| `call_bot/providers/call_service.py` | Removed `Settings` import and parameter from `call_service()` provider method |
| `tests/conftest.py` | Removed: `from typing import Any`, `delete_all()`, `cleanup_db` fixture, `create_test_contact()` (Supabase), `create_test_manager()` (Supabase). Kept: `supabase` fixture (visa_bot), all asyncpg fixtures |
| `tests/call_bot/services/test_call_service.py` | Removed `settings` fixture. Added `test_no_sip_line_returns_error` and `test_no_manager_returns_sip_error`. Removed `test_fallback_to_settings_sip_line` |
| `tests/call_bot/scenarios/test_manager_flow.py` | Updated MockHolder: removed `CallBotConfig`, added `database_url`, removed `settings` from CallService. Updated `_make_test_manager(sip_line=)` param. Updated `test_call_with_no_sip_line` |
| 5 API test files | Added `database_url="postgresql://localhost/test"` to all `Settings(...)` instantiations |
| `.claude/rules/main.md` | Updated boot order (step 4: run_migrations), added Postgres note to shutdown, updated webhook API section |
| `.claude/rules/database.md` | Added "Migrations (call_bot)" section, updated local Postgres setup, added Docker Postgres item |
| `.claude/rules/project-structure.md` | Updated db/ section, added deployment/watchdog, added test_migrate.py |
| `.claude/rules/development-plan.md` | Marked Phase 77b as completed |
### Deleted Files
| File | Why |
|------|-----|
| `db/setup_local.sql` | Replaced by `db/migrations/call_bot/001_init.sql` |
| 16 old migration files (`001_initial.sql` through `last_call_cause.sql`) | Consolidated into single `001_init.sql` |
| `tests/call_bot/test_db_smoke.py` | Supabase connectivity test, obsolete |
### How It Works
1. **Startup** — `main.py`/`api_main.py` resolve `asyncpg.Pool` from Dishka container, call `run_migrations(pool)`
2. **Migration runner** — acquires advisory lock (prevents bot+API race), creates tracking table if missing, scans `db/migrations/call_bot/*.sql`, applies unapplied files in sorted order, each in own transaction
3. **Docker Compose** — Postgres starts first (healthcheck: `pg_isready`), bot/API wait via `depends_on: service_healthy`, then connect and run migrations. Watchdog listens to Docker socket for die/oom events
4. **Network isolation** — Postgres on `backend` (internal, no external access). Bot/API on both `web` + `backend`. Caddy on `web` only. Watchdog on `web` (needs outbound for Telegram API)
### Bugs Found and Fixed (Docker Smoke Test)
- **Postgres `read_only: true`** — incompatible with entrypoint `chown`. Removed
- **Postgres `cap_drop: ALL`** — breaks `chown`. Added 5 required caps
- **Postgres command format** — YAML list `-c shared_buffers=128MB` passed as single arg with leading space. Split into separate `-c` and value items
- **Watchdog socket permission** — uid 1001 can't read docker.sock. Added `group_add: "${DOCKER_GID}"`
### Key Decisions
- Advisory lock ID `77_000_001` — unique, documented, prevents concurrent migration runs
- Explicit `pg_advisory_unlock` in finally block (not relying on connection pool return)
- `database_url` required at Settings level — Pydantic validates, removed manual None check
- Manager `sip_line` is the only SIP source (removed `settings.call.sip_line` fallback)
- Container resource leak prevention: `api_main.py` lifespan closes container on startup failure
### Test Results
- 1345 tests pass, 0 failures
- 5 new migration runner tests
- Ruff clean, mypy clean
- Docker Compose smoke test: build, start Postgres/bot/API/watchdog, verify migrations, teardown
- Plan: `docs/plans/2026-04-07-phase77b-plan.md`
- Commit: f640a5f

## Phase 77a: Rewrite call_bot repositories to asyncpg (e6d6dd9..35e50da)
**Date:** 2026-04-07
**Goal:** Replace Supabase SDK with asyncpg in all call_bot repositories. Dev/test on local Postgres. visa_bot stays on Supabase untouched.
### Created Files
| File | Purpose |
|------|---------|
| `db/setup_local.sql` | Consolidated call_bot schema for local Postgres (5 tables, 6 indexes, 2 triggers, 5 RPC functions). Idempotent (`IF NOT EXISTS`, `CREATE OR REPLACE`). Includes Phase 77a bug fix: `assign_batch` resets disposition/streak on re-assignment |
| `db/migrations/call_bot/015_managers_table.sql` | `call_bot.managers` table (13 columns: id, telegram_id, pseudonym, real_name, email, email_password, spreadsheet_id, unitalk_login, unitalk_password, sip_line, role, is_active, created_at) |
| `call_bot/repositories/manager_repo.py` | asyncpg `ManagerRepository(Pool)` — 8 methods (get_by_telegram_id, get_active_by_role, get_all, get_by_id, update_active, upsert, update_spreadsheet_id, delete_by_telegram_ids). `_ALLOWED_COLUMNS` whitelist for dynamic SQL. None guard in `update_active` |
| `call_bot/providers/manager.py` | `ManagerProvider(Pool)` — REQUEST scope, auto-discovered. Exposes repo as 7 protocol aliases via `AnyOf` |
| `tests/call_bot/repositories/test_manager_repo.py` | 25 integration tests for ManagerRepository (protocol compliance, CRUD, upsert conflict, forbidden columns) |
| `tests/call_bot/providers/test_manager_provider.py` | 6 unit tests for ManagerProvider DI wiring with `AsyncMock(spec=asyncpg.Pool)` |
### Changed Files
| File | What changed |
|------|-------------|
| `libs/config.py` | Added `database_url: str \| None = None` to Settings (after redis_url) |
| `libs/models/manager.py` | Renamed: `name→pseudonym`, `password→unitalk_password`. Added: `email_password`, `unitalk_login`. Reordered fields. Docstring: "public schema" → "call_bot schema" |
| `libs/providers/infra.py` | Added `get_pool()` provider: `asyncpg.create_pool(dsn, min=2, max=10)` with `_init_connection` for JSON/JSONB codecs. APP scope, yield+close lifecycle |
| `libs/providers/__init__.py` | Removed `ManagerProvider` from `get_libs_providers()` (moved to call_bot/) |
| `libs/dev/seed.py` | Rewritten from Supabase SDK to asyncpg. `run_seed(pool)` upserts dev manager + 3 test contacts |
| `main.py` | Debug seed: `await run_seed(await container.get(asyncpg.Pool))` instead of Supabase client |
| `call_bot/repositories/contact_repo.py` | Complete rewrite: `AsyncClient→Pool`, 14 methods. RPC calls via `SELECT call_bot.func($1)`. `_ALLOWED_COLUMNS` whitelist. `zip(*updates, strict=True)` for mark_called_batch. `UNNEST` for batch insert. Removed `@stamina.retry` |
| `call_bot/repositories/contact_phone_repo.py` | Complete rewrite: `AsyncClient→Pool`, 5 methods. `json.dumps()` for JSONB params in `replace_phones`. `UNNEST` for `bulk_insert_phones`. Removed `@stamina.retry` |
| `call_bot/providers/contact.py` | `AsyncClient→Pool` in both REQUEST and APP scope provide methods |
| `call_bot/providers/contact_phone.py` | `AsyncClient→Pool` in provide method |
| `call_bot/features/topic/templates/trainee_list.py` | `format_name(name=)` → `format_name(pseudonym=)` |
| `call_bot/features/topic/handlers/trainee_list.py` | `m.name→m.pseudonym`, `manager.name→manager.pseudonym` in two locations |
| `call_bot/features/topic/handlers/add_trainee/get_sip.py` | Upsert dict keys: `"name"→"pseudonym"`, `"password"→"unitalk_password"` |
| `call_bot/services/sheets_report_service.py` | `manager.name→manager.pseudonym` |
| `tests/conftest.py` | Added: `test_pool` (per-test asyncpg pool), `cleanup_pg`, `delete_call_bot_data`, `create_test_contact_pg`, `create_test_manager_pg`. Unix socket DSN (`postgresql:///bots_test`) |
| `tests/call_bot/repositories/conftest.py` | Replaced: `supabase→test_pool`, `cleanup_db→cleanup_pg`, `ContactRepository(supabase)→ContactRepository(test_pool)` |
| `tests/call_bot/repositories/test_contact_repo.py` | Rewritten: `supabase→test_pool`, `create_test_contact→create_test_contact_pg`, asyncpg verification queries |
| `tests/call_bot/repositories/test_contact_repo_disposition.py` | Same pattern: Supabase→asyncpg for apply_disposition + move_to_trash tests |
| `tests/call_bot/repositories/test_contact_phone_repo.py` | Rewritten from mock-based unit tests to asyncpg integration tests (protocol, CRUD, bulk) |
| `tests/call_bot/scenarios/test_topic_flow.py` | `_make_owner`/`_make_trainee`: `name→pseudonym`. Upsert assertion: `password→unitalk_password` |
| `tests/call_bot/services/test_sheets_report_service.py` | All 17 `manager.name→manager.pseudonym` + 1 `manager_no_sid.name→pseudonym` |
| `.claude/rules/database.md` | Added "Two backends" section, asyncpg patterns, local Postgres setup docs |
| `.claude/rules/dependency-injection.md` | Updated InfraProvider description (Pool+AsyncClient), ManagerProvider moved to call_bot |
| `.claude/rules/project-structure.md` | Added db/ section, manager_repo in call_bot, Pool annotations on repos |
| `pyproject.toml` + `uv.lock` | Added `asyncpg>=0.31.0` dependency |
### Deleted Files
| File | Why |
|------|-----|
| `libs/repositories/manager_repo.py` | Replaced by `call_bot/repositories/manager_repo.py` (asyncpg) |
| `libs/providers/manager.py` | Replaced by `call_bot/providers/manager.py` (auto-discovered) |
| `tests/libs/repositories/test_manager_repo.py` | Replaced by `tests/call_bot/repositories/test_manager_repo.py` |
| `tests/libs/repositories/conftest.py` | No more libs repo tests |
| `tests/libs/providers/test_manager_provider.py` | Replaced by `tests/call_bot/providers/test_manager_provider.py` |
| `tests/call_bot/repositories/test_contact_repo_unit.py` | MagicMock Supabase unit tests obsolete (integration tests cover all) |
### How It Works
1. **Config** — `Settings.database_url` loaded from `DATABASE_URL` env var. Test fixture reads `DATABASE_TEST_URL` directly via `os.environ`
2. **Pool creation** — `InfraProvider.get_pool()` creates `asyncpg.Pool` at APP scope with JSON/JSONB codec registration via `_init_connection`. Pool shared across all requests. Yields + closes on shutdown
3. **Repos** — `ContactRepository(pool)`, `ContactPhoneRepository(pool)`, `ManagerRepository(pool)`. All use `pool.fetch/fetchrow/fetchval/execute` with `$1` positional params. RPC calls: `SELECT call_bot.func($1, $2)`. Dynamic SQL protected by `_ALLOWED_COLUMNS` frozenset whitelist
4. **Providers** — `ContactProvider`, `ContactPhoneProvider`, `ManagerProvider` inject `asyncpg.Pool` from Dishka, create repo instances. Auto-discovered via `get_all_providers()`
5. **Tests** — `test_pool` fixture creates per-test asyncpg pool to `bots_test` DB (Unix socket, peer auth). `cleanup_pg` deletes all call_bot tables in FK-safe order before/after each test
### Bug Found and Fixed
- **assign_batch stale disposition** — contacts returned after 3-day cooldown kept old `disposition/disposition_at/disposition_by` from previous trainee. Fix: `assign_batch` RPC now resets all disposition fields + `noanswer_streak` + `last_call_status` on re-assignment
- **update_active None crash** — `ManagerRepository.update_active()` would crash with `TypeError` on non-existent manager (fetchrow returns None → dict(None)). Fixed with explicit None guard + ValueError
### Key Decisions
- Manager protocols stay in `libs/repositories/protocols.py` (shared by middleware — avoids `libs→call_bot` dependency)
- Manager model stays in `libs/models/` (shared by both bots + middleware). Field renames in-place
- Per-test pool fixture (not session-scoped) — avoids event loop mismatch with pytest-asyncio function-scoped loops
- Unix socket DSN (`postgresql:///bots_test`) — avoids password auth issues with peer auth
- No `@stamina.retry` on local Postgres repos — asyncpg Pool handles reconnection internally
### Test Results
- 129 repo tests pass (25 manager + 20 contact + 12 phone + 72 Redis)
- 40 provider tests pass
- 8 Manager model tests pass (including 2 Hypothesis roundtrip)
- Ruff clean, mypy clean, bandit B608 false positives suppressed
### Migration (manual steps)
```bash
# One-time local setup:
sudo -u postgres psql -c "CREATE ROLE ruslan SUPERUSER LOGIN"
sudo -u postgres createdb -O ruslan bots_dev
sudo -u postgres createdb -O ruslan bots_test
psql -d bots_dev -f db/setup_local.sql
psql -d bots_test -f db/setup_local.sql
# .env.test:
DATABASE_URL=postgresql:///bots_dev
DATABASE_TEST_URL=postgresql:///bots_test
```
- Plan: `docs/plans/2026-04-07-phase77a-plan.md`
- Design: `docs/plans/2026-04-06-phase77a-design.md`
- Commits: e6d6dd9..35e50da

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

## Phase 79: Telegram Webhook Migration (2cc7e89)
**Date:** 2026-04-08
**Goal:** Replace Telegram long-polling with webhook delivery. Merge two separate processes (bot polling + API webhook server) into one FastAPI process. Reduces RAM, eliminates provider duplication, simplifies deployment.
### Created Files
| File | Purpose |
|------|---------|
| `libs/api/routes/telegram.py` | `POST /webhook/telegram` endpoint — validates `X-Telegram-Bot-Api-Secret-Token` via `hmac.compare_digest` (timing-safe), returns 503 before Dispatcher initialized, parses Update via `model_validate`, feeds to `dp.feed_webhook_update()`. Narrow except: `(ValueError, UnicodeDecodeError)` for JSON, `ValidationError` for Update parse, broad `Exception` only for dispatch (HTTP boundary) |
| `tests/libs/api/test_telegram_webhook.py` | 10 tests: secret validation (missing/wrong/correct), dispatch flow, malformed JSON, empty update, 503 during startup (both partial: dp-only, bot-only, neither) |
| `.claude/rules/dev-setup.md` | How to run locally with ngrok: prerequisites, uvicorn command, env vars, webhook endpoints |
| `docs/plans/2026-04-08-phase79-webhook-plan.md` | Implementation plan (8 tasks with TDD steps) |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | **Complete rewrite.** Old: `async def main()` with `dp.start_polling(bot)` + `uvloop.run(main())`. New: `create_app()` FastAPI factory + `lifespan()` context manager. Lifespan: migrations → error handler → bot info → create_dp → Dishka wiring → dev hooks (redis_hooks, seed, ngrok via `asyncio.to_thread`) → `bot.set_webhook()` with `asyncio.timeout(30)` → `dp.emit_startup()`. Shutdown: 5 steps each in own try/except (emit_shutdown, delete_webhook with timeout(10), bot.session.close, stop_tunnel, container.close). `create_app()`: 4 routers (health, telegram, unitalk, webapp) + static files + `RequestValidationError` handler scoped to `/webhook/` paths only (non-webhook gets standard 422). Full Dishka container: libs + call_bot + visa_bot + FastapiProvider. `eager_task_factory` set in lifespan |
| `libs/config.py` | Added `domain: str = ""` and `telegram_webhook_secret: str = ""` to Settings. Added both to `_check_prod_required` validator (enforced when `debug=False`) |
| `libs/providers/infra.py` | Added `max_connections=20` to `Redis.from_url()` — explicit connection budget for single-process architecture |
| `call_bot/providers/storage.py` | Added `"max_connections": 20` to `connection_kwargs` in RedisStorage — matching infra.py |
| `deployment/call-bot/Dockerfile` | Removed `STOPSIGNAL SIGINT` + `CMD ["python", "main.py"]`. New: `CMD ["uvicorn", "main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--loop", "uvloop", "--timeout-graceful-shutdown", "25"]` |
| `deployment/call-bot/compose.yaml` | Removed entire `bot` service (48 lines). `api` service: removed `command:` override (uses Dockerfile CMD), removed `stop_signal: SIGTERM`, added Google Sheets volume mounts (moved from bot), healthcheck timeout 10s→5s. Watchdog: `WATCH_CONTAINERS` removed `bot`. 5 services remain: postgres, redis, api, caddy, watchdog |
| `.github/workflows/deploy.yml` | Added `TELEGRAM_WEBHOOK_SECRET=${{ secrets.TELEGRAM_WEBHOOK_SECRET }}` + `CALL__WEBAPP_URL` to .env heredoc. Changed `docker compose pull bot api` → `pull api`. Changed `docker compose up -d` → `up -d --remove-orphans` (removes orphaned bot container) |
| `tests/libs/test_config.py` | Added 6 new tests: domain default/from_env, telegram_webhook_secret default/from_env, prod_rejects_empty_domain, prod_rejects_empty_telegram_webhook_secret. Updated 5 existing prod validation tests to supply new required fields |
| `.env.example` | Updated Caddy section comment to "Caddy reverse proxy + Telegram webhook URL", added `TELEGRAM_WEBHOOK_SECRET` |
| `.env.test` | Added `TELEGRAM_WEBHOOK_SECRET=test-secret` and `DOMAIN=localhost` |
| `.claude/rules/main.md` | Complete rewrite: webhook mode, lifespan boot/shutdown order, single process/worker, webhook flow, route inventory |
| `.claude/rules/project-structure.md` | `main.py` comment updated, `api_main.py` removed, `telegram.py` added |
| `.claude/rules/database.md` | Advisory lock note updated for single-process reality |
| `docs/call/system/error-reporting.md` | Updated from two-process to single-process description |
### Deleted Files
| File | Reason |
|------|--------|
| `api_main.py` | Merged into `main.py`. All routes, lifespan, Dishka setup consolidated into single process |
### How It Works
1. **uvicorn** starts `main:create_app --factory` — creates FastAPI app with all routes + Dishka container
2. **Lifespan startup** — runs migrations, sets up error handler, bot info, creates Dispatcher with all middleware/routers, wires Dishka, sets Telegram webhook URL
3. **Telegram sends update** → HTTPS → Caddy reverse proxy → `POST /webhook/telegram` → secret validation (hmac.compare_digest) → `dp.feed_webhook_update(bot, update)` → aiogram handles via middleware chain
4. **Dev mode** — ngrok tunnel started via `asyncio.to_thread`, webhook URL uses ngrok domain instead of prod domain
5. **Shutdown** — delete webhook, close bot session, stop ngrok, close Dishka container. Each step isolated with try/except
### Bugs Found and Fixed
- **RequestValidationError handler too broad** (pre-existing from `api_main.py`) — returned 200 for ALL endpoints including webapp form. Fixed: scoped to `/webhook/` paths only, non-webhook gets standard 422
- **Silent 503 responses** — webhook returning 503 before Dispatcher ready had no logging. Fixed: added `logger.warning("telegram_webhook_not_ready")`
- **Broad except on JSON parse** — `except Exception` hid `MemoryError`, `ClientDisconnect`. Fixed: narrowed to `(ValueError, UnicodeDecodeError)`
- **Broad except on Update parse** — `except Exception` hid wiring bugs. Fixed: narrowed to `pydantic.ValidationError`
- **Startup cleanup could mask error** — `container.close()` failure in except block would replace original exception. Fixed: wrapped in own try/except
### Key Decisions
- No polling fallback — dev uses ngrok for webhook delivery (same as Unitalk webhooks already)
- `drop_pending_updates=True` for initial switch from polling — prevents replaying old updates. Remove after first successful deploy
- Single uvicorn worker — Dispatcher holds in-memory state (ThrottleMiddleware cache, router tree). Multiple workers = separate state
- `--timeout-graceful-shutdown 25` < `stop_grace_period: 30s` — gives uvicorn 25s to drain before Docker SIGKILL at 30s
- `--remove-orphans` in deploy.yml — critical to remove old bot container after compose.yaml change
### Test Results
- 1361 tests pass, 0 failures
- 10 new webhook tests + 6 new config tests + 5 updated config tests
- Multi-agent review: code-reviewer, silent-failure-hunter, test-analyzer — 3 HIGH issues found and fixed
- Ruff clean, mypy clean (only pre-existing redis-py stub issues)
- Plan: `docs/plans/2026-04-08-phase79-webhook-plan.md`
- Design: `docs/plans/2026-04-08-phase79-webhook-design.md`
- Commit: 2cc7e89

## Phase 80: Google Sheets — Service Account Migration (834244e..05f6fc4)
**Date:** 2026-04-08
**Goal:** Replace OAuth2 authentication (`gspread.oauth()`) with service account (`gspread.service_account()`) to eliminate 7-day token expiry. OAuth2 refresh token expired every 7 days (app in Google Testing mode), causing `RefreshError` and silent Sheets write failures.
### Changed Files
| File | What changed |
|------|-------------|
| `libs/google_sheets/client.py` | Constructor: `__init__(self, credentials_path, authorized_user_path)` → `__init__(self, service_account_path: str)`. Auth call: `gspread.oauth(credentials_filename=..., authorized_user_filename=...)` → `gspread.service_account(filename=...)`. Added `google.auth.exceptions.RefreshError` to `_RETRY_ON` tuple — with service accounts, RefreshError is transient (JWT grant failure) unlike OAuth2 where it was permanent |
| `libs/config.py` | Removed `google_oauth_credentials_path: str` and `google_authorized_user_path: str`. Added `google_service_account_path: str`. Added `google_service_account_path` to `_check_prod_required()` validator — ensures clear error at startup if path is missing |
| `libs/providers/google_sheets.py` | `GoogleSheetsClient(settings.google_oauth_credentials_path, settings.google_authorized_user_path)` → `GoogleSheetsClient(settings.google_service_account_path)` |
| `deployment/call-bot/compose.yaml` | API volumes: replaced `./oauth_credentials.json:/app/oauth_credentials.json:ro` + `./authorized_user.json:/app/authorized_user.json:ro` with single `./service_account.json:/app/service_account.json:ro` |
| `.github/workflows/deploy.yml` | Replaced `GOOGLE_OAUTH_CREDENTIALS_JSON` + `GOOGLE_AUTHORIZED_USER_JSON` secrets with `GOOGLE_SERVICE_ACCOUNT_JSON`. Replaced two `cat >` heredoc blocks with one. Added `rm -f oauth_credentials.json authorized_user.json` cleanup. Updated `.env` generation: `GOOGLE_SERVICE_ACCOUNT_PATH=/app/service_account.json` |
| `.env.example` | Updated Google Sheets section: `GOOGLE_SERVICE_ACCOUNT_PATH` instead of two OAuth paths |
| `.dockerignore` | Added `**/service_account.json`, `**/oauth_credentials.json`, `**/authorized_user.json`, `**/gen-lang-client*.json` — defense-in-depth against credential leaks into Docker build context |
| `.gitignore` | Added `**/gen-lang-client*.json` — covers original GCP key filename pattern |
| `tests/libs/google_sheets/test_client.py` | Fixture: `mock_gspread.oauth` → `mock_gspread.service_account`, 2 args → 1. Added `test_constructor_calls_service_account` — asserts `gspread.service_account(filename=...)` called with correct kwarg |
| `tests/libs/test_config.py` | Added `GOOGLE_SERVICE_ACCOUNT_PATH` to 2 existing prod validation tests. Added `test_prod_rejects_empty_google_service_account_path` — validates the new required field |
| `.claude/rules/project-structure.md` | Updated `client.py` description: "gspread service_account" |
| `.claude/rules/development-plan.md` | Phase 80 marked ✅, detailed steps replaced with plan link |
| `docs/call/trainee/sheets-sync.md` | `GOOGLE_OAUTH_CREDENTIALS_PATH` → `GOOGLE_SERVICE_ACCOUNT_PATH` in settings section |
### How It Works
1. **Startup** — Dishka creates `GoogleSheetsClient` at APP scope, calling `gspread.service_account(filename=path)` which reads JSON key file and creates `ServiceAccountCredentials`
2. **API calls** — Same as before: all gspread ops wrapped in `asyncio.to_thread()` with `@stamina.retry(on=_RETRY_ON)`. Service account tokens auto-refresh via JWT grant (no browser needed)
3. **Token lifecycle** — Service account signs JWT locally, exchanges for access token with Google. Token refreshes automatically — no 7-day expiry, no `RefreshError` under normal conditions. If Google's token endpoint has a transient failure, `RefreshError` is now retried by stamina (added to `_RETRY_ON`)
### Bugs Found and Fixed
- **`RefreshError` not retried** — With OAuth2, `RefreshError` meant "token expired, needs browser re-auth" (permanent). With service accounts, it means "JWT grant to Google token endpoint failed" (transient). Added `google.auth.exceptions.RefreshError` to `_RETRY_ON` tuple so stamina retries these transient failures instead of silently losing Sheets rows
### Key Decisions
- `str = ""` for `google_service_account_path` (not `Path | None`) — consistent with all 10+ existing Settings fields that use `str = ""`
- Added to `_check_prod_required` validator — catches empty path at startup with clear error instead of cryptic `FileNotFoundError` from gspread
- `rm -f` cleanup in deploy.yml — one-time removal of old OAuth credential files from server
- Share Drive folder + spreadsheets BEFORE merge to main — documented in plan's pre-deploy checklist
### Test Results
- 1363 tests pass, 0 failures
- 1 new constructor wiring test + 1 new prod validator rejection test + 2 updated config tests
- Multi-agent review: code-reviewer + silent-failure-hunter — 1 HIGH issue found and fixed (RefreshError retry)
- Ruff clean, mypy clean
- Plan: `docs/plans/2026-04-08-phase80-service-account.md`
- Commits: 834244e, daf5cd6, 05c9d76, b81ec5a, 05f6fc4
