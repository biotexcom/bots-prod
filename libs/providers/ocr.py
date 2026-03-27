"""OcrInfraProvider — shared OCR infrastructure (APP scope)."""

from __future__ import annotations

import boto3
from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.ocr.gemini_service import GeminiService
from libs.ocr.ocr_pipeline import OcrPipeline
from libs.ocr.textract_service import TextractService


class OcrInfraProvider(Provider):
    """Provides shared OCR pipeline components (APP scope)."""

    scope = Scope.APP

    @provide
    def textract_service(self, settings: Settings) -> TextractService:
        client = boto3.client(
            "textract",
            aws_access_key_id=settings.aws_textract_access_key_id,
            aws_secret_access_key=settings.aws_textract_secret_access_key,
            region_name=settings.aws_textract_region_name,
        )
        return TextractService(client)

    @provide
    def gemini_service(self, settings: Settings) -> GeminiService:
        return GeminiService(api_key=settings.gemini_api_key)

    @provide
    def ocr_pipeline(self, textract: TextractService) -> OcrPipeline:
        return OcrPipeline(textract)
