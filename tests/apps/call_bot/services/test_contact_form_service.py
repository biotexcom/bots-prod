"""Tests for ContactFormService."""

from collections.abc import Coroutine
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest

from apps.call_bot.errors import (
    AccessDeniedError,
    ContactNotFoundError,
    PhoneValidationError,
)
from apps.call_bot.models.contact import Contact
from apps.call_bot.models.contact_phone import ContactPhone
from apps.call_bot.models.form_data import FormData
from apps.call_bot.services.contact_form_service import (
    ContactFormService,
    PhoneUpdate,
    normalize_phones,
)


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
        pool=_make_fake_pool(),
        pipeline_entry=AsyncMock(),
        gate=AsyncMock(),
    )
    return service, contact_reader, field_updater, phone_repo


def _make_fake_pool() -> MagicMock:
    """A pool whose acquire()/transaction() are async context managers."""
    conn = AsyncMock()

    @asynccontextmanager
    async def _txn():  # type: ignore[no-untyped-def]
        yield

    conn.transaction = MagicMock(side_effect=_txn)

    pool = MagicMock()

    @asynccontextmanager
    async def _acquire():  # type: ignore[no-untyped-def]
        yield conn

    pool.acquire = MagicMock(side_effect=_acquire)
    pool._conn = conn  # expose for assertions
    return pool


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
    def _phone(self, phone: str = "+998901234567", **kw: object) -> PhoneUpdate:
        defaults = {
            "country_code": "UZ",
            "is_primary": True,
            "has_telegram": False,
            "telegram_username": None,
            "has_whatsapp": False,
        }
        return PhoneUpdate(phone=phone, **(defaults | kw))  # type: ignore[arg-type]  # type: ignore[arg-type]

    def _call(
        self,
        service: ContactFormService,
        contact_id: int = 42,
        telegram_id: int = 111222,
        **kw: object,
    ) -> Coroutine[None, None, None]:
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
            contact_id,
            telegram_id=telegram_id,
            **(defaults | kw),  # type: ignore[arg-type]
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

    async def test_accepts_ten_phones(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)
        phones = [
            self._phone(f"+9989012345{60 + i}", is_primary=(i == 0)) for i in range(10)
        ]

        await self._call(service, phones=phones)

    async def test_validates_max_ten_phones(self) -> None:
        contact = _make_contact()
        service, *_ = _make_service(contact)
        phones = [
            self._phone(f"+9989012345{60 + i}", is_primary=(i == 0)) for i in range(11)
        ]

        with pytest.raises(PhoneValidationError, match="too_many_phones"):
            await self._call(service, phones=phones)

    async def test_city_stored_as_enum_value(self) -> None:
        contact = _make_contact()
        service, _, field_updater, _ = _make_service(contact)
        from apps.call_bot.models.enums import City

        await self._call(service, city=City.TASHKENT)

        fields = field_updater.update_fields.call_args.args[1]
        assert fields["city"] == "Ташкент"


@pytest.fixture
def fake_pool() -> MagicMock:
    return _make_fake_pool()


@pytest.fixture
def mock_creator() -> AsyncMock:
    creator = AsyncMock()
    creator.create_contact_on_conn.return_value = 42
    return creator


@pytest.fixture
def mock_phone_writer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def mock_pipeline() -> AsyncMock:
    p = AsyncMock()
    p.record_on_conn.return_value = 999
    return p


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
        return PhoneUpdate(phone=phone, **(defaults | kw))  # type: ignore[arg-type]

    @staticmethod
    def _service(
        fake_pool: MagicMock,
        mock_creator: AsyncMock,
        mock_phone_writer: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> ContactFormService:
        return ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=mock_phone_writer,
            contact_creator=mock_creator,
            pool=fake_pool,
            pipeline_entry=mock_pipeline,
            gate=AsyncMock(),
        )

    async def test_create_runs_one_txn_create_phones_pipeline(
        self,
        fake_pool: MagicMock,
        mock_creator: AsyncMock,
        mock_phone_writer: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> None:
        mock_creator.create_contact_on_conn.return_value = 55
        service = self._service(
            fake_pool, mock_creator, mock_phone_writer, mock_pipeline
        )
        cid = await service.create_contact(
            telegram_id=100,
            name="lady",
            phones=[self._phone("+998901234567")],
        )
        assert cid == 55
        conn = fake_pool._conn
        mock_creator.create_contact_on_conn.assert_awaited_once()
        assert mock_creator.create_contact_on_conn.call_args.args[0] is conn
        mock_phone_writer.replace_phones_on_conn.assert_awaited_once()
        mock_pipeline.record_on_conn.assert_awaited_once()
        prec = mock_pipeline.record_on_conn.call_args.kwargs
        assert prec["disposition"] == "manually_added"
        assert prec["source"] == "webapp"

    async def test_applies_title_case_to_name(
        self,
        fake_pool: MagicMock,
        mock_creator: AsyncMock,
        mock_phone_writer: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> None:
        service = self._service(
            fake_pool, mock_creator, mock_phone_writer, mock_pipeline
        )

        await service.create_contact(
            telegram_id=111222,
            name="мухаббатхон абдурахманова",
            phones=[self._phone()],
        )

        call_kwargs = mock_creator.create_contact_on_conn.call_args.kwargs
        assert call_kwargs["name"] == "Мухаббатхон Абдурахманова"

    async def test_invalid_phones_fail_before_txn(
        self,
        fake_pool: MagicMock,
        mock_creator: AsyncMock,
        mock_phone_writer: AsyncMock,
        mock_pipeline: AsyncMock,
    ) -> None:
        service = self._service(
            fake_pool, mock_creator, mock_phone_writer, mock_pipeline
        )
        with pytest.raises(PhoneValidationError):
            await service.create_contact(
                telegram_id=100,
                name="x",
                phones=[],  # 0 primary
            )
        mock_creator.create_contact_on_conn.assert_not_called()

    async def test_raises_without_contact_creator(
        self, fake_pool: MagicMock, mock_pipeline: AsyncMock
    ) -> None:
        service = ContactFormService(
            contact_reader=AsyncMock(),
            field_updater=AsyncMock(),
            phone_reader=AsyncMock(),
            phone_writer=AsyncMock(),
            pool=fake_pool,
            pipeline_entry=mock_pipeline,
            gate=AsyncMock(),
        )
        with pytest.raises(
            RuntimeError, match="ContactCreator dependency not provided"
        ):
            await service.create_contact(
                telegram_id=111222,
                name="Мария",
                phones=[self._phone()],
            )


def _ph(phone: str, *, primary: bool) -> PhoneUpdate:
    return PhoneUpdate(
        phone=phone,
        country_code="UZ",
        is_primary=primary,
        has_telegram=False,
        telegram_username=None,
        has_whatsapp=False,
    )


def test_single_uz_is_dialable_star_stays() -> None:
    out, has_uz = normalize_phones([_ph("+998901234567", primary=True)])
    assert has_uz is True
    assert out[0].is_primary is True


def test_star_moves_to_uz_when_primary_is_foreign() -> None:
    phones = [_ph("+79161234567", primary=True), _ph("+998901234567", primary=False)]
    out, has_uz = normalize_phones(phones)
    assert has_uz is True
    assert out[0].is_primary is False
    assert out[1].is_primary is True


def test_foreign_only_keeps_star_and_not_dialable() -> None:
    phones = [_ph("+79161234567", primary=True), _ph("+380931234567", primary=False)]
    out, has_uz = normalize_phones(phones)
    assert has_uz is False
    assert out[0].is_primary is True  # unchanged — never dialed anyway


def test_star_among_several_uz_is_respected() -> None:
    phones = [_ph("+998901234567", primary=False), _ph("+998331234567", primary=True)]
    out, _ = normalize_phones(phones)
    assert out[1].is_primary is True  # manager's UZ choice kept


def test_uz_landline_is_dialable() -> None:
    # A UZ landline (city/regional number) is dialable like any UZ number —
    # matching the dial guard + ad-intake (parse_uz_phone no longer type-filters).
    phones = [_ph("+998712007007", primary=True), _ph("+79161234567", primary=False)]
    out, has_uz = normalize_phones(phones)
    assert has_uz is True
    assert out[0].is_primary is True  # UZ landline kept as primary


def test_star_stays_on_uz_landline_primary_with_mobile() -> None:
    # Landline primary + mobile: both are UZ/dialable, so the manager's chosen
    # primary (the landline) is respected — star does NOT move.
    phones = [_ph("+998712007007", primary=True), _ph("+998901234567", primary=False)]
    out, has_uz = normalize_phones(phones)
    assert has_uz is True
    assert out[0].is_primary is True
    assert out[1].is_primary is False


def test_rejects_unsupported_country() -> None:
    with pytest.raises(PhoneValidationError) as e:
        normalize_phones([_ph("+4915123456789", primary=True)])
    assert e.value.message == "unsupported_country"


def test_rejects_more_than_ten() -> None:
    with pytest.raises(PhoneValidationError):
        normalize_phones([_ph("+998901234567", primary=i == 0) for i in range(11)])


def test_accepts_exactly_ten_phones() -> None:
    # Boundary: 10 is the max allowed, not rejected (kills `> 10` → `>= 10`).
    phones = [_ph(f"+9989012345{60 + i}", primary=i == 0) for i in range(10)]
    out, has_uz = normalize_phones(phones)
    assert len(out) == 10
    assert has_uz is True


def test_rejects_zero_primary() -> None:
    # Kills `!= 1` → `> 1` (which would wrongly accept zero primaries).
    with pytest.raises(PhoneValidationError, match="exactly_one_primary"):
        normalize_phones([_ph("+998901234567", primary=False)])


def test_rejects_two_primaries() -> None:
    # Kills `!= 1` → `< 1` (which would wrongly accept two primaries).
    phones = [_ph("+998901234567", primary=True), _ph("+998331234567", primary=True)]
    with pytest.raises(PhoneValidationError, match="exactly_one_primary"):
        normalize_phones(phones)
