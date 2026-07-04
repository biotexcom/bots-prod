"""LlmUsageRecorder — one call_bot.llm_usage row per LLM call, 100 % coverage
(foundation §10 / 1a design §4.6).

A write failure is swallowed with the NARROW asyncpg types and logged — the
accounting log must NEVER break the vision path. No `@stamina.retry` (the Pool
handles reconnection, error-handling.md §4).
"""

from __future__ import annotations

import asyncpg
import structlog

from libs.models.enums import LlmProvider, LlmPurpose, Surface

logger = structlog.get_logger(__name__)


class LlmUsageRecorder:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def record(
        self,
        *,
        provider: LlmProvider,
        surface: Surface,
        contact_id: int | None,
        tokens_in: int,
        tokens_out: int,
        cost_usd: float,
        purpose: LlmPurpose,
    ) -> None:
        try:
            await self._pool.execute(
                """
                INSERT INTO call_bot.llm_usage
                    (provider, surface, contact_id, tokens_in, tokens_out,
                     cost_usd, purpose)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                provider.value,
                surface.value,
                contact_id,
                tokens_in,
                tokens_out,
                cost_usd,
                purpose.value,
            )
        except (asyncpg.PostgresError, asyncpg.InterfaceError):
            logger.exception(
                "llm_usage_write_failed", provider=provider, surface=surface
            )
            return
        logger.info(
            "llm_usage_recorded",
            provider=provider,
            surface=surface,
            contact_id=contact_id,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
            purpose=purpose,
        )
