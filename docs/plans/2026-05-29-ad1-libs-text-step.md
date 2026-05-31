# Phase AD1 — libs validated text-step engine — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task in MAIN context (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship four reusable, project-agnostic building blocks in `libs/` — `normalize_phone`, `parse_uz_phone`, `reply_and_autodelete`, and a `text_step` engine — that let any feature run the pattern «ask text → validate → on bad input self-deleting reply → on success store & advance on one living anchor message».

**Architecture:** Pure infrastructure. Two stateless pure functions (`libs/common/phone.py`), one async helper (`libs/common/autodelete.py`), one aiogram flow constructor (`libs/flows/text_step.py`), and one shared bilingual template (`libs/templates/content_filter.py`). Zero feature/DB/HTTP/Redis dependencies. The engine takes the anchor msg-id resolver, the validator, the next-screen renderer, and recovery as **injected callables** (first-class-function Strategy) — it never owns state.

**Tech Stack:** Python 3.13, aiogram 3.x, `phonenumbers`, `structlog`, pytest-asyncio (auto mode), `hypothesis`, `tests/mock_server` (`MockTelegramBot`).

---

## Read before executing — Skill audit trail (MANDATORY)

Skills READ in main context (Read tool) for this plan — one-line why:
- **python-testing-strategies** — AD1 is pure, test-heavy infra (phone helpers + a self-contained handler); drives the unit/handler pyramid, AsyncMock boundaries, factory mocking.
- **test-quality** — design mandates hypothesis: `normalize_phone` idempotence + `parse_uz_phone` no-crash boundary property.
- **mock-telegram-server** — `register_text_step` registers a real aiogram message handler; its tests drive `Message` updates through `MockTelegramBot` (anchor edit, user-msg delete, state advance).
- **telegram-features** — engine uses Router/`StateFilter`/`F.text`/`edit_message`; error matrix (`TelegramForbiddenError`/`TelegramNotFound`/`TelegramBadRequest`), 48h delete limit, command-vs-content handler ordering.
- **async-python-patterns** — `reply_and_autodelete` MUST be `async def` + awaited (AD1-1, no un-awaited-coroutine leak); `schedule_delete` stays fire-and-forget with its existing strong-ref set; no event-loop blocking.
- **error-handling-patterns** — `parse_uz_phone` catches `NumberParseException → None` (fail-soft on garbage); `reply_and_autodelete` narrow-catches `TelegramForbiddenError` ONLY (never swallow bugs); `on_anchor_lost` = no silent dead-end (recover OR log ERROR); a validator BUG propagates to middleware.
- **python-layered-architecture** — placement in `libs/` (shared by 2+ projects → `libs/`, never a feature dir); engine is framework-thin, `validate` is a pure injected callable; no cross-project import.
- **python-design-patterns** — `validate`/`next_screen`/`anchor`/`on_done`/`on_anchor_lost` are first-class-function strategies (no single-method classes); `frozen=True, slots=True` dataclasses; YAGNI (no global step registry, `next_screen` is sync — no I/O).
- **structured-logging** — `flow_step_input` INFO behavioural event (state, content_type, ok); `flow_anchor_lost` ERROR; `structlog.get_logger(__name__)`; consumer's `flow_run_id` inherited via contextvars.

Skills SKIPPED — one-line proof:
- **postgres-patterns** — File map has NO SQL/repo/migration (only `libs/common`, `libs/flows`, `libs/templates`).
- **redis-patterns** — AD1 has NO Redis; the anchor/flow store is the consumer's (AD2); engine takes `anchor` as a callback.
- **fastapi-patterns** — AD1 adds NO HTTP route / webhook.
- **docker-patterns** + **docker-networking-images** — AD1 ships no Dockerfile/compose/volume change.
- **python-performance** — four tiny pure helpers + one short handler; no hot loop / O(n²) / data-structure choice.
- **python-idioms** — modern syntax already in use (PEP 604 unions, frozen+slots, guard clauses); no anti-pattern surface beyond what python-design-patterns covers.

## Project rules honored
- **Bilingual** — engine carries NO user strings; the one new template (`send_text_formal`) is `_t(ru, uz)` with a UZ-branch test. `validate`/`next_screen` strings are the consumer's (`_t`).
- **DRY** — ships the single canonical `normalize_phone` (3 inline copies already exist → rule-of-three passed). Migrating the 3 existing call-sites is OUT of AD1 scope (separate phase); listed only so the duplication is tracked.
- **Monorepo boundaries** — everything lands in `libs/`; no `call_bot`↔`potential` import.
- **Spec-sync** — AD1 is pure infra with NO trainee/manager-facing surface → **NO `docs/<project>/` business spec** (design §Spec-sync). The final task confirms this; it does NOT write a doc.
- **Backlog row** — the AD1 row in `.claude/rules/development-plan.md` is deleted at SHIP/commit time (post-work `/commit`), NOT during Plan or Execute.

## API finalization note (design said "finalised at Plan")
The design sketch put `prompt`/`keyboard` on `TextStep`. Finalized differently for two reasons grounded in the real consumer (AD2 design lines 81-96, 105-113):
1. The screen rendered AFTER a step succeeds is sometimes a **dynamic summary** built from all collected fields (phone → summary), not a static prompt. So the next screen is produced by a `next_screen(data) -> (text, keyboard)` resolver that receives the collected FSM data — this covers static field prompts AND the dynamic summary uniformly.
2. **Anchor-loss is detected via `anchor(telegram_id) -> int | None` returning `None`** (the consumer's 24h key expired), NOT via an edit failure — because `libs/telegram/edit_message.edit_message` deliberately SWALLOWS `TelegramNotFound`/`TelegramBadRequest` and returns `None` (it cannot signal loss). This matches AD2's recovery model exactly (key gone → `anchor()` None → `on_anchor_lost`).

The first prompt is rendered by the CONSUMER's entry handler (as `text_input_llm` does); the engine renders only screens AFTER a successful step.

---

## File Structure

| File | Responsibility | Action |
|---|---|---|
| `libs/common/phone.py` | `normalize_phone` (digit normalizer) + `parse_uz_phone` (UZ-mobile E.164 validator) | Create |
| `libs/common/autodelete.py` | `reply_and_autodelete` (awaited error reply + scheduled 2-msg cleanup) | Create |
| `libs/flows/text_step.py` | `StepValue`, `TextStep`, `register_text_step` | Create |
| `libs/flows/__init__.py` | Re-export the three text_step symbols | Modify |
| `libs/templates/content_filter.py` | Add `send_text_formal()` (polite вы-form) | Modify |
| `tests/libs/common/test_phone.py` | Unit + hypothesis for both phone helpers | Create |
| `tests/libs/common/test_autodelete.py` | Unit for `reply_and_autodelete` | Create |
| `tests/libs/flows/test_text_step.py` | Dataclass validation + handler tests via `MockTelegramBot` | Create |
| `tests/libs/templates/test_content_filter.py` | Add `send_text_formal` to bilingual parametrize | Modify |

---

## Task 1: `normalize_phone` — shared digit normalizer

**Files:**
- Create: `libs/common/phone.py`
- Test: `tests/libs/common/test_phone.py`

- [ ] **Step 1: Write the failing test**

Create `tests/libs/common/test_phone.py`:
```python
"""Unit + property tests for libs.common.phone."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from libs.common.phone import normalize_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+998901234567", "998901234567"),
        ("998 90 123 45 67", "998901234567"),
        ("+998-90-123-45-67", "998901234567"),
        ("90 123 45 67", "901234567"),
        ("998901234567", "998901234567"),
    ],
)
def test_normalize_phone_strips_plus_space_dash(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


def test_normalize_phone_is_idempotent() -> None:
    once = normalize_phone("+998 90-123-45-67")
    assert normalize_phone(once) == once


@given(st.text(alphabet="+0123456789 -", max_size=30))
def test_normalize_phone_never_keeps_plus_space_dash_and_is_idempotent(raw: str) -> None:
    out = normalize_phone(raw)
    assert " " not in out
    assert "-" not in out
    assert not out.startswith("+")
    assert normalize_phone(out) == out
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/common/test_phone.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.common.phone'`.

- [ ] **Step 3: Write minimal implementation**

Create `libs/common/phone.py`:
```python
"""Phone helpers shared across projects (DRY — see AD1 design §2a/§2)."""

from __future__ import annotations


def normalize_phone(raw: str) -> str:
    """Strip leading ``+``, spaces and dashes → digit-only storage/lookup form.

    Canonical home for the ``lstrip("+").replace(" ", "").replace("-", "")``
    string that is already copy-pasted in three call-sites
    (``contact_phone_repo``, ``add_contact``, ``call_service``). Those are
    migration targets for a SEPARATE phase — behaviour is identical.

    ``contact_phones`` stores digits WITHOUT ``+``, so
    ``normalize_phone(parse_uz_phone(raw))`` yields the stored form.
    """
    return raw.lstrip("+").replace(" ", "").replace("-", "")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/common/test_phone.py -q`
Expected: PASS (all 7 cases + 2 property tests).

- [ ] **Step 5: Commit**

```bash
git add libs/common/phone.py tests/libs/common/test_phone.py
git commit -m "feat(libs): normalize_phone shared digit normalizer

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 2: `parse_uz_phone` — UZ-mobile E.164 validator

**Files:**
- Modify: `libs/common/phone.py`
- Test: `tests/libs/common/test_phone.py`

Evidence (probed against `phonenumbers` 9.0.25, region `"UZ"`): UZ mobiles (`90/33/77/95/88…`) → `is_valid=True, country_code=998, type=MOBILE`. Tashkent landline `71…` → `FIXED_LINE` (rejected). Foreign `+7…` → `country_code=7` (rejected). `79161234567` parsed as UZ → `is_valid=False` (rejected). `""`/`"garbage"` → raise `NumberParseException`. No current UZ number returns `FIXED_LINE_OR_MOBILE`, so that branch (P4) is covered by monkeypatching `number_type`.

- [ ] **Step 1: Write the failing test**

Append to `tests/libs/common/test_phone.py`:
```python
import phonenumbers
from phonenumbers import PhoneNumberType

from libs.common.phone import parse_uz_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("901234567", "+998901234567"),
        ("+998901234567", "+998901234567"),
        ("998901234567", "+998901234567"),
        ("90 123 45 67", "+998901234567"),
        ("+998 90 123 45 67", "+998901234567"),
        ("+998331234567", "+998331234567"),
        ("+998771234567", "+998771234567"),
        ("+998951234567", "+998951234567"),
        ("+998881234567", "+998881234567"),
    ],
)
def test_parse_uz_phone_accepts_uz_mobiles(raw: str, expected: str) -> None:
    assert parse_uz_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "712345678",       # Tashkent landline (FIXED_LINE)
        "+998712007007",   # Tashkent landline
        "+79161234567",    # foreign (country_code 7)
        "79161234567",     # invalid as UZ
        "12345",           # too short
        "",                # empty
        "garbage",         # non-numeric
        "   ",             # whitespace only
    ],
)
def test_parse_uz_phone_rejects_non_uz_mobile(raw: str) -> None:
    assert parse_uz_phone(raw) is None


def test_parse_uz_phone_accepts_fixed_line_or_mobile_type(monkeypatch) -> None:
    """P4: ambiguous FIXED_LINE_OR_MOBILE must be accepted, not rejected."""
    import libs.common.phone as phone_mod

    monkeypatch.setattr(
        phone_mod.phonenumbers,
        "number_type",
        lambda _parsed: PhoneNumberType.FIXED_LINE_OR_MOBILE,
    )
    assert parse_uz_phone("+998901234567") == "+998901234567"


@given(st.text(alphabet="+0123456789 -()", max_size=25))
def test_parse_uz_phone_never_raises(raw: str) -> None:
    result = parse_uz_phone(raw)
    assert result is None or result.startswith("+998")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/common/test_phone.py -q`
Expected: FAIL — `ImportError: cannot import name 'parse_uz_phone'`.

- [ ] **Step 3: Write minimal implementation**

Append to `libs/common/phone.py` (add imports at top):
```python
import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberType

_UZ_MOBILE_TYPES = frozenset(
    {PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE},
)


def parse_uz_phone(raw: str) -> str | None:
    """Return E.164 (``+998…``) for a valid Uzbek MOBILE number, else ``None``.

    Accepts input with or without ``+`` and with spaces/dashes (region ``UZ``).
    Rejects foreign numbers (country code != 998), pure landlines, and
    garbage. ``FIXED_LINE_OR_MOBILE`` is accepted because some UZ mobile
    prefixes classify as that ambiguous type — requiring strictly ``MOBILE``
    would wrongly reject valid mobiles (AD1 design P4). Pure: no templates —
    the caller maps ``None`` to its own bilingual error.
    """
    try:
        parsed = phonenumbers.parse(raw, "UZ")
    except NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    if parsed.country_code != 998:
        return None
    if phonenumbers.number_type(parsed) not in _UZ_MOBILE_TYPES:
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/common/test_phone.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/common/phone.py tests/libs/common/test_phone.py
git commit -m "feat(libs): parse_uz_phone UZ-mobile E.164 validator

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 3: `send_text_formal` — polite вы-form content-filter template

**Files:**
- Modify: `libs/templates/content_filter.py`
- Test: `tests/libs/templates/test_content_filter.py:11-25` (extend the parametrize)

- [ ] **Step 1: Write the failing test**

In `tests/libs/templates/test_content_filter.py`, add a third tuple to the `@pytest.mark.parametrize` list at lines 11-25:
```python
        (
            "send_text_formal",
            "✍️ Отправьте, пожалуйста, текстом",
            "✍️ Iltimos, matn ko'rinishida yuboring",
        ),
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/templates/test_content_filter.py -q`
Expected: FAIL — `AttributeError: type object 'ContentFilterTemplates' has no attribute 'send_text_formal'`.

- [ ] **Step 3: Write minimal implementation**

In `libs/templates/content_filter.py`, add this `@staticmethod` after `send_text` (keep the existing `send_text` for button-only / informal flows):
```python
    @staticmethod
    def send_text_formal() -> str:
        """Polite вы-form variant for PUBLIC text steps (ad intake)."""
        return _t(
            ru="✍️ Отправьте, пожалуйста, текстом",
            uz="✍️ Iltimos, matn ko'rinishida yuboring",
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/templates/test_content_filter.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/content_filter.py tests/libs/templates/test_content_filter.py
git commit -m "feat(libs): ContentFilterTemplates.send_text_formal polite text prompt

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 4: `reply_and_autodelete` — awaited error reply + scheduled 2-msg cleanup

**Files:**
- Create: `libs/common/autodelete.py`
- Test: `tests/libs/common/test_autodelete.py`

AD1-1: MUST be `async def` and awaited by the caller (no un-awaited-coroutine leak / lost exceptions). It awaits `message.answer(text)` (the error reply is a direct UX response, not background work) then hands BOTH message-ids to the already-fire-and-forget `schedule_delete`. Bot-blocked (`TelegramForbiddenError`) → suppress (no reply id to delete); any other error propagates (not a swallow).

- [ ] **Step 1: Write the failing test**

Create `tests/libs/common/test_autodelete.py`:
```python
"""Unit tests for libs.common.autodelete.reply_and_autodelete."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramForbiddenError

import libs.common.autodelete as autodelete_mod
from libs.common.autodelete import reply_and_autodelete


def _make_message(*, text_msg_id: int = 10, reply_msg_id: int = 11, chat_id: int = 123) -> MagicMock:
    message = MagicMock()
    message.message_id = text_msg_id
    message.chat.id = chat_id
    message.bot = MagicMock()
    reply = MagicMock()
    reply.message_id = reply_msg_id
    message.answer = AsyncMock(return_value=reply)
    return message


async def test_replies_and_schedules_delete_of_both_ids(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def fake_schedule_delete(bot, chat_id, message_ids, delay=3.0):  # noqa: ANN001
        captured.update(bot=bot, chat_id=chat_id, message_ids=message_ids, delay=delay)

    monkeypatch.setattr(autodelete_mod, "schedule_delete", fake_schedule_delete)
    message = _make_message()

    await reply_and_autodelete(message, "wrong value", delay=2.0)

    message.answer.assert_awaited_once_with("wrong value")
    assert captured["message_ids"] == [10, 11]
    assert captured["chat_id"] == 123
    assert captured["delay"] == 2.0
    assert captured["bot"] is message.bot


async def test_bot_blocked_suppresses_and_does_not_schedule(monkeypatch) -> None:
    scheduled = False

    def fake_schedule_delete(*_args, **_kwargs):
        nonlocal scheduled
        scheduled = True

    monkeypatch.setattr(autodelete_mod, "schedule_delete", fake_schedule_delete)
    message = _make_message()
    message.answer = AsyncMock(
        side_effect=TelegramForbiddenError(method=MagicMock(), message="bot was blocked"),
    )

    await reply_and_autodelete(message, "wrong value")  # must NOT raise

    assert scheduled is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/common/test_autodelete.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.common.autodelete'`.

- [ ] **Step 3: Write minimal implementation**

Create `libs/common/autodelete.py`:
```python
"""Awaited self-deleting error reply (AD1 §1).

Unifies the «wrong-value» handler reply with the «wrong-type» middleware
block (middleware.md §11): the user's message AND the bot reply both vanish
after `delay`, while the persistent step prompt stays so the user retries on
a clean screen.
"""

from __future__ import annotations

import structlog
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Message

from libs.common.schedule_delete import schedule_delete

logger = structlog.get_logger(__name__)


async def reply_and_autodelete(message: Message, text: str, *, delay: float = 3.0) -> None:
    """Reply with `text`, then schedule deletion of BOTH the reply and the
    user's message after `delay` seconds.

    `async def` + awaited (AD1-1): the reply is a direct UX response, not
    background work. The auto-delete itself stays fire-and-forget
    (`schedule_delete`). Bot-blocked → suppress (no reply id to delete);
    other errors propagate.
    """
    assert message.bot is not None
    try:
        reply = await message.answer(text)
    except TelegramForbiddenError:
        logger.warning("autodelete_reply_blocked", chat_id=message.chat.id)
        return
    schedule_delete(
        message.bot,
        message.chat.id,
        [message.message_id, reply.message_id],
        delay,
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/common/test_autodelete.py -q`
Expected: PASS (both tests).

- [ ] **Step 5: Commit**

```bash
git add libs/common/autodelete.py tests/libs/common/test_autodelete.py
git commit -m "feat(libs): reply_and_autodelete awaited self-deleting error reply

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 5: `text_step` dataclasses — `StepValue`, `TextStep` + config validation

**Files:**
- Create: `libs/flows/text_step.py`
- Test: `tests/libs/flows/test_text_step.py`

- [ ] **Step 1: Write the failing test**

Create `tests/libs/flows/test_text_step.py`:
```python
"""Dataclass validation + handler tests for libs.flows.text_step."""

from __future__ import annotations

import pytest
from aiogram.fsm.state import State, StatesGroup

from libs.flows.text_step import StepValue, TextStep


class _Steps(StatesGroup):
    name = State()
    age = State()
    confirm = State()


def _ok(_raw: str) -> StepValue:
    return StepValue(ok=True, value="X")


def _screen(_data: dict) -> tuple[str, None]:
    return ("next?", None)


def test_step_value_is_frozen_slots() -> None:
    assert StepValue.__dataclass_params__.frozen is True
    assert "__slots__" in StepValue.__dict__


def test_text_step_is_frozen_slots() -> None:
    assert TextStep.__dataclass_params__.frozen is True
    assert "__slots__" in TextStep.__dict__


def test_text_step_allowed_defaults_to_text() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_ok,
        store_key="name",
        next_state=None,
    )
    assert step.allowed == frozenset({"text"})


def test_text_step_requires_next_screen_when_next_state_set() -> None:
    with pytest.raises(ValueError, match="next_screen"):
        TextStep(
            state=_Steps.name,
            validate=_ok,
            store_key="name",
            next_state=_Steps.age,  # set but no next_screen
        )


def test_text_step_accepts_next_state_with_next_screen() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_ok,
        store_key="name",
        next_state=_Steps.age,
        next_screen=_screen,
    )
    assert step.next_state is _Steps.age
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/flows/test_text_step.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.flows.text_step'`.

- [ ] **Step 3: Write minimal implementation**

Create `libs/flows/text_step.py`:
```python
"""Generic single-step validated text-input engine (AD1 §3).

One validated text step rendered on the consumer's single living anchor
message. The consumer owns the anchor msg-id (its 24h flow key / FSM data)
and the terminal SAVE/CANCEL business; this engine only handles the linear
«valid → store → advance» transition and surfaces anchor loss.

The first prompt is rendered by the consumer's entry handler; the engine
renders only the screen shown AFTER a successful step (via `next_screen`).
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import InlineKeyboardMarkup, Message

from libs.common.autodelete import reply_and_autodelete
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

type Screen = tuple[str, InlineKeyboardMarkup | None]
type NextScreen = Callable[[dict[str, Any]], Screen]


@dataclass(frozen=True, slots=True)
class StepValue:
    """Validator result: parsed value when `ok`, else bilingual error text."""

    ok: bool
    value: str


@dataclass(frozen=True, slots=True)
class TextStep:
    """One validated text-input step.

    `next_screen(data)` returns the (text, keyboard) rendered on the anchor
    after this step succeeds — receives the collected FSM data so dynamic
    screens (a confirm summary) and static field prompts are uniform.
    Required when `next_state` is set; ignored when `next_state` is None
    (terminal → `on_done`).
    """

    state: State
    validate: Callable[[str], StepValue]
    store_key: str
    next_state: State | None
    next_screen: NextScreen | None = None
    allowed: frozenset[str] = field(default_factory=lambda: frozenset({"text"}))

    def __post_init__(self) -> None:
        if self.next_state is not None and self.next_screen is None:
            msg = "next_screen is required when next_state is set"
            raise ValueError(msg)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/flows/test_text_step.py -q`
Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add libs/flows/text_step.py tests/libs/flows/test_text_step.py
git commit -m "feat(libs): TextStep/StepValue dataclasses for text-step engine

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 6: `register_text_step` — the engine handler

**Files:**
- Modify: `libs/flows/text_step.py`
- Test: `tests/libs/flows/test_text_step.py`

This task adds the handler factory and drives it through `MockTelegramBot`. A shared `_build_dp` test factory wires a `/enter` command (renders the FIRST screen + sets state, simulating the consumer's entry handler) and registers ONE `TextStep`. Behaviours covered: valid→advance (anchor edited), valid→`on_done` (terminal), invalid→autodelete reply (anchor unchanged, stays in state), anchor-lost→`on_anchor_lost`, anchor-lost (no callback)→ERROR log, edit-field (`next_state=confirm`→summary), and the `flow_step_input` INFO event.

- [ ] **Step 1: Write the failing test (valid → advance)**

Append to `tests/libs/flows/test_text_step.py`:
```python
from aiogram import Dispatcher, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy
from aiogram.types import Message
from structlog.testing import capture_logs

from libs.flows.text_step import register_text_step
from tests.mock_server import MockTelegramBot


@pytest.fixture(autouse=True)
def _no_background_delete(monkeypatch) -> None:
    """Stub schedule_delete so handler tests leave no dangling 3s delete task
    that would fire against a closed FakeServer session after teardown
    (testing.md §21). The real scheduling is covered by test_autodelete.py.
    """
    monkeypatch.setattr("libs.common.autodelete.schedule_delete", lambda *a, **k: None)


def _name_validator(raw: str) -> StepValue:
    if len(raw) < 2:
        return StepValue(ok=False, value="too short")
    return StepValue(ok=True, value=raw.title())


def _build_dp(
    *,
    step: TextStep,
    anchor_returns_none: bool = False,
    with_anchor_lost: bool = True,
) -> tuple[Dispatcher, dict]:
    """Wire a dispatcher with a /enter entry handler + one text step.

    The shared `holder` dict records anchor id and callback side effects.
    """
    holder: dict = {"anchor_id": None, "done": None, "lost": None}
    dp = Dispatcher(storage=MemoryStorage(), fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    router = Router()

    @router.message(Command("enter"))
    async def _enter(message: Message, state: FSMContext) -> None:
        sent = await message.answer("Q1: name?")
        holder["anchor_id"] = sent.message_id
        await state.set_state(step.state)

    async def anchor(_tid: int) -> int | None:
        return None if anchor_returns_none else holder["anchor_id"]

    async def on_done(tid: int, data: dict) -> None:
        holder["done"] = (tid, data)

    async def on_anchor_lost(tid: int) -> None:
        holder["lost"] = tid

    register_text_step(
        router,
        step,
        anchor=anchor,
        on_done=on_done,
        on_anchor_lost=on_anchor_lost if with_anchor_lost else None,
    )
    dp.include_router(router)
    return dp, holder


async def test_valid_input_advances_and_edits_anchor() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: (f"Q2: age? (name={data['name']})", None),
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        anchor_id = holder["anchor_id"]
        await bot.send_message("гулнора")

        anchor_msg = bot.get_message(anchor_id)
        assert anchor_msg is not None
        assert "Q2: age?" in anchor_msg.text
        assert "name=Гулнора" in anchor_msg.text  # .title() stored
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/flows/test_text_step.py::test_valid_input_advances_and_edits_anchor -q`
Expected: FAIL — `ImportError: cannot import name 'register_text_step'`.

- [ ] **Step 3: Write the full implementation**

Append to `libs/flows/text_step.py`:
```python
def register_text_step(
    router: Router,
    step: TextStep,
    *,
    anchor: Callable[[int], Awaitable[int | None]],
    on_done: Callable[[int, dict[str, Any]], Awaitable[None]] | None = None,
    on_anchor_lost: Callable[[int], Awaitable[None]] | None = None,
) -> None:
    """Register the message handler for one `TextStep` on `router`.

    `anchor(telegram_id)` resolves the living anchor msg-id (None → the
    consumer's flow key expired → recovery). On valid input: store the value,
    delete the user's message, then advance (`next_state` + edit anchor via
    `next_screen`) or finish (`on_done`). On invalid input: a 3s self-deleting
    reply; the anchor prompt is untouched. Content-TYPE is enforced by the
    global ContentFilterMiddleware — the consumer registers a ContentRule per
    step state; this handler only matches `F.text`.
    """

    @router.message(StateFilter(step.state), F.text)
    async def _on_text(message: Message, state: FSMContext) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        assert message.text is not None
        tid = message.from_user.id
        raw = message.text.strip()

        result = step.validate(raw)
        logger.info(
            "flow_step_input",
            state=step.state.state,
            content_type="text",
            ok=result.ok,
            telegram_id=tid,
        )

        if not result.ok:
            await reply_and_autodelete(message, result.value)
            return

        anchor_msg_id = await anchor(tid)
        if anchor_msg_id is None:
            # No silent dead-end (AD1-2 / logging.md §5).
            if on_anchor_lost is not None:
                await on_anchor_lost(tid)
            else:
                logger.error("flow_anchor_lost", state=step.state.state, telegram_id=tid)
            return

        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await message.bot.delete_message(tid, message.message_id)

        await state.update_data({step.store_key: result.value})
        data = await state.get_data()

        if step.next_state is None:
            if on_done is not None:
                await on_done(tid, data)
            return

        await state.set_state(step.next_state)
        assert step.next_screen is not None  # guaranteed by __post_init__
        text, keyboard = step.next_screen(data)
        await edit_message(
            message.bot,
            chat_id=tid,
            message_id=anchor_msg_id,
            text=text,
            reply_markup=keyboard,
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/flows/test_text_step.py::test_valid_input_advances_and_edits_anchor -q`
Expected: PASS.

- [ ] **Step 5: Add the remaining behaviour tests**

Append to `tests/libs/flows/test_text_step.py`:
```python
async def test_terminal_step_calls_on_done() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=None,
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        await bot.send_message("гулнора")

    assert holder["done"] is not None
    tid, data = holder["done"]
    assert data["name"] == "Гулнора"


async def test_invalid_input_replies_and_leaves_anchor_unchanged() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        anchor_id = holder["anchor_id"]
        await bot.send_message("я")  # 1 char → invalid

        anchor_msg = bot.get_message(anchor_id)
        assert anchor_msg is not None
        assert anchor_msg.text == "Q1: name?"  # unchanged
        assert any(
            m.text == "too short" for m in bot.get_bot_messages()
        )  # error reply sent


async def test_anchor_lost_calls_recovery_callback() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, holder = _build_dp(step=step, anchor_returns_none=True)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        await bot.send_message("гулнора")

    assert holder["lost"] is not None  # on_anchor_lost fired — no silent exit


async def test_anchor_lost_without_callback_logs_error() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.age,
        next_screen=lambda data: ("Q2: age?", None),
    )
    dp, _holder = _build_dp(
        step=step, anchor_returns_none=True, with_anchor_lost=False
    )

    with capture_logs() as logs:
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/enter")
            await bot.send_message("гулнора")

    assert any(e["event"] == "flow_anchor_lost" for e in logs)


async def test_edit_field_returns_to_summary() -> None:
    """next_state=confirm renders a dynamic summary — same engine."""
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=_Steps.confirm,
        next_screen=lambda data: (f"Итог: {data['name']}", None),
    )
    dp, holder = _build_dp(step=step)

    async with MockTelegramBot(dp) as bot:
        await bot.send_message("/enter")
        anchor_id = holder["anchor_id"]
        await bot.send_message("гулнора")

        anchor_msg = bot.get_message(anchor_id)
        assert anchor_msg is not None
        assert anchor_msg.text == "Итог: Гулнора"


async def test_flow_step_input_logged_for_valid_and_invalid() -> None:
    step = TextStep(
        state=_Steps.name,
        validate=_name_validator,
        store_key="name",
        next_state=None,
    )
    dp, _holder = _build_dp(step=step)

    with capture_logs() as logs:
        async with MockTelegramBot(dp) as bot:
            await bot.send_message("/enter")
            await bot.send_message("я")        # invalid
            await bot.send_message("гулнора")  # valid

    events = [e for e in logs if e["event"] == "flow_step_input"]
    assert {e["ok"] for e in events} == {True, False}
    assert all(e["content_type"] == "text" for e in events)
```

- [ ] **Step 6: Run the full text_step suite**

Run: `pytest tests/libs/flows/test_text_step.py -q`
Expected: PASS (all dataclass + handler tests).

- [ ] **Step 7: Commit**

```bash
git add libs/flows/text_step.py tests/libs/flows/test_text_step.py
git commit -m "feat(libs): register_text_step engine — validate/advance/anchor-loss

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 7: Export text_step symbols from `libs.flows`

**Files:**
- Modify: `libs/flows/__init__.py`
- Test: `tests/libs/flows/test_text_step.py`

- [ ] **Step 1: Write the failing test**

Append to `tests/libs/flows/test_text_step.py`:
```python
def test_text_step_symbols_exported_from_libs_flows() -> None:
    import libs.flows as flows

    assert flows.TextStep is TextStep
    assert flows.StepValue is StepValue
    assert flows.register_text_step is register_text_step
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/flows/test_text_step.py::test_text_step_symbols_exported_from_libs_flows -q`
Expected: FAIL — `AttributeError: module 'libs.flows' has no attribute 'TextStep'`.

- [ ] **Step 3: Write minimal implementation**

In `libs/flows/__init__.py`, add the import block (after the `text_input_llm` import) and extend `__all__`:
```python
from libs.flows.text_step import (
    StepValue,
    TextStep,
    register_text_step,
)
```

Add to `__all__` (keep it sorted): `"StepValue"`, `"TextStep"`, `"register_text_step"`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/libs/flows/test_text_step.py::test_text_step_symbols_exported_from_libs_flows -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/__init__.py tests/libs/flows/test_text_step.py
git commit -m "feat(libs): export TextStep/StepValue/register_text_step from libs.flows

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 8: Final verification — full suite + spec-sync confirmation

**Files:** none created. Verification + confirmation only.

- [ ] **Step 1: Run the full default test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS — no regressions. (AD1 is additive; the only edited shared file is `content_filter.py` + `libs/flows/__init__.py`, both covered.)

- [ ] **Step 2: Confirm NO spec-sync doc is needed**

Verify against AD1 design §Spec-sync: AD1 is pure infrastructure with NO trainee/manager-facing surface, so there is **no `docs/<project>/` business spec for AD1**. The user-facing intake spec ships with AD2 (`docs/ad_telegram/ad-intake.md`). No action — this step is a deliberate confirmation that the phase's normally-final spec task is intentionally absent here.

- [ ] **Step 3: Confirm scope discipline**

Verify NONE of these were touched (forbidden / out-of-scope):
- `CLAUDE.md`, `.claude/rules/*`, `.claude/settings.json`, hooks, commands.
- The 3 existing `normalize_phone` call-sites (`contact_phone_repo.py`, `add_contact.py`, `call_service.py`) — migration is a SEPARATE phase.
- `add_contact.py` `reply_and_autodelete` migration and `ContentFilterMiddleware._block` refactor — both optional, out of AD1 scope.
- The AD1 backlog row in `.claude/rules/development-plan.md` — deleted only at post-work `/commit`, not now.

Run: `git diff --name-only main..HEAD` and confirm the changed set is exactly:
`libs/common/phone.py`, `libs/common/autodelete.py`, `libs/flows/text_step.py`, `libs/flows/__init__.py`, `libs/templates/content_filter.py`, and their four test files.

- [ ] **Step 4: Handoff to post-work**

AD1 is implementation-complete. Per `.claude/rules/development-plan.md`, post-work runs in a FRESH session in strict order: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`. The backlog-row deletion happens at `/commit`.

---

## Self-Review

**Spec coverage** (AD1 design → task):
- §1 `reply_and_autodelete` (AD1-1 async+awaited, bot-blocked suppress) → Task 4. ✅
- §2 `parse_uz_phone` (no `+`, cc==998, MOBILE/FIXED_LINE_OR_MOBILE, NumberParseException→None, E.164) → Task 2. ✅
- §2a `normalize_phone` (strip +/space/dash, idempotent, hypothesis) → Task 1. ✅
- §3 `text_step` (StepValue/TextStep/register_text_step, valid→advance, next_state=None→on_done, invalid→autodelete, anchor-lost→on_anchor_lost/ERROR, edit-field→summary) → Tasks 5-6. ✅
- §Bilingual `send_text_formal` + UZ-branch test → Task 3. ✅
- §Logging `flow_step_input` INFO → Task 6 (step 5 + step 5 test). ✅
- §Edge cases: P4 (FIXED_LINE_OR_MOBILE) Task 2; P2 (NumberParseException) Task 2; 48h delete (`contextlib.suppress`) Task 6; AD1-2 anchor-lost Task 6; bot-blocked Task 4; handler order (`Command` registered before the step `F.text` handler in `_build_dp`) Task 6; validator-bug-propagates (engine never wraps `validate`) Task 6 impl. ✅
- §Spec-sync (no doc) → Task 8. ✅
- §Dependencies (none) → confirmed; AD1 imports only stdlib + `phonenumbers` + existing `libs.common.schedule_delete` + `libs.telegram.edit_message`. ✅

**Placeholder scan:** none — every code/test step carries complete content.

**Type consistency:** `StepValue(ok, value)`, `TextStep(state, validate, store_key, next_state, next_screen, allowed)`, `register_text_step(router, step, *, anchor, on_done, on_anchor_lost)`, `normalize_phone(raw)->str`, `parse_uz_phone(raw)->str|None`, `reply_and_autodelete(message, text, *, delay)`, `ContentFilterTemplates.send_text_formal()` — names identical across all tasks and matched in `__init__` exports.
