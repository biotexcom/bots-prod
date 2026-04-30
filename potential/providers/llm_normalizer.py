"""LLMNormalizerProvider -- APP scope, one ClaudeSonnet46LLMNormalizer per process.

Phase S12 — provides Anthropic Claude Sonnet 4.6 via the `LLMNormalizer`
Protocol. `GeminiLLMNormalizer` is exported as a backward-compat alias from
`potential.services.llm_normalizer` (S13 cleanup) so the `AnyOf` type
annotation stays compatible with existing downstream injection.
"""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from libs.config import Settings
from potential.services.llm_normalizer import (
    ClaudeSonnet46LLMNormalizer,
    GeminiLLMNormalizer,
)
from potential.services.protocols import LLMNormalizer


class LLMNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    def llm_normalizer(
        self,
        settings: Settings,
    ) -> AnyOf[
        LLMNormalizer,
        ClaudeSonnet46LLMNormalizer,
        GeminiLLMNormalizer,
    ]:
        return ClaudeSonnet46LLMNormalizer(api_key=settings.anthropic_api_key)
