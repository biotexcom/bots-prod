"""Tests for get_libs_providers() — shared infrastructure providers."""

from dishka import Provider

from libs.providers import get_libs_providers
from libs.providers.ad_intake import AdIntakeProvider
from libs.providers.classifier import ClassifierProvider
from libs.providers.claude_pools import ClaudePoolProvider
from libs.providers.delivered_refs import DeliveredRefsProvider
from libs.providers.dialog_capture import DialogCaptureProvider
from libs.providers.files import FilesProvider
from libs.providers.infra import InfraProvider
from libs.providers.link_tokens import LinkTokenProvider
from libs.providers.llm_usage import LlmUsageProvider
from libs.providers.observer_proposals import ObserverProposalsProvider
from libs.providers.rooms import RoomsProvider
from libs.providers.storage import BlobStorageProvider
from libs.providers.topic_turns import TopicTurnsProvider
from libs.providers.unseen import UnseenProvider
from libs.providers.vision import VisionProvider


class TestGetLibsProviders:
    def test_returns_list(self) -> None:
        providers = get_libs_providers()
        assert isinstance(providers, list)
        assert len(providers) == 15  # +RoomsProvider (T24/T25)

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
            DialogCaptureProvider,  # ф2 capture recorder (manual, DI §6)
            BlobStorageProvider,
            LlmUsageProvider,
            ClassifierProvider,  # 1d Task 18 — precedes FilesProvider
            FilesProvider,
            VisionProvider,
            UnseenProvider,  # 1d Task 22 — the 💎 tab badge reader
            TopicTurnsProvider,  # ф5а — per-topic queue + conductor
            ObserverProposalsProvider,  # f7 — proposal fate repo (manual, DI §6)
            DeliveredRefsProvider,  # f8b — deliveries map (manual, DI §6)
            LinkTokenProvider,  # fix-2 §4.8 — thread file links (manual, DI §6)
            RoomsProvider,  # T24/T25 — registry, feed, roster (manual, DI §6)
        ]

    def test_returns_fresh_instances(self) -> None:
        first = get_libs_providers()
        second = get_libs_providers()
        for p1, p2 in zip(first, second, strict=True):
            assert p1 is not p2
