from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from potential.models.card_data import PotentialCardData


@dataclass(frozen=True, slots=True)
class TrackLine:
    sort_date: date
    text: str
    full_ru: str = ""
    full_uz: str = ""


def status_circle(expected: date, today: date) -> str:
    return "🟡" if expected >= today else "🟠"


def build_all_track_lines(card: PotentialCardData, today: date) -> list[TrackLine]:
    """S32 Bug 1 fix: build ALL track lines from ALL tracks.

    Order: 🔖 Другое first, then A, B, D (chronological within each).
    """
    from potential.features.potential_pipeline.render.track_a_line import (
        build_track_a_lines,
    )
    from potential.features.potential_pipeline.render.track_b_line import (
        build_track_b_lines,
    )
    from potential.features.potential_pipeline.render.track_c_line import (
        build_track_c_lines,
    )
    from potential.features.potential_pipeline.render.track_d_line import (
        build_track_d_lines,
    )

    lines: list[TrackLine] = []
    lines.extend(build_track_c_lines(card.track_c, today))
    lines.extend(build_track_a_lines(card.period, card.coke, today))
    lines.extend(build_track_b_lines(card.track_b, today))
    lines.extend(build_track_d_lines(card.track_d, today))
    return lines
