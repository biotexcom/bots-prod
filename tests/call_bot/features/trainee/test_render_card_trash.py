"""render_trash_block: bilingual archive block, reason label, «архив» fallback."""

from datetime import UTC, datetime

from call_bot.features.trainee.render_card_trash import render_trash_block
from call_bot.models.archive_history import ArchiveHistory
from libs.i18n import _lang_var


def _hist(reason: str, count: int = 1) -> ArchiveHistory:
    return ArchiveHistory(
        reason=reason, archived_at=datetime(2026, 5, 28, tzinfo=UTC), count=count
    )


def test_none_returns_empty() -> None:
    assert render_trash_block(None) == ""


def test_single_archive_has_date_no_count() -> None:
    block = render_trash_block(_hist("wrong_gender", count=1))
    assert "28.05.2026" in block
    assert "(" not in block  # no "(N раз)" when count == 1


def test_multiple_archives_show_count() -> None:
    block = render_trash_block(_hist("rejected", count=3))
    assert "3" in block


def test_unmapped_reason_falls_back() -> None:
    block = render_trash_block(_hist("какая-то старая причина", count=1))
    assert "архив" in block.lower()


def test_dead_number_reason_mapped() -> None:
    block = render_trash_block(_hist("dead_number", count=1))
    assert "мёртвый номер" in block


def test_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(_hist("wrong_gender", count=1))
        assert block  # non-empty UZ rendering
    finally:
        _lang_var.reset(token)
