"""UZ-branch test for the observer templates (templates.md §11)."""

from libs.core.i18n import _lang_var
from libs.templates.observer import ObserverTemplates


def test_ru_branch() -> None:
    _lang_var.set("ru")
    assert ObserverTemplates.proposal_sent_stamp("Алла") == "✅ Отправлено — Алла"


def test_relay_preview_headers() -> None:
    _lang_var.set("ru")
    assert ObserverTemplates.relay_preview_to_manager() == "📨 Менеджеру:"
    assert ObserverTemplates.relay_preview_to_lab() == "📨 В лабораторию:"


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert ObserverTemplates.proposal_sent_stamp("Alla") == "✅ Yuborildi — Alla"
    assert ObserverTemplates.relay_preview_to_manager() == "📨 Menejerga:"
    assert ObserverTemplates.relay_preview_to_lab() == "📨 Laboratoriyaga:"
    _lang_var.set("ru")  # restore default for other tests
