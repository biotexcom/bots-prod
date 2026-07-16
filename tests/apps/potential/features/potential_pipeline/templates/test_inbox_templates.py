"""UZ-branch test for the inbox item buttons (templates.md §11)."""

from apps.potential.features.potential_pipeline.templates.inbox import InboxTemplates
from libs.core.i18n import _lang_var


def test_ru_branch() -> None:
    _lang_var.set("ru")
    assert InboxTemplates.btn_reply() == "Ответить"
    assert InboxTemplates.btn_read() == "Прочитано"


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert InboxTemplates.btn_reply() == "Javob berish"
    assert InboxTemplates.btn_read() == "O'qildi"
    _lang_var.set("ru")  # restore default for other tests
