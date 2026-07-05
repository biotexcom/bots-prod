"""FileClassifier (1d Task 18 / §D-4.11): Gemini-Flash labels a captured blob;
out-of-enum / parse-fail / API errors degrade to UNCLASSIFIED with a warning
(F4 precedent — the classifier never pages); usage rows carry
purpose=CLASSIFY, surface=DOCUMENT_READER (owner re-check ⑤)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import structlog
from google.genai import errors

from libs.models.enums import FileCategory, LlmProvider, LlmPurpose, Surface
from libs.vision.classifier import FileClassifier


def _resp(text: str) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(
            prompt_token_count=100,
            candidates_token_count=10,
            thoughts_token_count=0,
            cached_content_token_count=0,
        ),
    )


def _classifier(
    reply: object,
) -> tuple[FileClassifier, AsyncMock]:
    client = MagicMock()
    if isinstance(reply, Exception):
        client.aio.models.generate_content = AsyncMock(side_effect=reply)
    else:
        client.aio.models.generate_content = AsyncMock(return_value=reply)
    recorder = AsyncMock()
    return (
        FileClassifier(
            client=client, model="gemini-3.5-flash", recorder=recorder
        ),
        recorder,
    )


async def test_classify_happy_sets_category() -> None:
    svc, recorder = _classifier(_resp('{"category": "passport"}'))
    out = await svc.classify(
        gs_uri="gs://b/k.pdf", mime="application/pdf", contact_id=101
    )
    assert out is FileCategory.PASSPORT
    kwargs = recorder.record.await_args.kwargs
    assert kwargs["purpose"] is LlmPurpose.CLASSIFY
    assert kwargs["surface"] is Surface.DOCUMENT_READER  # owner re-check ⑤
    assert kwargs["provider"] is LlmProvider.GEMINI


async def test_garbage_reply_falls_to_unclassified_warning() -> None:
    svc, _rec = _classifier(_resp("не могу"))
    with structlog.testing.capture_logs() as logs:
        out = await svc.classify(
            gs_uri="gs://b/k.pdf", mime="application/pdf", contact_id=None
        )
    assert out is FileCategory.UNCLASSIFIED
    assert any(
        e["event"] == "file_classify_failed" and e["log_level"] == "warning"
        for e in logs
    )


async def test_out_of_enum_category_unclassified() -> None:
    svc, _rec = _classifier(_resp('{"category": "meme"}'))
    out = await svc.classify(
        gs_uri="gs://b/k.jpg", mime="image/jpeg", contact_id=None
    )
    assert out is FileCategory.UNCLASSIFIED


async def test_api_error_warns_never_pages() -> None:
    svc, _rec = _classifier(
        errors.APIError(500, {"error": {"message": "boom"}})
    )
    with structlog.testing.capture_logs() as logs:
        out = await svc.classify(
            gs_uri="gs://b/k.pdf", mime="application/pdf", contact_id=None
        )
    assert out is FileCategory.UNCLASSIFIED
    warnings = [e for e in logs if e["event"] == "file_classify_failed"]
    assert warnings and all(e["log_level"] == "warning" for e in warnings)
