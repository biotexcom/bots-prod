from __future__ import annotations

from collections.abc import Generator

import pytest

from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.main_card import MainCardTemplates


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


class TestMaxTwoActionsPopup:
    def test_ru(self) -> None:
        text = MainCardTemplates.popup_max_two_actions()
        assert "2 действия" in text

    def test_uz(self) -> None:
        token = _lang_var.set("uz")
        text = MainCardTemplates.popup_max_two_actions()
        _lang_var.reset(token)
        assert "2 ta harakat" in text


class TestOtherBlockedPopup:
    def test_close_other_popup_ru(self) -> None:
        text = MainCardTemplates.popup_close_other_first()
        assert "Другое" in text

    def test_close_other_popup_uz(self) -> None:
        token = _lang_var.set("uz")
        text = MainCardTemplates.popup_close_other_first()
        _lang_var.reset(token)
        assert "Boshqa" in text


class TestCloseActionsPopup:
    def test_close_actions_popup_ru(self) -> None:
        text = MainCardTemplates.popup_close_actions_for_other()
        assert "закрой" in text.lower()

    def test_close_actions_popup_uz(self) -> None:
        token = _lang_var.set("uz")
        text = MainCardTemplates.popup_close_actions_for_other()
        _lang_var.reset(token)
        assert "harakatlarni" in text.lower()


class TestRejectedPopup:
    def test_rejected_popup_ru(self) -> None:
        text = MainCardTemplates.popup_doctor_rejected()
        assert "отказал" in text.lower()

    def test_rejected_popup_uz(self) -> None:
        token = _lang_var.set("uz")
        text = MainCardTemplates.popup_doctor_rejected()
        _lang_var.reset(token)
        assert text and len(text) > 0
