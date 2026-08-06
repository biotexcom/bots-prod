"""Shared infrastructure providers for all bots."""

from dishka import Provider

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


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots. NOTE: this is a MANUAL list
    (NOT auto-discovered) — a new shared/infra provider MUST be added here by hand
    (DI §6). StorageProvider / FilesProvider / LlmUsageProvider precede
    VisionProvider, which depends on BlobStore + FilesRepository + LlmUsageRecorder.
    """
    return [
        InfraProvider(),
        AdIntakeProvider(),
        ClaudePoolProvider(),
        DialogCaptureProvider(),  # manual per DI §6 (ф2 capture recorder)
        BlobStorageProvider(),
        # FileCaptureService takes the FileClassifier (which holds the
        # LlmUsageRecorder internally); ClassifierProvider is the one that
        # declares the recorder dependency. Dishka resolves by type graph, so
        # list order here is presentational, not a required ordering.
        LlmUsageProvider(),
        ClassifierProvider(),
        FilesProvider(),
        VisionProvider(),
        UnseenProvider(),
        # ф5а: APP-scope per-topic queue + conductor (manual, DI §6 — libs
        # providers never auto-register).
        TopicTurnsProvider(),
        # f7: observer proposal fates (manual per DI §6).
        ObserverProposalsProvider(),
        # f8b: the deliveries map (manual per DI §6).
        DeliveredRefsProvider(),
        # fix-2 §4.8: the thread's temporary file links (manual per DI §6).
        LinkTokenProvider(),
        # T24/T25: the room registry, the append-only feed and the four-profession
        # roster (manual per DI §6 — a libs provider never self-registers).
        RoomsProvider(),
    ]
