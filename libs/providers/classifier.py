"""DI for the capture auto-classifier (1d §D-4.11).

A separate APP-scope provider file (DI §6: libs providers are MANUALLY listed
in `get_libs_providers()`). Builds its own Vertex client via the shared
fail-fast `build_gemini_client` and runs the cheap Flash model (C6).
"""

from __future__ import annotations

from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.gemini.client import build_gemini_client
from libs.llm.usage import LlmUsageRecorder
from libs.vision.classifier import FileClassifier


class ClassifierProvider(Provider):
    scope = Scope.APP

    @provide
    def file_classifier(
        self, settings: Settings, recorder: LlmUsageRecorder
    ) -> FileClassifier:
        return FileClassifier(
            client=build_gemini_client(settings),
            model=settings.gemini_flash_model,
            recorder=recorder,
        )
