"""Property-based tests for ManagerDialogTemplates."""

from typing import Any
from unittest.mock import patch

from hypothesis import given, settings

from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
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


def _patch_ru() -> Any:
    p = patch("call_bot.i18n.get_settings")
    mock = p.start()
    mock.return_value.bot_lang = "ru"
    return p


class TestContactCardProperties:
    @given(phone=phones)
    @settings(max_examples=50)
    def test_phone_always_present_in_card(self, phone: str) -> None:
        p = _patch_ru()
        try:
            result = ManagerDialogTemplates.contact_card(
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
            p.stop()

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
        p = _patch_ru()
        try:
            result = ManagerDialogTemplates.contact_card(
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
            p.stop()
