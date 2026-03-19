# Progress
*(Phases 1–24 archived — see git history for details)*

*(Phases 25–33 archived — see git history: 06308af, db769d6, ee5cf38, c19e88e, 8de7379, 83b7563, 36aae96, bced9b0, 79e84eb, d532176, b98c984, a50fb05, d218e91)*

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

## Phase 35: Poller Monitoring + Onboarding Instruction Update (8600980)
**Date:** 2026-03-08
**Goal:** Extract poller registry to shared module for monitoring visibility, add topic menu button showing active pollers, rewrite onboarding instruction text to describe full call flow.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/common/active_pollers.py` | `PollerInfo(NamedTuple)` with `task`, `started_at`, `phone`, `telegram_id`. Functions: `register_poller()`, `unregister_poller()`, `cancel_poller()`, `get_active_pollers()`, `poller_done_callback()`. Module-level `_active_pollers: dict[int, PollerInfo]` replaces `_active_pollers: dict[int, Task]` from `call_poller.py` |
| `call_bot/features/topic/handlers/monitor.py` | `create_router()` with `on_pollers` callback handler. `TopicMenuCallback.filter(F.action == "pollers")` → empty = `callback.answer(show_alert=True)`, non-empty = `msg.answer(poller_list)` |
| `call_bot/features/topic/templates/monitor.py` | `MonitorTemplates(frozen dataclass)`: `no_active_pollers()`, `poller_list(pollers)` with elapsed time formatting, `btn_pollers()`. Phone excluded from output (PII rule) |
| `tests/common/test_active_pollers.py` | 12 tests: register (new, overwrite), unregister (remove, noop), cancel (active, missing, done, registry cleanup), done callback (correct task, unknown task), get (empty, multiple) |
| `tests/features/topic/handlers/test_monitor.py` | 2 tests: no pollers shows alert, with pollers sends message containing `contact=` and `tg=` |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/call_poller.py` | Removed `_active_pollers` dict, `_log_task_exception()`, `cancel_poller()`, `get_active_pollers()`. Added imports from `common.active_pollers`: `get_active_pollers`, `poller_done_callback`, `register_poller`. `ensure_polling()` now calls `register_poller()` with `phone`/`telegram_id` metadata |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | Import `cancel_poller` from `common.active_pollers` instead of `services.call_poller` |
| `call_bot/features/trainee/templates.py` | Rewrote `help_instruction()` — full 9-step call flow description: call → waiting → result → retry → cancel → new batch. Bilingual (ru + uz). Old text referenced `/start`, new text describes «✅ Понятно» button, cancel button, retry, automatic results |
| `call_bot/features/topic/handlers/__init__.py` | Added `create_monitor_router` import and `router.include_router(create_monitor_router())` |
| `call_bot/features/topic/menu.py` | Added `MonitorTemplates` import. Added `MenuItem(action="pollers", label_fn=MonitorTemplates.btn_pollers)` to `MENU_ITEMS` |
| `call_bot/features/topic/templates/__init__.py` | Added `MonitorTemplates` import and `__all__` entry |
| `tests/services/test_call_poller.py` | Updated imports: `_active_pollers` → `get_active_pollers()`, `cancel_poller` from `common.active_pollers`. All `_active_pollers[1]` → `get_active_pollers()[1].task`. `_log_task_exception` → `poller_done_callback` |
| `tests/features/manager/test_templates.py` | `test_help_instruction`: `assert "/start" in result` → `assert "📞" in result` |
| `tests/features/test_start.py` | 3 tests: `assert "/start" in last.text` → `assert "Позвонить" in last.text` |
| `tests/scenarios/test_manager_flow.py` | 2 tests: same `/start` → `Позвонить` assertion fix |
| `tests/test_integration_smoke.py` | 2 tests: same `/start` → `Позвонить` assertion fix |
| `.claude/rules/project-structure.md` | Added `common/active_pollers.py`, `handlers/monitor.py`, `templates/monitor.py`. Updated `call_poller.py` description |
| `.claude/rules/handlers.md` | Rule #22: poller registry now in `common/active_pollers.py` with `PollerInfo(NamedTuple)` |
| `.claude/rules/topic-handlers.md` | Added rule #11: read-only callback handlers pattern (no FSM, no tracker) |
### How It Works
**A. Poller registry:**
- `PollerInfo(NamedTuple)` stores `task`, `started_at` (monotonic), `phone`, `telegram_id` per contact
- `register_poller()` called by `CallPollerService.ensure_polling()` after task creation
- `poller_done_callback()` iterates registry to find matching task → removes it + logs exceptions
- `cancel_poller()` pops from registry, cancels task if not done, returns bool
**B. Monitor button:**
1. Topic menu includes "📡 Поллеры" button
2. Owner clicks → `on_pollers()` reads `get_active_pollers()`
3. Empty → `callback.answer("Нет активных поллеров", show_alert=True)` (popup)
4. Non-empty → `msg.answer()` with formatted list: `contact=ID | tg=ID | Xm Ys` per poller
**C. Instruction update:**
- Old: 6 steps referencing `/start` and generic "Дозвонилась / Не дозвонилась"
- New: 9 steps covering full flow: «Понятно» → card → call → waiting → result → retry → cancel → back → new batch
### Test Results
- **918 tests pass** (14 new: 12 registry + 2 monitor handler)
- 9 existing tests fixed (help_instruction text assertions)
- Manual mutation analysis: 13 mutations simulated, 3 survived → 3 gap-closing tests added
- Ruff clean, mypy clean, bandit clean (1 low B101 — type narrowing assert)
- Radon average A (1.85), no function above B(8)
- Commit: 8600980

## Refactoring: Design Patterns Audit (662a04d, 1912308)
**Date:** 2026-03-08
**Goal:** `/patterns` audit found 9 anti-patterns (God class, God module, DRY violations, broad exception catches). Split, extract, and tighten.
### Created Files

| File | Purpose |
|------|---------|
| `call_bot/features/trainee/templates/__init__.py` | Re-exports `AccessTemplates`, `BatchListTemplates`, `ContactCardTemplates`, `OnboardingTemplates` — backwards-compatible import path |
| `call_bot/features/trainee/templates/access.py` | `AccessTemplates(frozen)`: `no_access()`, `deactivated()`, `text_only()`, `start_blocked()` — bilingual access denial texts |
| `call_bot/features/trainee/templates/batch_list.py` | `BatchListTemplates(frozen)`: `batch_header(count, processed)`, `batch_empty()`, `status_icon(state, retry_count)`, `btn_new_batch()` |
| `call_bot/features/trainee/templates/contact_card.py` | `ContactCardTemplates(frozen)`: `contact_card(...)`, call result methods, error methods, buttons. `_CALL_ERROR_MAP` dict dispatch |
| `call_bot/features/trainee/templates/onboarding.py` | `OnboardingTemplates(frozen)`: `help_instruction()`, `btn_understood()` |
| `call_bot/features/trainee/dialog/windows/helpers.py` | `find_batch_entry(batch, contact_id) -> BatchEntry | None` — shared by batch_list and contact_card. `merge_webhook_results(batch, store, telegram_id)` — consumes Redis results into batch entries |
| `call_bot/features/trainee/dialog/windows/contact_card_actions.py` | Extracted from `contact_card.py`: `on_call_impl()`, `_handle_call_attempt()`, `on_call()`, `on_retry_impl()`, `on_retry()`, `on_cancel_call()` — all action handlers |
### Deleted Files

| File | Reason |
|------|--------|
| `call_bot/features/trainee/templates.py` | God class (24 methods, 6 responsibilities) → split into `templates/` package with 4 focused classes |
### Changed Files

| File | What changed |
|------|-------------|
| `call_bot/features/trainee/dialog/windows/contact_card.py` | **Before:** 518 lines, getter + 6 action handlers + inline batch search + inline webhook merge + 4 near-identical 15-key dict constructions. **After:** ~200 lines, only getter + `_base_card()` factory + widget constants. Actions → `contact_card_actions.py`, helpers → `helpers.py`, base dict eliminates duplication |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | Replaced inline `merge_webhook_results` code with `from .helpers import merge_webhook_results`. Removed `from redis.exceptions import RedisError` (now in helpers) |
| `call_bot/features/trainee/__init__.py` | `ManagerTemplates` → `AccessTemplates` import, `ContentFilterMiddleware(default_msg=AccessTemplates.text_only())` |
| `call_bot/features/trainee/handlers/start.py` | `ManagerTemplates.start_blocked()` → `AccessTemplates.start_blocked()` |
| `call_bot/features/trainee/middleware/access.py` | `ManagerTemplates.no_access()/deactivated()` → `AccessTemplates.no_access()/deactivated()` |
| `call_bot/features/trainee/dialog/windows/onboarding.py` | `ManagerTemplates` → `OnboardingTemplates` |
| `call_bot/services/call_poller.py` | Line 78: `except Exception` → `except (UnitalkError, httpx.ConnectError, httpx.TimeoutException)`. Line 128: `except Exception` → `except (TelegramAPIError, KeyError, AttributeError)` |
| `call_bot/features/topic/handlers/trainee_list.py` | Added `_get_trainees(reader)` helper replacing 4 inline `[m for m in all if m.role == TRAINEE]` filter expressions |
| `.claude/rules/project-structure.md` | Updated trainee section: `templates.py` → `templates/` package, added `helpers.py` and `contact_card_actions.py` |
| 5 test files | Updated imports from `ManagerTemplates` → specific classes, `contact_card` → `contact_card_actions` for moved functions, `Exception("API down")` → `UnitalkError("API down")` to match narrowed catches |
### How It Works
**A. Template split (God class → 4 focused classes):**
- `ManagerTemplates` had 24 `@staticmethod` methods spanning 6 responsibilities (access, batch, contact card, call results, onboarding, buttons)
- Split into 4 classes matching the topic feature's existing pattern (`templates/` directory)
- `templates/__init__.py` re-exports all 4 classes → existing `from call_bot.features.trainee.templates import X` still works
**B. Contact card split (God module → getter + actions):**
- `contact_card.py` (518 lines) → `contact_card.py` (~200 lines, getter only) + `contact_card_actions.py` (~150 lines, on_click handlers)
- `helpers.py` extracts `find_batch_entry()` and `merge_webhook_results()` used by both `batch_list.py` and `contact_card.py`
**C. Base dict pattern (DRY):**
- `_base_card()` returns a dict with all 15 `ContactCardData` keys set to defaults (all flags `False`, all buttons pre-populated)
- Each state branch (INITIAL, CALLING, DONE, NOT_FOUND, ERROR) only overrides the 2-4 keys that differ
**D. Narrowed exceptions:**
- Poller history errors: `Exception` → `(UnitalkError, httpx.ConnectError, httpx.TimeoutException)` — only real API failures
- Poller bg.update errors: `Exception` → `(TelegramAPIError, KeyError, AttributeError)` — only Telegram/dialog failures
### Test Results
- **827 tests pass** (0 new tests needed — refactoring only)
- 3 test files fixed: import paths updated for moved functions + narrowed exception types
- Ruff clean, mypy clean
- Commits: 662a04d (refactoring), 1912308 (project-structure update)

## Phase 36: Poller Hardening + Add-Trainee Password Step (0e34b49)
**Date:** 2026-03-11
**Goal:** Phase 36A: Poller exits after 10-min timeout, checks Redis before each cycle (webhook pre-delivery), propagates `lang` ContextVar for `bg.update()` redraws. Phase 36B: New password step in add-trainee flow between email and upsert.
### Created Files
| File | Purpose |
|------|---------|
| `call_bot/features/topic/handlers/add_trainee/get_password.py` | Step 5: `create_router()` → `on_password_entered()` handler. Validates password length (`_MIN_LENGTH=4`, `_MAX_LENGTH=100`). Reads all FSM data (`telegram_id`, `real_name`, `pseudonym`, `email`), calls `manager_writer.upsert()` with password, clears FSM state |
| `call_bot/features/topic/templates/get_password.py` | `GetPasswordTemplates(frozen)`: `ask_password()`, `invalid_password()`, `trainee_saved()`, `send_text()` — all bilingual via `_t(ru, uz)` |
| `supabase/migrations/20260311100000_add_manager_password.sql` | `ALTER TABLE managers ADD COLUMN password text` + `CHECK (char_length(password) <= 100)` |
| `db/migrations/011_add_manager_password.sql` | Reference copy of migration |
| `docs/plans/2026-03-11-phase36-poller-hardening-password-step.md` | Implementation plan (8 tasks) |
| `tests/services/conftest.py` | `webhook_store` fixture: `FakeRedis` → `WebhookResultStore` for `has_result()` tests |
| `tests/services/test_webhook_result_store_has_result.py` | 4 tests: `has_result` returns false when no result, true after store, non-destructive (doesn't consume), false for different contact_id |
| `tests/features/topic/handlers/test_get_password.py` | 5 tests: router creation, password length constants, valid/invalid parametrized boundaries |
| `tests/features/topic/test_get_password_templates.py` | 4 tests: `ask_password`/`invalid_password`/`trainee_saved`/`send_text` return non-empty strings |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/services/webhook_result_store.py` | Added `has_result(telegram_id, contact_id) -> bool` method — non-destructive `HEXISTS` check on Redis hash. `@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)` |
| `call_bot/services/protocols.py` | `WebhookResultWriter`: added `has_result()` abstract method. `CallResultPoller.poll_until_result()`: added `lang: str` param. `CallPollerEnsurer.ensure_polling()`: added `lang: str` param |
| `call_bot/services/call_poller.py` | **Major changes.** Added `import time`, `_MAX_POLL_DURATION = 600`. `poll_until_result()`: timeout check via `time.monotonic()` (exits + `notify_error_topic` after 600s), Redis pre-check via `store.has_result()` (exits if webhook pre-delivered), `_lang_var.set(lang)` before `bg.update()` for correct template language. `ensure_polling()`: accepts and forwards `lang: str` |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | Added `from libs.i18n import _lang_var`. Passes `lang=_lang_var.get()` to `ensure_polling()` call in getter |
| `call_bot/features/trainee/dialog/windows/contact_card_actions.py` | Added `from libs.i18n import _lang_var`. Passes `lang=_lang_var.get()` to `ensure_polling()` calls in `_handle_call_attempt()` |
| `call_bot/features/topic/handlers/add_trainee/get_email.py` | **Rewritten.** Removed: `ManagerBulkWriter` DI, `manager_writer.upsert()` call, `GetPasswordTemplates.trainee_saved()`. Now: validates email → `state.update_data(email=email)` → sends `GetPasswordTemplates.ask_password()` → `state.set_state(TopicSG.waiting_password)` |
| `call_bot/features/topic/handlers/add_trainee/__init__.py` | Added `from .get_password import create_router as create_password_router` + `router.include_router(create_password_router())` |
| `call_bot/features/topic/states.py` | Added `waiting_password = State()` to `TopicSG` |
| `call_bot/features/topic/__init__.py` | Added `GetPasswordTemplates` import, `TopicSG.waiting_password` to states list, `ContentRule(frozenset({"text"}), GetPasswordTemplates.send_text())` to rules |
| `call_bot/features/topic/templates/__init__.py` | Added `GetPasswordTemplates` import and `__all__` entry |
| `call_bot/features/topic/templates/get_email.py` | Removed orphaned `trainee_saved()` method (moved to `GetPasswordTemplates`) |
| `call_bot/models/manager.py` | Added `password: str \| None = None` field to `Manager(BaseModel)` |
| `tests/services/test_call_poller.py` | Added `_MONOTONIC` patch constant. Updated all 15 existing tests: added `lang="ru"`, patched `time.monotonic`, fixed `_NOTIFY` path. 4 new tests: `test_poll_exits_on_timeout`, `test_poll_exits_on_exact_timeout_boundary`, `test_poll_exits_when_webhook_delivered`, `test_poll_sets_lang_before_bg_update` |
| `tests/features/test_contact_card.py` | Updated `test_calling_state_ensures_polling` to assert `lang="ru"` |
| `tests/features/topic/test_templates.py` | Removed `test_trainee_saved` from `TestGetEmailTemplates` (method moved) |
| `tests/scenarios/test_topic_flow.py` | Updated `test_full_flow_to_completion` and `test_invalid_email_then_valid`: added password step (send password, assert "парол" prompt, verify upsert includes password) |
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/error-handling.md` #8 | Added: poller exits on 10-min timeout + checks Redis before each poll cycle |
| `.claude/rules/handlers.md` #22 | Added: `lang` propagation via `ensure_polling(lang=...)`, poller exit conditions (timeout, webhook pre-delivery) |
| `.claude/rules/project-structure.md` | Added `get_password.py` and `templates/get_password.py`, updated descriptions |
| `.claude/rules/topic-handlers.md` #9 | Updated add_trainee flow: 4 steps → 5 steps (get_id → get_passport → get_pseudonym → get_email → get_password → upsert) |
| `.claude/rules/development-plan.md` | Phase 36 marked DONE, completed phases: 17–36 |
### How It Works
**A. Poller hardening (3 exit conditions):**
1. **Timeout:** `time.monotonic()` tracks elapsed time. After 600s (`_MAX_POLL_DURATION`): logs `poll_timeout`, calls `notify_error_topic()`, returns
2. **Webhook pre-delivery:** Before each poll cycle, calls `store.has_result(telegram_id, contact_id)` (Redis `HEXISTS`). If webhook already stored result: logs `poll_webhook_delivered`, returns (no duplicate write)
3. **Result found:** Existing behavior — finds final entry in Unitalk history, stores to Redis, triggers `bg.update()`
**B. Language propagation:**
1. Getter/action handler reads `_lang_var.get()` (set by `LangMiddleware` from user's Telegram `language_code`)
2. Passes `lang` to `ensure_polling()` → forwarded to `poll_until_result()`
3. Before `bg.update()`, poller sets `_lang_var.set(lang)` — card template renders in user's language
**C. Password step (add-trainee flow, 5 steps):**
1. `get_email.py` validates email → stores in FSM → sends "Enter password" prompt → `TopicSG.waiting_password`
2. `get_password.py` validates length (4-100) → reads all FSM data → `manager_writer.upsert()` with password → clears FSM
3. `ContentFilterMiddleware` rule for `waiting_password`: accepts only `text` content type
4. DB migration adds `password text` column with `CHECK (char_length <= 100)`
### Test Results
- **944 tests pass** (19 new: 4 has_result + 4 poller + 5 password handler + 4 password templates + 2 scenario updates)
- Manual mutation analysis: 1 surviving mutant found and killed (timeout `>=` boundary → added `test_poll_exits_on_exact_timeout_boundary`)
- Ruff clean, mypy clean (1 fix: `hexists` type ignore), bandit clean (0 medium/high)
- Radon average A (2.17), no new complexity issues
- Commit: 0e34b49

## Phase 37: Enum Values → Uzbek Latin (1a5a943)
**Date:** 2026-03-12
**Goal:** Replace Russian enum values (`city`, `blood_type`, `cesarean_count`) with Uzbek Latin equivalents. DB is empty (0 contacts) — no data migration, only CHECK constraint update.
### Created Files
| File | Purpose |
|------|---------|
| `supabase/migrations/20260312100000_enum_uzbek_latin.sql` | DROP + ADD CHECK constraint for `cesarean_count`: `('0', '1', '2', 'ko''proq')` replaces old `('0', '1', '2', 'больше')` |
| `db/migrations/012_enum_uzbek_latin.sql` | Reference copy of migration |
| `docs/plans/2026-03-12-phase37-enum-uzbek-latin.md` | Implementation plan (5 tasks: A–E) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | **City**: all 14 `.value` strings changed from Russian to Uzbek Latin (`Ташкент` → `Toshkent`, `Андижанская` → `Andijon`, etc.). **BloodType**: `UNKNOWN = "не знаю"` → `"bilmayman"`. **CesareanCount**: `MORE = "больше"` → `"ko'proq"`. Each changed member has `# Русский: <old>` comment |
| `convert_csv.py` | All 14 `_CITY_RULES` mapping targets updated to Uzbek Latin. `_BLOOD_RULES` unknown mapping target: `"не знаю"` → `"bilmayman"` |
| `tests/models/test_enums.py` | `BloodType` values set: `"не знаю"` → `"bilmayman"`. `City.TASHKENT`: `"Ташкент"` → `"Toshkent"`. `City.KARAKALPAKSTAN`: `"Каракалпакстан"` → `"Qoraqalpog'iston"`. `CesareanCount` values set: `"больше"` → `"ko'proq"` |
| `tests/strategies.py` | `cesarean_counts`: `"больше"` → `"ko'proq"` |
| `tests/services/test_import_service.py` | City test data: `"Ташкент"` → `"Toshkent"` (3 occurrences). Cesarean test data: `"больше"` → `"ko'proq"` (2 occurrences) |
| `tests/services/test_import_service_hypothesis.py` | Blood type sampled_from list: `"не знаю"` → `"bilmayman"` |
| `.claude/rules/development-plan.md` | Phase 37 marked DONE, completed phases: 17–37 |
### How It Works
**Zero-risk value swap:**
1. `enums.py` members keep same Python names (`City.TASHKENT`, `BloodType.UNKNOWN`, `CesareanCount.MORE`) — only `.value` strings changed
2. `import_service.py` validates via `frozenset(BloodType)` / `frozenset(City)` / `frozenset(CesareanCount)` — automatically picks up new values
3. DB CHECK constraint updated for `cesarean_count` only (city/blood_type have no value-enumeration CHECK — only length checks)
4. Old Russian values in CSV imports will now be rejected (correct behavior — CSV must use new Uzbek values)
5. `convert_csv.py` mapping targets updated so new CSV conversions produce Uzbek Latin values
### Test Results
- **944 tests pass** (0 new tests — existing tests updated with new enum values)
- Ruff clean, mypy clean
- Commit: 1a5a943

## Phase 38: Libs Foundation — Extract Base Errors, Utilities, Lifecycle, Logging (7be2bb0)
**Date:** 2026-03-16
**Goal:** Extract 5 pure-utility modules from `call_bot/` into `libs/`, fixing `libs → call_bot` cyclic dependency and preparing monorepo foundation.
### Created Files
| File | Purpose |
|------|---------|
| `libs/errors.py` | `BaseAppError` → `UserError` / `InfraError` — shared base error hierarchy for all bots |
| `libs/common/__init__.py` | Package init (empty) |
| `libs/common/schedule_delete.py` | Fire-and-forget message deletion (moved from `call_bot/common/`) |
| `libs/common/message_tracker.py` | FSMMessageTracker — bulk + named message ID tracking (moved from `call_bot/features/topic/services/`) |
| `libs/lifecycle.py` | `LifecycleHook` + `LifecycleManager` — startup/shutdown hooks (moved from `call_bot/`, Settings → Any) |
| `libs/logging_config.py` | `setup_logging(json_logs, noisy_loggers)` — structlog config (moved from `call_bot/`, added `noisy_loggers` param) |
| `tests/libs/__init__.py` | Test package init |
| `tests/libs/test_errors.py` | Merged error hierarchy tests — libs base + call_bot domain (25 tests) |
| `tests/libs/common/__init__.py` | Test package init |
| `tests/libs/common/test_schedule_delete.py` | Tests for moved schedule_delete (3 tests) |
| `tests/libs/common/test_message_tracker.py` | Merged message tracker tests — bulk + named (14 tests) |
| `tests/libs/test_lifecycle.py` | Tests for moved lifecycle (7 tests) |
| `tests/libs/test_logging_config.py` | Tests for moved logging_config + new noisy_loggers param (14 tests) |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/errors.py` | Removed `CallBotError`, `UserError`, `InfraError` class definitions. Imports from `libs.errors`, `CallBotError = BaseAppError` alias. `__all__` for re-exports |
| `libs/ocr/errors.py` | `from call_bot.errors` → `from libs.errors` (fixes cyclic dep) |
| `libs/middleware/content_filter.py` | `from call_bot.common.schedule_delete` → `from libs.common.schedule_delete` |
| `call_bot/features/topic/middleware/topic_access.py` | Same schedule_delete import update |
| 9 handler files in `call_bot/features/topic/handlers/` | `from call_bot.features.topic.services.message_tracker` → `from libs.common.message_tracker` |
| `main.py` | `from call_bot.lifecycle` → `from libs.lifecycle`; `from call_bot.logging_config` → `from libs.logging_config` |
| `call_bot/prod/hooks.py` | `from call_bot.lifecycle` → `from libs.lifecycle` |
| `call_bot/dev/hooks.py` | `from call_bot.lifecycle` → `from libs.lifecycle` |
| `.claude/rules/error-handling.md` | Updated hierarchy diagram: `BaseAppError` at root with file locations |
| `.claude/rules/project-structure.md` | Added `libs/errors.py`, `libs/common/`, `libs/lifecycle.py`, `libs/logging_config.py`; removed old paths |
| `.claude/rules/development-plan.md` | Phase 38 done, current → 39 |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/common/schedule_delete.py` | Moved to `libs/common/` |
| `call_bot/features/topic/services/message_tracker.py` | Moved to `libs/common/` |
| `call_bot/features/topic/services/__init__.py` | Directory became empty |
| `call_bot/lifecycle.py` | Moved to `libs/` |
| `call_bot/logging_config.py` | Moved to `libs/` |
| `tests/test_errors.py` | Merged into `tests/libs/test_errors.py` |
| `tests/common/test_schedule_delete.py` | Moved to `tests/libs/common/` |
| `tests/features/topic/test_message_tracker.py` | Merged into `tests/libs/common/test_message_tracker.py` |
| `tests/features/topic/services/test_message_tracker.py` | Merged into `tests/libs/common/test_message_tracker.py` |
| `tests/test_lifecycle.py` | Moved to `tests/libs/` |
| `tests/test_logging_config.py` | Moved to `tests/libs/` |
### How It Works
**A. Error hierarchy extraction:**
- `libs/errors.py` defines `BaseAppError` → `UserError` / `InfraError` (zero domain knowledge)
- `call_bot/errors.py` creates `CallBotError = BaseAppError` alias for backward compat — all 24 files importing from `call_bot.errors` continue to work unchanged
- `libs/ocr/errors.py` now imports from `libs.errors` instead of `call_bot.errors` — fixes the cyclic `libs → call_bot → libs` dependency
**B. Utility moves (verbatim):**
- `schedule_delete`, `message_tracker`, `lifecycle`, `logging_config` — pure moves with zero code changes (except `lifecycle.py`: `Settings` → `Any` to break `libs → call_bot` dep, and `logging_config.py`: added `noisy_loggers` param)
- All import references updated across 14 source files
**C. Test consolidation:**
- Two `test_message_tracker.py` files (bulk + named, 7+6=13 tests) merged into one (14 tests — shared fixture)
- `test_errors.py` expanded with `BaseAppError`/alias tests (25 total)
### Rules Updated
- `error-handling.md` — hierarchy diagram with file locations, `CallBotError = BaseAppError` note
- `project-structure.md` — libs/ section expanded, old paths removed
- `development-plan.md` — Phase 38 done, current → 39
### Test Results
- **944 tests pass** (1 new test: `test_custom_noisy_loggers_suppressed`)
- Ruff clean, mypy clean
- Manual mutation analysis: 3 mutants on `noisy_loggers` param, all killed
- Radon: all new libs files grade A
- Commit: 7be2bb0

## Phase 39: Models + Repos Extraction to libs/ (67a2019)
**Date:** 2026-03-17
**Goal:** Extract `Manager`, `ManagerRole`, `ManagerRepository`, and 6 Manager ISP protocols from `call_bot/` to `libs/` for monorepo sharing between `call_bot/` and future `visa_bot/`.
### Created Files
| File | Purpose |
|------|---------|
| `libs/models/__init__.py` | Re-exports `Manager`, `ManagerRole` |
| `libs/models/enums.py` | `ManagerRole(StrEnum)` — shared roles for all bots |
| `libs/models/manager.py` | `Manager(BaseModel, frozen)` — shared manager model |
| `libs/repositories/__init__.py` | Package init |
| `libs/repositories/protocols.py` | 6 Manager ISP protocols: `ManagerAuthChecker`, `ManagerRoleReader`, `ManagerListReader`, `ManagerActiveWriter`, `ManagerBulkWriter`, `ManagerBulkDeleter` |
| `libs/repositories/manager_repo.py` | `ManagerRepository(AsyncClient)` — Supabase wrapper for `public.managers` |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/models/manager.py` | Moved to `libs/models/manager.py` — no re-export, all imports updated directly |
| `call_bot/repositories/manager_repo.py` | Moved to `libs/repositories/manager_repo.py` — no re-export |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/models/enums.py` | Removed `ManagerRole` class — now only contains `BloodType`, `City`, `CesareanCount` (call_bot-specific) |
| `call_bot/repositories/protocols.py` | Removed 6 Manager protocols — now only contains 5 Contact protocols |
| `call_bot/services/dev_load.py` | Split import: `ContactBulkDeleter` from `call_bot`, `ManagerBulkDeleter`/`ManagerBulkWriter` from `libs` |
| `call_bot/providers/manager.py` | Updated imports to `libs.repositories` |
| `call_bot/providers/dev_load.py` | Updated `ManagerRepository` import to `libs.repositories` |
| 7 production files | Updated `ManagerRole`/`Manager`/protocol imports from `call_bot.*` → `libs.*` |
| 16 test files | Updated all Manager-related imports to `libs.*` |
| `.claude/rules/project-structure.md` | Added `libs/models/`, `libs/repositories/` sections. Updated `call_bot/models/`, `call_bot/repositories/` to reflect removals |
| `.claude/rules/architecture.md` | Rule #9: Manager protocols canonical in `libs/`, Contact protocols in `call_bot/` |
### Design Decisions
- **No re-exports** — all imports point directly to `libs.*`. User preference for clean dependency direction over backward compat safety net
- **Contact stays in call_bot** — domain-specific (`CesareanCount`, `BloodType`, `call_bot` schema). Only Manager is shared (`public.managers` table)
- **Zero `libs → call_bot` violations** — verified with `grep -r "from call_bot" libs/` = 0 results
### Test Results
- **944 tests pass** (0 new — pure refactoring)
- Ruff clean (only pre-existing E402 in DB test files), mypy clean
- Commit: 67a2019

## Phase 40: Config Extraction to libs/ (Phase 40)
**Date:** 2026-03-18
**Goal:** Move `call_bot/config.py` → `libs/config.py`. Introduce nested `CallBotConfig(BaseModel, frozen=True)` inside `Settings(BaseSettings)` with `env_nested_delimiter="__"`. Update `.env`, `.env.test`, all imports, all tests.
### Created Files
| File | Purpose |
|------|---------|
| `libs/config.py` | `CallBotConfig(BaseModel, frozen=True)` — call-bot domain settings (topic IDs, Unitalk, OCR, ngrok, dev seeds). `Settings(BaseSettings)` — shared settings (bot_token, supabase, redis) + `call: CallBotConfig` nested. `env_nested_delimiter="__"` parses `CALL__*` env vars into nested config. `_check_prod_required()` model_validator checks `redis_url`, `call.unitalk_api_token`, `call.unitalk_webhook_secret` in production. `get_settings()` with `@lru_cache` + `ENV=test` support |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/config.py` | Moved to `libs/config.py` — no re-export, all imports updated directly |
### Changed Files — Source (18 files)
| File | What changed |
|------|-------------|
| `main.py` | Import: `libs.config.get_settings`. Field access: `settings.unitalk_webhook_secret` → `settings.call.unitalk_webhook_secret`, `settings.ngrok_auth_token` → `settings.call.ngrok_auth_token`, `settings.webhook_port` → `settings.call.webhook_port`, `settings.ngrok_domain` → `settings.call.ngrok_domain` |
| `call_bot/common/notify_error.py` | Import: `libs.config.Settings`. Field access: `settings.owner_group_id` → `settings.call.topic_group_id`, `settings.error_topic_id` → `settings.call.error_topic_id` |
| `call_bot/providers/unitalk.py` | Import: `libs.config.Settings`. Field access: `settings.unitalk_api_url` → `settings.call.unitalk_api_url`, `settings.unitalk_api_token` → `settings.call.unitalk_api_token` |
| `call_bot/providers/ocr.py` | Import: `libs.config.Settings`. Field access: `settings.aws_textract_*` → `settings.call.aws_textract_*`, `settings.gemini_api_key` → `settings.call.gemini_api_key` |
| `call_bot/features/topic/middleware/topic_access.py` | Import: `libs.config.get_settings`. Field access: `settings.owner_group_id` → `settings.call.topic_group_id`, `settings.owner_thread_id` → `settings.call.topic_thread_id` |
| `call_bot/features/topic/provide_menu.py` | Import: `libs.config.get_settings`. Same field renames as topic_access |
| `call_bot/features/trainee/dialog/windows/contact_card_actions.py` | Import: `libs.config.Settings`. Field access: `settings.sip_line` → `settings.call.sip_line` |
| `call_bot/services/dev_load.py` | Import (TYPE_CHECKING): `libs.config.Settings`. Field access: `settings.owner_telegram_id` → `settings.call.owner_telegram_id`, `settings.trainee_telegram_id` → `settings.call.trainee_telegram_id` |
| `call_bot/prod/hooks.py` | Import: `libs.config.Settings`. Field access: `settings.owner_group_id` → `settings.call.topic_group_id` |
| `call_bot/providers/{infra,webhook,storage,call_poller}.py` | Import only: `libs.config.Settings` (no field access changes — use top-level fields) |
| `call_bot/{middleware/error_handler,services/call_poller,webhook/server,webhook/unitalk,dev/hooks}.py` | Import only: `libs.config.Settings` |
| `.env` | All call-bot vars renamed with `CALL__` prefix: `OWNER_GROUP_ID` → `CALL__TOPIC_GROUP_ID`, `UNITALK_API_TOKEN` → `CALL__UNITALK_API_TOKEN`, etc. |
| `.env.test` | Same `CALL__` prefix renaming |
### Changed Files — Tests (16 files)
| File | What changed |
|------|-------------|
| `tests/conftest.py` | Import: `libs.config` |
| `tests/test_config.py` | Full rewrite: import `CallBotConfig`. Env vars renamed (`CALL__*`). Assertions use `settings.call.*`. New test: `test_nested_call_config_defaults` (verifies `CallBotConfig()` defaults). New test: `test_prod_rejects_empty_webhook_secret` |
| `tests/middleware/test_error_handler.py` | `Settings(...)` constructors use `call=CallBotConfig(...)` for domain fields. Explicit `call=CallBotConfig()` where no domain fields needed (prevents env leakage) |
| `tests/common/test_notify_error.py` | `_make_settings()` uses `call=CallBotConfig(topic_group_id=..., error_topic_id=...)` |
| `tests/webhook/test_unitalk_handler.py` | `_make_settings()` uses `call=CallBotConfig(topic_group_id=-100, error_topic_id=1)` |
| `tests/webhook/test_server.py` | `_make_settings()` uses explicit `call=CallBotConfig()` |
| `tests/scenarios/test_manager_flow.py` | `MockHolder.settings` uses `call=CallBotConfig(sip_line="10884")`. `sip_line=None` test updated |
| `tests/services/test_call_poller.py` | MagicMock: `settings.call.topic_group_id`, `settings.call.error_topic_id` |
| `tests/prod/test_hooks.py` | MagicMock: `settings.call.topic_group_id` |
| `tests/{features/topic/test_handlers,test_integration_smoke,scenarios/test_topic_flow,features/topic/handlers/test_managers}.py` | `_settings.owner_group_id` → `_settings.call.topic_group_id`, `_settings.owner_thread_id` → `_settings.call.topic_thread_id` |
| `tests/features/topic/{test_provide_menu,test_topic_access}.py` | MagicMock field access updated |
| `tests/providers/{test_infra_provider,test_unitalk_provider}.py` | Import updated, removed unnecessary `owner_group_id`/`owner_thread_id` from Settings constructor |
### Field Renaming
| Old (flat) | New (nested) | Env var |
|---|---|---|
| `settings.owner_group_id` | `settings.call.topic_group_id` | `CALL__TOPIC_GROUP_ID` |
| `settings.owner_thread_id` | `settings.call.topic_thread_id` | `CALL__TOPIC_THREAD_ID` |
| `settings.error_topic_id` | `settings.call.error_topic_id` | `CALL__ERROR_TOPIC_ID` |
| `settings.unitalk_*` | `settings.call.unitalk_*` | `CALL__UNITALK_*` |
| `settings.sip_line` | `settings.call.sip_line` | `CALL__SIP_LINE` |
| `settings.webhook_port` | `settings.call.webhook_port` | `CALL__WEBHOOK_PORT` |
| `settings.ngrok_*` | `settings.call.ngrok_*` | `CALL__NGROK_*` |
| `settings.owner_telegram_id` | `settings.call.owner_telegram_id` | `CALL__OWNER_TELEGRAM_ID` |
| `settings.trainee_telegram_id` | `settings.call.trainee_telegram_id` | `CALL__TRAINEE_TELEGRAM_ID` |
| `settings.gemini_api_key` | `settings.call.gemini_api_key` | `CALL__GEMINI_API_KEY` |
| `settings.aws_textract_*` | `settings.call.aws_textract_*` | `CALL__AWS_TEXTRACT_*` |
### Bugs Found and Fixed
- **Env leakage in tests**: `conftest.py` loads `.env.test` via `load_dotenv()`, setting `CALL__*` vars in process env. Tests constructing `Settings(...)` without explicit `call=CallBotConfig()` would pick up env values instead of defaults. Fixed by passing `call=CallBotConfig()` explicitly in tests that expect no domain config
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Added `libs/config.py`, removed `call_bot/config.py` |
| `.claude/rules/main.md` | Updated `get_settings()` reference to `libs.config.get_settings()` |
| `.claude/rules/development-plan.md` | Marked Phase 40 done, set current to Phase 41 |
### Test Results
- **945 tests pass** (2 new: `test_nested_call_config_defaults`, `test_prod_rejects_empty_webhook_secret`)
- Ruff clean, mypy clean on all changed files
- Manual mutation analysis: all 7 mutations killed

## Phase 41: Providers Extraction to libs/ (eb7f6b3)
**Date:** 2026-03-19
**Goal:** Move `InfraProvider` and `ManagerProvider` from `call_bot/providers/` to `libs/providers/`. Add shared Redis provider to `InfraProvider`. Update `WebhookProvider` to inject Redis from libs instead of creating its own. Update `main.py` container assembly to use both `get_libs_providers()` + `get_all_providers()`.
### Created Files
| File | Purpose |
|------|---------|
| `libs/providers/__init__.py` | `get_libs_providers() -> list[Provider]` — explicit list returning `[InfraProvider(), ManagerProvider()]`. No auto-discovery (only 2 providers — clear API contract) |
| `libs/providers/infra.py` | `InfraProvider(Provider)` — APP scope: `get_settings() -> Settings`, `get_supabase(settings) -> AsyncIterable[AsyncClient]`, `bot(settings) -> Bot`, `redis(settings) -> AsyncIterable[Redis]`. Redis uses `decode_responses=True` (matches previous WebhookProvider behavior) |
| `libs/providers/manager.py` | `ManagerProvider(Provider)` — REQUEST scope: `manager_repo(client) -> AnyOf[ManagerRepository, ManagerAuthChecker, ManagerRoleReader, ManagerListReader, ManagerActiveWriter, ManagerBulkWriter, ManagerBulkDeleter]`. Verbatim move from `call_bot/providers/manager.py` |
| `tests/libs/providers/__init__.py` | Test package init |
| `tests/libs/providers/test_libs_providers.py` | 4 tests: `test_returns_list` (exactly 2), `test_all_are_provider_instances`, `test_contains_expected_types` (exact order), `test_returns_fresh_instances` |
### Deleted Files
| File | Reason |
|------|--------|
| `call_bot/providers/infra.py` | Moved to `libs/providers/infra.py` — no re-export |
| `call_bot/providers/manager.py` | Moved to `libs/providers/manager.py` — no re-export |
### Changed Files
| File | What changed |
|------|-------------|
| `call_bot/providers/webhook.py` | Removed `redis_client()` method and `Settings` import — Redis now injected from `libs.providers.infra.InfraProvider`. Only `result_store(redis)` method remains |
| `main.py` | Added `from libs.providers import get_libs_providers`. Container assembly: `make_async_container(*get_all_providers())` → `make_async_container(*get_libs_providers(), *get_all_providers())` |
| `tests/providers/test_infra_provider.py` | Import: `call_bot.providers.infra` → `libs.providers.infra`. Added 2 new tests: `test_provides_bot`, `test_provides_redis_client` |
| `tests/providers/test_manager_provider.py` | Import: `call_bot.providers.manager` → `libs.providers.manager` |
| `tests/providers/test_providers.py` | Removed `InfraProvider`/`ManagerProvider` from `test_contains_expected_provider_types` expected set. All `TestProviderResolution` tests: `make_async_container(*get_all_providers())` → `make_async_container(*get_libs_providers(), *get_all_providers())`. `test_returns_list` assertion: `len >= 5` → `len >= 7` |
| `.claude/rules/dependency-injection.md` | Rule #6: updated to describe two-level provider assembly (`libs/providers/` + `call_bot/providers/`) |
| `.claude/rules/project-structure.md` | Added `libs/providers/` section (3 files). Removed `infra.py` and `manager.py` from `call_bot/providers/`. Updated `webhook.py` description |
### How It Works
**DI chain:** `libs InfraProvider` provides Settings, Supabase, Bot, Redis (APP scope) → consumed by both `libs ManagerProvider` (REQUEST scope, needs Supabase) and all `call_bot` providers (webhook needs Redis, unitalk needs Settings, etc.).
**Container assembly in main.py:**
```python
container = make_async_container(*get_libs_providers(), *get_all_providers())
```
Libs providers listed first — infrastructure available before domain providers resolve.
**Auto-discovery unchanged:** `call_bot/providers/__init__.py` still uses `pkgutil.iter_modules()` to scan its directory. After deleting `infra.py` and `manager.py`, they're simply not found — no code changes to discovery logic.
**Redis consolidation:** Previously `WebhookProvider` created its own Redis client. Now a single Redis instance from `InfraProvider` is shared. `StorageProvider` still creates its own `RedisStorage` internally (aiogram-specific key builder) — no type conflict.
### Rules Updated
| File | Change |
|------|--------|
| `.claude/rules/dependency-injection.md` | Rule #6: two-level provider assembly with `get_libs_providers()` + `get_all_providers()` |
| `.claude/rules/project-structure.md` | Added `libs/providers/`, updated `call_bot/providers/` |
### Test Results
- **952 tests pass** (7 new: 2 infra + 4 libs_providers + 1 pre-existing count change)
- Ruff clean, mypy clean
- Radon average A (1.92), bandit clean (0 medium/high)
- Manual mutation analysis: 6 mutations considered, all meaningful ones caught
- Zero `libs → call_bot` violations verified
- Commit: eb7f6b3
