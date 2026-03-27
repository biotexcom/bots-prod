from datetime import UTC, date, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from visa_bot.models.add_girl_result import AddGirlResult
from visa_bot.models.enums import Country, GirlStatus
from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport
from visa_bot.services.add_girl_service import AddGirlService


def _make_girl(**overrides: object) -> Girl:
    defaults: dict[str, object] = {
        "id": uuid4(),
        "first_name": "Дильноза",
        "last_name": "Мирзакаримова",
        "patronymic": "Азадбековна",
        "date_of_birth": date(1990, 7, 29),
        "status": GirlStatus.ACTIVE,
        "current_country": Country.UZ,
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    return Girl(**(defaults | overrides))


def _make_passport(girl_id: object, **overrides: object) -> Passport:
    defaults: dict[str, object] = {
        "id": uuid4(),
        "girl_id": girl_id,
        "passport_number": "FA9011248",
        "full_name": "Мирзакаримова Дильноза",
        "valid_until": date(2034, 1, 16),
        "is_current": True,
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
    }
    return Passport(**(defaults | overrides))


@pytest.fixture
def girls_writer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def passport_writer() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def service(girls_writer: AsyncMock, passport_writer: AsyncMock) -> AddGirlService:
    return AddGirlService(girls=girls_writer, passports=passport_writer)


class TestAddGirlService:
    async def test_create_girl_and_passport(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        passport = _make_passport(girl.id)
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = passport

        result = await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        assert isinstance(result, AddGirlResult)
        assert result.girl == girl
        assert result.passport == passport
        girls_writer.create.assert_awaited_once()
        passport_writer.create.assert_awaited_once()

    async def test_passes_correct_girl_fields(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        girls_writer.create.assert_awaited_once_with(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            status="active",
            current_country="uz",
        )

    async def test_full_name_includes_patronymic(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic="Азадбековна",
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        call_kwargs = passport_writer.create.call_args.kwargs
        assert call_kwargs["full_name"] == "Мирзакаримова Дильноза Азадбековна"

    async def test_full_name_without_patronymic(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        await service.create_girl(
            first_name="Дильноза",
            last_name="Мирзакаримова",
            patronymic=None,
            date_of_birth=date(1990, 7, 29),
            passport_number="FA9011248",
            valid_until=date(2034, 1, 16),
            file_id="AgACAgIAAxk",
        )

        call_kwargs = passport_writer.create.call_args.kwargs
        assert call_kwargs["full_name"] == "Мирзакаримова Дильноза"

    async def test_result_is_frozen(
        self,
        service: AddGirlService,
        girls_writer: AsyncMock,
        passport_writer: AsyncMock,
    ) -> None:
        girl = _make_girl()
        girls_writer.create.return_value = girl
        passport_writer.create.return_value = _make_passport(girl.id)

        result = await service.create_girl(
            first_name="Test",
            last_name="User",
            patronymic=None,
            date_of_birth=date(1990, 1, 1),
            passport_number="FA123",
            valid_until=date(2030, 1, 1),
            file_id="file",
        )

        with pytest.raises(AttributeError):
            result.girl = girl  # type: ignore[misc]

    async def test_protocol_compliance(self) -> None:
        from visa_bot.services.protocols import GirlCreator

        svc = AddGirlService(girls=AsyncMock(), passports=AsyncMock())
        assert isinstance(svc, GirlCreator)
