# Phase 56: Remove Retry + Lifecycle Hooks Refactoring
Two independent refactors in one phase. No new features, only deletions and simplifications.
## Part A: Remove Retry (один звонок — без перезвона)
One call per contact. No retry button, no retry counter. BUSY/NOANSWER/FAIL = done, move to next.
### A1. Model — delete `retry_count` field
**File:** `call_bot/models/call_state.py`
- Delete field `retry_count: int = 0` from `ContactState`
- Delete `retry_count` from docstring
### A2. Redis — delete `prepare_retry`, strip `retry_count`
**File:** `call_bot/repositories/redis_call_state.py`
- Delete method `prepare_retry()` entirely (lines 237–256)
- In `set_calling()`: remove `"retry_count": existing.get("retry_count", 0)` line — don't store `retry_count` at all
- In `set_result()`: same — remove `retry_count` from data dict
- In `set_error()`: same
- In `get_state()`: remove `retry_count=data.get("retry_count", 0)` from ContactState constructor
- In `get_batch_states()`: same
- Note: existing Redis data with `retry_count` field is harmless — JSON deserialization ignores unknown keys since we construct ContactState explicitly
### A3. Templates — delete retry texts, shorten result messages
**File:** `call_bot/features/trainee/templates/contact_card.py`
- Delete `btn_retry_call()` method
- Delete `call_result_exhausted()` method
- Shorten `call_result_busy()`: "📞 Абонент занят" / "📞 Abonent band"
- Shorten `call_result_no_answer()`: "📵 Абонент не ответил" / "📵 Abonent javob bermadi"
- Shorten `call_result_fail()`: "📵 Соединение не удалось" / "📵 Ulanish amalga oshmadi"
**File:** `call_bot/features/trainee/templates/batch_list.py`
- Simplify `status_icon()`: remove `retry_count` parameter. NOANSWER/BUSY/FAIL always return 📵 (not 🔄). Remove docstring lines about retry
### A4. Render — remove all retry logic
**File:** `call_bot/features/trainee/render.py`
- Delete constants `_RETRYABLE_STATES`, `_MAX_RETRIES`
- In `CardFlags` TypedDict: delete `show_retry: bool`
- In `format_card_text()`:
  - Remove the retry-exhausted branch (`if state.result in _RETRYABLE_STATES and state.retry_count >= _MAX_RETRIES`)
  - Remove `show_retry` flag computation
  - Result states (BUSY/NOANSWER/FAIL/ANSWER) all just show `call_result_text()` — no special exhausted path
- In `build_card_keyboard()`: delete the `if flags.get("show_retry")` block (3 lines)
- In `_is_processed()`: simplify — any non-None result = processed. Remove retry_count check. Keep WRONG_PHONE check
  ```python
  def _is_processed(state: ContactState) -> bool:
      if state.before_call_error == CallError.WRONG_PHONE:
          return True
      return state.result is not None
  ```
- In `contact_button_style()`: simplify — ANSWER=success, any other result=danger, WRONG_PHONE=danger, else primary
  ```python
  def contact_button_style(state: ContactState) -> str:
      if state.result is not None:
          return "success" if state.result == CallResult.ANSWER else "danger"
      if state.before_call_error == CallError.WRONG_PHONE:
          return "danger"
      return "primary"
  ```
### A5. Handler — delete `on_retry`, strip `retry_count` from `on_call`
**File:** `call_bot/features/trainee/handlers/card.py`
- Delete entire `on_retry()` handler (lines 161–225)
- In `on_call()`:
  - Error branch (line 129–132): `ContactState(before_call_error=error)` — remove `retry_count=data.call_state.retry_count`
  - Calling branch (line 146–150): `ContactState(started_at=now, phone=phone)` — remove `retry_count=data.call_state.retry_count`
### A6. Callbacks — update docstring
**File:** `call_bot/features/trainee/callbacks.py`
- Change docstring from `Actions: understood, contact, call, retry, back, new_batch` to `Actions: understood, contact, call, back, new_batch`
## Part B: Lifecycle Hooks Refactoring
### B1. Menu hooks — `register_menu_hooks()` in provide_menu.py
**File:** `libs/common/provide_menu.py`
- Add function `register_menu_hooks(router, *, group_id, thread_id, header, keyboard, log_prefix)`:
  - Encapsulates `menu_msg_id: int | None = None` as local variable
  - Registers `@router.startup()` that calls existing `provide_menu()` with nonlocal
  - Registers `@router.shutdown()` that calls existing `delete_menu()`
  - Add startup log: `logger.info(f"{log_prefix}_topic_startup_complete", menu_msg_id=menu_msg_id)`
- Keep `provide_menu()` and `delete_menu()` as public functions (used by `register_menu_hooks` internally, may be useful standalone)
### B2. Call topic — use `register_menu_hooks`
**File:** `call_bot/features/topic/__init__.py`
- Replace lines 79–102 (lifecycle block) with:
  ```python
  register_menu_hooks(
      router,
      group_id=settings.call.topic_group_id,
      thread_id=settings.call.topic_thread_id,
      header=MenuTemplates.menu_header(),
      keyboard=build_menu_keyboard(),
      log_prefix="call",
  )
  ```
- Update import: add `register_menu_hooks`, remove `delete_menu`, `provide_menu`
- Delete `menu_msg_id` variable, `on_startup`, `on_shutdown` functions
### B3. Visa topic — use `register_menu_hooks`
**File:** `visa_bot/features/topic/__init__.py`
- Replace lines 47–69 (lifecycle block) with:
  ```python
  register_menu_hooks(
      router,
      group_id=settings.visa.topic_group_id,
      thread_id=settings.visa.topic_thread_id,
      header=MenuTemplates.header(),
      keyboard=build_menu_keyboard(),
      log_prefix="visa",
  )
  ```
- Update import: add `register_menu_hooks`, remove `delete_menu`, `provide_menu`
### B4. Dev hooks — split into two functions
**File:** `call_bot/dev_hooks.py`
- Delete `register_dev_hooks()` entirely
- Add `register_redis_hook_globally(dp, storage)`:
  - `@dp.startup()` → `storage.redis.flushdb()` + log
  - `@dp.shutdown()` → `storage.redis.flushdb()` + log (with try/except)
- Add `register_seeds_hook_handler(router, settings)`:
  - Builds seeds from `build_manager_seeds(settings)`
  - `@router.startup()` → resolve `DevLoadService` from `kwargs["dispatcher"]["dishka_container"]`, seed managers
  - `@router.shutdown()` → resolve `DevLoadService`, cleanup (with try/except)
- Update imports, remove unused ones
### B5. main.py — use `register_redis_hook_globally`
**File:** `main.py`
- Replace:
  ```python
  if settings.debug:
      from call_bot.dev_hooks import register_dev_hooks
      register_dev_hooks(dp, storage, container, settings)
  ```
  With:
  ```python
  if settings.debug:
      from call_bot.dev_hooks import register_redis_hook_globally
      register_redis_hook_globally(dp, storage)
  ```
### B6. Trainee setup — use `register_seeds_hook_handler`
**File:** `call_bot/features/trainee/__init__.py`
- In `setup()`, before `return router`, add:
  ```python
  if settings.debug:
      from call_bot.dev_hooks import register_seeds_hook_handler
      register_seeds_hook_handler(router, settings)
  ```
- `setup()` needs `settings` — currently calls no settings. Options:
  - Import `get_settings()` from `libs.config` (same pattern as topic `setup()`)
  - Or pass `settings` as parameter
  - Use `get_settings()` — consistent with topic pattern
## Part C: Tests
### C1. Retry test cleanup
**Files to update:**
- `tests/call_bot/models/test_call_state.py` — delete `test_with_retry`, remove `retry_count` from equality test
- `tests/call_bot/repositories/test_redis_call_state.py` — delete `TestPrepareRetry` class, remove `test_preserves_retry_count` from SetCalling/SetResult/SetError, remove `test_prepare_retry_preserves_lang`
- `tests/call_bot/features/trainee/test_render.py` — update `contact_button_style` tests (remove retry_available/exhausted distinction), update `format_card_text` tests (remove `show_retry`, retry_exhausted), simplify `_is_processed` tests
- `tests/call_bot/features/trainee/test_templates.py` — update `status_icon` tests: remove `retry_count` param, NOANSWER/BUSY/FAIL always → 📵
- `tests/call_bot/templates/test_manager_templates.py` — update all `status_icon` tests: remove `retry_count`, delete `btn_retry_call` test
- `tests/call_bot/features/trainee/test_batch_handlers.py` — remove `retry_count=1` from ContactState constructions
- `tests/call_bot/features/test_call_result.py` — update module docstring (remove "retry" reference)
- `tests/call_bot/scenarios/test_manager_flow.py` — update comments about retry in SIP error and WRONG_PHONE scenarios
### C2. Lifecycle hooks test updates
**Files to update:**
- `tests/call_bot/test_dev_hooks.py` — rewrite for two functions: `test_register_redis_hook_globally` (flush), `test_register_seeds_hook_handler` (seed/cleanup)
- `tests/call_bot/features/topic/test_lifecycle.py` — update to test via `register_menu_hooks`
- `tests/libs/common/test_provide_menu.py` — add tests for `register_menu_hooks()`
## Part D: Rules Updates
After all code changes:
- `handlers.md` — remove mention of `on_retry` handler
- `project-structure.md`:
  - `card.py` description: remove "on_retry" from comment
  - `provide_menu.py` description: add `register_menu_hooks()`
  - `dev_hooks.py` description: `register_redis_hook_globally` + `register_seeds_hook_handler`
  - `trainee/__init__.py`: add dev hooks note
- `main.md` — update dev hooks section: `register_redis_hook_globally(dp, storage)`, remove `container` and `settings` from dev hooks args
## Execution Order
Phase is pure refactoring (deletions + simplifications). No TDD needed — existing tests are updated, not new tests for new features.
1. **A1–A6** — Remove retry (model → redis → templates → render → handler → callbacks). Bottom-up: model first, UI last
2. **B1–B6** — Lifecycle hooks (provide_menu → topic setups → dev_hooks → main → trainee)
3. **C1–C2** — Update all tests
4. **D** — Update rules
5. `/lint` → `/test` → `/test-quality` → `/audit` → `/commit` → `/progress`
