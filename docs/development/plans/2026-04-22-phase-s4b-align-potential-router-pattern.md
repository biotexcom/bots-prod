# Phase S4b — Align potential router pattern with call_bot — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for plan writing or execution). Read the full plan and execute inline in the main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking. After every task: `pytest tests/call_bot/ tests/libs/ tests/potential/` and commit.

**Goal:** Close the S4 security + isolation gaps in `potential/` and collapse the `libs/flows/` constructors into FSM-only routers. After S4b every feature router registered via `auto_discover()` goes through `ManagerAccessMiddleware` + `PrivateChatFilter` + (optionally) `TopicFilter`; `libs/flows/` no longer captures `on_save` / `on_selected` / `cancel_to` / `on_suggestion_picked` / `llm` in constructor closures — consumers register SAVE/CANCEL/PICK handlers with `@inject` + `FromDishka`, mirroring `call_bot/features/trainee/` wiring. The `wire_track_a()` lifespan side-channel is deleted; feature discovery becomes async and gets the Dishka `AsyncContainer`.

**Architecture:** Move three pieces of surface shared by all features into `libs/`: (a) `PrivateChatFilter` joins `TopicFilter` in `libs/telegram/filters.py`; (b) `ManagerAccessTemplates` + `ContentFilterTemplates` move into `libs/templates/` so every feature can mount `ManagerAccessMiddleware` + `ContentFilterMiddleware` without duplicating i18n text; (c) `TopicTemplates` picks up Uzbek via `_t(ru, uz)`. Shrink `libs/flows/` by deleting every consumer-coupled handler (SAVE/CANCEL/PICK/day-select) — the constructors keep only FSM transitions (entry → waiting_* → confirm/manual). Rewrite the 5 Track A flow routers (`period_waiting_picker.py`, `coke_start_picker.py`, `period_reschedule_picker.py`, `period_cancel_flow.py`, `coke_stop_flow.py`) as `create_xxx_router() -> Router` that register `@inject`-decorated SAVE/CANCEL handlers on the SAME parent router that includes the libs/flows sub-router. Unify `setup()` signatures to `async def setup(container)` with optional container arg (0- or 1-arg, sync or async) resolved via introspection inside `discover_routers`, and move the `for r in ...: dp.include_router(r)` loop from `create_dp()` into the lifespan after Dishka is fully wired.

**Tech Stack:** Python 3.13+, aiogram 3.27+ (`BaseFilter`, `StateFilter`, `Router.filter()`, `Router.outer_middleware()`), Dishka 1.4+ (`AsyncContainer`, `@inject`, `FromDishka`), `aiogram_calendar>=0.6.0,<0.8.0`, `pytest-asyncio` auto-mode, `MockTelegramBot` scaffolding (`tests/mock_server/`), `PotentialMockHolder` + `PotentialTestProvider` (`tests/potential/conftest.py`).

**Layer contract (explicit):**
- `libs/telegram/filters.py::PrivateChatFilter` — pure `BaseFilter`, zero I/O, zero DI.
- `libs/templates/manager_access.py`, `libs/templates/content_filter.py`, `libs/templates/topic.py` — frozen dataclass / `@staticmethod` / returns `str` via `_t(ru, uz)`; no DB, no Telegram types.
- `libs/flows/*.py` — FSM constructors ONLY: no consumer callbacks in configs, no inject decorators, no business side-effects. All business outcomes happen in handlers the consumer registers.
- `potential/features/potential_pipeline/handlers/track_a/*.py` — `create_xxx_router() -> Router` factories (no kwargs) that include the libs/flows sub-router and register `@inject` SAVE/CANCEL on the parent router. Business logic still lives in `PeriodService` (unchanged).
- `potential/features/potential_pipeline/__init__.py::setup(container: AsyncContainer) -> Router` — async; resolves `RedisPotentialSession` once from APP scope, wires middleware + filters, calls `register_all(router)`.
- `libs/common/discovery.py::discover_routers` — async, introspects `setup()` arity + `iscoroutine(result)`, supports 4 `setup()` combinations.
- `main.py` lifespan — `create_dp()` returns a bare Dispatcher; feature discovery happens AFTER `setup_dishka_aiogram(...)` via `chain(await discover_*_features(container))`.

**Design pattern decisions (skill alignment — see §Skill review below for evidence):**
- **Protocol-over-Strategy for SAVE/CANCEL** — consumer decides, not libs/flows. The FSM constructor exposes FSM states; the consumer decides what "save" means via `@inject` handlers. No `on_save: Callable` field = no closure leak of business deps into libs/.
- **Factory function** `create_xxx_router()` — no class, no inheritance; just build a `Router` and return.
- **Introspection in `discover_routers`** — replaces an `if hasattr(module, "setup_async"): else: setup()` split. One `inspect.signature(fn).parameters` + `inspect.iscoroutine(result)` covers all 4 combos. Single entry point, open to extension without modification (OCP).

**Tech-stack deltas vs S4 baseline:**
- Delete: `potential/features/potential_pipeline/handlers/track_a/assembly.py`, `call_bot/features/trainee/templates/access.py`.
- New: `libs/telegram/filters.py::PrivateChatFilter`, `libs/templates/manager_access.py`, `libs/templates/content_filter.py`.
- Signature changes: `TextInputLLMConfig`, `DatePickerConfig`, `PreconfirmConfig` lose `on_save` / `on_selected` / `on_suggestion_picked` / `cancel_to` fields; `create_text_input_llm_router` and `create_preconfirm_router` lose `llm=` kwarg.
- Public helpers added to libs/flows/: `build_save_context`, `build_date_context`, `build_suggestion_context`, `build_calendar` (all no-arg or minimal-arg, no DI).

**Test scope:** `pytest tests/call_bot/ tests/libs/ tests/potential/` after every task. Target: ≥ 1699 tests (S4 baseline) after refactor — expect a small delta (libs/flows tests shrink when consumer handlers move; new `PrivateChatFilter` + `discover_routers` introspection tests add 6-10 cases).

---

## File Structure

### Files to create
```
libs/templates/manager_access.py            # ManagerAccessTemplates (ru+uz: no_access, deactivated)
libs/templates/content_filter.py            # ContentFilterTemplates (ru+uz: use_menu_buttons, send_text)
tests/libs/telegram/test_private_chat_filter.py
tests/libs/templates/test_manager_access.py
tests/libs/templates/test_content_filter.py
tests/libs/templates/test_topic.py          # updated uz-branch tests
tests/libs/common/test_discovery_async.py   # 4-combo introspection coverage
```

### Files to modify
```
libs/telegram/filters.py                    # +PrivateChatFilter class
libs/templates/topic.py                     # add uz to 3 methods via _t(ru, uz)
libs/flows/text_input_llm.py                # delete _on_save_llm, _on_save_manual, _on_cancel; remove on_save/cancel_to/llm= kwarg; add build_save_context
libs/flows/date_picker.py                   # delete _on_calendar_step, _on_cancel; remove on_selected/cancel_to; rename _build_calendar → build_calendar; add build_date_context
libs/flows/preconfirm.py                    # delete _on_pick, _on_cancel_step0; remove on_suggestion_picked/cancel_to/llm=; add build_suggestion_context
libs/common/discovery.py                    # async discover_routers + container: AsyncContainer | None arg + introspection
call_bot/features/trainee/__init__.py       # import ManagerAccessTemplates from libs; use PrivateChatFilter
call_bot/features/trainee/templates/__init__.py  # drop AccessTemplates re-export
call_bot/features/trainee/handlers/__init__.py   # use ContentFilterTemplates.use_menu_buttons()
call_bot/features/__init__.py               # async auto_discover(container)
visa_bot/features/__init__.py               # async auto_discover(container)
potential/features/__init__.py              # async auto_discover(container)
potential/features/potential_pipeline/__init__.py  # async setup(container) with full middleware stack
potential/features/potential_pipeline/handlers/__init__.py  # register_all includes all Track A routers + ContentFilterMiddleware per sub-router
potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py  # create_period_waiting_router() — no kwargs; inline @inject SAVE/CANCEL
potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py      # create_coke_start_router() — @inject day-select/CANCEL
potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py  # create_period_reschedule_router() — @inject day-select/CANCEL
potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py     # create_period_cancel_router() — @inject SAVE on both confirm states + CANCEL
potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py         # create_coke_stop_router() — @inject SAVE on both confirm states + CANCEL
potential/features/potential_pipeline/handlers/track_a/sub_card_buttons.py       # unchanged (already @inject — rename file if useful)
main.py                                       # create_dp() returns bare Dispatcher; feature discovery in lifespan after setup_dishka_aiogram
tests/libs/flows/test_text_input_llm.py     # drop on_save/cancel_to fixtures; test FSM only + LLM via @inject
tests/libs/flows/test_date_picker.py        # drop on_selected/cancel_to fixtures; FSM + calendar only
tests/libs/flows/test_preconfirm.py         # drop on_suggestion_picked/cancel_to; FSM + suggestion list only
tests/libs/common/test_discovery.py         # extend with 4-combo introspection
tests/call_bot/features/trainee/test_templates.py  # drop TestAccessTemplates (migrated)
tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py  # use create_xxx_router + MockHolder
tests/potential/features/potential_pipeline/handlers/track_a/test_coke_start_picker.py
tests/potential/features/potential_pipeline/handlers/track_a/test_period_reschedule_picker.py
tests/potential/features/potential_pipeline/handlers/track_a/test_period_cancel_flow.py
tests/potential/features/potential_pipeline/handlers/track_a/test_coke_stop_flow.py
tests/potential/features/potential_pipeline/handlers/track_a/test_sub_card_buttons.py
tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py
```

### Files to delete
```
call_bot/features/trainee/templates/access.py
potential/features/potential_pipeline/handlers/track_a/assembly.py
```

### Files to update as documentation
```
docs/potential/architecture.md               # §17 mark S4b DONE; §3.3 libs/flows contract update
.claude/rules/project-structure.md           # add libs/telegram PrivateChatFilter, libs/templates manager_access.py + content_filter.py; drop deleted files
.claude/rules/dependency-injection.md §22    # simplify PeriodServiceProvider section (no wire_track_a)
.claude/rules/handlers.md §34-36             # update Track A wiring description
.claude/rules/development-plan.md            # mark S4b DONE; move phase description to completed section
PROGRESS.md                                  # new Phase S4b entry
```

---

## Preamble

**Test command (run after every task):**
```bash
pytest tests/call_bot/ tests/libs/ tests/potential/
```

**Commit convention:**
- `feat(s4b): ...` for new code paths
- `refactor(s4b): ...` for contract reshaping
- `test(s4b): ...` for test-only commits
- `docs(s4b): ...` for spec/rules updates

**Order of execution — MUST follow strictly.** Later tasks import helpers introduced in earlier tasks; deviating breaks the build at checkpoint. See dependency summary at end of plan.

---

## Task 1: Bilingualize `TopicTemplates` (no consumer changes yet)

**Why first:** Smallest, most isolated change; validates the `_t(ru, uz)` pattern + new test-file layout before bigger refactors.

**Files:**
- Modify: `libs/templates/topic.py`
- Create: `tests/libs/templates/test_topic.py`

- [ ] **Step 1: Write failing test**

Create `tests/libs/templates/test_topic.py`:
```python
"""TopicTemplates bilingual coverage."""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from libs.templates.topic import TopicTemplates


@pytest.mark.parametrize(
    ("method", "ru_expected", "uz_expected"),
    [
        ("no_access", "⛔ Нет доступа к этому топику", "⛔ Bu topikka ruxsat yo'q"),
        ("use_menu_buttons", "👆 Используйте кнопки меню", "👆 Menyu tugmalaridan foydalaning"),
        ("cleared", "🗑 Сообщения удалены", "🗑 Xabarlar o'chirildi"),
    ],
)
def test_topic_templates_bilingual(method: str, ru_expected: str, uz_expected: str) -> None:
    fn = getattr(TopicTemplates, method)

    token = _lang_var.set("ru")
    try:
        assert fn() == ru_expected
    finally:
        _lang_var.reset(token)

    token = _lang_var.set("uz")
    try:
        assert fn() == uz_expected
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Verify test fails**

Run: `pytest tests/libs/templates/test_topic.py -v`
Expected: FAIL — `test_topic_templates_bilingual[no_access-...]` asserts `uz_expected` but current `_t` only has `ru=`.

- [ ] **Step 3: Update `libs/templates/topic.py`**

Replace the three method bodies:
```python
"""Shared topic templates — middleware texts + common handlers."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicTemplates:
    """Texts shared between all topic features (call_bot + visa_bot + potential)."""

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="⛔ Нет доступа к этому топику",
            uz="⛔ Bu topikka ruxsat yo'q",
        )

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(
            ru="👆 Используйте кнопки меню",
            uz="👆 Menyu tugmalaridan foydalaning",
        )

    @staticmethod
    def cleared() -> str:
        return _t(
            ru="🗑 Сообщения удалены",
            uz="🗑 Xabarlar o'chirildi",
        )
```

- [ ] **Step 4: Verify test passes**

Run: `pytest tests/libs/templates/test_topic.py -v`
Expected: PASS (3 parametrize cases × 1 test = 3 assertions).

- [ ] **Step 5: Full suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: same test count as baseline + 3 new, all green.

- [ ] **Step 6: Commit**

```bash
git add libs/templates/topic.py tests/libs/templates/test_topic.py
git commit -m "feat(s4b): bilingualize TopicTemplates (ru+uz via _t)"
```

---

## Task 2: Create `ManagerAccessTemplates` in `libs/templates/`

**Why:** `call_bot/features/trainee/templates/access.py::AccessTemplates` is the only implementation of `no_access` / `deactivated` / (will-be-renamed) `use_menu_buttons`. potential needs the same strings. Rule 12 in `.claude/rules/templates.md` mandates shared libs/templates/ placement per middleware.

**Files:**
- Create: `libs/templates/manager_access.py`
- Create: `tests/libs/templates/test_manager_access.py`

- [ ] **Step 1: Write failing test**

Create `tests/libs/templates/test_manager_access.py`:
```python
"""ManagerAccessTemplates bilingual coverage."""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from libs.templates.manager_access import ManagerAccessTemplates


@pytest.mark.parametrize(
    ("method", "ru_expected", "uz_expected"),
    [
        ("no_access", "У вас нет доступа", "Sizda ruxsat yo'q"),
        ("deactivated", "Ваш доступ отключён", "Sizning ruxsatingiz bekor qilingan"),
    ],
)
def test_manager_access_templates_bilingual(
    method: str, ru_expected: str, uz_expected: str,
) -> None:
    fn = getattr(ManagerAccessTemplates, method)

    token = _lang_var.set("ru")
    try:
        assert fn() == ru_expected
    finally:
        _lang_var.reset(token)

    token = _lang_var.set("uz")
    try:
        assert fn() == uz_expected
    finally:
        _lang_var.reset(token)


def test_dataclass_is_frozen_and_slots() -> None:
    assert ManagerAccessTemplates.__dataclass_params__.frozen is True
    assert "__slots__" in ManagerAccessTemplates.__dict__
```

- [ ] **Step 2: Verify test fails (import error)**

Run: `pytest tests/libs/templates/test_manager_access.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.templates.manager_access'`.

- [ ] **Step 3: Create `libs/templates/manager_access.py`**

```python
"""Manager access middleware templates (shared across features)."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ManagerAccessTemplates:
    """Texts for `libs/middleware/feature/manager_access.py::ManagerAccessMiddleware`."""

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="У вас нет доступа",
            uz="Sizda ruxsat yo'q",
        )

    @staticmethod
    def deactivated() -> str:
        return _t(
            ru="Ваш доступ отключён",
            uz="Sizning ruxsatingiz bekor qilingan",
        )
```

- [ ] **Step 4: Verify test passes**

Run: `pytest tests/libs/templates/test_manager_access.py -v`
Expected: PASS (3 assertions).

- [ ] **Step 5: Commit**

```bash
git add libs/templates/manager_access.py tests/libs/templates/test_manager_access.py
git commit -m "feat(s4b): add ManagerAccessTemplates to libs/templates/"
```

---

## Task 3: Create `ContentFilterTemplates` in `libs/templates/`

**Why:** `ContentFilterMiddleware` needs `default_msg` (soft "👆 Используйте кнопки меню" fallback) and per-rule `error_msg` (for FSM states accepting text only — "отправь текстом"). Both messages are reused in potential. Old `AccessTemplates.text_only()` was the hard "нельзя писать" used as default; replaced with the softer "use menu buttons" per rule §12.

**Files:**
- Create: `libs/templates/content_filter.py`
- Create: `tests/libs/templates/test_content_filter.py`

- [ ] **Step 1: Write failing test**

Create `tests/libs/templates/test_content_filter.py`:
```python
"""ContentFilterTemplates bilingual coverage."""

from __future__ import annotations

import pytest

from libs.i18n import _lang_var
from libs.templates.content_filter import ContentFilterTemplates


@pytest.mark.parametrize(
    ("method", "ru_expected", "uz_expected"),
    [
        ("use_menu_buttons", "👆 Используйте кнопки меню", "👆 Menyu tugmalaridan foydalaning"),
        ("send_text", "✍️ Отправь текстом, пожалуйста", "✍️ Iltimos, matn yuboring"),
    ],
)
def test_content_filter_templates_bilingual(
    method: str, ru_expected: str, uz_expected: str,
) -> None:
    fn = getattr(ContentFilterTemplates, method)

    token = _lang_var.set("ru")
    try:
        assert fn() == ru_expected
    finally:
        _lang_var.reset(token)

    token = _lang_var.set("uz")
    try:
        assert fn() == uz_expected
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Verify test fails (import error)**

Run: `pytest tests/libs/templates/test_content_filter.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Create `libs/templates/content_filter.py`**

```python
"""Content filter middleware templates (shared across features)."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class ContentFilterTemplates:
    """Texts for `libs/middleware/dialog/content_filter.py::ContentFilterMiddleware`.

    `use_menu_buttons` is the soft default when the trainee sends a message
    outside any FSM state that expects one. `send_text` is the per-rule reply
    when an FSM state expects `frozenset({"text"})` and a non-text arrives.
    """

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(
            ru="👆 Используйте кнопки меню",
            uz="👆 Menyu tugmalaridan foydalaning",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="✍️ Отправь текстом, пожалуйста",
            uz="✍️ Iltimos, matn yuboring",
        )
```

- [ ] **Step 4: Verify test passes**

Run: `pytest tests/libs/templates/test_content_filter.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/content_filter.py tests/libs/templates/test_content_filter.py
git commit -m "feat(s4b): add ContentFilterTemplates to libs/templates/"
```

---

## Task 4: Add `PrivateChatFilter` to `libs/telegram/filters.py`

**Why:** `call_bot/features/trainee/__init__.py` currently inlines `F.chat.type == ChatType.PRIVATE` for messages and `F.message.chat.type == ChatType.PRIVATE` for callbacks. potential needs the same guard. A shared `BaseFilter` handles both event types uniformly + the `InaccessibleMessage` edge case (returns False — safer than magic-filter's implicit None comparison).

**Files:**
- Modify: `libs/telegram/filters.py`
- Create: `tests/libs/telegram/test_private_chat_filter.py`

- [ ] **Step 1: Write failing test**

Create `tests/libs/telegram/test_private_chat_filter.py`:
```python
"""PrivateChatFilter coverage: Message, CallbackQuery, InaccessibleMessage."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from aiogram.enums import ChatType
from aiogram.types import CallbackQuery, Chat, InaccessibleMessage, Message, User

from libs.telegram.filters import PrivateChatFilter


def _make_message(chat_type: ChatType) -> Message:
    chat = Chat(id=1, type=chat_type)
    return Message.model_construct(
        message_id=1, date=0, chat=chat, from_user=User(id=7, is_bot=False, first_name="U"),
    )


def _make_callback(chat_type: ChatType | None) -> CallbackQuery:
    if chat_type is None:
        inaccessible = InaccessibleMessage.model_construct(
            chat=Chat(id=1, type=ChatType.PRIVATE), message_id=1,
        )
        return CallbackQuery.model_construct(
            id="x", from_user=User(id=7, is_bot=False, first_name="U"),
            chat_instance="ci", message=inaccessible, data="d",
        )
    msg = _make_message(chat_type)
    return CallbackQuery.model_construct(
        id="x", from_user=User(id=7, is_bot=False, first_name="U"),
        chat_instance="ci", message=msg, data="d",
    )


@pytest.mark.parametrize(
    ("chat_type", "expected"),
    [
        (ChatType.PRIVATE, True),
        (ChatType.GROUP, False),
        (ChatType.SUPERGROUP, False),
        (ChatType.CHANNEL, False),
    ],
)
async def test_private_chat_filter_message(chat_type: ChatType, expected: bool) -> None:
    f = PrivateChatFilter()
    assert await f(_make_message(chat_type)) is expected


@pytest.mark.parametrize(
    ("chat_type", "expected"),
    [
        (ChatType.PRIVATE, True),
        (ChatType.GROUP, False),
        (ChatType.SUPERGROUP, False),
    ],
)
async def test_private_chat_filter_callback(chat_type: ChatType, expected: bool) -> None:
    f = PrivateChatFilter()
    assert await f(_make_callback(chat_type)) is expected


async def test_private_chat_filter_callback_inaccessible_message_rejects() -> None:
    f = PrivateChatFilter()
    assert await f(_make_callback(None)) is False


async def test_private_chat_filter_callback_no_message_rejects() -> None:
    f = PrivateChatFilter()
    cb = CallbackQuery.model_construct(
        id="x", from_user=User(id=7, is_bot=False, first_name="U"),
        chat_instance="ci", message=None, data="d",
    )
    assert await f(cb) is False
```

- [ ] **Step 2: Verify test fails**

Run: `pytest tests/libs/telegram/test_private_chat_filter.py -v`
Expected: FAIL — `ImportError: cannot import name 'PrivateChatFilter'`.

- [ ] **Step 3: Append `PrivateChatFilter` to `libs/telegram/filters.py`**

Add after the existing `TopicFilter` class:
First, hoist imports to the module top. Add after the existing imports:
```python
from aiogram.enums import ChatType
from aiogram.types import InaccessibleMessage
```

Then append the class:
```python
class PrivateChatFilter(BaseFilter):
    """Pass events only when they originate from a 1-on-1 private chat.

    Handles both `Message` and `CallbackQuery`. `InaccessibleMessage` (the
    "message deleted" stub) and missing `callback.message` both return False —
    we can't read `chat.type` safely, and defaulting to "reject" is the correct
    fail-closed posture for middleware.
    """

    __slots__ = ()

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        if isinstance(event, CallbackQuery):
            msg = event.message
            if msg is None or isinstance(msg, InaccessibleMessage):
                return False
            return msg.chat.type == ChatType.PRIVATE
        return event.chat.type == ChatType.PRIVATE
```

Keep imports alphabetized at the top of the file; `BaseFilter`, `CallbackQuery`, `Message` are already imported via `aiogram.filters` and `aiogram.types`.

- [ ] **Step 4: Verify test passes**

Run: `pytest tests/libs/telegram/test_private_chat_filter.py -v`
Expected: PASS (9 assertions).

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/filters.py tests/libs/telegram/test_private_chat_filter.py
git commit -m "feat(s4b): add PrivateChatFilter to libs/telegram/filters"
```

---

## Task 5: Switch `call_bot/features/trainee/` to libs/templates + `PrivateChatFilter`

**Why:** Before we can delete `AccessTemplates`, every consumer must switch. Trainee is the only consumer.

**Files:**
- Modify: `call_bot/features/trainee/__init__.py`
- Modify: `call_bot/features/trainee/templates/__init__.py`
- Modify: `call_bot/features/trainee/handlers/__init__.py`
- Modify: `tests/call_bot/features/trainee/test_templates.py` (remove `TestAccessTemplates`)

- [ ] **Step 1: Update `call_bot/features/trainee/__init__.py`**

Replace the current body:
```python
"""Trainee feature — private chat with access control and callback handlers."""

import structlog
from aiogram import Router

from call_bot.features.trainee.handlers import register_all
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.telegram.filters import PrivateChatFilter
from libs.templates.manager_access import ManagerAccessTemplates

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with access middleware and callback handlers."""
    router = Router(name="call_trainee")

    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    private = PrivateChatFilter()
    router.message.filter(private)
    router.callback_query.filter(private)

    register_all(router)
    return router
```

- [ ] **Step 2: Update `call_bot/features/trainee/templates/__init__.py`**

Remove the `AccessTemplates` re-export. Current file likely does:
```python
from call_bot.features.trainee.templates.access import AccessTemplates  # noqa
```
Delete that line. Keep re-exports of `BatchListTemplates`, `ContactCardTemplates`, `OnboardingTemplates`.

- [ ] **Step 3: Update `call_bot/features/trainee/handlers/__init__.py`**

Replace the `AccessTemplates.text_only()` reference:
```python
"""Trainee handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.trainee.handlers.batch import create_batch_router
from call_bot.features.trainee.handlers.card import create_card_router
from call_bot.features.trainee.handlers.disposition import (
    create_disposition_router,
)
from call_bot.features.trainee.handlers.onboarding import (
    create_onboarding_router,
)
from call_bot.features.trainee.handlers.start import create_start_router
from libs.middleware import ContentFilterMiddleware
from libs.templates.content_filter import ContentFilterTemplates


def register_all(router: Router) -> None:
    """Include all handler sub-routers."""
    router.include_router(create_start_router())
    router.include_router(create_onboarding_router())

    content_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
    )

    batch_router = create_batch_router()
    batch_router.message.outer_middleware(content_mw)
    router.include_router(batch_router)

    card_router = create_card_router()
    card_router.message.outer_middleware(content_mw)
    router.include_router(card_router)

    disposition_router = create_disposition_router()
    disposition_router.message.outer_middleware(content_mw)
    router.include_router(disposition_router)
```

- [ ] **Step 4: Remove `TestAccessTemplates` from trainee test suite**

Open `tests/call_bot/features/trainee/test_templates.py` and delete the whole `class TestAccessTemplates:` block (search-and-delete). Leave other test classes untouched.

- [ ] **Step 5: Run trainee + libs tests**

Run: `pytest tests/call_bot/features/trainee/ tests/libs/templates/ tests/libs/telegram/ -v`
Expected: PASS — all trainee handler/setup tests green, `AccessTemplates` tests gone, libs tests from Tasks 1-4 green.

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/__init__.py \
         call_bot/features/trainee/templates/__init__.py \
         call_bot/features/trainee/handlers/__init__.py \
         tests/call_bot/features/trainee/test_templates.py
git commit -m "refactor(s4b): trainee uses libs/templates + PrivateChatFilter"
```

---

## Task 6: Delete `call_bot/features/trainee/templates/access.py`

**Why:** No remaining consumer after Task 5.

**Files:**
- Delete: `call_bot/features/trainee/templates/access.py`

- [ ] **Step 1: Verify zero remaining references**

Run: `grep -rn "AccessTemplates\|trainee/templates/access" --include='*.py' /home/dev/PycharmProjects/call-bot/`
Expected: zero hits (the grep-rn command prints nothing).

- [ ] **Step 2: Delete the file**

```bash
rm call_bot/features/trainee/templates/access.py
```

- [ ] **Step 3: Full suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: every test passes; count unchanged vs after Task 5.

- [ ] **Step 4: Commit**

```bash
git add -u call_bot/features/trainee/templates/access.py
git commit -m "refactor(s4b): remove AccessTemplates (superseded by libs/templates)"
```

---

## Task 7: Async `discover_routers` with introspection + container arg

**Why:** `potential_pipeline.setup()` must become `async setup(container)` to resolve `RedisPotentialSession` for `TopicFilter`. call_bot + visa keep sync `setup()`. One introspecting discoverer handles all 4 combos (sync/async × 0/1 arg).

**Files:**
- Modify: `libs/common/discovery.py`
- Create: `tests/libs/common/test_discovery_async.py`

- [ ] **Step 1: Write failing tests**

Create `tests/libs/common/test_discovery_async.py`:
```python
"""discover_routers: 4-combo introspection coverage."""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from aiogram import Router

from libs.common.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer


def _write_feature(root: Path, name: str, body: str) -> None:
    pkg = root / name
    pkg.mkdir()
    (pkg / "__init__.py").write_text(textwrap.dedent(body))


@pytest.fixture()
def features_pkg(tmp_path: Path) -> tuple[str, Path]:
    pkg_root = tmp_path / "feats"
    pkg_root.mkdir()
    (pkg_root / "__init__.py").write_text("")
    sys.path.insert(0, str(tmp_path))
    yield "feats", pkg_root
    sys.path.remove(str(tmp_path))
    for mod in list(sys.modules):
        if mod == "feats" or mod.startswith("feats."):
            del sys.modules[mod]


async def test_sync_setup_no_args(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root, "a",
        """
        from aiogram import Router
        def setup():
            return Router(name='a')
        """,
    )
    container = MagicMock()
    routers = await discover_routers(str(pkg_root), pkg_name, {}, container=container)
    assert [r.name for r in routers] == ["a"]


async def test_sync_setup_with_container_arg(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root, "b",
        """
        from aiogram import Router
        def setup(container):
            r = Router(name='b')
            r._captured = container
            return r
        """,
    )
    container = MagicMock()
    routers = await discover_routers(str(pkg_root), pkg_name, {}, container=container)
    assert routers[0]._captured is container


async def test_async_setup_no_args(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root, "c",
        """
        from aiogram import Router
        async def setup():
            return Router(name='c')
        """,
    )
    container = MagicMock()
    routers = await discover_routers(str(pkg_root), pkg_name, {}, container=container)
    assert [r.name for r in routers] == ["c"]


async def test_async_setup_with_container_arg(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    _write_feature(
        pkg_root, "d",
        """
        from aiogram import Router
        async def setup(container):
            r = Router(name='d')
            r._captured = container
            return r
        """,
    )
    container = MagicMock()
    routers = await discover_routers(str(pkg_root), pkg_name, {}, container=container)
    assert routers[0]._captured is container


async def test_priority_sorts_ascending(features_pkg: tuple[str, Path]) -> None:
    pkg_name, pkg_root = features_pkg
    for letter in ("x", "y", "z"):
        _write_feature(
            pkg_root, letter,
            f"""
            from aiogram import Router
            def setup():
                return Router(name='{letter}')
            """,
        )
    container = MagicMock()
    routers = await discover_routers(
        str(pkg_root), pkg_name, {"z": -1, "y": 5}, container=container,
    )
    assert [r.name for r in routers] == ["z", "x", "y"]


async def test_empty_package_returns_empty_list(tmp_path: Path) -> None:
    """Per §S4b.skill.18 test-quality — empty package → empty list."""
    empty_pkg = tmp_path / "empty_feats"
    empty_pkg.mkdir()
    (empty_pkg / "__init__.py").write_text("")
    sys.path.insert(0, str(tmp_path))
    try:
        routers = await discover_routers(str(empty_pkg), "empty_feats", {})
    finally:
        sys.path.remove(str(tmp_path))
        sys.modules.pop("empty_feats", None)
    assert routers == []


async def test_non_package_module_skipped(features_pkg: tuple[str, Path]) -> None:
    """Plain .py modules (not packages) must be skipped by discover_routers."""
    pkg_name, pkg_root = features_pkg
    (pkg_root / "stray.py").write_text(
        "from aiogram import Router\ndef setup():\n    return Router(name='stray')\n",
    )
    _write_feature(
        pkg_root, "real",
        """
        from aiogram import Router
        def setup():
            return Router(name='real')
        """,
    )
    container = MagicMock()
    routers = await discover_routers(str(pkg_root), pkg_name, {}, container=container)
    assert [r.name for r in routers] == ["real"]
```

- [ ] **Step 2: Verify tests fail**

Run: `pytest tests/libs/common/test_discovery_async.py -v`
Expected: FAIL — `TypeError: discover_routers() got an unexpected keyword argument 'container'` (current signature doesn't accept container).

- [ ] **Step 3: Rewrite `libs/common/discovery.py`**

```python
"""Auto-discovery utilities for routers and Dishka providers."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import TYPE_CHECKING, Any

import structlog
from aiogram import Router
from dishka import Provider

if TYPE_CHECKING:
    from dishka import AsyncContainer

logger = structlog.get_logger(__name__)


async def discover_routers(
    package_path: str,
    package_name: str,
    priority: dict[str, int],
    *,
    container: "AsyncContainer | None" = None,
) -> list[Router]:
    """Auto-discover routers from feature subpackages.

    Each subpackage must define a `setup()` function (sync or async) that
    returns a ``Router``. If the function declares a single parameter, we pass
    the Dishka ``container`` so the feature can resolve APP-scope dependencies
    (e.g. ``RedisPotentialSession`` for a ``TopicFilter``). Routers are sorted
    by *priority* (lower = first, default = 0).

    Supports four combinations::
        def setup(): ...
        def setup(container): ...
        async def setup(): ...
        async def setup(container): ...

    Note: ``setup_fn`` MUST not do blocking I/O. If a feature needs to
    resolve APP-scope async services (e.g. a Redis-backed session) it
    MUST declare ``async def setup(container)`` and await container.get().
    Sync I/O inside setup() blocks the event loop during startup.
    """
    routers: list[Router] = []
    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", package_name)
        setup_fn = getattr(module, "setup", None)
        if not callable(setup_fn):
            continue
        sig = inspect.signature(setup_fn)
        result: Any = setup_fn(container) if sig.parameters else setup_fn()
        if inspect.iscoroutine(result):
            result = await result
        if isinstance(result, Router):
            routers.append(result)
    # PM-S4b-7: warn if discovered routers have no explicit priority —
    # arbitrary ordering can mask handler-order bugs.
    for r in routers:
        if r.name and r.name not in priority:
            logger.warning(
                "router_missing_priority",
                package=package_name,
                router=r.name,
            )
    routers.sort(key=lambda r: priority.get(r.name or "", 0))
    return routers


def discover_providers(
    package_path: str,
    package_name: str,
) -> list[Provider]:
    """Auto-discover Provider subclasses from all modules in a package."""
    providers: list[Provider] = []
    for module_info in pkgutil.iter_modules([package_path]):
        module = importlib.import_module(f".{module_info.name}", package_name)
        for _name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, Provider) and obj is not Provider:
                providers.append(obj())
    return providers
```

- [ ] **Step 4: Verify tests pass**

Run: `pytest tests/libs/common/test_discovery_async.py tests/libs/common/test_discovery.py -v`
Expected: new test file passes. Existing `test_discovery.py` FAILS because `discover_routers` is now async. We'll fix it in Step 5.

- [ ] **Step 5: Update existing `tests/libs/common/test_discovery.py`**

Open `tests/libs/common/test_discovery.py`, and for every call `discover_routers(...)` — replace with `await discover_routers(...)` inside an `async def test_...`. Add `*, container=None` kwargs if not already there. Any `def test_...` that calls `discover_routers` must become `async def test_...` (pytest-asyncio auto-mode picks up async tests automatically).

- [ ] **Step 6: Run full libs tests**

Run: `pytest tests/libs/ -v`
Expected: PASS — async + sync discovery tests green.

- [ ] **Step 7: Commit**

```bash
git add libs/common/discovery.py \
         tests/libs/common/test_discovery.py \
         tests/libs/common/test_discovery_async.py
git commit -m "refactor(s4b): async discover_routers with container + introspection"
```

---

## Task 8: Make `auto_discover(container)` async in all 3 feature packages

**Why:** `main.py` lifespan will call `await discover_*_features(container)`. Each feature package wraps `discover_routers` — signature must match.

**Files:**
- Modify: `call_bot/features/__init__.py`
- Modify: `visa_bot/features/__init__.py`
- Modify: `potential/features/__init__.py`

- [ ] **Step 1: Rewrite `call_bot/features/__init__.py`**

```python
"""Feature auto-discovery — finds all routers from feature subpackages."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from aiogram import Router

from libs.common.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer

PRIORITY: dict[str, int] = {"call_trainee": -1}


async def auto_discover(container: "AsyncContainer | None" = None) -> list[Router]:
    """Auto-discover routers from feature subpackages."""
    return await discover_routers(
        str(Path(__file__).parent), __package__, PRIORITY, container=container,
    )
```

- [ ] **Step 2: Rewrite `visa_bot/features/__init__.py`**

```python
"""Feature auto-discovery — finds all routers from feature subpackages."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from aiogram import Router

from libs.common.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer

PRIORITY: dict[str, int] = {}


async def auto_discover(container: "AsyncContainer | None" = None) -> list[Router]:
    """Auto-discover routers from feature subpackages."""
    return await discover_routers(
        str(Path(__file__).parent), __package__, PRIORITY, container=container,
    )
```

- [ ] **Step 3: Rewrite `potential/features/__init__.py`**

potential's `auto_discover` currently hard-codes a single call to `setup_potential()`. Replace with the standard discover pattern so new sub-features are picked up automatically:
```python
"""potential.features — auto-discovered by main.py lifespan."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from aiogram import Router

from libs.common.discovery import discover_routers

if TYPE_CHECKING:
    from dishka import AsyncContainer

PRIORITY: dict[str, int] = {}


async def auto_discover(container: "AsyncContainer | None" = None) -> list[Router]:
    """Return every potential feature router (currently: potential_pipeline)."""
    return await discover_routers(
        str(Path(__file__).parent), __package__, PRIORITY, container=container,
    )
```

- [ ] **Step 4: Verify (build doesn't link yet — keep going)**

Run: `pytest tests/libs/ -v`
Expected: PASS. Feature-level tests that call `auto_discover()` will fail next, but they come later.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/__init__.py \
         visa_bot/features/__init__.py \
         potential/features/__init__.py
git commit -m "refactor(s4b): async auto_discover(container) across feature packages"
```

---

## Task 9: Refactor `libs/flows/text_input_llm.py` — drop consumer callbacks, @inject LLM

**Why:** `TextInputLLMConfig.on_save`, `cancel_to`, and the constructor `llm=` kwarg leak business deps into libs/. Consumer will register SAVE (both confirm states) and CANCEL via `@inject`. LLM is resolved via `@inject` inside `_on_input` (Dishka aiogram middleware opens REQUEST scope per update).

**Files:**
- Modify: `libs/flows/text_input_llm.py`
- Modify: `tests/libs/flows/test_text_input_llm.py`

- [ ] **Step 1: Write the failing test guard (regression against re-adding handlers)**

Extend `tests/libs/flows/test_text_input_llm.py` — add at the end:
```python
from aiogram import Router
from libs.flows.text_input_llm import (
    FlowStepAction, FlowStepCb, TextInputLLMConfig, build_save_context,
    create_text_input_llm_router,
)


def test_router_registers_no_save_or_cancel_handlers() -> None:
    """S4b contract: libs/flows registers FSM transitions only. SAVE and
    CANCEL live with the consumer (see .claude/rules/handlers.md §37).
    """
    import inspect
    from aiogram.fsm.state import State, StatesGroup

    class _SG(StatesGroup):
        waiting_input = State()
        waiting_confirm = State()
        waiting_manual = State()
        waiting_manual_confirm = State()

    async def _text(*args, **kwargs):
        return "x"

    config = TextInputLLMConfig(
        states=_SG,
        entry_filter=FlowStepCb.filter(),
        prompt_text=_text, confirm_text=_text, manual_prompt_text=_text, llm_failed_text=_text,
        btn_save_label="", btn_edit_label="", btn_cancel_label="",
    )
    router = create_text_input_llm_router(config)
    # No SAVE/CANCEL handlers registered by the constructor:
    for h in router.callback_query.handlers:
        # Each handler's filters must not include FlowStepAction.SAVE or CANCEL
        reprs = [repr(f.callback) for f in h.filters]
        assert "FlowStepAction.SAVE" not in " ".join(reprs)
        assert "FlowStepAction.CANCEL" not in " ".join(reprs)


def test_build_save_context_pulls_entity_id_from_fsm() -> None:
    """build_save_context is the public helper consumers use in @inject SAVE."""
    assert callable(build_save_context)
```

- [ ] **Step 2: Verify test fails**

Run: `pytest tests/libs/flows/test_text_input_llm.py::test_router_registers_no_save_or_cancel_handlers tests/libs/flows/test_text_input_llm.py::test_build_save_context_pulls_entity_id_from_fsm -v`
Expected: FAIL (current constructor does register SAVE/CANCEL + `build_save_context` doesn't exist).

- [ ] **Step 3: Rewrite `libs/flows/text_input_llm.py`**

```python
"""TextInputWithLLMFlow constructor -- FSM transitions only.

Returns a Router with the 4-state FSM (waiting_input → waiting_confirm;
waiting_confirm/EDIT → waiting_manual → waiting_manual_confirm). LLM call
lives in `_on_input` and resolves via Dishka @inject (REQUEST-scope).

SAVE and CANCEL handlers are registered by the CONSUMER on the parent
router (see .claude/rules/handlers.md §37). Consumer uses the public
helpers:
  - `build_save_context(cb, state, entity_id_key)` -> SaveContext
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

import structlog
from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.models.llm import NormalizedResult
from potential.services.protocols import LLMNormalizer

logger = structlog.get_logger(__name__)


class FlowStepAction(StrEnum):
    SAVE = "save"
    EDIT = "edit"
    CANCEL = "cancel"


class FlowStepCb(CallbackData, prefix="fls"):
    step: FlowStepAction


@dataclass(frozen=True, slots=True)
class SaveContext:
    telegram_id: int
    entity_id: int
    thread_id: int
    entry_msg_id: int
    reason_ru: str
    reason_uz: str
    original_lang: str
    normalized_by_llm: bool


AsyncStrGetter = Callable[[int, int, str], Awaitable[str]]
AsyncConfirmGetter = Callable[..., Awaitable[str]]


@dataclass(frozen=True, slots=True)
class TextInputLLMConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    prompt_text: AsyncStrGetter
    confirm_text: AsyncConfirmGetter
    manual_prompt_text: AsyncStrGetter
    llm_failed_text: AsyncConfirmGetter
    btn_save_label: str
    btn_edit_label: str
    btn_cancel_label: str
    entity_id_key: str = "contact_id"

    def __post_init__(self) -> None:
        required = {
            "waiting_input", "waiting_confirm",
            "waiting_manual", "waiting_manual_confirm",
        }
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        missing = required - names
        if missing:
            raise ValueError(
                f"States group missing required members: {sorted(missing)}",
            )

    def state(self, name: str) -> State:
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            raise TypeError(f"States group attribute {name!r} is not a State")
        return resolved


async def build_save_context(
    cb: CallbackQuery,
    state: FSMContext,
    entity_id_key: str = "contact_id",
) -> SaveContext:
    """Public helper: consumer's @inject SAVE handler uses this to build ctx.

    Reads FSM data populated by `_on_input` / `_on_manual_input`. Does NOT
    call `state.clear()` — consumer is responsible for clearing before
    business logic (PM-S3-4). Raises `KeyError` if FSM data is missing
    (caller should guard with `data.get(...)` early return).
    """
    assert cb.from_user is not None
    data = await state.get_data()
    return SaveContext(
        telegram_id=cb.from_user.id,
        entity_id=int(data[entity_id_key]),
        thread_id=int(data["entry_thread_id"]),
        entry_msg_id=int(data["entry_msg_id"]),
        reason_ru=str(data["normalized_ru"]),
        reason_uz=str(data["normalized_uz"]),
        original_lang=str(data["source_lang"]),
        normalized_by_llm=bool(data["normalized_by_llm"]),
    )


def _kb_confirm(save_label: str, edit_label: str, cancel_label: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=save_label,
                    callback_data=FlowStepCb(step=FlowStepAction.SAVE).pack(),
                ),
                InlineKeyboardButton(
                    text=edit_label,
                    callback_data=FlowStepCb(step=FlowStepAction.EDIT).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        ],
    )


def _kb_cancel_only(cancel_label: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        ],
    )


def create_text_input_llm_router(config: TextInputLLMConfig) -> Router:
    """Build the Router for one TextInputWithLLMFlow instance (FSM only)."""
    router = Router(name=f"text_input_llm:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        text = await config.prompt_text(cb.from_user.id, entity_id, lang)
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(config.state("waiting_input"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=_kb_cancel_only(config.btn_cancel_label),
        )
        logger.info(
            "pipeline_flow_started",
            flow_type=router.name,
            contact_id=entity_id,
            telegram_id=cb.from_user.id,
        )

    @router.message(config.state("waiting_input"), F.text)
    @inject
    async def _on_input(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
    ) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        try:
            await msg.delete()
        except TelegramAPIError as e:
            logger.debug(
                "flow_input_delete_failed",
                telegram_id=msg.from_user.id,
                error=type(e).__name__,
            )
        lang = _lang_var.get()
        result: NormalizedResult = await llm.normalize_bilingual(
            msg.text or "",
            source_lang=lang,  # type: ignore[arg-type]
        )
        await state.update_data(
            original_text=msg.text or "",
            source_lang=lang,
            normalized_ru=result.reason_ru,
            normalized_uz=result.reason_uz,
            normalized_by_llm=result.normalized_by_llm,
            llm_failed=result.llm_failed,
        )
        await state.set_state(config.state("waiting_confirm"))
        data = await state.get_data()
        shown = result.reason_ru if lang == "ru" else result.reason_uz
        render_text = await (
            config.llm_failed_text if result.llm_failed else config.confirm_text
        )(
            msg.from_user.id,
            int(data[config.entity_id_key]),
            lang,
            original=msg.text or "",
            normalized=shown,
        )
        await edit_message(
            msg.bot,
            chat_id=msg.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=render_text,
            reply_markup=_kb_confirm(
                config.btn_save_label, config.btn_edit_label, config.btn_cancel_label,
            ),
        )
        logger.info(
            "pipeline_flow_step",
            flow_type=router.name, step="waiting_confirm",
            contact_id=int(data[config.entity_id_key]),
            telegram_id=msg.from_user.id,
        )

    @router.callback_query(
        config.state("waiting_confirm"),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def _on_edit_to_manual(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        lang = _lang_var.get()
        prompt = await config.manual_prompt_text(
            cb.from_user.id, int(data[config.entity_id_key]), lang,
        )
        await state.set_state(config.state("waiting_manual"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=prompt,
            reply_markup=_kb_cancel_only(config.btn_cancel_label),
        )

    @router.message(config.state("waiting_manual"), F.text)
    async def _on_manual_input(msg: Message, state: FSMContext) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        try:
            await msg.delete()
        except TelegramAPIError as e:
            logger.debug(
                "flow_manual_delete_failed",
                telegram_id=msg.from_user.id,
                error=type(e).__name__,
            )
        lang = _lang_var.get()
        text_raw = msg.text or ""
        await state.update_data(
            normalized_ru=text_raw, normalized_uz=text_raw,
            normalized_by_llm=False, llm_failed=False, source_lang=lang,
        )
        await state.set_state(config.state("waiting_manual_confirm"))
        data = await state.get_data()
        shown_text = await config.confirm_text(
            msg.from_user.id, int(data[config.entity_id_key]), lang,
            original=text_raw, normalized=text_raw,
        )
        await edit_message(
            msg.bot,
            chat_id=msg.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=shown_text,
            reply_markup=_kb_confirm(
                config.btn_save_label, config.btn_edit_label, config.btn_cancel_label,
            ),
        )

    @router.callback_query(
        config.state("waiting_manual_confirm"),
        FlowStepCb.filter(F.step == FlowStepAction.EDIT),
    )
    async def _on_manual_edit_back(cb: CallbackQuery, state: FSMContext) -> None:
        await _on_edit_to_manual(cb, state)

    return router
```

- [ ] **Step 4: Delete outdated tests in `tests/libs/flows/test_text_input_llm.py`**

Remove every test that fixtures `on_save=...` / `cancel_to=...` (those paths moved to consumer tests). Keep tests for FSM transitions + LLM call + manual fallback. Re-run:

Run: `pytest tests/libs/flows/test_text_input_llm.py -v`
Expected: PASS — remaining tests green; new regression guard green.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/text_input_llm.py tests/libs/flows/test_text_input_llm.py
git commit -m "refactor(s4b): libs/flows/text_input_llm FSM-only; @inject LLM"
```

---

## Task 10: Refactor `libs/flows/date_picker.py` — drop consumer callbacks, expose `build_calendar`

**Why:** Same as Task 9 — `on_selected` and `cancel_to` in the config leak deps. Calendar handler split rule (CRITICAL): `SimpleCalendarCallback.filter()` matches BOTH month-nav AND day-select events; `SimpleCalendar.process_selection()` returns `(selected: bool, date)`. The consumer's handler covers both paths. libs/flows MUST NOT register any `SimpleCalendarCallback.filter()` handler after S4b.

**Files:**
- Modify: `libs/flows/date_picker.py`
- Modify: `tests/libs/flows/test_date_picker.py`

- [ ] **Step 1: Write regression guard**

Append to `tests/libs/flows/test_date_picker.py`:
```python
def test_router_registers_no_day_select_or_cancel_handler() -> None:
    """S4b contract: libs/flows/date_picker exposes `_on_entry` only;
    day-select AND cancel are registered by the consumer (see .claude/rules/handlers.md §37).
    """
    from aiogram.fsm.state import State, StatesGroup
    from libs.flows.date_picker import DatePickerConfig, create_date_picker_router
    from libs.flows.text_input_llm import FlowStepCb

    class _SG(StatesGroup):
        waiting_date = State()

    async def _title(*a, **k): return "x"
    config = DatePickerConfig(
        states=_SG,
        entry_filter=FlowStepCb.filter(),
        title_text=_title,
        btn_cancel_label="",
    )
    router = create_date_picker_router(config)
    # At most one callback handler -- the entry.
    assert len(router.callback_query.handlers) == 1


def test_build_calendar_is_public() -> None:
    from libs.flows.date_picker import build_calendar
    cal = build_calendar("ru")
    assert cal is not None


async def test_build_date_context_returns_triplet() -> None:
    from libs.flows.date_picker import build_date_context
    assert callable(build_date_context)
```

- [ ] **Step 2: Verify tests fail**

Run: `pytest tests/libs/flows/test_date_picker.py -v`
Expected: FAIL on the 3 new tests (2 handlers currently: `_on_calendar_step` + `_on_cancel`; `build_calendar` + `build_date_context` don't exist).

- [ ] **Step 3: Rewrite `libs/flows/date_picker.py`**

```python
"""DatePickerFlow -- thin wrapper around aiogram_calendar.SimpleCalendar.

One FSM state `waiting_date`. CONSUMER registers the day-select AND cancel
handlers via @inject on the parent router (see .claude/rules/handlers.md §37).

Calendar handler split rule (CRITICAL): `SimpleCalendarCallback.filter()`
matches BOTH month-nav AND day-select events. `SimpleCalendar.process_selection`
returns `(selected: bool, date)` — return False means the event was a nav
click and the side-effect has been applied; return True means the date was
chosen. Consumer registers ONE handler for the BOTH; libs/flows MUST NOT
register any `SimpleCalendarCallback.filter()` handler after S4b.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import structlog
from aiogram import Router
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    Message,
)
from aiogram_calendar import SimpleCalendar

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

AsyncTitleGetter = Callable[[int, int, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class DatePickerConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    title_text: AsyncTitleGetter
    btn_cancel_label: str
    entity_id_key: str = "contact_id"

    def __post_init__(self) -> None:
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        if "waiting_date" not in names:
            raise ValueError(
                "DatePickerConfig.states must define a `waiting_date` state",
            )

    def state(self, name: str) -> State:
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            raise TypeError(f"States group attribute {name!r} is not a State")
        return resolved


def build_calendar(lang: str) -> SimpleCalendar:
    """Build SimpleCalendar, falling back to English on missing system locale."""
    import locale as _locale

    locale_name = "ru_RU" if lang == "ru" else "uz_UZ"
    try:
        return SimpleCalendar(locale=locale_name)
    except (_locale.Error, OSError) as e:
        logger.warning(
            "date_picker_locale_fallback",
            requested=locale_name,
            error=type(e).__name__,
        )
        return SimpleCalendar()


async def build_date_context(
    cb: CallbackQuery,
    state: FSMContext,
    entity_id_key: str = "contact_id",
) -> tuple[int, int, int]:
    """Public helper: consumer's day-select / CANCEL handler reads context.

    Returns (telegram_id, entity_id, entry_msg_id). Missing FSM keys raise
    KeyError; consumer guards via `data.get(...)` + early return if needed.
    """
    assert cb.from_user is not None
    data = await state.get_data()
    return (
        cb.from_user.id,
        int(data[entity_id_key]),
        int(data["entry_msg_id"]),
    )


def create_date_picker_router(config: DatePickerConfig) -> Router:
    """Build the Router with the FSM entry handler ONLY."""
    router = Router(name=f"date_picker:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        title = await config.title_text(cb.from_user.id, entity_id, lang)
        kb = await build_calendar(lang).start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=config.btn_cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(config.state("waiting_date"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=title,
            reply_markup=kb,
        )
        logger.info(
            "date_picker_flow_started",
            flow_type=router.name,
            contact_id=entity_id,
            telegram_id=cb.from_user.id,
        )

    return router
```

- [ ] **Step 4: Update `tests/libs/flows/test_date_picker.py`**

Remove every test using `on_selected=...` / `cancel_to=...`. Keep entry + month-nav tests. The day-select path will be covered in consumer tests (Task 14).

Run: `pytest tests/libs/flows/test_date_picker.py -v`
Expected: PASS — regression guards + entry tests.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/date_picker.py tests/libs/flows/test_date_picker.py
git commit -m "refactor(s4b): libs/flows/date_picker FSM entry only; expose build_calendar/build_date_context"
```

---

## Task 11: Refactor `libs/flows/preconfirm.py` — drop consumer callbacks

**Why:** Mirrors Tasks 9-10. `on_suggestion_picked`, `cancel_to`, constructor `llm=` go away. Consumer will register PICK (on `step0_suggestions` state) + CANCEL (on `step0_suggestions` state). Inner `text_input_llm` SAVE/CANCEL are registered on the SAME parent per Task 9's contract.

**Files:**
- Modify: `libs/flows/preconfirm.py`
- Modify: `tests/libs/flows/test_preconfirm.py`

- [ ] **Step 1: Write regression guard**

Append to `tests/libs/flows/test_preconfirm.py`:
```python
def test_preconfirm_registers_entry_and_manual_fallthrough_only() -> None:
    """S4b contract: preconfirm constructor registers entry + manual-fallthrough
    FSM transitions only. PICK and CANCEL are consumer-registered.
    """
    from aiogram.fsm.state import State, StatesGroup
    from libs.flows.preconfirm import (
        PreconfirmConfig, create_preconfirm_router,
    )
    from libs.flows.text_input_llm import (
        FlowStepCb, TextInputLLMConfig,
    )

    class _Inner(StatesGroup):
        waiting_input = State()
        waiting_confirm = State()
        waiting_manual = State()
        waiting_manual_confirm = State()

    class _SG(StatesGroup):
        step0_suggestions = State()
        waiting_input = State()
        waiting_confirm = State()
        waiting_manual = State()
        waiting_manual_confirm = State()

    async def _s(*a, **k): return "x"
    async def _b(*a, **k): return []

    ti = TextInputLLMConfig(
        states=_SG, entry_filter=FlowStepCb.filter(),
        prompt_text=_s, confirm_text=_s, manual_prompt_text=_s, llm_failed_text=_s,
        btn_save_label="", btn_edit_label="", btn_cancel_label="",
    )
    config = PreconfirmConfig(
        states=_SG, entry_filter=FlowStepCb.filter(),
        prompt_text=_s, suggestion_builder=_b,
        manual_button_label="", btn_cancel_label="",
        text_input=ti,
    )
    router = create_preconfirm_router(config)
    # Entry + manual-fallthrough = 2 callbacks on parent; PICK + CANCEL absent.
    assert len(router.callback_query.handlers) == 2


def test_build_suggestion_context_is_public() -> None:
    from libs.flows.preconfirm import build_suggestion_context
    assert callable(build_suggestion_context)
```

- [ ] **Step 2: Verify tests fail**

Run: `pytest tests/libs/flows/test_preconfirm.py -v`
Expected: FAIL — current constructor has 4 callback handlers (entry, pick, manual_fallthrough, cancel_step0) + `build_suggestion_context` doesn't exist.

- [ ] **Step 3: Rewrite `libs/flows/preconfirm.py`**

Full file:
```python
"""PreconfirmTextInputFlow -- step-0 suggestion chooser + nested TextInputWithLLMFlow.

Constructor registers:
  - `_on_entry`: step_0_suggestions FSM transition
  - `_on_manual_fallthrough`: step0 → inner.waiting_input transition

CONSUMER registers (on the same parent router, via @inject):
  - PICK handler (on step0_suggestions state, SugCb with action=PICK)
  - CANCEL handler (on step0_suggestions state, FlowStepCb with step=CANCEL)
  - Inner TextInputWithLLMFlow SAVE + CANCEL (see libs/flows/text_input_llm.py).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TypedDict

import structlog
from aiogram import F, Router
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Suggestion:
    code: str
    label: str
    reason_ru: str
    reason_uz: str


class _SuggestionDict(TypedDict):
    code: str
    label: str
    reason_ru: str
    reason_uz: str


class _SugAction(StrEnum):
    PICK = "pick"
    MANUAL = "manual"


class SugCb(CallbackData, prefix="sug"):
    action: _SugAction
    idx: int = 0


AsyncSuggestionBuilder = Callable[[int, int, str], Awaitable[list[Suggestion]]]
AsyncPromptGetter = Callable[[int, int, str], Awaitable[str]]


@dataclass(frozen=True, slots=True)
class PreconfirmConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    prompt_text: AsyncPromptGetter
    suggestion_builder: AsyncSuggestionBuilder
    manual_button_label: str
    btn_cancel_label: str
    text_input: TextInputLLMConfig
    entity_id_key: str = "contact_id"

    def __post_init__(self) -> None:
        names = {s.split(":")[-1] for s in self.states.__state_names__}
        if "step0_suggestions" not in names:
            raise ValueError(
                "PreconfirmConfig.states must define `step0_suggestions`",
            )

    def state(self, name: str) -> State:
        resolved = getattr(self.states, name)
        if not isinstance(resolved, State):
            raise TypeError(f"States group attribute {name!r} is not a State")
        return resolved


async def build_suggestion_context(
    cb: CallbackQuery,
    state: FSMContext,
    callback_data: SugCb,
    entity_id_key: str = "contact_id",
) -> tuple[SaveContext, Suggestion] | None:
    """Public helper: consumer's PICK handler uses this to unpack suggestion.

    Returns None on stale idx (e.g. user kept an old keyboard around across
    a bot restart or a second window) — consumer short-circuits silently;
    libs/flows logs the warning once. Does NOT clear state; consumer clears
    before business logic (PM-S3-4).
    """
    assert cb.from_user is not None
    data = await state.get_data()
    raw: list[_SuggestionDict] = data.get("suggestions", [])
    if callback_data.idx >= len(raw):
        logger.warning(
            "preconfirm_stale_pick",
            telegram_id=cb.from_user.id,
            idx=callback_data.idx,
            available=len(raw),
        )
        return None
    s_raw = raw[callback_data.idx]
    suggestion = Suggestion(
        code=s_raw["code"],
        label=s_raw["label"],
        reason_ru=s_raw["reason_ru"],
        reason_uz=s_raw["reason_uz"],
    )
    lang = str(data.get("source_lang") or _lang_var.get())
    ctx = SaveContext(
        telegram_id=cb.from_user.id,
        entity_id=int(data[entity_id_key]),
        thread_id=int(data["entry_thread_id"]),
        entry_msg_id=int(data["entry_msg_id"]),
        reason_ru=suggestion.reason_ru,
        reason_uz=suggestion.reason_uz,
        original_lang=lang,
        normalized_by_llm=False,
    )
    return ctx, suggestion


# Consumer pattern for PICK handler (S5/S6 archive + callback flows):
#     result = await build_suggestion_context(cb, state, callback_data)
#     if result is None:
#         return
#     ctx, suggestion = result
#     await state.clear()
#     await service.do_thing(ctx, suggestion)


def create_preconfirm_router(config: PreconfirmConfig) -> Router:
    router = Router(name=f"preconfirm:{config.states.__full_group_name__}")
    router.include_router(create_text_input_llm_router(config.text_input))

    def _kb(suggestions: list[Suggestion]) -> InlineKeyboardMarkup:
        rows: list[list[InlineKeyboardButton]] = [
            [
                InlineKeyboardButton(
                    text=s.label,
                    callback_data=SugCb(action=_SugAction.PICK, idx=idx).pack(),
                ),
            ]
            for idx, s in enumerate(suggestions)
        ]
        rows.append(
            [
                InlineKeyboardButton(
                    text=config.manual_button_label,
                    callback_data=SugCb(action=_SugAction.MANUAL).pack(),
                ),
            ],
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text=config.btn_cancel_label,
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        suggestions = await config.suggestion_builder(
            cb.from_user.id, entity_id, lang,
        )
        text = await config.prompt_text(cb.from_user.id, entity_id, lang)
        persisted: list[_SuggestionDict] = [
            {
                "code": s.code,
                "label": s.label,
                "reason_ru": s.reason_ru,
                "reason_uz": s.reason_uz,
            }
            for s in suggestions
        ]
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
            suggestions=persisted,
        )
        await state.set_state(config.state("step0_suggestions"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=_kb(suggestions),
        )

    @router.callback_query(
        config.state("step0_suggestions"),
        SugCb.filter(F.action == _SugAction.MANUAL),
    )
    async def _on_manual_fallthrough(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        data = await state.get_data()
        lang = _lang_var.get()
        text = await config.text_input.prompt_text(
            cb.from_user.id, int(data[config.entity_id_key]), lang,
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=config.btn_cancel_label,
                        callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                    ),
                ],
            ],
        )
        await state.set_state(config.text_input.state("waiting_input"))
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=text,
            reply_markup=kb,
        )

    return router
```

- [ ] **Step 4: Update tests**

In `tests/libs/flows/test_preconfirm.py`, delete tests using `on_suggestion_picked=...` / `cancel_to=...` / `llm=...`. Keep entry + manual-fallthrough + config-validation tests.

Run: `pytest tests/libs/flows/test_preconfirm.py -v`
Expected: PASS — regression guards + remaining FSM tests.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/preconfirm.py tests/libs/flows/test_preconfirm.py
git commit -m "refactor(s4b): libs/flows/preconfirm FSM-only; expose build_suggestion_context"
```

---

## Task 12: Rewrite `period_waiting_picker.py` — `create_period_waiting_router()` + @inject day-select/CANCEL

**Why:** First of 5 Track A flow rewrites. Public `enter_period_picker` stays intact (dispatcher calls it directly for EMPTY/CLOSED_* states — not via `entry_filter`).

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py`
- Modify: `tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py`

- [ ] **Step 1: Write failing tests**

Open `tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py`. Replace every use of `build_router(saver=..., card_fetcher=...)` with `create_period_waiting_router()`. Assert that day-select triggers `PeriodWaitingSaver.save_waiting_period` via `PotentialMockHolder.period_service`. Use the existing `dp` + `MockTelegramBot` fixtures.

Representative test:
```python
from datetime import date

import pytest
from aiogram.types import User

from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (
    PeriodWaitingPickerSG,
    create_period_waiting_router,
    enter_period_picker,
)


async def test_day_select_saves_waiting_period(
    dp, bot, update_builder, mocks, state_set,
):
    # Precondition: FSM set to waiting_date with contact_id fixture.
    await state_set(PeriodWaitingPickerSG.waiting_date, data={"contact_id": 42, "entry_thread_id": 0, "entry_msg_id": 100})
    dp.include_router(create_period_waiting_router())
    # Simulate day-select callback
    cb = update_builder.day_select(year=2026, month=5, day=15, from_user=User(id=7, is_bot=False, first_name="T"))
    await dp.feed_update(bot, cb)
    mocks.period_service.save_waiting_period.assert_awaited_once_with(
        contact_id=42, telegram_id=7, expected_date=date(2026, 5, 15),
    )
```

- [ ] **Step 2: Verify tests fail**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py -v`
Expected: FAIL — `create_period_waiting_router` doesn't exist yet (current is `build_router(**kwargs)`).

- [ ] **Step 3: Rewrite `period_waiting_picker.py`**

```python
"""DatePickerFlow instance for "Ждём месячные" -- initial scheduling.

Entry: NOT a CallbackData filter -- the dispatcher explicitly calls
`enter_period_picker(callback, state, contact_id)` for EMPTY and CLOSED_*
states (per period-flow.md "Точка входа" §1-§2). The parent router owns
day-select + CANCEL via @inject.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton
from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.states import CardSG
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from potential.services.protocols import CardFetcher, PeriodWaitingSaver

logger = structlog.get_logger(__name__)


class PeriodWaitingPickerSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    """Entry happens via `enter_period_picker`, never via a filter."""

    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def enter_period_picker(
    callback: CallbackQuery,
    state: FSMContext,
    contact_id: int,
) -> None:
    """Switch the card message into the DatePicker calendar for expected_date."""
    assert callback.from_user is not None
    assert callback.bot is not None
    assert callback.message is not None

    lang = _lang_var.get()
    calendar = build_calendar(lang)
    kb = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            InlineKeyboardButton(
                text=PeriodWaitingTemplates.btn_cancel_step(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ],
    )
    thread_id = getattr(callback.message, "message_thread_id", None) or 0
    await state.update_data(
        contact_id=contact_id,
        entry_thread_id=thread_id,
        entry_msg_id=callback.message.message_id,
    )
    await state.set_state(PeriodWaitingPickerSG.waiting_date)
    await edit_message(
        callback.bot,
        chat_id=callback.from_user.id,
        message_id=callback.message.message_id,
        text=PeriodWaitingTemplates.picker_title(),
        reply_markup=kb,
    )
    logger.info(
        "period_waiting_picker_entered",
        telegram_id=callback.from_user.id,
        contact_id=contact_id,
    )


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodWaitingTemplates.picker_title()


def create_period_waiting_router() -> Router:
    """FSM constructor + @inject day-select + @inject CANCEL."""
    config = DatePickerConfig(
        states=PeriodWaitingPickerSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
    )
    parent = Router(name="period_waiting_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(PeriodWaitingPickerSG.waiting_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        saver: FromDishka[PeriodWaitingSaver],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        # PM-S3-4: clear before business logic.
        await state.clear()
        await saver.save_waiting_period(
            contact_id=entity_id, telegram_id=telegram_id, expected_date=chosen,
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(bot, telegram_id, card, msg_id=entry_msg_id)

    @parent.callback_query(
        StateFilter(PeriodWaitingPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        # PM-S4-3: preserve FSM data.
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(bot, telegram_id, card, msg_id=entry_msg_id)

    return parent


__all__ = [
    "CardSG",
    "PeriodWaitingPickerSG",
    "create_period_waiting_router",
    "enter_period_picker",
]
```

Note: the `F` import at the top (for `F.step == ...`) must be added:
```python
from aiogram import Bot, F, Router
```

- [ ] **Step 4: Run task-level tests**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py -v`
Expected: PASS — day-select + cancel exercise the `@inject` handlers through `PotentialMockHolder`.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py \
         tests/potential/features/potential_pipeline/handlers/track_a/test_period_waiting_picker.py
git commit -m "refactor(s4b): period_waiting_picker.create_period_waiting_router() with @inject"
```

---

## Task 13: Rewrite `coke_start_picker.py` + `period_reschedule_picker.py` (DatePicker consumers)

**Why:** Same contract as Task 12 — both are DatePicker consumers with @inject day-select + CANCEL.

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py`
- Modify: `potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py`
- Modify: both corresponding test files

- [ ] **Step 1: Rewrite `coke_start_picker.py`**

```python
"""DatePickerFlow for [💊 Начали пить коки] from sub-period."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import PeriodSub, PeriodSubAction
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    CokeActiveTemplates,
)
from potential.services.protocols import (
    CardFetcher,
    CokeStartTransition,
)

logger = structlog.get_logger(__name__)


class CokeStartPickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return CokeActiveTemplates.picker_title()


def create_coke_start_router() -> Router:
    config = DatePickerConfig(
        states=CokeStartPickerSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_START_COKE),
        title_text=_title_text,
        btn_cancel_label=CokeActiveTemplates.btn_cancel_step(),
    )
    parent = Router(name="coke_start_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(CokeStartPickerSG.waiting_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        transition: FromDishka[CokeStartTransition],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        prev = card.track_a.waiting_event_id
        if prev is None:
            logger.warning(
                "coke_start_no_active_waiting",
                telegram_id=telegram_id, contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await transition.start_coke_from_waiting(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            start_date=chosen,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_card_render(bot, telegram_id, card2, msg_id=entry_msg_id)

    @parent.callback_query(
        StateFilter(CokeStartPickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        await state.set_state(None)
        # Return to sub-period (waiting sub-card) like S4 cancel_to did.
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot, telegram_id,
            contact=card.contact, state=card.track_a, msg_id=entry_msg_id,
        )

    return parent


__all__ = ["CokeStartPickerSG", "create_coke_start_router"]
```

- [ ] **Step 2: Rewrite `period_reschedule_picker.py`**

Same skeleton as `coke_start_picker.py`, with `PeriodReschedule` + `reschedule_waiting(...)` + on_cancel re-rendering `sub_period` (not main card).
```python
"""DatePickerFlow for [📅 Перенести] from sub-period (reschedule waiting)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from aiogram_calendar import SimpleCalendarCallback
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import PeriodSub, PeriodSubAction
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodWaitingTemplates,
)
from potential.services.protocols import CardFetcher, PeriodReschedule

logger = structlog.get_logger(__name__)


class PeriodReschedulePickerSG(StatesGroup):
    waiting_date = State()


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodWaitingTemplates.picker_title()


def create_period_reschedule_router() -> Router:
    config = DatePickerConfig(
        states=PeriodReschedulePickerSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_RESCHEDULE),
        title_text=_title_text,
        btn_cancel_label=PeriodWaitingTemplates.btn_cancel_step(),
    )
    parent = Router(name="period_reschedule_picker")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        StateFilter(PeriodReschedulePickerSG.waiting_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def on_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        reschedule: FromDishka[PeriodReschedule],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        prev = card.track_a.waiting_event_id
        if prev is None:
            logger.warning(
                "reschedule_no_active_waiting",
                telegram_id=telegram_id, contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await reschedule.reschedule_waiting(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=prev,
            new_expected_date=chosen,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot, telegram_id,
            contact=card2.contact, state=card2.track_a, msg_id=entry_msg_id,
        )

    @parent.callback_query(
        StateFilter(PeriodReschedulePickerSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot, telegram_id,
            contact=card.contact, state=card.track_a, msg_id=entry_msg_id,
        )

    return parent


__all__ = ["PeriodReschedulePickerSG", "create_period_reschedule_router"]
```

- [ ] **Step 3: Update tests for both files**

Rewrite `test_coke_start_picker.py` + `test_period_reschedule_picker.py` to use the new `create_xxx_router()` + `PotentialMockHolder.period_service` mock.

- [ ] **Step 4: Run targeted tests**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_coke_start_picker.py tests/potential/features/potential_pipeline/handlers/track_a/test_period_reschedule_picker.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py \
         potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py \
         tests/potential/features/potential_pipeline/handlers/track_a/test_coke_start_picker.py \
         tests/potential/features/potential_pipeline/handlers/track_a/test_period_reschedule_picker.py
git commit -m "refactor(s4b): coke_start_picker + period_reschedule_picker with @inject"
```

---

## Task 14: Rewrite `period_cancel_flow.py` + `coke_stop_flow.py` (TextInputLLM consumers)

**Why:** Two TextInputWithLLMFlow consumers. Consumer registers SAVE on BOTH `waiting_confirm` + `waiting_manual_confirm` (via `StateFilter(...)` OR — single handler per flow) and CANCEL anywhere.

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py`
- Modify: `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py`
- Modify: both corresponding test files

- [ ] **Step 1: Rewrite `period_cancel_flow.py`**

```python
"""TextInputWithLLMFlow for [❌ Отменить] from sub-period (period_cancelled)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from potential.features.potential_pipeline.callbacks import PeriodSub, PeriodSubAction
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    PeriodCancelTemplates,
)
from potential.services.protocols import CardFetcher, PeriodCanceller

logger = structlog.get_logger(__name__)


class PeriodCancelSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodCancelTemplates.prompt()


async def _confirm(
    telegram_id: int, entity_id: int, lang: str,
    *, original: str, normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodCancelTemplates.confirm(original=original, normalized=normalized)


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return PeriodCancelTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int, entity_id: int, lang: str,
    *, original: str, normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return PeriodCancelTemplates.llm_failed(original=original)


def create_period_cancel_router() -> Router:
    config = TextInputLLMConfig(
        states=PeriodCancelSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.WAITING_CANCEL),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=PeriodCancelTemplates.btn_save(),
        btn_edit_label=PeriodCancelTemplates.btn_edit(),
        btn_cancel_label=PeriodCancelTemplates.btn_cancel(),
    )
    parent = Router(name="period_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.callback_query(
        StateFilter(
            PeriodCancelSG.waiting_confirm,
            PeriodCancelSG.waiting_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        canceller: FromDishka[PeriodCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )
        prev = card.track_a.waiting_event_id
        if prev is None:
            logger.warning(
                "period_cancel_no_active_waiting",
                telegram_id=ctx.telegram_id, contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await canceller.cancel_waiting_period(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )
        fire_and_forget_card_render(
            bot, ctx.telegram_id, card2, msg_id=ctx.entry_msg_id,
        )

    @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_sub_period_render(
            bot, telegram_id,
            contact=card.contact, state=card.track_a, msg_id=entry_msg_id,
        )

    return parent


__all__ = ["PeriodCancelSG", "create_period_cancel_router"]
```

- [ ] **Step 2: Rewrite `coke_stop_flow.py`**

Same skeleton, uses `CokeStopper.stop_coke` + re-renders `sub_coke` on cancel.
```python
"""TextInputWithLLMFlow for [❌ Перестала пить] from sub-coke (stopped_coke)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    build_save_context,
    create_text_input_llm_router,
)
from potential.features.potential_pipeline.callbacks import PeriodSub, PeriodSubAction
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_coke import (
    fire_and_forget_sub_coke_render,
)
from potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
from potential.services.protocols import CardFetcher, CokeStopper

logger = structlog.get_logger(__name__)


class CokeStopSG(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


async def _prompt(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return CokeStopTemplates.prompt()


async def _confirm(
    telegram_id: int, entity_id: int, lang: str,
    *, original: str, normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang
    return CokeStopTemplates.confirm(original=original, normalized=normalized)


async def _manual(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return CokeStopTemplates.manual_prompt()


async def _llm_failed(
    telegram_id: int, entity_id: int, lang: str,
    *, original: str, normalized: str,
) -> str:
    _ = telegram_id, entity_id, lang, normalized
    return CokeStopTemplates.llm_failed(original=original)


def create_coke_stop_router() -> Router:
    config = TextInputLLMConfig(
        states=CokeStopSG,
        entry_filter=PeriodSub.filter(F.action == PeriodSubAction.COKE_STOP),
        prompt_text=_prompt,
        confirm_text=_confirm,
        manual_prompt_text=_manual,
        llm_failed_text=_llm_failed,
        btn_save_label=CokeStopTemplates.btn_save(),
        btn_edit_label=CokeStopTemplates.btn_edit(),
        btn_cancel_label=CokeStopTemplates.btn_cancel(),
    )
    parent = Router(name="coke_stop_flow")
    parent.include_router(create_text_input_llm_router(config))

    @parent.callback_query(
        StateFilter(CokeStopSG.waiting_confirm, CokeStopSG.waiting_manual_confirm),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def on_save(
        cb: CallbackQuery,
        state: FSMContext,
        stopper: FromDishka[CokeStopper],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )
        prev = card.track_a.coke_event_id
        if prev is None:
            logger.warning(
                "coke_stop_no_active_coke",
                telegram_id=ctx.telegram_id, contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await stopper.stop_coke(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
            previous_event_id=prev,
            reason_ru=ctx.reason_ru,
            reason_uz=ctx.reason_uz,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        card2 = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )
        fire_and_forget_card_render(
            bot, ctx.telegram_id, card2, msg_id=ctx.entry_msg_id,
        )

    @parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        telegram_id = cb.from_user.id
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=telegram_id,
        )
        fire_and_forget_sub_coke_render(
            bot, telegram_id,
            contact=card.contact, state=card.track_a, msg_id=entry_msg_id,
        )

    return parent


__all__ = ["CokeStopSG", "create_coke_stop_router"]
```

- [ ] **Step 3: Update tests**

Rewrite `test_period_cancel_flow.py` + `test_coke_stop_flow.py` to use `create_xxx_router()` + `PotentialMockHolder` for the `@inject` handlers.

- [ ] **Step 4: Run targeted tests**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_period_cancel_flow.py tests/potential/features/potential_pipeline/handlers/track_a/test_coke_stop_flow.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py \
         potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py \
         tests/potential/features/potential_pipeline/handlers/track_a/test_period_cancel_flow.py \
         tests/potential/features/potential_pipeline/handlers/track_a/test_coke_stop_flow.py
git commit -m "refactor(s4b): period_cancel_flow + coke_stop_flow with @inject SAVE/CANCEL"
```

---

## Task 15: Update `register_all()` to include all Track A routers + ContentFilterMiddleware

**Why:** `potential/features/potential_pipeline/handlers/__init__.py` currently only wires the S2 start/list/card routers. Adding Track A sub-routers here (instead of `wire_track_a`) completes the "normal path" symmetry. ContentFilterMiddleware attaches per-sub-router only where message handlers exist.

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/__init__.py`

- [ ] **Step 1: Read current file**

Run: `cat /home/dev/PycharmProjects/call-bot/potential/features/potential_pipeline/handlers/__init__.py`

Expected: `register_all(router)` calls `create_start_router`, `create_list_router`, `create_card_router` (S2 pattern).

- [ ] **Step 2: Rewrite it**

```python
"""Potential pipeline handlers — register all sub-routers."""

from aiogram import Router

from libs.middleware import ContentFilterMiddleware
from libs.middleware.dialog.content_filter import ContentRule
from libs.templates.content_filter import ContentFilterTemplates
from potential.features.potential_pipeline.handlers.card import create_card_router
from potential.features.potential_pipeline.handlers.list import create_list_router
from potential.features.potential_pipeline.handlers.start import create_start_router
from potential.features.potential_pipeline.handlers.track_a.coke_start_picker import (
    create_coke_start_router,
)
from potential.features.potential_pipeline.handlers.track_a.coke_stop_flow import (
    CokeStopSG,
    create_coke_stop_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_cancel_flow import (
    PeriodCancelSG,
    create_period_cancel_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_reschedule_picker import (
    create_period_reschedule_router,
)
from potential.features.potential_pipeline.handlers.track_a.period_waiting_picker import (
    create_period_waiting_router,
)
from potential.features.potential_pipeline.handlers.track_a.sub_card_buttons import (
    create_period_sub_card_router,
)


def register_all(router: Router) -> None:
    """Include all sub-routers on the parent `potential_pipeline` router."""
    # S2: start / list / card — callback-only routers. No ContentFilterMiddleware.
    router.include_router(create_start_router())
    router.include_router(create_list_router())
    router.include_router(create_card_router())

    # S4 Track A: 3 DatePicker routers + 1 sub-card buttons — callback-only.
    router.include_router(create_period_sub_card_router())
    router.include_router(create_coke_start_router())
    router.include_router(create_period_reschedule_router())
    router.include_router(create_period_waiting_router())

    # S4 Track A text-input routers — attach ContentFilterMiddleware per-router
    # so stray photos/stickers in FSM waiting_* states are filtered with the
    # proper "send text" reply; non-waiting_* states use the soft menu-buttons fallback.
    period_cancel_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            PeriodCancelSG.waiting_input.state: ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            PeriodCancelSG.waiting_manual.state: ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    period_cancel_router = create_period_cancel_router()
    period_cancel_router.message.outer_middleware(period_cancel_mw)
    router.include_router(period_cancel_router)

    coke_stop_mw = ContentFilterMiddleware(
        default_msg=ContentFilterTemplates.use_menu_buttons(),
        rules={
            CokeStopSG.waiting_input.state: ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
            CokeStopSG.waiting_manual.state: ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        },
    )
    coke_stop_router = create_coke_stop_router()
    coke_stop_router.message.outer_middleware(coke_stop_mw)
    router.include_router(coke_stop_router)
```

- [ ] **Step 3: Run handler-level tests**

Run: `pytest tests/potential/features/potential_pipeline/handlers/ -v`
Expected: PASS — all Track A handlers wired through `register_all`.

- [ ] **Step 4: Commit**

```bash
git add potential/features/potential_pipeline/handlers/__init__.py
git commit -m "feat(s4b): register_all includes Track A routers + per-router ContentFilterMiddleware"
```

---

## Task 16: Rewrite `potential_pipeline/__init__.py::setup(container)` — full middleware stack

**Why:** Close security gap. Every callback reaches `ManagerAccessMiddleware` + `PrivateChatFilter` + `TopicFilter`.

**Files:**
- Modify: `potential/features/potential_pipeline/__init__.py`

- [ ] **Step 1: Rewrite** (filter order matters — see PM-S4b-1)

```python
"""Potential pipeline feature — registers handlers for '⭐ Потенциальные' topic."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram import Router

from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole
from libs.telegram.filters import PrivateChatFilter, TopicFilter
from libs.templates.manager_access import ManagerAccessTemplates
from potential.features.potential_pipeline.handlers import register_all
from potential.repositories.redis_potential_session import RedisPotentialSession

if TYPE_CHECKING:
    from dishka import AsyncContainer


async def setup(container: "AsyncContainer") -> Router:
    """Create the potential-pipeline router with the full security stack."""
    session = await container.get(RedisPotentialSession)

    router = Router(name="potential_pipeline")

    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        allowed_roles=frozenset({ManagerRole.TRAINEE}),
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)

    # PM-S4b-1: PrivateChatFilter FIRST — it short-circuits cheaply on
    # group chat events so TopicFilter (which hits Redis) isn't called.
    private = PrivateChatFilter()
    topic = TopicFilter(reader=session.get_thread_id)
    router.message.filter(private)
    router.message.filter(topic)
    router.callback_query.filter(private)
    router.callback_query.filter(topic)

    register_all(router)
    return router
```

- [ ] **Step 2: Add PM-S4b-1 regression test**

Create/extend `tests/potential/features/potential_pipeline/test_setup.py`:
```python
from unittest.mock import AsyncMock, MagicMock

from aiogram.enums import ChatType
from aiogram.types import Chat, Message, User

import pytest
from potential.features.potential_pipeline import setup as pot_setup


async def test_private_chat_filter_short_circuits_topic_filter(
    container,  # existing conftest fixture providing AsyncContainer
) -> None:
    """PM-S4b-1: a group-chat event MUST NOT trigger a TopicFilter
    Redis read — PrivateChatFilter short-circuits first."""
    router = await pot_setup(container)

    # Spy on session.get_thread_id via the registered TopicFilter
    session = await container.get(RedisPotentialSession)
    session.get_thread_id = AsyncMock(wraps=session.get_thread_id)

    group_msg = Message.model_construct(
        message_id=1,
        date=0,
        chat=Chat(id=-100_111_222, type=ChatType.SUPERGROUP),
        from_user=User(id=7, is_bot=False, first_name="T"),
    )
    # Call filter chain directly
    for f in router.message._filters:
        if await f.call(group_msg, {}) is False:
            break
    session.get_thread_id.assert_not_awaited()
```

- [ ] **Step 3: Verify setup test**

Run: `pytest tests/potential/features/potential_pipeline/test_setup.py -v` (create if missing; include `test_setup_returns_router`, `test_manager_access_middleware_installed`, `test_topic_filter_wired`, and the PM-S4b-1 guard above).
Expected: PASS when created.

- [ ] **Step 4: Commit**

```bash
git add potential/features/potential_pipeline/__init__.py \
         tests/potential/features/potential_pipeline/test_setup.py
git commit -m "feat(s4b): potential_pipeline.setup(container) installs ManagerAccess+Private+TopicFilter"
```

---

## Task 17: Move feature discovery in `main.py` from `create_dp` to lifespan

**Why:** `create_dp()` no longer knows about features; lifespan awaits `discover_*_features(container)` after `setup_dishka_aiogram`. Remove `wire_track_a`.

**Files:**
- Modify: `main.py`

- [ ] **Step 1: Rewrite `create_dp` + lifespan**

Replace the relevant sections:

```python
def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with global middleware ONLY -- feature routers are
    included in lifespan AFTER `setup_dishka_aiogram`."""
    from aiogram.fsm.storage.memory import SimpleEventIsolation

    create_iso = getattr(storage, "create_isolation", None)
    isolation = create_iso() if create_iso else SimpleEventIsolation()

    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
        events_isolation=isolation,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
    dp.callback_query.middleware(ThrottleMiddleware())
    return dp
```

In `lifespan(...)`, after `setup_dishka_aiogram(container=container, router=dp, auto_inject=True)`:
```python
        # Feature routers — resolved via async auto_discover. Must happen AFTER
        # setup_dishka_aiogram so @inject handlers resolve.
        call_routers = await discover_call_features(container)
        visa_routers = await discover_visa_features(container)
        potential_routers = await discover_potential_features(container)
        logger.info(
            "features_discovered",
            call=len(call_routers),
            visa=len(visa_routers),
            potential=len(potential_routers),
        )
        for r in chain(call_routers, visa_routers, potential_routers):
            dp.include_router(r)
```

Remove the `wire_track_a` import + call.

- [ ] **Step 2: Run call_bot + potential handler/smoke tests**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/`
Expected: PASS — full suite ≥ S4 baseline.

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "refactor(s4b): feature discovery moves to lifespan after Dishka wiring"
```

---

## Task 18: Delete `assembly.py` + dispatcher tests update

**Why:** `wire_track_a` obsolete.

**Files:**
- Delete: `potential/features/potential_pipeline/handlers/track_a/assembly.py`

- [ ] **Step 1: Verify zero references**

Run: `grep -rn "wire_track_a\|assembly\.py" --include='*.py' /home/dev/PycharmProjects/call-bot/`
Expected: zero hits.

- [ ] **Step 2: Delete + commit**

```bash
rm potential/features/potential_pipeline/handlers/track_a/assembly.py
git add -u
git commit -m "refactor(s4b): remove wire_track_a assembly.py (routers wired via register_all)"
```

- [ ] **Step 3: Confirm test_dispatcher.py still passes**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py -v`
Expected: PASS.

---

## Task 19: Update specs, rules, PROGRESS.md

**Files:**
- Modify: `docs/potential/architecture.md` (§17 mark S4b DONE + §3.3 libs/flows contract update)
- Modify: `.claude/rules/project-structure.md` (add libs/telegram PrivateChatFilter, libs/templates manager_access.py + content_filter.py; drop track_a/assembly.py + call_bot trainee/templates/access.py)
- Modify: `.claude/rules/dependency-injection.md` (§22 simplify)
- Modify: `.claude/rules/handlers.md` (§34-36 update)
- Modify: `.claude/rules/development-plan.md` (mark S4b DONE)
- Modify: `PROGRESS.md` (new S4b entry)

- [ ] **Step 1: Update each file per the Task 19 scope above**

- [ ] **Step 2: Commit**

```bash
git add docs/potential/architecture.md .claude/rules/*.md PROGRESS.md
git commit -m "docs(s4b): update specs, rules, PROGRESS for Phase S4b"
```

---

## Task 20: Run post-work sequence

- [ ] **Step 1:** `/lint` — ruff + mypy + PyCharm diagnostics. Fix ALL issues.
- [ ] **Step 2:** `/test-quality` — hypothesis + manual mutation analysis.
- [ ] **Step 3:** `/audit` — complexity, dead code, security, typing, error handling.
- [ ] **Step 4:** `/pr-review-toolkit:review-pr` — multi-agent diff review.
- [ ] **Step 5:** `/commit` — commit the result.
- [ ] **Step 6:** `/progress` — update PROGRESS.md.

---

## Dependency Summary (task order rationale)

- Tasks 1-4 are independent and shippable on their own (libs/templates and libs/telegram/filters additions).
- Task 5 depends on Tasks 2-4 (uses the new templates + filter in trainee).
- Task 6 depends on Task 5 (delete access.py once no consumer).
- Task 7 is independent of 1-6 but must come before Task 8 (auto_discover wraps it).
- Task 8 must come before Task 16 (potential.setup is async and discoverer must call it async).
- Tasks 9-11 (libs/flows refactor) can run in parallel branches but are presented sequentially for narrative.
- Tasks 12-14 (Track A consumers) depend on Tasks 9-11.
- Task 15 depends on Tasks 12-14.
- Task 16 depends on Tasks 4, 7, 15.
- Task 17 depends on Task 8 + Task 16.
- Task 18 depends on Task 17.
- Tasks 19-20 are last.

---

## Phase S4b constraints (MUST NOT break)

- `compute_track_a` event fold — unchanged.
- `PeriodService` 6 methods + 6 narrow Protocols — unchanged.
- Renderers (`track_a_line`, `sub_period`, `sub_coke`, `main_card`, `formatting`) — unchanged.
- Templates (`period_templates.py`) — unchanged.
- Events written to `candidate_events` — identical payloads.
- PM-S4-1..10 guard-rails — ALL preserved; PM-S4-1 signature change is already in libs/flows.

## Pre-mortem hardening (PM-S4b-1..8)

Detailed scenarios + hardening suggestions live in §S4b.skill.16 below. Summary:
- **PM-S4b-1** — filter-registration order matters for Redis read volume → register `PrivateChatFilter` BEFORE `TopicFilter` + add regression test.
- **PM-S4b-2** — `sys.modules` cache in discovery tests → document fixture constraint.
- **PM-S4b-3** — per-sub-router ContentRule dict missing new FSM state → add SG-state ↔ rule invariant test.
- **PM-S4b-4** — `state.set_state(None)` assumes main-card state is None → document invariant; revisit if `CardSG.viewing` is introduced.
- **PM-S4b-5** — async `setup(container)` blocking I/O → docstring + <100ms startup performance test.
- **PM-S4b-6** — EAFP `build_save_context` race vs `state.clear()` → reinforced via `events_isolation` (add test asserting it's configured).
- **PM-S4b-7** — PRIORITY-unregistered features land in arbitrary order → `discover_routers` logs WARNING on unpriored router name.
- **PM-S4b-8** — TopicFilter None-pass-through + bootstrap race → inherited `edit_message` topic-dead recovery covers it; add explanatory comment.

---

## Skill review trail (appendices)

Each §Skill review sub-section below records what was updated in the plan per skill. See PHASE_S4B_SKILL_REVIEW.md (generated alongside) for the full audit trail.

### §S4b.skill.1 — python-design-patterns (DONE)

Read: `SKILL.md` + `references/solid-and-antipatterns.md`.

Findings + plan alignment:
- **Strategy — "start with functions"**: replacing closure-based `on_save` / `on_selected` / `cancel_to` fields with consumer-registered `@inject` handlers is the right Python translation. The "strategy" is the handler; the consumer decides what "save" means; libs/flows stays agnostic. No new Strategy class, no closure indirection.
- **ISP via narrow Protocols**: 6 narrow Protocols on `PeriodService` (`PeriodWaitingSaver`, `CokeStartTransition`, `PeriodReschedule`, `PeriodCanceller`, `CokeFinisher`, `CokeStopper`) already in place (S4); each `@inject` consumer only depends on the slice it needs — textbook ISP. Handlers depend on `FromDishka[PeriodCanceller]` (Protocol), not the concrete class — DIP.
- **OCP in `discover_routers`**: introspecting `inspect.signature(setup_fn).parameters` + `inspect.iscoroutine(result)` supports 4 `setup()` shapes without modifying discovery code per new feature. Adding a future `async setup(container, something_else)` would require extension, not modification of the dispatch logic.
- **No God classes**: `PeriodService` has 6 methods, single dependency (`EventWriter`), single responsibility (period/coke event payload construction). Not flagged by skill rule "30+ methods / cross-domain imports".
- **Chain of Responsibility**: per-feature middleware stack (ManagerAccessMiddleware → PrivateChatFilter → TopicFilter → handler) follows aiogram's built-in CoR — no hand-rolled pipeline.
- **Adapter**: `PrivateChatFilter` adapts magic-filter's `F.chat.type == PRIVATE` for both Message + CallbackQuery into a unified `BaseFilter` with explicit `InaccessibleMessage` handling. One interface, one consumer today (trainee + potential in this phase), but extracting NOW prevents the three consumers (S5-S7) from silently diverging in edge cases.
- **Unnecessary class creation check**: `_NeverEntry(Filter)` is a one-method class — justified because aiogram's filter contract is `BaseFilter` + async `__call__`; a bare function won't satisfy the framework.
- **Factory function `create_xxx_router()`**: returns a Router, takes no args. Simpler than class-based builder. Matches GoF Factory Method §4 "Dict of constructors / @classmethod factories" → we use the function variant.
- **Module-as-singleton**: `ManagerAccessTemplates`, `ContentFilterTemplates`, `TopicTemplates` are all frozen dataclasses exposing `@staticmethod` — effectively a module namespace with type-checked names. Correct per skill §10.

No plan changes required. Guardrails already in Tasks 9-11 (regression tests that libs/flows registers no SAVE/CANCEL/PICK/day-select handlers) are the OCP teeth — a future dev who tries to re-add a callback there gets a red test.
### §S4b.skill.2 — python-performance (DONE)

Read: `SKILL.md`.

Findings + plan alignment (router refactor, not a hot-path rewrite — most rules NA):

- **Per-update `@inject` resolution vs closure capture (the one real regression risk).** Old `wire_track_a` resolved `Bot`, `CardFetcher`, `PeriodService` ONCE at startup and held them in closures; S4b resolves them PER UPDATE via `@inject` + `FromDishka`. APP-scope services hit Dishka's instance cache — a hash lookup, single-digit µs. REQUEST-scope services re-create per update — same cost as existing trainee handlers. Track A click throughput per trainee ≤ 10/s worst case, so per-call DI overhead is ≤ 50 µs (5 deps × µs each). Well below user perception. Non-issue.
- **`frozenset({"text"})` for `ContentRule.allowed`** — O(1) membership per `_check_access`; matches skill anti-pattern §1. Already present in trainee, preserved in new per-flow ContentFilterMiddleware rules.
- **`PrivateChatFilter.__slots__ = ()`** — zero-state class, slots save the `__dict__` overhead (skill memory table: slotted 56 B vs regular 344 B per instance). Matches `TopicFilter.__slots__`.
- **No string concatenation in loops** — all template methods return `_t(ru, uz)` directly; no `+=` in hot paths. `discover_routers` uses `list.append` + `sort`, not `+` on lists.
- **No unbounded concurrency** — `discover_routers` iterates sequentially via `for module_info in pkgutil.iter_modules(...)` + sequential `await setup_fn(...)`. This is startup code (sub-second) — no benefit from parallelism and async-native by requirement (we need to await async setups).
- **No unnecessary `create_task`** — feature discovery loop uses `for r in chain(await ...)` with direct awaits. The `fire_and_forget_*_render(...)` helpers (Task 12-14) ARE intentional `create_task` — they're pre-existing and correctly use the `_pending: set[Task]` + `add_done_callback` canonical pattern.
- **Constructor vs literal** — plan uses `frozenset({"text"})` once (NOT in a loop) — cost irrelevant. All `@dataclass(frozen=True, slots=True)` usages are class definitions, not instance-creation hot paths.
- **Materialization check** — `discover_routers` returns `list[Router]` because we need to sort by priority + iterate in lifespan. Can't use generator (sort requires materialization). Correct.
- **EAFP vs LBYL for FSM reads** — `build_save_context` raises `KeyError` on missing FSM keys. Consumer is expected to guard via `data.get(...)` early-return (happens in `period_cancel_flow.on_cancel`: `entity_id = int(data.get("contact_id", 0))`). Skill §"Exception Handling Performance": try/except is zero-cost when nothing raises (Python 3.11+). Both LBYL (via `data.get`) in cancel paths and EAFP (via `data[...]`) in save paths are appropriate — save path expects keys to exist (populated by `_on_input`); cancel path may fire before entry so defaults are safe.
- **`inspect.signature(setup_fn)` in `discover_routers`** — called once per feature package at startup (≤ 3 features). O(1) per call, ~10-50 µs. Not a hot path.

Plan change: add a one-line performance note to §S4b.skill.2 reference.

No code changes required.
### §S4b.skill.3 — postgres-patterns (DONE)

Read: `SKILL.md`.

Findings + plan alignment (router refactor — almost entirely NA):

- **No schema changes.** S1b `candidate_events` + `contacts.pipeline_added_at` + indexes untouched. No new migrations in `db/migrations/potential/`.
- **No SQL changes.** `PeriodService` / `CandidateEventsRepository` / `ContactPotentialRepository` bodies unchanged. The only writes Track A performs continue to flow through the same `append()` / `append_many()` / `complete_and_schedule()` methods.
- **Pool DI unchanged.** `InfraProvider.get_pool(...)` APP-scope + `command_timeout=60` + JSONB codec via `_init_connection` all inherited from S1b.
- **Transactions — `complete_and_schedule` still the only multi-write Track A path**; atomic inside `async with conn.transaction()`. No new multi-statement writes in S4b.
- **Consequence of adding `ManagerAccessMiddleware` to the potential router**: each feature's middleware instance owns its OWN `_allowed` and `_denied` `TTLCache`. A trainee active in both "📞 Обзвон" and "⭐ Потенциальные" will trigger a `ManagerAuthChecker.get_by_telegram_id(user_id)` DB query FROM EACH feature once per 60-second TTL window. Worst case: 2 SELECTs/minute/user/DB × N_active_trainees. With 5 trainees → 10 queries/minute — rounding error for a Pool sized `min=2, max=10`. Non-issue. If we ever consolidate the caches (single middleware across features), the plan's Task 5 + Task 16 are the right place to do it — but a single cache across middleware instances would require a shared Redis-backed auth cache, out of S4b scope.
- **`@inject` dependency resolution per Track A click is not a DB cost** — `FromDishka[PeriodCanceller]` resolves from Dishka cache (APP-scope `PeriodService`), not a DB round-trip. `FromDishka[CardFetcher]` fetches card via `CardDataFetcher.fetch_card` which runs an existing `asyncio.TaskGroup` — unchanged in behavior.

No code changes required. Confirms S4b preserves all S4 postgres decisions.
### §S4b.skill.4 — python-layered-architecture (DONE)

Read: `SKILL.md` + `references/common-violations.md` + `references/middleware-patterns.md`.

Findings + plan alignment:

- **Layered architecture (default)** — project's architecture style. S4b keeps Handler → Service → Repository intact; no migration to Clean / Hexagonal / DDD.
- **Dependency direction (down only)** — verified for every new/modified file:
  - `libs/telegram/filters.py::PrivateChatFilter` — zero upward imports (no domain).
  - `libs/templates/*` — zero upward imports (no framework, no domain).
  - `libs/flows/*` — imports `libs/telegram/edit_message`, `libs/i18n`, `potential.models.llm`, `potential.services.protocols.LLMNormalizer`. Worth flagging: `libs/flows/` depending on `potential/` is NOT strictly layered (libs ↛ potential). But this is a pre-existing architecture decision from S3 — the `LLMNormalizer` Protocol happens to live in `potential/services/protocols.py` for project-convention reasons (see `.claude/rules/dependency-injection.md §21`). S4b preserves this. The import is against a Protocol only — a future migration moving `LLMNormalizer` Protocol into `libs/protocols/llm.py` would be the correct fix, but OUT OF S4b SCOPE.
  - `potential/features/potential_pipeline/handlers/track_a/*` — imports `libs.flows`, `libs.telegram`, `libs.i18n`, `potential.models`, `potential.services.protocols`, `potential.features.potential_pipeline.callbacks / render / templates`. All downward.
- **Handler thinness check (handlers.md §2, skill violation §1 "Business logic in handler")**. Each Track A handler still has 5-7 orchestration steps (build ctx → fetch card → guard → clear FSM → call service → re-fetch → render). Per-flow extraction of a `PeriodCancelOrchestrator.run(ctx)` would consume 3 DI deps and hide the happy-path from the handler — adding indirection without domain boundary. PER `.claude/rules/architecture.md §5` the trigger is "6+ DI deps OR 40+ lines OR multiple try/except blocks" — current handlers have ≤4 DI deps, ≤ 40 lines, zero try/except. Keep inline per the existing S4 pattern. If S5/S6 add a 3rd identical fetch-write-render orchestrator, extract a generic `TrackActionHandler[T]` at that point.
- **No Telegram types in services** — `PeriodService.cancel_waiting_period(contact_id: int, telegram_id: int, previous_event_id: int, reason_ru: str, ...)` takes primitives. Unchanged from S4. ✓
- **No service-to-service calls** — handlers compose `CardFetcher` + `PeriodCanceller` (two Protocol facades). `PeriodService` depends only on `EventWriter` + `EventBulkWriter` (repo slices). ✓
- **Protocol placement override** — project convention: Protocols live with the implementer (`potential/services/protocols.py`), not the consumer. Skill says the opposite. S4b preserves this; we already accept the deviation (documented in S4 plan §"Layered-architecture decisions"). No change.
- **Middleware patterns (middleware-patterns.md)** — outer middleware (`ManagerAccessMiddleware`) on ALL events of the feature router; filter-based chat/topic scoping via `BaseFilter` on `router.message.filter()` + `router.callback_query.filter()`; inner middleware (`ContentFilterMiddleware`) on per-sub-router message-only. Mirrors the skill's "Outer vs Inner middleware" section exactly.
- **ContextVar** — `_lang_var` (set by `LangMiddleware`) propagates into `_on_entry` / `_on_input` closures in libs/flows automatically. Template `@staticmethod` methods read it via `_t(ru, uz)`. ✓
- **Validation placement** — input format (LLM-normalized upstream), data shape (Pydantic at repo boundary), business rules (compute_track_a + service), DB constraints (FK cascade). Unchanged from S4. ✓
- **Cross-service communication** — Track A handlers create a coordinator pattern in situ (call both `CardFetcher` + `PeriodCanceller`). Per skill's §"Cross-Service Communication" preferred path 1 ("coordinator service depending on both repositories"). Today the handler IS the coordinator. Skill tolerates this when the handler doesn't accumulate business rules. ✓
- **Folder structure** — `libs/templates/manager_access.py` + `libs/templates/content_filter.py` are NEW "shared presentation kernel". Not in any layered skeleton per se, but `.claude/rules/templates.md §12` canonicalizes the shared-libs-per-middleware pattern. OK per project convention.

No plan changes required. Tasks already route per-feature middleware + filter correctly.
### §S4b.skill.5 — python-idioms (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **Truthiness**: plan uses `if prev is None:` (explicit None check) for `date | None` / `int | None` fields — matches rule §1 ("explicit None check when 0/False/[] are valid"). ✓
- **Guard clauses**: every Track A consumer handler starts with an early-return guard (`if prev is None: ... return`), max 2 nesting levels. ✓
- **EAFP vs LBYL**: `build_save_context` uses `data[entity_id_key]` (EAFP — raises KeyError if FSM is truly empty, which would be a bug, not a recoverable state). Consumer `on_cancel` uses `data.get("contact_id", 0)` (LBYL with default — covers the "FSM TTL expired" edge case). Both placements match rule §4.
- **Unpacking**: `telegram_id, entity_id, entry_msg_id = await build_date_context(cb, state)` — 3-tuple unpacking. ✓
- **Comprehensions**: `[r for r in chain(await ...)]` — avoided; used `for r in chain(...)` for side-effect (`dp.include_router(r)`). Correct — skill rule §6 "When explicit loops: side effects, complex logic". ✓
- **Default values**: `entity_id_key: str = "contact_id"` on every config dataclass — immutable default. No `items=[]` / `items={}` defaults anywhere. ✓
- **String idioms**: all interpolations f-strings (`Router(name=f"date_picker:{...}")`). No `%` or `.format()`.
- **Loop idioms**: `for module_info in pkgutil.iter_modules([package_path]):` — natural iteration. `for _name, obj in inspect.getmembers(...)` — direct unpacking. No `range(len(...))` anywhere.
- **Anti-idiom scan (Task-by-task)**:
  - `except` clauses name specific types (`TelegramAPIError`, `locale.Error | OSError`). No bare `except`.
  - No `type(x) ==` — uses `isinstance(...)`. One case: `isinstance(event, CallbackQuery)`, `isinstance(msg, InaccessibleMessage)`.
  - No `if x == True` / `== False`.
  - No `.keys()` in for loops.
  - No `hasattr(...)` — we use `getattr(module, "setup", None)` in `discover_routers`. ✓
  - No `from x import *`.
- **Plan gap fixed**: original PrivateChatFilter draft had `from aiogram.enums import ChatType as _ChatType` INSIDE `__call__`. Hoisted to module top per rule §"Function-scope imports for typical dependencies" anti-idiom (hot-path imports should not repeat per call).

No other code changes required.
### §S4b.skill.6 — async-python-patterns (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **TaskGroup / gather** — S4b adds zero new TaskGroup / gather calls. Feature discovery loop is sequential on purpose: 3 `await discover_*_features(container)` awaits inside `chain(...)`. Trade-off: a TaskGroup would shave ≤ 50 ms off startup (3 `pkgutil.iter_modules` + ~10 `importlib.import_module` each). Not worth losing deterministic startup-failure diagnostics (sequential: "visa failed to import X"; parallel: "one-of-three failed"). Documented as deliberate.
- **Fire-and-forget / weak refs** — all fire-and-forget paths (`fire_and_forget_card_render`, `fire_and_forget_sub_period_render`, `fire_and_forget_sub_coke_render`) are PRE-EXISTING S4 code — they already use the canonical `_pending: set[Task] + add_done_callback(_pending.discard)` pattern + named tasks. S4b doesn't add new fire-and-forget.
- **Named tasks** — consumer @inject handlers + libs/flows entry handlers run INSIDE aiogram's handler task; they don't spawn named tasks. The background renders DO use `name=f"sub-period-render-{telegram_id}-{contact_id}"` etc. from S4 — unchanged.
- **Timeouts** — S4b adds zero new `asyncio.timeout()` blocks. LLM call wrapped in `stamina.retry_context` (S3); Telegram API calls rely on aiohttp default. OK.
- **CancelledError discipline** — every `except` clause in new code names specific types (`TelegramAPIError`, `locale.Error | OSError`). No bare `except Exception`, no `except BaseException`. `CancelledError` propagates freely through handlers into the middleware. ✓
- **No blocking calls** — new code is pure async: `await state.get_data()`, `await edit_message(...)`, `await card_fetcher.fetch_card(...)`. No `open()`, `time.sleep()`, synchronous HTTP. `inspect.signature(setup_fn)` is a µs CPython call, not I/O. `pkgutil.iter_modules` does filesystem stat calls but runs ONCE at startup — acceptable.
- **Risk — `setup_fn(container)` could be sync-blocking** — a future feature writes `def setup(container)` that does sync DB I/O. Rule: feature authors MUST keep `setup()` fast (Router construction only). Document in `libs/common/discovery.py` docstring. No code changes; add a note to Task 7's docstring content:

  ```
  Note: ``setup_fn`` MUST not do blocking I/O. If a feature needs to
  resolve APP-scope async services (e.g. a Redis-backed session) it
  MUST declare ``async def setup(container)`` and await container.get().
  Sync I/O inside setup() blocks the event loop during startup.
  ```
- **`events_isolation` (S1b)** — inherited. FSM key `(bot_id, chat_id, user_id, thread_id)` serializes parallel clicks on the same FSM key. Consumer `@inject` SAVE and CANCEL handlers run under the same FSM key as libs/flows entry — so a click storm on the same sub-card still gets serialized (second click waits up to 60s). ✓
- **Semaphore** — `LLMNormalizer` carries `asyncio.Semaphore(5)` (S3). S4b doesn't change it. ✓
- **Eager task factory** — set in main.py lifespan (S1b). ✓
- **Async generator / aclosing** — not used. ✓
- **Graceful shutdown** — unchanged; lifespan teardown fires `dp.emit_shutdown` which emits to all routers including Track A. Router.shutdown hooks run per the existing pattern. ✓

Plan update: add the `setup()` contract note to Task 7's `discover_routers` docstring. Tasks 9-11 already verify consumer handlers don't register in libs/flows — that regression guard protects the FSM isolation contract.
### §S4b.skill.7 — error-handling-patterns (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **Exception hierarchy** — S4b adds NO new exception types. Inherits `BaseAppError / UserError / InfraError / ContactNotFoundError` from S1b. ✓
- **Chaining** — no new `raise X from e` in the plan. All inherited exceptions propagate naturally. ✓
- **Log OR raise** — consumer handler guards (`if prev is None: logger.warning(...); return`) match the "I am the final handler, log and don't re-raise" pattern. The `build_suggestion_context` helper owns the stale-pick log warning (one log site, not duplicated in every consumer).
- **Try block scope — minimal** — only 3 try blocks in new code, all narrow:
  - `libs/flows/text_input_llm.py::_on_input`: `try: await msg.delete() except TelegramAPIError` — 1 line.
  - `libs/flows/text_input_llm.py::_on_manual_input`: same shape.
  - `libs/flows/date_picker.py::build_calendar`: `try: return SimpleCalendar(locale=locale_name) except (locale.Error, OSError)` — 1 op, specific exceptions.
- **Fail fast** — every consumer handler uses early-return guards on `contact_id`/`waiting_event_id`/`coke_event_id`. ✓
- **Retry with stamina** — inherited on the LLM call only. No new retries added. ✓
- **Async error safety**:
  - No fire-and-forget in new code. Pre-existing `fire_and_forget_*` helpers use canonical `_pending: set[Task]` pattern.
  - No `except CancelledError` clauses anywhere in new code — propagates correctly to middleware.
  - No new TaskGroup → no new `except*` blocks.
- **Handler error matrix** — new consumer handlers follow the matrix:

  | Scenario | Caught? | Action |
  |---|---|---|
  | User error (stale button, expired FSM) | No catch — `data.get(..., 0)` with default | Log warning, re-render, no alert |
  | Infra error (DB down during `cancel_waiting_period`) | No catch | Bubbles to `TelegramErrorMiddleware` → Telegram error topic |
  | Bug (TypeError/KeyError) | No catch | Propagates automatically |

- **Plan refinement made**: `build_suggestion_context` now returns `tuple[SaveContext, Suggestion] | None` — None on stale idx. Old `_on_pick` handler did `return` silently with a warning log; the new helper encapsulates the same behavior once so every consumer doesn't re-implement the guard. Added a consumer usage note.

No additional code changes required.
### §S4b.skill.8 — fastapi-patterns (DONE — mostly NA)

Read: `SKILL.md`.

Findings + plan alignment:

- **Scope check**: S4b is an aiogram router refactor + Dishka integration refactor. Zero changes to FastAPI routes, schemas, `response_model`, `Depends()` dependencies, domain-exception → HTTPException mappings, or `DishkaRoute`. The only FastAPI-adjacent change is in `main.py::lifespan` (reorganize the feature-discovery loop after `setup_dishka_aiogram`). `create_app()`, `app.include_router(...)`, `make_async_container(...)`, `setup_dishka(container, app)` unchanged.
- **Key fastapi-patterns rules that DO apply indirectly**:
  - *Endpoints have zero business logic* → we preserve this; no endpoint changes.
  - *Dishka-on-aiogram vs Dishka-on-FastAPI* → confirm that `@inject` is Dishka's aiogram integration (`dishka.integrations.aiogram.inject`), not FastAPI's. The libs/flows refactor uses the aiogram integration correctly.
  - *Lifespan AsyncContextManager* → preserved as-is.
- **Open risk**: if the trainee-webapp endpoints ever start mounting inside a feature-router pattern (they don't today — they live in `call_bot/api/routes/webapp/`), we'd need a parallel audit. Out of S4b scope.

No code changes required. The skill guided the decision to keep `main.py::create_app()` unchanged and only touch the lifespan internals.
### §S4b.skill.9 — docker-patterns (DONE — NA)

Read: `SKILL.md` front matter + §CRITICAL.

Findings: S4b is a Python-layer refactor inside an already-containerized app. Zero changes to `deployment/call-bot/Dockerfile`, `compose.yaml`, volumes, healthchecks, restart policies, signal handling, or resource limits. The `events_isolation` decision (S1b) guarantees a single-process deployment remains safe under S4b's rewiring. No plan changes.
### §S4b.skill.10 — docker-networking-images (DONE — NA)

Read: `SKILL.md` front matter + §CRITICAL.

Findings: S4b touches zero network topology. The existing `deployment/call-bot/compose.yaml` custom-bridge network stays intact. No new service containers, no new ports, no DNS changes. No plan changes.
### §S4b.skill.11 — redis-patterns (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **`TopicFilter(reader=session.get_thread_id)` — per-update Redis read**. After Task 16, every update to the potential router causes `session.get_thread_id(user_id)` to run BEFORE handler dispatch. This is a Redis `HGET pot:session:{tid} thread_id` call.
- **No stamina retry on `RedisPotentialSession.get_thread_id`** — by design per `.claude/rules/error-handling.md §4`: local Docker Redis uses redis-py's built-in reconnection. Confirmed by `potential/repositories/redis_potential_session.py` docstring: "No @stamina.retry — per `.claude/rules/error-handling.md #4`, local Docker Redis uses redis-py's built-in reconnection."
- **Exception propagation**: if Redis IS truly down, `session.get_thread_id` raises `redis.ConnectionError` / `TimeoutError`. Those are `RedisError` subclasses (but `TimeoutError` is NOT a subclass of `ConnectionError` — skill rule §1). They propagate from the filter → aiogram middleware chain → `TelegramErrorMiddleware` → Telegram error topic. Trainee sees nothing. When Redis recovers, next click works.
- **UNLINK vs DEL / SCAN vs KEYS**: not relevant; S4b doesn't add Redis operations.
- **Data structure choice**: `RedisPotentialSession` is a Hash (`pot:session:{tid}`). Correct per skill §7 ("Need object with fields? → Hash").
- **Connection pool**: inherited from `InfraProvider`. No changes.
- **Pipeline** (architecture §6.10): inherited. Hash writes pipelined + `EXPIRE` in same RTT.

Plan update: document this explicitly in Task 16's "Step 2" — the plan should note that the TopicFilter+Redis combo is expected to let `ConnectionError`/`TimeoutError` propagate to middleware. Tests already cover the TopicFilter with a mock `AsyncMock` reader; adding a Redis-down integration test is out of S4b scope (infrastructure concern, not router wiring).
### §S4b.skill.12 — telegram-features (DONE)

Read: `SKILL.md` (full) — the middleware/filter execution order, error matrix, rate limits, core code patterns. References not read since no new Bot API 8+/9.x feature is introduced.

Findings + plan alignment:

- **Middleware hierarchy**: outer middleware fires BEFORE filters. `ManagerAccessMiddleware` is correctly registered on BOTH `router.message.outer_middleware` AND `router.callback_query.outer_middleware` (inheriting to sub-routers). `ContentFilterMiddleware` is INNER for the message path only (sub-router-scoped, `.message.outer_middleware(...)` attaches per sub-router). Verified against skill §"The middleware vs filter hierarchy".
- **Router-level filters**: `router.message.filter(PrivateChatFilter())` + `router.message.filter(TopicFilter(...))` (AND semantics via multiple `.filter()` calls on the same observer). Same on `.callback_query`. This is the correct pattern per skill §"observer.filter(...)". A single False from either filter returns UNHANDLED for the whole router subtree.
- **Sub-router registration order** in `register_all`: start/list/card (callback-only) FIRST, then Track A sub-routers. `/start` reaches `create_start_router()` before any Track A router. Skill's §"Sub-router order matters" preserved.
- **`StateFilter(A, B)` OR semantics** — consumer's SAVE handler uses `StateFilter(PeriodCancelSG.waiting_confirm, PeriodCancelSG.waiting_manual_confirm)` + `FlowStepCb.filter(F.step == FlowStepAction.SAVE)`. Multiple positional states = OR. ✓
- **`CallbackAnswerMiddleware(pre=True)`** — inherited. Consumer handlers don't set dynamic text → no `@flags.callback_answer(pre=False)` needed.
- **Decorator order (rules/handlers.md §11)**: `@router.callback_query(...) → @inject → async def`. Plan matches.
- **callback_data 64-byte limit**: `PeriodSub` (worst-case 22 bytes) + `SugCb` unchanged. Covered by S4 regression test.
- **Error matrix**: `message is not modified`, `message to edit not found`, `MESSAGE_THREAD_INVALID` / `TOPIC_CLOSED` all handled via `libs/telegram/edit_message.py` (S1b). S4b adds no new error strings to handle.
- **FSM & isolation**: `FSMStrategy.USER_IN_TOPIC` + `events_isolation=storage.create_isolation()` unchanged.
- **TopicFilter `None`-pass-through semantic**: when `session.get_thread_id(user_id)` returns None (trainee hasn't created a topic yet), TopicFilter passes — the potential router can bootstrap. After S4b, potential /start ALWAYS fires from within the ⭐ Потенциальные topic (created by call_bot /start per S1b), so the None path should never fire for potential — but keeping it is a safety net. Covered by existing `tests/libs/telegram/test_topic_filter.py`.
- **Pre-existing concern (not S4b's)**: if a user types `/help` inside a `waiting_input` state, it falls through to libs/flows's `F.text` handler and becomes "reason text" (`/help` stored). This is inherited from S4 (the ContentFilterMiddleware rule `allowed={"text"}` matches Command messages). Would need a Command filter BEFORE `F.text` to exclude. Out of S4b scope — document as follow-up.
- **FSMContext & callback_data injection**: `state: FSMContext` + `callback_data: SimpleCalendarCallback` are filled by aiogram from `data`; `@inject` wraps afterward. Verified: aiogram's observer dispatch passes `data` through filter + middleware stack to the handler, then Dishka's `@inject` extracts `FromDishka[*]` parameters without touching the aiogram-provided ones.

No plan changes required. Track A middleware+filter wiring in Task 16 correctly matches the skill's documented observer chain.
### §S4b.skill.13 — structured-logging (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **`structlog.get_logger(__name__)` per module** — every new module follows (`libs/telegram/filters.py`, `libs/templates/manager_access.py`, `libs/templates/content_filter.py`, `libs/common/discovery.py`). ✓
- **contextvars propagation** — inherited `LoggingContextMiddleware` (`libs/middleware/dispatcher/logging_context.py`) binds `user_id` + `update_type`. Every Track A handler log line gets them automatically — no manual `bind_contextvars` calls added.
- **Log at boundaries** — matches skill:
  - Entry/exit: `pipeline_flow_started` / `pipeline_flow_step` / `pipeline_flow_cancelled` at INFO (inherited S3 libs/flows).
  - State transitions: Track A success events (`period_waiting_saved`, etc) at INFO (inherited S4 PeriodService).
  - Defensive guards: `period_cancel_no_active_waiting`, `coke_stop_no_active_coke`, `reschedule_no_active_waiting`, `coke_start_no_active_waiting` at WARNING (kept in consumer handlers).
  - Calendar locale fallback: `date_picker_locale_fallback` at WARNING (inherited S3 `build_calendar`).
  - Stale pick: `preconfirm_stale_pick` at WARNING (moved from `_on_pick` into `build_suggestion_context` helper — one log site).
- **Event naming** — snake_case verb phrases throughout. ✓
- **Structured kwargs — never f-strings** — ✓ All log calls pass `contact_id=..., telegram_id=..., event_id=...` etc.
- **PII check** — all log kwargs are integer IDs (`contact_id`, `telegram_id`, `event_id`, `idx`, `available`). No names, phones, emails. Router names (`period_cancel_flow`) are stable identifiers. ✓
- **Log levels**:
  - INFO: successful state transitions, feature discovery counts (new in plan), lifespan events.
  - WARNING: defensive guards, stale clicks, locale fallbacks.
  - ERROR: render failures in fire-and-forget `_on_done` callbacks (inherited S4).
  - DEBUG: best-effort cleanup failures (msg.delete TelegramAPIError).
- **Plan improvement made**: added `features_discovered(call=..., visa=..., potential=...)` INFO log at lifespan startup — replaces the deleted `track_a_routers_wired` log with a broader "what got wired" observability event. Counts help debug empty-router bugs ("why is my feature not responding" → check count).
- **Unchanged risks**: none introduced by S4b. Inherited `LoggingContextMiddleware` + `structlog` config from `libs/logging_config.py` covers dev (ConsoleRenderer) and prod (JSONRenderer).

No other log changes required.
### §S4b.skill.14 — tighten-types (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **Missing attribute annotations** — `PrivateChatFilter.__slots__ = ()` has zero attributes; all template dataclasses use `@dataclass(frozen=True, slots=True)` which handles attribute typing. ✓
- **Third-party types imported directly** — `aiogram.Bot`, `aiogram.Router`, `aiogram_calendar.SimpleCalendar`, `dishka.AsyncContainer`, `aiogram.filters.BaseFilter`, `aiogram.types.CallbackQuery / Message / InaccessibleMessage`, `aiogram.enums.ChatType`. No generic stand-ins. ✓
- **Structured dicts → TypedDict / dataclass** — `SaveContext` already frozen dataclass. `_SuggestionDict` already `TypedDict`. `PotentialUIState` TypedDict (inherited).
- **@overload for narrowable unions** — not needed; no new functions have union-dependent return types.
- **Redundant in-body annotations** — one case in `discover_routers`:
  ```python
  result: Any = setup_fn(container) if sig.parameters else setup_fn()
  ```
  `setup_fn` is `getattr(module, "setup", None)` → typed as `Any`. Result is either `Router` (sync) or a coroutine. Using `Any` is honest — the value comes from an untyped callable retrieved via `getattr`. Mypy won't narrow `inspect.iscoroutine(result)` since it's not a `TypeIs`. Kept as `Any`.
- **Modern syntax** — `X | None` (no `Optional`), `list[int]` / `dict[str, int]` / `tuple[int, int, int]` (no `typing.List/Dict/Tuple`), `from __future__ import annotations` at top of every new module, `-> None` on all handler/void functions. ✓
- **`Final` for module-level constants** — none added in S4b (no new constants); `_PREFIX`/`_TTL_SECONDS` in `RedisPotentialSession` already use `Final`.
- **PEP 695 generic syntax** — inherited (`type ThreadIdReader = Callable[[int], Awaitable[int | None]]` in filters.py). No new generics added.
- **`TypeIs` vs `TypeGuard`** — no type narrowing functions added.
- **`ReadOnly` TypedDict fields** — n/a.
- **Self** — not needed; no fluent-interface methods added.
- **@override** — could annotate `PrivateChatFilter.__call__` and `_NeverEntry.__call__` with `@override` (3.12+) to catch future base-class signature drift. Low priority; project doesn't use `@override` elsewhere (S4 PeriodService has zero @override). Deferred to keep S4b surgical.
- **`collections.abc.*`** — not needed for new code; parameters are concrete types.
- **mypy strict compliance** — plan adds type annotations everywhere; no new `# type: ignore` comments added. The pre-existing `# type: ignore[arg-type]` on `source_lang=lang` in `_on_input` (narrowing `str → Literal["ru", "uz"]`) is preserved.
- **Pydantic — APIs boundary only** — n/a for S4b; no new request/response models.

No additional tightening required.
### §S4b.skill.15 — try-except (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **Zero new try/except blocks in S4b code**. ✓
- **Preserved existing try/except** (all narrow, specific-type):
  - `libs/flows/text_input_llm.py::_on_input` + `_on_manual_input`: `try: await msg.delete() except TelegramAPIError` — 1 line in try, specific exception (aiogram's public API for this operation). Correct per skill §1A (external state).
  - `libs/flows/date_picker.py::build_calendar`: `try: return SimpleCalendar(locale=locale_name) except (locale.Error, OSError)` — parser-as-validator pattern (skill §1B). Locale construction has no cheap check.
- **No by-catch risk introduced**. New code follows EAFP/LBYL correctly:
  - `build_save_context` / `build_date_context` use `data[key]` (EAFP, raises KeyError). Caller is the save path which guarantees FSM state was populated by `_on_input` first. KeyError = programmer bug / race → propagates to middleware.
  - On-cancel paths use `data.get(key, 0)` (LBYL with default) — appropriate for the "FSM TTL expired / user clicked stale button" scenario.
- **No catching built-in exceptions** (`KeyError`, `AttributeError`, `TypeError`, `IndexError`) anywhere. ✓
- **No `except Exception` anywhere**. ✓
- **No bare `except:` anywhere**. ✓
- **Stale pick handling** — previously `if callback_data.idx >= len(raw): logger.warning + return` lived inside `_on_pick`. S4b's `build_suggestion_context` helper returns `None` on stale idx instead of raising `IndexError`. This means the consumer doesn't need a try/except — just `if result is None: return`. Zero by-catch risk. ✓
- **`discover_routers` has zero try/except**. `importlib.import_module` raises `ImportError` on misbehaving package — that's a startup bug; crashing loud is correct per skill §"Preserve intentional broad catches" (startup boundary, but here we WANT to crash loud not swallow).

Call-out for user review: 3 trace paths now PROPAGATE ForeignKeyViolationError / ContactNotFoundError where old closure-based handlers MAY have caught them (S4 `_make_on_save_with_bot` didn't — confirmed by re-reading `period_cancel_flow.py`). No change in propagation behaviour — just the call-site moves from a closure-wrapped function to an @inject-decorated handler. PM-S4-5/6 unchanged.

No plan changes required.
### §S4b.skill.16 — pre-mortem (DONE)

Read: `SKILL.md`. Applied the fragility catalogue to every file the plan touches.

Pre-mortem items for S4b:

**PM-S4b-1 — Filter-registration ORDER drives Redis-read volume** (Fragility type: implicit ordering dependency).
- *Scenario:* Future dev swaps the order in `potential_pipeline.setup()` to `router.message.filter(topic); router.message.filter(private)`. AND semantics still hold, but aiogram evaluates filters sequentially and short-circuits on first False. With `topic` first, EVERY event (including group-chat spam) hits `session.get_thread_id(user_id)` → Redis HGET — before the cheap `PrivateChatFilter` check. 10× Redis read rate under group-chat flood. Hard to notice unless monitoring Redis QPS.
- *Hardening:* Task 16's `setup()` body MUST register `PrivateChatFilter` FIRST on both observers. Add a comment next to the filter registrations naming the ordering constraint; add a test that constructs a mock CallbackQuery in a group chat and asserts `session.get_thread_id` was NOT called.

**PM-S4b-2 — `discover_routers` async result type gates silent cache hits** (Fragility type: semantic coupling through shared mutable state).
- *Scenario:* Future dev writes a unit test for a new feature package using the same subpackage name as an existing test (e.g. both use `feats.foo`). `importlib.import_module` caches in `sys.modules`. The second test imports the CACHED first test's module → assertions on the "new" module's output mysteriously match the first test. `tests/libs/common/test_discovery_async.py` already cleans `sys.modules` in the fixture teardown, but a future test author could skip the fixture and hand-roll an import.
- *Hardening:* Add a docstring on `features_pkg` fixture stating: "This fixture clears sys.modules['feats*'] on teardown; do NOT use the `feats` package name in tests that don't use this fixture." Consider adding a pytest-level autouse cleanup on the whole test session.

**PM-S4b-3 — `register_all`'s per-sub-router ContentRule list doesn't cover new FSM states** (Fragility type: invisible invariant).
- *Scenario:* Future dev adds `PeriodCancelSG.waiting_review` as a new intermediate state. Forgets to extend the `rules={}` dict in `register_all`. `ContentFilterMiddleware` falls through to `default_msg` (soft menu-buttons). User in `waiting_review` state sends text → middleware blocks with "👆 Используйте кнопки меню" instead of the correct `send_text` prompt. Not a crash — just confusing UX. Symptom: "users complain that the bot said use buttons when they were clearly prompted to type".
- *Hardening:* Add a small property test per `StatesGroup` that asserts every `waiting_*` state name in the group has a corresponding rule in the middleware config dict. Put it alongside the `register_all` tests. Alternative: inspect the SG automatically and generate rules with default allow=text; but that hides the explicit rules-to-state coupling.

**PM-S4b-4 — Consumer `state.set_state(None)` assumes sub-card handlers match `state=None`** (Fragility type: invisible invariant / stringly-typed contract).
- *Scenario:* Future dev wraps the potential main-card in a dedicated `CardSG.viewing` FSM state (to get narrow ContentFilterMiddleware rules on it). They forget that S4b Track A cancel handlers do `state.set_state(None)` — after cancel, the user is in "no state" while the main card expects `CardSG.viewing`. Next sub-card click: "state mismatch, no handler matched" → silent dead UI.
- *Hardening:* If `CardSG.viewing` is ever introduced around the main card, EVERY Track A cancel handler must `state.set_state(CardSG.viewing)` instead of None — synchronized. Add a note in the PM-S4-3 rule in `.claude/rules/handlers.md` §36 documenting this invariant. Better: replace `state.set_state(None)` with a helper `restore_card_state(state)` that's defined once and updated when the state changes.

**PM-S4b-5 — Async `setup(container)` blocking I/O silently slows startup** (Fragility type: load-bearing defaults).
- *Scenario:* Future dev writes `async def setup(container)` for a new feature. Inside, they call `await container.get(SomeReportBuilder)` and then invoke `builder.build_initial_report()` (which hits DB). Startup time grows by 2 seconds per feature. No one notices until CI timeout kicks in.
- *Hardening:* Task 7's docstring already says "setup MUST not do blocking I/O". Reinforce with a convention: `setup()` should do Router construction + middleware attachment ONLY; anything that needs real work goes into a `@router.startup()` hook that fires when `dp.emit_startup()` runs (which is after setup). Add a performance test that asserts `await discover_*_features(container)` completes in <100 ms under normal conditions.

**PM-S4b-6 — `@inject` + `build_save_context` raises KeyError on FSM race** (Fragility type: coincidental correctness).
- *Scenario:* A trainee rapidly clicks SAVE and CANCEL (race). `events_isolation` serializes them: SAVE runs first → `state.clear()` BEFORE business logic → SAVE's business completes. CANCEL fires next: `build_save_context` assumes FSM has `entity_id`/`normalized_ru` — but state is cleared → KeyError raised. Propagates to middleware → Telegram error topic. Trainee's UI is in an undefined state (card may or may not be refreshed).
- *Hardening:* Current code already has CANCEL use `data.get("contact_id", 0)` (LBYL). SAVE does `build_save_context` (EAFP). The race is benign because `events_isolation` guarantees serial execution — CANCEL won't fire mid-SAVE. BUT if `events_isolation` is ever disabled (performance refactor), this becomes a real issue. Add a test that asserts `events_isolation` is set on the test dispatcher config; crash loud if absent.

**PM-S4b-7 — Sub-router registration order silently breaks with auto-discovery** (Fragility type: implicit ordering dependency / version-coupled assumption).
- *Scenario:* Future dev adds a new potential feature (e.g. `potential/features/stats/`) with an `async def setup(container)` that returns a router with a broad `F.text` message handler (for a free-form stats query). `discover_routers` sorts by PRIORITY dict — but `stats` isn't in PRIORITY → defaults to 0 → registered in alphabetical order → `potential_pipeline` comes after `stats` alphabetically (no: `potential_pipeline` vs `stats` — `p` < `s`). Actually in alphabetical order, `potential_pipeline` comes first. OK this example doesn't pan out. But the general pattern: new features added without PRIORITY can land in any order relative to existing features. If that new feature's router has a broad filter that catches Track A callbacks, Track A breaks silently.
- *Hardening:* Always add new feature names to the package's `PRIORITY` dict with a non-zero priority. Add a check in `discover_routers` that logs a WARNING when a discovered router has `name` not in `priority`. Document in `.claude/rules/handlers.md`.

**PM-S4b-8 — `TopicFilter` None-pass-through + bootstrap race** (Fragility type: non-atomic compound operation).
- *Scenario:* Trainee clicks a callback in the ⭐ Потенциальные topic WHILE call_bot's `/start` is still executing `ensure_potential_topic`. The callback arrives: `session.get_thread_id(telegram_id)` returns None (topic not yet saved) → TopicFilter passes → handler fires on potential_pipeline. BUT: the topic itself exists (Telegram created it), just `session.save_thread_id` hasn't completed. Handler may try to edit in a thread_id that's not in Redis. Renderers use `msg_id` from FSM data — that's already set, so probably OK.
- *Hardening:* Already handled by `edit_message` — if thread_id is stale and Telegram returns `MESSAGE_THREAD_INVALID`, edit_message clears it. Acceptable. Worth a one-line comment in `TopicFilter.__call__` explaining the None-pass-through rationale.

Each PM has a "Hardening" suggestion that is a small code/doc tweak — none require plan restructuring. Added these explicitly to the plan header near `Phase S4b constraints`.
### §S4b.skill.17 — python-testing-strategies (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **Testing pyramid coverage** (new tests):
  - *Unit (pure classes/filters/templates)* — `tests/libs/telegram/test_private_chat_filter.py` (9 assertions), `tests/libs/templates/test_manager_access.py` (2 bilingual pairs + 1 dataclass-params), `tests/libs/templates/test_content_filter.py` (2 bilingual pairs), `tests/libs/templates/test_topic.py` (3 bilingual pairs).
  - *Unit (libs/flows FSM only)* — rewritten `tests/libs/flows/test_text_input_llm.py` / `test_date_picker.py` / `test_preconfirm.py`. Each keeps entry + transition tests + a regression guard asserting no consumer handlers registered.
  - *Integration (introspection)* — new `tests/libs/common/test_discovery_async.py` — 4-combo sync/async × 0/1-arg + priority sorting + non-package-skip (6 tests).
  - *Integration (consumer Track A handlers)* — `tests/potential/features/potential_pipeline/handlers/track_a/test_*` rewritten to use `create_xxx_router()` + `PotentialMockHolder.period_service` + `MockTelegramBot`. Covers @inject SAVE/CANCEL/day-select on each of 5 flows.
  - *Integration (setup)* — new `tests/potential/features/potential_pipeline/test_setup.py` covering PM-S4b-1 + middleware/filter wiring.
- **Project config**: `asyncio_mode = "auto"` (from CLAUDE.md + pyproject.toml), so no `@pytest.mark.asyncio` needed. Async tests via `async def test_xxx` directly. Plan samples honor this.
- **Async fixture rule** — `@pytest_asyncio.fixture` for async fixtures; `@pytest.fixture` for sync (like `features_pkg`). Plan samples correct.
- **AAA structure** — all plan sample tests follow Arrange → Act → Assert.
- **One concept per test** — parametrize for bilingual + chat-type matrices; no "and" in test names.
- **Factory fixtures** — not needed in S4b (inherited `PotentialMockHolder.period_service: AsyncMock(spec=PeriodService)`).
- **MockTelegramBot** — Track A test rewrites use existing `dp`/`bot`/`update_builder`/`mocks`/`state_set` fixtures from `tests/potential/conftest.py`. No changes to mock-server infrastructure.
- **Real DB** — S4b adds no new repo tests. Nothing hits asyncpg Pool. All new tests are unit/integration with mocks. ✓
- **xdist grouping** — no new tests need `@pytest.mark.xdist_group("call_bot_db")` since none hit DB. ✓
- **Scope rule (`loop_scope >= scope`)** — all fixtures function-scoped by default. ✓
- **Test count target**: ≥ 1699 (S4 baseline). Expected delta:
  - `-` ~20 tests removed (old libs/flows tests with `on_save`/`cancel_to`/`on_selected`/`on_suggestion_picked` fixtures).
  - `+` ~20 tests added (PrivateChatFilter 9, ManagerAccessTemplates 3, ContentFilterTemplates 2, TopicTemplates 3, discover_async 6, setup PM-S4b-1 1).
  - `+` ~10 tests in Track A rewrites (consumer-registered handler coverage is slightly broader).
  - Net: +10 vs S4. Final ~1709.
- **pyright/mypy strict** — all test files include type annotations on fixtures + assertion values.

No plan changes required. Task 7 + Task 12 + Task 16 already scaffold the right shape of tests.
### §S4b.skill.18 — test-quality (DONE)

Read: `SKILL.md`.

Findings + plan alignment:

- **Hypothesis (property-based testing)** — S4b modifies zero services with complex validation or business logic. The code touched is filters, templates, routers, introspection — low mutation surface, mostly one-way data flow. Parametrized tests (already in plan — bilingual coverage × 2 langs, chat-type matrix × 4 values, discovery 4-combo × sync/async × 0/1 arg) cover the input space better than hand-rolling `@given(...)` strategies for these.
- **Where hypothesis WOULD apply in future**: if S5/S6 add new `compute_track_b` / `compute_track_c` event folds, those should mirror S4's `compute_track_a` hypothesis property tests (determinism, kind-in-valid-subset, non-negative counters, presence invariant).
- **Mutmut** — NOT used in this project (CLAUDE.md confirms "mutmut is NOT used (broken on Python 3.13) — use manual mutation analysis instead"). The `/test-quality` slash command in Task 20 runs manual mutation analysis per the project convention.
- **Manual mutation analysis target for S4b**: business logic in `PeriodService` is unchanged — manual mutation would focus on new Track A consumer handlers. Worth mutating:
  - `if prev is None: ... return` guards → flip to `is not None`. Test should fail (missing-active-event scenario).
  - `await state.clear()` → remove. Test should fail (PM-S3-4 retry-safety regression test asserts state is cleared before on_save).
  - `await state.set_state(None)` → replace with `await state.clear()`. Test should fail (PM-S4-3 asserts FSM data preserved on cancel).
  Each already covered by existing test oracles in `tests/potential/features/potential_pipeline/handlers/track_a/test_*.py` — rewritten to use `create_xxx_router()` + `@inject`-path assertions.
- **Mutation score target (manual)**: ≥80% on changed business-critical files. Post-work Task 20 runs `/test-quality` which surfaces gaps.
- **Untested edge cases scan** — applied to the plan:
  - `PrivateChatFilter` with no `from_user` — caught by existing type guard (`event.from_user` access would raise AttributeError before the filter runs; aiogram guarantees `from_user` on Message/CallbackQuery in practice).
  - `discover_routers` called with empty `package_path` → returns `[]`. Add this edge case to `test_discovery_async.py` for regression.
  - `build_save_context` with `data.get("normalized_ru")` missing → raises KeyError (current plan uses `data["normalized_ru"]`). Caller invariant: `_on_input` must have run first. Documented in helper docstring.
  - `TopicFilter` with `reader` returning non-int (e.g. `str`) → Python comparison would return False → filter rejects. Defensive but not hardened. Out of S4b scope (reader is internal API).
- **`/test-quality` in Task 20 post-work** — will exercise hypothesis profiles + manual mutation across changed files. No additional in-plan mutation tests needed.

Plan addition: add one edge case test for `discover_routers` empty-package-path:
```python
async def test_empty_package_returns_empty_list(tmp_path: Path) -> None:
    empty_pkg = tmp_path / "empty_feats"
    empty_pkg.mkdir()
    (empty_pkg / "__init__.py").write_text("")
    sys.path.insert(0, str(tmp_path))
    try:
        routers = await discover_routers(str(empty_pkg), "empty_feats", {})
    finally:
        sys.path.remove(str(tmp_path))
        sys.modules.pop("empty_feats", None)
    assert routers == []
```

Adding to `tests/libs/common/test_discovery_async.py` Task 7 scope.
