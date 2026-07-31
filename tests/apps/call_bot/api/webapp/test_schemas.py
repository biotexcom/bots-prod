"""Tests for webapp API schemas and field validation."""

from typing import ClassVar

import pytest
from pydantic import ValidationError

from apps.call_bot.api.routes.webapp.schemas import (
    ContactCreateRequest,
    ErrorReportRequest,
    FormUpdateRequest,
    PhoneInput,
)


def _phones(count: int) -> list[PhoneInput]:
    return [
        PhoneInput(phone=f"+9989012345{60 + i}", is_primary=(i == 0))
        for i in range(count)
    ]


class TestPhoneCap:
    """LOCKED §7: ten numbers per card, refused at eleven on BOTH request bodies."""

    def test_create_accepts_ten(self) -> None:
        r = ContactCreateRequest(name="Мухаббатхон", phones=_phones(10))
        assert len(r.phones) == 10

    def test_create_refuses_eleven(self) -> None:
        with pytest.raises(ValidationError):
            ContactCreateRequest(name="Мухаббатхон", phones=_phones(11))

    def test_edit_accepts_ten(self) -> None:
        r = FormUpdateRequest(name=None, phones=_phones(10))
        assert len(r.phones) == 10

    def test_edit_refuses_eleven(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(name=None, phones=_phones(11))


class TestPhoneInput:
    def test_valid_phone(self) -> None:
        p = PhoneInput(phone="+998901234567", country_code="UZ", is_primary=True)
        assert p.phone == "+998901234567"

    def test_defaults(self) -> None:
        p = PhoneInput(phone="+998901234567")
        assert p.country_code == "UZ"
        assert p.is_primary is False
        assert p.has_telegram is False
        assert p.has_whatsapp is False
        assert p.telegram_username is None


class TestFormUpdateRequestName:
    def test_none_name_accepted(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        r = FormUpdateRequest(name=None, phones=phones)
        assert r.name is None

    def test_valid_cyrillic_name(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        r = FormUpdateRequest(name="Мухаббатхон Абдурахманова", phones=phones)
        assert r.name == "Мухаббатхон Абдурахманова"

    def test_valid_latin_name(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        r = FormUpdateRequest(name="Muhabbatxon", phones=phones)
        assert r.name == "Muhabbatxon"

    def test_too_short_name(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        with pytest.raises(ValidationError, match="name_too_short"):
            FormUpdateRequest(name="Му", phones=phones)

    def test_too_long_name(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        with pytest.raises(ValidationError, match="name_too_long"):
            FormUpdateRequest(name="А" * 101, phones=phones)

    def test_mixed_alphabets_rejected(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        with pytest.raises(ValidationError, match="name_mixed_alphabets"):
            FormUpdateRequest(name="Мухаббатхон Abduraxmanova", phones=phones)

    def test_forbidden_chars_rejected(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        with pytest.raises(ValidationError, match="name_forbidden_chars"):
            FormUpdateRequest(name="Мухаббатхон А.", phones=phones)

    def test_too_many_words_rejected(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        with pytest.raises(ValidationError, match="name_too_many_words"):
            FormUpdateRequest(name="Один Два Три Четыре", phones=phones)

    def test_empty_string_becomes_none(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        r = FormUpdateRequest(name="   ", phones=phones)
        assert r.name is None

    def test_three_words_accepted(self) -> None:
        phones = [PhoneInput(phone="+998901234567", is_primary=True)]
        r = FormUpdateRequest(name="Мухаббатхон Абдурахманова Ботировна", phones=phones)
        assert r.name == "Мухаббатхон Абдурахманова Ботировна"


class TestFormUpdateRequestNumericFields:
    _phones: ClassVar[list[PhoneInput]] = [
        PhoneInput(phone="+998901234567", is_primary=True)
    ]

    def test_age_in_range(self) -> None:
        r = FormUpdateRequest(age=25, phones=self._phones)
        assert r.age == 25

    def test_age_out_of_range(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(age=101, phones=self._phones)

    def test_age_negative(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(age=-1, phones=self._phones)

    def test_height_boundary(self) -> None:
        r = FormUpdateRequest(height=250, phones=self._phones)
        assert r.height == 250

    def test_weight_boundary(self) -> None:
        r = FormUpdateRequest(weight=200, phones=self._phones)
        assert r.weight == 200

    def test_children_count_boundary(self) -> None:
        r = FormUpdateRequest(children_count=10, phones=self._phones)
        assert r.children_count == 10

    def test_cesarean_count_boundary(self) -> None:
        r = FormUpdateRequest(cesarean_count=5, phones=self._phones)
        assert r.cesarean_count == 5


class TestFormUpdateRequestEnums:
    _phones: ClassVar[list[PhoneInput]] = [
        PhoneInput(phone="+998901234567", is_primary=True)
    ]

    def test_valid_city(self) -> None:
        r = FormUpdateRequest(city="Ташкент", phones=self._phones)
        assert r.city is not None

    def test_invalid_city_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(city="InvalidCity", phones=self._phones)

    def test_valid_blood_type(self) -> None:
        r = FormUpdateRequest(blood_type="II+", phones=self._phones)
        assert r.blood_type is not None

    def test_unknown_blood_type(self) -> None:
        r = FormUpdateRequest(blood_type="Не знаю", phones=self._phones)
        assert r.blood_type is not None

    def test_invalid_blood_type_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(blood_type="X+", phones=self._phones)


class TestErrorReportRequest:
    def test_valid_full_payload(self) -> None:
        data = ErrorReportRequest(
            message="TypeError: Cannot read property 'x' of null",
            stack="at Object.<anonymous> (app.js:15:3)",
            url="https://example.com/webapp",
            contact_id=42,
        )
        assert data.message == "TypeError: Cannot read property 'x' of null"
        assert data.stack == "at Object.<anonymous> (app.js:15:3)"
        assert data.url == "https://example.com/webapp"
        assert data.contact_id == 42

    def test_valid_minimal_payload(self) -> None:
        data = ErrorReportRequest(message="Some error")
        assert data.message == "Some error"
        assert data.stack is None
        assert data.url is None
        assert data.contact_id is None

    def test_message_required(self) -> None:
        with pytest.raises(ValidationError):
            ErrorReportRequest()  # type: ignore[call-arg]

    def test_message_max_length(self) -> None:
        with pytest.raises(ValidationError):
            ErrorReportRequest(message="x" * 2001)

    def test_stack_max_length(self) -> None:
        with pytest.raises(ValidationError):
            ErrorReportRequest(message="err", stack="x" * 10001)
