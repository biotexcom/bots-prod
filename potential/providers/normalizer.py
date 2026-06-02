from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.services.claude_process_manager import MODEL_OPUS, ClaudeProcessManager


class NormalizerProcessManager(ClaudeProcessManager):
    """Sonnet normalizer — every flow except the two treatment flows."""

    __slots__ = ()


class TreatmentNormalizerProcessManager(ClaudeProcessManager):
    """Opus normalizer — verdict_treatment + treatment_prolong only.

    Same cwd / rules / prompt as NormalizerProcessManager; only the model
    differs (Opus abstains-when-uncertain → safer for treatment decisions).
    """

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


class TreatmentNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def treatment_normalizer_process_manager(
        self, settings: Settings
    ) -> AsyncIterator[TreatmentNormalizerProcessManager]:
        mgr = TreatmentNormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
            model=MODEL_OPUS,
        )
        yield mgr
        await mgr.stop_all()
