"""Precedence table for the per-read vision route (fix-2b §4.2) — pure unit."""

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
        # rule 2: a KNOWN passport label → Claude on ANY surface
        (
            "image/jpeg",
            FileCategory.PASSPORT,
            Surface.LAB_OPERATOR,
            LlmProvider.CLAUDE,
            RouteRule.KNOWN_PASSPORT,
        ),
        (
            "application/pdf",
            FileCategory.PASSPORT,
            Surface.DOCTOR_OPERATOR,
            LlmProvider.CLAUDE,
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
        # rule 4: no usable label — route by surface (the classifier-race window)
        (
            "image/jpeg",
            FileCategory.UNCLASSIFIED,
            Surface.MANAGER_ANALYSES,
            LlmProvider.CLAUDE,
            RouteRule.MANAGER_SURFACE,
        ),
        (
            "image/jpeg",
            FileCategory.OTHER,
            Surface.MANAGER_ANALYSES,
            LlmProvider.CLAUDE,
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
                route = route_vision_read(
                    mime=mime, category=category, surface=surface
                )
                assert isinstance(route, VisionRoute)
                assert route.fallback is not route.primary
