from __future__ import annotations

from libs.core.i18n import _lang_var
from libs.reporting.report_window import WINDOW_KINDS
from libs.templates.report_picker import (
    ReportPeriodCb,
    build_period_keyboard,
    period_picker_title,
)


def test_keyboard_has_all_windows_plus_back() -> None:
    kb = build_period_keyboard()
    datas = [btn.callback_data for row in kb.inline_keyboard for btn in row]
    for kind in WINDOW_KINDS:
        assert ReportPeriodCb(kind=kind).pack() in datas
    assert ReportPeriodCb(kind="back").pack() in datas


def test_all_buttons_blue() -> None:
    kb = build_period_keyboard()
    styles = {btn.style for row in kb.inline_keyboard for btn in row}
    assert styles == {"primary"}


def test_callback_data_within_64_bytes() -> None:
    for kind in (*WINDOW_KINDS, "back"):
        assert len(ReportPeriodCb(kind=kind).pack().encode()) <= 64


def test_uz_title() -> None:
    token = _lang_var.set("uz")
    try:
        assert period_picker_title() != ""
        _lang_var.set("ru")
        ru = period_picker_title()
        _lang_var.set("uz")
        assert period_picker_title() != ru
    finally:
        _lang_var.reset(token)
