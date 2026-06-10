"""S32: anketa validation — 8 required fields."""

from dataclasses import dataclass

from potential.features.potential_pipeline.render.main_card import (
    get_missing_anketa_fields,
)


@dataclass
class FakeContact:
    name: str | None = "Саида"
    age: int | None = 29
    city: str | None = "tashkent"
    height: int | None = 165
    weight: int | None = 58
    cesarean_count: int | None = 1
    children_count: int | None = 1


def test_all_fields_present():
    assert get_missing_anketa_fields(FakeContact(), has_phones=True) == []


def test_missing_name():
    result = get_missing_anketa_fields(FakeContact(name=None), has_phones=True)
    assert "name" in result


def test_missing_phones():
    result = get_missing_anketa_fields(FakeContact(), has_phones=False)
    assert "phone" in result


def test_missing_city():
    result = get_missing_anketa_fields(FakeContact(city=None), has_phones=True)
    assert "city" in result


def test_missing_height_and_weight():
    result = get_missing_anketa_fields(
        FakeContact(height=None, weight=None),
        has_phones=True,
    )
    assert "height" in result
    assert "weight" in result


def test_blood_type_not_required():
    contact = FakeContact()
    result = get_missing_anketa_fields(contact, has_phones=True)
    assert result == []


def test_multiple_missing():
    result = get_missing_anketa_fields(
        FakeContact(name=None, age=None, city=None),
        has_phones=False,
    )
    assert "phone" in result
    assert "name" in result
    assert "age" in result
    assert "city" in result
