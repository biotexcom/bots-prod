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


def test_uz_branch_of_every_card_status(  # fix-4 F2-60 §5
) -> None:
    _lang_var.set("uz")
    try:
        assert DoctorBoardTemplates.status_waiting() == "🔵 Xulosa kutilmoqda"
        assert DoctorBoardTemplates.status_approved() == "🟢 Mos keladi"
        assert (
            DoctorBoardTemplates.status_approved_treatment()
            == "🟢 Mos keladi 💊 davolash tayinlandi"
        )
        assert DoctorBoardTemplates.status_cure_first() == "💊 Avval davolash"
        assert DoctorBoardTemplates.status_preliminary() == "🧪 Oldindan mos keladi"
        assert DoctorBoardTemplates.status_rejected() == "🔴 Mos kelmaydi"
    finally:
        _lang_var.set("ru")


def test_ru_branch_default() -> None:
    _lang_var.set("ru")
    assert DoctorBoardTemplates.list_show() == "📋 Список"
    assert DoctorBoardTemplates.topic_btn() == "📂 Топик"
    assert DoctorBoardTemplates.board_topic_title() == "Заключения"
