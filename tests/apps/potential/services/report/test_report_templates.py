"""UZ-branch coverage for the report template package (templates.md §11)."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.render.action_icon import ActionIcon
from apps.potential.services.report.templates.caption import ReportCaptionTemplates
from apps.potential.services.report.templates.detail import DetailTemplates
from apps.potential.services.report.templates.headers import HeaderTemplates
from apps.potential.services.report.templates.summary import SummaryTemplates
from libs.core.i18n import _lang_var


def test_detail_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert DetailTemplates.action_word(ActionIcon.PERIOD) == "Hayz"
        assert DetailTemplates.exit_archive() == "🗑 Arxiv"
        assert DetailTemplates.subrow_reschedule() == "↳ **ko'chirish**"
        assert DetailTemplates.entry_token("thinking") == "💬 O'ylayapti"
    finally:
        _lang_var.reset(token)


def test_summary_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert SummaryTemplates.manager_col() == "Menejer"
        assert SummaryTemplates.summary_sheet_title() == "📊 Hisobot"
    finally:
        _lang_var.reset(token)


def test_headers_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        cols = HeaderTemplates.column_headers()
        assert cols[0] == "Qiz"
        assert HeaderTemplates.COLUMN_COUNT == 14
    finally:
        _lang_var.reset(token)


def test_caption_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        caption = ReportCaptionTemplates.report_ready_caption("iyun oyi")
        assert "iyun oyi" in caption
        assert "hisobot tayyor" in caption
    finally:
        _lang_var.reset(token)


def test_idle_label_is_emoji_only_both_languages() -> None:
    # 💤 carries no word in the bot (idle_line.py / keyboard_parts.py render the
    # bare emoji), so the counts label is emoji-only — identical RU/UZ.
    token = _lang_var.set("ru")
    try:
        assert SummaryTemplates.idle_label() == "💤"
    finally:
        _lang_var.reset(token)
    token = _lang_var.set("uz")
    try:
        assert SummaryTemplates.idle_label() == "💤"
    finally:
        _lang_var.reset(token)
