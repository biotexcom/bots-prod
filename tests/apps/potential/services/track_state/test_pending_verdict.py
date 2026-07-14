"""pending_doctor_verdict — the close seatbelt read + malformed-finding loudness."""

from __future__ import annotations

from datetime import UTC, datetime

from structlog.testing import capture_logs

from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.services.track_state.compute_analyses import _parse_deviations
from apps.potential.services.track_state.pending_verdict import (
    pending_doctor_verdict,
)
from libs.models.contact import Contact
from libs.models.enums import City, ContactStatus


def _card(
    *,
    doctor_1st: Doctor1stState | None = None,
    doctor_2nd: Doctor2ndState | None = None,
) -> PotentialCardData:
    contact = Contact(
        id=1,
        name="Girl",
        age=28,
        city=City.TASHKENT,
        status=ContactStatus.HOT,
        program_type="surrogate",
        created_at=datetime(2026, 5, 1, tzinfo=UTC),
        updated_at=datetime(2026, 5, 1, tzinfo=UTC),
    )
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(),
        doctor_1st=doctor_1st or Doctor1stState(),
        doctor_2nd=doctor_2nd or Doctor2ndState(),
    )


def test_pending_returns_doctor_1st_when_awaiting() -> None:
    card = _card(doctor_1st=Doctor1stState(awaiting_conclusion=True))
    assert pending_doctor_verdict(card) == "doctor_1st"


def test_pending_returns_doctor_2nd_when_only_it_awaits() -> None:
    card = _card(doctor_2nd=Doctor2ndState(awaiting_conclusion=True))
    assert pending_doctor_verdict(card) == "doctor_2nd"


def test_pending_none_when_no_awaiting() -> None:
    assert pending_doctor_verdict(_card()) is None


def test_malformed_finding_entry_is_loud() -> None:
    # ф4 carry-forward 1: a broken FINDING entry logs ERROR (reaches error topic).
    with capture_logs() as logs:
        _parse_deviations([{"kind": "finding"}])  # missing panel_item/label/text
    errs = [
        e
        for e in logs
        if e["event"] == "deviation_payload_malformed" and e["log_level"] == "error"
    ]
    assert errs


def test_malformed_numeric_entry_stays_warning() -> None:
    with capture_logs() as logs:
        _parse_deviations([{"kind": "numeric"}])  # missing flag/name/...
    warns = [
        e
        for e in logs
        if e["event"] == "deviation_payload_malformed" and e["log_level"] == "warning"
    ]
    assert warns
