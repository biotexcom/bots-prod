"""UZ-branch test for the observer templates (templates.md §11)."""

from libs.core.i18n import _lang_var
from libs.templates.observer import ObserverTemplates


def test_relay_preview_header_names_manager() -> None:
    # f8b R2: the relay-preview header NAMES the manager (RU verbatim).
    _lang_var.set("ru")
    assert ObserverTemplates.relay_preview_to_manager("Алла") == "📨 Менеджеру Алла:"
    assert ObserverTemplates.relay_preview_to_lab() == "📨 В лабораторию:"


def test_press_owner_and_outdated_ru() -> None:
    _lang_var.set("ru")
    assert (
        ObserverTemplates.press_owner_toast("Алла") == "Подтвердить может: Алла"
    )
    assert ObserverTemplates.outdated_toast() == "⬇️ Устарело — новое предложение ниже"


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert ObserverTemplates.relay_preview_to_manager("Alla") == "📨 Menejer Allaga:"
    assert ObserverTemplates.relay_preview_to_lab() == "📨 Laboratoriyaga:"
    assert ObserverTemplates.press_owner_toast("Alla") == "Tasdiqlashi mumkin: Alla"
    assert ObserverTemplates.outdated_toast() == "⬇️ Eskirdi — yangi taklif quyida"
    _lang_var.set("ru")  # restore default for other tests
