"""UZ-branch coverage for ArchiveHistoryTemplates (templates.md §11)."""

from __future__ import annotations

from datetime import UTC, datetime

from apps.call_bot.features.trainee.templates.archive import ArchiveHistoryTemplates
from libs.core.i18n import _lang_var


def test_archive_block_uz_branch_singular() -> None:
    token = _lang_var.set("uz")
    try:
        text = ArchiveHistoryTemplates.archive_block(
            "sabab", datetime(2026, 5, 28, tzinfo=UTC), count=1
        )
        assert "🗑 Avval arxivda bo‘lgan" in text
    finally:
        _lang_var.reset(token)


def test_archive_block_uz_branch_plural() -> None:
    token = _lang_var.set("uz")
    try:
        text = ArchiveHistoryTemplates.archive_block(
            "sabab", datetime(2026, 5, 28, tzinfo=UTC), count=3
        )
        assert "3 marta" in text
    finally:
        _lang_var.reset(token)


def test_reason_code_label_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert (
            ArchiveHistoryTemplates.reason_code_label("auto_criteria")
            == "mezonlarga mos kelmaydi"
        )
        assert (
            ArchiveHistoryTemplates.reason_code_label("doctor_reject_reused")
            == "shifokor rad etdi"
        )
        assert (
            ArchiveHistoryTemplates.reason_code_label("manager_custom")
            == "menejer qarori"
        )
        assert ArchiveHistoryTemplates.reason_code_label("unknown_code") == "arxiv"
    finally:
        _lang_var.reset(token)
