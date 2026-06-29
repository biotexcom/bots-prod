# Phase 43: Redis Storage — RedisTraineeSession + RedisCallState

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create two Redis repository classes (`RedisTraineeSession`, `RedisCallState`) that will replace three fragmented storage layers (dialog_data, FSM context, WebhookResultStore) in Phase 44.

**Architecture:** Both classes wrap a shared `Redis` client (APP scope from `InfraProvider`). `RedisTraineeSession` stores batch navigation data (which contacts + UI msg_id). `RedisCallState` stores per-contact call lifecycle (calling/result/error). Both use `@stamina.retry` on all public methods. A separate flag key enables O(1) active-call checks.

**Tech Stack:** redis.asyncio, stamina, structlog, fakeredis (tests), Dishka providers

**Design decisions:**
- `ContactState` includes `phone` field — needed for poller restart after bot crash (phone not available from handler context on restart)
- Providers expose concrete types, not Protocols — protocols deferred to Phase 44 when consumers (handlers) are created (YAGNI)
- `set_result(result: str)` accepts raw string, not `CallResult` — webhook/poller passes raw Unitalk strings; validation at read time in `get_state()` matches existing `WebhookResultStore` pattern
- `get_all_states()` bulk method deferred to Phase 44 — batch rendering may need it for efficiency, but YAGNI until then
- No `BatchEntry` TypedDict — batch is `list[int]` (contact IDs). A single-field TypedDict is over-engineered. If Phase 44 needs extra fields for denormalized display, it creates the TypedDict then
- TTL 72h is a **safety net**, not a business limit — read methods (`get_batch`, `get_msg_id`, `get_state`) refresh TTL on every access. While trainee is active, TTL resets continuously. 72h without any action (survives weekends) = abandoned session, safe to expire

---

## File Structure

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `call_bot/models/enums.py` | Add `CallResult(StrEnum)` — ANSWER, NOANSWER, BUSY, FAIL |
| Create | `call_bot/models/call_state.py` | `ContactState` frozen dataclass — complete call state for one contact |
| Create | `call_bot/repositories/redis_session.py` | `RedisTraineeSession` — Redis hash for batch + UI state |
| Create | `call_bot/repositories/redis_call_state.py` | `RedisCallState` — Redis hash for per-contact call state + flag key |
| Create | `call_bot/providers/trainee_session.py` | `TraineeSessionProvider` — APP scope DI |
| Create | `call_bot/providers/call_state.py` | `CallStateProvider` — APP scope DI |
| Create | `tests/models/test_call_state.py` | Tests for ContactState frozen dataclass |
| Create | `tests/repositories/test_redis_session.py` | Tests for RedisTraineeSession (FakeRedis) |
| Create | `tests/repositories/test_redis_call_state.py` | Tests for RedisCallState (FakeRedis) |
| Modify | `tests/models/test_enums.py` | Add TestCallResult class |
| Modify | `.claude/rules/project-structure.md` | Add new files |
| Modify | `.claude/rules/dependency-injection.md` | Add new providers |

## Redis Key Schema

```
trainee:session:{telegram_id}          # Hash — TTL 72h (refreshed on read)
  batch         → JSON list of int (contact IDs)
  last_contact_id → str(int)
  msg_id        → str(int)

trainee:call:{telegram_id}             # Hash — TTL 72h (refreshed on read)
  {contact_id}  → JSON {started_at, phone, result, seconds_talk,
                         before_call_error, retry_count}

trainee:calling:{telegram_id}          # String "1" — TTL 11min
  (flag for O(1) has_active_call check)
```

---

## Chunk 1: Models

### Task 1: CallResult enum

**Files:**
- Modify: `call_bot/models/enums.py`
- Modify: `tests/models/test_enums.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/models/test_enums.py`:

```python
from call_bot.models.enums import BloodType, CallResult, CesareanCount, City


class TestCallResult:
    def test_values(self) -> None:
        assert CallResult.ANSWER.value == "ANSWER"
        assert CallResult.NOANSWER.value == "NOANSWER"
        assert CallResult.BUSY.value == "BUSY"
        assert CallResult.FAIL.value == "FAIL"

    def test_is_str(self) -> None:
        assert isinstance(CallResult.ANSWER, str)

    def test_from_string(self) -> None:
        assert CallResult("ANSWER") is CallResult.ANSWER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            CallResult("invalid")

    def test_has_exactly_four_members(self) -> None:
        assert len(CallResult) == 4
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_enums.py::TestCallResult -v`
Expected: FAIL with ImportError (CallResult not defined yet)

- [ ] **Step 3: Add CallResult to enums.py**

Add to `call_bot/models/enums.py` after existing enums:

```python
class CallResult(StrEnum):
    """Call result from Unitalk API."""

    ANSWER = "ANSWER"
    NOANSWER = "NOANSWER"
    BUSY = "BUSY"
    FAIL = "FAIL"
```

Update `__all__`:
```python
__all__ = ["BloodType", "CallResult", "CesareanCount", "City"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_enums.py::TestCallResult -v`
Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/enums.py tests/models/test_enums.py
git commit -m "feat: add CallResult(StrEnum) to call_bot/models/enums.py"
```

### Task 2: ContactState frozen dataclass

**Files:**
- Create: `call_bot/models/call_state.py`
- Create: `tests/models/test_call_state.py`

- [ ] **Step 1: Write the failing test**

Create `tests/models/test_call_state.py`:

```python
"""Tests for ContactState frozen dataclass."""

import pytest

from call_bot.errors import CallError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult


class TestContactStateDefaults:
    def test_all_defaults(self) -> None:
        state = ContactState()
        assert state.result is None
        assert state.seconds_talk == 0
        assert state.started_at is None
        assert state.phone is None
        assert state.before_call_error is None
        assert state.retry_count == 0

    def test_with_result(self) -> None:
        state = ContactState(result=CallResult.ANSWER, seconds_talk=42)
        assert state.result is CallResult.ANSWER
        assert state.seconds_talk == 42

    def test_with_calling(self) -> None:
        state = ContactState(started_at=1234567890.5, phone="+79001234567")
        assert state.started_at == 1234567890.5
        assert state.phone == "+79001234567"

    def test_with_error(self) -> None:
        state = ContactState(before_call_error=CallError.SIP_NOT_FOUND)
        assert state.before_call_error is CallError.SIP_NOT_FOUND

    def test_with_retry(self) -> None:
        state = ContactState(retry_count=1)
        assert state.retry_count == 1


class TestContactStateImmutability:
    def test_frozen(self) -> None:
        state = ContactState()
        with pytest.raises(AttributeError):
            state.result = CallResult.ANSWER  # type: ignore[misc]

    def test_slots(self) -> None:
        state = ContactState()
        assert not hasattr(state, "__dict__")

    def test_equality(self) -> None:
        a = ContactState(result=CallResult.BUSY, retry_count=1)
        b = ContactState(result=CallResult.BUSY, retry_count=1)
        assert a == b

    def test_inequality(self) -> None:
        a = ContactState(result=CallResult.BUSY)
        b = ContactState(result=CallResult.ANSWER)
        assert a != b
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/models/test_call_state.py -v`
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: Create call_state.py**

Create `call_bot/models/call_state.py`:

```python
"""Frozen dataclass for contact call state — returned by RedisCallState.get_state()."""

from dataclasses import dataclass

from call_bot.errors import CallError
from call_bot.models.enums import CallResult


@dataclass(frozen=True, slots=True)
class ContactState:
    """Complete call state for a single contact.

    Fields:
        result: Unitalk call result (None = not called yet or calling now)
        seconds_talk: talk duration in seconds
        started_at: epoch timestamp when call was initiated (None = not calling)
        phone: phone number being called (stored for poller restart after bot crash)
        before_call_error: SIP/API error before call connected
        retry_count: number of retry attempts
    """

    result: CallResult | None = None
    seconds_talk: int = 0
    started_at: float | None = None
    phone: str | None = None
    before_call_error: CallError | None = None
    retry_count: int = 0
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/models/test_call_state.py -v`
Expected: 9 PASSED

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/call_state.py tests/models/test_call_state.py
git commit -m "feat: add ContactState frozen dataclass"
```

---

## Chunk 2: RedisTraineeSession

### Task 3: RedisTraineeSession — implementation + tests

**Files:**
- Create: `call_bot/repositories/redis_session.py`
- Create: `tests/repositories/test_redis_session.py`

- [ ] **Step 1: Write all tests**

Create `tests/repositories/test_redis_session.py`:

```python
"""Tests for RedisTraineeSession — Redis hash for trainee batch + UI state."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.repositories.redis_session import RedisTraineeSession


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def session(redis: FakeRedis) -> RedisTraineeSession:
    return RedisTraineeSession(redis)


TELEGRAM_ID = 111222333


class TestSaveBatch:
    @pytest.mark.asyncio
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        batch = [1, 2, 3]
        await session.save_batch(TELEGRAM_ID, batch, last_contact_id=3)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == batch

    @pytest.mark.asyncio
    async def test_get_returns_none_when_empty(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_batch(TELEGRAM_ID)
        assert result is None

    @pytest.mark.asyncio
    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_batch(TELEGRAM_ID, [99], last_contact_id=99)
        result = await session.get_batch(TELEGRAM_ID)
        assert result == [99]

    @pytest.mark.asyncio
    async def test_different_users_isolated(
        self, session: RedisTraineeSession
    ) -> None:
        await session.save_batch(111, [1], last_contact_id=1)
        await session.save_batch(222, [2], last_contact_id=2)
        assert await session.get_batch(111) == [1]
        assert await session.get_batch(222) == [2]


class TestLastContactId:
    @pytest.mark.asyncio
    async def test_saved_with_batch(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [42], last_contact_id=42)
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result == 42

    @pytest.mark.asyncio
    async def test_returns_none_when_empty(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_last_contact_id(TELEGRAM_ID)
        assert result is None


class TestMsgId:
    @pytest.mark.asyncio
    async def test_save_and_get(self, session: RedisTraineeSession) -> None:
        await session.save_msg_id(TELEGRAM_ID, 12345)
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result == 12345

    @pytest.mark.asyncio
    async def test_returns_none_when_empty(
        self, session: RedisTraineeSession
    ) -> None:
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result is None

    @pytest.mark.asyncio
    async def test_overwrites_previous(self, session: RedisTraineeSession) -> None:
        await session.save_msg_id(TELEGRAM_ID, 100)
        await session.save_msg_id(TELEGRAM_ID, 200)
        result = await session.get_msg_id(TELEGRAM_ID)
        assert result == 200


class TestReset:
    @pytest.mark.asyncio
    async def test_clears_all_fields(self, session: RedisTraineeSession) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        await session.save_msg_id(TELEGRAM_ID, 999)
        await session.reset(TELEGRAM_ID)
        assert await session.get_batch(TELEGRAM_ID) is None
        assert await session.get_last_contact_id(TELEGRAM_ID) is None
        assert await session.get_msg_id(TELEGRAM_ID) is None

    @pytest.mark.asyncio
    async def test_reset_nonexistent_is_noop(
        self, session: RedisTraineeSession
    ) -> None:
        await session.reset(999)  # should not raise


class TestTtl:
    @pytest.mark.asyncio
    async def test_save_batch_sets_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_batch(TELEGRAM_ID, [1], last_contact_id=1)
        ttl = await redis.ttl(f"trainee:session:{TELEGRAM_ID}")
        assert ttl > 0

    @pytest.mark.asyncio
    async def test_save_msg_id_sets_ttl(
        self, session: RedisTraineeSession, redis: FakeRedis
    ) -> None:
        await session.save_msg_id(TELEGRAM_ID, 123)
        ttl = await redis.ttl(f"trainee:session:{TELEGRAM_ID}")
        assert ttl > 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/repositories/test_redis_session.py -v`
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: Implement RedisTraineeSession**

Create `call_bot/repositories/redis_session.py`:

```python
"""RedisTraineeSession — Redis hash for trainee session (batch + UI state)."""

import json

import stamina
import structlog
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

_KEY_PREFIX = "trainee:session"
_TTL_SECONDS = 259200  # 72 hours — survives weekends (Fri evening → Mon morning)


class RedisTraineeSession:
    """Redis hash store for trainee session data.

    Key: trainee:session:{telegram_id}
    Fields: batch (JSON list of contact IDs), last_contact_id (int), msg_id (int)
    """

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _key(self, telegram_id: int) -> str:
        return f"{_KEY_PREFIX}:{telegram_id}"

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def save_batch(
        self,
        telegram_id: int,
        batch: list[int],
        last_contact_id: int,
    ) -> None:
        """Save batch of contact IDs and last_contact_id to Redis."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, mapping={
                "batch": json.dumps(batch),
                "last_contact_id": str(last_contact_id),
            })
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()
        logger.debug(
            "batch_saved",
            telegram_id=telegram_id,
            batch_size=len(batch),
            last_contact_id=last_contact_id,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_batch(self, telegram_id: int) -> list[int] | None:
        """Get batch of contact IDs from Redis. Returns None if no batch stored."""
        key = self._key(telegram_id)
        raw = await self._redis.hget(key, "batch")
        if raw is None:
            return None
        await self._redis.expire(key, _TTL_SECONDS)
        return json.loads(raw)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_last_contact_id(self, telegram_id: int) -> int | None:
        """Get last_contact_id for next batch pagination."""
        raw = await self._redis.hget(self._key(telegram_id), "last_contact_id")
        return int(raw) if raw is not None else None

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def save_msg_id(self, telegram_id: int, msg_id: int) -> None:
        """Save the message_id of the current card for edit."""
        key = self._key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, "msg_id", str(msg_id))
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()
        logger.debug("msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_msg_id(self, telegram_id: int) -> int | None:
        """Get the current card message_id for edit."""
        key = self._key(telegram_id)
        raw = await self._redis.hget(key, "msg_id")
        if raw is None:
            return None
        await self._redis.expire(key, _TTL_SECONDS)
        return int(raw)

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def reset(self, telegram_id: int) -> None:
        """Delete all session data for a trainee."""
        await self._redis.delete(self._key(telegram_id))
        logger.info("session_reset", telegram_id=telegram_id)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/repositories/test_redis_session.py -v`
Expected: all PASSED

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/repositories/test_redis_session.py
git commit -m "feat: add RedisTraineeSession — Redis hash for batch + UI state"
```

---

## Chunk 3: RedisCallState

### Task 4: RedisCallState — implementation + tests

**Files:**
- Create: `call_bot/repositories/redis_call_state.py`
- Create: `tests/repositories/test_redis_call_state.py`

- [ ] **Step 1: Write all tests**

Create `tests/repositories/test_redis_call_state.py`:

```python
"""Tests for RedisCallState — Redis hash for per-contact call state."""

import pytest
from fakeredis.aioredis import FakeRedis

from call_bot.errors import CallError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult
from call_bot.repositories.redis_call_state import RedisCallState


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def store(redis: FakeRedis) -> RedisCallState:
    return RedisCallState(redis)


TID = 111222333  # telegram_id
CID = 42  # contact_id


class TestSetCalling:
    @pytest.mark.asyncio
    async def test_marks_as_calling(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.5)
        state = await store.get_state(TID, CID)
        assert state.started_at == 1000.5
        assert state.phone == "+79001234567"
        assert state.result is None

    @pytest.mark.asyncio
    async def test_sets_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        assert await store.has_active_call(TID) is True

    @pytest.mark.asyncio
    async def test_preserves_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.set_calling(TID, CID, phone="+79001234567", started_at=2000.0)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1

    @pytest.mark.asyncio
    async def test_phone_preserved_in_result(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        state = await store.get_state(TID, CID)
        assert state.phone == "+79001234567"


class TestSetResult:
    @pytest.mark.asyncio
    async def test_stores_result(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.ANSWER
        assert state.seconds_talk == 42

    @pytest.mark.asyncio
    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_preserves_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1

    @pytest.mark.asyncio
    async def test_result_without_prior_calling(self, store: RedisCallState) -> None:
        """Webhook can arrive before poller sets calling state."""
        await store.set_result(TID, CID, result="BUSY", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.BUSY

    @pytest.mark.asyncio
    async def test_has_result_true(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        assert await store.has_result(TID, CID) is True

    @pytest.mark.asyncio
    async def test_has_result_false(self, store: RedisCallState) -> None:
        assert await store.has_result(TID, CID) is False


class TestSetError:
    @pytest.mark.asyncio
    async def test_stores_error(self, store: RedisCallState) -> None:
        await store.set_error(TID, CID, CallError.SIP_NOT_FOUND)
        state = await store.get_state(TID, CID)
        assert state.before_call_error is CallError.SIP_NOT_FOUND
        assert state.result is None

    @pytest.mark.asyncio
    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_error(TID, CID, CallError.API_DOWN)
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_preserves_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.set_error(TID, CID, CallError.SIP_BUSY)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1


class TestGetState:
    @pytest.mark.asyncio
    async def test_default_when_empty(self, store: RedisCallState) -> None:
        state = await store.get_state(TID, CID)
        assert state == ContactState()

    @pytest.mark.asyncio
    async def test_different_contacts_isolated(self, store: RedisCallState) -> None:
        await store.set_result(TID, 1, result="ANSWER", seconds_talk=10)
        await store.set_result(TID, 2, result="BUSY", seconds_talk=0)
        s1 = await store.get_state(TID, 1)
        s2 = await store.get_state(TID, 2)
        assert s1.result is CallResult.ANSWER
        assert s2.result is CallResult.BUSY

    @pytest.mark.asyncio
    async def test_different_users_isolated(self, store: RedisCallState) -> None:
        await store.set_result(111, CID, result="ANSWER", seconds_talk=10)
        await store.set_result(222, CID, result="BUSY", seconds_talk=0)
        s1 = await store.get_state(111, CID)
        s2 = await store.get_state(222, CID)
        assert s1.result is CallResult.ANSWER
        assert s2.result is CallResult.BUSY


class TestClearCalling:
    @pytest.mark.asyncio
    async def test_clears_started_at(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.clear_calling(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.started_at is None

    @pytest.mark.asyncio
    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.clear_calling(TID, CID)
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_preserves_result(self, store: RedisCallState) -> None:
        """clear_calling should not wipe existing result."""
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        await store.clear_calling(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.ANSWER


class TestPrepareRetry:
    @pytest.mark.asyncio
    async def test_increments_retry_count(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 1

    @pytest.mark.asyncio
    async def test_clears_result_and_error(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0)
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.result is None
        assert state.before_call_error is None
        assert state.seconds_talk == 0
        assert state.started_at is None

    @pytest.mark.asyncio
    async def test_double_retry(self, store: RedisCallState) -> None:
        await store.prepare_retry(TID, CID)
        await store.prepare_retry(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.retry_count == 2


class TestHasActiveCall:
    @pytest.mark.asyncio
    async def test_false_when_empty(self, store: RedisCallState) -> None:
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_true_during_call(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        assert await store.has_active_call(TID) is True


class TestReset:
    @pytest.mark.asyncio
    async def test_clears_all(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, 99, result="ANSWER", seconds_talk=10)
        await store.reset(TID)
        assert await store.get_state(TID, CID) == ContactState()
        assert await store.get_state(TID, 99) == ContactState()
        assert await store.has_active_call(TID) is False

    @pytest.mark.asyncio
    async def test_reset_nonexistent_is_noop(self, store: RedisCallState) -> None:
        await store.reset(999)  # should not raise


class TestTtl:
    @pytest.mark.asyncio
    async def test_set_calling_sets_ttl(
        self, store: RedisCallState, redis: FakeRedis
    ) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        ttl_call = await redis.ttl(f"trainee:call:{TID}")
        ttl_flag = await redis.ttl(f"trainee:calling:{TID}")
        assert ttl_call > 0
        assert ttl_flag > 0

    @pytest.mark.asyncio
    async def test_calling_flag_ttl_shorter_than_call_hash(
        self, store: RedisCallState, redis: FakeRedis
    ) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        ttl_call = await redis.ttl(f"trainee:call:{TID}")
        ttl_flag = await redis.ttl(f"trainee:calling:{TID}")
        assert ttl_flag < ttl_call
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/repositories/test_redis_call_state.py -v`
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: Implement RedisCallState**

Create `call_bot/repositories/redis_call_state.py`:

```python
"""RedisCallState — Redis hash for per-contact call state."""

import json
from typing import Any

import stamina
import structlog
from redis.asyncio import Redis

from call_bot.errors import CallError
from call_bot.models.call_state import ContactState
from call_bot.models.enums import CallResult

logger = structlog.get_logger(__name__)

_CALL_KEY_PREFIX = "trainee:call"
_CALLING_KEY_PREFIX = "trainee:calling"
_CALL_TTL = 259200  # 72h — matches session TTL
_CALLING_TTL = 660  # 11 min (slightly > 10min poller timeout)


class RedisCallState:
    """Redis hash store for per-contact call state.

    Main hash: trainee:call:{telegram_id}
      {contact_id} → JSON blob with all call fields

    Flag key: trainee:calling:{telegram_id}
      String "1" with short TTL — enables O(1) has_active_call() check.
    """

    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def _call_key(self, telegram_id: int) -> str:
        return f"{_CALL_KEY_PREFIX}:{telegram_id}"

    def _calling_flag_key(self, telegram_id: int) -> str:
        return f"{_CALLING_KEY_PREFIX}:{telegram_id}"

    async def _get_raw(self, telegram_id: int, contact_id: int) -> dict[str, Any]:
        """Read raw JSON blob for a contact. Returns empty dict if missing."""
        raw = await self._redis.hget(self._call_key(telegram_id), str(contact_id))
        if raw is None:
            return {}
        return json.loads(raw)

    async def _save_raw(
        self,
        telegram_id: int,
        contact_id: int,
        data: dict[str, Any],
        *,
        set_flag: bool = False,
        clear_flag: bool = False,
    ) -> None:
        """Write JSON blob for a contact with optional flag management."""
        key = self._call_key(telegram_id)
        flag_key = self._calling_flag_key(telegram_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, str(contact_id), json.dumps(data))
            pipe.expire(key, _CALL_TTL)
            if set_flag:
                pipe.set(flag_key, "1", ex=_CALLING_TTL)
            if clear_flag:
                pipe.delete(flag_key)
            await pipe.execute()

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def set_calling(
        self,
        telegram_id: int,
        contact_id: int,
        phone: str,
        started_at: float,
    ) -> None:
        """Mark a contact as being called. Preserves retry_count."""
        existing = await self._get_raw(telegram_id, contact_id)
        data = {
            "started_at": started_at,
            "phone": phone,
            "result": None,
            "seconds_talk": 0,
            "before_call_error": None,
            "retry_count": existing.get("retry_count", 0),
        }
        await self._save_raw(telegram_id, contact_id, data, set_flag=True)
        logger.debug(
            "call_state_calling",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def set_result(
        self,
        telegram_id: int,
        contact_id: int,
        result: str,
        seconds_talk: int,
    ) -> None:
        """Store call result for a contact. Clears calling flag."""
        existing = await self._get_raw(telegram_id, contact_id)
        data = {
            "started_at": existing.get("started_at"),
            "phone": existing.get("phone"),
            "result": result,
            "seconds_talk": seconds_talk,
            "before_call_error": existing.get("before_call_error"),
            "retry_count": existing.get("retry_count", 0),
        }
        await self._save_raw(telegram_id, contact_id, data, clear_flag=True)
        logger.info(
            "call_state_result",
            telegram_id=telegram_id,
            contact_id=contact_id,
            result=result,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def set_error(
        self,
        telegram_id: int,
        contact_id: int,
        error: CallError,
    ) -> None:
        """Store pre-call error. Clears calling flag."""
        existing = await self._get_raw(telegram_id, contact_id)
        data = {
            "started_at": None,
            "phone": existing.get("phone"),
            "result": None,
            "seconds_talk": 0,
            "before_call_error": error.value,
            "retry_count": existing.get("retry_count", 0),
        }
        await self._save_raw(telegram_id, contact_id, data, clear_flag=True)
        logger.info(
            "call_state_error",
            telegram_id=telegram_id,
            contact_id=contact_id,
            error=error.value,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def get_state(self, telegram_id: int, contact_id: int) -> ContactState:
        """Get complete call state for a contact. Refreshes TTL on read."""
        data = await self._get_raw(telegram_id, contact_id)
        if not data:
            return ContactState()
        await self._redis.expire(self._call_key(telegram_id), _CALL_TTL)
        return ContactState(
            result=CallResult(data["result"]) if data.get("result") else None,
            seconds_talk=data.get("seconds_talk", 0),
            started_at=data.get("started_at"),
            phone=data.get("phone"),
            before_call_error=(
                CallError(data["before_call_error"])
                if data.get("before_call_error")
                else None
            ),
            retry_count=data.get("retry_count", 0),
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def clear_calling(self, telegram_id: int, contact_id: int) -> None:
        """Clear calling state for a contact (cancel/timeout)."""
        existing = await self._get_raw(telegram_id, contact_id)
        if existing:
            existing["started_at"] = None
            await self._save_raw(telegram_id, contact_id, existing, clear_flag=True)
        else:
            # No state to clear, but still remove flag
            await self._redis.delete(self._calling_flag_key(telegram_id))
        logger.debug(
            "call_state_calling_cleared",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def has_result(self, telegram_id: int, contact_id: int) -> bool:
        """Check if a result exists for a contact (non-destructive)."""
        data = await self._get_raw(telegram_id, contact_id)
        return data.get("result") is not None

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def has_active_call(self, telegram_id: int) -> bool:
        """Check if trainee has any active call. O(1) via flag key."""
        return bool(await self._redis.exists(self._calling_flag_key(telegram_id)))

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def prepare_retry(self, telegram_id: int, contact_id: int) -> None:
        """Increment retry_count and clear previous state for re-call."""
        existing = await self._get_raw(telegram_id, contact_id)
        retry_count = existing.get("retry_count", 0) + 1
        data = {
            "started_at": None,
            "phone": existing.get("phone"),
            "result": None,
            "seconds_talk": 0,
            "before_call_error": None,
            "retry_count": retry_count,
        }
        await self._save_raw(telegram_id, contact_id, data, clear_flag=True)
        logger.info(
            "call_state_retry_prepared",
            telegram_id=telegram_id,
            contact_id=contact_id,
            retry_count=retry_count,
        )

    @stamina.retry(on=(ConnectionError, TimeoutError), attempts=3, timeout=5)
    async def reset(self, telegram_id: int) -> None:
        """Delete all call state for a trainee."""
        await self._redis.delete(
            self._call_key(telegram_id),
            self._calling_flag_key(telegram_id),
        )
        logger.info("call_state_reset", telegram_id=telegram_id)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/repositories/test_redis_call_state.py -v`
Expected: all PASSED

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_call_state.py tests/repositories/test_redis_call_state.py
git commit -m "feat: add RedisCallState — Redis hash for per-contact call lifecycle"
```

---

## Chunk 4: Providers + Rules

### Task 5: DI Providers

**Files:**
- Create: `call_bot/providers/trainee_session.py`
- Create: `call_bot/providers/call_state.py`

- [ ] **Step 1: Create TraineeSessionProvider**

Create `call_bot/providers/trainee_session.py`:

```python
"""DI provider for RedisTraineeSession."""

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from call_bot.repositories.redis_session import RedisTraineeSession


class TraineeSessionProvider(Provider):
    """APP scope: RedisTraineeSession backed by shared Redis."""

    @provide(scope=Scope.APP)
    def session(self, redis: Redis) -> RedisTraineeSession:
        """RedisTraineeSession backed by Redis."""
        return RedisTraineeSession(redis)
```

- [ ] **Step 2: Create CallStateProvider**

Create `call_bot/providers/call_state.py`:

```python
"""DI provider for RedisCallState."""

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from call_bot.repositories.redis_call_state import RedisCallState


class CallStateProvider(Provider):
    """APP scope: RedisCallState backed by shared Redis."""

    @provide(scope=Scope.APP)
    def call_state(self, redis: Redis) -> RedisCallState:
        """RedisCallState backed by Redis."""
        return RedisCallState(redis)
```

- [ ] **Step 3: Verify auto-discovery includes new providers**

Run: `python -c "from call_bot.providers import get_all_providers; ps = get_all_providers(); print([type(p).__name__ for p in ps]); assert 'TraineeSessionProvider' in [type(p).__name__ for p in ps]; assert 'CallStateProvider' in [type(p).__name__ for p in ps]; print('OK')"`
Expected: prints list with both providers, then "OK"

- [ ] **Step 4: Run full test suite to check nothing broken**

Run: `pytest tests/providers/test_providers.py -v`
Expected: PASSED (auto-discovery now finds 2 more providers)

- [ ] **Step 5: Commit**

```bash
git add call_bot/providers/trainee_session.py call_bot/providers/call_state.py
git commit -m "feat: add TraineeSessionProvider + CallStateProvider (Dishka APP scope)"
```

### Task 6: Rules update

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/dependency-injection.md`

- [ ] **Step 1: Update project-structure.md**

Add to `call_bot/models/` section:
```
  models/call_state.py             # ContactState(frozen dataclass) — complete call state per contact
  models/enums.py                  # BloodType, CallResult, City, CesareanCount (call_bot-specific domain enums)
```

Add to `call_bot/repositories/` section:
```
  repositories/redis_session.py    # RedisTraineeSession — Redis hash for batch + UI state (trainee:session:{tid})
  repositories/redis_call_state.py # RedisCallState — Redis hash for per-contact call lifecycle (trainee:call:{tid})
```

Add to `call_bot/providers/` section:
```
    trainee_session.py             # TraineeSessionProvider (APP: RedisTraineeSession)
    call_state.py                  # CallStateProvider (APP: RedisCallState)
```

- [ ] **Step 2: Update dependency-injection.md**

Add after rule #10 (StorageProvider):
```
11. **RedisTraineeSession + RedisCallState** — both APP scope, injected with shared Redis from `InfraProvider`. `TraineeSessionProvider` provides `RedisTraineeSession`, `CallStateProvider` provides `RedisCallState`. Both are stateless wrappers — one instance shared across all requests
```

- [ ] **Step 3: Commit**

```bash
git add .claude/rules/project-structure.md .claude/rules/dependency-injection.md
git commit -m "docs: update rules for Phase 43 Redis storage classes"
```

---

## Post-implementation: full cycle

After all tasks complete, run the mandatory post-work sequence:

```bash
# 1. /lint — ruff + mypy + PyCharm diagnostics
# 2. /test — run tests, fix failures
# 3. /test-quality — hypothesis + manual mutation analysis
# 4. /audit — complexity, dead code, security, typing, error handling
# 5. /commit — final commit
# 6. /progress — update PROGRESS.md
```
