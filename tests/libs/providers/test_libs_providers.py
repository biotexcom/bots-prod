"""Tests for get_libs_providers() — shared infrastructure providers."""

from dishka import Provider

from libs.providers import get_libs_providers
from libs.providers.ad_intake import AdIntakeProvider
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.files import FilesProvider
from libs.providers.infra import InfraProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.storage import BlobStorageProvider
from libs.providers.vision import VisionProvider


class TestGetLibsProviders:
    def test_returns_list(self) -> None:
        providers = get_libs_providers()
        assert isinstance(providers, list)
        assert len(providers) == 7

    def test_all_are_provider_instances(self) -> None:
        providers = get_libs_providers()
        for p in providers:
            assert isinstance(p, Provider)

    def test_contains_expected_types(self) -> None:
        providers = get_libs_providers()
        types = [type(p) for p in providers]
        assert types == [
            InfraProvider,
            AdIntakeProvider,
            ClaudePoolProvider,
            BlobStorageProvider,
            FilesProvider,
            LlmUsageProvider,
            VisionProvider,
        ]

    def test_returns_fresh_instances(self) -> None:
        first = get_libs_providers()
        second = get_libs_providers()
        for p1, p2 in zip(first, second, strict=True):
            assert p1 is not p2
