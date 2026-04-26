"""HistoryService unit tests — facade over CardFetcher + ManagerListReader."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerListReader
from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import CardMode, EventType, TrackStateKind
from potential.models.track_state import (
    AnalysisTrackState,
    OtherTrackState,
    PeriodTrackState,
)
from potential.services.history_service import HistoryService
from potential.services.protocols import CardFetcher
from potential.services.track_state.finale_preconditions import _NOT_MET


def _make_manager(*, telegram_id: int, pseudonym: str) -> Manager:
    return Manager(
        id=telegram_id,
        telegram_id=telegram_id,
        pseudonym=pseudonym,
        real_name=None,
        email=None,
        email_password=None,
        unitalk_login=None,
        unitalk_password=None,
        sip_line=None,
        role=ManagerRole.TRAINEE,
        is_active=True,
        created_at=datetime(2026, 1, 1),
    )


def _make_card_with_events(creators: list[int]) -> PotentialCardData:
    events: list[CandidateEvent] = [
        CandidateEvent(
            id=i + 1,
            contact_id=42,
            event_type=EventType.ADDED_TO_PIPELINE,
            payload={},
            created_at=datetime(2026, 1, i + 1),
            created_by=tid,
        )
        for i, tid in enumerate(creators)
    ]
    from call_bot.models.contact import Contact

    contact = Contact.model_construct(id=42, name="Test")
    return PotentialCardData(
        contact=contact,
        phones=[],
        events=events,
        track_a=PeriodTrackState(kind=TrackStateKind.EMPTY),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
        finale_preconditions=_NOT_MET,
    )


@pytest.fixture
def card_fetcher() -> AsyncMock:
    return AsyncMock(spec=CardFetcher)


@pytest.fixture
def manager_reader() -> AsyncMock:
    return AsyncMock(spec=ManagerListReader)


async def test_fetch_history_resolves_pseudonyms(
    card_fetcher: AsyncMock,
    manager_reader: AsyncMock,
) -> None:
    card_fetcher.fetch_card.return_value = _make_card_with_events([10, 20])
    manager_reader.get_all.return_value = [
        _make_manager(telegram_id=10, pseudonym="Аня"),
        _make_manager(telegram_id=20, pseudonym="Марина"),
    ]
    svc = HistoryService(card=card_fetcher, managers=manager_reader)

    view = await svc.fetch_history(contact_id=42, telegram_id=999)

    assert view is not None
    assert view.trainee_names == {10: "Аня", 20: "Марина"}


async def test_fetch_history_returns_none_on_contact_deleted(
    card_fetcher: AsyncMock,
    manager_reader: AsyncMock,
) -> None:
    """safe_fetch_card swallows ExceptionGroup[ContactNotFoundError] -> None."""
    from call_bot.errors import ContactNotFoundError

    card_fetcher.fetch_card.side_effect = ExceptionGroup(
        "tg",
        [ContactNotFoundError(contact_id=42)],
    )
    svc = HistoryService(card=card_fetcher, managers=manager_reader)

    view = await svc.fetch_history(contact_id=42, telegram_id=1)
    assert view is None
    manager_reader.get_all.assert_not_awaited()


async def test_fetch_history_falls_back_for_deactivated_trainee(
    card_fetcher: AsyncMock,
    manager_reader: AsyncMock,
) -> None:
    """PM-S7-12: deactivated/deleted trainees fall back to '#tid' label."""
    card_fetcher.fetch_card.return_value = _make_card_with_events([10, 99])
    manager_reader.get_all.return_value = [
        _make_manager(telegram_id=10, pseudonym="Аня"),
        # 99 missing -> deleted from managers entirely.
    ]
    svc = HistoryService(card=card_fetcher, managers=manager_reader)

    view = await svc.fetch_history(contact_id=42, telegram_id=1)
    assert view is not None
    assert view.trainee_names == {10: "Аня", 99: "#99"}


async def test_fetch_history_skips_manager_lookup_when_no_creators(
    card_fetcher: AsyncMock,
    manager_reader: AsyncMock,
) -> None:
    card_fetcher.fetch_card.return_value = _make_card_with_events([])
    svc = HistoryService(card=card_fetcher, managers=manager_reader)

    view = await svc.fetch_history(contact_id=42, telegram_id=1)
    assert view is not None
    assert view.trainee_names == {}
    manager_reader.get_all.assert_not_awaited()
