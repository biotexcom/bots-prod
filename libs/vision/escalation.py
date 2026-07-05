"""VisionEscalator — throttled vision-infra pages to the error topic
(1d Task 19 / §D-4.14, owner-decided 2026-07-03).

The intake `SET nx ex` pattern LIFTED into the shared vision layer: keyed by
source+cause (`vision:err:gemini:gemini_api` / `vision:err:claude:credit` /
…), NOT per-surface — one Vertex outage = one line per window while "Gemini
down" and "Claude credit" stay independent signals. `nx/ex` means the FIRST
hit fires INSTANTLY (serious → immediately) and only repeats inside the
1-hour window are suppressed. Exactly ONE choke point emits the ERROR — the
double-page risk is test-pinned.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

from libs.vision.errors import InfraErrorCause, VisionErrorSource

if TYPE_CHECKING:
    from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

_WINDOW_SECONDS = 3600  # owner chose 1h over 20m (hand-off proposal #1)


class VisionEscalator:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def escalate(
        self, *, source: VisionErrorSource, cause: InfraErrorCause, line: str
    ) -> None:
        key = f"vision:err:{source}:{cause}"
        try:
            first = await self._redis.set(key, "1", nx=True, ex=_WINDOW_SECONDS)
        except (ConnectionError, TimeoutError):
            # Redis down must not swallow the page — degrade to un-throttled.
            first = True
        if first:
            logger.error("vision_infra_error", source=source, cause=cause, line=line)
        else:
            logger.warning(
                "vision_error_throttled", source=source, cause=cause, line=line
            )
