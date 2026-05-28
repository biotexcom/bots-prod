"""compute_track_b -- pure event-sourcing fold for Track B (analyses + treatment).

The fold processes events chronologically (the order
`CandidateEventsRepository.get_for_contact` returns -- ORDER BY created_at, id)
and keeps only Track B events.

Rules (analyses-flow.md + main-card.md):
- Track B events:
    * ACTION_SCHEDULED with payload.kind == "analysis" -> opens a fresh analysis
      cycle (resets analysis chain); preserves active treatment state unless
      is_retake. is_retake flag preserved.
    * ACTION_SCHEDULED with payload.kind == "treatment" -> sets treatment
      stage kind to ACTIVE (final state.kind derived post-fold).
    * ACTION_SCHEDULED with payload.kind in {"doctor_1st", "doctor_2nd"} ->
      sets per-stage kind to ACTIVE (state.kind derived post-fold).
    * ACTION_EXTENDED referencing a Track B analysis event -> extension_count++.
    * ACTION_EXTENDED referencing a Track B treatment event ->
      treatment_extension_count++; treatment_description_ru/uz overwritten
      by latest extension.
    * ANALYSIS_SUBMITTED referencing the active appointment -> moves to submitted-
      awaiting-result phase.
    * ANALYSIS_RESULT (verdict in {ok, treatment_needed, rejected}):
        ok -> CLOSED_SUCCESS (surrogate_donor deferred to doctor_2nd scheduling).
        treatment_needed -> sets verdict; the next ACTION_SCHEDULED
          (kind=treatment) sets treatment stage kind to ACTIVE.
        rejected -> CLOSED_NEGATIVE, closed_reason_code='doctor_reject'.
    * ACTION_CANCELLED with reason_code in {no_show, not_treated} -> CLOSED_NEGATIVE.
    * ACTION_CANCELLED with reason_code=treatment_completed -> CLOSED_SUCCESS.
    * ANALYSIS_DONOR_RESULT -> resolves donor verdict (ok/rejected).
- During TREATMENT_ACTIVE, non-treatment events update per-stage kinds but
  do NOT overwrite the main state (preserves treatment context).
- Closed states stay until a new ACTION_SCHEDULED(kind=analysis) resets the cycle.

Event ordering: ANALYSIS_RESULT(treatment_needed) MUST arrive BEFORE
ACTION_SCHEDULED(kind=treatment) in the event stream (append_many preserves
list order; created_at ties broken by id, monotonic). The fold reads result
first, then opens TREATMENT_ACTIVE on the follow-up scheduled event.

Cycle reset: every fresh ACTION_SCHEDULED(kind=analysis) resets analysis
chain/counters but preserves active treatment state.

Timezone: caller MUST pass `business_today()` as `now` for the time-of-render
fields (overdue_days, days_since_submit). The fold blindly diff'es dates from
payload (TZ-naive ISO strings) against `now`.
"""

from __future__ import annotations

from collections.abc import Iterable
from copy import replace
from datetime import date
from typing import Any, Final

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import (
    EventType,
    ReasonCode,
    TrackBStageKind,
    TrackStateKind,
)
from potential.models.track_state import AnalysisTrackState

logger = structlog.get_logger(__name__)


def parse_iso_date(raw: str) -> date:
    """Tolerant parser for payload date strings.

    Accepts both pure date ISO ('2026-04-02') and full datetime ISO
    ('2026-04-02T00:00:00') because earlier versions of the analyses_picker
    handler stored the calendar's `datetime` return as `.isoformat()`
    without coercing to date — corrupt payloads are still in production DB.
    """
    return date.fromisoformat(raw.split("T", 1)[0])


_TRACK_B_SCHEDULED_KINDS: Final[frozenset[str]] = frozenset(
    {"analysis", "treatment", "doctor_1st", "doctor_2nd"},
)
_TRACK_B_CANCEL_REASONS: Final[frozenset[str]] = frozenset(
    {
        ReasonCode.NO_SHOW.value,
        ReasonCode.NOT_TREATED.value,
        ReasonCode.TREATMENT_COMPLETED.value,
    },
)


def _is_track_b(event: CandidateEvent) -> bool:
    """Return True if `event` is a Track B event worth folding.

    ACTION_EXTENDED events have no kind/reason_code -- they're included
    unconditionally and post-filtered inside the fold via chain membership.
    """
    p: dict[str, Any] = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") in _TRACK_B_SCHEDULED_KINDS
    if et == EventType.ACTION_CANCELLED:
        return p.get("reason_code") in _TRACK_B_CANCEL_REASONS
    if et == EventType.ANALYSIS_DONOR_RESULT:
        return True
    if et in (EventType.ANALYSIS_SUBMITTED, EventType.ANALYSIS_RESULT):
        return True
    # ACTION_EXTENDED -- chain-filtered inside the fold.
    return et == EventType.ACTION_EXTENDED


def compute_track_b(
    events: Iterable[CandidateEvent],
    *,
    now: date,
    program_type: str | None = None,
) -> AnalysisTrackState:
    track_events = [e for e in events if _is_track_b(e)]
    if not track_events:
        return AnalysisTrackState()

    state = AnalysisTrackState()
    analysis_chain_ids: set[int] = set()
    appointment_event_id: int | None = None
    submitted_event_id: int | None = None
    is_retake = False
    appointment_date: date | None = None
    extension_count = 0

    treatment_chain_ids: set[int] = set()
    treatment_event_id: int | None = None
    treatment_end_date: date | None = None
    treatment_description_ru = ""
    treatment_description_uz = ""
    treatment_full_ru = ""
    treatment_full_uz = ""
    treatment_extension_count = 0
    treatment_prev_close: str | None = None

    analysis_result_ok_event_id: int | None = None
    analysis_result_ok_date: date | None = None
    analysis_submitted_at: date | None = None
    analysis_appointment_date: date | None = None

    # Per-stage kinds: authoritative source for final state.kind (derived post-fold).
    _analyses_kind = TrackBStageKind.EMPTY
    _doctor_1st_kind = TrackBStageKind.EMPTY
    _doctor_1st_date: date | None = None
    _treatment_kind = TrackBStageKind.EMPTY
    _doctor_2nd_kind = TrackBStageKind.EMPTY
    doctor_2nd_event_id: int | None = None

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "analysis":
                appointment_event_id = ev.id
                analysis_chain_ids = {ev.id}
                submitted_event_id = None
                is_retake = bool(p.get("is_retake", False))
                appointment_date = parse_iso_date(str(p["appointment_date"]))
                extension_count = 0
                # S32: only reset analyses-chain state, NOT treatment/donor.
                analysis_result_ok_event_id = None
                analysis_result_ok_date = None
                doctor_2nd_event_id = None
                analysis_submitted_at = None
                _analyses_kind = TrackBStageKind.ACTIVE
                _doctor_1st_kind = TrackBStageKind.EMPTY
                if _treatment_kind != TrackBStageKind.ACTIVE or is_retake:
                    if is_retake and _treatment_kind == TrackBStageKind.ACTIVE:
                        _treatment_kind = TrackBStageKind.EMPTY
                    state = AnalysisTrackState(
                        substage="appointment",
                        appointment_date=appointment_date,
                        appointment_event_id=appointment_event_id,
                        is_retake=is_retake,
                        extension_count=0,
                        prev_close_reason="retake" if is_retake else None,
                    )
            elif kind == "doctor_1st" or kind == "doctor_2nd":
                analysis_chain_ids.add(ev.id)
                if kind == "doctor_1st":
                    raw = p.get("scheduled_date")
                    _doctor_1st_date = parse_iso_date(str(raw)) if raw else None
                    _no_active_before = TrackBStageKind.ACTIVE not in (
                        _analyses_kind,
                        _doctor_1st_kind,
                        _treatment_kind,
                        _doctor_2nd_kind,
                    )
                    _doctor_1st_kind = TrackBStageKind.ACTIVE
                    if _no_active_before:
                        state = AnalysisTrackState(
                            substage="doctor_1st_waiting",
                            doctor_1st_date=_doctor_1st_date,
                            prev_close_reason=state.prev_close_reason,
                        )
                elif kind == "doctor_2nd":
                    raw_d2 = p.get("scheduled_date")
                    _doctor_2nd_kind = TrackBStageKind.ACTIVE
                    doctor_2nd_event_id = ev.id
                    if _treatment_kind != TrackBStageKind.ACTIVE:
                        state = AnalysisTrackState(
                            substage="donor_2nd_waiting",
                            appointment_date=analysis_appointment_date
                            or appointment_date,
                            donor_verdict_at=parse_iso_date(str(raw_d2))
                            if raw_d2
                            else None,
                            verdict="ok",
                            submitted_at=analysis_submitted_at,
                            analysis_result_event_id=analysis_result_ok_event_id,
                        )
            elif kind == "treatment":
                treatment_event_id = ev.id
                treatment_chain_ids = {ev.id}
                treatment_end_date = parse_iso_date(str(p["end_date"]))
                treatment_description_ru = str(
                    p.get("full_ru", "") or p.get("short_ru", ""),
                )
                treatment_description_uz = str(
                    p.get("full_uz", "") or p.get("short_uz", ""),
                )
                treatment_full_ru = str(p.get("full_ru", ""))
                treatment_full_uz = str(p.get("full_uz", ""))
                treatment_extension_count = 0
                _treatment_kind = TrackBStageKind.ACTIVE
                # S32: treatment_needed verdict closes doctor_1st with success.
                if state.verdict == "treatment_needed":
                    _doctor_1st_kind = TrackBStageKind.CLOSED_SUCCESS
                state = AnalysisTrackState(
                    appointment_date=appointment_date,
                    appointment_event_id=appointment_event_id,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=0,
                    full_ru=treatment_full_ru,
                    full_uz=treatment_full_uz,
                    substage=None,
                    prev_close_reason=treatment_prev_close,
                )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in analysis_chain_ids and appointment_date is not None:
                extension_count += 1
                analysis_chain_ids.add(ev.id)
                appointment_date = parse_iso_date(str(p["new_appointment_date"]))
                if _treatment_kind != TrackBStageKind.ACTIVE:
                    state = AnalysisTrackState(
                        substage=(
                            "doctor_1st_waiting"
                            if state.submitted_at is not None
                            else "appointment"
                        ),
                        appointment_date=appointment_date,
                        appointment_event_id=appointment_event_id,
                        is_retake=is_retake,
                        extension_count=extension_count,
                        submitted_at=state.submitted_at,
                        submitted_event_id=submitted_event_id,
                        full_ru=str(p.get("full_ru", "")),
                        full_uz=str(p.get("full_uz", "")),
                        prev_close_reason=state.prev_close_reason,
                    )
            elif prev in treatment_chain_ids and treatment_end_date is not None:
                treatment_extension_count += 1
                treatment_chain_ids.add(ev.id)
                treatment_end_date = parse_iso_date(str(p["new_end_date"]))
                added_full_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
                added_full_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
                if added_full_ru:
                    treatment_description_ru = added_full_ru
                    treatment_full_ru = added_full_ru
                if added_full_uz:
                    treatment_description_uz = added_full_uz
                    treatment_full_uz = added_full_uz
                state = AnalysisTrackState(
                    substage=None,
                    appointment_date=appointment_date,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=treatment_extension_count,
                    full_ru=treatment_full_ru,
                    full_uz=treatment_full_uz,
                    prev_close_reason=treatment_prev_close,
                )
            # ACTION_EXTENDED outside both chains -> silently ignored (Track A event).

        elif et == EventType.ANALYSIS_SUBMITTED:
            prev = p.get("previous_event_id")
            if prev in analysis_chain_ids:
                submitted_event_id = ev.id
                analysis_chain_ids.add(ev.id)
                submitted_at = parse_iso_date(str(p["submitted_at"]))
                raw_result_date = p.get("result_date")
                result_date = (
                    parse_iso_date(str(raw_result_date)) if raw_result_date else None
                )
                _analyses_kind = TrackBStageKind.CLOSED_SUCCESS
                if _treatment_kind != TrackBStageKind.ACTIVE:
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_SUCCESS,
                        substage="appointment",
                        appointment_date=appointment_date,
                        appointment_event_id=appointment_event_id,
                        is_retake=is_retake,
                        extension_count=extension_count,
                        submitted_at=submitted_at,
                        submitted_event_id=submitted_event_id,
                        result_date=result_date,
                        full_ru=state.full_ru,
                        full_uz=state.full_uz,
                        prev_close_reason=state.prev_close_reason,
                        closed_at=submitted_at,
                        closed_event_id=ev.id,
                    )

        elif et == EventType.ANALYSIS_RESULT:
            prev = p.get("previous_event_id")
            if prev not in analysis_chain_ids:
                continue
            verdict = p.get("verdict")
            closed_at = ev.created_at.date()
            doctor_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
            doctor_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
            doctor_full_ru = str(p.get("full_ru", ""))
            doctor_full_uz = str(p.get("full_uz", ""))
            if verdict == "ok":
                _doctor_1st_kind = TrackBStageKind.CLOSED_SUCCESS
                if _treatment_kind == TrackBStageKind.ACTIVE:
                    pass
                elif program_type == "surrogate_donor":
                    analysis_result_ok_event_id = ev.id
                    analysis_result_ok_date = closed_at
                    analysis_submitted_at = state.submitted_at
                    analysis_appointment_date = appointment_date
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_SUCCESS,
                        substage="doctor_1st",
                        appointment_date=appointment_date,
                        closed_at=closed_at,
                        verdict="ok",
                        submitted_at=state.submitted_at,
                        analysis_result_event_id=ev.id,
                    )
                else:
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_SUCCESS,
                        substage="doctor_1st",
                        appointment_date=appointment_date,
                        closed_at=closed_at,
                        verdict="ok",
                        submitted_at=state.submitted_at,
                        closed_event_id=ev.id,
                    )
                analysis_chain_ids = set()
                appointment_event_id = None
                submitted_event_id = None
                appointment_date = None
                extension_count = 0
            elif verdict == "rejected":
                _doctor_1st_kind = TrackBStageKind.CLOSED_NEGATIVE
                if _treatment_kind != TrackBStageKind.ACTIVE:
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_NEGATIVE,
                        substage="doctor_1st",
                        appointment_date=appointment_date,
                        closed_at=closed_at,
                        verdict="rejected",
                        closed_reason_code=ReasonCode.DOCTOR_REJECT.value,
                        closed_reason_ru=doctor_ru,
                        closed_reason_uz=doctor_uz,
                        full_ru=doctor_full_ru,
                        full_uz=doctor_full_uz,
                        closed_event_id=ev.id,
                    )
                analysis_chain_ids = set()
                appointment_event_id = None
                submitted_event_id = None
                appointment_date = None
                extension_count = 0
            elif verdict == "treatment_needed":
                # Stays ANALYSIS_ACTIVE; the next ACTION_SCHEDULED(kind=treatment)
                # installs TREATMENT_ACTIVE in the same transaction.
                state = replace(state, verdict="treatment_needed")

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            reason_ru = str(p.get("full_ru", "") or p.get("short_ru", ""))
            reason_uz = str(p.get("full_uz", "") or p.get("short_uz", ""))
            cancel_full_ru = str(p.get("full_ru", ""))
            cancel_full_uz = str(p.get("full_uz", ""))
            if rc == ReasonCode.NO_SHOW.value and appointment_event_id is not None:
                _analyses_kind = TrackBStageKind.CLOSED_NEGATIVE
                if _treatment_kind != TrackBStageKind.ACTIVE:
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_NEGATIVE,
                        substage="appointment",
                        closed_at=ev.created_at.date(),
                        closed_reason_code=rc,
                        closed_reason_ru=reason_ru,
                        closed_reason_uz=reason_uz,
                        appointment_date=appointment_date,
                        is_retake=is_retake,
                        full_ru=cancel_full_ru,
                        full_uz=cancel_full_uz,
                        closed_event_id=ev.id,
                    )
                analysis_chain_ids = set()
                appointment_event_id = None
                submitted_event_id = None
                extension_count = 0
            elif rc == ReasonCode.NOT_TREATED.value and treatment_event_id is not None:
                treatment_prev_close = ReasonCode.NOT_TREATED.value
                _treatment_kind = TrackBStageKind.CLOSED_NEGATIVE
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    substage="treatment",
                    appointment_date=appointment_date,
                    closed_at=ev.created_at.date(),
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    treatment_end_date=treatment_end_date,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    full_ru=cancel_full_ru,
                    full_uz=cancel_full_uz,
                    closed_event_id=ev.id,
                )
                treatment_chain_ids = set()
                treatment_event_id = None
            elif (
                rc == ReasonCode.TREATMENT_COMPLETED.value
                and treatment_event_id is not None
            ):
                treatment_prev_close = ReasonCode.TREATMENT_COMPLETED.value
                _treatment_kind = TrackBStageKind.CLOSED_SUCCESS
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_SUCCESS,
                    substage="treatment_closed",
                    appointment_date=appointment_date,
                    closed_at=ev.created_at.date(),
                    treatment_end_date=treatment_end_date,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    full_ru=cancel_full_ru,
                    full_uz=cancel_full_uz,
                    closed_event_id=ev.id,
                )
                treatment_chain_ids = set()
                treatment_event_id = None

        elif et == EventType.ANALYSIS_DONOR_RESULT:
            prev = p.get("previous_event_id")
            if prev != analysis_result_ok_event_id and prev != doctor_2nd_event_id:
                continue
            donor_verdict = p.get("verdict")
            donor_closed_at = ev.created_at.date()
            if donor_verdict == "ok":
                _doctor_2nd_kind = TrackBStageKind.CLOSED_SUCCESS
                if _treatment_kind != TrackBStageKind.ACTIVE:
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_SUCCESS,
                        substage="doctor_2nd",
                        appointment_date=analysis_appointment_date,
                        closed_at=donor_closed_at,
                        verdict="ok",
                        submitted_at=analysis_submitted_at,
                        donor_verdict_at=analysis_result_ok_date,
                        closed_event_id=ev.id,
                    )
            elif donor_verdict == "rejected":
                _doctor_2nd_kind = TrackBStageKind.CLOSED_NEGATIVE
                if _treatment_kind != TrackBStageKind.ACTIVE:
                    state = AnalysisTrackState(
                        kind=TrackStateKind.CLOSED_SUCCESS,
                        substage="doctor_2nd",
                        appointment_date=analysis_appointment_date,
                        closed_at=donor_closed_at,
                        verdict="rejected",
                        submitted_at=analysis_submitted_at,
                        donor_verdict_at=analysis_result_ok_date,
                        donor_full_ru=str(p.get("full_ru", "")),
                        donor_full_uz=str(p.get("full_uz", "")),
                        closed_event_id=ev.id,
                    )
            else:
                logger.warning(
                    "unknown_donor_verdict_ignored",
                    event_id=ev.id,
                    verdict=donor_verdict,
                )
                continue
            analysis_result_ok_event_id = None
            analysis_result_ok_date = None
            doctor_2nd_event_id = None

    # Post-fold: fill overdue_days / days_since_submit for active kinds.
    if (
        _treatment_kind == TrackBStageKind.ACTIVE
        and state.treatment_end_date is not None
    ):
        overdue = max(0, (now - state.treatment_end_date).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)
    elif (
        _analyses_kind == TrackBStageKind.ACTIVE
        or _doctor_1st_kind == TrackBStageKind.ACTIVE
    ):
        if state.submitted_at is not None:
            days = max(0, (now - state.submitted_at).days)
            if days != state.days_since_submit:
                state = replace(state, days_since_submit=days)
        elif state.appointment_date is not None:
            overdue = max(0, (now - state.appointment_date).days)
            if overdue != state.overdue_days:
                state = replace(state, overdue_days=overdue)

    if _treatment_kind == TrackBStageKind.ACTIVE:
        _derived_kind = TrackStateKind.TREATMENT_ACTIVE
    elif _doctor_2nd_kind == TrackBStageKind.ACTIVE:
        _derived_kind = TrackStateKind.WAITING_DONOR_VERDICT
    elif (
        _analyses_kind == TrackBStageKind.ACTIVE
        or _doctor_1st_kind == TrackBStageKind.ACTIVE
    ):
        _derived_kind = TrackStateKind.ANALYSIS_ACTIVE
    else:
        _derived_kind = state.kind

    state = replace(
        state,
        kind=_derived_kind,
        analyses_kind=_analyses_kind,
        doctor_1st_kind=_doctor_1st_kind,
        doctor_1st_date=_doctor_1st_date,
        treatment_kind=_treatment_kind,
        doctor_2nd_kind=_doctor_2nd_kind,
    )

    return state
