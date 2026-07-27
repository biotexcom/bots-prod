"""Idle list line: '💤 {status} {domain_icon} {date}' + expandable."""

from __future__ import annotations

from datetime import date
from typing import Final, NamedTuple

from apps.potential.common.constants import COKE_COURSE_DAYS
from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.weekday import (
    format_day_month_short,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    question_answer_full,
)
from apps.potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
from apps.potential.models.enums import ReasonCode, TrackBStageKind, TrackStateKind
from apps.potential.models.list_page import CandidateRow
from apps.potential.models.period_enums import CokeKind, PeriodKind
from apps.potential.services.track_state.question_state import (
    QuestionPerformer,
    QuestionStateKind,
)
from libs.core.i18n import _t

_CLOSED: Final[frozenset[TrackStateKind]] = frozenset(
    {TrackStateKind.CLOSED_SUCCESS, TrackStateKind.CLOSED_NEGATIVE}
)
_CLOSED_B: Final[tuple[TrackBStageKind, ...]] = (
    TrackBStageKind.CLOSED_SUCCESS,
    TrackBStageKind.CLOSED_NEGATIVE,
)


def _bkind(k: TrackBStageKind) -> TrackStateKind:
    return (
        TrackStateKind.CLOSED_SUCCESS
        if k == TrackBStageKind.CLOSED_SUCCESS
        else TrackStateKind.CLOSED_NEGATIVE
    )


class _IdleCandidate(NamedTuple):
    close_date: date
    event_id: int
    kind: TrackStateKind
    domain_icon: str
    full_ru: str
    full_uz: str
    # 1d C9: filled ONLY by the analyses arm — the lab's bare-fact auto-close
    # (`lab_no_show`) is the one idle exception rendered 🔴 instead of ❌.
    reason_code: str | None = None


def build_idle_line(row: CandidateRow, today: date) -> tuple[str, str]:  # noqa: C901, PLR0912, PLR0915
    candidates: list[_IdleCandidate] = []
    ck = row.coke
    pk = row.period
    if ck.kind == CokeKind.FINISHED and ck.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                ck.closed_at,
                ck.closed_event_id,
                TrackStateKind.CLOSED_SUCCESS,
                ActionIcon.COKE.value,
                ck.closed_reason_ru or ck.full_ru,
                ck.closed_reason_uz or ck.full_uz,
            )
        )
    elif ck.kind == CokeKind.STOPPED and ck.closed_at is not None:
        if ck.closed_auto_trigger == "dif_injected":
            reason = CokeStopTemplates.auto_stop_reason("dif_injected")
            candidates.append(
                _IdleCandidate(
                    ck.closed_at,
                    ck.closed_event_id,
                    TrackStateKind.CLOSED_SUCCESS,
                    ActionIcon.COKE.value,
                    reason,
                    reason,
                )
            )
        else:
            candidates.append(
                _IdleCandidate(
                    ck.closed_at,
                    ck.closed_event_id,
                    TrackStateKind.CLOSED_NEGATIVE,
                    ActionIcon.COKE.value,
                    ck.closed_reason_ru or ck.full_ru,
                    ck.closed_reason_uz or ck.full_uz,
                )
            )
    if pk.kind == PeriodKind.STARTED and pk.period_date is not None:
        candidates.append(
            _IdleCandidate(
                pk.period_date,
                pk.closed_event_id,
                TrackStateKind.CLOSED_SUCCESS,
                ActionIcon.PERIOD.value,
                pk.closed_reason_ru or pk.full_ru,
                pk.closed_reason_uz or pk.full_uz,
            )
        )
    elif pk.kind == PeriodKind.CANCELLED and pk.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                pk.closed_at,
                pk.closed_event_id,
                TrackStateKind.CLOSED_NEGATIVE,
                ActionIcon.PERIOD.value,
                pk.closed_reason_ru or pk.full_ru,
                pk.closed_reason_uz or pk.full_uz,
            )
        )
    # Track-B stages feed their CLOSING event id (Bug 5) so the (close_date,
    # event_id) tie-break below is uniform with coke/period/other/dif — a same-day
    # double-close then honestly resolves to "last actually-closed wins".
    a = row.analyses
    if a.kind in _CLOSED_B and a.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                a.closed_at,
                a.closed_event_id,
                _bkind(a.kind),
                ActionIcon.ANALYSES.value,
                a.full_ru,
                a.full_uz,
                reason_code=a.closed_reason_code,
            )
        )
    t = row.treatment
    if t.kind in _CLOSED_B and t.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                t.closed_at,
                t.closed_event_id,
                _bkind(t.kind),
                ActionIcon.TREATMENT.value,
                t.full_ru,
                t.full_uz,
            )
        )
    d1 = row.doctor_1st
    if d1.kind in _CLOSED_B and d1.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                d1.closed_at,
                d1.closed_event_id,
                _bkind(d1.kind),
                ActionIcon.DOCTOR_1ST.value,
                d1.full_ru,
                d1.full_uz,
            )
        )
    d2 = row.doctor_2nd
    if d2.kind in _CLOSED_B and d2.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                d2.closed_at,
                d2.closed_event_id,
                _bkind(d2.kind),
                ActionIcon.DOCTOR_2ND.value,
                d2.donor_full_ru or "",
                d2.donor_full_uz or "",
            )
        )
    if row.track_c.kind in _CLOSED and row.track_c.closed_at is not None:
        candidates.append(
            _IdleCandidate(
                row.track_c.closed_at,
                row.track_c.closed_event_id,
                row.track_c.kind,
                ActionIcon.OTHER.value,
                row.track_c.description_ru,
                row.track_c.description_uz,
            )
        )
    td = row.track_d
    if td.dif_phase in ("injected", "skipped") and td.dif_date is not None:
        dif_kind = (
            TrackStateKind.CLOSED_SUCCESS
            if td.dif_phase == "injected"
            else TrackStateKind.CLOSED_NEGATIVE
        )
        candidates.append(
            _IdleCandidate(
                td.dif_date,
                td.dif_event_id,
                dif_kind,
                ActionIcon.DIF.value,
                td.dif_full_ru,
                td.dif_full_uz,
            )
        )
    if td.flight_phase == "not_flown" and td.flight_date is not None:
        candidates.append(
            _IdleCandidate(
                td.flight_date,
                td.flight_event_id,
                TrackStateKind.CLOSED_NEGATIVE,
                ActionIcon.FLIGHT.value,
                td.flight_full_ru,
                td.flight_full_uz,
            )
        )
    # f9 §4.10: a CLOSED question joins the 💤 candidates; the existing rule
    # renders a deny 🔴 (not ❌), so no new idle rules. Post-work fix: the icon
    # follows the PERFORMER (question_line.py's T12 rule) — before T12 every
    # closed question was a doctor's, and the hardcoded doctor icon survived
    # into the lab era unnoticed.
    q = row.question
    if (
        q.kind in (QuestionStateKind.ALLOWED, QuestionStateKind.DENIED)
        and q.close_date is not None
    ):
        q_full_ru, q_full_uz = question_answer_full(
            question_ru=q.question_ru,
            question_uz=q.question_uz,
            answer_ru=q.answer_ru,
            answer_uz=q.answer_uz,
            clinician_kind=q.clinician_kind,
        )
        candidates.append(
            _IdleCandidate(
                q.close_date,
                q.ask_event_id,
                TrackStateKind.CLOSED_SUCCESS
                if q.kind is QuestionStateKind.ALLOWED
                else TrackStateKind.CLOSED_NEGATIVE,
                ActionIcon.ANALYSES.value
                if q.performer is QuestionPerformer.LAB
                else ActionIcon.DOCTOR_1ST.value,
                q_full_ru,
                q_full_uz,
            )
        )
    if not candidates:
        return _t(ru="💤", uz="💤"), ""
    candidates.sort(key=lambda c: (c.close_date, c.event_id), reverse=True)
    winner = candidates[0]
    if winner.kind == TrackStateKind.CLOSED_SUCCESS:
        status_icon = "✅"
    elif winner.domain_icon in (
        ActionIcon.DOCTOR_1ST.value,
        ActionIcon.DOCTOR_2ND.value,
    ):
        status_icon = "🔴"
    elif (
        winner.domain_icon == ActionIcon.ANALYSES.value
        and winner.reason_code == ReasonCode.LAB_NO_SHOW.value
    ):
        # C9: the lab's bare-fact auto-close — 🔴 until the manager's
        # reasoned close supersedes it to the standard ❌.
        status_icon = "🔴"
    else:
        status_icon = "❌"
    day_month = format_day_month_short(winner.close_date, today=today)
    line = f"💤 {status_icon} {winner.domain_icon} {day_month}"
    if winner.domain_icon == ActionIcon.COKE.value:
        _coke_total = COKE_COURSE_DAYS * (1 + row.coke.extension_count)
        line = f"{line} {row.coke.coke_total_days}/{_coke_total}"
    full_text = format_full_text_block(full_ru=winner.full_ru, full_uz=winner.full_uz)
    return line, full_text
