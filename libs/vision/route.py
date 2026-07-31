"""Per-read vision routing (fix-2b §4.2) — a pure precedence table.

CODE decides which eye reads a file (foundation §1 AI/code split): never a
model-supplied hint, and never a classifier label the CODE has not confirmed is
usable — the label is written fire-and-forget AFTER capture, so a fresh file is
usually still UNCLASSIFIED. That race is why rules 4/5 fall back to the SURFACE.
(Rules 2 and 3 DO route on the label alone — once it is present, it is trusted;
what is never trusted is its presence.) Whichever eye is not primary is the
fallback (`VisionRoute.fallback`).

Precedence (top wins) — one `RouteRule` member each:
1. VIDEO — video mime → Gemini (only Gemini reads video natively; Claude keeps
   the ffmpeg-montage fallback);
2. KNOWN_PASSPORT — a passport label → Gemini (vision-speed: ~3.4 s median at
   100 % field accuracy on the 2026-07-31 bench, and the MRZ contract that once
   argued for frontier vision is gone);
3. KNOWN_FORM_LIKE — a form-like label → Gemini (cheap bulk vision);
4. MANAGER_SURFACE — no usable label, manager dialog → Gemini (passports arrive
   there, and the manager waits on this read);
5. DEFAULT_SURFACE — no usable label, any other surface → Gemini.
The rules stay DISTINCT members even where they now answer the same eye: the
rule name rides every `document_read_started` event, so a read stays
reconstructable, and a future per-rule flip needs no new vocabulary.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from libs.models.enums import FileCategory, LlmProvider, Surface

if TYPE_CHECKING:
    from collections.abc import Mapping

# The two eyes, each other's fallback. A MAP, not an `if GEMINI else CLAUDE`
# inversion: a third `LlmProvider` member would make the inversion silently
# answer GEMINI for it, while this raises KeyError at the first read.
_OTHER_EYE: Final[Mapping[LlmProvider, LlmProvider]] = {
    LlmProvider.GEMINI: LlmProvider.CLAUDE,
    LlmProvider.CLAUDE: LlmProvider.GEMINI,
}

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
        return _OTHER_EYE[self.primary]


def route_vision_read(
    *, mime: str, category: FileCategory, surface: Surface
) -> VisionRoute:
    if mime.startswith("video/"):
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.VIDEO)
    if category is FileCategory.PASSPORT:
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.KNOWN_PASSPORT)
    if category in _FORM_LIKE:
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.KNOWN_FORM_LIKE)
    if surface is Surface.MANAGER_ANALYSES:
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.MANAGER_SURFACE)
    return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.DEFAULT_SURFACE)
