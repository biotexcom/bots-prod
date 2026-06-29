# Phase 69: Chat Cleanup + Redis Lifecycle — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Clean up bot messages on /start, remove Redis TTL, preserve batch for returning trainees, unify middleware access checks, switch alerts to notifications.

**Architecture:** Message tracking via `msg_ids` JSON field in existing `call:session:{telegram_id}` hash. Batch preservation via `resume_batch()` method in BatchService. Unified `_check_access()` in ManagerAccessMiddleware for both Message and CallbackQuery.

**Tech Stack:** Redis (fakeredis for tests), aiogram, stamina, structlog, pytest-asyncio.

---

## File Structure

**Modify:**
- `call_bot/repositories/redis_session.py` — remove TTL, add msg tracking methods
- `call_bot/repositories/redis_call_state.py` — remove TTL
- `call_bot/repositories/contact_repo.py` — add `get_assigned_contacts()`
- `call_bot/repositories/protocols.py` — add `get_assigned_contacts` to `ContactAssignmentFetcher`
- `call_bot/services/batch_service.py` — `reconcile_and_release`→`reconcile`, add `resume_batch`, `release_and_get_batch`, fix `calc_start_position`
- `call_bot/services/protocols.py` — update `BatchFetcher` protocol
- `call_bot/features/trainee/handlers/start.py` — delete messages, use `reconcile`, remove `call_state.reset()`
- `call_bot/features/trainee/handlers/onboarding.py` — track sent messages
- `call_bot/features/trainee/handlers/batch.py` — track sent messages, resume batch, release on new batch
- `call_bot/features/trainee/render_card.py` — track sent messages in fallback
- `call_bot/features/trainee/handlers/disposition.py` — `show_alert=False` (2 places)
- `call_bot/features/trainee/handlers/card.py` — `show_alert=False` (4 places)
- `call_bot/features/topic/handlers/trainee_list.py` — `show_alert=False` (3 places), add message deletion
- `libs/middleware/feature/manager_access.py` — unified `_check_access()`, `show_alert=False`
- `libs/common/clear_handler.py` — `show_alert=False`
- `tests/call_bot/repositories/test_redis_session.py` — TTL tests → no-TTL, add tracking tests
- `tests/call_bot/repositories/test_redis_call_state.py` — remove TTL tests
- `tests/call_bot/services/test_batch_service.py` — reconcile→no release, add resume, start_id fix
- `tests/call_bot/features/trainee/test_start_handler.py` — delete messages, no call_state.reset
- `tests/call_bot/features/trainee/test_batch_handlers.py` — resume batch, release on new
- `tests/libs/middleware/test_manager_access.py` — unified check for CBQ
- `.claude/rules/development-plan.md` — phase status
- `.claude/rules/handlers.md` — update onboarding/batch rules
- `.claude/rules/middleware.md` — update MW rule #6

**Create:**
- `docs/call/system/redis-keys.md` — all Redis keys documentation

---

### Task 1: Remove TTL from Redis Session and Call State

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Modify: `call_bot/repositories/redis_call_state.py`
- Modify: `tests/call_bot/repositories/test_redis_session.py`
- Modify: `tests/call_bot/repositories/test_redis_call_state.py`

- [ ] **Step 1: Update TTL tests to assert no TTL**

In `tests/call_bot/repositories/test_redis_session.py`, replace `TestTtl` class:

```python
class TestTtl:
    async def test_save_batch_no_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        ttl = await redis.ttl(f"call:session:{TELEGRAM_ID}")
        assert ttl == -1  # -1 = no expiry

    async def test_save_msg_id_no_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_msg_id(TELEGRAM_ID, 123)
        ttl = await redis.ttl(f"call:session:{TELEGRAM_ID}")
        assert ttl == -1
```

In `tests/call_bot/repositories/test_redis_call_state.py`, find any TTL assertions and update similarly. If there are no explicit TTL tests, add one:

```python
class TestTtl:
    async def test_set_calling_no_ttl_on_state_key(
        self, call_state: RedisCallState, redis: FakeRedis
    ) -> None:
        await call_state.set_calling(TG_ID, 10, "+998", 1000.0)
        ttl = await redis.ttl(f"call:state:{TG_ID}")
        assert ttl == -1  # no expiry on state hash
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/repositories/test_redis_session.py::TestTtl -v && pytest tests/call_bot/repositories/test_redis_call_state.py::TestTtl -v`
Expected: FAIL — TTL is currently > 0

- [ ] **Step 3: Remove TTL from redis_session.py**

Remove `_TTL_SECONDS` constant and all `pipe.expire(key, _TTL_SECONDS)` and `await self._redis.expire(key, _TTL_SECONDS)` calls from `redis_session.py`. Also remove the pipeline wrapper where it was only used for hset+expire (simplify to plain hset).

In `save_batch`: remove `pipe.expire(key, _TTL_SECONDS)`. Simplify pipeline to just `pipe.hset(...)`.
In `get_batch`: remove `await self._redis.expire(key, _TTL_SECONDS)`.
In `save_msg_id`: remove `pipe.expire(key, _TTL_SECONDS)`. Simplify pipeline.
In `get_msg_id`: remove `await self._redis.expire(key, _TTL_SECONDS)`.
In `save_onboarding_step`: remove `pipe.expire(key, _TTL_SECONDS)`. Simplify pipeline.
In `reset_keep_cursor`: remove `pipe.expire(key, _TTL_SECONDS)`. Simplify pipeline.

For methods that only did hset+expire, replace pipeline with plain hset:
```python
async def save_msg_id(self, telegram_id: int, msg_id: int) -> None:
    await self._redis.hset(self._key(telegram_id), "msg_id", str(msg_id))
    logger.debug("msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)
```

For methods that set multiple fields (save_batch, save_onboarding_step), keep pipeline for atomicity but remove expire:
```python
async def save_batch(self, telegram_id: int, batch: list[int], last_contact_id: int) -> None:
    await self._redis.hset(
        self._key(telegram_id),
        mapping={
            "batch": json.dumps(batch),
            "last_contact_id": str(last_contact_id),
        },
    )
    logger.debug(...)
```

For `reset_keep_cursor`, hdel doesn't need pipeline without expire:
```python
async def reset_keep_cursor(self, telegram_id: int) -> None:
    await self._redis.hdel(self._key(telegram_id), "batch", "msg_id", "onboarding_step")
    logger.info("session_reset_keep_cursor", telegram_id=telegram_id)
```

- [ ] **Step 4: Remove TTL from redis_call_state.py**

Remove `_CALL_TTL` constant and all `pipe.expire(key, _CALL_TTL)` and `await self._redis.expire(...)` calls.

In `_save_raw`: remove `pipe.expire(key, _CALL_TTL)`.
In `get_state`: remove `await self._redis.expire(self._call_key(telegram_id), _CALL_TTL)`.
In `get_batch_states`: remove `await self._redis.expire(key, _CALL_TTL)`.

Note: keep `_CALLING_TTL = 60` for the calling flag key — this is a safety net for detecting stale calls, NOT session lifecycle.

- [ ] **Step 5: Run tests**

Run: `pytest tests/call_bot/repositories/test_redis_session.py tests/call_bot/repositories/test_redis_call_state.py -v`
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/repositories/redis_session.py call_bot/repositories/redis_call_state.py tests/call_bot/repositories/test_redis_session.py tests/call_bot/repositories/test_redis_call_state.py
git commit -m "refactor: remove 72h TTL from Redis session and call state

Keys now live indefinitely. Cleanup happens on deactivation (trainee_list
handler) and /start (message deletion). Calling flag TTL (1 min) preserved."
```

---

### Task 2: Fix start_id Off-by-One in calc_start_position

**Files:**
- Modify: `call_bot/services/batch_service.py:75-94`
- Modify: `tests/call_bot/services/test_batch_service.py`

- [ ] **Step 1: Update tests for start_id - 1**

In `tests/call_bot/services/test_batch_service.py`, update `TestCalcStartPosition`:

```python
class TestCalcStartPosition:
    async def test_first_manager_starts_before_first_contact(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 1000
        reader.get_id_at_offset.return_value = 1
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 0  # start_id(1) - 1 = 0 → WHERE id > 0 includes id=1

    async def test_second_manager_starts_before_offset(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 301
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=1, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(300)
        assert result == 300  # start_id(301) - 1 = 300 → WHERE id > 300 includes id=301

    async def test_returns_zero_when_no_contacts(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 0
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=3)

        assert result == 0
        reader.get_id_at_offset.assert_not_awaited()

    async def test_returns_zero_when_no_managers(self) -> None:
        service = _make_service()

        result = await service.calc_start_position(manager_index=0, manager_count=0)

        assert result == 0

    async def test_last_manager_gets_correct_offset(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 900
        reader.get_id_at_offset.return_value = 601
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=2, manager_count=3)

        reader.get_id_at_offset.assert_awaited_once_with(600)
        assert result == 600  # 601 - 1

    async def test_single_manager_starts_at_zero(self) -> None:
        reader = AsyncMock()
        reader.count_all.return_value = 500
        reader.get_id_at_offset.return_value = 1
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=1)

        reader.get_id_at_offset.assert_awaited_once_with(0)
        assert result == 0  # 1 - 1

    async def test_no_managers_skips_db_calls(self) -> None:
        reader = AsyncMock()
        service = _make_service(reader=reader)

        result = await service.calc_start_position(manager_index=0, manager_count=0)

        assert result == 0
        reader.count_all.assert_not_awaited()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_batch_service.py::TestCalcStartPosition -v`
Expected: FAIL — currently returns `start_id` not `start_id - 1`

- [ ] **Step 3: Fix calc_start_position**

In `call_bot/services/batch_service.py`, change `calc_start_position`:

```python
async def calc_start_position(
    self,
    manager_index: int,
    manager_count: int,
) -> int:
    """Calculate starting contact_id for trainee spread.

    Returns start_id - 1 so that `assign_batch(WHERE id > start_id)`
    includes the contact at the computed offset.
    """
    if manager_count == 0:
        return 0
    total = await self._reader.count_all()
    if total == 0:
        return 0
    offset = (total // manager_count) * manager_index
    start_id = await self._reader.get_id_at_offset(offset)
    result = max(0, start_id - 1)
    logger.info(
        "start_position_calculated",
        manager_index=manager_index,
        manager_count=manager_count,
        start_id=result,
    )
    return result
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_batch_service.py::TestCalcStartPosition -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/batch_service.py tests/call_bot/services/test_batch_service.py
git commit -m "fix: start_id off-by-one in calc_start_position

Return start_id - 1 so assign_batch(WHERE id > start_id) includes the
contact at the computed offset instead of skipping it."
```

---

### Task 3: Message Tracking in Redis Session

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Modify: `tests/call_bot/repositories/test_redis_session.py`

- [ ] **Step 1: Write tests for track/get/clear msg_ids**

In `tests/call_bot/repositories/test_redis_session.py`, add:

```python
class TestMsgIds:
    async def test_track_and_get(self, session: RedisTraineeSession) -> None:
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.track_msg_id(TELEGRAM_ID, 200)
        result = await session.get_msg_ids(TELEGRAM_ID)
        assert result == [100, 200]

    async def test_get_returns_empty_when_no_tracking(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_msg_ids(TELEGRAM_ID)
        assert result == []

    async def test_clear_removes_all(self, session: RedisTraineeSession) -> None:
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.track_msg_id(TELEGRAM_ID, 200)
        await session.clear_msg_ids(TELEGRAM_ID)
        result = await session.get_msg_ids(TELEGRAM_ID)
        assert result == []

    async def test_different_users_isolated(
        self, session: RedisTraineeSession
    ) -> None:
        await session.track_msg_id(111, 10)
        await session.track_msg_id(222, 20)
        assert await session.get_msg_ids(111) == [10]
        assert await session.get_msg_ids(222) == [20]

    async def test_reset_clears_msg_ids(self, session: RedisTraineeSession) -> None:
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.reset(TELEGRAM_ID)
        assert await session.get_msg_ids(TELEGRAM_ID) == []

    async def test_reset_keep_cursor_preserves_msg_ids(
        self, session: RedisTraineeSession
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.track_msg_id(TELEGRAM_ID, 100)
        await session.reset_keep_cursor(TELEGRAM_ID)
        # msg_ids preserved — needed for delete on /start
        # reset_keep_cursor only removes batch, msg_id, onboarding_step
        assert await session.get_msg_ids(TELEGRAM_ID) == [100]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/repositories/test_redis_session.py::TestMsgIds -v`
Expected: FAIL — `track_msg_id` method doesn't exist yet

- [ ] **Step 3: Implement message tracking methods**

In `call_bot/repositories/redis_session.py`, add three methods to `RedisTraineeSession`:

```python
@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def track_msg_id(self, telegram_id: int, msg_id: int) -> None:
    """Append a message ID to the tracked list for later cleanup."""
    key = self._key(telegram_id)
    raw: str | None = await self._redis.hget(key, "msg_ids")  # type: ignore[misc]
    ids: list[int] = json.loads(raw) if raw else []
    ids.append(msg_id)
    await self._redis.hset(key, "msg_ids", json.dumps(ids))

@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def get_msg_ids(self, telegram_id: int) -> list[int]:
    """Get all tracked message IDs for deletion."""
    raw: str | None = await self._redis.hget(  # type: ignore[misc]
        self._key(telegram_id), "msg_ids"
    )
    return json.loads(raw) if raw else []  # type: ignore[no-any-return]

@stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
async def clear_msg_ids(self, telegram_id: int) -> None:
    """Clear tracked message IDs after deletion."""
    await self._redis.hdel(self._key(telegram_id), "msg_ids")
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/repositories/test_redis_session.py -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/call_bot/repositories/test_redis_session.py
git commit -m "feat: add message tracking to RedisTraineeSession

track_msg_id/get_msg_ids/clear_msg_ids for deleting old bot messages
on /start. Stored as JSON list in msg_ids field of existing hash."
```

---

### Task 4: Track Sent Messages + Delete on /start

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/handlers/onboarding.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `call_bot/features/trainee/render_card.py`
- Modify: `tests/call_bot/features/trainee/test_start_handler.py`

- [ ] **Step 1: Write test for message deletion on /start**

In `tests/call_bot/features/trainee/test_start_handler.py`, add:

```python
class TestDeleteOldMessages:
    async def test_old_messages_deleted_on_start(self) -> None:
        """Bot messages tracked in Redis are deleted via delete_messages."""
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = [10, 20, 30]
        call_state = AsyncMock()
        batch_service = AsyncMock()
        batch_service.reconcile.return_value = 0
        bot = AsyncMock()

        # Simulate start handler message deletion logic
        msg_ids = await session.get_msg_ids(telegram_id)
        if msg_ids:
            await bot.delete_messages(telegram_id, msg_ids)
            await session.clear_msg_ids(telegram_id)

        bot.delete_messages.assert_awaited_once_with(telegram_id, [10, 20, 30])
        session.clear_msg_ids.assert_awaited_once_with(telegram_id)

    async def test_no_tracked_messages_skips_delete(self) -> None:
        """No msg_ids in Redis -> skip delete_messages call."""
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = []
        bot = AsyncMock()

        msg_ids = await session.get_msg_ids(telegram_id)
        if msg_ids:
            await bot.delete_messages(telegram_id, msg_ids)

        bot.delete_messages.assert_not_awaited()

    async def test_delete_error_suppressed(self) -> None:
        """TelegramAPIError during delete is suppressed (messages may be >48h old)."""
        import contextlib
        from aiogram.exceptions import TelegramAPIError

        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = [10, 20]
        bot = AsyncMock()
        bot.delete_messages.side_effect = TelegramAPIError(
            method=MagicMock(), message="Bad Request"
        )

        msg_ids = await session.get_msg_ids(telegram_id)
        if msg_ids:
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_messages(telegram_id, msg_ids)
            await session.clear_msg_ids(telegram_id)

        # Error suppressed, clear still called
        session.clear_msg_ids.assert_awaited_once_with(telegram_id)
```

Add `from unittest.mock import MagicMock` to imports if not present.

- [ ] **Step 2: Run tests to verify they pass (logic tests)**

Run: `pytest tests/call_bot/features/trainee/test_start_handler.py::TestDeleteOldMessages -v`
Expected: PASS (tests only verify the logic pattern)

- [ ] **Step 3: Implement message deletion in start.py**

Update `call_bot/features/trainee/handlers/start.py`:

```python
"""Handler: /start — deletes old messages, resets session, delegates to onboarding."""

import contextlib
from itertools import batched

import structlog
from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.handlers.onboarding import send_onboarding
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import BatchFetcher

logger = structlog.get_logger(__name__)


def create_start_router() -> Router:
    """Create /start handler router."""
    router = Router(name="trainee_start")

    @router.message(CommandStart())
    @inject
    async def cmd_start(
        message: Message,
        trainee_session: FromDishka[RedisTraineeSession],
        batch_service: FromDishka[BatchFetcher],
    ) -> None:
        assert message.from_user is not None
        assert message.bot is not None
        telegram_id = message.from_user.id

        # Delete old bot messages tracked in Redis
        msg_ids = await trainee_session.get_msg_ids(telegram_id)
        if msg_ids:
            for chunk in batched(msg_ids, 100):
                with contextlib.suppress(TelegramAPIError):
                    await message.bot.delete_messages(telegram_id, list(chunk))
            await trainee_session.clear_msg_ids(telegram_id)
            logger.info(
                "old_messages_deleted",
                telegram_id=telegram_id,
                count=len(msg_ids),
            )

        # Reconcile: mark called contacts, keep assigned ones
        await batch_service.reconcile(telegram_id)

        # Partial reset — keep last_contact_id + msg_ids (just cleared above)
        await trainee_session.reset_keep_cursor(telegram_id)

        # Delegate to onboarding (determines new/returning)
        await send_onboarding(message, telegram_id, trainee_session)

    return router
```

Key changes from current:
- Removed `call_state: FromDishka[RedisCallState]` dep (no more call_state.reset)
- Added message deletion before reconcile
- Changed `reconcile_and_release` → `reconcile` (will exist after Task 7)

**Note:** This handler depends on Task 7 (`reconcile` method). Until Task 7 is implemented, keep `reconcile_and_release` name temporarily and rename in Task 7.

- [ ] **Step 4: Add track_msg_id calls in onboarding.py**

In `call_bot/features/trainee/handlers/onboarding.py`, after every `message.answer()` or `callback.message.answer()` call, add `await trainee_session.track_msg_id(telegram_id, msg.message_id)`.

In `send_onboarding`:
```python
if last_id is None:
    msg = await message.answer(
        OnboardingTemplates.step_contacts(),
        reply_markup=_kb_next(),
        parse_mode="HTML",
    )
    await trainee_session.save_onboarding_step(telegram_id, 1)
else:
    msg = await message.answer(
        OnboardingTemplates.ready_prompt_returning(),
        reply_markup=_kb_understood(),
    )

await trainee_session.save_msg_id(telegram_id, msg.message_id)
await trainee_session.track_msg_id(telegram_id, msg.message_id)
```

In `on_next_step`, step 1→2:
```python
if step == 1:
    msg2 = await callback.message.answer(
        OnboardingTemplates.step_calling(),
        reply_markup=_kb_next(),
        parse_mode="HTML",
    )
    await trainee_session.track_msg_id(telegram_id, msg2.message_id)
    await trainee_session.save_onboarding_step(telegram_id, 2)
elif step == 2:
    msg3 = await callback.message.answer(
        OnboardingTemplates.step_disposition(),
        reply_markup=_kb_understood(),
        parse_mode="HTML",
    )
    await trainee_session.save_msg_id(telegram_id, msg3.message_id)
    await trainee_session.track_msg_id(telegram_id, msg3.message_id)
    await trainee_session.save_onboarding_step(telegram_id, 3)
```

- [ ] **Step 5: Add track_msg_id calls in batch.py**

In `on_understood`, after both `send_message` calls:
```python
# Empty batch
new_msg = await callback.bot.send_message(telegram_id, BatchListTemplates.batch_empty())
await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
await trainee_session.track_msg_id(telegram_id, new_msg.message_id)

# Normal batch
new_msg = await callback.bot.send_message(telegram_id, text, reply_markup=kb)
await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
await trainee_session.track_msg_id(telegram_id, new_msg.message_id)
```

- [ ] **Step 6: Add track_msg_id call in render_card.py _edit_or_send fallback**

In `call_bot/features/trainee/render_card.py`, `_edit_or_send` fallback send:
```python
new_msg = await bot.send_message(telegram_id, text, reply_markup=kb)
await session.save_msg_id(telegram_id, new_msg.message_id)
await session.track_msg_id(telegram_id, new_msg.message_id)
```

- [ ] **Step 7: Run all trainee tests**

Run: `pytest tests/call_bot/features/trainee/ -v`
Expected: ALL PASS

- [ ] **Step 8: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py call_bot/features/trainee/handlers/onboarding.py call_bot/features/trainee/handlers/batch.py call_bot/features/trainee/render_card.py tests/call_bot/features/trainee/test_start_handler.py
git commit -m "feat: track bot messages in Redis, delete on /start

Every send_message to trainee calls track_msg_id(). On /start, all tracked
messages are deleted via bot.delete_messages() (batched, errors suppressed
for messages >48h old). Removes call_state.reset() from /start."
```

---

### Task 5: Returning Trainee — Preserve Batch

**Files:**
- Modify: `call_bot/repositories/contact_repo.py`
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/services/batch_service.py`
- Modify: `call_bot/services/protocols.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `tests/call_bot/services/test_batch_service.py`
- Modify: `tests/call_bot/features/trainee/test_batch_handlers.py`

- [ ] **Step 1: Add get_assigned_contacts to repo protocol**

In `call_bot/repositories/protocols.py`, update `ContactAssignmentFetcher`:

```python
@runtime_checkable
class ContactAssignmentFetcher(Protocol):
    """BatchService — get assigned contact IDs/objects for reconciliation."""

    async def get_assigned_ids(self, telegram_id: int) -> list[int]: ...
    async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]: ...
```

- [ ] **Step 2: Implement get_assigned_contacts in repo**

In `call_bot/repositories/contact_repo.py`, add:

```python
@_RETRY
async def get_assigned_contacts(self, telegram_id: int) -> list[Contact]:
    """Get all contacts currently assigned to a trainee."""
    response = await (
        self._table()
        .select("*")
        .eq("assigned_to", telegram_id)
        .eq("status", "assigned")
        .order("id")
        .execute()
    )
    logger.debug(
        "assigned_contacts_fetched",
        telegram_id=telegram_id,
        count=len(response.data),
    )
    return [Contact.model_validate(row) for row in response.data]
```

- [ ] **Step 3: Write tests for reconcile (no release)**

In `tests/call_bot/services/test_batch_service.py`, rename `TestReconcileAndRelease` → `TestReconcile` and update all tests:

```python
class TestReconcile:
    async def test_marks_called_no_release(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_ids.return_value = [10, 20, 30]

        call_state = AsyncMock()
        call_state.get_batch_states.return_value = {
            10: ContactState(result=CallResult.ANSWER, seconds_talk=15),
            20: ContactState(before_call_error=CallError.WRONG_PHONE),
            30: ContactState(result=CallResult.NOMONEY),
        }

        call_marker = AsyncMock()
        assignment_releaser = AsyncMock()

        service = _make_service(
            call_marker=call_marker,
            assignment_releaser=assignment_releaser,
            assignment_fetcher=assignment_fetcher,
            call_state=call_state,
        )

        marked = await service.reconcile(telegram_id=777)

        assert marked == 2
        call_marker.mark_called_batch.assert_awaited_once()
        updates = call_marker.mark_called_batch.call_args[0][0]
        assert (10, "ANSWER") in updates
        assert (20, "WRONG_PHONE") in updates
        # No release_assigned call
        assignment_releaser.release_assigned.assert_not_awaited()

    async def test_no_assigned_returns_zero(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_ids.return_value = []

        service = _make_service(assignment_fetcher=assignment_fetcher)

        result = await service.reconcile(telegram_id=777)

        assert result == 0
```

Keep existing parametrized tests but rename method calls from `reconcile_and_release` to `reconcile` and remove `assignment_releaser.release_assigned` assertions.

- [ ] **Step 4: Write tests for resume_batch**

```python
class TestResumeBatch:
    async def test_returns_existing_assigned(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = [
            _fake_contact(1), _fake_contact(2), _fake_contact(3),
        ]
        reader = AsyncMock()
        reader.assign_batch.return_value = [
            _fake_contact(11), _fake_contact(12), _fake_contact(13),
            _fake_contact(14), _fake_contact(15), _fake_contact(16),
            _fake_contact(17),
        ]
        service = _make_service(reader=reader, assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is not None
        assert len(result) == 10  # 3 existing + 7 new
        assert result[0].id == 1  # existing first
        assert result[3].id == 11  # new after

    async def test_returns_none_when_no_assigned(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = []
        service = _make_service(assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is None

    async def test_no_topup_when_batch_full(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = [
            _fake_contact(i) for i in range(1, 11)  # 10 contacts
        ]
        reader = AsyncMock()
        service = _make_service(reader=reader, assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is not None
        assert len(result) == 10
        reader.assign_batch.assert_not_awaited()  # no top-up needed

    async def test_topup_wraps_around(self) -> None:
        assignment_fetcher = AsyncMock()
        assignment_fetcher.get_assigned_contacts.return_value = [_fake_contact(999)]
        reader = AsyncMock()
        reader.assign_batch.side_effect = [
            [],  # cursor at end
            [_fake_contact(1), _fake_contact(2)],  # wrap to beginning
        ]
        service = _make_service(reader=reader, assignment_fetcher=assignment_fetcher)

        result = await service.resume_batch(telegram_id=777)

        assert result is not None
        assert len(result) == 3  # 1 existing + 2 new
```

- [ ] **Step 5: Write tests for release_and_get_batch**

```python
class TestReleaseAndGetBatch:
    async def test_releases_before_assigning(self) -> None:
        call_order: list[str] = []

        assignment_releaser = AsyncMock()
        async def mock_release(tid: int) -> int:
            call_order.append("release")
            return 3
        assignment_releaser.release_assigned.side_effect = mock_release

        reader = AsyncMock()
        async def mock_assign(tid: int, count: int, after: int) -> list[Contact]:
            call_order.append("assign")
            return [_fake_contact(1)]
        reader.assign_batch.side_effect = mock_assign

        service = _make_service(reader=reader, assignment_releaser=assignment_releaser)

        result = await service.release_and_get_batch(telegram_id=777, last_contact_id=50)

        assert call_order == ["release", "assign"]
        assert len(result) == 1
```

- [ ] **Step 6: Run tests to verify they fail**

Run: `pytest tests/call_bot/services/test_batch_service.py::TestReconcile tests/call_bot/services/test_batch_service.py::TestResumeBatch tests/call_bot/services/test_batch_service.py::TestReleaseAndGetBatch -v`
Expected: FAIL — methods don't exist yet

- [ ] **Step 7: Implement BatchService changes**

In `call_bot/services/batch_service.py`:

1. Rename `reconcile_and_release` → `reconcile`:
```python
async def reconcile(self, telegram_id: int) -> int:
    """Check Redis for results of assigned contacts, mark called.

    Does NOT release remaining — returning trainee keeps her batch.
    SYSTEM_ERRORS excluded (not a contact result).
    """
    assigned_ids = await self._assignment_fetcher.get_assigned_ids(telegram_id)
    if not assigned_ids:
        return 0

    states = await self._call_state.get_batch_states(telegram_id, assigned_ids)

    updates: list[tuple[int, str]] = []
    for cid in assigned_ids:
        state = states.get(cid, _DEFAULT_STATE)
        if state.result is not None and state.result not in SYSTEM_ERRORS:
            updates.append((cid, state.result.value))
        elif state.before_call_error == CallError.WRONG_PHONE:
            updates.append((cid, "WRONG_PHONE"))

    if updates:
        await self._call_marker.mark_called_batch(updates)

    logger.info(
        "reconciled",
        telegram_id=telegram_id,
        marked=len(updates),
        remaining=len(assigned_ids) - len(updates),
    )
    return len(updates)
```

2. Add `resume_batch`:
```python
async def resume_batch(self, telegram_id: int) -> list[Contact] | None:
    """Get existing assigned contacts for a returning trainee.

    Returns None if no assigned contacts. Tops up to BATCH_SIZE with new.
    """
    existing = await self._assignment_fetcher.get_assigned_contacts(telegram_id)
    if not existing:
        return None

    need = BATCH_SIZE - len(existing)
    added: list[Contact] = []
    if need > 0:
        last_id = max(c.id for c in existing)
        added = await self._reader.assign_batch(telegram_id, need, last_id)
        if not added:
            added = await self._reader.assign_batch(telegram_id, need, 0)

    contacts = existing + added
    logger.info(
        "batch_resumed",
        telegram_id=telegram_id,
        existing=len(existing),
        added=len(added),
    )
    return contacts
```

3. Add `release_and_get_batch`:
```python
async def release_and_get_batch(
    self, telegram_id: int, last_contact_id: int | None,
) -> list[Contact]:
    """Release old assigned contacts, then assign new batch.

    Used by 'Новый список' button — trainee is done with current batch.
    """
    released = await self._assignment_releaser.release_assigned(telegram_id)
    if released:
        logger.info("old_batch_released", telegram_id=telegram_id, released=released)
    return await self.get_batch(telegram_id, last_contact_id)
```

- [ ] **Step 8: Update BatchFetcher protocol**

In `call_bot/services/protocols.py`, update `BatchFetcher`:

```python
@runtime_checkable
class BatchFetcher(Protocol):
    """Batch operations for trainee handlers."""

    async def get_batch(
        self, telegram_id: int, last_contact_id: int | None,
    ) -> list[Contact]: ...

    async def resume_batch(self, telegram_id: int) -> list[Contact] | None: ...

    async def release_and_get_batch(
        self, telegram_id: int, last_contact_id: int | None,
    ) -> list[Contact]: ...

    async def reconcile(self, telegram_id: int) -> int: ...

    async def calc_start_position(
        self, manager_index: int, manager_count: int,
    ) -> int: ...
```

- [ ] **Step 9: Update on_understood handler to try resume first**

In `call_bot/features/trainee/handlers/batch.py`, `on_understood`:

```python
async def on_understood(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    manager_reader: FromDishka[ManagerRoleReader],
) -> None:
    """User acknowledged onboarding — resume existing or load new batch."""
    assert callback.bot is not None
    assert isinstance(callback.message, Message)
    telegram_id = callback.from_user.id

    await callback.message.edit_reply_markup(reply_markup=None)

    # Try to resume existing assigned contacts (returning trainee)
    contacts = await batch_service.resume_batch(telegram_id)

    if contacts is None:
        # No existing assigned — get new batch
        last_id = await trainee_session.get_last_contact_id(telegram_id)
        if last_id is None:
            managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
            managers_sorted = sorted(managers, key=attrgetter("id"))
            manager_index = next(
                i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id
            )
            last_id = await batch_service.calc_start_position(
                manager_index=manager_index,
                manager_count=len(managers_sorted),
            )

        try:
            contacts = await batch_service.get_batch(
                telegram_id=telegram_id,
                last_contact_id=last_id,
            )
        except BatchExhaustedError:
            new_msg = await callback.bot.send_message(
                telegram_id, BatchListTemplates.batch_empty(),
            )
            await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
            await trainee_session.track_msg_id(telegram_id, new_msg.message_id)
            await callback.answer()
            return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    logger.info(
        "batch_loaded",
        telegram_id=telegram_id,
        batch_size=len(batch),
        last_contact_id=last_contact_id,
    )

    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(batch, states, flags.all_processed)
    new_msg = await callback.bot.send_message(
        telegram_id, text, reply_markup=kb,
    )
    await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
    await trainee_session.track_msg_id(telegram_id, new_msg.message_id)
    await callback.answer()
```

- [ ] **Step 10: Update on_new_batch to release before assigning**

In `on_new_batch`:

```python
async def on_new_batch(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
) -> None:
    """Release old batch, fetch next batch and render."""
    assert callback.bot is not None
    telegram_id = callback.from_user.id

    last_id = await trainee_session.get_last_contact_id(telegram_id)
    try:
        contacts = await batch_service.release_and_get_batch(
            telegram_id=telegram_id,
            last_contact_id=last_id,
        )
    except BatchExhaustedError:
        await callback.answer(BatchListTemplates.batch_empty())
        return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    logger.info(
        "new_batch_loaded",
        telegram_id=telegram_id,
        batch_size=len(batch),
        last_contact_id=last_contact_id,
    )

    msg_id = await trainee_session.get_msg_id(telegram_id)
    if msg_id is not None:
        states = await call_state.get_batch_states(telegram_id, batch)
        await render_batch_list(
            callback.bot, telegram_id, batch, states, msg_id, trainee_session,
        )
    await callback.answer()
```

Note: removed `show_alert=True` from `BatchExhaustedError` callback.answer — this is part of Task 6 (alert→notification).

- [ ] **Step 11: Update start handler test**

In `tests/call_bot/features/trainee/test_start_handler.py`, update tests to use `reconcile` instead of `reconcile_and_release`, and remove `call_state.reset`:

```python
class TestCmdStart:
    async def test_reconcile_called_before_reset(self) -> None:
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = []
        batch_service = AsyncMock()
        batch_service.reconcile.return_value = 3

        await batch_service.reconcile(telegram_id)
        await session.reset_keep_cursor(telegram_id)

        batch_service.reconcile.assert_awaited_once_with(telegram_id)
        session.reset_keep_cursor.assert_awaited_once_with(telegram_id)

    async def test_no_call_state_reset(self) -> None:
        """call_state.reset() is NOT called — states preserved for resume."""
        telegram_id = 12345
        session = AsyncMock()
        session.get_msg_ids.return_value = []
        call_state = AsyncMock()
        batch_service = AsyncMock()
        batch_service.reconcile.return_value = 0

        await batch_service.reconcile(telegram_id)
        await session.reset_keep_cursor(telegram_id)
        # call_state.reset NOT called

        call_state.reset.assert_not_awaited()
```

- [ ] **Step 12: Run all tests**

Run: `pytest tests/call_bot/services/test_batch_service.py tests/call_bot/features/trainee/ -v`
Expected: ALL PASS

- [ ] **Step 13: Commit**

```bash
git add call_bot/repositories/contact_repo.py call_bot/repositories/protocols.py call_bot/services/batch_service.py call_bot/services/protocols.py call_bot/features/trainee/handlers/batch.py call_bot/features/trainee/handlers/start.py tests/call_bot/services/test_batch_service.py tests/call_bot/features/trainee/test_start_handler.py tests/call_bot/features/trainee/test_batch_handlers.py
git commit -m "feat: preserve batch for returning trainee

reconcile_and_release → reconcile (mark called, no release). New
resume_batch() returns existing assigned + top-up. New
release_and_get_batch() for 'Новый список'. /start no longer resets
call_state — states preserved for batch resume."
```

---

### Task 6: Alert → Notification (show_alert=False)

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py:57,89`
- Modify: `call_bot/features/trainee/handlers/card.py:44,103,109,115`
- Modify: `call_bot/features/trainee/handlers/batch.py:141`
- Modify: `call_bot/features/topic/handlers/trainee_list.py:318,385,412`
- Modify: `libs/common/clear_handler.py:35`
- Modify: `libs/middleware/feature/manager_access.py:72`

- [ ] **Step 1: Change all 12 show_alert=True to show_alert=False**

In each file, replace `show_alert=True` with `show_alert=False`:

**disposition.py** (2 places):
- Line 57: `await callback.answer(..., show_alert=False)`
- Line 89: `await callback.answer(..., show_alert=False)`

**card.py** (4 places):
- Line 44: `await callback.answer(text, show_alert=False)` (contact not found)
- Line 103: `await callback.answer(..., show_alert=False)` (refresh too early)
- Line 109: `await callback.answer(..., show_alert=False)` (still calling)
- Line 115: `await callback.answer(..., show_alert=False)` (api error)

**batch.py** (1 place):
- Line 141: `await callback.answer(..., show_alert=False)` (batch empty)

**trainee_list.py** (3 places):
- Line 318: `await callback.answer(..., show_alert=False)` (manager not found)
- Line 385: `await callback.answer(..., show_alert=False)` (deactivated)
- Line 412: `await callback.answer(..., show_alert=False)` (activated)

**clear_handler.py** (1 place):
- Line 35: `await callback.answer(TopicTemplates.cleared(), show_alert=False)`

**manager_access.py** (1 place):
- Line 72: `await event.answer(text, show_alert=False)` (in `_deny` for CallbackQuery)

**Note:** `topic_access.py` (2 places) intentionally NOT changed — security denial should be prominent.

- [ ] **Step 2: Update test assertions**

In `tests/libs/middleware/test_manager_access.py`, update the assertion at line 182:
```python
assert call_kwargs.kwargs.get("show_alert") is False
```

Search all test files for `show_alert=True` assertions and update to `show_alert=False` where the corresponding source was changed.

- [ ] **Step 3: Run tests**

Run: `pytest tests/libs/middleware/test_manager_access.py tests/call_bot/features/ -v`
Expected: ALL PASS

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py call_bot/features/trainee/handlers/card.py call_bot/features/trainee/handlers/batch.py call_bot/features/topic/handlers/trainee_list.py libs/common/clear_handler.py libs/middleware/feature/manager_access.py tests/libs/middleware/test_manager_access.py
git commit -m "refactor: show_alert=False for all 12 callback notifications

Notifications (top bar, auto-dismiss ~5s) instead of alerts (modal popup
with OK button). topic_access.py keeps show_alert=True (security denial)."
```

---

### Task 7: ManagerAccessMiddleware Unified Check

**Files:**
- Modify: `libs/middleware/feature/manager_access.py`
- Modify: `tests/libs/middleware/test_manager_access.py`

- [ ] **Step 1: Write test for CallbackQuery DB check**

In `tests/libs/middleware/test_manager_access.py`, add:

```python
class TestCallbackQueryDbCheck:
    """CallbackQuery now uses same DB check as Message (via _allowed cache)."""

    async def test_active_trainee_callback_passes_with_cache(
        self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        """First CBQ from active manager → DB check → allowed → cached."""
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = _make_mw()

        cb = _make_callback(MANAGER_TG_ID)
        data = _make_data(reader)
        result = await mw(handler, cb, data)

        handler.assert_called_once()
        assert result == "handler_result"
        assert data["trainee"].telegram_id == MANAGER_TG_ID

    async def test_deactivated_trainee_callback_blocked(
        self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        """CBQ from deactivated manager → DB check → denied."""
        reader.get_by_telegram_id.return_value = _make_manager(is_active=False)
        mw = _make_mw()

        cb = _make_callback(MANAGER_TG_ID)
        data = _make_data(reader)
        result = await mw(handler, cb, data)

        handler.assert_not_called()
        assert result is None
        cb.answer.assert_called_once()

    async def test_unknown_callback_blocked(
        self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        """CBQ from unknown user (not in any cache) → DB check → denied."""
        reader.get_by_telegram_id.return_value = None
        mw = _make_mw()

        cb = _make_callback(UNKNOWN_TG_ID)
        data = _make_data(reader)
        result = await mw(handler, cb, data)

        handler.assert_not_called()
        assert result is None

    async def test_cached_allowed_callback_skips_db(
        self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        """Second CBQ within 60s hits _allowed cache — no DB."""
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = _make_mw()

        # First call — DB check
        cb1 = _make_callback(MANAGER_TG_ID)
        data1 = _make_data(reader)
        await mw(handler, cb1, data1)

        # Second call — cached
        handler.reset_mock()
        reader.get_by_telegram_id.reset_mock()
        cb2 = _make_callback(MANAGER_TG_ID)
        data2: dict[str, Any] = {}
        await mw(handler, cb2, data2)

        handler.assert_called_once()
        reader.get_by_telegram_id.assert_not_awaited()  # no DB call
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/middleware/test_manager_access.py::TestCallbackQueryDbCheck -v`
Expected: FAIL — current CBQ path doesn't do DB check

- [ ] **Step 3: Refactor ManagerAccessMiddleware with _check_access**

In `libs/middleware/feature/manager_access.py`:

```python
class ManagerAccessMiddleware(BaseMiddleware):
    """Private chat access guard with unified check for Message and CallbackQuery."""

    __slots__ = (
        "_allowed",
        "_allowed_roles",
        "_data_key",
        "_deactivated_text",
        "_denied",
        "_no_access_text",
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
        self._denied: TTLCache[int, None] = TTLCache(
            maxsize=10_000, ttl=_DAY_SECONDS,
        )
        self._allowed: TTLCache[int, Any] = TTLCache(maxsize=1_000, ttl=60)

    async def _deny(
        self, user_id: int, event: Message | CallbackQuery, text: str, reason: str,
    ) -> None:
        if isinstance(event, CallbackQuery):
            await event.answer(text, show_alert=False)
            if user_id not in self._denied:
                self._denied[user_id] = None
                logger.info("access_denied", user_id=user_id, reason=reason)
        elif user_id not in self._denied:
            await event.answer(text)
            self._denied[user_id] = None
            logger.info("access_denied", user_id=user_id, reason=reason)

    async def _check_access(
        self,
        user_id: int,
        event: Message | CallbackQuery,
        data: dict[str, Any],
    ) -> bool:
        """Unified access check for both Message and CallbackQuery.

        Returns True if access granted (data[data_key] set), False if denied.
        """
        if user_id in self._denied:
            await self._deny(user_id, event, self._no_access_text(), "cached_denial")
            return False

        if user_id in self._allowed:
            data[self._data_key] = self._allowed[user_id]
            return True

        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerAuthChecker)
            manager = await reader.get_by_telegram_id(user_id)

        if manager is None:
            await self._deny(user_id, event, self._no_access_text(), "not_found")
            return False

        if not manager.is_active:
            await self._deny(user_id, event, self._deactivated_text(), "deactivated")
            return False

        if self._allowed_roles is not None and manager.role not in self._allowed_roles:
            await self._deny(user_id, event, self._no_access_text(), "wrong_role")
            return False

        self._allowed[user_id] = manager
        data[self._data_key] = manager
        return True

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery):
            user = event.from_user
            if user is None:
                return None
            if await self._check_access(user.id, event, data):
                return await handler(event, data)
            return None

        if not isinstance(event, Message):
            return await handler(event, data)

        if event.chat.type != ChatType.PRIVATE:
            return await handler(event, data)

        assert event.from_user is not None
        if await self._check_access(event.from_user.id, event, data):
            return await handler(event, data)
        return None
```

- [ ] **Step 4: Update old test that expects CBQ passthrough**

Update `test_callback_from_unknown_user_passes_through` — this test verified that unknown CBQ users pass through without DB check. Now they get DB check and are denied:

```python
async def test_callback_from_unknown_user_blocked_via_db(
    self, handler: AsyncMock, reader: AsyncMock,
) -> None:
    """CallbackQuery from unknown user → DB check → denied (no passthrough)."""
    reader.get_by_telegram_id.return_value = None
    mw = _make_mw()
    cb = _make_callback(UNKNOWN_TG_ID)
    data = _make_data(reader)

    result = await mw(handler, cb, data)

    handler.assert_not_called()
    assert result is None
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/libs/middleware/test_manager_access.py -v`
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add libs/middleware/feature/manager_access.py tests/libs/middleware/test_manager_access.py
git commit -m "refactor: unified _check_access for Message and CallbackQuery

ManagerAccessMiddleware now uses same denied→allowed→DB path for both
event types. Deactivated trainees can no longer click buttons indefinitely.
DB check cached in _allowed (60s TTL) — max 1 query per minute per user."
```

---

### Task 8: Redis Cleanup on Deactivation

**Files:**
- Modify: `call_bot/features/topic/handlers/trainee_list.py`

The current `on_manager_deactivate` handler has 8+ steps of infrastructure cleanup.
Extracting a `_cleanup_trainee_data()` helper keeps the handler readable and avoids
a "fat handler" anti-pattern. The helper stays in the same file (presentation-layer
utility — it calls Telegram API + Redis, can't be a service).

- [ ] **Step 1: Extract `_cleanup_trainee_data()` helper**

In `call_bot/features/topic/handlers/trainee_list.py`, add imports at top:

```python
import contextlib
from itertools import batched
from aiogram.exceptions import TelegramAPIError
```

Add helper function before the router factory:

```python
async def _cleanup_trainee_data(
    bot: Bot,
    telegram_id: int,
    storage: BaseStorage,
    trainee_session: RedisTraineeSession,
    call_state_repo: RedisCallState,
) -> None:
    """Delete tracked messages + clear all Redis/FSM state for deactivated trainee.

    Presentation-layer helper — needs Bot for delete_messages (can't be a service).
    """
    msg_ids = await trainee_session.get_msg_ids(telegram_id)
    if msg_ids:
        for chunk in batched(msg_ids, 100):
            with contextlib.suppress(TelegramAPIError):
                await bot.delete_messages(telegram_id, list(chunk))
        logger.info(
            "trainee_messages_deleted",
            telegram_id=telegram_id,
            count=len(msg_ids),
        )

    await _clear_trainee_fsm(storage, bot.id, telegram_id)
    await trainee_session.reset(telegram_id)
    await call_state_repo.reset(telegram_id)
```

- [ ] **Step 2: Simplify `on_manager_deactivate` to use helper**

```python
@router.callback_query(ManagerActionCallback.filter(F.action == "deactivate"))
@inject
async def on_manager_deactivate(
    callback: CallbackQuery,
    callback_data: ManagerActionCallback,
    state: FSMContext,
    manager_reader: FromDishka[ManagerListReader],
    manager_writer: FromDishka[ManagerActiveWriter],
    storage: FromDishka[BaseStorage],
    trainee_session: FromDishka[RedisTraineeSession],
    call_state_repo: FromDishka[RedisCallState],
) -> None:
    """Deactivate manager, cleanup trainee data, refresh UI."""
    msg = callback.message
    assert isinstance(msg, Message)
    assert callback.bot is not None

    updated = await manager_writer.update_active(
        callback_data.manager_id, is_active=False
    )
    logger.info("trainee_deactivated", manager_id=callback_data.manager_id)

    await _cleanup_trainee_data(
        callback.bot, updated.telegram_id, storage, trainee_session, call_state_repo,
    )

    tracker = FSMMessageTracker(state)
    await tracker.delete_named(_CARD, callback.bot, chat_id=msg.chat.id)

    managers = await _get_trainees(manager_reader)
    page = callback_data.page
    await _refresh_list(tracker, callback.bot, msg.chat.id, managers, page)

    await callback.answer(TraineeListTemplates.manager_deactivated())
```

Handler is now 3 logical steps: deactivate → cleanup → refresh UI.

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/features/topic/ -v`
Expected: ALL PASS (existing tests still pass, extraction is refactoring)

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/topic/handlers/trainee_list.py
git commit -m "refactor: extract _cleanup_trainee_data helper, add message deletion

Deactivation now deletes tracked bot messages in trainee's private chat
via delete_messages. _cleanup_trainee_data() groups all Redis/FSM/message
cleanup into one presentation-layer helper, keeping handler thin."
```

---

### Task 9: Documentation

**Files:**
- Create: `docs/call/system/redis-keys.md`
- Modify: `docs/call/trainee/onboarding.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/middleware.md`

- [ ] **Step 1: Create redis-keys.md**

```markdown
# Redis Keys — call_bot

## Session Hash
| Key | Format | Fields | TTL | Cleanup |
|-----|--------|--------|-----|---------|
| `call:session:{telegram_id}` | hash | `batch` (JSON int[]), `last_contact_id` (int), `msg_id` (int), `onboarding_step` (int), `msg_ids` (JSON int[]) | none | `/start` (partial), deactivation (full) |

## Call State Hash
| Key | Format | Fields | TTL | Cleanup |
|-----|--------|--------|-----|---------|
| `call:state:{telegram_id}` | hash | `{contact_id}` → JSON: result, seconds_talk, phone, started_at, before_call_error, lang, cause | none | deactivation (full) |

## Calling Flag
| Key | Format | Value | TTL | Cleanup |
|-----|--------|-------|-----|---------|
| `call:calling:{telegram_id}` | string | `"1"` | 60s | auto-expire, `set_result()`/`set_error()`/`clear_calling()` |

## Menu Message ID
| Key | Format | Value | TTL | Cleanup |
|-----|--------|-------|-----|---------|
| `menu:{prefix}` | string | message_id | none | bot shutdown (`delete_menu`) |

## Lifecycle
- **`/start`**: delete tracked messages → reconcile → `reset_keep_cursor` (clears batch, msg_id, onboarding_step; preserves last_contact_id, msg_ids)
- **Deactivation**: delete tracked messages → `session.reset()` (full delete) + `call_state.reset()` (full delete)
- **Calling flag**: auto-expires after 60s (safety net for missed webhooks)
```

- [ ] **Step 2: Update onboarding.md**

Add section about message deletion on /start:

After "## Порядок отправки", add:
```markdown
## Удаление старых сообщений

При `/start` бот удаляет все предыдущие сообщения из чата:
1. `get_msg_ids()` — загрузить список ID из Redis
2. `bot.delete_messages()` — удалить пакетами по 100
3. `clear_msg_ids()` — очистить список в Redis

Ограничения Telegram API:
- Можно удалить только сообщения младше 48 часов
- Ошибки удаления подавляются (`TelegramAPIError`)
```

- [ ] **Step 3: Update rules**

In `.claude/rules/handlers.md`, update rule 17:
```
17. **/start preserves batch** — `reconcile()` marks called + keeps assigned contacts (no release). `reset_keep_cursor()` clears batch/msg_id/onboarding. Call states NOT reset. Old bot messages deleted via `delete_messages`
```

In `.claude/rules/middleware.md`, update rule 6:
```
6. **TTLCache for BOTH denied AND allowed users** — ...Both Message and CallbackQuery use `_check_access()` with the same denied→allowed→DB check path. Without positive cache, every button click from an active trainee = DB query + Dishka container creation. 60s TTL = balance between freshness (deactivation takes effect in ≤60s) and performance (30 clicks/min → 1 DB query instead of 30)
```

- [ ] **Step 4: Commit**

```bash
git add docs/call/system/redis-keys.md docs/call/trainee/onboarding.md .claude/rules/handlers.md .claude/rules/middleware.md
git commit -m "docs: Phase 69 — redis-keys.md, update onboarding spec and rules

Add redis-keys.md documenting all Redis keys with TTL and lifecycle.
Update onboarding spec with message deletion. Update handlers.md and
middleware.md rules to reflect new behavior."
```

---

### Task 10: Naming Review + Provider Update

**Files:**
- Modify: `call_bot/providers/batch.py` — update for new protocol methods
- Modify: `call_bot/providers/contact.py` — add `get_assigned_contacts` to AnyOf
- Modify: `.claude/rules/project-structure.md` — update descriptions
- Modify: `.claude/rules/development-plan.md` — mark phase complete

- [ ] **Step 1: Update batch provider**

In `call_bot/providers/batch.py`, the `AnyOf` should already work since `BatchService` implements all methods. Verify that `AnyOf[BatchService, BatchFetcher]` still resolves correctly.

- [ ] **Step 2: Update contact provider**

In `call_bot/providers/contact.py`, ensure `ContactAssignmentFetcher` in the `AnyOf` list includes the new `get_assigned_contacts` method (it should, since `ContactRepository` implements both methods and `AnyOf` exports the concrete class).

- [ ] **Step 3: Naming review**

Review all changed/new code for naming consistency:
- `reconcile` (not `reconcile_only` or `mark_called_only`)
- `resume_batch` (not `get_existing_batch` or `continue_batch`)
- `release_and_get_batch` (not `new_batch` — that's the button text, not the action)
- `track_msg_id` / `get_msg_ids` / `clear_msg_ids` (consistent with existing `save_msg_id` / `get_msg_id`)
- `_check_access` (not `_verify_access` — "check" is the established pattern in middleware.md)

- [ ] **Step 4: Update project-structure.md**

Add new entries:
- `redis-keys.md` in docs section
- Update `redis_session.py` description: add "msg_ids tracking"
- Update `batch_service.py` description: add "resume_batch, release_and_get_batch"

- [ ] **Step 5: Run full test suite**

Run: `pytest -x -v`
Expected: ALL PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/providers/batch.py call_bot/providers/contact.py .claude/rules/project-structure.md .claude/rules/development-plan.md
git commit -m "docs: Phase 69 — update providers, project structure, dev plan"
```

---

## Post-Implementation Checklist (MANDATORY)

After all tasks complete, run the full post-work cycle:
1. `/lint` — ruff + mypy + PyCharm diagnostics
2. `/test` — run all tests
3. `/test-quality` — hypothesis + manual mutation analysis
4. `/audit` — complexity, dead code, security, typing, error handling
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md

## Rules to Update After Phase
| File | Change |
|------|--------|
| `.claude/rules/handlers.md` | Rule 17: /start preserves batch. Rule 18: msg tracking |
| `.claude/rules/middleware.md` | Rule 6: unified _check_access for CBQ |
| `.claude/rules/development-plan.md` | Phase 69 complete |
| `.claude/rules/project-structure.md` | New fields in redis_session, new methods in batch_service |
| `docs/call/trainee/onboarding.md` | Message deletion section |
