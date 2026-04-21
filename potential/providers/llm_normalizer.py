"""LLMNormalizerProvider -- APP scope, one GeminiLLMNormalizer per process.

Provides `LLMNormalizer` Protocol + `GeminiLLMNormalizer` concrete class via
`AnyOf` so consumers inject the Protocol while tests can swap via TestProvider.
"""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from libs.config import Settings
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer


class LLMNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    def llm_normalizer(
        self,
        settings: Settings,
    ) -> AnyOf[LLMNormalizer, GeminiLLMNormalizer]:
        return GeminiLLMNormalizer(api_key=settings.gemini_api_key)
