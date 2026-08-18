"""ф6 T3 — the remaining-plan hint under every live main line (§4.3-E)."""

from __future__ import annotations

from datetime import date, datetime

from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.features.potential_pipeline.render.list_view import build_list_text
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import (
    CardMode,
    PriorityGroup,
    TrackBStageKind,
    TrackStateKind,
)
from apps.potential.models.list_page import CandidateRow, ListPageData
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.services.track_state.verdict_plan import PlanStep, VerdictPlanState

_TODAY = date(2026, 7, 15)


def _step(
    order: int, kind: str, doctor: str, text_ru: str, *, started: bool = False
) -> PlanStep:
    return PlanStep(
        order=order,
        step=kind,  # type: ignore[arg-type]
        text_ru=text_ru,
        text_uz="",
        closing=False,
        doctor=doctor,  # type: ignore[arg-type]
        verdict_event_id=3,
        started=started,
        done=False,
    )


def _row(
    *,
    analyses: AnalysesState | None = None,
    verdict_plan: VerdictPlanState | None = None,
    priority_group: PriorityGroup = PriorityGroup.ANALYSES,
    doctor_1st: Doctor1stState | None = None,
) -> CandidateRow:
    return CandidateRow(
        id=1,
        name="Тест",
        pipeline_added_at=datetime(2026, 7, 1),
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        card_mode=CardMode.NORMAL,
        priority_group=priority_group,
        sort_key=(1, 0, 0.0, 1),
        analyses=analyses or AnalysesState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        verdict_plan=verdict_plan or VerdictPlanState(),
    )


def test_active_b_row_gains_plan_hint_expandable() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 7, 20), send_id=1
        ),
        verdict_plan=VerdictPlanState(
            steps=(_step(1, "analyses", "doctor_1st", "пересдать мазок."),)
        ),
    )
    view = format_candidate_view(row, _TODAY)
    assert view is not None
    joined = "\n".join(e.full_ru for e in view.expandables)
    assert "пересдать мазок." in joined


def test_a_retake_row_never_echoes_its_own_accordion() -> None:
    """fix-3 §4.9 (item i): «Сдаёт: …» was built from `AnalysesState.full_ru` —
    the SAME text the row's own accordion already shows, so every retake row
    said everything twice (the live DUP). The garnish is gone: the accordion
    states what she is re-taking, in the words it was written in.
    """
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 7, 20),
            send_id=1,
            is_retake=True,
            full_ru="кровь на ХГЧ",
        ),
        verdict_plan=VerdictPlanState(
            steps=(_step(1, "analyses", "doctor_1st", "пересдать мазок."),)
        ),
    )
    view = format_candidate_view(row, _TODAY)
    assert view is not None
    joined = "\n".join(e.full_ru for e in view.expandables)
    assert "Сдаёт" not in joined
    assert joined.count("кровь на ХГЧ") <= 1  # the accordion, and only there
    assert "пересдать мазок." in joined  # the plan hint itself still rides


def test_all_steps_started_no_hint_entry() -> None:
    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 7, 20), send_id=1
        ),
        verdict_plan=VerdictPlanState(
            steps=(
                _step(1, "analyses", "doctor_1st", "пересдать мазок.", started=True),
            )
        ),
    )
    view = format_candidate_view(row, _TODAY)
    assert view is not None
    assert all("пересдать мазок." not in e.full_ru for e in view.expandables)


def test_idle_row_carries_plan_hint() -> None:
    row = _row(
        priority_group=PriorityGroup.IDLE,
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            verdict="cure_first",
            closed_at=date(2026, 7, 10),
        ),
        verdict_plan=VerdictPlanState(
            steps=(_step(1, "analyses", "doctor_1st", "пересдать мазок."),)
        ),
    )
    data = ListPageData(
        rows=(row,), page=1, total_pages=1, total=1, filter=None, counts={}
    )
    text = build_list_text(data, today=_TODAY)
    assert "пересдать мазок." in text


def test_plan_hint_for_row_merges_both_doctors_without_attribution() -> None:
    """fix-4 F2-08 through the LIST-row call site (the plan's own T6 step 4
    test, shipped at post-work): steps from BOTH doctors merge into one hint —
    ONE icon per type, no per-doctor labels, treatment before analyses."""
    from apps.potential.features.potential_pipeline.render.formatting import (
        plan_hint_for_row,
    )

    row = _row(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE, appointment_date=date(2026, 7, 20), send_id=1
        ),
        verdict_plan=VerdictPlanState(
            steps=(
                _step(1, "analyses", "doctor_1st", "пересдать мазок."),
                _step(1, "treatment", "doctor_2nd", "курс железа."),
                _step(2, "analyses", "doctor_2nd", "ОАК контроль."),
            )
        ),
    )
    hint_ru, _hint_uz = plan_hint_for_row(row)
    assert hint_ru == (
        "🤒 курс железа.\n"
        "\n"
        "🧪 После лечения пересдать:\n"
        "пересдать мазок.\n"
        "ОАК контроль."
    )
    assert "врач" not in hint_ru  # F2-08: attribution labels retired


def test_a_cure_first_close_never_duplicates_the_plan_dropdown() -> None:
    """Owner 2026-08-18 (live screenshot): an IDLE row whose winner is the
    doctor's cure_first close showed the plan TWICE — the close's own accordion
    embeds plan hints since the no-button rework, and `_append_idle_plan_hint`
    appended the identical block again. One girl, one plan dropdown."""
    plan = VerdictPlanState(
        steps=(
            _step(1, "treatment", "doctor_1st", "свечи, 10 дней."),
            _step(2, "analyses", "doctor_1st", "мазок на флору."),
        )
    )
    row = _row(
        priority_group=PriorityGroup.IDLE,
        doctor_1st=Doctor1stState(
            kind=TrackBStageKind.CLOSED_SUCCESS,
            verdict="cure_first",
            closed_at=date(2026, 7, 14),
            closed_event_id=5,
        ),
        verdict_plan=plan,
    )
    data = ListPageData(
        rows=(row,), page=1, total_pages=1, total=1, filter=None, counts={}
    )
    text = build_list_text(data, today=_TODAY)
    assert text.count("мазок на флору.") == 1  # the plan rides exactly once
    assert text.count("После лечения пересдать") == 1
