"""DI for the 100 %-coverage LLM accounting recorder (1a design §2.5/§2.6)."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

from libs.llm.usage import LlmUsageRecorder


class LlmUsageProvider(Provider):
    scope = Scope.APP

    @provide
    def recorder(self, pool: asyncpg.Pool) -> LlmUsageRecorder:
        return LlmUsageRecorder(pool)
