"""Shared infrastructure providers for all bots."""

from dishka import Provider

from libs.providers.ad_intake import AdIntakeProvider
from libs.providers.claude_pools import ClaudePoolProvider, DocumentReaderProvider
from libs.providers.infra import InfraProvider


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots."""
    return [
        InfraProvider(),
        AdIntakeProvider(),
        ClaudePoolProvider(),
        DocumentReaderProvider(),
    ]
