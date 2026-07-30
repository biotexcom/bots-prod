"""The 💤 row's accordion is the CARD's accordion (fix-3 §4.9, item i).

Owner: «всегда в списке и в карточке одинаковый экспандбл». The live loss the
rule was written for: the lab's bare-fact auto-close («не пришла») has no
brain-composed reason at all — the CARD line supplies the fact itself, while the
sleeping list row read the empty state field and showed nothing.

The sister lock for LIVE rows is `test_accordion_parity_drift.py`; this one
covers the branch that one skips.
"""

from __future__ import annotations

from copy import replace
from datetime import UTC, date, datetime

import pytest

from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.idle_line import build_idle_line
from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (
    build_doctor_2nd_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (
    build_treatment_lines,
)
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    ReasonCode,
    TrackBStageKind,
)
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.priority import compute_priority_group

TODAY = date(2026, 7, 27)
_NEG = TrackBStageKind.CLOSED_NEGATIVE
_POS = TrackBStageKind.CLOSED_SUCCESS


def _row(**boxes: object) -> CandidateRow:
    base: dict[str, object] = {
        "id": 1,
        "name": "x",
        "pipeline_added_at": datetime(2026, 7, 1, tzinfo=UTC),
        "period": PeriodState(),
        "coke": CokeState(),
        "track_c": OtherTrackState(),
        "track_d": DifTrackState(),
        "final": None,
        "card_mode": CardMode.NORMAL,
        "priority_group": PriorityGroup.NEW,
        "sort_key": (0, 0, 0.0, 0),
    }
    base.update(boxes)
    r = CandidateRow(**base)  # type: ignore[arg-type]
    return replace(r, priority_group=compute_priority_group(r))


def _card_accordion(row: CandidateRow) -> str:
    """The accordion the CARD draws for this row's single closed stage."""
    lines = [
        *build_analyses_lines(row.analyses, TODAY),
        *build_doctor_1st_lines(row.doctor_1st, row.treatment, TODAY, row.verdict_plan),
        *build_doctor_2nd_lines(row.doctor_2nd, TODAY, row.verdict_plan),
        *build_treatment_lines(row.treatment, TODAY),
    ]
    assert len(lines) == 1, "fixture must hold exactly one closed stage"
    return format_full_text_block(full_ru=lines[0].full_ru, full_uz=lines[0].full_uz)


def _matrix() -> list[tuple[str, CandidateRow]]:
    return [
        (
            "analyses_lab_no_show",  # the live loss: no reason exists, only the fact
            _row(
                analyses=AnalysesState(
                    kind=_NEG,
                    closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
                    appointment_date=date(2026, 7, 22),
                    closed_at=date(2026, 7, 22),
                )
            ),
        ),
        (
            "analyses_closed_with_a_reason",
            _row(
                analyses=AnalysesState(
                    kind=_NEG,
                    closed_at=date(2026, 7, 22),
                    closed_reason_code=ReasonCode.NO_SHOW.value,
                    full_ru="передумала",
                    full_uz="fikridan qaytdi",
                )
            ),
        ),
        (
            "analyses_collected",
            _row(
                analyses=AnalysesState(
                    kind=_POS,
                    submitted_at=date(2026, 7, 23),
                    closed_at=date(2026, 7, 23),
                    full_ru="всё сдала",
                    full_uz="hammasini topshirdi",
                )
            ),
        ),
        (
            "treatment_closed",
            _row(
                treatment=TreatmentState(
                    kind=_NEG,
                    closed_at=date(2026, 7, 20),
                    full_ru="лечение прервано",
                    full_uz="davolash to'xtatildi",
                )
            ),
        ),
        (
            "doctor_1st_closed",
            _row(
                doctor_1st=Doctor1stState(
                    kind=_NEG,
                    closed_at=date(2026, 7, 19),
                    full_ru="врач отказал",
                    full_uz="shifokor rad etdi",
                )
            ),
        ),
        (
            "doctor_2nd_closed",
            _row(
                doctor_2nd=Doctor2ndState(
                    kind=_NEG,
                    closed_at=date(2026, 7, 18),
                    donor_full_ru="второй врач отказал",
                    donor_full_uz="ikkinchi shifokor rad etdi",
                )
            ),
        ),
    ]


@pytest.mark.parametrize(
    ("name", "row"), _matrix(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_the_sleeping_row_shows_the_cards_own_accordion(
    name: str, row: CandidateRow
) -> None:
    _, idle_accordion = build_idle_line(row, TODAY)

    assert idle_accordion == _card_accordion(row), (
        f"{name}: the sleeping list row and the card disagree about what "
        f"happened to her — one of them composed its own text"
    )


def test_the_lab_no_show_row_is_never_silent() -> None:
    # The specific regression: an empty state field must not become an empty
    # accordion, because the card states the fact outright.
    row = _matrix()[0][1]

    _, idle_accordion = build_idle_line(row, TODAY)

    assert idle_accordion != ""
