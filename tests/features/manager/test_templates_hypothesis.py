"""Property-based tests for ContactCardTemplates."""

from hypothesis import given, settings

from call_bot.features.trainee.templates import ContactCardTemplates
from libs.i18n import _lang_var
from tests.strategies import (
    ages,
    blood_types,
    cesarean_counts,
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
        token = _lang_var.set("ru")
        try:
            result = ContactCardTemplates.contact_card(
                phone=phone,
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert phone in result
        finally:
            _lang_var.reset(token)

    @given(
        phone=phones,
        name=names,
        city=cities,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        cesarean_count=cesarean_counts,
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
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> None:
        token = _lang_var.set("ru")
        try:
            result = ContactCardTemplates.contact_card(
                phone=phone,
                name=name,
                city=city,
                age=age,
                height=height,
                weight=weight,
                children_count=children_count,
                cesarean_count=cesarean_count,
                blood_type=blood_type,
            )
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)
