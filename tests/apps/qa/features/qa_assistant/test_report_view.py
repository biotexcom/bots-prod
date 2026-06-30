from __future__ import annotations

from apps.qa.features.qa_assistant.report_view import ReportOpenCb, build_home_keyboard
from libs.core.i18n import _lang_var


def test_home_keyboard_has_blue_report_button() -> None:
    _lang_var.set("ru")
    kb = build_home_keyboard()
    btn = kb.inline_keyboard[0][0]
    assert btn.callback_data == ReportOpenCb().pack()
    assert btn.style == "primary"
    assert "Отчёт" in btn.text
