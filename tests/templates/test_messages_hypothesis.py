"""Property-based tests for ManagerTemplates."""

from hypothesis import given, settings

from call_bot.templates.messages import ManagerTemplates
from tests.strategies import (
    ages,
    blood_types,
    booleans_or_none,
    children_counts,
    cities,
    heights,
    names,
    phones,
    weights,
)


class TestContactCardProperties:
    @given(phone=phones)
    @settings(max_examples=50)
    def test_phone_always_present_in_card(self, phone: str) -> None:
        result = ManagerTemplates.contact_card(
            phone=phone,
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            has_cesarean=None,
            blood_type=None,
        )
        assert phone in result

    @given(
        phone=phones,
        name=names,
        city=cities,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        has_cesarean=booleans_or_none,
        blood_type=blood_types,
    )
    @settings(max_examples=50)
    def test_card_never_crashes(
        self,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        has_cesarean: bool | None,
        blood_type: str | None,
    ) -> None:
        result = ManagerTemplates.contact_card(
            phone=phone,
            name=name,
            city=city,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            has_cesarean=has_cesarean,
            blood_type=blood_type,
        )
        assert isinstance(result, str)
        assert len(result) > 0

    @given(
        phone=phones,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        has_cesarean=booleans_or_none,
        blood_type=blood_types,
    )
    @settings(max_examples=50)
    def test_label_present_only_when_field_is_not_none(
        self,
        phone: str,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        has_cesarean: bool | None,
        blood_type: str | None,
    ) -> None:
        result = ManagerTemplates.contact_card(
            phone=phone,
            name=None,
            city=None,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            has_cesarean=has_cesarean,
            blood_type=blood_type,
        )
        # Labels appear iff field is not None
        assert ("Возраст:" in result) == (age is not None)
        assert ("Рост:" in result) == (height is not None)
        assert ("Вес:" in result) == (weight is not None)
        assert ("Детей:" in result) == (children_count is not None)
        assert ("Кесарево:" in result) == (has_cesarean is not None)
        assert ("Группа крови:" in result) == (blood_type is not None)
