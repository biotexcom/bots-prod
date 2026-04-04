"""Tests for webapp API schemas and field validation."""

import pytest
from pydantic import ValidationError

from call_bot.api.routes.webapp.schemas import FormUpdateRequest, PhoneInput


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
        r = FormUpdateRequest(name=None, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name is None

    def test_valid_cyrillic_name(self) -> None:
        r = FormUpdateRequest(name="Мухаббатхон Абдурахманова", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name == "Мухаббатхон Абдурахманова"

    def test_valid_latin_name(self) -> None:
        r = FormUpdateRequest(name="Muhabbatxon", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name == "Muhabbatxon"

    def test_too_short_name(self) -> None:
        with pytest.raises(ValidationError, match="name_too_short"):
            FormUpdateRequest(name="Му", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_too_long_name(self) -> None:
        with pytest.raises(ValidationError, match="name_too_long"):
            FormUpdateRequest(name="А" * 101, phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_mixed_alphabets_rejected(self) -> None:
        with pytest.raises(ValidationError, match="name_mixed_alphabets"):
            FormUpdateRequest(name="Мухаббатхон Abduraxmanova", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_forbidden_chars_rejected(self) -> None:
        with pytest.raises(ValidationError, match="name_forbidden_chars"):
            FormUpdateRequest(name="Мухаббатхон А.", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_too_many_words_rejected(self) -> None:
        with pytest.raises(ValidationError, match="name_too_many_words"):
            FormUpdateRequest(name="Один Два Три Четыре", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_empty_string_becomes_none(self) -> None:
        r = FormUpdateRequest(name="   ", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name is None

    def test_three_words_accepted(self) -> None:
        r = FormUpdateRequest(name="Мухаббатхон Абдурахманова Ботировна", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.name == "Мухаббатхон Абдурахманова Ботировна"


class TestFormUpdateRequestNumericFields:
    def test_age_in_range(self) -> None:
        r = FormUpdateRequest(age=25, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.age == 25

    def test_age_out_of_range(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(age=101, phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_age_negative(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(age=-1, phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_height_boundary(self) -> None:
        r = FormUpdateRequest(height=250, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.height == 250

    def test_weight_boundary(self) -> None:
        r = FormUpdateRequest(weight=200, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.weight == 200

    def test_children_count_boundary(self) -> None:
        r = FormUpdateRequest(children_count=10, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.children_count == 10

    def test_cesarean_count_boundary(self) -> None:
        r = FormUpdateRequest(cesarean_count=5, phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.cesarean_count == 5


class TestFormUpdateRequestEnums:
    def test_valid_city(self) -> None:
        r = FormUpdateRequest(city="Ташкент", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.city is not None

    def test_invalid_city_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(city="InvalidCity", phones=[PhoneInput(phone="+998901234567", is_primary=True)])

    def test_valid_blood_type(self) -> None:
        r = FormUpdateRequest(blood_type="II+", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.blood_type is not None

    def test_unknown_blood_type(self) -> None:
        r = FormUpdateRequest(blood_type="Не знаю", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
        assert r.blood_type is not None

    def test_invalid_blood_type_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FormUpdateRequest(blood_type="X+", phones=[PhoneInput(phone="+998901234567", is_primary=True)])
