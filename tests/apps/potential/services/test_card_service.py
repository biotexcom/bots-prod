"""TraineeCardService.fetch_card -- parallel fetch of contact + phones + events."""

from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from apps.call_bot.models.contact import Contact
from apps.potential.models.enums import CardMode
from apps.potential.models.period_enums import PeriodKind
from apps.potential.services.card_service import TraineeCardService


@pytest.fixture
def fake_contacts() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_phones() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def fake_events() -> AsyncMock:
    return AsyncMock()


async def test_fetch_card_returns_all_fields(
    fake_contacts: AsyncMock,
    fake_phones: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    contact = Contact(
        id=42,
        name="Маша",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )
    fake_contacts.get_by_id.return_value = contact
    fake_phones.get_by_contact_id.return_value = []
    fake_events.get_for_contact.return_value = []

    svc = TraineeCardService(
        contacts=fake_contacts,
        phones=fake_phones,
        events=fake_events,
    )
    card = await svc.fetch_card(contact_id=42, telegram_id=1)

    assert card.contact == contact
    assert card.phones == []
    assert card.events == []
    assert card.period.kind == PeriodKind.EMPTY
    assert card.mode == CardMode.NORMAL


async def test_fetch_card_taskgroup_parallelism(
    fake_contacts: AsyncMock,
    fake_phones: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    fake_contacts.get_by_id.return_value = Contact(
        id=1,
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )
    fake_phones.get_by_contact_id.return_value = []
    fake_events.get_for_contact.return_value = []

    svc = TraineeCardService(
        contacts=fake_contacts,
        phones=fake_phones,
        events=fake_events,
    )
    await svc.fetch_card(contact_id=1, telegram_id=1)

    fake_contacts.get_by_id.assert_awaited_once_with(1)
    fake_phones.get_by_contact_id.assert_awaited_once_with(1)
    fake_events.get_for_contact.assert_awaited_once_with(1)
