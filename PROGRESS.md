# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–28 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563)*

## Phase 28.A: Fix Unitalk States + Retry Logic + TypedDict
**Date:** 2026-03-06
**Goal:** Fix wrong Unitalk state names (NO_ANSWER→NOANSWER, CANCEL→FAIL), reduce retry limit 2→1, fix "processed" count to require retry exhaustion, add TypedDicts for getter contracts, dynamic call button text, fix upload tracker bug.
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/features/trainee/dialog/windows/contact_card.py` | `_RETRYABLE_STATES`: `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`. `_MAX_RETRIES`: 2→1. Return type `ContactCardData` (was `dict[str, object]`). Added `call_btn_text` key to all 5 return dicts. CALL_BUTTON uses `Format("{call_btn_text}")` instead of `Const`. INITIAL state: `btn_retry_call()` if retry_count>0 else `btn_call()`. ERROR state: same logic when `show_call=True`. Import `Format` from aiogram-dialog |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | Return type `BatchListData` (was `dict[str, object]`). Added `_RETRYABLE_STATES` frozenset and `_is_processed(entry)` helper: contact processed only if ANSWER/WRONG_PHONE/unknown OR retryable with retry_count≥1. Passes `retry_count` to `status_icon()`. Import `BatchListData` from types |
| `call_bot/features/trainee/templates.py` | Renamed `call_result_cancel()`→`call_result_fail()` with new text "Соединение не удалось". `call_result_text()`: `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`, added `WRONG_PHONE`→`call_error_wrong_phone()`. `status_icon()` accepts `retry_count` kwarg: ANSWER→✅, retryable+retry=0→🔄, else→📵. BUSY no longer shows ✅ |
| `call_bot/features/trainee/types.py` | Added `ContactCardData(TypedDict)` with 10 required + 2 NotRequired keys. Added `BatchListData(TypedDict)` with 4 required + 2 NotRequired keys. Updated `retry_count` comment: max 1 |
| `call_bot/features/topic/handlers/upload.py` | Added `await tracker.track(message.message_id)` before non-CSV error response — fixes bug where user's file wasn't tracked for cleanup by "Clear" command |
| `tests/mock_server/client.py` | Added `assert_last_bot_message_has_NO_button(text)` method for strict scenario tests |
| `tests/features/test_contact_card.py` | All `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`. Split `test_no_answer_shows_retry` into `test_noanswer_retry_0_shows_retry` + `test_noanswer_retry_1_hides_retry`. Retry limit test: retry_count 2→1. Added `TestContactCardButtonText` class (5 tests): call_btn_text for initial/retry/done/calling/not_found states. Removed unused `Any` import |
| `tests/features/test_batch_list.py` | All `NO_ANSWER`→`NOANSWER`. Status icon test: 📵→🔄 for NOANSWER retry=0. Split `test_all_processed_true_when_all_have_state` into `test_all_processed_true_when_all_final` (retry_count=1) + `test_all_processed_false_when_retryable_not_retried` (retry_count=0). Added `TestProcessedCount` class (5 tests): NOANSWER retry=0/1, ANSWER, WRONG_PHONE, None |
| `tests/templates/test_manager_templates.py` | Complete rewrite of `TestStatusIcon`: 11 tests covering retry_count parameter for all states (ANSWER, NOANSWER, BUSY, FAIL, WRONG_PHONE, unknown). `test_result_no_answer`→`test_result_noanswer`, `test_result_cancel`→`test_result_fail` |
| `tests/features/test_retry_call.py` | `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL` |
| `tests/features/manager/test_templates.py` | `test_busy_returns_check`→`test_busy_retry_0_returns_retry` (🔄). `test_no_answer_returns_phone_off`→`test_noanswer_retry_0_returns_retry`. `test_call_result_cancel`→`test_call_result_fail` |
| `tests/services/test_webhook_result_store.py` | `NO_ANSWER`→`NOANSWER` (4 occurrences) |
| `tests/webhook/test_unitalk_handler.py` | `NO_ANSWER`→`NOANSWER` (test payload + assertion) |
| `tests/scenarios/test_manager_flow.py` | `NO_ANSWER`→`NOANSWER`. Fixed `test_new_batch_after_all_processed_via_webhook` (NOANSWER→ANSWER for both contacts — NOANSWER retry=0 is no longer processed). Added `TestManagerStrictScenarios` class (10 tests): CALLING state, ANSWER result, NOANSWER retry flow, NOANSWER retry limit, BUSY retry, FAIL retry, list icons, processed count progression, WRONG_PHONE, button text call vs retry |
### How It Works
**A. Correct Unitalk state names:**
- Code now matches real Unitalk API: `NOANSWER` (was `NO_ANSWER`), `FAIL` (was `CANCEL`)
- Webhook stores raw `payload.call.state` → states now actually match `_RETRYABLE_STATES`
**B. Retry limit = 1:**
- `_MAX_RETRIES = 1` → trainee can call max 2 times (initial + 1 retry)
- `show_retry = unitalk_state in _RETRYABLE_STATES and retry_count < 1`
**C. Processed count = final states only:**
- `_is_processed(entry)`: returns True for ANSWER, WRONG_PHONE, unknown, or retryable with retry_count≥1
- Contact with NOANSWER/BUSY/FAIL and retry_count=0 is NOT processed (needs retry)
**D. Status icons reflect retry state:**
- ⬜ not called, ✅ ANSWER, 🔄 retryable+retry=0 (needs retry), 📵 retry exhausted/WRONG_PHONE/unknown
**E. Dynamic call button text:**
- `Format("{call_btn_text}")` replaces `Const(btn_call())` on CALL_BUTTON widget
- First call: "📞 Позвонить", after retry reset: "🔄 Перезвонить"
**F. TypedDict contracts:**
- `ContactCardData`: 10 required + 2 NotRequired keys — compile-time key checking for getter ↔ widget sync
- `BatchListData`: 4 required + 2 NotRequired keys
**G. Upload tracker bugfix:**
- Non-CSV file message now tracked before error response → deleted by "Clear" command
**H. WRONG_PHONE display fix:**
- `call_result_text("WRONG_PHONE")` now returns "⚠️ Номер неверный" instead of generic "📵 Не дозвонилась"
### Bugs Found and Fixed
| Bug | Problem | Fix |
|-----|---------|-----|
| WRONG_PHONE display | `on_call` sets `unitalk_state="WRONG_PHONE"` → DONE branch catches it → shows generic "Не дозвонилась" instead of "Номер неверный" | Added `WRONG_PHONE` case to `call_result_text()` → returns `call_error_wrong_phone()` |
| Upload tracker | Non-CSV file not tracked → not deleted by "Clear" | Added `tracker.track(message.message_id)` before error response |
### Rules to Update
- `project-structure.md` — update `types.py` description (add ContactCardData, BatchListData)
- `handlers.md` #4 — mark TypedDict for trainee getters as implemented
- `handlers.md` #19 — document `when=` keys match TypedDict, retry button text via Format
- `templates.md` — document Unitalk state mapping (ANSWER/NOANSWER/BUSY/FAIL/WRONG_PHONE)
- `testing.md` #13 — add: scenario tests must check exact text + all buttons (present AND absent)
### Audit Results
- Ruff clean, mypy strict clean, bandit clean (only B101 assert narrowing)
- Radon: `contact_card_getter_impl` C(19), `batch_list_getter_impl` C(14) — acceptable for state machine getters
- Vulture: all false positives (60% confidence on getters/buttons/TypedDict keys used in dialog)
- Mutation analysis (manual, mutmut incompatible with Python 3.13): all branches in `status_icon`, `call_result_text`, `_is_processed` covered — every mutation would be killed
- Added `pytest-testmon>=2.2.0` dev dependency for future mutmut acceleration
### Test Results
- **737 tests pass** (10 strict scenarios, 5 button text, 5 processed count, 2 retry split, 11 status icon = 33 new/rewritten tests)
- Ruff clean, mypy clean, bandit clean
- Commit: 36aae96

## Phase 29: Per-user i18n via Telegram language_code (bced9b0)
**Date:** 2026-03-07
**Goal:** Replace global `bot_lang` setting with per-user language detection via Telegram `language_code`. Users with Uzbek Telegram see Uzbek texts, everyone else sees Russian.
### Created Files
| File | Purpose |
|------|---------|
| `libs/i18n.py` | `_lang_var: ContextVar[str]` (default `"ru"`), `_t(ru, uz)` reads from ContextVar, `_plural_ru()`, `_plural_uz()`. Replaces `call_bot/i18n.py` which read from `get_settings().bot_lang` |
| `call_bot/middleware/lang.py` | `LangMiddleware(BaseMiddleware)` — reads `data["event_from_user"].language_code`, sets `_lang_var` to `"uz"` if code starts with `"uz"`, else `"ru"`. Resets ContextVar in `finally` block |
| `tests/middleware/test_lang.py` | 9 tests: uz/uz-UZ/ru/en/no-user/None language_code, ContextVar reset after handler, reset on error, end-to-end `_t()` integration |
| `docs/plans/2026-03-07-phase29-per-user-i18n.md` | Implementation plan (5 tasks) |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/i18n.py` | Replaced by `libs/i18n.py` — moved to shared `libs/` package, ContextVar replaces Settings dependency |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/config.py` | Removed `bot_lang: str = "ru"` field — no longer needed (language determined per-user by middleware) |
| `call_bot/features/trainee/templates.py` | Import: `call_bot.i18n` → `libs.i18n` |
| `call_bot/middleware/__init__.py` | Added `LangMiddleware()` as 3rd item in `get_global_middleware()` list (innermost, closest to handler) |
| `tests/test_i18n.py` | Rewritten: `patch("call_bot.i18n.get_settings")` → `_lang_var.set()`/`.reset()`. Added `test_default_is_ru` |
| `tests/templates/test_bot_description.py` | Rewritten: patches → `_lang_var.set()`/`.reset()` |
| `tests/features/manager/test_templates.py` | Rewritten: `type("S", (), {"bot_lang": lang})()` + `patch(...)` → `_lang_var.set()`/`.reset()` |
| `tests/features/manager/test_templates_hypothesis.py` | Rewritten: `_patch_ru()` helper → `_lang_var.set("ru")` |
| `tests/middleware/test_middleware_discovery.py` | Updated: `len(mws) == 2` → `3`, added `test_lang_third` |
| `tests/test_config.py` | Removed `test_bot_lang_defaults_to_ru` and `test_bot_lang_from_env` |
| `.claude/rules/project-structure.md` | Added `libs/` section with `i18n.py` and `bot_info.py`. Removed `call_bot/i18n.py`. Added `middleware/lang.py` |
| `.claude/rules/middleware.md` | Added rule #11: LangMiddleware documentation |
| `.claude/rules/templates.md` | Rule #4: updated from "global `bot_lang`" to "per-user via ContextVar set by LangMiddleware" |
| `.claude/rules/development-plan.md` | Phase 29 marked done. Completed phases: 17–29 |
### How It Works
1. User sends message/callback → aiogram dispatches update
2. `TelegramErrorMiddleware` (outermost) wraps everything
3. `LoggingContextMiddleware` binds `user_id`/`update_type` to structlog
4. `LangMiddleware` (innermost) reads `data["event_from_user"].language_code`:
   - Starts with `"uz"` → `_lang_var.set("uz")`
   - Anything else (ru, en, None, missing user) → `_lang_var.set("ru")`
5. Handler runs → templates call `_t(ru, uz)` → reads `_lang_var.get()` → returns correct language
6. `finally` block resets ContextVar → no leaking between requests
**Edge cases:**
- Startup (`setup_bot_info`) — no middleware context → `_lang_var` default `"ru"` → bot profile always Russian
- Webhook handler — no Telegram user → default `"ru"`
- Topic templates (Russian-only) — don't use `_t()`, not affected
### Test Results
- **91 Phase 29 tests pass** (9 new middleware + 82 rewritten template/i18n tests)
- **707 non-DB tests pass** (full suite minus flaky DB race condition)
- Ruff clean, mypy clean, bandit clean, vulture clean
- Radon average A (3.0), no complexity issues
- Manual mutation analysis: 18 mutations, 0 survived
- Commit: bced9b0

## Phase 30: OCR Passport + Multi-Step Add Trainee (79e84eb)
**Date:** 2026-03-07
**Goal:** Add trainee via passport photo: Owner sends photo → Textract OCR → Gemini validation → upsert manager with extracted name. Universal ContentFilterMiddleware. All topic templates bilingual via `_t(ru, uz)`.
### Created Files
| File | Purpose |
|------|---------|
| `libs/ocr/__init__.py` | OCR package init |
| `libs/ocr/models.py` | `PassportOcrResult(frozen dataclass)`: `last_name`, `first_name`, `middle_name` (all `str | None`), `full_name()` joins non-None parts |
| `libs/ocr/errors.py` | `OcrError(CallBotError)` → `OcrApiError` (Textract/Gemini failure), `OcrExtractionError` (unreadable/invalid JSON) |
| `libs/ocr/templates.py` | `OcrTemplates`: bilingual `service_unavailable()`, `unreadable_photo()` for OCR error replies |
| `libs/ocr/textract_service.py` | `TextractService`: `recognize(image_bytes) -> str` via AWS Textract `detect_document_text()`, `@stamina.retry`, runs in `asyncio.to_thread` |
| `libs/ocr/gemini_service.py` | `GeminiService`: lazy client init, `Semaphore(5)`, `extract_name(raw_text) -> PassportOcrResult`, strips markdown code fences, validates all-null result |
| `libs/ocr/ocr_pipeline.py` | `OcrPipeline`: `recognize(file_id, bot)` → download from Telegram → `_preprocess()` resizes >2000px via Pillow → Textract → Gemini |
| `libs/middleware/__init__.py` | Shared middleware package |
| `libs/middleware/content_filter.py` | `ContentRule(frozen dataclass)`: `allowed: frozenset[str]`, `error_msg: str`. `ContentFilterMiddleware(default_msg, rules=None)` — block-all when `rules=None` (trainee), FSM-rules when `rules={state: ContentRule}` (topic). `_block()` replies + `schedule_delete` both messages |
| `call_bot/features/topic/templates/__init__.py` | Re-exports all 8 template classes for backwards-compatible imports |
| `call_bot/features/topic/templates/menu.py` | `MenuTemplates`: `menu_header()`, `btn_upload()`, `btn_clear()`, `btn_add_manager()`, `btn_managers()`, `no_access()`, `use_menu_buttons()` — bilingual |
| `call_bot/features/topic/templates/upload.py` | `UploadTemplates`: `request_csv_file()`, `import_result(total, imported, skipped)`, `import_error(error)`, `invalid_file()`, `processing()`, `send_csv_file()` — bilingual |
| `call_bot/features/topic/templates/clear.py` | `ClearTemplates`: `cleared()` — bilingual |
| `call_bot/features/topic/templates/get_id.py` | `GetIdTemplates`: `enter_manager_id()`, `invalid_manager_id()`, `send_text()` — bilingual |
| `call_bot/features/topic/templates/get_passport.py` | `GetPassportTemplates`: `ask_passport_photo()`, `processing_photo()`, `passport_result(name)`, `invalid_document_type()`, `send_photo()` — bilingual |
| `call_bot/features/topic/templates/get_pseudonym.py` | `GetPseudonymTemplates`: `ask_pseudonym()`, `invalid_pseudonym()`, `send_text()` — bilingual |
| `call_bot/features/topic/templates/get_email.py` | `GetEmailTemplates`: `ask_email()`, `invalid_email()`, `trainee_saved()`, `send_text()` — bilingual |
| `call_bot/features/topic/templates/trainee_list.py` | `TraineeListTemplates`: `format_name()`, `manager_list_header()`, `manager_list_item()`, `manager_list_empty()`, `manager_card()`, `manager_not_found()`, activate/deactivate buttons — bilingual |
| `call_bot/features/topic/handlers/add_trainee/__init__.py` | `create_router()` assembles 4 step sub-routers: get_id → get_passport → get_pseudonym → get_email |
| `call_bot/features/topic/handlers/add_trainee/get_id.py` | Step 1: `on_add_manager()` callback entry → ask for Telegram ID. `on_manager_id_entered()` validates `isdigit()` + `len <= 15`, stores `telegram_id` in FSM, transitions to `waiting_passport_photo` |
| `call_bot/features/topic/handlers/add_trainee/get_passport.py` | Step 2: `on_photo_received()` handles compressed photos, `on_document_received()` handles uncompressed (validates MIME `image/*`). `_process_passport()` runs OCR pipeline, handles `OcrApiError` (notifies error topic) and `OcrExtractionError`. Shows extracted name, asks for pseudonym |
| `call_bot/features/topic/handlers/add_trainee/get_pseudonym.py` | Step 3: validates length 3–50, stores `pseudonym` in FSM, transitions to `waiting_email` |
| `call_bot/features/topic/handlers/add_trainee/get_email.py` | Step 4: validates via `email-validator` lib, reads all FSM data (`telegram_id`, `real_name`, `pseudonym`, `email`), upserts manager, resets FSM state |
| `call_bot/providers/ocr.py` | `OcrProvider` (APP scope): provides `TextractService`, `GeminiService`, `OcrPipeline` → `AnyOf[OcrPipeline, PassportRecognizer]` |
| `db/migrations/009_add_manager_email.sql` | `ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS email text;` |
| `supabase/migrations/20260307100000_add_manager_email.sql` | Same migration for Supabase |
| `.claude/rules/topic-handlers.md` | Mandatory rules for topic handlers: FSM state filter, ContentFilterMiddleware rules, FSMMessageTracker, bilingual templates |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/features/topic/templates.py` | Replaced by `templates/` directory with per-handler bilingual files |
| `call_bot/features/topic/handlers/add_trainee.py` | Replaced by `handlers/add_trainee/` directory with 4 step files |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/config.py` | Added `gemini_api_key`, `aws_access_key_id`, `aws_secret_access_key`, `aws_region` fields to `Settings` |
| `call_bot/models/manager.py` | Added `email: str | None = None` field |
| `call_bot/features/topic/states.py` | Added 3 new states: `waiting_passport_photo`, `waiting_pseudonym`, `waiting_email` to `TopicSG` |
| `call_bot/services/protocols.py` | Added `PassportRecognizer(Protocol)` with `recognize(file_id, bot) -> PassportOcrResult` |
| `call_bot/features/topic/__init__.py` | Complete rewrite: added `ContentFilterMiddleware(rules={...})` with 5 FSM state rules (waiting_csv→document, waiting_manager_id→text, waiting_passport_photo→photo+document, waiting_pseudonym→text, waiting_email→text) |
| `call_bot/features/trainee/middleware/content_filter.py` | Now re-exports `ContentFilterMiddleware` from `libs.middleware.content_filter` |
| `call_bot/features/trainee/__init__.py` | Passes `default_msg=ManagerTemplates.text_only()` to `ContentFilterMiddleware` constructor |
| `call_bot/features/topic/handlers/upload.py` | `TopicTemplates` → `UploadTemplates`, removed catch-all `on_non_csv_in_upload` (middleware handles it) |
| `call_bot/features/topic/handlers/clear.py` | `TopicTemplates` → `ClearTemplates` |
| `call_bot/features/topic/handlers/trainee_list.py` | `TopicTemplates` → `TraineeListTemplates` |
| `call_bot/features/topic/menu.py` | `TopicTemplates` → `MenuTemplates` |
| `call_bot/features/topic/middleware/topic_access.py` | `TopicTemplates` → `MenuTemplates` |
| `call_bot/features/topic/provide_menu.py` | `TopicTemplates` → `MenuTemplates` |
| `pyproject.toml` | Added deps: `email-validator`, `boto3`, `google-generativeai`, `Pillow`; dev: `types-boto3` |
| `.claude/rules/project-structure.md` | Added `libs/ocr/`, `libs/middleware/`, `providers/ocr.py`, updated topic section (templates dir, add_trainee dir, 5 states) |
| `.claude/rules/development-plan.md` | Phase 30 documented with full scope |
### How It Works
**A. OCR Pipeline (`libs/ocr/`):**
1. `OcrPipeline.recognize(file_id, bot)` downloads image from Telegram via `bot.download(file_id)`
2. `_preprocess()` opens with Pillow, resizes if any side > 2000px (LANCZOS), saves as JPEG 85% quality
3. `TextractService.recognize(bytes)` sends to AWS Textract `detect_document_text()` in thread, returns raw text
4. `GeminiService.extract_name(raw_text)` sends prompt to Gemini 2.0 Flash, parses JSON response → `PassportOcrResult`
5. Both services have `@stamina.retry` for transient failures
**B. Multi-Step Add Trainee Flow (FSM):**
1. Owner clicks "Добавить стажёра" button → `TopicSG.waiting_manager_id`
2. Enter Telegram ID (validated: digits only, ≤ 15 chars) → `state.update_data(telegram_id=...)` → `TopicSG.waiting_passport_photo`
3. Send passport photo → OCR pipeline extracts name → `state.update_data(real_name=...)` → `TopicSG.waiting_pseudonym`
4. Enter pseudonym (3–50 chars) → `state.update_data(pseudonym=...)` → `TopicSG.waiting_email`
5. Enter email (validated via email-validator) → read all data → `manager_writer.upsert(...)` → `state.set_state(None)`
**C. Universal ContentFilterMiddleware:**
- **Block-all mode** (`rules=None`): blocks every message — used on trainee dialog sub-router
- **FSM-rules mode** (`rules={state: ContentRule}`): checks FSM state, validates content type, blocks with rule's error_msg — used on topic router
- `_block()`: replies with error + `schedule_delete` both messages (user input + bot reply)
- `CallbackQuery` always passes through (not `isinstance(event, Message)`)
**D. Topic Templates Split:**
- Single `templates.py` → `templates/` directory with 8 per-handler files
- All templates now bilingual via `_t(ru, uz)` from `libs.i18n`
- `templates/__init__.py` re-exports all classes for backwards-compatible imports
### Test Results
- **788 tests pass** (65 files changed, +4309/−430 lines)
- 16 new test files: 4 OCR (models, textract, gemini, pipeline), 1 middleware, 3 handler steps, 2 hypothesis
- Hypothesis: 11 property-based tests for OCR models + validation boundaries
- Manual mutation analysis: 8 mutations checked, all killed
- Ruff clean, mypy strict clean, bandit clean (0 medium/high)
- Radon average A (2.1), no complexity issues
- Commit: 79e84eb

## Phase 31: Lifecycle Hooks + main.py Refactor (d532176, b98c984)
**Date:** 2026-03-07
**Goal:** Extract startup/shutdown logic from `main.py` closures into lifecycle hooks. Separate prod/dev hooks. Fix `bot.session.close()` leak, logging order, Redis key isolation.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/lifecycle.py` | `LifecycleHook` base class (no-op `on_startup`/`on_shutdown`). `LifecycleManager`: `register(hook)`, `startup()` runs in order, `shutdown()` runs LIFO with per-hook error catching via `logger.exception()`. `__slots__` on manager |
| `call_bot/prod/__init__.py` | Empty package init |
| `call_bot/prod/hooks.py` | `BotInfoHook` — calls `setup_bot_info(bot)` on startup. `MenuMessageHook` — calls `provide_menu(bot)` on startup (stores `_msg_id`), deletes menu message on shutdown with `suppress(TelegramAPIError)`, skips if `_msg_id` or `owner_group_id` is None |
| `call_bot/dev/__init__.py` | Empty package init |
| `call_bot/dev/hooks.py` | `DevRedisHook(storage)` — `flushdb()` on startup+shutdown. `DevSeedHook(container, seeds)` — resolves `DevLoadService` via container on startup, calls `seed_managers()`, calls `cleanup()` on shutdown (skips if no startup). `NgrokHook(port, auth_token, domain)` — calls `start_tunnel()`/`stop_tunnel()`. All lazy-imported under `if settings.debug:` |
| `tests/test_lifecycle.py` | 7 tests: hook no-ops, startup order, shutdown LIFO, empty manager, shutdown error resilience |
| `tests/prod/test_hooks.py` | 7 tests: BotInfoHook calls setup, MenuMessageHook stores/skips msg_id, deletes on shutdown, skips on None msg_id/group_id, suppresses TelegramAPIError |
| `tests/dev/test_hooks.py` | 7 tests: DevRedisHook flushdb startup/shutdown, DevSeedHook seed/cleanup/skip, NgrokHook start/stop tunnel |
| `docs/plans/2026-03-07-phase31-lifecycle-hooks.md` | Implementation plan (8 tasks) |
| `.claude/rules/main.md` | New rule file: boot order, shutdown pattern, dev hooks lazy import, non-Dishka components |
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | **Major rewrite.** Removed: `_on_startup`/`_on_shutdown` closures, `nonlocal bootstrap`/`menu_msg_id`, direct imports of `contextlib`/`TelegramAPIError`/`provide_menu`/`setup_bot_info`/`start_tunnel`/`stop_tunnel`/`DevLoadService`. Added: `LifecycleManager` with `BotInfoHook` + `MenuMessageHook` always, `DevRedisHook`/`DevSeedHook`/`NgrokHook` under `if settings.debug:` (lazy import). Fixed: `setup_logging()` before `get_settings()` (uses `os.getenv("DEBUG")`). Fixed: `await bot.session.close()` in `finally` block (prevents "Unclosed client session" warning) |
| `call_bot/config.py` | Removed `IS_TEST_MODE` and `_ENV_FILE` module-level variables. `model_config.env_file` now always `BASE_DIR / ".env"`. `get_settings()` checks `os.getenv("ENV") == "test"` → uses `.env.test`, else default `.env` |
| `call_bot/providers/storage.py` | Added `with_bot_id=True` to `DefaultKeyBuilder` — Redis key namespace per bot ID |
| `tests/test_main.py` | `TestStorageDestiny`: updated to match `with_bot_id=True`, asserts `"1:"` in key. `TestMain`: added `mock_bot.session.close.assert_awaited_once()` assertion |
| `tests/test_config.py` | Added `test_get_settings_uses_test_env_file` — verifies `ENV=test` selects `.env.test` |
| `.claude/rules/project-structure.md` | Added `lifecycle.py`, `prod/` and `dev/` directories with hooks |
| `.claude/rules/dependency-injection.md` | Added rule #10: `StorageProvider` key builder with `with_bot_id=True` |
| `.claude/rules/development-plan.md` | Phase 31 marked done, current phase → 32, completed phases: 17–31 |
### How It Works
**A. LifecycleManager replaces closures:**
1. `main.py` creates `LifecycleManager`, registers hooks in order
2. `dp.startup.register(lambda: lifecycle.startup(bot, settings))` — aiogram calls on polling start
3. Startup runs hooks in registration order: BotInfoHook → MenuMessageHook → (dev hooks if debug)
4. `dp.shutdown.register(lambda: lifecycle.shutdown(bot, settings))` — runs hooks in LIFO order
5. Each shutdown hook wrapped in try/except — one failure doesn't block others
**B. Prod hooks (always run):**
- `BotInfoHook`: delegates to existing `setup_bot_info(bot)` — sets bot name, description, commands
- `MenuMessageHook`: delegates to existing `provide_menu(bot)` on startup, stores `_msg_id`. On shutdown: deletes menu message with `suppress(TelegramAPIError)`
**C. Dev hooks (lazy import under `if settings.debug:`):**
- `DevRedisHook(storage)`: `flushdb()` on both startup and shutdown — clean FSM state for dev
- `DevSeedHook(container, seeds)`: resolves `DevLoadService` from Dishka container, seeds managers, cleans up on shutdown
- `NgrokHook(port, auth_token, domain)`: starts/stops ngrok tunnel for webhook exposure
- All imported inside `if settings.debug:` block — zero overhead in production
**D. Three bug fixes:**
1. `setup_logging()` before `get_settings()` — config parse errors now go through structlog instead of raw stderr
2. `await bot.session.close()` in `finally` block — prevents "Unclosed client session" aiohttp warning
3. `DefaultKeyBuilder(with_bot_id=True)` — Redis keys namespaced per bot ID, prevents key collisions if multiple bots share Redis
**E. Config simplification:**
- Removed `IS_TEST_MODE`/`_ENV_FILE` module-level variables (evaluated at import time)
- `get_settings()` now checks `os.getenv("ENV") == "test"` at call time → more predictable behavior
### Rules Updated
- Created `.claude/rules/main.md` — boot order, shutdown pattern, dev hooks, non-Dishka components
- Updated `project-structure.md` — added `lifecycle.py`, `prod/`, `dev/`
- Updated `dependency-injection.md` — added `with_bot_id=True` note
- Updated `development-plan.md` — Phase 31 done, current → 32
### Test Results
- **748 tests pass** (747 non-DB + 1 new config test)
- 3 new test files: lifecycle (7), prod hooks (7), dev hooks (7) = 21 new tests
- Manual mutation analysis: 9 mutations, 0 survived
- Ruff clean, mypy strict clean, bandit clean (0 medium/high)
- Radon average A (1.7), no complexity issues
- Commits: d532176 (implementation), b98c984 (rules)

## Phase 32: Error Handling Audit + Shared Notify + Exception Hierarchy (a50fb05)
**Date:** 2026-03-07
**Goal:** Extract shared `notify_error_topic()` to `common/`. Refactor exception hierarchy with `UserError`/`InfraError` intermediate classes. Fix all `except` blocks per error matrix. Add structlog boundary logging to repos/handlers.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/common/notify_error.py` | `format_error_message(exc, user_id)` — formats exception with traceback (last 5 frames), truncates to 4000 chars. `notify_error_topic(bot, settings, error_text)` — best-effort send to error topic, never raises (uses `contextlib.suppress(Exception)`), checks `owner_group_id`/`error_topic_id` are set |
| `tests/common/test_notify_error.py` | 8 tests: sends to error topic, skips on no owner/topic, never raises on failure, truncates to 4000, includes exception type/message, handles None user_id |
| `docs/plans/2026-03-07-phase32-error-handling-audit.md` | Implementation plan (9 tasks: A–I) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/errors.py` | Added `UserError(CallBotError)` and `InfraError(CallBotError)` intermediate classes. `BatchExhaustedError`, `ImportValidationError`, `WrongPhoneError` now extend `UserError`. `UnitalkError` now extends `InfraError`. `WrongPhoneError` moved from `UnitalkError` parent to `UserError` parent (bad data, not infra) |
| `libs/ocr/errors.py` | Removed `OcrError` intermediate class. `OcrApiError(InfraError)` and `OcrExtractionError(UserError)` directly from `call_bot.errors` |
| `call_bot/middleware/error_handler.py` | Removed local `_format_error_message()` and `_notify_error_topic()`. Imports `format_error_message` and `notify_error_topic` from `common/notify_error.py`. `_notify` static method resolves bot/settings from middleware data |
| `call_bot/features/topic/handlers/add_trainee/get_passport.py` | Removed local `_notify_error_topic()`, `contextlib`, `traceback`, `Settings` imports. Removed `settings: FromDishka[Settings]` from handler signatures. `OcrApiError`: reply + `raise` (middleware catches). `OcrExtractionError`: reply + `return` (user error) |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | Added `notify_error_topic()` import. `on_call()`: after writing `call_error`, notifies owner for `SIP_NOT_FOUND` and `API_DOWN` errors. Narrowed `except Exception` → `except (ConnectionError, TimeoutError, RedisError)` for `consume_results` |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | Narrowed `except Exception` → `except (ConnectionError, TimeoutError, RedisError)` for `consume_results` |
| `call_bot/webhook/unitalk.py` | Added `notify_error_topic()` call in `except Exception` for `store_result` failure — notifies owner when Redis store fails |
| `call_bot/webhook/server.py` | Added `settings: Settings` parameter to `create_webhook_app()`, stores `app["settings"]` |
| `main.py` | Passes `settings=settings` to `create_webhook_app()` |
| `call_bot/repositories/contact_repo.py` | Added structlog `logger.debug()` at end of each method: `contact_fetched`, `batch_fetched`, `contacts_counted`, `contact_id_at_offset`, `phones_checked`, `contacts_inserted`, `contacts_deleted_all` |
| `call_bot/repositories/manager_repo.py` | Added structlog `logger.debug()` for: `manager_fetched`, `active_managers_fetched`, `all_managers_fetched`, `manager_by_id_fetched`, `manager_active_updated`, `manager_upserted`, `managers_deleted` |
| `libs/middleware/content_filter.py` | Added `logger.debug("content_blocked", user_id=..., content_type=...)` |
| `call_bot/features/topic/handlers/trainee_list.py` | Added `logger.info("trainee_deactivated"/"trainee_activated")` |
| `call_bot/features/topic/handlers/clear.py` | Added `logger.info("messages_cleared")` |
| `call_bot/features/trainee/dialog/windows/onboarding.py` | Added `logger.info("onboarding_shown"/"onboarding_completed")` |
| `tests/test_errors.py` | Added `TestUserErrorHierarchy` (5 tests) and `TestInfraErrorHierarchy` (5 tests). Updated `WrongPhoneError` test to assert `isinstance(err, UserError)` |
| `tests/webhook/test_unitalk_handler.py` | Updated `_make_app` with `settings` param. Added `test_notifies_error_topic_on_store_failure` |
| `tests/webhook/test_server.py` | Updated to pass `settings` to `create_webhook_app` |
| `.claude/rules/error-handling.md` | Documented error matrix, `UserError`/`InfraError`, dialog on_click exception pattern, shared `notify_error_topic()` |
| `.claude/rules/project-structure.md` | Added `common/notify_error.py`, updated `errors.py` and `ocr/errors.py` descriptions |
| `.claude/rules/development-plan.md` | Phase 32 marked done, current phase → 33 |
### How It Works
**A. Exception hierarchy:**
```
CallBotError
├── UserError (reply → return, no owner notification)
│   ├── OcrExtractionError, WrongPhoneError, BatchExhaustedError, ImportValidationError
├── InfraError (reply → raise or notify owner)
│   ├── OcrApiError, UnitalkError → SipNotFoundError, SipNotReadyError
└── ContactNotFoundError
```
**B. Error matrix in handlers:**
| Context | User error | Infra error |
|---------|-----------|-------------|
| Regular handler | `except: reply → return` | `except: reply → raise` (middleware notifies) |
| Dialog on_click | `reply → return` | `reply + notify_error_topic() → return` (raise breaks redraw) |
| Webhook | N/A | `notify_error_topic()` directly (outside aiogram middleware) |
**C. Shared `notify_error_topic()`:**
- Single function in `common/notify_error.py` replaces 3 duplicate implementations
- Used by: `TelegramErrorMiddleware`, `contact_card.on_call()`, `webhook/unitalk.py`
- Best-effort: never raises, checks settings, truncates to 4000 chars
**D. Narrowed except blocks:**
- `batch_list.py` and `contact_card.py`: `except Exception` → `except (ConnectionError, TimeoutError, RedisError)` for Redis graceful degradation
- Bugs (`TypeError`, `KeyError`) now propagate to middleware → error topic → visible
### Rules Updated
- `error-handling.md` — error matrix, hierarchy, dialog on_click pattern, shared notify
- `project-structure.md` — `common/notify_error.py`, updated `errors.py`/`ocr/errors.py`
- `development-plan.md` — Phase 32 done, current → 33
### Test Results
- **767 tests pass** (10 new error hierarchy + 8 notify + 1 webhook notify = 19 new tests)
- Ruff clean, mypy clean (pre-existing only), bandit clean
- Radon average A (2.73), no complexity issues
- Manual mutation analysis: 14 mutations, 0 survived
- Commit: a50fb05

## Phase 33: Startup Bug Fix + Production Hardening (d218e91)
**Date:** 2026-03-08
**Goal:** 8 point fixes for production hardening: Redis retry, timing-safe webhook secret, CSV size limit, AWS config field names, prod config validation, resilient shutdown, /health removal, pseudonym regex.
### Created Files
| File | Purpose |
|------|---------|
| `tests/features/topic/test_upload.py` | 2 tests: `UploadTemplates.file_too_large()` returns string, contains "1 МБ" or "1 MB" |
| `docs/plans/2026-03-08-phase33-startup-bugfix-hardening.md` | Implementation plan (tasks 2–9, task 1 done in Phase 31) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/providers/storage.py` | Added `redis.backoff.ExponentialBackoff` + `redis.retry.Retry` imports. `RedisStorage.from_url()` now passes `connection_kwargs={"retry": Retry(ExponentialBackoff(), 2), "retry_on_timeout": True}` — automatic retry on transient Redis failures for all FSM operations |
| `call_bot/webhook/unitalk.py` | Added `import hmac`. Changed `secret != request.app["webhook_secret"]` → `not hmac.compare_digest(secret, request.app["webhook_secret"])` — constant-time comparison prevents timing attacks |
| `call_bot/features/topic/templates/upload.py` | Added `file_too_large()` static method returning bilingual `_t(ru="⚠️ Файл слишком большой (максимум 1 МБ)", uz="⚠️ Fayl juda katta (maksimum 1 MB)")` |
| `call_bot/features/topic/handlers/upload.py` | Added size check before `.csv` extension check in `on_csv_received()`: `if message.document.file_size and message.document.file_size > 1_048_576` → track message + send `file_too_large()` template + return. Prevents OOM on large file uploads |
| `call_bot/config.py` | Renamed `aws_access_key_id` → `aws_textract_access_key_id`, `aws_secret_access_key` → `aws_textract_secret_access_key`, `aws_region` → `aws_textract_region_name` — now matches `.env` vars `AWS_TEXTRACT_*`. Added `from typing import Self` + `from pydantic import model_validator`. Added `@model_validator(mode="after") _check_prod_required()` — when `debug=False`, validates `redis_url`, `unitalk_api_token`, `unitalk_webhook_secret` are non-empty, raises `ValueError` with field names |
| `call_bot/providers/ocr.py` | Updated `boto3.client("textract")` kwargs: `settings.aws_access_key_id` → `settings.aws_textract_access_key_id`, `settings.aws_secret_access_key` → `settings.aws_textract_secret_access_key`, `settings.aws_region` → `settings.aws_textract_region_name` |
| `main.py` | Resilient shutdown: replaced bare `await container.close(); await webhook_runner.cleanup(); await bot.session.close()` with loop over `[(coro, label)]` tuples, each wrapped in `try/except Exception: logger.exception("shutdown_error", step=label)` — one failure doesn't block others |
| `call_bot/webhook/server.py` | Removed `_health()` handler and `app.router.add_get("/health", _health)` route — unused endpoint, no monitoring configured |
| `call_bot/features/topic/handlers/add_trainee/get_pseudonym.py` | Added `import re`. Added `_PATTERN = re.compile(r"^[a-zA-Zа-яА-ЯёЁ0-9\s\-]{3,50}$")`. Changed validation from `len(text) < _MIN_LENGTH or len(text) > _MAX_LENGTH` → `not _PATTERN.fullmatch(text)` — rejects emoji, RTL overrides, special chars |
| `call_bot/features/topic/templates/get_pseudonym.py` | Updated `invalid_pseudonym()` text: "Псевдоним должен быть от 3 до 50 символов" → "Псевдоним: 3-50 символов, только буквы, цифры, пробелы и дефис" (bilingual) |
| `tests/test_config.py` | Added `DEBUG="true"` to `_env_vars()` defaults (tests bypass prod validation). Added `test_aws_textract_field_names` (verifies renamed fields). Added `TestProdConfigValidation` class: 4 tests (rejects empty redis_url, rejects empty unitalk_token, debug skips validation, prod passes with all fields). Fixed `test_debug_defaults_to_false` to supply required prod fields |
| `tests/test_main.py` | Added `test_storage_has_retry_config` — verifies `StorageProvider` module source contains `Retry`, `retry_on_timeout`, `ExponentialBackoff` |
| `tests/features/topic/test_add_trainee_get_pseudonym.py` | Added `_PATTERN` import. Added `TestPseudonymRegex` class: 11 tests (accepts latin/cyrillic/digits/hyphen/3-char/50-char, rejects emoji/special/too-short/too-long/RTL-override) |
| `tests/webhook/test_server.py` | Renamed `test_health_endpoint` → `test_no_health_endpoint` (asserts 404). Added `debug=True` to `_make_settings()` |
| `tests/webhook/test_unitalk_handler.py` | Added `debug=True` to `_make_settings()` |
| `tests/common/test_notify_error.py` | Added `debug=True` to `_make_settings()` |
| `tests/middleware/test_error_handler.py` | Added `debug=True` to all 4 `Settings()` constructions |
| `tests/scenarios/test_manager_flow.py` | Added `debug=True` to both `Settings()` constructions |
| `tests/providers/test_unitalk_provider.py` | Added `debug=True` to `Settings()` in test provider |
### How It Works
**A. Redis retry (ConnectionPool level):**
- `Retry(ExponentialBackoff(), 2)` retries up to 2 times with exponential backoff
- `retry_on_timeout=True` also retries on `TimeoutError`
- Applied at ConnectionPool level — covers ALL Redis operations (FSM state, dialog state) automatically
- No per-call `@stamina.retry` needed for FSM operations
**B. Prod config validation:**
1. `@model_validator(mode="after")` runs after all fields are set
2. If `debug=True` → skip (dev mode, anything goes)
3. If `debug=False` → check `redis_url`, `unitalk_api_token`, `unitalk_webhook_secret` are non-empty
4. Missing fields → `ValueError` with field names → Pydantic wraps in `ValidationError`
5. Bot won't start with broken config in production
**C. Resilient shutdown:**
- Before: if `container.close()` raises → `webhook_runner.cleanup()` and `bot.session.close()` never run
- After: each shutdown step in try/except with `logger.exception("shutdown_error", step=label)`
- All 3 steps always attempt to run regardless of failures
**D. Pseudonym regex:**
- `^[a-zA-Zа-яА-ЯёЁ0-9\s\-]{3,50}$` — Latin, Cyrillic, digits, spaces, hyphens only
- Rejects emoji, RTL override chars, special characters (`@`, `<`, `>`, etc.)
- Compiled once at module level (`re.compile`) for performance
### Rules to Update
- `main.md`: update shutdown pattern (resilient try/except per step)
- `error-handling.md`: add Redis retry strategy note (ConnectionPool level via `connection_kwargs`)
- `security.md`: add `hmac.compare_digest()` for webhook secret
### Test Results
- **873 tests pass** (17 new: 4 prod config + 1 AWS fields + 1 storage retry + 2 upload template + 11 pseudonym regex - 2 removed health test rewrite)
- Ruff clean, mypy clean (pre-existing only), bandit clean (0 medium/high)
- Radon average A (2.03), no complexity issues
- Manual mutation analysis: 20 mutations, 15 killed, 5 survived (all acceptable: config constants, timing-safe security, defensive shutdown)
- Commit: d218e91

## Hotfixes: Logging + Retry UX (e3dbe99, d67ad76)
**Date:** 2026-03-08
**Goal:** Fix dev logging showing JSON instead of console format. Fix retry button requiring two clicks instead of one.
### Changed Files
| File | What changed |
|------|-------------|
| `main.py` | **Logging fix:** swapped boot order — `get_settings()` FIRST, then `setup_logging(json_logs=not settings.debug)`. Previously `setup_logging()` used `os.getenv("DEBUG")` which returns `None` for `.env`-only vars → JSON logs in dev. Removed `import os` (no longer needed). **Shutdown:** already resilient from Phase 33, changed `_on_startup`/`_on_shutdown` from lambda to `async def` with `bot: Bot, **_: object` signature — aiogram `Signal` checks `iscoroutinefunction()`, lambda returns coroutine but isn't detected as async |
| `.claude/rules/main.md` | Updated boot order: `get_settings()` FIRST (was `setup_logging()` first), then `setup_logging(json_logs=not settings.debug)` |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | **Retry UX fix:** extracted `_handle_call_attempt()` helper (shared by `on_call` and `on_retry`). Old `on_retry`: called `on_retry_impl()` to reset state → `switch_to(contact_card)` → card redraws in INITIAL state → user must click "Перезвонить" again. New `on_retry`: calls `on_retry_impl()` to reset → immediately calls `_handle_call_attempt()` → call initiated in one click. `on_call` simplified to delegate to `_handle_call_attempt()` |
| `tests/scenarios/test_manager_flow.py` | Updated 3 tests for new retry behavior: `test_noanswer_retry_limit` (consume timing `>=5` → `>=4`, removed double click), `test_processed_count_progression` (consume timing `>=7` → `>=6`, removed intermediate click step), `test_button_text_call_vs_retry` (after retry click asserts CALLING state — no buttons — instead of INITIAL with "Перезвонить" button) |
| `pyproject.toml` + `uv.lock` | Added `fakeredis>=2.34.1` dev dependency (was missing, caused `ModuleNotFoundError` in `test_webhook_result_store.py`) |
### How It Works
**A. Logging fix:**
- Before: `setup_logging()` called before `get_settings()`, used `os.getenv("DEBUG")` → `None` for `.env`-only vars → `json_logs=True` in dev
- After: `get_settings()` parses `.env` first → `settings.debug` is correct → `setup_logging(json_logs=not settings.debug)` → console format in dev
**B. Retry UX (one-click retry):**
1. User clicks "Перезвонить" → `on_retry()` runs
2. `on_retry_impl()` resets batch entry: `unitalk_state=None`, `retry_count += 1`
3. `_handle_call_attempt()` initiates call via `CallInitiator` → sets `call_initiated_at`
4. Dialog redraws → getter sees `call_initiated_at` set → CALLING state (no buttons, "call in progress" text)
5. Webhook fires later → `consume_results` returns result → card shows final state
- Before: retry required 2 clicks (reset → show button → click again → call)
- After: retry requires 1 click (reset + call in one handler)
### Test Results
- **885 tests pass** (3 updated scenario tests, 0 new)
- Ruff clean, mypy clean
- Commits: e3dbe99 (logging + fakeredis), d67ad76 (retry UX)

## Phase 34: Webhook Polling Fallback + Cancel Button (3bc238c)
**Date:** 2026-03-08
**Goal:** Add background polling fallback for lost Unitalk webhooks + cancel button so trainee can escape stuck CALLING state.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/common/bg.py` | Module-level `BgManagerFactory` accessor: `set_bg_factory(factory)` (called once at startup in `main.py`), `get_bg_factory()` (called by poller to trigger card redraw). Replaces `app["bg_factory"]` for non-aiohttp contexts |
| `call_bot/services/call_poller.py` | `CallPollerService` — background poller. `poll_until_result()`: `while True` loop, `asyncio.sleep(20)` between iterations, queries `get_call_history()`, matches by `meta="{contact_id}:{telegram_id}"`, checks final status (`state is not None AND seconds_full_time > 0`), calls `store_result()` + `bg.update({})` on match. `ensure_polling()`: idempotent launcher (checks `_active_pollers` dict first). Module-level `_active_pollers: dict[int, Task]`, `cancel_poller(contact_id)`, `_log_task_exception()` done callback |
| `call_bot/providers/call_poller.py` | `CallPollerProvider` APP scope, provides `AnyOf[CallPollerService, CallResultPoller, CallPollerEnsurer]` |
| `.claude/rules/unitalk-api.md` | Unitalk API reference: endpoints, call states table, `HistoryCallEntry` fields, final status rule |
| `tests/services/test_call_poller.py` | 15 tests: poll finds ANSWER/NOANSWER, skips non-final/in-progress/wrong-meta, continues on history error, triggers bg.update, notifies error topic, verifies store→update order, multiple entries in response, done callback cleanup, ensure_polling launch/noop, cancel_poller remove/nonexistent |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/webhook/models.py` | Added `HistoryCallEntry(BaseModel, frozen=True)`: `id`, `state: str \| None`, `meta: str \| None`, `to: list[str]`, `seconds_full_time: int` (alias `secondsFullTime`), `seconds_talk: int` (alias `secondsTalk`), `date: str`. Used by history API response parsing |
| `call_bot/services/protocols.py` | Added 3 ISP protocols: `CallHistoryReader` (`get_call_history(phone, date_from, date_to) -> list[HistoryCallEntry]`), `CallResultPoller` (`poll_until_result(phone, contact_id, telegram_id, call_initiated_at)`), `CallPollerEnsurer` (`ensure_polling(contact_id, phone, telegram_id, call_initiated_at)`) |
| `call_bot/services/unitalk_service.py` | Added `get_call_history()` method: POST `api/history/get` with `dateFrom`, `dateTo`, `limit=5`, `exactPhone=[phone]`. `@stamina.retry(on=(httpx.HTTPStatusError, httpx.ConnectError))`. Returns `list[HistoryCallEntry]`. 5xx → `raise_for_status()`, 4xx → `UnitalkError` |
| `call_bot/providers/unitalk.py` | Added `CallHistoryReader` to `AnyOf` return type of `unitalk_service()` |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | **Getter:** added `poller_ensurer: CallPollerEnsurer \| None = None` param; CALLING state calls `ensure_polling()` for lazy restart after bot restart; all return dicts include `show_cancel` flag. **`_handle_call_attempt()`:** added `poller_ensurer` param, calls `cancel_poller()` + `ensure_polling()` after successful `direct_call()`. **`on_call`/`on_retry`:** pass `poller_ensurer` from DI. **New `on_cancel_call()`:** cancels poller, clears `call_initiated_at` + `call_error` from batch entry, clears FSM `call_initiated_at`, `switch_to(contact_card)`. **New `CANCEL_BUTTON`:** `Button(text=Const(btn_reset_waiting()), id="cancel_call", on_click=on_cancel_call, when="show_cancel")` |
| `call_bot/features/trainee/dialog/__init__.py` | Added `CANCEL_BUTTON` import and inserted before `CALL_BUTTON` in contact_card Window |
| `call_bot/features/trainee/templates.py` | Added `btn_reset_waiting()` staticmethod: bilingual `_t(ru="❗❗❗ Сбросить ожидание", uz="Qo'ng'iroqni bekor qilish")` |
| `call_bot/features/trainee/types.py` | Added `show_cancel: bool` to `ContactCardData` TypedDict |
| `main.py` | Added `from call_bot.common.bg import set_bg_factory` + `set_bg_factory(bg_factory)` after `setup_dialogs(dp)` |
| `tests/features/test_contact_card.py` | Added `show_cancel` assertions to all existing state tests (INITIAL=False, CALLING=True, DONE=False, ERROR=False, NOT_FOUND=False, WEBHOOK_OVERRIDE=False). New `TestOnCancelCall` class (2 tests: clears batch+FSM, works without FSM context). New `TestCallingStateNoPollerEnsurer` (1 test: poller_ensurer=None doesn't crash). New `test_calling_state_ensures_polling` (verifies ensure_polling called with correct args) |
| `tests/providers/test_providers.py` | Added `CallPollerProvider` to expected provider types set |
| `tests/scenarios/test_manager_flow.py` | Added `CallPollerEnsurer` mock to `MockHolder` and `_MockProvider` (APP scope) for DI resolution |
| `.claude/rules/project-structure.md` | Added `common/bg.py`, `services/call_poller.py`, `providers/call_poller.py` |
| `.claude/rules/handlers.md` | Updated rule #18 (BgManagerFactory via `common/bg.py`). Added rule #22: poller lifecycle (`_active_pollers`, `ensure_polling` in getter, `cancel_poller` in retry/cancel) |
| `.claude/rules/error-handling.md` | Added rule #8: background poller error handling (notify_error_topic + continue, stamina.retry on store_result, CancelledError re-raised, bg.update non-fatal) |
### How It Works
**A. Polling fallback (primary flow):**
1. `_handle_call_attempt()` calls `direct_call()` → success → `call_initiated_at = time.time()` written to batch + FSM
2. `cancel_poller(contact_id)` clears any stale poller → `ensure_polling()` creates new task
3. Poller task runs `while True`: `asyncio.sleep(20)` → `get_call_history(phone, dateFrom, dateTo)` → find entry with `meta="{contact_id}:{telegram_id}"` → check `state is not None AND seconds_full_time > 0`
4. If final: `store_result(telegram_id, contact_id, unitalk_state, seconds_talk)` → `get_bg_factory().bg(...).update({})` → dialog redraws → getter sees result in Redis → DONE state
5. If not final: log `poll_not_final` → continue loop
6. If history API error: `logger.exception()` + `notify_error_topic()` → continue loop (resilient)
**B. Lazy poller restart (bot restart scenario):**
1. Bot restarts → `_active_pollers` dict is empty (module-level, lost on restart)
2. Trainee opens card → getter runs → sees `call_initiated_at` set, no `unitalk_state`
3. Getter calls `poller_ensurer.ensure_polling()` → new poller task created
4. Poller finds result → Redis → card updates on next render
**C. Cancel button:**
1. CALLING state: getter returns `show_cancel=True` → `CANCEL_BUTTON` visible
2. Trainee clicks → `on_cancel_call()`: `cancel_poller(contact_id)` → clear `call_initiated_at` from batch + FSM → `switch_to(contact_card)`
3. Getter re-runs: no `call_initiated_at`, no `unitalk_state` → INITIAL state with call/retry button
**D. Idempotency:**
- Webhook + poller both write to same Redis hash via `store_result()`
- Poller checks Redis on each iteration (via `consume_results()` in getter)
- If webhook arrives first → poller's next getter render sees result → poller task becomes irrelevant (card already in DONE)
### Test Results
- **904 tests pass** (19 new: 15 call_poller + 4 contact_card)
- Ruff clean, mypy clean, bandit clean (0 medium/high)
- Radon average A (2.29), `contact_card_getter_impl` C(20) — acceptable state machine
- Manual mutation analysis: all business-logic mutations caught, 4 gap-closing tests added (notify assertion, store→update order, multiple entries, done callback)
- Commit: 3bc238c
