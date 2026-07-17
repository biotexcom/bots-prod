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


def test_press_owner_and_outdated_ru() -> None:
    _lang_var.set("ru")
    assert (
        ObserverTemplates.press_owner_toast("Алла") == "Подтвердить может: Алла"
    )
    assert ObserverTemplates.outdated_toast() == "⬇️ Устарело — новое предложение ниже"


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert ObserverTemplates.proposal_sent_stamp("Alla") == "✅ Yuborildi — Alla"
    assert ObserverTemplates.relay_preview_to_manager() == "📨 Menejerga:"
    assert ObserverTemplates.relay_preview_to_lab() == "📨 Laboratoriyaga:"
    assert ObserverTemplates.press_owner_toast("Alla") == "Tasdiqlashi mumkin: Alla"
    assert ObserverTemplates.outdated_toast() == "⬇️ Eskirdi — yangi taklif quyida"
    _lang_var.set("ru")  # restore default for other tests
