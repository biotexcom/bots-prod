"""List exclusivity, priority group, determining track (pure functions)."""

from __future__ import annotations

from apps.potential.models.enums import PriorityGroup, TrackBStageKind, TrackStateKind
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.models.track_state import CokeState, DifTrackState, PeriodState
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionStateKind,
)


def is_a_active(period: PeriodState, coke: CokeState) -> bool:
    return period.kind == PeriodKind.WAITING or coke.kind == CokeKind.ACTIVE


def is_d_active(td: DifTrackState) -> bool:
    if td.flight_phase == "rescheduled" and td.flight_date is not None:
        return True
    return td.dif_phase == "rescheduled" and td.dif_date is not None


def is_d_flight(td: DifTrackState) -> bool:
    return td.flight_phase == "rescheduled" and td.flight_date is not None


def list_visible_tracks(row: CandidateRow) -> list[str]:
    visible: list[str] = []
    if is_a_active(row.period, row.coke):
        visible.append("A")
    if TrackBStageKind.ACTIVE in (
        row.analyses.kind,
        row.doctor_1st.kind,
        row.treatment.kind,
        row.doctor_2nd.kind,
    ) or _question_owns_a_line(row):
        # fix-5 T11: a question that owns a line IS track-B business, even when
        # no stage is active — otherwise the girl falls to 💤 and the thing
        # actually waiting on someone is invisible in the list.
        visible.append("B")
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        visible.append("C")
    if is_d_active(row.track_d):
        visible.append("D")
    return visible


def _question_owns_a_line(row: CandidateRow) -> bool:
    """An OPEN question that is not riding its host's accordion (fix-5 T11)."""
    q = row.question
    return q.kind is QuestionStateKind.OPEN and not q.host_active


def _group_for_track_b(row: CandidateRow) -> PriorityGroup:
    """Track B's rung — the four stages plus the question that competes with them.

    fix-5 (owner 2026-07-26 «всегда без исключений одно действие в списке»): an
    OPEN question is a REGULAR ladder action at the ASKED performer's rung, and
    the senior rung wins («если второй врач по иерархии старше — значит он»). It
    only competes when it OWNS a line: while it rides its host's accordion
    (История А, the action still open) the host stage already holds the rung.
    """
    question = row.question
    asks_own_a_line = _question_owns_a_line(row)
    if asks_own_a_line and question.performer is QuestionPerformer.DOCTOR_2ND:
        return PriorityGroup.DOCTOR_2ND
    if row.doctor_1st.kind == TrackBStageKind.ACTIVE:
        return PriorityGroup.DOCTOR_1ST
    if row.doctor_2nd.kind == TrackBStageKind.ACTIVE:
        return PriorityGroup.DOCTOR_2ND
    # T12: a lab question is the same KIND of action as analyses (owner), so it
    # ranks at the 🧪 rung — never with the doctors.
    if asks_own_a_line and question.performer is not QuestionPerformer.LAB:
        return PriorityGroup.DOCTOR_1ST
    if row.analyses.kind == TrackBStageKind.ACTIVE:
        return PriorityGroup.ANALYSES
    if asks_own_a_line:
        return PriorityGroup.ANALYSES
    if row.treatment.kind == TrackBStageKind.ACTIVE:
        return PriorityGroup.TREATMENT
    return PriorityGroup.IDLE


def group_for_track(row: CandidateRow, track_letter: str) -> PriorityGroup:
    if track_letter == "D":
        if is_d_flight(row.track_d):
            return PriorityGroup.FINAL
        return PriorityGroup.DIF
    if track_letter == "A":
        if row.coke.kind == CokeKind.ACTIVE:
            return PriorityGroup.COKE
        if row.period.kind == PeriodKind.WAITING:
            return PriorityGroup.WAITING_PERIOD
        return PriorityGroup.IDLE
    if track_letter == "B":
        return _group_for_track_b(row)
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return PriorityGroup.OTHER
    return PriorityGroup.IDLE


def compute_priority_group(row: CandidateRow) -> PriorityGroup:
    visible = list_visible_tracks(row)
    if visible:
        groups = [group_for_track(row, t) for t in visible]
        non_treatment = [g for g in groups if g != PriorityGroup.TREATMENT]
        if non_treatment:
            return min(non_treatment)
        return min(groups)
    if row.is_fresh_cycle:
        return PriorityGroup.NEW
    return PriorityGroup.IDLE
