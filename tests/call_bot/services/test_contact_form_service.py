"""Tests for ContactFormService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.errors import (
    AccessDeniedError,
    ContactNotFoundError,
    PhoneValidationError,
)
from call_bot.models.contact import Contact
from call_bot.models.contact_phone import ContactPhone
from call_bot.models.form_data import FormData
from call_bot.services.contact_form_service import ContactFormService, PhoneUpdate


def _make_contact(
    contact_id: int = 42,
    assigned_to: int = 111222,
    name: str | None = "Тест",
    city: str | None = "Ташкент",
    age: int | None = 25,
) -> Contact:
    return Contact.model_validate(
        {
            "id": contact_id,
            "name": name,
            "city": city,
            "age": age,
            "status": "assigned",
            "assigned_to": assigned_to,
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
        }
    )


def _make_phone(
    phone_id: int = 1,
    contact_id: int = 42,
    phone: str = "+998901234567",
    is_primary: bool = True,
) -> ContactPhone:
    return ContactPhone.model_validate(
        {
            "id": phone_id,
            "contact_id": contact_id,
            "phone": phone,
            "country_code": "UZ",
            "is_primary": is_primary,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
            "created_at": "2026-01-01T00:00:00+00:00",
        }
    )


def _make_service(
    contact: Contact | None = None,
    phones: list[ContactPhone] | None = None,
) -> tuple[ContactFormService, AsyncMock, AsyncMock, AsyncMock]:
    contact_reader = AsyncMock()
    if contact:
        contact_reader.get_by_id.return_value = contact
    else:
        contact_reader.get_by_id.side_effect = ContactNotFoundError(contact_id=42)

    field_updater = AsyncMock()
    phone_repo = AsyncMock()
    phone_repo.get_by_contact_id.return_value = phones or []
    phone_repo.replace_phones.return_value = phones or []

    service = ContactFormService(
        contact_reader=contact_reader,
        field_updater=field_updater,
        phone_reader=phone_repo,
        phone_writer=phone_repo,
    )
    return service, contact_reader, field_updater, phone_repo


class TestGetForm:
    async def test_returns_form_data(self) -> None:
        contact = _make_contact()
        phones = [_make_phone()]
        service, *_ = _make_service(contact, phones)

        result = await service.get_form(42, telegram_id=111222)

        assert isinstance(result, FormData)
        assert result.name == "Тест"
        assert result.city == "Ташкент"
        assert result.age == 25
        assert len(result.phones) == 1
        assert result.phones[0].phone == "+998901234567"

    async def test_access_denied_wrong_trainee(self) -> None:
        contact = _make_contact(assigned_to=999)
        service, *_ = _make_service(contact)

        with pytest.raises(AccessDeniedError):
            await service.get_form(42, telegram_id=111222)

    async def test_contact_not_found(self) -> None:
        service, *_ = _make_service(contact=None)

        with pytest.raises(ContactNotFoundError):
            await service.get_form(42, telegram_id=111222)


class TestGetPageData:
    async def test_returns_form_data_without_auth(self) -> None:
        contact = _make_contact(assigned_to=999)  # different trainee
        phones = [_make_phone()]
        service, contact_reader, *_ = _make_service(contact, phones)

        result = await service.get_page_data(42)

        assert isinstance(result, FormData)
        assert result.name == "Тест"
        assert result.city == "Ташкент"
        assert len(result.phones) == 1
        # No AccessDeniedError despite assigned_to != caller
        contact_reader.get_by_id.assert_awaited_once_with(42)

    async def test_raises_contact_not_found(self) -> None:
        service, *_ = _make_service(contact=None)

        with pytest.raises(ContactNotFoundError):
            await service.get_page_data(99)


class TestUpdateForm:
    def _phone(self, phone: str = "+998901234567", **kw) -> PhoneUpdate:
        defaults = {
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
        }
        return PhoneUpdate(phone=phone, **(defaults | kw))

    def _call(self, service, contact_id=42, telegram_id=111222, **kw):
        defaults = {
            "name": None,
            "city": None,
            "age": None,
            "height": None,
            "weight": None,
            "children_count": None,
            "cesarean_count": None,
            "blood_type": None,
            "phones": [self._phone()],
        }
        return service.update_form(
            contact_id, telegram_id=telegram_id, **(defaults | kw)
        )

    async def test_updates_basic_fields(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)

        await self._call(service, name="Новое Имя", age=30)

        field_updater.update_fields.assert_awaited_once()
        fields = field_updater.update_fields.call_args.args[1]
        assert fields["name"] == "Новое Имя"
        assert fields["age"] == 30

    async def test_applies_title_case_to_name(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)

        await self._call(service, name="мухаббатхон абдурахманова")

        fields = field_updater.update_fields.call_args.args[1]
        assert fields["name"] == "Мухаббатхон Абдурахманова"

    async def test_access_denied_on_update(self) -> None:
        contact = _make_contact(assigned_to=999)
        service, *_ = _make_service(contact)

        with pytest.raises(AccessDeniedError):
            await self._call(service)

    async def test_replaces_phones(self) -> None:
        contact = _make_contact()
        service, _, _, phone_repo = _make_service(contact)
        phones = [
            self._phone("+998901234567"),
            self._phone(
                "+79001234567", country_code="RU", is_primary=False, has_whatsapp=True
            ),
        ]

        await self._call(service, phones=phones)

        phone_repo.replace_phones.assert_awaited_once()
        phone_dicts = phone_repo.replace_phones.call_args.args[1]
        assert len(phone_dicts) == 2

    async def test_validates_phone_numbers(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)

        with pytest.raises(PhoneValidationError):
            await self._call(service, phones=[self._phone("+000")])

    async def test_validates_exactly_one_primary(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)

        with pytest.raises(PhoneValidationError, match="exactly_one_primary"):
            await self._call(
                service,
                phones=[
                    self._phone("+998901234567"),
                    self._phone("+998901234568"),
                ],
            )

    async def test_validates_max_five_phones(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)
        phones = [
            self._phone(f"+99890123456{i}", is_primary=(i == 0)) for i in range(6)
        ]

        with pytest.raises(PhoneValidationError, match="too_many_phones"):
            await self._call(service, phones=phones)

    async def test_city_stored_as_enum_value(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)
        from call_bot.models.enums import City

        await self._call(service, city=City.TASHKENT)

        fields = field_updater.update_fields.call_args.args[1]
        assert fields["city"] == "Ташкент"


class TestCreateContact:
    @staticmethod
    def _phone(phone: str = "+998901234567", **kw: object) -> PhoneUpdate:
        defaults = {
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
        }
        return PhoneUpdate(phone=phone, **(defaults | kw))

    async def test_creates_contact_and_inserts_phones(self) -> None:
        contact_creator = AsyncMock()
        contact_creator.create_contact.return_value = 42
        phone_writer = AsyncMock()

        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=phone_writer,
            contact_creator=contact_creator,
        )

        result = await service.create_contact(
            telegram_id=111222,
            name="Мария",
            phones=[self._phone()],
        )

        assert result == 42
        contact_creator.create_contact.assert_awaited_once()
        phone_writer.replace_phones.assert_awaited_once()
        phone_dicts = phone_writer.replace_phones.call_args.args[1]
        assert len(phone_dicts) == 1

    async def test_validates_phones_before_creating(self) -> None:
        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=AsyncMock(),
            contact_creator=AsyncMock(),
        )

        with pytest.raises(PhoneValidationError, match="exactly_one_primary"):
            await service.create_contact(
                telegram_id=111222,
                name="Мария",
                phones=[self._phone(is_primary=False)],
            )

    async def test_applies_title_case_to_name(self) -> None:
        contact_creator = AsyncMock()
        contact_creator.create_contact.return_value = 42

        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=AsyncMock(),
            contact_creator=contact_creator,
        )

        await service.create_contact(
            telegram_id=111222,
            name="мухаббатхон абдурахманова",
            phones=[self._phone()],
        )

        call_kwargs = contact_creator.create_contact.call_args.kwargs
        assert call_kwargs["name"] == "Мухаббатхон Абдурахманова"

    async def test_raises_without_contact_creator(self) -> None:
        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=AsyncMock(),
        )
        with pytest.raises(
            RuntimeError, match="ContactCreator dependency not provided"
        ):
            await service.create_contact(
                telegram_id=111222,
                name="Мария",
                phones=[self._phone()],
            )
