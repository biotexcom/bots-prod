"""AdvisorContextBuilder — the 1d receive events in HISTORY/STATE (§D-4.4):
the brain sees came/collected/messages; PARTNER_MESSAGES_SEEN stays hidden;
the LAB scope gets its own uploads + Q&A but never routing."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from apps.call_bot.models.contact import Contact
from apps.potential.models.analyses_state import AnalysesState
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.card_data import PotentialCardData
from apps.potential.models.enums import EventType, TrackBStageKind
from apps.potential.models.track_state import (
    CokeState,
    OtherTrackState,
    PeriodState,
)
from apps.potential.services.advisor_context import (
    AdvisorContextBuilder,
    HistoryScope,
)

_NOW = datetime(2026, 7, 6, tzinfo=UTC)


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
    payload: dict[str, object] | None = None,
) -> CandidateEvent:
    return CandidateEvent(
        id=id_,
        contact_id=1,
        event_type=event_type,
        payload=payload or {},
        created_at=_NOW,
        created_by=42,
    )


def _builder(
    events: list[CandidateEvent],
    *,
    analyses: AnalysesState | None = None,
) -> AdvisorContextBuilder:
    card = PotentialCardData(
        contact=_contact(),
        phones=[],
        events=events,
        period=PeriodState(),
        coke=CokeState(),
        analyses=analyses or AnalysesState(),
        track_c=OtherTrackState(),
    )
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    passports = AsyncMock()
    passports.latest_for_contact.return_value = None
    return AdvisorContextBuilder(fetcher, passports)


_RECEIVE_EVENTS = [
    _event(1, EventType.ADDED_TO_PIPELINE),
    _event(
        2,
        EventType.LAB_CAME,
        {"send_id": 5, "came_on": "2026-07-06"},
    ),
    _event(3, EventType.LAB_NO_SHOW, {"send_id": 5, "on_date": "2026-07-07"}),
    _event(
        4,
        EventType.ANALYSES_COLLECTED,
        {"send_id": 5, "collected_on": "2026-07-08", "deviations": [{"a": 1}]},
    ),
    _event(
        5,
        EventType.LAB_MESSAGE,
        {"direction": "lab", "section": "analyses", "text_ru": "Придёт завтра"},
    ),
    _event(
        6,
        EventType.LAB_MESSAGE,
        {"direction": "manager", "section": "analyses", "text_ru": "Когда?"},
    ),
    _event(
        7,
        EventType.PARTNER_MESSAGES_SEEN,
        {"section": "analyses", "up_to_event_id": 5},
    ),
    _event(8, EventType.IDENTITY_CHECK_PENDING, {"other_contact_id": 7}),
]


async def test_receive_events_render_in_history() -> None:
    builder = _builder(_RECEIVE_EVENTS)
    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "came to the lab on 2026-07-06" in result
    assert "lab reported a no-show" in result
    assert "analyses collected (1 deviations)" in result
    assert "lab message: «Придёт завтра»" in result
    assert "question to the lab: «Когда?»" in result
    assert "identity confirmation pending (contact 7)" in result


async def test_partner_messages_seen_hidden() -> None:
    # §D-4.4: the read-marker is plumbing, not history — never shown.
    builder = _builder(_RECEIVE_EVENTS)
    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "seen" not in result
    assert "2026-07-06 — \n" not in result  # no empty rendered line either


async def test_lab_scope_includes_qna_excludes_routing() -> None:
    events = [
        _event(1, EventType.ADDED_TO_PIPELINE),
        _event(
            2,
            EventType.SENT_TO_LAB,
            {"send_id": 5, "lab_id": 1, "appointment_date": "2026-07-06"},
        ),
        _event(3, EventType.ANALYSIS_SUBMITTED, {"submitted_at": "2026-07-08"}),
        _event(
            4,
            EventType.LAB_MESSAGE,
            {"direction": "lab", "section": "analyses", "text_ru": "Вопрос"},
        ),
        _event(
            5,
            EventType.ANALYSES_COLLECTED,
            {"send_id": 5, "collected_on": "2026-07-08", "deviations": []},
        ),
    ]
    builder = _builder(events)
    result = await builder.build_advisor_context(
        contact_id=1, telegram_id=42, scope=HistoryScope.LAB
    )
    assert "lab message" in result
    assert "analyses collected" in result
    assert "analyses submitted" in result
    assert "sent to lab" not in result  # routing never crosses to the lab


async def test_analyses_state_shows_came_waiting() -> None:
    from datetime import date

    builder = _builder(
        [_event(1, EventType.ADDED_TO_PIPELINE)],
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 7, 6),
            send_id=5,
            came_on=date(2026, 7, 6),
        ),
    )
    result = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "came 2026-07-06, waiting" in result
