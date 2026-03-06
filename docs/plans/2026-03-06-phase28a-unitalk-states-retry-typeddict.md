# Phase 28.A — Fix Unitalk States + Retry Logic + TypedDict

**Date:** 2026-03-06
**Goal:** Fix wrong Unitalk state names to match real API, reduce retry limit from 2 to 1, define "processed" = final state only, add TypedDicts for getter return contracts.

## Pre-flight Checklist
- [x] Read `python-design-patterns` skill — no new abstractions needed, changes are local
- [x] Read `python-performance` skill — no new data structures, frozenset already used for state lookup
- [x] Read `supabase-postgres-best-practices` skill — no DB changes in this phase

## Current State Analysis

**Problem 1: Wrong Unitalk state names**
- Code uses: `NO_ANSWER`, `CANCEL`
- Unitalk API actually sends: `NOANSWER`, `FAIL`
- Webhook passes raw `payload.call.state` (no mapping) → states never match `_RETRYABLE_STATES`
- Result: retry button NEVER shows for NOANSWER/FAIL contacts

**Problem 2: Retry limit too high**
- `_MAX_RETRIES = 2` → trainee can call 3 times total (initial + 2 retries)
- Business requirement: max 1 retry (initial + 1 retry = 2 calls total)

**Problem 3: "Processed" count wrong**
- Current: `sum(1 for e in batch if e["unitalk_state"] is not None)` — counts ANY state as processed
- Problem: after first failed call (retry_count=0), contact counts as processed but hasn't exhausted retries
- Required: processed = ANSWER, WRONG_PHONE, unknown, or retryable with retry_count >= 1

**Problem 4: Status icons don't reflect retry state**
- Current `status_icon(unitalk_state)` doesn't accept `retry_count`
- Can't distinguish "needs retry" (🔄) from "retry exhausted" (📵)

**Problem 5: No TypedDict for getter returns**
- Getters return `dict[str, object]` — no compile-time key checking
- Widget `when="key"` mismatches caught only at runtime

**Problem 6: Upload tracker bug**
- `on_csv_received`: non-`.csv` file → error response WITHOUT `tracker.track(message.message_id)`
- Result: user's file message not tracked → not deleted by "Clear" command

## Tasks

### Task 1: Fix Unitalk state names in production code
**Files:** `contact_card.py`, `templates.py`

**contact_card.py:33:**
```python
# Before:
_RETRYABLE_STATES = frozenset({"BUSY", "NO_ANSWER", "CANCEL"})
# After:
_RETRYABLE_STATES = frozenset({"BUSY", "NOANSWER", "FAIL"})
```

**templates.py:233-243** — `call_result_text()`:
```python
# Before:
if unitalk_state == "NO_ANSWER":
    return ManagerTemplates.call_result_no_answer()
if unitalk_state == "CANCEL":
    return ManagerTemplates.call_result_cancel()
# After:
if unitalk_state == "NOANSWER":
    return ManagerTemplates.call_result_no_answer()
if unitalk_state == "FAIL":
    return ManagerTemplates.call_result_fail()
```

**templates.py:216-223** — rename method `call_result_cancel()` → `call_result_fail()`:
```python
@staticmethod
def call_result_fail() -> str:
    return _t(
        ru="📵 Соединение не удалось, можете перезвонить",
        uz="📵 Ulanish amalga oshmadi, qayta qo'ng'iroq qilishingiz mumkin",
    )
```
Text change: "Звонок прервался" → "Соединение не удалось" (matches FAIL semantics).

**templates.py:268** — `status_icon()`: `BUSY` no longer means "reached" → remove from ANSWER group:
```python
# Before:
if unitalk_state in ("ANSWER", "BUSY"):
    return "✅"
# After:
if unitalk_state == "ANSWER":
    return "✅"
```
This is needed because `status_icon()` will be replaced in Task 3 with retry-aware logic. But if for some reason Task 3 is deferred, BUSY should still not show ✅ — BUSY means the call didn't connect.

### Task 2: Change retry limit to 1
**File:** `contact_card.py:34`

```python
# Before:
_MAX_RETRIES = 2
# After:
_MAX_RETRIES = 1
```

**File:** `types.py:11` — update comment:
```python
retry_count: NotRequired[int]  # default 0, max 1
```

### Task 3: Retry-aware status_icon and processed count
**File:** `templates.py:264-270` — `status_icon()` signature change:

```python
@staticmethod
def status_icon(unitalk_state: str | None, *, retry_count: int = 0) -> str:
    """Map unitalk_state + retry_count to status emoji.

    ⬜ — not called yet (unitalk_state is None)
    ✅ — reached (ANSWER)
    🔄 — needs retry (NOANSWER/BUSY/FAIL, retry_count=0)
    📵 — not reached, limit exhausted (retry_count>=1, WRONG_PHONE, unknown)
    """
    if unitalk_state is None:
        return "⬜"
    if unitalk_state == "ANSWER":
        return "✅"
    if unitalk_state in ("NOANSWER", "BUSY", "FAIL") and retry_count == 0:
        return "🔄"
    return "📵"
```

**File:** `batch_list.py:91-98` — pass `retry_count` to `status_icon()`:
```python
items = [
    {
        "id": entry["contact_id"],
        "display": (
            f"{ManagerTemplates.status_icon(entry['unitalk_state'], retry_count=entry.get('retry_count', 0))}"
            f" {i}"
        ),
    }
    for i, entry in enumerate(batch, 1)
]
```

**File:** `batch_list.py:98` — fix processed count:
```python
# Before:
processed = sum(1 for e in batch if e["unitalk_state"] is not None)
# After:
processed = sum(1 for e in batch if _is_processed(e))
```

Add helper function in `batch_list.py` (module-level, before `_empty_batch`):
```python
_RETRYABLE_STATES = frozenset({"BUSY", "NOANSWER", "FAIL"})

def _is_processed(entry: BatchEntry) -> bool:
    """Contact is processed when no more calls will be made."""
    state = entry.get("unitalk_state")
    if state is None:
        return False
    if state in _RETRYABLE_STATES:
        return entry.get("retry_count", 0) >= 1
    return True  # ANSWER, WRONG_PHONE, unknown states
```

**Design decision:** `_RETRYABLE_STATES` is duplicated in `contact_card.py` and `batch_list.py`. Both modules use it for different logic (retry button vs processed count). Extracting to a shared constant would create coupling between presentation-layer modules. The frozenset is 3 elements — duplication is cheaper than abstraction. This follows `python-design-patterns` skill rule #1 (no unnecessary abstractions).

### Task 4: Button text — "Call" vs "Retry call"
**File:** `contact_card.py:358-363` — dynamic button text:

Current code uses `Const(ManagerTemplates.btn_call())` which is static. We need different text based on `retry_count` in the getter data. But `Const` evaluates once at import time.

**Solution:** Use `Format` widget with getter key instead of `Const`:
```python
# contact_card.py — CALL_BUTTON:
CALL_BUTTON = Button(
    text=Format("{call_btn_text}"),
    id="call",
    on_click=on_call,
    when="show_call",
)
```

**Getter changes** in `contact_card_getter_impl()`:
- INITIAL state (line 166-176): add `"call_btn_text": ManagerTemplates.btn_call()`
- ERROR state with `show_call=True` (line 136-148): add `"call_btn_text": ManagerTemplates.btn_call()` (first attempt) or `btn_retry_call()` (after retry)

Wait — looking at this more carefully: in INITIAL state after retry, `unitalk_state` is reset to `None` by `on_retry_impl()`. So the getter sees INITIAL state again. We need to check `retry_count` in INITIAL state to decide button text:

```python
# INITIAL state (line 166-176):
btn_text = ManagerTemplates.btn_retry_call() if retry_count > 0 else ManagerTemplates.btn_call()
return {
    ...
    "show_call": True,
    "call_btn_text": btn_text,
    ...
}
```

For ERROR state with `show_call=True`:
```python
btn_text = ManagerTemplates.btn_retry_call() if retry_count > 0 else ManagerTemplates.btn_call()
return {
    ...
    "show_call": show_call,
    "call_btn_text": btn_text if show_call else "",
    ...
}
```

Also need `"call_btn_text": ""` in all other return paths (DONE, CALLING, NOT_FOUND) to avoid `KeyError` from `Format`.

### Task 5: ContactCardData TypedDict
**File:** `types.py`

```python
class ContactCardData(TypedDict):
    """Return type for contact_card_getter_impl."""
    contact_id: int
    phone: str
    name: str
    card_text: str
    has_result: bool
    show_call: bool
    show_retry: bool
    is_calling: bool
    show_back: bool
    call_btn_text: str
    result_text: NotRequired[str]
    calling_text: NotRequired[str]
```

**File:** `contact_card.py:48` — change return type:
```python
async def contact_card_getter_impl(...) -> ContactCardData:
```

**File:** `contact_card.py:185` — wrapper return type:
```python
async def contact_card_getter(...) -> ContactCardData:
```

All 5 return dicts in `contact_card_getter_impl` must include `call_btn_text: str` (empty string when `show_call=False`).

**Verification:** Every key in `ContactCardData` matches a `when=` condition or `Format("{key}")` in the dialog Window. Required keys are always present; `NotRequired` keys are guarded by `when=` conditions (`has_result` guards `result_text`, `is_calling` guards `calling_text`).

### Task 6: BatchListData TypedDict
**File:** `types.py`

```python
class BatchListData(TypedDict):
    """Return type for batch_list_getter_impl."""
    contacts: list[dict[str, object]]
    count: int
    is_empty: bool
    all_processed: bool
    batch_header: NotRequired[str]
    batch_empty: NotRequired[str]
```

**File:** `batch_list.py:26` — `_empty_batch()` return type:
```python
def _empty_batch() -> BatchListData:
```

**File:** `batch_list.py:45` — `batch_list_getter_impl()` return type:
```python
async def batch_list_getter_impl(...) -> BatchListData:
```

**File:** `batch_list.py:118` — wrapper return type:
```python
async def batch_list_getter(...) -> BatchListData:
```

### Task 7: Fix upload tracker bug
**File:** `upload.py:52-59`

```python
# Before:
if not file_name.lower().endswith(".csv"):
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        TopicTemplates.invalid_file(),
        message_thread_id=message.message_thread_id,
    )
    return

# After:
if not file_name.lower().endswith(".csv"):
    await tracker.track(message.message_id)  # Track user's file for cleanup
    await tracker.send_and_track(
        message.bot,
        message.chat.id,
        TopicTemplates.invalid_file(),
        message_thread_id=message.message_thread_id,
    )
    return
```

### Task 8: Update unit tests — state names
**Files:** All test files with old state names.

Search-and-replace (exact string, not regex):
| Old | New | Files |
|-----|-----|-------|
| `"NO_ANSWER"` | `"NOANSWER"` | `test_contact_card.py`, `test_batch_list.py`, `test_manager_templates.py`, `test_webhook_result_store.py`, `test_unitalk_handler.py`, `test_retry_call.py`, `test_manager_flow.py`, `manager/test_templates.py` |
| `"CANCEL"` | `"FAIL"` | `test_contact_card.py`, `test_manager_templates.py`, `test_retry_call.py` |

Update test method names where they reference old states:
- `test_cancel_*` → `test_fail_*`
- `call_result_cancel` → `call_result_fail`

### Task 9: New unit tests for retry=1 logic
**File:** `test_contact_card.py`

Add to `TestContactCardGetterDoneRetry`:
- `test_retryable_state_retry_count_0_shows_retry_button` — NOANSWER + retry=0 → `show_retry=True`
- `test_retryable_state_retry_count_1_hides_retry_button` — NOANSWER + retry=1 → `show_retry=False` (was 2)

Add to `TestContactCardGetterDoneRetry` or new class:
- `test_initial_after_retry_shows_retry_button_text` — retry_count=1, unitalk_state=None → `call_btn_text == btn_retry_call()`
- `test_initial_first_call_shows_call_button_text` — retry_count=0 → `call_btn_text == btn_call()`

**File:** `test_manager_templates.py`

Add to `TestStatusIcon`:
- `test_noanswer_retry_0_shows_retry_icon` — `status_icon("NOANSWER", retry_count=0)` → "🔄"
- `test_noanswer_retry_1_shows_unreached_icon` — `status_icon("NOANSWER", retry_count=1)` → "📵"
- `test_busy_retry_0_shows_retry_icon` — `status_icon("BUSY", retry_count=0)` → "🔄"
- `test_fail_retry_0_shows_retry_icon` — `status_icon("FAIL", retry_count=0)` → "📵" wait no → "🔄"
- `test_answer_ignores_retry_count` — `status_icon("ANSWER", retry_count=1)` → "✅"
- `test_wrong_phone_shows_unreached` — `status_icon("WRONG_PHONE", retry_count=0)` → "📵"

**File:** `test_batch_list.py`

Add test for processed count with retry logic:
- `test_processed_count_excludes_retryable_with_no_retry` — NOANSWER + retry=0 → not processed
- `test_processed_count_includes_retryable_with_retry_done` — NOANSWER + retry=1 → processed
- `test_processed_count_includes_answer` — ANSWER → processed
- `test_processed_count_includes_wrong_phone` — WRONG_PHONE → processed

### Task 10: Strict scenario tests
**File:** `test_manager_flow.py`

Add new test class `TestManagerStrictScenarios` with full button/text assertions.

Each test uses helper assertions:
- `bot.assert_last_bot_message_has_button(text)` — button IS present
- `bot.assert_last_bot_message_has_NO_button(text)` — button is NOT present (need to verify this exists or add)
- Text assertions via `assert "expected" in last.text`

**Scenarios:**

1. **CALLING state**: /start → Понятно → click contact → Позвонить → assert text contains "Звонок идёт", assert NO "Позвонить" button, NO "Перезвонить" button, NO "К списку" button

2. **ANSWER result**: webhook ANSWER → assert text contains "✅ Дозвонилась", NO "Позвонить", NO "Перезвонить", HAS "К списку"

3. **NOANSWER retry flow**: call → webhook NOANSWER → assert text "📵 Абонент не ответил" + HAS "Перезвонить" + NO "Позвонить" → click retry → assert "Перезвонить" in call button text → webhook ANSWER → "✅ Дозвонилась"

4. **NOANSWER retry limit**: call → NOANSWER → retry → NOANSWER → NO "Перезвонить", HAS "К списку"

5. **BUSY retry flow**: same pattern as NOANSWER but "📞 Абонент занят"

6. **FAIL retry flow**: same pattern but "📵 Соединение не удалось"

7. **List icons after results**: back to list → verify icon text in contact buttons: ✅ for ANSWER, 🔄 for NOANSWER retry=0, 📵 for NOANSWER retry=1

8. **Processed count progression**: "(0/N processed)" initially → after NOANSWER retry=0 still "(0/N)" → after retry=1 → "(1/N)"

9. **WRONG_PHONE scenario**: call → WRONG_PHONE error → assert "⚠️ Номер неверный" + NO "Позвонить" + NO "Перезвонить" + HAS "К списку" + icon 📵 in list

10. **Button text**: initial "📞 Позвонить", after retry reset "🔄 Перезвонить"

**Note:** Verify `assert_last_bot_message_has_NO_button` exists in `MockTelegramBot`. If not, add it:
```python
def assert_last_bot_message_has_NO_button(self, text: str) -> None:
    last = self.get_last_bot_message()
    assert last is not None
    if last.reply_markup is not None:
        for row in last.reply_markup.inline_keyboard:
            for btn in row:
                assert btn.text != text, f"Button '{text}' should NOT be present"
```

### Task 11: Fix existing scenario test
**File:** `test_manager_flow.py:450`

```python
# Before:
2: CallResult(unitalk_state="NO_ANSWER", seconds_talk=0),
# After:
2: CallResult(unitalk_state="NOANSWER", seconds_talk=0),
```

## Execution Order
1. Task 1 (state names) + Task 2 (retry limit) — foundational changes
2. Task 3 (status_icon + processed) — depends on correct state names
3. Task 4 (button text) — depends on retry_count logic
4. Task 5 + Task 6 (TypedDicts) — depends on final getter shape (all keys known)
5. Task 7 (upload bug) — independent
6. Task 8 (test state names) — after production code changes
7. Task 9 (new unit tests) — after all logic changes
8. Task 10 (scenario tests) — last, tests full integration
9. Task 11 (fix existing test) — with Task 8

## Files Changed Summary
| File | Changes |
|------|---------|
| `call_bot/features/trainee/types.py` | Add `ContactCardData`, `BatchListData` TypedDicts; update `BatchEntry` comment |
| `call_bot/features/trainee/templates.py` | `NO_ANSWER`→`NOANSWER`, `CANCEL`→`FAIL`, rename `call_result_cancel`→`call_result_fail`, new text, `status_icon()` accepts `retry_count` |
| `call_bot/features/trainee/dialog/windows/contact_card.py` | `_RETRYABLE_STATES` fix, `_MAX_RETRIES=1`, return `ContactCardData`, add `call_btn_text` to all returns, `Format` on CALL_BUTTON |
| `call_bot/features/trainee/dialog/windows/batch_list.py` | `_is_processed()` helper, pass `retry_count` to `status_icon()`, return `BatchListData` |
| `call_bot/features/topic/handlers/upload.py` | Add `tracker.track()` before non-CSV error |
| `tests/features/test_contact_card.py` | State names + new retry tests |
| `tests/features/test_batch_list.py` | State names + processed count tests |
| `tests/features/test_retry_call.py` | State names |
| `tests/templates/test_manager_templates.py` | State names + `status_icon(retry_count)` tests |
| `tests/features/manager/test_templates.py` | State names |
| `tests/services/test_webhook_result_store.py` | State names |
| `tests/webhook/test_unitalk_handler.py` | State names |
| `tests/scenarios/test_manager_flow.py` | State names + 10 strict scenario tests |

## Rules to Update After Phase 28.A
- `project-structure.md` — update `types.py` description: add ContactCardData, BatchListData TypedDicts
- `handlers.md` #4 — mark as implemented: trainee getters use TypedDict return types
- `handlers.md` #19 — document: `when=` widget keys must match TypedDict; retry button text via `Format("{call_btn_text}")`
- `templates.md` — document Unitalk state mapping (ANSWER/NOANSWER/BUSY/FAIL), rename cancel→fail
- `testing.md` #13 — add: scenario tests must check exact text + all buttons (present AND absent)

## Compliance Notes
- **Architecture (architecture.md):** No layer violations. All changes within presentation layer (`features/trainee/`). TypedDicts are internal contracts, not cross-layer. `_is_processed()` is a module-level function (patterns.md #1 — function before class)
- **Patterns (patterns.md):** `_RETRYABLE_STATES` duplication in two modules is intentional — no unnecessary shared constant (#3). `_is_processed()` is a plain function, not a class (#1)
- **Performance (performance.md):** `frozenset` for O(1) membership check (#1). No new loops or data structures
- **Typing (typing.md):** `TypedDict` for internal data without validation (#7). `NotRequired` for optional keys. Modern `X | None` syntax
- **Handlers (handlers.md):** Getters return TypedDict (#4). `Format` replaces `Const` for dynamic button text. `when=` keys match TypedDict keys (#19)
- **Templates (templates.md):** All strings in templates.py (#1). `@staticmethod` returning `str` (#3). Emoji in templates only (#7)
- **Testing (testing.md):** Scenario tests assert ALL buttons present AND absent (#13). One concept per test (#7). Factory fixtures (#6)
- **Idioms (idioms.md):** Guard clauses in `_is_processed()`. f-strings. Comprehensions. `entry.get("retry_count", 0)` (EAFP)
- **Logging (logging.md):** No new log statements needed — existing logging covers all paths
- **Error handling (error-handling.md):** No new error paths — existing try/except unchanged
