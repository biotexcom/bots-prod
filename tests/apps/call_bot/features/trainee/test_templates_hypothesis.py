"""Property-based tests for ContactCardTemplates."""

from datetime import UTC, datetime

from hypothesis import given, settings

from apps.call_bot.features.trainee.templates import ContactCardTemplates
from apps.call_bot.models.contact_phone import ContactPhone
from libs.core.i18n import _lang_var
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

_NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _phone_list(phone: str) -> list[ContactPhone]:
    return [
        ContactPhone(
            id=1,
            contact_id=1,
            phone=phone,
            is_primary=True,
            created_at=_NOW,
        ),
    ]


class TestContactCardProperties:
    @given(phone=phones)
    @settings(max_examples=50)
    def test_phone_always_present_in_card(self, phone: str) -> None:
        token = _lang_var.set("ru")
        try:
            result = ContactCardTemplates.contact_card(
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
                phones=_phone_list(phone),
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
        cesarean_count: int | None,
        blood_type: str | None,
    ) -> None:
        token = _lang_var.set("ru")
        try:
            result = ContactCardTemplates.contact_card(
                name=name,
                city=city,
                age=age,
                height=height,
                weight=weight,
                children_count=children_count,
                cesarean_count=cesarean_count,
                blood_type=blood_type,
                phones=_phone_list(phone),
            )
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            _lang_var.reset(token)
