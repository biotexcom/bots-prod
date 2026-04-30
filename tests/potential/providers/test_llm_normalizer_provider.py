"""LLMNormalizerProvider — APP scope, reads settings, raises on empty key."""

from __future__ import annotations

import pytest
from dishka import Provider, Scope, make_async_container, provide

from libs.config import Settings
from potential.providers.llm_normalizer import LLMNormalizerProvider
from potential.services.llm_normalizer import (
    ClaudeSonnet46LLMNormalizer,
    GeminiLLMNormalizer,
)
from potential.services.protocols import LLMNormalizer


class _FakeSettingsProvider(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings


@pytest.fixture
def debug_settings() -> Settings:
    return Settings(
        debug=True,
        bot_token="x",
        database_url="postgresql://bots:password@localhost:5432/bots_dev",
        gemini_api_key="fake-gemini",
        anthropic_api_key="sk-ant-fake",
    )


async def test_provider_wires_llm_normalizer_app_scope(
    debug_settings: Settings,
) -> None:
    container = make_async_container(
        _FakeSettingsProvider(debug_settings),
        LLMNormalizerProvider(),
    )
    try:
        instance1 = await container.get(LLMNormalizer)
        instance2 = await container.get(LLMNormalizer)
        assert instance1 is instance2
        concrete = await container.get(ClaudeSonnet46LLMNormalizer)
        assert concrete is instance1
        # Backward-compat alias exposes the same instance.
        legacy = await container.get(GeminiLLMNormalizer)
        assert legacy is instance1
    finally:
        await container.close()


async def test_provider_rejects_empty_anthropic_key() -> None:
    bad = Settings(
        debug=True,
        bot_token="x",
        database_url="postgresql://bots:password@localhost:5432/bots_dev",
        gemini_api_key="fake-gemini",
        anthropic_api_key="",
    )
    container = make_async_container(
        _FakeSettingsProvider(bad),
        LLMNormalizerProvider(),
    )
    try:
        with pytest.raises(ValueError, match="Anthropic"):
            await container.get(LLMNormalizer)
    finally:
        await container.close()
