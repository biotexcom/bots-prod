"""Tests for TraineeCardService — collects card data from 4 sources."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock

from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.card_data import CardData
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.services.trainee_card_service import TraineeCardService

_NOW = datetime.now(UTC)


def _make_contact(**overrides: object) -> Contact:
    defaults: dict[str, object] = {
        "id": 42,
        "name": "Anna",
        "created_at": _NOW,
        "updated_at": _NOW,
    }
    defaults.update(overrides)
    return Contact.model_validate(defaults)


def _make_phone(
    contact_id: int = 42,
    phone: str = "+79001234567",
    *,
    is_primary: bool = True,
) -> ContactPhone:
    return ContactPhone(
        id=1,
        contact_id=contact_id,
        phone=phone,
        is_primary=is_primary,
        created_at=_NOW,
    )


class TestGetCardData:
    async def test_returns_card_data_with_all_fields(self) -> None:
        session = AsyncMock()
        session.get_main_msg_id.return_value = 999
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        contact = _make_contact()
        reader.get_by_id.return_value = contact
        phone_reader = AsyncMock()
        phones = [_make_phone()]
        phone_reader.get_by_contact_id.return_value = phones

        archive_reader = AsyncMock()
        archive_reader.get_archive_history_by_contact.return_value = None
        service = TraineeCardService(
            session=session,
            call_state=call_state,
            reader=reader,
            phone_reader=phone_reader,
            archive_reader=archive_reader,
        )
        result = await service.get_card_data(telegram_id=100, contact_id=42)

        assert isinstance(result, CardData)
        assert result.contact is contact
        assert result.call_state == ContactState()
        assert result.msg_id == 999
        assert result.phones == phones

    async def test_delegates_to_correct_sources(self) -> None:
        session = AsyncMock()
        session.get_main_msg_id.return_value = 777
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact(id=55)
        phone_reader = AsyncMock()
        phone_reader.get_by_contact_id.return_value = []

        archive_reader = AsyncMock()
        archive_reader.get_archive_history_by_contact.return_value = None
        service = TraineeCardService(
            session=session,
            call_state=call_state,
            reader=reader,
            phone_reader=phone_reader,
            archive_reader=archive_reader,
        )
        await service.get_card_data(telegram_id=200, contact_id=55)

        session.get_main_msg_id.assert_awaited_once_with(200)
        call_state.get_state.assert_awaited_once_with(200, 55)
        reader.get_by_id.assert_awaited_once_with(55)
        phone_reader.get_by_contact_id.assert_awaited_once_with(55)

    async def test_msg_id_none_when_not_saved(self) -> None:
        session = AsyncMock()
        session.get_main_msg_id.return_value = None
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        phone_reader = AsyncMock()
        phone_reader.get_by_contact_id.return_value = []

        archive_reader = AsyncMock()
        archive_reader.get_archive_history_by_contact.return_value = None
        service = TraineeCardService(
            session=session,
            call_state=call_state,
            reader=reader,
            phone_reader=phone_reader,
            archive_reader=archive_reader,
        )
        result = await service.get_card_data(telegram_id=100, contact_id=42)

        assert result.msg_id is None

    async def test_phones_included_in_card_data(self) -> None:
        """Phones from ContactPhoneReader are included in CardData."""
        session = AsyncMock()
        session.get_main_msg_id.return_value = 100
        call_state = AsyncMock()
        call_state.get_state.return_value = ContactState()
        reader = AsyncMock()
        reader.get_by_id.return_value = _make_contact()
        phone_reader = AsyncMock()
        phones = [
            _make_phone(phone="+79001234567", is_primary=True),
            _make_phone(phone="+79009876543", is_primary=False),
        ]
        phone_reader.get_by_contact_id.return_value = phones

        archive_reader = AsyncMock()
        archive_reader.get_archive_history_by_contact.return_value = None
        service = TraineeCardService(
            session=session,
            call_state=call_state,
            reader=reader,
            phone_reader=phone_reader,
            archive_reader=archive_reader,
        )
        result = await service.get_card_data(telegram_id=100, contact_id=42)

        assert len(result.phones) == 2
        assert result.phones[0].phone == "+79001234567"
        assert result.phones[1].phone == "+79009876543"
