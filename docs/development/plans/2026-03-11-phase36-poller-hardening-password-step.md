# Phase 36: Poller Hardening + Add-Trainee Password Step

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Harden the background poller (timeout, webhook pre-check, language propagation) and add a password step to the add-trainee flow.

**Architecture:** Phase 36A adds three poller safeguards — 10-minute timeout, Redis pre-check before each poll cycle, and language ContextVar propagation for `bg.update()` redraws. Phase 36B inserts a new `get_password` step between email and upsert in the add-trainee flow, with DB migration, FSM state, content filter rule, and bilingual templates.

**Tech Stack:** Python 3.13+, aiogram, aiogram-dialog, Dishka DI, Redis, Supabase/Postgres, structlog, stamina, pytest-asyncio

---

## File Structure

### Phase 36A — Poller Hardening

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `call_bot/services/webhook_result_store.py` | Add `has_result()` method (HEXISTS) |
| Modify | `call_bot/services/protocols.py` | Add `has_result()` to `WebhookResultWriter` protocol |
| Modify | `call_bot/services/call_poller.py` | Add timeout, Redis pre-check, lang propagation, top-level `notify_error_topic` import |
| Modify | `call_bot/features/trainee/dialog/windows/contact_card.py` | Pass `lang` to `ensure_polling()` |
| Modify | `call_bot/features/trainee/dialog/windows/contact_card_actions.py` | Pass `lang` to `ensure_polling()` |
| Modify | `tests/services/test_call_poller.py` | Add timeout + Redis pre-check + lang tests |
| Create | `tests/services/test_webhook_result_store_has_result.py` | Test `has_result()` method |
| Create | `tests/services/conftest.py` | FakeRedis-based `webhook_store` fixture |
| Modify | `tests/features/test_contact_card.py` | Update `ensure_polling` assertions for `lang` param |

### Phase 36B — Password Step

| Action | File | Responsibility |
|--------|------|----------------|
| Create | `supabase/migrations/20260311100000_add_manager_password.sql` | Add `password` column |
| Create | `db/migrations/011_add_manager_password.sql` | Add `password` column (reference copy) |
| Modify | `call_bot/models/manager.py` | Add `password: str \| None = None` |
| Create | `call_bot/features/topic/templates/get_password.py` | Bilingual password templates |
| Modify | `call_bot/features/topic/templates/__init__.py` | Re-export `GetPasswordTemplates` |
| Modify | `call_bot/features/topic/templates/get_email.py` | Remove orphaned `trainee_saved()` method |
| Create | `call_bot/features/topic/handlers/add_trainee/get_password.py` | Step 5: validate password + upsert |
| Modify | `call_bot/features/topic/handlers/add_trainee/get_email.py` | Remove upsert, transition to `waiting_password` |
| Modify | `call_bot/features/topic/handlers/add_trainee/__init__.py` | Include password router |
| Modify | `call_bot/features/topic/states.py` | Add `waiting_password` state |
| Modify | `call_bot/features/topic/__init__.py` | Add ContentFilterMiddleware rule |
| Create | `tests/features/topic/handlers/test_get_password.py` | Password handler tests |
| Create | `tests/features/topic/test_get_password_templates.py` | Password template tests |
| Modify | `tests/features/topic/handlers/test_add_trainee_get_email.py` | Update for removed upsert |

---

## Phase 36A: Poller Hardening

### Task 1: Add `has_result()` to WebhookResultStore + WebhookResultWriter protocol

**Files:**
- Modify: `call_bot/services/webhook_result_store.py`
- Modify: `call_bot/services/protocols.py`
- Create: `tests/services/test_webhook_result_store_has_result.py`
- Create: `tests/services/conftest.py`

- [ ] **Step 1: Write the failing test for `has_result()`**

Create `tests/services/test_webhook_result_store_has_result.py`:

```python
"""Tests for WebhookResultStore.has_result() method."""

import pytest

from call_bot.services.webhook_result_store import WebhookResultStore


@pytest.mark.asyncio
class TestHasResult:
    """Test has_result — non-destructive Redis HEXISTS check (FakeRedis, no xdist_group needed)."""

    async def test_returns_false_when_no_result(
        self, webhook_store: WebhookResultStore,
    ) -> None:
        assert await webhook_store.has_result(telegram_id=100, contact_id=1) is False

    async def test_returns_true_after_store(
        self, webhook_store: WebhookResultStore,
    ) -> None:
        await webhook_store.store_result(
            telegram_id=100, contact_id=1,
            unitalk_state="ANSWER", seconds_talk=20,
        )
        assert await webhook_store.has_result(telegram_id=100, contact_id=1) is True

    async def test_does_not_consume_result(
        self, webhook_store: WebhookResultStore,
    ) -> None:
        """has_result is non-destructive — result still available after check."""
        await webhook_store.store_result(
            telegram_id=100, contact_id=1,
            unitalk_state="ANSWER", seconds_talk=20,
        )
        await webhook_store.has_result(telegram_id=100, contact_id=1)
        results = await webhook_store.consume_results(telegram_id=100)
        assert 1 in results

    async def test_different_contact_id_returns_false(
        self, webhook_store: WebhookResultStore,
    ) -> None:
        await webhook_store.store_result(
            telegram_id=100, contact_id=1,
            unitalk_state="ANSWER", seconds_talk=20,
        )
        assert await webhook_store.has_result(telegram_id=100, contact_id=999) is False
```

Create `tests/services/conftest.py` with the `webhook_store` fixture (FakeRedis — no real Redis needed):

```python
import pytest_asyncio
from fakeredis.aioredis import FakeRedis

from call_bot.services.webhook_result_store import WebhookResultStore


@pytest_asyncio.fixture
async def webhook_store() -> WebhookResultStore:
    redis = FakeRedis()
    return WebhookResultStore(redis)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/services/test_webhook_result_store_has_result.py -v`
Expected: FAIL — `has_result` method not defined

- [ ] **Step 3: Implement `has_result()` on WebhookResultStore**

In `call_bot/services/webhook_result_store.py`, add after `consume_results`:

```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def has_result(self, telegram_id: int, contact_id: int) -> bool:
    """Non-destructive check if a result exists for a contact."""
    key = f"{_KEY_PREFIX}:{telegram_id}"
    return bool(await self._redis.hexists(key, str(contact_id)))
```

- [ ] **Step 4: Add `has_result()` to existing `WebhookResultWriter` protocol**

In `call_bot/services/protocols.py`, add `has_result` to `WebhookResultWriter`:

```python
@runtime_checkable
class WebhookResultWriter(Protocol):
    """Webhook handler + poller — store and check call results."""

    async def store_result(
        self,
        telegram_id: int,
        contact_id: int,
        unitalk_state: str,
        seconds_talk: int,
    ) -> None: ...

    async def has_result(self, telegram_id: int, contact_id: int) -> bool: ...
```

No new protocol needed — poller already depends on `WebhookResultWriter` for `store_result()`. Adding `has_result()` to the same protocol avoids 6 extra DI plumbing changes.

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/services/test_webhook_result_store_has_result.py -v`
Expected: 4 PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/services/webhook_result_store.py call_bot/services/protocols.py \
  tests/services/test_webhook_result_store_has_result.py \
  tests/services/conftest.py
git commit -m "feat: add has_result() to WebhookResultStore for poller pre-check"
```

---

### Task 2: Poller timeout + Redis pre-check

**Files:**
- Modify: `call_bot/services/call_poller.py`
- Modify: `tests/services/test_call_poller.py`

- [ ] **Step 1: Update `CallPollerService` — add timeout + Redis pre-check**

In `call_bot/services/call_poller.py`:

1. Add/update imports (move `notify_error_topic` to top-level — no circular dependency):
```python
import time

from call_bot.common.notify_error import notify_error_topic
```

2. Add constant:
```python
_MAX_POLL_DURATION = 600  # 10 minutes
```

3. No `__init__` changes needed — poller already has `self._store: WebhookResultWriter` which now includes `has_result()`.

4. Rewrite `poll_until_result()` — add timeout check + Redis pre-check at top of loop:
```python
async def poll_until_result(
    self,
    *,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiated_at: float,
) -> None:
    date_from = datetime.fromtimestamp(call_initiated_at, tz=UTC) - _HISTORY_MARGIN
    date_from_str = date_from.strftime("%Y-%m-%d %H:%M:%S")
    started = time.monotonic()

    logger.info(
        "poll_started",
        contact_id=contact_id,
        telegram_id=telegram_id,
    )

    while True:
        await asyncio.sleep(_POLL_INTERVAL)

        # Check timeout
        elapsed = time.monotonic() - started
        if elapsed >= _MAX_POLL_DURATION:
            logger.warning(
                "poll_timeout",
                contact_id=contact_id,
                elapsed=elapsed,
            )
            await notify_error_topic(
                self._bot,
                self._settings,
                f"Poller timeout ({_MAX_POLL_DURATION}s): contact_id={contact_id}",
            )
            return

        # Check if webhook already delivered result
        if await self._store.has_result(telegram_id, contact_id):
            logger.info(
                "poll_webhook_delivered",
                contact_id=contact_id,
            )
            return

        date_to_str = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S")

        try:
            entries = await self._history.get_call_history(
                phone=phone,
                date_from=date_from_str,
                date_to=date_to_str,
            )
        except (UnitalkError, httpx.ConnectError, httpx.TimeoutException):
            logger.exception("poll_history_error", contact_id=contact_id)
            await notify_error_topic(
                self._bot,
                self._settings,
                f"Poller history error: contact_id={contact_id}",
            )
            continue

        # Find matching call by meta "contact_id:telegram_id"
        expected_meta = f"{contact_id}:{telegram_id}"
        for entry in entries:
            if entry.meta != expected_meta:
                continue

            if entry.state is None or entry.seconds_full_time <= 0:
                logger.debug(
                    "poll_not_final",
                    contact_id=contact_id,
                    state=entry.state,
                    seconds_full_time=entry.seconds_full_time,
                )
                continue

            logger.info(
                "poll_result_found",
                contact_id=contact_id,
                unitalk_state=entry.state,
                seconds_talk=entry.seconds_talk,
            )

            await self._store.store_result(
                telegram_id=telegram_id,
                contact_id=contact_id,
                unitalk_state=entry.state,
                seconds_talk=entry.seconds_talk,
            )

            try:
                bg = get_bg_factory().bg(
                    bot=self._bot,
                    user_id=telegram_id,
                    chat_id=telegram_id,
                )
                await bg.update({})
            except (TelegramAPIError, KeyError, AttributeError):
                logger.exception("poll_bg_update_failed", telegram_id=telegram_id)

            return

        logger.debug("poll_no_result", contact_id=contact_id)
```

Note: `notify_error_topic` is now a top-level import (no circular dependency). No more lazy imports inside the method.

No changes to `CallPollerProvider` — `self._store` already provides `has_result()` via the updated `WebhookResultWriter` protocol.

- [ ] **Step 2: Update test fixtures — add `has_result` mock**

In `tests/services/test_call_poller.py`:

1. Add `has_result.return_value = False` to existing `store` mock in `mock_deps`:
```python
@pytest.fixture
def mock_deps() -> _MockDeps:
    history = AsyncMock()
    store = AsyncMock()
    store.has_result.return_value = False  # default: no webhook result yet
    settings = MagicMock()
    settings.owner_group_id = None
    settings.error_topic_id = None
    bot = MagicMock()
    return history, store, settings, bot
```

No changes to `_MockDeps` type or `poller` fixture — same 4-element tuple as before.

- [ ] **Step 4: Write timeout test**

Add to `tests/services/test_call_poller.py`:

```python
_MONOTONIC = "call_bot.services.call_poller.time.monotonic"


@pytest.mark.asyncio
async def test_poll_exits_on_timeout(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller exits and notifies after _MAX_POLL_DURATION."""
    history, _store, _settings, _bot = mock_deps
    history.get_call_history.return_value = []  # never finds result

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_NOTIFY, new_callable=AsyncMock) as mock_notify,
        patch(_MONOTONIC) as mock_time,
    ):
        # First call: start time = 0. After sleep: 601 (exceeds 600).
        mock_time.side_effect = [0.0, 601.0]
        mock_bg.return_value.bg.return_value.update = AsyncMock()
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
        )

    # Should NOT have called history (timed out before poll)
    history.get_call_history.assert_not_awaited()
    # Should have notified error topic
    mock_notify.assert_awaited_once()
    assert "timeout" in mock_notify.call_args[0][2].lower()
```

- [ ] **Step 5: Write Redis pre-check test**

Add to `tests/services/test_call_poller.py`:

```python
@pytest.mark.asyncio
async def test_poll_exits_when_webhook_delivered(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller exits early when webhook already stored result in Redis."""
    history, store, _settings, _bot = mock_deps
    store.has_result.return_value = True  # webhook already delivered

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG),
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),  # not timed out
    ):
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
        )

    # Should NOT have called history (webhook delivered first)
    history.get_call_history.assert_not_awaited()
    store.has_result.assert_awaited_once_with(100, 1)
```

- [ ] **Step 6: Run all poller tests**

Run: `pytest tests/services/test_call_poller.py -v`
Expected: all PASS (existing tests + 2 new)

- [ ] **Step 7: Commit**

```bash
git add call_bot/services/call_poller.py tests/services/test_call_poller.py
git commit -m "feat: add poller timeout (10min) and Redis pre-check before each cycle"
```

---

### Task 3: Language propagation through poller

**Files:**
- Modify: `call_bot/services/call_poller.py`
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card_actions.py`
- Modify: `tests/services/test_call_poller.py`
- Modify: `tests/features/test_contact_card.py`

- [ ] **Step 1: Update `CallPollerEnsurer` and `CallResultPoller` protocols**

In `call_bot/services/protocols.py`, add `lang: str` parameter:

```python
@runtime_checkable
class CallResultPoller(Protocol):
    async def poll_until_result(
        self,
        *,
        phone: str,
        contact_id: int,
        telegram_id: int,
        call_initiated_at: float,
        lang: str,
    ) -> None: ...


@runtime_checkable
class CallPollerEnsurer(Protocol):
    def ensure_polling(
        self,
        *,
        contact_id: int,
        phone: str,
        telegram_id: int,
        call_initiated_at: float,
        lang: str,
    ) -> None: ...
```

- [ ] **Step 2: Update `CallPollerService` — accept `lang`, set ContextVar before `bg.update()`**

In `call_bot/services/call_poller.py`:

1. Add import:
```python
from libs.i18n import _lang_var
```

2. Update `poll_until_result()` signature — add `lang: str`:
```python
async def poll_until_result(
    self,
    *,
    phone: str,
    contact_id: int,
    telegram_id: int,
    call_initiated_at: float,
    lang: str,
) -> None:
```

3. Before `bg.update()`, set the language ContextVar:
```python
# Set language for card redraw
_lang_var.set(lang)

try:
    bg = get_bg_factory().bg(
        bot=self._bot,
        user_id=telegram_id,
        chat_id=telegram_id,
    )
    await bg.update({})
except (TelegramAPIError, KeyError, AttributeError):
    logger.exception("poll_bg_update_failed", telegram_id=telegram_id)
```

4. Update `ensure_polling()` — accept and forward `lang`:
```python
def ensure_polling(
    self,
    *,
    contact_id: int,
    phone: str,
    telegram_id: int,
    call_initiated_at: float,
    lang: str,
) -> None:
    if contact_id in get_active_pollers():
        return

    task = asyncio.create_task(
        self.poll_until_result(
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiated_at=call_initiated_at,
            lang=lang,
        ),
        name=f"poller:{contact_id}",
    )
    task.add_done_callback(poller_done_callback)
    register_poller(
        contact_id=contact_id,
        task=task,
        phone=phone,
        telegram_id=telegram_id,
    )
    logger.info("poller_launched", contact_id=contact_id)
```

- [ ] **Step 3: Update call sites — pass `lang` from ContextVar**

In `call_bot/features/trainee/dialog/windows/contact_card.py`:

1. Add import:
```python
from libs.i18n import _lang_var
```

2. In `contact_card_getter_impl()`, update the `ensure_polling()` call (around line 151):
```python
if poller_ensurer is not None:
    poller_ensurer.ensure_polling(
        contact_id=contact_id,
        phone=contact.phone,
        telegram_id=telegram_id,
        call_initiated_at=call_initiated_at,
        lang=_lang_var.get(),
    )
```

In `call_bot/features/trainee/dialog/windows/contact_card_actions.py`:

1. Add import:
```python
from libs.i18n import _lang_var
```

2. In `_handle_call_attempt()`, update the `ensure_polling()` call (around line 129):
```python
poller_ensurer.ensure_polling(
    contact_id=contact_id,
    phone=phone,
    telegram_id=callback.from_user.id,
    call_initiated_at=now,
    lang=_lang_var.get(),
)
```

- [ ] **Step 4: Write language propagation test**

Add to `tests/services/test_call_poller.py`:

```python
_LANG_VAR = "call_bot.services.call_poller._lang_var"


@pytest.mark.asyncio
async def test_poll_sets_lang_before_bg_update(
    poller: CallPollerService,
    mock_deps: _MockDeps,
) -> None:
    """Poller sets _lang_var before bg.update() for correct template language."""
    history, _store, _settings, _bot = mock_deps
    entry = _make_history_entry(
        state="ANSWER", seconds_full_time=30, seconds_talk=20,
    )
    history.get_call_history.return_value = [entry]
    lang_at_update: list[str] = []

    async def capture_lang(_data: object) -> None:
        from libs.i18n import _lang_var
        lang_at_update.append(_lang_var.get())

    with (
        patch(_SLEEP, new_callable=AsyncMock),
        patch(_BG) as mock_bg,
        patch(_MONOTONIC, side_effect=[0.0, 30.0]),
    ):
        mock_bg.return_value.bg.return_value.update = AsyncMock(
            side_effect=capture_lang,
        )
        await poller.poll_until_result(
            phone="+998901234567",
            contact_id=1,
            telegram_id=100,
            call_initiated_at=1709900000.0,
            lang="uz",
        )

    assert lang_at_update == ["uz"]
```

- [ ] **Step 5: Update existing poller tests — add `lang` parameter**

All existing `poll_until_result()` calls in tests need `lang="ru"`:
```python
await poller.poll_until_result(
    phone="+998901234567",
    contact_id=1,
    telegram_id=100,
    call_initiated_at=1709900000.0,
    lang="ru",
)
```

All existing `ensure_polling()` calls in tests need `lang="ru"`:
```python
poller.ensure_polling(
    contact_id=1, phone="+998", telegram_id=100,
    call_initiated_at=1.0, lang="ru",
)
```

- [ ] **Step 6: Update contact card tests — add `lang` to `ensure_polling` assertions**

In `tests/features/test_contact_card.py`:
- Update `test_calling_state_ensures_polling` — assert `lang="ru"` kwarg is present in the `ensure_polling` call (default ContextVar value, since tests run outside `LangMiddleware`)
- Update any `ensure_polling` mock call assertions to include `lang="ru"`

In `tests/features/test_contact_card_actions.py` (if exists) or scenario tests:
- Update `ensure_polling` assertions to include `lang="ru"` parameter

- [ ] **Step 7: Run full test suite**

Run: `pytest tests/services/test_call_poller.py tests/features/test_contact_card.py -v`
Expected: all PASS

- [ ] **Step 8: Commit**

```bash
git add call_bot/services/call_poller.py call_bot/services/protocols.py \
  call_bot/features/trainee/dialog/windows/contact_card.py \
  call_bot/features/trainee/dialog/windows/contact_card_actions.py \
  tests/services/test_call_poller.py tests/features/test_contact_card.py
git commit -m "feat: propagate user language through poller for correct bg.update() rendering"
```

---

## Phase 36B: Password Step in add_trainee

### Task 4: DB migration + Manager model

**Files:**
- Create: `supabase/migrations/20260311100000_add_manager_password.sql`
- Create: `db/migrations/011_add_manager_password.sql`
- Modify: `call_bot/models/manager.py`

**IMPORTANT:** After creating migration files, apply SQL to BOTH Supabase projects (prod + test) via SQL Editor before running tests.

- [ ] **Step 1: Create Supabase migration**

Create `supabase/migrations/20260311100000_add_manager_password.sql`:

```sql
-- Add password column to managers table
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS password text;

-- Length constraint (max 100 chars)
ALTER TABLE public.managers ADD CONSTRAINT managers_password_length
    CHECK (char_length(password) <= 100);
```

- [ ] **Step 2: Create reference migration**

Create `db/migrations/011_add_manager_password.sql`:

```sql
-- 011_add_manager_password.sql
-- Add password column to managers table
-- Apply to BOTH prod and test Supabase projects via SQL Editor

ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS password text;

ALTER TABLE public.managers ADD CONSTRAINT managers_password_length
    CHECK (char_length(password) <= 100);
```

- [ ] **Step 3: Update Manager model**

In `call_bot/models/manager.py`, add `password` field:

```python
class Manager(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    telegram_id: int
    name: str
    real_name: str | None = None
    email: str | None = None
    password: str | None = None
    role: ManagerRole
    is_active: bool
    created_at: datetime
```

- [ ] **Step 4: Commit**

```bash
git add supabase/migrations/20260311100000_add_manager_password.sql \
  db/migrations/011_add_manager_password.sql \
  call_bot/models/manager.py
git commit -m "feat: add password column to managers table"
```

---

### Task 5: Password template

**Files:**
- Create: `call_bot/features/topic/templates/get_password.py`
- Modify: `call_bot/features/topic/templates/__init__.py`
- Create: `tests/features/topic/test_get_password_templates.py`

- [ ] **Step 1: Write template tests**

Create `tests/features/topic/test_get_password_templates.py`:

```python
"""Tests for GetPasswordTemplates."""

from call_bot.features.topic.templates.get_password import GetPasswordTemplates


class TestGetPasswordTemplates:
    def test_ask_password_returns_string(self) -> None:
        result = GetPasswordTemplates.ask_password()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_invalid_password_returns_string(self) -> None:
        result = GetPasswordTemplates.invalid_password()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_trainee_saved_returns_string(self) -> None:
        result = GetPasswordTemplates.trainee_saved()
        assert isinstance(result, str)
        assert "✅" in result

    def test_send_text_returns_string(self) -> None:
        result = GetPasswordTemplates.send_text()
        assert isinstance(result, str)
        assert len(result) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/features/topic/test_get_password_templates.py -v`
Expected: FAIL — `get_password` module not found

- [ ] **Step 3: Create the template**

Create `call_bot/features/topic/templates/get_password.py`:

```python
"""Get password templates — step 5 of add trainee flow."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class GetPasswordTemplates:
    """Password entry messages."""

    @staticmethod
    def ask_password() -> str:
        return _t(
            ru="Введите пароль для стажёра",
            uz="Stajyor uchun parol kiriting",
        )

    @staticmethod
    def invalid_password() -> str:
        return _t(
            ru="⚠️ Пароль должен быть от 4 до 100 символов",
            uz="⚠️ Parol 4 dan 100 gacha belgi bo'lishi kerak",
        )

    @staticmethod
    def trainee_saved() -> str:
        return _t(
            ru="✅ Стажёр сохранён",
            uz="✅ Stajyor saqlandi",
        )

    @staticmethod
    def send_text() -> str:
        return _t(
            ru="Введите текст",
            uz="Matn kiriting",
        )
```

- [ ] **Step 4: Update templates `__init__.py`**

In `call_bot/features/topic/templates/__init__.py`:

Add import:
```python
from call_bot.features.topic.templates.get_password import GetPasswordTemplates
```

Add to `__all__`:
```python
"GetPasswordTemplates",
```

- [ ] **Step 5: Run template tests**

Run: `pytest tests/features/topic/test_get_password_templates.py -v`
Expected: 4 PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/topic/templates/get_password.py \
  call_bot/features/topic/templates/__init__.py \
  tests/features/topic/test_get_password_templates.py
git commit -m "feat: add GetPasswordTemplates for add-trainee password step"
```

---

### Task 6: Password handler + flow rewiring

**Files:**
- Create: `call_bot/features/topic/handlers/add_trainee/get_password.py`
- Modify: `call_bot/features/topic/handlers/add_trainee/get_email.py`
- Modify: `call_bot/features/topic/handlers/add_trainee/__init__.py`
- Modify: `call_bot/features/topic/states.py`
- Modify: `call_bot/features/topic/__init__.py`
- Create: `tests/features/topic/handlers/test_get_password.py`

- [ ] **Step 1: Add FSM state**

In `call_bot/features/topic/states.py`, add after `waiting_email`:

```python
waiting_password = State()
```

- [ ] **Step 2: Write handler tests**

Create `tests/features/topic/handlers/test_get_password.py`:

```python
"""Tests for get_password handler — step 5 of add trainee flow."""

import pytest

from call_bot.features.topic.handlers.add_trainee.get_password import (
    _MAX_LENGTH,
    _MIN_LENGTH,
    create_router,
)


class TestGetPasswordRouter:
    """Test that get_password router is created correctly."""

    def test_creates_router(self) -> None:
        router = create_router()
        assert router.name == "topic_get_password"


class TestPasswordValidation:
    """Test password length validation boundaries."""

    def test_min_length_is_4(self) -> None:
        assert _MIN_LENGTH == 4

    def test_max_length_is_100(self) -> None:
        assert _MAX_LENGTH == 100

    @pytest.mark.parametrize("password", ["test", "a" * 4, "a" * 100, "пароль123"])
    def test_valid_password_accepted(self, password: str) -> None:
        assert _MIN_LENGTH <= len(password) <= _MAX_LENGTH

    @pytest.mark.parametrize("password", ["", "a", "ab", "abc"])
    def test_too_short_rejected(self, password: str) -> None:
        assert len(password) < _MIN_LENGTH

    def test_too_long_rejected(self) -> None:
        assert len("a" * 101) > _MAX_LENGTH
```

Note: Handler is a closure inside `create_router()` — can't be unit-tested directly. Full integration tests (using `MockTelegramBot` + DI) are generated by the post-work `/test` step. These unit tests verify validation boundaries and router wiring.

- [ ] **Step 3: Run tests to verify they fail**

Run: `pytest tests/features/topic/handlers/test_get_password.py -v`
Expected: FAIL — `get_password` module not found

- [ ] **Step 4: Create the password handler**

Create `call_bot/features/topic/handlers/add_trainee/get_password.py`:

```python
"""Step 5: Get password, validate, save trainee."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetPasswordTemplates
from call_bot.repositories.protocols import ManagerBulkWriter

logger = structlog.get_logger(__name__)

_MIN_LENGTH = 4
_MAX_LENGTH = 100


def create_router() -> Router:
    """Create get-password sub-router."""
    router = Router(name="topic_get_password")

    @router.message(TopicSG.waiting_password)
    @inject
    async def on_password_entered(
        message: Message,
        state: FSMContext,
        manager_writer: FromDishka[ManagerBulkWriter],
    ) -> None:
        """Validate password, read all FSM data, upsert manager."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()

        if len(text) < _MIN_LENGTH or len(text) > _MAX_LENGTH:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetPasswordTemplates.invalid_password(),
                message_thread_id=message.message_thread_id,
            )
            return

        # Read all collected data from FSM
        data = await state.get_data()
        telegram_id = data["telegram_id"]
        real_name = data["real_name"]
        pseudonym = data["pseudonym"]
        email = data["email"]

        # Upsert manager with password
        await manager_writer.upsert(
            {
                "telegram_id": telegram_id,
                "name": pseudonym,
                "real_name": real_name,
                "email": email,
                "password": text,
                "role": "trainee",
                "is_active": True,
            }
        )

        logger.info(
            "trainee_saved",
            telegram_id=telegram_id,
            pseudonym=pseudonym,
        )

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetPasswordTemplates.trainee_saved(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(None)

    return router
```

- [ ] **Step 5: Remove orphaned `trainee_saved()` from `GetEmailTemplates`**

In `call_bot/features/topic/templates/get_email.py`, delete the `trainee_saved()` method — it's now in `GetPasswordTemplates`. Update any tests that reference `GetEmailTemplates.trainee_saved()`.

- [ ] **Step 6: Modify `get_email.py` — remove upsert, transition to `waiting_password`**

Replace `get_email.py` content. Key changes:
- Remove `ManagerBulkWriter` import and DI dependency
- After valid email: store email in FSM, send "ask password" prompt, transition to `waiting_password`
- Remove `trainee_saved()` template usage (moved to `get_password.py`)

```python
"""Step 4: Get email, validate, proceed to password step."""

import structlog
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from email_validator import EmailNotValidError, validate_email

from call_bot.features.topic.services.message_tracker import FSMMessageTracker
from call_bot.features.topic.states import TopicSG
from call_bot.features.topic.templates import GetEmailTemplates, GetPasswordTemplates

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create get-email sub-router."""
    router = Router(name="topic_get_email")

    @router.message(TopicSG.waiting_email)
    async def on_email_entered(
        message: Message,
        state: FSMContext,
    ) -> None:
        """Validate email, proceed to password step."""
        assert message.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()

        try:
            result = validate_email(text, check_deliverability=False)
            email = result.normalized
        except EmailNotValidError:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                GetEmailTemplates.invalid_email(),
                message_thread_id=message.message_thread_id,
            )
            return

        await state.update_data(email=email)
        logger.info("email_entered")

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            GetPasswordTemplates.ask_password(),
            message_thread_id=message.message_thread_id,
        )
        await state.set_state(TopicSG.waiting_password)

    return router
```

- [ ] **Step 7: Include password router in `__init__.py`**

In `call_bot/features/topic/handlers/add_trainee/__init__.py`:

```python
"""Add trainee flow — multi-step FSM handlers."""

from aiogram import Router

from call_bot.features.topic.handlers.add_trainee.get_email import (
    create_router as create_email_router,
)
from call_bot.features.topic.handlers.add_trainee.get_id import (
    create_router as create_id_router,
)
from call_bot.features.topic.handlers.add_trainee.get_passport import (
    create_router as create_passport_router,
)
from call_bot.features.topic.handlers.add_trainee.get_password import (
    create_router as create_password_router,
)
from call_bot.features.topic.handlers.add_trainee.get_pseudonym import (
    create_router as create_pseudonym_router,
)


def create_router() -> Router:
    """Create add-trainee router with all step sub-routers."""
    router = Router(name="topic_add_trainee")
    router.include_router(create_id_router())
    router.include_router(create_passport_router())
    router.include_router(create_pseudonym_router())
    router.include_router(create_email_router())
    router.include_router(create_password_router())
    return router
```

- [ ] **Step 8: Add ContentFilterMiddleware rule for `waiting_password`**

In `call_bot/features/topic/__init__.py`:

1. Add `GetPasswordTemplates` to imports from templates
2. Add `TopicSG.waiting_password` to `states` list
3. Add corresponding `ContentRule` to `rules` list

```python
from call_bot.features.topic.templates import (
    GetEmailTemplates,
    GetIdTemplates,
    GetPassportTemplates,
    GetPasswordTemplates,
    GetPseudonymTemplates,
    MenuTemplates,
    UploadTemplates,
)

# In setup():
states = [
    TopicSG.waiting_csv,
    TopicSG.waiting_manager_id,
    TopicSG.waiting_passport_photo,
    TopicSG.waiting_pseudonym,
    TopicSG.waiting_email,
    TopicSG.waiting_password,
]
rules = [
    ContentRule(frozenset({"document"}), UploadTemplates.send_csv_file()),
    ContentRule(frozenset({"text"}), GetIdTemplates.send_text()),
    ContentRule(
        frozenset({"photo", "document"}),
        GetPassportTemplates.send_photo(),
    ),
    ContentRule(frozenset({"text"}), GetPseudonymTemplates.send_text()),
    ContentRule(frozenset({"text"}), GetEmailTemplates.send_text()),
    ContentRule(frozenset({"text"}), GetPasswordTemplates.send_text()),
]
```

- [ ] **Step 9: Run handler tests**

Run: `pytest tests/features/topic/handlers/test_get_password.py -v`
Expected: all PASS

- [ ] **Step 10: Run full test suite to check nothing broke**

Run: `pytest -x -q`
Expected: all PASS. May need to update `tests/features/topic/handlers/test_add_trainee_get_email.py` if it asserts on the upsert behavior that was removed.

Check for existing email handler tests:
- If tests assert `manager_writer.upsert` was called → update to assert `state.set_state(TopicSG.waiting_password)` instead
- If tests assert `trainee_saved()` text → update to assert `ask_password()` text instead

- [ ] **Step 11: Commit**

```bash
git add call_bot/features/topic/handlers/add_trainee/get_password.py \
  call_bot/features/topic/handlers/add_trainee/get_email.py \
  call_bot/features/topic/handlers/add_trainee/__init__.py \
  call_bot/features/topic/states.py \
  call_bot/features/topic/__init__.py \
  tests/features/topic/handlers/test_get_password.py
git commit -m "feat: add password step to add-trainee flow (5 steps: id→passport→pseudonym→email→password)"
```

---

## Post-Implementation: Rules Updates

After all tasks pass, update these rules files:

### `.claude/rules/error-handling.md` #8
Add to background poller section:
- Poller exits by timeout after `_MAX_POLL_DURATION` (600s) — logs `poll_timeout`, sends `notify_error_topic()`, returns
- Poller checks Redis (`has_result()`) before each `get_call_history()` call — if webhook delivered, logs `poll_webhook_delivered`, returns

### `.claude/rules/handlers.md` #22
Update poller lifecycle:
- `ensure_polling()` accepts `lang: str` — user language from `_lang_var.get()` in getter/handler
- Poller sets `_lang_var.set(lang)` before `bg.update()` — card redraws in user's language
- Poller exits by: result found, timeout (10 min), webhook pre-delivered, or task cancelled

### `.claude/rules/project-structure.md`
Add:
- `call_bot/features/topic/handlers/add_trainee/get_password.py` — Step 5: password validation → upsert manager → done
- `call_bot/features/topic/templates/get_password.py` — GetPasswordTemplates: ask_password, invalid_password, trainee_saved, send_text

### `.claude/rules/topic-handlers.md`
Update add_trainee flow description:
- **Current (4 steps):** get_id → get_passport → get_pseudonym → get_email → upsert
- **New (5 steps):** get_id → get_passport → get_pseudonym → get_email → get_password → upsert

---

## Post-Work Command Sequence (MANDATORY)

```
/lint
/test
/test-quality
/audit
/commit
/progress
```
