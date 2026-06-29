# Phase 44: Trainee Handlers — Dialog → Callback Handlers + Render

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace aiogram-dialog (3 windows + getters + bg.update) with plain callback handlers + render functions, using RedisTraineeSession + RedisCallState (from Phase 43) as the single storage layer.

**Architecture:** Handlers receive callback → call service → render card via `_edit_or_send`. One TraineeCardService collects data from 3 sources (Contact repo, RedisCallState, RedisTraineeSession). Webhook handler records result + renders card immediately (~1s). Poller is a fallback for two edge cases: (1) webhook didn't arrive — poller finds result via Unitalk API, (2) call was lost — poller writes FAIL after 60s of silence. Poller also auto-restores on bot restart via Redis SCAN.

**Tech Stack:** aiogram 3, Dishka DI, Redis (via Phase 43 classes), structlog, stamina

---

## File Structure

### Files to CREATE

| File | Purpose |
|------|---------|
| `call_bot/features/trainee/callbacks.py` | `TraineeAction(CallbackData, prefix="trainee")` — all trainee inline button actions |
| `call_bot/features/trainee/render.py` | `render_card()`, `render_batch_list()`, `_edit_or_send()`, `format_card_text()`, `format_batch_text()`, `build_card_keyboard()`, `build_batch_keyboard()` |
| `call_bot/features/trainee/handlers/card.py` | `create_card_router()` → on_contact, on_call, on_retry (no on_cancel — poller handles timeout) |
| `call_bot/features/trainee/handlers/batch.py` | `create_batch_router()` → on_understood, on_back, on_new_batch |
| `call_bot/models/card_data.py` | `CardData(frozen dataclass)` — result of TraineeCardService |
| `call_bot/services/trainee_card_service.py` | `TraineeCardService` |
| `call_bot/providers/trainee_card.py` | `TraineeCardProvider` (REQUEST scope: TraineeCardService → CardDataFetcher) |
| `tests/features/trainee/test_render.py` | Tests for render functions + _edit_or_send |
| `tests/features/trainee/test_card_handlers.py` | Tests for card handler logic (on_call_impl etc.) |
| `tests/features/trainee/test_batch_handlers.py` | Tests for batch handler logic |
| `tests/services/test_trainee_card_service.py` | Tests for TraineeCardService |

### Files to MODIFY

| File | What changes |
|------|-------------|
| `call_bot/features/trainee/__init__.py` | Remove dialog import/setup, add callback routers, remove ContentFilterMiddleware on dialog |
| `call_bot/features/trainee/handlers/__init__.py` | Register card + batch sub-routers |
| `call_bot/features/trainee/handlers/start.py` | Remove dialog_manager, use RedisTraineeSession + RedisCallState |
| `call_bot/services/protocols.py` | Add `CardDataFetcher`, remove `WebhookResultWriter`, `WebhookResultConsumer`, `CallResultPoller` (dead — never injected) |
| `call_bot/services/call_poller.py` | Remove bg.update, use RedisCallState + CardDataFetcher + render_card. Remove WebhookResultWriter dep |
| `call_bot/providers/call_poller.py` | Update deps (remove WebhookResultWriter, add RedisCallState/RedisTraineeSession/CardDataFetcher) |
| `call_bot/webhook/unitalk.py` | Replace `result_store.store_result()` + `bg.update()` with `call_state.set_result()` + `render_card()` (webhook renders immediately) |
| `call_bot/webhook/server.py` | Replace `result_store`/`bg_factory` with `call_state`/`session`/`reader` in `create_webhook_app()` |
| `main.py` | Remove `set_bg_factory()`, update `create_webhook_app()` args |
| `call_bot/features/topic/handlers/trainee_list.py` | Add `session.reset()` + `call_state.reset()` on deactivation |
| `call_bot/repositories/redis_call_state.py` | Add `lang` field to `set_calling()`. Add `get_batch_states(tid, cids) -> dict[int, ContactState]` — single `hmget` instead of N `hget` calls |
| `call_bot/models/call_state.py` | Add `lang: str \| None = None` to `ContactState` — propagated from Redis |

### Files to DELETE

| File | Reason |
|------|--------|
| `call_bot/features/trainee/dialog/` | Entire directory — replaced by callbacks + render |
| `call_bot/features/trainee/states.py` | `ManagerSG` no longer needed (no dialog windows) |
| `call_bot/features/trainee/types.py` | `BatchEntry`/`ContactCardData`/`BatchListData` — replaced by Redis models |
| `call_bot/common/bg.py` | `BgManagerFactory` accessor — no more `bg.update()` |
| `call_bot/services/webhook_result_store.py` | Replaced by `RedisCallState` |
| `call_bot/providers/webhook.py` | `WebhookProvider` — `WebhookResultStore` no longer exists |
| `tests/features/test_contact_card.py` | Replaced by `tests/features/trainee/test_card_handlers.py` |
| `tests/features/test_batch_list.py` | Replaced by `tests/features/trainee/test_batch_handlers.py` |

---

## Chunk 1: TraineeCardService + CardDataFetcher Protocol

### Task 1: CardData model + TraineeCardService

**Files:**
- Create: `call_bot/services/trainee_card_service.py`
- Modify: `call_bot/services/protocols.py`
- Test: `tests/services/test_trainee_card_service.py`

- [ ] **Step 1: Write the failing test for TraineeCardService.get_card_data**

```python
# tests/services/test_trainee_card_service.py
"""Tests for TraineeCardService — collects card data from 3 sources."""

from unittest.mock import AsyncMock

import pytest

from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.services.trainee_card_service import TraineeCardService


def _make_contact(**overrides):
    from datetime import UTC, datetime
    from call_bot.models.contact import Contact
    now = datetime.now(UTC)
    defaults = {
        "id": 42, "phone": "+79001234567", "name": "Anna",
        "created_at": now, "updated_at": now,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


class TestGetCardData:
    async def test_returns_card_data_with_all_fields(self) -> None:
        session = AsyncMock()
        session.get_msg_id.return_value = 999
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        contact = _make_contact()
        reader.get_by_id.return_value = contact

        service = TraineeCardService(session=session, call_state=call_state, reader=reader)
        result = await service.get_card_data(telegram_id=100, contact_id=42)

        assert isinstance(result, CardData)
        assert result.contact is contact
        assert result.call_state == ContactState()
        assert result.msg_id == 999

    async def test_delegates_to_correct_sources(self) -> None:
        session = AsyncMock()
        session.get_msg_id.return_value = 777
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(id=55)

        service = TraineeCardService(session=session, call_state=call_state, reader=reader)
        await service.get_card_data(telegram_id=200, contact_id=55)

        session.get_msg_id.assert_awaited_once_with(200)
        call_state.get_state.assert_awaited_once_with(200, 55)
        reader.get_by_id.assert_awaited_once_with(55)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/services/test_trainee_card_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.services.trainee_card_service'`

- [ ] **Step 3: Write CardData model + TraineeCardService + CardDataFetcher protocol**

```python
# call_bot/models/card_data.py
"""Frozen dataclass for card display data — returned by TraineeCardService."""

from dataclasses import dataclass

from call_bot.models.call_state import ContactState
from call_bot.models.contact import Contact


@dataclass(frozen=True, slots=True)
class CardData:
    """Complete data needed to render a contact card.

    Fields:
        contact: Contact record from DB
        call_state: Current call state from Redis
        msg_id: Telegram message_id of the card for edit (None if not sent yet)
    """

    contact: Contact
    call_state: ContactState
    msg_id: int | None
```

```python
# call_bot/services/trainee_card_service.py
"""TraineeCardService — collects card display data from 3 sources."""

from call_bot.models.card_data import CardData
from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession


class TraineeCardService:
    """Collects card data from Contact repo + RedisCallState + RedisTraineeSession."""

    __slots__ = ("_call_state", "_reader", "_session")

    def __init__(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
    ) -> None:
        self._session = session
        self._call_state = call_state
        self._reader = reader

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData:
        """Fetch contact, call state, and msg_id from their respective sources."""
        contact = await self._reader.get_by_id(contact_id)
        state = await self._call_state.get_state(telegram_id, contact_id)
        msg_id = await self._session.get_msg_id(telegram_id)
        return CardData(contact=contact, call_state=state, msg_id=msg_id)
```

Add CardDataFetcher protocol to `call_bot/services/protocols.py`:

```python
# Add to protocols.py (TYPE_CHECKING section add CardData import)
if TYPE_CHECKING:
    from call_bot.models.card_data import CardData

@runtime_checkable
class CardDataFetcher(Protocol):
    """Trainee card — fetch all data needed for card rendering."""

    async def get_card_data(self, telegram_id: int, contact_id: int) -> CardData: ...
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/services/test_trainee_card_service.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/card_data.py call_bot/services/trainee_card_service.py call_bot/services/protocols.py tests/services/test_trainee_card_service.py
git commit -m "feat: add CardData model + TraineeCardService + CardDataFetcher protocol (Phase 44)"
```

### Task 2: TraineeCardProvider (DI wiring)

**Files:**
- Create: `call_bot/providers/trainee_card.py`

- [ ] **Step 1: Write TraineeCardProvider**

```python
# call_bot/providers/trainee_card.py
"""TraineeCard DI provider — REQUEST scope."""

from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from call_bot.services.trainee_card_service import TraineeCardService


class TraineeCardProvider(Provider):
    """REQUEST scope: TraineeCardService → CardDataFetcher."""

    @provide(scope=Scope.REQUEST)
    def trainee_card_service(
        self,
        session: RedisTraineeSession,
        call_state: RedisCallState,
        reader: ContactByIdReader,
    ) -> AnyOf[TraineeCardService, CardDataFetcher]:
        return TraineeCardService(
            session=session, call_state=call_state, reader=reader,
        )
```

- [ ] **Step 2: Verify auto-discovery picks it up**

Run: `python -c "from call_bot.providers import get_all_providers; print([type(p).__name__ for p in get_all_providers()])"`
Expected: `TraineeCardProvider` in the list

- [ ] **Step 3: Commit**

```bash
git add call_bot/providers/trainee_card.py
git commit -m "feat: add TraineeCardProvider for DI wiring (Phase 44)"
```

---

## Chunk 2: CallbackData + Render Functions

### Task 3: TraineeAction CallbackData

**Files:**
- Create: `call_bot/features/trainee/callbacks.py`

- [ ] **Step 1: Write TraineeAction**

```python
# call_bot/features/trainee/callbacks.py
"""Callback data for trainee inline buttons."""

from aiogram.filters.callback_data import CallbackData


class TraineeAction(CallbackData, prefix="trainee"):
    """All trainee card/batch inline button actions.

    Actions: understood, contact, call, retry, back, new_batch
    """

    action: str
    contact_id: int | None = None
```

- [ ] **Step 2: Commit**

```bash
git add call_bot/features/trainee/callbacks.py
git commit -m "feat: add TraineeAction CallbackData (Phase 44)"
```

### Task 4: Render functions — format_card_text, build_card_keyboard, format_batch_text, build_batch_keyboard

**Files:**
- Create: `call_bot/features/trainee/render.py`
- Test: `tests/features/trainee/test_render.py`

**Colored batch buttons (Telegram Bot API `style` parameter):**

Batch list buttons use `InlineKeyboardButton.style` to indicate contact status:
- `"primary"` (синий) — не звонили, или retry доступен (trainee должна действовать)
- `"success"` (зелёный) — дозвонилась (ANSWER)
- `"danger"` (красный) — контакт закрыт: retry исчерпан или WRONG_PHONE

Emoji иконки (⬜✅🔄📵) убираются из текста кнопки — остаётся только номер (1, 2, 3...). Цвет кнопки = статус контакта. Синяя = надо что-то делать. Красная = больше делать нечего.

Поле `style` ещё не типизировано в aiogram — передаём через `# type: ignore[call-arg]`.

```python
# Пример: кнопка "дозвонилась"
InlineKeyboardButton(
    text="3",
    callback_data=TraineeAction(action="contact", contact_id=cid).pack(),
    style="success",  # type: ignore[call-arg]
)
```

- [ ] **Step 1: Write tests for format_card_text**

Test that format_card_text builds correct card text for different ContactState scenarios (initial, calling, result, error).

```python
# tests/features/trainee/test_render.py
"""Tests for trainee render functions."""

from unittest.mock import AsyncMock, patch

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

from call_bot.features.trainee.render import (
    CardFlags,
    _edit_or_send,
    build_batch_keyboard,
    build_card_keyboard,
    contact_button_style,
    format_batch_text,
    format_card_text,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult


class TestContactButtonStyle:
    def test_not_called_is_primary(self) -> None:
        assert contact_button_style(ContactState()) == "primary"

    def test_answer_is_success(self) -> None:
        assert contact_button_style(ContactState(result=CallResult.ANSWER)) == "success"

    def test_noanswer_retry_available_is_primary(self) -> None:
        """Retry available = blue (trainee must retry)."""
        assert contact_button_style(ContactState(result=CallResult.NOANSWER, retry_count=0)) == "primary"

    def test_noanswer_retry_exhausted_is_danger(self) -> None:
        """Retry exhausted = red (contact closed)."""
        assert contact_button_style(ContactState(result=CallResult.NOANSWER, retry_count=1)) == "danger"

    def test_busy_retry_available_is_primary(self) -> None:
        assert contact_button_style(ContactState(result=CallResult.BUSY, retry_count=0)) == "primary"

    def test_busy_retry_exhausted_is_danger(self) -> None:
        assert contact_button_style(ContactState(result=CallResult.BUSY, retry_count=1)) == "danger"

    def test_fail_retry_exhausted_is_danger(self) -> None:
        assert contact_button_style(ContactState(result=CallResult.FAIL, retry_count=1)) == "danger"

    def test_calling_is_primary(self) -> None:
        assert contact_button_style(ContactState(started_at=123.0)) == "primary"

    def test_wrong_phone_is_danger(self) -> None:
        from call_bot.errors import CallError
        assert contact_button_style(ContactState(before_call_error=CallError.WRONG_PHONE)) == "danger"

    def test_sip_error_is_primary(self) -> None:
        from call_bot.errors import CallError
        assert contact_button_style(ContactState(before_call_error=CallError.SIP_NOT_FOUND)) == "primary"


class TestBuildBatchKeyboard:
    def test_buttons_have_correct_styles(self) -> None:
        batch = [1, 2, 3]
        states = {
            1: ContactState(),  # not called → primary
            2: ContactState(result=CallResult.ANSWER),  # reached → success
            3: ContactState(result=CallResult.NOANSWER),  # not reached → danger
        }
        kb = build_batch_keyboard(batch, states, all_processed=False)
        buttons = [btn for row in kb.inline_keyboard for btn in row
                   if btn.callback_data and "contact" in btn.callback_data]
        # Verify button texts are just numbers (no emoji)
        assert buttons[0].text == "1"
        assert buttons[1].text == "2"
        assert buttons[2].text == "3"


class TestFormatCardText:
    def test_initial_state_shows_call_button_label(self) -> None:
        text, flags = format_card_text(
            phone="+79001234567", name="Anna", city="Moscow",
            age=28, height=170, weight=60, children_count=1,
            cesarean_count="0", blood_type="II+",
            state=ContactState(),
        )
        assert "+79001234567" in text
        assert "Anna" in text
        assert flags["show_call"] is True
        assert flags["is_calling"] is False
        assert flags["has_result"] is False

    def test_calling_state(self) -> None:
        _, flags = format_card_text(
            phone="+79001234567", name=None, city=None,
            age=None, height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None,
            state=ContactState(started_at=1234567890.0),
        )
        assert flags["is_calling"] is True
        assert flags["show_call"] is False
        assert flags["show_back"] is False
        # No show_cancel — poller handles timeout automatically

    def test_result_answer_state(self) -> None:
        _, flags = format_card_text(
            phone="+79001234567", name=None, city=None,
            age=None, height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None,
            state=ContactState(result=CallResult.ANSWER, seconds_talk=30),
        )
        assert flags["has_result"] is True
        assert flags["show_retry"] is False

    def test_result_noanswer_retry_available(self) -> None:
        _, flags = format_card_text(
            phone="+79001234567", name=None, city=None,
            age=None, height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None,
            state=ContactState(result=CallResult.NOANSWER, retry_count=0),
        )
        assert flags["has_result"] is True
        assert flags["show_retry"] is True
        # Text should suggest retry, not "переходите к следующему"
        assert "перезвонить" in flags["result_text"].lower() or "qayta" in flags["result_text"].lower()

    def test_result_noanswer_retry_exhausted(self) -> None:
        _, flags = format_card_text(
            phone="+79001234567", name=None, city=None,
            age=None, height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None,
            state=ContactState(result=CallResult.NOANSWER, retry_count=1),
        )
        assert flags["has_result"] is True
        assert flags["show_retry"] is False
        # Text should say "переходите к следующему", not "перезвоните"
        assert "следующему" in flags["result_text"] or "keyingi" in flags["result_text"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/features/trainee/test_render.py::TestFormatCardText -v`
Expected: FAIL — module not found

- [ ] **Step 3: Write render.py — format functions + build_keyboard + _edit_or_send**

```python
# call_bot/features/trainee/render.py
"""Trainee card/batch rendering — pure presentation functions."""

from typing import TypedDict

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.errors import CallError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import (
    BatchListTemplates,
    ContactCardTemplates,
)
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.models.card_data import CardData

logger = structlog.get_logger(__name__)

_RETRYABLE_STATES = frozenset({CallResult.BUSY, CallResult.NOANSWER, CallResult.FAIL})
_MAX_RETRIES = 1
_DEFAULT_STATE = ContactState()  # shared immutable instance — avoids per-call allocation


class CardFlags(TypedDict):
    """UI flags for contact card rendering. Typed dict for mypy safety."""

    show_call: bool
    show_retry: bool
    is_calling: bool
    show_back: bool
    has_result: bool
    result_text: str | None
    calling_text: str | None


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
        height=height, weight=weight, children_count=children_count,
        cesarean_count=cesarean_count, blood_type=blood_type,
    )
    flags: CardFlags = {
        "show_call": False,
        "show_retry": False,
        "is_calling": False,
        "show_back": True,
        "has_result": False,
        "result_text": None,
        "calling_text": None,
    }

    # DONE states (result is set)
    if state.result is not None:
        flags["has_result"] = True
        if state.result in _RETRYABLE_STATES and state.retry_count >= _MAX_RETRIES:
            # Retry exhausted — different text, no retry button
            flags["result_text"] = ContactCardTemplates.call_result_exhausted()
        else:
            flags["result_text"] = ContactCardTemplates.call_result_text(
                unitalk_state=state.result.value, seconds_talk=state.seconds_talk,
            )
            flags["show_retry"] = (
                state.result in _RETRYABLE_STATES and state.retry_count < _MAX_RETRIES
            )
        return card_text, flags

    # ERROR state (before_call_error set, no result yet)
    if state.before_call_error is not None:
        show_call = state.before_call_error != CallError.WRONG_PHONE
        flags["has_result"] = True
        flags["result_text"] = ContactCardTemplates.call_error_text(
            state.before_call_error.value,
        )
        flags["show_call"] = show_call
        return card_text, flags

    # CALLING state (started_at set, waiting for result)
    if state.started_at is not None:
        flags["is_calling"] = True
        flags["show_back"] = False
        # No cancel button — poller handles all timeout scenarios
        flags["calling_text"] = ContactCardTemplates.call_in_progress()
        return card_text, flags

    # INITIAL state — show call button
    flags["show_call"] = True
    return card_text, flags


def build_card_keyboard(contact_id: int, flags: CardFlags) -> InlineKeyboardMarkup:
    """Build inline keyboard for contact card based on flags."""
    rows: list[list[InlineKeyboardButton]] = []

    # No cancel button — poller auto-resolves all scenarios
    if flags.get("show_call"):
        btn_text = ContactCardTemplates.btn_call()
        rows.append([InlineKeyboardButton(
            text=btn_text,
            callback_data=TraineeAction(action="call", contact_id=contact_id).pack(),
        )])
    if flags.get("show_retry"):
        rows.append([InlineKeyboardButton(
            text=ContactCardTemplates.btn_retry_call(),
            callback_data=TraineeAction(action="retry", contact_id=contact_id).pack(),
        )])
    if flags.get("show_back", True):
        rows.append([InlineKeyboardButton(
            text=ContactCardTemplates.btn_back(),
            callback_data=TraineeAction(action="back").pack(),
        )])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def _is_processed(state: ContactState) -> bool:
    """Contact is processed when no more calls will be made."""
    if state.before_call_error == CallError.WRONG_PHONE:
        return True  # wrong number — nothing to do
    if state.result is None:
        return False
    if state.result in _RETRYABLE_STATES:
        return state.retry_count >= _MAX_RETRIES
    return True  # ANSWER or unknown states


def contact_button_style(state: ContactState) -> str:
    """Map ContactState to Telegram button style.

    - "primary" (blue) — not called, calling, or has retry available (trainee must act)
    - "success" (green) — reached (ANSWER)
    - "danger" (red) — closed: retry exhausted or WRONG_PHONE (nothing left to do)
    """
    if state.result is not None:
        if state.result == CallResult.ANSWER:
            return "success"  # green — reached
        # NOANSWER/BUSY/FAIL — red only if retry exhausted
        if state.retry_count >= _MAX_RETRIES:
            return "danger"   # red — closed
        return "primary"      # blue — must retry
    if state.before_call_error == CallError.WRONG_PHONE:
        return "danger"       # red — wrong number, closed
    return "primary"          # blue — not called / SIP error / calling


class BatchFlags(TypedDict):
    """UI flags for batch list rendering."""

    count: int
    is_empty: bool
    all_processed: bool


def format_batch_text(
    batch: list[int],
    states: dict[int, ContactState],
) -> tuple[str, BatchFlags]:
    """Build batch list header text and flags."""
    processed = sum(1 for cid in batch if _is_processed(states.get(cid, _DEFAULT_STATE)))
    all_processed = processed == len(batch)

    header = BatchListTemplates.batch_header(count=len(batch), processed=processed)

    return header, {
        "count": len(batch),
        "is_empty": False,
        "all_processed": all_processed,
    }


def build_batch_keyboard(
    batch: list[int],
    states: dict[int, ContactState],
    all_processed: bool,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for batch list with colored buttons.

    Button colors indicate status:
    - primary (blue) — not called, or has retry available (trainee must act)
    - success (green) — ANSWER (reached)
    - danger (red) — retry exhausted or WRONG_PHONE (contact closed)
    Button text is just the number (1-10), no emoji icons.
    """
    rows: list[list[InlineKeyboardButton]] = []

    # Contact buttons in rows of 5
    for i in range(0, len(batch), 5):
        row = [
            InlineKeyboardButton(
                text=str(j),
                callback_data=TraineeAction(action="contact", contact_id=cid).pack(),
                style=contact_button_style(states.get(cid, _DEFAULT_STATE)),  # type: ignore[call-arg]
            )
            for j, cid in enumerate(batch[i : i + 5], i + 1)
        ]
        rows.append(row)

    if all_processed:
        rows.append([InlineKeyboardButton(
            text=BatchListTemplates.btn_new_batch(),
            callback_data=TraineeAction(action="new_batch").pack(),
        )])

    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _edit_or_send(
    bot: Bot,
    telegram_id: int,
    msg_id: int,
    text: str,
    kb: InlineKeyboardMarkup,
    session: RedisTraineeSession,
) -> None:
    """Edit existing message. If failed — send new and update msg_id in Redis."""
    try:
        await bot.edit_message_text(
            text, chat_id=telegram_id, message_id=msg_id, reply_markup=kb,
        )
        return
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return
        logger.warning("edit_failed_sending_new", telegram_id=telegram_id, error=str(e))
    except TelegramNotFound:
        logger.warning("message_not_found_sending_new", telegram_id=telegram_id)

    new_msg = await bot.send_message(telegram_id, text, reply_markup=kb)
    await session.save_msg_id(telegram_id, new_msg.message_id)


async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
) -> None:
    """Render contact card. Requires pre-fetched CardData."""
    if data.msg_id is None:
        return

    text, flags = format_card_text(
        phone=data.contact.phone,
        name=data.contact.name,
        city=data.contact.city,
        age=data.contact.age,
        height=data.contact.height,
        weight=data.contact.weight,
        children_count=data.contact.children_count,
        cesarean_count=data.contact.cesarean_count,
        blood_type=data.contact.blood_type,
        state=data.call_state,
    )

    parts = [text]
    if flags.get("calling_text"):
        parts.append(flags["calling_text"])
    if flags.get("result_text"):
        parts.append(flags["result_text"])
    full_text = "\n\n".join(parts)

    kb = build_card_keyboard(data.contact.id, flags)
    await _edit_or_send(bot, telegram_id, data.msg_id, full_text, kb, session)


async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    session: RedisTraineeSession,
) -> None:
    """Render batch list. Requires pre-fetched data."""
    if not batch:
        text = BatchListTemplates.batch_empty()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
    else:
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(batch, states, flags["all_processed"])

    await _edit_or_send(bot, telegram_id, msg_id, text, kb, session)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/features/trainee/test_render.py -v`
Expected: PASS

- [ ] **Step 5: Write tests for _edit_or_send**

```python
# Add to tests/features/trainee/test_render.py

class TestEditOrSend:
    async def test_edit_success(self) -> None:
        bot = AsyncMock()
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.edit_message_text.assert_awaited_once()
        bot.send_message.assert_not_awaited()

    async def test_not_modified_is_ignored(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method="editMessageText", message="message is not modified"
        )
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.send_message.assert_not_awaited()

    async def test_message_deleted_sends_new(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramNotFound(
            method="editMessageText", message="message to edit not found"
        )
        new_msg = AsyncMock()
        new_msg.message_id = 1001
        bot.send_message.return_value = new_msg
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.send_message.assert_awaited_once()
        session.save_msg_id.assert_awaited_once_with(100, 1001)

    async def test_bad_request_other_sends_new(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method="editMessageText", message="message can't be edited"
        )
        new_msg = AsyncMock()
        new_msg.message_id = 1002
        bot.send_message.return_value = new_msg
        session = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_or_send(bot, 100, 999, "text", kb, session)
        bot.send_message.assert_awaited_once()
        session.save_msg_id.assert_awaited_once_with(100, 1002)
```

- [ ] **Step 6: Run all render tests**

Run: `pytest tests/features/trainee/test_render.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/callbacks.py call_bot/features/trainee/render.py tests/features/trainee/test_render.py
git commit -m "feat: add TraineeAction callback data + render functions (Phase 44)"
```

---

## Chunk 3: Handlers — /start, batch, card

### Task 5: Rewrite handlers/start.py

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`

- [ ] **Step 1: Rewrite start.py — remove dialog_manager, use Redis**

Replace `dialog_manager.start(ManagerSG.onboarding, mode=StartMode.RESET_STACK)` with:
1. Guard: `call_state.has_active_call()` blocks /start
2. Cancel stale poller
3. `session.reset()` + `call_state.reset()`
4. Load batch from BatchFetcher
5. `session.save_batch()` + send onboarding message + `session.save_msg_id()`

```python
# call_bot/features/trainee/handlers/start.py
"""Handler: /start — resets session and sends onboarding."""

from operator import attrgetter

import structlog
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.common.active_pollers import cancel_poller, get_active_pollers
from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.templates import (
    AccessTemplates,
    BatchListTemplates,
    OnboardingTemplates,
)
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerRoleReader

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(
        message: Message,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        manager_reader: FromDishka[ManagerRoleReader],
    ) -> None:
        assert message.from_user is not None
        telegram_id = message.from_user.id
        manager: Manager | None = message.bot  # Retrieved from middleware data
        # Actually, manager comes from middleware data["trainee"]
        # In aiogram with Dishka, middleware data is passed as handler kwargs

        # Guard: active call protection
        if await call_state.has_active_call(telegram_id):
            logger.info("start_blocked_active_call", telegram_id=telegram_id)
            await message.answer(AccessTemplates.start_blocked())
            return

        # Cancel stale pollers for this user
        for cid, info in list(get_active_pollers().items()):
            if info.telegram_id == telegram_id:
                cancel_poller(cid)

        # Full reset
        await session.reset(telegram_id)
        await call_state.reset(telegram_id)

        # Message 1: instruction (stays permanently)
        await message.answer(OnboardingTemplates.help_instruction())

        # Message 2: "Понятно" button (will be edited → batch → card)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=OnboardingTemplates.btn_understood(),
                callback_data=TraineeAction(action="understood").pack(),
            )
        ]])
        msg = await message.answer(
            OnboardingTemplates.ready_prompt(),
            reply_markup=kb,
        )
        # Save msg_id of message 2 — this is the message that gets edited
        await session.save_msg_id(telegram_id, msg.message_id)
        logger.info("start_onboarding_sent", telegram_id=telegram_id)

    return router
```

Note: Two messages sent. Message 1 = instruction (permanent, never edited). Message 2 = "Понятно" button → gets edited to batch → card → back to batch. `msg_id` in Redis = message 2.

Update `OnboardingTemplates` with new instruction text + `ready_prompt()`:
- `help_instruction()` — new text with sections (Список/Карточка/Проблема), bilingual
- `ready_prompt()` — short text above "Понятно" button: `_t(ru="Готовы начать?", uz="Boshlashga tayyormisiz?")`

Full instruction text (Russian):
```
📞 Как работать с ботом

━━ Список контактов ━━
1. Нажмите «✅ Понятно» — появится список из 10 контактов
2. Нажмите на номер (1–10) — откроется карточка
3. Цвет кнопки показывает результат:
   🔵 синяя — ещё не звонили
   🟢 зелёная — дозвонились
   🔴 красная — не дозвонились
4. Когда все обработаны — нажмите «🔄 Новый список»

━━ Карточка контакта ━━
5. Нажмите «📞 Позвонить» — начнётся звонок
6. Подождите — результат появится сам (до 1 минуты):
   • ✅ Дозвонились — разговор состоялся
   • 📵 Не ответили — можно перезвонить
7. Если не ответили — нажмите «🔄 Перезвонить» (одна попытка)
8. Нажмите «◀️ К списку» чтобы вернуться

━━ Если что-то пошло не так ━━
• Подождите 1 минуту — бот обновит карточку сам
• Если ничего не изменилось — нажмите /start
```

Full instruction text (Uzbek):
```
📞 Bot bilan qanday ishlash kerak

━━ Kontaktlar ro'yxati ━━
1. «✅ Tushunarli» tugmasini bosing — 10 ta kontakt chiqadi
2. Raqamni bosing (1–10) — kontakt kartasi ochiladi
3. Tugma rangi natijani ko'rsatadi:
   🔵 ko'k — hali qo'ng'iroq qilinmagan
   🟢 yashil — javob berdi
   🔴 qizil — javob bermadi
4. Hammasi tugagach — «🔄 Yangi ro'yxat» bosing

━━ Kontakt kartasi ━━
5. «📞 Qo'ng'iroq qilish» bosing — qo'ng'iroq boshlanadi
6. Kuting — natija o'zi chiqadi (1 daqiqagacha):
   • ✅ Javob berdi — suhbat bo'ldi
   • 📵 Javob bermadi — qayta qo'ng'iroq qilish mumkin
7. Javob bermasa — «🔄 Qayta qo'ng'iroq» bosing (bir marta)
8. «◀️ Ro'yxatga» bosing — orqaga qaytasiz

━━ Muammo bo'lsa ━━
• 1 daqiqa kuting — bot kartani o'zi yangilaydi
• Hech narsa o'zgarmasa — /start bosing
```

- [ ] **Step 2: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py
git commit -m "refactor: rewrite /start to use Redis session, no dialog (Phase 44)"
```

### Task 6: Create handlers/batch.py

**Files:**
- Create: `call_bot/features/trainee/handlers/batch.py`
- Test: `tests/features/trainee/test_batch_handlers.py`

- [ ] **Step 1: Write tests for batch handlers**

```python
# tests/features/trainee/test_batch_handlers.py
"""Tests for trainee batch handlers — on_understood, on_back, on_new_batch."""
# Test on_load_batch_impl (pure function that fetches + saves batch)
# and on_new_batch_impl (fetches next batch)
```

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Write handlers/batch.py**

```python
# call_bot/features/trainee/handlers/batch.py
"""Batch handlers — on_understood, on_back, on_new_batch."""

from operator import attrgetter

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import BatchExhaustedError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_batch_list
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.models.call_state import ContactState
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerRoleReader

logger = structlog.get_logger(__name__)


def create_batch_router() -> Router:
    """Create batch list handler router."""
    router = Router(name="trainee_batch")

    @router.callback_query(TraineeAction.filter(F.action == "understood"))
    @inject
    async def on_understood(
        callback: CallbackQuery,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
        manager_reader: FromDishka[ManagerRoleReader],
    ) -> None:
        """User acknowledged onboarding — load batch and show list."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        # Get manager list + find this trainee in one pass
        managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
        managers_sorted = sorted(managers, key=attrgetter("id"))
        manager_index = next(
            (i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id),
            None,
        )
        if manager_index is None:
            await callback.answer()
            return
        start_id = await batch_service.calc_start_position(
            manager_index=manager_index, manager_count=len(managers_sorted),
        )

        try:
            contacts = await batch_service.get_batch(last_contact_id=start_id)
        except BatchExhaustedError:
            msg_id = await session.get_msg_id(telegram_id)
            if msg_id is not None:
                await render_batch_list(
                    callback.bot, telegram_id, [], {}, msg_id, session,
                )
            await callback.answer()
            return

        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await session.save_batch(telegram_id, batch, last_contact_id)
        logger.info(
            "batch_loaded", telegram_id=telegram_id,
            batch_size=len(batch), last_contact_id=last_contact_id,
        )

        msg_id = await session.get_msg_id(telegram_id)
        if msg_id is not None:
            # Get states for all contacts (most will be empty ContactState)
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot, telegram_id, batch, states, msg_id, session,
            )
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "back"))
    @inject
    async def on_back(
        callback: CallbackQuery,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
    ) -> None:
        """Return to batch list from contact card."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        batch = await session.get_batch(telegram_id)
        msg_id = await session.get_msg_id(telegram_id)
        if batch is not None and msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot, telegram_id, batch, states, msg_id, session,
            )
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "new_batch"))
    @inject
    async def on_new_batch(
        callback: CallbackQuery,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        """Fetch next batch and render."""
        assert callback.bot is not None
        telegram_id = callback.from_user.id

        last_id = await session.get_last_contact_id(telegram_id)
        try:
            contacts = await batch_service.get_batch(last_contact_id=last_id)
        except BatchExhaustedError:
            await callback.answer(
                BatchListTemplates.batch_empty(), show_alert=True,
            )
            return

        batch = [c.id for c in contacts]
        last_contact_id = contacts[-1].id
        await session.save_batch(telegram_id, batch, last_contact_id)
        logger.info(
            "new_batch_loaded", telegram_id=telegram_id,
            batch_size=len(batch), last_contact_id=last_contact_id,
        )

        msg_id = await session.get_msg_id(telegram_id)
        if msg_id is not None:
            states = await call_state.get_batch_states(telegram_id, batch)
            await render_batch_list(
                callback.bot, telegram_id, batch, states, msg_id, session,
            )
        await callback.answer()

    return router
```

- [ ] **Step 4: Run tests, verify pass**

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py tests/features/trainee/test_batch_handlers.py
git commit -m "feat: add batch handlers — on_understood, on_back, on_new_batch (Phase 44)"
```

### Task 7: Create handlers/card.py

**Files:**
- Create: `call_bot/features/trainee/handlers/card.py`
- Test: `tests/features/trainee/test_card_handlers.py`

- [ ] **Step 1: Write tests for on_call_impl (reuse existing test logic)**

Keep existing `on_call_impl` function — it's already well-tested. Move it from `dialog/windows/contact_card_actions.py` to `handlers/card.py`.

- [ ] **Step 2: Write handlers/card.py**

```python
# call_bot/features/trainee/handlers/card.py
"""Card handlers — on_contact, on_call, on_retry."""

import time
from copy import replace

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.common.active_pollers import cancel_poller
from call_bot.errors import (
    CallError,
    ContactNotFoundError,
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_card
from call_bot.models.call_state import ContactState
from call_bot.models.card_data import CardData
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CallInitiator, CallPollerEnsurer, CardDataFetcher
from libs.common.notify_error import notify_error_topic
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


async def on_call_impl(
    *,
    sip_line: str | None,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiator: CallInitiator,
) -> CallError | None:
    """Initiate call via Unitalk API. Returns CallError on failure, None on success."""
    if sip_line is None:
        logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
        return CallError.SIP_NOT_FOUND
    try:
        await call_initiator.direct_call(
            sip=sip_line, number=phone, meta=f"{contact_id}:{telegram_id}",
        )
    except SipNotFoundError:
        logger.warning("call_error", contact_id=contact_id, reason="sip_not_found")
        return CallError.SIP_NOT_FOUND
    except SipNotReadyError:
        logger.warning("call_error", contact_id=contact_id, reason="sip_not_ready")
        return CallError.SIP_BUSY
    except WrongPhoneError:
        logger.warning("call_error", contact_id=contact_id, reason="wrong_phone")
        return CallError.WRONG_PHONE
    except UnitalkError as exc:
        logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
        return CallError.API_DOWN
    return None


def create_card_router() -> Router:
    """Create contact card handler router."""
    router = Router(name="trainee_card")

    @router.callback_query(TraineeAction.filter(F.action == "contact"))
    @inject
    async def on_contact(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Show contact card."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id

        try:
            data = await card_fetcher.get_card_data(telegram_id, callback_data.contact_id)
        except ContactNotFoundError:
            await callback.answer(ContactCardTemplates.contact_not_found(), show_alert=True)
            return

        await render_card(callback.bot, telegram_id, data, session)
        await callback.answer()

    @router.callback_query(TraineeAction.filter(F.action == "call"))
    @inject
    async def on_call(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        call_initiator: FromDishka[CallInitiator],
        call_state: FromDishka[RedisCallState],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
        poller_ensurer: FromDishka[CallPollerEnsurer],
        settings: FromDishka[Settings],
    ) -> None:
        """Initiate call for contact."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        # Get phone from CardData
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        phone = data.contact.phone

        error = await on_call_impl(
            sip_line=settings.call.sip_line,
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiator=call_initiator,
        )
        if error is not None:
            await call_state.set_error(telegram_id, contact_id, error)
            if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
                await notify_error_topic(
                    callback.bot,
                    settings.call.topic_group_id,
                    settings.call.error_topic_id,
                    f"Call error: {error.value}, contact_id={contact_id}",
                )
            # Re-render with known error state (no second fetch)
            error_state = ContactState(
                before_call_error=error,
                retry_count=data.call_state.retry_count,
            )
            await render_card(
                callback.bot, telegram_id,
                replace(data, call_state=error_state), session,
            )
            await callback.answer()
            return

        # Success — mark calling in Redis
        now = time.time()
        await call_state.set_calling(telegram_id, contact_id, phone, now)

        # Launch poller
        cancel_poller(contact_id)
        poller_ensurer.ensure_polling(
            contact_id=contact_id,
            phone=phone,
            telegram_id=telegram_id,
            call_initiated_at=now,
            lang=_lang_var.get(),
        )

        # Re-render with known calling state (no second fetch)
        calling_state = ContactState(
            started_at=now, phone=phone,
            retry_count=data.call_state.retry_count,
        )
        await render_card(
            callback.bot, telegram_id,
            replace(data, call_state=calling_state), session,
        )

        await callback.answer(ContactCardTemplates.call_initiated())
        logger.info("call_initiated", contact_id=contact_id, telegram_id=telegram_id)

    @router.callback_query(TraineeAction.filter(F.action == "retry"))
    @inject
    async def on_retry(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        call_initiator: FromDishka[CallInitiator],
        call_state: FromDishka[RedisCallState],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
        poller_ensurer: FromDishka[CallPollerEnsurer],
        settings: FromDishka[Settings],
    ) -> None:
        """Retry call — increment retry_count, clear state, call again."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        # Prepare retry in Redis (increments retry_count, clears result)
        await call_state.prepare_retry(telegram_id, contact_id)
        cancel_poller(contact_id)

        # Get phone
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        phone = data.contact.phone

        error = await on_call_impl(
            sip_line=settings.call.sip_line,
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiator=call_initiator,
        )
        if error is not None:
            await call_state.set_error(telegram_id, contact_id, error)
            if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
                await notify_error_topic(
                    callback.bot,
                    settings.call.topic_group_id,
                    settings.call.error_topic_id,
                    f"Retry error: {error.value}, contact_id={contact_id}",
                )
            # Re-render with known error state (no second fetch)
            error_state = ContactState(
                before_call_error=error,
                retry_count=data.call_state.retry_count,
            )
            await render_card(
                callback.bot, telegram_id,
                replace(data, call_state=error_state), session,
            )
            await callback.answer()
            return

        now = time.time()
        await call_state.set_calling(telegram_id, contact_id, phone, now)
        cancel_poller(contact_id)
        poller_ensurer.ensure_polling(
            contact_id=contact_id, phone=phone, telegram_id=telegram_id,
            call_initiated_at=now, lang=_lang_var.get(),
        )

        # Re-render with known calling state (no second fetch)
        calling_state = ContactState(
            started_at=now, phone=phone,
            retry_count=data.call_state.retry_count,
        )
        await render_card(
            callback.bot, telegram_id,
            replace(data, call_state=calling_state), session,
        )
        await callback.answer(ContactCardTemplates.call_initiated())
        logger.info("retry_call", contact_id=contact_id, telegram_id=telegram_id)

    # No on_cancel handler — poller auto-resolves all timeout scenarios:
    # - Webhook delivers result → render immediately
    # - Poller finds result via API → render
    # - 60s silence (call lost) → write FAIL + render
    # - Calling flag TTL (11 min) auto-expires as last resort

    return router
```

- [ ] **Step 3: Write tests for on_call_impl (migrate from existing)**

Migrate the existing `on_call_impl` tests from `tests/features/test_contact_card.py` into `tests/features/trainee/test_card_handlers.py`, updating imports.

- [ ] **Step 4: Run tests, verify pass**

Run: `pytest tests/features/trainee/test_card_handlers.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py tests/features/trainee/test_card_handlers.py
git commit -m "feat: add card handlers — on_contact, on_call, on_retry (Phase 44)"
```

### Task 8: Rewrite handlers/__init__.py and features/trainee/__init__.py

**Files:**
- Modify: `call_bot/features/trainee/handlers/__init__.py`
- Modify: `call_bot/features/trainee/__init__.py`

- [ ] **Step 1: Rewrite handlers/__init__.py**

```python
# call_bot/features/trainee/handlers/__init__.py
"""Trainee handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.trainee.handlers.batch import create_batch_router
from call_bot.features.trainee.handlers.card import create_card_router
from call_bot.features.trainee.handlers.start import create_start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers.

    Order matters: start_router first (catches /start),
    then batch (on_understood, on_back, on_new_batch),
    then card (on_contact, on_call, on_retry).
    """
    router.include_router(create_start_router())
    router.include_router(create_batch_router())
    router.include_router(create_card_router())
```

- [ ] **Step 2: Rewrite features/trainee/__init__.py**

Remove dialog, remove ContentFilterMiddleware on dialog sub-router. Keep ManagerAccessMiddleware. Add ContentFilterMiddleware on router.message to block non-command text.

```python
# call_bot/features/trainee/__init__.py
"""Trainee feature — private chat with access control and callback handlers."""

from aiogram import F, Router
from aiogram.enums import ChatType

from call_bot.features.trainee.handlers import register_all
from call_bot.features.trainee.templates import AccessTemplates
from libs.middleware import ContentFilterMiddleware
from libs.middleware.feature.manager_access import ManagerAccessMiddleware


def setup() -> Router:
    """Create router with access middleware and callback handlers.

    Root filter restricts router to private chats only.
    """
    router = Router(name="trainee")
    router.message.filter(F.chat.type == ChatType.PRIVATE)
    router.callback_query.filter(F.message.chat.type == ChatType.PRIVATE)

    # Access gate: blocks non-managers (message + callback_query)
    access_mw = ManagerAccessMiddleware(
        no_access_text=AccessTemplates.no_access,
        deactivated_text=AccessTemplates.deactivated,
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    # Content filter: blocks non-command messages (text, photos, etc.)
    router.message.outer_middleware(
        ContentFilterMiddleware(default_msg=AccessTemplates.text_only())
    )

    # Register all handlers
    register_all(router)

    return router
```

- [ ] **Step 3: Commit**

```bash
git add call_bot/features/trainee/__init__.py call_bot/features/trainee/handlers/__init__.py
git commit -m "refactor: wire trainee feature with callback handlers, remove dialog (Phase 44)"
```

---

## Chunk 4: Poller + Webhook + Cleanup

### Task 9: Rewrite call_poller.py — use RedisCallState + render_card

**Files:**
- Modify: `call_bot/services/call_poller.py`
- Modify: `call_bot/providers/call_poller.py`
- Modify: `call_bot/services/protocols.py`
- Test: `tests/services/test_call_poller.py` (rewrite)

- [ ] **Step 1: Update protocols.py — remove WebhookResultWriter/Consumer**

Remove `WebhookResultWriter`, `WebhookResultConsumer`, `CallResultPoller` (dead — never injected) from `call_bot/services/protocols.py`. Keep `CallHistoryReader`, `CallPollerEnsurer`, `CallInitiator`, `BatchFetcher`, `CsvImporter`, `PassportRecognizer`, and add `CardDataFetcher`.

- [ ] **Step 2: Rewrite call_poller.py**

Replace:
- `WebhookResultWriter` dep → `RedisCallState`
- `bg.update()` → `CardDataFetcher.get_card_data()` + `render_card()`
- `store.has_result()` → `call_state.has_result()`
- `store.store_result()` → `call_state.set_result()`
- Remove `Settings` dep (no `notify_error_topic` — that stays until Phase 46)

Wait — we still need `notify_error_topic` in Phase 44 (removed in Phase 46). So keep `bot` and `settings` deps for notify_error_topic.

```python
# call_bot/services/call_poller.py — new deps:
class CallPollerService:
    __slots__ = ("_bot", "_call_state", "_card_fetcher", "_history", "_session", "_settings")

    def __init__(
        self,
        history: CallHistoryReader,
        call_state: RedisCallState,
        card_fetcher: CardDataFetcher,
        session: RedisTraineeSession,
        settings: Settings,
        bot: Bot,
    ) -> None:
        ...

    _POLL_INTERVAL = 20        # seconds between checks
    _SILENCE_TIMEOUT = 60      # 3 empty polls → call lost
    # No general timeout — poller runs until result found or silence timeout.
    # Calling flag TTL (11 min) is the last-resort safety net.

    async def poll_until_result(self, *, phone, contact_id, telegram_id, call_initiated_at, lang):
        silence_since: float | None = None  # when empty responses started

        while True:
            await asyncio.sleep(self._POLL_INTERVAL)

            # Step 1: webhook already delivered?
            if await self._call_state.has_result(telegram_id, contact_id):
                await self._render_result(telegram_id, contact_id, lang)
                return

            # Step 2: poll Unitalk API
            entries = await self._history.get_call_history(...)
            matching = find_matching_entry(entries, contact_id, telegram_id)

            if matching is None:
                # Empty response — track silence
                if silence_since is None:
                    silence_since = time.monotonic()
                elif time.monotonic() - silence_since >= self._SILENCE_TIMEOUT:
                    # 60 sec silence → call lost
                    await self._call_state.set_result(telegram_id, contact_id, "FAIL", 0)
                    await self._render_result(telegram_id, contact_id, lang)
                    return
                continue

            # Entry found — reset silence counter
            silence_since = None

            # Not final yet (state=null or fullTime=0)?
            if matching.state is None or matching.seconds_full_time <= 0:
                continue

            # Final result!
            await self._call_state.set_result(
                telegram_id, contact_id, matching.state, matching.seconds_talk,
            )
            await self._render_result(telegram_id, contact_id, lang)
            return
```

- [ ] **Step 3: Update call_poller provider**

```python
# call_bot/providers/call_poller.py
class CallPollerProvider(Provider):
    @provide(scope=Scope.APP)
    def call_poller(
        self,
        history: CallHistoryReader,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        session: RedisTraineeSession,
        settings: Settings,
        bot: Bot,
    ) -> AnyOf[CallPollerService, CallPollerEnsurer]:
        return CallPollerService(
            history=history, call_state=call_state,
            reader=reader, session=session,
            settings=settings, bot=bot,
        )
```

Poller constructs `CardData` inline (no `CardDataFetcher` dependency — avoids APP/REQUEST scope mismatch):

```python
# In CallPollerService
async def _render_result(self, telegram_id: int, contact_id: int, lang: str) -> None:
    _lang_var.set(lang)
    contact = await self._reader.get_by_id(contact_id)
    state = await self._call_state.get_state(telegram_id, contact_id)
    msg_id = await self._session.get_msg_id(telegram_id)
    data = CardData(contact=contact, call_state=state, msg_id=msg_id)
    await render_card(self._bot, telegram_id, data, self._session)
```

`ContactByIdReader` at APP scope: add a second `@provide(scope=Scope.APP)` in `ContactProvider` for the reader protocol. `ContactRepository` is stateless (wraps APP-scope `AsyncClient`), safe to share.

Actually, the cleanest approach per the refactor doc: poller depends on `CardDataFetcher` protocol. We can provide `TraineeCardService` at APP scope for the poller case, since all its deps (RedisTraineeSession, RedisCallState, ContactRepository) can be APP scope.

But `ContactProvider` creates ContactRepository at REQUEST scope from APP-scope AsyncClient. We could add a second provider entry at APP scope for the reader protocol used by the poller.

This is getting complex. Let me use the simplest approach: **poller constructs CardData inline** without `CardDataFetcher`. This avoids the scope mismatch entirely.

```python
class CallPollerService:
    __slots__ = ("_bot", "_call_state", "_history", "_reader", "_session", "_settings")

    def __init__(
        self,
        history: CallHistoryReader,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        session: RedisTraineeSession,
        settings: Settings,
        bot: Bot,
    ) -> None: ...
```

And `CallPollerProvider`:
```python
@provide(scope=Scope.APP)
def call_poller(
    self,
    history: CallHistoryReader,
    call_state: RedisCallState,
    reader: ContactByIdReader,  # needs APP-scope ContactByIdReader
    session: RedisTraineeSession,
    settings: Settings,
    bot: Bot,
) -> AnyOf[CallPollerService, CallPollerEnsurer]: ...
```

For `ContactByIdReader` at APP scope, we add a second provide in `ContactProvider`:
```python
@provide(scope=Scope.APP)
def contact_reader_app(self, client: AsyncClient) -> ContactByIdReader:
    return ContactRepository(client)
```

Actually, that creates a conflict — two providers for the same type at different scopes. Dishka resolves by scope of the consumer.

Simpler: just change `ContactProvider` to have `ContactRepository` at APP scope. It doesn't have request-scoped state — it just wraps an APP-scope AsyncClient.

Let me check if this would break anything... `ContactRepository` is stateless (just holds AsyncClient ref), so APP scope is fine. The only concern is if multiple REQUEST-scope services share the same instance — that's OK since ContactRepository is thread-safe (just calls AsyncClient methods).

Decision: **Change ContactProvider to APP scope for the ContactByIdReader**. This aligns with the existing pattern (UnitalkService, WebhookResultStore are all APP scope wrapping APP-scope clients).

- [ ] **Step 4: Rewrite test_call_poller.py**

Update tests to reflect new deps (RedisCallState instead of WebhookResultWriter, render_card instead of bg.update).

- [ ] **Step 5: Run tests, verify pass**

Run: `pytest tests/services/test_call_poller.py -v`

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/call_poller.py call_bot/services/protocols.py call_bot/providers/call_poller.py tests/services/test_call_poller.py
git commit -m "refactor: rewrite call_poller to use RedisCallState + render_card (Phase 44)"
```

### Task 10: Update webhook to use RedisCallState

**Files:**
- Modify: `call_bot/webhook/unitalk.py`
- Modify: `call_bot/webhook/server.py`
- Modify: `main.py`

- [ ] **Step 1: Update webhook/unitalk.py**

Replace `result_store.store_result()` + `bg.update()` with `call_state.set_result()` + `render_card()`.
Webhook handler renders card **immediately** — this is the normal path (~95% of calls).

```python
# In handle_call_end:
# Step 6: Store result + render card immediately
call_state = request.app["call_state"]
await call_state.set_result(
    telegram_id=telegram_id,
    contact_id=contact_id,
    result=payload.call.state,
    seconds_talk=payload.call.seconds_talk,
)

# Step 7: Set language from Redis (stored by set_calling) + render
reader = request.app["reader"]
session = request.app["session"]
bot = request.app["bot"]
try:
    # Read lang from call state (stored when trainee clicked "Позвонить")
    raw_state = await call_state.get_state(telegram_id, contact_id)
    lang = raw_state.lang or "ru"  # lang field added to ContactState
    _lang_var.set(lang)

    contact = await reader.get_by_id(contact_id)
    msg_id = await session.get_msg_id(telegram_id)
    data = CardData(contact=contact, call_state=raw_state, msg_id=msg_id)
    await render_card(bot, telegram_id, data, session)
except Exception:
    logger.exception("webhook_render_failed", telegram_id=telegram_id)
    # Poller will pick up on next cycle as fallback
```

- [ ] **Step 2: Update webhook/server.py**

Replace `result_store`/`bg_factory` with `call_state`/`session`/`reader`:

```python
def create_webhook_app(
    *,
    webhook_secret: str,
    call_state: RedisCallState,
    session: RedisTraineeSession,
    reader: ContactByIdReader,
    bot: Bot,
    settings: Settings,
) -> web.Application:
    app = web.Application()
    app["webhook_secret"] = webhook_secret
    app["call_state"] = call_state
    app["session"] = session
    app["reader"] = reader
    app["bot"] = bot
    app["settings"] = settings
    create_unitalk_routes(app)
    app.router.add_get("/health", _health_handler)
    return app
```

- [ ] **Step 3: Update main.py**

Remove `set_bg_factory()`, remove `WebhookResultWriter` resolution, update `create_webhook_app()` call:

```python
# Remove:
from call_bot.common.bg import set_bg_factory
from call_bot.services.protocols import WebhookResultWriter

# In main():
# Remove: set_bg_factory(bg_factory)
# Remove: result_store = await container.get(WebhookResultWriter)

# Get deps for webhook handler
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.repositories.protocols import ContactByIdReader

call_state = await container.get(RedisCallState)
session = await container.get(RedisTraineeSession)
reader = await container.get(ContactByIdReader)

# No setup_dialogs() — no dialogs remain

# Update webhook creation:
webhook_app = create_webhook_app(
    webhook_secret=settings.call.unitalk_webhook_secret,
    call_state=call_state,
    session=session,
    reader=reader,
    bot=bot,
    settings=settings,
)
```

- [ ] **Step 4: Remove `setup_dialogs` from main.py if no dialogs remain**

Check: does the topic feature use aiogram-dialog? No — topic uses plain handlers + FSM. So `setup_dialogs()` can be removed from main.py entirely.

However, `setup_dialogs` also registers internal aiogram-dialog middleware on the Dispatcher. If we remove it, no dialog-related code runs. This is correct since we're removing all dialogs.

But we need `aiogram-dialog` to NOT be called at all. Remove the import and call:
```python
# Remove:
from aiogram_dialog import setup_dialogs
# Remove:
bg_factory = setup_dialogs(dp)
```

- [ ] **Step 5: Update webhook tests**

Update `tests/webhook/test_unitalk_handler.py` and `tests/webhook/test_server.py` to use `call_state` instead of `result_store` and `bg_factory`.

- [ ] **Step 6: Run tests, verify pass**

Run: `pytest tests/webhook/ -v`

- [ ] **Step 7: Commit**

```bash
git add call_bot/webhook/unitalk.py call_bot/webhook/server.py main.py tests/webhook/
git commit -m "refactor: webhook uses RedisCallState, remove bg.update + setup_dialogs (Phase 44)"
```

### Task 11: Add Redis cleanup on trainee deactivation

**Files:**
- Modify: `call_bot/features/topic/handlers/trainee_list.py`

- [ ] **Step 1: Add session.reset() + call_state.reset() to on_manager_deactivate**

In `on_manager_deactivate`, after `_clear_trainee_fsm()`, add:

```python
# Add to on_manager_deactivate handler:
session: FromDishka[RedisTraineeSession]  # add to handler signature
call_state_repo: FromDishka[RedisCallState]  # add to handler signature

# After _clear_trainee_fsm:
await session.reset(updated.telegram_id)
await call_state_repo.reset(updated.telegram_id)
```

- [ ] **Step 2: Commit**

```bash
git add call_bot/features/topic/handlers/trainee_list.py
git commit -m "feat: add Redis cleanup on trainee deactivation (Phase 44)"
```

### Task 12: Restore pollers on bot startup

**Files:**
- Modify: `call_bot/services/call_poller.py` — add `restore_active_pollers()` method
- Modify: `main.py` — register restore as startup hook

- [ ] **Step 1: Add restore_active_pollers to CallPollerService**

```python
# In CallPollerService:
async def restore_active_pollers(self) -> None:
    """Scan Redis for trainee:calling:* keys and relaunch pollers.

    Called at bot startup to recover pollers that died during restart.
    """
    cursor = b"0"
    while True:
        cursor, keys = await self._call_state._redis.scan(
            cursor, match="trainee:calling:*", count=100,
        )
        for key in keys:
            tid = int(key.decode().removeprefix("trainee:calling:"))
            # Find which contact has active call
            call_data = await self._call_state._redis.hgetall(f"trainee:call:{tid}")
            for cid_str, raw in call_data.items():
                data = json.loads(raw)
                if data.get("started_at") and not data.get("result"):
                    self.ensure_polling(
                        contact_id=int(cid_str),
                        phone=data["phone"],
                        telegram_id=tid,
                        call_initiated_at=data["started_at"],
                        lang="ru",  # default, will be overridden if needed
                    )
                    logger.info("poller_restored", telegram_id=tid, contact_id=cid_str)
        if cursor == b"0":
            break
```

- [ ] **Step 2: Register as startup hook in main.py**

```python
# In main.py, after dp setup:
async def _on_startup(bot: Bot, **_: object) -> None:
    await lifecycle.startup(bot, settings)
    # Restore pollers for calls that were in progress during restart
    poller_service = await container.get(CallPollerEnsurer)
    await poller_service.restore_active_pollers()
```

- [ ] **Step 3: Write test for restore**

- [ ] **Step 4: Commit**

```bash
git add call_bot/services/call_poller.py main.py tests/services/test_call_poller.py
git commit -m "feat: restore pollers on bot startup from Redis (Phase 44)"
```

### Task 13: Delete old files

**Files to delete:**
- `call_bot/features/trainee/dialog/` (entire directory)
- `call_bot/features/trainee/states.py`
- `call_bot/features/trainee/types.py`
- `call_bot/common/bg.py`
- `call_bot/services/webhook_result_store.py`
- `call_bot/providers/webhook.py`
- `tests/features/test_contact_card.py`
- `tests/features/test_batch_list.py`

- [ ] **Step 1: Delete files**

```bash
rm -rf call_bot/features/trainee/dialog/
rm call_bot/features/trainee/states.py
rm call_bot/features/trainee/types.py
rm call_bot/common/bg.py
rm call_bot/services/webhook_result_store.py
rm call_bot/providers/webhook.py
rm tests/features/test_contact_card.py
rm tests/features/test_batch_list.py
```

- [ ] **Step 2: Remove stale imports everywhere**

Search for imports of deleted modules and remove/update:
- `from call_bot.features.trainee.states import ManagerSG`
- `from call_bot.features.trainee.types import BatchEntry, ...`
- `from call_bot.common.bg import ...`
- `from call_bot.services.webhook_result_store import ...`
- `from call_bot.services.protocols import WebhookResultWriter, WebhookResultConsumer`
- `from call_bot.providers.webhook import WebhookProvider`

- [ ] **Step 3: Run full test suite**

Run: `pytest --tb=short -q`
Expected: All tests pass (existing tests updated, new tests pass)

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "chore: delete dialog/, states, types, bg.py, webhook_result_store (Phase 44)"
```

---

## Chunk 5: Rules Update + Final Verification

### Task 14: Update rules files

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/dependency-injection.md`

- [ ] **Step 1: Update project-structure.md**

Remove:
- `call_bot/features/trainee/dialog/` section
- `call_bot/features/trainee/states.py`
- `call_bot/features/trainee/types.py`
- `call_bot/common/bg.py`
- `call_bot/services/webhook_result_store.py`
- `call_bot/providers/webhook.py`

Add:
- `call_bot/features/trainee/callbacks.py` — `TraineeAction(CallbackData)`
- `call_bot/features/trainee/render.py` — render_card, render_batch_list, _edit_or_send
- `call_bot/features/trainee/handlers/card.py` — on_contact, on_call, on_retry
- `call_bot/features/trainee/handlers/batch.py` — on_understood, on_back, on_new_batch
- `call_bot/services/trainee_card_service.py` — TraineeCardService + CardData
- `call_bot/providers/trainee_card.py` — TraineeCardProvider

- [ ] **Step 2: Update handlers.md**

Remove dialog references for trainee feature:
- Remove references to aiogram-dialog Window/getter pattern for trainee
- Update to describe callback handler pattern
- Remove `ManagerSG`, `dialog_data`, `bg.update()` references
- Remove `BgManagerFactory` references
- Remove rules about `setup_dialogs()` returning `BgManagerFactory`

- [ ] **Step 3: Update dependency-injection.md**

Remove `WebhookProvider` from provider descriptions.
Update poller deps description.

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/
git commit -m "docs: update rules for Phase 44 — dialog removed, callbacks added"
```

### Task 15: Full cycle verification

- [ ] **Step 1: /lint** — `ruff check . && mypy --strict`
- [ ] **Step 2: /test** — run full test suite
- [ ] **Step 3: /test-quality** — hypothesis + mutation analysis
- [ ] **Step 4: /audit** — complexity, dead code, security, typing
- [ ] **Step 5: /commit** — final commit
- [ ] **Step 6: /progress** — update PROGRESS.md

---

## Key Design Decisions

1. **Poller constructs CardData inline** — avoids DI scope mismatch (APP-scope poller can't depend on REQUEST-scope CardDataFetcher). Poller takes `ContactByIdReader` + `RedisCallState` + `RedisTraineeSession` directly.

2. **Webhook renders card immediately** — webhook handler calls `call_state.set_result()` + `render_card()` directly. Trainee sees result within ~1 second. Poller is only a fallback for edge cases.

3. **Poller handles two edge cases only:**
   - **Webhook didn't arrive** — poller finds result via Unitalk `history/get` API, records + renders
   - **Call was lost** (Unitalk didn't start the call) — 3 empty API responses in a row (60s silence) → poller writes FAIL + renders
   - **General timeout** — 5 minutes total (anomaly protection for stuck API entries)

4. **No "Cancel waiting" button** — poller auto-resolves all scenarios: normal result, missing webhook, lost call, timeout. Trainee never needs to manually reset. Simplifies UI (no `on_cancel` handler, no `btn_reset_waiting` template).

5. **Poller restores on bot restart** — startup LifecycleHook scans `trainee:calling:*` Redis keys, reads call data from `trainee:call:{tid}`, relaunches pollers. If bot was down >11 min, calling flag TTL expired → `/start` auto-unblocks.

6. **Batch = `list[int]`** — stored in RedisTraineeSession. Call states stored separately in RedisCallState. Batch list rendering reads states from RedisCallState for each contact_id.

7. **Batch loading deferred to on_understood** — /start only resets and sends onboarding. This avoids loading contacts before user acknowledges instructions.

8. **ContentFilterMiddleware on router.message** — blocks all non-command messages in private chat. Without dialog sub-router, ContentFilter applies to the main router directly. Commands (/start) pass through because CommandStart filter runs before ContentFilterMiddleware.

9. **setup_dialogs() removed** — no dialogs remain in the project. aiogram-dialog stays as a dependency (will be removed in a future cleanup) but is not initialized.

10. **on_call_impl stays as pure function** — extracted from dialog actions, reused in card handler. Well-tested, no changes needed to the logic.

11. **ContactByIdReader at APP scope** — ContactRepository is stateless (just wraps AsyncClient), safe to share. Needed for APP-scope poller and webhook handler.

12. **Colored batch buttons via `InlineKeyboardButton.style`** — Telegram Bot API `style` parameter: `"primary"` (синий, не звонили), `"success"` (зелёный, дозвонилась), `"danger"` (красный, не дозвонилась). Emoji иконки (⬜✅🔄📵) убраны из текста кнопок — остаётся только номер (1-10). Цвет кнопки передаёт статус. Поле `style` не типизировано в aiogram — `# type: ignore[call-arg]`.

13. **Two timeout levels (no general timeout):**

| Timeout | Duration | Trigger | Meaning |
|---|---|---|---|
| Silence | 60 sec (3 empty polls) | API + Redis both empty 3x in a row | Call was lost by Unitalk |
| Calling flag TTL | 11 min | Redis key auto-expiry | Last resort: unblocks /start if poller + bot both died |

No general timeout — if Unitalk API returns entries (call in progress), poller waits indefinitely. Long calls (5+ min) are rare but valid. Calling flag TTL is the safety net for anomalous API bugs.

14. **Lang stored in Redis for webhook rendering** — `set_calling()` stores `lang` field alongside `phone`/`started_at`. Webhook handler reads it before `render_card()` and sets `_lang_var`. Poller receives `lang` at launch time. This ensures card renders in trainee's language regardless of whether webhook or poller delivers the result.

15. **Two messages on /start** — Message 1: instruction (permanent, never edited). Message 2: "Понятно" button → batch list → card → back to batch. `msg_id` in Redis = message 2 ID. Instruction stays visible above the interactive message at all times.
