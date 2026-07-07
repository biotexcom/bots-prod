"""Tests for RedisCallState — Redis hash for per-contact call state."""

import pytest
from fakeredis.aioredis import FakeRedis

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallError, CallResult
from apps.call_bot.repositories.redis_call_state import RedisCallState

# Lives in the repositories dir, so the autouse `_with_clean_db` (cleanup_pg)
# wipes the shared Postgres pool for every test here. Without this group mark
# the module runs on a separate xdist worker and its cleanup races real DB
# tests (testing.md §1). Fakeredis-only otherwise.


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def store(redis: FakeRedis) -> RedisCallState:
    return RedisCallState(redis)


TID = 111222333  # telegram_id
CID = 42  # contact_id


class TestSetCalling:
    async def test_marks_as_calling(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.5)
        state = await store.get_state(TID, CID)
        assert state.started_at == 1000.5
        assert state.phone == "+79001234567"
        assert state.result is None

    async def test_sets_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        assert await store.has_active_call(TID) is True

    async def test_phone_preserved_in_result(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        state = await store.get_state(TID, CID)
        assert state.phone == "+79001234567"


class TestSetResult:
    async def test_stores_result(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.ANSWER
        assert state.seconds_talk == 42

    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=42)
        assert await store.has_active_call(TID) is False

    async def test_result_without_prior_calling(self, store: RedisCallState) -> None:
        """Webhook can arrive before poller sets calling state."""
        await store.set_result(TID, CID, result="BUSY", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.BUSY

    async def test_has_result_true(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        assert await store.has_result(TID, CID) is True

    async def test_has_result_false(self, store: RedisCallState) -> None:
        assert await store.has_result(TID, CID) is False


class TestSetError:
    async def test_stores_error(self, store: RedisCallState) -> None:
        await store.set_error(TID, CID, CallError.SIP_NOT_FOUND)
        state = await store.get_state(TID, CID)
        assert state.before_call_error is CallError.SIP_NOT_FOUND
        assert state.result is None

    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_error(TID, CID, CallError.API_DOWN)
        assert await store.has_active_call(TID) is False


class TestGetState:
    async def test_default_when_empty(self, store: RedisCallState) -> None:
        state = await store.get_state(TID, CID)
        assert state == ContactState()

    async def test_different_contacts_isolated(self, store: RedisCallState) -> None:
        await store.set_result(TID, 1, result="ANSWER", seconds_talk=10)
        await store.set_result(TID, 2, result="BUSY", seconds_talk=0)
        s1 = await store.get_state(TID, 1)
        s2 = await store.get_state(TID, 2)
        assert s1.result is CallResult.ANSWER
        assert s2.result is CallResult.BUSY

    async def test_different_users_isolated(self, store: RedisCallState) -> None:
        await store.set_result(111, CID, result="ANSWER", seconds_talk=10)
        await store.set_result(222, CID, result="BUSY", seconds_talk=0)
        s1 = await store.get_state(111, CID)
        s2 = await store.get_state(222, CID)
        assert s1.result is CallResult.ANSWER
        assert s2.result is CallResult.BUSY


class TestClearCalling:
    async def test_clears_started_at(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.clear_calling(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.started_at is None

    async def test_clears_active_call_flag(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.clear_calling(TID, CID)
        assert await store.has_active_call(TID) is False

    async def test_preserves_result(self, store: RedisCallState) -> None:
        """clear_calling should not wipe existing result."""
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        await store.clear_calling(TID, CID)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.ANSWER


class TestHasActiveCall:
    async def test_false_when_empty(self, store: RedisCallState) -> None:
        assert await store.has_active_call(TID) is False

    async def test_true_during_call(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        assert await store.has_active_call(TID) is True


class TestReset:
    async def test_clears_all(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        await store.set_result(TID, 99, result="ANSWER", seconds_talk=10)
        await store.reset(TID)
        assert await store.get_state(TID, CID) == ContactState()
        assert await store.get_state(TID, 99) == ContactState()
        assert await store.has_active_call(TID) is False

    async def test_reset_nonexistent_is_noop(self, store: RedisCallState) -> None:
        await store.reset(999)  # should not raise


class TestTtl:
    async def test_call_hash_no_ttl(
        self, store: RedisCallState, redis: FakeRedis
    ) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        ttl_call = await redis.ttl(f"call:state:{TID}")
        assert ttl_call == -1  # -1 = no expiry

    async def test_calling_flag_has_ttl(
        self, store: RedisCallState, redis: FakeRedis
    ) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        ttl_flag = await redis.ttl(f"call:calling:{TID}")
        assert ttl_flag > 0  # safety net TTL (1 min) preserved


class TestParseCallResult:
    async def test_nomoney_result_parsed(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="NOMONEY", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.NOMONEY

    async def test_unknown_result_fallback(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="ANSW_RJCT", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.result is CallResult.UNKNOWN

    async def test_unknown_result_does_not_raise(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="TOTALLY_NEW_STATE", seconds_talk=0)
        state = await store.get_state(TID, CID)
        assert state.result is not None

    async def test_batch_states_unknown_fallback(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="SOME_NEW_STATE", seconds_talk=0)
        states = await store.get_batch_states(TID, [CID])
        assert states[CID].result is CallResult.UNKNOWN


class TestSetAnswered:
    async def test_sets_answered_flag(
        self,
        store: RedisCallState,
    ) -> None:
        """set_answered sets answered=True in existing blob."""
        await store.set_calling(
            telegram_id=100,
            contact_id=1,
            phone="+7900",
            started_at=1000.0,
        )
        await store.set_answered(telegram_id=100, contact_id=1)
        state = await store.get_state(100, 1)
        assert state.answered is True

    async def test_preserves_existing_fields(
        self,
        store: RedisCallState,
    ) -> None:
        """set_answered preserves phone, started_at, lang."""
        await store.set_calling(
            telegram_id=100,
            contact_id=1,
            phone="+7900",
            started_at=1000.0,
            lang="uz",
        )
        await store.set_answered(telegram_id=100, contact_id=1)
        state = await store.get_state(100, 1)
        assert state.phone == "+7900"
        assert state.started_at == 1000.0
        assert state.lang == "uz"

    async def test_no_existing_state_creates_minimal_blob(
        self,
        store: RedisCallState,
    ) -> None:
        """set_answered on empty state creates blob with answered=True."""
        await store.set_answered(telegram_id=100, contact_id=1)
        state = await store.get_state(100, 1)
        assert state.answered is True


class TestSetResultPreservesAnswered:
    async def test_preserves_answered_flag(
        self,
        store: RedisCallState,
    ) -> None:
        """set_result preserves answered=True from CALL_ANSWER."""
        await store.set_calling(
            telegram_id=100,
            contact_id=1,
            phone="+7900",
            started_at=1000.0,
        )
        await store.set_answered(telegram_id=100, contact_id=1)
        await store.set_result(
            telegram_id=100,
            contact_id=1,
            result="ANSWER",
            seconds_talk=10,
            cause=16,
        )
        state = await store.get_state(100, 1)
        assert state.answered is True
        assert state.result is not None


class TestSetCallingResetsAnswered:
    async def test_resets_answered_to_false(
        self,
        store: RedisCallState,
    ) -> None:
        """set_calling resets answered flag (new call cycle)."""
        await store.set_answered(telegram_id=100, contact_id=1)
        await store.set_calling(
            telegram_id=100,
            contact_id=1,
            phone="+7900",
            started_at=2000.0,
        )
        state = await store.get_state(100, 1)
        assert state.answered is False


class TestGetStateAnswered:
    async def test_default_false_when_missing(self, store: RedisCallState) -> None:
        """get_state returns answered=False when field not in blob."""
        state = await store.get_state(100, 999)
        assert state.answered is False


class TestGetBatchStatesAnswered:
    async def test_reads_answered_flag(self, store: RedisCallState) -> None:
        """get_batch_states reads answered from blob."""
        await store.set_calling(
            telegram_id=100,
            contact_id=1,
            phone="+7900",
            started_at=1000.0,
        )
        await store.set_answered(telegram_id=100, contact_id=1)
        states = await store.get_batch_states(100, [1])
        assert states[1].answered is True


class TestLangPreservation:
    async def test_set_calling_stores_lang(self, store: RedisCallState) -> None:
        await store.set_calling(
            TID, CID, phone="+79001234567", started_at=1000.0, lang="uz"
        )
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    async def test_set_calling_defaults_to_ru(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, phone="+79001234567", started_at=1000.0)
        state = await store.get_state(TID, CID)
        assert state.lang == "ru"

    async def test_set_result_preserves_lang(self, store: RedisCallState) -> None:
        await store.set_calling(
            TID, CID, phone="+79001234567", started_at=1000.0, lang="uz"
        )
        await store.set_result(TID, CID, result="ANSWER", seconds_talk=10)
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    async def test_set_error_preserves_lang(self, store: RedisCallState) -> None:
        await store.set_calling(
            TID, CID, phone="+79001234567", started_at=1000.0, lang="uz"
        )
        await store.set_error(TID, CID, error=CallError.SIP_NOT_FOUND)
        state = await store.get_state(TID, CID)
        assert state.lang == "uz"

    async def test_get_state_default_lang(self, store: RedisCallState) -> None:
        state = await store.get_state(TID, CID)
        assert state.lang == "ru"

    async def test_get_batch_states_reads_lang(self, store: RedisCallState) -> None:
        await store.set_calling(
            TID, CID, phone="+79001234567", started_at=1000.0, lang="uz"
        )
        states = await store.get_batch_states(TID, [CID])
        assert states[CID].lang == "uz"


class TestCauseField:
    async def test_set_result_stores_cause(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "NOANSWER", 0, cause=16)
        state = await store.get_state(TID, CID)
        assert state.cause == 16

    async def test_set_result_null_cause(self, store: RedisCallState) -> None:
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "ANSWER", 42)
        state = await store.get_state(TID, CID)
        assert state.cause is None

    async def test_cause_in_batch_states(self, store: RedisCallState) -> None:
        cid2 = 43
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "FAIL", 0, cause=41)
        await store.set_calling(TID, cid2, "+79990000000", 1000.0)
        await store.set_result(TID, cid2, "FAIL", 0, cause=1)
        states = await store.get_batch_states(TID, [CID, cid2])
        assert states[CID].cause == 41
        assert states[cid2].cause == 1

    async def test_cause_preserved_with_different_results(
        self, store: RedisCallState
    ) -> None:
        await store.set_calling(TID, CID, "+79991234567", 1000.0)
        await store.set_result(TID, CID, "BUSY", 0, cause=17)
        state = await store.get_state(TID, CID)
        assert state.result == CallResult.BUSY
        assert state.cause == 17

    async def test_legacy_data_without_cause(self, store: RedisCallState) -> None:
        """Simulate pre-Phase58 Redis data (no cause field)."""
        import json

        key = f"call:state:{TID}"
        data = {"result": "ANSWER", "seconds_talk": 42, "lang": "ru"}
        result = store._redis.hset(key, str(CID), json.dumps(data))
        assert not isinstance(result, int)
        await result
        state = await store.get_state(TID, CID)
        assert state.result == CallResult.ANSWER
        assert state.cause is None


class TestDisposition:
    async def test_set_disposition_then_get_state(self, store: RedisCallState) -> None:
        await store.set_disposition(TID, CID, "wants_program")
        state = await store.get_state(TID, CID)
        assert state.disposition == "wants_program"

    async def test_set_result_carries_forward_disposition(
        self, store: RedisCallState
    ) -> None:
        await store.set_disposition(TID, CID, "wants_program")
        await store.set_result(TID, CID, "ANSWER", seconds_talk=12, cause=16)
        state = await store.get_state(TID, CID)
        assert state.disposition == "wants_program"
        assert state.result is not None and state.result.value == "ANSWER"

    async def test_set_error_carries_forward_disposition(
        self, store: RedisCallState
    ) -> None:
        await store.set_disposition(TID, CID, "wrong_number")
        await store.set_error(TID, CID, CallError.WRONG_PHONE)
        state = await store.get_state(TID, CID)
        assert state.disposition == "wrong_number"
        assert state.before_call_error == CallError.WRONG_PHONE

    async def test_set_calling_clears_disposition(self, store: RedisCallState) -> None:
        await store.set_disposition(TID, CID, "no_answer")
        await store.set_calling(TID, CID, phone="+998901112233", started_at=100.0)
        state = await store.get_state(TID, CID)
        assert state.disposition is None

    async def test_get_batch_states_reads_disposition(
        self, store: RedisCallState
    ) -> None:
        await store.set_disposition(TID, 10, "rejected")
        await store.set_disposition(TID, 11, "thinking")
        states = await store.get_batch_states(TID, [10, 11, 12])
        assert states[10].disposition == "rejected"
        assert states[11].disposition == "thinking"
        assert states[12].disposition is None  # never set → default

    async def test_default_state_has_no_disposition(
        self, store: RedisCallState
    ) -> None:
        state = await store.get_state(TID, 999)
        assert state.disposition is None


class TestPendingDisposition:
    """obzvon-1 §4.5 blob-clear discipline — the correctness-critical table."""

    async def test_set_and_read(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0, cause=16)
        await store.set_pending_disposition(TID, CID, "no_answer")
        state = await store.get_state(TID, CID)
        assert state.pending_disposition == "no_answer"
        assert state.result is CallResult.NOANSWER  # blob fields preserved

    async def test_clear_with_none(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_pending_disposition(TID, CID, None)
        state = await store.get_state(TID, CID)
        assert state.pending_disposition is None

    async def test_set_calling_clears_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_calling(TID, CID, phone="+998901112233", started_at=1.0)
        assert (await store.get_state(TID, CID)).pending_disposition is None

    async def test_set_result_clears_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0, cause=16)
        assert (await store.get_state(TID, CID)).pending_disposition is None

    async def test_set_error_clears_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_error(TID, CID, CallError.API_DOWN)
        assert (await store.get_state(TID, CID)).pending_disposition is None

    async def test_set_disposition_clears_pending(
        self, store: RedisCallState
    ) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_disposition(TID, CID, "no_answer")
        state = await store.get_state(TID, CID)
        assert state.pending_disposition is None
        assert state.disposition == "no_answer"

    async def test_pending_survives_restart(self, redis: FakeRedis) -> None:
        """Restart-safety: a FRESH RedisCallState over the same Redis re-reads it."""
        store_before = RedisCallState(redis)
        await store_before.set_result(
            TID, CID, result="NOANSWER", seconds_talk=0, cause=16
        )
        await store_before.set_pending_disposition(TID, CID, "not_exists")
        store_after = RedisCallState(redis)  # "restarted" process
        state = await store_after.get_state(TID, CID)
        assert state.pending_disposition == "not_exists"

    async def test_batch_states_read_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, 10, "blocked")
        states = await store.get_batch_states(TID, [10, 11])
        assert states[10].pending_disposition == "blocked"
        assert states[11].pending_disposition is None

    async def test_mutate_preserves_answered_and_disposition(
        self, store: RedisCallState
    ) -> None:
        """R1 regression: the extracted _mutate_fields keeps sibling fields."""
        await store.set_calling(TID, CID, phone="+7900", started_at=1.0, lang="uz")
        await store.set_answered(TID, CID)
        await store.set_pending_disposition(TID, CID, "no_answer")
        state = await store.get_state(TID, CID)
        assert state.answered is True
        assert state.lang == "uz"
        assert state.pending_disposition == "no_answer"
