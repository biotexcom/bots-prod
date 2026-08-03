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


async def test_fetch_card_taskgroup_wraps_contact_not_found(
    fake_contacts: AsyncMock,
    fake_phones: AsyncMock,
    fake_events: AsyncMock,
) -> None:
    """Guard for handlers-potential.md §30: fetch_card's real `asyncio.TaskGroup`
    wraps a `ContactNotFoundError` raised by `get_by_id` in an `ExceptionGroup` —
    the exact shape `handle_pot_list_open`'s `except* ContactNotFoundError` must
    unwrap. Companion: test_list_handler.py's
    test_pot_list_open_contact_not_found_shows_popup covers the unwrap side.
    """
    from apps.call_bot.errors import ContactNotFoundError

    fake_contacts.get_by_id.side_effect = ContactNotFoundError(contact_id=42)
    fake_phones.get_by_contact_id.return_value = []
    fake_events.get_for_contact.return_value = []

    svc = TraineeCardService(
        contacts=fake_contacts, phones=fake_phones, events=fake_events
    )
    with pytest.raises(ExceptionGroup) as exc_info:
        await svc.fetch_card(contact_id=42, telegram_id=1)

    caught: ContactNotFoundError | None = None
    try:
        raise exc_info.value
    except* ContactNotFoundError as eg:
        caught = eg.exceptions[0]  # type: ignore[assignment]
    assert isinstance(caught, ContactNotFoundError)
    assert caught.contact_id == 42


async def test_fetch_card_pins_the_age_at_the_send_to_lab_entry(
    fake_contacts: AsyncMock,
    fake_phones: AsyncMock,
    fake_events: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Post-work (reviewer fan-out): the age-pin FOLD is well-tested, but no
    test exercised the production wiring — dropping the `pin=compute_age_pin(…)`
    argument in card_service would silently bring back the exact birthday bug
    T3 fixed, with every fold test still green. This walks the real fetch_card.
    """
    from datetime import UTC, date
    from datetime import datetime as dt

    import apps.potential.services.program_age_block as age_block_mod
    from apps.potential.models.candidate_event import CandidateEvent
    from apps.potential.models.enums import EventType

    # She turned 40 on 2026-07-25 — AFTER entering the process on 2026-07-20.
    monkeypatch.setattr(age_block_mod, "business_today", lambda: date(2026, 7, 27))
    contact = Contact(
        id=42,
        name="Маша",
        date_of_birth=date(1986, 7, 25),
        program_type="surrogate_donor",
        created_at=datetime(2026, 4, 1),
        updated_at=datetime(2026, 4, 1),
    )
    fake_contacts.get_by_id.return_value = contact
    fake_phones.get_by_contact_id.return_value = []
    fake_events.get_for_contact.return_value = [
        CandidateEvent(
            id=1,
            contact_id=42,
            event_type=EventType.SENT_TO_LAB,
            payload={"send_id": 1, "appointment_date": "2026-07-21"},
            created_at=dt(2026, 7, 20, 10, 0, tzinfo=UTC),
            created_by=1,
        )
    ]

    svc = TraineeCardService(
        contacts=fake_contacts, phones=fake_phones, events=fake_events
    )
    card = await svc.fetch_card(contact_id=42, telegram_id=1)
    assert card.age_block is not None
    assert card.age_block.age == 39  # the ENTRY age, not today's recompute

    # Negative control — same girl with NO cycle keeps the daily recompute, so
    # a dropped `pin=` argument flips the assert above to 40 and goes red.
    fake_events.get_for_contact.return_value = []
    card = await svc.fetch_card(contact_id=42, telegram_id=1)
    assert card.age_block is not None
    assert card.age_block.age == 40
