"""Tests for dev redis-hook preserve-session behavior (Phase S5b)."""

from __future__ import annotations

import pytest
from fakeredis.aioredis import FakeRedis

from libs.dev.redis_hooks import _restore_preserved, _snapshot_preserved


@pytest.fixture
def redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


async def test_preserves_call_session_hashes_across_flush(
    redis: FakeRedis,
) -> None:
    await redis.hset(  # type: ignore[misc]
        "call:session:111",
        mapping={
            "active_tab": "obzvon",
            "main_msg_id": "4242",
            "current_contact_id": "17",
            "batch": "[1,2,3]",
        },
    )
    await redis.set("menu:something", "x")

    saved = await _snapshot_preserved(redis)
    await redis.flushdb()
    await _restore_preserved(redis, saved)

    assert await redis.hget("call:session:111", "active_tab") == "obzvon"  # type: ignore[misc]
    assert await redis.hget("call:session:111", "main_msg_id") == "4242"  # type: ignore[misc]
    assert (
        await redis.hget("call:session:111", "current_contact_id") == "17"  # type: ignore[misc]
    )
    assert await redis.hget("call:session:111", "batch") == "[1,2,3]"  # type: ignore[misc]
    assert await redis.get("menu:something") == "x"


async def test_preserves_pot_session_hash(redis: FakeRedis) -> None:
    await redis.hset(  # type: ignore[misc]
        "pot:session:222",
        mapping={"page": "3", "filter": "overdue"},
    )

    saved = await _snapshot_preserved(redis)
    await redis.flushdb()
    await _restore_preserved(redis, saved)

    assert await redis.hget("pot:session:222", "page") == "3"  # type: ignore[misc]
    assert await redis.hget("pot:session:222", "filter") == "overdue"  # type: ignore[misc]


async def test_does_not_preserve_unrelated_keys(redis: FakeRedis) -> None:
    await redis.set("foo:bar", "x")
    saved = await _snapshot_preserved(redis)
    await redis.flushdb()
    await _restore_preserved(redis, saved)
    assert await redis.get("foo:bar") is None


async def test_preserves_menu_string_keys_across_flush(redis: FakeRedis) -> None:
    """String keys under `menu:*` survive the flush (regression for I2)."""
    await redis.set("menu:foo", "bar")
    await redis.set("menu:baz", "quux")

    saved = await _snapshot_preserved(redis)
    await redis.flushdb()
    await _restore_preserved(redis, saved)

    assert await redis.get("menu:foo") == "bar"
    assert await redis.get("menu:baz") == "quux"


async def test_restore_uses_single_pipeline(redis: FakeRedis) -> None:
    """Restore completes atomically via pipeline (smoke test — no exception)."""
    await redis.hset("call:session:111", mapping={"active_tab": "obzvon"})  # type: ignore[misc]
    await redis.set("menu:foo", "bar")
    saved = await _snapshot_preserved(redis)
    await redis.flushdb()
    # No exception; restore applies via pipeline.
    await _restore_preserved(redis, saved)
    assert await redis.hget("call:session:111", "active_tab") == "obzvon"  # type: ignore[misc]
    assert await redis.get("menu:foo") == "bar"
