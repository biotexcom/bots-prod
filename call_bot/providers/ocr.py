"""OcrProvider — call_bot passport recognizer."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from call_bot.services.passport_ocr import CallPassportRecognizer
from call_bot.services.protocols import PassportRecognizer
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline


class OcrProvider(Provider):
    """Provides call_bot passport recognizer (APP scope)."""

    scope = Scope.APP

    @provide
    def passport_recognizer(
        self, pipeline: OcrPipeline, gemini: GeminiService
    ) -> AnyOf[CallPassportRecognizer, PassportRecognizer]:
        return CallPassportRecognizer(pipeline=pipeline, gemini=gemini)
