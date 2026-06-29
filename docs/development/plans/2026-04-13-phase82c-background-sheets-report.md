# Phase 82c: Background Sheets Report in Disposition Handler

## Goal
Move `sheets_reporter.report()` from blocking `await` in `on_disposition` handler to background `create_task()`. Handler responds instantly (~0ms instead of ~500ms+). Errors handled in background done callback. Remove `@flags.callback_answer(pre=False)` — no longer needed.

## Context
**Current flow** (`disposition.py:93-104`):
```
on_disposition → await card_fetcher → await apply_disposition → await sheets_reporter.report() → fire_and_forget_render
```
`report()` does: DB query (manager lookup ~5ms) → row building (sync) → schedule_task (Sheets API). The `await` blocks handler return for ~500ms+ (DB + row build + task scheduling).

**After Phase 82c**:
```
on_disposition → await card_fetcher → await apply_disposition → create_task(report) → fire_and_forget_render
```
Handler returns instantly. Report runs in background.

## Key Design Decisions

### 1. Dishka REQUEST scope safety
`SheetsReportService` is REQUEST-scoped (non-yield provider). When handler returns, Dishka closes REQUEST scope but does NOT clean up non-yield objects. The service and its deps survive via Python reference counting (background task → reporter → repo → Pool). All APP-scoped deps (Pool, GoogleSheetsClient, Settings) stay alive. **Safe.**

### 2. ContextVar propagation
`create_task()` copies current context automatically (Python docs, async.md #6). `_lang_var` (set by LangMiddleware) propagates to background task. Row building uses `_t(ru, uz)`, `_city_display()`, `_blood_type_display()` — all use `_lang_var`. **Works without changes.**

### 3. NoEmailError — no popup, log only
Currently: handler catches `NoEmailError` → sets `callback_answer.text` (popup) → `logger.error()`.
After: `NoEmailError` raised in background → caught in done callback → `logger.error()` → TelegramErrorHandler → error topic. No popup to user. Acceptable: user still sees disposition applied + card re-rendered. Manager sees error in topic.

### 4. ContactNotFoundError — silent early return
Currently: sets `callback_answer.text` (popup). After: `CallbackAnswerMiddleware(pre=True)` auto-answers empty. Handler returns early. User sees button loading disappear, card unchanged. Rare edge case (contact deleted between button press and handler).

### 5. Duplicate disposition_selected log
Handler logs `disposition_selected` at line 79. Service also logs `disposition_selected` in `apply_disposition()`. Remove handler duplicate — service is the right place (business logic layer, per logging.md #3 "log at boundaries").

## Files Changed

| File | Change |
|------|--------|
| `call_bot/features/trainee/handlers/disposition.py` | Background task, remove flags, clean imports |
| `tests/call_bot/features/trainee/test_disposition_handler.py` | Add background callback tests, update existing |
| `docs/call/trainee/sheets-sync.md` | Remove popup mention for NoEmailError |

## Tasks

### Task 1: TDD — `_on_report_done` callback + `_pending_reports` set
**Tests first** (`test_disposition_handler.py`):
- `test_on_report_done_discards_task_from_set` — task removed after completion
- `test_on_report_done_logs_no_email_error` — NoEmailError → `logger.error("sheets_no_email")`, no traceback
- `test_on_report_done_logs_unexpected_error` — other exception → `logger.error("background_report_failed", exc_info=exc)`
- `test_on_report_done_ignores_cancelled` — cancelled task → no log

**Implement** (`disposition.py`):
```python
_pending_reports: set[asyncio.Task[None]] = set()

def _on_report_done(task: asyncio.Task[None]) -> None:
    _pending_reports.discard(task)
    if task.cancelled():
        return
    exc = task.exception()
    if exc is None:
        return
    if isinstance(exc, NoEmailError):
        logger.error("sheets_no_email", task_name=task.get_name())
    else:
        logger.error("background_report_failed", task_name=task.get_name(), exc_info=exc)
```

**Run tests**: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -x`

### Task 2: Refactor handler — background report + remove flags
**Implement** (`disposition.py`):
1. Remove `@flags.callback_answer(pre=False)` decorator
2. Remove `callback_answer: CallbackAnswer` parameter
3. Change `ContactNotFoundError` → return early (no `callback_answer.text`)
4. Remove `try/except NoEmailError` block
5. Replace `await sheets_reporter.report(...)` with:
   ```python
   task = asyncio.create_task(
       sheets_reporter.report(...),
       name=f"report-{telegram_id}",
   )
   _pending_reports.add(task)
   task.add_done_callback(_on_report_done)
   ```
6. Remove duplicate `logger.info("disposition_selected", ...)` (line 79-84)
7. Clean imports: remove `flags`, `CallbackAnswer`, `NoEmailError`

**Run tests**: `pytest tests/call_bot/features/trainee/ -x`
**Run full call_bot suite**: `pytest tests/call_bot/ tests/libs/ -x`

### Task 3: Update spec
**Update** `docs/call/trainee/sheets-sync.md`:
- Section "Email девушки не заполнен" step 3: remove "Popup" — now error goes to topic only
- Update to: "Error в топик менеджеру (без popup девушке)"

## Post-work
1. `/lint`
2. `/test-quality`
3. `/audit`
4. `/pr-review-toolkit:review-pr`
5. `/commit`
6. `/progress`
