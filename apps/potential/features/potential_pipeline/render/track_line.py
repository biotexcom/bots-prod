from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from apps.potential.models.card_data import PotentialCardData


@dataclass(frozen=True, slots=True)
class TrackLine:
    sort_date: date
    text: str
    full_ru: str = ""
    full_uz: str = ""


_SUCCESS_REASONS: Final[frozenset[str]] = frozenset(
    {
        "period_started",
        "coke_course_finished",
        "retake",
        "treatment_completed",
        "done",
        "injected",
        "flown",
    }
)


def status_circle(
    expected: date,
    today: date,
    prev_close: str | None = None,
) -> str:
    if prev_close is not None:
        return "🟢" if prev_close in _SUCCESS_REASONS else "❌"
    return "🟡" if expected >= today else "🟠"


def active_circle(due: date, today: date) -> str:
    """Circle for an ACTIVE stage sub-card: 🟡 upcoming / 🟠 overdue.

    Never 🟢/❌ — an active stage has no closing reason. This is exactly the
    `prev_close is None` branch of `status_circle`, named so a closing reason
    can never reach an active circle by construction (Bug 6).
    """
    return "🟡" if due >= today else "🟠"


def build_all_track_lines(card: PotentialCardData, today: date) -> list[TrackLine]:
    """S32 Bug 1 fix: build ALL track lines from ALL tracks.

    Order: Other (track C) first, then A, B, D (chronological within each).
    """
    from apps.potential.features.potential_pipeline.render.track_a_line import (
        build_track_a_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (  # noqa: E501
        build_analyses_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (  # noqa: E501
        build_doctor_1st_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (  # noqa: E501
        build_doctor_2nd_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (  # noqa: E501
        build_treatment_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_c_line import (
        build_track_c_lines,
    )
    from apps.potential.features.potential_pipeline.render.track_d_line import (
        build_track_d_lines,
    )

    lines: list[TrackLine] = []
    lines.extend(build_track_c_lines(card.track_c, today))
    lines.extend(build_track_a_lines(card.period, card.coke, today))
    lines.extend(build_analyses_lines(card.analyses, today))
    lines.extend(build_treatment_lines(card.treatment, today))
    lines.extend(build_doctor_1st_lines(card.doctor_1st, card.treatment, today))
    lines.extend(build_doctor_2nd_lines(card.doctor_2nd, today))
    lines.extend(build_track_d_lines(card.track_d, today))
    return lines
