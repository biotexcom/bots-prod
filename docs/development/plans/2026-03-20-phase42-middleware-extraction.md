# Phase 42: Middleware Extraction to libs/

**Date:** 2026-03-20
**Source:** `docs/plans/2026-03-13-monorepo-libs-extraction.md`, Фаза D (пункты 6, 11–16).
**Goal:** Parameterize and move all middleware to `libs/middleware/`. Remove `call_bot/` → `libs` dependency violations. After this phase, `libs/` contains all shared middleware and `call_bot/` only wires domain-specific configuration.

---

## Summary of Changes

| What | From | To | Change |
|------|------|----|--------|
| `notify_error.py` | `call_bot/common/` | `libs/common/` | Signature: primitives instead of `Settings` |
| `LoggingContextMiddleware` | `call_bot/middleware/` | `libs/middleware/dispatcher/` | Pure move |
| `LangMiddleware` | `call_bot/middleware/` | `libs/middleware/dispatcher/` | + `supported`/`default` params |
| `TelegramErrorMiddleware` | `call_bot/middleware/` | `libs/middleware/dispatcher/` | + `NotifyCallback` param |
| `get_global_middleware()` | `call_bot/middleware/__init__` | `libs/middleware/__init__` | + `notify` param |
| `TopicAccessMiddleware` | `call_bot/features/topic/middleware/` | `libs/middleware/feature/` | Full parameterization |
| `ManagerAccessMiddleware` | `call_bot/features/trainee/middleware/` | `libs/middleware/feature/` | Full parameterization |
| `ContentFilterMiddleware` | `libs/middleware/` | `libs/middleware/dialog/` | Restructure into subdirectory |

---

## Target Structure

```
libs/middleware/
├── __init__.py                   # get_global_middleware(notify) + re-exports
├── dispatcher/
│   ├── __init__.py
│   ├── error_handler.py          # TelegramErrorMiddleware(notify)
│   ├── logging_context.py        # LoggingContextMiddleware
│   └── lang.py                   # LangMiddleware(supported, default)
├── feature/
│   ├── __init__.py
│   ├── topic_access.py           # TopicAccessMiddleware(group_id, thread_id, roles, no_access_text)
│   └── manager_access.py         # ManagerAccessMiddleware(no_access_text, deactivated_text, roles, data_key)
└── dialog/
    ├── __init__.py
    └── content_filter.py         # ContentFilterMiddleware (moved from libs/middleware/)
```

---

## Step 1: Create Directory Structure

Create `libs/middleware/dispatcher/`, `libs/middleware/feature/`, `libs/middleware/dialog/` with empty `__init__.py` files.

### Files to create
| File | Content |
|------|---------|
| `libs/middleware/dispatcher/__init__.py` | Empty |
| `libs/middleware/feature/__init__.py` | Empty |
| `libs/middleware/dialog/__init__.py` | Empty |

---

## Step 2: Move notify_error.py + Change Signature

### Current signature
```python
async def notify_error_topic(bot: Bot, settings: Settings, error_text: str) -> None:
    if not settings.call.topic_group_id or not settings.call.error_topic_id:
        return
    await bot.send_message(
        chat_id=settings.call.topic_group_id,
        message_thread_id=settings.call.error_topic_id,
        text=error_text[:_MAX_MSG_LEN],
    )
```

### New signature (primitives, no Settings dependency)
```python
async def notify_error_topic(
    bot: Bot,
    chat_id: int | None,
    thread_id: int | None,
    error_text: str,
) -> None:
    if not chat_id or not thread_id:
        return
    with contextlib.suppress(Exception):
        await bot.send_message(
            chat_id=chat_id,
            message_thread_id=thread_id,
            text=error_text[:_MAX_MSG_LEN],
        )
```

### Why
`notify_error_topic` imports `Settings` from `libs.config` — this is fine for libs, but each bot domain passes its own `topic_group_id`/`error_topic_id`. Accepting primitives makes the function truly domain-agnostic.

### Files
| Action | File |
|--------|------|
| Move + rewrite | `call_bot/common/notify_error.py` → `libs/common/notify_error.py` |
| Update caller | `call_bot/webhook/unitalk.py` — `notify_error_topic(bot, settings.call.topic_group_id, settings.call.error_topic_id, text)` |
| Update caller | `call_bot/services/call_poller.py` — same pattern |
| Update caller | `call_bot/features/trainee/dialog/windows/contact_card_actions.py` — same pattern |
| Update tests | `tests/common/test_notify_error.py` — new signature, no `Settings` construction |

### Caller changes (all 3 callers)

**`call_bot/webhook/unitalk.py`** (line 87):
```python
# Before:
await notify_error_topic(bot, settings, f"Webhook store_result failed: ...")

# After:
from libs.common.notify_error import notify_error_topic
await notify_error_topic(
    bot, settings.call.topic_group_id, settings.call.error_topic_id,
    f"Webhook store_result failed: ...",
)
```

**`call_bot/services/call_poller.py`** (lines 88, 113):
```python
# Before:
await notify_error_topic(self._bot, self._settings, f"Poller timeout: ...")

# After:
from libs.common.notify_error import notify_error_topic
await notify_error_topic(
    self._bot, self._settings.call.topic_group_id, self._settings.call.error_topic_id,
    f"Poller timeout: ...",
)
```

**`call_bot/features/trainee/dialog/windows/contact_card_actions.py`** (line 108):
```python
# Before:
await notify_error_topic(callback.bot, settings, f"Call error: ...")

# After:
from libs.common.notify_error import notify_error_topic
await notify_error_topic(
    callback.bot, settings.call.topic_group_id, settings.call.error_topic_id,
    f"Call error: ...",
)
```

---

## Step 3: Move LoggingContextMiddleware

Pure move, no code changes.

| Action | File |
|--------|------|
| Move | `call_bot/middleware/logging_context.py` → `libs/middleware/dispatcher/logging_context.py` |

Zero imports from `call_bot`. Depends only on `structlog` + `aiogram`.

---

## Step 4: Move + Parameterize LangMiddleware

### Current code
```python
lang = "uz" if code.startswith("uz") else "ru"
```

### New code
```python
class LangMiddleware(BaseMiddleware):
    __slots__ = ("_default", "_supported")

    def __init__(
        self,
        supported: frozenset[str] = frozenset({"uz"}),
        default: str = "ru",
    ) -> None:
        self._supported = supported
        self._default = default

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        code = getattr(user, "language_code", None) or ""
        lang = self._default
        for s in self._supported:
            if code.startswith(s):
                lang = s
                break
        # ... rest unchanged (set _lang_var, try/finally reset)
```

### Why
Both bots use ru/uz — default values cover. Parameterization via `supported` + `default` allows adding languages without modifying middleware.

### Files
| Action | File |
|--------|------|
| Move + rewrite | `call_bot/middleware/lang.py` → `libs/middleware/dispatcher/lang.py` |

---

## Step 5: Move + Callback TelegramErrorMiddleware

### Current code (problem)
```python
from call_bot.common.notify_error import format_error_message, notify_error_topic
from libs.config import Settings

# In _notify():
settings: Settings = await container.get(Settings)
text = format_error_message(exc, user_id)
await notify_error_topic(bot, settings, text)
```

Middleware resolves `Settings` from Dishka, then calls `notify_error_topic`. This couples middleware to `Settings` and to Dishka container internals.

### New code (callback pattern)
```python
from collections.abc import Awaitable, Callable
from aiogram import Bot

type NotifyCallback = Callable[[Bot, Exception, int | None], Awaitable[None]]

class TelegramErrorMiddleware(BaseMiddleware):
    __slots__ = ("_notify",)

    def __init__(self, notify: NotifyCallback | None = None) -> None:
        self._notify = notify

    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        # ... TelegramRetryAfter, TelegramBadRequest, TelegramForbiddenError unchanged ...
        except Exception as exc:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            if self._notify:
                bot: Bot | None = data.get("bot")
                if bot:
                    with contextlib.suppress(Exception):
                        await self._notify(bot, exc, user_id)
            return None
```

### Why
- No `Settings` import — middleware doesn't know about config structure
- No Dishka resolution — callback is injected at construction time
- Callback is created in `main.py` where `settings` is available via closure

### Files
| Action | File |
|--------|------|
| Move + rewrite | `call_bot/middleware/error_handler.py` → `libs/middleware/dispatcher/error_handler.py` |

---

## Step 6: Update libs/middleware/__init__.py + Delete call_bot/middleware/

### New `libs/middleware/__init__.py`
```python
"""Shared middleware library."""

from collections.abc import Awaitable, Callable

from aiogram import BaseMiddleware, Bot

from libs.middleware.dialog.content_filter import ContentFilterMiddleware, ContentRule
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware

type NotifyCallback = Callable[[Bot, Exception, int | None], Awaitable[None]]

__all__ = [
    "ContentFilterMiddleware",
    "ContentRule",
    "LangMiddleware",
    "LoggingContextMiddleware",
    "NotifyCallback",
    "TelegramErrorMiddleware",
    "get_global_middleware",
]


def get_global_middleware(
    notify: NotifyCallback | None = None,
) -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost)."""
    return [
        TelegramErrorMiddleware(notify=notify),
        LoggingContextMiddleware(),
        LangMiddleware(),
    ]
```

### Files
| Action | File |
|--------|------|
| Rewrite | `libs/middleware/__init__.py` |
| Delete | `call_bot/middleware/__init__.py` |
| Delete | `call_bot/middleware/error_handler.py` |
| Delete | `call_bot/middleware/logging_context.py` |
| Delete | `call_bot/middleware/lang.py` |

---

## Step 7: Move ContentFilterMiddleware to dialog/

Move `libs/middleware/content_filter.py` → `libs/middleware/dialog/content_filter.py`. No code changes.

### Import updates
| File | Old import | New import |
|------|-----------|------------|
| `call_bot/features/topic/__init__.py` | `from libs.middleware import ContentFilterMiddleware, ContentRule` | Same (re-exported from `libs/middleware/__init__`) |
| `call_bot/features/trainee/__init__.py` | `from libs.middleware import ContentFilterMiddleware` | Same (re-exported) |

Re-exports in `libs/middleware/__init__.py` (Step 6) ensure backward compatibility — no caller changes needed.

### Files
| Action | File |
|--------|------|
| Move | `libs/middleware/content_filter.py` → `libs/middleware/dialog/content_filter.py` |
| Delete | `libs/middleware/content_filter.py` (original) |

---

## Step 8: Move + Parameterize TopicAccessMiddleware

### Current code (problems)
```python
from call_bot.features.topic.templates import MenuTemplates   # domain-specific
from libs.config import get_settings                          # global settings call

settings = get_settings()                                     # per-request
if chat_id != settings.call.topic_group_id: return None       # hardcoded field
if manager.role == ManagerRole.OWNER: ...                     # hardcoded role
await event.answer(MenuTemplates.no_access(), ...)            # domain-specific text
```

### New code
```python
from collections.abc import Callable

type TextFactory = Callable[[], str]

class TopicAccessMiddleware(BaseMiddleware):
    __slots__ = ("_allowed_roles", "_denied", "_group_id", "_no_access_text", "_thread_id")

    def __init__(
        self,
        group_id: int,
        thread_id: int,
        allowed_roles: frozenset[ManagerRole],
        no_access_text: TextFactory,
    ) -> None:
        self._group_id = group_id
        self._thread_id = thread_id
        self._allowed_roles = allowed_roles
        self._no_access_text = no_access_text
        self._denied: TTLCache[int, None] = TTLCache(maxsize=10_000, ttl=86400)
```

### Key changes
- `group_id` / `thread_id` passed in constructor — no `get_settings()` calls
- `allowed_roles: frozenset[ManagerRole]` — replaces hardcoded `== ManagerRole.OWNER`
- `no_access_text: TextFactory` — callable evaluated at request time (preserves bilingual `_t()` support)
- Zero imports from `call_bot/` — only `libs.models.enums.ManagerRole`, `libs.common.schedule_delete`, `libs.repositories.protocols.ManagerAuthChecker`

### Why TextFactory (callable) instead of str
`MenuTemplates.no_access()` calls `_t(ru=..., uz=...)` which reads `_lang_var` ContextVar. If we pass a static string at construction time, it would always be the default language (Russian). Using a callable preserves per-user bilingual behavior: the callable is evaluated at request time, after `LangMiddleware` has set the language.

### Role check change
```python
# Before (hardcoded):
is_owner = manager is not None and manager.role == ManagerRole.OWNER and manager.is_active

# After (parameterized):
is_allowed = (
    manager is not None
    and manager.role in self._allowed_roles
    and manager.is_active
)
```

### Files
| Action | File |
|--------|------|
| Move + rewrite | `call_bot/features/topic/middleware/topic_access.py` → `libs/middleware/feature/topic_access.py` |
| Delete | `call_bot/features/topic/middleware/__init__.py` |
| Delete | `call_bot/features/topic/middleware/` (directory) |

---

## Step 9: Move + Parameterize ManagerAccessMiddleware

### Current code (problems)
```python
from call_bot.features.trainee.templates import AccessTemplates  # domain-specific

await self._deny(user_id, event, AccessTemplates.no_access(), "not_found")
await self._deny(user_id, event, AccessTemplates.deactivated(), "deactivated")
data["trainee"] = manager                                        # hardcoded key
```

### New code
```python
from collections.abc import Callable

type TextFactory = Callable[[], str]

class ManagerAccessMiddleware(BaseMiddleware):
    __slots__ = (
        "_allowed_roles", "_data_key", "_deactivated_text",
        "_denied", "_no_access_text",
    )

    def __init__(
        self,
        no_access_text: TextFactory,
        deactivated_text: TextFactory,
        allowed_roles: frozenset[ManagerRole] | None = None,
        data_key: str = "manager",
    ) -> None:
        self._no_access_text = no_access_text
        self._deactivated_text = deactivated_text
        self._allowed_roles = allowed_roles
        self._data_key = data_key
        self._denied: TTLCache[int, None] = TTLCache(maxsize=10_000, ttl=86400)
```

### Key changes
- `no_access_text` / `deactivated_text` — callables for bilingual
- `allowed_roles: frozenset | None` — None means any role (current behavior for call-bot trainee)
- `data_key: str` — call-bot passes `"trainee"`, visa-bot passes `"operator"`
- Zero imports from `call_bot/` — only `libs.repositories.protocols.ManagerAuthChecker`

### Role check (new, currently absent)
```python
# After:
if self._allowed_roles is not None and manager.role not in self._allowed_roles:
    await self._deny(user_id, event, self._no_access_text(), "wrong_role")
    return None
```

Inserted after `is_active` check, before setting `data[self._data_key]`.

### Files
| Action | File |
|--------|------|
| Move + rewrite | `call_bot/features/trainee/middleware/access.py` → `libs/middleware/feature/manager_access.py` |
| Delete | `call_bot/features/trainee/middleware/__init__.py` |
| Delete | `call_bot/features/trainee/middleware/` (directory) |

---

## Step 10: Update main.py

### Changes
```python
# Before:
from call_bot.middleware import get_global_middleware

def create_dp(storage: BaseStorage) -> Dispatcher:
    dp = Dispatcher(...)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)

# After:
from libs.common.notify_error import format_error_message, notify_error_topic
from libs.middleware import get_global_middleware

async def main() -> None:
    settings = get_settings()
    ...

    async def _notify_errors(bot: Bot, exc: Exception, user_id: int | None) -> None:
        text = format_error_message(exc, user_id)
        await notify_error_topic(
            bot, settings.call.topic_group_id, settings.call.error_topic_id, text,
        )

    dp = create_dp(storage=storage, notify=_notify_errors)
    ...

def create_dp(
    storage: BaseStorage,
    notify: NotifyCallback | None = None,
) -> Dispatcher:
    dp = Dispatcher(...)
    for mw in get_global_middleware(notify=notify):
        dp.update.outer_middleware(mw)
```

### Why
`_notify_errors` closes over `settings` (available at `main()` scope). Middleware doesn't need to resolve settings from Dishka. `create_dp` gains `notify` parameter.

---

## Step 11: Update Feature __init__.py Files

### `call_bot/features/topic/__init__.py`

```python
# Before:
from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware

def setup() -> Router:
    router = Router(name="topic")
    router.message.outer_middleware(TopicAccessMiddleware())
    router.callback_query.outer_middleware(TopicAccessMiddleware())

# After:
from libs.config import get_settings
from libs.middleware.feature.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole

def setup() -> Router:
    settings = get_settings()
    router = Router(name="topic")
    topic_mw = TopicAccessMiddleware(
        group_id=settings.call.topic_group_id,
        thread_id=settings.call.topic_thread_id,
        allowed_roles=frozenset({ManagerRole.OWNER}),
        no_access_text=MenuTemplates.no_access,
    )
    router.message.outer_middleware(topic_mw)
    router.callback_query.outer_middleware(topic_mw)
```

Note: same instance for both message and callback_query — `TTLCache` is shared.

### `call_bot/features/trainee/__init__.py`

```python
# Before:
from call_bot.features.trainee.middleware.access import ManagerAccessMiddleware

def setup() -> Router:
    router.message.outer_middleware(ManagerAccessMiddleware())
    router.callback_query.outer_middleware(ManagerAccessMiddleware())

# After:
from libs.middleware.feature.manager_access import ManagerAccessMiddleware

def setup() -> Router:
    access_mw = ManagerAccessMiddleware(
        no_access_text=AccessTemplates.no_access,
        deactivated_text=AccessTemplates.deactivated,
        data_key="trainee",
    )
    router.message.outer_middleware(access_mw)
    router.callback_query.outer_middleware(access_mw)
```

Note: `allowed_roles=None` (default) — any active manager passes. Same instance shared.

---

## Step 12: Delete Old Files

| Delete | Reason |
|--------|--------|
| `call_bot/middleware/` (entire directory) | All middleware moved to libs |
| `call_bot/features/topic/middleware/` (entire directory) | TopicAccessMiddleware moved to libs |
| `call_bot/features/trainee/middleware/` (entire directory) | ManagerAccessMiddleware moved to libs |
| `call_bot/common/notify_error.py` | Moved to libs/common/ |

---

## Step 13: Update Tests

### `tests/common/test_notify_error.py`
- Import: `from libs.common.notify_error import ...`
- Remove `Settings`/`CallBotConfig` construction — pass `chat_id`/`thread_id` primitives directly
- Simpler tests: `await notify_error_topic(bot, -1001234, 797, "test error")`

### `tests/middleware/test_error_handler.py`
- Import: `from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware`
- Patch path: `libs.middleware.dispatcher.error_handler.asyncio.sleep`
- `ErrorNotification` tests: create middleware with `notify=mock_callback`, verify callback called
- Remove `Settings`/`CallBotConfig`/`dishka_container` from test data — middleware no longer resolves settings

### `tests/middleware/test_logging_context.py`
- Import only: `from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware`

### `tests/middleware/test_lang.py`
- Import only: `from libs.middleware.dispatcher.lang import LangMiddleware`

### `tests/middleware/test_middleware_discovery.py`
- All imports from `libs.middleware` / `libs.middleware.dispatcher.*`

### `tests/features/topic/test_topic_access.py`
- Import: `from libs.middleware.feature.topic_access import TopicAccessMiddleware`
- Remove all `patch("...get_settings", ...)` — middleware takes params directly
- Construct: `TopicAccessMiddleware(group_id=..., thread_id=..., allowed_roles=frozenset({ManagerRole.OWNER}), no_access_text=lambda: "No access")`
- Patch path for `schedule_delete`: `libs.middleware.feature.topic_access.schedule_delete`

### `tests/features/manager/test_access_middleware.py`
- Import: `from libs.middleware.feature.manager_access import ManagerAccessMiddleware`
- Construct: `ManagerAccessMiddleware(no_access_text=lambda: "No access", deactivated_text=lambda: "Deactivated", data_key="trainee")`

### `tests/services/test_call_poller.py`
- Patch path: `libs.common.notify_error.notify_error_topic` (was `call_bot.services.call_poller.notify_error_topic`)

### `tests/webhook/test_unitalk_handler.py`
- Import path update if patching `notify_error_topic`

---

## Step 14: Update Rules

### `.claude/rules/middleware.md`
- Update import paths to `libs.middleware.*`
- Add: dispatcher middleware are in `libs/middleware/dispatcher/`, feature middleware in `libs/middleware/feature/`, dialog middleware in `libs/middleware/dialog/`
- Add: `get_global_middleware(notify)` accepts `NotifyCallback`
- Update rule #11: `LangMiddleware` now in `libs/middleware/dispatcher/lang.py`, parameterized with `supported`/`default`

### `.claude/rules/handlers.md`
- Update middleware import paths
- Update rule about `TopicAccessMiddleware` → parameterized, from `libs.middleware.feature`
- Update rule about `ManagerAccessMiddleware` → parameterized, from `libs.middleware.feature`

### `.claude/rules/project-structure.md`
- Update `libs/middleware/` section with full subdirectory structure
- Remove `call_bot/middleware/` section
- Remove `call_bot/features/topic/middleware/` and `call_bot/features/trainee/middleware/` sections
- Move `call_bot/common/notify_error.py` to `libs/common/notify_error.py`

### `.claude/rules/error-handling.md`
- Update `notify_error_topic` signature: `(bot, chat_id, thread_id, text)` instead of `(bot, settings, text)`
- Update import path: `libs.common.notify_error`

### `.claude/rules/dependency-injection.md`
- Note: `TelegramErrorMiddleware` no longer resolves `Settings` from Dishka — uses callback

---

## Implementation Order

Steps must be executed in this order (each depends on previous):

1. **Create directory structure** (Step 1)
2. **Move + rewrite notify_error.py** (Step 2) — prerequisite for error_handler
3. **Move LoggingContextMiddleware** (Step 3) — independent, pure move
4. **Move + parameterize LangMiddleware** (Step 4) — independent
5. **Move + callback TelegramErrorMiddleware** (Step 5) — depends on Step 2
6. **Move ContentFilterMiddleware to dialog/** (Step 7) — independent
7. **Update libs/middleware/__init__.py** (Step 6) — depends on Steps 3–6
8. **Move + parameterize TopicAccessMiddleware** (Step 8) — depends on Step 7
9. **Move + parameterize ManagerAccessMiddleware** (Step 9) — independent of Step 8
10. **Update main.py** (Step 10) — depends on Steps 5–6
11. **Update feature __init__.py files** (Step 11) — depends on Steps 8–9
12. **Delete old files** (Step 12) — after all moves complete
13. **Update tests** (Step 13) — after all moves
14. **Update rules** (Step 14) — after implementation verified

---

## Risk Assessment

| Risk | Mitigation |
|------|-----------|
| Broken bilingual texts in access middleware | Use `TextFactory = Callable[[], str]` not static `str` — evaluated at request time |
| Wrong middleware execution order after move | `get_global_middleware()` preserves order. Tests verify order |
| `get_settings()` called before Settings loaded | `setup()` runs during `auto_discover()`, which runs in `create_dp()`, which runs after `get_settings()` in `main()` — safe |
| Shared `TopicAccessMiddleware` instance state | `TTLCache` on instance is fine — same instance shared between message/callback_query on same router |
| Test patch paths broken | Every test file gets updated import path. Grep for old paths after implementation |

---

## Verification Checklist

After implementation, verify:
- [ ] `grep -r "from call_bot.middleware" --include="*.py" | grep -v docs/ | grep -v __pycache__` — zero results (except tests if not yet updated)
- [ ] `grep -r "from call_bot.common.notify_error" --include="*.py" | grep -v docs/ | grep -v __pycache__` — zero results
- [ ] `grep -r "from call_bot.features.topic.middleware" --include="*.py" | grep -v docs/ | grep -v __pycache__` — zero results
- [ ] `grep -r "from call_bot.features.trainee.middleware" --include="*.py" | grep -v docs/ | grep -v __pycache__` — zero results
- [ ] `ruff check .` — clean
- [ ] `mypy .` — clean
- [ ] `pytest` — all pass
- [ ] `libs/` has zero imports from `call_bot/` (grep -r "from call_bot" libs/)
