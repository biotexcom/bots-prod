"""compute_track_d -- pure event-sourcing fold for Track D (DIF + Flight).

Processes events chronologically. Last-event-wins: dif_skipped →
dif_rescheduled → dif_injected is valid (retry after failure).

S36: FLOWN is now folded here for card rendering (flight_phase="flown").
It is ALSO handled by compute_finality (FLOWN → JOINED).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.track_state import DifPhase, DifTrackState, FlightPhase

_TRACK_D_TYPES = frozenset(
    {
        EventType.DIF_INJECTED,
        EventType.DIF_SKIPPED,
        EventType.DIF_RESCHEDULED,
        EventType.FLIGHT_RESCHEDULED,
        EventType.NOT_FLOWN,
        EventType.FLOWN,
        EventType.CONTACT_NOT_JOINED_PROGRAM,
    }
)


def compute_track_d(events: Iterable[CandidateEvent]) -> DifTrackState:
    dif_phase: DifPhase | None = None
    dif_date: date | None = None
    dif_short_ru = ""
    dif_short_uz = ""
    dif_full_ru = ""
    dif_full_uz = ""

    flight_phase: FlightPhase | None = None
    flight_date: date | None = None
    flight_short_ru = ""
    flight_short_uz = ""
    flight_full_ru = ""
    flight_full_uz = ""

    for ev in events:
        if ev.event_type not in _TRACK_D_TYPES:
            continue
        p = ev.payload

        if ev.event_type == EventType.DIF_RESCHEDULED:
            dif_phase = "rescheduled"
            dif_date = date.fromisoformat(str(p["new_date"]))
            dif_short_ru = str(p.get("short_ru", ""))
            dif_short_uz = str(p.get("short_uz", ""))
            dif_full_ru = str(p.get("full_ru", ""))
            dif_full_uz = str(p.get("full_uz", ""))

        elif ev.event_type == EventType.DIF_INJECTED:
            dif_phase = "injected"
            dif_date = date.fromisoformat(str(p["date"]))

        elif ev.event_type == EventType.DIF_SKIPPED:
            dif_phase = "skipped"
            skip_date_raw = p.get("skip_date")
            dif_date = (
                date.fromisoformat(str(skip_date_raw))
                if skip_date_raw
                else ev.created_at.date()
            )
            dif_short_ru = str(p.get("short_ru", ""))
            dif_short_uz = str(p.get("short_uz", ""))
            dif_full_ru = str(p.get("full_ru", ""))
            dif_full_uz = str(p.get("full_uz", ""))

        elif ev.event_type == EventType.FLIGHT_RESCHEDULED:
            flight_phase = "rescheduled"
            flight_date = date.fromisoformat(str(p["new_date"]))
            flight_short_ru = str(p.get("short_ru", ""))
            flight_short_uz = str(p.get("short_uz", ""))
            flight_full_ru = str(p.get("full_ru", ""))
            flight_full_uz = str(p.get("full_uz", ""))

        elif ev.event_type == EventType.NOT_FLOWN:
            flight_phase = "not_flown"
            raw_nf_date = p.get("not_flown_date")
            flight_date = (
                date.fromisoformat(str(raw_nf_date))
                if raw_nf_date
                else ev.created_at.date()
            )
            flight_short_ru = str(p.get("short_ru", ""))
            flight_short_uz = str(p.get("short_uz", ""))
            flight_full_ru = str(p.get("full_ru", ""))
            flight_full_uz = str(p.get("full_uz", ""))

        elif ev.event_type == EventType.FLOWN:
            flight_phase = "flown"
            flight_date = ev.created_at.date()

        elif ev.event_type == EventType.CONTACT_NOT_JOINED_PROGRAM:
            flight_phase = "not_flown"
            flight_date = ev.created_at.date()
            flight_short_ru = str(p.get("short_ru", ""))
            flight_short_uz = str(p.get("short_uz", ""))
            flight_full_ru = str(p.get("full_ru", ""))
            flight_full_uz = str(p.get("full_uz", ""))

    return DifTrackState(
        dif_phase=dif_phase,
        dif_date=dif_date,
        dif_short_ru=dif_short_ru,
        dif_short_uz=dif_short_uz,
        dif_full_ru=dif_full_ru,
        dif_full_uz=dif_full_uz,
        flight_phase=flight_phase,
        flight_date=flight_date,
        flight_short_ru=flight_short_ru,
        flight_short_uz=flight_short_uz,
        flight_full_ru=flight_full_ru,
        flight_full_uz=flight_full_uz,
    )
