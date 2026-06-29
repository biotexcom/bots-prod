# Trainee UI bugfixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix four trainee/потенциальные UI bugs — (1) 💎/❓ tabs must stay red while an Обзвон card or add-contact flow is open; (2) LLM/QA replies under the global HTML parse_mode crash on `<`/`&`; (3) the normalizer persists the «Подтверждаешь?» confirmation suffix into stored data; (4) the «Другое» / flight-reschedule calendar screen drops the normalized reason text.

**Architecture:** Each bug is fixed by a small, focused change behind an existing abstraction — a new `MainMessageService.sync_obzvon_anchor` single-source-of-truth (bug #1), a new `libs/telegram/send_llm_text` helper that degrades HTML→plain (bug #2), a prompt edit + UI-rendered confirm line + defensive `strip_confirm_line` (bug #3), and a standalone-override fallback in `build_flow_screen_text` + two `track_context=` call fixes (bug #4). No new tables, migrations, routes, or schemas. Display/prompt-only.

**Tech Stack:** Python 3.13, aiogram 3.27, Dishka DI, asyncpg, Redis, structlog, pytest-asyncio (strict, xdist), stamina.

---

## Read before executing — audit trail (MANDATORY per `.claude/rules/development-plan.md`)

Skills READ IN MAIN CONTEXT during planning (one-line why each):
- `python-testing-strategies` — every bug ships unit + handler-integration tests; needed `AsyncMock(spec=...)`, factory-fixture, and "mock at the boundary" patterns used below.
- `error-handling-patterns` — bug #2's `send_llm_text` must re-raise non-parse `TelegramBadRequest` (log-OR-raise, narrow except, `raise`); bug #1's webhook sync goes INSIDE the existing `try` so a failure logs once.
- `structured-logging` — bug #2 emits `llm_html_parse_fallback` at INFO; confirm event naming (snake_case), kwargs not f-strings, no secrets.
- `async-python-patterns` — bug #1 webhook keeps its `stamina.retry_context` + fire-and-forget renders; confirmed no new unsupervised `create_task`.
- `telegram-features` — confirms `"can't parse entities"` is a BUG-class 400 whose fix is "escape input or disable parse_mode", and `MESSAGE_TOO_LONG` is a DISTINCT error string (so bug #2's substring guard correctly re-raises "too long"); `send_message_draft` accepts `parse_mode` (9.3/9.5).

Skills SKIPPED (one-line proof each):
- `postgres-patterns` — File Map has no migration/SQL/repository change; all four bugs are display/prompt-only.
- `fastapi-patterns` — `api/routes/webapp/contact.py` change only swaps one service call (`set_anchor_block`→`sync_obzvon_anchor`); no new endpoint/response_model/validator/auth.
- `python-design-patterns` — `send_llm_text` is a free function; `sync_obzvon_anchor` is a method on the existing `MainMessageService`; no new class hierarchy/abstraction.
- `python-layered-architecture` — `send_llm_text` lands in existing `libs/telegram/` beside `edit_message.py`; no new layer, no import-direction change (`libs/` stays a leaf).
- `python-idioms` — edits are keyword-arg additions + one anchored regex; no anti-pattern refactor.
- `python-performance` — design's bottleneck analysis shows 0 extra Telegram/DB calls; no hot-loop / data-structure change.
- `redis-patterns` — reuses existing session getters (`get_current_contact_id`/`get_adding_contact`); no new key or data structure.
- `mock-telegram-server` — no new `bot.<method>` and no new update-type registration; `send_message`/`send_message_draft`/`edit_message_reply_markup` are already used in prod & served by the mock; `parse_mode=None` is a parameter, not a method.
- `test-quality` — drift-locks + parametrized edge tables are specified inline; hypothesis/mutation analysis is the separate post-work `/test-quality` step.

Authoritative spec: `docs/plans/2026-06-01-trainee-ui-bugfixes-design.md`. Line numbers there are anchors as of 2026-06-01; this plan re-verified every "before" against current code while writing it. A `...` in a snippet means "keep surrounding code unchanged".

---

## File Map

Bug #1 — Обзвон red-block single source of truth:
- Modify `libs/templates/main_keyboard.py` — add typed `LOCKED_TABS` const.
- Modify `call_bot/services/main_message_service.py` — add `sync_obzvon_anchor`; add `blocked_tabs` param to `render_main`.
- Modify `call_bot/features/trainee/handlers/card.py` — `handle_on_contact` routes through helper.
- Modify `call_bot/features/trainee/handlers/batch.py` — `handle_on_back` routes through helper.
- Modify `call_bot/features/trainee/handlers/add_contact.py` — `handle_on_add_contact` + `handle_on_cancel_add` route through helper.
- Modify `call_bot/api/routes/webapp/contact.py` — `_close_add_contact_block` routes through helper.
- Modify `call_bot/services/tab_render_coordinator.py` — obzvon switch-back derives `blocked_tabs`.
- Modify `call_bot/services/webhook_card_renderer.py` + `call_bot/providers/webhook_card_renderer.py` — inject `MainMessageService`, sync after a successful webhook render.
- Tests: `tests/call_bot/services/test_main_message_service.py`, `tests/call_bot/features/trainee/test_card_handlers.py`, `tests/call_bot/features/trainee/handlers/test_add_contact_block.py`, `tests/call_bot/api/webapp/test_contact.py`, `tests/call_bot/services/test_tab_render_coordinator.py`, `tests/call_bot/services/test_webhook_card_renderer.py`.

Bug #2 — safe LLM/assistant send:
- Create `libs/telegram/llm_message.py` — `send_llm_text`.
- Modify `qa/features/qa_assistant/handlers/handler.py` — route through `send_llm_text`.
- Modify `libs/services/claude_streaming.py` — `parse_mode=None` on the 4 `send_message_draft` calls.
- Tests: `tests/libs/telegram/test_llm_message.py` (new), `tests/qa/features/qa_assistant/handlers/test_handler.py`, `tests/libs/services/test_claude_streaming.py`.

Bug #3 — normalizer no confirmation suffix:
- Modify `potential-normalizer/CLAUDE.md`, `potential-normalizer/.claude/rules/potential-normalizer-formatting.md`, `potential-normalizer/.claude/rules/potential-normalizer-examples.md` (the normalizer FEATURE prompt — its own dir + `.git`; NOT the governance files the phase rules forbid).
- Modify `libs/templates/flows.py` — add `FlowPrompts.confirm_question`.
- Modify `libs/flows/text_input_cli.py` — add `strip_confirm_line` + `_CONFIRM_RE`; converge the send line with bug #2 (`send_llm_text` + `display_text`/`normalized`).
- Tests: `tests/libs/templates/test_flows.py`, `tests/libs/flows/test_text_input_cli.py`, plus a prompt drift-lock test (new) `tests/potential/test_normalizer_prompt_no_confirm_line.py`.

Bug #4 — normalized text above the calendar:
- Modify `potential/features/potential_pipeline/render/flow_screen.py` — standalone-override fallback in `build_flow_screen_text`.
- Modify `potential/features/potential_pipeline/handlers/track_c/other_text_flow.py` — `track_context="other"` (2 spots).
- Modify `potential/features/potential_pipeline/handlers/track_d/flight_reschedule_flow.py` — `track_context="flight"` (2 spots).
- Tests: `tests/potential/features/potential_pipeline/render/test_flow_screen.py`, plus a drift-lock test (new) `tests/potential/features/potential_pipeline/test_show_stage2_calendar_track_context_drift.py`.

Spec-sync (final task): `docs/call/` (bug #1), `docs/potential/` + `docs/qa/` (bugs #2–#4).

---

## Cross-bug coordination (MUST honor)

Bug #2 §2 and Bug #3 §5 both touch the SAME `bot.send_message(...)` call at `libs/flows/text_input_cli.py:205-210`. To avoid two independent diffs on one line:
- Bug #2 creates the `send_llm_text` helper (Task 2.1) but does NOT edit `text_input_cli.py`.
- Bug #3 (Task 3.4) performs the SINGLE converged edit of `text_input_cli._normalization_task`, producing the final line `final_msg = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)` and storing the pure `normalized`. Bug #3 Task 3.4 also carries the bug #2 "review delivered when text contains `<`" test.

Recommended execution order: Bug #1 → Bug #2 (Tasks 2.1–2.3) → Bug #3 (Tasks 3.1–3.4) → Bug #4 → Spec-sync.

Test scope for every "run tests" step: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/` unless a narrower path is given. Commit after each task.

---

# Bug #1 — 💎/❓ tabs stay red while an Обзвон card / add-contact flow is open

### Task 1.1: Typed `LOCKED_TABS` constant

**Files:**
- Modify: `libs/templates/main_keyboard.py`

- [ ] **Step 1: Add the constant** after `ALL_TAB_LABELS` (the `ActiveTab` type and `Final` are already imported at lines 14, 25).

In `libs/templates/main_keyboard.py`, immediately after the line `ALL_TAB_LABELS: Final[frozenset[str]] = OBZVON_LABELS | POTENTIAL_LABELS | QA_LABELS` add:

```python
# Bug #1: the two tabs painted red while the Обзвон surface is locked
# (a contact card is open OR the add-contact flow is in progress).
LOCKED_TABS: Final[frozenset[ActiveTab]] = frozenset({"potential", "qa"})
```

- [ ] **Step 2: Verify import** — run mypy on the file to confirm no typing error.

Run: `uv run mypy libs/templates/main_keyboard.py`
Expected: no new errors (the const is `frozenset[ActiveTab]`, consumed by helpers in later tasks).

- [ ] **Step 3: Commit**

```bash
git add libs/templates/main_keyboard.py
git commit -m "feat(call): add typed LOCKED_TABS constant for Обзвон red-block (bug #1)"
```

### Task 1.2: `sync_obzvon_anchor` helper + `render_main` blocked_tabs passthrough

**Files:**
- Modify: `call_bot/services/main_message_service.py`
- Test: `tests/call_bot/services/test_main_message_service.py`

- [ ] **Step 1: Write the failing tests.** Append to `tests/call_bot/services/test_main_message_service.py` (the `session_mock`/`bot_mock` fixtures already exist; `AsyncMock(spec=RedisTraineeSession)` auto-creates `get_current_contact_id`/`get_adding_contact`).

```python
# ---------- sync_obzvon_anchor (Bug #1) ----------


async def test_sync_obzvon_anchor_card_open_blocks_red(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_active_tab = AM(return_value="obzvon")
    session_mock.get_current_contact_id = AM(return_value=42)
    session_mock.get_adding_contact = AM(return_value=False)
    svc = MainMessageService(session_mock, bot_mock)
    svc.set_anchor_block = AM()  # delegate is tested separately

    await svc.sync_obzvon_anchor(99)

    svc.set_anchor_block.assert_awaited_once_with(
        99, blocked_tabs=frozenset({"potential", "qa"})
    )


async def test_sync_obzvon_anchor_adding_contact_blocks_red(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_active_tab = AM(return_value="obzvon")
    session_mock.get_current_contact_id = AM(return_value=None)
    session_mock.get_adding_contact = AM(return_value=True)
    svc = MainMessageService(session_mock, bot_mock)
    svc.set_anchor_block = AM()

    await svc.sync_obzvon_anchor(99)

    svc.set_anchor_block.assert_awaited_once_with(
        99, blocked_tabs=frozenset({"potential", "qa"})
    )


async def test_sync_obzvon_anchor_both_clear_goes_blue(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_active_tab = AM(return_value="obzvon")
    session_mock.get_current_contact_id = AM(return_value=None)
    session_mock.get_adding_contact = AM(return_value=False)
    svc = MainMessageService(session_mock, bot_mock)
    svc.set_anchor_block = AM()

    await svc.sync_obzvon_anchor(99)

    svc.set_anchor_block.assert_awaited_once_with(99, blocked_tabs=frozenset())


async def test_sync_obzvon_anchor_off_tab_is_noop(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_active_tab = AM(return_value="potential")
    svc = MainMessageService(session_mock, bot_mock)
    svc.set_anchor_block = AM()

    await svc.sync_obzvon_anchor(99)

    svc.set_anchor_block.assert_not_awaited()


async def test_render_main_passes_blocked_tabs_to_anchor_on_flip(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    from unittest.mock import AsyncMock as AM

    session_mock.get_active_tab = AM(return_value="obzvon")
    svc = MainMessageService(session_mock, bot_mock)
    svc.update_anchor_tab = AM()

    await svc.render_main(
        99,
        active_tab="potential",
        main_msg_id=4242,
        content_text="x",
        content_kb=None,
        blocked_tabs=frozenset({"obzvon"}),
    )

    svc.update_anchor_tab.assert_awaited_once_with(
        99, active_tab="potential", blocked_tabs=frozenset({"obzvon"})
    )
```

- [ ] **Step 2: Run them to confirm they fail.**

Run: `uv run pytest tests/call_bot/services/test_main_message_service.py -k "sync_obzvon_anchor or passes_blocked_tabs" -v`
Expected: FAIL — `AttributeError: ... has no attribute 'sync_obzvon_anchor'` and `render_main() got an unexpected keyword argument 'blocked_tabs'`.

- [ ] **Step 3: Implement.** In `call_bot/services/main_message_service.py`:

(a) Extend the existing import at line 32 from
```python
from libs.templates.main_keyboard import ActiveTab, build_tab_row
```
to
```python
from libs.templates.main_keyboard import ActiveTab, LOCKED_TABS, build_tab_row
```

(b) Add the `blocked_tabs` parameter to `render_main` (signature now ends with the new kwarg):
```python
    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
        blocked_tabs: frozenset[ActiveTab] = frozenset(),
    ) -> None:
```
and forward it at the `update_anchor_tab` call inside `render_main` (the tab-flip branch):
```python
        # Tab flipped — also update the anchor (and persist active_tab inside).
        await self.update_anchor_tab(
            telegram_id, active_tab=active_tab, blocked_tabs=blocked_tabs
        )
```

(c) Add `sync_obzvon_anchor` at the end of the class, after `set_anchor_block`:
```python
    async def sync_obzvon_anchor(self, telegram_id: int) -> None:
        """Bug #1: the 💎/❓ tabs stay red the whole time the Обзвон surface is
        locked (a contact card is open OR the add-contact flow is in progress)
        and flip to blue only when the trainee returns to the list.

        Single source of truth for the Обзвон red-block. Off the Обзвон tab this
        is a no-op (blocked-tab colours apply only to that surface).
        """
        if await self._session.get_active_tab(telegram_id) != "obzvon":
            return
        current = await self._session.get_current_contact_id(telegram_id)
        adding = await self._session.get_adding_contact(telegram_id)
        blocked = LOCKED_TABS if (current is not None or adding) else frozenset()
        await self.set_anchor_block(telegram_id, blocked_tabs=blocked)
```

- [ ] **Step 4: Run the new tests to confirm they pass, plus the existing suite for this file.**

Run: `uv run pytest tests/call_bot/services/test_main_message_service.py -v`
Expected: PASS (all, including pre-existing tests).

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/main_message_service.py tests/call_bot/services/test_main_message_service.py
git commit -m "feat(call): sync_obzvon_anchor + render_main blocked_tabs passthrough (bug #1)"
```

### Task 1.3: Route card / back / add-contact / webapp through the helper

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`, `call_bot/features/trainee/handlers/batch.py`, `call_bot/features/trainee/handlers/add_contact.py`, `call_bot/api/routes/webapp/contact.py`
- Test: `tests/call_bot/features/trainee/test_card_handlers.py`, `tests/call_bot/features/trainee/handlers/test_add_contact_block.py`, `tests/call_bot/api/webapp/test_contact.py`

- [ ] **Step 1: Update the existing tests to assert the new contract (they will fail first).**

In `tests/call_bot/features/trainee/test_card_handlers.py`, replace the body assertion of `test_paints_tabs_red_on_card_open` — change
```python
        main_msg.set_anchor_block.assert_awaited_once_with(
            100, blocked_tabs=frozenset({"potential", "qa"})
        )
```
to
```python
        main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)
```
and in `test_no_block_on_not_found` change
```python
        main_msg.set_anchor_block.assert_not_awaited()
```
to
```python
        main_msg.sync_obzvon_anchor.assert_not_awaited()
```

In `tests/call_bot/features/trainee/handlers/test_add_contact_block.py`, replace the three `set_anchor_block` assertions:
- `test_entry_sets_flag_and_blocks_tabs`: change
```python
    main_msg.set_anchor_block.assert_awaited_once_with(
        100, blocked_tabs=frozenset({"potential", "qa"})
    )
```
to
```python
    main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)
```
- `test_cancel_clears_flag_and_resets_block` and `test_cancel_resets_block_even_when_no_batch`: change each
```python
    main_msg.set_anchor_block.assert_awaited_once_with(100, blocked_tabs=frozenset())
```
to
```python
    main_msg.sync_obzvon_anchor.assert_awaited_once_with(100)
```

In `tests/call_bot/api/webapp/test_contact.py`, in `test_create_clears_block_and_resets_tabs` change
```python
        main_msg.set_anchor_block.assert_awaited_once_with(
            111222, blocked_tabs=frozenset()
        )
```
to
```python
        main_msg.sync_obzvon_anchor.assert_awaited_once_with(111222)
```

- [ ] **Step 2: Run them to confirm they fail.**

Run: `uv run pytest tests/call_bot/features/trainee/test_card_handlers.py tests/call_bot/features/trainee/handlers/test_add_contact_block.py tests/call_bot/api/webapp/test_contact.py -v`
Expected: FAIL — the handlers still call `set_anchor_block`, so `sync_obzvon_anchor` was not awaited.

- [ ] **Step 3: Implement the four handler edits.**

`call_bot/features/trainee/handlers/card.py` `handle_on_contact` — replace the explicit block (currently lines 53-55 + the existing log line stays):
```python
    await trainee_session.save_current_contact_id(telegram_id, contact_id)
    fire_and_forget_render(bot, telegram_id, data, webapp_url=settings.call.webapp_url)
    await main_msg.sync_obzvon_anchor(telegram_id)  # card open → red
    logger.info(
        "obzvon_card_opened_blocked", telegram_id=telegram_id, contact_id=contact_id
    )
```

`call_bot/features/trainee/handlers/batch.py` `handle_on_back` — replace line 45:
```python
    await trainee_session.save_current_contact_id(telegram_id, None)
    await main_msg.sync_obzvon_anchor(telegram_id)  # card closed → blue
```

`call_bot/features/trainee/handlers/add_contact.py`:
- `handle_on_add_contact` — replace lines 84-86 (the flag is saved at line 76 BEFORE this → resolves to red):
```python
    await main_msg.sync_obzvon_anchor(telegram_id)
    logger.info("add_contact_entered_blocked", telegram_id=telegram_id)
```
- `handle_on_cancel_add` — replace line 105 (flag cleared at line 104 BEFORE → resolves to blue):
```python
    await main_msg.sync_obzvon_anchor(telegram_id)
```

`call_bot/api/routes/webapp/contact.py` `_close_add_contact_block` — replace line 107 (`save_adding_contact(..., False)` runs at line 106 BEFORE → blue):
```python
        await main_msg.sync_obzvon_anchor(telegram_id)
```

- [ ] **Step 4: Run the tests to confirm they pass.**

Run: `uv run pytest tests/call_bot/features/trainee/test_card_handlers.py tests/call_bot/features/trainee/handlers/test_add_contact_block.py tests/call_bot/api/webapp/test_contact.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py call_bot/features/trainee/handlers/batch.py call_bot/features/trainee/handlers/add_contact.py call_bot/api/routes/webapp/contact.py tests/call_bot/features/trainee/test_card_handlers.py tests/call_bot/features/trainee/handlers/test_add_contact_block.py tests/call_bot/api/webapp/test_contact.py
git commit -m "fix(call): route Обзвон tab-block through sync_obzvon_anchor (bug #1)"
```

### Task 1.4: Coordinator obzvon switch-back derives blocked_tabs

**Files:**
- Modify: `call_bot/services/tab_render_coordinator.py`
- Test: `tests/call_bot/services/test_tab_render_coordinator.py`

- [ ] **Step 1: Write the failing test.** Append to `tests/call_bot/services/test_tab_render_coordinator.py`:

```python
async def test_switch_to_obzvon_with_open_card_passes_red_blocked_tabs(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    """Bug #1: switching back to Обзвон while a card is open paints 💎/❓ red."""
    from unittest.mock import patch

    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=555)
    session_mock.get_adding_contact = AsyncMock(return_value=False)
    card_data = MagicMock()
    card_data.call_state = MagicMock(lang="ru")
    card_data.contact = MagicMock(id=555, disposition=None)
    card_data.phones = []
    card_fetcher_mock.get_card_data = AsyncMock(return_value=card_data)

    with patch(
        "call_bot.services.tab_render_coordinator.build_card_content",
        return_value=("CARD_TEXT", MagicMock()),
    ):
        await coord.switch_tab(TID, target="obzvon")

    kwargs = main_msg_mock.render_main.await_args.kwargs
    assert kwargs["blocked_tabs"] == frozenset({"potential", "qa"})


async def test_switch_to_obzvon_no_card_passes_empty_blocked_tabs(
    coord: TabRenderCoordinator,
    session_mock: AsyncMock,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="potential")
    session_mock.get_current_contact_id = AsyncMock(return_value=None)
    session_mock.get_adding_contact = AsyncMock(return_value=False)
    session_mock.get_batch = AsyncMock(return_value=[])

    await coord.switch_tab(TID, target="obzvon")

    kwargs = main_msg_mock.render_main.await_args.kwargs
    assert kwargs["blocked_tabs"] == frozenset()
```

- [ ] **Step 2: Run them to confirm they fail.**

Run: `uv run pytest tests/call_bot/services/test_tab_render_coordinator.py -k "blocked_tabs" -v`
Expected: FAIL — `render_main` is called without a `blocked_tabs` kwarg (`KeyError: 'blocked_tabs'`).

- [ ] **Step 3: Implement.** In `call_bot/services/tab_render_coordinator.py`:

(a) Extend the existing import (lines 40-44) to add `LOCKED_TABS`:
```python
from libs.templates.main_keyboard import (
    ActiveTab,
    LOCKED_TABS,
    tab_already_active_popup,
    tab_blocked_from_card_popup,
)
```

(b) Replace the `elif target == "obzvon":` branch (lines 177-185) with:
```python
        elif target == "obzvon":
            text, kb = await self._render_obzvon(telegram_id)
            current = await self._session.get_current_contact_id(telegram_id)
            adding = await self._session.get_adding_contact(telegram_id)
            blocked = LOCKED_TABS if (current is not None or adding) else frozenset()
            await self._main_msg.render_main(
                telegram_id,
                active_tab=target,
                main_msg_id=main_msg_id,
                content_text=text,
                content_kb=kb,
                blocked_tabs=blocked,
            )
```

- [ ] **Step 4: Run the file's tests to confirm pass (existing + new).**

Run: `uv run pytest tests/call_bot/services/test_tab_render_coordinator.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/tab_render_coordinator.py tests/call_bot/services/test_tab_render_coordinator.py
git commit -m "fix(call): obzvon switch-back derives red blocked_tabs (bug #1)"
```

### Task 1.5: Webhook renderer re-asserts the anchor on a successful render

**Files:**
- Modify: `call_bot/services/webhook_card_renderer.py`, `call_bot/providers/webhook_card_renderer.py`
- Test: `tests/call_bot/services/test_webhook_card_renderer.py`

- [ ] **Step 1: Update existing tests for the new 5-arg constructor and add new tests (they fail first).**

In `tests/call_bot/services/test_webhook_card_renderer.py`:
(a) Add a `main_msg` import + fixture near the other fixtures:
```python
from call_bot.services.main_message_service import MainMessageService
```
```python
@pytest.fixture
def main_msg_mock() -> AsyncMock:
    return AsyncMock(spec=MainMessageService)
```
(b) Add `main_msg_mock` to every `WebhookCardRenderer(...)` construction as the 5th positional argument. There are 8 constructions (one per test). Each currently reads:
```python
    svc = WebhookCardRenderer(card_fetcher_mock, bot_mock, session_mock, settings_obj)
```
change each to:
```python
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
```
and add `main_msg_mock: AsyncMock,` to each test's parameter list.
(c) Append two new tests:
```python
async def test_sync_obzvon_anchor_called_on_successful_render(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    fake_data = MagicMock()
    fake_data.call_state.lang = "ru"
    card_fetcher_mock.get_card_data = AsyncMock(return_value=fake_data)
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    with patch(
        "call_bot.services.webhook_card_renderer.render_card", new=AsyncMock()
    ):
        await svc.render_if_active(111, 42)
    main_msg_mock.sync_obzvon_anchor.assert_awaited_once_with(111)


async def test_sync_obzvon_anchor_not_called_when_render_skipped(
    session_mock: AsyncMock,
    card_fetcher_mock: AsyncMock,
    bot_mock: MagicMock,
    settings_obj: Settings,
    main_msg_mock: AsyncMock,
) -> None:
    session_mock.get_active_tab_and_current_contact = AsyncMock(
        return_value=("potential", 42)
    )
    svc = WebhookCardRenderer(
        card_fetcher_mock, bot_mock, session_mock, settings_obj, main_msg_mock
    )
    await svc.render_if_active(111, 42)
    main_msg_mock.sync_obzvon_anchor.assert_not_awaited()
```

- [ ] **Step 2: Run them to confirm they fail.**

Run: `uv run pytest tests/call_bot/services/test_webhook_card_renderer.py -v`
Expected: FAIL — `WebhookCardRenderer.__init__() takes 5 positional arguments but 6 were given` (constructor not yet extended).

- [ ] **Step 3: Implement the service.** In `call_bot/services/webhook_card_renderer.py`:

(a) Add the import beside the other `call_bot.services` imports (after the `CardDataFetcher` import):
```python
from call_bot.services.main_message_service import MainMessageService
```
(b) Extend `__slots__` (line 32) and the annotations block:
```python
    __slots__ = ("_bot", "_card_fetcher", "_main_msg", "_session", "_settings")

    _bot: Bot
    _card_fetcher: CardDataFetcher
    _main_msg: MainMessageService
    _session: RedisTraineeSession
    _settings: Settings
```
(c) Extend `__init__`:
```python
    def __init__(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
        main_msg: MainMessageService,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._session = trainee_session
        self._settings = settings
        self._main_msg = main_msg
```
(d) In `_render`, add the sync INSIDE the existing `try`, right after the `async for attempt ...` loop completes (so it runs only on a successful render, before the `except`):
```python
                with attempt:
                    await render_card(
                        self._bot,
                        telegram_id,
                        data,
                        webapp_url=self._settings.call.webapp_url,
                    )
            await self._main_msg.sync_obzvon_anchor(telegram_id)
        except (TelegramAPIError, httpx.HTTPError, RedisError):
            logger.exception(
                "webhook_render_failed",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
```

- [ ] **Step 4: Implement the provider.** In `call_bot/providers/webhook_card_renderer.py`:
(a) Add the import:
```python
from call_bot.services.main_message_service import MainMessageService
```
(b) Extend the provide method (Dishka resolves `MainMessageService` at the same REQUEST scope):
```python
    @provide(scope=Scope.REQUEST)
    def webhook_card_renderer(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
        main_msg: MainMessageService,
    ) -> WebhookCardRenderer:
        return WebhookCardRenderer(
            card_fetcher, bot, trainee_session, settings, main_msg
        )
```

- [ ] **Step 5: Run the file's tests to confirm pass.**

Run: `uv run pytest tests/call_bot/services/test_webhook_card_renderer.py -v`
Expected: PASS.

- [ ] **Step 6: Full bug-#1 regression run.**

Run: `uv run pytest tests/call_bot/ -q`
Expected: PASS (DI wiring for `WebhookCardRenderer` resolves with the new `MainMessageService` dependency; any E2E webhook test still green).

- [ ] **Step 7: Commit**

```bash
git add call_bot/services/webhook_card_renderer.py call_bot/providers/webhook_card_renderer.py tests/call_bot/services/test_webhook_card_renderer.py
git commit -m "fix(call): webhook renderer re-asserts Обзвон anchor on success (bug #1)"
```

---

# Bug #2 — safe LLM/assistant send (HTML → plain fallback)

### Task 2.1: `send_llm_text` helper

**Files:**
- Create: `libs/telegram/llm_message.py`
- Test: `tests/libs/telegram/test_llm_message.py`

- [ ] **Step 1: Write the failing test.** Create `tests/libs/telegram/test_llm_message.py`:

```python
"""Tests for send_llm_text — HTML attempt with graceful plain-text fallback."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest

from libs.telegram.llm_message import send_llm_text


def _bad_request(message: str) -> TelegramBadRequest:
    return TelegramBadRequest(method=MagicMock(), message=message)


async def test_valid_text_sends_once_as_html() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.return_value = sent

    result = await send_llm_text(bot, 42, "plain note")

    assert result is sent
    bot.send_message.assert_awaited_once()
    kwargs = bot.send_message.await_args.kwargs
    assert kwargs["parse_mode"] == ParseMode.HTML


async def test_parse_error_falls_back_to_plain() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.side_effect = [
        _bad_request("Bad Request: can't parse entities: unexpected <"),
        sent,
    ]

    result = await send_llm_text(bot, 42, "a < b & c")

    assert result is sent
    assert bot.send_message.await_count == 2
    second = bot.send_message.await_args_list[1].kwargs
    assert second["parse_mode"] is None


async def test_other_bad_request_reraised_no_second_send() -> None:
    bot = AsyncMock()
    bot.send_message.side_effect = _bad_request("Bad Request: message is too long")

    with pytest.raises(TelegramBadRequest):
        await send_llm_text(bot, 42, "x" * 5000)

    assert bot.send_message.await_count == 1


async def test_reply_markup_passed_in_both_branches() -> None:
    bot = AsyncMock()
    sent = MagicMock()
    bot.send_message.side_effect = [
        _bad_request("can't parse entities"),
        sent,
    ]
    kb = MagicMock()

    await send_llm_text(bot, 42, "a < b", reply_markup=kb)

    for call in bot.send_message.await_args_list:
        assert call.kwargs["reply_markup"] is kb
```

- [ ] **Step 2: Run them to confirm they fail.**

Run: `uv run pytest tests/libs/telegram/test_llm_message.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.telegram.llm_message'`.

- [ ] **Step 3: Implement.** Create `libs/telegram/llm_message.py`:

```python
"""Send free-form LLM/assistant text safely under a global HTML parse_mode.

The bot's default parse_mode is HTML (libs/providers/infra.py), but Claude/LLM
output is not valid Telegram HTML, so a raw send can 400 "can't parse entities".
Try HTML (keeps any valid formatting); on a parse error fall back to plain text.
"""

from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup, Message

logger = structlog.get_logger(__name__)


async def send_llm_text(
    bot: Bot,
    chat_id: int,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    try:
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        if "can't parse entities" not in str(e):
            raise  # "too long" / "chat not found" / "bot blocked" must propagate
        logger.info("llm_html_parse_fallback", chat_id=chat_id, error=str(e))
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=None,  # override the global HTML default → plain text
            reply_markup=reply_markup,
        )
```

- [ ] **Step 4: Run to confirm pass.**

Run: `uv run pytest tests/libs/telegram/test_llm_message.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/llm_message.py tests/libs/telegram/test_llm_message.py
git commit -m "feat(libs): send_llm_text helper — HTML→plain fallback for LLM output (bug #2)"
```

### Task 2.2: QA Помощник routes through `send_llm_text`

**Files:**
- Modify: `qa/features/qa_assistant/handlers/handler.py`
- Test: `tests/qa/features/qa_assistant/handlers/test_handler.py`

- [ ] **Step 1: Write the failing test.** Append to `tests/qa/features/qa_assistant/handlers/test_handler.py`:

```python
async def test_html_parse_failure_falls_back_to_plain_and_delivers() -> None:
    from unittest.mock import MagicMock

    from aiogram.exceptions import TelegramBadRequest

    async def fake_send(tid: int, question: str) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="text", text="a < b & c")
        yield StreamEvent(kind="end", text="a < b & c")

    pm = AsyncMock()
    pm.send = fake_send
    qa_session = AsyncMock()
    bot = AsyncMock()
    sent = MagicMock()
    sent.message_id = 1234
    bot.send_message.side_effect = [
        TelegramBadRequest(method=MagicMock(), message="can't parse entities"),
        sent,
    ]
    state = _make_state()

    await on_question_logic(
        telegram_id=42,
        question="Q",
        bot=bot,
        process_manager=pm,
        qa_session=qa_session,
        state=state,
    )

    assert bot.send_message.await_count == 2
    assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None
    qa_session.add_msg_id.assert_awaited_once_with(42, 1234)
    state.set_state.assert_awaited_once_with(QASg.waiting_question)
```

- [ ] **Step 2: Run it to confirm it fails.**

Run: `uv run pytest tests/qa/features/qa_assistant/handlers/test_handler.py -k html_parse_failure -v`
Expected: FAIL — the current fallback re-send omits `parse_mode=None`, so the 2nd send also raises and the test errors (uncaught `TelegramBadRequest`).

- [ ] **Step 3: Implement.** In `qa/features/qa_assistant/handlers/handler.py`:

(a) Replace the entire `try/except TelegramBadRequest` send block (lines 59-72) with a single call (`send_llm_text` is positional `(bot, chat_id, text)`):
```python
    final_msg = await send_llm_text(bot, telegram_id, final_text)
```
(b) Add the import beside the other `libs.services.claude_streaming` import:
```python
from libs.telegram.llm_message import send_llm_text
```
(c) Remove the now-unused imports `from aiogram.enums import ParseMode` and `from aiogram.exceptions import TelegramBadRequest` (ruff will flag them otherwise).

- [ ] **Step 4: Run the QA handler tests to confirm pass.**

Run: `uv run pytest tests/qa/features/qa_assistant/handlers/test_handler.py -v`
Expected: PASS (the existing `test_normal_answer`, `test_error_result_shows_error_message`, etc. still pass — `send_llm_text` calls `bot.send_message` once on the happy path).

- [ ] **Step 5: Commit**

```bash
git add qa/features/qa_assistant/handlers/handler.py tests/qa/features/qa_assistant/handlers/test_handler.py
git commit -m "fix(qa): route assistant reply through send_llm_text (bug #2)"
```

### Task 2.3: Draft stream sends with `parse_mode=None`

**Files:**
- Modify: `libs/services/claude_streaming.py`
- Test: `tests/libs/services/test_claude_streaming.py`

- [ ] **Step 1: Write the failing test.** Append to `tests/libs/services/test_claude_streaming.py` (inside `class TestStreamToDraft`):

```python
    async def test_drafts_use_parse_mode_none(self) -> None:
        text_event = StreamEvent(kind="text", text="a < b & c")
        end_event = StreamEvent(kind="end", text="a < b & c")
        bot = AsyncMock()
        pm = MagicMock()
        pm.send = MagicMock(return_value=_aiter_from([text_event, end_event]))

        await stream_to_draft(bot, 123, pm, "prompt")

        calls = bot.send_message_draft.call_args_list
        assert calls  # at least the clearing draft fired
        assert all(c.kwargs.get("parse_mode", "MISSING") is None for c in calls)
```

- [ ] **Step 2: Run it to confirm it fails.**

Run: `uv run pytest tests/libs/services/test_claude_streaming.py -k parse_mode_none -v`
Expected: FAIL — current `send_message_draft` calls omit `parse_mode`, so `kwargs.get("parse_mode", "MISSING")` returns `"MISSING"` ≠ `None`.

- [ ] **Step 3: Implement.** In `libs/services/claude_streaming.py`, add `parse_mode=None` to all four `send_message_draft(...)` calls — line ~38 (`waiting_animation`), line ~92 (main loop), line ~107 and ~117 (the two clearing sends in the `finally`). Each becomes, e.g.:
```python
                await bot.send_message_draft(
                    chat_id=chat_id,
                    draft_id=draft_id,
                    text=draft_text,
                    parse_mode=None,
                )
```
and the clearing sends:
```python
            await bot.send_message_draft(
                chat_id=chat_id,
                draft_id=draft_id,
                text="​",
                parse_mode=None,
            )
```
(Do NOT touch the blanking draft in `libs/flows/text_input_cli.py:302` — it sends a zero-width space, no parse risk, and is out of scope.)

- [ ] **Step 4: Run the file's tests to confirm pass.**

Run: `uv run pytest tests/libs/services/test_claude_streaming.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_streaming.py tests/libs/services/test_claude_streaming.py
git commit -m "fix(libs): send_message_draft uses parse_mode=None for LLM frames (bug #2)"
```

---

# Bug #3 — normalizer no longer persists «Подтверждаешь?»

### Task 3.1: Edit the normalizer prompt (feature prompt, NOT governance files)

**Files:**
- Modify: `potential-normalizer/CLAUDE.md`, `potential-normalizer/.claude/rules/potential-normalizer-formatting.md`, `potential-normalizer/.claude/rules/potential-normalizer-examples.md`
- Test: `tests/potential/test_normalizer_prompt_no_confirm_line.py` (new — drift-lock)

> Scope note: `potential-normalizer/` is the normalizer feature's runtime prompt (its own dir + `.git`, shipped in S50). It is NOT the repo-governance `CLAUDE.md`/`.claude/rules/` the phase rules forbid. Editing it IS the implementation here.

- [ ] **Step 1: Write the failing drift-lock test.** Create `tests/potential/test_normalizer_prompt_no_confirm_line.py`:

```python
"""Drift-lock: the normalizer prompt must NOT instruct a confirmation suffix.

Bug #3 approach B — the model outputs ONLY the normalized text; the bot renders
the «Подтверждаешь?» prompt as its own UI line. If a future edit re-introduces
the instruction, this test goes red.
"""

from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2] / "potential-normalizer"
_CLAUDE_MD = _ROOT / "CLAUDE.md"
_FORMATTING = _ROOT / ".claude" / "rules" / "potential-normalizer-formatting.md"
_EXAMPLES = _ROOT / ".claude" / "rules" / "potential-normalizer-examples.md"


def test_claude_md_does_not_instruct_confirmation_suffix() -> None:
    text = _CLAUDE_MD.read_text(encoding="utf-8")
    assert "End every normalized text with" not in text
    assert "Добавил к лечению. Подтверждаешь?" not in text


def test_formatting_rule_drops_bold_confirmation_line() -> None:
    text = _FORMATTING.read_text(encoding="utf-8")
    assert "confirmation line at the end is always" not in text


def test_examples_contain_no_confirmation_line() -> None:
    text = _EXAMPLES.read_text(encoding="utf-8")
    assert "Подтверждаешь?" not in text
    assert "Tasdiqlaysizmi?" not in text
```

- [ ] **Step 2: Run to confirm fail.**

Run: `uv run pytest tests/potential/test_normalizer_prompt_no_confirm_line.py -v`
Expected: FAIL — the prompt currently instructs and exemplifies the confirmation line.

- [ ] **Step 3: Edit the prompt files.**

`potential-normalizer/CLAUDE.md`:
- In `## CRITICAL — output discipline`, change item 1 from
```
  1. Normalized text + **Подтверждаешь?** (or **Tasdiqlaysizmi?**)
```
to
```
  1. Normalized text ONLY — no confirmation line, no prefix, no suffix, nothing the model adds on its own
```
(keep items 2 and 3 unchanged).
- In `## Style`, DELETE the bullet:
```
- End every normalized text with **Подтверждаешь?** (or **Tasdiqlaysizmi?** for Uzbek). For merge mode: **Добавил к лечению. Подтверждаешь?**
```

`potential-normalizer/.claude/rules/potential-normalizer-formatting.md`:
- In rule `## 4. Formatting in output`, delete the trailing sentence `The confirmation line at the end is always **bold**.` (keep the Markdown-emphasis / no-HTML-tags content).

`potential-normalizer/.claude/rules/potential-normalizer-examples.md`:
- Remove the trailing `**Подтверждаешь?**` / `**Tasdiqlaysizmi?**` line (and the blank line immediately before it) from EVERY example, so each example's Output is the pure normalized text. In the final "Correction (NO meta-comments)" example, drop the confirm lines from BOTH the first Output and the CORRECT Output, and from the WRONG Output block — keep the rest of that example intact (it still teaches "no meta-comments").

- [ ] **Step 4: Run to confirm the drift-lock passes.**

Run: `uv run pytest tests/potential/test_normalizer_prompt_no_confirm_line.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential-normalizer/CLAUDE.md potential-normalizer/.claude/rules/potential-normalizer-formatting.md potential-normalizer/.claude/rules/potential-normalizer-examples.md tests/potential/test_normalizer_prompt_no_confirm_line.py
git commit -m "fix(normalizer): prompt outputs normalized text only, no confirm suffix (bug #3)"
```

### Task 3.2: `FlowPrompts.confirm_question`

**Files:**
- Modify: `libs/templates/flows.py`
- Test: `tests/libs/templates/test_flows.py`

- [ ] **Step 1: Write the failing tests.** Append to `tests/libs/templates/test_flows.py`:

```python
class TestFlowPromptsConfirmQuestion:
    def test_confirm_question_ru(self) -> None:
        _lang_var.set("ru")
        assert FlowPrompts.confirm_question() == "Подтверждаешь?"

    def test_confirm_question_uz(self, uz_lang: None) -> None:
        _ = uz_lang
        assert FlowPrompts.confirm_question() == "Tasdiqlaysizmi?"
```

- [ ] **Step 2: Run to confirm fail.**

Run: `uv run pytest tests/libs/templates/test_flows.py -k confirm_question -v`
Expected: FAIL — `AttributeError: ... has no attribute 'confirm_question'`.

- [ ] **Step 3: Implement.** In `libs/templates/flows.py`, add to the `FlowPrompts` dataclass (after `edit_label`):
```python
    @staticmethod
    def confirm_question() -> str:
        return _t(ru="Подтверждаешь?", uz="Tasdiqlaysizmi?")
```
(Plain text — no `**`/`<b>`: the review message goes through `send_llm_text`, which may fall back to plain, so styling would surface literal `<b>`.)

- [ ] **Step 4: Run to confirm pass.**

Run: `uv run pytest tests/libs/templates/test_flows.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/flows.py tests/libs/templates/test_flows.py
git commit -m "feat(libs): FlowPrompts.confirm_question — UI-rendered confirm line (bug #3)"
```

### Task 3.3: `strip_confirm_line` defensive helper

**Files:**
- Modify: `libs/flows/text_input_cli.py`
- Test: `tests/libs/flows/test_text_input_cli.py`

- [ ] **Step 1: Write the failing tests.** Append to `tests/libs/flows/test_text_input_cli.py`:

```python
class TestStripConfirmLine:
    def test_strips_russian_confirm(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Текст.\n\n**Подтверждаешь?**") == "Текст."

    def test_strips_uzbek_confirm(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Matn.\n\nTasdiqlaysizmi?") == "Matn."

    def test_strips_merge_confirm(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        out = strip_confirm_line("Лечение.\n\n**Добавил к лечению. Подтверждаешь?**")
        assert out == "Лечение."

    def test_preserves_midtext_question(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        text = "Будет ли продолжать? Пока неясно."
        assert strip_confirm_line(text) == text

    def test_already_clean_unchanged(self) -> None:
        from libs.flows.text_input_cli import strip_confirm_line

        assert strip_confirm_line("Доксициклин 14 дней.") == "Доксициклин 14 дней."
```

- [ ] **Step 2: Run to confirm fail.**

Run: `uv run pytest tests/libs/flows/test_text_input_cli.py -k StripConfirmLine -v`
Expected: FAIL — `ImportError: cannot import name 'strip_confirm_line'`.

- [ ] **Step 3: Implement.** In `libs/flows/text_input_cli.py`, add `import re` to the imports, and add module-level (after the logger, before `class NormalizerLockSG`):
```python
_CONFIRM_RE = re.compile(
    r"\s*\**\s*(Подтверждаешь\?|Tasdiqlaysizmi\?|Добавил к лечению\.\s*Подтверждаешь\?)\s*\**\s*$"
)


def strip_confirm_line(text: str) -> str:
    """Safety net: the normalizer prompt no longer appends a confirmation line,
    but if the model slips, drop a trailing «Подтверждаешь?»/«Tasdiqlaysizmi?»."""
    return _CONFIRM_RE.sub("", text).rstrip()
```

- [ ] **Step 4: Run to confirm pass.**

Run: `uv run pytest tests/libs/flows/test_text_input_cli.py -k StripConfirmLine -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/text_input_cli.py tests/libs/flows/test_text_input_cli.py
git commit -m "feat(libs): strip_confirm_line defensive net for normalizer drift (bug #3)"
```

### Task 3.4: Converged `_normalization_task` — store pure text, render UI confirm line, send via `send_llm_text`

This is the SINGLE edit of the `text_input_cli.py` send line (converges bug #2 §2 + bug #3 §5).

**Files:**
- Modify: `libs/flows/text_input_cli.py`
- Test: `tests/libs/flows/test_text_input_cli.py`

- [ ] **Step 1: Write the failing tests.** Append to `tests/libs/flows/test_text_input_cli.py`:

```python
class TestNormalizationTaskStoresPureText:
    async def _run(self, final_text: str) -> tuple[AsyncMock, AsyncMock]:
        from unittest.mock import patch

        import libs.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_llm_review"
        bot = AsyncMock()
        sent = MagicMock()
        sent.message_id = 777
        bot.send_message.return_value = sent
        pm = AsyncMock()

        with patch.object(
            mod, "stream_to_draft", new=AsyncMock(return_value=(final_text, None))
        ):
            await mod._normalization_task(
                42,
                bot,
                pm,
                state,
                prompt="p",
                entity_id=100,
                cli_msg_ids=[1, 2],
            )
        return state, bot

    async def test_confirm_suffix_not_stored_but_shown(self) -> None:
        state, bot = await self._run("Доксициклин 14 дней.\n\n**Подтверждаешь?**")

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == "Доксициклин 14 дней."
        shown = bot.send_message.await_args.kwargs["text"]
        assert "Доксициклин 14 дней." in shown
        assert "Подтверждаешь?" in shown

    async def test_clarification_stored_verbatim_no_confirm(self) -> None:
        state, bot = await self._run("❓ Уточните дозировку")

        stored = state.update_data.await_args.kwargs["last_normalized_text"]
        assert stored == "❓ Уточните дозировку"
        shown = bot.send_message.await_args.kwargs["text"]
        assert shown == "❓ Уточните дозировку"

    async def test_review_message_delivered_when_text_has_html_chars(self) -> None:
        # Bug #2: a normalized note containing "<" must still be delivered.
        from unittest.mock import patch

        from aiogram.exceptions import TelegramBadRequest

        import libs.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "OtherFlowSG:waiting_llm_review"
        bot = AsyncMock()
        ok = MagicMock()
        ok.message_id = 777
        bot.send_message.side_effect = [
            TelegramBadRequest(method=MagicMock(), message="can't parse entities"),
            ok,
        ]
        pm = AsyncMock()

        with patch.object(
            mod, "stream_to_draft", new=AsyncMock(return_value=("ИМТ < 18.", None))
        ):
            await mod._normalization_task(
                42, bot, pm, state, prompt="p", entity_id=100, cli_msg_ids=[1],
            )

        assert bot.send_message.await_count == 2
        assert bot.send_message.await_args_list[1].kwargs["parse_mode"] is None
```

- [ ] **Step 2: Run to confirm fail.**

Run: `uv run pytest tests/libs/flows/test_text_input_cli.py -k NormalizationTaskStoresPureText -v`
Expected: FAIL — currently `last_normalized_text` stores the whole `final_text` (with the confirm line), the displayed text equals `final_text` (no UI-rendered prompt), and the raw `bot.send_message(..., parse_mode="HTML")` has no fallback.

- [ ] **Step 3: Implement.** In `libs/flows/text_input_cli.py`:

(a) Add the import beside the other `libs` imports:
```python
from libs.telegram.llm_message import send_llm_text
```
(b) In `_normalization_task`, fold `normalized`/`display_text` into the EXISTING `is_clarification` if/else (do NOT add a second `if`). Replace the block from `is_clarification = final_text.lstrip().startswith("❓")` (line 179) through the `final_msg = await bot.send_message(...)` send (lines 205-210) with:
```python
    is_clarification = final_text.lstrip().startswith("❓")
    # normalized = stored DATA (pure); display_text = what the manager sees.
    normalized = final_text if is_clarification else strip_confirm_line(final_text)
    cancel_btn = styled_button(
        FlowPrompts.flow_cancel_label(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )

    if is_clarification:
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[cancel_btn]],
        )
        display_text = final_text  # a question — show as-is
    else:
        confirm_btn = styled_button(
            FlowPrompts.confirm_label(),
            FlowStepCb(step=FlowStepAction.CONFIRM).pack(),
            style="primary",
        )
        edit_btn = styled_button(
            FlowPrompts.edit_label(),
            FlowStepCb(step=FlowStepAction.EDIT).pack(),
            style="primary",
        )
        reply_markup = InlineKeyboardMarkup(
            inline_keyboard=[[confirm_btn, edit_btn], [cancel_btn]],
        )
        display_text = f"{normalized}\n\n{FlowPrompts.confirm_question()}"

    final_msg = await send_llm_text(bot, tid, display_text, reply_markup=reply_markup)
    cli_msg_ids.append(final_msg.message_id)
```
(c) In the trailing `state.update_data(...)` (lines 225-228), store the pure text:
```python
    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=normalized,
    )
```

- [ ] **Step 4: Run the file's tests to confirm pass.**

Run: `uv run pytest tests/libs/flows/test_text_input_cli.py -v`
Expected: PASS (existing `handle_confirm_callback`/`handle_edit_callback` tests still green — they read `last_normalized_text` and translate, now getting pure text).

- [ ] **Step 5: Bug-#3 cross-flow regression (every track routes through this).**

Run: `uv run pytest tests/potential/ tests/libs/flows/ -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add libs/flows/text_input_cli.py tests/libs/flows/test_text_input_cli.py
git commit -m "fix(libs): store pure normalized text, render confirm via UI + send_llm_text (bug #2+#3)"
```

---

# Bug #4 — normalized text shown above the calendar

### Task 4.1: Standalone-override fallback in `build_flow_screen_text`

**Files:**
- Modify: `potential/features/potential_pipeline/render/flow_screen.py`
- Test: `tests/potential/features/potential_pipeline/render/test_flow_screen.py`

- [ ] **Step 1: Write the failing tests.** Append to `tests/potential/features/potential_pipeline/render/test_flow_screen.py`:

```python
@pytest.mark.usefixtures("_lang")
class TestFlowScreenStandaloneOverride:
    def test_override_without_track_context_shows_accordion(self) -> None:
        """Bug #4: no track_context but an override present → header + accordion."""
        card = _mk_card_all_tracks()
        text = build_flow_screen_text(
            card=card,
            full_ru_override="перенос по болезни",
            full_uz_override="kasallik tufayli",
        )
        assert "<blockquote expandable>" in text
        assert "перенос по болезни" in text

    def test_override_with_empty_track_shows_accordion(self) -> None:
        """Bug #4: «Другое» entry has an EMPTY track (no lines) → fallback fires."""
        card = _mk_card_all_tracks(
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        )
        text = build_flow_screen_text(
            card=card,
            track_context="other",
            full_ru_override="пьёт витамины",
            full_uz_override="vitamin ichmoqda",
        )
        assert "<blockquote expandable>" in text
        assert "пьёт витамины" in text

    def test_no_override_no_context_header_only(self) -> None:
        card = _mk_card_all_tracks()
        text = build_flow_screen_text(card=card)
        assert "<blockquote" not in text
```

- [ ] **Step 2: Run to confirm fail.**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_flow_screen.py -k StandaloneOverride -v`
Expected: FAIL — the two early-returns (`if not track_context: return header` and `if not lines: return header`) drop the override.

- [ ] **Step 3: Implement.** In `potential/features/potential_pipeline/render/flow_screen.py`, inside `build_flow_screen_text`:

(a) After `header` is built, insert the nested helper and the first early-return fallback. Replace:
```python
    header = build_subcard_header(card, program_type=program_type)
    if not track_context:
        return header
```
with:
```python
    header = build_subcard_header(card, program_type=program_type)

    def _with_override() -> str | None:
        if not (full_ru_override or full_uz_override):
            return None
        accordion = format_full_text_block(
            full_ru=full_ru_override, full_uz=full_uz_override
        )
        return f"{header}\n\n{accordion}" if accordion else None

    if not track_context:
        return _with_override() or header
```
(b) Change the second early-return. Replace:
```python
    if not lines:
        return header
```
with:
```python
    if not lines:
        return _with_override() or header
```
(The `parts`/`track_block` tail and the big `track_context == ...` block are UNCHANGED.)

- [ ] **Step 4: Run the file's tests to confirm pass.**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_flow_screen.py -v`
Expected: PASS (existing override + active-line and header-only tests stay green).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/flow_screen.py tests/potential/features/potential_pipeline/render/test_flow_screen.py
git commit -m "fix(potential): standalone-override fallback in build_flow_screen_text (bug #4)"
```

### Task 4.2: `other_text_flow` passes `track_context="other"`

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_c/other_text_flow.py`

- [ ] **Step 1: Edit the two spots.**

Spot A — in `create_other_text_flow_router`, the `config = TextInputLLMConfig(...)`, change the last arg:
```python
        screen_builder=make_flow_screen_builder(track_context="other"),
```
Spot B — in `stage1_confirm`, add `track_context="other",` to the `show_stage2_calendar(...)` call (right after `lang=_lang_var.get(),`):
```python
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="other",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
        )
```

- [ ] **Step 2: Run the existing flow tests (router structure must be unchanged).**

Run: `uv run pytest tests/potential/features/potential_pipeline/handlers/track_c/test_other_text_flow.py -v`
Expected: PASS (handler counts unchanged; this is a kwargs-only change).

- [ ] **Step 3: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_c/other_text_flow.py
git commit -m "fix(potential): «Другое» passes track_context to calendar screen (bug #4)"
```

### Task 4.3: `flight_reschedule_flow` passes `track_context="flight"`

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_d/flight_reschedule_flow.py`

- [ ] **Step 1: Edit the two spots.**

Spot A — in `create_flight_reschedule_router`, the `config = TextInputLLMConfig(...)`, change the last arg:
```python
        screen_builder=make_flow_screen_builder(track_context="flight"),
```
Spot B — in `stage1_confirm`, add `track_context="flight",` to the `show_stage2_calendar(...)` call (right after `lang=_lang_var.get(),`):
```python
        calendar_msg = await show_stage2_calendar(
            bot=bot,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="flight",
            full_ru_override=ctx.full_ru,
            full_uz_override=ctx.full_uz,
            telegram_id=ctx.telegram_id,
            entity_id=ctx.entity_id,
            send_new=True,
        )
```

- [ ] **Step 2: Run the existing flow tests.**

Run: `uv run pytest tests/potential/features/potential_pipeline/handlers/track_d/test_flight_reschedule_flow.py -v`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_d/flight_reschedule_flow.py
git commit -m "fix(potential): flight-reschedule passes track_context to calendar screen (bug #4)"
```

### Task 4.4: Integration test (empty track + override) + drift-lock

**Files:**
- Test: `tests/potential/features/potential_pipeline/render/test_flow_screen.py` (integration via `show_stage2_calendar`)
- Test: `tests/potential/features/potential_pipeline/test_show_stage2_calendar_track_context_drift.py` (new)

- [ ] **Step 1: Write the `show_stage2_calendar` integration test.** Append to `tests/potential/features/potential_pipeline/render/test_flow_screen.py`:

```python
@pytest.mark.usefixtures("_lang")
class TestShowStage2CalendarShowsReason:
    async def test_empty_track_other_with_override_renders_reason(self) -> None:
        from unittest.mock import AsyncMock as AM

        from potential.features.potential_pipeline.render.flow_screen import (
            show_stage2_calendar,
        )
        from potential.services.protocols import CardFetcher

        card = _mk_card_all_tracks(
            track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        )
        fetcher = AM(spec=CardFetcher)
        fetcher.fetch_card = AM(return_value=card)
        bot = AM()
        sent = MagicMock()
        sent.message_id = 1
        bot.send_message = AM(return_value=sent)

        await show_stage2_calendar(
            bot=bot,
            cancel_label="◀",
            card_fetcher=fetcher,
            lang="ru",
            track_context="other",
            full_ru_override="пьёт витамины",
            full_uz_override="vitamin ichmoqda",
            telegram_id=100,
            entity_id=42,
            send_new=True,
        )

        text = bot.send_message.await_args.args[1]
        assert "пьёт витамины" in text
        assert "<blockquote expandable>" in text
```
(`show_stage2_calendar` with `send_new=True` calls `bot.send_message(tid, text, reply_markup=kb, parse_mode="HTML")` — `text` is positional arg index 1.)

- [ ] **Step 2: Write the drift-lock.** Create `tests/potential/features/potential_pipeline/test_show_stage2_calendar_track_context_drift.py`:

```python
"""Drift-lock: every show_stage2_calendar(...) call that passes full_ru_override=
must also pass track_context= — prevents a future flow from re-introducing the
bug #4 omission (text dropped above the calendar)."""

from __future__ import annotations

import re
from pathlib import Path

_HANDLERS = Path(__file__).resolve().parent / "handlers"
_CALL_RE = re.compile(r"show_stage2_calendar\((.*?)\n\s*\)", re.DOTALL)


def test_every_override_call_passes_track_context() -> None:
    offenders: list[str] = []
    for path in _HANDLERS.rglob("*.py"):
        src = path.read_text(encoding="utf-8")
        for match in _CALL_RE.finditer(src):
            block = match.group(1)
            if "full_ru_override=" in block and "track_context=" not in block:
                offenders.append(str(path.relative_to(_HANDLERS.parent)))
    assert not offenders, f"show_stage2_calendar calls missing track_context: {offenders}"
```

- [ ] **Step 3: Run both to confirm they pass.**

Run: `uv run pytest tests/potential/features/potential_pipeline/render/test_flow_screen.py::TestShowStage2CalendarShowsReason tests/potential/features/potential_pipeline/test_show_stage2_calendar_track_context_drift.py -v`
Expected: PASS (the override fallback from Task 4.1 + the `track_context=` from Tasks 4.2/4.3 make both green).

- [ ] **Step 4: Commit**

```bash
git add tests/potential/features/potential_pipeline/render/test_flow_screen.py tests/potential/features/potential_pipeline/test_show_stage2_calendar_track_context_drift.py
git commit -m "test(potential): calendar shows reason + track_context drift-lock (bug #4)"
```

---

# Task 5: Spec-sync (FINAL task — MANDATORY)

Per `CLAUDE.md` § SPEC SYNC, a phase is not complete until the business specs match the implemented behaviour, written for a NON-TECHNICAL reader (RU/UZ, no code/columns/variable names). Touch `docs/<project>/` ONLY.

**Files:**
- Modify: a card/tab spec under `docs/call/` (bug #1).
- Modify: the normalizer/assistant specs under `docs/potential/` and the assistant spec under `docs/qa/` if present (bugs #2–#4).

- [ ] **Step 1: Locate the target spec files.**

Run: `ls docs/call/ docs/potential/ docs/qa/ 2>/dev/null`
Then identify: the Обзвон card/tab spec (bug #1), `docs/potential/llm-normalization.md` (bugs #3 + #4), and whichever file documents the QA/Помощник replies (bug #2). Open each and read the relevant section before editing.

- [ ] **Step 2: Bug #1 — tab colours.** In the `docs/call/` card/tab spec, state (RU/UZ, non-technical): while a contact card is open OR the add-contact flow is in progress, the 💎 and ❓ tabs are red («красные» / «qizil»); they turn blue only after «◀️ К списку / Ro'yxatga» or after cancelling/finishing add-contact. Note this holds across every card action (call, refresh, choosing a result) and after an incoming-call update.

- [ ] **Step 3: Bug #2 — replies always display.** In the потенциальные normalizer spec and the QA/Помощник spec, state: the assistant's and normalizer's answers are always shown even when they contain special characters such as `<`, `>`, `&` (RU/UZ). No other behaviour change.

- [ ] **Step 4: Bug #3 — stored text is clean.** In `docs/potential/` (the normalization spec), state: the saved text is exactly the cleaned-up note the manager confirmed, with NO «Подтверждаешь?»/«Tasdiqlaysizmi?» line; that question is only a prompt on screen, never part of the stored history (and never appears in the Uzbek copy).

- [ ] **Step 5: Bug #4 — reason shown above calendar.** In `docs/potential/llm-normalization.md` (around the «Calendar actions» note), confirm/clarify that in «💭 Другое» and flight-reschedule the entered/normalized reason stays visible above the date picker until a date is chosen (RU/UZ).

- [ ] **Step 6: Verify the whole suite is green.**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add docs/
git commit -m "docs: sync call + potential + qa specs for trainee UI bugfixes (#1-#4)"
```

---

## Notes for the executor (runtime-only assumptions, from the design)

- Bug #1's exact screenshot trigger was not reproduced; the fix makes the red-block an invariant of state, so it holds regardless of which door rendered the card. The E2E/handler tests above are the proof.
- Bug #3 relies on the LLM obeying the edited prompt; `strip_confirm_line` is the code-side backstop and is unit-tested independently of the model.
- The phase rules forbid adding a backlog row to `.claude/rules/development-plan.md`; this work is tracked by the design doc + this plan, not the backlog. At phase completion, only the eventual backlog-row removal (if a row exists) is permitted.

## Self-review (performed while writing)

- **Spec coverage:** every design section maps to a task — bug #1 §0-7 → Tasks 1.1-1.5; bug #2 §1-4 → Tasks 2.1-2.3 + 3.4 (text_input_cli send line, converged); bug #3 §1-5 → Tasks 3.1-3.4; bug #4 §1-3 + drift-lock → Tasks 4.1-4.4; spec-sync → Task 5.
- **Placeholder scan:** no TBD/"add error handling"/"write tests for the above" — every code and test step shows the actual code.
- **Type consistency:** `sync_obzvon_anchor(telegram_id)` (1 positional arg) used identically in Tasks 1.2-1.5 and asserted the same way in tests; `LOCKED_TABS: frozenset[ActiveTab]` defined in 1.1 and consumed in 1.2/1.4; `send_llm_text(bot, chat_id, text, *, reply_markup=None)` signature in 2.1 matches every call site (QA 2.2, text_input_cli 3.4); `strip_confirm_line` / `confirm_question` names match between definition and use; `build_flow_screen_text` keyword args (`track_context`, `full_ru_override`, `full_uz_override`) match the existing signature.
- **Cross-bug line collision:** resolved — `text_input_cli.py`'s send line is edited exactly once, in Task 3.4, in its converged form using `send_llm_text`.
