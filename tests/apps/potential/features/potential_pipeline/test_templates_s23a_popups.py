from __future__ import annotations

from collections.abc import Generator

import pytest

from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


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
