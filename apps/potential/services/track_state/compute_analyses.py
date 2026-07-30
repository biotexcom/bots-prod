"""compute_analyses — pure event-sourcing fold for the 🧪 Analyses entity (Phase S36).

Processes only analysis-related events: ACTION_SCHEDULED(kind=analysis),
ACTION_EXTENDED on the analysis chain, ANALYSIS_SUBMITTED, ACTION_CANCELLED(no_show).
Returns AnalysesState (one of the four per-stage Track B boxes).

Key differences from the former monolithic Track B fold:
- ANALYSIS_SUBMITTED → CLOSED_SUCCESS (no auto-transition to doctor).
- Reschedule: full_ru/full_uz OVERWRITTEN each time (not accumulated).
- Ignores treatment, verdict, and donor events entirely.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from typing import Any

import structlog

from apps.potential.models.analyses_state import AnalysesState, Deviation
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType, ReasonCode, TrackBStageKind
from apps.potential.services.track_state.analysis import EventChain, parse_iso_date
from apps.potential.services.track_state.reason_flags import (
    reason_is_important,
)

logger = structlog.get_logger(__name__)


def _parse_deviations(raw: object) -> tuple[Deviation, ...]:
    """Tolerant payload parse (C22): a malformed entry is SKIPPED with a
    warning — the render must never crash the card on one bad row."""
    if not isinstance(raw, list):
        if raw is not None:
            logger.warning("deviation_payload_malformed", raw_type=type(raw).__name__)
        return ()
    parsed: list[Deviation] = []
    for entry in raw:
        try:
            if str(entry.get("kind", "numeric")) == "finding":
                # ф3 §4.4: a УЗИ finding needs only panel_item + label + text.
                parsed.append(
                    Deviation(
                        panel_item=str(entry["panel_item"]),
                        name="",
                        value="",
                        unit="",
                        reference="",
                        flag=None,
                        kind="finding",
                        label=str(entry["label"]),
                        finding_text=str(entry["finding_text"]),
                    )
                )
                continue
            flag = str(entry["flag"])
            if flag not in ("above", "below"):
                raise ValueError(flag)
            parsed.append(
                Deviation(
                    panel_item=str(entry["panel_item"]),
                    name=str(entry["name"]),
                    value=str(entry["value"]),
                    unit=str(entry["unit"]),
                    reference=str(entry["reference"]),
                    flag=flag,  # type: ignore[arg-type]  # validated above
                )
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            # ф4 carry-forward 1: a malformed FINDING entry is loud (ERROR → error
            # topic) — a УЗИ finding the doctor must see cannot silently vanish; a
            # malformed numeric row stays a WARNING (the render still won't crash).
            claimed_finding = isinstance(entry, dict) and entry.get("kind") == "finding"
            if claimed_finding:
                logger.error("deviation_payload_malformed", entry=str(entry))
            else:
                logger.warning("deviation_payload_malformed", entry=str(entry))
    return tuple(parsed)


def _send_id_matches(state: AnalysesState, payload: dict[str, Any]) -> bool:
    """§D-4.2 send_id anchoring: a lab milestone lands ONLY on the ACTIVE
    stage of the SAME send — a stale poller replay never mutates a new round."""
    return (
        state.kind is TrackBStageKind.ACTIVE
        and state.send_id is not None
        and payload.get("send_id") == state.send_id
    )


def _lab_milestone_date(
    state: AnalysesState, ev: CandidateEvent, key: str
) -> date | None:
    """Guard shared by every lab milestone (§D-4.2). Returns the parsed date,
    or None when the event is a stale-send replay OR its date payload is
    malformed — the caller `continue`s on None either way. Emits the SAME two
    log events (stale → debug, malformed → warning) the inline guards did."""
    if not _send_id_matches(state, ev.payload):
        logger.debug("lab_event_stale_send", event_id=ev.id, contact_id=ev.contact_id)
        return None
    try:
        return parse_iso_date(str(ev.payload[key]))
    except (KeyError, ValueError):
        logger.warning(
            "lab_event_payload_malformed", event_id=ev.id, contact_id=ev.contact_id
        )
        return None


def compute_analyses(  # noqa: C901, PLR0912, PLR0915
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> AnalysesState:
    state = AnalysesState()
    chain = EventChain()
    appointment_event_id: int | None = None

    for ev in events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "analysis":
            appointment_event_id = ev.id
            chain.start(ev.id)
            state = AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=parse_iso_date(str(p["appointment_date"])),
                appointment_event_id=ev.id,
                is_retake=bool(p.get("is_retake", False)),
            )
            logger.debug("analyses_scheduled", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.SENT_TO_LAB:
            # 1c §4.6 (plan C17): the brain's lab dispatch activates the stage
            # exactly like ACTION_SCHEDULED(kind=analysis) — same chain anchor,
            # so the transitional 🟢/📅/❌ flows keep chaining untouched. Plus
            # the brain-composed full_ru/full_uz for the sub-card accordion.
            appointment_event_id = ev.id
            chain.start(ev.id)
            state = AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=parse_iso_date(str(p["appointment_date"])),
                appointment_event_id=ev.id,
                is_retake=bool(p.get("is_retake", False)),
                full_ru=str(p.get("full_ru", "")),
                reason_important=reason_is_important(p),
                full_uz=str(p.get("full_uz", "")),
                # 1d §D-4.2: the lab-milestone anchor — receive events land
                # only on the ACTIVE stage of the SAME send.
                send_id=int(p["send_id"]) if p.get("send_id") is not None else None,
            )
            logger.debug(
                "analyses_sent_to_lab", event_id=ev.id, contact_id=ev.contact_id
            )

        elif et == EventType.LAB_CAME:
            came_on = _lab_milestone_date(state, ev, "came_on")
            if came_on is None:
                continue
            state = replace(state, came_on=came_on)
            logger.debug("analyses_lab_came", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.ANALYSES_COLLECTED:
            collected_on = _lab_milestone_date(state, ev, "collected_on")
            if collected_on is None:
                continue
            chain.reset()
            appointment_event_id = None
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_SUCCESS,
                appointment_date=state.appointment_date,
                extension_count=state.extension_count,
                is_retake=state.is_retake,
                submitted_at=collected_on,
                closed_at=collected_on,
                full_ru=state.full_ru,
                full_uz=state.full_uz,
                closed_event_id=ev.id,
                # send_id KEPT on the closed state (owner re-check ②): the
                # clean-panel render arm keys on it to tell a lab-collected
                # close from a legacy manual ANALYSIS_SUBMITTED one.
                send_id=state.send_id,
                came_on=state.came_on,
                deviations=_parse_deviations(p.get("deviations")),
            )
            logger.debug("analyses_collected", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.LAB_NO_SHOW:
            on_date = _lab_milestone_date(state, ev, "on_date")
            if on_date is None:
                continue
            chain.reset()
            appointment_event_id = None
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                appointment_date=state.appointment_date,
                is_retake=state.is_retake,
                closed_at=on_date,
                closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
                # The lab knows no reason — full_* stay EMPTY; the render
                # supplies the bare-fact line (§D-4.2, LOCKED «auto-close»).
                closed_event_id=ev.id,
                send_id=state.send_id,
                came_on=state.came_on,
            )
            logger.debug(
                "analyses_lab_no_show", event_id=ev.id, contact_id=ev.contact_id
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            chain.extend(ev.id)
            state = AnalysesState(
                kind=TrackBStageKind.ACTIVE,
                appointment_date=parse_iso_date(str(p["new_appointment_date"])),
                # Advance the live appointment anchor to the newest event (same
                # convention as compute_doctor_1st/2nd). Dropping it (model
                # default None) left the stage ACTIVE but made the next
                # 🟢/❌/📅 click read appointment_event_id is None and silently
                # no-op once an appointment was rescheduled (prod bug 2026-06-19).
                appointment_event_id=ev.id,
                is_retake=state.is_retake,
                extension_count=state.extension_count + 1,
                full_ru=str(p.get("full_ru", "")),
                reason_important=reason_is_important(p),
                full_uz=str(p.get("full_uz", "")),
            )

        elif et == EventType.ANALYSIS_SUBMITTED:
            prev = p.get("previous_event_id")
            if not chain.accepts(prev):
                continue
            chain.reset()
            appointment_event_id = None
            submitted_at = parse_iso_date(str(p["submitted_at"]))
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_SUCCESS,
                appointment_date=state.appointment_date,
                extension_count=state.extension_count,
                is_retake=state.is_retake,
                submitted_at=submitted_at,
                closed_at=submitted_at,
                full_ru=state.full_ru,
                full_uz=state.full_uz,
                closed_event_id=ev.id,
            )
            logger.debug("analyses_submitted", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc != ReasonCode.NO_SHOW.value:
                continue
            if (
                state.kind is TrackBStageKind.CLOSED_NEGATIVE
                and state.closed_reason_code == ReasonCode.LAB_NO_SHOW.value
                and state.send_id is not None
                and p.get("supersedes_send_id") == state.send_id
            ):
                # 1d §D-4.2: the manager's reasoned close AFTER the lab's red
                # auto-close — the chain was already reset, so the event is
                # anchored via supersedes_send_id instead. Last-event-wins
                # overwrite turns the bare 🔴 into the standard reasoned ❌.
                closed_at = state.closed_at
                raw_cancel = p.get("cancel_date")
                if raw_cancel:
                    try:
                        closed_at = parse_iso_date(str(raw_cancel))
                    except ValueError:
                        logger.warning(
                            "lab_event_payload_malformed",
                            event_id=ev.id,
                            contact_id=ev.contact_id,
                        )
                state = replace(
                    state,
                    closed_at=closed_at,
                    closed_reason_code=ReasonCode.NO_SHOW.value,
                    full_ru=str(p.get("full_ru", "")),
                    reason_important=reason_is_important(p),
                    full_uz=str(p.get("full_uz", "")),
                    closed_event_id=ev.id,
                )
                logger.debug(
                    "analyses_lab_no_show_resolved",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )
                continue
            if appointment_event_id is None:
                continue
            chain.reset()
            appointment_event_id = None
            raw_cancel = p.get("cancel_date")
            closed_at = (
                parse_iso_date(str(raw_cancel)) if raw_cancel else ev.created_at.date()
            )
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                appointment_date=state.appointment_date,
                is_retake=state.is_retake,
                closed_at=closed_at,
                closed_reason_code=rc,
                full_ru=str(p.get("full_ru", "")),
                reason_important=reason_is_important(p),
                full_uz=str(p.get("full_uz", "")),
                closed_event_id=ev.id,
            )
            logger.debug("analyses_cancelled", event_id=ev.id, contact_id=ev.contact_id)

        elif et == EventType.PROGRAM_SWITCHED:
            # fix-3 §4.12 (item l): the switch reason is written on the event and
            # was read by no line — the card kept showing the dispatch sentence
            # while «Хочет быть донором — нужны деньги.» sat in history. It
            # overwrites the VISIBLE TEXT of a live stage and nothing else: the
            # program column stays the state authority, and kind / dates / send
            # anchoring are untouched. A reasonless switch (the first SET) must
            # not blank the sentence the stage already carries.
            if state.kind is TrackBStageKind.ACTIVE and (
                p.get("full_ru") or p.get("full_uz")
            ):
                state = replace(
                    state,
                    full_ru=str(p.get("full_ru", "")),
                    full_uz=str(p.get("full_uz", "")),
                    reason_important=True,  # a program switch is always material
                )
                logger.debug(
                    "analyses_program_switched",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

        elif et == EventType.CONTACT_REJECTED:
            if state.kind == TrackBStageKind.ACTIVE:
                chain.reset()
                appointment_event_id = None
                state = AnalysesState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    appointment_date=state.appointment_date,
                    is_retake=state.is_retake,
                    closed_at=ev.created_at.date(),
                    submitted_at=state.submitted_at,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                    closed_event_id=ev.id,
                )
                logger.debug(
                    "analyses_closed_by_rejection",
                    event_id=ev.id,
                    contact_id=ev.contact_id,
                )

    return state
