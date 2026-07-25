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


def test_uz_branch_of_the_delivery_summaries(  # fix-4 F2-55-доп-2
) -> None:
    _lang_var.set("uz")
    try:
        assert DoctorBoardTemplates.analyses_header() == "Tahlillar"
        assert DoctorBoardTemplates.positions_count(28) == "28 pozitsiya"
        assert DoctorBoardTemplates.all_in_norm() == "✅ hammasi normada"
        assert DoctorBoardTemplates.deviations_count(2) == "⚠️ 2 og'ishlar"
        assert DoctorBoardTemplates.analysis_category("hormones") == "Gormonlar"
        assert DoctorBoardTemplates.analysis_category("other") == "Boshqa"
        assert DoctorBoardTemplates.uzi_header() == "UZI"
        assert DoctorBoardTemplates.video_plus_conclusions(5) == "video + 5 xulosa"
        assert DoctorBoardTemplates.all_zones_clean() == (
            "✅ barcha zonalar exopatologiyasiz"
        )
        assert DoctorBoardTemplates.no_follicles_warn() == (
            "⚠️ Follikulalar ko'rsatilmagan"
        )
        assert DoctorBoardTemplates.sheets_count(3) == "3 varaq"
    finally:
        _lang_var.set("ru")


def test_ru_plurals_of_the_delivery_summaries() -> None:
    assert DoctorBoardTemplates.positions_count(1) == "1 позиция"
    assert DoctorBoardTemplates.positions_count(3) == "3 позиции"
    assert DoctorBoardTemplates.positions_count(28) == "28 позиций"
    assert DoctorBoardTemplates.deviations_count(1) == "⚠️ 1 отклонение"
    assert DoctorBoardTemplates.deviations_count(5) == "⚠️ 5 отклонений"
    assert DoctorBoardTemplates.sheets_count(1) == "1 лист"
    assert DoctorBoardTemplates.sheets_count(5) == "5 листов"
    assert DoctorBoardTemplates.video_plus_conclusions(5) == "видео + 5 заключений"


def test_ru_branch_default() -> None:
    _lang_var.set("ru")
    assert DoctorBoardTemplates.list_show() == "📋 Список"
    assert DoctorBoardTemplates.topic_btn() == "📂 Топик"
    assert DoctorBoardTemplates.board_topic_title() == "Заключения"
