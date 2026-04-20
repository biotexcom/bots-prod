# Phase 86: Edit-Only Message Updates — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the `delete + send_message` fallback from the trainee card/batch render chain. Rename `_edit_or_send` to `_edit_message` and make it edit-only — if `edit_message_text` fails, log and return. Drop the now-unused `session` parameter from the full render chain (five functions + all call sites) and remove `RedisTraineeSession` DI from handlers that used it only for that parameter.

**Architecture:** `_edit_message` catches `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError`, logs at the right level (debug for "message is not modified" — routine no-op; warning for everything else), and returns. No retry, no resend, no msg_id mutation. The render callers (`render_card`, `render_batch_list`, `fire_and_forget_render`, `fire_and_forget_batch_render`) and their callers no longer need `RedisTraineeSession` because saving new message IDs to Redis was the only reason it was in the signature. Recovery from a lost message is always via `/start` (which already resets session state and re-sends onboarding).

**Tech Stack:** Python 3.13, aiogram 3.x, pytest-asyncio, structlog.

---

## File Structure

### Modified files

| File | What changes |
|------|--------------|
| `call_bot/features/trainee/render_card.py` | Rename `_edit_or_send` → `_edit_message`. Remove the `delete_message + send_message` fallback block. Keep only `edit_message_text`, catch `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError`, log and return. Drop `session` parameter from `_edit_message`, `render_card`, `fire_and_forget_render`. Remove unused imports (`contextlib`, `TelegramAPIError`, `RedisTraineeSession`). |
| `call_bot/features/trainee/render_batch.py` | Update import `_edit_or_send` → `_edit_message`. Drop `session` parameter from `render_batch_list` and `fire_and_forget_batch_render`. Remove unused `from ... import RedisTraineeSession` if it becomes unused. |
| `call_bot/features/trainee/handlers/card.py` | Drop `trainee_session: FromDishka[RedisTraineeSession]` from `on_contact`, `on_call`, `on_refresh` (was only passed to `fire_and_forget_render`). Drop `trainee_session` arg from those three calls. Remove the `RedisTraineeSession` import. |
| `call_bot/features/trainee/handlers/disposition.py` | Drop `trainee_session` DI + call-site arg from `on_disposition`. Remove the `RedisTraineeSession` import. |
| `call_bot/features/trainee/handlers/batch.py` | Keep `trainee_session` DI (used for `save_batch` / `get_msg_id` etc.). Only drop it from the `fire_and_forget_batch_render` and `render_batch_list` call-site arguments (3 call sites: `on_back`, `on_new_batch`, `on_refresh_batch`). |
| `call_bot/api/routes/call_end.py` | Drop `session: RedisTraineeSession` from `_render_card_best_effort` and `handle_call_end` signatures. Drop the `session` pass-through argument at both call sites. Remove the `RedisTraineeSession` import. |
| `call_bot/api/routes/call_answer.py` | Drop `session: RedisTraineeSession` from `handle_call_answer`. Remove the `session` arg at the `render_card` call site. Remove the `RedisTraineeSession` import. |
| `call_bot/api/routes/__init__.py` | Drop `session: FromDishka[RedisTraineeSession]` from `handle_webhook` dispatcher. Drop the `session=session` pass-through in the calls to `handle_call_end` and `handle_call_answer`. Remove the `RedisTraineeSession` import. |
| `call_bot/api/routes/webapp/form.py` | Drop `session: FromDishka[RedisTraineeSession]` from `update_form`. Drop `session` from `_try_rerender_card` signature and from the `render_card` call site. Remove the `RedisTraineeSession` import. |
| `tests/call_bot/features/trainee/test_render.py` | Rewrite `TestEditOrSend` class: rename to `TestEditMessage`, delete 3 old tests (`test_not_modified_deletes_old_and_sends_new`, `test_message_deleted_sends_new`, `test_bad_request_other_sends_new`), update `test_edit_success` to drop `session` and pin the call signature via `assert_awaited_once_with(...)`, add 5 new tests: `test_not_modified_logs_debug_and_returns`, `test_not_found_logs_warning_and_returns`, `test_bad_request_logs_warning_and_returns`, `test_forbidden_logs_warning_and_returns`, `test_network_error_propagates`. Log-level assertions use `patch(f"{_MODULE}.logger")` (not `capture_logs()` — incompatible with this project's `cache_logger_on_first_use=True`). Update the import `_edit_or_send` → `_edit_message` + add `patch` to `unittest.mock` import + add `import pytest` + add `TelegramForbiddenError` to aiogram exception imports. |
| `tests/call_bot/features/trainee/test_background_render.py` | Remove `session=AsyncMock()` kwarg from 4 `fire_and_forget_render` / `fire_and_forget_batch_render` calls. |
| `tests/call_bot/api/test_unitalk.py` | Drop `session` kwarg from the `handle_call_end` / `handle_call_answer` calls in test helpers (only if tests still reference it). Drop `session` from `MockHolder` if unused after this change. |
| `tests/call_bot/api/webapp/test_form.py` | Drop any `session` kwarg from tests that construct `update_form` mocks (if tests pass an explicit session). |
| `docs/call/rules.md` | Replace the `_edit_or_send()` line in the "Одно сообщение, много состояний" section with an edit-only description. |
| `docs/call/trainee/call.md` | Replace `_edit_or_send graceful` mention with `_edit_message игнорирует ошибки edit`. |
| `docs/call/trainee/onboarding.md` | Add a short note that if the trainee deletes the last bot message, further renders silently no-op and recovery is via `/start`. |
| `docs/call/trainee/batch-list.md` | Verify no fallback description exists; add recovery note if relevant. |
| `.claude/rules/handlers.md` | §15 — rewrite "Edit-or-send fallback" entry as "Edit-only: `_edit_message()`". §17 — re-verify that `/start` deletion description still holds. |
| `.claude/rules/project-structure.md` | Update the `render_card.py` inline comment if it names `_edit_or_send`. |

---

### Task 1: Rewrite `_edit_message` — tests first, then rename + simplify

**Files:**
- Modify: `tests/call_bot/features/trainee/test_render.py` (TestEditOrSend class)
- Modify: `call_bot/features/trainee/render_card.py:248-298` (`_edit_or_send` body)

- [ ] **Step 1: Rewrite `TestEditOrSend` class in `tests/call_bot/features/trainee/test_render.py`**

Replace the entire `TestEditOrSend` class (lines 347-400) with the new `TestEditMessage` class. Also update the import on line 17 from `_edit_or_send` to `_edit_message`:

```python
from call_bot.features.trainee.render_card import (
    _edit_message,
    build_card_keyboard,
    format_card_text,
)
```

Add `TelegramForbiddenError` to the aiogram exceptions import on line 7:

```python
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
```

Add `patch` to the unittest.mock import on line 4, and ensure `import pytest` is present (for `pytest.raises`):

```python
from unittest.mock import AsyncMock, patch

import pytest
```

**Why we patch the module-level `logger` instead of using `structlog.testing.capture_logs()`:**
`libs/logging_config.py:72` sets `cache_logger_on_first_use=True` for production performance. When `tests/libs/test_logging_config.py` runs in the same pytest-xdist worker as our new tests, its call to `setup_logging()` freezes `render_card.logger` with the cached chain — `capture_logs()` silently sees zero events. Patching the module-level `logger` object directly is immune to structlog's cache state and is the standard aiogram-project idiom for log-level assertions.

Then replace the class body:

```python
# --- _edit_message ---


_MODULE = "call_bot.features.trainee.render_card"


class TestEditMessage:
    async def test_edit_success(self) -> None:
        bot = AsyncMock()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
        await _edit_message(bot, 100, 999, "text", kb)
        # Pin the exact call signature to catch mutations of parse_mode or arg order.
        bot.edit_message_text.assert_awaited_once_with(
            "text",
            chat_id=100,
            message_id=999,
            reply_markup=kb,
            parse_mode="HTML",
        )
        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()

    async def test_not_modified_logs_debug_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method="editMessageText",
            message="Bad Request: message is not modified",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        # Exactly one debug call with the expected event name; no warning.
        mock_logger.debug.assert_called_once()
        assert mock_logger.debug.call_args.args[0] == "edit_message_not_modified"
        mock_logger.warning.assert_not_called()

    async def test_not_found_logs_warning_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramNotFound(
            method="editMessageText",
            message="Bad Request: message to edit not found",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        mock_logger.warning.assert_called_once()
        assert mock_logger.warning.call_args.args[0] == "edit_message_not_found"
        mock_logger.debug.assert_not_called()

    async def test_bad_request_logs_warning_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramBadRequest(
            method="editMessageText",
            message="Bad Request: message can't be edited",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        mock_logger.warning.assert_called_once()
        assert mock_logger.warning.call_args.args[0] == "edit_message_bad_request"
        mock_logger.debug.assert_not_called()

    async def test_forbidden_logs_warning_and_returns(self) -> None:
        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramForbiddenError(
            method="editMessageText",
            message="Forbidden: bot was blocked by the user",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with patch(f"{_MODULE}.logger") as mock_logger:
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
        mock_logger.warning.assert_called_once()
        assert mock_logger.warning.call_args.args[0] == "edit_message_forbidden"
        mock_logger.debug.assert_not_called()

    async def test_network_error_propagates(self) -> None:
        """TelegramNetworkError is NOT caught — it propagates for the outer
        fire-and-forget callback to log via exc_info. This matches pre-Phase-86
        behaviour; the callback already logs ``background_render_failed``."""
        from aiogram.exceptions import TelegramNetworkError

        bot = AsyncMock()
        bot.edit_message_text.side_effect = TelegramNetworkError(
            method="editMessageText",
            message="Request timeout error",
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[])

        with pytest.raises(TelegramNetworkError):
            await _edit_message(bot, 100, 999, "text", kb)

        bot.send_message.assert_not_awaited()
        bot.delete_message.assert_not_awaited()
```

Why these tests are mutation-resistant (test-quality skill, rule 2.2):
- `assert_awaited_once_with(...)` pins the call shape — mutations that drop `parse_mode="HTML"` or swap `chat_id`/`message_id` are caught.
- `mock_logger.debug/warning.assert_called_once()` + `.call_args.args[0] == "..."` kills the `debug ↔ warning` swap AND the event-name rename mutation AND the drop of a `return` after the debug log (because if the code falls through to the `warning` branch after a successful `debug`, both mocks register calls — the "other level assert_not_called" assertion catches it).
- Four separate tests for four exception classes (one concept per test). A mutation that removes an `except` clause surfaces as an unhandled exception in the matching test.
- `test_network_error_propagates` pins the pre-mortem decision: `TelegramNetworkError` is intentionally NOT caught (transient, the outer `_on_render_done` callback logs it). A future attempt to add it to the catch list silently without updating this test would fail the test.

- [ ] **Step 2: Run the new tests to verify they fail**

```bash
pytest tests/call_bot/features/trainee/test_render.py::TestEditMessage -v
```

Expected: ImportError or AttributeError — `_edit_message` does not exist yet.

- [ ] **Step 3: Replace `_edit_or_send` with `_edit_message` in `call_bot/features/trainee/render_card.py`**

Remove the `contextlib` import on line 6 and the `RedisTraineeSession` import on line 31 (no longer used). Remove `TelegramAPIError` from the aiogram exceptions import on line 12 — keep `TelegramBadRequest`, `TelegramNotFound`, and add `TelegramForbiddenError`:

```python
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
```

Replace the entire `_edit_or_send` function (lines 248-297) with:

```python
async def _edit_message(
    bot: Bot,
    telegram_id: int,
    msg_id: int,
    text: str,
    kb: InlineKeyboardMarkup,
) -> None:
    """Edit an existing bot message. If edit fails — log and return.

    No fallback send. If the trainee deleted the message or blocked the bot,
    the UI recovers on the next /start (which resets session + re-sends
    onboarding).

    TelegramNetworkError is intentionally NOT caught: transient, and the outer
    fire-and-forget callback already logs it via exc_info.
    """
    try:
        await bot.edit_message_text(
            text,
            chat_id=telegram_id,
            message_id=msg_id,
            reply_markup=kb,
            parse_mode="HTML",
        )
    except TelegramBadRequest as e:
        # aiogram 3.x does not expose a dedicated subclass for the
        # "message is not modified" case — it is a routine no-op when
        # text+keyboard are unchanged (e.g. duplicate refresh clicks),
        # so we detect it via message substring and log at debug to
        # avoid spamming TelegramErrorHandler.
        if "message is not modified" in str(e):
            logger.debug(
                "edit_message_not_modified",
                telegram_id=telegram_id,
                msg_id=msg_id,
            )
            return
        logger.warning(
            "edit_message_bad_request",
            telegram_id=telegram_id,
            msg_id=msg_id,
            error=str(e),
        )
    except TelegramNotFound:
        logger.warning(
            "edit_message_not_found",
            telegram_id=telegram_id,
            msg_id=msg_id,
        )
    except TelegramForbiddenError:
        logger.warning(
            "edit_message_forbidden",
            telegram_id=telegram_id,
            msg_id=msg_id,
        )
```

Leave `render_card` and `fire_and_forget_render` unchanged for now — Task 2 drops their `session` parameter. The current call on line 329 still passes `session`; revert that call to match the new signature in Task 2.

For now, update the single call inside `render_card` to the new name (keep `session` arg for now — Task 2 removes it):

Find line 329:

```python
await _edit_or_send(bot, telegram_id, data.msg_id, full_text, kb, session)
```

Replace with:

```python
await _edit_message(bot, telegram_id, data.msg_id, full_text, kb)
```

Since `_edit_message` no longer accepts `session`, this is the moment `session` inside `render_card` becomes unused. Leave the parameter in the signature for now (Task 2 removes it from the chain so all callers change together).

- [ ] **Step 4: Run the new tests to verify they pass**

```bash
pytest tests/call_bot/features/trainee/test_render.py::TestEditMessage -v
```

Expected: all five tests pass.

- [ ] **Step 5: Commit**

```bash
git add tests/call_bot/features/trainee/test_render.py \
  call_bot/features/trainee/render_card.py
git commit -m "$(cat <<'EOF'
refactor(phase86): rename _edit_or_send → _edit_message, drop fallback

_edit_message tries edit_message_text and logs on failure (debug for
"message is not modified", warning for TelegramBadRequest/TelegramNotFound/
TelegramForbiddenError). No fallback send_message, no msg_id mutation in
Redis. Recovery for a lost message is via /start.

Tests rewritten: 3 deleted (old fallback behaviour), 5 kept/added
(edit_success + 4 × returns_silently per error class).

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Drop `session` from the render chain

**Files:**
- Modify: `call_bot/features/trainee/render_card.py` (`render_card`, `fire_and_forget_render`)
- Modify: `call_bot/features/trainee/render_batch.py` (import, `render_batch_list`, `fire_and_forget_batch_render`)
- Modify: `tests/call_bot/features/trainee/test_background_render.py` (4 test calls)

- [ ] **Step 1: Update `render_card` signature in `call_bot/features/trainee/render_card.py:300-329`**

Replace the whole function with:

```python
async def render_card(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    *,
    webapp_url: str = "",
) -> None:
    """Render contact card. Requires pre-fetched CardData."""
    if data.msg_id is None:
        return

    text, flags = format_card_text(
        data.contact,
        data.call_state,
        data.contact.disposition,
        phones=data.phones,
    )

    parts = [text]
    if flags.calling_text:
        parts.append(flags.calling_text)
    if flags.result_text:
        parts.append(flags.result_text)
    if flags.selected_disposition:
        parts.append(flags.selected_disposition)
    full_text = "\n\n".join(parts)

    kb = build_card_keyboard(data.contact.id, flags, webapp_url=webapp_url)
    await _edit_message(bot, telegram_id, data.msg_id, full_text, kb)
```

Then update `fire_and_forget_render` on lines 346-360 to drop `session`:

```python
def fire_and_forget_render(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    *,
    webapp_url: str = "",
) -> None:
    """Fire render_card as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_card(bot, telegram_id, data, webapp_url=webapp_url),
        name=f"render-{telegram_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)
```

- [ ] **Step 2: Update `call_bot/features/trainee/render_batch.py`**

Update the import on line 10:

```python
from call_bot.features.trainee.render_card import _edit_message
```

If `RedisTraineeSession` is now unused anywhere in the file, delete the import on line 15 too. (It is currently only used in the two signatures we are about to change, so the import will become unused.)

Replace `render_batch_list` (lines 119-142) with:

```python
async def render_batch_list(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    *,
    webapp_url: str = "",
) -> None:
    """Render batch list. Requires pre-fetched data."""
    if not batch:
        text = BatchListTemplates.batch_empty()
        kb = InlineKeyboardMarkup(inline_keyboard=[])
    else:
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(
            batch,
            states,
            flags.all_processed,
            webapp_url=webapp_url,
        )

    await _edit_message(bot, telegram_id, msg_id, text, kb)
```

Replace `fire_and_forget_batch_render` (lines 161-185) with:

```python
def fire_and_forget_batch_render(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    *,
    webapp_url: str = "",
) -> None:
    """Fire render_batch_list as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_batch_list(
            bot,
            telegram_id,
            batch,
            states,
            msg_id,
            webapp_url=webapp_url,
        ),
        name=f"batch-render-{telegram_id}",
    )
    _pending_batch_renders.add(task)
    task.add_done_callback(_on_batch_render_done)
```

- [ ] **Step 3: Update `tests/call_bot/features/trainee/test_background_render.py`**

Remove the `session=AsyncMock(),` kwarg from all 4 calls (lines 32-38, 52-57, 69-75, 96-103, 117-124 — depending on current line numbers). Each `fire_and_forget_render(...)` / `fire_and_forget_batch_render(...)` call loses exactly one line: `session=AsyncMock(),`.

Example diff for the first call:

```python
# Before
fire_and_forget_render(
    bot=AsyncMock(),
    telegram_id=123,
    data=AsyncMock(),
    session=AsyncMock(),
    webapp_url="",
)
# After
fire_and_forget_render(
    bot=AsyncMock(),
    telegram_id=123,
    data=AsyncMock(),
    webapp_url="",
)
```

Apply the same removal to every `fire_and_forget_render(...)` and `fire_and_forget_batch_render(...)` call in the file.

- [ ] **Step 4: Run render + background tests**

```bash
pytest tests/call_bot/features/trainee/test_render.py \
  tests/call_bot/features/trainee/test_background_render.py -v
```

Expected: all pass.

The rest of the suite is still broken (call sites in handlers + webhooks still pass `session`). Do not run the full suite yet; Task 3-6 fix the call sites.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_card.py \
  call_bot/features/trainee/render_batch.py \
  tests/call_bot/features/trainee/test_background_render.py
git commit -m "$(cat <<'EOF'
refactor(phase86): drop session param from render chain

render_card, render_batch_list, fire_and_forget_render, and
fire_and_forget_batch_render no longer need RedisTraineeSession —
_edit_message never persists a new msg_id, so the parameter was
unused at every level. Call-sites in handlers and webhooks are
updated in follow-up commits.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Update trainee card + disposition handlers

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py` (3 handlers)
- Modify: `call_bot/features/trainee/handlers/disposition.py` (1 handler)

- [ ] **Step 1: Update `call_bot/features/trainee/handlers/card.py`**

Delete the import on line 15:

```python
from call_bot.repositories.redis_session import RedisTraineeSession
```

For each of `on_contact`, `on_call`, `on_refresh`:
- Remove the parameter `trainee_session: FromDishka[RedisTraineeSession],` from the signature
- Remove `trainee_session,` argument from the `fire_and_forget_render(...)` call

Example for `on_contact` (lines 29-61):

```python
@router.callback_query(TraineeAction.filter(F.action == "contact"))
@flags.callback_answer(pre=False)
@inject
async def on_contact(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    callback_answer: CallbackAnswer,
    card_fetcher: FromDishka[CardDataFetcher],
    settings: FromDishka[Settings],
) -> None:
    """Show contact card."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    telegram_id = callback.from_user.id

    cid = callback_data.contact_id
    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, cid)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        callback_answer.text = ContactCardTemplates.contact_not_found()
        return

    fire_and_forget_render(
        callback.bot,
        telegram_id,
        data,
        webapp_url=settings.call.webapp_url,
    )
```

Apply the same two edits (drop DI, drop arg) to `on_call` and `on_refresh`.

- [ ] **Step 2: Update `call_bot/features/trainee/handlers/disposition.py`**

Delete the import on line 17:

```python
from call_bot.repositories.redis_session import RedisTraineeSession
```

Remove `trainee_session: FromDishka[RedisTraineeSession],` from `on_disposition` signature (line 61). Remove `trainee_session,` from the `fire_and_forget_render` call (line 120).

- [ ] **Step 3: Run card + disposition handler tests**

```bash
pytest tests/call_bot/features/trainee/test_card_handlers.py \
  tests/call_bot/features/trainee/test_card_refresh.py \
  tests/call_bot/features/trainee/test_disposition_handler.py -v
```

Expected: all pass. These tests are thin-handler tests that don't construct `fire_and_forget_render` directly and don't pass `RedisTraineeSession` explicitly, so they should continue to pass.

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py \
  call_bot/features/trainee/handlers/disposition.py
git commit -m "$(cat <<'EOF'
refactor(phase86): drop RedisTraineeSession DI from card/disposition handlers

on_contact, on_call, on_refresh, on_disposition only used
RedisTraineeSession to forward it to fire_and_forget_render. That
parameter is gone, so the DI is gone too.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Update batch handler call sites

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py` (3 call sites — `on_back`, `on_new_batch`, `on_refresh_batch`)

- [ ] **Step 1: Update `on_back` (`call_bot/features/trainee/handlers/batch.py:145-153`)**

Keep `trainee_session: FromDishka[RedisTraineeSession]` DI — the handler still uses it for `get_batch` and `get_msg_id`. Drop only the `trainee_session` argument from `fire_and_forget_batch_render`:

```python
batch = await trainee_session.get_batch(telegram_id)
msg_id = await trainee_session.get_msg_id(telegram_id)
if batch is not None and msg_id is not None:
    states = await call_state.get_batch_states(telegram_id, batch)
    fire_and_forget_batch_render(
        callback.bot,
        telegram_id,
        batch,
        states,
        msg_id,
        webapp_url=settings.call.webapp_url,
    )
```

- [ ] **Step 2: Update `on_new_batch` (`call_bot/features/trainee/handlers/batch.py:199-210`)**

Drop the `trainee_session` argument from `render_batch_list`:

```python
msg_id = await trainee_session.get_msg_id(telegram_id)
if msg_id is not None:
    states = await call_state.get_batch_states(telegram_id, batch)
    await render_batch_list(
        callback.bot,
        telegram_id,
        batch,
        states,
        msg_id,
        webapp_url=settings.call.webapp_url,
    )
```

- [ ] **Step 3: Update `on_refresh_batch` (`call_bot/features/trainee/handlers/batch.py:238-249`)**

Drop the `trainee_session` argument from `render_batch_list`:

```python
msg_id = await trainee_session.get_msg_id(telegram_id)
if msg_id is not None:
    states = await call_state.get_batch_states(telegram_id, batch)
    await render_batch_list(
        callback.bot,
        telegram_id,
        batch,
        states,
        msg_id,
        webapp_url=settings.call.webapp_url,
    )
```

- [ ] **Step 4: Run batch handler tests**

```bash
pytest tests/call_bot/features/trainee/test_batch_handlers.py \
  tests/call_bot/features/trainee/test_start_handler.py \
  tests/call_bot/features/trainee/test_onboarding_handlers.py -v
```

Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py
git commit -m "$(cat <<'EOF'
refactor(phase86): drop session arg from batch render calls

on_back, on_new_batch, and on_refresh_batch keep RedisTraineeSession
DI (still used for save_batch / get_msg_id) but no longer pass session
to render_batch_list or fire_and_forget_batch_render.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: Update webhook dispatch + handlers

**Files:**
- Modify: `call_bot/api/routes/__init__.py` (`handle_webhook`)
- Modify: `call_bot/api/routes/call_end.py` (`_render_card_best_effort`, `handle_call_end`)
- Modify: `call_bot/api/routes/call_answer.py` (`handle_call_answer`)
- Modify: `tests/call_bot/api/test_unitalk.py` (call helpers, possibly MockHolder)

- [ ] **Step 1: Update `call_bot/api/routes/call_end.py`**

Delete the import on line 20:

```python
from call_bot.repositories.redis_session import RedisTraineeSession
```

Replace `_render_card_best_effort` (lines 79-110) — drop `session` param and arg:

```python
async def _render_card_best_effort(
    *,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    telegram_id: int,
    contact_id: int,
    webapp_url: str,
) -> None:
    """Render card after webhook — best-effort, never breaks response."""
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        _lang_var.set(data.call_state.lang)
        await render_card(
            bot,
            telegram_id,
            data,
            webapp_url=webapp_url,
        )
    except* ContactNotFoundError:
        logger.warning(
            "webhook_contact_not_found",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
    except* Exception:
        logger.exception(
            "webhook_render_failed",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

Update `handle_call_end` signature (lines 113-123) — drop `session: RedisTraineeSession,`:

```python
async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    call_marker: ContactCallMarker,
    settings: Settings,
    redis: Redis,
) -> Response:
```

Update the `_render_card_best_effort` call (lines 205-212) — drop `session=session`:

```python
await _render_card_best_effort(
    card_fetcher=card_fetcher,
    bot=bot,
    telegram_id=telegram_id,
    contact_id=contact_id,
    webapp_url=settings.call.webapp_url,
)
```

- [ ] **Step 2: Update `call_bot/api/routes/call_answer.py`**

Delete the import on line 18:

```python
from call_bot.repositories.redis_session import RedisTraineeSession
```

Update `handle_call_answer` signature (lines 27-36) — drop `session: RedisTraineeSession,`:

```python
async def handle_call_answer(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    settings: Settings,
    redis: Redis,
) -> Response:
```

Update the `render_card` call (lines 77-83) — drop `session,`:

```python
await render_card(
    bot,
    telegram_id,
    data,
    webapp_url=settings.call.webapp_url,
)
```

- [ ] **Step 3: Update `call_bot/api/routes/__init__.py`**

Delete the import on line 17:

```python
from call_bot.repositories.redis_session import RedisTraineeSession
```

Update `handle_webhook` signature (lines 35-43) — drop `session: FromDishka[RedisTraineeSession],`:

```python
@router.post("/webhook/unitalk", dependencies=[Depends(_verify_secret)])
async def handle_webhook(
    payload: CallEndPayload,
    call_state: FromDishka[RedisCallState],
    card_fetcher: FromDishka[CardDataFetcher],
    bot: FromDishka[Bot],
    call_marker: FromDishka[ContactCallMarker],
    settings: FromDishka[Settings],
    redis: FromDishka[Redis],
) -> Response:
```

Drop `session=session,` from the calls to `handle_call_answer` and `handle_call_end` (lines 48-57 and 59-69).

- [ ] **Step 4: Update `tests/call_bot/api/test_unitalk.py`**

The existing file has three session-related surfaces (verified by reading `tests/call_bot/api/test_unitalk.py` lines 67-94 and 112-130):

1. **`MockHolder.__init__` parameter `session: AsyncMock`** (line 67) and the `self._session = session` assignment (line 75).
2. **`MockHolder.session` property** (lines 94-95) returning the stored mock typed as `RedisTraineeSession`.
3. **`handle_call_end(...)` / `handle_call_answer(...)` helper call** that forwards `session=session or AsyncMock()` (line 130).

After the phase, `handle_call_end` and `handle_call_answer` no longer accept `session`. The `RedisTraineeSession` property is then unused by any test code and can be removed to avoid confusion.

Concrete edits:
- Remove the `session: AsyncMock | None = None` / `session: AsyncMock` parameter from the helper function signature (line 112) and from `MockHolder.__init__` (line 67).
- Remove `self._session = session` assignment (line 75).
- Remove the `MockHolder.session` property (lines 93-95 including the decorator if any).
- Remove the `session=session or AsyncMock(),` kwarg from the `handle_call_end`/`handle_call_answer` call (line 130 and any other occurrence).
- Remove the `from call_bot.repositories.redis_session import RedisTraineeSession` import on line 19 if it becomes unused.

Verification:

```bash
rg -n "session" tests/call_bot/api/test_unitalk.py
```

Expected: no remaining `session` references inside MockHolder / helper-function territory. The only matches should be unrelated strings (if any).

- [ ] **Step 5: Run webhook tests**

```bash
pytest tests/call_bot/api/test_unitalk.py -v
```

Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add call_bot/api/routes/__init__.py \
  call_bot/api/routes/call_end.py \
  call_bot/api/routes/call_answer.py \
  tests/call_bot/api/test_unitalk.py
git commit -m "$(cat <<'EOF'
refactor(phase86): drop RedisTraineeSession from webhook dispatch

handle_webhook, handle_call_end, handle_call_answer, and
_render_card_best_effort no longer inject or pass session — the
render chain stopped needing it in Task 2.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 6: Update webapp form endpoint

**Files:**
- Modify: `call_bot/api/routes/webapp/form.py` (`update_form`, `_try_rerender_card`)
- Modify: `tests/call_bot/api/webapp/test_form.py` (if it constructs explicit session mocks)

- [ ] **Step 1: Update `call_bot/api/routes/webapp/form.py`**

Delete the import on line 25:

```python
from call_bot.repositories.redis_session import RedisTraineeSession
```

Drop `session: FromDishka[RedisTraineeSession] = ...,  # type: ignore[assignment]` from `update_form` signature (line 61). Update the `_try_rerender_card` call (lines 97-99) — drop `session`:

```python
await _try_rerender_card(
    user.id, contact_id, card_fetcher, bot, settings,
)
```

Rewrite `_try_rerender_card` signature (lines 104-111) — drop `session`:

```python
async def _try_rerender_card(
    telegram_id: int,
    contact_id: int,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    settings: Settings,
) -> None:
```

Update the inner `render_card` call (lines 119-122) — drop `session,`:

```python
await render_card(
    bot, telegram_id, data,
    webapp_url=settings.call.webapp_url,
)
```

- [ ] **Step 2: Update `tests/call_bot/api/webapp/test_form.py` if needed**

Run:

```bash
rg -n "session" tests/call_bot/api/webapp/test_form.py
```

For each match, drop references that point to `RedisTraineeSession` pass-through in the `update_form` path. Keep references that exist for any other reason (e.g. Dishka provider setup).

- [ ] **Step 3: Run webapp tests**

```bash
pytest tests/call_bot/api/webapp/ -v
```

Expected: all pass.

- [ ] **Step 4: Run the full call_bot + libs suite**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: all passing. If any test still references `_edit_or_send`, old signatures, or passes `session` to render functions — fix it now (it would be a leftover from Tasks 1-6).

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/webapp/form.py \
  tests/call_bot/api/webapp/test_form.py
git commit -m "$(cat <<'EOF'
refactor(phase86): drop session DI from webapp form endpoint

update_form and _try_rerender_card no longer inject or pass
RedisTraineeSession — the render chain stopped needing it.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

### Task 7: Update specs + rules + final verification

**Files:**
- Modify: `docs/call/rules.md`
- Modify: `docs/call/trainee/call.md`
- Modify: `docs/call/trainee/onboarding.md`
- Modify: `docs/call/trainee/batch-list.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Update `docs/call/rules.md`**

Find the section "Одно сообщение, много состояний (trainee)" around line 57-61. Replace line 59:

```markdown
- `_edit_or_send()` — edit; если не получилось — send новое, обновить `msg_id` в Redis
```

with:

```markdown
- `_edit_message()` — edit; при ошибке (удалено пользователем, бот заблокирован, контент не изменился) лог и return. Новое сообщение не создаётся; восстановление — через `/start`
```

- [ ] **Step 2: Update `docs/call/trainee/call.md`**

Find line 181:

```
- Оба рендера безопасны — _edit_or_send graceful
```

Replace with:

```
- Оба рендера безопасны — _edit_message игнорирует ошибки edit (сообщение удалено / бот заблокирован / контент не изменился)
```

- [ ] **Step 3: Update `docs/call/trainee/onboarding.md`**

At the end of the recovery section (or add a new "Восстановление" subsection near the bottom), add:

```markdown
## Восстановление потерянного сообщения

Если trainee удалил сообщение 3 (batch/card): следующие попытки edit упадут с `TelegramNotFound`, `_edit_message` молча залогирует warning и вернётся. Ничего не произойдёт, пока trainee не нажмёт `/start` — это сбросит сессию, удалит все треккнутые msg_id и заново пришлёт три сообщения onboarding.
```

- [ ] **Step 4: Update `docs/call/trainee/batch-list.md`**

Open and scan for any mention of "fallback", "send new message", or "_edit_or_send". If found, replace or delete the paragraph — the new behaviour is edit-only. If nothing relevant is present, add at the end:

```markdown
## Восстановление

При удалении пользователем batch-сообщения edit silently fails — batch показывается заново только после `/start`.
```

- [ ] **Step 5: Update `.claude/rules/handlers.md`**

Find §15 (search for "Edit-or-send fallback"). Replace the entire bullet with:

```markdown
15. **Edit-only message updates** — `_edit_message()` in `render_card.py` tries `edit_message_text()`, catches `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`, logs and returns. No fallback `send_message`. If msg_id becomes stale (user deleted message, bot blocked) — recovery is via `/start`
```

§17 — scan for the `/start preserves batch` description. It states that `/start` deletes all tracked messages and resets onboarding; this is still accurate. No edit needed unless the wording specifically mentions the old fallback.

- [ ] **Step 6: Update `.claude/rules/project-structure.md`**

Search for `_edit_or_send`:

```bash
rg -n "_edit_or_send" .claude/rules/project-structure.md
```

If a match exists (in the render_card.py comment), replace with `_edit_message`.

- [ ] **Step 7: Search for leftover references (pre-mortem guard)**

Any remaining `_edit_or_send` reference or any `session=` that points into a render function signals a missed edit. Fail hard on match.

```bash
# 1) No trace of the old name
rg -n "_edit_or_send" call_bot/ tests/call_bot/ libs/ docs/

# 2) No session passed into render_card / render_batch_list / fire_and_forget_*
rg -n "render_card\s*\([^)]*session" call_bot/ tests/call_bot/
rg -n "render_batch_list\s*\([^)]*session" call_bot/ tests/call_bot/
rg -n "fire_and_forget_(render|batch_render)\s*\([^)]*session" call_bot/ tests/call_bot/

# 3) No lingering RedisTraineeSession in call_end / call_answer / webapp form
rg -n "RedisTraineeSession" call_bot/api/routes/call_end.py \
  call_bot/api/routes/call_answer.py call_bot/api/routes/webapp/form.py \
  call_bot/features/trainee/handlers/card.py \
  call_bot/features/trainee/handlers/disposition.py
```

Expected: **no output from any of the four searches.** If a match remains, fix it in the owning file and re-run.

- [ ] **Step 8: Run full test suite once more**

```bash
pytest tests/call_bot/ tests/libs/ -x -q
```

Expected: clean run.

- [ ] **Step 9: Run ruff + mypy**

```bash
ruff check --fix call_bot/ tests/call_bot/ libs/
ruff format call_bot/ tests/call_bot/ libs/
mypy call_bot/ libs/
```

Expected: no issues. If ruff complains about unused imports — remove them (they should have been removed in Tasks 1-6, but a final pass catches leftovers).

- [ ] **Step 10: Commit**

```bash
git add docs/call/rules.md \
  docs/call/trainee/call.md \
  docs/call/trainee/onboarding.md \
  docs/call/trainee/batch-list.md \
  .claude/rules/handlers.md \
  .claude/rules/project-structure.md
git commit -m "$(cat <<'EOF'
docs(phase86): reflect edit-only message update behaviour

Specs (docs/call/*) and rules (handlers, project-structure) now
describe _edit_message as edit-only with /start recovery, replacing
the old _edit_or_send fallback description.

Co-Authored-By: Claude Opus 4.7 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Self-Review

**1. Spec coverage:**
- ✅ Remove fallback (Task 1)
- ✅ Rename `_edit_or_send` → `_edit_message` (Task 1)
- ✅ Catch `TelegramBadRequest` / `TelegramNotFound` / `TelegramForbiddenError` (Task 1)
- ✅ Debug log for "message is not modified" + warning for others (Task 1, verified by `patch(f"{_MODULE}.logger")` in tests — NOT `capture_logs()` because this project's logging config has `cache_logger_on_first_use=True` which makes `capture_logs()` unreliable under pytest-xdist)
- ✅ Drop `session` from `_edit_message` (Task 1)
- ✅ Drop `session` from `render_card` + `render_batch_list` + `fire_and_forget_*` (Task 2)
- ✅ Drop `RedisTraineeSession` DI from card / disposition handlers (Task 3)
- ✅ Keep DI in batch handlers, drop only the pass-through arg (Task 4)
- ✅ Drop session from webhook dispatch + handlers (Task 5)
- ✅ Drop session from webapp form endpoint (Task 6)
- ✅ Update specs + rules (Task 7)
- ✅ Final leftover-reference search — ripgrep for `_edit_or_send`, render call-site `session=`, and dangling `RedisTraineeSession` imports (Task 7 Step 7)
- ✅ Tests: 1 updated + 5 new `_edit_message` tests with logger-patch log-level assertions (including `test_network_error_propagates` pinning the pre-mortem decision) + updates to `test_background_render.py` + `test_unitalk.py` (concrete edits for `MockHolder.session` property removal) + `test_form.py` (Tasks 1, 2, 5, 6)

**2. Placeholder scan:** No TBD, TODO, "implement later", or "handle appropriate errors" — every step contains concrete code or exact commands.

**3. Type consistency:**
- `_edit_message(bot, telegram_id, msg_id, text, kb) -> None` — consistent in render_card.py, render_batch.py, and all 5 tests.
- `render_card(bot, telegram_id, data, *, webapp_url="") -> None` — consistent across all call sites.
- `render_batch_list(bot, telegram_id, batch, states, msg_id, *, webapp_url="") -> None` — consistent across all call sites.
- `fire_and_forget_render` and `fire_and_forget_batch_render` — same ordering and kwargs in every caller.
- `handle_call_end`, `handle_call_answer`, `handle_webhook` — all drop `session` consistently.
- `_render_card_best_effort`, `_try_rerender_card` — both lose the `session` parameter in the same way.

**4. Pre-plan skill coverage (rule 2.1) — applied during drafting:**
- **error-handling-patterns:** try-block scope is minimal (only `edit_message_text`), `raise X from e` N/A (no re-raising), log OR raise (this is the final handler, so logs only), narrow except types (`TelegramBadRequest`, `TelegramNotFound`, `TelegramForbiddenError`).
- **python-idioms:** guard clause (early `return` on "not modified"), no mutable defaults, `contextlib` import removed with the fallback.
- **async-python-patterns:** fire-and-forget tasks keep `_pending_renders` / `_pending_batch_renders` set + `add_done_callback` (unchanged). No CancelledError catch. No TaskGroup impact.
- **python-layered-architecture:** render is presentation-layer; dropping the `RedisTraineeSession` parameter from the render contract removes a leaked repository dependency — handlers still own Redis, render just edits.
- **python-performance:** no hot-path regression; removing an exception path actually removes a branch.
- **python-design-patterns:** `_edit_message` stays a plain function (no class), matching the "function before class" rule.
- **postgres-patterns / redis-patterns / fastapi-patterns / docker-patterns / docker-networking-images:** unaffected — this phase is presentation-layer.

**5. Post-draft skill review (rule 2.2) — issues found + fixes applied inline:**
- **structured-logging:** snake_case event names (`edit_message_not_modified`, `edit_message_bad_request`, `edit_message_not_found`, `edit_message_forbidden`); structured kwargs (`telegram_id`, `msg_id`, `error=str(e)`); no PII (Telegram error text contains no phone/name/email); `debug` chosen for the routine "not modified" no-op to avoid spamming `TelegramErrorHandler` (which captures ERROR+); `warning` for the real edit failures. `logger.warning(...)` without `exc_info` since these are expected, not unexpected.
- **tighten-types:** dropping `session: RedisTraineeSession` from 5 function signatures tightens the contract (no unused parameter). No loose `Any` added. All signatures fully typed.
- **try-except:** 1 `try/except` in `_edit_message`. Scope = a single `await bot.edit_message_text(...)` (minimal). Specific aiogram exception types — not bare `Exception`. The `"message is not modified" in str(e)` branch **is** a stringly-typed contract (pre-mortem below) — documented with an inline code comment explaining why (aiogram 3.x has no subclass for it). Handler masks failure by design (spec) — logged so it's never invisible. `TelegramNetworkError` intentionally NOT caught (transient, pre-existing behaviour preserved) — pinned by `test_network_error_propagates`.
- **pre-mortem — fragilities identified and guarded:**
  1. *String match on Telegram error text* — if Telegram changes the wording of "message is not modified", the check flips every no-op to `warning`. Mitigation: inline code comment (Task 1 Step 3) + `test_not_modified_logs_debug_and_returns` pins current behaviour. If wording changes, tests still pass (they synthesize the current text), but production logs would shift up — acceptable since `TelegramErrorHandler` filters by ERROR+ only.
  2. *Silent msg_id staleness* — if Redis loses the session (e.g. flush), edits fail silently forever until user `/start`s. Documented explicitly in `docs/call/trainee/onboarding.md` (Task 7 Step 3).
  3. *Forgotten call site* — a new caller passing `session=...` gets a `TypeError` at runtime. Guarded by Task 7 Step 7 (ripgrep sweep) and Task 7 Step 8 (full suite + mypy).
  4. *`TelegramNetworkError` escapes `_edit_message`* — propagates to `_on_render_done`, logged at ERROR via `exc_info=...`. Lands in Telegram error topic as a transient blip. Pre-existing behaviour (old `_edit_or_send` also didn't catch it). Pinned by `test_network_error_propagates` — a future silent decision to swallow network errors would fail that test and trigger review.
  5. *`capture_logs()` incompatibility with project's `cache_logger_on_first_use=True`* — identified during skill audit, replaced with `patch(f"{_MODULE}.logger")` pattern which is immune to structlog's global cache state.
- **python-testing-strategies:** `asyncio_mode = "auto"` project config means tests are `async def test_...` with no marker — correct per `CLAUDE.md`. Tests mock at the service boundary (`bot = AsyncMock()`), not internals. One concept per test. No `time.sleep`.
- **test-quality:** `test_edit_success` pins the call signature via `assert_awaited_once_with(...)` — catches mutations of `parse_mode`, `chat_id`, `reply_markup`. Each exception test asserts the log level by patching the module-level `logger` and checking `mock_logger.<level>.assert_called_once()` + `.call_args.args[0] == "<event_name>"` + the other level's `assert_not_called()`. This combination catches: (a) `debug ↔ warning` swap, (b) event-name renames, (c) missing `return` after `logger.debug(...)` (which would trigger both `debug` AND `warning`). Removing any `except` clause makes the corresponding test raise unhandled — caught by pytest.

**6. Mandatory rules (from `.claude/rules/development-plan.md` §1.1, §1.2, §1.3):**
- §1.1 Specs are business logic → Task 7 updates specs in `docs/call/` (4 files) explicitly.
- §1.2 Phase ↔ Rules sync → Task 7 updates `.claude/rules/handlers.md` and `.claude/rules/project-structure.md`.
- §1.3 English only → this plan is in English.

---

## Execution Handoff

After this plan is applied, run the post-work sequence per `.claude/rules/development-plan.md` §3.2:

1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test-quality` — hypothesis + manual mutation
3. `/audit` — complexity, dead code, security, typing, error handling
4. `/pr-review-toolkit:review-pr` — multi-agent diff review
5. `/commit` — already done per task (no single large commit)
6. `/progress` — update `PROGRESS.md`
