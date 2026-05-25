from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.services.claude_process_manager import ClaudeProcessManager


class NormalizerProcessManager(ClaudeProcessManager):
    __slots__ = ()


class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def normalizer_process_manager(
        self, settings: Settings
    ) -> AsyncIterator[NormalizerProcessManager]:
        mgr = NormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
        )
        yield mgr
        await mgr.stop_all()
