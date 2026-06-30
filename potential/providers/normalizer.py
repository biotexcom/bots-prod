from __future__ import annotations

from collections.abc import AsyncIterator

import redis.asyncio as redis
from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.engine.claude_process_manager import MODEL_OPUS, ClaudeProcessManager
from libs.llm.engine.redis_session_store import RedisSessionStore


class NormalizerProcessManager(ClaudeProcessManager):
    """Regular normalizer — every flow except the two treatment flows. Wired on
    Opus 4.8 by NormalizerProvider (2026-06-09 claude-cli-rework design §2.7:
    all normalization on Opus)."""

    __slots__ = ()


class TreatmentNormalizerProcessManager(ClaudeProcessManager):
    """Treatment normalizer — verdict_treatment + treatment_prolong only.

    Identical wiring to NormalizerProcessManager (same cwd / rules / prompt /
    Opus model since the 2026-06-09 design §2.7 moved everything to Opus). The
    class exists as
    a separate Dishka DI key so the treatment flows resolve their own APP-scope
    manager and NormalizerKillMiddleware can enumerate both manager types.
    """

    __slots__ = ()


class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def normalizer_process_manager(
        self, settings: Settings, r: redis.Redis
    ) -> AsyncIterator[NormalizerProcessManager]:
        # All normalization runs on Opus 4.8 (2026-06-09 design §2.7): the
        # `opus` alias resolves to current Opus. Default (high) effort is the
        # quality we want.
        # Both normalizer tiers share surface "norm" deliberately — same cwd,
        # same Opus model, one memory per manager-person.
        mgr = NormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
            brain_dir=settings.potential_normalizer_project_path,
            disallowed_tools=("Edit", "Write", "Bash", "NotebookEdit", "Read"),
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="norm"),
        )
        yield mgr
        await mgr.stop_all()


class TreatmentNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def treatment_normalizer_process_manager(
        self, settings: Settings, r: redis.Redis
    ) -> AsyncIterator[TreatmentNormalizerProcessManager]:
        mgr = TreatmentNormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
            brain_dir=settings.potential_normalizer_project_path,
            disallowed_tools=("Edit", "Write", "Bash", "NotebookEdit", "Read"),
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="norm"),
        )
        yield mgr
        await mgr.stop_all()
