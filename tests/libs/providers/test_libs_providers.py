"""Tests for get_libs_providers() — shared infrastructure providers."""

from dishka import Provider

from libs.providers import get_libs_providers
from libs.providers.google_sheets import GoogleSheetsProvider
from libs.providers.infra import InfraProvider
from libs.providers.manager import ManagerProvider
from libs.providers.ocr import OcrInfraProvider


class TestGetLibsProviders:
    def test_returns_list(self) -> None:
        providers = get_libs_providers()
        assert isinstance(providers, list)
        assert len(providers) == 4

    def test_all_are_provider_instances(self) -> None:
        providers = get_libs_providers()
        for p in providers:
            assert isinstance(p, Provider)

    def test_contains_expected_types(self) -> None:
        providers = get_libs_providers()
        types = [type(p) for p in providers]
        assert types == [
            InfraProvider,
            ManagerProvider,
            OcrInfraProvider,
            GoogleSheetsProvider,
        ]

    def test_returns_fresh_instances(self) -> None:
        first = get_libs_providers()
        second = get_libs_providers()
        for p1, p2 in zip(first, second, strict=True):
            assert p1 is not p2
