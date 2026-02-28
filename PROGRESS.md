# Progress
*(Phases 1–8 archived — see git history for details)*

## Phase 9: Contact Rework (`has_cesarean` → `cesarean_count`)
**Date:** 2026-02-27
**Goal:** Replace `has_cesarean (bool)` with `cesarean_count (str)` across the entire codebase — DB migration, model, services, templates, tests. Values: `"0"`, `"1"`, `"2"`, `"больше"`, `NULL`.
### Created Files

| File | Purpose |
|------|---------|
| `db/migrations/004_cesarean_count.sql` | Adds `cesarean_count text` column, migrates data (`true→'1'`, `false→'0'`, `NULL→NULL`), drops `has_cesarean` column. Wrapped in `BEGIN/COMMIT` |
| `docs/plans/2026-02-27-phase9-contact-rework.md` | 8-task implementation plan with TDD steps for each file |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/models/contact.py:25` | `has_cesarean: bool \| None = None` → `cesarean_count: str \| None = None` |
| `call_bot/templates/messages.py:30,47-49` | Parameter `has_cesarean: bool \| None` → `cesarean_count: str \| None`. Display logic simplified: removed `"Да"/"Нет"` ternary, now shows raw value (`"0"`, `"1"`, `"2"`, `"больше"`) |
| `call_bot/features/manager_dialog/windows/contact_card.py:28` | `has_cesarean=contact.has_cesarean` → `cesarean_count=contact.cesarean_count` |
| `call_bot/services/import_service.py:26,143-144` | `_VALID_COLUMNS`: `"has_cesarean"` → `"cesarean_count"`. Removed `elif col == "has_cesarean":` boolean parsing branch — `cesarean_count` is text, falls through to `else: result[col] = value` |
| `tests/strategies.py` | Removed `booleans_or_none` strategy. Added `cesarean_counts = st.sampled_from(["0", "1", "2", "больше"]) \| st.none()` |
| `tests/models/test_contact.py` | All `has_cesarean` refs → `cesarean_count` in `_make_contact`, `test_all_fields`, `test_optional_fields_default_none` |
| `tests/models/test_contact_hypothesis.py` | `has_cesarean=st_mod.booleans_or_none` → `cesarean_count=st_mod.cesarean_counts`, type annotation `bool \| None` → `str \| None` |
| `tests/templates/test_messages.py` | All `has_cesarean=` kwargs → `cesarean_count=` |
| `tests/templates/test_messages_hypothesis.py` | Replaced `booleans_or_none` import with `cesarean_counts`, all `has_cesarean` refs → `cesarean_count` |
| `tests/features/test_contact_card.py` | `_make_contact` defaults and minimal test: `has_cesarean` → `cesarean_count` |
| `tests/services/test_import_service.py` | `test_boolean_field_parsed` → `test_cesarean_count_field_parsed`: CSV column `has_cesarean` → `cesarean_count`, asserts text value `"2"` instead of boolean `True` |
| `tests/conftest.py:93,114-115` | `create_test_contact`: param `has_cesarean: bool \| None = False` → `cesarean_count: str \| None = "0"`, data key updated |
### How It Works
1. Migration `004_cesarean_count.sql`: adds new text column, converts existing boolean data, drops old column — atomic transaction
2. `Contact` model field is now `str | None` — accepts any text value from DB
3. `ManagerTemplates.contact_card()` displays raw value (no bool→text conversion needed)
4. `ImportService._parse_row()` treats `cesarean_count` as plain text — no special parsing, falls through to default `else` branch
5. Hypothesis `cesarean_counts` strategy generates `"0"`, `"1"`, `"2"`, `"больше"`, or `None` — covers all valid domain values
### Test Results
- **338 tests pass** (non-DB), 9 DB tests pending migration
- Audit: complexity A (2.9 avg), all functions A/B rank. 0 dead code, 0 security, 0 type issues
- Hypothesis: 25 property tests pass (including updated `cesarean_counts` strategy)

## Phase 10: Config + Cleanup Old Code
**Date:** 2026-02-27
**Goal:** Remove hardcoded `admin_ids`/`manager_ids` from Settings, replace `AdminFilter` with DB-driven `OwnerFilter(ManagerReader)`, add `owner_group_id`/`owner_thread_id`/`bot_lang` to config. Delete `AdminSG` — FSM state is now local to feature.
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/config.py` | Removed `admin_ids: list[int]` and `manager_ids: list[int]` fields. Added `owner_group_id: int`, `owner_thread_id: int`, `bot_lang: str = "ru"` |
| `call_bot/filters/roles.py` | Full rewrite. `OwnerFilter` — plain class with `__slots__`, takes `ManagerReader`, `__call__(telegram_id: int) -> bool` queries DB via `get_by_telegram_id()`, returns `True` only if `role == OWNER and is_active` |
| `call_bot/features/admin_upload/__init__.py` | Local `_AdminUploadSG(StatesGroup)` with `waiting_csv` state. New `_OwnerOnlyFilter(BaseFilter)` resolves `ManagerReader` from Dishka container via `**data` kwargs |
### How It Works
1. `_OwnerOnlyFilter(BaseFilter)` applied at router level
2. Filter gets Dishka container from `data[CONTAINER_NAME]`, resolves `ManagerReader`
3. `OwnerFilter` queries DB — returns `True` only if `role == OWNER and is_active`
### Test Results
- **347 tests pass**
- Audit: complexity A (1.8 avg), all functions A-rank. 0 dead code, 0 security

## Phase 11: Import Service Rework
**Date:** 2026-02-27
**Goal:** Rewrite `ImportService` with phonenumbers validation, 21 fail-fast checks, enum-based validation, csv.Sniffer delimiter detection, encoding fallback (UTF-8-sig → Windows-1251), batch dedup via `get_existing_phones()`.
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/services/import_service.py` | Complete rewrite. 4 pure functions: `_sanitize`, `_decode`, `_parse_csv`, `_validate_rows` + async `_dedup_and_insert`. 21 fail-fast checks |
| `call_bot/services/protocols.py` | Added `get_existing_phones(phones: list[str]) -> set[str]` to `ContactReader` |
| `call_bot/repositories/contact_repo.py` | Added `get_existing_phones()` — batch phone lookup |
### How It Works
1. `_decode(content)` → UTF-8-sig then Windows-1251 fallback
2. `_parse_csv(text)` → csv.Sniffer delimiter detection
3. `_validate_rows(headers, rows)` → 21 fail-fast checks (phone, int ranges, enums, lengths)
4. `_dedup_and_insert(parsed)` → batch dedup via `get_existing_phones()`
### Test Results
- **354 tests pass** — 50 import service tests + 9 hypothesis properties
- Audit: complexity A (2.2 avg). 0 dead code, 0 security

## Phase 12: i18n + Templates
**Date:** 2026-02-28
**Goal:** Add bilingual (ru/uz) support via `i18n.py`, split monolithic `templates/messages.py` into per-feature template modules, create lifecycle texts module.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/i18n.py` | `_t(ru, uz)`, `_plural_ru(n, one, few, many)`, `_plural_uz(n, one, other)` |
| `call_bot/features/manager_dialog/templates.py` | `ManagerDialogTemplates` — 11 bilingual static methods via `_t()` |
| `call_bot/features/admin_upload/templates.py` | `AdminUploadTemplates` — 4 Russian-only static methods |
| `call_bot/features/manager_start/templates.py` | `ManagerStartTemplates` — bilingual `instruction()` |
| `call_bot/templates/bot_description.py` | `BotDescriptionTemplates` — bilingual lifecycle texts |
### How It Works
1. `_t(ru, uz)` picks language by `get_settings().bot_lang`
2. Each feature has its own `templates.py` with frozen dataclass `@staticmethod` methods
3. Dialog windows use `Const()` for buttons, `Format()` for dynamic text
### Test Results
- **419 tests pass** (49 new template/i18n tests, minus 9 deleted old template tests)
- Audit: complexity A (1.76 avg). 0 dead code, 0 security
- Hypothesis: 22 property tests pass

## Phase 13: Topic Module
**Date:** 2026-02-28
**Goal:** Add `features/topic/` — owner forum topic menu with CSV upload, clear contacts, add manager. Includes TopicAccessMiddleware (owner-only access), MessageTracker (FSM-based message tracking for batch deletion), inline menu with callbacks, FSM handlers, and `provide_menu` startup hook.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/features/topic/__init__.py` | `setup() -> Router` — creates router with `TopicAccessMiddleware` on message + callback_query outer middleware, registers handlers |
| `call_bot/features/topic/templates.py` | `TopicTemplates(frozen dataclass)` — 16 Russian-only `@staticmethod` methods: menu_header, request_csv_file, import_result, import_error, invalid_file, processing, cleared, no_access, enter_manager_id, manager_not_found, manager_link, invalid_manager_id, btn_upload, btn_clear, btn_add_manager |
| `call_bot/features/topic/callbacks.py` | `TopicMenuCallback(CallbackData, prefix="topic_menu")` with `action: str` field |
| `call_bot/features/topic/menu.py` | `MenuItem(frozen dataclass)`, `MENU_ITEMS` list (upload, add_manager, clear), `build_menu_keyboard() -> InlineKeyboardMarkup` |
| `call_bot/features/topic/services/message_tracker.py` | `MessageTracker` — FSM-based message ID tracking. `track(message_id)` adds to FSM data, `send_and_track(bot, chat_id, text)` sends + tracks, `clear_all(bot, chat_id)` bulk deletes tracked messages |
| `call_bot/features/topic/middleware/topic_access.py` | `TopicAccessMiddleware(BaseMiddleware)` — restricts to owner in configured topic. `schedule_delete()` for fire-and-forget message cleanup with `_pending` task set |
| `call_bot/features/topic/handlers.py` | `register_handlers(router)` — local `_TopicSG` (waiting_csv, waiting_manager_id). Handlers: on_upload (ask CSV), on_csv_received (download + import), on_non_csv_in_upload (remind), on_clear (batch delete), on_add_manager (ask ID), on_manager_id_entered (validate + DB lookup). Error handler catches `ImportValidationError` |
| `call_bot/features/topic/provide_menu.py` | `provide_menu(bot)` — sends inline menu to owner topic at startup |
| `tests/features/topic/test_templates.py` | 16 tests for all TopicTemplates methods |
| `tests/features/topic/test_menu.py` | 6 tests: callback roundtrip, keyboard builder, button labels |
| `tests/features/topic/test_message_tracker.py` | 7 tests: track, send_and_track, clear_all (success, empty, error) |
| `tests/features/topic/test_topic_access.py` | 5 tests: wrong chat/thread skip, owner allowed, non-owner message/callback blocked |
| `tests/features/topic/test_provide_menu.py` | 2 tests: sends message, has inline keyboard |
| `tests/features/topic/test_handlers.py` | 8 integration tests via MockTelegramBot + Dishka DI: upload flow (ask CSV, success, validation error), clear flow, add manager flow (ask ID, not found, invalid format, found) |
| `tests/features/topic/test_templates_hypothesis.py` | 3 property-based tests: import_result never crashes, import_error contains text, manager_link contains username |
### Changed Files

| File | What changed |
|------|-------------|
| `main.py` | Added `FSMStrategy.USER_IN_TOPIC` to Dispatcher (FSM key = chat_id + user_id + thread_id). Added `_on_startup()` hook calling `provide_menu(bot)` |
| `tests/features/test_discovery.py` | Updated: 3→4 routers, added `"topic"` assertion |
| `tests/strategies.py` | Added topic strategies: `import_totals`, `import_imported`, `import_skipped`, `bot_usernames` |
| `tests/test_main.py` | Added `mock_dp.startup` mock for provide_menu startup hook |
### How It Works
1. `setup()` creates Router with `TopicAccessMiddleware` on outer middleware — intercepts all messages/callbacks in the topic
2. Middleware checks: correct chat_id + thread_id from settings → resolves `ManagerReader` from Dishka → checks `role == OWNER and is_active`
3. Non-owners: CallbackQuery gets popup alert, Message gets reply + auto-delete via `schedule_delete()`
4. Owner clicks menu button → `TopicMenuCallback` dispatches to handler → FSM state set → owner sends data → handler processes
5. `MessageTracker` stores message IDs in FSM data for batch deletion via "Clear" button
6. `provide_menu(bot)` sends inline keyboard at startup via `dp.startup.register()`
7. `FSMStrategy.USER_IN_TOPIC` isolates FSM state per (chat_id, user_id, thread_id) — prevents cross-topic interference
### Key Design Decisions
- **Middleware on router, not global** — `TopicAccessMiddleware` only applies to topic feature router, not all updates
- **`schedule_delete` with `_pending` set** — fire-and-forget safe: tasks held in module-level set via `add_done_callback(discard)`, prevents GC of running tasks
- **`isinstance(msg, Message)` guard** — CallbackQuery.message can be `InaccessibleMessage` which lacks `chat`/`message_thread_id`. Guard returns None early
- **`CONTAINER_NAME` from dishka** — uses `dishka.integrations.aiogram.CONTAINER_NAME` constant, not hardcoded string
- **Russian-only templates** — topic is owner-only feature, no `_t()` needed
### Test Results
- **466 tests pass** (47 new topic tests)
- Audit: complexity A (2.09 avg), `TopicAccessMiddleware.__call__` C(15) acceptable for middleware. 0 dead code, 0 security
- Hypothesis: 3 property tests (import_result, import_error, manager_link)
- Mutmut: blocked by environment issue (flatpak symlink)

## Phase 13.5: Topic Refactoring — Sub-Routers per Flow
**Date:** 2026-02-28
**Goal:** Split monolith `handlers.py` into `handlers/` package with separate Router per flow. Each flow creates a fresh router via factory function to avoid aiogram's singleton re-attach issue.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/features/topic/handlers/__init__.py` | `register_all(router)` — includes all sub-routers via `create_*_router()` factories, registers error handler on parent |
| `call_bot/features/topic/handlers/upload.py` | `create_router() -> Router("topic_upload")` — on_upload, on_csv_received, on_non_csv_in_upload |
| `call_bot/features/topic/handlers/clear.py` | `create_router() -> Router("topic_clear")` — on_clear |
| `call_bot/features/topic/handlers/add_manager.py` | `create_router() -> Router("topic_add_manager")` — on_add_manager, on_manager_id_entered |
| `call_bot/features/topic/errors.py` | `topic_error_handler` — catches `ImportValidationError`, registered on parent router |
| `call_bot/features/topic/states.py` | `TopicSG(StatesGroup)` — `waiting_csv`, `waiting_manager_id` (extracted from old `_TopicSG`) |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/topic/handlers.py` | Monolith replaced by `handlers/` package |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/topic/__init__.py` | `register_handlers(router)` → `register_all(router)` import |
### How It Works
1. `setup()` creates parent Router with `TopicAccessMiddleware`
2. `register_all(router)` calls `create_upload_router()`, `create_clear_router()`, `create_add_manager_router()` — each returns fresh Router instance
3. Sub-routers included into parent via `router.include_router()` — inherit parent's middleware
4. Error handler registered on parent router — catches errors from all sub-routers
5. Factory pattern (`create_router()`) instead of module-level singletons — allows multiple `setup()` calls in tests without "Router is already attached" error
### Key Design Decision
- **Factory functions, not module-level routers** — aiogram Router can only be attached to one parent. Module-level `upload_router = Router()` breaks when `setup()` called multiple times (e.g. in test fixtures). `create_router()` returns fresh instance each time
### Test Results
- **466 tests pass** (no changes to tests — imports via `setup_topic` unchanged)
- Audit: complexity A (1.4 avg). 0 dead code, 0 security

## Phase 14: Manager Feature — Unified Module
**Date:** 2026-02-28
**Goal:** Merge `features/manager_start/` and `features/manager_dialog/` into unified `features/manager/` module. Add ManagerAccessMiddleware (DB-driven access control with TTLCache) on parent router, ContentFilterMiddleware (blocks junk messages) on dialog sub-router. Extract `schedule_delete()` to `common/` for reuse.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/common/schedule_delete.py` | Shared `schedule_delete(bot, chat_id, message_ids, delay)` + `_delete_after()` — fire-and-forget safe with `_pending` task set. Used by TopicAccessMiddleware and ContentFilterMiddleware |
| `call_bot/features/manager/__init__.py` | `setup() -> Router` — wires ManagerAccessMiddleware (message + callback_query), registers start_router BEFORE dialog, attaches ContentFilterMiddleware to dialog sub-router |
| `call_bot/features/manager/states.py` | `ManagerSG(StatesGroup)` — batch_list, contact_card, call_result states (moved from `states/manager.py`) |
| `call_bot/features/manager/templates.py` | `ManagerTemplates(frozen dataclass)` — 15 `@staticmethod` methods: access (`no_access`, `deactivated`), filter (`text_only`), start (`instruction`), dialog (`batch_header`, `batch_empty`, `contact_card`, `call_result_saved`, `result_header`), buttons (`btn_call`, `btn_result`, `btn_back`, `btn_reached`, `btn_not_reached`). Bilingual via `_t()` |
| `call_bot/features/manager/middleware/access.py` | `ManagerAccessMiddleware(BaseMiddleware)` — resolves `ManagerReader` from Dishka, checks DB. Unknown/deactivated user → reply once (TTLCache 24h, maxsize=10_000), then silent. Active → `data["manager"] = manager` |
| `call_bot/features/manager/middleware/content_filter.py` | `ContentFilterMiddleware(BaseMiddleware)` — blocks ALL messages reaching dialog sub-router. Reply + `schedule_delete()` both messages after 3s |
| `call_bot/features/manager/handlers/__init__.py` | `register_all(router)` — includes `create_start_router()` into parent |
| `call_bot/features/manager/handlers/start.py` | `create_start_router() -> Router("manager_start_handler")` — `/start` launches `dialog_manager.start(ManagerSG.batch_list, mode=RESET_STACK)`. Factory pattern for re-entrant `setup()` |
| `call_bot/features/manager/dialog/__init__.py` | `create_dialog() -> Dialog("manager_dialog")` — 3 Windows: batch_list, contact_card, call_result |
| `tests/common/test_schedule_delete.py` | 3 tests: happy path, empty list no-op, delete failure logged |
| `tests/features/manager/test_templates.py` | 20 tests: all 15 template methods + contact_card variations |
| `tests/features/manager/test_access_middleware.py` | 5 tests: active manager passes, unknown blocked, deactivated blocked, TTLCache one-reply, non-message pass-through |
| `tests/features/manager/test_content_filter.py` | 8 tests: message blocked + schedule_delete called, callback passes, bot/message_id/chat_id correctness, reply text |
| `tests/features/manager/test_templates_hypothesis.py` | 2 property tests: contact_card never crashes with random inputs, instruction returns non-empty |
### Moved Files

| File | From → To |
|------|-----------|
| `call_bot/features/manager/dialog/windows/batch_list.py` | `features/manager_dialog/windows/batch_list.py` → updated imports |
| `call_bot/features/manager/dialog/windows/contact_card.py` | `features/manager_dialog/windows/contact_card.py` → updated imports |
| `call_bot/features/manager/dialog/windows/call_result.py` | `features/manager_dialog/windows/call_result.py` → updated imports |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/manager_start/` | Merged into `features/manager/handlers/start.py` |
| `call_bot/features/manager_dialog/` | Merged into `features/manager/dialog/` |
| `call_bot/states/manager.py` | Moved to `features/manager/states.py` |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/topic/middleware/topic_access.py` | Removed local `_pending`, `_delete_after`, `schedule_delete` — now imports from `common.schedule_delete` |
| `call_bot/features/__init__.py` | `PRIORITY` dict changed from `{"cleanup": 999}` to `{}` |
| `tests/features/test_discovery.py` | Updated: 4→3 routers (manager_start + manager_dialog merged into manager). Added `TestManagerSetup` class |
| `tests/test_main.py` | Updated router name assertions: `"manager_dialog"/"manager_start"` → `"manager"/"topic"` |
| `tests/features/manager/test_start.py` | Added `ManagerReader` to DI mocks — ManagerAccessMiddleware needs it |
| `tests/features/manager/test_manager_flow.py` | Added `_make_test_manager()` factory, ManagerReader mock returning valid manager for test user |
| `tests/features/manager/test_integration_smoke.py` | `OWNER_ID = DEFAULT_USER_ID` — ensures test user passes ManagerAccessMiddleware |
| `tests/features/manager/test_batch_list.py` | Import path updates: `manager_dialog` → `manager` |
| `tests/features/manager/test_call_result.py` | Import path updates: `manager_dialog` → `manager` |
| `tests/features/manager/test_contact_card.py` | Import path updates: `manager_dialog` → `manager` |
| `tests/features/manager/test_manager_dialog.py` | `setup()` → `create_dialog()` for dialog-only tests |
### How It Works
1. `auto_discover()` finds `features/manager/` with `setup()` → includes into Dispatcher
2. `setup()` creates Router "manager", attaches `ManagerAccessMiddleware` on message + callback_query outer middleware
3. `register_all(router)` includes `create_start_router()` — catches `/start` first
4. `create_dialog()` returns Dialog with 3 windows. `ContentFilterMiddleware` attached to dialog's message middleware
5. Flow: User sends message → ManagerAccessMiddleware checks DB → Active: `data["manager"]` set → `/start` → start_router catches → `dialog_manager.start()` → Dialog renders
6. Junk text → ManagerAccessMiddleware ✅ → start_router skips → dialog → ContentFilterMiddleware → reply + schedule_delete both after 3s
7. Button click → ManagerAccessMiddleware passes (not Message) → dialog handles callback_query (ContentFilterMiddleware not on callback_query)
### Key Design Decisions
- **Sub-router order is critical** — start_router MUST be included BEFORE dialog in `register_all()`. Otherwise `/start` reaches dialog → ContentFilterMiddleware blocks it as junk
- **Factory pattern for routers** — `create_start_router()` and `create_dialog()` return fresh instances. Module-level Router singletons cause "Router is already attached" on re-entrant `setup()` (e.g. multiple test fixtures)
- **Two ManagerAccessMiddleware instances** — one for message, one for callback_query. The callback_query instance passes through immediately (`not isinstance(event, Message)`). Its TTLCache is unused but pattern is required by aiogram's per-event-type middleware registration
- **`schedule_delete` in `common/`** — shared by TopicAccessMiddleware and ContentFilterMiddleware. Fire-and-forget safe via `_pending` set
### Bugs Found and Fixed
- **admin_upload accidentally deleted** — `rm -rf` on old dirs removed adjacent feature. Fixed with `git checkout HEAD -- call_bot/features/admin_upload/`
- **"Router is already attached"** — module-level `start_router = Router()` broke re-entrant `setup()`. Converted to factory function
- **ManagerAccessMiddleware blocks test users** — old tests didn't provide ManagerReader mock. Added mock returning valid Manager for default test user_id
### Test Results
- **478 tests pass** (38 new Phase 14 tests, 2 hypothesis property tests)
- Audit: complexity A (2.6 avg). `ManagerAccessMiddleware.__call__` B(7), `ManagerTemplates.contact_card` B(9) — acceptable. 0 dead code, 0 security, 0 type issues
- Hypothesis: 2 property tests (contact_card, instruction)
- Mutmut: blocked by pre-existing environment issue (flatpak symlink)
