"""Single VIEW source for track-B active lines (design §4.1 / §4.4, Level 2).

«Active stage → icon + date» lives here ONCE. List + sort + idle all read this
map so the active line can never be defined twice differently.

DATE MAP (§4.1 — DO NOT swap донор fields). Icons come from ActionIcon:
  analyses   → AnalysesState.appointment_date
  doctor_1st → Doctor1stState.scheduled_date
  treatment  → TreatmentState.treatment_end_date
  doctor_2nd → Doctor2ndState.scheduled_date   (NOT donor_verdict_at!)

`warn=True` matches the list's historical behaviour (`format_date_with_relative`
default) — `format_candidate_view` keys its hidden-overdue count on the `⚠️`
marker in the main line, so the active line MUST keep emitting it.
"""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
)
from apps.potential.models.enums import PriorityGroup
from apps.potential.models.list_page import CandidateRow


def _active_line(
    icon: str,
    when: date,
    today: date,
    *,
    circle: str = "",
    warn: bool = True,
    full_ru: str = "",
    full_uz: str = "",
) -> TrackLine:
    body = format_date_with_relative(icon, when, today, warn=warn)
    text = f"{circle} {body}".strip()
    return TrackLine(sort_date=when, text=text, full_ru=full_ru, full_uz=full_uz)


def _first_active(lines: list[TrackLine]) -> TrackLine | None:
    """The stage's live line — the card builders return a list (a stage can add
    a question line beside its own); the list shows one."""
    return lines[0] if lines else None


def build_b_winner_line(row: CandidateRow, today: date) -> TrackLine | None:
    """The girl's ONE track-B line — the SAME line the card renders (F2-24).

    Selection stays `group_for_track`; the LINE now comes from the CARD builders,
    so a list-only rendering rule cannot exist any more. The four list twins this
    module used to own are DELETED: they knew only the pre-conveyor date fields
    (`scheduled_date`/`appointment_date`), so a conveyor girl — sent to a doctor,
    or came to the lab and waiting — rendered as 💤 «nothing is happening» in the
    list while her card said «ждём заключение N дн.» (live, three girls,
    2026-07-21).

    Imported lazily to avoid a priority↔view import cycle.
    """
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
    from apps.potential.services.track_state.priority import group_for_track
    from apps.potential.services.track_state.question_state import (
        QuestionPerformer,
        QuestionStateKind,
    )

    g = group_for_track(row, "B")
    # fix-5 T11: the winner may BE the question. It owns a line when it is open
    # and not riding its host's accordion; the ladder already put it at its
    # performer's rung, so here we only render what won.
    question = row.question
    if question.kind is QuestionStateKind.OPEN and not question.host_active:
        # Post-work fix: T11 wrote these maps before QuestionPerformer.LAB
        # existed and T12 never revisited them — a ladder-winning lab question
        # fell through to the stale analyses line (or to NO line at all when
        # analyses was empty/closed). The LAB entry mirrors priority.py's rule:
        # a lab question ranks — and renders — at the ActionIcon.ANALYSES rung.
        owns = {
            QuestionPerformer.DOCTOR_1ST: PriorityGroup.DOCTOR_1ST,
            QuestionPerformer.DOCTOR_2ND: PriorityGroup.DOCTOR_2ND,
            QuestionPerformer.LAB: PriorityGroup.ANALYSES,
        }.get(question.performer or QuestionPerformer.DOCTOR_1ST)
        stage_active = {
            PriorityGroup.DOCTOR_1ST: row.doctor_1st.kind,
            PriorityGroup.DOCTOR_2ND: row.doctor_2nd.kind,
            PriorityGroup.ANALYSES: row.analyses.kind,
        }.get(g)
        # fix-2 ledger 11: the question rung is GONE from the ladder. It is
        # re-mapped, not deleted: the winner falls through to the PERFORMER's
        # own stage line below, so a girl whose only live thing is an open
        # question still shows her doctor/analyses line instead of vanishing
        # off the list (grill §5.10).
        _ = (owns, stage_active)
    if g == PriorityGroup.DOCTOR_1ST:
        return _first_active(
            build_doctor_1st_lines(
                row.doctor_1st,
                row.treatment,
                today,
                row.verdict_plan,
                question=row.question.for_performer(QuestionPerformer.DOCTOR_1ST),
            )
        )
    if g == PriorityGroup.DOCTOR_2ND:
        return _first_active(
            build_doctor_2nd_lines(
                row.doctor_2nd,
                today,
                row.verdict_plan,
                question=row.question.for_performer(QuestionPerformer.DOCTOR_2ND),
            )
        )
    if g == PriorityGroup.ANALYSES:
        return _first_active(build_analyses_lines(row.analyses, today))
    if g == PriorityGroup.TREATMENT:
        return _first_active(build_treatment_lines(row.treatment, today))
    return None
