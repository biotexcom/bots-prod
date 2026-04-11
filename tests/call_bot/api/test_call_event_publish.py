"""Tests for Redis pub/sub event publishing."""

import json

import pytest
from fakeredis.aioredis import FakeRedis
from redis.asyncio.client import PubSub

from call_bot.api.routes.call_events import CHANNEL_PREFIX, publish_call_event


@pytest.fixture
def fake_redis() -> FakeRedis:
    return FakeRedis(decode_responses=True)


async def _get_published_message(pubsub: PubSub) -> dict[str, object]:
    """Consume subscribe confirmation, then return the actual message data."""
    # Consume the subscribe confirmation message
    await pubsub.get_message(timeout=1)
    # Get the actual published message
    msg = await pubsub.get_message(timeout=1)
    assert msg is not None, "No message received from pub/sub"
    assert msg["type"] == "message"
    return json.loads(msg["data"])  # type: ignore[no-any-return]


async def test_publish_call_end_event(fake_redis: FakeRedis) -> None:
    """publish_call_event sends JSON to call_events:{telegram_id} channel."""
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe(f"{CHANNEL_PREFIX}:111222")

    await publish_call_event(
        fake_redis,
        event="CALL_END",
        contact_id=42,
        telegram_id=111222,
        state="NOANSWER",
        cause=16,
    )

    data = await _get_published_message(pubsub)
    assert data["event"] == "CALL_END"
    assert data["contact_id"] == 42
    assert data["telegram_id"] == 111222
    assert data["state"] == "NOANSWER"
    assert data["cause"] == 16
    assert "timestamp" in data

    await pubsub.unsubscribe(f"{CHANNEL_PREFIX}:111222")
    await pubsub.aclose()  # type: ignore[no-untyped-call]


async def test_publish_call_start_event(fake_redis: FakeRedis) -> None:
    """CALL_START event published without state/cause."""
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe(f"{CHANNEL_PREFIX}:111222")

    await publish_call_event(
        fake_redis,
        event="CALL_START",
        contact_id=42,
        telegram_id=111222,
    )

    data = await _get_published_message(pubsub)
    assert data["event"] == "CALL_START"
    assert "state" not in data
    assert "cause" not in data

    await pubsub.unsubscribe(f"{CHANNEL_PREFIX}:111222")
    await pubsub.aclose()  # type: ignore[no-untyped-call]


async def test_publish_call_answer_event(fake_redis: FakeRedis) -> None:
    """CALL_ANSWER event published without state/cause."""
    pubsub = fake_redis.pubsub()
    await pubsub.subscribe(f"{CHANNEL_PREFIX}:111222")

    await publish_call_event(
        fake_redis,
        event="CALL_ANSWER",
        contact_id=42,
        telegram_id=111222,
    )

    data = await _get_published_message(pubsub)
    assert data["event"] == "CALL_ANSWER"
    assert data["contact_id"] == 42

    await pubsub.unsubscribe(f"{CHANNEL_PREFIX}:111222")
    await pubsub.aclose()  # type: ignore[no-untyped-call]


async def test_publish_failure_does_not_raise(fake_redis: FakeRedis) -> None:
    """Publish failure is swallowed — fire-and-forget."""
    await fake_redis.aclose()
    # After close, publish should fail but not raise
    await publish_call_event(
        fake_redis,
        event="CALL_END",
        contact_id=42,
        telegram_id=111222,
        state="ANSWER",
        cause=16,
    )
    # No exception = test passes
