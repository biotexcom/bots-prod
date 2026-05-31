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


def test_uses_trash_can_icon_not_folder() -> None:
    block = render_trash_block(_hist("rejected", count=1))
    assert "🗑" in block
    assert "🗂" not in block


def test_body_is_expandable_blockquote() -> None:
    block = render_trash_block(_hist("rejected", count=1))
    assert "<blockquote expandable>" in block
    assert "</blockquote>" in block
    assert "▍" not in block  # old plain-line marker gone


def _event_hist(
    *, reason_code: str, full_ru: str = "", full_uz: str = "", count: int = 1
) -> ArchiveHistory:
    return ArchiveHistory(
        reason="archived_by_manager",
        archived_at=datetime(2026, 5, 21, tzinfo=UTC),
        count=count,
        reason_code=reason_code,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def test_potential_free_text_shown_inside_blockquote() -> None:
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="камни в почках")
    )
    assert "камни в почках" in block
    assert "21.05.2026" in block


def test_empty_free_text_falls_back_to_reason_code_label() -> None:
    block = render_trash_block(_event_hist(reason_code="auto_criteria"))
    assert "критериям" in block  # «не подходит по критериям»


def test_doctor_reject_reused_label_when_no_free_text() -> None:
    block = render_trash_block(_event_hist(reason_code="doctor_reject_reused"))
    assert "отказ врача" in block


def test_description_is_html_escaped() -> None:
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="камни <b>в</b> почках")
    )
    assert "&lt;b&gt;" in block
    assert "<b>" not in block  # raw user angle-brackets must not survive


def test_event_uz_free_text_picked_for_uz_user() -> None:
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(
            _event_hist(
                reason_code="manager_custom",
                full_ru="камни в почках",
                full_uz="buyrak toshlari",
            )
        )
        assert "buyrak toshlari" in block
    finally:
        _lang_var.reset(token)
