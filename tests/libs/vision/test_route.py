"""Precedence table for the per-read vision route (fix-2b §4.2) — pure unit."""

from types import SimpleNamespace
from typing import Any

import pytest

from libs.models.enums import FileCategory, LlmProvider, Surface
from libs.vision.route import RouteRule, VisionRoute, route_vision_read


@pytest.mark.parametrize(
    ("mime", "category", "surface", "primary", "rule"),
    [
        # rule 1: video mime → Gemini ALWAYS (beats label AND surface)
        (
            "video/mp4",
            FileCategory.PASSPORT,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.VIDEO,
        ),
        (
            "video/quicktime",
            FileCategory.UNCLASSIFIED,
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.VIDEO,
        ),
        # rule 2: a KNOWN passport label → Gemini on ANY surface (vision-speed:
        # the frontier-vision-for-MRZ rationale died with the MRZ contract)
        (
            "image/jpeg",
            FileCategory.PASSPORT,
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_PASSPORT,
        ),
        (
            "application/pdf",
            FileCategory.PASSPORT,
            Surface.DOCTOR_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_PASSPORT,
        ),
        # rule 3: known form-like labels → Gemini even on the manager surface
        (
            "image/jpeg",
            FileCategory.ANALYSIS_FORM,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "application/pdf",
            FileCategory.CONCLUSION,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "image/jpeg",
            FileCategory.ULTRASOUND_VIDEO,  # a PHOTO of a УЗИ form
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "image/jpeg",
            FileCategory.SCREENSHOT,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "image/jpeg",
            FileCategory.RECEIPT,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        # rule 4: no usable label, manager dialog → Gemini (the classifier race)
        (
            "image/jpeg",
            FileCategory.UNCLASSIFIED,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.MANAGER_SURFACE,
        ),
        (
            "image/jpeg",
            FileCategory.OTHER,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.MANAGER_SURFACE,
        ),
        (
            "image/jpeg",
            FileCategory.UNCLASSIFIED,
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.DEFAULT_SURFACE,
        ),
        (
            "application/pdf",
            FileCategory.OTHER,
            Surface.DOCTOR_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.DEFAULT_SURFACE,
        ),
    ],
)
def test_route_precedence(
    mime: str,
    category: FileCategory,
    surface: Surface,
    primary: LlmProvider,
    rule: RouteRule,
) -> None:
    route = route_vision_read(mime=mime, category=category, surface=surface)
    assert route.primary is primary
    assert route.rule is rule


def test_claude_is_the_fallback_for_the_flipped_rules() -> None:
    # vision-speed: both eyes still exist — Gemini leads, Claude catches.
    route = route_vision_read(
        mime="image/jpeg",
        category=FileCategory.PASSPORT,
        surface=Surface.MANAGER_ANALYSES,
    )
    assert route.primary is LlmProvider.GEMINI
    assert route.fallback is LlmProvider.CLAUDE


def test_fallback_is_always_the_other_reader() -> None:
    gem = VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.VIDEO)
    cla = VisionRoute(primary=LlmProvider.CLAUDE, rule=RouteRule.KNOWN_PASSPORT)
    assert gem.fallback is LlmProvider.CLAUDE
    assert cla.fallback is LlmProvider.GEMINI


def test_route_total_over_category_and_surface() -> None:
    # C9 totality: a new FileCategory / Surface member can never fall through.
    for category in FileCategory:
        for surface in Surface:
            for mime in ("image/jpeg", "video/mp4", "application/octet-stream"):
                route = route_vision_read(mime=mime, category=category, surface=surface)
                assert isinstance(route, VisionRoute)
                assert route.fallback is not route.primary


def test_every_provider_has_an_other_eye_and_an_error_source() -> None:
    # DRIFT-LOCK. Both maps are indexed by `route.primary` on live paths — and
    # `_SOURCE_OF` is indexed INSIDE the escalation branch, i.e. the code that
    # reports a vision outage. A new LlmProvider member added without a row here
    # would KeyError while pageing an outage: the failure reporter fails.
    from libs.llm.engine.document_reader import _SOURCE_OF
    from libs.vision.route import _OTHER_EYE

    assert set(_OTHER_EYE) == set(LlmProvider)
    assert set(_SOURCE_OF) == set(LlmProvider)
    for provider in LlmProvider:
        assert _OTHER_EYE[provider] is not provider


# ---- owner 2026-08-09: the lab gets the second eye (reverses lab-one §4.19)


def _reader_svc(gemini_facts: object, claude_facts: object) -> Any:
    from unittest.mock import AsyncMock

    from libs.llm.engine.document_reader import DocumentReaderService

    gemini = AsyncMock()
    gemini.read.return_value = gemini_facts
    claude = AsyncMock()
    claude.read.return_value = claude_facts
    files = AsyncMock()
    files.by_telegram_file_id.return_value = SimpleNamespace(
        gs_uri="gs://b/k", mime="image/jpeg", category=None, contact_id=1
    )
    return DocumentReaderService(
        gemini=gemini, claude=claude, files_repo=files, redis=None, escalator=None
    )


async def test_the_lab_surface_falls_back_to_the_claude_eye_on_unreadable() -> None:
    """Owner 2026-08-09 (live acceptance): a lab file is refused only when BOTH
    eyes failed — the Gemini-only rule of lab-one §4.19 is reversed."""
    from libs.llm.engine.document_reader import DocumentFacts
    from libs.models.enums import Surface

    svc = _reader_svc(
        DocumentFacts.unreadable(), DocumentFacts(doc_type="anketa", parse_ok=True)
    )
    facts = await svc.read(
        telegram_id=1, prompt="p", file_id="f", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "anketa"
    svc._claude.read.assert_awaited_once()


async def test_a_lab_shrug_gets_a_second_opinion_and_the_recognising_eye_wins() -> None:
    """Gemini read the file but shrugged («other» — e.g. an anketa trailer
    page). The second eye recognises it → its reading replaces the shrug."""
    from libs.llm.engine.document_reader import DocumentFacts
    from libs.models.enums import Surface

    svc = _reader_svc(
        DocumentFacts(doc_type="other", parse_ok=True),
        DocumentFacts(doc_type="anketa", parse_ok=True),
    )
    facts = await svc.read(
        telegram_id=1, prompt="p", file_id="f", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "anketa"
    svc._claude.read.assert_awaited_once()


async def test_a_lab_shrug_stands_when_both_eyes_shrug() -> None:
    from libs.llm.engine.document_reader import DocumentFacts
    from libs.models.enums import Surface

    svc = _reader_svc(
        DocumentFacts(doc_type="other", parse_ok=True),
        DocumentFacts(doc_type="screenshot", parse_ok=True),
    )
    facts = await svc.read(
        telegram_id=1, prompt="p", file_id="f", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "other"  # the primary's shrug, not the second eye's
    svc._claude.read.assert_awaited_once()  # exactly one extra read


async def test_a_non_lab_shrug_gets_no_second_opinion() -> None:
    """The second-opinion belt is LAB-scoped: the manager surface keeps its
    cost profile — «other» there is a final answer, no extra eye."""
    from libs.llm.engine.document_reader import DocumentFacts
    from libs.models.enums import Surface

    svc = _reader_svc(
        DocumentFacts(doc_type="other", parse_ok=True),
        DocumentFacts(doc_type="anketa", parse_ok=True),
    )
    facts = await svc.read(
        telegram_id=1, prompt="p", file_id="f", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "other"
    svc._claude.read.assert_not_awaited()


async def test_every_other_surface_keeps_its_fallback() -> None:
    from unittest.mock import AsyncMock

    from libs.llm.engine.document_reader import DocumentFacts, DocumentReaderService
    from libs.models.enums import Surface

    gemini = AsyncMock()
    gemini.read.return_value = DocumentFacts.unreadable()
    claude = AsyncMock()
    claude.read.return_value = DocumentFacts(doc_type="passport", parse_ok=True)
    files = AsyncMock()
    files.by_telegram_file_id.return_value = SimpleNamespace(
        gs_uri="gs://b/k", mime="image/jpeg", category=None, contact_id=1
    )
    svc = DocumentReaderService(
        gemini=gemini, claude=claude, files_repo=files, redis=None, escalator=None
    )

    facts = await svc.read(
        telegram_id=1, prompt="p", file_id="f", surface=Surface.MANAGER_ANALYSES
    )

    assert facts.doc_type == "passport"
    claude.read.assert_awaited_once()
