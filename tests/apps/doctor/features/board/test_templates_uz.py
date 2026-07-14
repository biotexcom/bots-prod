"""DoctorBoardTemplates UZ branch (templates.md §11 — every templates file)."""

from __future__ import annotations

from apps.doctor.features.board.templates import DoctorBoardTemplates
from libs.core.i18n import _lang_var


def test_uz_branch_renders() -> None:
    _lang_var.set("uz")
    try:
        assert DoctorBoardTemplates.list_show() == "📋 Ro'yxat"
        assert DoctorBoardTemplates.topic_btn() == "📂 Mavzu"
        assert DoctorBoardTemplates.board_topic_title() == "Xulosalar"
    finally:
        _lang_var.set("ru")


def test_ru_branch_default() -> None:
    _lang_var.set("ru")
    assert DoctorBoardTemplates.list_show() == "📋 Список"
    assert DoctorBoardTemplates.topic_btn() == "📂 Топик"
    assert DoctorBoardTemplates.board_topic_title() == "Заключения"
