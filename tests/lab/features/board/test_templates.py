"""Bilingual board templates — UZ branch is mandatory (templates.md §11)."""

from lab.features.board.templates import BoardTemplates
from libs.i18n import _lang_var


def test_button_labels_uz_branch() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.came() == "✅ Keldi"
    assert BoardTemplates.not_came() == "❌ Kelmadi"
    assert BoardTemplates.confirm_came() == "✅ Ha, keldi"
    assert BoardTemplates.confirm_not_came() == "❌ Ha, kelmadi"
    assert BoardTemplates.back_no() == "◀ Yo'q"
    assert BoardTemplates.topic() == "📂 Mavzu"


def test_button_labels_ru_branch() -> None:
    _lang_var.set("ru")
    assert BoardTemplates.came() == "✅ Пришла"
    assert BoardTemplates.not_came() == "❌ Не пришла"
    assert BoardTemplates.confirm_came() == "✅ Да, пришла"
    assert BoardTemplates.list_show() == "📋 Список"
    assert BoardTemplates.list_hide() == "📋 Скрыть"


def test_caption_fragments_uz() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.waiting() == "⏳ Kutyapmiz"
    assert (
        BoardTemplates.arrived_waiting_results() == "✅ Keldi · ⏳ natijani kutyapmiz"
    )
    assert BoardTemplates.not_arrived_yet() == "🔴 Qiz hali kelmadi"


def test_card_line_joins_nonempty_parts() -> None:
    assert BoardTemplates.card_line("🤰", "12 iyun", "⏳ Kutyapmiz") == (
        "🤰 · 12 iyun · ⏳ Kutyapmiz"
    )
    assert BoardTemplates.card_line("🤰", "", "❌ Kelmadi") == "🤰 · ❌ Kelmadi"
