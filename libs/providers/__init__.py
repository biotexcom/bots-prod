"""Shared infrastructure providers for all bots."""

from dishka import Provider

from libs.providers.google_sheets import GoogleSheetsProvider
from libs.providers.infra import InfraProvider
from libs.providers.manager import ManagerProvider
from libs.providers.ocr import OcrInfraProvider


def get_libs_providers() -> list[Provider]:
    """Shared infrastructure providers for all bots."""
    return [
        InfraProvider(),
        ManagerProvider(),
        OcrInfraProvider(),
        GoogleSheetsProvider(),
    ]
