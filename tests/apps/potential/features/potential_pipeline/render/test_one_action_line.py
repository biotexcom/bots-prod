"""Owner 2026-07-26: «всегда без исключений одно действие в списке».

Revokes f9 clarify 11 — the open question used to ride BESIDE the winner in every
`list_view` arm, so a girl could show two state lines at once. The question is now
a REGULAR ladder competitor: it ranks at the asked performer's rung, and the one
that loses the ladder lives on the CARD only.
"""

from __future__ import annotations

from copy import replace
from datetime import UTC, date, datetime

from apps.potential.features.potential_pipeline.render.list_view import build_list_text
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import CardMode, PriorityGroup, TrackBStageKind
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import (
    CokeState,
    DifTrackState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.track_state.priority import compute_priority_group
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionState,
    QuestionStateKind,
)

TODAY = date(2026, 7, 27)
_STATE_GLYPHS = ("🔵", "🟡", "🟢", "🔴", "❌", "💤", "🟠", "🆕")


def _row(**boxes: object) -> CandidateRow:
    base: dict[str, object] = {
        "id": 1,
        "name": "Зилола",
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


def _page(row: CandidateRow) -> ListPageData:
    return ListPageData(
        rows=(row,), page=1, total_pages=1, total=1, filter=None, counts={}
    )


def _state_lines(text: str) -> list[str]:
    """Every rendered state line of the row (they wear a `↳` lead-in)."""
    return [
        line
        for line in text.splitlines()
        if line.strip().lstrip("↳ ").startswith(_STATE_GLYPHS)
    ]


_OPEN_QUESTION = QuestionState(
    kind=QuestionStateKind.OPEN,
    ask_date=date(2026, 7, 21),
    question_ru="можно ей донором?",
)


def test_a_row_with_an_open_question_and_an_active_stage_shows_one_line() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 7, 30)
        ),
        question=_OPEN_QUESTION,
    )
    assert len(_state_lines(build_list_text(_page(row)))) == 1


def test_a_new_girl_with_an_open_question_shows_one_line() -> None:
    row = _row(question=_OPEN_QUESTION)
    assert len(_state_lines(build_list_text(_page(row)))) == 1


def test_an_idle_girl_with_an_open_question_shows_one_line() -> None:
    row = _row(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            verdict="approved",
            closed_at=date(2026, 7, 10),
        ),
        question=_OPEN_QUESTION,
    )
    assert len(_state_lines(build_list_text(_page(row)))) == 1


def test_a_lab_question_no_longer_takes_the_list_line() -> None:
    """fix-2 ledger 11: the question rung is re-mapped away. Her row falls
    through to the performer's own stage line — she stays on the list, the
    question simply is not what is shown (grill §5.10)."""
    """Post-work (reviewer fan-out, triple-confirmed): `build_b_winner_line`'s
    `owns` map knew only the two doctors — T11 wrote it before
    QuestionPerformer.LAB existed and T12 never revisited it. A ladder-winning
    lab question fell through to the stale (or empty) analyses line, so the
    thing actually waiting on someone was invisible in the list."""
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.CLOSED_NEGATIVE, closed_at=date(2026, 7, 20)
        ),
        question=replace(
            _OPEN_QUESTION,
            performer=QuestionPerformer.LAB,
            host_active=False,
        ),
    )
    assert row.priority_group is PriorityGroup.ANALYSES
    lines = _state_lines(build_list_text(_page(row)))
    assert len(lines) == 1
    assert "вопрос лаборатории" not in lines[0]


def test_a_second_doctor_question_outranks_the_first_doctors_stage() -> None:
    """Owner: «если второй врач по иерархии старше — значит он». Mutation-proven
    gap (post-work): routing an own-line DOCTOR_2ND question to the DOCTOR_1ST
    rung survived every test — the seniority override was unpinned."""
    row = _row(
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.ACTIVE,
            awaiting_conclusion=True,
            sent_on=date(2026, 7, 21),
        ),
        question=replace(
            _OPEN_QUESTION,
            performer=QuestionPerformer.DOCTOR_2ND,
            host_active=False,
        ),
    )
    assert row.priority_group is PriorityGroup.DOCTOR_2ND
