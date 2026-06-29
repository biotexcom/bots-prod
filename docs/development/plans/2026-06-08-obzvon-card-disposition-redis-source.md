# Обзвон — card reads итог from Redis (one source of truth) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Run in MAIN CONTEXT — subagents are FORBIDDEN for Execute (per `.claude/rules/development-plan.md`).

**Goal:** Stop the obzvon card and batch list from reading the итог (disposition) from two different stores; make Redis `ContactState` the single render source so a re-call can never re-freeze a trainee's list.

**Architecture:** Extract every "ContactState → UI" decision into one pure module `call_bot/features/trainee/call_state_view.py` (Variant B). The card stops reading `contact.disposition` (DB) and reads `selected_disposition(call_state)` (Redis) — the same field the list already uses. The DB итог keeps being written for business/analytics; it is simply no longer a render input. A re-call clears the Redis итог → card shows disposition buttons again → trainee re-sets → готово.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka, Redis (`RedisCallState` hash), structlog, pytest-asyncio. No DB/migration/Redis-schema change.

---

## Read before executing — skill audit trail (MANDATORY)

Skills READ in main context for this plan:
- **python-layered-architecture** — placing a new pure-view module in `features/trainee/`; confirmed it stays presentation-layer, no I/O, no upward imports.
- **python-design-patterns** — "modules are namespaces, not classes of staticmethods"; the new file is a module of pure functions, no class/abstraction (YAGNI).
- **python-idioms** — guard clauses + EAFP for the `Disposition(str)` conversion (`try/except ValueError`), truthiness (`if not raw:`).
- **error-handling-patterns** — `selected_disposition` narrows to `except ValueError` (never bare), does not swallow silently (logs `warning`), returns `None` as graceful degradation (mirrors existing `_parse_call_result`).
- **python-testing-strategies** — unit tests for pure functions; AsyncMock + monkeypatch for the handler render-capture test; no MockTelegramBot infra needed because `build_card_content` is pure.
- **test-quality** — parametrized edge cases for `selected_disposition` (valid / empty / unknown) and `button_style` 4-branch precedence; the re-call regression is the mutation-killing test for the fix.

Skills SKIPPED (with proof):
- **python-performance** — pure funcs called once per render exactly as before; File Map has no loops/data-structure change.
- **postgres-patterns** — "No DB schema change. No migration." in the design; no SQL/repo touched.
- **async-python-patterns** — reuses existing `fire_and_forget_render` unchanged; no new task/cancellation/lock.
- **fastapi-patterns** — webhook + webapp render paths funnel through `build_card_content` unchanged; no route/schema edit (verified: `webhook_card_renderer.py`, `api/routes/webapp/form.py` both call `render_card` → `build_card_content`).
- **docker-patterns / docker-networking-images** — no Docker/compose/deploy change.
- **redis-patterns** — `disposition` field already exists in the blob + `ContactState`; no new key/op/data-structure.
- **telegram-features** — no new Bot API surface / callback / FSM / keyboard; render output byte-identical except the итог origin.
- **structured-logging** — only one `warning` log mirroring the existing `_parse_call_result` pattern; no new flow/contextvars/event registry; logging rules already loaded via `CLAUDE.md`.

---

## File Structure

Created:
- `call_bot/features/trainee/call_state_view.py` — pure "ContactState → UI" functions (the single decision module).
- `tests/call_bot/features/trainee/test_call_state_view.py` — unit tests for the module.
- `tests/call_bot/features/trainee/test_card_disposition_redis_source.py` — behaviour regression (`build_card_content` reads Redis).

Modified:
- `call_bot/features/trainee/render_batch.py` — import `is_processed` / `button_style` from `call_state_view`; drop local copies (`_is_processed`, `contact_button_style`, `_TRASH_VALUES`).
- `call_bot/features/trainee/handlers/batch.py` — import `is_processed` from `call_state_view` (was `_is_processed` from `render_batch`).
- `call_bot/features/trainee/render_card.py` — **THE FIX**: `build_card_content` reads `selected_disposition(data.call_state)`; import predicates from `call_state_view`; drop local `_NO_CALL_COMBOS` / `_CALL_AFTER_DISPOSITIONS` / `_show_call_after_result`.
- `call_bot/features/trainee/handlers/disposition.py` — patch `call_state` (not `contact`) for the post-итог render.
- `tests/call_bot/features/trainee/test_render.py` — update imports/names (`_is_processed`→`is_processed`, `contact_button_style`→`button_style`, from `call_state_view`).
- `tests/call_bot/features/trainee/test_render_disposition.py` — same import/name update.
- `tests/call_bot/features/trainee/test_done_definition_drift.py` — retarget drift-locks to `call_state_view.py` + new "card reads Redis not DB" drift-lock.
- `tests/call_bot/features/trainee/test_disposition_handler.py` — add real-handler render-capture test (proves call_state is patched, contact is not).
- `docs/call/disposition.md` + `docs/call/calling.md` (manager) and their `docs/call/system/*` twins — spec sync (FINAL task).

---

## Key facts grounded from code (read before editing)

- `ContactState.disposition: str | None` (Redis mirror; stores the enum **value** string). `Contact.disposition: Disposition | None` (`libs/models/contact.py:28`, re-exported by `call_bot/models/contact.py`).
- `Disposition` is a `StrEnum` (`libs/models/enums.py:61`) — a `Disposition` member compares/serialises as its value string. `Disposition("no_answer")` → `Disposition.NO_ANSWER`; `Disposition("garbage")` raises `ValueError`.
- `format_card_text(contact, call_state, disposition, *, phones)` signature is **unchanged**; only its caller `build_card_content` changes which value it passes as `disposition`.
- ALL 6 card render entry points funnel through `build_card_content` (`render_card.py`, `tab_render_coordinator.py:307`, `handlers/card.py`, `handlers/disposition.py`, `services/webhook_card_renderer.py`, `api/routes/webapp/form.py`) → the §1 one-line change covers every path.
- `_CALL_AFTER_DISPOSITIONS = {NOT_TALKED, NO_AUDIO, NO_ANSWER, BUSY}` — only these 4 итоги keep the 📞, so only they can be re-called. Trash/hot/warm итоги hide 📞 → no re-call path.
- Existing drift-lock `test_done_definition_drift.py` greps the literal `def _is_processed(` and `return state.disposition is not None` in `render_batch.py`, and `_is_processed(` in `handlers/batch.py` — these MUST be retargeted in Task 1 or they fail.

---

### Task 1: `call_state_view.py` (готово/colour side) + rewire list

Move the готово/colour predicates into one module and add the new `selected_disposition` accessor. Rewire the batch list + its guard atomically (no transient duplicate of готово). Retarget the drift-lock.

**Files:**
- Create: `call_bot/features/trainee/call_state_view.py`
- Create: `tests/call_bot/features/trainee/test_call_state_view.py`
- Modify: `call_bot/features/trainee/render_batch.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `tests/call_bot/features/trainee/test_done_definition_drift.py`
- Modify: `tests/call_bot/features/trainee/test_render.py`
- Modify: `tests/call_bot/features/trainee/test_render_disposition.py`

- [ ] **Step 1: Write the failing unit tests for the new module**

Create `tests/call_bot/features/trainee/test_call_state_view.py`:

```python
"""Unit tests for the ContactState → UI decision module."""

from structlog.testing import capture_logs

from call_bot.features.trainee.call_state_view import (
    button_style,
    is_processed,
    selected_disposition,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult, Disposition


class TestSelectedDisposition:
    def test_none_when_empty(self) -> None:
        assert selected_disposition(ContactState()) is None

    def test_returns_enum_for_valid_value(self) -> None:
        state = ContactState(disposition=Disposition.NO_ANSWER.value)
        assert selected_disposition(state) is Disposition.NO_ANSWER

    def test_unknown_value_returns_none_and_warns(self) -> None:
        state = ContactState(disposition="not_a_real_disposition")
        with capture_logs() as logs:
            assert selected_disposition(state) is None
        assert any(e["event"] == "unknown_disposition" for e in logs)


class TestIsProcessed:
    def test_false_without_disposition(self) -> None:
        assert is_processed(ContactState(result=CallResult.NOANSWER, cause=16)) is False

    def test_true_with_disposition(self) -> None:
        state = ContactState(disposition=Disposition.THINKING.value)
        assert is_processed(state) is True


class TestButtonStyle:
    def test_no_itog_is_primary(self) -> None:
        assert button_style(ContactState(result=CallResult.ANSWER, cause=16)) == "primary"

    def test_trash_itog_is_danger(self) -> None:
        state = ContactState(disposition=Disposition.WRONG_NUMBER.value)
        assert button_style(state) == "danger"

    def test_answered_non_trash_is_success(self) -> None:
        state = ContactState(
            result=CallResult.ANSWER, disposition=Disposition.WANTS_PROGRAM.value
        )
        assert button_style(state) == "success"

    def test_not_reached_with_itog_is_danger(self) -> None:
        state = ContactState(
            result=CallResult.NOANSWER, disposition=Disposition.NO_ANSWER.value
        )
        assert button_style(state) == "danger"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_call_state_view.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.features.trainee.call_state_view'`.

- [ ] **Step 3: Create the new module**

Create `call_bot/features/trainee/call_state_view.py`:

```python
"""ContactState → UI semantics — pure view functions (no I/O).

Single home for every render decision derived from the Redis call state, so the
contact card and the batch list can never diverge on what "готово"/итог means.
Both renderers import from here; neither re-derives the rules locally.

Redis ``ContactState`` is the SINGLE source of truth for what the obzvon UI
renders. The DB stays the durable business record and is never read back for the
in-session card/list render — see ``selected_disposition``.
"""

from __future__ import annotations

import structlog

from call_bot.models.call_state import ContactState
from call_bot.models.enums import TRASH_DISPOSITIONS, CallResult, Disposition

logger = structlog.get_logger(__name__)

# Disposition string values that paint the list button red regardless of reach.
_TRASH_VALUES: frozenset[str] = frozenset(d.value for d in TRASH_DISPOSITIONS)


def selected_disposition(state: ContactState) -> Disposition | None:
    """The итог the obzvon UI renders, taken from Redis call state ONLY.

    Source-of-truth accessor. ``ContactState.disposition`` is stored as the raw
    enum *value* string; convert it back to ``Disposition`` so callers keep a
    typed value. An empty/unknown string yields ``None`` (never raises) — same
    defensive pattern as ``_parse_call_result``: a corrupt blob must not crash
    the render, it self-heals to the "no итог yet" view.
    """
    raw = state.disposition
    if not raw:
        return None
    try:
        return Disposition(raw)
    except ValueError:
        logger.warning("unknown_disposition", raw_disposition=raw)
        return None


def is_processed(state: ContactState) -> bool:
    """Готово (processed) iff an итог (disposition) is set.

    Single source of truth used by every consumer: button colour
    (``button_style``), the all-done flag (``format_batch_text``), the «Новый
    список» server guard, and the fresh-ad 📱 icon. A girl called without an
    итог stays NOT processed → blue → still in the list. Wrong phone is no
    longer special: it now receives a real bot-set итог (wrong_number) on the
    auto-trash path, so the disposition check covers it.
    """
    return state.disposition is not None


def button_style(state: ContactState) -> str:
    """Map ContactState to a Telegram button style (explicit precedence).

    Top-down, first match wins:
      1. no итог yet                       -> "primary" (blue)
      2. итог is a trash disposition        -> "danger"  (red)
      3. reached (ANSWER) + non-trash итог  -> "success" (green)
      4. otherwise (not reached + итог)     -> "danger"  (red)

    Branch 1 reuses ``is_processed`` so "готово" has a single definition.
    """
    if not is_processed(state):
        return "primary"
    if state.disposition in _TRASH_VALUES:
        return "danger"
    if state.result == CallResult.ANSWER:
        return "success"
    return "danger"
```

- [ ] **Step 4: Run the new module's unit tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_call_state_view.py -q`
Expected: PASS (9 tests).

- [ ] **Step 5: Rewire `render_batch.py` to import from the module and drop local copies**

In `call_bot/features/trainee/render_batch.py`:

Replace the import block lines 9-16 (keep the others) — remove `TRASH_DISPOSITIONS, CallResult` if now unused. After edit the top imports must include:

```python
from call_bot.features.trainee.call_state_view import button_style, is_processed
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import _edit_message
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.render_flags import BatchFlags
from libs.telegram.colored_button import styled_button
from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID
```

Delete the now-moved definitions and the `_TRASH_VALUES` constant — i.e. delete the current lines 20-21 (`_TRASH_VALUES`), 24-34 (`def _is_processed`), and 37-54 (`def contact_button_style`). Keep `_DEFAULT_STATE = ContactState()`.

Then update every internal reference in `render_batch.py`:
- `format_batch_text` (was line 63): `1 for cid in batch if is_processed(states.get(cid, _DEFAULT_STATE))`
- `build_batch_keyboard._style` (was line 108): `return "danger" if locked else button_style(state)`
- fresh-ad guard (was line 127): `if cid in fresh_ad_ids and not is_processed(state):`

- [ ] **Step 6: Rewire `handlers/batch.py` to import `is_processed` from the module**

In `call_bot/features/trainee/handlers/batch.py`, change the `render_batch` import block (lines 18-23) to stop importing `_is_processed`, and add a `call_state_view` import:

```python
from call_bot.features.trainee.call_state_view import is_processed
from call_bot.features.trainee.gate_recompute import fire_and_forget_recompute
from call_bot.features.trainee.render_batch import (
    _DEFAULT_STATE,
    fire_and_forget_batch_render,
    render_batch_list,
)
```

Update the guard (was line 105):

```python
        if not all(is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch):
```

- [ ] **Step 7: Retarget the drift-lock test**

In `tests/call_bot/features/trainee/test_done_definition_drift.py` replace the three name-bound tests:

```python
def test_is_processed_defined_exactly_once() -> None:
    hits = [
        p
        for p in _CALL_BOT.rglob("*.py")
        if "def is_processed(" in p.read_text(encoding="utf-8")
    ]
    assert len(hits) == 1, f"is_processed must be defined once, found: {hits}"


def test_is_processed_checks_disposition() -> None:
    body = _read("features/trainee/call_state_view.py")
    assert "return state.disposition is not None" in body


def test_next_batch_guard_uses_is_processed_not_inline_check() -> None:
    body = _read("features/trainee/handlers/batch.py")
    assert "is_processed(" in body
    # No inline done-check that bypasses the single predicate.
    assert "state.disposition" not in body
    assert ".result is None" not in body
```

Leave `test_reconcile_is_gone` unchanged.

- [ ] **Step 8: Update test imports/names in `test_render.py` and `test_render_disposition.py`**

In `tests/call_bot/features/trainee/test_render.py` change the `render_batch` import block (lines 16-21) to:

```python
from call_bot.features.trainee.call_state_view import button_style, is_processed
from call_bot.features.trainee.render_batch import (
    build_batch_keyboard,
    format_batch_text,
)
```

Then replace every `contact_button_style(` → `button_style(` and every `_is_processed(` → `is_processed(` in that file (occurrences at lines ~100-123 and ~603-642).

In `tests/call_bot/features/trainee/test_render_disposition.py` change line 5:

```python
from call_bot.features.trainee.call_state_view import is_processed
```

and replace every `_is_processed(` → `is_processed(` in that file (lines ~139-164).

- [ ] **Step 9: Run the affected suites to verify green**

Run: `pytest tests/call_bot/features/trainee/test_call_state_view.py tests/call_bot/features/trainee/test_render.py tests/call_bot/features/trainee/test_render_disposition.py tests/call_bot/features/trainee/test_done_definition_drift.py -q`
Expected: PASS.

- [ ] **Step 10: Run the full default test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (behaviour identical; only готово/colour relocated).

- [ ] **Step 11: Commit**

```bash
git add call_bot/features/trainee/call_state_view.py \
        call_bot/features/trainee/render_batch.py \
        call_bot/features/trainee/handlers/batch.py \
        tests/call_bot/features/trainee/test_call_state_view.py \
        tests/call_bot/features/trainee/test_done_definition_drift.py \
        tests/call_bot/features/trainee/test_render.py \
        tests/call_bot/features/trainee/test_render_disposition.py
git commit -m "refactor(trainee): extract ContactState→UI into call_state_view + selected_disposition accessor"
```

---

### Task 2: Card reads итог from Redis — THE FIX

Move the card-only call predicates into `call_state_view`, then switch `build_card_content` to read `selected_disposition(data.call_state)`. This is the deadlock fix: a re-call clears the Redis итог, so the card shows disposition buttons again.

**Files:**
- Modify: `call_bot/features/trainee/call_state_view.py`
- Modify: `call_bot/features/trainee/render_card.py`
- Modify: `tests/call_bot/features/trainee/test_call_state_view.py`
- Create: `tests/call_bot/features/trainee/test_card_disposition_redis_source.py`

- [ ] **Step 1: Write the failing regression test (proves card reads Redis, not DB)**

Create `tests/call_bot/features/trainee/test_card_disposition_redis_source.py`:

```python
"""build_card_content derives готово/итог from Redis call_state, never the DB."""

from datetime import UTC, datetime

from aiogram.types import InlineKeyboardMarkup

from call_bot.features.trainee.render_card import build_card_content
from call_bot.features.trainee.templates import DispositionTemplates
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.models.contact import Contact
from call_bot.models.enums import CallResult, Disposition


def _contact(disposition: str | None = None) -> Contact:
    now = datetime.now(UTC)
    return Contact.model_validate(
        {"id": 1, "created_at": now, "updated_at": now, "disposition": disposition},
    )


def _has_disposition_buttons(kb: InlineKeyboardMarkup) -> bool:
    return any(
        btn.callback_data is not None and "disposition" in btn.callback_data
        for row in kb.inline_keyboard
        for btn in row
    )


class TestCardReadsRedisNotDb:
    def test_recall_clears_redis_itog_reopens_disposition_buttons(self) -> None:
        """Deadlock fix: DB still holds the old итог, but a re-call cleared the
        Redis итог. The card MUST show disposition buttons again (reads Redis)."""
        data = CardData(
            contact=_contact(disposition=Disposition.NO_ANSWER.value),  # stale DB итог
            call_state=ContactState(result=CallResult.NOANSWER, cause=16),  # Redis None
            msg_id=10,
        )
        _text, kb = build_card_content(data)
        assert _has_disposition_buttons(kb)

    def test_redis_itog_set_shows_done_even_if_db_has_none(self) -> None:
        """Redis holds the итог → готово view (selected + back, no buttons);
        the DB value is irrelevant to the render."""
        data = CardData(
            contact=_contact(disposition=None),  # DB empty
            call_state=ContactState(
                result=CallResult.ANSWER,
                seconds_talk=30,
                cause=16,
                disposition=Disposition.WANTS_PROGRAM.value,  # Redis итог
            ),
            msg_id=10,
        )
        text, kb = build_card_content(data)
        assert not _has_disposition_buttons(kb)
        assert DispositionTemplates.selected_text(Disposition.WANTS_PROGRAM) in text
```

- [ ] **Step 2: Run the regression test to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_card_disposition_redis_source.py -q`
Expected: FAIL — `test_recall_clears_redis_itog_reopens_disposition_buttons` fails (current `build_card_content` reads `data.contact.disposition` = NO_ANSWER → renders the готово view, no disposition buttons).

- [ ] **Step 3: Move the card call-predicates into `call_state_view.py`**

Append to `call_bot/features/trainee/call_state_view.py`:

```python
# Combos where the call button should NOT reappear after a result (spec: 📞=Нет).
_NO_CALL_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("FAIL", 1),
        ("FAIL", 41),
    }
)

# Dispositions after which "📞 Позвонить" reappears.
_CALL_AFTER_DISPOSITIONS: frozenset[Disposition] = frozenset(
    {
        Disposition.NOT_TALKED,
        Disposition.NO_AUDIO,
        Disposition.NO_ANSWER,
        Disposition.BUSY,
    }
)


def show_call_after_result(state: str, cause: int) -> bool:
    """Whether 📞 reappears after a (non-disposition) call result."""
    return (state, cause) not in _NO_CALL_COMBOS


def show_call_after_disposition(disposition: Disposition) -> bool:
    """Whether 📞 reappears after a selected итог."""
    return disposition in _CALL_AFTER_DISPOSITIONS
```

- [ ] **Step 4: Add unit tests for the two moved predicates**

Append to `tests/call_bot/features/trainee/test_call_state_view.py`:

```python
from call_bot.features.trainee.call_state_view import (  # noqa: E402
    show_call_after_disposition,
    show_call_after_result,
)


class TestShowCallAfterResult:
    def test_answer_16_hides_call(self) -> None:
        assert show_call_after_result("ANSWER", 16) is False

    def test_fail_1_hides_call(self) -> None:
        assert show_call_after_result("FAIL", 1) is False

    def test_noanswer_keeps_call(self) -> None:
        assert show_call_after_result("NOANSWER", 16) is True


class TestShowCallAfterDisposition:
    def test_retryable_keeps_call(self) -> None:
        assert show_call_after_disposition(Disposition.NO_ANSWER) is True

    def test_terminal_hides_call(self) -> None:
        assert show_call_after_disposition(Disposition.WANTS_PROGRAM) is False
```

(Move the new import to the top with the others if you prefer; the `# noqa: E402` keeps it valid if appended.)

- [ ] **Step 5: Rewire `render_card.py` — drop local copies, apply the fix**

In `call_bot/features/trainee/render_card.py`:

Add to the imports near the top (after the `callbacks` import):

```python
from call_bot.features.trainee.call_state_view import (
    selected_disposition,
    show_call_after_disposition,
    show_call_after_result,
)
```

Delete the local definitions: `_NO_CALL_COMBOS` (lines 37-44), `_CALL_AFTER_DISPOSITIONS` (lines 46-54), and `_show_call_after_result` (lines 57-59).

In `format_card_text`, change the disposition-selected branch (was line 99):

```python
                show_call=show_call_after_disposition(disposition),
```

and the system-error branch (was lines 117-121):

```python
            show_call=show_call_after_result(
                call_state.result.value,
                call_state.cause,  # type: ignore[arg-type]
            ),
```

In `build_card_content`, change the `disposition` argument (was line 278) from `data.contact.disposition` to:

```python
    text, flags = format_card_text(
        data.contact,
        data.call_state,
        selected_disposition(data.call_state),
        phones=data.phones,
    )
```

- [ ] **Step 6: Run the regression + render suites to verify green**

Run: `pytest tests/call_bot/features/trainee/test_card_disposition_redis_source.py tests/call_bot/features/trainee/test_call_state_view.py tests/call_bot/features/trainee/test_render.py tests/call_bot/features/trainee/test_render_disposition.py tests/call_bot/features/trainee/test_card_refresh.py tests/call_bot/features/trainee/test_card_archive_block.py -q`
Expected: PASS.

- [ ] **Step 7: Run the full default test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add call_bot/features/trainee/call_state_view.py \
        call_bot/features/trainee/render_card.py \
        tests/call_bot/features/trainee/test_call_state_view.py \
        tests/call_bot/features/trainee/test_card_disposition_redis_source.py
git commit -m "fix(trainee): card renders итог from Redis call_state, ending the re-call deadlock"
```

---

### Task 3: Disposition handler patches `call_state`, not `contact`

The card now reads `call_state.disposition`, so the immediate post-итог render must patch the call_state copy.

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py:78-79`
- Modify: `tests/call_bot/features/trainee/test_disposition_handler.py`

- [ ] **Step 1: Write the failing real-handler test (captures the rendered data)**

Append a new class to `tests/call_bot/features/trainee/test_disposition_handler.py`:

```python
class TestDispositionRenderSource:
    """The post-итог render must patch the Redis-mirror copy (call_state), not
    the DB copy (contact), so it matches what the card now reads."""

    @staticmethod
    def _callback(telegram_id: int = 100) -> AsyncMock:
        callback = AsyncMock()
        callback.bot = AsyncMock()
        callback.from_user = MagicMock()
        callback.from_user.id = telegram_id
        return callback

    @staticmethod
    def _settings() -> MagicMock:
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test/webapp"
        return settings

    async def test_render_data_patches_call_state_not_contact(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, CardData] = {}

        def _capture(bot: object, telegram_id: int, data: CardData, *, webapp_url: str = "") -> None:
            captured["data"] = data

        monkeypatch.setattr(
            "call_bot.features.trainee.handlers.disposition.fire_and_forget_render",
            _capture,
        )

        callback = self._callback()
        callback_data = TraineeAction(
            action="disposition", contact_id=10, value=Disposition.NO_ANSWER
        )
        callback_answer = CallbackAnswer(answered=False, disabled=False)
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        disposition_service = AsyncMock()
        call_state = AsyncMock()

        await _on_disposition(
            callback,
            callback_data,
            callback_answer,
            disposition_service,
            card_fetcher,
            call_state,
            self._settings(),
        )

        rendered = captured["data"]
        assert rendered.call_state.disposition == Disposition.NO_ANSWER
        assert rendered.contact.disposition is None  # DB copy not a render input
```

- [ ] **Step 2: Run the new test to verify it fails**

Run: `pytest "tests/call_bot/features/trainee/test_disposition_handler.py::TestDispositionRenderSource::test_render_data_patches_call_state_not_contact" -q`
Expected: FAIL — current handler patches `contact` (`rendered.call_state.disposition` is `None`).

- [ ] **Step 3: Patch the handler**

In `call_bot/features/trainee/handlers/disposition.py` replace lines 78-79:

```python
    patched_state = replace(data.call_state, disposition=disposition)
    fresh_data = replace(data, call_state=patched_state)
```

(`disposition = callback_data.value` is a `Disposition`, a `str` subclass, so it is assignable to `ContactState.disposition: str | None`; `selected_disposition` converts it on render.)

- [ ] **Step 4: Run the disposition-handler suite to verify green**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -q`
Expected: PASS (the existing `TestDispositionRedisMirror` / `TestDispositionFailureSurface` tests still pass — they assert `set_disposition` calls + toast, not the patch target).

- [ ] **Step 5: Run the full default test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py \
        tests/call_bot/features/trainee/test_disposition_handler.py
git commit -m "fix(trainee): post-итог render patches call_state so the card shows готово"
```

---

### Task 4: Drift-lock — render files never read `contact.disposition`

Source-grep test so the one-source rule cannot silently regress (mirrors the existing готово drift-lock philosophy).

**Files:**
- Modify: `tests/call_bot/features/trainee/test_done_definition_drift.py`

- [ ] **Step 1: Add the drift-lock test**

Append to `tests/call_bot/features/trainee/test_done_definition_drift.py`:

```python
def test_render_files_do_not_read_contact_disposition() -> None:
    """The обзвон card/list derive готово/итог from Redis ContactState ONLY.
    Neither render file may read ``contact.disposition`` — a re-call would
    otherwise desync the DB итог from the Redis итог and re-freeze the list.
    """
    for rel in (
        "features/trainee/render_card.py",
        "features/trainee/render_batch.py",
    ):
        body = _read(rel)
        assert "contact.disposition" not in body, f"{rel} reads contact.disposition"
```

- [ ] **Step 2: Run the drift-lock to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_done_definition_drift.py -q`
Expected: PASS (Task 2 removed the only `data.contact.disposition` read).

- [ ] **Step 3: Sanity-check the lock actually bites**

Temporarily re-introduce `data.contact.disposition` in `build_card_content`, run the test, confirm it FAILS, then revert. (Do not commit the temporary change.)

Run: `pytest "tests/call_bot/features/trainee/test_done_definition_drift.py::test_render_files_do_not_read_contact_disposition" -q`
Expected after revert: PASS.

- [ ] **Step 4: Commit**

```bash
git add tests/call_bot/features/trainee/test_done_definition_drift.py
git commit -m "test(trainee): drift-lock — render files read итог from Redis, never contact.disposition"
```

---

### Task 5 (FINAL): Spec sync — обзвон card pair

Update the EXISTING обзвон pairs to document the new observable outcome (a re-called girl regains disposition buttons) and the technical invariant (card renders готово/итог from Redis only). Do NOT create new files. No new on-screen strings are introduced, so the RU/UZ tables are unchanged.

**Files:**
- Modify: `docs/call/disposition.md` (manager) + `docs/call/system/disposition.md` (technical)
- Modify: `docs/call/calling.md` (manager) + `docs/call/system/calling.md` (technical)

- [ ] **Step 1: Re-read the four spec files end to end**

Run: `sed -n '1,400p' docs/call/disposition.md docs/call/calling.md docs/call/system/disposition.md docs/call/system/calling.md`
Confirm where the "after the call / status buttons" and "the contact card states" sections live.

- [ ] **Step 2: Confirm no new RU/UZ strings are needed**

Run: `grep -rn "_t(ru=" call_bot/features/trainee/call_state_view.py call_bot/features/trainee/render_card.py`
Expected: no NEW `_t(...)` pairs introduced by this phase (the buttons/labels are unchanged). The RU/UZ tables in the manager specs therefore need no edit.

- [ ] **Step 3: Add the manager-facing outcome to `docs/call/disposition.md`**

Under the "Choosing the status is what marks her done" area, add this English paragraph (no Cyrillic outside the existing RU/UZ tables):

```markdown
**Calling her again replaces her status.** Four statuses keep the 📞 on the card
(`🔁 Did not talk`, `🔇 No audio`, `🔔 Ringing, no answer`, `☎️ Busy`). If the
trainee taps 📞 and calls such a woman again, then once the new call finishes she
sees the status buttons again — her previous status is dropped and she gives a
fresh one based on the new call. Until she picks the new status the woman is
"not done" again (blue, still in the list), exactly as after a first call.
```

- [ ] **Step 4: Add the matching card note to `docs/call/calling.md`**

In the "after the call" / result section, add:

```markdown
**A repeated call reopens the status buttons.** When the 📞 stayed after the
previous result and the trainee calls the woman again, the card goes back through
the calling view and, when the new result arrives, shows the status buttons once
more — never the old "already chosen" view. This is why a re-called woman is never
stuck without a way to set her outcome.
```

- [ ] **Step 5: Document the invariant in the system twins**

In `docs/call/system/calling.md` and `docs/call/system/disposition.md`, add (English, technical) a short subsection:

```markdown
## Render source of truth (итог)

The card and the batch list derive готово/итог from the Redis `ContactState`
ONLY, via `call_bot/features/trainee/call_state_view.py`:
- `selected_disposition(state)` — the single accessor the card reads (DB
  `contact.disposition` is the durable record, never a render input).
- `is_processed(state)` / `button_style(state)` — list готово + colour.
- `show_call_after_result` / `show_call_after_disposition` — when 📞 reappears.

A re-call (`RedisCallState.set_calling`) clears the Redis итог, so the card shows
the disposition buttons again while the DB keeps the prior итог for analytics —
the two re-converge when the trainee re-picks. The disposition handler patches
`call_state` (not `contact`) for the immediate post-итог render. A drift-lock
(`tests/call_bot/features/trainee/test_done_definition_drift.py::
test_render_files_do_not_read_contact_disposition`) forbids any render file from
reading `contact.disposition`.
```

- [ ] **Step 6: Run the docs drift-lock + full suite**

Run: `pytest tests/libs/docs/ tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (Cyrillic-outside-tables drift-lock stays green — the added prose is English).

- [ ] **Step 7: Commit**

```bash
git add docs/call/disposition.md docs/call/calling.md \
        docs/call/system/disposition.md docs/call/system/calling.md
git commit -m "docs(call): spec sync — re-call reopens status buttons; card renders итог from Redis"
```

---

## Self-Review

**Spec coverage (design → task):**
- §1 card итог source = Redis → Task 2 (`build_card_content` reads `selected_disposition`).
- §2 handler patches `call_state` → Task 3.
- §3 `call_state_view` module (Variant B) → Task 1 (готово/colour + accessor) + Task 2 (call predicates).
- §4 drift-lock → Task 4.
- §5 self-heal on deploy → emergent from §1 (no code task; covered by the regression test in Task 2 which reproduces a stuck contact and proves buttons reappear).
- Edge cases 1-8 → covered: re-call (Task 2 test 1), итог-just-picked (Task 3 test), webhook CALL_END preserve / готово consistency (Task 2 test 2), webhook/webapp render (all funnel through `build_card_content`, Task 2), CALLING/INITIAL (format_card_text branches unchanged, existing tests), trash/wrong-phone (mirrored via `set_disposition`, unchanged), Redis-loss (resume only un-called contacts — side-check, no code).
- Spec sync → Task 5.

**Placeholder scan:** none — every code/step shows full content.

**Type consistency:** `selected_disposition(ContactState) -> Disposition | None` consumed by `format_card_text(disposition: Disposition | None)`; `show_call_after_result(state: str, cause: int)`; `show_call_after_disposition(Disposition)`; `is_processed`/`button_style` take `ContactState`. Handler assigns `callback_data.value: Disposition` into `ContactState.disposition: str | None` (StrEnum <: str). Names are identical across Tasks 1-5.

**Intentional decisions flagged (vs design):**
1. **`selected_disposition` is defensive** (`try/except ValueError → warning + None`) — the design said only "convert the stored str"; the conversion can raise on a corrupt blob, so it mirrors the existing `_parse_call_result` graceful-degradation pattern. `is_processed` stays the verbatim `state.disposition is not None` (готово = "any итог recorded"), keeping the existing drift-lock literal and all existing tests green. In the (theoretical, writers always store valid values) corrupt case the contact shows blue + buttons and self-heals; no deadlock.
2. **Public names dropped the leading underscore** (`is_processed`, `button_style`) because they are now imported across modules — the design listed exactly these names; the drift-lock and test imports are retargeted in Task 1.
3. **No new MockTelegramBot E2E** — `build_card_content` is pure, so the re-call deadlock is proven deterministically at the function level (Task 2) plus the real-handler render-capture (Task 3); a full E2E would be redundant (YAGNI).

---

## Execution Handoff

Per `.claude/rules/development-plan.md`, Execute runs in a FRESH session, in MAIN CONTEXT, with `superpowers:executing-plans`. Subagents are FORBIDDEN. After Execute, hand off to the post-work session.
