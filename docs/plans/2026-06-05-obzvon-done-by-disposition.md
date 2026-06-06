# Обзвон «готово = выбран итог» (done-by-disposition) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task IN MAIN CONTEXT (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A girl who was called but has no disposition (итог) must stay in the trainee's обзвон list (blue) until an итог is chosen, instead of silently dropping out and becoming unreachable.

**Architecture:** Make "готово" mean exactly one thing — `ContactState.disposition is not None`. Add a `disposition` field to the Redis-backed `ContactState`, mirror the итог into Redis on every disposition write (synchronously, alongside the existing DB write), and switch the single `_is_processed` predicate + `contact_button_style` to read it. Wrong-phone gets a real bot-set итог (`wrong_number`) so the rule needs no special case. `/start` stops touching the DB: it re-renders the stable Redis batch (or builds the first one if none exists); `reconcile` is deleted.

**Tech Stack:** Python 3.13, aiogram 3.x, asyncpg, Redis (redis-py async / fakeredis), Dishka DI, pytest-asyncio, structlog.

---

## Read before executing — audit trail (MANDATORY)

### Skills READ in main context (with why)
- `~/.claude/skills/redis-patterns/SKILL.md` — phase adds a blob field (`disposition`) + a new `set_disposition` writer and changes read/write of the `call:state` hash; needed the blob-field discipline (mutate-vs-rebuild, carry-forward, fakeredis `decode_responses=True`).
- `~/.claude/skills/telegram-features/SKILL.md` — phase touches coloured button `style` (primary/success/danger), the `callback.answer` toast on wrong-phone, and `edit_message`/render; confirmed colour style is orthogonal to action fields and toast is `callback_answer.text`.
- `~/.claude/skills/python-testing-strategies/SKILL.md` — TDD truth-table + AsyncMock(spec=…) at service boundary + fakeredis fixtures + factory fixtures for the new tests.
- `~/.claude/skills/test-quality/SKILL.md` — drift-lock + mutation-aware truth table for the `_is_processed`/`contact_button_style` precedence (each precedence arm gets its own killing test).
- `~/.claude/skills/error-handling-patterns/SKILL.md` — disposition DB write already raises `PipelineEntryWriteError`; mirror must run ONLY on the success path (log-or-raise, narrow try scope) — no new error swallow.
- `~/.claude/skills/async-python-patterns/SKILL.md` — fire-and-forget render is unchanged; confirmed the synchronous mirror must complete BEFORE the fire-and-forget render is scheduled (no race).

### Skills SKIPPED (with proof)
- `postgres-patterns` / `db-audit` — NO migration, NO new SQL; reuses the existing `move_to_trash` RPC and `apply_disposition`. File Map has no `db/migrations/` entry.
- `python-layered-architecture` / `python-design-patterns` — no new layer, service, or abstraction; one field + one Redis method + predicate body swaps. Removing `reconcile` is subtraction, not restructuring.
- `fastapi-patterns` — no API route touched (webhook/disposition flow is aiogram-side).
- `docker-patterns` / `docker-networking-images` — no infra/compose change.
- `structured-logging` — reuses existing event pattern; new INFO event (`call_state_disposition`) mirrors the existing `call_state_answered` shape; no new contextvar/middleware.
- `python-performance` / `python-idioms` — no hot-path data-structure change; `_TRASH_VALUES` is a module-level frozenset (O(1) membership).

### Mock-server parity check
- No new Telegram Bot API method or update type is introduced. The wrong-phone toast is `callback.answer` (already served); `move_to_trash` is a Postgres RPC (not a Telegram method). **No `tests/mock_server/` change, no `/mock-sync` needed.** Task K re-confirms by grep.

---

## Spec re-review — "what result did we miss?" (every outcome covered)

| Outcome | Where covered |
|---|---|
| Called, no итог (ANSWER) | Task C — `_is_processed` False; Task D — blue. THE bug fix. |
| Called, no итог (NOANSWER/BUSY/FAIL) | Task C — False; Task D — blue. |
| System error (NOMONEY/BUSYOUT), no итог | Task C — False (disposition None); Task D — blue. |
| Not called yet / calling now | Task C — False; Task D — blue. |
| итог = reached & not trashed (ANSWER + non-trash disp) | Task D — green. |
| итог = trash (rejected/wrong_gender/not_exists/wrong_number) | Task D — red (precedence over green). |
| итог = not-reached (no_answer/busy/… ) | Task D — red. |
| reached-but-trashed (ANSWER + rejected) | Task D — red (trash arm wins). |
| Re-call after retryable итог (`_CALL_AFTER_DISPOSITIONS`) | Task B4 — `set_calling` clears disposition → blue again. |
| Wrong phone on 📞 | Task F — auto-trash `wrong_number` + Redis mirror (sync) + toast; Task C/D → done/red. |
| /start with existing batch (incl. called-without-итог) | Task G — re-render Redis batch unchanged, no DB. |
| /start, empty-list batch present (all closed) | Task G — empty 🔄 screen. |
| /start, no batch at all (first ever / post-reset) | Task G — build first batch from DB. |
| «Новый список» gate | Task C — guard now blocks until every id has итог. |
| Dead/trashed card reopened | unchanged — `ContactNotFoundError` handled gracefully (no code change; covered by existing tests). |

---

## File Structure

**Models**
- `call_bot/models/call_state.py` — add `disposition: str | None = None` to `ContactState`.

**Repositories**
- `call_bot/repositories/redis_call_state.py` — new `set_disposition`; `set_result`/`set_error` carry forward disposition; `set_calling` clears it; `get_state`/`get_batch_states` read it.

**Rendering (pure)**
- `call_bot/features/trainee/render_batch.py` — `_is_processed` → `disposition is not None`; `contact_button_style` → §2 precedence + module-level `_TRASH_VALUES`.

**Handlers**
- `call_bot/features/trainee/handlers/disposition.py` — mirror итог into Redis after a successful `apply_disposition`.
- `call_bot/features/trainee/handlers/card.py` — wrong-phone toast on `on_call`.
- `call_bot/features/trainee/handlers/start.py` — re-render-or-build; drop `reconcile` + `clear_batch`.

**Services**
- `call_bot/services/call_service.py` — wrong-phone reason `dead_number` → `wrong_number` + synchronous `set_disposition` mirror.
- `call_bot/services/batch_service.py` — delete `reconcile`; drop now-dead `_call_marker` dep + `ContactCallMarker`/`SYSTEM_ERRORS`/`CallError` imports.
- `call_bot/services/protocols.py` — remove `reconcile` from `BatchFetcher`.
- `call_bot/providers/batch.py` — drop `call_marker` param + `ContactCallMarker` import.
- `call_bot/features/trainee/templates/contact_card.py` — new bilingual `wrong_phone_trashed()` toast.

**Tests (new + migrated)**
- `tests/call_bot/repositories/test_redis_call_state.py` (or existing) — disposition read/write/carry-forward/clear.
- `tests/call_bot/features/trainee/test_render.py` — `_is_processed` truth table + colour precedence.
- `tests/call_bot/features/trainee/test_disposition_handler.py` — mirror on success / no-mirror on failure.
- `tests/call_bot/features/trainee/test_card_handlers.py` — wrong-phone toast.
- `tests/call_bot/services/test_call_service.py` — wrong-phone reason + sync mirror invariant.
- `tests/call_bot/features/trainee/test_start_handler.py` — re-render-or-build (migrate, drop reconcile).
- `tests/call_bot/services/test_batch_service.py` — delete reconcile tests.
- `tests/call_bot/features/trainee/test_done_definition_drift.py` — NEW drift-lock.

---

## Task A: Add `disposition` field to `ContactState`

**Files:**
- Modify: `call_bot/models/call_state.py`
- Test: `tests/call_bot/models/test_call_state.py` (create if absent)

- [ ] **Step 1: Write the failing test**

If `tests/call_bot/models/test_call_state.py` does not exist, create it:

```python
"""Tests for ContactState dataclass."""

from call_bot.models.call_state import ContactState
from call_bot.models.enums import Disposition


def test_contact_state_default_disposition_is_none() -> None:
    assert ContactState().disposition is None


def test_contact_state_carries_disposition() -> None:
    state = ContactState(disposition=Disposition.WRONG_NUMBER.value)
    assert state.disposition == "wrong_number"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/models/test_call_state.py -v`
Expected: FAIL — `TypeError: ContactState.__init__() got an unexpected keyword argument 'disposition'`

- [ ] **Step 3: Add the field**

In `call_bot/models/call_state.py`, add the field at the end of the dataclass (after `answered`):

```python
    answered: bool = False  # True when CALL_ANSWER webhook received
    disposition: str | None = None  # итог mirror (None = not chosen yet → "не готово")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/models/test_call_state.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/call_state.py tests/call_bot/models/test_call_state.py
git commit -m "feat(call): add disposition field to ContactState"
```

---

## Task B: Redis read/write of `disposition`

**Files:**
- Modify: `call_bot/repositories/redis_call_state.py`
- Test: `tests/call_bot/repositories/test_redis_call_state.py`

Find the existing repo test file first:

Run: `ls tests/call_bot/repositories/ | grep -i call_state`

If a file exists, append the tests below to it; otherwise create `tests/call_bot/repositories/test_redis_call_state.py` with the module skeleton:

```python
"""Tests for RedisCallState disposition read/write/carry-forward."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.models.enums import CallError
from call_bot.repositories.redis_call_state import RedisCallState

pytestmark = pytest.mark.asyncio


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


@pytest.fixture
def store(redis: FakeRedis) -> RedisCallState:
    return RedisCallState(redis)
```

- [ ] **Step 1: Write the failing tests**

```python
async def test_set_disposition_then_get_state(store: RedisCallState) -> None:
    await store.set_disposition(1, 10, "wants_program")
    state = await store.get_state(1, 10)
    assert state.disposition == "wants_program"


async def test_set_result_carries_forward_disposition(store: RedisCallState) -> None:
    await store.set_disposition(1, 10, "wants_program")
    await store.set_result(1, 10, "ANSWER", seconds_talk=12, cause=16)
    state = await store.get_state(1, 10)
    assert state.disposition == "wants_program"
    assert state.result is not None and state.result.value == "ANSWER"


async def test_set_error_carries_forward_disposition(store: RedisCallState) -> None:
    await store.set_disposition(1, 10, "wrong_number")
    await store.set_error(1, 10, CallError.WRONG_PHONE)
    state = await store.get_state(1, 10)
    assert state.disposition == "wrong_number"
    assert state.before_call_error == CallError.WRONG_PHONE


async def test_set_calling_clears_disposition(store: RedisCallState) -> None:
    await store.set_disposition(1, 10, "no_answer")
    await store.set_calling(1, 10, phone="+998901112233", started_at=100.0)
    state = await store.get_state(1, 10)
    assert state.disposition is None


async def test_get_batch_states_reads_disposition(store: RedisCallState) -> None:
    await store.set_disposition(1, 10, "rejected")
    await store.set_disposition(1, 11, "thinking")
    states = await store.get_batch_states(1, [10, 11, 12])
    assert states[10].disposition == "rejected"
    assert states[11].disposition == "thinking"
    assert states[12].disposition is None  # never set → default


async def test_default_state_has_no_disposition(store: RedisCallState) -> None:
    state = await store.get_state(1, 999)
    assert state.disposition is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/repositories/test_redis_call_state.py -k disposition -v`
Expected: FAIL — `AttributeError: 'RedisCallState' object has no attribute 'set_disposition'`

- [ ] **Step 3: Implement**

In `call_bot/repositories/redis_call_state.py`:

(a) Add the new `set_disposition` writer (mutate-pattern — preserves all other blob fields; no flag change). Place it right after `set_answered`:

```python
    async def set_disposition(
        self, telegram_id: int, contact_id: int, disposition: str
    ) -> None:
        """Mirror the chosen итог into the call-state blob.

        Mutate-pattern (like set_answered): preserves result/before_call_error/
        phone/etc. The batch list reads готово/colour from this field only — no
        DB read in render. No calling-flag change.
        """
        existing = await self._get_raw(telegram_id, contact_id)
        existing["disposition"] = disposition
        await self._save_raw(telegram_id, contact_id, existing)
        logger.info(
            "call_state_disposition",
            telegram_id=telegram_id,
            contact_id=contact_id,
            disposition=disposition,
        )
```

(b) In `set_calling`, add `"disposition": None` to the freshly built `data` dict (clears any prior итог so a re-call goes back "in work"):

```python
        data = {
            "started_at": started_at,
            "phone": phone,
            "result": None,
            "seconds_talk": 0,
            "before_call_error": None,
            "lang": lang,
            "answered": False,
            "disposition": None,
        }
```

(c) In `set_result`, carry forward the existing disposition — add to the `data` dict:

```python
            "answered": existing.get("answered", False),
            "disposition": existing.get("disposition"),
        }
```

(d) In `set_error`, carry forward the existing disposition — add to the `data` dict:

```python
            "answered": existing.get("answered", False),
            "disposition": existing.get("disposition"),
        }
```

(e) In `get_state`, read it — add to the `ContactState(...)` constructor:

```python
            answered=data.get("answered", False),
            disposition=data.get("disposition"),
        )
```

(f) In `get_batch_states`, read it — add to the per-contact `ContactState(...)` constructor:

```python
                answered=data.get("answered", False),
                disposition=data.get("disposition"),
            )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/repositories/test_redis_call_state.py -v`
Expected: PASS (all, including pre-existing tests)

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_call_state.py tests/call_bot/repositories/test_redis_call_state.py
git commit -m "feat(call): mirror disposition in redis call-state blob"
```

---

## Task C: `_is_processed` = «итог выбран» (the bug fix)

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py:21-32`
- Test: `tests/call_bot/features/trainee/test_render.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/call_bot/features/trainee/test_render.py` (imports `_is_processed`, `ContactState`, `CallResult`, `CallError`, `Disposition` are already present in that file):

```python
def test_is_processed_false_without_disposition() -> None:
    assert _is_processed(ContactState()) is False


def test_is_processed_false_when_answered_without_disposition() -> None:
    # THE bug fix: called (ANSWER) but no итог chosen → still NOT done.
    assert _is_processed(ContactState(result=CallResult.ANSWER)) is False


def test_is_processed_false_when_wrong_phone_without_disposition() -> None:
    # Wrong phone alone is no longer "done" — only a disposition is.
    assert (
        _is_processed(ContactState(before_call_error=CallError.WRONG_PHONE)) is False
    )


def test_is_processed_true_with_any_disposition() -> None:
    assert _is_processed(ContactState(disposition=Disposition.NO_ANSWER.value)) is True


def test_is_processed_true_with_disposition_even_on_system_error() -> None:
    state = ContactState(
        result=CallResult.NOMONEY, disposition=Disposition.NOT_TALKED.value
    )
    assert _is_processed(state) is True
```

Also add a consumer-level test asserting the «Новый список» guard semantics flow through (format_batch_text):

```python
def test_format_batch_text_not_all_processed_until_disposition() -> None:
    batch = [1, 2]
    states = {
        1: ContactState(disposition=Disposition.NO_ANSWER.value),
        2: ContactState(result=CallResult.ANSWER),  # called, no итог
    }
    _text, flags = format_batch_text(batch, states)
    assert flags.all_processed is False


def test_format_batch_text_all_processed_when_every_id_has_disposition() -> None:
    batch = [1, 2]
    states = {
        1: ContactState(disposition=Disposition.NO_ANSWER.value),
        2: ContactState(disposition=Disposition.WANTS_PROGRAM.value),
    }
    _text, flags = format_batch_text(batch, states)
    assert flags.all_processed is True
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_render.py -k "is_processed or all_processed" -v`
Expected: FAIL — `test_is_processed_false_when_answered_without_disposition` and `test_is_processed_false_when_wrong_phone_without_disposition` fail (old body returns True).

- [ ] **Step 3: Implement**

Replace `_is_processed` in `call_bot/features/trainee/render_batch.py` (the whole function, lines 21-32):

```python
def _is_processed(state: ContactState) -> bool:
    """Готово (processed) iff an итог (disposition) is set.

    Single source of truth used by every consumer: button colour
    (contact_button_style), the all-done flag (format_batch_text), the «Новый
    список» server guard, and the fresh-ad 📱 icon. A girl called without an
    итог stays NOT processed → blue → still in the list. Wrong phone is no
    longer special: it now receives a real bot-set итог (wrong_number) on the
    auto-trash path, so the disposition check covers it.
    """
    return state.disposition is not None
```

The `SYSTEM_ERRORS` / `CallError` imports in `render_batch.py` are still used by `contact_button_style` (changed in Task D), so leave the imports for now; Task D revisits them.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_render.py -k "is_processed or all_processed" -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/test_render.py
git commit -m "fix(call): done = итог chosen, not call result (keeps called-without-итог in list)"
```

---

## Task D: `contact_button_style` precedence (blue→red-trash→green→red)

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py:35-48`
- Test: `tests/call_bot/features/trainee/test_render.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/call_bot/features/trainee/test_render.py`:

```python
import pytest


@pytest.mark.parametrize(
    "state",
    [
        ContactState(),  # not called
        ContactState(started_at=123.0, phone="+998901112233"),  # calling
        ContactState(result=CallResult.ANSWER),  # answered, no итог
        ContactState(result=CallResult.NOANSWER),  # not reached, no итог
        ContactState(result=CallResult.NOMONEY),  # system error, no итог
        ContactState(before_call_error=CallError.WRONG_PHONE),  # wrong phone, no итог
    ],
)
def test_button_blue_until_disposition(state: ContactState) -> None:
    assert contact_button_style(state) == "primary"


def test_button_red_for_trash_disposition() -> None:
    state = ContactState(disposition=Disposition.WRONG_NUMBER.value)
    assert contact_button_style(state) == "danger"


def test_button_green_when_reached_and_not_trashed() -> None:
    state = ContactState(
        result=CallResult.ANSWER, disposition=Disposition.WANTS_PROGRAM.value
    )
    assert contact_button_style(state) == "success"


def test_button_red_for_not_reached_disposition() -> None:
    state = ContactState(
        result=CallResult.NOANSWER, disposition=Disposition.NO_ANSWER.value
    )
    assert contact_button_style(state) == "danger"


def test_button_red_when_reached_but_trashed() -> None:
    # Precedence: trash arm wins over the ANSWER/green arm.
    state = ContactState(
        result=CallResult.ANSWER, disposition=Disposition.REJECTED.value
    )
    assert contact_button_style(state) == "danger"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_render.py -k "button_" -v`
Expected: FAIL — old style returns green/danger by `result` alone, ignoring disposition (e.g. `test_button_blue_until_disposition[ContactState5]` for ANSWER returns "success").

- [ ] **Step 3: Implement**

In `call_bot/features/trainee/render_batch.py`, add a module-level frozenset of trash disposition string values near the top (after the `_DEFAULT_STATE` line), and replace `contact_button_style`:

```python
from call_bot.models.enums import CallResult, TRASH_DISPOSITIONS

_DEFAULT_STATE = ContactState()  # shared immutable instance

# Disposition string values that paint the button red regardless of reachability.
_TRASH_VALUES: frozenset[str] = frozenset(d.value for d in TRASH_DISPOSITIONS)


def contact_button_style(state: ContactState) -> str:
    """Map ContactState to a Telegram button style (explicit precedence).

    Top-down, first match wins:
      1. no итог yet                       -> "primary" (blue)
      2. итог is a trash disposition        -> "danger"  (red)
      3. reached (ANSWER) + non-trash итог  -> "success" (green)
      4. otherwise (not reached + итог)     -> "danger"  (red)
    """
    if state.disposition is None:
        return "primary"
    if state.disposition in _TRASH_VALUES:
        return "danger"
    if state.result == CallResult.ANSWER:
        return "success"
    return "danger"
```

Now reconcile the imports: `_is_processed` (Task C) no longer uses `SYSTEM_ERRORS` or `CallError`, and `contact_button_style` no longer uses `SYSTEM_ERRORS`. Update the import line in `render_batch.py`:

- Before: `from call_bot.models.enums import SYSTEM_ERRORS, CallError, CallResult`
- After: `from call_bot.models.enums import CallResult, TRASH_DISPOSITIONS`

(Add the `TRASH_DISPOSITIONS` import as shown above; remove `SYSTEM_ERRORS` and `CallError`. Keep `CallResult` — still used in the precedence. `CallError` import was only used by the old `_is_processed`/`contact_button_style`; confirm no other use in the file with `grep -n "CallError\|SYSTEM_ERRORS" call_bot/features/trainee/render_batch.py` — expect zero hits after the edit.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_render.py -v`
Expected: PASS (whole file — also fix any pre-existing colour test that asserted the OLD result-only behaviour; update those expectations to the new precedence, or delete if now redundant with the parametrized test).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/test_render.py
git commit -m "feat(call): button colour by disposition precedence (blue→trash-red→green→red)"
```

---

## Task E: Disposition handler mirrors итог into Redis

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Test: `tests/call_bot/features/trainee/test_disposition_handler.py`

- [ ] **Step 1: Write the failing tests**

Open `tests/call_bot/features/trainee/test_disposition_handler.py` and inspect how `_on_disposition` is invoked (it takes positional args: `callback, callback_data, callback_answer, disposition_service, card_fetcher, settings`). The new signature inserts `call_state` after `card_fetcher`. Add:

```python
from unittest.mock import AsyncMock

from call_bot.errors import PipelineEntryWriteError


async def test_disposition_mirrors_to_redis_on_success(
    # reuse the file's existing fixtures/builders for callback, callback_data,
    # callback_answer, disposition_service (DispositionApplier mock),
    # card_fetcher (CardDataFetcher mock returning CardData), settings
    ...
) -> None:
    call_state = AsyncMock()
    await _on_disposition(
        callback,
        callback_data,  # value=Disposition.NO_ANSWER, contact_id=10
        callback_answer,
        disposition_service,
        card_fetcher,
        call_state,
        settings,
    )
    disposition_service.apply_disposition.assert_awaited_once()
    call_state.set_disposition.assert_awaited_once_with(
        callback.from_user.id, 10, "no_answer"
    )


async def test_disposition_does_not_mirror_on_db_failure(...) -> None:
    call_state = AsyncMock()
    disposition_service.apply_disposition.side_effect = PipelineEntryWriteError("boom")
    await _on_disposition(
        callback,
        callback_data,
        callback_answer,
        disposition_service,
        card_fetcher,
        call_state,
        settings,
    )
    call_state.set_disposition.assert_not_awaited()
```

> Executor note: fill the `...` by copying the Arrange block from the existing happy-path test in this file (same callback/card_fetcher/settings setup). Keep one concept per test.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -k mirror -v`
Expected: FAIL — `_on_disposition` does not accept a `call_state` argument / has no mirror.

- [ ] **Step 3: Implement**

In `call_bot/features/trainee/handlers/disposition.py`:

(a) Add the import:

```python
from call_bot.repositories.redis_call_state import RedisCallState
```

(b) Change `_on_disposition` to accept `call_state` (after `card_fetcher`) and mirror after a successful `apply_disposition`, BEFORE the fire-and-forget render:

```python
async def _on_disposition(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    callback_answer: CallbackAnswer,
    disposition_service: DispositionApplier,
    card_fetcher: CardDataFetcher,
    call_state: RedisCallState,
    settings: Settings,
) -> None:
```

After the `except PipelineEntryWriteError: ... return` block, and before `patched_contact = ...`, insert:

```python
    # Mirror итог into Redis synchronously so the batch list renders готово +
    # colour from Redis only (no DB read in render). DB write already committed.
    await call_state.set_disposition(telegram_id, contact_id, disposition)

```

(c) Update the `@inject` wrapper `on_disposition` to resolve `RedisCallState` and pass it through:

```python
    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        disposition_service: FromDishka[DispositionApplier],
        card_fetcher: FromDishka[CardDataFetcher],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            settings,
        )
```

(DI count: 5 `FromDishka` deps — at the limit, acceptable per `handlers.md` §2.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -v`
Expected: PASS (update any pre-existing happy-path test that calls `_on_disposition` positionally to insert the `call_state` mock argument).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py tests/call_bot/features/trainee/test_disposition_handler.py
git commit -m "feat(call): mirror итог into redis on disposition click"
```

---

## Task F: Wrong phone → итог `wrong_number` (sync mirror) + toast

**Files:**
- Modify: `call_bot/services/call_service.py:106-114`
- Modify: `call_bot/features/trainee/templates/contact_card.py`
- Modify: `call_bot/features/trainee/handlers/card.py` (`handle_on_call`)
- Test: `tests/call_bot/services/test_call_service.py`, `tests/call_bot/features/trainee/test_card_handlers.py`, `tests/call_bot/features/trainee/test_render.py` (template UZ branch)

### F1 — service: reason `wrong_number` + synchronous mirror

- [ ] **Step 1: Write the failing test**

In `tests/call_bot/services/test_call_service.py`, find the existing wrong-phone test (it sets `call_initiator.direct_call.side_effect = WrongPhoneError(...)`). Add:

```python
async def test_wrong_phone_trashes_with_wrong_number_and_mirrors_disposition(
    # reuse the file's CallService fixture + mocks for
    # call_initiator (raises WrongPhoneError), call_state, disposition_writer,
    # manager_reader (returns a manager with sip_line)
    ...
) -> None:
    state = await service.call(telegram_id=1, contact_id=10, phone="+998901112233")

    assert state.before_call_error == CallError.WRONG_PHONE
    disposition_writer.move_to_trash.assert_awaited_once_with(
        10, trash_reason="wrong_number", trashed_by=0
    )
    # INVARIANT: итог is mirrored to Redis synchronously, before any render.
    call_state.set_disposition.assert_awaited_once_with(1, 10, "wrong_number")
```

> Executor note: if `call_state` in this test is a real `RedisCallState` over fakeredis rather than an `AsyncMock`, assert via `await call_state.get_state(1, 10)` instead: `state2.disposition == "wrong_number"` and `state2.before_call_error == CallError.WRONG_PHONE`.

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/services/test_call_service.py -k wrong_phone -v`
Expected: FAIL — `move_to_trash` was called with `trash_reason="dead_number"`, and `set_disposition` was never called.

- [ ] **Step 3: Implement**

In `call_bot/services/call_service.py`, add the import:

```python
from call_bot.models.enums import CallError, Disposition
```

(the file already imports `CallError`; add `Disposition` to that line).

Replace the wrong-phone arm of the `if error is not None:` block (lines 106-114):

```python
        if error is not None:
            if error == CallError.WRONG_PHONE:
                await self._disposition_writer.move_to_trash(
                    contact_id,
                    trash_reason=Disposition.WRONG_NUMBER.value,
                    trashed_by=0,
                )
                # Bot-set итог: mirror synchronously so the batch list marks her
                # готово + red from Redis only. Must run before the handler's
                # fire-and-forget render (no race).
                await self._call_state.set_disposition(
                    telegram_id, contact_id, Disposition.WRONG_NUMBER.value
                )
            await self._call_state.set_error(telegram_id, contact_id, error)
            return ContactState(before_call_error=error)
```

(Order: `set_disposition` then `set_error`. `set_error` carries the disposition forward (Task B-d), so the final blob has BOTH `disposition="wrong_number"` and `before_call_error=WRONG_PHONE`.)

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/services/test_call_service.py -k wrong_phone -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/call_service.py tests/call_bot/services/test_call_service.py
git commit -m "fix(call): wrong phone trashes as wrong_number + mirrors итог to redis"
```

### F2 — template + handler toast

- [ ] **Step 6: Write the failing template + handler tests**

Template UZ-branch test — add to `tests/call_bot/features/trainee/test_render.py` (or the templates test file for contact_card if one exists; check with `ls tests/call_bot/templates/ 2>/dev/null` / `grep -rl ContactCardTemplates tests/`):

```python
from libs.i18n import _lang_var
from call_bot.features.trainee.templates.contact_card import ContactCardTemplates


def test_wrong_phone_trashed_toast_ru_uz() -> None:
    _lang_var.set("ru")
    ru = ContactCardTemplates.wrong_phone_trashed()
    _lang_var.set("uz")
    uz = ContactCardTemplates.wrong_phone_trashed()
    _lang_var.set("ru")  # restore
    assert ru and uz and ru != uz
```

Handler test — add to `tests/call_bot/features/trainee/test_card_handlers.py`:

```python
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallError
from call_bot.features.trainee.templates.contact_card import ContactCardTemplates


async def test_on_call_wrong_phone_shows_trash_toast(...) -> None:
    contact_caller.call.return_value = ContactState(
        before_call_error=CallError.WRONG_PHONE
    )
    await handle_on_call(
        bot=bot,
        telegram_id=1,
        contact_id=10,
        callback_answer=callback_answer,
        contact_caller=contact_caller,
        card_fetcher=card_fetcher,
        webapp_url="",
    )
    assert callback_answer.text == ContactCardTemplates.wrong_phone_trashed()
```

> Executor note: copy the Arrange block (bot/contact_caller/card_fetcher/callback_answer mocks) from the existing happy-path `handle_on_call` test in the file.

- [ ] **Step 7: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_card_handlers.py -k wrong_phone tests/call_bot/features/trainee/test_render.py -k wrong_phone_trashed -v`
Expected: FAIL — `AttributeError: ... has no attribute 'wrong_phone_trashed'`.

- [ ] **Step 8: Implement template**

In `call_bot/features/trainee/templates/contact_card.py`, add a staticmethod near `call_initiated` (RU/UZ bilingual via `_t`; UZ must read naturally — verify the file already imports `_t` from `libs.i18n`):

```python
    @staticmethod
    def wrong_phone_trashed() -> str:
        return _t(
            ru="Неверный номер — контакт перемещён в корзину",
            uz="Notoʻgʻri raqam — kontakt savatga koʻchirildi",
        )
```

- [ ] **Step 9: Implement handler toast**

In `call_bot/features/trainee/handlers/card.py`, in `handle_on_call`, replace the trailing toast block:

```python
    if new_state.started_at is not None:
        callback_answer.text = ContactCardTemplates.call_initiated()
    elif new_state.before_call_error == CallError.WRONG_PHONE:
        callback_answer.text = ContactCardTemplates.wrong_phone_trashed()
```

Add the import at the top of `card.py`:

```python
from call_bot.models.enums import CallError
```

- [ ] **Step 10: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_card_handlers.py tests/call_bot/features/trainee/test_render.py -k "wrong_phone or wrong_phone_trashed" -v`
Expected: PASS

- [ ] **Step 11: Commit**

```bash
git add call_bot/features/trainee/templates/contact_card.py call_bot/features/trainee/handlers/card.py tests/call_bot/features/trainee/test_card_handlers.py tests/call_bot/features/trainee/test_render.py
git commit -m "feat(call): bilingual toast when wrong phone auto-trashed"
```

---

## Task G: `/start` re-renders the stable batch (or builds first); no DB

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py:75-173`
- Test: `tests/call_bot/features/trainee/test_start_handler.py`

- [ ] **Step 1: Write the failing tests**

Migrate `tests/call_bot/features/trainee/test_start_handler.py`: remove every `batch_service.reconcile = AsyncMock(...)` line and every `reconcile.assert_*`. Then add the three behaviour tests below. Inspect the file's existing fixtures (`trainee_session`, `call_state`, `batch_service`, `main_msg`, `settings` mocks) and reuse them.

```python
async def test_start_rerenders_existing_batch_without_db(...) -> None:
    # Arrange: a batch already present in Redis incl. a called-without-итог id.
    trainee_session.get_batch = AsyncMock(return_value=[10, 11])
    trainee_session.get_batch_ad_fresh = AsyncMock(return_value=set())
    call_state.get_batch_states = AsyncMock(
        return_value={
            10: ContactState(disposition="no_answer"),
            11: ContactState(result=CallResult.ANSWER),  # called, NO итог
        }
    )
    await handle_cmd_start(...)
    # Stable list: build branch never touched the DB.
    batch_service.load_batch.assert_not_called()
    main_msg.install_main.assert_awaited_once()
    # The called-without-итог id stays — batch was not cleared/rebuilt.
    trainee_session.clear_batch.assert_not_called()


async def test_start_empty_batch_present_shows_refresh_screen(...) -> None:
    trainee_session.get_batch = AsyncMock(return_value=[])  # present but empty
    trainee_session.get_batch_ad_fresh = AsyncMock(return_value=set())
    await handle_cmd_start(...)
    batch_service.load_batch.assert_not_called()
    main_msg.install_main.assert_awaited_once()  # empty 🔄 screen


async def test_start_builds_first_batch_when_none(...) -> None:
    trainee_session.get_batch = AsyncMock(return_value=None)  # absent
    # batch_service.load_batch returns a BatchResult with contacts; reuse the
    # file's existing build-batch fixture/return value.
    await handle_cmd_start(...)
    batch_service.load_batch.assert_awaited_once()
    main_msg.install_main.assert_awaited_once()
```

Also keep/adjust the existing "BatchExhaustedError → empty screen" test, but it now applies ONLY to the no-batch build branch (`get_batch` returns `None`, `load_batch` raises `BatchExhaustedError`).

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_start_handler.py -v`
Expected: FAIL — current `handle_cmd_start` always calls `reconcile` + `clear_batch` + `load_batch`; the re-render tests fail on `load_batch.assert_not_called()`.

- [ ] **Step 3: Implement**

In `call_bot/features/trainee/handlers/start.py`, edit `handle_cmd_start`. Update the imports at the top to use `build_batch_content` (and drop `format_batch_text`/`build_batch_keyboard` if now unused — verify):

```python
from call_bot.features.trainee.render_batch import (
    build_batch_content,
    empty_batch_content,
)
```

Replace the tail of `handle_cmd_start` — everything from the `await batch_service.reconcile(telegram_id)` line down to the end of the function — with:

```python
    # /start NEVER touches the DB and NEVER mutates an existing list. The batch
    # is a stable set of ids in Redis; even called-without-итог ids stay.
    await trainee_session.save_current_contact_id(telegram_id, None)
    await trainee_session.save_adding_contact(telegram_id, False)

    batch = await trainee_session.get_batch(telegram_id)
    if batch is not None:
        # Batch field present (even an empty list = "all closed" screen) -> just
        # re-render from Redis.
        states = await call_state.get_batch_states(telegram_id, batch)
        fresh = await trainee_session.get_batch_ad_fresh(telegram_id)
        text, kb = build_batch_content(
            batch,
            states,
            webapp_url=settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh),
        )
        anchor_id, main_id = await main_msg.install_main(
            telegram_id,
            content_text=text,
            content_kb=kb,
        )
        logger.info(
            "trainee_started",
            telegram_id=telegram_id,
            anchor_msg_id=anchor_id,
            main_msg_id=main_id,
            batch_size=len(batch),
            rebuilt=False,
        )
        return

    # No batch in Redis (first /start ever, or after a hard reset) -> build one.
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    try:
        result = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        text, kb = empty_batch_content()
        await main_msg.install_main(
            telegram_id,
            content_text=text,
            content_kb=kb,
        )
        logger.info("trainee_started_empty", telegram_id=telegram_id)
        return

    batch, fresh_ids = await BatchService.persist_batch_result(
        trainee_session, telegram_id, result
    )
    states = await call_state.get_batch_states(telegram_id, batch)
    text, kb = build_batch_content(
        batch,
        states,
        webapp_url=settings.call.webapp_url,
        fresh_ad_ids=fresh_ids,
    )
    anchor_id, main_id = await main_msg.install_main(
        telegram_id,
        content_text=text,
        content_kb=kb,
    )
    logger.info(
        "trainee_started",
        telegram_id=telegram_id,
        anchor_msg_id=anchor_id,
        main_msg_id=main_id,
        batch_size=len(batch),
        rebuilt=True,
    )
```

Notes for the executor:
- This DELETES the `await batch_service.reconcile(telegram_id)` call and the `await trainee_session.clear_batch(telegram_id)` call.
- `BatchService` is still imported (used via `persist_batch_result`); `BatchFetcher` type on the param stays.
- The module docstring (lines 1-12) mentions "reconcile" — update it to describe re-render-or-build.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_start_handler.py tests/call_bot/features/trainee/test_start_handler_batch_delete.py tests/call_bot/features/trainee/test_start_handler_block.py -v`
Expected: PASS (migrate `test_start_handler_batch_delete.py:101` `bs.reconcile = AsyncMock(...)` too — remove it; that test only asserts the delete behaviour which is unchanged).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py tests/call_bot/features/trainee/test_start_handler.py tests/call_bot/features/trainee/test_start_handler_batch_delete.py
git commit -m "feat(call): /start re-renders stable batch or builds first; no DB, no reconcile"
```

---

## Task H: Delete `reconcile` (subtractive) + dead deps

**Files:**
- Modify: `call_bot/services/batch_service.py`
- Modify: `call_bot/services/protocols.py:58`
- Modify: `call_bot/providers/batch.py`
- Test: `tests/call_bot/services/test_batch_service.py` (delete reconcile tests)

- [ ] **Step 1: Delete the reconcile tests first (red→green by removal)**

In `tests/call_bot/services/test_batch_service.py`, delete every test that calls `service.reconcile(...)` (the 7 tests around lines 231-410). Also remove now-unused `call_marker` wiring from the `BatchService(...)` construction in that file's fixture(s) (the `call_marker=` kwarg) — see Step 3.

- [ ] **Step 2: Run the file to see what still references reconcile / call_marker**

Run: `grep -n "reconcile\|call_marker\|mark_called" tests/call_bot/services/test_batch_service.py`
Expected: zero hits after the deletions (fix any stragglers).

- [ ] **Step 3: Implement the removal**

(a) `call_bot/services/batch_service.py`:
- Delete the entire `reconcile` method (lines 182-214).
- Remove `_call_marker` from `__slots__`, the `call_marker: ContactCallMarker` constructor param, and the `self._call_marker = call_marker` assignment.
- Remove now-unused imports: `from call_bot.models.enums import SYSTEM_ERRORS, CallError` and `ContactCallMarker` from the `repositories.protocols` import group.
- Verify nothing else in the file uses them: `grep -n "SYSTEM_ERRORS\|CallError\|_call_marker\|ContactCallMarker" call_bot/services/batch_service.py` → expect zero hits.
- Update the class docstring (line 31) from "Assigns contact batches and reconciles on session reset." to "Assigns contact batches (priority ad-leads first) and resumes existing ones."

(b) `call_bot/services/protocols.py`: delete the `reconcile` method from the `BatchFetcher` Protocol (line 58):

```python
    async def resume_batch(self, telegram_id: int) -> BatchResult | None: ...

    async def release_and_get_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult: ...

    async def load_batch(
        self,
        telegram_id: int,
        last_contact_id: int | None,
    ) -> BatchResult: ...
```

(c) `call_bot/providers/batch.py`: remove the `call_marker` param + its import:
- Delete `ContactCallMarker` from the `repositories.protocols` import.
- Delete the `call_marker: ContactCallMarker,` line from `batch_service(...)`.
- Delete `call_marker=call_marker,` from the `BatchService(...)` call.

- [ ] **Step 4: Run the full call_bot suite**

Run: `pytest tests/call_bot/ -q`
Expected: PASS (DI container still resolves `BatchService`/`BatchFetcher`; no reconcile references remain).

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/batch_service.py call_bot/services/protocols.py call_bot/providers/batch.py tests/call_bot/services/test_batch_service.py
git commit -m "refactor(call): remove dead reconcile path + its call_marker dep"
```

---

## Task I: Drift-lock — single "done" definition, reconcile gone

**Files:**
- Create: `tests/call_bot/features/trainee/test_done_definition_drift.py`

- [ ] **Step 1: Write the drift-lock test**

```python
"""Drift-lock: 'готово' has ONE definition and reconcile is gone.

These are source-greps (not behaviour) — they fail loudly if a future change
reintroduces a duplicated done-check or resurrects the reconcile path.
"""

from pathlib import Path

_CALL_BOT = Path(__file__).resolve().parents[4] / "call_bot"


def _read(rel: str) -> str:
    return (_CALL_BOT / rel).read_text(encoding="utf-8")


def test_is_processed_defined_exactly_once() -> None:
    hits = [
        p
        for p in _CALL_BOT.rglob("*.py")
        if "def _is_processed(" in p.read_text(encoding="utf-8")
    ]
    assert len(hits) == 1, f"_is_processed must be defined once, found: {hits}"


def test_is_processed_checks_disposition() -> None:
    body = _read("features/trainee/render_batch.py")
    assert "return state.disposition is not None" in body


def test_new_batch_guard_uses_is_processed_not_inline_check() -> None:
    body = _read("features/trainee/handlers/batch.py")
    assert "_is_processed(" in body
    # No inline done-check that bypasses the single predicate.
    assert "state.disposition" not in body
    assert ".result is None" not in body


def test_reconcile_is_gone() -> None:
    for p in _CALL_BOT.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "reconcile" not in text, f"reconcile resurfaced in {p}"
```

> Executor note: confirm `parents[4]` resolves to the repo root from this test's path (`tests/call_bot/features/trainee/test_done_definition_drift.py` → 4 levels up = repo root). Adjust the index if `pytest -q` reports a path error.

- [ ] **Step 2: Run the test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_done_definition_drift.py -v`
Expected: PASS (after Tasks C/H landed). If `test_reconcile_is_gone` fails, grep the named file and finish the Task H removal.

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/features/trainee/test_done_definition_drift.py
git commit -m "test(call): drift-lock single done-definition + reconcile removed"
```

---

## Task J: Full suite green

**Files:** none (verification gate)

- [ ] **Step 1: Run the default scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS. Fix any test that still constructs `BatchService(call_marker=...)`, calls `reconcile`, or asserts the OLD colour/done behaviour (search: `grep -rn "reconcile\|call_marker=" tests/call_bot/`).

- [ ] **Step 2: Run the E2E obzvon scenarios (if any touch /start or disposition)**

Run: `pytest tests/call_bot/scenarios/ -q`
Expected: PASS. The most likely break is a scenario that expected called-without-итог to drop out on /start — update its assertion to "stays in the list, blue".

- [ ] **Step 3: Commit any test migrations**

```bash
git add -A
git commit -m "test(call): migrate suite to done-by-disposition behaviour"
```

---

## Task K: Spec sync (FINAL task of Execute — UPDATE existing pairs, no new files)

**Files:**
- Modify: `docs/call/batch-list.md` + `docs/call/system/batch-list.md`
- Modify: `docs/call/disposition.md` + `docs/call/system/disposition.md`
- Modify: `docs/call/calling.md` + `docs/call/system/calling.md`
- Modify: `docs/call/refresh.md` + `docs/call/system/refresh.md`

This is documentation only — no checkbox TDD; do it as one reviewed change at the end. Rules: manager specs are **English prose + screen mock-ups**, with **every RU/UZ on-screen string in a `## Все строки (RU / UZ)` table**, UZ taken VERBATIM from the rendering code. The Cyrillic-outside-tables drift-lock (`tests/libs/docs/test_docs_flat_clean.py`) applies — run it after editing.

- [ ] **Step 1: Source the new/changed RU/UZ strings from code**

Run: `grep -n "_t(" call_bot/features/trainee/templates/contact_card.py | head -60`
Capture the verbatim UZ for the NEW `wrong_phone_trashed()` string (added in Task F) plus any disposition/button labels already referenced by these specs.

- [ ] **Step 2: Update `docs/call/batch-list.md` (+ system)**

Manager (`docs/call/batch-list.md`): state the rules in English prose —
- "Готово = an итог is chosen." The list never drops a girl on its own; a girl called without an итог stays in the list.
- Button colour: blue until an итог is chosen; then red for trash итог, green if reached and kept, red otherwise.
- «Обновить / Новый список» appears only when EVERY girl has an итог; it brings the next set.
- `/start` just re-draws the current list (or brings the first one if there is none) — it changes nothing.
Add the new `wrong_phone_trashed` toast to the `## Все строки (RU / UZ)` table.

System (`docs/call/system/batch-list.md`): document the single `_is_processed = disposition is not None` predicate and its 4 consumers; the `contact_button_style` precedence (blue → trash-red → green → red, `_TRASH_VALUES`); the stable Redis `batch` field (present-incl-empty vs absent); `/start` re-render-or-build flow; `reconcile` removed; «Новый список» server guard via `_is_processed`.

- [ ] **Step 3: Update `docs/call/disposition.md` (+ system)**

Manager: итог is saved immediately; the list updates its colour right away.
System: disposition write path = synchronous DB (`apply_disposition`) THEN Redis mirror (`set_disposition`); on `PipelineEntryWriteError` no mirror (bilingual toast + `logger.exception`); `set_calling` clears the mirror, `set_result`/`set_error` carry it forward.

- [ ] **Step 4: Update `docs/call/calling.md` + `docs/call/refresh.md` (+ system)**

`calling.md`: wrong phone → bot moves the contact to trash automatically with a short notification; the girl is marked done (red) and leaves on the next «Обновить». Add the toast string to its RU/UZ table.
`calling.md` system: wrong-phone path = `move_to_trash(wrong_number)` + synchronous `set_disposition("wrong_number")` + `set_error(WRONG_PHONE)`; reason changed from `dead_number` to `wrong_number`.
`refresh.md`: confirm `/start` and «Обновить» wording matches the new stable-list behaviour; correct any text that implied /start rebuilds from the DB.

- [ ] **Step 5: Run the docs drift-lock**

Run: `pytest tests/libs/docs/ -v`
Expected: PASS (no Cyrillic outside the RU/UZ tables; flat specs stay clean prose).

- [ ] **Step 6: Commit**

```bash
git add docs/call/
git commit -m "docs(call): sync batch-list/disposition/calling/refresh specs to done-by-disposition"
```

---

## Phase completion (per `.claude/rules/development-plan.md`)

After Execute + Post-work are done and the suite is green, **delete the phase's backlog row** from `.claude/rules/development-plan.md` (the `### call_bot` row "обзвон «готово = выбран итог» (done-by-disposition) …"). This is the ONLY allowed edit to that file.

---

## Self-review (done by the planner)

- **Spec coverage:** every outcome in the "Spec re-review" table maps to a task (A–K). ✓
- **Placeholders:** the only `...` are explicit "reuse the existing fixture/Arrange block" executor notes in handler tests, each with a concrete instruction — no logic is left undefined. ✓
- **Type consistency:** `set_disposition(telegram_id, contact_id, disposition: str)` used identically in Tasks B/E/F; `disposition` stored/read as the string value of `Disposition` (e.g. `"wrong_number"`); `_TRASH_VALUES: frozenset[str]`; `_is_processed`/`contact_button_style` signatures unchanged. ✓
- **Sequencing:** additive (A, B) → switch predicates (C, D) → mirror writers (E, F) → /start (G) → subtractive (H) → drift-lock (I) → green (J) → docs (K). Each task leaves the suite green. ✓
