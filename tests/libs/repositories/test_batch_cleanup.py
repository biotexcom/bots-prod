"""remove_contact_from_all_batches -- cross-trainee Redis cleanup (S6.9).

mypy note: redis-py overloads return `T | Awaitable[T]`, so direct
`await redis.hset(...)` triggers `[misc]` and `scan_iter(*args, **kwargs)`
proxying triggers `[arg-type]`. Both are project-tolerated (see
`tests/call_bot/repositories/test_redis_call_state.py`); we silence them
locally to keep the file free of `# type: ignore` noise on every call.
"""

# mypy: disable-error-code="misc, arg-type"

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest
from fakeredis.aioredis import FakeRedis
from redis import exceptions as redis_exceptions

from libs.repositories.batch_cleanup import remove_contact_from_all_batches


@pytest.fixture
async def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


# ---- core scan + remove --------------------------------------------------


async def test_removes_contact_from_single_trainee_batch(redis: FakeRedis) -> None:
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([1, 42, 3])},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 1
    raw = await redis.hget("call:session:111", "batch")
    assert raw is not None
    assert json.loads(raw) == [1, 3]


async def test_removes_contact_from_multiple_trainee_batches(
    redis: FakeRedis,
) -> None:
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([42, 5])},
    )
    await redis.hset(
        "call:session:222",
        mapping={"batch": json.dumps([42, 7])},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 2
    assert json.loads(await redis.hget("call:session:111", "batch") or "") == [5]
    assert json.loads(await redis.hget("call:session:222", "batch") or "") == [7]


async def test_skips_session_without_target_contact(redis: FakeRedis) -> None:
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([1, 2, 3])},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 0
    # Original batch untouched.
    assert json.loads(await redis.hget("call:session:111", "batch") or "") == [1, 2, 3]


async def test_skips_session_with_no_batch_field(redis: FakeRedis) -> None:
    await redis.hset(
        "call:session:111",
        mapping={"main_msg_id": "999"},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 0


async def test_skips_cleanup_list_keys(redis: FakeRedis) -> None:
    """`call:session:{tid}:cleanup` is a LIST and must not be touched."""
    await redis.rpush("call:session:111:cleanup", "9001")
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([42])},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 1
    # cleanup list still intact.
    assert await redis.lrange("call:session:111:cleanup", 0, -1) == ["9001"]


async def test_pot_session_keys_are_not_scanned(redis: FakeRedis) -> None:
    """The Потенциальные tab session has no batch field — we don't even read it."""
    await redis.hset(
        "pot:session:111",
        mapping={"page": "0"},
    )
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([42])},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 1
    # pot:session untouched.
    assert await redis.hget("pot:session:111", "page") == "0"


# ---- corrupt-data resilience ---------------------------------------------


async def test_corrupt_json_payload_is_skipped(redis: FakeRedis) -> None:
    await redis.hset(
        "call:session:111",
        mapping={"batch": "not json"},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 0


async def test_unexpected_shape_payload_is_skipped(redis: FakeRedis) -> None:
    """`batch` is supposed to be a JSON list; a dict means corruption."""
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps({"not": "a list"})},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 0


async def test_mixed_type_entries_filtered_to_ints(redis: FakeRedis) -> None:
    """Non-int entries are stripped silently when rebuilding the batch."""
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([42, "garbage", 7])},
    )
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 1
    raw = await redis.hget("call:session:111", "batch")
    assert raw is not None
    # Garbage filtered out alongside the target.
    assert json.loads(raw) == [7]


# ---- redis-down absorption ----------------------------------------------


def _make_failing_scan_iter(exc: BaseException) -> object:
    """Build an `Redis.scan_iter`-style callable whose iterator raises `exc`."""

    def _factory(*_a: object, **_kw: object) -> object:
        class _It:
            def __aiter__(self_inner) -> object:
                return self_inner

            async def __anext__(self_inner) -> object:
                raise exc

        return _It()

    return _factory


async def test_redis_connection_error_returns_zero_does_not_propagate() -> None:
    """redis-py's OWN ConnectionError (a RedisError, NOT the builtin) is absorbed.

    The builtins-only catch shipped first and never matched a real outage —
    redis.exceptions.ConnectionError does not subclass the builtin.
    """
    bad_redis = MagicMock()
    bad_redis.scan_iter = _make_failing_scan_iter(
        redis_exceptions.ConnectionError("redis is down")
    )
    removed = await remove_contact_from_all_batches(bad_redis, contact_id=42)
    assert removed == 0


async def test_redis_timeout_error_returns_zero_does_not_propagate() -> None:
    bad_redis = MagicMock()
    bad_redis.scan_iter = _make_failing_scan_iter(
        redis_exceptions.TimeoutError("scan timed out")
    )
    removed = await remove_contact_from_all_batches(bad_redis, contact_id=42)
    assert removed == 0


async def test_builtin_connection_error_still_absorbed() -> None:
    """The builtin (an OSError) stays covered for non-redis-py socket paths."""
    bad_redis = MagicMock()
    bad_redis.scan_iter = _make_failing_scan_iter(ConnectionError("socket reset"))
    removed = await remove_contact_from_all_batches(bad_redis, contact_id=42)
    assert removed == 0


async def test_oserror_during_hget_returns_zero(redis: FakeRedis) -> None:
    """Failure mid-iteration (e.g. socket reset) is also absorbed."""
    await redis.hset(
        "call:session:111",
        mapping={"batch": json.dumps([42])},
    )

    # Wrap real fakeredis with a flaky hget shim.
    class _Flaky:
        def __init__(self, inner: FakeRedis) -> None:
            self._inner = inner

        def scan_iter(self, *args: object, **kwargs: object) -> object:
            return self._inner.scan_iter(*args, **kwargs)

        async def hget(self, *_args: object, **_kwargs: object) -> object:
            raise OSError("socket reset")

    flaky = _Flaky(redis)
    removed = await remove_contact_from_all_batches(flaky, contact_id=42)
    assert removed == 0


# ---- API surface -------------------------------------------------------


async def test_returns_int(redis: FakeRedis) -> None:
    result = await remove_contact_from_all_batches(redis, contact_id=42)
    assert isinstance(result, int)


async def test_does_not_raise_on_empty_keyspace(
    redis: FakeRedis,
) -> None:
    """Empty Redis keyspace → 0 removals, no exception."""
    removed = await remove_contact_from_all_batches(redis, contact_id=42)
    assert removed == 0
