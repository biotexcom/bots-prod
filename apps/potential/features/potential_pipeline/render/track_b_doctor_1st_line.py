"""Render lines for the Doctor 1st entity (Phase S36).

Doctor line visibility rule: the doctor line hides ONLY when ALL THREE
conditions are true:
1. doctor_1st.kind == CLOSED_SUCCESS
2. treatment.kind == ACTIVE
3. doctor verdict was treatment_needed (not ok)
"""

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
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.enums import TrackBStageKind
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.track_state.question_state import QuestionState
from apps.potential.services.track_state.verdict_plan import VerdictPlanState

# fix-4 F2-67: every non-reject kind — a preliminary approval carries the
# analyses steps that say what she must still bring, so its hint must render.
_CONVEYOR_SUCCESS: frozenset[str] = frozenset(
    {"approved", "preliminary_approved", "cure_first"}
)
# Module-level immutable defaults (B008: no dataclass call in an arg default).
_EMPTY_PLAN: VerdictPlanState = VerdictPlanState()
_NO_QUESTION: QuestionState = QuestionState()


def _closed_success_lines(
    state: Doctor1stState,
    treatment: TreatmentState,
    today: date,
    plan: VerdictPlanState,
    *,
    both_remaining: bool,
) -> list[TrackLine]:
    """The 🟢 close — extracted verbatim so the dispatcher stays under the
    complexity cap once the admission question joined it (change 16)."""
    if treatment.kind == TrackBStageKind.ACTIVE and state.verdict == "treatment_needed":
        return []
    d = state.closed_at or state.scheduled_date
    if d is None:
        return []
    fmt = format_day_month_short(d, today=today)
    # ф6 §4.2: a conveyor close (approved/cure_first) carries THIS doctor's
    # remaining plan in the expandable; legacy ok/treatment_needed stay bare.
    # When BOTH doctors have remaining steps the MERGED plan rides the
    # DOCTOR_2ND line instead (§4.4-2) — suppress it here so a doctor-1 step
    # is never printed twice. (Until fix-4 the merged copy carried per-doctor
    # labels; F2-08 retired them — the merge itself is unchanged.)
    full_ru = full_uz = ""
    if state.verdict in _CONVEYOR_SUCCESS and not both_remaining:
        full_ru, full_uz = plan_hint_texts(plan.remaining("doctor_1st"))
    # fix-4 F2-59 §2/§3: the brain's live summary opens the accordion.
    opener = verdict_opener(state, plan, "doctor_1st")
    return [
        TrackLine(
            sort_date=d,
            text=f"🟢 {ActionIcon.DOCTOR_1ST.value} {fmt}",
            full_ru=compose_accordion_body(state.composed_ru, full_ru, opener),
            full_uz=compose_accordion_body(state.composed_uz, full_uz, opener),
        )
    ]


def build_doctor_1st_lines(
    state: Doctor1stState,
    treatment: TreatmentState,
    today: date,
    plan: VerdictPlanState = _EMPTY_PLAN,
    *,
    both_remaining: bool = False,
    question: QuestionState = _NO_QUESTION,
) -> list[TrackLine]:
    # Change 16: an admission question asked AFTER his action closed (or with no
    # action at all) is a NEW action and owns the line — the shipped two-histories
    # contract. While his action is open it rides that action's accordion instead.
    owned = build_admission_question_line(question, ActionIcon.DOCTOR_1ST.value, today)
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
        wait = build_doctor_wait_line(state.sent_on, ActionIcon.DOCTOR_1ST.value, today)
        return [with_riding_question(wait, question)]

    if state.kind == TrackBStageKind.ACTIVE and state.scheduled_date is not None:
        circle = status_circle(state.scheduled_date, today)
        fmt = format_date_with_relative(
            ActionIcon.DOCTOR_1ST.value, state.scheduled_date, today, warn=True
        )
        # F2-33: the accordion follows IMPORTANCE, not a reschedule counter —
        # the words are stored either way, only worth-showing decides display.
        return [
            TrackLine(
                sort_date=state.scheduled_date,
                text=f"{circle} {fmt}",
                full_ru=state.full_ru if state.reason_important else "",
                full_uz=state.full_uz if state.reason_important else "",
            )
        ]

    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        return _closed_success_lines(
            state, treatment, today, plan, both_remaining=both_remaining
        )

    if state.kind == TrackBStageKind.CLOSED_NEGATIVE:
        d = state.closed_at or state.scheduled_date
        if d is None:
            return []
        fmt = format_day_month_short(d, today=today)
        # Change 16 item 6: the rejection opens with its BOLD label like every
        # other outcome — this branch used to bypass `verdict_opener` entirely,
        # so «Не подходит» lived in the enum and reached no screen.
        opener = verdict_opener(state, plan, "doctor_1st")
        return [
            TrackLine(
                sort_date=d,
                text=f"🔴 {ActionIcon.DOCTOR_1ST.value} {fmt}",
                full_ru=compose_accordion_body(state.full_ru, "", opener),
                full_uz=compose_accordion_body(state.full_uz, "", opener),
            )
        ]

    return []
