# Phase 55: Remove Poller + /start Resumes Batch + TelegramErrorHandler

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove CallPollerService (dead code — webhook delivers 100% of results). Change `/start` so trainee continues from where she left off. Replace Sentry with direct TelegramErrorHandler. Reduce calling flag TTL to 1 min.

**Architecture:** Four independent parts: (A) delete poller + all references, (B) `/start` preserves `last_contact_id` cursor, (C) TTL change, (D) replace Sentry with TelegramErrorHandler logging handler. Parts A and D are deletions + new code. Part B modifies session/handler logic. Part C is a constant change.

**Tech Stack:** Python 3.13, aiogram, Redis, FastAPI, structlog, stdlib logging

---

## File Map

| Action | File | Purpose |
|--------|------|---------|
| Delete | `call_bot/services/call_poller.py` | CallPollerService (260 lines) |
| Delete | `call_bot/common/active_pollers.py` | Poller registry |
| Delete | `call_bot/providers/call_poller.py` | CallPollerProvider |
| Delete | `call_bot/features/topic/handlers/monitor.py` | Poller monitor handler (dead without pollers) |
| Delete | `call_bot/features/topic/templates/monitor.py` | Monitor templates |
| Delete | `libs/api/routes/sentry.py` | Sentry webhook route |
| Delete | `tests/call_bot/services/test_call_poller.py` | Poller tests |
| Delete | `tests/call_bot/common/test_active_pollers.py` | Active pollers tests |
| Delete | `tests/call_bot/features/trainee/test_lifecycle.py` | Poller restore test |
| Delete | `tests/call_bot/features/topic/handlers/test_monitor.py` | Monitor handler tests |
| Delete | `tests/libs/api/test_sentry.py` | Sentry route tests |
| Create | `libs/common/telegram_error_handler.py` | TelegramErrorHandler + setup function |
| Create | `tests/libs/common/test_telegram_error_handler.py` | Tests for error handler |
| Modify | `call_bot/services/protocols.py` | Remove `CallPollerEnsurer`, `CallHistoryReader` |
| Modify | `call_bot/providers/unitalk.py` | Remove `CallHistoryReader` from `AnyOf` |
| Modify | `tests/call_bot/providers/test_providers.py` | Remove `CallPollerProvider` references |
| Modify | `tests/call_bot/features/trainee/test_start.py` | Update tests for removed `has_active_call` guard + `reset_keep_cursor` |
| Modify | `call_bot/features/trainee/handlers/card.py` | Remove poller imports + calls |
| Modify | `call_bot/features/trainee/handlers/start.py` | Remove poller + active_call guard, use `reset_keep_cursor` |
| Modify | `call_bot/features/trainee/handlers/batch.py` | Use saved `last_contact_id` in `on_understood` |
| Modify | `call_bot/features/trainee/__init__.py` | Remove `restore_active_pollers` startup |
| Modify | `call_bot/features/topic/handlers/__init__.py` | Remove monitor router |
| Modify | `call_bot/features/topic/menu.py` | Remove "pollers" menu item |
| Modify | `call_bot/features/topic/templates/__init__.py` | Remove MonitorTemplates re-export |
| Modify | `call_bot/repositories/redis_session.py` | Add `reset_keep_cursor()` |
| Modify | `call_bot/repositories/redis_call_state.py` | `_CALLING_TTL = 60` |
| Modify | `main.py` | Remove sentry_sdk, add TelegramErrorHandler |
| Modify | `api_main.py` | Remove sentry_sdk + sentry route, add TelegramErrorHandler |
| Modify | `libs/config.py` | Remove `sentry_dsn`, `sentry_webhook_secret` |
| Modify | `pyproject.toml` | Remove `sentry-sdk` dependency |
| Modify | `.env`, `.env.test`, `.env.example` | Remove SENTRY_DSN, SENTRY_WEBHOOK_SECRET |
| Modify | `.github/workflows/deploy.yml` | Remove SENTRY_DSN, SENTRY_WEBHOOK_SECRET |
| Modify | `tests/call_bot/scenarios/test_manager_flow.py` | Remove poller_ensurer from MockHolder |
| Modify | `tests/call_bot/api/test_app.py` | Remove sentry route import |

---

## Task 1: Delete Poller Files + Remove Protocols

**Files:**
- Delete: `call_bot/services/call_poller.py`
- Delete: `call_bot/common/active_pollers.py`
- Delete: `call_bot/providers/call_poller.py`
- Delete: `tests/call_bot/services/test_call_poller.py`
- Delete: `tests/call_bot/common/test_active_pollers.py`
- Modify: `call_bot/services/protocols.py` — remove `CallPollerEnsurer` and `CallHistoryReader`

### protocols.py after edit

Remove `CallHistoryReader` (lines 41-47) and `CallPollerEnsurer` (lines 50-62). Remove unused TYPE_CHECKING imports (`HistoryCallEntry`). Keep: `CallInitiator`, `BatchFetcher`, `CsvImporter`, `CardDataFetcher`, `PassportRecognizer`.

- [ ] **Step 1:** Delete the 3 source files: `call_bot/services/call_poller.py`, `call_bot/common/active_pollers.py`, `call_bot/providers/call_poller.py`
- [ ] **Step 2:** Delete the 2 test files: `tests/call_bot/services/test_call_poller.py`, `tests/call_bot/common/test_active_pollers.py`
- [ ] **Step 3:** Edit `call_bot/services/protocols.py` — remove `CallPollerEnsurer`, `CallHistoryReader`, and `HistoryCallEntry` import
- [ ] **Step 4:** Edit `call_bot/providers/unitalk.py` — remove `CallHistoryReader` from import and from `AnyOf[UnitalkService, CallInitiator, CallHistoryReader]` → `AnyOf[UnitalkService, CallInitiator]`
- [ ] **Step 5:** Edit `tests/call_bot/providers/test_providers.py` — remove `CallPollerProvider` import and references from provider type assertions
- [ ] **Step 6:** Run `pytest tests/call_bot/services/ tests/call_bot/common/ tests/call_bot/providers/ -v --no-header -q` — verify no import errors
- [ ] **Step 7:** Commit: `refactor: delete CallPollerService and active_pollers registry`

---

## Task 2: Remove Poller from Card Handlers

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`

### Changes in card.py

1. Remove import: `from call_bot.common.active_pollers import cancel_poller`
2. Remove import: `CallPollerEnsurer` from protocols import
3. In `on_call` handler: remove `poller_ensurer: FromDishka[CallPollerEnsurer]` parameter, remove `cancel_poller(contact_id)` call (line 152), remove `poller_ensurer.ensure_polling(...)` block (lines 153-159)
4. In `on_retry` handler: remove `poller_ensurer: FromDishka[CallPollerEnsurer]` parameter, remove `cancel_poller(contact_id)` call (line 196), remove `poller_ensurer.ensure_polling(...)` block (lines 229-235)

After: `on_call` calls `direct_call()`, sets `call_state.set_calling()`, renders card, logs. No poller. Webhook delivers result.

- [ ] **Step 1:** Edit `card.py` — remove all poller imports, parameters, and calls
- [ ] **Step 2:** Run `ruff check call_bot/features/trainee/handlers/card.py` — verify clean
- [ ] **Step 3:** Commit: `refactor: remove poller from card handlers (webhook-only)`

---

## Task 3: Remove Poller from /start and Trainee Startup

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/__init__.py`
- Delete: `tests/call_bot/features/trainee/test_lifecycle.py`

### start.py changes

1. Remove import: `from call_bot.common.active_pollers import cancel_poller, get_active_pollers`
2. Remove the "Cancel stale pollers" loop (lines 38-41)
3. (Part B changes will be done in Task 5 — keep `session.reset()` for now)

### __init__.py changes

Remove the entire `on_startup` function (lines 43-51). Replace with simple log:

```python
@router.startup()
async def on_startup(**kwargs: object) -> None:
    logger.info("trainee_startup_complete")
```

- [ ] **Step 1:** Edit `start.py` — remove active_pollers imports and cancel loop
- [ ] **Step 2:** Edit `__init__.py` — simplify startup (remove poller restore, keep log)
- [ ] **Step 3:** Delete `tests/call_bot/features/trainee/test_lifecycle.py`
- [ ] **Step 4:** Run `pytest tests/call_bot/features/trainee/ -v --no-header -q` — verify pass
- [ ] **Step 5:** Commit: `refactor: remove poller from /start and trainee startup`

---

## Task 4: Remove Poller Monitor from Topic

**Files:**
- Delete: `call_bot/features/topic/handlers/monitor.py`
- Delete: `call_bot/features/topic/templates/monitor.py`
- Delete: `tests/call_bot/features/topic/handlers/test_monitor.py`
- Modify: `call_bot/features/topic/handlers/__init__.py` — remove monitor import + include
- Modify: `call_bot/features/topic/menu.py` — remove "pollers" menu item
- Modify: `call_bot/features/topic/templates/__init__.py` — remove MonitorTemplates re-export (if present)

### handlers/__init__.py after edit

Remove `from call_bot.features.topic.handlers.monitor import create_router as create_monitor_router` and `router.include_router(create_monitor_router())`.

### menu.py after edit

Remove `from call_bot.features.topic.templates.monitor import MonitorTemplates` and the `MenuItem(action="pollers", ...)` entry from `MENU_ITEMS`.

- [ ] **Step 1:** Delete the 3 files (monitor handler, templates, test)
- [ ] **Step 2:** Edit `handlers/__init__.py` — remove monitor router
- [ ] **Step 3:** Edit `menu.py` — remove pollers menu item and MonitorTemplates import
- [ ] **Step 4:** Edit `templates/__init__.py` — remove MonitorTemplates re-export if present
- [ ] **Step 5:** Run `pytest tests/call_bot/features/topic/ -v --no-header -q` — verify pass
- [ ] **Step 6:** Commit: `refactor: remove poller monitor from topic menu`

---

## Task 5: /start Resumes Batch Position (Part B)

**Files:**
- Modify: `call_bot/repositories/redis_session.py` — add `reset_keep_cursor()`
- Modify: `call_bot/features/trainee/handlers/start.py` — use new method, remove active_call guard
- Modify: `call_bot/features/trainee/handlers/batch.py` — check saved cursor in `on_understood`

### redis_session.py — add method

```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def reset_keep_cursor(self, telegram_id: int) -> None:
    """Reset session but preserve last_contact_id for batch resume."""
    key = self._key(telegram_id)
    async with self._redis.pipeline(transaction=False) as pipe:
        pipe.hdel(key, "batch", "msg_id")
        pipe.expire(key, _TTL_SECONDS)
        await pipe.execute()
    logger.info("session_reset_keep_cursor", telegram_id=telegram_id)
```

### start.py — final state of cmd_start

```python
async def cmd_start(
    message: Message,
    session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
) -> None:
    assert message.from_user is not None
    telegram_id = message.from_user.id

    # Partial reset — keep last_contact_id for batch resume
    await session.reset_keep_cursor(telegram_id)
    await call_state.reset(telegram_id)

    # Message 1: instruction (stays permanently)
    await message.answer(OnboardingTemplates.help_instruction())

    # Message 2: "Understood" button (will be edited -> batch -> card)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text=OnboardingTemplates.btn_understood(),
            callback_data=TraineeAction(action="understood").pack(),
        ),
    ]])
    msg = await message.answer(
        OnboardingTemplates.ready_prompt(),
        reply_markup=kb,
    )
    await session.save_msg_id(telegram_id, msg.message_id)
    logger.info("start_onboarding_sent", telegram_id=telegram_id)
```

Changes from current: removed `has_active_call` guard, removed poller cancel loop, replaced `session.reset()` with `session.reset_keep_cursor()`.

### batch.py — on_understood change

Replace the `calc_start_position` block with cursor-first logic:

```python
async def on_understood(
    callback: CallbackQuery,
    session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    manager_reader: FromDishka[ManagerRoleReader],
) -> None:
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    # Resume from saved cursor if exists (returning trainee)
    last_id = await session.get_last_contact_id(telegram_id)
    if last_id is None:
        # New trainee — compute start position from spread
        managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
        managers_sorted = sorted(managers, key=attrgetter("id"))
        manager_index = next(
            (i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id),
            None,
        )
        if manager_index is None:
            await callback.answer()
            return
        last_id = await batch_service.calc_start_position(
            manager_index=manager_index, manager_count=len(managers_sorted),
        )

    try:
        contacts = await batch_service.get_batch(last_contact_id=last_id)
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
        states = await call_state.get_batch_states(telegram_id, batch)
        await render_batch_list(
            callback.bot, telegram_id, batch, states, msg_id, session,
        )
    await callback.answer()
```

Key change: check `get_last_contact_id()` first. If exists → use as cursor (returning trainee, skip old batch). If None → compute `calc_start_position` (new trainee).

- [ ] **Step 1:** Add `reset_keep_cursor()` to `redis_session.py`
- [ ] **Step 2:** Edit `start.py` — remove `has_active_call` guard, use `reset_keep_cursor()`
- [ ] **Step 3:** Edit `batch.py` — cursor-first logic in `on_understood`
- [ ] **Step 4:** Update `tests/call_bot/features/trainee/test_start.py` — delete `TestStartCallProtection` class (tests removed guard), update `test_start_resets_session_and_call_state` to assert `session.reset_keep_cursor` instead of `session.reset`
- [ ] **Step 5:** Update `tests/call_bot/scenarios/test_manager_flow.py` — delete `test_start_blocked_during_active_call` test (tests removed behavior)
- [ ] **Step 6:** Remove `AccessTemplates.start_blocked()` from `call_bot/features/trainee/templates/access.py` (dead code — only caller removed)
- [ ] **Step 7:** Update `call_bot/features/trainee/templates/onboarding.py` — rewrite "Если что-то пошло не так" section in `help_instruction()`:

Russian (replace lines 33-35):
```
"━━ Если что-то пошло не так ━━\n"
"• Карточка не обновилась после звонка — подождите минуту и нажмите /start\n"
"• Бот даст вам следующие 10 контактов — вы не потеряете прогресс"
```

Uzbek (replace lines 55-57):
```
"━━ Muammo bo'lsa ━━\n"
"• Qo'ng'iroqdan keyin karta yangilanmasa — 1 daqiqa kuting va /start bosing\n"
"• Bot keyingi 10 ta kontaktni beradi — progress yo'qolmaydi"
```

- [ ] **Step 8:** Run `pytest tests/call_bot/features/trainee/ tests/call_bot/repositories/ tests/call_bot/scenarios/ -v --no-header -q`
- [ ] **Step 9:** Commit: `feat: /start resumes batch from last position`

---

## Task 6: Reduce Calling TTL (Part C)

**Files:**
- Modify: `call_bot/repositories/redis_call_state.py:19`

Change: `_CALLING_TTL = 660` → `_CALLING_TTL = 60`

Comment: `# 1 min — safety net for missed webhook (was 11 min for poller)`

- [ ] **Step 1:** Edit `redis_call_state.py` — change TTL
- [ ] **Step 2:** Commit: `feat: reduce calling flag TTL to 1 min (poller removed)`

---

## Task 7: TelegramErrorHandler (Part D — TDD)

**Files:**
- Create: `libs/common/telegram_error_handler.py`
- Create: `tests/libs/common/test_telegram_error_handler.py`

### Implementation

```python
"""Logging handler — sends ERROR+ logs to Telegram error topic."""

import asyncio
import logging
import traceback
from datetime import UTC, datetime

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError


class TelegramErrorHandler(logging.Handler):
    """Sends ERROR/CRITICAL logs to a Telegram forum topic via Bot."""

    __slots__ = ("_bot", "_chat_id", "_topic_id", "_last_error", "_pending")

    def __init__(self, bot: Bot, chat_id: int, topic_id: int) -> None:
        super().__init__(level=logging.ERROR)
        self._bot = bot
        self._chat_id = chat_id
        self._topic_id = topic_id
        self._last_error: str | None = None
        self._pending: set[asyncio.Task[None]] = set()

    def emit(self, record: logging.LogRecord) -> None:
        try:
            task = asyncio.create_task(self._send(record))
            self._pending.add(task)
            task.add_done_callback(self._pending.discard)
        except RuntimeError:
            pass  # no event loop

    async def _send(self, record: logging.LogRecord) -> None:
        try:
            text = self._format_record(record)
            if text == self._last_error:
                return
            self._last_error = text
            await self._bot.send_message(
                chat_id=self._chat_id,
                message_thread_id=self._topic_id,
                text=text,
                parse_mode="HTML",
            )
        except TelegramAPIError:
            pass

    @staticmethod
    def _format_record(record: logging.LogRecord) -> str:
        ts = datetime.now(tz=UTC).strftime("%H:%M:%S")
        loc = f"{record.filename}:{record.lineno}"
        parts = [
            f"<b>{record.levelname}</b> {ts}",
            f"<code>{loc}</code>",
            f"<code>{record.getMessage()}</code>",
        ]
        if record.exc_info and record.exc_info[0] is not None:
            tb = "".join(traceback.format_exception(*record.exc_info))
            if len(tb) > 2000:
                tb = tb[:1000] + "\n...\n" + tb[-1000:]
            parts.append(f"<pre>{tb}</pre>")
        msg = "\n".join(parts)
        return msg[:4000] if len(msg) > 4000 else msg


def setup_telegram_error_handler(
    bot: Bot, chat_id: int, topic_id: int,
) -> None:
    """Attach TelegramErrorHandler to root logger. No-op if chat_id=0."""
    if not chat_id or not topic_id:
        return
    logging.getLogger().addHandler(
        TelegramErrorHandler(bot, chat_id, topic_id),
    )
```

### Tests

Test `_format_record` as unit tests (direct calls). Test `setup_telegram_error_handler` checks handler attachment. Test `emit` with mocked `asyncio.create_task`.

| Test | Asserts |
|------|---------|
| `test_format_includes_level_and_location` | Output contains `<b>ERROR</b>` and `<code>file:line</code>` |
| `test_format_includes_traceback` | With exc_info → `<pre>Traceback...</pre>` |
| `test_format_truncates_long_traceback` | Traceback > 2000 chars → truncated with `...` |
| `test_format_no_traceback_without_exc_info` | Without exc_info → no `<pre>` |
| `test_format_truncates_at_4000` | Very long message → max 4000 chars |
| `test_setup_attaches_handler` | After setup, root logger has TelegramErrorHandler |
| `test_setup_noop_if_no_chat_id` | chat_id=0 → no handler added |
| `test_duplicate_suppression` | Same message twice → `_send` called once |

- [ ] **Step 1:** Create `tests/libs/common/test_telegram_error_handler.py` with all tests
- [ ] **Step 2:** Run tests — verify FAIL (module not found)
- [ ] **Step 3:** Create `libs/common/telegram_error_handler.py`
- [ ] **Step 4:** Run tests — verify all PASS
- [ ] **Step 5:** Commit: `feat: add TelegramErrorHandler for direct error logging`

---

## Task 8: Replace Sentry with TelegramErrorHandler in Entry Points

**Files:**
- Modify: `main.py` — remove sentry_sdk, add error handler
- Modify: `api_main.py` — remove sentry_sdk + sentry route, add error handler
- Delete: `libs/api/routes/sentry.py`
- Delete: `tests/libs/api/test_sentry.py`
- Modify: `libs/config.py` — remove `sentry_dsn`, `sentry_webhook_secret`
- Modify: `pyproject.toml` — remove `sentry-sdk>=2.0`
- Modify: `.env`, `.env.test`, `.env.example` — remove SENTRY_DSN, SENTRY_WEBHOOK_SECRET
- Modify: `.github/workflows/deploy.yml` — remove SENTRY_DSN, SENTRY_WEBHOOK_SECRET lines
- Modify: `tests/call_bot/api/test_app.py` — remove sentry route import

### main.py changes

1. Remove `import sentry_sdk`
2. Remove `if settings.sentry_dsn: sentry_sdk.init(...)` block (lines 38-43)
3. Add after `bot = await container.get(Bot)`:
```python
from libs.common.telegram_error_handler import setup_telegram_error_handler
setup_telegram_error_handler(bot, settings.error_topic_group_id, settings.error_topic_id)
```

### api_main.py changes

1. Remove `import sentry_sdk`
2. Remove `if settings.sentry_dsn: sentry_sdk.init(...)` block (lines 55-60)
3. Remove `from libs.api.routes import health, sentry` → `from libs.api.routes import health`
4. Remove `app.include_router(sentry.router)` (line 67)
5. Add after container creation, before `setup_dishka`:
```python
from aiogram import Bot
from libs.common.telegram_error_handler import setup_telegram_error_handler
bot = await container.get(Bot)
setup_telegram_error_handler(bot, settings.error_topic_group_id, settings.error_topic_id)
```
Wait — `create_app()` is sync, can't await. Instead, add to lifespan:
```python
# In lifespan, after logger.info("api_starting"):
from libs.common.telegram_error_handler import setup_telegram_error_handler
from aiogram import Bot
bot = await app.state.dishka_container.get(Bot)
setup_telegram_error_handler(bot, settings.error_topic_group_id, settings.error_topic_id)
```

### libs/config.py changes

Remove from `Settings`:
- `sentry_dsn: str = ""` (line 71)
- `sentry_webhook_secret: str = ""` (line 72)
- Comment `# Sentry error monitoring` (line 70)
- Update comment above error_topic fields: `# Error topic for error alerts → Telegram`

### deploy.yml changes

Remove lines:
- `SENTRY_DSN=${{ secrets.SENTRY_DSN }}`
- `SENTRY_WEBHOOK_SECRET=${{ secrets.SENTRY_WEBHOOK_SECRET }}`
- Remove SENTRY_DSN and SENTRY_WEBHOOK_SECRET from comments at top

- [ ] **Step 1:** Delete `libs/api/routes/sentry.py` and `tests/libs/api/test_sentry.py`
- [ ] **Step 2:** Edit `main.py` — remove sentry, add error handler
- [ ] **Step 3:** Edit `api_main.py` — remove sentry + sentry route, add error handler in lifespan
- [ ] **Step 4:** Edit `libs/config.py` — remove sentry fields
- [ ] **Step 5:** Edit `pyproject.toml` — remove `sentry-sdk>=2.0`
- [ ] **Step 6:** Edit `.env`, `.env.test`, `.env.example` — remove SENTRY_DSN, SENTRY_WEBHOOK_SECRET
- [ ] **Step 7:** Edit `.github/workflows/deploy.yml` — remove SENTRY_DSN, SENTRY_WEBHOOK_SECRET
- [ ] **Step 8:** Edit `tests/call_bot/api/test_app.py` — remove sentry route import if present
- [ ] **Step 9:** Run `pytest tests/call_bot/api/ tests/libs/ -v --no-header -q` — verify pass
- [ ] **Step 10:** Commit: `refactor: replace Sentry with TelegramErrorHandler`

---

## Task 9: Update Scenario Tests

**Files:**
- Modify: `tests/call_bot/scenarios/test_manager_flow.py` — remove `CallPollerEnsurer` from MockHolder + TestProvider

Remove:
- `CallPollerEnsurer` import from protocols
- `self.poller_ensurer = AsyncMock(spec=CallPollerEnsurer)` from MockHolder
- `poller_ensurer()` provide method from ScenarioProvider

- [ ] **Step 1:** Edit `test_manager_flow.py` — remove all poller references
- [ ] **Step 2:** Run `pytest tests/call_bot/scenarios/ -v --no-header -q` — verify pass
- [ ] **Step 3:** Commit: `test: remove poller from scenario tests`

---

## Task 10: Update Rules + Final Verification

**Files to update:**
- `.claude/rules/project-structure.md` — remove `call_poller.py`, `active_pollers.py`, `call_poller provider`, `monitor.py`, `sentry.py`; add `telegram_error_handler.py`
- `.claude/rules/handlers.md` — remove rule #16 (poller task lifecycle)
- `.claude/rules/error-handling.md` — rule #3: replace Sentry with TelegramErrorHandler; remove rule #8 (background poller error handling)
- `.claude/rules/main.md` — remove `sentry_sdk.init()` from boot order, remove `restore_active_pollers` from startup, add `setup_telegram_error_handler` to boot order
- `.claude/rules/async.md` — remove poller task references
- `.claude/rules/dependency-injection.md` — remove rule #14 sentry route mention, remove CallPollerProvider

- [ ] **Step 1:** Update all rules files
- [ ] **Step 2:** Run full test suite: `pytest -x --no-header -q`
- [ ] **Step 3:** Run `ruff check . && mypy main.py api_main.py libs/common/telegram_error_handler.py`
- [ ] **Step 4:** Commit: `docs: update rules for Phase 55`

---

## Scope

~400 lines deleted, ~80 lines new, ~50 lines changed. Full cycle: /lint → /test → /commit → /progress.

**Manual post-deploy step:** Delete Sentry Internal Integration "Telegram Error Alerts" and alert rule "Errors to Telegram" from Sentry UI.
