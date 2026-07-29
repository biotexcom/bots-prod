"""Render lines for the Doctor 2nd entity (Phase S36)."""

from __future__ import annotations

from datetime import date

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.track_line import (
    TrackLine,
    build_admission_question_line,
    build_doctor_wait_line,
    compose_accordion_body,
    status_circle,
    verdict_opener,
    with_riding_question,
)
from apps.potential.features.potential_pipeline.render.verdict_plan_hint import (
    plan_hint_texts,
)
from apps.potential.features.potential_pipeline.render.weekday import (
    format_date_with_relative,
    format_day_month_short,
)
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.services.track_state.question_state import QuestionState
from apps.potential.services.track_state.verdict_plan import VerdictPlanState

_EMPTY_PLAN = VerdictPlanState()  # module singleton — B008-safe default
_NO_QUESTION = QuestionState()  # ditto
# fix-4 F2-67 — mirror of the doctor-1 line's set.
_CONVEYOR_SUCCESS: frozenset[str] = frozenset(
    {"approved", "preliminary_approved", "cure_first"}
)


def build_doctor_2nd_lines(
    state: Doctor2ndState,
    today: date,
    plan: VerdictPlanState = _EMPTY_PLAN,
    *,
    both_remaining: bool = False,
    question: QuestionState = _NO_QUESTION,
) -> list[TrackLine]:
    # Change 16 — the doctor-1 twin's read, same two-histories contract.
    owned = build_admission_question_line(question, ActionIcon.DOCTOR_2ND.value, today)
    if owned is not None:
        return [owned]

    if state.kind == TrackBStageKind.EMPTY:
        return []

    if (
        state.kind == TrackBStageKind.ACTIVE
        and state.awaiting_conclusion
        and state.sent_on is not None
    ):
        # ф4: the conveyor blue «ждём заключение» wait (SENT_TO_DOCTOR fold).
        wait = build_doctor_wait_line(state.sent_on, ActionIcon.DOCTOR_2ND.value, today)
        return [with_riding_question(wait, question)]

    if state.kind == TrackBStageKind.ACTIVE and state.scheduled_date is not None:
        circle = status_circle(state.scheduled_date, today)
        fmt = format_date_with_relative(
            ActionIcon.DOCTOR_2ND.value, state.scheduled_date, today, warn=True
        )
        # Reschedule reason quoted only after a reschedule (analyses pattern).
        return [
            TrackLine(
                sort_date=state.scheduled_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru if state.extension_count > 0 else "",
                full_uz=state.full_uz if state.extension_count > 0 else "",
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.closed_at or state.scheduled_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        # ф6 §4.2/§4.4-2: a conveyor close carries the plan. When BOTH doctors
        # still have remaining steps, the DOCTOR_2ND line shows the MERGED
        # plan of everyone's steps; else only its own. (Until fix-4 the merge
        # carried per-doctor labels; F2-08 retired them — the merge itself is
        # unchanged.) Legacy 'ok' bare.
        full_ru = full_uz = ""
        if state.verdict in _CONVEYOR_SUCCESS:
            steps = plan.remaining() if both_remaining else plan.remaining("doctor_2nd")
            full_ru, full_uz = plan_hint_texts(steps)
        # fix-4 F2-59 §2/§3: the brain's live summary opens the accordion.
        return [
            TrackLine(
                sort_date=d,
                text=f"🟢 {ActionIcon.DOCTOR_2ND.value} {fmt}",
                full_ru=compose_accordion_body(
                    state.composed_ru,
                    full_ru,
                    verdict_opener(state, plan, "doctor_2nd"),
                ),
                full_uz=compose_accordion_body(
                    state.composed_uz,
                    full_uz,
                    verdict_opener(state, plan, "doctor_2nd"),
                ),
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_NEGATIVE:
        d = state.closed_at or state.scheduled_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        # Change 16 item 6 — the doctor-1 twin's read, same contract.
        opener = verdict_opener(state, plan, "doctor_2nd")
        return [
            TrackLine(
                sort_date=d,
                text=f"🔴 {ActionIcon.DOCTOR_2ND.value} {fmt}",
                full_ru=compose_accordion_body(state.donor_full_ru, "", opener),
                full_uz=compose_accordion_body(state.donor_full_uz, "", opener),
            )
        ]

    return []
