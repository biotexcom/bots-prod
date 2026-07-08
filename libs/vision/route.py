"""Per-read vision routing (fix-2b §4.2) — a pure precedence table.

CODE decides which eye reads a file (foundation §1 AI/code split): never a
model-supplied hint, never the async classifier label ALONE (it is written
fire-and-forget AFTER capture, so a fresh file is usually still UNCLASSIFIED —
the race is why rule 4 falls back to the SURFACE). The other reader is always
the fallback (`VisionRoute.fallback`).

Precedence (top wins):
1. video mime → Gemini (only Gemini reads video natively; Claude keeps the
   ffmpeg-montage fallback);
2. a KNOWN passport label → Claude on any surface (frontier vision for MRZ);
3. known form-like labels → Gemini (cheap bulk vision, off the $200/mo pool);
4. no usable label → by surface: manager dialog → Claude (passports arrive
   there), everything else → Gemini.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from libs.models.enums import FileCategory, LlmProvider, Surface

# Labels that mean "a bulk document" — stay on cheap Gemini vision even when
# attached on the manager surface. ULTRASOUND_VIDEO here covers a PHOTO of a
# УЗИ form carrying that label — an actual video/* mime is caught by rule 1.
_FORM_LIKE: frozenset[FileCategory] = frozenset(
    {
        FileCategory.ANALYSIS_FORM,
        FileCategory.CONCLUSION,
        FileCategory.ULTRASOUND_VIDEO,
        FileCategory.SCREENSHOT,
        FileCategory.RECEIPT,
    }
)


class RouteRule(StrEnum):
    """WHICH precedence rule fired — logged so any read is reconstructable."""

    VIDEO = "video"
    KNOWN_PASSPORT = "known_passport"
    KNOWN_FORM_LIKE = "known_form_like"
    MANAGER_SURFACE = "manager_surface"
    DEFAULT_SURFACE = "default_surface"


@dataclass(frozen=True, slots=True)
class VisionRoute:
    primary: LlmProvider
    rule: RouteRule

    @property
    def fallback(self) -> LlmProvider:
        return (
            LlmProvider.CLAUDE
            if self.primary is LlmProvider.GEMINI
            else LlmProvider.GEMINI
        )


def route_vision_read(
    *, mime: str, category: FileCategory, surface: Surface
) -> VisionRoute:
    if mime.startswith("video/"):
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.VIDEO)
    if category is FileCategory.PASSPORT:
        return VisionRoute(
            primary=LlmProvider.CLAUDE, rule=RouteRule.KNOWN_PASSPORT
        )
    if category in _FORM_LIKE:
        return VisionRoute(
            primary=LlmProvider.GEMINI, rule=RouteRule.KNOWN_FORM_LIKE
        )
    if surface is Surface.MANAGER_ANALYSES:
        return VisionRoute(
            primary=LlmProvider.CLAUDE, rule=RouteRule.MANAGER_SURFACE
        )
    return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.DEFAULT_SURFACE)
