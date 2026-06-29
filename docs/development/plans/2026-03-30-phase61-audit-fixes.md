# Phase 61: Audit Fixes (Phase 60) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix 8 audit issues from Phase 60: batch SQL optimization, shared default refactoring, dead code removal, TypedDict→dataclass, template text corrections, BUSYOUT/FAIL behavior changes, refresh timezone fix.

**Architecture:** All changes are local refactoring — no new modules, no new dependencies. RPC function replaces N client queries. Frozen dataclasses replace TypedDicts for type safety. BUSYOUT joins NOMONEY as system error; FAIL/41 becomes dead-number (no call button).

**Tech Stack:** Python 3.13, Supabase Postgres (RPC), structlog, pytest, aiogram

**Task order:** Tasks 2+3 modify `render.py` and `contact_card.py` (behavior + texts). Task 4 refactors the same files structurally (TypedDict→dataclass). Order: 1→2→3→4→5→6→7. Task 4 MUST incorporate all changes from Tasks 2-3 when refactoring.

---

### Task 1: `mark_called_batch` → Postgres RPC function

Replace N separate UPDATE queries in `mark_called_batch()` with a single RPC call using `unnest()`.

**Files:**
- Create: `supabase/migrations/20260330200000_mark_called_batch_rpc.sql`
- Create: `db/migrations/call_bot/014_mark_called_batch_rpc.sql` (documentation copy)
- Modify: `call_bot/repositories/contact_repo.py:81-93`
- Test: `tests/call_bot/repositories/test_contact_repo.py` (existing DB tests)

- [ ] **Step 1: Write the RPC migration SQL**

```sql
-- supabase/migrations/20260330200000_mark_called_batch_rpc.sql
CREATE OR REPLACE FUNCTION call_bot.mark_called_batch(
    p_ids bigint[],
    p_statuses text[]
)
RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF array_length(p_ids, 1) IS DISTINCT FROM array_length(p_statuses, 1) THEN
        RAISE EXCEPTION 'p_ids and p_statuses must have the same length';
    END IF;

    UPDATE call_bot.contacts AS c
    SET status = 'called',
        last_call_status = v.status
    FROM unnest(p_ids, p_statuses) AS v(id, status)
    WHERE c.id = v.id;
END;
$$;
```

- [ ] **Step 2: Copy migration to documentation directory**

```bash
cp supabase/migrations/20260330200000_mark_called_batch_rpc.sql \
   db/migrations/call_bot/014_mark_called_batch_rpc.sql
```

- [ ] **Step 3: Apply migration to test project**

```bash
cd /home/dev/PycharmProjects/call-bot
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

Expected: Migration applied successfully.

- [ ] **Step 4: Apply migration to prod project**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
supabase db push --linked
```

Expected: Migration applied successfully. **Leave linked to prod** (default state).

- [ ] **Step 5: Update `contact_repo.py` — replace loop with RPC call**

Replace `mark_called_batch` method (lines 81-93):

```python
@_RETRY
async def mark_called_batch(self, updates: list[tuple[int, str]]) -> None:
    """Mark multiple contacts as called via single RPC call."""
    if not updates:
        return
    ids = [cid for cid, _ in updates]
    statuses = [status for _, status in updates]
    await self._client.schema(DB_SCHEMA).rpc(
        "mark_called_batch",
        {"p_ids": ids, "p_statuses": statuses},
    ).execute()
    logger.debug("contacts_marked_called_batch", count=len(updates))
```

- [ ] **Step 6: Run existing repo DB tests to verify**

Run: `pytest tests/call_bot/repositories/test_contact_repo.py -v`
Expected: All pass. The `mark_called_batch` tests already verify behavior (status=called, last_call_status set).

- [ ] **Step 7: Commit**

```bash
git add supabase/migrations/20260330200000_mark_called_batch_rpc.sql \
        db/migrations/call_bot/014_mark_called_batch_rpc.sql \
        call_bot/repositories/contact_repo.py
git commit -m "perf: mark_called_batch via Postgres RPC (1 query instead of N)"
```

---

### Task 2: BUSYOUT = system error + FAIL/41 hide call button

BUSYOUT joins NOMONEY: not called, not processed, blue button. FAIL/41 added to `_NO_CALL_COMBOS` (dead number — no call button, like FAIL/1).

**Files:**
- Modify: `call_bot/features/trainee/render.py:26-31,156-163,166-179`
- Modify: `call_bot/api/routes/unitalk.py:122`
- Modify: `call_bot/services/batch_service.py:108`
- Modify: `call_bot/features/trainee/handlers/card.py:247` (on_refresh mark_called skip)
- Update test: `tests/call_bot/features/trainee/test_render.py` — add BUSYOUT tests, update FAIL/41 parametrize value
- Update test: `tests/call_bot/api/test_unitalk.py` — add BUSYOUT skip test
- Update test: `tests/call_bot/services/test_batch_service.py` — move BUSYOUT from "marked" to "skipped" parametrize

**Breaking test changes (MUST update):**
- `test_render.py:328` — `(CallResult.FAIL, 41, True)` → `(CallResult.FAIL, 41, False)` (FAIL/41 now in _NO_CALL_COMBOS)
- `test_render.py:331` — `(CallResult.BUSYOUT, 16, True)` → `(CallResult.BUSYOUT, 16, True)` (show_call stays True for BUSYOUT — system error, can retry)
- `test_batch_service.py:306` — remove `(CallResult.BUSYOUT, "BUSYOUT")` from `test_non_nomoney_results_are_marked` (BUSYOUT now skipped like NOMONEY)

- [ ] **Step 1: Write failing tests + update breaking parametrize values**

In `test_render.py`, add to `TestIsProcessed`:
```python
def test_busyout_not_processed(self) -> None:
    """BUSYOUT = system error, contact should remain in batch as unprocessed."""
    state = ContactState(result=CallResult.BUSYOUT, cause=16)
    assert not _is_processed(state)
```

In `test_render.py`, add to `TestContactButtonStyle`:
```python
def test_busyout_is_primary(self) -> None:
    assert contact_button_style(ContactState(result=CallResult.BUSYOUT)) == "primary"
```

In `test_render.py:328`, update parametrize:
```python
(CallResult.FAIL, 41, False),  # was True — FAIL/41 now in _NO_CALL_COMBOS
```

In `test_batch_service.py:300-308`, update parametrize — remove BUSYOUT line:
```python
@pytest.mark.parametrize(
    ("result", "expected_value"),
    [
        (CallResult.NOANSWER, "NOANSWER"),
        (CallResult.BUSY, "BUSY"),
        (CallResult.FAIL, "FAIL"),
        (CallResult.UNKNOWN, "UNKNOWN"),
    ],
)
```

Add new test to `test_batch_service.py`:
```python
async def test_busyout_skips_mark_called(self) -> None:
    """BUSYOUT = system error, not marked as called (like NOMONEY)."""
    assignment_fetcher = AsyncMock()
    assignment_fetcher.get_assigned_ids.return_value = [10]
    call_state = AsyncMock()
    call_state.get_batch_states.return_value = {
        10: ContactState(result=CallResult.BUSYOUT),
    }
    call_marker = AsyncMock()
    assignment_releaser = AsyncMock()
    assignment_releaser.release_assigned.return_value = 1
    service = _make_service(
        call_marker=call_marker,
        assignment_releaser=assignment_releaser,
        assignment_fetcher=assignment_fetcher,
        call_state=call_state,
    )
    marked = await service.reconcile_and_release(telegram_id=777)
    assert marked == 0
    call_marker.mark_called_batch.assert_not_awaited()
```

In `test_unitalk.py`, add alongside `test_mark_called_skipped_for_nomoney`:
```python
def test_mark_called_skipped_for_busyout(self) -> None:
    """BUSYOUT — system error, mark_called NOT called."""
    marker = AsyncMock()
    payload = {
        **VALID_PAYLOAD,
        "call": {**VALID_PAYLOAD["call"], "state": "BUSYOUT"},
    }
    app = _make_app(call_marker=marker)
    with TestClient(app, raise_server_exceptions=False) as client:
        with patch(_RENDER, new_callable=AsyncMock):
            resp = client.post(
                "/webhook/unitalk",
                json=payload,
                headers={"X-Webhook-Secret": SECRET},
            )
        assert resp.status_code == 200
        marker.mark_called.assert_not_awaited()
```

In `test_render.py`, add to `TestFormatBatchTextNomoney`:
```python
def test_busyout_not_counted_as_processed(self) -> None:
    batch = [1, 2]
    states = {
        1: ContactState(result=CallResult.ANSWER, cause=16),
        2: ContactState(result=CallResult.BUSYOUT, cause=16),
    }
    _, flags = format_batch_text(batch, states)
    assert flags["all_processed"] is False
```

Run: `pytest tests/call_bot/features/trainee/test_render.py -k "busyout or fail" -v`
Expected: FAIL (new tests fail before impl, updated parametrize fails before impl)

- [ ] **Step 2: Update `render.py` — add BUSYOUT to system errors + FAIL/41 to _NO_CALL_COMBOS**

a) Add `("FAIL", 41)` to `_NO_CALL_COMBOS`:
```python
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("FAIL", 1),
        ("FAIL", 41),
    }
)
```

b) Add `SYSTEM_ERRORS` to `call_bot/models/enums.py` (after `CallResult` class):
```python
# System errors: not a contact result (blue button, not called, not processed)
SYSTEM_ERRORS: frozenset[CallResult] = frozenset({CallResult.NOMONEY, CallResult.BUSYOUT})
```

c) In `render.py`, import and use:
```python
from call_bot.models.enums import CallResult, SYSTEM_ERRORS
```

Update `_is_processed()`:
```python
def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made."""
    if state.before_call_error == CallError.WRONG_PHONE:
        return True
    if state.result is None:
        return False
    return state.result not in SYSTEM_ERRORS
```

d) Update `contact_button_style()`:
```python
def contact_button_style(state: ContactState) -> str:
    if state.result is not None:
        if state.result in SYSTEM_ERRORS:
            return "primary"  # system error → blue
        return "success" if state.result == CallResult.ANSWER else "danger"
    if state.before_call_error == CallError.WRONG_PHONE:
        return "danger"
    return "primary"
```

- [ ] **Step 3: Update webhook — skip mark_called for BUSYOUT + add BUSYOUT alert**

In `call_bot/api/routes/unitalk.py` line 122, change:
```python
# Before:
if payload.call.state != "NOMONEY":
# After:
if payload.call.state not in {"NOMONEY", "BUSYOUT"}:
```

Add BUSYOUT warning after the NOMONEY alert (line ~147):
```python
if payload.call.state == "BUSYOUT":
    logger.warning(
        "unitalk_busyout",
        contact_id=contact_id,
        telegram_id=telegram_id,
    )
```

- [ ] **Step 4: Update batch_service — skip BUSYOUT in reconcile**

In `call_bot/services/batch_service.py`:

a) Add import:
```python
from call_bot.models.enums import CallResult, SYSTEM_ERRORS
```

b) Line 108, change:
```python
# Before:
if state.result is not None and state.result != CallResult.NOMONEY:
# After:
if state.result is not None and state.result not in SYSTEM_ERRORS:
```

- [ ] **Step 5: Update on_refresh — skip mark_called for BUSYOUT**

In `call_bot/features/trainee/handlers/card.py` line 247, change:
```python
# Before:
if final.state != "NOMONEY":
# After:
if final.state not in {"NOMONEY", "BUSYOUT"}:
```

- [ ] **Step 6: Run all tests**

Run: `pytest tests/call_bot/features/trainee/test_render.py tests/call_bot/api/ tests/call_bot/services/test_batch_service.py -v`
Expected: All pass (new + updated tests green).

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/render.py \
        call_bot/api/routes/unitalk.py \
        call_bot/services/batch_service.py \
        call_bot/features/trainee/handlers/card.py \
        tests/call_bot/features/trainee/test_render.py \
        tests/call_bot/services/test_batch_service.py \
        tests/call_bot/api/test_unitalk.py
git commit -m "fix: BUSYOUT as system error (blue, not called) + FAIL/41 hide call button"
```

---

### Task 3: Template text updates

Update texts per Phase 61 spec: FAIL/41 → dead number text (❌), NOANSWER/16 → expanded text, BUSYOUT/16 → specific system error text. Both RU and UZ.

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py:129-161,221-231`
- Update test: `tests/call_bot/features/trainee/test_templates.py:283-309` (existing assertions break)

**Breaking test changes (MUST update):**
- `test_templates.py:287-288` — `test_fail_41`: asserts `"⚠️"` and `"сбой"` → must change to `"❌"` and `"Неверный номер"`
- `test_templates.py:308-309` — `test_busyout_16`: asserts `"Неизвестная"` → must change to `"линии заняты"`

- [ ] **Step 1: Update existing tests + write new tests**

Update `test_fail_41` (line 283):
```python
def test_fail_41(self) -> None:
    text = ContactCardTemplates.call_result_text(
        unitalk_state="FAIL", seconds_talk=0, cause=41,
    )
    assert "❌" in text
    assert "Неверный номер" in text
```

Update `test_busyout_16` (line 304):
```python
def test_busyout_16(self) -> None:
    text = ContactCardTemplates.call_result_text(
        unitalk_state="BUSYOUT", seconds_talk=0, cause=16,
    )
    assert "⚠️" in text
    assert "линии заняты" in text
```

Add test for updated NOANSWER text:
```python
def test_noanswer_16_expanded_text(self) -> None:
    text = ContactCardTemplates.call_result_no_answer()
    assert "📵" in text
    assert "недоступен" in text
```

Run: `pytest tests/call_bot/features/trainee/test_templates.py -k "fail_41 or busyout or noanswer" -v`
Expected: FAIL (old texts don't match new assertions)

- [ ] **Step 2: Update template methods**

In `contact_card.py`:

a) Update `call_result_no_answer()`:
```python
@staticmethod
def call_result_no_answer() -> str:
    return _t(
        ru="📵 Не берёт трубку или недоступен",
        uz="📵 Telefon ko'tarmayapti yoki mavjud emas",
    )
```

b) Update `call_result_fail()` — now for FAIL/41 = dead number:
```python
@staticmethod
def call_result_fail() -> str:
    return _t(
        ru="❌ Неверный номер / номер не существует",
        uz="❌ Noto'g'ri raqam / raqam mavjud emas",
    )
```

c) Add `call_result_busyout()`:
```python
@staticmethod
def call_result_busyout() -> str:
    return _t(
        ru="⚠️ Все линии заняты, попробуйте позже",
        uz="⚠️ Barcha liniyalar band, keyinroq urinib ko'ring",
    )
```

d) Update `_RESULT_BY_COMBO` dict — BUSYOUT uses new method:
```python
_RESULT_BY_COMBO: dict[tuple[str, int], _ResultFn] = {
    ("ANSWER", 16): lambda sec: ContactCardTemplates.call_result_reached(seconds_talk=sec),
    ("NOANSWER", 16): lambda _: ContactCardTemplates.call_result_no_answer(),
    ("BUSY", 17): lambda _: ContactCardTemplates.call_result_busy(),
    ("FAIL", 41): lambda _: ContactCardTemplates.call_result_fail(),
    ("FAIL", 1): lambda _: ContactCardTemplates.call_result_dead_number(),
    ("NOMONEY", 16): lambda _: ContactCardTemplates.call_result_nomoney(),
    ("BUSYOUT", 16): lambda _: ContactCardTemplates.call_result_busyout(),
}
```

Note: `call_result_fail()` name is kept for backward compat (maps to FAIL/41). `call_result_dead_number()` maps to FAIL/1. Both are "dead number" variants — fail=temporary-dead (network), dead_number=permanent (unallocated).

- [ ] **Step 3: Run template tests**

Run: `pytest tests/call_bot/features/trainee/test_templates.py -v`
Expected: All pass.

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py \
        tests/call_bot/features/trainee/test_templates.py
git commit -m "fix: update FAIL/41, NOANSWER, BUSYOUT template texts and icons"
```

---

### Task 4: `CardFlags` + `BatchFlags` → frozen dataclass

Replace TypedDict with `@dataclass(frozen=True, slots=True)`. Create each `CardFlags` instance fully in each code branch instead of mutating a dict. Replace `flags["key"]` / `flags.get("key")` → `flags.key`.

**Files:**
- Create: `call_bot/models/render_flags.py`
- Modify: `call_bot/features/trainee/render.py` — remove TypedDict classes, import from models, refactor all functions
- Update test: `tests/call_bot/features/trainee/test_render.py` — ALL `flags["key"]` → `flags.key`, ALL `CardFlags({...})` dict literals → `CardFlags(...)` constructor

**Breaking test changes (30+ lines — dict access → attribute access):**
- Every `flags["show_call"]` → `flags.show_call` (lines 96-97, 105-106, 114, 121-122, 129-130, 137-138, 145-146, 153-154, 161-162, 249-250, 259, 344-345, 359, 368, 416, 425, 434, 486, 492)
- `CardFlags` dict literals in `TestBuildCardKeyboard` and `TestBuildCardKeyboardRefresh` (lines 170-177, 183-190, 376-383, 392-399) → constructor calls: `CardFlags(show_call=True, ...)`
- Import path: `from call_bot.features.trainee.render import CardFlags` still works (re-exported from `render.py`)

- [ ] **Step 1: Create `call_bot/models/render_flags.py`**

```python
"""UI render flags for trainee card and batch list."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CardFlags:
    """UI flags for contact card rendering."""

    show_call: bool = False
    is_calling: bool = False
    show_back: bool = True
    has_result: bool = False
    result_text: str | None = None
    calling_text: str | None = None


@dataclass(frozen=True, slots=True)
class BatchFlags:
    """UI flags for batch list rendering."""

    count: int = 0
    is_empty: bool = True
    all_processed: bool = False
```

- [ ] **Step 2: Update `render.py` — import from models, refactor `format_card_text`**

Remove `from typing import TypedDict` and local `CardFlags`/`BatchFlags` TypedDict classes. Import from models:
```python
from call_bot.models.render_flags import BatchFlags, CardFlags
```

Refactor `format_card_text()` — create `CardFlags` instance per branch (no mutation):

```python
def format_card_text(
    *,
    phone: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: str | None,
    blood_type: str | None,
    state: ContactState,
) -> tuple[str, CardFlags]:
    """Build card text and UI flags from contact fields + call state."""
    card_text = ContactCardTemplates.contact_card(
        phone=phone, name=name, city=city, age=age,
        height=height, weight=weight,
        children_count=children_count,
        cesarean_count=cesarean_count,
        blood_type=blood_type,
    )

    # DONE states (result is set)
    if state.result is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.call_result_text(
                unitalk_state=state.result.value,
                seconds_talk=state.seconds_talk,
                cause=state.cause,  # type: ignore[arg-type]
            ),
            show_call=_show_call_after_result(state.result.value, state.cause),  # type: ignore[arg-type]
        )

    # ERROR state (before_call_error set, no result yet)
    if state.before_call_error is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=ContactCardTemplates.call_error_text(
                state.before_call_error.value,
            ),
            show_call=state.before_call_error != CallError.WRONG_PHONE,
        )

    # CALLING state (started_at set, waiting for result)
    if state.started_at is not None:
        return card_text, CardFlags(
            is_calling=True,
            show_back=False,
            calling_text=ContactCardTemplates.call_in_progress(),
        )

    # INITIAL state — show call button
    return card_text, CardFlags(show_call=True)
```

- [ ] **Step 3: Update `build_card_keyboard` — attribute access instead of `.get()`**

```python
def build_card_keyboard(contact_id: int, flags: CardFlags) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if flags.show_call:
        rows.append([InlineKeyboardButton(
            text=ContactCardTemplates.btn_call(),
            callback_data=TraineeAction(action="call", contact_id=contact_id).pack(),
        )])
    if flags.is_calling:
        rows.append([InlineKeyboardButton(
            text=ContactCardTemplates.btn_refresh(),
            callback_data=TraineeAction(action="refresh", contact_id=contact_id).pack(),
        )])
    if flags.show_back:
        rows.append([InlineKeyboardButton(
            text=ContactCardTemplates.btn_back(),
            callback_data=TraineeAction(action="back").pack(),
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)
```

- [ ] **Step 4: Update `render_card` and `render_batch_list` — attribute access**

In `render_card`:
```python
parts = [text]
if flags.calling_text:
    parts.append(flags.calling_text)
if flags.result_text:
    parts.append(flags.result_text)
```

In `render_batch_list`:
```python
kb = build_batch_keyboard(batch, states, flags.all_processed)
```

- [ ] **Step 5: Update ALL tests in `test_render.py` — dict access → attribute access**

Replace ALL `flags["key"]` with `flags.key` across the file (~30 lines). Examples:
```python
# Before:
assert flags["show_call"] is True
assert flags["all_processed"] is False
# After:
assert flags.show_call is True
assert flags.all_processed is False
```

Replace CardFlags dict literals with constructor:
```python
# Before:
flags: CardFlags = {
    "show_call": True,
    "is_calling": False,
    "show_back": True,
    "has_result": False,
    "result_text": None,
    "calling_text": None,
}
# After:
flags = CardFlags(show_call=True)
```

- [ ] **Step 6: Update `project-structure.md` — add `render_flags.py`**

Add under `call_bot/models/`:
```
  models/render_flags.py           # CardFlags + BatchFlags — frozen dataclass for UI rendering
```

- [ ] **Step 7: Run all trainee tests**

Run: `pytest tests/call_bot/features/trainee/ -v`
Expected: All pass.

- [ ] **Step 8: Commit**

```bash
git add call_bot/models/render_flags.py \
        call_bot/features/trainee/render.py \
        tests/call_bot/features/trainee/test_render.py \
        .claude/rules/project-structure.md
git commit -m "refactor: CardFlags + BatchFlags TypedDict → frozen dataclass"
```

---

### Task 5: Remove dead code + shared default

Two small cleanups:
1. Remove `manager_index is None` guard in `batch.py:52-55` — dead code, middleware guarantees active trainee.
2. Move `_DEFAULT_STATE = ContactState()` shared default already in `render.py` into `batch_service.py` too (line 107 creates new `ContactState()` on every loop iteration).

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py:46-55`
- Modify: `call_bot/services/batch_service.py:107`

- [ ] **Step 1: Remove dead branch in batch.py**

Replace lines 46-58:
```python
            manager_index = next(
                (
                    i for i, m in enumerate(managers_sorted)
                    if m.telegram_id == telegram_id
                ),
                None,
            )
            if manager_index is None:
                await callback.answer()
                return
            last_id = await batch_service.calc_start_position(
```

With:
```python
            manager_index = next(
                i for i, m in enumerate(managers_sorted)
                if m.telegram_id == telegram_id
            )
            last_id = await batch_service.calc_start_position(
```

No `None` default, no guard — `next()` raises `StopIteration` if not found (impossible per middleware contract; if it happens, it's a bug that should surface).

- [ ] **Step 2: Add shared default in batch_service.py**

Add module-level constant (before class):
```python
_DEFAULT_STATE = ContactState()  # shared immutable instance
```

Replace line 107:
```python
# Before:
state = states.get(cid, ContactState())
# After:
state = states.get(cid, _DEFAULT_STATE)
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/features/trainee/ tests/call_bot/services/test_batch_service.py -v`
Expected: All pass.

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py \
        call_bot/services/batch_service.py
git commit -m "fix: remove dead manager_index guard + shared ContactState default"
```

---

### Task 6: Fix refresh handler timezone (UTC → Kyiv)

The refresh handler sends `dateFrom`/`dateTo` in UTC, but Unitalk interprets them as Europe/Kyiv (UTC+3). This means `date_to` can cut off the last ~3 hours of records. Confirmed 2026-03-30: UTC 14:31 → Unitalk `date` field shows 17:31.

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py:204-209`
- Update test: `tests/call_bot/features/trainee/test_card_refresh.py` (if time-dependent tests exist)

- [ ] **Step 1: Update refresh handler — convert to Kyiv time**

Replace lines 204-209 in `card.py`:
```python
# Before:
# Build time window with +-1h safety margin (Unitalk timezone unknown)
started = datetime.fromtimestamp(state.started_at, tz=UTC)
date_from = (started - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
date_to = (datetime.now(tz=UTC) + timedelta(hours=1)).strftime(
    "%Y-%m-%d %H:%M:%S",
)
```

```python
# After:
from zoneinfo import ZoneInfo

_KYIV = ZoneInfo("Europe/Kyiv")
```

Move `_KYIV` to module level (after imports). Then in the handler:
```python
# Convert to Kyiv time — Unitalk API uses Europe/Kyiv timezone
started_kyiv = datetime.fromtimestamp(state.started_at, tz=_KYIV)
date_from = (started_kyiv - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
now_kyiv = datetime.now(tz=_KYIV)
date_to = (now_kyiv + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
```

Note: ±5 min margin instead of ±1h — now that timezone is known, only need margin for clock skew. Remove the "timezone unknown" comment.

- [ ] **Step 2: Run refresh tests**

Run: `pytest tests/call_bot/features/trainee/test_card_refresh.py -v`
Expected: All pass (tests mock `get_call_history`, don't depend on actual time format).

- [ ] **Step 3: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py
git commit -m "fix: refresh handler sends Kyiv time to Unitalk API (was UTC)"
```

---

### Task 7: Update spec files

Sync `sip-cause-codes.md`, `call.md`, `batch-distribution.md` with new business logic. Also update `call-refresh.md` with Kyiv timezone.

**Files:**
- Modify: `docs/call/system/sip-cause-codes.md`
- Modify: `docs/call/trainee/call.md`
- Modify: `docs/call/trainee/batch-distribution.md`
- Modify: `docs/call/trainee/call-refresh.md` (timezone info)

- [ ] **Step 1: Update `sip-cause-codes.md`**

Changes to the main table:
- Row 4 (FAIL,41): Icon `⚠️` → `❌`, Text → `❌ Неверный номер / номер не существует`, UZ text updated, 📞 → `Нет`, processed → `Да`, called → `Да`
- Row 2 (NOANSWER,16): Text → `📵 Не берёт трубку или недоступен`, UZ text updated
- Row 7 (BUSYOUT,16): Text → `⚠️ Все линии заняты, попробуйте позже`, UZ text updated, Цвет кнопки → `**Синий**`, called? → `**Нет**`, processed? → `**Нет**`

Add to "Ключевые правила":
- **BUSYOUT = системная ошибка** — все внешние линии заняты на стороне Unitalk. Как NOMONEY: контакт остаётся `assigned`, кнопка синяя
- **FAIL/41 = мёртвый номер** — номер не существует или сеть недоступна. Кнопка 📞 не показывается, перезванивать бессмысленно

- [ ] **Step 2: Update `call.md`**

Result table:
- FAIL,41: Icon → `❌`, Text → `Неверный номер / номер не существует`, 📞 → `Нет`
- NOANSWER,16: Text → `Не берёт трубку или недоступен`
- BUSYOUT,16: Text → `Все линии заняты, попробуйте позже`, Цвет → `**Синий**`, called → `**Нет**`

Buttons table:
- DONE row: add `FAIL,41` alongside `ANSWER,16 / FAIL,1` in "show_call=False"

Batch distribution section:
- Add BUSYOUT to "НЕ вызывают mark_called" list
- Webhook flow: `state not in {"NOMONEY", "BUSYOUT"}` → mark_called

- [ ] **Step 3: Update `batch-distribution.md`**

- Transitions: add BUSYOUT to "НЕ переходят в `called`" list
- Status table: add BUSYOUT alongside NOMONEY in blue/not-processed row
- "НЕ вызывают mark_called": add BUSYOUT

- [ ] **Step 4: Verify icon consistency between sip-cause-codes.md and call.md**

Cross-check: same `(state, cause)` → same icon in both files.

| state | cause | Icon (both files) |
|-------|-------|-------------------|
| ANSWER | 16 | ✅ |
| NOANSWER | 16 | 📵 |
| BUSY | 17 | ☎️ |
| FAIL | 41 | ❌ |
| FAIL | 1 | ❌ |
| NOMONEY | 16 | 🛑 |
| BUSYOUT | 16 | ⚠️ |
| * | * | ⚠️ |

- [ ] **Step 5: Commit**

```bash
git add docs/call/system/sip-cause-codes.md \
        docs/call/trainee/call.md \
        docs/call/trainee/batch-distribution.md
git commit -m "docs: Phase 61 — sync specs with BUSYOUT/FAIL behavior changes"
```

---

### Final: Mandatory post-work cycle

After all 7 tasks:
1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — full test suite
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit if any fixes from above
6. `/progress` — update PROGRESS.md
