"""VisionEscalator (1d Task 19 / §D-4.14): `SET nx ex` throttle keyed by
source+cause — the FIRST hit pages INSTANTLY (serious → immediately), repeats
inside the hour are suppressed; independent signals stay independent."""

from __future__ import annotations

from unittest.mock import AsyncMock

import structlog
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from libs.vision.errors import InfraErrorCause, VisionErrorSource
from libs.vision.escalation import VisionEscalator


def _redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


async def test_first_hit_fires_instantly() -> None:
    esc = VisionEscalator(_redis())
    with structlog.testing.capture_logs() as logs:
        await esc.escalate(
            source=VisionErrorSource.GEMINI,
            cause=InfraErrorCause.GEMINI_API,
            line="down",
        )
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1
    assert errors[0]["event"] == "vision_infra_error"


async def test_repeat_within_window_suppressed() -> None:
    esc = VisionEscalator(_redis())
    await esc.escalate(
        source=VisionErrorSource.GEMINI, cause=InfraErrorCause.GEMINI_API, line="down"
    )
    with structlog.testing.capture_logs() as logs:
        await esc.escalate(
            source=VisionErrorSource.GEMINI,
            cause=InfraErrorCause.GEMINI_API,
            line="down",
        )
    assert not [e for e in logs if e["log_level"] == "error"]
    assert any(e["event"] == "vision_error_throttled" for e in logs)


async def test_redis_down_degrades_to_unthrottled_page() -> None:
    # §D-4.14: a Redis outage must NOT swallow the page — the throttle degrades
    # to un-throttled so a real vision failure (the moment escalation matters
    # most, e.g. a correlated outage) still reaches the error topic.
    redis = AsyncMock()
    redis.set.side_effect = ConnectionError("redis down")
    esc = VisionEscalator(redis)
    with structlog.testing.capture_logs() as logs:
        await esc.escalate(
            source=VisionErrorSource.GEMINI,
            cause=InfraErrorCause.GEMINI_API,
            line="down",
        )
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1
    assert errors[0]["event"] == "vision_infra_error"


async def test_redis_timeout_degrades_to_unthrottled_page() -> None:
    redis = AsyncMock()
    redis.set.side_effect = TimeoutError("redis slow")
    esc = VisionEscalator(redis)
    with structlog.testing.capture_logs() as logs:
        await esc.escalate(
            source=VisionErrorSource.CLAUDE, cause=InfraErrorCause.CREDIT, line="down"
        )
    assert [e for e in logs if e["log_level"] == "error"]


async def test_independent_source_cause_keys() -> None:
    # One Vertex outage = one line per window, while "Gemini down" and
    # "Claude credit" stay independent signals (§D-4.14).
    redis = _redis()
    esc = VisionEscalator(redis)
    await esc.escalate(
        source=VisionErrorSource.GEMINI, cause=InfraErrorCause.GEMINI_API, line="a"
    )
    with structlog.testing.capture_logs() as logs:
        await esc.escalate(
            source=VisionErrorSource.CLAUDE, cause=InfraErrorCause.CREDIT, line="b"
        )
    assert [e for e in logs if e["log_level"] == "error"]
    assert await redis.get("vision:err:claude:credit") is not None
    assert await redis.ttl("vision:err:claude:credit") <= 3600
