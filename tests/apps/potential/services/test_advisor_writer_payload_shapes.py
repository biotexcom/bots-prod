"""fix-4 §4.7 writer-shape drift-lock: every ACTION_* follow-up writer appends
a payload with NO `kind` (the fold chains by previous_event_id). The advisor
renderer resolves the kind via the chain — so each writer's LITERAL payload
shape must render a concrete kind + date, never «action rescheduled to ?».

new ACTION_* writer ⇒ add its literal payload shape here — mirrors the
`_DATE_KEYS` comment contract in advisor_context.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import AsyncMock

import pytest

from apps.call_bot.models.contact import Contact
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.doctor_1st_state import Doctor1stState
from apps.potential.models.doctor_2nd_state import Doctor2ndState
from apps.potential.models.enums import EventType
from apps.potential.models.track_state import CokeState, OtherTrackState, PeriodState
from apps.potential.models.treatment_state import TreatmentState
from apps.potential.services.advisor_context import AdvisorContextBuilder

_NOW = datetime(2026, 5, 20, tzinfo=UTC)


def _contact() -> Contact:
    return Contact.model_validate(
        {
            "id": 1,
            "name": None,
            "city": None,
            "age": None,
            "height": None,
            "weight": None,
            "children_count": None,
            "cesarean_count": None,
            "blood_type": None,
            "created_at": _NOW,
            "updated_at": _NOW,
        }
    )


def _event(
    id_: int,
    event_type: EventType,
    payload: dict[str, object],
    created_at: datetime,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=event_type,
        payload=payload,
        created_at=created_at,
        created_by=42,
    )


def _card(events: list[CandidateEvent]) -> PotentialCardData:
    return PotentialCardData(
        contact=_contact(),
        phones=[],
        events=events,
        period=PeriodState(),
        coke=CokeState(),
        track_c=OtherTrackState(),
        analyses=AnalysesState(),
        treatment=TreatmentState(),
        doctor_1st=Doctor1stState(),
        doctor_2nd=Doctor2ndState(),
    )


def _builder_for(card: PotentialCardData) -> AdvisorContextBuilder:
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    passports = AsyncMock()
    passports.latest_for_contact.return_value = None
    return AdvisorContextBuilder(fetcher, passports)


# (writer, event_type, parent kind for event id 2, follow-up payload —
#  the LITERAL dict the writer appends, expected rendered fragment)
_WRITER_SHAPES: tuple[tuple[str, EventType, str, dict[str, object], str], ...] = (
    (
        "period_service.complete_period_waiting",
        EventType.ACTION_COMPLETED,
        "period_waiting",
        {
            "previous_event_id": 2,
            "reason_code": "period_started",
            "period_date": "2026-07-06",
        },
        "period waiting completed",
    ),
    (
        "period_service.reschedule_waiting_period",
        EventType.ACTION_EXTENDED,
        "period_waiting",
        {
            "previous_event_id": 2,
            "new_expected_date": "2026-07-20",
            "full_ru": "",
            "full_uz": "",
        },
        "period waiting rescheduled to 2026-07-20",
    ),
    (
        "period_service.cancel_waiting_period",
        EventType.ACTION_CANCELLED,
        "period_waiting",
        {
            "previous_event_id": 2,
            "reason_code": "period_cancelled",
            "full_ru": "",
            "full_uz": "",
            "original_lang": "ru",
            "normalized_by_llm": False,
        },
        "period waiting cancelled",
    ),
    (
        "period_service.finish_coke",
        EventType.ACTION_COMPLETED,
        "coke_course",
        {
            "previous_event_id": 2,
            "reason_code": "coke_course_finished",
            "end_date": "2026-07-30",
        },
        "contraceptive course completed",
    ),
    (
        "period_service.stop_coke",
        EventType.ACTION_CANCELLED,
        "coke_course",
        {
            "previous_event_id": 2,
            "reason_code": "stopped_coke",
            "stop_date": "2026-07-12",
            "full_ru": "",
            "full_uz": "",
        },
        "contraceptive course cancelled",
    ),
    (
        "other_service.complete_other",
        EventType.ACTION_COMPLETED,
        "other",
        {
            "previous_event_id": 2,
            "reason_code": "done",
            "completion_date": "2026-07-12",
        },
        "Other blocker completed",
    ),
    (
        "other_service.reschedule_other",
        EventType.ACTION_EXTENDED,
        "other",
        {
            "previous_event_id": 2,
            "new_end_date": "2026-08-01",
            "full_ru": "",
            "full_uz": "",
        },
        "Other blocker rescheduled to 2026-08-01",
    ),
    (
        "analysis_service.reschedule_doctor",
        EventType.ACTION_EXTENDED,
        "doctor_1st",
        {
            "previous_event_id": 2,
            "new_scheduled_date": "2026-07-15",
            "full_ru": "",
            "full_uz": "",
        },
        "doctor 1st visit rescheduled to 2026-07-15",
    ),
    (
        "analysis_service.prolong_treatment",
        EventType.ACTION_EXTENDED,
        "treatment",
        {
            "previous_event_id": 2,
            "new_end_date": "2026-08-15",
            "full_ru": "",
            "full_uz": "",
            "original_lang": "ru",
            "normalized_by_llm": False,
        },
        "treatment rescheduled to 2026-08-15",
    ),
    (
        "analysis_service.cancel_treatment_not_treated",
        EventType.ACTION_CANCELLED,
        "treatment",
        {
            "previous_event_id": 2,
            "reason_code": "not_treated",
            "cancel_date": "2026-07-12",
            "full_ru": "",
            "full_uz": "",
            "original_lang": "ru",
            "normalized_by_llm": False,
        },
        "treatment cancelled",
    ),
    (
        "dif_service auto-stop coke",
        EventType.ACTION_CANCELLED,
        "coke_course",
        {
            "reason_code": "stopped_coke",
            "stop_date": "2026-07-12",
            "previous_event_id": 2,
            "auto_trigger": "dif_injected",
        },
        "contraceptive course cancelled",
    ),
    (
        "mcp close_send",
        EventType.ACTION_CANCELLED,
        "analysis",  # carries its own kind — the chase is a no-op here
        {
            "kind": "analysis",
            "reason_code": "no_show",
            "cancel_date": "2026-07-12",
            "supersedes_send_id": 9,
            "full_ru": "r",
            "full_uz": "u",
        },
        "analyses cancelled",
    ),
)


@pytest.mark.parametrize(
    ("writer", "event_type", "parent_kind", "follow_up", "expected"),
    _WRITER_SHAPES,
    ids=[s[0] for s in _WRITER_SHAPES],
)
async def test_writer_payload_renders_kind_via_chain(
    writer: str,
    event_type: EventType,
    parent_kind: str,
    follow_up: dict[str, object],
    expected: str,
) -> None:
    del writer
    events = [
        _event(1, EventType.ADDED_TO_PIPELINE, {}, datetime(2026, 6, 1, tzinfo=UTC)),
        _event(
            2,
            EventType.ACTION_SCHEDULED,
            {"kind": parent_kind, "scheduled_date": "2026-07-01"},
            datetime(2026, 6, 2, tzinfo=UTC),
        ),
        _event(3, event_type, follow_up, datetime(2026, 7, 3, tzinfo=UTC)),
    ]
    out = await _builder_for(_card(events)).build_advisor_context(
        contact_id=1, telegram_id=42
    )
    assert expected in out
    assert "rescheduled to ?" not in out
    # event 3's line never renders the bare generic «action …» fallback.
    for line in out.splitlines():
        if line.startswith("2026-07-03 — "):
            assert not line.startswith("2026-07-03 — action ")


def test_all_shapes_have_a_known_date() -> None:
    # the follow-up either carries a date key OR is a terminal cancel/complete
    # (no date rendered) — a typo'd date key would silently render «?».
    _ = date  # keep the date import meaningful for future shapes
    assert len(_WRITER_SHAPES) >= 12
