"""VisaOcrProvider — visa passport recognizer."""

from dishka import AnyOf, Provider, Scope, provide

from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from visa_bot.services.passport_ocr import VisaPassportRecognizer
from visa_bot.services.protocols import PassportPhotoRecognizer


class VisaOcrProvider(Provider):
    """Provides visa passport recognizer (APP scope)."""

    scope = Scope.APP

    @provide
    def passport_recognizer(
        self, pipeline: OcrPipeline, gemini: GeminiService
    ) -> AnyOf[VisaPassportRecognizer, PassportPhotoRecognizer]:
        return VisaPassportRecognizer(pipeline=pipeline, gemini=gemini)
