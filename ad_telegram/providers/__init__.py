from pathlib import Path

from dishka import Provider

from libs.common.discovery import discover_providers


def get_all_providers() -> list[Provider]:
    assert __package__ is not None
    return discover_providers(str(Path(__file__).parent), __package__)
