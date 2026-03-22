# Phase 46: Sentry + notify_error Removal — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the manual `notify_error_topic` error notification mechanism with Sentry SDK, simplifying error middleware and removing 6+ files of notification plumbing.

**Architecture:** `sentry_sdk.init()` in both processes (bot polling + FastAPI webhook). Sentry auto-discovers `LoggingIntegration` (captures `logger.exception`/`logger.error` → Sentry events) and `FastApiIntegration` (request context on API errors). All existing `logger.exception()` calls already capture to Sentry — we just remove the manual Telegram notification layer on top.

**Tech Stack:** sentry-sdk 2.x (auto-discovered integrations), structlog (unchanged), FastAPI, aiogram

---

## Summary of Changes

| Action | File | What changes |
|--------|------|-------------|
| Modify | `pyproject.toml` | Add `sentry-sdk>=2.0` |
| Modify | `libs/config.py` | Add `sentry_dsn` to `Settings`, `sentry_webhook_secret` to `CallBotConfig` |
| Modify | `main.py` | Add `sentry_sdk.init()`, remove `_notify_errors` closure, remove `notify` param |
| Modify | `call_bot/api/main.py` | Add `sentry_sdk.init()` |
| Modify | `libs/middleware/dispatcher/error_handler.py` | Remove `_notify` field and `NotifyCallback` type |
| Modify | `libs/middleware/__init__.py` | Remove `notify` param from `get_global_middleware()`, remove `NotifyCallback` |
| Modify | `call_bot/services/call_poller.py` | Remove `notify_error_topic` import/calls, remove `_settings` dep |
| Modify | `call_bot/providers/call_poller.py` | Remove `Settings` dep |
| Modify | `call_bot/features/trainee/handlers/card.py` | Upgrade `on_call_impl()` logging for infra errors, remove `notify_error_topic` |
| Modify | `call_bot/api/routes/unitalk.py` | Remove `notify_error_topic`, remove `settings` from handler signature |
| Delete | `libs/common/notify_error.py` | Entire file (Sentry replaces) |
| Delete | `tests/common/test_notify_error.py` | Tests for deleted file |
| Modify | `tests/middleware/test_error_handler.py` | Remove notify callback tests |
| Modify | `tests/services/test_call_poller.py` | Remove `_NOTIFY` patch |
| Modify | `tests/api/test_unitalk.py` | Remove notify assertion, remove `settings` from handler mock |
| Modify | `.claude/rules/project-structure.md` | Remove `notify_error.py` entry |
| Modify | `.claude/rules/error-handling.md` | Sentry replaces `notify_error_topic` |
| Modify | `.claude/rules/middleware.md` | No notify callback |
| Modify | `.claude/rules/main.md` | Add `sentry_sdk.init()` to boot order |
| Modify | `.claude/rules/dependency-injection.md` | Update CallPollerService deps (no Settings) |

---

### Task 1: Add sentry-sdk dependency + Settings fields

**Files:**
- Modify: `pyproject.toml`
- Modify: `libs/config.py`

- [ ] **Step 1: Add sentry-sdk to pyproject.toml**

In `pyproject.toml` dependencies list, add:

```python
"sentry-sdk>=2.0",
```

- [ ] **Step 2: Add sentry_dsn to Settings**

In `libs/config.py`, add to `Settings` class (after `redis_url`):

```python
# Sentry error monitoring
sentry_dsn: str = ""
```

- [ ] **Step 3: Add sentry_webhook_secret to CallBotConfig**

In `libs/config.py`, add to `CallBotConfig` class (after `webhook_port`):

```python
# Sentry alert webhook (used by future Sentry → Telegram forwarding route)
sentry_webhook_secret: str = ""
```

- [ ] **Step 4: Install dependency**

Run: `uv sync`

- [ ] **Step 5: Verify Settings parse correctly**

Run: `python -c "from libs.config import Settings; s = Settings(bot_token='t', supabase_url='http://x', supabase_key='k', debug=True); print(s.sentry_dsn, s.call.sentry_webhook_secret)"`
Expected: empty strings, no error.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml libs/config.py uv.lock
git commit -m "feat: add sentry-sdk dependency and sentry_dsn/sentry_webhook_secret settings"
```

---

### Task 2: Add sentry_sdk.init() to both processes

**Files:**
- Modify: `main.py`
- Modify: `call_bot/api/main.py`

- [ ] **Step 1: Add sentry init to bot main.py**

In `main.py`, add import at top:

```python
import sentry_sdk
```

In `main()`, after `setup_logging(json_logs=not settings.debug)` and before `logger.info("bot_starting")`:

```python
if settings.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment="development" if settings.debug else "production",
        send_default_pii=False,
    )
```

- [ ] **Step 2: Add sentry init to FastAPI api/main.py**

In `call_bot/api/main.py`, add import at top:

```python
import sentry_sdk
```

In `create_app()`, after `setup_logging(json_logs=not settings.debug)` and before `app = FastAPI(...)`:

```python
if settings.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment="development" if settings.debug else "production",
        send_default_pii=False,
    )
```

- [ ] **Step 3: Verify import works**

Run: `python -c "import sentry_sdk; print(sentry_sdk.VERSION)"`
Expected: version string, no error.

- [ ] **Step 4: Commit**

```bash
git add main.py call_bot/api/main.py
git commit -m "feat: add sentry_sdk.init() to bot and FastAPI processes"
```

---

### Task 3: Simplify TelegramErrorMiddleware — remove notify callback

**Files:**
- Modify: `libs/middleware/dispatcher/error_handler.py`
- Modify: `tests/middleware/test_error_handler.py`

- [ ] **Step 1: Update tests first — remove notify callback tests**

In `tests/middleware/test_error_handler.py`, class `TestErrorNotification`:

Remove `test_sends_to_notify_callback` (line ~150-166) — this tests the callback that we're removing.

Remove `test_notification_failure_does_not_crash` (line ~185-198) — tests callback failure suppression.

Update `test_no_notify_callback` — rename to `test_swallows_unhandled_exception` and simplify (just verify it returns None without crashing). This test already passes without callback.

Keep `test_swallows_exception_for_user` as-is — it verifies the core behavior (swallow + return None).

Final `TestErrorNotification` class should have 2 tests:

```python
class TestUnhandledError:
    """Unhandled exceptions are logged and swallowed."""

    @pytest.mark.asyncio
    async def test_swallows_unhandled_exception(
        self,
        event: AsyncMock,
    ) -> None:
        middleware = TelegramErrorMiddleware()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }

        handler = AsyncMock(side_effect=ValueError("broke"))
        result = await middleware(handler, event, data)
        assert result is None

    @pytest.mark.asyncio
    async def test_logs_unhandled_error(
        self,
        event: AsyncMock,
    ) -> None:
        """logger.exception is called for unhandled errors (Sentry captures via logging)."""
        middleware = TelegramErrorMiddleware()
        data = {
            "event_from_user": MagicMock(id=111),
            "bot": AsyncMock(),
        }
        handler = AsyncMock(side_effect=ValueError("unrelated"))

        with patch("libs.middleware.dispatcher.error_handler.logger") as mock_logger:
            await middleware(handler, event, data)
            mock_logger.exception.assert_called_once_with(
                "unhandled_error", user_id=111,
            )
```

- [ ] **Step 2: Run tests — some fail (notify tests still reference old API)**

Run: `pytest tests/middleware/test_error_handler.py -v`
Expected: tests that reference `notify` param now fail on import or assertion.

- [ ] **Step 3: Simplify TelegramErrorMiddleware**

Rewrite `libs/middleware/dispatcher/error_handler.py`:

```python
"""Telegram error handling middleware — global error catch."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import TelegramObject

logger = structlog.get_logger(__name__)


class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware: Telegram API errors + unhandled exception logging.

    - TelegramRetryAfter: sleep + 1 retry, then re-raise.
    - TelegramBadRequest "message is not modified": swallow.
    - TelegramForbiddenError: log warning, swallow.
    - Any other Exception: log via logger.exception (Sentry captures), swallow.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except TelegramRetryAfter as e:
            logger.warning("telegram_retry_after", retry_after=e.retry_after)
            await asyncio.sleep(e.retry_after)
            try:
                return await handler(event, data)
            except TelegramRetryAfter:
                logger.error("telegram_retry_after_twice", retry_after=e.retry_after)
                raise
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                logger.debug("telegram_message_not_modified")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
        except Exception:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            return None
```

Key changes:
- Removed `__slots__`, `__init__`, `_notify` field
- Removed `NotifyCallback` type alias
- Removed `contextlib` import (no longer suppressing notify errors)
- Removed `Bot` import (no longer resolving bot from data)
- `except Exception` block: just `logger.exception()` + return None (Sentry captures via LoggingIntegration)

- [ ] **Step 4: Run tests**

Run: `pytest tests/middleware/test_error_handler.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/dispatcher/error_handler.py tests/middleware/test_error_handler.py
git commit -m "refactor: simplify TelegramErrorMiddleware — remove notify callback (Sentry replaces)"
```

---

### Task 4: Simplify get_global_middleware + main.py

**Files:**
- Modify: `libs/middleware/__init__.py`
- Modify: `main.py`

- [ ] **Step 1: Remove notify param from get_global_middleware**

Rewrite `libs/middleware/__init__.py`:

```python
"""Shared middleware library."""

from aiogram import BaseMiddleware

from libs.middleware.dialog.content_filter import ContentFilterMiddleware, ContentRule
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware

__all__ = [
    "ContentFilterMiddleware",
    "ContentRule",
    "LangMiddleware",
    "LoggingContextMiddleware",
    "TelegramErrorMiddleware",
    "get_global_middleware",
]


def get_global_middleware() -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost)."""
    return [
        TelegramErrorMiddleware(),
        LoggingContextMiddleware(),
        LangMiddleware(),
    ]
```

Key changes:
- Removed `NotifyCallback` type alias and its imports (`Callable`, `Awaitable`, `Bot`)
- Removed `notify` parameter from `get_global_middleware()`
- Kept `BaseMiddleware` import for return type annotation

- [ ] **Step 2: Simplify main.py — remove _notify_errors closure and notify param**

In `main.py`:

Remove these imports:
```python
from libs.common.notify_error import format_error_message, notify_error_topic
from libs.middleware import NotifyCallback, get_global_middleware
```

Replace with:
```python
from libs.middleware import get_global_middleware
```

Simplify `create_dp()` — remove `notify` parameter:

```python
def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(
        storage=storage,
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    return dp
```

Remove entire `_notify_errors` closure (lines 55-62):
```python
# DELETE THIS:
async def _notify_errors(bot: Bot, exc: Exception, user_id: int | None) -> None:
    text = format_error_message(exc, user_id)
    await notify_error_topic(
        bot,
        settings.call.topic_group_id,
        settings.call.error_topic_id,
        text,
    )
```

Simplify `create_dp` call:
```python
# Was:
dp = create_dp(storage=storage, notify=_notify_errors)
# Now:
dp = create_dp(storage=storage)
```

- [ ] **Step 3: Run full test suite**

Run: `pytest -x --timeout=30`
Expected: no failures related to these changes.

- [ ] **Step 4: Commit**

```bash
git add libs/middleware/__init__.py main.py
git commit -m "refactor: remove notify callback from middleware + main.py (Sentry replaces)"
```

---

### Task 5: Remove notify_error_topic from all consumers

**Files:**
- Modify: `call_bot/services/call_poller.py`
- Modify: `call_bot/providers/call_poller.py`
- Modify: `call_bot/features/trainee/handlers/card.py`
- Modify: `call_bot/api/routes/unitalk.py`

- [ ] **Step 1: Clean up CallPollerService**

In `call_bot/services/call_poller.py`:

Remove import:
```python
from libs.common.notify_error import notify_error_topic
from libs.config import Settings
```

Remove `_settings` from `__slots__`:
```python
# Was:
__slots__ = ("_bot", "_call_state", "_history", "_reader", "_session", "_settings")
# Now:
__slots__ = ("_bot", "_call_state", "_history", "_reader", "_session")
```

Remove `settings` from `__init__`:
```python
def __init__(
    self,
    history: CallHistoryReader,
    call_state: RedisCallState,
    reader: ContactByIdReader,
    session: RedisTraineeSession,
    bot: Bot,
) -> None:
    self._history = history
    self._call_state = call_state
    self._reader = reader
    self._session = session
    self._bot = bot
```

In `poll_until_result()`, replace the notify block (lines 141-146) — the `logger.exception` on line 140 already captures to Sentry:

```python
# Was:
except (UnitalkError, httpx.ConnectError, httpx.TimeoutException):
    logger.exception("poll_history_error", contact_id=contact_id)
    await notify_error_topic(
        self._bot,
        self._settings.call.topic_group_id,
        self._settings.call.error_topic_id,
        f"Poller history error: contact_id={contact_id}",
    )
    continue
# Now:
except (UnitalkError, httpx.ConnectError, httpx.TimeoutException):
    logger.exception("poll_history_error", contact_id=contact_id)
    continue
```

- [ ] **Step 2: Update CallPollerProvider — remove Settings dep**

Rewrite `call_bot/providers/call_poller.py`:

```python
"""CallPoller DI provider — APP scope."""

from aiogram import Bot
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.protocols import ContactByIdReader
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.call_poller import CallPollerService
from call_bot.services.protocols import CallHistoryReader, CallPollerEnsurer


class CallPollerProvider(Provider):
    """APP scope: CallPollerService for background polling."""

    @provide(scope=Scope.APP)
    def call_poller(
        self,
        history: CallHistoryReader,
        call_state: RedisCallState,
        reader: ContactByIdReader,
        session: RedisTraineeSession,
        bot: Bot,
    ) -> AnyOf[CallPollerService, CallPollerEnsurer]:
        return CallPollerService(
            history=history,
            call_state=call_state,
            reader=reader,
            session=session,
            bot=bot,
        )
```

- [ ] **Step 3: Upgrade on_call_impl() logging for infra errors**

In `call_bot/features/trainee/handlers/card.py`, in `on_call_impl()`:

Upgrade `logger.warning` → `logger.error` for SIP_NOT_FOUND and API_DOWN (infra errors that need Sentry capture). Keep `logger.warning` for user errors (SIP_BUSY, WRONG_PHONE):

```python
# Was (all warnings):
except SipNotFoundError:
    logger.warning("call_error", contact_id=contact_id, reason="sip_not_found")
    return CallError.SIP_NOT_FOUND
# Now (error for infra):
except SipNotFoundError:
    logger.error("call_error", contact_id=contact_id, reason="sip_not_found")
    return CallError.SIP_NOT_FOUND

# Was:
except UnitalkError as exc:
    logger.warning("unitalk_call_failed", contact_id=contact_id, error=str(exc))
    return CallError.API_DOWN
# Now:
except UnitalkError as exc:
    logger.error("unitalk_call_failed", contact_id=contact_id, error=str(exc))
    return CallError.API_DOWN
```

SIP_NOT_READY and WRONG_PHONE stay as `logger.warning` — these are expected business errors, not infra issues.

- [ ] **Step 4: Remove notify_error_topic from card handlers**

Remove import:
```python
from libs.common.notify_error import notify_error_topic
```

In `on_call()`, delete the entire notify block (lines 131-137):
```python
# DELETE:
if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
    await notify_error_topic(
        callback.bot,
        settings.call.topic_group_id,
        settings.call.error_topic_id,
        f"Call error: {error.value}, contact_id={contact_id}",
    )
```

Same deletion in `on_retry()` (lines 212-218):
```python
# DELETE:
if error in (CallError.SIP_NOT_FOUND, CallError.API_DOWN):
    await notify_error_topic(
        callback.bot,
        settings.call.topic_group_id,
        settings.call.error_topic_id,
        f"Retry error: {error.value}, contact_id={contact_id}",
    )
```

Note: `Settings` stays in both handlers because `settings.call.sip_line` is still needed. No double-logging — `on_call_impl()` now uses `logger.error()` for infra errors (captured by Sentry), callers don't need a second log.

- [ ] **Step 4: Clean up webhook handler**

In `call_bot/api/routes/unitalk.py`:

Remove import:
```python
from libs.common.notify_error import notify_error_topic
```

Remove `settings: FromDishka[Settings]` from `handle_call_end` signature (settings is only used in `_verify_secret` Depends, not in handler body anymore).

Replace the notify block in the `except` clause (lines 82-96):
```python
# Was:
except Exception:
    logger.exception(
        "webhook_store_failed",
        telegram_id=telegram_id,
        contact_id=contact_id,
        unitalk_state=payload.call.state,
    )
    await notify_error_topic(
        bot,
        settings.call.topic_group_id,
        settings.call.error_topic_id,
        f"Webhook store_result failed: contact_id={contact_id}, "
        f"telegram_id={telegram_id}, state={payload.call.state}",
    )
    return Response(status_code=200)
# Now:
except Exception:
    logger.exception(
        "webhook_store_failed",
        telegram_id=telegram_id,
        contact_id=contact_id,
        unitalk_state=payload.call.state,
    )
    return Response(status_code=200)
```

Also remove the unused `Settings` import from `libs.config`:
```python
# Was:
from libs.config import Settings
# Now: (delete — _verify_secret resolves Settings from container, not import)
```

Wait — `_verify_secret` uses `Settings` type annotation. Check:
```python
async def _verify_secret(request: Request) -> None:
    settings: Settings = await request.state.dishka_container.get(Settings)
```

The `Settings` import IS needed for `_verify_secret`. Keep the import but remove `settings` from handler signature.

- [ ] **Step 6: Update test_call_poller.py (keep tests green)**

Remove the `_NOTIFY` constant (line 22):
```python
# DELETE:
_NOTIFY = "call_bot.services.call_poller.notify_error_topic"
```

Update `_MockDeps` type alias and fixture — remove `_settings`:
```python
# Was:
type _MockDeps = tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, MagicMock, MagicMock]
# Now:
type _MockDeps = tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, MagicMock]
```

Update the fixture that creates `CallPollerService` — remove `settings=` kwarg from constructor.

Rename `test_poll_notifies_error_topic_on_history_failure` → `test_poll_continues_after_history_error` and simplify:

```python
@pytest.mark.asyncio
async def test_poll_continues_after_history_error(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller logs and continues when history API fails."""
    history, _call_state, _reader, _session, _bot = mock_deps
    final = _make_history_entry(
        state="ANSWER",
        seconds_full_time=30,
        seconds_talk=20,
    )
    history.get_call_history.side_effect = [
        UnitalkError("API down"),
        [final],
    ]

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_RENDER, new_callable=AsyncMock),
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="ru",
        )

    # Verify poller recovered: found result after error
    _call_state.set_result.assert_awaited_once()
```

Remove any `patch(_NOTIFY, ...)` from other tests.

- [ ] **Step 7: Update test_unitalk.py (keep tests green)**

Rename `test_notifies_error_topic_on_store_failure` → `test_logs_error_on_store_failure` and simplify:

```python
def test_logs_error_on_store_failure(self) -> None:
    """Redis down: set_result raises -> logged (Sentry captures), returns 200."""
    cs = AsyncMock()
    cs.set_result.side_effect = ConnectionError("Redis down")
    app = _make_app(call_state=cs)
    with TestClient(app, raise_server_exceptions=False) as client:
        resp = client.post(
            "/webhook/unitalk",
            json=VALID_PAYLOAD,
            headers={"X-Webhook-Secret": SECRET},
        )
        assert resp.status_code == 200
        cs.set_result.assert_awaited_once()
```

Remove `bot.send_message` assertions — no more direct Telegram message.

Keep Settings in test provider (still needed for `_verify_secret`). Remove `settings` from handler mock if it was passed there.

- [ ] **Step 8: Run full test suite**

Run: `pytest -x --timeout=30`
Expected: all pass.

- [ ] **Step 9: Commit**

```bash
git add call_bot/services/call_poller.py call_bot/providers/call_poller.py call_bot/features/trainee/handlers/card.py call_bot/api/routes/unitalk.py tests/services/test_call_poller.py tests/api/test_unitalk.py
git commit -m "refactor: remove notify_error_topic from poller, card handlers, webhook"
```

---

### Task 6: Delete libs/common/notify_error.py + tests

**Files:**
- Delete: `libs/common/notify_error.py`
- Delete: `tests/common/test_notify_error.py`

- [ ] **Step 1: Verify no remaining imports**

Run: `grep -r "from libs.common.notify_error" --include="*.py" | grep -v docs/ | grep -v __pycache__ | grep -v .mypy_cache`
Expected: zero results (all imports removed in Task 5).

- [ ] **Step 2: Delete files**

```bash
rm libs/common/notify_error.py
rm tests/common/test_notify_error.py
```

- [ ] **Step 3: Run tests**

Run: `pytest -x --timeout=30`
Expected: all pass.

- [ ] **Step 4: Commit**

```bash
git add -u libs/common/notify_error.py tests/common/test_notify_error.py
git commit -m "chore: delete notify_error.py and its tests (Sentry replaces)"
```

---

### Task 8: Update rules

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/error-handling.md`
- Modify: `.claude/rules/middleware.md`
- Modify: `.claude/rules/main.md`
- Modify: `.claude/rules/dependency-injection.md`

- [ ] **Step 1: Update project-structure.md**

Remove line:
```
    notify_error.py              # notify_error_topic(bot, chat_id, thread_id, text) + format_error_message() — primitives, no Settings
```

- [ ] **Step 2: Update error-handling.md**

Replace rule #2 handler error matrix — remove `notify_error_topic()` column:

| Notify owner? | User continues? | Pattern |
|---|---|---|
| No | Yes | `except SpecificError: reply → return` (user error) |
| Yes | No | Don't catch — `TelegramErrorMiddleware` handles, Sentry captures |
| Yes | Yes | `except SpecificError: reply → logger.error() → return` |

Replace rule #3 "Shared `notify_error_topic()` (CRITICAL)" with:

```
### 3. Sentry error monitoring (CRITICAL)
`sentry_sdk.init(dsn=settings.sentry_dsn)` in both bot `main.py` and `call_bot/api/main.py`. Sentry auto-discovers `LoggingIntegration` (captures `logger.exception`/`logger.error` as Sentry events) and `FastApiIntegration`. No manual notification needed — just `logger.exception()` for unexpected errors, `logger.error()` for infra errors that should alert.
- **TelegramErrorMiddleware** — catches unhandled exceptions, `logger.exception()` → Sentry captures
- **Poller / webhook errors** — `logger.exception()` → Sentry captures
- **Card handler infra errors** (SIP_NOT_FOUND, API_DOWN) — `logger.error()` → Sentry captures
```

Update rule #8 "Background poller error handling":
```
Poller runs outside middleware scope. Errors in `get_call_history()` → `logger.exception()` + `continue` (keep polling, Sentry captures). Errors in `store_result()` → retried by `@stamina.retry`. `CancelledError` → re-raised cleanly.
```

Remove references to `notify_error_topic()` from rules #3, #8.

- [ ] **Step 3: Update middleware.md**

Remove rule #12 last sentence: "`get_global_middleware(notify)` in `libs/middleware/__init__.py` accepts `NotifyCallback` for error notification"
Replace with: "`get_global_middleware()` in `libs/middleware/__init__.py`"

Remove rule #13 entirely (TelegramErrorMiddleware callback) — no more callback.

- [ ] **Step 4: Update main.md**

In "Boot order (CRITICAL)", add step 1.5 after `setup_logging`:
```
1.5. `sentry_sdk.init()` — conditional on `settings.sentry_dsn` (empty = disabled)
```

Remove any reference to `_notify_errors` closure or `notify` param in `create_dp()`.

- [ ] **Step 5: Update dependency-injection.md**

Remove "TelegramErrorMiddleware uses callback, not Dishka" rule (#7) — no more callback.

In CallPollerService description: remove `Settings` from deps list.

- [ ] **Step 6: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/error-handling.md .claude/rules/middleware.md .claude/rules/main.md .claude/rules/dependency-injection.md
git commit -m "docs: update rules for Sentry + notify_error removal"
```

---

## Error Coverage After Migration

All current `notify_error_topic` call sites have a `logger.exception()` or `logger.error()` already present (or added by this plan). Sentry's `LoggingIntegration` captures ERROR+ as Sentry events:

| Location | Before | After |
|----------|--------|-------|
| `TelegramErrorMiddleware` | `logger.exception()` + notify callback | `logger.exception()` → Sentry |
| `CallPollerService.poll_until_result` | `logger.exception()` + `notify_error_topic()` | `logger.exception()` → Sentry |
| `on_call_impl` (SIP_NOT_FOUND) | `logger.warning()` + `notify_error_topic()` in caller | `logger.error()` in `on_call_impl()` → Sentry |
| `on_call_impl` (API_DOWN) | `logger.warning()` + `notify_error_topic()` in caller | `logger.error()` in `on_call_impl()` → Sentry |
| `unitalk.py handle_call_end` (store fail) | `logger.exception()` + `notify_error_topic()` | `logger.exception()` → Sentry |

**Note:** Infra errors in `on_call_impl()` upgraded from `logger.warning()` to `logger.error()` so Sentry captures them (ERROR+ threshold). User errors (SIP_BUSY, WRONG_PHONE) stay at WARNING. No double-logging — `notify_error_topic` removed from callers, `logger.error()` in `on_call_impl()` is the single log point.

## Optional Cleanup: Remove Dead `error_topic_id`

After removing all `notify_error_topic` calls, `CallBotConfig.error_topic_id` has zero consumers. Consider removing it from `libs/config.py` and `.env` files. This is optional — the field does no harm as dead config, but removing it keeps the config clean.

## Post-Phase Verification

Run the full post-work command sequence:
1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — full test suite
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
